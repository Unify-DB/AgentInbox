"""Generic SMTP outbound provider (used for Mailpit / local relays)."""

from __future__ import annotations

import smtplib
from email.parser import BytesParser
from typing import TYPE_CHECKING
from uuid import uuid4

from .base import OutboundProvider

if TYPE_CHECKING:
    from ...config import Settings


def _provider_message_id(raw_mime: bytes) -> str:
    """Use the message's own Message-ID as the provider id, or synthesize one.

    smtplib does not return a provider-side id, so we echo the message's
    ``Message-ID`` header (stripped of angle brackets) for traceability.
    """
    headers = BytesParser().parsebytes(raw_mime)
    mid = headers.get("Message-ID")
    if mid:
        return mid.strip().strip("<>")
    return uuid4().hex


class SmtpProvider(OutboundProvider):
    """Sends raw MIME through an SMTP relay using the configured smtp_* settings."""

    def __init__(self, settings: Settings) -> None:
        if not settings.smtp_host:
            raise ValueError("SMTP_HOST must be set when OUTBOUND_PROVIDER=smtp")
        self._host = settings.smtp_host
        self._port = settings.smtp_port
        self._user = settings.smtp_user
        self._password = settings.smtp_pass

    def send(self, raw_mime: bytes, mail_from: str, rcpt_to: list[str]) -> str:
        """Relay the message via SMTP and return a traceable message id."""
        if self._port == 465:
            client: smtplib.SMTP = smtplib.SMTP_SSL(self._host, self._port, timeout=30)
        else:
            client = smtplib.SMTP(self._host, self._port, timeout=30)

        try:
            client.ehlo()
            if self._port != 465 and client.has_extn("starttls"):
                client.starttls()
                client.ehlo()
            if self._user and self._password:
                client.login(self._user, self._password)
            client.sendmail(mail_from, rcpt_to, raw_mime)
        finally:
            client.quit()

        return _provider_message_id(raw_mime)
