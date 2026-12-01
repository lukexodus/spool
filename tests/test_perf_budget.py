#!/usr/bin/env python3
"""FUT-019 gate: the dashboard's load budget, enforced by the test suite.

These are the cheap, hermetic parts of `scripts/perf-dashboard.py` — no browser, no live
Anki, no sleeping on the real collector. A deliberately slow injected section stands in
for the 11 s doctor / 4 s lint so the contract can be asserted in milliseconds:

  * `?fast=1` never blocks, even when a section takes ~0.4 s to compute
  * missing expensive sections are reported as `pending`, never as fake zeros
  * the complete path (`/api/data`) still returns every section
  * stale sections are served immediately and refreshed once (single-flight)
  * `Server-Timing`, `X-Cache`, `ETag` and `If-None-Match` -> `304` are on the wire
"""

from __future__ import annotations

import json
import pathlib
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

import spool.dashboard as dashboard  # noqa: E402
from spool.dash_data import Section  # noqa: E402
from spool.perf_budget import BUDGETS  # noqa: E402


class BudgetConstantsTests(unittest.TestCase):
    def test_budgets_are_defined_once_and_sane(self) -> None:
        self.assertLessEqual(BUDGETS["cold_first_ttfb_ms"], 500)
        self.assertLessEqual(BUDGETS["fast_path_p95_ms"], BUDGETS["cold_first_ttfb_ms"])
        # not literally 0: the source pill's own text reflows once. 0.01 is an order of
        # magnitude under Web Vitals "good" (0.1) and still fails the pre-fix 0.0246.
        self.assertLessEqual(BUDGETS["cls"], 0.01)
        self.assertLessEqual(BUDGETS["long_task_ms"], 100)
        # the harness must not carry a second copy of these numbers
        script = (pathlib.Path(__file__).resolve().parent.parent /
                  "scripts" / "perf-dashboard.py").read_text(encoding="utf-8")
        self.assertIn("from spool.perf_budget import BUDGETS", script)


class SlowCollector:
    """Counts real computes and sleeps instead of reading the vault."""

    def __init__(self, delay: float = 0.4) -> None:
        self.delay = delay
        self.calls = 0
        self._lock = threading.Lock()

    def __call__(self, gateway, paths, days, source, scan=None):
        with self._lock:
            self.calls += 1
        time.sleep(self.delay)
        return {"n": self.calls, "days": days}


class _ServerCase(unittest.TestCase):
    delay = 0.4

    def setUp(self) -> None:
        self.slow = SlowCollector(self.delay)
        self.sections = (Section("slow", 0.05, False, self.slow),)
        self.tmp = tempfile.mkdtemp(prefix="spool_perf_")
        self.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(
            30, gateway_factory=lambda: type("G", (), {"channel": "fixture"})(),
            sections=self.sections))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def get(self, path, headers=None, timeout=10):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:      # 304 is an "error" to urlopen
            return e.code, dict(e.headers), e.read()


class FastPathBudgetTests(_ServerCase):
    def test_first_fast_request_does_not_wait_for_a_slow_section(self) -> None:
        t0 = time.perf_counter()
        status, headers, body = self.get("/api/data?fast=1")
        elapsed_ms = (time.perf_counter() - t0) * 1000
        payload = json.loads(body)
        self.assertEqual(status, 200)
        self.assertLess(elapsed_ms, BUDGETS["cold_first_ttfb_ms"],
                        f"fast path blocked for {elapsed_ms:.0f}ms")
        self.assertEqual(payload["pending"], ["slow"], "slow section must be reported pending")
        self.assertIsNone(payload.get("slow"), "pending section must not fake a value")
        self.assertEqual(headers.get("X-Cache"), "cold")

    def test_stale_section_is_served_immediately_then_refreshed(self) -> None:
        self.get("/api/data?fast=1")                     # cold: queues the first compute
        deadline = time.time() + 3.0
        while time.time() < deadline:
            payload = json.loads(self.get("/api/data?fast=1")[2])
            if payload.get("slow"):
                break
            time.sleep(0.02)
        first = payload["slow"]
        self.assertIsNotNone(first, "the background compute must land")

        time.sleep(0.1)                                  # TTL (0.05s) has expired
        t0 = time.perf_counter()
        stale = json.loads(self.get("/api/data?fast=1")[2])
        self.assertLess((time.perf_counter() - t0) * 1000, BUDGETS["fast_path_p95_ms"],
                        "a stale section must be served, not recomputed inline")
        self.assertEqual(stale["slow"], first, "the stale value is what gets served")

        # ...and a refresh does land, without the reader paying for it
        deadline = time.time() + 3.0
        while time.time() < deadline:
            later = json.loads(self.get("/api/data?fast=1")[2])
            if later.get("slow") != first:
                break
            time.sleep(0.02)
        self.assertNotEqual(later.get("slow"), first, "a stale read must trigger a refresh")

    def test_concurrent_fast_requests_compute_a_section_once(self) -> None:
        results = []

        def hit():
            results.append(self.get("/api/data?fast=1")[0])

        threads = [threading.Thread(target=hit) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        time.sleep(self.delay + 0.1)
        self.assertEqual(results, [200, 200, 200, 200])
        self.assertEqual(self.slow.calls, 1, "single-flight must collapse concurrent requests")

    def test_complete_path_still_returns_every_section(self) -> None:
        payload = json.loads(self.get("/api/data")[2])
        self.assertEqual(payload["pending"], [])
        self.assertIsNotNone(payload["slow"], "complete payload must include the section")
        self.assertEqual(payload["slow"]["days"], 30)


class HeaderContractTests(_ServerCase):
    delay = 0.0

    def test_server_timing_cache_etag_and_304(self) -> None:
        status, headers, body = self.get("/api/data")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Cache-Control"), "no-cache")
        self.assertIn("total;dur=", headers.get("Server-Timing", ""))
        self.assertIn("slow;dur=", headers.get("Server-Timing", ""))
        self.assertEqual(headers.get("X-Cache"), "miss")
        etag = headers.get("ETag")
        self.assertTrue(etag and etag.startswith('"') and etag.endswith('"'))

        status2, headers2, body2 = self.get("/api/data", headers={"If-None-Match": etag})
        self.assertEqual(status2, 304)
        self.assertEqual(body2, b"", "a 304 must not carry a body")
        self.assertEqual(headers2.get("ETag"), etag)
        self.assertIn("total;dur=", headers2.get("Server-Timing", ""))

    def test_unknown_query_falls_back_to_default_window(self) -> None:
        payload = json.loads(self.get("/api/data?days=abc")[2])
        self.assertEqual(payload["slow"]["days"], 30)


if __name__ == "__main__":
    unittest.main()
