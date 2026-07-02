"""Time-bucketing unit tests and the /v1/stats/overview endpoint."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from agentinbox.stats import bucket_activity, window_bounds


def _auth(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}"}


def test_window_bounds_24h() -> None:
    now = datetime(2026, 7, 13, 12, 0, tzinfo=UTC)
    start, width = window_bounds("24h", now=now)
    assert start == now - timedelta(hours=24)
    assert width == timedelta(minutes=10)


def test_window_bounds_7d() -> None:
    now = datetime(2026, 7, 13, 12, 0, tzinfo=UTC)
    start, width = window_bounds("7d", now=now)
    assert start == now - timedelta(days=7)
    assert width == timedelta(hours=1)


def test_window_bounds_unknown_raises() -> None:
    with pytest.raises(ValueError):
        window_bounds("30d")


def test_bucket_activity_dense_and_ordered() -> None:
    now = datetime(2026, 7, 13, 12, 0, tzinfo=UTC)
    buckets = bucket_activity("24h", [], [], now=now)
    # 24h / 10min = 144 buckets, plus the current partial bucket = 145.
    assert len(buckets) == 145
    times = [b["bucket"] for b in buckets]
    assert times == sorted(times)
    assert all(b["sent"] == 0 and b["received"] == 0 for b in buckets)


def test_bucket_activity_counts_into_correct_buckets() -> None:
    now = datetime(2026, 7, 13, 12, 0, tzinfo=UTC)
    # One sent 5 minutes ago (current bucket), one received 25 minutes ago.
    sent = [now - timedelta(minutes=5)]
    received = [now - timedelta(minutes=25)]
    buckets = bucket_activity("24h", sent, received, now=now)

    assert sum(b["sent"] for b in buckets) == 1
    assert sum(b["received"] for b in buckets) == 1
    # The sent event (5 min ago) lands in the current in-progress bucket, which is
    # the last dense bucket that actually precedes ``now``.
    assert buckets[-2]["sent"] == 1


def test_bucket_activity_ignores_out_of_window() -> None:
    now = datetime(2026, 7, 13, 12, 0, tzinfo=UTC)
    old = [now - timedelta(hours=48)]
    future = [now + timedelta(hours=1)]
    buckets = bucket_activity("24h", old, future, now=now)
    assert sum(b["sent"] for b in buckets) == 0
    assert sum(b["received"] for b in buckets) == 0


def test_bucket_activity_naive_datetime_treated_as_utc() -> None:
    now = datetime(2026, 7, 13, 12, 0, tzinfo=UTC)
    naive = [datetime(2026, 7, 13, 11, 55)]  # 5 min ago, naive
    buckets = bucket_activity("24h", naive, [], now=now)
    assert sum(b["sent"] for b in buckets) == 1


def test_stats_overview_happy_path(client: TestClient, api_key: str) -> None:
    inbox = client.post(
        "/v1/inboxes", json={"username": "stats"}, headers=_auth(api_key)
    ).json()

    # Ingest one inbound message.
    from .conftest import load_fixture

    client.post(
        "/internal/ingest",
        params={"recipient": inbox["address"]},
        content=load_fixture("multipart_alternative.eml"),
        headers={"X-Ingest-Secret": "change-me"},
    )

    resp = client.get("/v1/stats/overview?window=24h", headers=_auth(api_key))
    assert resp.status_code == 200
    body = resp.json()
    assert body["window"] == "24h"
    assert body["received"] == 1
    assert body["sent"] == 0
    assert body["complained"] == 0
    assert body["bounced"] == 0
    assert body["resources"]["inboxes"] == 1
    assert body["resources"]["domains"] == 1
    assert isinstance(body["activity"], list)
    assert sum(b["received"] for b in body["activity"]) == 1


def test_stats_overview_requires_auth(client: TestClient) -> None:
    resp = client.get("/v1/stats/overview")
    assert resp.status_code == 401


def test_stats_overview_rejects_bad_window(client: TestClient, api_key: str) -> None:
    resp = client.get("/v1/stats/overview?window=30d", headers=_auth(api_key))
    assert resp.status_code == 422
