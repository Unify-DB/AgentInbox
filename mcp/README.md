# agentinbox — MCP server

A [Model Context Protocol](https://modelcontextprotocol.io) server that gives
MCP-compatible agents (Claude Desktop, Cursor, etc.) a real email inbox. It
wraps the agentinbox Python SDK. Apache-2.0.

## Tools

| Tool | Args | Returns |
|---|---|---|
| `create_inbox` | `display_name?`, `agent_id?` | `{id, address}` |
| `send_email` | `inbox_id`, `to`, `subject`, `text` | `{id}` |
| `list_messages` | `inbox_id`, `limit?` | list of messages |
| `get_verification_code` | `inbox_id`, `within_seconds?` | `{code, ...}` or `{found: false}` |

## Install

```bash
pip install -e sdk/python      # the SDK it wraps
pip install -e mcp             # this server (pulls in `mcp`)
```

## Configure in Claude Desktop / Cursor

Add this to your MCP config (`claude_desktop_config.json` or Cursor's MCP
settings):

```json
{
  "mcpServers": {
    "agentinbox": {
      "command": "python",
      "args": ["-m", "server"],
      "env": {
        "AGENTINBOX_API_KEY": "aink_your_key_here",
        "AGENTINBOX_BASE_URL": "http://localhost:8000"
      }
    }
  }
}
```

> Tip: use an absolute path for `args` (e.g. `["/abs/path/to/mcp/server.py"]`)
> if the server isn't importable on the agent's `PYTHONPATH`.
