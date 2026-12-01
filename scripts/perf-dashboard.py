#!/usr/bin/env python3
"""perf-dashboard.py — FUT-019 load-budget harness for `spool-dashboard`.

Measures, on a private server, the things the load budget is written in:

  * `GET /api/data?fast=1` TTFB distribution (the first-paint path, must never block)
  * warm-hit distribution and `X-Cache`/`Server-Timing`/ETag behaviour
  * conditional revalidation: `If-None-Match` -> `304` with no body
  * optional browser pass (needs `chromium`): CLS, LCP and long tasks while the page
    swaps skeleton -> content, via PerformanceObserver in a headless page

Zero dependencies (stdlib only), same rule as the rest of spool. Exits non-zero when a
budget is breached, so CI/the repo — not a human reading a report — decides.

Usage:
    python3 scripts/perf-dashboard.py                 # server-only budgets
    python3 scripts/perf-dashboard.py --browser       # + headless Chromium page metrics
    python3 scripts/perf-dashboard.py --samples 50 --json out.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

# ---------- budgets (single source of truth: tests import these) ----------
from spool.perf_budget import BUDGETS, rows as budget_rows  # noqa: E402


def _percentile(values, pct):
    if not values:
        return float("nan")
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[k]


def _get(url, headers=None, timeout=60):
    req = urllib.request.Request(url, headers=headers or {})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return {"ms": (time.perf_counter() - t0) * 1000, "status": r.status,
                    "bytes": len(body), "headers": dict(r.headers), "body": body}
    except urllib.error.HTTPError as e:            # 304 arrives here
        return {"ms": (time.perf_counter() - t0) * 1000, "status": e.code,
                "bytes": 0, "headers": dict(e.headers), "body": b""}


def start_server(port=0):
    """Private dashboard on a loopback port, from this checkout."""
    import spool.dashboard as dashboard
    server = dashboard.ThreadingHTTPServer(("127.0.0.1", port),
                                          dashboard.make_handler(30))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, server.server_address[1]


def sample(base, path, n, headers=None):
    out = []
    for _ in range(n):
        r = _get(base + path, headers=headers)
        out.append(r)
    return out


def wait_until_warm(base, timeout=90.0):
    """Poll the fast path until the server has no `pending` sections left."""
    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        payload = json.loads(_get(base + "/api/data?days=30&fast=1")["body"] or b"{}")
        if not payload.get("pending"):
            return time.perf_counter() - (deadline - timeout), payload.get("pending") or []
        time.sleep(0.2)
    return timeout, ["timeout"]


def server_report(base, samples, complete_timeout=0):
    first = _get(base + "/api/data?days=30&fast=1")
    warm_s, _ = wait_until_warm(base)
    fast = sample(base, "/api/data?days=30&fast=1", samples)
    head = fast[-1]
    etag = head["headers"].get("ETag")
    cond = _get(base + "/api/data?days=30&fast=1",
                headers={"If-None-Match": etag} if etag else {})

    def dist(rows):
        ms = [r["ms"] for r in rows]
        return {"p50": _percentile(ms, 50), "p95": _percentile(ms, 95),
                "max": max(ms), "bytes": rows[-1]["bytes"],
                "x_cache": rows[-1]["headers"].get("X-Cache"),
                "server_timing": rows[-1]["headers"].get("Server-Timing")}

    if complete_timeout:
        complete = _get(base + "/api/data?days=30", timeout=complete_timeout)
        body = json.loads(complete["body"] or b"{}")
        complete_rep = {"ms": complete["ms"], "bytes": complete["bytes"],
                        "keys": sorted(body), "pending": body.get("pending"),
                        "missing": [k for k in ("nudge", "stats", "doctor", "lint", "drafts")
                                    if body.get(k) is None]}
    else:
        # completeness is pinned hermetically by tests/test_perf_budget.py; on live Anki
        # the doctor section alone can exceed any sane harness timeout.
        complete_rep = {"ms": float("nan"), "bytes": 0, "keys": [], "pending": None,
                        "missing": []}

    return {
        "cold_first": {"ms": first["ms"], "bytes": first["bytes"],
                       "pending": json.loads(first["body"] or b"{}").get("pending"),
                       "x_cache": first["headers"].get("X-Cache"),
                       "server_timing": first["headers"].get("Server-Timing")},
        "warm_up_s": warm_s,
        "fast": dist(fast),
        "complete": complete_rep,
        "etag": etag,
        "revalidate": {"status": cond["status"], "bytes": cond["bytes"],
                       "server_timing": cond["headers"].get("Server-Timing")},
    }


def browser_report(base):
    """Headless Chromium: CLS / LCP / long tasks across skeleton -> content.

    The page is served through a same-origin proxy that injects the PerformanceObserver
    probe into index.html, so `/app.js` and `/api/data` keep working unchanged.
    """
    chrome = shutil.which("chromium") or shutil.which("google-chrome") or shutil.which("chrome")
    if not chrome:
        return {"skipped": "chromium not found"}
    probe = r"""
<script>
window.__perf = {cls: 0, lcp: 0, longtasks: [], longtask_at: [], shifts: 0};
try {
  window.__perf.shift_nodes = [];
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) {
      window.__perf.cls += e.value; window.__perf.shifts++;
      for (const s of (e.sources || []).slice(0, 2)) {
        const n = s.node;
        if (n) window.__perf.shift_nodes.push((n.tagName || '?').toLowerCase() + '.' +
          String(n.className || '').trim().split(/\s+/).join('.') + ':' + e.value.toFixed(4));
      }
    } })
    .observe({type: 'layout-shift', buffered: true});
  new PerformanceObserver((l) => { const e = l.getEntries(); window.__perf.lcp = e[e.length-1].startTime; })
    .observe({type: 'largest-contentful-paint', buffered: true});
  new PerformanceObserver((l) => { for (const e of l.getEntries()) {
      window.__perf.longtasks.push(Math.round(e.duration));
      window.__perf.longtask_at.push(Math.round(e.startTime));
    } })
    .observe({type: 'longtask', buffered: true});
} catch (e) { window.__perf.error = String(e); }
setTimeout(() => {
  const pre = document.createElement('pre');
  pre.textContent = 'PERF_JSON:' + JSON.stringify(window.__perf);
  document.body.appendChild(pre);
}, 5000);
</script>
"""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Proxy(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            try:
                with urllib.request.urlopen(base + self.path, timeout=90) as r:
                    body, ctype, status = r.read(), r.headers.get("Content-Type", "text/html"), r.status
            except Exception as exc:                     # 404s from the dashboard
                body, ctype, status = str(exc).encode(), "text/plain", 502
            if ctype.startswith("text/html"):
                body = body.replace(b"</body>", probe.encode() + b"</body>")
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    proxy = ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    port = proxy.server_address[1]
    try:
        out = subprocess.run(
            [chrome, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
             "--virtual-time-budget=20000", "--window-size=1280,900", "--dump-dom",
             f"http://127.0.0.1:{port}/?days=30#overview"],
            capture_output=True, text=True, timeout=300)
    finally:
        proxy.shutdown()
        proxy.server_close()
    import html as _html
    dom = _html.unescape(out.stdout)
    marker = "PERF_JSON:"
    i = dom.rfind(marker)   # the injected script text also contains the marker
    if i < 0:
        return {"error": "no PERF_JSON in DOM", "stderr": out.stderr[-400:]}
    depth, start = 0, i + len(marker)
    for j in range(start, len(dom)):
        if dom[j] == "{":
            depth += 1
        elif dom[j] == "}":
            depth -= 1
            if depth == 0:
                perf = json.loads(dom[start:j + 1])
                break
    else:
        return {"error": "unbalanced PERF_JSON"}
    perf["long_task_max"] = max(perf.get("longtasks") or [0])
    perf["long_tasks"] = len(perf.get("longtasks") or [])
    return perf


def evaluate(rep):
    """Return list of (budget, value, limit, ok) — same rows the test suite enforces."""
    return budget_rows(rep)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="perf-dashboard.py", description=__doc__.splitlines()[0])
    ap.add_argument("--samples", type=int, default=30)
    ap.add_argument("--browser", action="store_true", help="also measure CLS/LCP in headless Chromium")
    ap.add_argument("--json", default=None, help="write the raw report here")
    ap.add_argument("--complete", type=float, default=0,
                    help="also time the blocking /api/data path (seconds of patience; live "
                         "doctor can take minutes — completeness is covered by the unit gate)")
    args = ap.parse_args(argv)

    server, port = start_server()
    base = f"http://127.0.0.1:{port}"
    try:
        # the server warms in the background; sample the *first* second separately so the
        # cold budget is measured before warm-up can hide it.
        rep = server_report(base, args.samples, complete_timeout=args.complete)
        if args.browser:
            rep["browser"] = browser_report(base)
    finally:
        server.shutdown()
        server.server_close()

    rows = evaluate(rep)
    print(f"\n{'metric':<26}{'value':>12}{'budget':>12}  verdict")
    print("-" * 62)
    failed = False
    for name, value, limit, ok in rows:
        shown = f"{value:.1f}" if isinstance(value, float) else str(value)
        print(f"{name:<26}{shown:>12}{str(limit):>12}  {'ok' if ok else 'FAIL'}")
        failed = failed or not ok
    print(f"\nServer-Timing (cold first): {rep['cold_first']['server_timing']}")
    print(f"X-Cache: cold={rep['cold_first']['x_cache']} warm={rep['fast']['x_cache']}"
          f" | warm-up {rep['warm_up_s']:.1f}s"
          f" | complete payload "
          f"{'measured' if rep['complete']['bytes'] else 'not measured (--complete)'}")
    if rep["revalidate"]["status"] != 304:
        print(f"revalidate returned {rep['revalidate']['status']} (expected 304)")
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
        print(f"raw report -> {args.json}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
