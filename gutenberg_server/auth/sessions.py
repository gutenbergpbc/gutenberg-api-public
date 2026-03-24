"""Custom session management (cookie-based, stored in PostgreSQL)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from gutenberg_server.db.connection import get_pool

SESSION_EXPIRY_DAYS = 30


async def create_session(user_id: uuid.UUID) -> str:
    """Create a new session for a user. Returns session_id."""
    pool = await get_pool()
    session_id = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_EXPIRY_DAYS)

    await pool.execute(
        """INSERT INTO sessions (id, user_id, expires_at, is_active)
           VALUES ($1, $2, $3, true)""",
        uuid.UUID(session_id), user_id, expires_at,
    )
    return session_id


async def get_user_by_session(session_id: str) -> dict | None:
    """Look up user by active, non-expired session. Returns user dict or None."""
    pool = await get_pool()
    row = await pool.fetchrow(
        """SELECT u.* FROM users u
           JOIN sessions s ON s.user_id = u.id
           WHERE s.id = $1 AND s.is_active = true AND s.expires_at > now()""",
        uuid.UUID(session_id),
    )
    return dict(row) if row else None


async def delete_session(session_id: str) -> None:
    """Deactivate a session (logout)."""
    pool = await get_pool()
    await pool.execute(
        "UPDATE sessions SET is_active = false WHERE id = $1",
        uuid.UUID(session_id),
    )
