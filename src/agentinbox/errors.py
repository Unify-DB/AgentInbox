"""Application error type and JSON rendering.

All API errors are rendered as ``{"error": {"type": ..., "message": ...}}`` with
an appropriate HTTP status code.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AgentinboxError(Exception):
    """An error that renders as the standard error envelope.

    :param type: machine-readable error type (e.g. ``"unauthorized"``).
    :param message: human-readable description.
    :param status_code: HTTP status to return.
    """

    def __init__(self, type: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.type = type
        self.message = message
        self.status_code = status_code


def error_response(type: str, message: str, status_code: int) -> JSONResponse:
    """Build a standard error :class:`JSONResponse`."""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"type": type, "message": message}},
    )


def register_error_handlers(app: FastAPI) -> None:
    """Attach handlers that render errors in the standard envelope."""

    @app.exception_handler(AgentinboxError)
    async def _handle_agentinbox_error(_: Request, exc: AgentinboxError) -> JSONResponse:
        return error_response(exc.type, exc.message, exc.status_code)
