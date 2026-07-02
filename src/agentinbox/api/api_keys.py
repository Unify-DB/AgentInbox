"""API-key management endpoints (Bearer-auth, org-scoped).

Keys are listed by their non-secret metadata (prefix/name/timestamps). Creating
a key returns the plaintext exactly ONCE; only the sha256 hash and a short
prefix are persisted (see :mod:`agentinbox.auth`).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlmodel import Session, select

from ..auth import generate_api_key, require_api_key
from ..db import get_session
from ..models import ApiKey, Organization

router = APIRouter(prefix="/v1/api-keys", tags=["api-keys"])


class CreateApiKeyRequest(BaseModel):
    """Request body for creating an API key."""

    name: str | None = None


@router.get("")
def list_api_keys(
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[dict]]:
    """List the org's API keys (metadata only; plaintext is never stored)."""
    keys = session.exec(
        select(ApiKey)
        .where(ApiKey.org_id == org.id)
        .order_by(ApiKey.created_at.desc())  # type: ignore[union-attr]
    ).all()
    return {
        "data": [
            {
                "id": key.id,
                "prefix": key.prefix,
                "name": key.name,
                "created_at": key.created_at.isoformat(),
                "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
            }
            for key in keys
        ]
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_api_key(
    body: CreateApiKeyRequest,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict:
    """Create a new API key for the org. The plaintext is returned ONCE."""
    plaintext, key_hash, prefix = generate_api_key()
    key = ApiKey(org_id=org.id, key_hash=key_hash, prefix=prefix, name=body.name)
    session.add(key)
    session.commit()
    session.refresh(key)
    return {"id": key.id, "prefix": key.prefix, "api_key": plaintext}
