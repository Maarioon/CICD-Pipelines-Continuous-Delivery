"""HTTP layer. Routing is a plain function so it can be tested without sockets."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import __version__
from .store import Ledger, StockError

LEDGER = Ledger()


def route(method: str, path: str, body: dict | None, ledger: Ledger = LEDGER) -> tuple[int, dict]:
    if method == "GET" and path == "/healthz":
        return 200, {"status": "ok", "version": os.environ.get("APP_VERSION", __version__)}
    parts = [p for p in path.split("/") if p]
    if len(parts) == 2 and parts[0] == "stock":
        sku = parts[1]
        if method == "GET":
            return 200, {"sku": sku, "qty": ledger.level(sku)}
        if method == "POST":
            try:
                qty = (body or {}).get("qty")
                action = (body or {}).get("action", "add")
                if action == "add":
                    return 200, {"sku": sku, "qty": ledger.add(sku, qty)}
                if action == "remove":
                    return 200, {"sku": sku, "qty": ledger.remove(sku, qty)}
                return 400, {"error": "action must be add or remove"}
            except StockError as exc:
                return 409 if "insufficient" in str(exc) else 400, {"error": str(exc)}
    return 404, {"error": "not found"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: dict) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        self._send(*route("GET", self.path, None))

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "invalid json"})
        self._send(*route("POST", self.path, body))

    def log_message(self, *args):  # keep container logs quiet
        pass


def main() -> None:  # pragma: no cover
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":  # pragma: no cover
    main()
