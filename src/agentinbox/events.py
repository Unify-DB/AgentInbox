"""In-process async event broadcaster for real-time dashboard updates.

Subscribers register an :class:`asyncio.Queue` keyed by ``org_id``; publishers
push small event dicts that are fanned out to every live subscriber for that
org. This powers the ``GET /v1/events`` Server-Sent-Events stream.

IMPORTANT — single-worker only. State lives in this process's memory, so it
works when the API runs as a single Uvicorn worker (the default for local dev).
Running multiple workers/replicas would give each its own broadcaster and split
the subscribers; cross-worker fan-out needs a shared bus (e.g. Redis pub/sub)
and is intentionally out of scope for the local stack.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator

# Bounded so a slow/stuck SSE client can never grow memory without limit; once
# full we drop the oldest event for that subscriber (see _publish_to_queue).
_QUEUE_MAXSIZE = 100


class Broadcaster:
    """Fan-out of event dicts to per-org subscriber queues (single process)."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict]]] = defaultdict(set)

    def publish(self, org_id: str, event: dict) -> None:
        """Deliver ``event`` to every current subscriber of ``org_id``.

        Non-blocking and safe to call from sync request handlers. If a
        subscriber's queue is full the oldest event is discarded to make room.
        """
        for queue in list(self._subscribers.get(org_id, ())):
            _publish_to_queue(queue, event)

    async def subscribe(self, org_id: str) -> AsyncIterator[dict]:
        """Yield events published for ``org_id`` until the consumer stops.

        Register with a fresh queue and always deregister on exit so cancelled
        SSE connections don't leak subscribers.
        """
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=_QUEUE_MAXSIZE)
        self._subscribers[org_id].add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers[org_id].discard(queue)
            if not self._subscribers[org_id]:
                self._subscribers.pop(org_id, None)

    def subscriber_count(self, org_id: str) -> int:
        """Number of live subscribers for an org (used in tests)."""
        return len(self._subscribers.get(org_id, ()))


def _publish_to_queue(queue: asyncio.Queue[dict], event: dict) -> None:
    """Enqueue without blocking, dropping the oldest event if the queue is full."""
    try:
        queue.put_nowait(event)
    except asyncio.QueueFull:
        try:
            queue.get_nowait()
        except asyncio.QueueEmpty:
            pass
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            pass


# Process-wide singleton used by publishers and the SSE endpoint.
_broadcaster = Broadcaster()


def get_broadcaster() -> Broadcaster:
    """Return the process-wide :class:`Broadcaster` singleton."""
    return _broadcaster


def publish(org_id: str, event: dict) -> None:
    """Publish ``event`` to the process-wide broadcaster for ``org_id``."""
    _broadcaster.publish(org_id, event)


def subscribe(org_id: str) -> AsyncIterator[dict]:
    """Subscribe to the process-wide broadcaster for ``org_id``."""
    return _broadcaster.subscribe(org_id)
