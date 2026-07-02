"""In-process event broadcaster + SSE endpoint tests."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from agentinbox.events import Broadcaster


async def test_broadcaster_delivers_to_subscriber() -> None:
    bus = Broadcaster()
    events = bus.subscribe("org_1")

    # Kick the generator once so it registers its queue, then publish.
    getter = asyncio.ensure_future(events.__anext__())
    await asyncio.sleep(0.01)
    assert bus.subscriber_count("org_1") == 1

    bus.publish("org_1", {"type": "message.received"})
    event = await asyncio.wait_for(getter, timeout=1.0)
    assert event == {"type": "message.received"}

    # Closing the subscription deregisters it.
    await events.aclose()
    assert bus.subscriber_count("org_1") == 0


def test_broadcaster_is_org_scoped() -> None:
    bus = Broadcaster()
    # No subscribers for org_2 — publishing is a no-op, not an error.
    bus.publish("org_2", {"type": "message.sent"})
    assert bus.subscriber_count("org_2") == 0


def test_events_requires_auth(client: TestClient) -> None:
    resp = client.get("/v1/events")
    assert resp.status_code == 401
