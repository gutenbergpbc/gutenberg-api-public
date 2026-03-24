"""Response models for the Gutenberg SDK."""

from __future__ import annotations

from pydantic import BaseModel


class feature(BaseModel):
    id: int
    value: float


class token_activations(BaseModel):
    pos: int
    token: str
    features: list[feature]


class activation_response(BaseModel):
    tokens: list[token_activations]
    model_id: str
    sae_id: str
    token_count: int


class interpret_response(BaseModel):
    label: str
    explanation: str


class dataset_info(BaseModel):
    dataset_id: str
    name: str | None = None
    sample_count: int | None = None
    size_bytes: int | None = None
    created_at: str | None = None


class job_info(BaseModel):
    job_id: str
    status: str
    model_id: str | None = None
    sae_id: str | None = None
    error: str | None = None
    rows_total: int | None = None
    rows_processed: int | None = None
    created_at: str | None = None
    completed_at: str | None = None


class model_info(BaseModel):
    model_id: str
    sae_release: str
    sae_id: str
    hook_layer: int
    vram_gb: int
