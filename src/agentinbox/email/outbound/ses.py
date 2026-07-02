"""AWS SES outbound provider."""

from __future__ import annotations

from typing import TYPE_CHECKING

import boto3

from .base import OutboundProvider

if TYPE_CHECKING:
    from ...config import Settings


class SesProvider(OutboundProvider):
    """Sends raw MIME via the SES ``send_raw_email`` API."""

    def __init__(self, settings: Settings) -> None:
        self._client = boto3.client(
            "ses",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )

    def send(self, raw_mime: bytes, mail_from: str, rcpt_to: list[str]) -> str:
        """Send via SES and return the SES message id."""
        resp = self._client.send_raw_email(
            Source=mail_from,
            Destinations=rcpt_to,
            RawMessage={"Data": raw_mime},
        )
        return resp["MessageId"]
