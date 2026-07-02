"""MIME parsing: raw bytes -> a normalized :class:`ParsedEmail`.

Uses ``mail-parser`` as the primary parser with a stdlib ``email`` fallback so a
malformed message never crashes ingest. HTML-only messages have their text body
derived via a simple tag-strip.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from email import message_from_bytes
from email.utils import getaddresses
from html.parser import HTMLParser

import mailparser


@dataclass
class Attachment:
    """A decoded attachment part."""

    filename: str | None
    content_type: str | None
    size: int
    payload: bytes


@dataclass
class ParsedEmail:
    """Normalized representation of an inbound email."""

    message_id: str | None = None
    in_reply_to: str | None = None
    references: list[str] = field(default_factory=list)
    from_addr: str = ""
    to_addrs: list[str] = field(default_factory=list)
    cc_addrs: list[str] = field(default_factory=list)
    subject: str | None = None
    text_body: str | None = None
    html_body: str | None = None
    attachments: list[Attachment] = field(default_factory=list)


class _TextExtractor(HTMLParser):
    """Collect human-readable text from HTML, dropping script/style content."""

    _SKIP = {"script", "style", "head", "title"}
    _BLOCK = {"p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BLOCK:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self) -> str:
        return "".join(self._parts)


def html_to_text(html: str) -> str:
    """Convert an HTML body into reasonably clean plain text."""
    extractor = _TextExtractor()
    extractor.feed(html)
    raw = extractor.text()
    # Collapse excess blank lines and trailing whitespace per line.
    lines = [line.strip() for line in raw.splitlines()]
    cleaned: list[str] = []
    for line in lines:
        if line or (cleaned and cleaned[-1]):
            cleaned.append(line)
    return "\n".join(cleaned).strip()


_ON_WROTE = re.compile(r"^On .+ wrote:$")
_ORIGINAL_MESSAGE = re.compile(r"^-{2,}\s*Original Message\s*-{2,}", re.IGNORECASE)
_HEADER_FROM = re.compile(r"^From:\s", re.IGNORECASE)
_HEADER_SENT_TO = re.compile(r"^(Sent|To):\s", re.IGNORECASE)


def strip_quoted(text: str) -> str:
    """Remove replied/quoted tails, returning only the new top portion.

    Cuts at the first of: an ``On ... wrote:`` line, an ``----- Original
    Message -----`` divider, the start of a ``>``-quoted run, or an
    Outlook-style ``From:/Sent:/To:`` header block. Conservative: if stripping
    would remove everything, the original text is returned unchanged.
    """
    if not text:
        return text

    lines = text.splitlines()
    cut: int | None = None

    for i, raw_line in enumerate(lines):
        line = raw_line.strip()

        if _ON_WROTE.match(line) or _ORIGINAL_MESSAGE.match(line):
            cut = i
            break

        # Start of a run of quoted ">" lines.
        if line.startswith(">"):
            cut = i
            break

        # Outlook-style header block: "From:" followed soon by "Sent:"/"To:".
        if _HEADER_FROM.match(line):
            lookahead = [ln.strip() for ln in lines[i + 1 : i + 5]]
            if any(_HEADER_SENT_TO.match(ln) for ln in lookahead):
                cut = i
                break

    if cut is None:
        return text

    stripped = "\n".join(lines[:cut]).strip()
    # Never collapse to nothing — keep the original if stripping ate everything.
    return stripped if stripped else text


def _split_references(value: str | None) -> list[str]:
    """Split a References/In-Reply-To header value into individual Message-IDs."""
    if not value:
        return []
    return [tok for tok in value.replace(",", " ").split() if "@" in tok]


def _addr_list(pairs: list) -> list[str]:
    """Flatten mail-parser ``[(name, addr), ...]`` into a list of addresses."""
    out: list[str] = []
    for item in pairs or []:
        if isinstance(item, (list, tuple)):
            addr = item[1] if len(item) > 1 else item[0]
        else:
            addr = str(item)
        if addr:
            out.append(addr)
    return out


def _first_from(pairs: list) -> str:
    """Render the From header as ``Name <addr>`` (or bare address)."""
    if not pairs:
        return ""
    item = pairs[0]
    if isinstance(item, (list, tuple)):
        name = item[0] if len(item) > 1 else ""
        addr = item[1] if len(item) > 1 else item[0]
    else:
        name, addr = "", str(item)
    return f"{name} <{addr}>" if name else addr


def _decode_attachment_payload(att: dict) -> bytes:
    """Decode a mail-parser attachment dict into raw bytes."""
    payload = att.get("payload", "")
    cte = (att.get("content_transfer_encoding") or "").lower()
    if cte == "base64":
        try:
            return base64.b64decode(payload)
        except (ValueError, TypeError):
            return b""
    if isinstance(payload, bytes):
        return payload
    return str(payload).encode("utf-8", "replace")


def _parse_with_mailparser(raw: bytes) -> ParsedEmail:
    """Primary parse path using mail-parser."""
    m = mailparser.parse_from_bytes(raw)
    headers = m.headers or {}

    text_parts = m.text_plain or []
    html_parts = m.text_html or []
    text_body = "\n".join(p for p in text_parts if p).strip() or None
    html_body = "\n".join(p for p in html_parts if p).strip() or None
    if text_body is None and html_body is not None:
        text_body = html_to_text(html_body) or None

    attachments: list[Attachment] = []
    for att in m.attachments or []:
        data = _decode_attachment_payload(att)
        attachments.append(
            Attachment(
                filename=att.get("filename") or None,
                content_type=att.get("mail_content_type") or None,
                size=len(data),
                payload=data,
            )
        )

    return ParsedEmail(
        message_id=(m.message_id or None),
        in_reply_to=(headers.get("In-Reply-To") or None),
        references=_split_references(headers.get("References")),
        from_addr=_first_from(m.from_),
        to_addrs=_addr_list(m.to),
        cc_addrs=_addr_list(m.cc),
        subject=(m.subject or None),
        text_body=text_body,
        html_body=html_body,
        attachments=attachments,
    )


def _parse_with_stdlib(raw: bytes) -> ParsedEmail:
    """Fallback parse path using the stdlib email package."""
    msg = message_from_bytes(raw)

    text_body: str | None = None
    html_body: str | None = None
    attachments: list[Attachment] = []

    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            ctype = part.get_content_type()
            disposition = (part.get_content_disposition() or "").lower()
            filename = part.get_filename()
            if disposition == "attachment" or filename:
                data = part.get_payload(decode=True) or b""
                attachments.append(
                    Attachment(
                        filename=filename,
                        content_type=ctype,
                        size=len(data),
                        payload=data,
                    )
                )
            elif ctype == "text/plain" and text_body is None:
                text_body = (part.get_payload(decode=True) or b"").decode(
                    part.get_content_charset() or "utf-8", "replace"
                )
            elif ctype == "text/html" and html_body is None:
                html_body = (part.get_payload(decode=True) or b"").decode(
                    part.get_content_charset() or "utf-8", "replace"
                )
    else:
        payload = (msg.get_payload(decode=True) or b"").decode(
            msg.get_content_charset() or "utf-8", "replace"
        )
        if msg.get_content_type() == "text/html":
            html_body = payload
        else:
            text_body = payload

    if text_body is None and html_body is not None:
        text_body = html_to_text(html_body) or None

    to_pairs = getaddresses(msg.get_all("To", []))
    cc_pairs = getaddresses(msg.get_all("Cc", []))
    from_pairs = getaddresses(msg.get_all("From", []))

    return ParsedEmail(
        message_id=(msg.get("Message-ID") or None),
        in_reply_to=(msg.get("In-Reply-To") or None),
        references=_split_references(msg.get("References")),
        from_addr=_first_from(from_pairs),
        to_addrs=[addr for _, addr in to_pairs if addr],
        cc_addrs=[addr for _, addr in cc_pairs if addr],
        subject=(msg.get("Subject") or None),
        text_body=(text_body.strip() if text_body else None),
        html_body=(html_body.strip() if html_body else None),
        attachments=attachments,
    )


def parse(raw: bytes) -> ParsedEmail:
    """Parse raw RFC822 bytes into a :class:`ParsedEmail`.

    Tries mail-parser first and falls back to the stdlib parser on any error.
    The stored ``text_body`` is quote-stripped (the full content remains in the
    raw .eml).
    """
    try:
        parsed = _parse_with_mailparser(raw)
    except Exception:
        parsed = _parse_with_stdlib(raw)

    if parsed.text_body:
        parsed.text_body = strip_quoted(parsed.text_body)
    return parsed
