"""Webhook endpoint management (Bearer-auth, org-scoped)."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlmodel import Session, select

from ..auth import require_api_key
from ..db import get_session
from ..errors import AgentinboxError
from ..models import Organization, WebhookDelivery, WebhookEndpoint
from ..net_guard import private_targets_allowed, validate_outbound_url

router = APIRouter(prefix="/v1/webhooks", tags=["webhooks"])

WEBHOOK_SECRET_PREFIX = "whsec_"
_DEFAULT_EVENTS = ["message.received"]


def generate_webhook_secret() -> str:
    """Generate a webhook signing secret (``whsec_`` + random token)."""
    return WEBHOOK_SECRET_PREFIX + secrets.token_urlsafe(32)


class CreateWebhookRequest(BaseModel):
    """Request body for registering a webhook."""

    url: str
    events: list[str] | None = None


@router.post("", status_code=status.HTTP_201_CREATED)
def create_webhook(
    body: CreateWebhookRequest,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict:
    """Register a webhook endpoint. The signing secret is returned ONCE."""
    reason = validate_outbound_url(body.url, allow_private=private_targets_allowed())
    if reason is not None:
        raise AgentinboxError(
            type="invalid_webhook_url",
            message=f"Refusing to register webhook: {reason}.",
            status_code=400,
        )
    endpoint = WebhookEndpoint(
        org_id=org.id,
        url=body.url,
        secret=generate_webhook_secret(),
        events=body.events or list(_DEFAULT_EVENTS),
    )
    session.add(endpoint)
    session.commit()
    session.refresh(endpoint)
    return {
        "id": endpoint.id,
        "url": endpoint.url,
        "events": endpoint.events,
        "secret": endpoint.secret,
    }


@router.get("")
def list_webhooks(
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[dict]]:
    """List the org's webhook endpoints (secrets are never returned)."""
    endpoints = session.exec(
        select(WebhookEndpoint).where(WebhookEndpoint.org_id == org.id)
    ).all()
    return {
        "data": [
            {
                "id": e.id,
                "url": e.url,
                "events": e.events,
                "active": e.active,
                "created_at": e.created_at.isoformat(),
            }
            for e in endpoints
        ]
    }


@router.get("/deliveries")
def list_deliveries(
    limit: int = Query(default=50, ge=1, le=200),
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[dict]]:
    """List the org's most recent webhook deliveries, newest first."""
    rows = session.exec(
        select(WebhookDelivery, WebhookEndpoint)
        .join(WebhookEndpoint, WebhookEndpoint.id == WebhookDelivery.endpoint_id)
        .where(WebhookEndpoint.org_id == org.id)
        .order_by(WebhookDelivery.created_at.desc())  # type: ignore[union-attr]
        .limit(limit)
    ).all()
    return {
        "data": [
            {
                "id": delivery.id,
                "endpoint_id": delivery.endpoint_id,
                "url": endpoint.url,
                "event_type": delivery.event_type,
                "status": delivery.status,
                "attempts": delivery.attempts,
                "last_error": delivery.last_error,
                "created_at": delivery.created_at.isoformat(),
            }
            for delivery, endpoint in rows
        ]
    }


@router.delete("/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_webhook(
    webhook_id: str,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> None:
    """Delete a webhook endpoint owned by the org."""
    endpoint = session.get(WebhookEndpoint, webhook_id)
    if endpoint is None or endpoint.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Webhook not found.", status_code=404)
    session.delete(endpoint)
    session.commit()
