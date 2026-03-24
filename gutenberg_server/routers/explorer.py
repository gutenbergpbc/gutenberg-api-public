"""Explorer endpoints: browse samples and per-token activations from S3 parquets."""

from __future__ import annotations

import uuid

import duckdb
from fastapi import APIRouter, Depends, HTTPException

from gutenberg_server.auth.middleware import optional_api_key, require_api_key
from gutenberg_server.services import service
from gutenberg_server.config import settings
from gutenberg_server.db.connection import get_pool

router = APIRouter(prefix="/v1", tags=["explorer"])


def _duckdb_s3():
    conn = duckdb.connect()
    conn.execute(f"SET s3_region = '{settings.s3_region}'")
    conn.execute(f"SET s3_access_key_id = '{settings.aws_access_key_id}'")
    conn.execute(f"SET s3_secret_access_key = '{settings.aws_secret_access_key}'")
    return conn


async def _get_activations_path(job_id: uuid.UUID, user_id: uuid.UUID | None) -> str:
    if user_id:
        pool = await get_pool()
        row = await pool.fetchrow(
            "SELECT activations_path, status FROM jobs WHERE id = $1 AND customer_id = $2",
            job_id, user_id,
        )
    else:
        job = await service.get_job_if_public(job_id)
        row = job
    if not row:
        raise HTTPException(status_code=404, detail="Job not found")
    if row["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job is {row['status']}, not completed")
    if not row["activations_path"]:
        raise HTTPException(status_code=404, detail="No activations file")
    return f"s3://{settings.s3_bucket}/{row['activations_path']}"


@router.get("/jobs/{job_id}/samples")
async def list_samples(
    job_id: uuid.UUID,
    offset: int = 0,
    limit: int = 25,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    s3_path = await _get_activations_path(job_id, user_id)
    conn = _duckdb_s3()

    total_row = conn.execute(
        f"SELECT COUNT(DISTINCT sample_id) FROM read_parquet('{s3_path}')"
    ).fetchone()
    total = total_row[0] if total_row else 0

    rows = conn.execute(f"""
        WITH distinct_tokens AS (
            SELECT sample_id, token_pos, token_str,
                   ROW_NUMBER() OVER (
                       PARTITION BY sample_id, token_pos
                       ORDER BY value DESC
                   ) AS rn
            FROM read_parquet('{s3_path}')
        ),
        unique_tokens AS (
            SELECT sample_id, token_pos, token_str
            FROM distinct_tokens WHERE rn = 1
        )
        SELECT
            sample_id,
            COUNT(*) AS token_count,
            STRING_AGG(token_str, '' ORDER BY token_pos) AS text_preview
        FROM unique_tokens
        GROUP BY sample_id
        ORDER BY sample_id
        LIMIT {limit} OFFSET {offset}
    """).fetchall()

    samples = [
        {
            "sample_id": str(r[0]),
            "text_preview": r[2][:120].replace("\u2581", " ").strip() if r[2] else "",
            "token_count": r[1],
        }
        for r in rows
    ]
    return {"samples": samples, "total": total}


@router.get("/jobs/{job_id}/samples/{sample_id}/activations")
async def get_sample_activations(
    job_id: uuid.UUID,
    sample_id: str,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    s3_path = await _get_activations_path(job_id, user_id)
    conn = _duckdb_s3()

    rows = conn.execute(f"""
        SELECT token_pos, token_str, feature_id, value
        FROM read_parquet('{s3_path}')
        WHERE CAST(sample_id AS VARCHAR) = $1
        ORDER BY token_pos, value DESC
    """, [sample_id]).fetchall()

    activations = [
        {"token_pos": r[0], "token_str": r[1], "feature_id": r[2], "value": r[3]}
        for r in rows
    ]
    return {"sample_id": sample_id, "activations": activations}
