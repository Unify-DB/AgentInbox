"""Parser tests against real .eml fixtures."""

from __future__ import annotations

from agentinbox.email.parser import html_to_text, parse

from .conftest import load_fixture


def test_parse_multipart_alternative() -> None:
    parsed = parse(load_fixture("multipart_alternative.eml"))
    assert parsed.message_id == "<alt-1@example.com>"
    assert parsed.subject == "Hello Ava"
    assert parsed.from_addr == "Alice <alice@example.com>"
    assert parsed.to_addrs == ["ava@localhost"]
    assert "plain text" in parsed.text_body
    assert parsed.html_body is not None
    assert "<b>HTML</b>" in parsed.html_body


def test_parse_html_only_derives_text() -> None:
    parsed = parse(load_fixture("html_only.eml"))
    assert parsed.html_body is not None
    assert parsed.text_body is not None
    assert "Only" in parsed.text_body
    assert "HTML" in parsed.text_body
    assert "Second line." in parsed.text_body
    assert "<" not in parsed.text_body  # tags stripped


def test_parse_attachment() -> None:
    parsed = parse(load_fixture("with_attachment.eml"))
    assert "See attachment." in parsed.text_body
    assert len(parsed.attachments) == 1
    att = parsed.attachments[0]
    assert att.filename == "note.txt"
    assert att.payload == b"hello attachment"
    assert att.size == len(b"hello attachment")


def test_parse_reply_headers() -> None:
    parsed = parse(load_fixture("reply.eml"))
    assert parsed.in_reply_to == "<alt-1@example.com>"
    assert parsed.references == ["<alt-1@example.com>"]
    assert parsed.subject == "Re: Hello Ava"


def test_html_to_text_basic() -> None:
    text = html_to_text("<html><body><p>Hi</p><p>There</p></body></html>")
    assert "Hi" in text
    assert "There" in text
    assert "<" not in text
