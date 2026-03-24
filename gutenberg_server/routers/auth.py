"""Auth endpoints: signup, login, logout, me."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr

from gutenberg_server.auth.passwords import hash_password, verify_password
from gutenberg_server.auth.sessions import create_session, delete_session, get_user_by_session
from gutenberg_server.db.connection import get_pool

router = APIRouter(prefix="/v1/auth", tags=["auth"])

COOKIE_NAME = "gutenberg_session"
COOKIE_MAX_AGE = 30 * 24 * 60 * 60  # 30 days


class SignupRequest(BaseModel):
    email: str
    password: str
    name: str | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    user_id: str
    email: str
    name: str | None
    credits_balance: int


@router.post("/signup", response_model=UserResponse)
async def signup(req: SignupRequest, response: Response):
    pool = await get_pool()

    # Check if user exists
    existing = await pool.fetchrow("SELECT id FROM users WHERE email = $1", req.email)
    if existing:
        raise HTTPException(status_code=409, detail="A user with this email already exists")

    # Create user
    password_hash = hash_password(req.password)
    row = await pool.fetchrow(
        """INSERT INTO users (email, name, password_hash)
           VALUES ($1, $2, $3) RETURNING *""",
        req.email, req.name, password_hash,
    )

    # Create session
    session_id = await create_session(row["id"])

    response.set_cookie(
        key=COOKIE_NAME,
        value=session_id,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=False,  # TODO: set True in production with HTTPS
    )

    return UserResponse(
        user_id=str(row["id"]),
        email=row["email"],
        name=row["name"],
        credits_balance=row["credits_balance"],
    )


@router.post("/login", response_model=UserResponse)
async def login(req: LoginRequest, response: Response):
    pool = await get_pool()

    row = await pool.fetchrow("SELECT * FROM users WHERE email = $1", req.email)
    if not row or not row.get("password_hash"):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    session_id = await create_session(row["id"])

    response.set_cookie(
        key=COOKIE_NAME,
        value=session_id,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=False,
    )

    return UserResponse(
        user_id=str(row["id"]),
        email=row["email"],
        name=row["name"],
        credits_balance=row["credits_balance"],
    )


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


@router.patch("/password")
async def change_password(
    req: ChangePasswordRequest,
    request: Request,
    gutenberg_session: str | None = Cookie(None),
):
    """Change password. Requires current session."""
    user = None
    if gutenberg_session:
        user = await get_user_by_session(gutenberg_session)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")

    if not user.get("password_hash") or not verify_password(req.current_password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Current password is incorrect")

    new_hash = hash_password(req.new_password)
    pool = await get_pool()
    await pool.execute("UPDATE users SET password_hash = $1 WHERE id = $2", new_hash, user["id"])

    return {"ok": True}


@router.post("/logout")
async def logout(
    response: Response,
    gutenberg_session: str | None = Cookie(None),
):
    if gutenberg_session:
        await delete_session(gutenberg_session)

    response.delete_cookie(key=COOKIE_NAME)
    return {"ok": True}


@router.get("/me")
async def get_me(request: Request, gutenberg_session: str | None = Cookie(None)):
    """Get current user from session cookie or API key."""
    # Try session cookie
    if gutenberg_session:
        user = await get_user_by_session(gutenberg_session)
        if user:
            return UserResponse(
                user_id=str(user["id"]),
                email=user["email"],
                name=user["name"],
                credits_balance=user["credits_balance"],
            )

    # Try API key
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer gtn_"):
        from gutenberg_server.auth.keys import hash_key
        from gutenberg_server.services.service import get_api_key_by_hash

        key_hash = hash_key(auth_header.removeprefix("Bearer ").strip())
        api_key_row = await get_api_key_by_hash(key_hash)
        if api_key_row:
            pool = await get_pool()
            user = await pool.fetchrow(
                "SELECT * FROM users WHERE id = $1", api_key_row["customer_id"]
            )
            if user:
                return UserResponse(
                    user_id=str(user["id"]),
                    email=user["email"],
                    name=user["name"],
                    credits_balance=user["credits_balance"],
                )

    raise HTTPException(status_code=401, detail="Not authenticated")
