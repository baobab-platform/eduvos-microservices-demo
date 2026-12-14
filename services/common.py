"""Small dependency-free HTTP and persistence adapters for the teaching lab."""

import json
import logging
import os
import re
import sqlite3
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from datetime import datetime, timezone
from collections import deque
from threading import Lock
from urllib.parse import urlsplit

logging.basicConfig(level=logging.INFO, format="%(message)s")
TRACE = re.compile(r"00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})")
KEY = re.compile(r"[A-Za-z0-9_-]{1,80}")


def database(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=5, isolation_level=None)
    connection.row_factory = sqlite3.Row
    return connection


_observations = deque(maxlen=60)
_observation_lock = Lock()
_counts = {"success": 0, "failure": 0, "retry": 0, "dependency_failure": 0}


def observations():
    with _observation_lock:
        return {"events": list(_observations), "counts": dict(_counts)}


def event(**fields):
    fields.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    fields.setdefault("event", "http_request")
    path = fields.get("path", "")
    if not path.startswith("/assets/") and path not in {"/health", "/api/dashboard", "/observations"}:
        with _observation_lock:
            _observations.append(fields)
            if fields["event"] == "http_request":
                _counts["failure" if fields["status"] >= 400 else "success"] += 1
            if fields["event"] == "dependency_failure":
                _counts["dependency_failure"] += 1
                _counts["retry"] += bool(fields["backoff_seconds"])
    logging.info(json.dumps(fields, separators=(",", ":")))


class HTTPError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def read_json(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError
            value = json.loads(self.rfile.read(size))
            if not isinstance(value, dict):
                raise ValueError
            return value
        except (ValueError, UnicodeError):
            raise HTTPError(400, "Expected a JSON object of at most 4096 bytes")

    def dispatch(self):
        started = time.monotonic()
        match = TRACE.fullmatch(self.headers.get("traceparent", ""))
        self.trace_id = (
            match[1]
            if match and int(match[1], 16) and int(match[2], 16)
            else uuid.uuid4().hex
        )
        self.parent_id = (
            match[2] if match and int(match[1], 16) and int(match[2], 16) else None
        )
        self.span_id = uuid.uuid4().hex[:16]
        flags = match[3] if self.parent_id else "00"
        self.traceparent = f"00-{self.trace_id}-{self.span_id}-{flags}"
        media_type = None
        try:
            if self.command == "POST":
                origin = self.headers.get("Origin")
                if origin and origin != f"http://{self.headers.get('Host', '')}":
                    raise HTTPError(403, "Cross-origin writes are disabled")
            self.path = urlsplit(self.path).path
            if self.command == "GET" and self.path == "/observations":
                status, body = 200, observations()
            else:
                result = self.server.app(self)
                status, body = result[:2]
                if len(result) == 3:
                    media_type = result[2]
        except HTTPError as exc:
            status, body = exc.status, {"error": exc.message}
        except Exception:
            status, body = 500, {"error": "Internal error"}
            logging.exception("Unhandled server exception")
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        try:
            self.send_response(status)
            self.send_header(
                "Content-Type",
                media_type or "application/json",
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            if media_type and media_type.startswith("text/html"):
                self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Trace-Id", self.trace_id)
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            event(
                service=self.server.name,
                method=self.command,
                path=self.path.split("?")[0],
                status=status,
                trace_id=self.trace_id,
                span_id=self.span_id,
                parent_span_id=self.parent_id,
                operation_id=self.path.rsplit("/", 1)[-1] if self.path.startswith(("/orders/", "/reservations/")) else None,
                duration_ms=round((time.monotonic() - started) * 1000, 2),
            )

    do_GET = dispatch
    do_POST = dispatch


def serve(name, port, app):
    server = ThreadingHTTPServer((os.getenv("BIND_HOST", "127.0.0.1"), port), Handler)
    server.name, server.app = name, app
    event(service=name, event="startup", port=port)
    server.serve_forever()


def validate_order(payload):
    sku, quantity = payload.get("sku"), payload.get("quantity")
    if (
        set(payload) != {"sku", "quantity"}
        or not isinstance(sku, str)
        or not KEY.fullmatch(sku)
        or type(quantity) is not int
        or not 1 <= quantity <= 100
    ):
        raise HTTPError(400, "Provide sku and integer quantity (1–100)")
    return sku, quantity
