"""API-key generation and the Bearer-auth FastAPI dependency."""

from __future__ import annotations

import hashlib
import secrets

from fastapi import Depends, Request
from sqlmodel import Session, select

from .db import get_session
from .errors import AgentinboxError
from .models import ApiKey, Organization

API_KEY_PREFIX = "aink_"
_PREFIX_LEN = 12


def hash_key(plaintext: str) -> str:
    """Return the hex sha256 of an API key's plaintext."""
    return hashlib.sha256(plaintext.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """Generate a new API key.

    :returns: ``(plaintext, key_hash, prefix)``. The plaintext is shown to the
        user exactly once and never stored; only the hash and a short prefix
        (for display/identification) are persisted.
    """
    plaintext = API_KEY_PREFIX + secrets.token_urlsafe(32)
    return plaintext, hash_key(plaintext), plaintext[:_PREFIX_LEN]


def _extract_bearer_token(request: Request) -> str:
    """Pull the Bearer token from the Authorization header or raise 401."""
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AgentinboxError(
            type="unauthorized",
            message="Missing or malformed Authorization header. Use 'Bearer <api_key>'.",
            status_code=401,
        )
    return token.strip()


def require_api_key(
    request: Request,
    session: Session = Depends(get_session),
) -> Organization:
    """FastAPI dependency: authenticate the request and return its Organization.

    Reads the Bearer token, hashes it, looks up the matching :class:`ApiKey`,
    updates ``last_used_at``, and returns the owning :class:`Organization`.
    Raises a 401 :class:`AgentinboxError` if the key is missing or invalid.
    """
    token = _extract_bearer_token(request)
    key_hash = hash_key(token)

    api_key = session.exec(select(ApiKey).where(ApiKey.key_hash == key_hash)).first()
    if api_key is None:
        raise AgentinboxError(
            type="unauthorized",
            message="Invalid API key.",
            status_code=401,
        )

    from .models import _utcnow

    api_key.last_used_at = _utcnow()
    session.add(api_key)
    session.commit()

    org = session.get(Organization, api_key.org_id)
    if org is None:
        raise AgentinboxError(
            type="unauthorized",
            message="API key is not associated with an organization.",
            status_code=401,
        )
    return org
