"""Tests for the SSRF outbound-URL guard."""

from __future__ import annotations

from agentinbox.net_guard import is_blocked_ip, validate_outbound_url


def test_blocks_loopback_link_local_and_private():
    for url in (
        "http://127.0.0.1/hook",
        "http://169.254.169.254/latest/meta-data/",  # cloud metadata
        "http://10.0.0.5/hook",
        "http://192.168.1.10/hook",
        "http://[::1]/hook",
    ):
        assert validate_outbound_url(url, allow_private=False) is not None, url


def test_allows_public_ip_literal():
    # Numeric literal → no DNS needed; 8.8.8.8 is public.
    assert validate_outbound_url("https://8.8.8.8/hook", allow_private=False) is None


def test_rejects_non_http_schemes():
    assert validate_outbound_url("ftp://8.8.8.8/x", allow_private=False) is not None
    assert validate_outbound_url("file:///etc/passwd", allow_private=False) is not None
    assert validate_outbound_url("gopher://8.8.8.8/x", allow_private=False) is not None


def test_allow_private_short_circuits_without_dns():
    assert validate_outbound_url("http://127.0.0.1/hook", allow_private=True) is None
    assert validate_outbound_url("http://internal-service.local/x", allow_private=True) is None


def test_is_blocked_ip():
    for blocked in ("127.0.0.1", "169.254.169.254", "10.1.2.3", "192.168.1.1", "::1", "not-an-ip"):
        assert is_blocked_ip(blocked), blocked
    for ok in ("8.8.8.8", "1.1.1.1"):
        assert not is_blocked_ip(ok), ok
