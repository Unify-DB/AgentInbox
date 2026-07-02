"""Prefixed identifier generation.

All primary keys are strings of the form ``f"{prefix}_{uuid4().hex}"`` so that
an id is self-describing (e.g. ``inb_…``, ``thr_…``, ``msg_…``).
"""

from __future__ import annotations

from uuid import uuid4


def new_id(prefix: str) -> str:
    """Return a new prefixed id, e.g. ``new_id("inb") -> "inb_3f...".``"""
    return f"{prefix}_{uuid4().hex}"
