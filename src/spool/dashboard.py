#!/usr/bin/env python3
"""
dashboard.py - `spool-dashboard`: single-port web dashboard for spool.

Zero-dependency (stdlib http.server) counterpart of loom's web dashboard.
Serves the static frontend from `web/` next to this file (index.html, app.js,
styles.css, assets/brand/*) plus a JSON API (`/api/data`) backed by
dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
The page polls /api/data every 10s. If `web/` is missing (e.g. a wheel built
without assets) a tiny inline fallback still exposes the JSON API.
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import unquote, urlsplit

from spool.core.paths import default_paths
from spool.dash_data import build_gateway, collect_dashboard

DEFAULT_PORT = 8090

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


def make_handler(days: int):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def _json(self, obj: Any, code: int = 200) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _file(self, body: bytes, ctype: str, no_store: bool) -> None:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store" if no_store else "max-age=300")
            self.end_headers()
            self.wfile.write(body)

        def _serve_web(self, rel: str) -> None:
            """Serve a file from WEB_DIR with path-traversal guard; 404 otherwise."""
            rel = unquote(rel).lstrip("/")
            if rel == "index.html" and not WEB_DIR.is_dir():
                self._file(FALLBACK_HTML.encode("utf-8"), MIME[".html"], no_store=True)
                return
            candidate = (WEB_DIR / rel).resolve()
            if not candidate.is_relative_to(WEB_DIR.resolve()) or not candidate.is_file():
                self._json({"error": "not found"}, 404)
                return
            ctype = MIME.get(candidate.suffix.lower(), "application/octet-stream")
            self._file(candidate.read_bytes(), ctype, no_store=candidate.suffix.lower() == ".html")

        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            if path in ("/", "/index.html"):
                self._serve_web("index.html")
            elif path == "/favicon.ico":
                self._serve_web("assets/brand/favicon-dark.svg")
            elif path.startswith("/api/health"):
                self._json({"ok": True})
            elif path.startswith("/api/data"):
                gw = build_gateway()
                self._json(collect_dashboard(gw, default_paths(), days=days))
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
    p.add_argument("--days", type=int, default=30, help="revlog window for stats (default 30)")
    p.add_argument("--once", action="store_true", help="serve one request then exit (testing)")
    return p


def main(argv: Optional[list] = None) -> int:
    args = build_parser().parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.days))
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
