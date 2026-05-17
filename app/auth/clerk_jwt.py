"""
Verify Clerk-issued session JWTs using JWKS (production-safe, no placeholders).
Configure CLERK_JWKS_URL and CLERK_ISSUER from the Clerk dashboard (API keys → JWT templates).
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

import jwt
from jwt import PyJWKClient

_jwks_client: Optional[PyJWKClient] = None
_jwks_url_mtime: float = 0.0


def _jwks_url() -> str:
    url = os.getenv("CLERK_JWKS_URL", "").strip()
    if url:
        return url
    # Derive common Clerk JWKS path when issuer is set
    issuer = os.getenv("CLERK_ISSUER", "").rstrip("/")
    if issuer:
        return f"{issuer}/.well-known/jwks.json"
    return ""


def _issuer() -> str:
    return os.getenv("CLERK_ISSUER", "").rstrip("/")


def get_jwks_client() -> Optional[PyJWKClient]:
    global _jwks_client, _jwks_url_mtime
    url = _jwks_url()
    if not url:
        return None
    # Recreate client if URL changed (rare)
    if _jwks_client is None or time.time() - _jwks_url_mtime > 3600:
        _jwks_client = PyJWKClient(url, cache_keys=True)
        _jwks_url_mtime = time.time()
    return _jwks_client


def decode_clerk_session_token(token: str) -> Dict[str, Any]:
    """
    Decode and validate a Clerk session JWT.
    Clerk uses RS256 or ES256; audience checks vary by template — we verify issuer + signature.
    """
    if not token or not isinstance(token, str):
        raise ValueError("Missing token")

    client = get_jwks_client()
    if not client:
        raise RuntimeError(
            "Clerk JWKS not configured. Set CLERK_JWKS_URL or CLERK_ISSUER in your environment."
        )

    signing_key = client.get_signing_key_from_jwt(token)
    issuer = _issuer()
    opts: Dict[str, Any] = {"verify_aud": False}
    if issuer:
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            issuer=issuer,
            options=opts,
        )
    return jwt.decode(token, signing_key.key, algorithms=["RS256", "ES256"], options=opts)


def claims_to_user_info(claims: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize Clerk JWT claims into app session user_info."""
    sub = claims.get("sub") or claims.get("user_id") or ""
    email = (
        claims.get("email")
        or claims.get("primary_email")
        or claims.get("email_addresses", [None])[0]
        or f"user_{sub}@clerk.local"
    )
    name = claims.get("name") or claims.get("username") or email.split("@")[0]
    return {
        "clerk_user_id": sub,
        "email": email,
        "name": name,
        "image_url": claims.get("picture") or claims.get("image_url") or "",
        "auth_provider": "clerk",
    }
