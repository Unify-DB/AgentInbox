"""Reply endpoint and verification-code endpoint tests (provider mocked)."""

from __future__ import annotations

from email.message import EmailMessage

import pytest
from fastapi.testclient import TestClient

from agentinbox.api import messages as messages_module
from agentinbox.email.outbound.base import OutboundProvider

INGEST_SECRET = "change-me"


class FakeProvider(OutboundProvider):
    """Captures sent messages instead of talking to a real provider."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def send(self, raw_mime: bytes, mail_from: str, rcpt_to: list[str]) -> str:
        self.calls.append({"raw": raw_mime, "mail_from": mail_from, "rcpt_to": rcpt_to})
        return "provider-reply-1"


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


@pytest.fixture(name="fake_provider")
def fake_provider_fixture(monkeypatch: pytest.MonkeyPatch) -> FakeProvider:
    provider = FakeProvider()
    monkeypatch.setattr(messages_module, "get_provider", lambda _settings: provider)
    return provider


def _raw_email(from_addr: str, to: str, subject: str, body: str, msg_id: str) -> bytes:
    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to
    msg["Subject"] = subject
    msg["Message-ID"] = msg_id
    msg.set_content(body)
    return msg.as_bytes()


def _ingest(client: TestClient, recipient: str, raw: bytes) -> None:
    resp = client.post(
        "/internal/ingest",
        params={"recipient": recipient},
        content=raw,
        headers={"X-Ingest-Secret": INGEST_SECRET},
    )
    assert resp.status_code == 202


def _inbound_message_id(client: TestClient, api_key: str, thread_id: str) -> str:
    thread = client.get(f"/v1/threads/{thread_id}", headers=_auth(api_key)).json()
    return thread["messages"][0]["id"]


def test_reply_stays_in_thread_with_headers(
    client: TestClient, api_key: str, fake_provider: FakeProvider
) -> None:
    client.post("/v1/inboxes", json={"username": "ava"}, headers=_auth(api_key))

    raw = _raw_email(
        "Alice <alice@example.com>", "ava@localhost", "Hello Ava", "hi", "<orig-1@example.com>"
    )
    ingest = client.post(
        "/internal/ingest",
        params={"recipient": "ava@localhost"},
        content=raw,
        headers={"X-Ingest-Secret": INGEST_SECRET},
    ).json()
    thread_id = ingest["thread_id"]
    msg_id = _inbound_message_id(client, api_key, thread_id)

    resp = client.post(
        f"/v1/messages/{msg_id}/reply",
        json={"text": "Sure, sounds good."},
        headers=_auth(api_key),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["thread_id"] == thread_id  # same thread
    assert body["provider_message_id"] == "provider-reply-1"

    # The outbound MIME has correct threading headers and a single Re: prefix.
    raw_sent = fake_provider.calls[0]["raw"].decode()
    assert "In-Reply-To: <orig-1@example.com>" in raw_sent
    assert "References: <orig-1@example.com>" in raw_sent
    assert "Subject: Re: Hello Ava" in raw_sent
    assert fake_provider.calls[0]["rcpt_to"] == ["alice@example.com"]

    # And it is persisted as an outbound message in the same thread.
    thread = client.get(f"/v1/threads/{thread_id}", headers=_auth(api_key)).json()
    directions = [m["direction"] for m in thread["messages"]]
    assert directions == ["inbound", "outbound"]


def test_reply_to_outbound_is_404(
    client: TestClient, api_key: str, fake_provider: FakeProvider
) -> None:
    inbox = client.post(
        "/v1/inboxes", json={"username": "ava"}, headers=_auth(api_key)
    ).json()
    sent = client.post(
        f"/v1/inboxes/{inbox['id']}/messages",
        json={"to": "x@example.com", "subject": "Hi", "text": "yo"},
        headers=_auth(api_key),
    ).json()
    resp = client.post(
        f"/v1/messages/{sent['id']}/reply",
        json={"text": "no"},
        headers=_auth(api_key),
    )
    assert resp.status_code == 404


def test_reply_requires_auth(client: TestClient) -> None:
    resp = client.post("/v1/messages/msg_x/reply", json={"text": "hi"})
    assert resp.status_code == 401


def test_verification_code_endpoint(client: TestClient, api_key: str) -> None:
    inbox = client.post(
        "/v1/inboxes", json={"username": "ava"}, headers=_auth(api_key)
    ).json()
    raw = _raw_email(
        "noreply@bank.com",
        "ava@localhost",
        "Your code",
        "Your login code is 492013",
        "<code-1@bank.com>",
    )
    _ingest(client, "ava@localhost", raw)

    resp = client.get(
        f"/v1/inboxes/{inbox['id']}/verification-code", headers=_auth(api_key)
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == "492013"
    assert body["message_id"].startswith("msg_")
    assert "extracted_at" in body


def test_verification_code_not_found(client: TestClient, api_key: str) -> None:
    inbox = client.post(
        "/v1/inboxes", json={"username": "ava"}, headers=_auth(api_key)
    ).json()
    raw = _raw_email(
        "friend@example.com",
        "ava@localhost",
        "Lunch?",
        "Want to grab lunch tomorrow?",
        "<nocode-1@example.com>",
    )
    _ingest(client, "ava@localhost", raw)

    resp = client.get(
        f"/v1/inboxes/{inbox['id']}/verification-code", headers=_auth(api_key)
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["type"] == "no_code_found"
