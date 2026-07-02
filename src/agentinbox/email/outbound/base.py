"""Outbound provider interface and factory."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...config import Settings


class OutboundProvider(ABC):
    """Sends already-built (and DKIM-signed) raw MIME messages."""

    @abstractmethod
    def send(self, raw_mime: bytes, mail_from: str, rcpt_to: list[str]) -> str:
        """Send a message and return the provider's message id."""
        raise NotImplementedError


def get_provider(settings: Settings) -> OutboundProvider:
    """Return the configured outbound provider instance."""
    if settings.outbound_provider == "ses":
        from .ses import SesProvider

        return SesProvider(settings)
    if settings.outbound_provider == "smtp":
        from .smtp import SmtpProvider

        return SmtpProvider(settings)
    raise ValueError(f"Unknown outbound_provider: {settings.outbound_provider!r}")
