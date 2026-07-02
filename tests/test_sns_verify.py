"""Tests for Amazon SNS signature verification + host allowlisting."""

from __future__ import annotations

import base64
import datetime

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

from agentinbox.email.inbound import sns_verify


def _make_cert_and_key() -> tuple[rsa.RSAPrivateKey, bytes]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "sns.amazonaws.com")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime(2020, 1, 1, tzinfo=datetime.UTC))
        .not_valid_after(datetime.datetime(2400, 1, 1, tzinfo=datetime.UTC))
        .sign(key, hashes.SHA256())
    )
    return key, cert.public_bytes(serialization.Encoding.PEM)


def _sign(key: rsa.RSAPrivateKey, canonical: bytes) -> str:
    return base64.b64encode(key.sign(canonical, padding.PKCS1v15(), hashes.SHA1())).decode()


def _notification(**overrides) -> dict:
    payload = {
        "Type": "Notification",
        "MessageId": "id-1",
        "TopicArn": "arn:aws:sns:us-east-1:1:t",
        "Message": "hello",
        "Timestamp": "2026-01-01T00:00:00.000Z",
        "SignatureVersion": "1",
        "SigningCertURL": "https://sns.us-east-1.amazonaws.com/cert.pem",
    }
    payload.update(overrides)
    return payload


def test_is_aws_sns_url():
    assert sns_verify.is_aws_sns_url("https://sns.us-east-1.amazonaws.com/x")
    assert not sns_verify.is_aws_sns_url("https://evil.com/x")
    assert not sns_verify.is_aws_sns_url("http://sns.us-east-1.amazonaws.com/x")  # not https
    assert not sns_verify.is_aws_sns_url("https://sns.us-east-1.amazonaws.com.evil.com/x")
    assert not sns_verify.is_aws_sns_url(None)


def test_verify_accepts_valid_signature():
    key, pem = _make_cert_and_key()
    payload = _notification()
    payload["Signature"] = _sign(key, sns_verify._canonical_string(payload))
    assert sns_verify.verify_sns_message(payload, cert_loader=lambda _url: pem) is True


def test_verify_rejects_tampered_message():
    key, pem = _make_cert_and_key()
    payload = _notification()
    payload["Signature"] = _sign(key, sns_verify._canonical_string(payload))
    payload["Message"] = "tampered-after-signing"
    assert sns_verify.verify_sns_message(payload, cert_loader=lambda _url: pem) is False


def test_verify_rejects_non_aws_cert_url():
    key, pem = _make_cert_and_key()
    payload = _notification(SigningCertURL="https://evil.com/cert.pem")
    payload["Signature"] = _sign(key, sns_verify._canonical_string(payload))
    # Rejected before any fetch because the cert URL isn't an AWS SNS host.
    assert sns_verify.verify_sns_message(payload, cert_loader=lambda _url: pem) is False


def test_verify_rejects_missing_signature():
    _key, pem = _make_cert_and_key()
    assert sns_verify.verify_sns_message(_notification(), cert_loader=lambda _url: pem) is False
