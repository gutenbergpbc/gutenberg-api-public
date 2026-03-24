"""Database connection pool management (asyncpg).

Queries still use raw asyncpg for now. SQLAlchemy models are used for
schema definition and alembic migrations.
"""

import asyncpg

from gutenberg_server.config import settings

_pool: asyncpg.Pool | None = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(settings.database_url, min_size=2, max_size=10)
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def init_db() -> None:
    """Verify database connection on startup."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("SELECT 1")
