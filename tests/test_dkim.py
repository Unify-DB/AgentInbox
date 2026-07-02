"""Tests for DKIM keypair generation and signing."""

from __future__ import annotations

from email.parser import BytesParser

import dkim as dkimpy

from agentinbox.email.compose import build_mime
from agentinbox.email.dkim import generate_dkim_keypair, sign


def test_generate_keypair_shapes() -> None:
    private_pem, public_b64 = generate_dkim_keypair()
    assert "BEGIN PRIVATE KEY" in private_pem
    # base64 DER public key, non-trivial length.
    assert len(public_b64) > 100


def test_sign_adds_parsable_dkim_signature() -> None:
    private_pem, _ = generate_dkim_keypair()
    raw = build_mime("ava@localhost", "user@example.com", "Hi", "body").as_bytes()

    signed = sign(raw, domain="localhost", selector="agentinbox", private_key_pem=private_pem)

    assert b"DKIM-Signature" in signed
    parsed = BytesParser().parsebytes(signed)
    sig_header = parsed["DKIM-Signature"]
    assert sig_header is not None
    assert "d=localhost" in sig_header.replace(" ", "")
    assert "s=agentinbox" in sig_header.replace(" ", "")


def test_sign_verifies_against_public_key() -> None:
    private_pem, public_b64 = generate_dkim_keypair()
    raw = build_mime("ava@localhost", "user@example.com", "Hi", "body").as_bytes()
    signed = sign(raw, domain="localhost", selector="agentinbox", private_key_pem=private_pem)

    # Resolve the DKIM public key from our stored record instead of DNS.
    def fake_dnsfunc(name: str, timeout: int = 5) -> bytes:
        return f"v=DKIM1; k=rsa; p={public_b64}".encode()

    assert dkimpy.verify(signed, dnsfunc=fake_dnsfunc) is True
