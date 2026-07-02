# Contributing to agentinbox

Thanks for your interest in contributing! agentinbox is open source — the server
is AGPL-3.0, and the Python SDK (`sdk/python`) and MCP server (`mcp`) are
Apache-2.0.

## Development setup

Run the whole stack locally (requires Docker):

```bash
git clone https://github.com/Unify-DB/AgentInbox.git agentinbox && cd agentinbox
./start.sh
```

To work on the backend without Docker:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

The dashboard lives in `dashboard/` (Next.js): `cd dashboard && npm install && npm run dev`.

## Before opening a pull request

- **Tests pass:** `pytest` (server), plus the suites under `sdk/python/tests` and `mcp/tests`.
- **Lint clean:** `ruff check .` (and `ruff format .` to format).
- Add tests for new behavior, and keep pull requests focused.

## Reporting issues

Open a GitHub issue with reproduction steps (for bugs) or the use case (for
features). For **security issues, do not open a public issue** — see
[SECURITY.md](SECURITY.md).

## Project layout

| Path | What |
|---|---|
| `src/agentinbox` | FastAPI server — API, inbound/outbound email, threading, webhooks |
| `dashboard` | Next.js real-time dashboard |
| `sdk/python` | Python client + LangChain tools |
| `mcp` | Model Context Protocol server |
| `DEPLOY.md` | Production deployment guide (AWS) |
