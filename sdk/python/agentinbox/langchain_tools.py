"""LangChain tool wrappers for the agentinbox SDK.

``langchain-core`` is an optional dependency; it is imported lazily so the base
SDK has no hard dependency on LangChain.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .client import Client


def get_agentinbox_tools(client: Client) -> list[Any]:
    """Return LangChain ``StructuredTool`` objects backed by ``client``.

    Tools: ``create_inbox``, ``send_email``, ``get_verification_code``. Each has
    an args schema and an LLM-facing description.
    """
    from langchain_core.tools import StructuredTool
    from pydantic import BaseModel, Field

    class CreateInboxArgs(BaseModel):
        display_name: str | None = Field(
            default=None, description="Human-friendly name for the inbox owner."
        )
        agent_id: str | None = Field(
            default=None, description="Your internal id for the agent owning this inbox."
        )

    class SendEmailArgs(BaseModel):
        inbox_id: str = Field(description="The inbox id to send from (e.g. 'inb_...').")
        to: str = Field(description="Recipient email address.")
        subject: str = Field(description="Email subject line.")
        text: str = Field(description="Plain-text body of the email.")

    class VerificationCodeArgs(BaseModel):
        inbox_id: str = Field(description="The inbox id to scan for a code.")
        within_seconds: int = Field(
            default=300, description="How far back to look for a code, in seconds."
        )

    def _create_inbox(display_name: str | None = None, agent_id: str | None = None) -> dict:
        return client.inboxes.create(display_name=display_name, agent_id=agent_id)

    def _send_email(inbox_id: str, to: str, subject: str, text: str) -> dict:
        return client.messages.send(inbox_id, to=to, subject=subject, text=text)

    def _get_verification_code(inbox_id: str, within_seconds: int = 300) -> dict:
        result = client.verification_code(inbox_id, within_seconds=within_seconds)
        return result or {"found": False}

    return [
        StructuredTool.from_function(
            func=_create_inbox,
            name="create_inbox",
            description="Create a new email inbox for an AI agent and return its address.",
            args_schema=CreateInboxArgs,
        ),
        StructuredTool.from_function(
            func=_send_email,
            name="send_email",
            description="Send an email from one of the agent's inboxes.",
            args_schema=SendEmailArgs,
        ),
        StructuredTool.from_function(
            func=_get_verification_code,
            name="get_verification_code",
            description=(
                "Fetch the latest verification/OTP code received by an inbox. "
                "Returns {'found': False} if no code was found."
            ),
            args_schema=VerificationCodeArgs,
        ),
    ]
