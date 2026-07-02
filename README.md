# agentinbox

**One API call gives your AI agent a real inbox** — one that can send, receive,
hold a threaded conversation, fire real-time webhooks, and pull verification
codes. No OAuth, no mailbox-provider lock-in. Open source and self-hostable,
riding your own AWS SES (or any SMTP relay) for deliverability.

```python
from agentinbox import Client

client = Client(api_key="aink_...")
inbox = client.inboxes.create(username="ava")        # -> ava@yourdomain.com
client.messages.send(inbox["id"], to="you@example.com", subject="hi", text="hello from my agent!")
code = client.verification_code(inbox["id"])          # latest OTP, or None
```

## Features

- **Programmatic inboxes** — create/destroy real email addresses via one API call.
- **Two-way + threading** — send, receive, reply; messages grouped into threads.
- **Real-time webhooks** — signed `message.received` POSTs with retry/backoff.
- **Real-time web dashboard** — a Next.js UI with a unified inbox, live activity
  charts, and management for inboxes, domains, webhooks, and API keys. Updates
  instantly over Server-Sent Events.
- **Verification-code extraction** — pull OTPs/2FA codes deterministically.
- **No OAuth** — bearer API keys, hashed at rest, scoped to an org.
- **BYO-deliverability** — pluggable outbound (SES or SMTP) and inbound
  (built-in SMTP listener or SES + SNS).

## Three ways to run it

| | What you get | How |
|---|---|---|
| **1. Local (dev)** | The full stack on your machine with **simulated mail** — a live dashboard, the complete send/receive/thread/webhook/code pipeline, outbound captured by Mailpit. Perfect for building & testing. | `./start.sh` (below) |
| **2. Self-host (production)** | The same product sending & receiving **real email**, on your own AWS + domain. | Follow **[DEPLOY.md](DEPLOY.md)** |
| **3. Managed** | We run it for you — pre-warmed deliverability, zero ops. | **contact@trymiles.ai** |

> Local mode does **not** touch the real internet: outbound goes to Mailpit and
> inbound is only what you inject locally. Real email requires a domain + public
> host + SES — that's what [DEPLOY.md](DEPLOY.md) sets up.

## Quickstart (local)

Requires **Docker**. One command brings up api + postgres + dashboard + the local
mail plumbing, validates your env, and prints an API key.

```bash
git clone https://github.com/Unify-DB/AgentInbox.git agentinbox && cd agentinbox
./start.sh
```

`start.sh` copies `.env.example` → `.env` (local defaults work as-is), builds,
starts everything, waits for health, and prints:

```
✓ agentinbox is live 🎉
  API:        http://localhost:8000   (docs at /docs)
  Dashboard:  http://localhost:3000   (log in with the API key above)
  Mailpit UI: http://localhost:8025   (captured outbound mail)
```

Send a test email into an inbox (the local SMTP listener is on port 2525):

```bash
python -c "import smtplib; from email.message import EmailMessage; \
m=EmailMessage(); m['From']='you@test.com'; m['To']='ava@localhost'; \
m['Subject']='Hello'; m.set_content('are you open to a new role? code 771320'); \
s=smtplib.SMTP('localhost',2525); s.send_message(m); s.quit()"
```

Open **http://localhost:3000**, paste the API key, and watch the Overview update
live as the message lands. Try the autonomous agent:

```bash
pip install -e sdk/python
AGENTINBOX_API_KEY=aink_... python examples/agent_demo.py
```

Stop with `docker compose down` (add `-v` to wipe data).

### Web dashboard

The dashboard is a thin Next.js app: your API key is stored in an httpOnly
cookie and every request is proxied server-side, so the key is never exposed to
browser JavaScript and the browser never calls the API directly. It shows a live
Overview (sent/received, activity chart, unified inbox over SSE) and lets you
manage inboxes, threads, webhooks (with a delivery log), API keys, and domains.

## Architecture

```
INBOUND
  sender ──▶ MX ──▶ SMTP listener ──▶ POST /internal/ingest
                     (or SES Inbound ─▶ SNS ─▶ /internal/ses-sns, signature-verified)
                                         │
                          parse ─▶ thread ─▶ store ─▶ emit webhook ──▶ your agent
                                                            └──▶ dashboard (SSE)
OUTBOUND
  POST /v1/.../messages ─▶ build MIME ─▶ DKIM sign ─▶ provider (SES | SMTP) ─▶ recipient
```

## API reference

All `/v1/*` routes require `Authorization: Bearer <api_key>`.

| Method | Route | Body | Response |
|---|---|---|---|
| POST | `/v1/inboxes` | `{username?, display_name?, agent_id?}` | `{id, address, ...}` |
| GET | `/v1/inboxes` · `/v1/inboxes/{id}` | — | inbox(es) |
| DELETE | `/v1/inboxes/{id}` | — | `204` |
| POST | `/v1/inboxes/{id}/messages` | `{to, subject, text, html?, cc?}` | `{id, thread_id, message_id, provider_message_id}` |
| POST | `/v1/messages/{id}/reply` | `{text, html?}` | same |
| GET | `/v1/inboxes/{id}/messages` | `?direction=&limit=&before=` | `{data:[...]}` |
| GET | `/v1/inboxes/{id}/threads` · `/v1/threads/{id}` | — | threads |
| GET | `/v1/inboxes/{id}/verification-code` | `?within_seconds=300` | `{code, message_id, extracted_at}` or `404` |
| POST | `/v1/webhooks` · GET · DELETE | `{url, events?}` | endpoint (secret shown once) |
| GET | `/v1/stats/overview` | `?window=24h\|7d` | dashboard stats |
| GET | `/v1/events` | — | Server-Sent Events stream |
| POST | `/internal/ingest` | raw RFC822, `?recipient=` | `202` (auth via `X-Ingest-Secret`) |
| POST | `/internal/ses-sns` | SNS notification | `200/202` (SNS signature verified) |

**Webhook event** (`message.received`) is a JSON POST signed with
`X-Agentinbox-Signature: sha256=<hmac>` and an `X-Agentinbox-Event` header.

## Configuration

`.env.example` is documented and LOCAL-ready — copy it and you're set. Production
values are marked `[prod]` there, with the full walkthrough in **[DEPLOY.md](DEPLOY.md)**.
Key variables: `DATABASE_URL`, `API_BASE_URL`, `DEFAULT_DOMAIN`,
`OUTBOUND_PROVIDER` (`smtp`|`ses`), `INBOUND_ADAPTER` (`smtp`|`ses`),
`INGEST_SHARED_SECRET`, and the AWS SES creds for production.

## Contributing

Issues and PRs welcome. Run `pytest` (server), the SDK/MCP suites under
`sdk/python/tests` and `mcp/tests`, and `ruff` for lint.

## License

- Server (repo root): **AGPL-3.0** — see [`LICENSE`](LICENSE).
- Python SDK (`sdk/`) and MCP server (`mcp/`): **Apache-2.0** — see their
  `LICENSE` files.
