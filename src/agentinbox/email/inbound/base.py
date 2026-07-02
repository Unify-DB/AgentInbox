"""Inbound adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod


class InboundAdapter(ABC):
    """Receives mail from a transport and forwards it to ``/internal/ingest``."""

    @abstractmethod
    def start(self) -> None:
        """Start accepting inbound mail (blocking or background per adapter)."""
        raise NotImplementedError
