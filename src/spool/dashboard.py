#!/usr/bin/env python3
"""
dashboard.py - `spool-dashboard`: single-port web dashboard for spool.

Zero-dependency (stdlib http.server) counterpart of loom's web dashboard.
Serves the static frontend from `web/` next to this file (index.html, app.js,
styles.css, assets/brand/*) plus a JSON API (`/api/data`) backed by
dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
The page polls /api/data every 10s. If `web/` is missing (e.g. a wheel built
without assets) a tiny inline fallback still exposes the JSON API.

Hardening (REV-001): query-string `?days=` is honored per request (clamped),
`/api/*` routes match exactly, path resolution is guarded against null bytes /
symlink escapes / IO races, API responses are `Cache-Control: no-store`, all
responses carry `X-Content-Type-Options: nosniff`, and /api/data payloads are
TTL-cached (5s) so 10s polls don't re-scan the vault every request.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, Optional
from urllib.parse import parse_qs, unquote, urlsplit

from spool.core.paths import Paths, default_paths


class ThreadingHTTPServer(ThreadingHTTPServer):  # type: ignore[misc, valid-type]
    """ThreadingHTTPServer that treats client disconnects as normal, not errors.

    Browsers abort /api/data polls on reload/tab-close; the default
    socketserver handle_error spams the console with BrokenPipeError
    tracebacks for every one of those. Real (unexpected) errors still print.
    daemon_threads on the class so every construction is Ctrl-C-safe (REV-002).
    """

    daemon_threads = True

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
            return  # client went away mid-response — not a server error
        super().handle_error(request, client_address)
from spool.dash_data import build_gateway, collect_dashboard

DEFAULT_PORT = 8090
MAX_DAYS = 3650
CACHE_TTL = 5.0  # seconds; the page polls every 10s

WEB_DIR = _Path(__file__).resolve().parent / "web"

MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".json": "application/json; charset=utf-8",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}

# Last-resort page when web/ assets are absent: still functional (raw JSON).
FALLBACK_HTML = """<!doctype html><meta charset="utf-8"><title>spool dashboard</title>
<body style="background:#14110f;color:#e8e2d9;font:14px monospace">
<p>spool dashboard — web/ assets missing, showing raw <code>/api/data</code>:</p>
<pre id="o">loading…</pre>
<script>fetch("/api/data").then(r=>r.json()).then(d=>{document.getElementById("o").textContent=JSON.stringify(d,null,1)}).catch(e=>{document.getElementById("o").textContent=String(e)})</script>
</body>"""


class PayloadCache:
    """Tiny thread-safe TTL cache for /api/data payloads."""

    def __init__(self, ttl: float = CACHE_TTL) -> None:
        self.ttl = ttl
        self._lock = threading.Lock()
        self._key: Optional[tuple] = None
        self._ts = 0.0
        self._value: Any = None

    def get(self, key: tuple, factory: Callable[[], Any]) -> Any:
        with self._lock:
            if self._key == key and (time.monotonic() - self._ts) < self.ttl and self._value is not None:
                return self._value
            value = factory()
            self._key, self._ts, self._value = key, time.monotonic(), value
            return value


def make_handler(days: int, paths: Optional[Paths] = None,
                 gateway_factory: Optional[Callable[[], Any]] = None,
                 cache: Optional[PayloadCache] = None,
                 web_dir: Optional[_Path] = None):
    """Build the request handler. `paths`/`gateway_factory`/`web_dir` are injectable
    so tests can serve /api/data and statics hermetically (REV-001/002)."""
    paths = paths or default_paths()
    web = web_dir or WEB_DIR  # REV-002: no module-global mutation in tests
    gateway_factory = gateway_factory or (lambda: build_gateway(paths))  # REV-002: use injected paths
    cache = cache or PayloadCache()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def _json(self, obj: Any, code: int = 200) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _file(self, body: bytes, ctype: str, no_store: bool) -> None:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store" if no_store else "max-age=300")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _serve_web(self, rel: str) -> None:
            """Serve a file from WEB_DIR with path-traversal guard; 404 otherwise."""
            try:
                rel = unquote(rel).lstrip("/")
                if rel == "index.html" and not (web / "index.html").is_file():
                    self._file(FALLBACK_HTML.encode("utf-8"), MIME[".html"], no_store=True)
                    return
                candidate = (web / rel).resolve()
                if not candidate.is_relative_to(web.resolve()) or not candidate.is_file():
                    self._json({"error": "not found"}, 404)
                    return
                body = candidate.read_bytes()
            except (ValueError, OSError):
                # null bytes (%00), symlink escapes, IO races -> never leak, just 404
                self._json({"error": "not found"}, 404)
                return
            ctype = MIME.get(candidate.suffix.lower(), "application/octet-stream")
            self._file(body, ctype, no_store=candidate.suffix.lower() == ".html")

        def do_GET(self) -> None:
            split = urlsplit(self.path)
            path = split.path
            if path in ("/", "/index.html"):
                self._serve_web("index.html")
            elif path == "/favicon.ico":
                self._serve_web("assets/brand/favicon-dark.svg")
            elif path == "/api/health":
                self._json({"ok": True})
            elif path == "/api/data":
                q_days = parse_qs(split.query).get("days")
                req_days = days
                if q_days:
                    try:
                        req_days = max(1, min(MAX_DAYS, int(q_days[0])))
                    except (ValueError, IndexError):
                        req_days = days
                self._json(cache.get(("data", req_days), lambda: collect_dashboard(
                    gateway_factory(), paths, days=req_days)))
            else:
                self._serve_web(path)

    return Handler


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-dashboard",
        description="Single-port web dashboard for spool (stdlib http.server; loom-style).",
    )
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--days", type=int, default=30, help="default revlog window for stats, clamped 1..3650 (default 30; /api/data?days=N overrides per request)")
    p.add_argument("--once", action="store_true", help="serve one request then exit (testing)")
    return p


def main(argv: Optional[list] = None) -> int:
    args = build_parser().parse_args(argv)
    args.days = max(1, min(MAX_DAYS, args.days))  # REV-002: clamp CLI default too
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"spool-dashboard: WARNING binding non-loopback {args.host} — the dashboard has no auth", flush=True)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.days))
    server.daemon_threads = True  # REV-002: stalled socket must not block Ctrl-C
    print(f"spool-dashboard on http://{args.host}:{args.port} (Ctrl-C to stop)", flush=True)
    try:
        if args.once:
            server.handle_request()
        else:
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
