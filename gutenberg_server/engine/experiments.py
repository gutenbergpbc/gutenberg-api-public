"""Experiment pipeline: score features, fetch examples, auto-interp, summarize.

Ported from saege/backend/sae/run_experiment.py + saege/backend/sae/summarize.py.
Runs as a FastAPI background task (CPU, no Modal).
"""

from __future__ import annotations

import asyncio
import os
import uuid

import duckdb
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix, csc_matrix
from scipy.stats import mannwhitneyu, rankdata, spearmanr

from gutenberg_server.config import settings
from gutenberg_server.db.connection import get_pool

AGG_SQL = {"max": "MAX", "mean": "AVG", "sum": "SUM"}
SCORE_CHUNK = 5000


# ── Scoring ───────────────────────────────────────────────────────────────

def auroc_vectorized(matrix: np.ndarray, target: np.ndarray) -> np.ndarray:
    y = target.astype(bool)
    n_pos, n_neg = int(y.sum()), int((~y).sum())
    if n_pos == 0 or n_neg == 0:
        return np.full(matrix.shape[1], 0.5)
    R = rankdata(matrix, axis=0, method="average")
    U = R[y].sum(axis=0) - n_pos * (n_pos + 1) / 2.0
    return U / (n_pos * n_neg)


def spearman_vectorized(matrix: np.ndarray, target: np.ndarray) -> np.ndarray:
    R_x = rankdata(matrix, axis=0, method="average")
    R_y = rankdata(target)
    n = len(target)
    x_centered = R_x - R_x.mean(axis=0)
    y_centered = R_y - R_y.mean()
    cov_xy = (x_centered * y_centered[:, None]).sum(axis=0) / (n - 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = cov_xy / (x_centered.std(axis=0, ddof=1) * y_centered.std(ddof=1))
    r[np.isnan(r)] = 0.0
    return r


SCORERS = {
    "auroc": {"score_fn": auroc_vectorized, "null": 0.5},
    "spearman": {"score_fn": spearman_vectorized, "null": 0.0},
}


def _duckdb_s3():
    conn = duckdb.connect()
    conn.execute(f"SET s3_region = '{settings.s3_region}'")
    conn.execute(f"SET s3_access_key_id = '{settings.aws_access_key_id}'")
    conn.execute(f"SET s3_secret_access_key = '{settings.aws_secret_access_key}'")
    return conn


def build_activation_matrix(
    activations_s3_uri: str,
    sample_ids: np.ndarray,
    aggregation: str = "max",
) -> tuple[csc_matrix, np.ndarray]:
    agg_fn = AGG_SQL[aggregation]
    conn = _duckdb_s3()
    aggregated = conn.execute(f"""
        SELECT sample_id, feature_id, {agg_fn}(value) as value
        FROM read_parquet('{activations_s3_uri}')
        GROUP BY sample_id, feature_id
    """).fetchdf()

    feature_ids = np.sort(aggregated["feature_id"].unique())
    sample_id_to_row = {s: i for i, s in enumerate(sample_ids)}
    feature_id_to_col = {f: i for i, f in enumerate(feature_ids)}
    valid = aggregated["sample_id"].isin(sample_id_to_row)
    agg = aggregated[valid]
    rows = agg["sample_id"].map(sample_id_to_row).values
    cols = agg["feature_id"].map(feature_id_to_col).values
    vals = agg["value"].values.astype(np.float64)
    matrix = coo_matrix((vals, (rows, cols)), shape=(len(sample_ids), len(feature_ids)))
    return matrix.tocsc(), feature_ids


def score_all_features(
    matrix: csc_matrix,
    feature_ids: np.ndarray,
    target: np.ndarray,
    scoring_method: str = "auroc",
    p_top_k: int = 200,
) -> pd.DataFrame:
    scorer = SCORERS[scoring_method]
    null_value = scorer["null"]
    score_fn = scorer["score_fn"]

    n_features = matrix.shape[1]
    all_scores = np.empty(n_features)
    n_samples = np.empty(n_features, dtype=int)

    for start in range(0, n_features, SCORE_CHUNK):
        end = min(start + SCORE_CHUNK, n_features)
        chunk = matrix[:, start:end].toarray()
        n_samples[start:end] = (chunk > 0).sum(axis=0)
        is_const = chunk.max(axis=0) == chunk.min(axis=0)
        scores = score_fn(chunk, target)
        scores[is_const] = null_value
        all_scores[start:end] = scores

    # P-values for top features
    p_values = np.ones(n_features)
    k = min(p_top_k, n_features)
    top_idx = np.argpartition(np.abs(all_scores - null_value), -k)[-k:]
    for i in top_idx:
        col = matrix[:, i].toarray().ravel()
        if col.max() != col.min():
            if scoring_method == "auroc":
                y = target.astype(bool)
                pos, neg = col[y], col[~y]
                if pos.size > 0 and neg.size > 0:
                    p_values[i] = float(mannwhitneyu(pos, neg, alternative="two-sided").pvalue)
            else:
                _, p = spearmanr(col, target)
                p_values[i] = 1.0 if np.isnan(p) else float(p)

    df = pd.DataFrame({
        "feature_id": feature_ids.astype(int),
        "score": all_scores,
        "p_value": p_values,
        "n_samples": n_samples,
    })
    return df.sort_values("score", ascending=False, key=lambda s: abs(s - null_value)).reset_index(drop=True)


def fetch_feature_examples(
    activations_s3_uri: str,
    feature_ids: list[int],
    n_examples: int = 5,
) -> pd.DataFrame:
    conn = _duckdb_s3()
    feature_ids_sql = ", ".join(str(f) for f in feature_ids)
    return conn.execute(f"""
        WITH
        act AS (
            SELECT sample_id, token_pos, token_str, feature_id, value
            FROM read_parquet('{activations_s3_uri}')
        ),
        top_examples AS (
            SELECT feature_id, sample_id FROM (
                SELECT feature_id, sample_id,
                    ROW_NUMBER() OVER (
                        PARTITION BY feature_id ORDER BY MAX(value) DESC
                    ) as rn
                FROM act WHERE feature_id IN ({feature_ids_sql})
                GROUP BY feature_id, sample_id
            ) WHERE rn <= {n_examples}
        ),
        sample_tokens AS (
            SELECT DISTINCT sample_id, token_pos, token_str FROM act
            WHERE sample_id IN (SELECT DISTINCT sample_id FROM top_examples)
        )
        SELECT
            te.feature_id, st.sample_id,
            list(st.token_str ORDER BY st.token_pos) as tokens,
            list(COALESCE(a.value, 0.0) ORDER BY st.token_pos) as "values"
        FROM top_examples te
        JOIN sample_tokens st ON st.sample_id = te.sample_id
        LEFT JOIN act a
            ON a.sample_id = st.sample_id
            AND a.token_pos = st.token_pos
            AND a.feature_id = te.feature_id
        GROUP BY te.feature_id, st.sample_id
    """).fetchdf()


# ── Auto-interp ───────────────────────────────────────────────────────────

async def explain_features_async(
    examples_df: pd.DataFrame,
    model: str = "google/gemini-3-flash-preview",
    concurrency: int = 50,
) -> dict[int, str]:
    from openai import AsyncOpenAI

    api_key = settings.openrouter_api_key or os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        return {}

    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)
    semaphore = asyncio.Semaphore(concurrency)

    system = (
        "You are an expert labeller of SAE features based on activating tokens.\n"
        "Return ONLY a short label (under 10 words) describing what pattern the feature detects.\n"
        ">>>token<<< marks tokens where the feature activates."
    )

    async def _call(prompt: str) -> str:
        async with semaphore:
            try:
                r = await client.chat.completions.create(
                    model=model,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                    max_tokens=50, temperature=0.0,
                )
                return r.choices[0].message.content.strip()
            except Exception as e:
                print(f"[autointerp] LLM call failed: {e}")
                return ""

    grouped = examples_df.groupby("feature_id")
    feature_ids = []
    tasks = []
    for fid, group in grouped:
        feature_ids.append(int(fid))
        lines = []
        for i, (_, row) in enumerate(group.iterrows(), 1):
            lines.append(f"Example {i}:")
            text = "".join(
                f">>>{t}<<<" if v > 0 else t
                for t, v in zip(row["tokens"], row["values"])
            )
            lines.append(text)
        tasks.append(_call("\n".join(lines)))

    results = await asyncio.gather(*tasks)
    return dict(zip(feature_ids, results))


# ── Summary ───────────────────────────────────────────────────────────────

async def summarize_experiment_async(
    features_df: pd.DataFrame,
    target_column: str,
    scoring_method: str,
    model: str = "google/gemini-3-flash-preview",
) -> str:
    from openai import AsyncOpenAI

    api_key = settings.openrouter_api_key or os.environ.get("OPENROUTER_API_KEY", "")
    if not api_key:
        return ""

    client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    lines = [f"Target: {target_column}", f"Method: {scoring_method}", "\nRanked features:"]
    for _, r in features_df.head(20).iterrows():
        exp = f" - {r['explanation']}" if r.get("explanation") else ""
        lines.append(f"  #{int(r['rank'])} Feature {int(r['feature_id'])}{exp} (score={r['score']:.4f}, p={r['p_value']:.2e})")

    system = (
        "You summarize sparse autoencoder feature analysis experiments.\n"
        "When referencing a feature, use exactly: <feature ID>label</feature>\n"
        "Be concise (2-4 sentences). Group by positive/negative correlation if scores have sign."
    )

    try:
        r = await client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": "\n".join(lines)}],
            max_tokens=500, temperature=0.3,
        )
        return r.choices[0].message.content.strip()
    except Exception as e:
        print(f"[summarize] LLM call failed: {e}")
        return ""


# ── Full pipeline ─────────────────────────────────────────────────────────

async def run_experiment_pipeline(
    experiment_id: uuid.UUID,
    activations_s3_uri: str,
    samples_s3_uri: str,
    target_column: str,
    target_column_type: str = "binary",
    positive_value: str | None = None,
    scoring_method: str = "auroc",
    aggregation: str = "max",
    top_k_features: int = 100,
    n_examples: int = 5,
):
    """Run the full experiment pipeline. Called as a background task."""
    pool = await get_pool()

    try:
        await pool.execute(
            "UPDATE experiments SET status = 'running' WHERE id = $1", experiment_id
        )

        # Load samples
        conn = _duckdb_s3()
        samples_df = conn.execute(f"""
            SELECT sample_id, "{target_column}" as target
            FROM read_parquet('{samples_s3_uri}')
        """).fetchdf()

        # Parse target column into float array
        raw_target = samples_df["target"]
        if target_column_type == "binary":
            if positive_value:
                # Try numeric comparison first, fall back to string
                try:
                    pv = float(positive_value)
                    target = (raw_target.astype(float) == pv).values.astype(float)
                except (ValueError, TypeError):
                    target = (raw_target.astype(str) == positive_value).values.astype(float)
            else:
                # Auto-detect: if numeric, treat >0 as positive; if bool, cast directly
                if raw_target.dtype in ("bool", "boolean"):
                    target = raw_target.astype(float).values
                else:
                    try:
                        target = (raw_target.astype(float) > 0).astype(float).values
                    except (ValueError, TypeError):
                        target = raw_target.astype(bool).astype(float).values
        else:
            target = raw_target.astype(float).values

        n_positive = int(target.sum())
        print(f"  Target: {n_positive}/{len(target)} positive ({n_positive/len(target)*100:.0f}%)")

        sample_ids = np.array(samples_df["sample_id"])
        print(f"[experiment {experiment_id}] {len(samples_df)} samples, scoring: {scoring_method}")

        # 1. Score
        matrix, feature_ids = build_activation_matrix(activations_s3_uri, sample_ids, aggregation)
        print(f"  Matrix: {matrix.shape[0]}x{matrix.shape[1]} ({matrix.nnz:,} nnz)")

        scores_df = score_all_features(matrix, feature_ids, target, scoring_method)
        top_features = scores_df.head(top_k_features).copy()
        top_features["rank"] = range(1, len(top_features) + 1)
        print(f"  1. Scored {len(feature_ids)} features")

        # 2. Examples
        top_ids = top_features["feature_id"].tolist()
        examples_df = fetch_feature_examples(activations_s3_uri, top_ids, n_examples)
        print(f"  2. Fetched {len(examples_df)} examples")

        # 3. Auto-interp
        explanations = await explain_features_async(examples_df)
        top_features["explanation"] = top_features["feature_id"].map(explanations).fillna("")
        labeled = sum(1 for v in explanations.values() if v)
        print(f"  3. Labeled {labeled}/{len(top_ids)} features")

        # 4. Summary
        summary = await summarize_experiment_async(top_features, target_column, scoring_method)
        print(f"  4. Summary: {len(summary)} chars")

        # 5. Write to DB
        for _, row in top_features.iterrows():
            await pool.execute(
                """INSERT INTO experiment_features
                   (experiment_id, feature_id, score, p_value, rank, n_samples, explanation)
                   VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                experiment_id, int(row["feature_id"]), float(row["score"]),
                float(row["p_value"]), int(row["rank"]), int(row["n_samples"]),
                row.get("explanation", ""),
            )

        for _, row in examples_df.iterrows():
            await pool.execute(
                """INSERT INTO experiment_feature_examples
                   (experiment_id, feature_id, sample_id, tokens, "values")
                   VALUES ($1, $2, $3, $4, $5)""",
                experiment_id, int(row["feature_id"]), str(row["sample_id"]),
                list(row["tokens"]), [float(v) for v in row["values"]],
            )

        await pool.execute(
            "UPDATE experiments SET status = 'completed', summary = $2 WHERE id = $1",
            experiment_id, summary,
        )
        print(f"  Done: experiment {experiment_id}")

    except Exception as e:
        print(f"[experiment {experiment_id}] FAILED: {e}")
        await pool.execute(
            "UPDATE experiments SET status = 'failed', error = $2 WHERE id = $1",
            experiment_id, str(e),
        )
