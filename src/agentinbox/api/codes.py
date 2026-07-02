"""Verification-code endpoint."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from ..auth import require_api_key
from ..codes.extractor import extract_code, extract_code_llm
from ..db import get_session
from ..errors import AgentinboxError
from ..models import Inbox, Message, Organization, _utcnow

router = APIRouter(prefix="/v1/inboxes", tags=["codes"])


@router.get("/{inbox_id}/verification-code")
def get_verification_code(
    inbox_id: str,
    within_seconds: int = Query(default=300, ge=1, le=86400),
    org: Organization = Depends(require_api_key),
    session: Session = Depends(get_session),
) -> dict:
    """Return the newest verification code seen for this inbox within the window."""
    inbox = session.get(Inbox, inbox_id)
    if inbox is None or inbox.org_id != org.id:
        raise AgentinboxError(type="not_found", message="Inbox not found.", status_code=404)

    cutoff = _utcnow() - timedelta(seconds=within_seconds)
    messages = session.exec(
        select(Message)
        .where(Message.inbox_id == inbox.id)
        .where(Message.direction == "inbound")
        .order_by(Message.created_at.desc())  # type: ignore[union-attr]
    ).all()

    for message in messages:
        created = message.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=cutoff.tzinfo)
        if created < cutoff:
            break

        code = extract_code(message.text_body or "", message.html_body)
        if code is None:
            code = extract_code_llm(message.text_body or "")
        if code is not None:
            return {
                "code": code,
                "message_id": message.id,
                "extracted_at": _utcnow().isoformat(),
            }

    raise AgentinboxError(
        type="no_code_found",
        message="No verification code found in the requested window.",
        status_code=404,
    )
