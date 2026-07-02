"""Tests for MIME composition."""

from __future__ import annotations

from agentinbox.email.compose import build_mime


def test_build_mime_sets_message_id_and_headers() -> None:
    msg = build_mime(
        from_addr="ava@localhost",
        to="user@example.com",
        subject="Hello",
        text="hi there",
    )
    message_id = msg["Message-ID"]
    assert message_id is not None
    assert message_id.startswith("<") and message_id.endswith(">")
    assert "@localhost" in message_id
    assert msg["Date"] is not None
    assert msg["From"] == "ava@localhost"
    assert msg["To"] == "user@example.com"


def test_build_mime_plain_only_is_not_multipart() -> None:
    msg = build_mime("ava@localhost", "u@example.com", "S", "text body")
    assert not msg.is_multipart()
    assert msg.get_content().strip() == "text body"


def test_build_mime_with_html_is_multipart_alternative() -> None:
    msg = build_mime(
        "ava@localhost",
        ["a@example.com", "b@example.com"],
        "S",
        "plain",
        html="<p>rich</p>",
        cc=["c@example.com"],
    )
    assert msg.is_multipart()
    assert msg.get_content_type() == "multipart/alternative"
    subtypes = {part.get_content_subtype() for part in msg.iter_parts()}
    assert {"plain", "html"} <= subtypes
    assert msg["To"] == "a@example.com, b@example.com"
    assert msg["Cc"] == "c@example.com"
