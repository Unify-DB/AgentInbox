"""Thread read endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, func, select

from ..auth import require_api_key
from ..db import get_session
from ..errors import AgentinboxError
from ..models import Attachment, Inbox, Message, Organization, Thread

router = APIRouter(prefix="/v1", tags=["threads"])

_PREVIEW_LEN = 140


def _owned_inbox(session: Session, org: Organization, inbox_id: str) -> Inbox:
    inbox = session.get(Inbox, inbox_id)
    if inbox is None or inbox.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Inbox not found.", status_code=404)
    return inbox


def _owned_thread(session: Session, org: Organization, thread_id: str) -> tuple[Thread, Inbox]:
    thread = session.get(Thread, thread_id)
    if thread is None:
        raise AgentinboxError(type="not_found", message="Thread not found.", status_code=404)
    inbox = session.get(Inbox, thread.inbox_id)
    if inbox is None or inbox.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Thread not found.", status_code=404)
    return thread, inbox


@router.get("/threads")
def list_org_threads(
    limit: int = Query(default=50, ge=1, le=200),
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[dict]]:
    """Org-wide unified inbox: latest threads across ALL of the org's inboxes."""
    threads = session.exec(
        select(Thread)
        .join(Inbox, Inbox.id == Thread.inbox_id)
        .where(Inbox.org_id == org.id)
        .order_by(Thread.last_message_at.desc())  # type: ignore[union-attr]
        .limit(limit)
    ).all()

    data: list[dict] = []
    for thread in threads:
        inbox = session.get(Inbox, thread.inbox_id)
        count = session.exec(
            select(func.count()).select_from(Message).where(Message.thread_id == thread.id)
        ).one()
        latest = session.exec(
            select(Message)
            .where(Message.thread_id == thread.id)
            .order_by(Message.created_at.desc())  # type: ignore[union-attr]
            .limit(1)
        ).first()
        preview = ((latest.text_body or "") if latest else "").strip()[:_PREVIEW_LEN]
        data.append(
            {
                "id": thread.id,
                "inbox_id": thread.inbox_id,
                "inbox_address": inbox.address if inbox else None,
                "subject": thread.subject,
                "last_message_at": thread.last_message_at.isoformat(),
                "preview": preview,
                "message_count": int(count),
            }
        )
    return {"data": data}


@router.get("/inboxes/{inbox_id}/threads")
def list_threads(
    inbox_id: str,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[dict]]:
    """List threads for an inbox with message counts and last activity."""
    inbox = _owned_inbox(session, org, inbox_id)
    threads = session.exec(
        select(Thread)
        .where(Thread.inbox_id == inbox.id)
        .order_by(Thread.last_message_at.desc())  # type: ignore[union-attr]
    ).all()

    data: list[dict] = []
    for thread in threads:
        count = session.exec(
            select(func.count())
            .select_from(Message)
            .where(Message.thread_id == thread.id)
        ).one()
        data.append(
            {
                "id": thread.id,
                "subject": thread.subject,
                "message_count": int(count),
                "last_message_at": thread.last_message_at.isoformat(),
                "created_at": thread.created_at.isoformat(),
            }
        )
    return {"data": data}


@router.get("/threads/{thread_id}")
def get_thread(
    thread_id: str,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict:
    """Return a thread with its ordered messages and attachment metadata."""
    thread, _inbox = _owned_thread(session, org, thread_id)

    messages = session.exec(
        select(Message)
        .where(Message.thread_id == thread.id)
        .order_by(Message.created_at.asc())  # type: ignore[union-attr]
    ).all()

    message_data: list[dict] = []
    for message in messages:
        attachments = session.exec(
            select(Attachment).where(Attachment.message_id == message.id)
        ).all()
        message_data.append(
            {
                "id": message.id,
                "direction": message.direction,
                "from_addr": message.from_addr,
                "to_addrs": message.to_addrs,
                "subject": message.subject,
                "text_body": message.text_body,
                "created_at": message.created_at.isoformat(),
                "attachments": [
                    {
                        "filename": a.filename,
                        "content_type": a.content_type,
                        "size": a.size,
                    }
                    for a in attachments
                ],
            }
        )

    return {
        "id": thread.id,
        "subject": thread.subject,
        "last_message_at": thread.last_message_at.isoformat(),
        "created_at": thread.created_at.isoformat(),
        "messages": message_data,
    }
