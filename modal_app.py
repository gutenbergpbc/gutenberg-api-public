"""Modal app for Gutenberg API compute.

Deploy: modal deploy modal_app.py
Exposes a FastAPI endpoint that the API server calls via HTTP.

Endpoints:
  POST /activate    — sync single-text extraction (GPU)
  POST /batch       — async batch extraction (GPU, fires and forgets)
  POST /experiment  — async experiment scoring pipeline (CPU, fires and forgets)
"""

import modal
from pathlib import Path

from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel
from typing import Optional

app = modal.App("gutenberg-api")

CACHE_MOUNT_PATH = "/cache"
hf_cache_volume = modal.Volume.from_name("gutenberg-hf-cache", create_if_missing=True)

LOCAL_DIR = Path(__file__).parent

cpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "numpy",
        "scipy",
        "pandas",
        "duckdb",
        "pyarrow",
        "boto3",
        "httpx",
        "openai",
        "pydantic",
        "pydantic-settings",
        "asyncpg",
        "fastapi",
    )
    .add_local_dir(str(LOCAL_DIR), "/app")
)

gpu_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "torch",
        "transformers",
        "sae-lens>=6.28.0",
        "accelerate",
        "pyarrow",
        "boto3",
        "httpx",
        "fastapi",
        "pydantic",
    )
    .add_local_dir(str(LOCAL_DIR), "/app")
)


def _setup_cache():
    """Set HF/SAE cache dirs to persistent volume."""
    import os
    os.environ["HF_HOME"] = f"{CACHE_MOUNT_PATH}/huggingface"
    os.environ["TRANSFORMERS_CACHE"] = f"{CACHE_MOUNT_PATH}/huggingface"
    os.environ["SAE_LENS_CACHE"] = f"{CACHE_MOUNT_PATH}/sae_lens"


# ── Request/Response models ───────────────────────────────────────────────

class ActivateRequest(BaseModel):
    text: str
    model_id: str
    sae_release: str
    sae_id: str
    top_k: int = 50


class BatchRequest(BaseModel):
    job_id: str
    samples_s3_key: str
    output_s3_key: str
    model_id: str
    sae_release: str
    sae_id: str
    top_k: int = 100
    api_base_url: str = ""
    webhook_secret: str = ""


class ExperimentRequest(BaseModel):
    experiment_id: str
    activations_s3_uri: str
    samples_s3_uri: str
    target_column: str
    target_column_type: str = "binary"
    positive_value: Optional[str] = None
    scoring_method: str = "auroc"
    aggregation: str = "max"
    top_k_features: int = 100
    n_examples: int = 5
    api_base_url: str = ""
    webhook_secret: str = ""
    openrouter_api_key: str = ""
    s3_region: str = "us-west-1"


# ── FastAPI web app (served by Modal) ─────────────────────────────────────

web_app = FastAPI()


def _check_auth(authorization: Optional[str]) -> None:
    import os
    expected = os.environ.get("GUTENBERG_MODAL_SECRET", "")
    if not expected:
        return  # no auth configured, allow (dev mode)
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization")
    if authorization.removeprefix("Bearer ") != expected:
        raise HTTPException(status_code=401, detail="Invalid token")


@web_app.post("/activate")
async def activate_endpoint(
    req: ActivateRequest,
    authorization: Optional[str] = Header(None),
):
    _check_auth(authorization)
    result = _run_activate.remote(
        text=req.text,
        model_id=req.model_id,
        sae_release=req.sae_release,
        sae_id=req.sae_id,
        top_k=req.top_k,
    )
    return {"tokens": result}


@web_app.post("/batch")
async def batch_endpoint(
    req: BatchRequest,
    authorization: Optional[str] = Header(None),
):
    _check_auth(authorization)
    _run_batch.spawn(
        job_id=req.job_id,
        samples_s3_key=req.samples_s3_key,
        output_s3_key=req.output_s3_key,
        model_id=req.model_id,
        sae_release=req.sae_release,
        sae_id=req.sae_id,
        top_k=req.top_k,
        api_base_url=req.api_base_url,
        webhook_secret=req.webhook_secret,
    )
    return {"status": "started", "job_id": req.job_id}


@web_app.post("/experiment")
async def experiment_endpoint(
    req: ExperimentRequest,
    authorization: Optional[str] = Header(None),
):
    _check_auth(authorization)
    _run_experiment.spawn(
        experiment_id=req.experiment_id,
        activations_s3_uri=req.activations_s3_uri,
        samples_s3_uri=req.samples_s3_uri,
        target_column=req.target_column,
        target_column_type=req.target_column_type,
        positive_value=req.positive_value,
        scoring_method=req.scoring_method,
        aggregation=req.aggregation,
        top_k_features=req.top_k_features,
        n_examples=req.n_examples,
        api_base_url=req.api_base_url,
        webhook_secret=req.webhook_secret,
        openrouter_api_key=req.openrouter_api_key,
        s3_region=req.s3_region,
    )
    return {"status": "started", "experiment_id": req.experiment_id}


@app.function(
    image=gpu_image,
    secrets=[modal.Secret.from_name("gutenberg-api")],
)
@modal.asgi_app()
def fastapi_app():
    return web_app


# ── GPU functions ─────────────────────────────────────────────────────────

@app.function(
    gpu="A100-40GB",
    timeout=300,
    image=gpu_image,
    secrets=[modal.Secret.from_name("huggingface-gutenberg")],
    volumes={CACHE_MOUNT_PATH: hf_cache_volume},
    min_containers=1,
)
def _run_activate(
    text: str,
    model_id: str,
    sae_release: str,
    sae_id: str,
    top_k: int = 50,
) -> list[dict]:
    import sys
    sys.path.insert(0, "/app")
    _setup_cache()

    from gutenberg_server.engine.extract import extract_features_for_text, load_model_and_sae

    model, tokenizer, sae, hook_layer = load_model_and_sae(
        model_id=model_id, sae_release=sae_release, sae_id=sae_id,
    )
    return extract_features_for_text(
        text=text, model=model, tokenizer=tokenizer,
        sae=sae, hook_layer=hook_layer, top_k=top_k,
    )


@app.function(
    gpu="A100-40GB",
    timeout=7200,
    image=gpu_image,
    secrets=[
        modal.Secret.from_name("aws-s3"),
        modal.Secret.from_name("huggingface-gutenberg"),
        modal.Secret.from_name("gutenberg-api"),
    ],
    volumes={CACHE_MOUNT_PATH: hf_cache_volume},
)
def _run_batch(
    job_id: str,
    samples_s3_key: str,
    output_s3_key: str,
    model_id: str,
    sae_release: str,
    sae_id: str,
    top_k: int = 100,
    api_base_url: str = "",
    webhook_secret: str = "",
):
    import os
    import sys
    import time
    sys.path.insert(0, "/app")
    _setup_cache()

    from gutenberg_server.engine.extract import extract_features_for_sample, load_model_and_sae
    from gutenberg_server.engine.schema import write_activations_parquet

    start_time = time.time()
    _notify(api_base_url, webhook_secret, job_id, "running")

    try:
        import boto3
        import pyarrow.parquet as pq

        s3 = boto3.client("s3")
        bucket = os.environ.get("S3_BUCKET", "gutenbergdev")
        local_samples = "/tmp/samples.parquet"
        print(f"Downloading s3://{bucket}/{samples_s3_key}...")
        s3.download_file(bucket, samples_s3_key, local_samples)

        table = pq.read_table(local_samples)
        samples_df = table.to_pandas()
        print(f"  {len(samples_df)} samples loaded")

        model, tokenizer, sae, hook_layer = load_model_and_sae(
            model_id=model_id, sae_release=sae_release, sae_id=sae_id,
        )

        all_activations = []
        for idx, row in samples_df.iterrows():
            token_ids = tokenizer(row["text"], add_special_tokens=False)["input_ids"]
            print(f"  Sample {idx}: {row['sample_id']} ({len(token_ids)} tokens)")

            acts = extract_features_for_sample(
                token_ids=token_ids,
                sample_id=row["sample_id"],
                model=model, tokenizer=tokenizer, sae=sae, hook_layer=hook_layer,
                top_k=top_k, sae_id=sae_id, model_id=model_id,
                activation_run_id=job_id,
            )
            all_activations.extend(acts)

            if (idx + 1) % 10 == 0:
                _notify(api_base_url, webhook_secret, job_id, "running",
                        rows_processed=idx + 1)

        local_output = "/tmp/activations.parquet"
        write_activations_parquet(all_activations, local_output)

        print(f"Uploading to s3://{bucket}/{output_s3_key}...")
        s3.upload_file(local_output, bucket, output_s3_key)

        duration = round(time.time() - start_time, 1)
        print(f"Done: {len(samples_df)} samples, {len(all_activations)} activations, {duration}s")

        _notify(api_base_url, webhook_secret, job_id, "completed",
                activations_path=output_s3_key, rows_processed=len(samples_df))

    except Exception as e:
        print(f"Batch extraction failed: {e}")
        _notify(api_base_url, webhook_secret, job_id, "failed", error=str(e))
        raise


# ── CPU function: experiment scoring pipeline ─────────────────────────────

@app.function(
    cpu=4,
    memory=32768,
    timeout=7200,
    image=cpu_image,
    secrets=[
        modal.Secret.from_name("aws-s3"),
        modal.Secret.from_name("gutenberg-api"),
    ],
)
def _run_experiment(
    experiment_id: str,
    activations_s3_uri: str,
    samples_s3_uri: str,
    target_column: str,
    target_column_type: str = "binary",
    positive_value: str | None = None,
    scoring_method: str = "auroc",
    aggregation: str = "max",
    top_k_features: int = 100,
    n_examples: int = 5,
    api_base_url: str = "",
    webhook_secret: str = "",
    openrouter_api_key: str = "",
    s3_region: str = "us-west-1",
):
    import asyncio
    import json
    import os
    import sys
    import time

    sys.path.insert(0, "/app")

    # Patch config.settings with env vars from Modal Secrets BEFORE importing
    # gutenberg_server modules. The _duckdb_s3() helper in experiments.py reads
    # from config.settings, and pydantic-settings won't find them without a .env file.
    from gutenberg_server import config
    config.settings.aws_access_key_id = os.environ.get("AWS_ACCESS_KEY_ID", "")
    config.settings.aws_secret_access_key = os.environ.get("AWS_SECRET_ACCESS_KEY", "")
    config.settings.s3_region = s3_region
    config.settings.s3_bucket = os.environ.get("S3_BUCKET", "gutenbergdev")
    if openrouter_api_key:
        config.settings.openrouter_api_key = openrouter_api_key

    import numpy as np
    import pandas as pd

    start_time = time.time()
    _notify_experiment(api_base_url, webhook_secret, experiment_id, "running")

    try:
        from gutenberg_server.engine.experiments import (
            build_activation_matrix,
            explain_features_async,
            fetch_feature_examples,
            score_all_features,
            summarize_experiment_async,
            _duckdb_s3,
        )

        # 0. Load samples
        conn = _duckdb_s3()
        samples_df = conn.execute(f"""
            SELECT sample_id, "{target_column}" as target
            FROM read_parquet('{samples_s3_uri}')
        """).fetchdf()

        # Parse target
        raw_target = samples_df["target"]
        if target_column_type == "binary":
            if positive_value:
                try:
                    pv = float(positive_value)
                    target = (raw_target.astype(float) == pv).values.astype(float)
                except (ValueError, TypeError):
                    target = (raw_target.astype(str) == positive_value).values.astype(float)
            else:
                if raw_target.dtype in ("bool", "boolean"):
                    target = raw_target.astype(float).values
                else:
                    try:
                        target = (raw_target.astype(float) > 0).astype(float).values
                    except (ValueError, TypeError):
                        target = raw_target.astype(bool).astype(float).values
        else:
            target = raw_target.astype(float).values

        sample_ids = np.array(samples_df["sample_id"])
        n_positive = int(target.sum())
        print(f"[experiment {experiment_id}] {len(samples_df)} samples, "
              f"{n_positive} positive ({n_positive/len(target)*100:.0f}%), "
              f"scoring: {scoring_method}")

        # 1. Build activation matrix + score
        matrix, feature_ids = build_activation_matrix(activations_s3_uri, sample_ids, aggregation)
        print(f"  Matrix: {matrix.shape[0]}x{matrix.shape[1]} ({matrix.nnz:,} nnz)")

        scores_df = score_all_features(matrix, feature_ids, target, scoring_method)
        top_features = scores_df.head(top_k_features).copy()
        top_features["rank"] = range(1, len(top_features) + 1)
        print(f"  1. Scored {len(feature_ids)} features")

        # 2. Fetch examples
        top_ids = top_features["feature_id"].tolist()
        examples_df = fetch_feature_examples(activations_s3_uri, top_ids, n_examples)
        print(f"  2. Fetched {len(examples_df)} examples")

        # 3. Auto-interp (async LLM calls)
        explanations = asyncio.run(explain_features_async(examples_df))
        top_features["explanation"] = top_features["feature_id"].map(explanations).fillna("")
        labeled = sum(1 for v in explanations.values() if v)
        print(f"  3. Labeled {labeled}/{len(top_ids)} features")

        # 4. Summary
        summary = asyncio.run(summarize_experiment_async(top_features, target_column, scoring_method))
        print(f"  4. Summary: {len(summary)} chars")

        # 5. Send results back via webhook
        features_payload = [
            {
                "feature_id": int(row["feature_id"]),
                "score": float(row["score"]),
                "p_value": float(row["p_value"]),
                "rank": int(row["rank"]),
                "n_samples": int(row["n_samples"]),
                "explanation": row.get("explanation", ""),
            }
            for _, row in top_features.iterrows()
        ]

        examples_payload = [
            {
                "feature_id": int(row["feature_id"]),
                "sample_id": str(row["sample_id"]),
                "tokens": list(row["tokens"]),
                "values": [float(v) for v in row["values"]],
            }
            for _, row in examples_df.iterrows()
        ]

        duration = round(time.time() - start_time, 1)
        print(f"  Done in {duration}s. Sending results via webhook...")

        # Send features first (small payload), then examples in batches
        _notify_experiment(
            api_base_url, webhook_secret, experiment_id, "completed",
            features=features_payload,
            summary=summary,
        )
        print(f"  Features webhook sent ({len(features_payload)} features)")

        # Send examples in batches of 50 to avoid large payloads
        BATCH_SIZE = 50
        for i in range(0, len(examples_payload), BATCH_SIZE):
            batch = examples_payload[i:i + BATCH_SIZE]
            _notify_experiment(
                api_base_url, webhook_secret, experiment_id, "completed",
                examples=batch,
            )
        print(f"  Examples webhook sent ({len(examples_payload)} examples)")

    except Exception as e:
        print(f"[experiment {experiment_id}] FAILED: {e}")
        import traceback
        traceback.print_exc()
        _notify_experiment(api_base_url, webhook_secret, experiment_id, "failed", error=str(e))
        raise


def _notify_experiment(
    api_base_url: str,
    webhook_secret: str,
    experiment_id: str,
    status: str,
    error: str | None = None,
    features: list | None = None,
    examples: list | None = None,
    summary: str | None = None,
):
    if not api_base_url:
        print(f"No API_BASE_URL, skipping experiment status update: {status}")
        return

    import httpx

    payload: dict = {"status": status}
    if error:
        payload["error"] = error
    if features is not None:
        payload["features"] = features
    if examples is not None:
        payload["examples"] = examples
    if summary is not None:
        payload["summary"] = summary

    try:
        httpx.patch(
            f"{api_base_url}/internal/experiments/{experiment_id}",
            json=payload,
            headers={"Authorization": f"Bearer {webhook_secret}"},
            timeout=30,
        )
    except Exception as e:
        print(f"Failed to notify API: {e}")


def _notify(
    api_base_url: str,
    webhook_secret: str,
    job_id: str,
    status: str,
    error: str | None = None,
    activations_path: str | None = None,
    rows_processed: int | None = None,
):
    if not api_base_url:
        print(f"No API_BASE_URL, skipping status update: {status}")
        return

    import httpx

    payload = {"status": status}
    if error:
        payload["error"] = error
    if activations_path:
        payload["activations_path"] = activations_path
    if rows_processed is not None:
        payload["rows_processed"] = rows_processed

    try:
        httpx.patch(
            f"{api_base_url}/internal/jobs/{job_id}",
            json=payload,
            headers={"Authorization": f"Bearer {webhook_secret}"},
            timeout=10,
        )
    except Exception as e:
        print(f"Failed to notify API: {e}")
