"""Thin REST client for the agentinbox API."""

from __future__ import annotations

from typing import Any

import httpx


class AgentinboxError(Exception):
    """Raised on a non-2xx API response.

    Carries the structured error fields from the API's ``{"error": {...}}`` body
    when present.
    """

    def __init__(self, type: str, message: str, status_code: int) -> None:
        super().__init__(f"{type}: {message}")
        self.type = type
        self.message = message
        self.status_code = status_code


class _Resource:
    """Base helper holding a reference to the owning client."""

    def __init__(self, client: Client) -> None:
        self._client = client


class _Inboxes(_Resource):
    def create(
        self,
        username: str | None = None,
        display_name: str | None = None,
        agent_id: str | None = None,
    ) -> dict:
        """Create an inbox; returns the inbox dict (with ``address``)."""
        body = {"username": username, "display_name": display_name, "agent_id": agent_id}
        return self._client._request("POST", "/v1/inboxes", json=body)

    def list(self) -> list[dict]:
        """List the org's inboxes."""
        return self._client._request("GET", "/v1/inboxes").get("data", [])

    def get(self, inbox_id: str) -> dict:
        """Fetch a single inbox."""
        return self._client._request("GET", f"/v1/inboxes/{inbox_id}")

    def delete(self, inbox_id: str) -> None:
        """Delete an inbox."""
        self._client._request("DELETE", f"/v1/inboxes/{inbox_id}")


class _Messages(_Resource):
    def send(
        self,
        inbox_id: str,
        to: str | list[str],
        subject: str,
        text: str,
        html: str | None = None,
        cc: list[str] | None = None,
    ) -> dict:
        """Send an email from an inbox."""
        body = {"to": to, "subject": subject, "text": text, "html": html, "cc": cc}
        return self._client._request("POST", f"/v1/inboxes/{inbox_id}/messages", json=body)

    def reply(self, message_id: str, text: str, html: str | None = None) -> dict:
        """Reply to an inbound message, preserving threading."""
        body = {"text": text, "html": html}
        return self._client._request("POST", f"/v1/messages/{message_id}/reply", json=body)

    def list(
        self, inbox_id: str, direction: str | None = None, limit: int = 50
    ) -> list[dict]:
        """List an inbox's messages, newest first."""
        params: dict[str, Any] = {"limit": limit}
        if direction is not None:
            params["direction"] = direction
        return self._client._request(
            "GET", f"/v1/inboxes/{inbox_id}/messages", params=params
        ).get("data", [])


class _Threads(_Resource):
    def get(self, thread_id: str) -> dict:
        """Fetch a thread with its ordered messages."""
        return self._client._request("GET", f"/v1/threads/{thread_id}")


class _Webhooks(_Resource):
    def create(self, url: str, events: list[str] | None = None) -> dict:
        """Register a webhook endpoint (the secret is returned once)."""
        body: dict[str, Any] = {"url": url}
        if events is not None:
            body["events"] = events
        return self._client._request("POST", "/v1/webhooks", json=body)


class Client:
    """Synchronous client for the agentinbox API.

    :param api_key: an ``aink_…`` API key.
    :param base_url: the API base URL (defaults to localhost).
    """

    def __init__(self, api_key: str, base_url: str = "http://localhost:8000") -> None:
        self._http = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=30.0,
        )
        self.inboxes = _Inboxes(self)
        self.messages = _Messages(self)
        self.threads = _Threads(self)
        self.webhooks = _Webhooks(self)

    def _request(self, method: str, path: str, **kwargs: Any) -> dict:
        """Issue a request, raising :class:`AgentinboxError` on non-2xx."""
        # Drop None-valued JSON fields so server defaults apply.
        if "json" in kwargs and kwargs["json"] is not None:
            kwargs["json"] = {k: v for k, v in kwargs["json"].items() if v is not None}
        resp = self._http.request(method, path, **kwargs)
        if not resp.is_success:
            self._raise_for_response(resp)
        if resp.status_code == 204 or not resp.content:
            return {}
        return resp.json()

    @staticmethod
    def _raise_for_response(resp: httpx.Response) -> None:
        type_ = "http_error"
        message = resp.text
        try:
            payload = resp.json()
            err = payload.get("error", {})
            type_ = err.get("type", type_)
            message = err.get("message", message)
        except Exception:
            pass
        raise AgentinboxError(type_, message, resp.status_code)

    def verification_code(self, inbox_id: str, within_seconds: int = 300) -> dict | None:
        """Return the latest verification code for an inbox, or ``None`` if none."""
        resp = self._http.get(
            f"/v1/inboxes/{inbox_id}/verification-code",
            params={"within_seconds": within_seconds},
        )
        if resp.status_code == 404:
            return None
        if not resp.is_success:
            self._raise_for_response(resp)
        return resp.json()

    def close(self) -> None:
        """Close the underlying HTTP connection pool."""
        self._http.close()

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
