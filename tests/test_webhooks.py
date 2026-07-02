"""Webhook dispatcher and endpoint tests."""

from __future__ import annotations

import httpx
import pytest
from sqlmodel import Session

from agentinbox.models import Organization, WebhookDelivery, WebhookEndpoint
from agentinbox.webhooks import dispatcher


def test_sign_known_vector() -> None:
    # Fixed secret + body must produce this exact signature.
    sig = dispatcher.sign("whsec_test", b'{"hello":"world"}')
    assert sig == "sha256=07ea4d7892d3dc4bae220d9930afa38c458a997b2f716a0a6159e17798be1d28"


@pytest.fixture(name="org")
def org_fixture(session: Session) -> Organization:
    org = Organization(name="wh")
    session.add(org)
    session.commit()
    session.refresh(org)
    return org


def _endpoint(
    session: Session,
    org: Organization,
    *,
    url: str = "https://example.com/hook",
    events: list[str] | None = None,
    active: bool = True,
) -> WebhookEndpoint:
    endpoint = WebhookEndpoint(
        org_id=org.id,
        url=url,
        secret="whsec_x",
        events=events or ["message.received"],
        active=active,
    )
    session.add(endpoint)
    session.commit()
    session.refresh(endpoint)
    return endpoint


def test_emit_only_for_subscribed_active_endpoints(
    session: Session, org: Organization
) -> None:
    subscribed = _endpoint(session, org)
    _endpoint(session, org, events=["other.event"])  # not subscribed
    _endpoint(session, org, active=False)  # inactive

    created = dispatcher.emit(session, org.id, "message.received", {"event": "message.received"})

    assert len(created) == 1
    assert created[0].endpoint_id == subscribed.id
    assert created[0].status == "pending"


def _delivery(session: Session, endpoint: WebhookEndpoint) -> WebhookDelivery:
    delivery = WebhookDelivery(
        endpoint_id=endpoint.id,
        event_type="message.received",
        payload_json={"event": "message.received"},
        status="pending",
    )
    session.add(delivery)
    session.commit()
    session.refresh(delivery)
    return delivery


async def test_attempt_delivery_success(session: Session, org: Organization) -> None:
    endpoint = _endpoint(session, org)
    delivery = _delivery(session, endpoint)

    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["sig"] = request.headers.get(dispatcher.SIGNATURE_HEADER)
        captured["event"] = request.headers.get(dispatcher.EVENT_HEADER)
        captured["body"] = request.content
        return httpx.Response(200)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    result = await dispatcher.attempt_delivery(session, delivery, client=client)
    await client.aclose()

    assert result.status == "success"
    assert result.attempts == 1
    # Signature is computed over the exact bytes sent.
    assert captured["sig"] == dispatcher.sign(endpoint.secret, captured["body"])
    assert captured["event"] == "message.received"


async def test_attempt_delivery_retry_then_success(
    session: Session, org: Organization
) -> None:
    endpoint = _endpoint(session, org)
    delivery = _delivery(session, endpoint)

    state = {"calls": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        return httpx.Response(500 if state["calls"] == 1 else 200)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))

    first = await dispatcher.attempt_delivery(session, delivery, client=client)
    assert first.status == "pending"
    assert first.attempts == 1
    assert first.last_error == "HTTP 500"

    second = await dispatcher.attempt_delivery(session, delivery, client=client)
    await client.aclose()
    assert second.status == "success"
    assert second.attempts == 2


async def test_attempt_delivery_permanent_failure(
    session: Session, org: Organization
) -> None:
    endpoint = _endpoint(session, org)
    delivery = _delivery(session, endpoint)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    for _ in range(dispatcher.MAX_ATTEMPTS):
        await dispatcher.attempt_delivery(session, delivery, client=client)
    await client.aclose()

    session.refresh(delivery)
    assert delivery.status == "failed"
    assert delivery.attempts == dispatcher.MAX_ATTEMPTS


def test_webhook_endpoints_crud(client, api_key: str) -> None:
    headers = {"Authorization": f"Bearer {api_key}"}

    created = client.post(
        "/v1/webhooks",
        json={"url": "https://example.com/hook"},
        headers=headers,
    )
    assert created.status_code == 201
    body = created.json()
    assert body["secret"].startswith("whsec_")
    assert body["events"] == ["message.received"]
    webhook_id = body["id"]

    listed = client.get("/v1/webhooks", headers=headers)
    assert listed.status_code == 200
    entries = listed.json()["data"]
    assert len(entries) == 1
    assert "secret" not in entries[0]  # secret never returned on list

    deleted = client.delete(f"/v1/webhooks/{webhook_id}", headers=headers)
    assert deleted.status_code == 204


def test_create_webhook_requires_auth(client) -> None:
    resp = client.post("/v1/webhooks", json={"url": "https://example.com/hook"})
    assert resp.status_code == 401
