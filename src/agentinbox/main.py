"""FastAPI application factory."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator

from fastapi import Depends, FastAPI

from .api import (
    api_keys,
    codes,
    domains,
    events,
    inboxes,
    ingest,
    messages,
    stats,
    threads,
    webhooks,
)
from .auth import require_api_key
from .email.inbound import ses_sns
from .email.storage import ensure_data_dirs
from .errors import register_error_handlers
from .models import Organization
from .webhooks.dispatcher import retry_loop


@contextlib.asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Start the in-process webhook retry loop for the app's lifetime."""
    ensure_data_dirs()
    task = asyncio.create_task(retry_loop())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    app = FastAPI(title="agentinbox", version="0.1.0", lifespan=_lifespan)

    register_error_handlers(app)

    app.include_router(inboxes.router)
    app.include_router(messages.router)
    app.include_router(threads.router)
    app.include_router(webhooks.router)
    app.include_router(codes.router)
    app.include_router(stats.router)
    app.include_router(api_keys.router)
    app.include_router(domains.router)
    app.include_router(events.router)
    app.include_router(ingest.router)
    app.include_router(ses_sns.router)

    @app.get("/health")
    def health() -> dict[str, str]:
        """Liveness probe."""
        return {"status": "ok"}

    @app.get("/v1/_whoami")
    def whoami(org: Organization = Depends(require_api_key)) -> dict[str, str]:
        """Temporary endpoint to make API-key auth testable end-to-end."""
        return {"org_id": org.id}

    return app
