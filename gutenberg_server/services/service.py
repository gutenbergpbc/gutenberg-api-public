"""Service layer — business logic extracted from routers.

All raw SQL queries live here. Routers should be thin wrappers.
"""

from __future__ import annotations

import uuid

from gutenberg_server.db.connection import get_pool


# ── Users ──────────────────────────────────────────────────────────────

async def create_user(email: str, name: str | None = None) -> dict:
    pool = await get_pool()
    row = await pool.fetchrow(
        "INSERT INTO users (email, name) VALUES ($1, $2) RETURNING *",
        email, name,
    )
    return dict(row)


async def get_user_by_id(user_id: uuid.UUID) -> dict | None:
    pool = await get_pool()
    row = await pool.fetchrow("SELECT * FROM users WHERE id = $1", user_id)
    return dict(row) if row else None


# ── API Keys ───────────────────────────────────────────────────────────────

async def insert_api_key(
    user_id: uuid.UUID,
    key_hash: str,
    key_prefix: str,
    name: str = "default",
) -> dict:
    pool = await get_pool()
    row = await pool.fetchrow(
        """INSERT INTO api_keys (customer_id, key_hash, key_prefix, name)
           VALUES ($1, $2, $3, $4) RETURNING *""",
        user_id, key_hash, key_prefix, name,
    )
    return dict(row)


async def get_api_key_by_hash(key_hash: str) -> dict | None:
    pool = await get_pool()
    row = await pool.fetchrow(
        """SELECT ak.*, c.email as customer_email, c.name as customer_name
           FROM api_keys ak JOIN users c ON ak.customer_id = c.id
           WHERE ak.key_hash = $1 AND ak.is_active = true""",
        key_hash,
    )
    return dict(row) if row else None


async def list_api_keys(user_id: uuid.UUID) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        """SELECT id, key_prefix, name, is_active, created_at, last_used_at
           FROM api_keys WHERE customer_id = $1 ORDER BY created_at DESC""",
        user_id,
    )
    return [dict(r) for r in rows]


async def revoke_api_key(key_id: uuid.UUID, user_id: uuid.UUID) -> bool:
    pool = await get_pool()
    result = await pool.execute(
        "UPDATE api_keys SET is_active = false WHERE id = $1 AND customer_id = $2",
        key_id, user_id,
    )
    return result == "UPDATE 1"


async def touch_api_key(key_hash: str) -> None:
    pool = await get_pool()
    await pool.execute(
        "UPDATE api_keys SET last_used_at = now() WHERE key_hash = $1",
        key_hash,
    )


# ── Datasets ──────────────────────────────────────────────────────────────

async def insert_dataset(
    user_id: uuid.UUID,
    name: str,
    s3_key: str,
    dataset_id: uuid.UUID | None = None,
) -> dict:
    pool = await get_pool()
    if dataset_id:
        row = await pool.fetchrow(
            """INSERT INTO datasets (id, customer_id, name, s3_key)
               VALUES ($1, $2, $3, $4) RETURNING *""",
            dataset_id, user_id, name, s3_key,
        )
    else:
        row = await pool.fetchrow(
            """INSERT INTO datasets (customer_id, name, s3_key)
               VALUES ($1, $2, $3) RETURNING *""",
            user_id, name, s3_key,
        )
    return dict(row)


async def list_datasets(user_id: uuid.UUID) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM datasets WHERE customer_id = $1 ORDER BY created_at DESC",
        user_id,
    )
    return [dict(r) for r in rows]


async def get_dataset(dataset_id: uuid.UUID, user_id: uuid.UUID) -> dict | None:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT * FROM datasets WHERE id = $1 AND customer_id = $2",
        dataset_id, user_id,
    )
    return dict(row) if row else None


async def get_dataset_if_public(dataset_id: uuid.UUID) -> dict | None:
    """Get a dataset by ID only if it's publicly shared."""
    pool = await get_pool()
    row = await pool.fetchrow(
        """SELECT d.* FROM datasets d
           JOIN access_control_entries ace ON ace.dataset_id = d.id
           WHERE d.id = $1 AND ace.is_public = true""",
        dataset_id,
    )
    return dict(row) if row else None


async def get_job_if_public(job_id: uuid.UUID) -> dict | None:
    """Get a job by ID only if its parent dataset is publicly shared."""
    pool = await get_pool()
    row = await pool.fetchrow(
        """SELECT j.* FROM jobs j
           JOIN access_control_entries ace ON ace.dataset_id = j.dataset_id
           WHERE j.id = $1 AND ace.is_public = true""",
        job_id,
    )
    return dict(row) if row else None


async def get_experiment_if_public(experiment_id: uuid.UUID) -> dict | None:
    """Get an experiment by ID only if its parent dataset is publicly shared."""
    pool = await get_pool()
    row = await pool.fetchrow(
        """SELECT e.* FROM experiments e
           JOIN access_control_entries ace ON ace.dataset_id = e.dataset_id
           WHERE e.id = $1 AND ace.is_public = true""",
        experiment_id,
    )
    return dict(row) if row else None


async def get_dataset_by_share_token(share_token: str) -> dict | None:
    """Look up a dataset by its share token. Only returns if publicly shared."""
    pool = await get_pool()
    row = await pool.fetchrow(
        """SELECT d.* FROM datasets d
           JOIN access_control_entries ace ON ace.dataset_id = d.id
           WHERE d.share_token = $1 AND ace.is_public = true""",
        share_token,
    )
    return dict(row) if row else None


async def set_dataset_share_token(dataset_id: uuid.UUID, share_token: str) -> None:
    pool = await get_pool()
    await pool.execute(
        "UPDATE datasets SET share_token = $1 WHERE id = $2",
        share_token, dataset_id,
    )


async def clear_dataset_share_token(dataset_id: uuid.UUID) -> None:
    pool = await get_pool()
    await pool.execute(
        "UPDATE datasets SET share_token = NULL WHERE id = $1",
        dataset_id,
    )


# ── ACL ───────────────────────────────────────────────────────────────────

async def create_public_acl(dataset_id: uuid.UUID) -> None:
    pool = await get_pool()
    await pool.execute(
        """INSERT INTO access_control_entries (is_public, dataset_id, permission)
           VALUES (true, $1, 'read')
           ON CONFLICT DO NOTHING""",
        dataset_id,
    )


async def remove_public_acl(dataset_id: uuid.UUID) -> None:
    pool = await get_pool()
    await pool.execute(
        "DELETE FROM access_control_entries WHERE dataset_id = $1 AND is_public = true",
        dataset_id,
    )


async def is_dataset_public(dataset_id: uuid.UUID) -> bool:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT id FROM access_control_entries WHERE dataset_id = $1 AND is_public = true",
        dataset_id,
    )
    return row is not None


# ── Jobs ──────────────────────────────────────────────────────────────────

async def insert_job(
    user_id: uuid.UUID,
    dataset_id: uuid.UUID,
    model_id: str,
    sae_id: str,
    top_k: int = 100,
    rows_total: int | None = None,
) -> dict:
    pool = await get_pool()
    row = await pool.fetchrow(
        """INSERT INTO jobs (customer_id, dataset_id, model_id, sae_id, top_k, rows_total)
           VALUES ($1, $2, $3, $4, $5, $6) RETURNING *""",
        user_id, dataset_id, model_id, sae_id, top_k, rows_total,
    )
    return dict(row)


async def get_job(job_id: uuid.UUID, user_id: uuid.UUID) -> dict | None:
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT * FROM jobs WHERE id = $1 AND customer_id = $2",
        job_id, user_id,
    )
    return dict(row) if row else None


async def update_job_status(
    job_id: uuid.UUID,
    status: str,
    error: str | None = None,
    activations_path: str | None = None,
    rows_processed: int | None = None,
) -> None:
    pool = await get_pool()
    await pool.execute(
        """UPDATE jobs SET
            status = $2,
            error = COALESCE($3, error),
            activations_path = COALESCE($4, activations_path),
            rows_processed = COALESCE($5, rows_processed),
            completed_at = CASE WHEN $2 IN ('completed', 'failed') THEN now() ELSE completed_at END
           WHERE id = $1""",
        job_id, status, error, activations_path, rows_processed,
    )


async def list_jobs(user_id: uuid.UUID) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM jobs WHERE customer_id = $1 ORDER BY created_at DESC",
        user_id,
    )
    return [dict(r) for r in rows]


async def list_jobs_for_dataset(dataset_id: uuid.UUID) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM jobs WHERE dataset_id = $1 ORDER BY created_at DESC",
        dataset_id,
    )
    return [dict(r) for r in rows]


async def get_job_by_id(job_id: uuid.UUID) -> dict | None:
    """Get job without user scoping (for public endpoints)."""
    pool = await get_pool()
    row = await pool.fetchrow("SELECT * FROM jobs WHERE id = $1", job_id)
    return dict(row) if row else None


# ── Experiments ───────────────────────────────────────────────────────────

async def list_experiments_for_dataset(dataset_id: uuid.UUID) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM experiments WHERE dataset_id = $1 ORDER BY created_at DESC",
        dataset_id,
    )
    return [dict(r) for r in rows]


async def get_experiment_by_id(experiment_id: uuid.UUID) -> dict | None:
    """Get experiment without user scoping (for public endpoints)."""
    pool = await get_pool()
    row = await pool.fetchrow("SELECT * FROM experiments WHERE id = $1", experiment_id)
    return dict(row) if row else None


async def get_experiment_features(experiment_id: uuid.UUID) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        """SELECT feature_id, score, p_value, rank, n_samples, explanation
           FROM experiment_features WHERE experiment_id = $1
           ORDER BY rank ASC NULLS LAST""",
        experiment_id,
    )
    return [dict(r) for r in rows]


async def get_feature_examples(experiment_id: uuid.UUID, feature_id: int) -> list[dict]:
    pool = await get_pool()
    rows = await pool.fetch(
        """SELECT sample_id, tokens, "values"
           FROM experiment_feature_examples
           WHERE experiment_id = $1 AND feature_id = $2""",
        experiment_id, feature_id,
    )
    return [dict(r) for r in rows]
