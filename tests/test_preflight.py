"""Tests for the preflight environment validator (``agentinbox doctor``)."""

from __future__ import annotations

from agentinbox import preflight
from agentinbox.config import Settings


def _settings(**overrides) -> Settings:
    """Build Settings from explicit values, ignoring any repo .env / OS env."""
    base = {
        "database_url": "postgresql+psycopg://u:p@db/x",
        "outbound_provider": "smtp",
        "smtp_host": "mailpit",
        "inbound_adapter": "smtp",
        "default_domain": "localhost",
        "ingest_shared_secret": "change-me",
        "app_env": None,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def _by_name(checks, name):
    return next(c for c in checks if c.name == name)


def test_local_defaults_have_no_failures():
    settings = _settings()
    assert preflight.detect_mode(settings) == "local"
    checks = preflight.run_checks(settings, check_aws=False)
    assert not [c for c in checks if c.status == preflight.FAIL]
    # 'change-me' is only a warning in local mode, not a failure.
    assert _by_name(checks, "INGEST_SHARED_SECRET").status == preflight.WARN


def test_real_domain_infers_production():
    assert preflight.detect_mode(_settings(default_domain="mail.acme.com")) == "production"


def test_production_rejects_default_secret():
    settings = _settings(default_domain="mail.acme.com")  # -> production
    checks = preflight.run_checks(settings, check_aws=False)
    assert _by_name(checks, "INGEST_SHARED_SECRET").status == preflight.FAIL


def test_ses_without_credentials_fails():
    settings = _settings(
        outbound_provider="ses",
        default_domain="mail.acme.com",
        ingest_shared_secret="a-strong-secret",
    )
    checks = preflight.run_checks(settings, check_aws=False)
    assert _by_name(checks, "outbound(ses)").status == preflight.FAIL


def test_ses_with_credentials_ok_without_live_check():
    settings = _settings(
        outbound_provider="ses",
        default_domain="mail.acme.com",
        ingest_shared_secret="a-strong-secret",
        aws_access_key_id="AKIAEXAMPLE",
        aws_secret_access_key="secret",
    )
    checks = preflight.run_checks(settings, check_aws=False)
    assert _by_name(checks, "outbound(ses)").status == preflight.OK
    # No live AWS call was made, so there is no aws(ses live) check.
    assert not [c for c in checks if c.name == "aws(ses live)"]
