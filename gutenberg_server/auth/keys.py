"""API key generation and verification."""

import hashlib
import secrets


def generate_api_key() -> str:
    """Generate a new API key with gtn_ prefix."""
    return "gtn_" + secrets.token_hex(32)


def hash_key(key: str) -> str:
    """SHA-256 hash of the full API key for storage."""
    return hashlib.sha256(key.encode()).hexdigest()


def key_prefix(key: str) -> str:
    """Extract display prefix: gtn_ + first 8 chars of the random part."""
    return key[:12]  # "gtn_" + 8 hex chars
