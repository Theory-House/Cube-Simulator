"""A tiny JSON bridge between the React dashboard and the Python black boxes.

Standard library only -- no Flask, no FastAPI, nothing to ``pip install``. It does
one thing: expose each box's declared actions as endpoints.

    GET  /api/health
    GET  /api/blackboxes
    POST /api/blackboxes/<id>/actions/<action>    {"args": [...], "options": {...}}

The dashboard never talks to this directly; Vite proxies ``/api`` to it, so the
browser sees one origin. Two consequences worth knowing:

- We bind to loopback only, and send **no** CORS headers. A random web page cannot
  read from this server.
- POST requires ``Content-Type: application/json``, which forces a cross-origin
  preflight that we don't answer. That's the CSRF defence, cheaply.

Boxes are discovered once at startup. Vite's dev server watches
``Blackboxes/**/*.py`` and restarts this process when you edit a box, so in practice
you don't think about it.
"""

from __future__ import annotations

import json
import traceback
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import unquote

from blackbox_contract import (
    CONTRACT_VERSION,
    Discovery,
    discover_blackboxes,
    is_user_error,
)

#: Refuse a body bigger than this. Actions take facelet strings and edge lists, not
#: uploads.
MAX_BODY_BYTES = 1 << 20  # 1 MiB


@dataclass(slots=True)
class Bridge:
    """Discovery results, shared by every request handler."""

    discovery: Discovery

    @classmethod
    def load(cls) -> Bridge:
        return cls(discovery=discover_blackboxes())

    def catalogue(self) -> dict[str, Any]:
        return {
            "contractVersion": CONTRACT_VERSION,
            "blackboxes": [box.to_json() for box in self.discovery.blackboxes],
            "failures": [
                {"directory": failure.directory, "message": failure.message}
                for failure in self.discovery.failures
            ],
        }


class Handler(BaseHTTPRequestHandler):
    """One request. Kept deliberately dull."""

    server_version = "blackbox-bridge/0.2"
    protocol_version = "HTTP/1.1"

    bridge: Bridge  # injected by serve()
    quiet: bool = True

    # ------------------------------------------------------------------ plumbing

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if not self.quiet:
            super().log_message(format, *args)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _fail(self, status: HTTPStatus, message: str, **extra: Any) -> None:
        self._send_json(status, {"ok": False, "error": message, **extra})

    def _read_body(self) -> dict[str, Any]:
        content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip()
        if content_type != "application/json":
            raise _BadRequest('expected Content-Type: application/json')

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise _BadRequest("malformed Content-Length") from None
        if length > MAX_BODY_BYTES:
            raise _BadRequest(f"request body over {MAX_BODY_BYTES} bytes")
        if length <= 0:
            return {}

        try:
            parsed = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise _BadRequest(f"body is not valid JSON: {error}") from None
        if not isinstance(parsed, dict):
            raise _BadRequest("body must be a JSON object")
        return parsed

    # -------------------------------------------------------------------- routes

    def do_GET(self) -> None:  # noqa: N802 -- BaseHTTPRequestHandler's naming
        path = self.path.split("?", 1)[0].rstrip("/") or "/"

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "contractVersion": CONTRACT_VERSION,
                    "blackboxes": len(self.bridge.discovery.blackboxes),
                    "failures": len(self.bridge.discovery.failures),
                },
            )
            return

        if path == "/api/blackboxes":
            self._send_json(HTTPStatus.OK, {"ok": True, **self.bridge.catalogue()})
            return

        self._fail(HTTPStatus.NOT_FOUND, f"no route for GET {path}")

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0].rstrip("/")
        parts = [unquote(part) for part in path.strip("/").split("/")]

        # ['api', 'blackboxes', <id>, 'actions', <action>]
        if len(parts) != 5 or parts[0] != "api" or parts[1] != "blackboxes" or parts[3] != "actions":
            self._fail(HTTPStatus.NOT_FOUND, f"no route for POST {path}")
            return

        box = self.bridge.discovery.find(parts[2])
        if box is None:
            self._fail(HTTPStatus.NOT_FOUND, f'no black box "{parts[2]}"')
            return

        action = box.find(parts[4])
        if action is None:
            self._fail(
                HTTPStatus.NOT_FOUND,
                f'"{box.id}" has no action "{parts[4]}"',
                actions=[candidate.name for candidate in box.actions],
            )
            return

        try:
            body = self._read_body()
        except _BadRequest as error:
            self._fail(HTTPStatus.BAD_REQUEST, str(error))
            return

        args = body.get("args") or []
        options = body.get("options") or {}
        if not isinstance(args, list) or not isinstance(options, dict):
            self._fail(HTTPStatus.BAD_REQUEST, '"args" must be a list and "options" an object')
            return

        try:
            result = action.call(args, options)
        except Exception as error:  # noqa: BLE001 -- a box may fail any way it likes
            user_error = is_user_error(error)
            if not user_error:
                # A bug in a box is worth seeing in the terminal running the bridge.
                traceback.print_exc()
            self._fail(
                HTTPStatus.BAD_REQUEST if user_error else HTTPStatus.INTERNAL_SERVER_ERROR,
                str(error) or type(error).__name__,
                kind="user" if user_error else "bug",
                blackbox=box.id,
            )
            return

        self._send_json(
            HTTPStatus.OK, {"ok": True, "data": result.data, "text": result.text}
        )


class _BadRequest(Exception):
    """Internal: a request we can reject without involving a black box."""


def serve(host: str = "127.0.0.1", port: int = 8787, *, quiet: bool = True) -> None:
    """Load the boxes and serve until interrupted."""
    bridge = Bridge.load()

    handler = type("BoundHandler", (Handler,), {"bridge": bridge, "quiet": quiet})
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True

    count = len(bridge.discovery.blackboxes)
    print(f"  bridge  http://{host}:{port}  ({count} black box{'' if count == 1 else 'es'})", flush=True)
    for box in bridge.discovery.blackboxes:
        print(f"          {box.id}  {len(box.actions)} actions", flush=True)
    for failure in bridge.discovery.failures:
        print(f"  !       {failure.directory} did not load: {failure.message}", flush=True)

    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
