"""Experiment endpoints: create, status, features, examples."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from gutenberg_server.auth.middleware import optional_api_key
from gutenberg_server.config import settings
from gutenberg_server.db.connection import get_pool
from gutenberg_server.services import service

router = APIRouter(prefix="/v1", tags=["experiments"])


class CreateExperimentRequest(BaseModel):
    job_id: uuid.UUID
    name: str | None = None
    description: str | None = None
    target_column: str
    target_column_type: str = "binary"
    positive_value: str | None = None
    scoring_method: str = "auroc"
    activation_aggregation: str = "max"


@router.post("/experiments", status_code=202)
async def create_experiment(
    req: CreateExperimentRequest,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    pool = await get_pool()

    job = await pool.fetchrow(
        "SELECT * FROM jobs WHERE id = $1 AND customer_id = $2",
        req.job_id, user_id,
    )
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job is {job['status']}, not completed")
    if not job["activations_path"]:
        raise HTTPException(status_code=400, detail="Job has no activations output")

    dataset = await pool.fetchrow(
        "SELECT s3_key FROM datasets WHERE id = $1", job["dataset_id"]
    )
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Deduct credits before dispatching
    from gutenberg_server.billing.credits import require_credits
    from gutenberg_server.billing.costs import estimate_experiment_cost
    await require_credits(user_id, estimate_experiment_cost(), f"Experiment: {req.name or 'untitled'}")

    exp = await pool.fetchrow(
        """INSERT INTO experiments
           (customer_id, job_id, dataset_id, name, description,
            target_column, target_column_type, positive_value,
            activation_aggregation, scoring_method)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
           RETURNING id""",
        user_id, req.job_id, job["dataset_id"],
        req.name, req.description,
        req.target_column, req.target_column_type, req.positive_value,
        req.activation_aggregation, req.scoring_method,
    )

    experiment_id = exp["id"]
    bucket = settings.s3_bucket
    activations_uri = f"s3://{bucket}/{job['activations_path']}"
    samples_uri = f"s3://{bucket}/{dataset['s3_key']}"

    from gutenberg_server.engine.modal_client import submit_experiment

    try:
        await submit_experiment(
            experiment_id=str(experiment_id),
            activations_s3_uri=activations_uri,
            samples_s3_uri=samples_uri,
            target_column=req.target_column,
            target_column_type=req.target_column_type,
            positive_value=req.positive_value,
            scoring_method=req.scoring_method,
            aggregation=req.activation_aggregation,
            top_k_features=100,
            n_examples=5,
        )
    except Exception as e:
        pool = await get_pool()
        await pool.execute(
            "UPDATE experiments SET status = 'failed', error = $2 WHERE id = $1",
            experiment_id, f"Failed to dispatch to Modal: {e}",
        )
        raise HTTPException(status_code=503, detail=f"Failed to dispatch experiment: {e}")

    return {"experiment_id": str(experiment_id), "status": "pending"}


@router.get("/experiments")
async def list_experiments(
    user_id: uuid.UUID | None = Depends(optional_api_key),
    dataset_id: uuid.UUID | None = None,
):
    pool = await get_pool()
    if user_id:
        if dataset_id:
            rows = await pool.fetch(
                "SELECT * FROM experiments WHERE customer_id = $1 AND dataset_id = $2 ORDER BY created_at DESC",
                user_id, dataset_id,
            )
        else:
            rows = await pool.fetch(
                "SELECT * FROM experiments WHERE customer_id = $1 ORDER BY created_at DESC",
                user_id,
            )
    elif dataset_id:
        # Anonymous: only show experiments for public datasets
        rows = await pool.fetch(
            """SELECT e.* FROM experiments e
               JOIN access_control_entries ace ON ace.dataset_id = e.dataset_id
               WHERE e.dataset_id = $1 AND ace.is_public = true
               ORDER BY e.created_at DESC""",
            dataset_id,
        )
    else:
        raise HTTPException(status_code=401, detail="Authentication required")

    return {
        "experiments": [
            {
                "experiment_id": str(r["id"]),
                "name": r["name"],
                "status": r["status"],
                "target_column": r["target_column"],
                "scoring_method": r["scoring_method"],
                "summary": r["summary"],
                "created_at": r["created_at"].isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/experiments/{experiment_id}")
async def get_experiment(
    experiment_id: uuid.UUID,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if user_id:
        pool = await get_pool()
        row = await pool.fetchrow(
            "SELECT * FROM experiments WHERE id = $1 AND customer_id = $2",
            experiment_id, user_id,
        )
    else:
        row = await service.get_experiment_if_public(experiment_id)

    if not row:
        raise HTTPException(status_code=404, detail="Experiment not found")

    r = row if isinstance(row, dict) else dict(row)
    return {
        "experiment_id": str(r["id"]),
        "name": r["name"],
        "description": r["description"],
        "status": r["status"],
        "error": r["error"],
        "target_column": r["target_column"],
        "target_column_type": r["target_column_type"],
        "scoring_method": r["scoring_method"],
        "activation_aggregation": r["activation_aggregation"],
        "summary": r["summary"],
        "created_at": r["created_at"].isoformat(),
        "permission": "owner" if user_id else "viewer",
    }


@router.get("/experiments/{experiment_id}/features")
async def get_experiment_features(
    experiment_id: uuid.UUID,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if user_id:
        pool = await get_pool()
        exp = await pool.fetchrow(
            "SELECT id FROM experiments WHERE id = $1 AND customer_id = $2",
            experiment_id, user_id,
        )
    else:
        exp = await service.get_experiment_if_public(experiment_id)

    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")

    features = await service.get_experiment_features(experiment_id)
    return {"features": features}


@router.get("/experiments/{experiment_id}/features/{feature_id}/examples")
async def get_feature_examples(
    experiment_id: uuid.UUID,
    feature_id: int,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if user_id:
        pool = await get_pool()
        exp = await pool.fetchrow(
            "SELECT id FROM experiments WHERE id = $1 AND customer_id = $2",
            experiment_id, user_id,
        )
    else:
        exp = await service.get_experiment_if_public(experiment_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Experiment not found")

    examples = await service.get_feature_examples(experiment_id, feature_id)
    return {
        "examples": [
            {
                "sample_id": r["sample_id"],
                "tokens": list(r["tokens"]),
                "values": list(r["values"]),
            }
            for r in examples
        ]
    }
