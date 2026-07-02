"""Tests for CLI helpers (DNS record formatting, domain provisioning)."""

from __future__ import annotations

from sqlmodel import Session

from agentinbox.cli import build_parser, format_dns_records
from agentinbox.domains import ensure_named_domain


def test_format_dns_records_has_all_four_types() -> None:
    out = format_dns_records("example.com", "agentinbox", "PUBKEY123", "mail.example.com")
    assert "IN MX\t10 mail.example.com." in out
    assert '"v=spf1 include:amazonses.com ~all"' in out
    assert 'agentinbox._domainkey.example.com.\tIN TXT\t"v=DKIM1; k=rsa; p=PUBKEY123"' in out
    assert '_dmarc.example.com.' in out
    assert "v=DMARC1; p=none" in out


def test_parser_registers_print_dns() -> None:
    parser = build_parser()
    args = parser.parse_args(["print-dns", "example.com"])
    assert args.domain == "example.com"


def test_ensure_named_domain_creates_keypair(session: Session) -> None:
    domain = ensure_named_domain(session, "newdomain.test")
    assert domain.name == "newdomain.test"
    assert "BEGIN PRIVATE KEY" in domain.dkim_private_key
    assert len(domain.dkim_public_key) > 100

    # Idempotent: a second call returns the same row.
    again = ensure_named_domain(session, "newdomain.test")
    assert again.id == domain.id
