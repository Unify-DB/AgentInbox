#!/usr/bin/env python3
"""Tiny webhook echo server for local testing.

Prints the headers and body of every POST and, when ``--secret`` is given,
verifies the ``X-Agentinbox-Signature`` HMAC so you can confirm signing works.

Usage::

    python scripts/echo_server.py --port 9000 --secret whsec_xxx
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer

SIGNATURE_HEADER = "X-Agentinbox-Signature"
EVENT_HEADER = "X-Agentinbox-Event"


def _make_handler(secret: str | None) -> type[BaseHTTPRequestHandler]:
    class EchoHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 — http.server API
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)

            print("\n=== Webhook received ===")
            print(f"Path: {self.path}")
            print(f"{EVENT_HEADER}: {self.headers.get(EVENT_HEADER)}")
            received_sig = self.headers.get(SIGNATURE_HEADER)
            print(f"{SIGNATURE_HEADER}: {received_sig}")
            print(f"Body: {body.decode('utf-8', 'replace')}")

            if secret is not None and received_sig is not None:
                expected = (
                    "sha256="
                    + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
                )
                ok = hmac.compare_digest(expected, received_sig)
                print(f"Signature valid: {ok}")

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def log_message(self, *args) -> None:  # noqa: D401 — silence default logging
            """Suppress the default per-request stderr logging."""

    return EchoHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Webhook echo server")
    parser.add_argument("--port", type=int, default=9000)
    parser.add_argument("--secret", default=None, help="Verify HMAC with this secret")
    args = parser.parse_args()

    server = HTTPServer(("0.0.0.0", args.port), _make_handler(args.secret))  # noqa: S104
    print(f"Echo server listening on http://0.0.0.0:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
