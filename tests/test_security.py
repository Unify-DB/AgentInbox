"""Endpoint-level security tests: webhook SSRF, SNS auth, ingest limits."""

from __future__ import annotations

import pytest

from agentinbox.config import get_settings


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def test_webhook_registration_blocks_private_target(client, api_key, monkeypatch):
    monkeypatch.setattr(get_settings(), "allow_private_webhook_targets", False, raising=False)
    resp = client.post(
        "/v1/webhooks",
        json={"url": "http://169.254.169.254/latest/meta-data/"},
        headers=_auth(api_key),
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["type"] == "invalid_webhook_url"


def test_webhook_registration_allows_public_target(client, api_key, monkeypatch):
    monkeypatch.setattr(get_settings(), "allow_private_webhook_targets", False, raising=False)
    resp = client.post(
        "/v1/webhooks",
        json={"url": "https://8.8.8.8/hook"},  # public IP literal, no DNS needed
        headers=_auth(api_key),
    )
    assert resp.status_code == 201


def test_ses_sns_rejects_unsigned_notification(client):
    # verify_sns_signature defaults True — a forged notification is rejected.
    resp = client.post(
        "/internal/ses-sns",
        json={"Type": "Notification", "Message": "forged", "TopicArn": "x"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["type"] == "invalid_signature"


def test_ingest_rejects_wrong_secret(client):
    resp = client.post(
        "/internal/ingest?recipient=ava@localhost",
        content=b"raw",
        headers={"X-Ingest-Secret": "wrong"},
    )
    assert resp.status_code == 401


def test_ingest_rejects_oversize_payload(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_inbound_bytes", 8, raising=False)
    resp = client.post(
        "/internal/ingest?recipient=ava@localhost",
        content=b"x" * 64,
        headers={"X-Ingest-Secret": get_settings().ingest_shared_secret},
    )
    assert resp.status_code == 413


@pytest.mark.parametrize("bad", ["..", "%2e%2e"])
def test_ingest_secret_constant_time_still_authenticates(client, bad):
    # Sanity: the correct secret still works (compare_digest behaves normally).
    resp = client.post(
        "/internal/ingest?recipient=nobody@localhost",
        content=b"raw",
        headers={"X-Ingest-Secret": get_settings().ingest_shared_secret},
    )
    # Unknown recipient is ignored (202) — proves auth passed.
    assert resp.status_code == 202
