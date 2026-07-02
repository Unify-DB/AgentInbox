"""SDK integration test against a running agentinbox API.

Skipped unless ``AGENTINBOX_TEST_API_KEY`` is set (i.e. a server is available),
so it never fails in environments without a live API.

Run it with::

    AGENTINBOX_TEST_API_KEY=aink_... \
    AGENTINBOX_TEST_BASE_URL=http://localhost:8000 \
    pytest sdk/python/tests
"""

from __future__ import annotations

import os

import pytest

from agentinbox import Client

pytestmark = pytest.mark.skipif(
    not os.getenv("AGENTINBOX_TEST_API_KEY"),
    reason="set AGENTINBOX_TEST_API_KEY to run SDK integration tests against a server",
)


def test_create_send_list() -> None:
    client = Client(
        api_key=os.environ["AGENTINBOX_TEST_API_KEY"],
        base_url=os.getenv("AGENTINBOX_TEST_BASE_URL", "http://localhost:8000"),
    )
    inbox = client.inboxes.create(username=None, display_name="SDK Test")
    assert inbox["id"].startswith("inb_")
    assert "@" in inbox["address"]

    sent = client.messages.send(
        inbox["id"], to="someone@example.com", subject="hi", text="hello from sdk"
    )
    assert sent["id"].startswith("msg_")

    messages = client.messages.list(inbox["id"])
    assert any(m["id"] == sent["id"] for m in messages)

    # No code expected for a fresh inbox.
    assert client.verification_code(inbox["id"]) is None

    client.close()
