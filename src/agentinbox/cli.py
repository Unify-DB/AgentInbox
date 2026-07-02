"""Command-line interface.

Subcommands:

* ``bootstrap`` — create an org + API key (the key is printed once).
* ``doctor`` — validate the environment before launching.
* ``run-smtp`` — run the built-in inbound SMTP listener.
* ``print-dns`` — print the MX/SPF/DKIM/DMARC records for a domain.
"""

from __future__ import annotations

import argparse
from urllib.parse import urlparse

from sqlmodel import Session, select

from .auth import generate_api_key
from .config import get_settings
from .db import engine, init_db
from .domains import ensure_named_domain
from .models import ApiKey, Organization


def bootstrap(name: str, if_none: bool = False) -> tuple[str, str] | None:
    """Create an organization and an API key for it.

    :param if_none: when True, do nothing (return ``None``) if any API key
        already exists — used by the launcher for an idempotent first run.
    :returns: ``(org_id, plaintext_key)``, or ``None`` if skipped.
    """
    init_db()
    with Session(engine) as session:
        if if_none and session.exec(select(ApiKey)).first() is not None:
            return None

        plaintext, key_hash, prefix = generate_api_key()
        org = Organization(name=name)
        session.add(org)
        session.commit()
        session.refresh(org)
        org_id = org.id

        api_key = ApiKey(org_id=org_id, key_hash=key_hash, prefix=prefix, name="bootstrap")
        session.add(api_key)
        session.commit()

        return org_id, plaintext


def _cmd_bootstrap(args: argparse.Namespace) -> None:
    result = bootstrap(args.name, if_none=args.if_none)
    if result is None:
        print("An API key already exists — skipping (omit --if-none to create another).")
        return
    org_id, plaintext = result
    print(f"org_id:  {org_id}")
    print(f"api_key: {plaintext}")
    print("\nStore this key now — it will not be shown again.")


def _cmd_doctor(args: argparse.Namespace) -> None:
    """Validate the environment and exit non-zero if any check fails."""
    from . import preflight
    from .config import Settings

    try:
        settings = Settings()
    except Exception as exc:  # noqa: BLE001 — surface any config load error clearly
        print("✗ Could not load configuration from the environment / .env:")
        print(f"    {exc}")
        raise SystemExit(1) from exc

    symbols = {preflight.OK: "✓", preflight.WARN: "⚠", preflight.FAIL: "✗"}
    checks = preflight.run_checks(settings, check_aws=not args.no_aws)

    print("agentinbox preflight")
    print("=" * 44)
    failed = 0
    for check in checks:
        if check.status == preflight.FAIL:
            failed += 1
        print(f" {symbols[check.status]}  {check.name:<22} {check.detail}")
    print("=" * 44)

    if failed:
        print(f"{failed} check(s) failed — fix them in .env and re-run.")
        raise SystemExit(1)
    print("All required checks passed. Ready to launch. ✅")


def _cmd_run_smtp(args: argparse.Namespace) -> None:
    from .email.inbound.smtp_listener import run

    run()


def _inbound_host(domain: str) -> str:
    """Best-guess inbound hostname for the MX record."""
    host = urlparse(get_settings().api_base_url).hostname
    if host and host not in {"localhost", "127.0.0.1"}:
        return host
    return f"mail.{domain}"


def format_dns_records(
    domain_name: str, selector: str, public_key: str, inbound_host: str
) -> str:
    """Render the MX/SPF/DKIM/DMARC records block for a domain."""
    header = f"DNS records for {domain_name}\n" + "=" * (16 + len(domain_name))
    return "\n".join(
        [
            header,
            "",
            "# MX — route inbound mail to the server running the SMTP listener",
            "#      (or your SES inbound endpoint for the SES path).",
            f"{domain_name}.\t\tIN MX\t10 {inbound_host}.",
            "",
            "# SPF — authorize senders. SES path shown; for a custom relay,",
            "#       replace the include with your relay's SPF host.",
            f'{domain_name}.\t\tIN TXT\t"v=spf1 include:amazonses.com ~all"',
            "",
            "# DKIM — publish the public key so signatures verify.",
            f'{selector}._domainkey.{domain_name}.\tIN TXT\t'
            f'"v=DKIM1; k=rsa; p={public_key}"',
            "",
            "# DMARC — reporting policy (start with p=none, tighten later).",
            f'_dmarc.{domain_name}.\tIN TXT\t'
            f'"v=DMARC1; p=none; rua=mailto:postmaster@{domain_name}"',
        ]
    )


def _cmd_print_dns(args: argparse.Namespace) -> None:
    domain_name = args.domain
    init_db()
    with Session(engine) as session:
        domain = ensure_named_domain(session, domain_name)
        selector = domain.dkim_selector
        public_key = domain.dkim_public_key

    print(format_dns_records(domain_name, selector, public_key, _inbound_host(domain_name)))


def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level argument parser."""
    parser = argparse.ArgumentParser(prog="agentinbox", description="agentinbox admin CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_bootstrap = sub.add_parser("bootstrap", help="Create an org + API key")
    p_bootstrap.add_argument("--name", default="default", help="Organization name")
    p_bootstrap.add_argument(
        "--if-none", action="store_true", help="Only create a key if none exists yet"
    )
    p_bootstrap.set_defaults(func=_cmd_bootstrap)

    p_doctor = sub.add_parser("doctor", help="Validate the environment before launch")
    p_doctor.add_argument(
        "--no-aws", action="store_true", help="Skip the live AWS/SES credential check"
    )
    p_doctor.set_defaults(func=_cmd_doctor)

    p_run_smtp = sub.add_parser("run-smtp", help="Run the built-in inbound SMTP listener")
    p_run_smtp.set_defaults(func=_cmd_run_smtp)

    p_print_dns = sub.add_parser("print-dns", help="Print MX/SPF/DKIM/DMARC records")
    p_print_dns.add_argument("domain", help="Domain to print DNS records for")
    p_print_dns.set_defaults(func=_cmd_print_dns)

    return parser


def main() -> None:
    """Console-script entrypoint."""
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
