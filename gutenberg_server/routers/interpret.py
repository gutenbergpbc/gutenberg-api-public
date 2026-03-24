"""POST /v1/interpret — sync feature interpretation via LLM."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from gutenberg_server.auth.middleware import optional_api_key

router = APIRouter(prefix="/v1", tags=["interpret"])


class InterpretExample(BaseModel):
    tokens: list[str]
    activations: list[float]


class InterpretRequest(BaseModel):
    examples: list[InterpretExample] = Field(..., min_length=1, max_length=50)


class InterpretResponse(BaseModel):
    label: str
    explanation: str


@router.post("/interpret", response_model=InterpretResponse)
async def interpret(
    req: InterpretRequest,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    from gutenberg_server.billing.credits import require_credits
    from gutenberg_server.billing.costs import COST_INTERPRET
    await require_credits(user_id, COST_INTERPRET, "Interpret feature")

    for i, ex in enumerate(req.examples):
        if len(ex.tokens) != len(ex.activations):
            raise HTTPException(
                status_code=400,
                detail=f"Example {i}: tokens and activations must have the same length",
            )

    from gutenberg_server.engine.autointerp import interpret_feature

    try:
        result = await interpret_feature(
            examples=[ex.model_dump() for ex in req.examples],
        )
    except ValueError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM call failed: {e}")

    return InterpretResponse(label=result["label"], explanation=result["explanation"])
