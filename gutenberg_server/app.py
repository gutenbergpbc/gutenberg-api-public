"""FastAPI application factory."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from gutenberg_server.db.connection import close_pool, init_db
from gutenberg_server.routers import (
    activations,
    auth,
    billing,
    datasets,
    experiments,
    explanations,
    explorer,
    internal,
    interpret,
    jobs,
    keys,
    models,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await close_pool()


app = FastAPI(
    title="Gutenberg API",
    description="SAE activation extraction and feature interpretation",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public routes (no auth required)
app.include_router(auth.router)
app.include_router(models.router)
app.include_router(explanations.router)

# Authenticated routes
app.include_router(keys.router)
app.include_router(activations.router)
app.include_router(datasets.router)
app.include_router(jobs.router)
app.include_router(interpret.router)
app.include_router(billing.router)
app.include_router(experiments.router)
app.include_router(explorer.router)

# Internal routes (Modal callbacks)
app.include_router(internal.router)


@app.get("/")
async def root():
    return {
        "name": "Gutenberg API",
        "version": "0.2.0",
        "docs": "https://api.gutenberg.ai/docs",
        "console": "https://api.gutenberg.ai/console",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
