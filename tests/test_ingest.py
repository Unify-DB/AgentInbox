"""Inbound ingest endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import load_fixture

INGEST_SECRET = "change-me"


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def _create_inbox(client: TestClient, api_key: str, username: str = "ava") -> dict:
    return client.post(
        "/v1/inboxes", json={"username": username}, headers=_auth(api_key)
    ).json()


def test_ingest_stores_and_is_retrievable(client: TestClient, api_key: str) -> None:
    inbox = _create_inbox(client, api_key)

    resp = client.post(
        "/internal/ingest",
        params={"recipient": "ava@localhost"},
        content=load_fixture("multipart_alternative.eml"),
        headers={"X-Ingest-Secret": INGEST_SECRET, "Content-Type": "message/rfc822"},
    )
    assert resp.status_code == 202
    body = resp.json()
    assert body["message_id"].startswith("msg_")
    thread_id = body["thread_id"]

    # Retrievable via the thread read endpoint.
    thread = client.get(f"/v1/threads/{thread_id}", headers=_auth(api_key))
    assert thread.status_code == 200
    data = thread.json()
    assert len(data["messages"]) == 1
    message = data["messages"][0]
    assert message["direction"] == "inbound"
    assert message["from_addr"] == "Alice <alice@example.com>"
    assert "plain text" in message["text_body"]

    # And listed under the inbox threads.
    threads = client.get(
        f"/v1/inboxes/{inbox['id']}/threads", headers=_auth(api_key)
    ).json()
    assert threads["data"][0]["message_count"] == 1


def test_ingest_with_attachment(client: TestClient, api_key: str) -> None:
    _create_inbox(client, api_key)
    resp = client.post(
        "/internal/ingest",
        params={"recipient": "ava@localhost"},
        content=load_fixture("with_attachment.eml"),
        headers={"X-Ingest-Secret": INGEST_SECRET},
    )
    assert resp.status_code == 202
    thread = client.get(
        f"/v1/threads/{resp.json()['thread_id']}", headers=_auth(api_key)
    ).json()
    attachments = thread["messages"][0]["attachments"]
    assert len(attachments) == 1
    assert attachments[0]["filename"] == "note.txt"
    assert attachments[0]["size"] == len(b"hello attachment")


def test_ingest_reply_threads_together(client: TestClient, api_key: str) -> None:
    _create_inbox(client, api_key)
    headers = {"X-Ingest-Secret": INGEST_SECRET}

    first = client.post(
        "/internal/ingest",
        params={"recipient": "ava@localhost"},
        content=load_fixture("multipart_alternative.eml"),
        headers=headers,
    ).json()
    reply = client.post(
        "/internal/ingest",
        params={"recipient": "ava@localhost"},
        content=load_fixture("reply.eml"),
        headers=headers,
    ).json()
    assert reply["thread_id"] == first["thread_id"]


def test_ingest_wrong_secret_401(client: TestClient, api_key: str) -> None:
    _create_inbox(client, api_key)
    resp = client.post(
        "/internal/ingest",
        params={"recipient": "ava@localhost"},
        content=load_fixture("reply.eml"),
        headers={"X-Ingest-Secret": "wrong"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["type"] == "unauthorized"


def test_ingest_unknown_recipient_ignored(client: TestClient, api_key: str) -> None:
    resp = client.post(
        "/internal/ingest",
        params={"recipient": "nobody@localhost"},
        content=load_fixture("reply.eml"),
        headers={"X-Ingest-Secret": INGEST_SECRET},
    )
    assert resp.status_code == 202
    assert resp.json() == {"status": "ignored"}
