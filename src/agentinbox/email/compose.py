"""Build outbound MIME messages."""

from __future__ import annotations

from email.message import EmailMessage
from email.utils import formatdate, make_msgid


def _addr_list(value: str | list[str] | None) -> list[str]:
    """Normalize a to/cc value into a list of address strings."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


def build_mime(
    from_addr: str,
    to: str | list[str],
    subject: str,
    text: str,
    html: str | None = None,
    cc: list[str] | None = None,
    in_reply_to: str | None = None,
    references: str | None = None,
) -> EmailMessage:
    """Construct an :class:`EmailMessage` ready for signing and sending.

    Sets ``Message-ID`` (domain derived from ``from_addr``), ``Date`` and
    ``MIME-Version``. When ``html`` is provided the message is
    multipart/alternative (plain text + HTML).
    """
    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = ", ".join(_addr_list(to))
    msg["Subject"] = subject

    cc_list = _addr_list(cc)
    if cc_list:
        msg["Cc"] = ", ".join(cc_list)

    domain = from_addr.rsplit("@", 1)[-1] if "@" in from_addr else "localhost"
    msg["Message-ID"] = make_msgid(domain=domain)
    msg["Date"] = formatdate(localtime=False)

    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    if references:
        msg["References"] = references

    msg.set_content(text)
    if html is not None:
        msg.add_alternative(html, subtype="html")

    return msg
