"""Billing endpoints: balance, checkout, webhook, history."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from gutenberg_server.auth.middleware import optional_api_key
from gutenberg_server.billing.credits import add_credits, get_balance
from gutenberg_server.config import settings
from gutenberg_server.db.connection import get_pool

try:
    from gutenberg_server.billing.costs import CREDIT_PACKS
except ImportError:
    CREDIT_PACKS = []

router = APIRouter(prefix="/v1", tags=["billing"])


@router.get("/balance")
async def balance(user_id: uuid.UUID | None = Depends(optional_api_key)):
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    credits = await get_balance(user_id)
    return {"credits_balance": credits, "user_id": str(user_id)}


@router.get("/billing/packs")
async def list_packs():
    """List available credit packs."""
    return {"packs": CREDIT_PACKS}


class CheckoutRequest(BaseModel):
    pack_id: str


@router.post("/billing/checkout")
async def create_checkout(
    req: CheckoutRequest,
    user_id: uuid.UUID | None = Depends(optional_api_key),
):
    """Create a Stripe Checkout session. Returns checkout URL."""
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    if not settings.gutenberg_cloud:
        raise HTTPException(status_code=404, detail="Billing not available in self-hosted mode")

    pool = await get_pool()
    user = await pool.fetchrow("SELECT email FROM users WHERE id = $1", user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    from gutenberg_server.billing.stripe import create_checkout_session

    try:
        url = create_checkout_session(
            user_id=user_id,
            user_email=user["email"],
            pack_id=req.pack_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Stripe error: {e}")

    return {"checkout_url": url}


@router.post("/billing/webhook")
async def stripe_webhook(request: Request):
    """Handle Stripe webhook events (checkout.session.completed → add credits)."""
    if not settings.gutenberg_cloud:
        raise HTTPException(status_code=404, detail="Not available")

    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")

    from gutenberg_server.billing.stripe import verify_webhook

    try:
        event = verify_webhook(payload, sig)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Webhook verification failed: {e}")

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        metadata = session.get("metadata", {})
        user_id_str = metadata.get("user_id")
        credits_str = metadata.get("credits")

        if user_id_str and credits_str:
            user_id = uuid.UUID(user_id_str)
            credits = int(credits_str)
            pack_id = metadata.get("pack_id", "unknown")

            await add_credits(
                user_id=user_id,
                amount=credits,
                description=f"Stripe purchase: {pack_id} ({credits} credits)",
            )

    return {"ok": True}


@router.get("/billing/history")
async def transaction_history(
    user_id: uuid.UUID | None = Depends(optional_api_key),
    limit: int = 50,
):
    """Get credit transaction history."""
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")

    pool = await get_pool()
    rows = await pool.fetch(
        """SELECT amount, balance_after, description, created_at
           FROM credit_transactions
           WHERE customer_id = $1
           ORDER BY created_at DESC
           LIMIT $2""",
        user_id, limit,
    )

    return {
        "transactions": [
            {
                "amount": r["amount"],
                "balance_after": r["balance_after"],
                "description": r["description"],
                "created_at": r["created_at"].isoformat(),
            }
            for r in rows
        ]
    }
