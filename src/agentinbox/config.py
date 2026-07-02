"""Application configuration via pydantic-settings.

All runtime configuration is loaded from environment variables (and an optional
`.env` file). Never hardcode secrets — read them from here.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings, populated from the environment / `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Core
    database_url: str = "postgresql+psycopg://agentinbox:agentinbox@db:5432/agentinbox"
    api_base_url: str = "http://localhost:8000"
    default_domain: str = "localhost"
    data_dir: str = "/data"
    # Deployment mode: "local" | "production". If unset, inferred by `doctor`.
    app_env: Literal["local", "production"] | None = None

    # Outbound provider
    outbound_provider: Literal["ses", "smtp"] = "ses"
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    aws_region: str = "us-east-1"

    # Outbound SMTP relay (used when outbound_provider == "smtp")
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_pass: str | None = None

    # Inbound adapter
    inbound_adapter: Literal["smtp", "ses"] = "smtp"
    inbound_smtp_port: int = 2525
    ingest_shared_secret: str = "change-me"

    # Optional LLM fallback for verification-code extraction (off if blank)
    openai_api_key: str | None = None

    # --- Security ---
    # Verify Amazon SNS message signatures on /internal/ses-sns (recommended).
    verify_sns_signature: bool = True
    # If set, only accept SES→SNS notifications carrying this exact TopicArn.
    sns_topic_arn: str | None = None
    # Allow webhook targets that resolve to private/loopback/link-local IPs.
    # None => allowed in local mode, blocked in production (SSRF protection).
    allow_private_webhook_targets: bool | None = None
    # Hard cap on accepted inbound payload size in bytes (DoS guard).
    max_inbound_bytes: int = 30 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Return a cached :class:`Settings` instance."""
    return Settings()
