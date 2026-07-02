"""Shared test fixtures.

Tests run against an in-memory SQLite database so no PostgreSQL is required for
the unit suite. The app's ``get_session`` dependency is overridden to use this
test engine.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from agentinbox.auth import generate_api_key
from agentinbox.config import get_settings
from agentinbox.db import get_session
from agentinbox.main import create_app
from agentinbox.models import ApiKey, Organization

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> bytes:
    """Read a raw .eml fixture as bytes."""
    return (FIXTURES_DIR / name).read_bytes()


@pytest.fixture(autouse=True)
def _tmp_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point storage at a per-test temp directory instead of /data."""
    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path), raising=False)
    # Treat the test environment as "local": allow loopback webhook targets and
    # skip DNS resolution in the SSRF guard so unit tests stay offline-safe.
    monkeypatch.setattr(
        get_settings(), "allow_private_webhook_targets", True, raising=False
    )


@pytest.fixture(name="engine")
def engine_fixture():
    """Provide a fresh in-memory SQLite engine with all tables created."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    yield engine
    SQLModel.metadata.drop_all(engine)


@pytest.fixture(name="session")
def session_fixture(engine) -> Iterator[Session]:
    """Yield a session bound to the test engine."""
    with Session(engine) as session:
        yield session


@pytest.fixture(name="client")
def client_fixture(engine) -> Iterator[TestClient]:
    """A TestClient whose get_session dependency uses the test engine."""
    app = create_app()

    def _get_session_override() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = _get_session_override
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture(name="api_key")
def api_key_fixture(session: Session) -> str:
    """Create an org + API key and return the plaintext key."""
    plaintext, key_hash, prefix = generate_api_key()
    org = Organization(name="test-org")
    session.add(org)
    session.commit()
    session.refresh(org)

    session.add(ApiKey(org_id=org.id, key_hash=key_hash, prefix=prefix, name="test"))
    session.commit()
    return plaintext
