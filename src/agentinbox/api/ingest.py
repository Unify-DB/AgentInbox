"""Internal inbound ingest endpoint (called by SMTP/SES adapters)."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlmodel import Session, select

from ..config import get_settings
from ..db import get_session
from ..email.parser import parse
from ..email.storage import save_attachment, save_raw
from ..email.threading import find_or_create_thread
from ..errors import AgentinboxError
from ..events import publish
from ..models import Attachment, Inbox, Message
from ..webhooks.dispatcher import build_payload, emit

router = APIRouter(prefix="/internal", tags=["internal"])


def ingest_email(session: Session, recipient: str, raw: bytes) -> dict:
    """Core inbound ingest: resolve inbox, parse, store, thread, persist.

    :returns: ``{"status": "ignored"}`` for unknown recipients, otherwise
        ``{"message_id": ..., "thread_id": ...}``.
    """
    inbox = session.exec(select(Inbox).where(Inbox.address == recipient)).first()
    if inbox is None:
        return {"status": "ignored"}

    parsed = parse(raw)
    raw_ref = save_raw(parsed.message_id, raw)
    thread = find_or_create_thread(session, inbox, parsed)

    message = Message(
        thread_id=thread.id,
        inbox_id=inbox.id,
        direction="inbound",
        message_id_header=parsed.message_id,
        in_reply_to=parsed.in_reply_to,
        references_header=" ".join(parsed.references) or None,
        from_addr=parsed.from_addr,
        to_addrs=parsed.to_addrs,
        cc_addrs=parsed.cc_addrs,
        subject=parsed.subject,
        text_body=parsed.text_body,
        html_body=parsed.html_body,
        raw_ref=raw_ref,
    )
    session.add(message)
    session.commit()
    session.refresh(message)

    for att in parsed.attachments:
        record = Attachment(
            message_id=message.id,
            filename=att.filename,
            content_type=att.content_type,
            size=att.size,
            storage_ref="",
        )
        session.add(record)
        session.commit()
        session.refresh(record)
        record.storage_ref = save_attachment(record.id, att.payload)
        session.add(record)
        session.commit()

    emit(
        session,
        inbox.org_id,
        "message.received",
        build_payload(inbox, thread, message),
    )

    # Notify any live dashboard SSE subscribers (in-process; single-worker only).
    publish(
        inbox.org_id,
        {
            "type": "message.received",
            "inbox_id": inbox.id,
            "thread_id": thread.id,
        },
    )

    return {"message_id": message.id, "thread_id": thread.id}


def _check_ingest_secret(request: Request) -> None:
    """Validate the X-Ingest-Secret header or raise 401."""
    provided = request.headers.get("X-Ingest-Secret", "")
    expected = get_settings().ingest_shared_secret
    if not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise AgentinboxError(
            type="unauthorized",
            message="Invalid or missing X-Ingest-Secret.",
            status_code=401,
        )


@router.post("/ingest")
async def ingest(
    request: Request,
    recipient: str,
    session: Session = Depends(get_session),
) -> JSONResponse:
    """Accept raw RFC822 bytes for ``recipient`` and ingest them."""
    _check_ingest_secret(request)
    raw = await request.body()
    if len(raw) > get_settings().max_inbound_bytes:
        return JSONResponse(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            content={"error": {"type": "too_large", "message": "Payload too large."}},
        )
    result = ingest_email(session, recipient, raw)
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=result)
