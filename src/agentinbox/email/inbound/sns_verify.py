"""Verify Amazon SNS message signatures for the SES inbound webhook.

An unauthenticated ``/internal/ses-sns`` endpoint would let anyone forge inbound
email and would expose an SSRF via the ``SubscribeURL`` / ``SigningCertURL``
fields. This module:

* restricts those URLs to genuine ``sns.<region>.amazonaws.com`` hosts, and
* verifies the RSA signature SNS attaches to every message, using the public
  certificate SNS publishes.

See the AWS docs "Verifying the signatures of Amazon SNS messages".
"""

from __future__ import annotations

import base64
import re
from functools import lru_cache
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.x509 import load_pem_x509_certificate

_AWS_SNS_HOST = re.compile(r"^sns\.[a-z0-9-]+\.amazonaws\.com$")

# Keys included in the string-to-sign, in order, per SNS message type.
_SIGNED_KEYS: dict[str, list[str]] = {
    "Notification": ["Message", "MessageId", "Subject", "Timestamp", "TopicArn", "Type"],
    "SubscriptionConfirmation": [
        "Message", "MessageId", "SubscribeURL", "Timestamp", "Token", "TopicArn", "Type",
    ],
    "UnsubscribeConfirmation": [
        "Message", "MessageId", "SubscribeURL", "Timestamp", "Token", "TopicArn", "Type",
    ],
}


def is_aws_sns_url(url: str | None) -> bool:
    """True only for ``https://sns.<region>.amazonaws.com/...`` URLs."""
    if not url:
        return False
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname is not None
        and bool(_AWS_SNS_HOST.match(parsed.hostname))
    )


def _canonical_string(payload: dict) -> bytes | None:
    """Build the SNS canonical string-to-sign, or None for an unknown type."""
    keys = _SIGNED_KEYS.get(payload.get("Type", ""))
    if keys is None:
        return None
    parts: list[str] = []
    for key in keys:
        if key not in payload:
            continue  # e.g. Subject is optional
        parts.append(key)
        parts.append(str(payload[key]))
    return ("\n".join(parts) + "\n").encode("utf-8")


@lru_cache(maxsize=16)
def _fetch_cert(url: str) -> bytes:
    """Fetch (and cache) an SNS signing certificate. Only called for AWS URLs."""
    resp = httpx.get(url, timeout=10)
    resp.raise_for_status()
    return resp.content


def verify_sns_message(payload: dict, cert_loader=_fetch_cert) -> bool:
    """Return True iff ``payload`` carries a valid Amazon SNS signature.

    ``cert_loader`` is injectable for testing; the default fetches (and caches)
    the certificate from the ``SigningCertURL`` — but only after validating that
    URL points at an AWS SNS host, so this never becomes an SSRF vector.
    """
    cert_url = payload.get("SigningCertURL") or payload.get("SigningCertUrl")
    if not is_aws_sns_url(cert_url):
        return False
    signature_b64 = payload.get("Signature")
    if not signature_b64:
        return False
    canonical = _canonical_string(payload)
    if canonical is None:
        return False
    try:
        signature = base64.b64decode(signature_b64)
        cert = load_pem_x509_certificate(cert_loader(cert_url))
        algorithm = (
            hashes.SHA256() if str(payload.get("SignatureVersion", "1")) == "2" else hashes.SHA1()
        )
        cert.public_key().verify(signature, canonical, padding.PKCS1v15(), algorithm)
        return True
    except Exception:  # noqa: BLE001 — any failure means "not verified"
        return False
