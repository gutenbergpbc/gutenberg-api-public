"""Dataset upload, listing, and sharing."""

from __future__ import annotations

import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from gutenberg_server.auth.middleware import optional_api_key, require_api_key
from gutenberg_server.config import settings
from gutenberg_server.services import service
from gutenberg_server.storage.s3 import generate_presigned_upload_url, head_object

router = APIRouter(prefix="/v1", tags=["datasets"])


class UploadRequest(BaseModel):
    filename: str


class UploadResponse(BaseModel):
    dataset_id: str
    upload_url: str
    s3_key: str
    expires_in: int = 3600


@router.post("/datasets", response_model=UploadResponse)
async def create_dataset(
    req: UploadRequest,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    dataset_id = str(uuid.uuid4())
    s3_key = f"api/customers/{user_id}/datasets/{dataset_id}/{req.filename}"

    await service.insert_dataset(
        user_id=user_id,
        name=req.filename,
        s3_key=s3_key,
        dataset_id=uuid.UUID(dataset_id),
    )

    upload_url = generate_presigned_upload_url(
        customer_id=str(user_id),
        dataset_id=dataset_id,
        filename=req.filename,
    )

    return UploadResponse(
        dataset_id=dataset_id,
        upload_url=upload_url,
        s3_key=s3_key,
    )


@router.post("/datasets/{dataset_id}/confirm")
async def confirm_upload(
    dataset_id: uuid.UUID,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    dataset = await service.get_dataset(dataset_id, user_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")

    meta = head_object(dataset["s3_key"])
    if meta is None:
        raise HTTPException(status_code=400, detail="File not found in S3. Upload may not have completed.")

    size_bytes = meta.get("ContentLength", 0)

    from gutenberg_server.db.connection import get_pool
    pool = await get_pool()
    await pool.execute(
        "UPDATE datasets SET size_bytes = $1 WHERE id = $2",
        size_bytes, dataset_id,
    )

    return {
        "dataset_id": str(dataset_id),
        "size_bytes": size_bytes,
        "confirmed": True,
    }


@router.get("/datasets/{dataset_id}")
async def get_dataset_detail(
    dataset_id: uuid.UUID,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    """Get dataset detail. Accessible by owner (with API key) or anyone (if public)."""
    if user_id:
        dataset = await service.get_dataset(dataset_id, user_id)
        permission = "owner"
    else:
        dataset = await service.get_dataset_if_public(dataset_id)
        permission = "viewer"
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")

    is_public = await service.is_dataset_public(dataset_id)
    jobs = await service.list_jobs_for_dataset(dataset_id)
    experiments = await service.list_experiments_for_dataset(dataset_id)

    return {
        "dataset_id": str(dataset["id"]),
        "name": dataset["name"],
        "sample_count": dataset["sample_count"],
        "size_bytes": dataset["size_bytes"],
        "created_at": dataset["created_at"].isoformat(),
        "is_public": is_public,
        "permission": permission,
        "jobs": [
            {
                "job_id": str(j["id"]),
                "model_id": j["model_id"],
                "sae_id": j["sae_id"],
                "status": j["status"],
                "rows_total": j["rows_total"],
                "rows_processed": j["rows_processed"],
                "created_at": j["created_at"].isoformat(),
                "completed_at": j["completed_at"].isoformat() if j.get("completed_at") else None,
            }
            for j in jobs
        ],
        "experiments": [
            {
                "experiment_id": str(e["id"]),
                "name": e["name"],
                "status": e["status"],
                "target_column": e["target_column"],
                "scoring_method": e["scoring_method"],
                "summary": e["summary"],
                "created_at": e["created_at"].isoformat(),
            }
            for e in experiments
        ],
    }


@router.get("/datasets/{dataset_id}/columns")
async def get_dataset_columns(
    dataset_id: uuid.UUID,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    import duckdb

    if user_id:
        dataset = await service.get_dataset(dataset_id, user_id)
    else:
        dataset = await service.get_dataset_if_public(dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")

    s3_uri = f"s3://{settings.s3_bucket}/{dataset['s3_key']}"
    conn = duckdb.connect()
    conn.execute(f"SET s3_region = '{settings.s3_region}'")
    conn.execute(f"SET s3_access_key_id = '{settings.aws_access_key_id}'")
    conn.execute(f"SET s3_secret_access_key = '{settings.aws_secret_access_key}'")

    try:
        cols = conn.execute(f"SELECT column_name FROM (DESCRIBE SELECT * FROM read_parquet('{s3_uri}'))").fetchall()
        column_names = [r[0] for r in cols]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read dataset schema: {e}")
    finally:
        conn.close()

    return {"columns": column_names}


@router.get("/datasets")
async def list_datasets(user_id: uuid.UUID | None = Depends(optional_api_key)):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    datasets = await service.list_datasets(user_id)
    result = []
    for d in datasets:
        is_public = await service.is_dataset_public(d["id"])
        entry = {
            "dataset_id": str(d["id"]),
            "name": d["name"],
            "sample_count": d["sample_count"],
            "size_bytes": d["size_bytes"],
            "created_at": d["created_at"].isoformat(),
            "is_public": is_public,
        }
        if d.get("share_token"):
            entry["share_url"] = f"{settings.api_base_url}/v1/public/{d['share_token']}"
        result.append(entry)
    return {"datasets": result}


# ── Sharing ───────────────────────────────────────────────────────────────

@router.post("/datasets/{dataset_id}/share")
async def share_dataset(
    dataset_id: uuid.UUID,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    """Make a dataset publicly accessible via a share link."""
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    dataset = await service.get_dataset(dataset_id, user_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Generate share token if not already set
    share_token = dataset.get("share_token")
    if not share_token:
        share_token = secrets.token_urlsafe(9)  # 12 chars
        await service.set_dataset_share_token(dataset_id, share_token)

    # Create public ACL entry
    await service.create_public_acl(dataset_id)

    share_url = f"{settings.api_base_url}/v1/public/{share_token}"
    return {
        "dataset_id": str(dataset_id),
        "share_token": share_token,
        "share_url": share_url,
        "is_public": True,
    }


@router.delete("/datasets/{dataset_id}/share")
async def unshare_dataset(
    dataset_id: uuid.UUID,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    """Revoke public access to a dataset."""
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    dataset = await service.get_dataset(dataset_id, user_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")

    await service.remove_public_acl(dataset_id)
    await service.clear_dataset_share_token(dataset_id)

    return {"dataset_id": str(dataset_id), "is_public": False}
