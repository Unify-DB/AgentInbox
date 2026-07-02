# Security Policy

## Reporting a vulnerability

Please report security issues **privately** to **contact@trymiles.ai** rather
than opening a public issue. Include a description, reproduction steps, and the
potential impact. We aim to acknowledge reports within 72 hours.

## Notes for self-hosters

agentinbox is email infrastructure, so a few settings matter for a safe
deployment (the `agentinbox doctor` command checks most of these):

- Set `APP_ENV=production` and a strong, random `INGEST_SHARED_SECRET`.
- Keep `VERIFY_SNS_SIGNATURE=true` so the SES inbound webhook rejects forged
  notifications.
- Serve the dashboard over HTTPS and mark its session cookie `Secure` before
  exposing it publicly.
- Private/loopback webhook targets are blocked in production (SSRF protection);
  keep `ALLOW_PRIVATE_WEBHOOK_TARGETS` unset in production.
- Treat DKIM private keys and API keys as secrets; store them in a secrets
  manager, not in the repo.

## Supported versions

agentinbox is pre-1.0; security fixes are applied to the latest `main`.
