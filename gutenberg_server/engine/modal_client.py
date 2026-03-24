"""HTTP client for calling Modal endpoints (GPU + CPU)."""

from __future__ import annotations

import httpx

from gutenberg_server.config import settings


def _modal_url() -> str:
    url = settings.modal_endpoint_url
    if not url:
        raise RuntimeError(
            "MODAL_ENDPOINT_URL not configured. "
            "Deploy the Modal app and set the URL in .env."
        )
    return url.rstrip("/")


def _headers() -> dict:
    return {"Authorization": f"Bearer {settings.modal_auth_secret}"}


async def activate(
    text: str,
    model_id: str,
    sae_release: str,
    sae_id: str,
    top_k: int = 50,
) -> list[dict]:
    async with httpx.AsyncClient(timeout=120) as client:
        r = await client.post(
            f"{_modal_url()}/activate",
            json={
                "text": text,
                "model_id": model_id,
                "sae_release": sae_release,
                "sae_id": sae_id,
                "top_k": top_k,
            },
            headers=_headers(),
        )
        r.raise_for_status()
        return r.json()["tokens"]


async def submit_batch(
    job_id: str,
    samples_s3_key: str,
    output_s3_key: str,
    model_id: str,
    sae_release: str,
    sae_id: str,
    top_k: int = 100,
) -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{_modal_url()}/batch",
            json={
                "job_id": job_id,
                "samples_s3_key": samples_s3_key,
                "output_s3_key": output_s3_key,
                "model_id": model_id,
                "sae_release": sae_release,
                "sae_id": sae_id,
                "top_k": top_k,
                "api_base_url": settings.api_base_url,
                "webhook_secret": settings.internal_webhook_secret,
            },
            headers=_headers(),
        )
        r.raise_for_status()


async def submit_experiment(
    experiment_id: str,
    activations_s3_uri: str,
    samples_s3_uri: str,
    target_column: str,
    target_column_type: str = "binary",
    positive_value: str | None = None,
    scoring_method: str = "auroc",
    aggregation: str = "max",
    top_k_features: int = 100,
    n_examples: int = 5,
) -> None:
    """Dispatch experiment scoring pipeline to Modal (CPU-only)."""
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"{_modal_url()}/experiment",
            json={
                "experiment_id": experiment_id,
                "activations_s3_uri": activations_s3_uri,
                "samples_s3_uri": samples_s3_uri,
                "target_column": target_column,
                "target_column_type": target_column_type,
                "positive_value": positive_value,
                "scoring_method": scoring_method,
                "aggregation": aggregation,
                "top_k_features": top_k_features,
                "n_examples": n_examples,
                "api_base_url": settings.api_base_url,
                "webhook_secret": settings.internal_webhook_secret,
                "openrouter_api_key": settings.openrouter_api_key,
                "s3_region": settings.s3_region,
            },
            headers=_headers(),
        )
        r.raise_for_status()
