"""Tests for the dashboard-facing API additions (threads, deliveries, keys, domains)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import load_fixture

INGEST_SECRET = "change-me"


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def _create_inbox(client: TestClient, api_key: str, username: str) -> dict:
    return client.post(
        "/v1/inboxes", json={"username": username}, headers=_auth(api_key)
    ).json()


def _ingest(client: TestClient, address: str, fixture: str = "multipart_alternative.eml") -> dict:
    return client.post(
        "/internal/ingest",
        params={"recipient": address},
        content=load_fixture(fixture),
        headers={"X-Ingest-Secret": INGEST_SECRET},
    ).json()


def test_org_threads_unified_inbox(client: TestClient, api_key: str) -> None:
    a = _create_inbox(client, api_key, "ava")
    b = _create_inbox(client, api_key, "bob")
    _ingest(client, a["address"])
    _ingest(client, b["address"])

    resp = client.get("/v1/threads?limit=50", headers=_auth(api_key))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 2
    first = data[0]
    assert set(first) == {
        "id",
        "inbox_id",
        "inbox_address",
        "subject",
        "last_message_at",
        "preview",
        "message_count",
    }
    assert first["message_count"] == 1
    assert first["inbox_address"] in {a["address"], b["address"]}


def test_org_threads_requires_auth(client: TestClient) -> None:
    assert client.get("/v1/threads").status_code == 401


def test_webhook_deliveries_listed(client: TestClient, api_key: str) -> None:
    # Register a webhook so ingest creates a delivery.
    client.post(
        "/v1/webhooks", json={"url": "https://example.com/hook"}, headers=_auth(api_key)
    )
    inbox = _create_inbox(client, api_key, "hooky")
    _ingest(client, inbox["address"])

    resp = client.get("/v1/webhooks/deliveries", headers=_auth(api_key))
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) == 1
    delivery = data[0]
    assert delivery["event_type"] == "message.received"
    assert delivery["url"] == "https://example.com/hook"
    assert set(delivery) == {
        "id",
        "endpoint_id",
        "url",
        "event_type",
        "status",
        "attempts",
        "last_error",
        "created_at",
    }


def test_webhook_deliveries_requires_auth(client: TestClient) -> None:
    assert client.get("/v1/webhooks/deliveries").status_code == 401


def test_api_keys_list_and_create(client: TestClient, api_key: str) -> None:
    listed = client.get("/v1/api-keys", headers=_auth(api_key))
    assert listed.status_code == 200
    # The bootstrap/test key itself is present.
    assert len(listed.json()["data"]) == 1
    assert "api_key" not in listed.json()["data"][0]

    created = client.post(
        "/v1/api-keys", json={"name": "ci"}, headers=_auth(api_key)
    )
    assert created.status_code == 201
    body = created.json()
    assert body["api_key"].startswith("aink_")
    assert body["prefix"] == body["api_key"][:12]

    # The new key actually works.
    whoami = client.get("/v1/_whoami", headers=_auth(body["api_key"]))
    assert whoami.status_code == 200

    listed_again = client.get("/v1/api-keys", headers=_auth(api_key))
    assert len(listed_again.json()["data"]) == 2


def test_api_keys_requires_auth(client: TestClient) -> None:
    assert client.get("/v1/api-keys").status_code == 401
    assert client.post("/v1/api-keys", json={}).status_code == 401


def test_domains_list_and_dns(client: TestClient, api_key: str) -> None:
    # Creating an inbox provisions the default domain.
    _create_inbox(client, api_key, "dom")

    listed = client.get("/v1/domains", headers=_auth(api_key))
    assert listed.status_code == 200
    domains = listed.json()["data"]
    assert len(domains) == 1
    domain = domains[0]
    assert set(domain) == {"id", "name", "verified", "created_at"}
    assert domain["name"] == "localhost"

    dns = client.get(f"/v1/domains/{domain['id']}/dns", headers=_auth(api_key))
    assert dns.status_code == 200
    records = dns.json()["records"]
    assert "DKIM" in records
    assert "localhost" in records


def test_domains_dns_not_found(client: TestClient, api_key: str) -> None:
    resp = client.get("/v1/domains/dom_missing/dns", headers=_auth(api_key))
    assert resp.status_code == 404
