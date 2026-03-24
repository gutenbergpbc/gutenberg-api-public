"""API key management: create, list, revoke."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from gutenberg_server.auth.keys import generate_api_key, hash_key, key_prefix
from gutenberg_server.auth.middleware import optional_api_key
from gutenberg_server.services import service

router = APIRouter(prefix="/v1/auth", tags=["auth"])


class CreateKeyRequest(BaseModel):
    name: str = "default"


class CreateKeyResponse(BaseModel):
    api_key: str
    key_id: str
    key_prefix: str
    name: str


@router.post("/keys", response_model=CreateKeyResponse)
async def create_key(
    req: CreateKeyRequest,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    raw_key = generate_api_key()
    row = await service.insert_api_key(
        user_id=user_id,
        key_hash=hash_key(raw_key),
        key_prefix=key_prefix(raw_key),
        name=req.name,
    )
    return CreateKeyResponse(
        api_key=raw_key,
        key_id=str(row["id"]),
        key_prefix=row["key_prefix"],
        name=row["name"],
    )


@router.get("/keys")
async def list_keys(user_id: uuid.UUID | None = Depends(optional_api_key)):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    keys = await service.list_api_keys(user_id)
    return {
        "keys": [
            {
                "key_id": str(k["id"]),
                "key_prefix": k["key_prefix"],
                "name": k["name"],
                "is_active": k["is_active"],
                "created_at": k["created_at"].isoformat(),
                "last_used_at": k["last_used_at"].isoformat() if k["last_used_at"] else None,
            }
            for k in keys
        ]
    }


@router.delete("/keys/{key_id}")
async def revoke_key(key_id: uuid.UUID, user_id: uuid.UUID | None = Depends(optional_api_key)):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    revoked = await service.revoke_api_key(key_id, user_id)
    if not revoked:
        raise HTTPException(status_code=404, detail="Key not found")
    return {"revoked": True}
