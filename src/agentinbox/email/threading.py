"""Group inbound messages into conversation threads."""

from __future__ import annotations

import re
from datetime import timedelta

from sqlmodel import Session, select

from ..models import Inbox, Message, Thread, _utcnow
from .parser import ParsedEmail

_SUBJECT_PREFIX = re.compile(r"^\s*(re|fwd|fw)\s*:\s*", re.IGNORECASE)
_SUBJECT_WINDOW = timedelta(days=14)


def normalize_subject(subject: str | None) -> str:
    """Strip leading Re:/Fwd:/Fw: prefixes (repeatedly) and trim."""
    if not subject:
        return ""
    text = subject
    while True:
        stripped = _SUBJECT_PREFIX.sub("", text, count=1)
        if stripped == text:
            break
        text = stripped
    return text.strip()


def _thread_by_references(session: Session, inbox: Inbox, parsed: ParsedEmail) -> Thread | None:
    """Find a thread that contains any referenced Message-ID for this inbox."""
    candidates = [parsed.in_reply_to, *parsed.references]
    refs = [r for r in candidates if r]
    if not refs:
        return None

    parent = session.exec(
        select(Message)
        .where(Message.inbox_id == inbox.id)
        .where(Message.message_id_header.in_(refs))  # type: ignore[union-attr]
    ).first()
    if parent is None:
        return None
    return session.get(Thread, parent.thread_id)


def _thread_by_subject(session: Session, inbox: Inbox, parsed: ParsedEmail) -> Thread | None:
    """Find a recent thread for this inbox with the same normalized subject."""
    normalized = normalize_subject(parsed.subject)
    if not normalized:
        return None

    cutoff = _utcnow() - _SUBJECT_WINDOW
    threads = session.exec(
        select(Thread)
        .where(Thread.inbox_id == inbox.id)
        .order_by(Thread.created_at.desc())  # type: ignore[union-attr]
    ).all()
    for thread in threads:
        created = thread.created_at
        # Compare tz-aware vs naive defensively (SQLite returns naive datetimes).
        if created.tzinfo is None:
            created = created.replace(tzinfo=cutoff.tzinfo)
        if created < cutoff:
            continue
        if normalize_subject(thread.subject) == normalized:
            return thread
    return None


def find_or_create_thread(session: Session, inbox: Inbox, parsed: ParsedEmail) -> Thread:
    """Resolve the thread an inbound message belongs to, creating one if needed.

    Resolution order: References/In-Reply-To match, then a recent same-subject
    match (within 14 days), else a new thread. ``last_message_at`` is always
    refreshed.
    """
    thread = _thread_by_references(session, inbox, parsed)
    if thread is None:
        thread = _thread_by_subject(session, inbox, parsed)
    if thread is None:
        thread = Thread(inbox_id=inbox.id, subject=parsed.subject)
        session.add(thread)
        session.commit()
        session.refresh(thread)

    thread.last_message_at = _utcnow()
    session.add(thread)
    session.commit()
    session.refresh(thread)
    return thread
