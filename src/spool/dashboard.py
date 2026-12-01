#!/usr/bin/env python3
"""
dashboard.py - `spool-dashboard`: single-port web dashboard for spool.

Zero-dependency (stdlib http.server) counterpart of loom's web dashboard.
Serves the static frontend from `web/` next to this file (index.html, app.js,
styles.css, assets/brand/*) plus a JSON API (`/api/data`) backed by
dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
The page polls /api/data every 10s. If `web/` is missing (e.g. a wheel built
without assets) a tiny inline fallback still exposes the JSON API.

FUT-019 (load budget): a full collection measured 28.8s cold (doctor 11s, drafts
4.7s, lint 4.0s), and the old 5s whole-payload TTL was shorter than the 10s poll,
so the server recomputed everything forever. Sections are now cached
independently (`SectionStore`): `GET /api/data` stays complete (TUI, curl, tests)
while `GET /api/data?fast=1` never blocks — it answers from cache, marks
not-yet-computed sections as `pending`, and refreshes them in background threads
(single-flight). Responses carry `Server-Timing` per section, `X-Cache`, and an
`ETag` so unchanged payloads revalidate to `304`.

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
import hashlib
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
from spool.dash_data import (SECTIONS, SECTION_BY_NAME, Section, build_gateway,
                             collect_dashboard, section_fallback)

DEFAULT_PORT = 8090
MAX_DAYS = 3650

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



# FUT-021: the section cache is shared with the TUI. REV-009's constants
# (ERROR_TTL) live there too, and are re-exported so `dashboard.X` keeps working.
from spool.dash_cache import ERROR_TTL, SOURCE_TTL, SectionStore  # noqa: E402


def make_handler(days: int, paths: Optional[Paths] = None,
                 gateway_factory: Optional[Callable[[], Any]] = None,
                 store: Optional[SectionStore] = None,
                 web_dir: Optional[_Path] = None,
                 sections: Optional[tuple] = None):
    """Build the request handler. `paths`/`gateway_factory`/`web_dir`/`store` are
    injectable so tests can serve /api/data and statics hermetically (REV-001/002)."""
    paths = paths or default_paths()
    web = web_dir or WEB_DIR  # REV-002: no module-global mutation in tests
    gateway_factory = gateway_factory or (lambda: build_gateway(paths))  # REV-002: use injected paths
    store = store or SectionStore(sections or SECTIONS)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def _send(self, body: bytes, code: int, ctype: str, cache: str,
                  extra: Optional[Dict[str, str]] = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj: Any, code: int = 200,
                  extra: Optional[Dict[str, str]] = None,
                  cache: str = "no-store") -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            etag = '"%s"' % hashlib.sha256(body).hexdigest()[:16]
            headers = dict(extra or {})
            headers["ETag"] = etag
            if code == 200 and self.headers.get("If-None-Match") == etag:
                # FUT-019: unchanged payload -> revalidate to 304, no body on the wire
                self.send_response(304)
                self.send_header("Cache-Control", cache)
                self.send_header("ETag", etag)
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                return
            self._send(body, code, "application/json; charset=utf-8", cache, headers)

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
                self._json({"ok": True, "days": days, "sections": store.ages()})
            elif path == "/api/data":
                qs = parse_qs(split.query)
                q_days = qs.get("days")
                req_days = days
                if q_days:
                    try:
                        req_days = max(1, min(MAX_DAYS, int(q_days[0])))
                    except (ValueError, IndexError):
                        req_days = days
                fast = (qs.get("fast") or ["0"])[0] not in ("0", "", "false", "no")
                payload = store.payload(gateway_factory, paths, req_days, wait=not fast)
                timings = payload.pop("_timings", {})
                computed = payload.pop("_computed", [])
                server_timing = ", ".join(f"{name};dur={dur}" for name, dur in timings.items())
                if computed:
                    xcache = "miss"
                elif payload.get("pending"):
                    xcache = "cold"        # nothing computed inline, but sections are queued
                else:
                    xcache = "hit"
                self._json(payload, extra={
                    "Server-Timing": server_timing,
                    "X-Cache": xcache,
                }, cache="no-cache")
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
    paths = default_paths()
    store = SectionStore()
    if not args.once:
        # FUT-019: fill every section in the background so the first tab never pays the
        # cold collection (28.8s measured); requests during warm-up get `pending` instead.
        threading.Thread(target=lambda: store.warm(lambda: build_gateway(paths), paths, args.days),
                         daemon=True).start()
    server = ThreadingHTTPServer((args.host, args.port),
                                 make_handler(args.days, paths=paths, store=store))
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
