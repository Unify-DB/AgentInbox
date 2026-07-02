"""Verification-code extraction and quote-stripping tests."""

from __future__ import annotations

import pytest

from agentinbox.codes.extractor import extract_code
from agentinbox.email.parser import strip_quoted


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Your login code is 492013", "492013"),
        ("G-839201 is your Google verification code", "839201"),
        ("OTP: 8821", "8821"),
        ("Enter 123 456 to confirm", "123456"),
        ("Verification code\n\n55293\n\nexpires in 10 min", "55293"),
        ("Your order #4892011 shipped", None),
    ],
)
def test_extract_code(text: str, expected: str | None) -> None:
    assert extract_code(text) == expected


def test_strip_quoted_real_reply_chain() -> None:
    text = (
        "Thanks, that works for me!\n"
        "\n"
        "On Mon, Jun 1, 2026 at 9:00 AM Alice <alice@example.com> wrote:\n"
        "> Are you free Monday?\n"
        "> -- Alice\n"
    )
    stripped = strip_quoted(text)
    assert stripped == "Thanks, that works for me!"
    assert "Alice" not in stripped


def test_strip_quoted_original_message_divider() -> None:
    text = (
        "Here is my answer.\n"
        "\n"
        "-----Original Message-----\n"
        "From: bob@example.com\n"
        "Old content here.\n"
    )
    assert strip_quoted(text) == "Here is my answer."


def test_strip_quoted_outlook_header_block() -> None:
    text = (
        "See below.\n"
        "\n"
        "From: Carol <carol@example.com>\n"
        "Sent: Monday\n"
        "To: me@example.com\n"
        "Subject: Old\n"
        "Quoted body.\n"
    )
    assert strip_quoted(text) == "See below."


def test_strip_quoted_keeps_original_when_all_quoted() -> None:
    # A quote-only message must not be reduced to empty.
    text = "> just a quoted line\n> another quoted line"
    assert strip_quoted(text) == text
