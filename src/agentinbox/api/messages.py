"""Message endpoints: send, reply, list."""

from __future__ import annotations

import re
from email.message import EmailMessage
from email.utils import parseaddr

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlmodel import Session, select

from ..auth import require_api_key
from ..config import get_settings
from ..db import get_session
from ..email.compose import build_mime
from ..email.dkim import sign
from ..email.outbound import get_provider
from ..errors import AgentinboxError
from ..events import publish
from ..models import Domain, Inbox, Message, Organization, Thread

router = APIRouter(prefix="/v1", tags=["messages"])

_RE_PREFIX = re.compile(r"^\s*re\s*:", re.IGNORECASE)


class SendMessageRequest(BaseModel):
    """Request body for sending a message."""

    to: str | list[str]
    subject: str
    text: str
    html: str | None = None
    cc: list[str] | None = None


class ReplyRequest(BaseModel):
    """Request body for replying to an inbound message."""

    text: str
    html: str | None = None


class SendMessageResponse(BaseModel):
    """Response after a successful send."""

    id: str
    thread_id: str
    message_id: str | None
    provider_message_id: str


def _as_list(value: str | list[str] | None) -> list[str]:
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _reply_subject(subject: str | None) -> str:
    """Prefix ``Re: `` exactly once (don't double-prefix existing replies)."""
    base = subject or ""
    if _RE_PREFIX.match(base):
        return base
    return f"Re: {base}".rstrip()


def _require_domain(session: Session, inbox: Inbox) -> Domain:
    domain = session.get(Domain, inbox.domain_id)
    if domain is None:
        raise AgentinboxError(
            type="server_error",
            message="Inbox domain is missing its DKIM key.",
            status_code=500,
        )
    return domain


def _dkim_send(session: Session, inbox: Inbox, mime: EmailMessage, rcpt_to: list[str]) -> str:
    """DKIM-sign ``mime`` with the inbox's domain key and send it.

    :returns: the provider message id.
    """
    domain = _require_domain(session, inbox)
    signed = sign(
        raw_mime=mime.as_bytes(),
        domain=domain.name,
        selector=domain.dkim_selector,
        private_key_pem=domain.dkim_private_key,
    )
    provider = get_provider(get_settings())
    return provider.send(raw_mime=signed, mail_from=inbox.address, rcpt_to=rcpt_to)


def _message_summary(message: Message) -> dict:
    """Compact JSON representation of a message for list views."""
    return {
        "id": message.id,
        "thread_id": message.thread_id,
        "direction": message.direction,
        "from_addr": message.from_addr,
        "to_addrs": message.to_addrs,
        "subject": message.subject,
        "text_body": message.text_body,
        "created_at": message.created_at.isoformat(),
    }


@router.get("/inboxes/{inbox_id}/messages")
def list_messages(
    inbox_id: str,
    direction: str | None = Query(default=None, pattern="^(inbound|outbound)$"),
    limit: int = Query(default=50, ge=1, le=200),
    before: str | None = Query(default=None, description="Message id cursor (exclusive)"),
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict[str, list[dict]]:
    """List messages for an inbox, newest first, with simple cursor pagination."""
    inbox = session.get(Inbox, inbox_id)
    if inbox is None or inbox.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Inbox not found.", status_code=404)

    query = select(Message).where(Message.inbox_id == inbox.id)
    if direction is not None:
        query = query.where(Message.direction == direction)
    if before is not None:
        cursor = session.get(Message, before)
        if cursor is not None:
            query = query.where(Message.created_at < cursor.created_at)

    query = query.order_by(Message.created_at.desc()).limit(limit)  # type: ignore[union-attr]
    messages = session.exec(query).all()
    return {"data": [_message_summary(m) for m in messages]}


@router.post(
    "/inboxes/{inbox_id}/messages",
    status_code=status.HTTP_201_CREATED,
    response_model=SendMessageResponse,
)
def send_message(
    inbox_id: str,
    body: SendMessageRequest,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> SendMessageResponse:
    """Build, DKIM-sign, send, and persist an outbound message."""
    inbox = session.get(Inbox, inbox_id)
    if inbox is None or inbox.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Inbox not found.", status_code=404)

    to_list = _as_list(body.to)
    cc_list = _as_list(body.cc)

    mime = build_mime(
        from_addr=inbox.address,
        to=to_list,
        subject=body.subject,
        text=body.text,
        html=body.html,
        cc=cc_list,
    )
    message_id_header = mime["Message-ID"]
    provider_message_id = _dkim_send(session, inbox, mime, to_list + cc_list)

    thread = Thread(inbox_id=inbox.id, subject=body.subject)
    session.add(thread)
    session.commit()
    session.refresh(thread)

    message = Message(
        thread_id=thread.id,
        inbox_id=inbox.id,
        direction="outbound",
        message_id_header=message_id_header,
        from_addr=inbox.address,
        to_addrs=to_list,
        cc_addrs=cc_list,
        subject=body.subject,
        text_body=body.text,
        html_body=body.html,
        # Outbound raw MIME isn't persisted (inbound stores it; unneeded for sends).
        raw_ref="",
    )
    session.add(message)
    thread.last_message_at = message.created_at
    session.add(thread)
    session.commit()
    session.refresh(message)

    publish(
        org.id,
        {"type": "message.sent", "inbox_id": inbox.id, "thread_id": thread.id},
    )

    return SendMessageResponse(
        id=message.id,
        thread_id=thread.id,
        message_id=message_id_header,
        provider_message_id=provider_message_id,
    )


@router.post(
    "/messages/{message_id}/reply",
    status_code=status.HTTP_201_CREATED,
    response_model=SendMessageResponse,
)
def reply_message(
    message_id: str,
    body: ReplyRequest,
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> SendMessageResponse:
    """Reply to an inbound message, preserving threading headers."""
    original = session.get(Message, message_id)
    if original is None or original.direction != "inbound":
        raise AgentinboxError(type="not_found", message="Message not found.", status_code=404)

    inbox = session.get(Inbox, original.inbox_id)
    if inbox is None or inbox.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Message not found.", status_code=404)

    thread = session.get(Thread, original.thread_id)

    to_addr = parseaddr(original.from_addr)[1] or original.from_addr
    references = " ".join(
        part
        for part in [(original.references_header or "").strip(), original.message_id_header]
        if part
    ).strip()

    mime = build_mime(
        from_addr=inbox.address,
        to=to_addr,
        subject=_reply_subject(original.subject),
        text=body.text,
        html=body.html,
        in_reply_to=original.message_id_header,
        references=references or None,
    )
    message_id_header = mime["Message-ID"]
    provider_message_id = _dkim_send(session, inbox, mime, [to_addr])

    reply = Message(
        thread_id=original.thread_id,
        inbox_id=inbox.id,
        direction="outbound",
        message_id_header=message_id_header,
        in_reply_to=original.message_id_header,
        references_header=references or None,
        from_addr=inbox.address,
        to_addrs=[to_addr],
        subject=_reply_subject(original.subject),
        text_body=body.text,
        html_body=body.html,
        raw_ref="",
    )
    session.add(reply)
    if thread is not None:
        thread.last_message_at = reply.created_at
        session.add(thread)
    session.commit()
    session.refresh(reply)

    publish(
        org.id,
        {"type": "message.sent", "inbox_id": inbox.id, "thread_id": reply.thread_id},
    )

    return SendMessageResponse(
        id=reply.id,
        thread_id=reply.thread_id,
        message_id=message_id_header,
        provider_message_id=provider_message_id,
    )
