"""SQLModel database tables: organizations, API keys, domains, inboxes,
threads, messages, attachments, and webhooks."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, Column, Text
from sqlmodel import Field, SQLModel

from .ids import new_id


def _utcnow() -> datetime:
    """Return the current timezone-aware UTC time."""
    return datetime.now(UTC)


class Organization(SQLModel, table=True):
    """A tenant. API keys, inboxes, and webhooks are all scoped to an org."""

    __tablename__ = "organizations"

    id: str = Field(default_factory=lambda: new_id("org"), primary_key=True)
    name: str
    created_at: datetime = Field(default_factory=_utcnow)


class ApiKey(SQLModel, table=True):
    """A hashed API key granting access to a single organization."""

    __tablename__ = "api_keys"

    id: str = Field(default_factory=lambda: new_id("key"), primary_key=True)
    org_id: str = Field(foreign_key="organizations.id", index=True)
    key_hash: str = Field(index=True, unique=True)
    prefix: str
    name: str | None = None
    created_at: datetime = Field(default_factory=_utcnow)
    last_used_at: datetime | None = None


class Domain(SQLModel, table=True):
    """A sending domain with its DKIM keypair.

    The private key is stored as PEM; the public key as base64-encoded DER (the
    value placed in the ``p=`` field of the DKIM DNS TXT record).
    """

    __tablename__ = "domains"

    id: str = Field(default_factory=lambda: new_id("dom"), primary_key=True)
    org_id: str = Field(foreign_key="organizations.id", index=True)
    name: str = Field(index=True)
    dkim_selector: str = "agentinbox"
    dkim_private_key: str = Field(sa_column=Column(Text, nullable=False))
    dkim_public_key: str = Field(sa_column=Column(Text, nullable=False))
    verified: bool = False
    created_at: datetime = Field(default_factory=_utcnow)


class Inbox(SQLModel, table=True):
    """An email address owned by an org that can send and receive mail."""

    __tablename__ = "inboxes"

    id: str = Field(default_factory=lambda: new_id("inb"), primary_key=True)
    org_id: str = Field(foreign_key="organizations.id", index=True)
    domain_id: str = Field(foreign_key="domains.id", index=True)
    address: str = Field(index=True, unique=True)
    display_name: str | None = None
    agent_id: str | None = None
    created_at: datetime = Field(default_factory=_utcnow)


class Thread(SQLModel, table=True):
    """A conversation grouping related inbound/outbound messages for an inbox."""

    __tablename__ = "threads"

    id: str = Field(default_factory=lambda: new_id("thr"), primary_key=True)
    inbox_id: str = Field(foreign_key="inboxes.id", index=True)
    subject: str | None = None
    last_message_at: datetime = Field(default_factory=_utcnow)
    created_at: datetime = Field(default_factory=_utcnow)


class Message(SQLModel, table=True):
    """A single email, inbound or outbound, within a thread."""

    __tablename__ = "messages"

    id: str = Field(default_factory=lambda: new_id("msg"), primary_key=True)
    thread_id: str = Field(foreign_key="threads.id", index=True)
    inbox_id: str = Field(foreign_key="inboxes.id", index=True)
    direction: str  # "inbound" | "outbound"
    message_id_header: str | None = Field(default=None, index=True)
    in_reply_to: str | None = None
    references_header: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    from_addr: str
    to_addrs: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    cc_addrs: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    subject: str | None = None
    text_body: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    html_body: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    raw_ref: str
    created_at: datetime = Field(default_factory=_utcnow)


class Attachment(SQLModel, table=True):
    """File attached to a message; stored on a local volume for the MVP."""

    __tablename__ = "attachments"

    id: str = Field(default_factory=lambda: new_id("att"), primary_key=True)
    message_id: str = Field(foreign_key="messages.id", index=True)
    filename: str | None = None
    content_type: str | None = None
    size: int = 0
    storage_ref: str
    extracted_text: str | None = Field(default=None, sa_column=Column(Text, nullable=True))


class WebhookEndpoint(SQLModel, table=True):
    """A subscriber URL that receives signed event POSTs for an org."""

    __tablename__ = "webhook_endpoints"

    id: str = Field(default_factory=lambda: new_id("whk"), primary_key=True)
    org_id: str = Field(foreign_key="organizations.id", index=True)
    url: str
    secret: str
    events: list[str] = Field(
        default_factory=lambda: ["message.received"], sa_column=Column(JSON)
    )
    active: bool = True
    created_at: datetime = Field(default_factory=_utcnow)


class WebhookDelivery(SQLModel, table=True):
    """A single attempt-tracked delivery of an event to an endpoint."""

    __tablename__ = "webhook_deliveries"

    id: str = Field(default_factory=lambda: new_id("whd"), primary_key=True)
    endpoint_id: str = Field(foreign_key="webhook_endpoints.id", index=True)
    event_type: str
    payload_json: dict = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="pending", index=True)  # "pending"|"success"|"failed"
    attempts: int = 0
    last_error: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    next_attempt_at: datetime = Field(default_factory=_utcnow, index=True)
    created_at: datetime = Field(default_factory=_utcnow)
