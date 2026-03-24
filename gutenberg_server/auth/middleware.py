"""FastAPI auth dependencies: API key + session cookie (dual auth)."""

from __future__ import annotations

import asyncio
import uuid

from fastapi import Cookie, Header, HTTPException, Request

from gutenberg_server.auth.keys import hash_key
from gutenberg_server.services.service import get_api_key_by_hash, touch_api_key


async def _resolve_api_key(authorization: str | None) -> uuid.UUID | None:
    """Try to resolve user_id from API key header."""
    if not authorization:
        return None
    token = authorization.removeprefix("Bearer ").strip()
    if not token.startswith("gtn_"):
        return None
    key_hash_val = hash_key(token)
    row = await get_api_key_by_hash(key_hash_val)
    if row is None:
        return None
    asyncio.create_task(touch_api_key(key_hash_val))
    return row["customer_id"]


async def _resolve_session(session_id: str | None) -> uuid.UUID | None:
    """Try to resolve user_id from session cookie."""
    if not session_id:
        return None
    from gutenberg_server.auth.sessions import get_user_by_session
    user = await get_user_by_session(session_id)
    if user is None:
        return None
    return user["id"]


async def require_api_key(authorization: str = Header(...)) -> uuid.UUID:
    """Dependency that requires a valid API key. Returns user_id."""
    user_id = await _resolve_api_key(authorization)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return user_id


async def optional_api_key(
    authorization: str | None = Header(None),
    gutenberg_session: str | None = Cookie(None),
) -> uuid.UUID | None:
    """Dependency that returns user_id from API key OR session cookie, or None.

    Checks API key first, then session cookie. Used for endpoints that
    support authenticated + anonymous access.
    """
    # Try API key first
    user_id = await _resolve_api_key(authorization)
    if user_id:
        return user_id

    # Try session cookie
    user_id = await _resolve_session(gutenberg_session)
    if user_id:
        return user_id

    return None
