"""Built-in SMTP listener that forwards inbound mail to ``/internal/ingest``.

Runs an ``aiosmtpd`` server; on each message it POSTs the raw bytes to the API's
internal ingest endpoint once per envelope recipient. Use
``python -m agentinbox.cli run-smtp`` to launch it.
"""

from __future__ import annotations

import logging
import threading

import httpx
from aiosmtpd.controller import Controller

from ...config import Settings, get_settings
from .base import InboundAdapter

logger = logging.getLogger(__name__)


class _IngestHandler:
    """aiosmtpd handler that relays each recipient's mail to the API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._ingest_url = f"{settings.api_base_url.rstrip('/')}/internal/ingest"

    async def handle_DATA(self, server, session, envelope) -> str:  # noqa: N802
        """Forward the message to the ingest endpoint for each recipient."""
        headers = {
            "X-Ingest-Secret": self._settings.ingest_shared_secret,
            "Content-Type": "message/rfc822",
        }
        async with httpx.AsyncClient(timeout=30) as client:
            for rcpt in envelope.rcpt_tos:
                try:
                    resp = await client.post(
                        self._ingest_url,
                        params={"recipient": rcpt},
                        content=envelope.content,
                        headers=headers,
                    )
                    logger.info("ingest %s -> %s", rcpt, resp.status_code)
                except httpx.HTTPError as exc:
                    logger.error("ingest failed for %s: %s", rcpt, exc)
                    return "451 Requested action aborted: error in processing"
        return "250 Message accepted for delivery"


class SmtpInboundAdapter(InboundAdapter):
    """Runs the aiosmtpd controller and blocks forever."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def start(self) -> None:
        """Bind the SMTP listener and run until interrupted."""
        handler = _IngestHandler(self._settings)
        controller = Controller(
            handler,
            hostname="0.0.0.0",  # noqa: S104 — intentionally listen on all interfaces
            port=self._settings.inbound_smtp_port,
        )
        # Controller runs its own asyncio loop in a background thread; we just
        # block the main thread until interrupted.
        controller.start()
        logger.info("SMTP listener on 0.0.0.0:%s", self._settings.inbound_smtp_port)
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
        finally:
            controller.stop()


def run() -> None:
    """Entrypoint used by ``agentinbox run-smtp``."""
    logging.basicConfig(level=logging.INFO)
    SmtpInboundAdapter().start()
