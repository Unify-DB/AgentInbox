"""Extract one-time / verification codes from message text.

Regex-first and deterministic. An optional LLM fallback exists but is OFF by
default and never raises into the request path.
"""

from __future__ import annotations

import os
import re

from ..config import get_settings

_KEYWORD = re.compile(
    r"(code|verification|otp|passcode|one[- ]?time|confirm|2fa)", re.IGNORECASE
)
# A 4-8 digit code that may contain single spaces/dashes between digits, not
# preceded by '#' or another digit (so order numbers like "#4892011" are skipped).
_DIGIT_GROUP = re.compile(r"(?<![#\d])(\d(?:[\s-]?\d){3,7})(?!\d)")
_GOOGLE = re.compile(r"\bG-(\d{6})\b")

_KEYWORD_WINDOW = 40


def _normalize(token: str) -> str:
    """Strip spaces/dashes inside a matched code."""
    return re.sub(r"[\s-]", "", token)


def _is_valid_code(digits: str) -> bool:
    return digits.isdigit() and 4 <= len(digits) <= 8


def _nearest_to_keyword(text: str) -> str | None:
    """Find the digit group closest to a keyword, within the keyword window."""
    keyword_spans = [m.span() for m in _KEYWORD.finditer(text)]
    if not keyword_spans:
        return None

    best: tuple[int, str] | None = None
    for match in _DIGIT_GROUP.finditer(text):
        d_start, d_end = match.span()
        distance = min(
            min(abs(d_start - k_end), abs(k_start - d_end))
            for k_start, k_end in keyword_spans
        )
        if distance > _KEYWORD_WINDOW:
            continue
        digits = _normalize(match.group(1))
        if not _is_valid_code(digits):
            continue
        if best is None or distance < best[0]:
            best = (distance, digits)
    return best[1] if best else None


def _single_group_fallback(text: str) -> str | None:
    """Short message with exactly one eligible 4-8 digit group."""
    if len(text) >= 200:
        return None
    groups = [_normalize(m.group(1)) for m in _DIGIT_GROUP.finditer(text)]
    groups = [g for g in groups if _is_valid_code(g)]
    if len(groups) == 1:
        return groups[0]
    return None


def extract_code(text: str, html: str | None = None) -> str | None:
    """Extract a verification code from ``text`` (and optionally ``html``).

    Returns the digits-only code, or ``None`` when no confident match is found.
    """
    for candidate in (text, html):
        if not candidate:
            continue

        near = _nearest_to_keyword(candidate)
        if near is not None:
            return near

        google = _GOOGLE.search(candidate)
        if google is not None:
            return google.group(1)

        fallback = _single_group_fallback(candidate)
        if fallback is not None:
            return fallback

    return None


def extract_code_llm(text: str) -> str | None:
    """Optional LLM fallback. OFF unless an API key is set AND the flag is enabled.

    Never raises; returns ``None`` on any error or when disabled.
    """
    settings = get_settings()
    enabled = os.getenv("AGENTINBOX_LLM_CODE_EXTRACTION", "").lower() == "true"
    if not settings.openai_api_key or not enabled:
        return None

    try:  # pragma: no cover - exercised only when explicitly enabled
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        completion = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract the one verification/OTP code from the email. "
                        "Reply with only the code digits, or 'none'."
                    ),
                },
                {"role": "user", "content": text},
            ],
            temperature=0,
        )
        answer = (completion.choices[0].message.content or "").strip()
        digits = _normalize(answer)
        return digits if _is_valid_code(digits) else None
    except Exception:
        return None
