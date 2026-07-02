# Deploying agentinbox to production (AWS)

Locally, `./start.sh` runs the full stack but with **simulated mail** (Mailpit
catches outbound; you inject inbound by hand). To send and receive **real email**
you need two things this guide sets up on AWS:

1. **Email infrastructure** — Amazon **SES** for sending and receiving.
2. **A public host** — a server running the app, reachable over HTTPS, so your
   agents can call the API and SES can deliver inbound notifications to it.

> Don't want to run any of this? See [Managed](#managed-dont-want-to-run-it-yourself)
> at the bottom — we operate it for you.

---

## 0. Prerequisites & decisions

- An **AWS account** and a **domain** you control.
- **Use a dedicated subdomain** for agents, e.g. `agents.yourdomain.com` — never
  your root domain (an MX change there would hijack your existing email).
- **Region must support SES email receiving.** Safe choices: **`us-east-1`**,
  `us-west-2`, `eu-west-1`. Do everything in one region. 

Production topology:

```
                         ┌────────── Caddy (TLS :443) ──────────┐
 agents ──► api.yourdomain.com ──►  api        (FastAPI :8000)   │
 SNS    ──► api.yourdomain.com/internal/ses-sns                  │
 you    ──► console.yourdomain.com ──► dashboard (Next.js :3000) │
                         └───────────────┬──────────────────────┘
                                     db (Postgres)
   (mailpit + the smtp listener are LOCAL-only; not run in production)
```

---

## 1. Provision a host (EC2)

1. Launch an **EC2 instance** (Ubuntu 22.04+, t3.small is fine to start) with an
   **Elastic IP**.
2. **Security group:** allow inbound **443** (HTTPS) and **80** (for TLS issuance)
   and **22** (SSH). You do **not** need port 25 — SES handles mail.
3. Install Docker + Compose and clone the repo:
   ```bash
   sudo apt-get update && sudo apt-get install -y docker.io docker-compose-plugin git
   sudo usermod -aG docker $USER && newgrp docker
   git clone https://github.com/Unify-DB/AgentInbox.git agentinbox && cd agentinbox
   ```
4. **Database:** the bundled `db` service (with its named volume) is fine to start.
   For a managed DB, create **RDS Postgres** and point `DATABASE_URL` at it. Either
   way, ensure regular backups.

---

## 2. SES — outbound (sending)

In the SES console (your chosen region):

1. **Verify the domain identity** for `agents.yourdomain.com`, enabling **Easy
   DKIM** → add the 3 CNAME records + the verification TXT to your DNS.
2. **Publish agentinbox's own DKIM key** too (the app signs its mail):
   ```bash
   docker compose run --rm --no-deps api agentinbox print-dns agents.yourdomain.com
   ```
   Add the printed `agentinbox._domainkey...` TXT record.
3. **IAM credentials:** create an IAM user with a policy allowing
   `ses:SendRawEmail` and `ses:GetSendQuota`; save the access key + secret.
4. **Leave the sandbox:** new SES accounts can only send to verified addresses.
   For a real launch, request **production access** (SES → Account dashboard). For
   a first test, verify your own recipient email instead.

---

## 3. SES — inbound (receiving)

1. **MX record** (region-specific host):
   ```
   agents.yourdomain.com.   IN MX  10  inbound-smtp.us-east-1.amazonaws.com.
   ```
2. **SNS topic:** create a Standard topic, e.g. `agentinbox-inbound`.
3. **Receipt rule:** SES → *Email receiving* → rule set → rule with recipient
   `agents.yourdomain.com`, action **Publish to Amazon SNS topic** → that topic.
   Set the rule set **active**. (Small emails ride in the SNS message; for
   >150 KB switch to an S3 action and grant the IAM user `s3:GetObject`.)
4. **SNS subscription** (after step 5's HTTPS is live): subscribe the topic to
   `https://api.yourdomain.com/internal/ses-sns` (HTTPS). agentinbox
   auto-confirms it, and **verifies the signature of every SNS message**.

---

## 4. Configure the production `.env`

```bash
cp .env.example .env
```
Set:
```bash
APP_ENV=production
API_BASE_URL=https://api.yourdomain.com
DEFAULT_DOMAIN=agents.yourdomain.com
DATABASE_URL=postgresql://user:pass@your-db-host:5432/agentinbox   # RDS, or leave the compose default

OUTBOUND_PROVIDER=ses
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1

INBOUND_ADAPTER=ses
INGEST_SHARED_SECRET=<long random string>

# Recommended hardening:
SNS_TOPIC_ARN=arn:aws:sns:us-east-1:123456789012:agentinbox-inbound
```
Run `docker compose run --rm --no-deps api agentinbox doctor` — it does a **live
SES credential check** and refuses to proceed if anything's misconfigured.

---

## 5. Run the app behind HTTPS

`mailpit` and the `smtp` listener are local-only; in production run **db + api +
dashboard** plus a TLS reverse proxy. Add a `Caddyfile`:

```
api.yourdomain.com {
    reverse_proxy api:8000
}
console.yourdomain.com {
    reverse_proxy dashboard:3000
}
```
And a `docker-compose.prod.yml` overlay that adds Caddy and drops the local-only
services:

```yaml
services:
  caddy:
    image: caddy:2
    ports: ["80:80", "443:443"]
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile
      - caddy_data:/data
    depends_on: [api, dashboard]
volumes:
  caddy_data:
```
Start it (this runs db, api, dashboard, caddy — not mailpit/smtp):
```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build \
  db api dashboard caddy
docker compose exec -T api agentinbox bootstrap --name prod   # your first API key
```
Point DNS `A` records for `api.` and `console.` at the Elastic IP. Caddy issues
TLS automatically.

> **Cookie security:** the dashboard is local-first and sets a non-`Secure`
> session cookie. Before exposing `console.` publicly, set the cookie `Secure`
> (served over HTTPS) — see `dashboard/src/app/api/session/route.ts`.

---

## 6. Verify end-to-end

```bash
KEY=<the bootstrap key>;  API=https://api.yourdomain.com
# create an inbox
curl -sX POST $API/v1/inboxes -H "Authorization: Bearer $KEY" \
  -H 'Content-Type: application/json' -d '{"username":"ava"}'
# OUTBOUND: send to a verified recipient → arrives in real inbox; check SPF+DKIM pass
# INBOUND:  email ava@agents.yourdomain.com → appears via GET /v1/inboxes/<id>/messages
```
Open `https://console.yourdomain.com`, log in with the key, and watch the
Overview update live as mail flows.

---

## Leaving the SES sandbox

Until you request production access, SES only sends to verified addresses (cap
~200/day). Receiving is not sandbox-limited. Request production access from the
SES Account dashboard when you're ready for real volume.

---

## Security hardening checklist

- [ ] `APP_ENV=production` + a strong `INGEST_SHARED_SECRET` (doctor enforces).
- [ ] `SNS_TOPIC_ARN` set; SNS signature verification left on (default).
- [ ] Dashboard session cookie set to `Secure` (HTTPS).
- [ ] Private webhook targets blocked (default in production — SSRF guard).
- [ ] Secrets stored securely (SSM/Secrets Manager), not committed.
- [ ] DB backups configured; DKIM private keys treated as secrets.
- [ ] Warm up sending gradually; monitor bounce/complaint rates (< 0.1%).

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `doctor` fails `aws(ses live)` | Bad IAM key, wrong `AWS_REGION`, or missing `ses:GetSendQuota`. |
| Outbound "Email address not verified" | SES sandbox — verify the recipient or request production access. |
| Mail lands in spam | DKIM/SPF/DMARC not propagated, or a cold sending domain (warm it up). |
| No inbound arriving | Region can't receive (use us-east-1); MX not propagated; SNS subscription not confirmed; rule set not active. |
| SNS 403 in logs | Signature verification rejected a forged/misconfigured message (expected for anything not genuinely from SNS). |

```bash
dig +short MX  agents.yourdomain.com
dig +short TXT agentinbox._domainkey.agents.yourdomain.com
```

---

## Managed — don't want to run it yourself?

Setting up SES, DNS, a public host, TLS, and warming deliverability is real work,
and keeping mail out of spam is an ongoing operational burden. If you'd rather
skip all of it, **we run agentinbox for you** — pre-warmed deliverability,
zero-ops inbound, and a managed dashboard. Reach out at **contact@trymiles.ai**.
