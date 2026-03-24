"""GET /v1/models — list supported model + SAE combinations."""

from fastapi import APIRouter

from gutenberg_server.engine.registry import MODEL_REGISTRY

router = APIRouter(prefix="/v1", tags=["models"])


@router.get("/models")
async def list_models():
    models = []
    for cfg in MODEL_REGISTRY.values():
        models.append({
            "model_id": cfg.model_id,
            "sae_release": cfg.sae_release,
            "sae_id": cfg.sae_id,
            "hook_layer": cfg.hook_layer,
            "vram_gb": cfg.vram_gb,
        })
    return {"models": models}
