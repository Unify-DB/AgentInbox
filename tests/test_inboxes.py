"""Inbox CRUD endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def test_create_inbox_with_username(client: TestClient, api_key: str) -> None:
    resp = client.post(
        "/v1/inboxes",
        json={"username": "ava", "display_name": "Ava"},
        headers=_auth(api_key),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["id"].startswith("inb_")
    assert body["address"] == "ava@localhost"
    assert body["display_name"] == "Ava"


def test_create_inbox_generates_username(client: TestClient, api_key: str) -> None:
    resp = client.post("/v1/inboxes", json={}, headers=_auth(api_key))
    assert resp.status_code == 201
    assert resp.json()["address"].startswith("agent-")


def test_create_inbox_requires_auth(client: TestClient) -> None:
    resp = client.post("/v1/inboxes", json={"username": "ava"})
    assert resp.status_code == 401
    assert resp.json()["error"]["type"] == "unauthorized"


def test_create_duplicate_address_conflicts(client: TestClient, api_key: str) -> None:
    client.post("/v1/inboxes", json={"username": "dup"}, headers=_auth(api_key))
    resp = client.post("/v1/inboxes", json={"username": "dup"}, headers=_auth(api_key))
    assert resp.status_code == 409
    assert resp.json()["error"]["type"] == "conflict"


def test_list_and_get_inbox(client: TestClient, api_key: str) -> None:
    created = client.post(
        "/v1/inboxes", json={"username": "bob"}, headers=_auth(api_key)
    ).json()

    listed = client.get("/v1/inboxes", headers=_auth(api_key))
    assert listed.status_code == 200
    assert any(i["id"] == created["id"] for i in listed.json()["data"])

    got = client.get(f"/v1/inboxes/{created['id']}", headers=_auth(api_key))
    assert got.status_code == 200
    assert got.json()["address"] == "bob@localhost"


def test_get_missing_inbox_404(client: TestClient, api_key: str) -> None:
    resp = client.get("/v1/inboxes/inb_doesnotexist", headers=_auth(api_key))
    assert resp.status_code == 404
    assert resp.json()["error"]["type"] == "not_found"


def test_delete_inbox(client: TestClient, api_key: str) -> None:
    created = client.post(
        "/v1/inboxes", json={"username": "gone"}, headers=_auth(api_key)
    ).json()

    deleted = client.delete(f"/v1/inboxes/{created['id']}", headers=_auth(api_key))
    assert deleted.status_code == 204

    again = client.delete(f"/v1/inboxes/{created['id']}", headers=_auth(api_key))
    assert again.status_code == 404
