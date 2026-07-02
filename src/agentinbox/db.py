"""Database engine and session management."""

from __future__ import annotations

from collections.abc import Iterator

from sqlmodel import Session, SQLModel, create_engine

from .config import get_settings


def _normalized_url(url: str) -> str:
    """Ensure the URL uses the psycopg (v3) driver for PostgreSQL.

    SQLAlchemy defaults the bare ``postgresql://`` scheme to psycopg2, which we
    do not install; rewrite it to ``postgresql+psycopg://``.
    """
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


_settings = get_settings()
engine = create_engine(_normalized_url(_settings.database_url), echo=False, pool_pre_ping=True)


def init_db() -> None:
    """Create tables for all imported SQLModel models.

    Migrations (Alembic) are the source of truth in production; this helper is
    convenient for tests and local bootstrapping.
    """
    # Import models so their tables are registered on SQLModel.metadata.
    from . import models  # noqa: F401

    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    """FastAPI dependency that yields a database session."""
    with Session(engine) as session:
        yield session
