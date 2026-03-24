"""Credit check/deduct/add logic."""

from __future__ import annotations

import uuid

from fastapi import HTTPException

from gutenberg_server.db.connection import get_pool


async def require_credits(user_id: uuid.UUID, cost: int, description: str) -> None:
    """Check balance and deduct credits. Skips for internal users. Raises 402 if insufficient."""
    pool = await get_pool()
    user = await pool.fetchrow("SELECT is_internal FROM users WHERE id = $1", user_id)
    if user and user.get("is_internal"):
        return  # internal users skip billing

    from gutenberg_server.config import settings
    if not settings.gutenberg_cloud:
        return  # self-hosted mode, no billing

    balance = await get_balance(user_id)
    if balance < cost:
        raise HTTPException(
            status_code=402,
            detail=f"Insufficient credits. Need {cost}, have {balance}. Buy more at /v1/billing/checkout",
        )
    await deduct_credits(user_id, cost, description)


async def get_balance(user_id: uuid.UUID) -> int:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT credits_balance FROM users WHERE id = $1", user_id
    )
    return row["credits_balance"] if row else 0


async def check_balance(user_id: uuid.UUID, cost: int) -> bool:
    return (await get_balance(user_id)) >= cost


async def deduct_credits(user_id: uuid.UUID, cost: int, description: str) -> int:
    pool = await get_pool()
    row = await pool.fetchrow(
        """UPDATE users
           SET credits_balance = credits_balance - $2
           WHERE id = $1 AND credits_balance >= $2
           RETURNING credits_balance""",
        user_id, cost,
    )
    if row is None:
        raise ValueError("Insufficient credits")

    new_balance = row["credits_balance"]
    await pool.execute(
        """INSERT INTO credit_transactions (customer_id, amount, balance_after, description)
           VALUES ($1, $2, $3, $4)""",
        user_id, -cost, new_balance, description,
    )
    return new_balance


async def add_credits(user_id: uuid.UUID, amount: int, description: str) -> int:
    pool = await get_pool()
    row = await pool.fetchrow(
        """UPDATE users
           SET credits_balance = credits_balance + $2
           WHERE id = $1
           RETURNING credits_balance""",
        user_id, amount,
    )
    new_balance = row["credits_balance"]
    await pool.execute(
        """INSERT INTO credit_transactions (customer_id, amount, balance_after, description)
           VALUES ($1, $2, $3, $4)""",
        user_id, amount, new_balance, description,
    )
    return new_balance
