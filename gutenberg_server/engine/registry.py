"""Model + SAE registry. Static config for V1 — all Gemma 3 + GemmaScope 2."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelConfig:
    model_id: str
    sae_release: str
    sae_id: str
    hook_layer: int
    vram_gb: int
    gpu: str


MODEL_REGISTRY: dict[str, ModelConfig] = {
    "google/gemma-3-4b-it": ModelConfig(
        model_id="google/gemma-3-4b-it",
        sae_release="gemma-scope-2-4b-it-res",
        sae_id="layer_17_width_262k_l0_medium",
        hook_layer=17,
        vram_gb=8,
        gpu="a10g",
    ),
    "google/gemma-3-12b-it": ModelConfig(
        model_id="google/gemma-3-12b-it",
        sae_release="gemma-scope-2-12b-it-res",
        sae_id="layer_24_width_262k_l0_medium",
        hook_layer=24,
        vram_gb=24,
        gpu="a100",
    ),
    "google/gemma-3-27b-it": ModelConfig(
        model_id="google/gemma-3-27b-it",
        sae_release="gemma-scope-2-27b-it-res",
        sae_id="layer_31_width_262k_l0_medium",
        hook_layer=31,
        vram_gb=54,
        gpu="a100-80gb",
    ),
}

DEFAULT_MODEL = "google/gemma-3-12b-it"


def get_model_config(model_id: str) -> ModelConfig:
    if model_id not in MODEL_REGISTRY:
        available = ", ".join(sorted(MODEL_REGISTRY.keys()))
        raise ValueError(f"Unknown model_id '{model_id}'. Available: {available}")
    return MODEL_REGISTRY[model_id]
