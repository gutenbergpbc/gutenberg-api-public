"""Docent-style permission checking via FastAPI Depends().

ACL table: access_control_entries
Subject types: user_id (specific user) or is_public (anyone)
Resource: dataset_id
Permissions: read, write, admin (hierarchical)
"""

from __future__ import annotations

import uuid
from enum import IntEnum

from fastapi import Depends, HTTPException

from gutenberg_server.auth.middleware import require_api_key
from gutenberg_server.db.connection import get_pool


class Permission(IntEnum):
    READ = 1
    WRITE = 2
    ADMIN = 3


PERMISSION_MAP = {"read": Permission.READ, "write": Permission.WRITE, "admin": Permission.ADMIN}


async def get_dataset_permission_level(
    dataset_id: uuid.UUID,
    user_id: uuid.UUID | None = None,
) -> Permission | None:
    """Get the highest permission level for a user on a dataset.

    Checks: owner (implicit ADMIN), then ACL entries (user + public).
    """
    pool = await get_pool()

    # Check ownership (owner = implicit ADMIN)
    if user_id:
        row = await pool.fetchrow(
            "SELECT id FROM datasets WHERE id = $1 AND customer_id = $2",
            dataset_id, user_id,
        )
        if row:
            return Permission.ADMIN

    # Check ACL entries
    if user_id:
        rows = await pool.fetch(
            """SELECT permission FROM access_control_entries
               WHERE dataset_id = $1 AND (
                   (user_id = $2) OR (is_public = true)
               )""",
            dataset_id, user_id,
        )
    else:
        rows = await pool.fetch(
            """SELECT permission FROM access_control_entries
               WHERE dataset_id = $1 AND is_public = true""",
            dataset_id,
        )

    if not rows:
        return None

    # Return highest permission level
    max_level = max(PERMISSION_MAP.get(r["permission"], Permission.READ) for r in rows)
    return max_level


def require_dataset_permission(permission: Permission):
    """FastAPI Depends() that checks dataset access.

    Owner always has ADMIN. Otherwise checks ACL entries.
    """
    async def _check(
        dataset_id: uuid.UUID,
        user_id: uuid.UUID = Depends(require_api_key),
    ) -> None:
        level = await get_dataset_permission_level(dataset_id, user_id)
        if level is None or level < permission:
            raise HTTPException(status_code=403, detail="Permission denied")

    return _check
