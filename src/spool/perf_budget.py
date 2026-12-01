"""perf_budget.py — FUT-019 load budgets for `spool-dashboard`, in one importable place.

The numbers are deliberately conservative: they are not "how fast is fast", they are the
line below which the dashboard stops regressing without anyone noticing. Both the harness
(`scripts/perf-dashboard.py`) and the gate (`tests/test_perf_budget.py`) read them from
here so a change has to be made once, on purpose.

Measured baseline before FUT-019 (live AnkiConnect, 19,401 cards, days=30):
    GET /api/data   cold 28.8 s, days=90 37.3 s; whole-payload TTL 5 s < 10 s poll
    doctor 11.1 s · drafts 4.7 s · lint 4.0 s · nudge 0.41 s · stats 0.23 s
"""

from __future__ import annotations

BUDGETS = {
    # very first ?fast=1 against an empty section cache: the gateway probe must not block
    "cold_first_ttfb_ms": 300.0,
    # steady state ?fast=1, served from the section cache
    "fast_path_p95_ms": 50.0,
    # /api/data complete payload size
    "payload_bytes": 32 * 1024,
    # Skeleton -> content must not move the page. Not literally 0: the source pill's own
    # text changes once ("connecting…" -> "ankiconnect · fsrs"), which reflows by a few
    # pixels. Measured 0.0005-0.0015 after the head-slot fix; the pre-FUT-019 value was
    # 0.0246, so this budget would have failed it while leaving text reflow alone.
    "cls": 0.01,
    # headless Chromium, localhost (measured 716-956 ms)
    "lcp_ms": 2500.0,
    # One task renders the first payload. Measured 0-74 ms in headless Chromium, so the
    # budget is 100 (two 50 Hz frames); RAIL's 50 ms figure is about input latency, not
    # the load path, and would flake at this variance. 105 ms (pre-fix) would fail.
    "long_task_ms": 100.0,
}

def rows(report: dict) -> list:
    """Evaluate a `scripts/perf-dashboard.py` report -> [(metric, value, limit, ok)]."""
    out = []
    if "cold_first" in report:
        cold = report["cold_first"]["ms"]
        out.append(("cold_first_ttfb_ms", cold, BUDGETS["cold_first_ttfb_ms"],
                    cold <= BUDGETS["cold_first_ttfb_ms"]))
        warm = report["fast"]["p95"]
        out.append(("fast_path_p95_ms", warm, BUDGETS["fast_path_p95_ms"],
                    warm <= BUDGETS["fast_path_p95_ms"]))
        size = max(report["cold_first"]["bytes"], report["fast"]["bytes"],
                   report["complete"]["bytes"])
        out.append(("payload_bytes", size, BUDGETS["payload_bytes"],
                    size <= BUDGETS["payload_bytes"]))
        if report["complete"].get("bytes"):      # only when the harness measured it
            out.append(("complete_payload_missing", len(report["complete"]["missing"]), 0,
                        not report["complete"]["missing"]))
        out.append(("revalidate_304", report["revalidate"]["status"], 304,
                    report["revalidate"]["status"] == 304
                    and report["revalidate"]["bytes"] == 0))
    browser = report.get("browser") or {}
    if browser and not browser.get("skipped") and not browser.get("error"):
        out.append(("cls", browser.get("cls", 1.0), BUDGETS["cls"],
                    (browser.get("cls") or 0) <= BUDGETS["cls"]))
        out.append(("lcp_ms", browser.get("lcp", 0), BUDGETS["lcp_ms"],
                    (browser.get("lcp") or 0) <= BUDGETS["lcp_ms"]))
        out.append(("long_task_ms", browser.get("long_task_max", 0), BUDGETS["long_task_ms"],
                    (browser.get("long_task_max") or 0) <= BUDGETS["long_task_ms"]))
    return out
