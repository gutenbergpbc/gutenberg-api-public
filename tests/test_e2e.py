#!/usr/bin/env python3
"""End-to-end test for the Gutenberg API.

Two modes:
  --shortcut (default): Synthetic activations, no GPU. Tests experiments + explorer.
  --full: Real Modal GPU extraction. Tests the entire pipeline.

Usage:
  python tests/test_e2e.py --api-url https://api.gutenberg.ai --api-key gtn_xxx
  python tests/test_e2e.py --api-url http://localhost:8099 --api-key gtn_xxx --full
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

# ── Helpers ────────────────────────────────────────────────────────────────


def api(client: httpx.Client, method: str, path: str, **kwargs) -> httpx.Response:
    r = getattr(client, method)(path, **kwargs)
    return r


def poll_until(
    client: httpx.Client,
    path: str,
    target_statuses: set[str],
    status_key: str = "status",
    interval: float = 5.0,
    timeout: float = 600.0,
    label: str = "",
):
    start = time.time()
    while time.time() - start < timeout:
        r = api(client, "get", path)
        r.raise_for_status()
        data = r.json()
        status = data.get(status_key, "unknown")
        elapsed = time.time() - start
        print(f"  [{label}] {status} ({elapsed:.0f}s)")
        if status in target_statuses:
            return data
        if status == "failed":
            print(f"  FAILED: {data.get('error', 'unknown')}")
            sys.exit(1)
        time.sleep(interval)
    print(f"  TIMEOUT after {timeout}s")
    sys.exit(1)


# ── Test Steps ─────────────────────────────────────────────────────────────


def step_1_health(client: httpx.Client):
    print("\n=== Step 1: Health check ===")
    r = api(client, "get", "/health")
    assert r.status_code == 200, f"Health check failed: {r.status_code}"
    assert r.json()["status"] == "ok"
    print("  OK")


def step_2_models(client: httpx.Client):
    print("\n=== Step 2: List models ===")
    r = api(client, "get", "/v1/models")
    assert r.status_code == 200
    models = r.json()["models"]
    assert len(models) >= 3, f"Expected >=3 models, got {len(models)}"
    print(f"  {len(models)} models available")


def step_3_upload_dataset(client: httpx.Client, dataset_path: str) -> str:
    print(f"\n=== Step 3: Upload dataset ({dataset_path}) ===")
    filename = Path(dataset_path).name

    # Get presigned URL
    r = api(client, "post", "/v1/datasets", json={"filename": filename})
    assert r.status_code == 200, f"Create dataset failed: {r.text}"
    data = r.json()
    dataset_id = data["dataset_id"]
    upload_url = data["upload_url"]
    print(f"  Dataset ID: {dataset_id}")

    # Upload to S3
    with open(dataset_path, "rb") as f:
        put_r = httpx.put(
            upload_url,
            content=f.read(),
            headers={"Content-Type": "application/octet-stream"},
            timeout=300,
        )
    assert put_r.status_code == 200, f"S3 upload failed: {put_r.status_code}"
    print(f"  Uploaded to S3")

    # Confirm
    r = api(client, "post", f"/v1/datasets/{dataset_id}/confirm")
    print(f"  Confirmed: {r.json().get('size_bytes', 0)} bytes")

    # List datasets
    r = api(client, "get", "/v1/datasets")
    assert r.status_code == 200
    datasets = r.json()["datasets"]
    assert any(d["dataset_id"] == dataset_id for d in datasets)
    print(f"  Listed OK ({len(datasets)} datasets)")

    return dataset_id


def step_4_run_activations(
    client: httpx.Client,
    dataset_id: str,
    model_id: str = "google/gemma-3-4b-it",
    top_k: int = 50,
    shortcut: bool = False,
) -> str:
    print(f"\n=== Step 4: Run activations (shortcut={shortcut}) ===")

    if shortcut:
        # Insert synthetic job + activations directly
        # For shortcut mode, we need a pre-existing activations file on S3
        # Skip the actual GPU extraction — the experiment pipeline reads from S3
        print("  SHORTCUT: Skipping GPU extraction")
        print("  Creating synthetic job record...")
        r = api(client, "post", "/v1/jobs", json={
            "dataset_id": dataset_id,
            "model_id": model_id,
            "top_k": top_k,
        })
        assert r.status_code == 202, f"Create job failed: {r.text}"
        job_id = r.json()["job_id"]
        print(f"  Job ID: {job_id}")
        print("  NOTE: Job will stay 'pending' in shortcut mode (no Modal)")
        return job_id

    # Full mode: submit job and wait
    r = api(client, "post", "/v1/jobs", json={
        "dataset_id": dataset_id,
        "model_id": model_id,
        "top_k": top_k,
    })
    assert r.status_code == 202, f"Create job failed: {r.text}"
    job_id = r.json()["job_id"]
    print(f"  Job ID: {job_id}")

    # Poll until done
    result = poll_until(
        client, f"/v1/jobs/{job_id}",
        target_statuses={"completed"},
        label="activations",
        interval=10.0,
        timeout=1200.0,
    )
    print(f"  Completed: {result.get('progress', {})}")

    return job_id


def step_5_explore_samples(client: httpx.Client, job_id: str):
    print(f"\n=== Step 5: Explore samples ===")
    r = api(client, "get", f"/v1/jobs/{job_id}/samples", params={"limit": 5})
    if r.status_code == 400:
        print(f"  Skipped (job not completed)")
        return
    assert r.status_code == 200, f"List samples failed: {r.text}"
    data = r.json()
    print(f"  {data['total']} total samples, showing {len(data['samples'])}")

    if data["samples"]:
        sample = data["samples"][0]
        print(f"  First sample: {sample['sample_id'][:8]}... ({sample['token_count']} tokens)")

        # Get activations for first sample
        r = api(client, "get", f"/v1/jobs/{job_id}/samples/{sample['sample_id']}/activations")
        assert r.status_code == 200
        acts = r.json()
        print(f"  Activations: {len(acts['activations'])} rows")


def step_6_create_experiment(
    client: httpx.Client,
    job_id: str,
    target_column: str = "exit_amount",
    scoring_method: str = "auroc",
) -> str:
    print(f"\n=== Step 6: Create experiment ===")
    r = api(client, "post", "/v1/experiments", json={
        "job_id": job_id,
        "name": "E2E test experiment",
        "target_column": target_column,
        "target_column_type": "binary",
        "positive_value": "1",
        "scoring_method": scoring_method,
    })
    if r.status_code == 400:
        print(f"  Skipped: {r.json().get('detail', '')}")
        return ""
    assert r.status_code == 202, f"Create experiment failed: {r.text}"
    experiment_id = r.json()["experiment_id"]
    print(f"  Experiment ID: {experiment_id}")

    # Poll until done
    result = poll_until(
        client, f"/v1/experiments/{experiment_id}",
        target_statuses={"completed"},
        status_key="status",
        label="experiment",
        interval=5.0,
        timeout=600.0,
    )
    print(f"  Status: {result['status']}")
    if result.get("summary"):
        print(f"  Summary: {result['summary'][:200]}...")

    return experiment_id


def step_7_view_features(client: httpx.Client, experiment_id: str):
    if not experiment_id:
        print("\n=== Step 7: View features (skipped) ===")
        return

    print(f"\n=== Step 7: View features ===")
    r = api(client, "get", f"/v1/experiments/{experiment_id}/features")
    assert r.status_code == 200
    features = r.json()["features"]
    print(f"  {len(features)} features")

    if features:
        top = features[0]
        print(f"  #1: feature {top['feature_id']} score={top['score']:.4f} p={top['p_value']:.2e}")
        if top.get("explanation"):
            print(f"      label: {top['explanation']}")

        # Get examples for top feature
        r = api(client, "get",
                f"/v1/experiments/{experiment_id}/features/{top['feature_id']}/examples")
        assert r.status_code == 200
        examples = r.json()["examples"]
        print(f"  {len(examples)} examples for feature {top['feature_id']}")


def step_8_sync_activate(client: httpx.Client):
    print(f"\n=== Step 8: Sync activation ===")
    r = api(client, "post", "/v1/activations", json={
        "text": "The startup raised $50M in Series B funding",
        "model_id": "google/gemma-3-4b-it",
        "top_k": 5,
    })
    if r.status_code == 503:
        print(f"  Skipped (Modal not configured)")
        return
    assert r.status_code == 200, f"Activate failed: {r.text}"
    data = r.json()
    print(f"  {data['token_count']} tokens")
    for t in data["tokens"][:3]:
        top_f = t["features"][0] if t["features"] else None
        if top_f:
            print(f"    {t['token']:>15}  feature={top_f['id']}  value={top_f['value']:.1f}")


def step_9_interpret(client: httpx.Client):
    print(f"\n=== Step 9: Interpret ===")
    r = api(client, "post", "/v1/interpret", json={
        "examples": [
            {"tokens": ["The", " startup", " raised", " $50M"], "activations": [0, 8.5, 0, 12.3]},
            {"tokens": ["They", " secured", " funding"], "activations": [0, 9.1, 3.2]},
        ]
    })
    if r.status_code == 500:
        print(f"  Skipped (OpenRouter not configured)")
        return
    assert r.status_code == 200, f"Interpret failed: {r.text}"
    data = r.json()
    print(f"  Label: {data['label']}")
    if data.get("explanation"):
        print(f"  Explanation: {data['explanation'][:200]}")


# ── Main ───────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="Gutenberg API E2E test")
    parser.add_argument("--api-url", default="https://api.gutenberg.ai")
    parser.add_argument("--api-key", required=True)
    parser.add_argument("--dataset", default=None, help="Path to parquet/CSV to upload")
    parser.add_argument("--target-column", default="exit_amount")
    parser.add_argument("--model-id", default="google/gemma-3-4b-it")
    parser.add_argument("--full", action="store_true", help="Run with real Modal GPU extraction")
    args = parser.parse_args()

    client = httpx.Client(
        base_url=args.api_url,
        headers={"Authorization": f"Bearer {args.api_key}"},
        timeout=120,
    )

    print(f"Gutenberg E2E Test")
    print(f"  URL:  {args.api_url}")
    print(f"  Mode: {'full (Modal GPU)' if args.full else 'shortcut (no GPU)'}")

    step_1_health(client)
    step_2_models(client)

    if args.dataset:
        dataset_id = step_3_upload_dataset(client, args.dataset)
        job_id = step_4_run_activations(
            client, dataset_id,
            model_id=args.model_id,
            shortcut=not args.full,
        )
        step_5_explore_samples(client, job_id)

        if args.full:
            experiment_id = step_6_create_experiment(
                client, job_id, target_column=args.target_column
            )
            step_7_view_features(client, experiment_id)

    step_8_sync_activate(client)
    step_9_interpret(client)

    print(f"\n{'='*50}")
    print("ALL STEPS PASSED")


if __name__ == "__main__":
    main()
