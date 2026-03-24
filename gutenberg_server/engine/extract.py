"""Core GPU functions for SAE feature extraction.

Ported from masterclass/baskerville_v2/get_activations/extract.py.
Simplified for API use: no residual stream saving, no batched mode.
"""

import re

import torch

DTYPE_MAP = {
    "float32": torch.float32,
    "float16": torch.float16,
    "bfloat16": torch.bfloat16,
}


def parse_layer_from_hook(hook_name: str) -> int:
    match = re.search(r"blocks\.(\d+)\.", hook_name)
    if match:
        return int(match.group(1))
    match = re.search(r"layer_(\d+)_", hook_name)
    if match:
        return int(match.group(1))
    match = re.search(r"(\d+)", hook_name)
    if match:
        return int(match.group(1))
    raise ValueError(f"Could not parse layer number from hook name: {hook_name}")


def load_model_and_sae(
    model_id: str,
    sae_release: str,
    sae_id: str,
    device: str = "cuda",
    dtype: str = "bfloat16",
):
    """Load model and SAE. Never quantize — always bfloat16."""
    from sae_lens import SAE
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch_dtype = DTYPE_MAP.get(dtype, torch.bfloat16)
    print(f"Loading model {model_id} (dtype={dtype})...")

    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        device_map={"": device},
        torch_dtype=torch_dtype,
        trust_remote_code=True,
    )
    model.eval()
    tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
    print(f"  Model loaded on {device}")

    # SAE on same device as model
    print(f"Loading SAE {sae_release} / {sae_id}...")
    sae = SAE.from_pretrained(release=sae_release, sae_id=sae_id, device=device)
    sae.fold_W_dec_norm()
    sae.eval()

    hook_name = (
        getattr(sae.cfg, "hook_name", None)
        or getattr(sae.cfg.metadata, "hook_name", None)
        or sae_id
    )
    hook_layer = parse_layer_from_hook(hook_name)
    print(f"  SAE loaded. Hook layer: {hook_layer}, features: {sae.cfg.d_sae}")

    return model, tokenizer, sae, hook_layer


def extract_features_for_text(
    text: str,
    model,
    tokenizer,
    sae,
    hook_layer: int,
    top_k: int = 50,
    window_size: int = 1024,
    overlap: float = 0.5,
) -> list[dict]:
    """Extract top-K SAE features per token for a text string.

    Returns list of dicts: {pos, token, features: [{id, value}]}
    grouped by token position — ready for the API response.
    """
    # Tokenize without special tokens (GemmaScope trained without BOS/EOS)
    encoding = tokenizer(text, add_special_tokens=False, return_offsets_mapping=False)
    token_ids = encoding["input_ids"]

    # Get raw per-position activations
    raw_acts = _extract_raw(token_ids, model, sae, hook_layer, top_k, window_size, overlap)

    # Group by position and attach token strings
    tokens_str = [tokenizer.decode([tid]) for tid in token_ids]
    result = []
    for pos in range(len(token_ids)):
        features = [
            {"id": a["feature_id"], "value": round(a["value"], 4)}
            for a in raw_acts
            if a["token_pos"] == pos
        ]
        features.sort(key=lambda f: f["value"], reverse=True)
        result.append({"pos": pos, "token": tokens_str[pos], "features": features})

    return result


def extract_features_for_sample(
    token_ids: list[int],
    sample_id: str,
    model,
    tokenizer,
    sae,
    hook_layer: int,
    top_k: int = 100,
    window_size: int = 1024,
    overlap: float = 0.5,
    sae_id: str = "",
    model_id: str = "",
    activation_run_id: str = "",
) -> list[dict]:
    """Extract top-K SAE features for each token. For batch jobs.

    Returns flat list of activation dicts matching ACTIVATION_SCHEMA.
    """
    raw = _extract_raw(token_ids, model, sae, hook_layer, top_k, window_size, overlap)
    # Build token_pos → token_str mapping
    token_strs = {i: tokenizer.decode([tid]) for i, tid in enumerate(token_ids)}
    # Tag each activation with metadata
    for a in raw:
        a["sample_id"] = sample_id
        a["token_str"] = token_strs.get(a["token_pos"], "")
        a["sae_id"] = sae_id
        a["model_id"] = model_id
        a["activation_run_id"] = activation_run_id
    return raw


def _extract_raw(
    token_ids: list[int],
    model,
    sae,
    hook_layer: int,
    top_k: int,
    window_size: int,
    overlap: float,
) -> list[dict]:
    """Core extraction: returns list of {token_pos, feature_id, value} dicts."""
    n_tokens = len(token_ids)

    if n_tokens <= window_size:
        return _extract_window(token_ids, 0, model, sae, hook_layer, top_k)

    # Sliding window for long sequences
    step_size = int(window_size * (1 - overlap))
    activations = []
    last_saved_pos = -1

    window_start = 0
    while window_start < n_tokens:
        window_end = min(window_start + window_size, n_tokens)
        window_ids = token_ids[window_start:window_end]

        window_acts = _extract_window(
            window_ids, window_start, model, sae, hook_layer, top_k
        )

        # Dedup: only keep activations for positions we haven't seen
        for a in window_acts:
            if a["token_pos"] > last_saved_pos:
                activations.append(a)

        last_saved_pos = window_end - 1

        del window_acts
        torch.cuda.empty_cache()

        window_start += step_size
        if window_end >= n_tokens:
            break

    return activations


def _extract_window(
    token_ids: list[int],
    global_offset: int,
    model,
    sae,
    hook_layer: int,
    top_k: int,
) -> list[dict]:
    """Extract activations for a single window of tokens."""
    input_ids = torch.tensor([token_ids], device=model.device)

    with torch.no_grad():
        outputs = model(input_ids, output_hidden_states=True)

    acts = outputs.hidden_states[hook_layer + 1]
    sae_device = next(sae.parameters()).device
    acts = acts.to(sae_device)

    # Chunk SAE encoding for memory efficiency
    seq_len = acts.shape[1]
    chunk_size = 1024
    activations = []

    with torch.no_grad():
        for chunk_start in range(0, seq_len, chunk_size):
            chunk_end = min(chunk_start + chunk_size, seq_len)
            chunk_acts = acts[:, chunk_start:chunk_end, :]

            chunk_features = sae.encode(chunk_acts)
            topk_vals, topk_indices = torch.topk(chunk_features, k=top_k, dim=-1)

            for local_pos in range(chunk_end - chunk_start):
                global_pos = global_offset + chunk_start + local_pos
                for k in range(top_k):
                    val = topk_vals[0, local_pos, k].item()
                    if val > 0:
                        activations.append({
                            "token_pos": global_pos,
                            "feature_id": topk_indices[0, local_pos, k].item(),
                            "value": val,
                        })

            del chunk_acts, chunk_features, topk_vals, topk_indices

    del outputs, acts, input_ids
    torch.cuda.empty_cache()

    return activations
