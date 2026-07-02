#!/usr/bin/env bash
#
# agentinbox — one-command launcher.
#
# Flow:  validate tooling -> ensure .env -> build image -> validate ENV
#        (agentinbox doctor) -> start infra -> wait healthy -> bootstrap an
#        API key -> print DNS (production) -> success banner.
#
# Usage: ./start.sh
#
set -euo pipefail
cd "$(dirname "$0")"

say() { printf '\033[1;36m▸ %s\033[0m\n' "$*"; }
ok()  { printf '\033[1;32m✓ %s\033[0m\n' "$*"; }
err() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; }

# --- 1. tooling ---------------------------------------------------------------
command -v docker >/dev/null 2>&1 || { err "Docker is required — https://docs.docker.com/get-docker/"; exit 1; }
docker compose version >/dev/null 2>&1 || { err "Docker Compose v2 is required ('docker compose')."; exit 1; }
command -v curl >/dev/null 2>&1 || { err "curl is required."; exit 1; }

# --- 2. .env ------------------------------------------------------------------
if [ ! -f .env ]; then
  cp .env.example .env
  say "No .env found — created one from .env.example with LOCAL defaults."
  say "Edit .env for production (SES + your domain), then re-run. Continuing with local defaults..."
fi

# --- 3. build (cached on re-runs) --------------------------------------------
say "Building image..."
docker compose build

# --- 4. preflight: validate the environment ----------------------------------
say "Validating environment (agentinbox doctor)..."
if ! docker compose run --rm --no-deps api agentinbox doctor; then
  err "Environment validation failed. Fix the items above in .env, then re-run ./start.sh"
  exit 1
fi

# --- 5. start infra ----------------------------------------------------------
say "Starting services..."
docker compose up -d

# --- 6. wait for health ------------------------------------------------------
printf '▸ Waiting for the API to become healthy'
healthy=""
for _ in $(seq 1 60); do
  if curl -sf http://localhost:8000/health >/dev/null 2>&1; then healthy=1; break; fi
  printf '.'; sleep 2
done
echo
if [ -z "$healthy" ]; then
  err "API did not become healthy in time. Recent logs:"
  docker compose logs --tail 40 api
  exit 1
fi
ok "API healthy at http://localhost:8000"

# --- 7. bootstrap an API key (once; saved to a gitignored file) --------------
mkdir -p .agentinbox
if [ ! -f .agentinbox/credentials ]; then
  say "Creating your first API key..."
  docker compose exec -T api agentinbox bootstrap --name default | tee .agentinbox/credentials
else
  say "Using existing API key from .agentinbox/credentials (delete it to regenerate):"
  cat .agentinbox/credentials
fi

# --- 8. production DNS help --------------------------------------------------
DEFAULT_DOMAIN="$(grep -E '^DEFAULT_DOMAIN=' .env | tail -1 | cut -d= -f2- | tr -d '\r' || true)"
OUTBOUND="$(grep -E '^OUTBOUND_PROVIDER=' .env | tail -1 | cut -d= -f2- | tr -d '\r' || true)"
if [ -n "${DEFAULT_DOMAIN:-}" ] && [ "$DEFAULT_DOMAIN" != "localhost" ]; then
  echo
  say "Publish these DNS records for $DEFAULT_DOMAIN, then verify delivery:"
  docker compose exec -T api agentinbox print-dns "$DEFAULT_DOMAIN" || true
fi

# --- 9. success banner -------------------------------------------------------
API_KEY="$(grep -E '^api_key:' .agentinbox/credentials | awk '{print $2}' || true)"
echo
ok "agentinbox is live 🎉"
echo "  API:        http://localhost:8000   (interactive docs at /docs)"
echo "  Dashboard:  http://localhost:3000   (log in with the API key above)"
if [ "${OUTBOUND:-smtp}" = "smtp" ]; then
  echo "  Mailpit UI: http://localhost:8025   (view captured outbound mail)"
fi
echo
echo "Create your first inbox:"
echo "  curl -sX POST http://localhost:8000/v1/inboxes \\"
echo "    -H \"Authorization: Bearer ${API_KEY:-<your-api-key>}\" \\"
echo "    -H 'Content-Type: application/json' -d '{\"display_name\":\"Ava\"}'"
echo
echo "Stop: docker compose down    (add -v to also wipe the database + stored mail)"
