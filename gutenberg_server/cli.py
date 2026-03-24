"""Gutenberg server CLI.

Usage:
    gutenberg-server serve --port 8099
    gutenberg-server create-user --email user@example.com
    gutenberg-server create-key --email user@example.com
"""

from __future__ import annotations

import asyncio

import typer

app = typer.Typer(name="gutenberg-server", help="Gutenberg API server")


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", help="Bind host"),
    port: int = typer.Option(8099, help="Bind port"),
    workers: int = typer.Option(1, help="Number of workers"),
    reload: bool = typer.Option(False, help="Auto-reload on changes"),
):
    """Start the Gutenberg API server."""
    import uvicorn

    uvicorn.run(
        "gutenberg_server.app:app",
        host=host,
        port=port,
        workers=workers,
        reload=reload,
    )


@app.command()
def create_user(
    email: str = typer.Option(...),
    name: str = typer.Option(None),
):
    """Create a new user."""
    from gutenberg_server.db.connection import close_pool, get_pool, init_db

    async def _run():
        await init_db()
        pool = await get_pool()
        row = await pool.fetchrow(
            "INSERT INTO users (email, name) VALUES ($1, $2) RETURNING id",
            email, name,
        )
        print(f"User created: {row['id']}")
        await close_pool()

    asyncio.run(_run())


@app.command()
def create_key(
    email: str = typer.Option(...),
    name: str = typer.Option("default"),
):
    """Create an API key for a user."""
    from gutenberg_server.auth.keys import generate_api_key, hash_key, key_prefix
    from gutenberg_server.db.connection import close_pool, get_pool, init_db

    async def _run():
        await init_db()
        pool = await get_pool()
        user = await pool.fetchrow("SELECT id FROM users WHERE email = $1", email)
        if not user:
            print(f"Error: no user with email '{email}'")
            return

        raw_key = generate_api_key()
        await pool.fetchrow(
            """INSERT INTO api_keys (customer_id, key_hash, key_prefix, name)
               VALUES ($1, $2, $3, $4) RETURNING id""",
            user["id"], hash_key(raw_key), key_prefix(raw_key), name,
        )
        print(f"API key created: {raw_key}")
        print("(Save this — it won't be shown again)")
        await close_pool()

    asyncio.run(_run())


if __name__ == "__main__":
    app()
