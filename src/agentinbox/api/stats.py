"""Dashboard overview stats (Bearer-auth, org-scoped)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, func, select

from ..auth import require_api_key
from ..db import get_session
from ..models import Domain, Inbox, Message, Organization, WebhookEndpoint
from ..stats import bucket_activity, window_bounds

router = APIRouter(prefix="/v1/stats", tags=["stats"])


@router.get("/overview")
def stats_overview(
    window: str = Query(default="24h", pattern="^(24h|7d)$"),
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict:
    """Aggregate send/receive counts, an activity time-series, and resource totals.

    ``complained`` and ``bounced`` are placeholders (bounce/complaint tracking is
    not implemented yet) and always return ``0``.
    """
    start, _ = window_bounds(window)

    # Message timestamps within the window, scoped to the org via the inbox join.
    def _times(direction: str) -> list:
        rows = session.exec(
            select(Message.created_at)
            .join(Inbox, Inbox.id == Message.inbox_id)
            .where(Inbox.org_id == org.id)
            .where(Message.direction == direction)
            .where(Message.created_at >= start)
        ).all()
        return list(rows)

    sent_times = _times("outbound")
    received_times = _times("inbound")

    inbox_count = session.exec(
        select(func.count()).select_from(Inbox).where(Inbox.org_id == org.id)
    ).one()
    domain_count = session.exec(
        select(func.count()).select_from(Domain).where(Domain.org_id == org.id)
    ).one()
    webhook_count = session.exec(
        select(func.count())
        .select_from(WebhookEndpoint)
        .where(WebhookEndpoint.org_id == org.id)
    ).one()

    return {
        "window": window,
        "sent": len(sent_times),
        "received": len(received_times),
        "complained": 0,  # not tracked yet — placeholder
        "bounced": 0,  # not tracked yet — placeholder
        "activity": bucket_activity(window, sent_times, received_times),
        "resources": {
            "inboxes": int(inbox_count),
            "domains": int(domain_count),
            "webhooks": int(webhook_count),
        },
    }
