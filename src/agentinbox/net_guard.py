"""SSRF protection for outbound requests to user-controlled URLs.

Webhook targets are user-supplied, so before we make a request to one we ensure
it doesn't point at a private, loopback, or link-local address (e.g. the cloud
metadata endpoint ``169.254.169.254`` or internal services). In local mode this
is relaxed so developers can send webhooks to ``localhost``.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from .config import get_settings


def is_blocked_ip(ip_str: str) -> bool:
    """True if ``ip_str`` is a private/loopback/link-local/reserved address."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True  # unparseable → treat as unsafe
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _resolve(host: str) -> list[str]:
    """Resolve a hostname to all of its IP addresses (may raise ``OSError``)."""
    return [info[4][0] for info in socket.getaddrinfo(host, None)]


def validate_outbound_url(url: str, *, allow_private: bool) -> str | None:
    """Validate a user-supplied outbound URL.

    :returns: ``None`` if the URL is safe to request, otherwise a human-readable
        reason it was rejected. When ``allow_private`` is True the private-address
        check is skipped (and no DNS resolution happens) — used in local mode.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return "URL scheme must be http or https"
    host = parsed.hostname
    if not host:
        return "URL has no host"
    if allow_private:
        return None
    try:
        ips = _resolve(host)
    except OSError:
        return "host could not be resolved"
    if not ips:
        return "host could not be resolved"
    for ip in ips:
        if is_blocked_ip(ip):
            return f"host resolves to a blocked address ({ip})"
    return None


def private_targets_allowed() -> bool:
    """Whether private/loopback webhook targets are permitted.

    Honors an explicit ``ALLOW_PRIVATE_WEBHOOK_TARGETS`` setting; otherwise
    allows them in local mode and blocks them in production.
    """
    settings = get_settings()
    if settings.allow_private_webhook_targets is not None:
        return settings.allow_private_webhook_targets
    # Lazy import to avoid any import cycle at module load.
    from .preflight import detect_mode

    return detect_mode(settings) != "production"
