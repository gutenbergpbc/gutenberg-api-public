# Gutenberg API

Discover what your model learned. Upload text, extract SAE features, and find which features predict your hypothesis.

## Architecture

```
                              Gutenberg
 ┌─────────────────────────────────────────────────────────┐
 │                                                         │
 │  Console (Next.js)          API Server (FastAPI)        │
 │  ┌──────────────┐          ┌──────────────────┐        │
 │  │ Upload data  │─────────▶│ /v1/datasets     │        │
 │  │ Run jobs     │─────────▶│ /v1/jobs         │──┐     │
 │  │ Experiments  │─────────▶│ /v1/experiments  │──┤     │
 │  │ Explore      │─────────▶│ /v1/activations  │  │     │
 │  └──────────────┘          └──────────────────┘  │     │
 │                                    │              │     │
 └────────────────────────────────────┼──────────────┼─────┘
                                      │              │
                    ┌─────────────────┼──────────────┼──────────┐
                    │                 ▼              ▼          │
                    │  ┌──────────────────┐  ┌──────────────┐  │
                    │  │  Modal (GPU)     │  │ Modal (CPU)  │  │
                    │  │                  │  │              │  │
                    │  │  SAE Feature     │  │  Scoring     │  │
                    │  │  Extraction      │  │  Autointerp  │  │
                    │  │  (A100, 40GB)    │  │  (4 CPU,32GB)│  │
                    │  └────────┬─────────┘  └──────┬───────┘  │
                    │           │                    │          │
                    │           └────────┬───────────┘          │
                    │                    │                      │
                    │                    ▼                      │
                    │           ┌────────────────┐             │
                    │           │ Webhook → API  │             │
                    │           └────────────────┘             │
                    └──────────────────────────────────────────┘
                                      │
                    ┌─────────────────┼──────────────────────┐
                    │                 ▼                      │
                    │  ┌──────────┐  ┌──────────┐           │
                    │  │ RDS      │  │ S3       │           │
                    │  │ Postgres │  │ Parquets │           │
                    │  └──────────┘  └──────────┘           │
                    │                                       │
                    │  ┌──────────────────────────┐         │
                    │  │ OpenRouter (autointerp)  │         │
                    │  └──────────────────────────┘         │
                    └───────────────────────────────────────┘
```

### How it works

1. **Upload** a dataset (parquet with `sample_id`, `text`, and target columns)
2. **Extract** SAE features — each token gets top-K feature activations via GPU on Modal
3. **Score** features against your hypothesis (e.g., "which features predict big exits?") — runs on Modal CPU
4. **Interpret** top features with LLM autointerp — explains what each feature detects in plain language
5. **Explore** results in the console or via API — ranked features, token highlights, share publicly

## Quickstart

```python
from gutenberg import gutenberg

client = gutenberg(api_key="gtn_xxx")

# Upload a dataset
dataset = client.datasets.upload("my_data.parquet")

# Run feature extraction
job = client.jobs.create(dataset.dataset_id, model_id="google/gemma-3-4b-it")
job = client.jobs.wait(job.job_id)

# Download activations
client.jobs.download(job.job_id, "activations.parquet")
```

Experiments (scoring + autointerp) are created via the API:

```bash
curl -X POST https://api.gutenberg.ai/v1/experiments \
  -H "Authorization: Bearer gtn_xxx" \
  -H "Content-Type: application/json" \
  -d '{
    "job_id": "...",
    "target_column": "big_exit",
    "target_column_type": "binary",
    "positive_value": "1",
    "scoring_method": "auroc"
  }'
```

## API Endpoints

All GET endpoints support anonymous access for public datasets (no API key needed).
Write endpoints (POST, DELETE) require an API key.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v1/activations` | POST | Sync single-text SAE extraction |
| `/v1/datasets` | POST/GET | Upload and list datasets |
| `/v1/datasets/{id}` | GET | Dataset detail + jobs + experiments |
| `/v1/datasets/{id}/share` | POST/DELETE | Make dataset public / revoke |
| `/v1/jobs` | POST/GET | Create and monitor batch extraction jobs |
| `/v1/jobs/{id}` | GET | Job status + progress |
| `/v1/jobs/{id}/result` | GET | Download activation parquet |
| `/v1/jobs/{id}/samples` | GET | Browse extracted samples |
| `/v1/experiments` | POST/GET | Create and monitor experiments |
| `/v1/experiments/{id}` | GET | Experiment detail |
| `/v1/experiments/{id}/features` | GET | Ranked features with scores + explanations |
| `/v1/experiments/{id}/features/{fid}/examples` | GET | Token highlight examples |
| `/v1/interpret` | POST | LLM feature interpretation |
| `/v1/models` | GET | List supported models |
| `/v1/explanations` | GET | Feature descriptions (Neuronpedia) |

### Sharing

Public datasets are accessible at the same URLs without authentication. Make a dataset public:

```bash
curl -X POST https://api.gutenberg.ai/v1/datasets/{id}/share \
  -H "Authorization: Bearer gtn_xxx"
```

Then anyone can view it — same API endpoints, same console URLs, read-only.

## Supported Models

| Model | SAE | Hook Layer | VRAM |
|-------|-----|------------|------|
| google/gemma-3-4b-it | GemmaScope 2 262K | 17 | 8 GB |
| google/gemma-3-12b-it | GemmaScope 2 262K | 24 | 24 GB |
| google/gemma-3-27b-it | GemmaScope 2 262K | 31 | 54 GB |

## Self-Hosting

```bash
git clone https://github.com/gutenbergpbc/gutenberg-api.git
cd gutenberg-api
cp .env.example .env  # Edit with your credentials
docker-compose up
```

Requires:
- AWS credentials (S3 for data storage)
- Modal account (GPU/CPU compute) or local GPU
- OpenRouter API key (for autointerp)

## Project Structure

```
gutenberg-api/
├── gutenberg_server/
│   ├── app.py              # FastAPI application
│   ├── config.py            # Settings (env-based)
│   ├── db/                  # SQLAlchemy models, connection, alembic
│   ├── auth/                # API key auth + ACL permissions
│   ├── services/            # Business logic (service layer)
│   ├── routers/             # API endpoints
│   ├── engine/              # SAE extraction, scoring, autointerp
│   ├── storage/             # S3 utilities
│   ├── billing/             # Credit system
│   └── web/                 # Next.js console
├── gutenberg/               # Python SDK (pip install gutenberg-python)
├── modal_app.py             # Modal GPU + CPU functions
├── alembic/                 # Database migrations
├── docker-compose.yml       # Self-hosting
├── tests/test_e2e.py        # End-to-end test
└── CLAUDE_TODO.md           # Roadmap
```

## Development

```bash
# Install backend
uv venv .venv && uv pip install -e ".[dev]"

# Run locally
uvicorn gutenberg_server.app:app --port 8099

# Deploy Modal functions
modal deploy modal_app.py

# Run e2e test
python tests/test_e2e.py --api-url http://localhost:8099 --api-key gtn_xxx

# Build console
cd gutenberg_server/web && npm install && npm run build
```
