"""Auth tests for the temporary /v1/_whoami endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_whoami_authed_returns_org_id(client: TestClient, api_key: str) -> None:
    resp = client.get("/v1/_whoami", headers={"Authorization": f"Bearer {api_key}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["org_id"].startswith("org_")


def test_whoami_missing_token_401(client: TestClient) -> None:
    resp = client.get("/v1/_whoami")
    assert resp.status_code == 401
    assert resp.json()["error"]["type"] == "unauthorized"


def test_whoami_garbage_token_401(client: TestClient) -> None:
    resp = client.get("/v1/_whoami", headers={"Authorization": "Bearer not-a-real-key"})
    assert resp.status_code == 401
    assert resp.json()["error"]["type"] == "unauthorized"
