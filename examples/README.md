# Examples

## `agent_demo.py` — receive → reason → reply

A ~30-line email agent. It creates an inbox, prints its address, polls for new
inbound mail every 5 seconds, and replies to each new message (using OpenAI when
`OPENAI_API_KEY` is set, otherwise a canned reply).

### Run it

1. Start the stack and create an API key:

```bash
docker compose up -d
docker compose exec api python -m agentinbox.cli bootstrap --name demo
```

2. Install the SDK and run the demo:

```bash
pip install -e sdk/python
export AGENTINBOX_API_KEY=aink_...        # from the bootstrap step
export AGENTINBOX_BASE_URL=http://localhost:8000
export OPENAI_API_KEY=sk-...              # optional; canned reply without it
python examples/agent_demo.py
```

3. Email the printed address (locally, send via the built-in SMTP listener on
   port 2525; in production, from your real mailbox). Watch the demo detect the
   message and reply in-thread.

### Webhook mode

Polling keeps this demo zero-config. To go real-time instead, register a webhook
and reply from your handler:

```python
client.webhooks.create(url="https://your-app.example.com/agentinbox")
```
