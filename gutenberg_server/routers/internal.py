"""Internal endpoints for Modal callbacks. Not exposed to customers."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from gutenberg_server.config import settings
from gutenberg_server.services import service

router = APIRouter(prefix="/internal", tags=["internal"])


class JobStatusUpdate(BaseModel):
    status: str
    error: str | None = None
    activations_path: str | None = None
    rows_processed: int | None = None


@router.patch("/jobs/{job_id}")
async def update_job_status(
    job_id: uuid.UUID,
    update: JobStatusUpdate,
    authorization: str = Header(...),
):
    token = authorization.removeprefix("Bearer ").strip()
    if token != settings.internal_webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid internal token")

    await service.update_job_status(
        job_id=job_id,
        status=update.status,
        error=update.error,
        activations_path=update.activations_path,
        rows_processed=update.rows_processed,
    )
    return {"ok": True}


class ExperimentFeaturePayload(BaseModel):
    feature_id: int
    score: float
    p_value: float
    rank: int
    n_samples: int
    explanation: str = ""


class ExperimentExamplePayload(BaseModel):
    feature_id: int
    sample_id: str
    tokens: list[str]
    values: list[float]


class ExperimentStatusUpdate(BaseModel):
    status: str  # running | completed | failed
    error: str | None = None
    summary: str | None = None
    features: list[ExperimentFeaturePayload] | None = None
    examples: list[ExperimentExamplePayload] | None = None


@router.patch("/experiments/{experiment_id}")
async def update_experiment_status(
    experiment_id: uuid.UUID,
    update: ExperimentStatusUpdate,
    authorization: str = Header(...),
):
    """Called by Modal worker to update experiment status and write results."""
    token = authorization.removeprefix("Bearer ").strip()
    if token != settings.internal_webhook_secret:
        raise HTTPException(status_code=401, detail="Invalid internal token")

    from gutenberg_server.db.connection import get_pool
    pool = await get_pool()

    # Write features if provided
    if update.features:
        for f in update.features:
            await pool.execute(
                """INSERT INTO experiment_features
                   (experiment_id, feature_id, score, p_value, rank, n_samples, explanation)
                   VALUES ($1, $2, $3, $4, $5, $6, $7)""",
                experiment_id, f.feature_id, f.score,
                f.p_value, f.rank, f.n_samples, f.explanation,
            )

    # Write examples if provided (may come in separate batched calls)
    if update.examples:
        for e in update.examples:
            await pool.execute(
                """INSERT INTO experiment_feature_examples
                   (experiment_id, feature_id, sample_id, tokens, "values")
                   VALUES ($1, $2, $3, $4, $5)""",
                experiment_id, e.feature_id, e.sample_id,
                e.tokens, e.values,
            )

    # Update status
    if update.status == "completed" and update.summary is not None:
        await pool.execute(
            "UPDATE experiments SET status = 'completed', summary = $2 WHERE id = $1",
            experiment_id, update.summary,
        )
    elif update.status == "failed":
        await pool.execute(
            "UPDATE experiments SET status = 'failed', error = $2 WHERE id = $1",
            experiment_id, update.error or "Unknown error",
        )
    elif update.status == "running":
        await pool.execute(
            "UPDATE experiments SET status = $2 WHERE id = $1",
            experiment_id, update.status,
        )

    return {"ok": True}
