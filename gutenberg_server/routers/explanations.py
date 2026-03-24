"""Feature explanations from Neuronpedia (cached on S3 as parquet)."""

from __future__ import annotations

import duckdb
from fastapi import APIRouter, Query

from gutenberg_server.config import settings

router = APIRouter(prefix="/v1", tags=["explanations"])

BUCKET = "gutenbergdev"


def _to_neuronpedia_model_id(model_id: str) -> str:
    return model_id.split("/")[-1]


def _to_neuronpedia_sae_id(sae_id: str) -> str:
    parts = sae_id.split("_")
    layer = parts[1]
    width = parts[3]
    return f"{layer}-gemmascope-2-res-{width}"


def _get_explanations(model_id: str, sae_id: str, feature_indices: list[int]) -> dict[int, str]:
    if not feature_indices:
        return {}

    np_model = _to_neuronpedia_model_id(model_id)
    np_sae = _to_neuronpedia_sae_id(sae_id)
    parquet_path = f"s3://{BUCKET}/models/{np_model}/{np_sae}/explanations/neuronpedia.parquet"

    conn = duckdb.connect()
    conn.execute(f"SET s3_region = '{settings.s3_region}'")
    conn.execute(f"SET s3_access_key_id = '{settings.aws_access_key_id}'")
    conn.execute(f"SET s3_secret_access_key = '{settings.aws_secret_access_key}'")

    try:
        indices_sql = ",".join(str(i) for i in feature_indices)
        rows = conn.execute(
            f"SELECT feature_idx, description FROM read_parquet('{parquet_path}') "
            f"WHERE feature_idx IN ({indices_sql})"
        ).fetchall()
        return {row[0]: row[1] for row in rows}
    except Exception:
        return {}
    finally:
        conn.close()


@router.get("/explanations")
async def get_feature_explanations(
    model_id: str = Query(...),
    sae_id: str = Query(...),
    feature_indices: str = Query(..., description="Comma-separated feature indices"),
):
    indices = [int(x.strip()) for x in feature_indices.split(",") if x.strip()]
    descriptions = _get_explanations(model_id, sae_id, indices)
    return {"descriptions": descriptions}
