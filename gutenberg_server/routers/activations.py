"""POST /v1/activations — sync SAE activation extraction via Modal."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from gutenberg_server.auth.middleware import optional_api_key
from gutenberg_server.engine.registry import DEFAULT_MODEL, get_model_config

router = APIRouter(prefix="/v1", tags=["activations"])


class ActivateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=100_000)
    model_id: str = DEFAULT_MODEL
    top_k: int = Field(default=50, ge=1, le=500)


class FeatureActivation(BaseModel):
    id: int
    value: float


class TokenActivations(BaseModel):
    pos: int
    token: str
    features: list[FeatureActivation]


class ActivateResponse(BaseModel):
    tokens: list[TokenActivations]
    model_id: str
    sae_id: str
    token_count: int


@router.post("/activations", response_model=ActivateResponse)
async def activate(
    req: ActivateRequest,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    from gutenberg_server.billing.credits import require_credits
    from gutenberg_server.billing.costs import COST_SYNC_ACTIVATION
    await require_credits(user_id, COST_SYNC_ACTIVATION, "Sync activation")

    try:
        config = get_model_config(req.model_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    from gutenberg_server.engine.modal_client import activate as modal_activate

    try:
        raw_tokens = await modal_activate(
            text=req.text,
            model_id=config.model_id,
            sae_release=config.sae_release,
            sae_id=config.sae_id,
            top_k=req.top_k,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"GPU compute error: {e}")

    tokens = [
        TokenActivations(
            pos=t["pos"],
            token=t["token"],
            features=[FeatureActivation(id=f["id"], value=f["value"]) for f in t["features"]],
        )
        for t in raw_tokens
    ]

    return ActivateResponse(
        tokens=tokens,
        model_id=config.model_id,
        sae_id=config.sae_id,
        token_count=len(tokens),
    )
