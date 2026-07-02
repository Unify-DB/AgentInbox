"""Outbound email providers (SES, SMTP) behind a common interface."""

from .base import OutboundProvider, get_provider

__all__ = ["OutboundProvider", "get_provider"]
