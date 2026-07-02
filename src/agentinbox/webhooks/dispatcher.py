"""Webhook dispatch: payload building, HMAC signing, delivery, and retries.

The dispatcher is intentionally in-process and dependency-free (no external
queue). Deliveries are tracked in the ``webhook_deliveries`` table and retried
with exponential backoff by a background asyncio loop.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from datetime import timedelta

import httpx
from sqlmodel import Session, select

from ..db import engine
from ..models import (
    Inbox,
    Message,
    Thread,
    WebhookDelivery,
    WebhookEndpoint,
    _utcnow,
)
from ..net_guard import private_targets_allowed, validate_outbound_url

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
EVENT_HEADER = "X-Agentinbox-Event"
SIGNATURE_HEADER = "X-Agentinbox-Signature"
REQUEST_TIMEOUT = 10.0


def build_payload(inbox: Inbox, thread: Thread, message: Message) -> dict:
    """Construct the ``message.received`` event payload."""
    return {
        "event": "message.received",
        "inbox": {"id": inbox.id, "address": inbox.address},
        "thread": {"id": thread.id, "subject": thread.subject},
        "message": {
            "id": message.id,
            "from": message.from_addr,
            "to": message.to_addrs,
            "subject": message.subject,
            "text": message.text_body,
            "created_at": message.created_at.isoformat(),
        },
    }


def sign(secret: str, body_bytes: bytes) -> str:
    """Return ``sha256=<hex hmac>`` of ``body_bytes`` using ``secret``."""
    digest = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def serialize_payload(payload: dict) -> bytes:
    """Serialize a payload to the exact bytes that are sent and signed."""
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def _backoff_seconds(attempts: int) -> int:
    """Exponential backoff capped at one hour."""
    return min(2**attempts, 3600)


async def attempt_delivery(
    session: Session,
    delivery: WebhookDelivery,
    client: httpx.AsyncClient | None = None,
) -> WebhookDelivery:
    """Attempt a single delivery, updating its status/attempts/backoff in place."""
    endpoint = session.get(WebhookEndpoint, delivery.endpoint_id)
    if endpoint is None:
        delivery.status = "failed"
        delivery.last_error = "endpoint no longer exists"
        session.add(delivery)
        session.commit()
        session.refresh(delivery)
        return delivery

    # SSRF guard: never deliver to a private/loopback target in production.
    # Re-checked at delivery time (not only at registration) to defend against
    # DNS rebinding.
    reason = validate_outbound_url(endpoint.url, allow_private=private_targets_allowed())
    if reason is not None:
        delivery.attempts += 1
        delivery.status = "failed"
        delivery.last_error = f"blocked target: {reason}"
        session.add(delivery)
        session.commit()
        session.refresh(delivery)
        return delivery

    body_bytes = serialize_payload(delivery.payload_json)
    headers = {
        "Content-Type": "application/json",
        EVENT_HEADER: delivery.event_type,
        SIGNATURE_HEADER: sign(endpoint.secret, body_bytes),
    }

    delivery.attempts += 1
    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=REQUEST_TIMEOUT)
    try:
        resp = await client.post(endpoint.url, content=body_bytes, headers=headers)
        if 200 <= resp.status_code < 300:
            delivery.status = "success"
            delivery.last_error = None
        else:
            _schedule_retry(delivery, f"HTTP {resp.status_code}")
    except httpx.HTTPError as exc:
        _schedule_retry(delivery, str(exc))
    finally:
        if owns_client:
            await client.aclose()

    session.add(delivery)
    session.commit()
    session.refresh(delivery)
    return delivery


def _schedule_retry(delivery: WebhookDelivery, error: str) -> None:
    """Mark a failed attempt, scheduling a retry or giving up after MAX_ATTEMPTS."""
    delivery.last_error = error
    if delivery.attempts >= MAX_ATTEMPTS:
        delivery.status = "failed"
    else:
        delivery.status = "pending"
        delivery.next_attempt_at = _utcnow() + timedelta(
            seconds=_backoff_seconds(delivery.attempts)
        )


def emit(session: Session, org_id: str, event_type: str, payload: dict) -> list[WebhookDelivery]:
    """Create pending deliveries for subscribed active endpoints and try them now.

    The immediate attempt is scheduled on the running event loop when one is
    available; otherwise the background retry loop will pick it up.
    """
    endpoints = session.exec(
        select(WebhookEndpoint)
        .where(WebhookEndpoint.org_id == org_id)
        .where(WebhookEndpoint.active == True)  # noqa: E712 — SQL boolean comparison
    ).all()

    created: list[WebhookDelivery] = []
    for endpoint in endpoints:
        if event_type not in (endpoint.events or []):
            continue
        delivery = WebhookDelivery(
            endpoint_id=endpoint.id,
            event_type=event_type,
            payload_json=payload,
            status="pending",
            next_attempt_at=_utcnow(),
        )
        session.add(delivery)
        session.commit()
        session.refresh(delivery)
        created.append(delivery)
        _schedule_immediate(delivery.id)

    return created


def _schedule_immediate(delivery_id: str) -> None:
    """Schedule an immediate async attempt if an event loop is running."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    loop.create_task(_run_attempt(delivery_id))


async def _run_attempt(delivery_id: str) -> None:
    """Open a fresh session and attempt a delivery by id."""
    with Session(engine) as session:
        delivery = session.get(WebhookDelivery, delivery_id)
        if delivery is not None and delivery.status == "pending":
            await attempt_delivery(session, delivery)


async def process_due_deliveries() -> int:
    """Attempt all pending deliveries whose ``next_attempt_at`` has passed."""
    with Session(engine) as session:
        due = session.exec(
            select(WebhookDelivery)
            .where(WebhookDelivery.status == "pending")
            .where(WebhookDelivery.next_attempt_at <= _utcnow())
        ).all()
        for delivery in due:
            await attempt_delivery(session, delivery)
        return len(due)


async def retry_loop(interval_seconds: float = 10.0) -> None:
    """Background loop that retries due deliveries roughly every ``interval``."""
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await process_due_deliveries()
        except Exception:  # noqa: BLE001 — loop must never die on a single error
            logger.exception("webhook retry loop iteration failed")
