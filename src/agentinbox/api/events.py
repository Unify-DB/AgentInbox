"""Server-Sent-Events stream of org events (Bearer-auth, org-scoped).

Authenticated with the standard ``Authorization: Bearer`` header — the Next.js
dashboard proxies to this endpoint server-side and attaches the header, so the
browser's ``EventSource`` (which cannot set headers) never talks to the API
directly.

Single-worker only: events come from the in-process broadcaster
(:mod:`agentinbox.events`). Cross-worker fan-out would need Redis pub/sub.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from ..auth import require_api_key
from ..events import subscribe
from ..models import Organization

router = APIRouter(prefix="/v1", tags=["events"])

# Emit an SSE comment periodically so proxies/clients keep the connection open
# even when no events are flowing.
_HEARTBEAT_SECONDS = 15.0


async def _event_stream(org_id: str) -> AsyncIterator[str]:
    """Yield SSE frames for the org, interleaving heartbeat comments."""
    # Prime the stream so the client's connection opens immediately.
    yield ": connected\n\n"
    events = subscribe(org_id)
    try:
        while True:
            try:
                event = await asyncio.wait_for(events.__anext__(), timeout=_HEARTBEAT_SECONDS)
            except TimeoutError:
                yield ": heartbeat\n\n"
                continue
            yield f"data: {json.dumps(event)}\n\n"
    finally:
        await events.aclose()


@router.get("/events")
async def events(org: Organization = Depends(require_api_key)) -> StreamingResponse:
    """Stream real-time events for the authenticated org as Server-Sent Events."""
    return StreamingResponse(
        _event_stream(org.id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
