"""agentinbox MCP server.

Exposes a handful of agent-friendly tools over the Model Context Protocol,
each wrapping the agentinbox Python SDK. Configuration is read from the
environment: ``AGENTINBOX_API_KEY`` (required) and ``AGENTINBOX_BASE_URL``
(optional, defaults to localhost).
"""

from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from agentinbox import Client

mcp = FastMCP("agentinbox")


def _client() -> Client:
    """Build an SDK client from environment configuration (per call)."""
    api_key = os.environ.get("AGENTINBOX_API_KEY")
    if not api_key:
        raise RuntimeError("AGENTINBOX_API_KEY is not set")
    base_url = os.environ.get("AGENTINBOX_BASE_URL", "http://localhost:8000")
    return Client(api_key=api_key, base_url=base_url)


@mcp.tool()
def create_inbox(display_name: str | None = None, agent_id: str | None = None) -> dict:
    """Create a new email inbox and return its id and address."""
    inbox = _client().inboxes.create(display_name=display_name, agent_id=agent_id)
    return {"id": inbox["id"], "address": inbox["address"]}


@mcp.tool()
def send_email(inbox_id: str, to: str, subject: str, text: str) -> dict:
    """Send an email from an inbox and return the new message id."""
    message = _client().messages.send(inbox_id, to=to, subject=subject, text=text)
    return {"id": message["id"]}


@mcp.tool()
def list_messages(inbox_id: str, limit: int = 50) -> list[dict]:
    """List the most recent messages for an inbox."""
    return _client().messages.list(inbox_id, limit=limit)


@mcp.tool()
def get_verification_code(inbox_id: str, within_seconds: int = 300) -> dict:
    """Return the latest verification code for an inbox, or ``{"found": false}``."""
    result = _client().verification_code(inbox_id, within_seconds=within_seconds)
    return result if result else {"found": False}


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
