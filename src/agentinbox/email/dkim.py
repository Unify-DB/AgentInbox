"""DKIM keypair generation and outbound message signing.

Keypairs are RSA-2048. The private key is stored as PEM; the public key as
base64-encoded DER (the value that goes in the ``p=`` field of a DKIM DNS TXT
record). Signing is delegated to ``dkimpy``.
"""

from __future__ import annotations

import base64

import dkim as dkimpy
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

# Headers we cover with the DKIM signature.
_SIGN_HEADERS = [b"From", b"To", b"Subject", b"Date", b"Message-ID"]


def generate_dkim_keypair() -> tuple[str, str]:
    """Generate an RSA-2048 DKIM keypair.

    :returns: ``(private_key_pem, public_key_b64der)`` where the private key is
        a PEM (PKCS#8) string and the public key is base64-encoded DER suitable
        for a DKIM ``p=`` record.
    """
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")

    public_der = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    public_b64 = base64.b64encode(public_der).decode("ascii")

    return private_pem, public_b64


def sign(raw_mime: bytes, domain: str, selector: str, private_key_pem: str) -> bytes:
    """DKIM-sign a raw MIME message.

    Uses relaxed/relaxed canonicalization and returns the original message with a
    prepended ``DKIM-Signature`` header.
    """
    signature = dkimpy.sign(
        message=raw_mime,
        selector=selector.encode("ascii"),
        domain=domain.encode("ascii"),
        privkey=private_key_pem.encode("ascii"),
        include_headers=_SIGN_HEADERS,
        canonicalize=(b"relaxed", b"relaxed"),
    )
    return signature + raw_mime
