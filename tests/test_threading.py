"""Threading tests."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from agentinbox.email.parser import ParsedEmail
from agentinbox.email.threading import find_or_create_thread, normalize_subject
from agentinbox.models import Domain, Inbox, Message, Organization


@pytest.fixture(name="inbox")
def inbox_fixture(session: Session) -> Inbox:
    org = Organization(name="t")
    session.add(org)
    session.commit()
    session.refresh(org)

    domain = Domain(
        org_id=org.id, name="localhost", dkim_private_key="x", dkim_public_key="y"
    )
    session.add(domain)
    session.commit()
    session.refresh(domain)

    inbox = Inbox(org_id=org.id, domain_id=domain.id, address="ava@localhost")
    session.add(inbox)
    session.commit()
    session.refresh(inbox)
    return inbox


def _seed_message(session: Session, inbox: Inbox, thread_id: str, msg_id: str) -> None:
    session.add(
        Message(
            thread_id=thread_id,
            inbox_id=inbox.id,
            direction="inbound",
            message_id_header=msg_id,
            from_addr="a@b.com",
            raw_ref="",
        )
    )
    session.commit()


def test_normalize_subject() -> None:
    assert normalize_subject("Re: Hello") == "Hello"
    assert normalize_subject("RE: FWD: Hello") == "Hello"
    assert normalize_subject("Fw: Hi there") == "Hi there"
    assert normalize_subject(None) == ""


def test_reply_matches_parent_thread(session: Session, inbox: Inbox) -> None:
    first = find_or_create_thread(
        session, inbox, ParsedEmail(message_id="<a@x>", subject="Hello")
    )
    _seed_message(session, inbox, first.id, "<a@x>")

    reply = find_or_create_thread(
        session,
        inbox,
        ParsedEmail(message_id="<b@x>", in_reply_to="<a@x>", subject="Re: Hello"),
    )
    assert reply.id == first.id


def test_references_match_parent_thread(session: Session, inbox: Inbox) -> None:
    first = find_or_create_thread(
        session, inbox, ParsedEmail(message_id="<a@x>", subject="Hello")
    )
    _seed_message(session, inbox, first.id, "<a@x>")

    reply = find_or_create_thread(
        session,
        inbox,
        ParsedEmail(message_id="<c@x>", references=["<a@x>"], subject="anything"),
    )
    assert reply.id == first.id


def test_subject_fallback_matches(session: Session, inbox: Inbox) -> None:
    first = find_or_create_thread(
        session, inbox, ParsedEmail(message_id="<a@x>", subject="Project update")
    )
    again = find_or_create_thread(
        session, inbox, ParsedEmail(message_id="<b@x>", subject="Re: Project update")
    )
    assert again.id == first.id


def test_unrelated_subject_creates_new_thread(session: Session, inbox: Inbox) -> None:
    first = find_or_create_thread(
        session, inbox, ParsedEmail(message_id="<a@x>", subject="Topic A")
    )
    other = find_or_create_thread(
        session, inbox, ParsedEmail(message_id="<b@x>", subject="Topic B")
    )
    assert other.id != first.id
