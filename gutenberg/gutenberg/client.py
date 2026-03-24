"""Gutenberg Python SDK."""

from __future__ import annotations

import time
from pathlib import Path

import httpx

from gutenberg.models import (
    activation_response,
    dataset_info,
    interpret_response,
    job_info,
    model_info,
)

DEFAULT_BASE_URL = "https://api.gutenberg.ai"


class gutenberg:
    """Client for the Gutenberg SAE Activation API.

    Usage:
        from gutenberg import gutenberg

        client = gutenberg(api_key="gtn_xxx")
        result = client.activations("I like cats")
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 120,
    ):
        if not api_key:
            import os
            api_key = os.environ.get("GUTENBERG_API_KEY", "")
        if not api_key:
            raise ValueError(
                "API key required. Pass api_key= or set GUTENBERG_API_KEY env var."
            )

        self._http = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=timeout,
        )
        self.jobs = _jobs(self._http)
        self.datasets = _datasets(self._http)

    def activations(
        self,
        text: str,
        model_id: str = "google/gemma-3-12b-it",
        top_k: int = 50,
    ) -> activation_response:
        """Extract SAE activations for a text string (sync)."""
        r = self._http.post("/v1/activations", json={
            "text": text,
            "model_id": model_id,
            "top_k": top_k,
        })
        r.raise_for_status()
        return activation_response(**r.json())

    def interpret(
        self,
        examples: list[dict],
        model: str | None = None,
    ) -> interpret_response:
        """Interpret a feature from token/activation examples."""
        body: dict = {"examples": examples}
        if model:
            body["model"] = model
        r = self._http.post("/v1/interpret", json=body)
        r.raise_for_status()
        return interpret_response(**r.json())

    def models(self) -> list[model_info]:
        """List supported model + SAE combinations."""
        r = self._http.get("/v1/models")
        r.raise_for_status()
        return [model_info(**m) for m in r.json()["models"]]

    def close(self):
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class _jobs:
    def __init__(self, http: httpx.Client):
        self._http = http

    def create(
        self,
        dataset_id: str,
        model_id: str = "google/gemma-3-12b-it",
        top_k: int = 100,
    ) -> job_info:
        """Submit an async batch activation job."""
        r = self._http.post("/v1/jobs", json={
            "dataset_id": dataset_id,
            "model_id": model_id,
            "top_k": top_k,
        })
        r.raise_for_status()
        return job_info(**r.json())

    def get(self, job_id: str) -> job_info:
        """Get job status."""
        r = self._http.get(f"/v1/jobs/{job_id}")
        r.raise_for_status()
        return job_info(**r.json())

    def list(self) -> list[job_info]:
        """List all jobs."""
        r = self._http.get("/v1/jobs")
        r.raise_for_status()
        return [job_info(**j) for j in r.json()["jobs"]]

    def wait(self, job_id: str, poll_interval: float = 5.0) -> job_info:
        """Poll until job completes or fails."""
        while True:
            job = self.get(job_id)
            if job.status in ("completed", "failed"):
                return job
            time.sleep(poll_interval)

    def download(self, job_id: str, output_path: str = "activations.parquet") -> Path:
        """Download job results to a local file."""
        r = self._http.get(f"/v1/jobs/{job_id}/result")
        r.raise_for_status()
        data = r.json()

        # Download from presigned URL
        with httpx.stream("GET", data["download_url"]) as stream:
            stream.raise_for_status()
            path = Path(output_path)
            with path.open("wb") as f:
                for chunk in stream.iter_bytes():
                    f.write(chunk)
        return path


class _datasets:
    def __init__(self, http: httpx.Client):
        self._http = http

    def upload(self, filepath: str | Path) -> dataset_info:
        """Upload a parquet file as a dataset.

        Gets a presigned URL, then PUTs the file directly to S3.
        """
        filepath = Path(filepath)
        if not filepath.exists():
            raise FileNotFoundError(f"{filepath} not found")

        # Get presigned upload URL
        r = self._http.post("/v1/datasets", json={"filename": filepath.name})
        r.raise_for_status()
        data = r.json()

        # PUT file to S3
        with filepath.open("rb") as f:
            put_r = httpx.put(
                data["upload_url"],
                content=f,
                headers={"Content-Type": "application/octet-stream"},
                timeout=600,
            )
            put_r.raise_for_status()

        return dataset_info(dataset_id=data["dataset_id"], name=filepath.name)

    def list(self) -> list[dataset_info]:
        """List all datasets."""
        r = self._http.get("/v1/datasets")
        r.raise_for_status()
        return [dataset_info(**d) for d in r.json()["datasets"]]
