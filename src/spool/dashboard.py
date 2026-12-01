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
SOURCE_TTL = 60.0  # gateway.channel() is a probe: cache it
ERROR_TTL = 5.0    # REV-009 (F10): a degraded section is retried quickly, never pinned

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


class SectionStore:
    """Per-section payload cache: TTL freshness, stale-while-revalidate,
    single-flight background refresh, and per-section timings.

    Two assembly modes, both from the same cache:

    * `wait=True` (plain `GET /api/data`) — every section is returned; a stale or
      missing one is computed inline, so the payload is always complete. This is the
      contract the TUI, curl and the existing tests rely on.
    * `wait=False` (`GET /api/data?fast=1`) — never blocks: cached values are served at
      any age, missing cheap sections are computed inline, missing expensive ones are
      reported in `pending` and filled by daemon threads.

    Single-flight is keyed by (section, days): concurrent requests can never run the
    same expensive collection twice, and a background refresh never duplicates work.
    """

    def __init__(self, sections=SECTIONS, clock: Callable[[], float] = time.monotonic,
                 start_thread: Optional[Callable[[Callable[[], None]], None]] = None) -> None:
        self.sections = {s.name: s for s in sections}
        self._clock = clock
        self._start_thread = start_thread or self._thread_start
        self._lock = threading.Lock()
        self._values: Dict[str, Any] = {}
        self._ts: Dict[str, float] = {}
        self._days: Dict[str, int] = {}
        self._ttl: Dict[str, float] = {}   # REV-009 (F10): effective TTL (short for degraded)
        self._locks: Dict[tuple, threading.Lock] = {}
        self._scan: Any = None
        self._scan_paths: Optional[str] = None
        self._inflight: set = set()   # keys with a worker running or queued

    # -- internals -------------------------------------------------------
    @staticmethod
    def _thread_start(fn: Callable[[], None]) -> None:
        t = threading.Thread(target=fn, daemon=True)
        t.start()

    def _age(self, name: str) -> Optional[float]:
        ts = self._ts.get(name)
        return None if ts is None else self._clock() - ts

    def _fresh(self, sec: Section, days: int) -> bool:
        age = self._age(sec.name)
        # REV-009 (F10): a degraded payload carries a short TTL — a transient doctor/lint
        # error used to be cached for the section's full TTL (up to 900s).
        ttl = self._ttl.get(sec.name, sec.ttl)
        return age is not None and age < ttl and self._days.get(sec.name) == days

    def _vault(self, paths: Any) -> Any:
        """One VaultScan per store: every section reuses its file list and parses.

        The scan's list TTL (30s) is shorter than the longest section TTL, so a dashboard
        collection never walks the vault more than once per half minute, while an edited
        file is still re-read immediately (content cache is keyed by mtime+size).
        """
        from spool.core import vault
        key = "|".join(str(r) for r in getattr(paths, "scan_roots_str", []) or [])
        with self._lock:
            if self._scan is None or self._scan_paths != key:
                self._scan = vault.open_scan(getattr(paths, "scan_roots_str", []) or [], ttl=30.0)
                self._scan_paths = key
            return self._scan

    def _compute(self, sec: Section, gateway: Any, paths: Any, days: int, source: str) -> Any:
        try:
            return sec.compute(gateway, paths, days, source, scan=self._vault(paths))
        except Exception as exc:  # never raises: sections degrade independently
            return section_fallback(sec.name, exc, source)

    def _key_lock(self, key: tuple) -> threading.Lock:
        with self._lock:
            lock = self._locks.get(key)
            if lock is None:
                lock = self._locks[key] = threading.Lock()
            return lock

    def _refresh(self, sec: Section, gateway: Any, paths: Any, days: int,
                 source: Optional[str], force: bool = False) -> None:
        """Compute one section under its single-flight key lock.

        `force=False` (the complete path) re-checks freshness after acquiring the lock, so
        a concurrent request that just computed the value is not recomputed. A waiter
        blocks until the in-flight compute finishes — that is what keeps the complete
        payload complete even when a fast path started the same section first.
        """
        key = (sec.name, days)
        with self._key_lock(key):
            if not force and self._fresh(sec, days):
                with self._lock:
                    return self._values.get(sec.name)
            value = self._compute(sec, gateway, paths, days, source or "none")
            degraded = isinstance(value, dict) and bool(value.get("error"))
            with self._lock:
                self._values[sec.name] = value
                self._ts[sec.name] = self._clock()
                self._days[sec.name] = days
                self._ttl[sec.name] = min(sec.ttl, ERROR_TTL) if degraded else sec.ttl
            # REV-009 (F6): hand back OUR value. The store keeps one slot per section
            # name, so re-reading `_values` after the lock could return another
            # `days` window that refreshed concurrently.
            return value

    def _refresh_async(self, sec: Section, gateway: Any, paths: Any, days: int,
                       source: Optional[str]) -> None:
        """Queue a background refresh unless one is already running for this key.

        The `_inflight` set is the *spawn* guard (40 polls must not mean 40 threads); the
        per-key lock inside `_refresh` is the *work* guard. `force=False` means a worker
        that waited on the lock skips the compute when the value just became fresh.
        """
        key = (sec.name, days)
        with self._lock:
            if key in self._inflight:
                return
            self._inflight.add(key)

        def run() -> None:
            try:
                self._refresh(sec, gateway, paths, days, source)
            finally:
                with self._lock:
                    self._inflight.discard(key)

        try:
            self._start_thread(run)
        except Exception as exc:  # e.g. "can't start new thread" under memory pressure
            # REV-009 (F10): without this the key stayed in _inflight forever, so that
            # section could never be refreshed again.
            with self._lock:
                self._inflight.discard(key)
            print(f"[dashboard] background refresh skipped: {exc}", file=sys.stderr)

    def _probe_async(self, gateway_factory: Callable[[], Any]) -> None:
        """Single-flight background refresh of the cached source probe.

        REV-009 (S3): `source()` spawned a thread per request while the probe was
        expired — a cold dashboard could queue dozens of AnkiConnect probes.
        """
        key = ("source", 0)
        with self._lock:
            if key in self._inflight:
                return
            self._inflight.add(key)

        def run() -> None:
            try:
                self.source(gateway_factory, wait=True)
            finally:
                with self._lock:
                    self._inflight.discard(key)

        try:
            self._start_thread(run)
        except Exception as exc:
            with self._lock:
                self._inflight.discard(key)
            print(f"[dashboard] source probe skipped: {exc}", file=sys.stderr)

    def source(self, gateway_factory: Callable[[], Any], wait: bool = True) -> Optional[str]:
        """Cached gateway.channel() probe.

        The probe talks to AnkiConnect (~50-330ms observed), so a stale-but-known value is
        served as-is on the fast path and refreshed in the background; only a completely
        unknown source blocks.
        """
        age = self._age("source")
        if age is not None and (age < SOURCE_TTL or not wait):
            if age >= SOURCE_TTL:
                self._probe_async(gateway_factory)
            return self._values["source"]
        if not wait:
            # unknown source on the fast path: answer now, probe in the background
            self._probe_async(gateway_factory)
            return None
        try:
            value = gateway_factory().channel
        except Exception:
            value = "none"
        with self._lock:
            self._values["source"] = value
            self._ts["source"] = self._clock()
        return value

    # -- assembly --------------------------------------------------------
    def payload(self, gateway_factory: Callable[[], Any], paths: Any, days: int,
                wait: bool = True) -> Any:
        t0 = time.perf_counter()
        out: Dict[str, Any] = {}
        timings: Dict[str, float] = {}
        pending = []
        computed: list = []
        source = self.source(gateway_factory, wait=wait)
        if source:
            out["source"] = source
        gateway = None

        def gw() -> Any:
            nonlocal gateway
            if gateway is None:
                gateway = gateway_factory()
            return gateway

        for sec in self.sections.values():
            hit = self._values.get(sec.name) if self._days.get(sec.name) == days else None
            fresh = self._fresh(sec, days)
            if fresh or (hit is not None and not wait):
                out[sec.name] = hit
                timings[sec.name] = 0.0
                if not fresh:
                    self._refresh_async(sec, gw(), paths, days, source)  # SWR
                continue
            if not wait and not sec.cheap:
                pending.append(sec.name)          # never block the fast path
                self._refresh_async(sec, gw(), paths, days, source)
                continue
            sec_t0 = time.perf_counter()
            value = self._refresh(sec, gw(), paths, days, source)
            timings[sec.name] = round((time.perf_counter() - sec_t0) * 1000, 1)
            computed.append(sec.name)
            out[sec.name] = value   # REV-009 (F6): never re-read the shared slot

        out["pending"] = pending
        # REV-009 (F5): stamp the moment the DATA was computed, not the moment this
        # request arrived. A per-second timestamp made every poll a new ETag (no 304)
        # and defeated the client's no-op render skip.
        with self._lock:
            stamps = [ts for ts in self._ts.values() if ts is not None]
        out["generated_at"] = int(max(stamps)) if stamps else int(time.time())
        timings["total"] = round((time.perf_counter() - t0) * 1000, 1)
        out["_timings"] = timings    # both stripped before serialisation
        out["_computed"] = computed
        return out

    def warm(self, gateway_factory: Callable[[], Any], paths: Any, days: int) -> None:
        """Fire one background refresh per stale/missing section, in parallel.

        Sequential warming let the slowest section (doctor, measured >100s under
        AnkiConnect contention) delay lint and drafts behind it; one thread per section
        means every section lands as soon as its own source answers.
        """
        gateway = gateway_factory()
        source = self.source(gateway_factory)
        for sec in self.sections.values():
            if not self._fresh(sec, days):
                self._refresh_async(sec, gateway, paths, days, source)

    def ages(self) -> Dict[str, Any]:
        with self._lock:
            return {name: (None if ts is None else round(self._clock() - ts, 1))
                    for name, ts in self._ts.items()}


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
