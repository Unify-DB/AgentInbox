# agentinbox — Python SDK

A thin, synchronous client for the [agentinbox](../../README.md) API: give your
AI agent a real inbox that can send, receive, thread, and pull verification
codes. Apache-2.0.

## Install

```bash
pip install -e sdk/python    # from this repo
# or, once published:
# pip install agentinbox
```

## Usage

```python
from agentinbox import Client

client = Client(api_key="aink_...", base_url="http://localhost:8000")
inbox = client.inboxes.create(username="ava")          # -> {"id", "address", ...}
print("Agent inbox:", inbox["address"])                 # ava@yourdomain.com
client.messages.send(inbox["id"], to="you@example.com", subject="hi", text="hello!")
code = client.verification_code(inbox["id"])            # -> {"code": ...} or None
```

## Reference

| Call | Description |
|---|---|
| `client.inboxes.create(username=None, display_name=None, agent_id=None)` | Create an inbox |
| `client.inboxes.list()` / `.get(id)` / `.delete(id)` | Manage inboxes |
| `client.messages.send(inbox_id, to, subject, text, html=None, cc=None)` | Send mail |
| `client.messages.reply(message_id, text, html=None)` | Reply in-thread |
| `client.messages.list(inbox_id, direction=None, limit=50)` | List messages |
| `client.threads.get(thread_id)` | Fetch a thread + messages |
| `client.webhooks.create(url, events=None)` | Register a webhook |
| `client.verification_code(inbox_id, within_seconds=300)` | Latest code, or `None` |

All calls raise `AgentinboxError` (with `.type`, `.message`, `.status_code`) on
non-2xx responses.

## LangChain

```python
from agentinbox import Client
from agentinbox.langchain_tools import get_agentinbox_tools

tools = get_agentinbox_tools(Client(api_key="aink_..."))
```
