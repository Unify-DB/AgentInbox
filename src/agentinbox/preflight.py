"""Preflight environment validation used by ``agentinbox doctor``.

Pure, dependency-light checks over :class:`Settings` so the launcher can verify
the environment is configured correctly *before* spinning up any infrastructure.
"""

from __future__ import annotations

from dataclasses import dataclass

from .config import Settings

OK = "ok"
WARN = "warn"
FAIL = "fail"


@dataclass
class Check:
    """A single validation result."""

    name: str
    status: str  # OK | WARN | FAIL
    detail: str = ""


def detect_mode(settings: Settings) -> str:
    """Return ``"local"`` or ``"production"`` (an explicit ``APP_ENV`` wins)."""
    if settings.app_env:
        return settings.app_env
    if (
        settings.default_domain not in ("", "localhost")
        or settings.outbound_provider == "ses"
        or settings.inbound_adapter == "ses"
    ):
        return "production"
    return "local"


def run_checks(settings: Settings, *, check_aws: bool = False) -> list[Check]:
    """Validate ``settings`` and return an ordered list of :class:`Check`.

    When ``check_aws`` is True and the outbound provider is SES, a live SES call
    verifies the credentials actually work (not just that they are present).
    """
    mode = detect_mode(settings)
    checks: list[Check] = [
        Check("mode", OK, f"{mode.upper()} (APP_ENV={settings.app_env or 'auto'})")
    ]

    # --- database ---
    checks.append(
        Check("DATABASE_URL", OK, "set")
        if settings.database_url
        else Check("DATABASE_URL", FAIL, "required")
    )

    # --- outbound provider ---
    if settings.outbound_provider == "ses":
        missing = [
            n
            for n, v in (
                ("AWS_ACCESS_KEY_ID", settings.aws_access_key_id),
                ("AWS_SECRET_ACCESS_KEY", settings.aws_secret_access_key),
            )
            if not v
        ]
        if missing:
            checks.append(Check("outbound(ses)", FAIL, f"missing {', '.join(missing)}"))
        else:
            checks.append(
                Check("outbound(ses)", OK, f"credentials set (region={settings.aws_region})")
            )
            if check_aws:
                checks.append(_check_aws_ses(settings))
    else:  # smtp
        if settings.smtp_host:
            checks.append(
                Check("outbound(smtp)", OK, f"relay {settings.smtp_host}:{settings.smtp_port}")
            )
        else:
            checks.append(
                Check("outbound(smtp)", FAIL, "SMTP_HOST required when OUTBOUND_PROVIDER=smtp")
            )

    # --- inbound adapter ---
    if settings.inbound_adapter == "ses":
        checks.append(
            Check(
                "inbound(ses)",
                WARN,
                "MX must point to SES inbound + SNS -> /internal/ses-sns; AWS creds required",
            )
        )
    else:
        checks.append(
            Check("inbound(smtp)", OK, f"built-in listener on :{settings.inbound_smtp_port}")
        )

    # --- ingest secret ---
    if settings.ingest_shared_secret in ("", "change-me"):
        checks.append(
            Check(
                "INGEST_SHARED_SECRET",
                FAIL if mode == "production" else WARN,
                "still the default 'change-me' — set a strong random value",
            )
        )
    else:
        checks.append(Check("INGEST_SHARED_SECRET", OK, "set"))

    # --- default domain ---
    if mode == "production" and settings.default_domain in ("", "localhost"):
        checks.append(
            Check("DEFAULT_DOMAIN", FAIL, "must be a real domain in production (not localhost)")
        )
    else:
        checks.append(Check("DEFAULT_DOMAIN", OK, settings.default_domain or "(unset)"))

    # --- optional LLM ---
    checks.append(
        Check(
            "OPENAI_API_KEY",
            OK,
            "set (LLM code-extraction available)"
            if settings.openai_api_key
            else "not set (optional)",
        )
    )

    return checks


def _check_aws_ses(settings: Settings) -> Check:
    """Live-verify SES credentials with a cheap ``get_send_quota`` call."""
    try:
        import boto3
        from botocore.exceptions import ClientError

        client = boto3.client(
            "ses",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )
        client.get_send_quota()
        return Check("aws(ses live)", OK, "credentials valid; SES reachable")
    except ClientError as exc:  # noqa: BLE001
        code = exc.response.get("Error", {}).get("Code", "?")
        return Check("aws(ses live)", FAIL, f"SES rejected the request ({code})")
    except Exception as exc:  # noqa: BLE001 — any failure here should block launch
        return Check("aws(ses live)", FAIL, f"could not reach SES: {exc}")
