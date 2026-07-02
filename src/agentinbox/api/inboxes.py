"""Inbox CRUD endpoints (Bearer-auth, org-scoped)."""

from __future__ import annotations

import secrets
import string

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlmodel import Session, select

from ..auth import require_api_key
from ..config import get_settings
from ..db import get_session
from ..domains import ensure_default_domain
from ..errors import AgentinboxError
from ..models import Inbox, Organization

router = APIRouter(prefix="/v1/inboxes", tags=["inboxes"])

_LOCAL_PART_ALPHABET = string.ascii_lowercase + string.digits


class CreateInboxRequest(BaseModel):
    """Request body for creating an inbox."""

    username: str | None = None
    display_name: str | None = None
    agent_id: str | None = None


class InboxResponse(BaseModel):
    """Public representation of an inbox."""

    id: str
    address: str
    display_name: str | None
    agent_id: str | None
    created_at: str

    @classmethod
    def from_model(cls, inbox: Inbox) -> InboxResponse:
        return cls(
            id=inbox.id,
            address=inbox.address,
            display_name=inbox.display_name,
            agent_id=inbox.agent_id,
            created_at=inbox.created_at.isoformat(),
        )


def _random_local_part() -> str:
    """Generate a short random local-part like ``agent-x1y2z3``."""
    suffix = "".join(secrets.choice(_LOCAL_PART_ALPHABET) for _ in range(6))
    return f"agent-{suffix}"


def _get_owned_inbox(session: Session, org: Organization, inbox_id: str) -> Inbox:
    """Fetch an inbox scoped to the org or raise 404."""
    inbox = session.get(Inbox, inbox_id)
    if inbox is None or inbox.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Inbox not found.", status_code=404)
    return inbox


@router.post("", status_code=status.HTTP_201_CREATED, response_model=InboxResponse)
def create_inbox(
    body: CreateInboxRequest,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> InboxResponse:
    """Create an inbox for the org on the default domain."""
    settings = get_settings()
    domain = ensure_default_domain(session, org.id)

    username = body.username or _random_local_part()
    address = f"{username}@{settings.default_domain}"

    existing = session.exec(select(Inbox).where(Inbox.address == address)).first()
    if existing is not None:
        raise AgentinboxError(
            type="conflict",
            message=f"Address {address} already exists.",
            status_code=409,
        )

    inbox = Inbox(
        org_id=org.id,
        domain_id=domain.id,
        address=address,
        display_name=body.display_name,
        agent_id=body.agent_id,
    )
    session.add(inbox)
    session.commit()
    session.refresh(inbox)
    return InboxResponse.from_model(inbox)


@router.get("")
def list_inboxes(
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[InboxResponse]]:
    """List the org's inboxes."""
    inboxes = session.exec(select(Inbox).where(Inbox.org_id == org.id)).all()
    return {"data": [InboxResponse.from_model(i) for i in inboxes]}


@router.get("/{inbox_id}", response_model=InboxResponse)
def get_inbox(
    inbox_id: str,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> InboxResponse:
    """Get a single inbox owned by the org."""
    inbox = _get_owned_inbox(session, org, inbox_id)
    return InboxResponse.from_model(inbox)


@router.delete("/{inbox_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_inbox(
    inbox_id: str,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> None:
    """Delete an inbox owned by the org."""
    inbox = _get_owned_inbox(session, org, inbox_id)
    session.delete(inbox)
    session.commit()
