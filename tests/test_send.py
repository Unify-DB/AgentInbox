"""Tests for the outbound send endpoint (provider mocked, no network)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from agentinbox.api import messages as messages_module
from agentinbox.email.outbound.base import OutboundProvider


class FakeProvider(OutboundProvider):
    """Records the last send and returns a deterministic id."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def send(self, raw_mime: bytes, mail_from: str, rcpt_to: list[str]) -> str:
        self.calls.append({"raw": raw_mime, "mail_from": mail_from, "rcpt_to": rcpt_to})
        return "provider-msg-123"


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


@pytest.fixture(name="fake_provider")
def fake_provider_fixture(monkeypatch: pytest.MonkeyPatch) -> FakeProvider:
    provider = FakeProvider()
    monkeypatch.setattr(messages_module, "get_provider", lambda _settings: provider)
    return provider


def test_send_message_persists_and_signs(
    client: TestClient, api_key: str, fake_provider: FakeProvider
) -> None:
    inbox = client.post(
        "/v1/inboxes", json={"username": "ava"}, headers=_auth(api_key)
    ).json()

    resp = client.post(
        f"/v1/inboxes/{inbox['id']}/messages",
        json={"to": "user@example.com", "subject": "Hi", "text": "hello"},
        headers=_auth(api_key),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["id"].startswith("msg_")
    assert body["thread_id"].startswith("thr_")
    assert body["provider_message_id"] == "provider-msg-123"
    assert body["message_id"].endswith("@localhost>")

    # The provider received a DKIM-signed message addressed correctly.
    assert len(fake_provider.calls) == 1
    call = fake_provider.calls[0]
    assert call["mail_from"] == "ava@localhost"
    assert call["rcpt_to"] == ["user@example.com"]
    assert b"DKIM-Signature" in call["raw"]


def test_send_to_list_with_cc(
    client: TestClient, api_key: str, fake_provider: FakeProvider
) -> None:
    inbox = client.post(
        "/v1/inboxes", json={"username": "ava"}, headers=_auth(api_key)
    ).json()

    resp = client.post(
        f"/v1/inboxes/{inbox['id']}/messages",
        json={
            "to": ["a@example.com", "b@example.com"],
            "cc": ["c@example.com"],
            "subject": "Hi",
            "text": "hello",
        },
        headers=_auth(api_key),
    )
    assert resp.status_code == 201
    assert fake_provider.calls[0]["rcpt_to"] == [
        "a@example.com",
        "b@example.com",
        "c@example.com",
    ]


def test_send_unknown_inbox_404(
    client: TestClient, api_key: str, fake_provider: FakeProvider
) -> None:
    resp = client.post(
        "/v1/inboxes/inb_missing/messages",
        json={"to": "user@example.com", "subject": "Hi", "text": "hello"},
        headers=_auth(api_key),
    )
    assert resp.status_code == 404


def test_send_requires_auth(client: TestClient) -> None:
    resp = client.post(
        "/v1/inboxes/inb_x/messages",
        json={"to": "user@example.com", "subject": "Hi", "text": "hello"},
    )
    assert resp.status_code == 401
