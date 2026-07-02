"""Assert the MCP server registers the expected tools.

Run with the SDK and `mcp` installed::

    pytest mcp/tests
"""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

SERVER_PATH = Path(__file__).resolve().parents[1] / "server.py"

_spec = importlib.util.spec_from_file_location("agentinbox_mcp_server", SERVER_PATH)
server = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(server)


def test_four_tools_registered() -> None:
    tools = asyncio.run(server.mcp.list_tools())
    names = {tool.name for tool in tools}
    assert names == {
        "create_inbox",
        "send_email",
        "list_messages",
        "get_verification_code",
    }
