"""Local-volume storage for raw MIME and attachment payloads.

Files live under ``settings.data_dir`` (``/data`` by default). An S3 adapter is
post-MVP; ``raw_ref`` / ``storage_ref`` hold filesystem paths for now.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from uuid import uuid4

from ..config import get_settings

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")


def _safe_name(value: str | None) -> str:
    """Return a filesystem-safe token derived from ``value``."""
    if not value:
        return uuid4().hex
    cleaned = _UNSAFE.sub("_", value.strip().strip("<>"))
    return cleaned[:120] or uuid4().hex


def _data_dir() -> Path:
    return Path(get_settings().data_dir)


def save_raw(message_id_header: str | None, raw: bytes) -> str:
    """Persist raw MIME to ``{data_dir}/raw/{safe_id}.eml`` and return the path."""
    raw_dir = _data_dir() / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    # Disambiguate so two messages with the same Message-ID never collide.
    name = f"{_safe_name(message_id_header)}-{uuid4().hex[:8]}.eml"
    path = raw_dir / name
    path.write_bytes(raw)
    return str(path)


def save_attachment(att_id: str, payload: bytes) -> str:
    """Persist an attachment payload to ``{data_dir}/attachments/{att_id}``."""
    att_dir = _data_dir() / "attachments"
    att_dir.mkdir(parents=True, exist_ok=True)
    path = att_dir / _safe_name(att_id)
    path.write_bytes(payload)
    return str(path)


def ensure_data_dirs() -> None:
    """Create the raw/attachments directories up front (best-effort)."""
    base = _data_dir()
    os.makedirs(base / "raw", exist_ok=True)
    os.makedirs(base / "attachments", exist_ok=True)
