"""Async batch job management."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from gutenberg_server.auth.middleware import optional_api_key
from gutenberg_server.engine.registry import DEFAULT_MODEL, get_model_config
from gutenberg_server.services import service
from gutenberg_server.storage.s3 import generate_presigned_download_url

router = APIRouter(prefix="/v1", tags=["jobs"])


class CreateJobRequest(BaseModel):
    dataset_id: uuid.UUID
    model_id: str = DEFAULT_MODEL
    top_k: int = Field(default=100, ge=1, le=500)


@router.post("/jobs", status_code=202)
async def create_job(
    req: CreateJobRequest,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        config = get_model_config(req.model_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    dataset = await service.get_dataset(req.dataset_id, user_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Deduct credits before dispatching
    from gutenberg_server.billing.credits import require_credits
    from gutenberg_server.billing.costs import estimate_extraction_cost
    cost = estimate_extraction_cost(dataset.get("sample_count") or 100)
    await require_credits(user_id, cost, f"Extraction job: {dataset.get('name', 'unknown')}")

    job = await service.insert_job(
        user_id=user_id,
        dataset_id=req.dataset_id,
        model_id=req.model_id,
        sae_id=config.sae_id,
        top_k=req.top_k,
        rows_total=dataset.get("sample_count"),
    )

    from gutenberg_server.engine.modal_client import submit_batch

    output_s3_key = f"api/customers/{user_id}/jobs/{job['id']}/activations.parquet"

    try:
        await submit_batch(
            job_id=str(job["id"]),
            samples_s3_key=dataset["s3_key"],
            output_s3_key=output_s3_key,
            model_id=config.model_id,
            sae_release=config.sae_release,
            sae_id=config.sae_id,
            top_k=req.top_k,
        )
    except RuntimeError as e:
        await service.update_job_status(job["id"], "failed", error=str(e))
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        await service.update_job_status(job["id"], "failed", error=str(e))
        raise HTTPException(status_code=502, detail=f"Failed to dispatch GPU job: {e}")

    return {"job_id": str(job["id"]), "status": "pending"}


@router.get("/jobs")
async def list_jobs(user_id: uuid.UUID | None = Depends(optional_api_key)):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    jobs = await service.list_jobs(user_id)
    return {
        "jobs": [
            {
                "job_id": str(j["id"]),
                "dataset_id": str(j["dataset_id"]) if j["dataset_id"] else None,
                "model_id": j["model_id"],
                "sae_id": j["sae_id"],
                "status": j["status"],
                "rows_total": j["rows_total"],
                "rows_processed": j["rows_processed"],
                "created_at": j["created_at"].isoformat(),
                "completed_at": j["completed_at"].isoformat() if j["completed_at"] else None,
            }
            for j in jobs
        ]
    }


@router.get("/jobs/{job_id}")
async def get_job(job_id: uuid.UUID, user_id: uuid.UUID | None = Depends(optional_api_key)):
    if user_id:
        job = await service.get_job(job_id, user_id)
    else:
        job = await service.get_job_if_public(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": str(job["id"]),
        "status": job["status"],
        "model_id": job["model_id"],
        "sae_id": job["sae_id"],
        "error": job["error"],
        "progress": {
            "rows_processed": job["rows_processed"],
            "rows_total": job["rows_total"],
        },
        "created_at": job["created_at"].isoformat(),
        "completed_at": job["completed_at"].isoformat() if job["completed_at"] else None,
    }


@router.get("/jobs/{job_id}/result")
async def get_job_result(job_id: uuid.UUID, user_id: uuid.UUID | None = Depends(optional_api_key)):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    job = await service.get_job(job_id, user_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job is {job['status']}, not completed")
    if not job["activations_path"]:
        raise HTTPException(status_code=404, detail="No output file available")

    download_url = generate_presigned_download_url(job["activations_path"])
    return {
        "download_url": download_url,
        "expires_in": 900,
        "format": "parquet",
    }
