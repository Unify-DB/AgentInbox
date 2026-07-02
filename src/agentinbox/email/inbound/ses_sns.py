"""SES Inbound + SNS adapter (signature-verified).

Receives Amazon SNS notifications produced by an SES receipt rule and feeds the
email into the same ingest logic used by the SMTP listener.

Security:
- SNS message **signatures are verified** (see :mod:`sns_verify`) so forged
  notifications are rejected. Turn off only for trusted local testing via
  ``VERIFY_SNS_SIGNATURE=false``.
- ``SubscribeURL`` / ``SigningCertURL`` are restricted to ``amazonaws.com`` SNS
  hosts, closing the SSRF an unauthenticated endpoint would otherwise expose.
- An optional ``SNS_TOPIC_ARN`` allowlist rejects notifications from other topics.
"""

from __future__ import annotations

import base64
import json
import logging

import httpx
from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlmodel import Session

from ...config import get_settings
from ...db import get_session
from .sns_verify import is_aws_sns_url, verify_sns_message

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/internal", tags=["internal"])


def _confirm_subscription(payload: dict) -> None:
    """Auto-confirm an SNS subscription by visiting the (AWS-only) SubscribeURL."""
    url = payload.get("SubscribeURL")
    if not is_aws_sns_url(url):
        logger.warning("Refusing to confirm SNS subscription: non-AWS SubscribeURL")
        return
    try:
        httpx.get(url, timeout=10)
        logger.info("Confirmed SNS subscription")
    except httpx.HTTPError as exc:
        logger.error("Failed to confirm SNS subscription: %s", exc)


def _fetch_from_s3(action: dict) -> bytes:
    """Fetch a raw email stored in S3 by an SES S3 receipt action."""
    import boto3  # local import: only needed on the S3 path

    bucket = action["bucketName"]
    key = f"{action.get('objectKeyPrefix', '')}{action['objectKey']}"
    s3 = boto3.client("s3")
    obj = s3.get_object(Bucket=bucket, Key=key)
    return obj["Body"].read()


def _extract_raw(message: dict) -> bytes | None:
    """Return raw RFC822 bytes from an SES notification, or None if unavailable."""
    content = message.get("content")
    if content:
        try:
            return base64.b64decode(content)
        except (ValueError, TypeError):
            return content.encode("utf-8", "replace")
    action = message.get("receipt", {}).get("action", {})
    if action.get("type") == "S3":
        return _fetch_from_s3(action)
    return None


def _ignored(reason: str) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED, content={"status": "ignored", "reason": reason}
    )


def _forbidden(type_: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content={"error": {"type": type_, "message": message}},
    )


@router.post("/ses-sns")
async def ses_sns(
    request: Request,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Handle SNS subscription confirmation and SES inbound notifications."""
    # Import here to avoid a circular import (ingest imports from email/*).
    from ...api.ingest import ingest_email

    settings = get_settings()

    body = await request.body()
    if len(body) > settings.max_inbound_bytes:
        return JSONResponse(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            content={"error": {"type": "too_large", "message": "Payload too large."}},
        )
    try:
        payload = json.loads(body or b"{}")
    except json.JSONDecodeError:
        return _ignored("invalid_json")
    if not isinstance(payload, dict):
        return _ignored("invalid_payload")

    # Optional topic allowlist (defense in depth).
    if settings.sns_topic_arn and payload.get("TopicArn") != settings.sns_topic_arn:
        logger.warning("Rejected SNS message from unexpected TopicArn")
        return _forbidden("forbidden", "Unexpected SNS topic.")

    # Authenticate the message as genuinely from Amazon SNS.
    if settings.verify_sns_signature and not verify_sns_message(payload):
        logger.warning("Rejected SNS message with an invalid signature")
        return _forbidden("invalid_signature", "SNS signature verification failed.")

    msg_type = payload.get("Type")

    if msg_type == "SubscriptionConfirmation":
        _confirm_subscription(payload)
        return JSONResponse(status_code=status.HTTP_200_OK, content={"status": "confirmed"})

    if msg_type == "Notification":
        try:
            message = json.loads(payload.get("Message", "{}"))
        except json.JSONDecodeError:
            return _ignored("invalid_message")
        raw = _extract_raw(message)
        if raw is None:
            return _ignored("no_content")
        recipients = message.get("mail", {}).get("destination", [])
        results = [ingest_email(session, rcpt, raw) for rcpt in recipients]
        return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content={"results": results})

    return _ignored("unhandled_type")
