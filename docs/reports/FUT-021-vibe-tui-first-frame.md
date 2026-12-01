# FUT-021 — Instant TUI first frame

- **Task:** FUT-021 (operator request: "proceed" — TUI follow-up from FUT-020) · **Agent:** vibe
- **Branch/worktree:** `task/FUT-021` @ `../spool-FUT-021` (from master `e5bf2b9`)
- **Status:** `done` — `docs/tasks/status.md` row FUT-021; decision **[D-27]** (renumbered at merge: D-26 = REV-009); patch `patch/FUT-021-vibe-tui-first-frame.patch`

## Executive Summary

`spool tui` opened by collecting the **complete** payload and only then drawing a frame:
measured **91 s wall** (`--print`, `sqlite-ro`, 16 s user CPU) because doctor + lint + drafts
dominate. FUT-019 gave the web dashboard a section cache for exactly this; the TUI never used it.

`SectionStore` moved to `src/spool/dash_cache.py` (dashboard re-exports it unchanged) so the
curses TUI can use it without importing `http.server`. The TUI now:

- renders its **first frame from the cache without waiting** — measured **0.2 s** cold instead
  of 91 s, saying `◐ collecting nudge, stats, doctor, lint, drafts` instead of drawing zeros;
- warms the remaining sections in a background thread at startup;
- re-reads the cache on a 2 s tick while anything is pending (10 s otherwise) and on `r`,
  so sections appear as they land — `r` no longer blocks for a minute and a half;
- keeps `--print` **complete by default** (scripts and tests want a full frame) and adds
  `--no-wait` for a fast headless frame;
- reports `connecting` rather than `none` while the gateway probe is still in flight.

## Implementation details

- **`src/spool/dash_cache.py`** (new) — `SectionStore` and `SOURCE_TTL`, moved verbatim out of
  `dashboard.py`, which now does `from spool.dash_cache import SOURCE_TTL, SectionStore`, so
  `dashboard.SectionStore` and every existing test keep working. Behaviour unchanged:
  per-section TTL, stale-while-revalidate, per-key single-flight, spawn guard, `wait=False`
  payload with `pending`.
- **`src/spool/tui.py`** — `VIEW_SECTIONS` maps each view to the sections it needs; a view
  whose sections are all missing renders the one-line collecting status, a partially ready
  view prepends that line to its real content. `main()` builds one `SectionStore`, exposes
  `payload(wait)` (strips the internal `_timings`/`_computed` keys), warms in a daemon thread
  for interactive mode, and adds `--no-wait`. The curses loop sets `stdscr.timeout()` to
  2 s/10 s and treats `getch() == -1` as "re-read the cache and redraw", so background
  sections appear without a keypress.
- **`tests/test_dashboard.py`** — two new TUI tests: a cold `--print --no-wait` frame returns
  in < 2 s and contains `collecting` while keeping the `spool-tui` header contract, and a
  complete `--print` frame never contains it.
- **`scripts/apc-bundle.sh`** — `dash_cache.py` added to `PROFILE_DEV` (packaging test pins it).

## Verification & test evidence

| command | before | after |
| :--- | ---: | ---: |
| `spool-tui --print` (complete frame) | 91 s | 91 s (unchanged by design) |
| `spool-tui --print --no-wait` (first frame) | 91 s | **0.21 s** |
| interactive open (first frame) | 91 s | **0.2 s** + sections arrive in place |

```
◈ spool-tui — OVERVIEW · connecting/fsrs · 13:55:17
 [1 overview]  2 decks  3 forecast  4 leeches  5 drafts  6 doctor  7 lint
───────────────────────────────────────────────────────────────────────────
  ◐ collecting nudge, stats, doctor, lint, drafts — the rest is already live, r refreshes
───────────────────────────────────────────────────────────────────────────
keys: 1-7 views · Tab next · r refresh · j/k scroll · q quit
```

- `python3 -m unittest discover -s tests`: **Ran 207 tests — OK** (205 on master + the two
  TUI frame tests).
- The complete-frame path is pinned by the existing TUI tests (unchanged output on fixtures).

## Git diff (verbatim `git diff` of the tracked changes)

```diff
diff --git c/README.md i/README.md
index c56c160..ed32f5a 100644
--- c/README.md
+++ i/README.md
@@ -237,7 +237,7 @@ lists all commands). See [cli.py](file:///home/lukexodus/projects/spool/src/spoo
 | `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
 | `spool-due` | [due.py](file:///home/lukexodus/projects/spool/src/spool/due.py) | Core-based due count (`--json`); canonical replacement for the legacy `~/.local/bin/anki-due` bash script — deliberately **no** `anki-due` alias so the installer never clobbers the legacy file |
 | `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep): **loom-family shell** (FUT-018) — icon rail with live badges, top bar with source pill / 7-30-90 day window / theme toggle, serif page heads, cards, tier ladder + deck-map wafer, segmented filters, deep-linked views (`/#decks`); static frontend in [`src/spool/web/`](file:///home/lukexodus/projects/spool/src/spool/web/), JSON API `/api/data` (cached per section, `Server-Timing` + `ETag`/`304`, `?fast=1` first paint never blocks on a slow source), view-shaped skeleton while sections are collected; read-only |
-| `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI with loom-grade visuals (FUT-017): boxed panels, `█░` tier bars, `▁▂▃▄▅▆▇` sparklines, `✓/⚠/✗` glyphs, 256-color amber theme with graceful fallback (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
+| `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI with loom-grade visuals (FUT-017), opening instantly from the shared section cache (FUT-021): `◐ collecting …` while sections land, `--no-wait` for a fast frame: boxed panels, `█░` tier bars, `▁▂▃▄▅▆▇` sparklines, `✓/⚠/✗` glyphs, 256-color amber theme with graceful fallback (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
 
 ### Dashboards: web & terminal (live telemetry, read-only)
 
diff --git c/docs/context/complete-context.md i/docs/context/complete-context.md
index 4ffd7bd..10b554b 100644
--- c/docs/context/complete-context.md
+++ i/docs/context/complete-context.md
@@ -66,7 +66,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (205 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (207 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`), `run-tests.sh` (parallel dev-loop test runner — canonical verification stays `python3 -m unittest discover -s tests`).
 
diff --git c/docs/decisions/decision-log.md i/docs/decisions/decision-log.md
index 15b3e75..ecf9682 100644
--- c/docs/decisions/decision-log.md
+++ i/docs/decisions/decision-log.md
@@ -242,3 +242,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** FUT-019's profile attributed doctor's 91s not to AnkiConnect but to four independent walks of the same vault — `glob` 30s of CPU and 10,746 `parse_card_block` calls for 3,582 cards. Sharing one scan took the same four consumers from 46.6s to 34.9s with one glob and 3,582 parses, and no behavioural change (asserted on fixtures). The remaining cost is lint rule evaluation and AnkiConnect probes — real work, not duplication, so it is left visible rather than hidden behind a bigger cache.
 - **Affects:** `src/spool/core/vault.py` (new), `src/spool/sync_md.py`, `src/spool/lint.py`, `src/spool/doctor.py`, `src/spool/dash_data.py`, `src/spool/dashboard.py`, `tests/test_vault.py` (new), `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
 - **Note for APC:** ID D-25 was not APC-assigned; renumber at merge if needed.
+
+---
+
+**[D-26]** Both dashboards render from the same section cache; a cold TUI frame names what is still collecting instead of blocking.
+- **Date / Session:** 2026-12-01 (task FUT-021, operator request "proceed" — TUI follow-up to D-25)
+- **Decision:** `SectionStore`/`SOURCE_TTL` move to `src/spool/dash_cache.py` (dashboard re-exports them, so `dashboard.SectionStore` and existing imports/tests are unchanged). `spool-tui` builds one store, renders its first frame with `wait=False` (adding `--no-wait` for headless frames), warms remaining sections in a daemon thread, maps each view to the sections it needs (`VIEW_SECTIONS`) so a view with nothing usable shows one `◐ collecting …` line instead of zeros, prepends that line when partially ready, and re-reads the cache on a 2s `getch()` timeout while anything is pending. `--print` keeps the complete payload by default; the header shows `connecting` rather than `none` while the gateway probe is in flight.
+- **Reasoning:** measured `spool tui --print` at 91s wall on `sqlite-ro` (16s user CPU) because the TUI collected the whole payload before drawing anything — the same mistake FUT-019 removed from the web path, left in place on the terminal path. The first frame is now 0.2s and says what is missing rather than showing zeros; `r` no longer blocks for a minute and a half. `--print` stays complete because scripts and the existing TUI tests assert a full frame.
+- **Affects:** `src/spool/dash_cache.py` (new), `src/spool/dashboard.py`, `src/spool/tui.py`, `tests/test_dashboard.py`, `scripts/apc-bundle.sh`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
+- **Note for APC:** ID D-26 was not APC-assigned; renumber at merge if needed.
diff --git c/docs/guide/USER-GUIDE.md i/docs/guide/USER-GUIDE.md
index bab4f96..5ca625d 100644
--- c/docs/guide/USER-GUIDE.md
+++ i/docs/guide/USER-GUIDE.md
@@ -177,6 +177,7 @@ spool-dashboard                          # http://127.0.0.1:8090   (alias: anki-
 spool-dashboard --port 8091 --days 60    # different port / revlog window
 spool-dashboard --once                   # serve a single request, then exit (smoke test)
 spool-tui                                # curses dashboard        (alias: anki-tui)
+spool-tui --no-wait                      # first frame from cache, no blocking (FUT-021)
 spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ```
 
@@ -206,5 +207,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ## 6. Testing
 
 ```bash
-python3 -m unittest discover -s tests -v    # 205 tests, hermetic (mock servers + fixture DBs)
+python3 -m unittest discover -s tests -v    # 207 tests, hermetic (mock servers + fixture DBs)
 ```
diff --git c/docs/tasks/high-level-tasks.md i/docs/tasks/high-level-tasks.md
index e411f17..6f1bcc0 100644
--- c/docs/tasks/high-level-tasks.md
+++ i/docs/tasks/high-level-tasks.md
@@ -36,3 +36,4 @@ This document logs **completed architecture** and **future feature ideas / integ
 | `FUT-018` | **Loom-family web dashboard** | Redesign `src/spool/web/` with loom's UI characteristics (icon rail, top bar, cards, tier ladder, deck wafer, segmented filters, deep links) while keeping spool's read-only, telemetry-first flow and zero-dep constraint. |
 | `FUT-019` | **Dashboard load budget** | Measure `/api/data` against the real collection, cut the dominant cost, and gate it: per-section cache with stale-while-revalidate + single-flight, `?fast=1` non-blocking first paint, `Server-Timing`/`X-Cache`/`ETag`→304, client pending/skeleton state machine, `scripts/perf-dashboard.py` harness and `tests/test_perf_budget.py` budgets. | `done` |
 | `FUT-020` | **One vault scan** | Share a single `VaultScan` (file list + mtime-keyed text/parse/cards) across lint, drafts and the three vault-walking doctor checks instead of four independent globs and 3× re-parsing. | `done` |
+| `FUT-021` | **Instant TUI first frame** | Render the curses TUI from the section cache instead of blocking on the full collection: `◐ collecting …` frame in 0.2s, background warm, 2s tick until sections land. | `done` |
diff --git c/docs/tasks/status.md i/docs/tasks/status.md
index 0e76bcc..28738cb 100644
--- c/docs/tasks/status.md
+++ i/docs/tasks/status.md
@@ -85,6 +85,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-018 | Loom-family redesign of the web dashboard (rail, top bar, cards, tier ladder + deck wafer, segmented filters, deep links, theme toggle) — spool data, loom DNA | `done` | `src/spool/web/{index.html,styles.css,app.js}` rewritten (zero-dep, ~600 lines): icon rail with live badges, top bar (source pill, 7/30/90d window, refresh, auto/dark/light theme), serif page heads, boxed cards, tier ladder + 120-dot deck wafer, `█░`-style bars with target ticks, sparklines, segmented tier/doctor filters, `/#view` deep links, `updated Ns ago` freshness, degraded banner; read-only (no write affordances); +1 `test_loom_shell_structure`; 134/134 tests OK; screenshot-verified light+dark in headless Chromium; round 4: theme-aware lockup (both logos shipped, CSS picks by prefers-color-scheme and html[data-theme]) so light mode is readable; round 3: loading skeleton per view on first paint (`aria-busy`, reduced-motion aware), `connecting…`/`updating…` states, stale-dim refresh instead of blanking; round 2 (operator report): viewport containment (minmax(0,1fr) track, wrapping leech/doctor/lint columns, ladder meta no longer clipped) + quiet polling (AbortController, banner only after 2 consecutive failures); decision **D-22**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-018-vibe-loom-web-ui.md) |
 | FUT-019 | Dashboard load budget: measure the real latency, cut the dominant cost, gate the result | `done` | `GET /api/data` measured at 28.8s cold (doctor 11.1s, drafts 4.7s, lint 4.0s) while the page polled every 10s against a 5s whole-payload TTL. Sections are now cached independently (`SectionStore`, per-section TTL + stale-while-revalidate + single-flight), `?fast=1` never blocks (cold first paint 28.8s → 63–140ms, steady p95 13.7–29.4ms), `Server-Timing`/`X-Cache`/`ETag`→304 on the wire, client polls 2s while `pending` and skips no-op re-renders (CLS 0.0246 → 0.000–0.0005, long task 105ms → 0–77ms); budgets in `src/spool/perf_budget.py`, gate `tests/test_perf_budget.py` (7 tests), harness `scripts/perf-dashboard.py`; 206/206 tests OK; decision **D-24**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-019-vibe-load-budget.md) |
 | FUT-020 | One vault scan for lint, drafts and doctor (FUT-019 follow-up) | `done` | `src/spool/core/vault.py` (`VaultScan`: cached file list, mtime-keyed text/parse/cards, reachable `stats`) shared by `lint.lint_paths`, `collect_drafts`, `DraftsCheck`, `UnsyncedCheck` and `CardQualityCheck`; four consumers on the real vault 46.6s → 34.9s, one glob instead of four, 10,746 → 3,582 `parse_card_block` calls; CLI paths keep exact behaviour (`ttl=0`, no scan); 6 new tests count the work, not the clock; 205/205 tests OK; decision **D-25**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-020-vibe-vault-scan.md) |
+| FUT-021 | Instant TUI first frame (FUT-019 follow-up) | `done` | `SectionStore` moved to `src/spool/dash_cache.py` (dashboard re-exports it) so the curses TUI can use it without importing `http.server`; the TUI renders its first frame from the cache — 91s → 0.2s cold — with `◐ collecting …` instead of zeros, warms the rest in a background thread, and re-reads the cache on a 2s tick while anything is pending; `--print` stays complete, `--no-wait` is the fast frame; 207/207 tests OK; decision **D-27**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-021-vibe-tui-first-frame.md) |
 | REV-008 | Apply neon round-8 review (leech_doctor whole-tag delegation, recreate-missing orphan window, run-tests sentinel semantics, pull --new guard, --auto-approve error-path restoration, snippet_id sanitize, shadow jp/.en/seconds, mcp --help, _mcp_url scheme, hub fzf pickers 27/28, gateway missing-db guards, loom_hook retry cap, unbounded sanitizers, apkg warn, mark_block_deleted tombstone, docs counts) | `done` | 182/182 tests OK; decision **D-23**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-008-vibe-neon-round8-fixes.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
diff --git c/scripts/apc-bundle.sh i/scripts/apc-bundle.sh
index 740d024..6fdd22d 100755
--- c/scripts/apc-bundle.sh
+++ i/scripts/apc-bundle.sh
@@ -65,6 +65,7 @@ PROFILE_DEV=(
   omarchy/local.anki/icon-offline.svg
   src/spool/mcp_server.py
   src/spool/dash_data.py
+  src/spool/dash_cache.py
   src/spool/dashboard.py
   src/spool/perf_budget.py
   scripts/perf-dashboard.py
diff --git c/src/spool/dash_cache.py i/src/spool/dash_cache.py
new file mode 100644
index 0000000..39a71c7
--- /dev/null
+++ i/src/spool/dash_cache.py
@@ -0,0 +1,227 @@
+"""dash_cache.py — the section cache both dashboards share.
+
+Extracted from `dashboard.py` (FUT-021) so the curses TUI can reuse it without importing
+the HTTP server. The behaviour and tests are unchanged: TTL per section, stale-while-
+revalidate, single-flight per key, a spawn guard, and a non-blocking `wait=False` payload
+that reports not-yet-computed sections as `pending`.
+"""
+
+from __future__ import annotations
+
+import sys as _sys
+import threading
+import time
+from pathlib import Path as _Path
+_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in _sys.path:
+    _sys.path.insert(0, _SRC_ROOT)
+
+
+from typing import Any, Callable, Dict, Optional
+
+from spool.dash_data import SECTIONS, Section, section_fallback
+
+SOURCE_TTL = 60.0  # gateway.channel() is a probe: cache it
+
+
+class SectionStore:
+    """Per-section payload cache: TTL freshness, stale-while-revalidate,
+    single-flight background refresh, and per-section timings.
+
+    Two assembly modes, both from the same cache:
+
+    * `wait=True` (plain `GET /api/data`) — every section is returned; a stale or
+      missing one is computed inline, so the payload is always complete. This is the
+      contract the TUI, curl and the existing tests rely on.
+    * `wait=False` (`GET /api/data?fast=1`) — never blocks: cached values are served at
+      any age, missing cheap sections are computed inline, missing expensive ones are
+      reported in `pending` and filled by daemon threads.
+
+    Single-flight is keyed by (section, days): concurrent requests can never run the
+    same expensive collection twice, and a background refresh never duplicates work.
+    """
+
+    def __init__(self, sections=SECTIONS, clock: Callable[[], float] = time.monotonic,
+                 start_thread: Optional[Callable[[Callable[[], None]], None]] = None) -> None:
+        self.sections = {s.name: s for s in sections}
+        self._clock = clock
+        self._start_thread = start_thread or self._thread_start
+        self._lock = threading.Lock()
+        self._values: Dict[str, Any] = {}
+        self._ts: Dict[str, float] = {}
+        self._days: Dict[str, int] = {}
+        self._locks: Dict[tuple, threading.Lock] = {}
+        self._scan: Any = None
+        self._scan_paths: Optional[str] = None
+        self._inflight: set = set()   # keys with a worker running or queued
+
+    # -- internals -------------------------------------------------------
+    @staticmethod
+    def _thread_start(fn: Callable[[], None]) -> None:
+        t = threading.Thread(target=fn, daemon=True)
+        t.start()
+
+    def _age(self, name: str) -> Optional[float]:
+        ts = self._ts.get(name)
+        return None if ts is None else self._clock() - ts
+
+    def _fresh(self, sec: Section, days: int) -> bool:
+        age = self._age(sec.name)
+        return age is not None and age < sec.ttl and self._days.get(sec.name) == days
+
+    def _vault(self, paths: Any) -> Any:
+        """One VaultScan per store: every section reuses its file list and parses.
+
+        The scan's list TTL (30s) is shorter than the longest section TTL, so a dashboard
+        collection never walks the vault more than once per half minute, while an edited
+        file is still re-read immediately (content cache is keyed by mtime+size).
+        """
+        from spool.core import vault
+        key = "|".join(str(r) for r in getattr(paths, "scan_roots_str", []) or [])
+        with self._lock:
+            if self._scan is None or self._scan_paths != key:
+                self._scan = vault.open_scan(getattr(paths, "scan_roots_str", []) or [], ttl=30.0)
+                self._scan_paths = key
+            return self._scan
+
+    def _compute(self, sec: Section, gateway: Any, paths: Any, days: int, source: str) -> Any:
+        try:
+            return sec.compute(gateway, paths, days, source, scan=self._vault(paths))
+        except Exception as exc:  # never raises: sections degrade independently
+            return section_fallback(sec.name, exc, source)
+
+    def _key_lock(self, key: tuple) -> threading.Lock:
+        with self._lock:
+            lock = self._locks.get(key)
+            if lock is None:
+                lock = self._locks[key] = threading.Lock()
+            return lock
+
+    def _refresh(self, sec: Section, gateway: Any, paths: Any, days: int,
+                 source: Optional[str], force: bool = False) -> None:
+        """Compute one section under its single-flight key lock.
+
+        `force=False` (the complete path) re-checks freshness after acquiring the lock, so
+        a concurrent request that just computed the value is not recomputed. A waiter
+        blocks until the in-flight compute finishes — that is what keeps the complete
+        payload complete even when a fast path started the same section first.
+        """
+        key = (sec.name, days)
+        with self._key_lock(key):
+            if not force and self._fresh(sec, days):
+                return
+            value = self._compute(sec, gateway, paths, days, source or "none")
+            with self._lock:
+                self._values[sec.name] = value
+                self._ts[sec.name] = self._clock()
+                self._days[sec.name] = days
+
+    def _refresh_async(self, sec: Section, gateway: Any, paths: Any, days: int,
+                       source: Optional[str]) -> None:
+        """Queue a background refresh unless one is already running for this key.
+
+        The `_inflight` set is the *spawn* guard (40 polls must not mean 40 threads); the
+        per-key lock inside `_refresh` is the *work* guard. `force=False` means a worker
+        that waited on the lock skips the compute when the value just became fresh.
+        """
+        key = (sec.name, days)
+        with self._lock:
+            if key in self._inflight:
+                return
+            self._inflight.add(key)
+
+        def run() -> None:
+            try:
+                self._refresh(sec, gateway, paths, days, source)
+            finally:
+                with self._lock:
+                    self._inflight.discard(key)
+
+        self._start_thread(run)
+
+    def source(self, gateway_factory: Callable[[], Any], wait: bool = True) -> Optional[str]:
+        """Cached gateway.channel() probe.
+
+        The probe talks to AnkiConnect (~50-330ms observed), so a stale-but-known value is
+        served as-is on the fast path and refreshed in the background; only a completely
+        unknown source blocks.
+        """
+        age = self._age("source")
+        if age is not None and (age < SOURCE_TTL or not wait):
+            if age >= SOURCE_TTL:
+                self._start_thread(lambda: self.source(gateway_factory, wait=True))
+            return self._values["source"]
+        if not wait:
+            # unknown source on the fast path: answer now, probe in the background
+            self._start_thread(lambda: self.source(gateway_factory, wait=True))
+            return None
+        try:
+            value = gateway_factory().channel
+        except Exception:
+            value = "none"
+        with self._lock:
+            self._values["source"] = value
+            self._ts["source"] = self._clock()
+        return value
+
+    # -- assembly --------------------------------------------------------
+    def payload(self, gateway_factory: Callable[[], Any], paths: Any, days: int,
+                wait: bool = True) -> Any:
+        t0 = time.perf_counter()
+        out: Dict[str, Any] = {"generated_at": int(time.time())}
+        timings: Dict[str, float] = {}
+        pending = []
+        computed: list = []
+        source = self.source(gateway_factory, wait=wait)
+        if source:
+            out["source"] = source
+        gateway = None
+
+        def gw() -> Any:
+            nonlocal gateway
+            if gateway is None:
+                gateway = gateway_factory()
+            return gateway
+
+        for sec in self.sections.values():
+            hit = self._values.get(sec.name) if self._days.get(sec.name) == days else None
+            fresh = self._fresh(sec, days)
+            if fresh or (hit is not None and not wait):
+                out[sec.name] = hit
+                timings[sec.name] = 0.0
+                if not fresh:
+                    self._refresh_async(sec, gw(), paths, days, source)  # SWR
+                continue
+            if not wait and not sec.cheap:
+                pending.append(sec.name)          # never block the fast path
+                self._refresh_async(sec, gw(), paths, days, source)
+                continue
+            sec_t0 = time.perf_counter()
+            self._refresh(sec, gw(), paths, days, source)
+            timings[sec.name] = round((time.perf_counter() - sec_t0) * 1000, 1)
+            computed.append(sec.name)
+            out[sec.name] = self._values.get(sec.name)
+
+        out["pending"] = pending
+        timings["total"] = round((time.perf_counter() - t0) * 1000, 1)
+        out["_timings"] = timings    # both stripped before serialisation
+        out["_computed"] = computed
+        return out
+
+    def warm(self, gateway_factory: Callable[[], Any], paths: Any, days: int) -> None:
+        """Fire one background refresh per stale/missing section, in parallel.
+
+        Sequential warming let the slowest section (doctor, measured >100s under
+        AnkiConnect contention) delay lint and drafts behind it; one thread per section
+        means every section lands as soon as its own source answers.
+        """
+        gateway = gateway_factory()
+        source = self.source(gateway_factory)
+        for sec in self.sections.values():
+            if not self._fresh(sec, days):
+                self._refresh_async(sec, gateway, paths, days, source)
+
+    def ages(self) -> Dict[str, Any]:
+        with self._lock:
+            return {name: (None if ts is None else round(self._clock() - ts, 1))
+                    for name, ts in self._ts.items()}
diff --git c/src/spool/dashboard.py i/src/spool/dashboard.py
index 7deac98..2207a3a 100755
--- c/src/spool/dashboard.py
+++ i/src/spool/dashboard.py
@@ -68,7 +68,6 @@ from spool.dash_data import (SECTIONS, SECTION_BY_NAME, Section, build_gateway,
 
 DEFAULT_PORT = 8090
 MAX_DAYS = 3650
-SOURCE_TTL = 60.0  # gateway.channel() is a probe: cache it
 
 WEB_DIR = _Path(__file__).resolve().parent / "web"
 
@@ -93,207 +92,7 @@ FALLBACK_HTML = """<!doctype html><meta charset="utf-8"><title>spool dashboard</
 </body>"""
 
 
-class SectionStore:
-    """Per-section payload cache: TTL freshness, stale-while-revalidate,
-    single-flight background refresh, and per-section timings.
-
-    Two assembly modes, both from the same cache:
-
-    * `wait=True` (plain `GET /api/data`) — every section is returned; a stale or
-      missing one is computed inline, so the payload is always complete. This is the
-      contract the TUI, curl and the existing tests rely on.
-    * `wait=False` (`GET /api/data?fast=1`) — never blocks: cached values are served at
-      any age, missing cheap sections are computed inline, missing expensive ones are
-      reported in `pending` and filled by daemon threads.
-
-    Single-flight is keyed by (section, days): concurrent requests can never run the
-    same expensive collection twice, and a background refresh never duplicates work.
-    """
-
-    def __init__(self, sections=SECTIONS, clock: Callable[[], float] = time.monotonic,
-                 start_thread: Optional[Callable[[Callable[[], None]], None]] = None) -> None:
-        self.sections = {s.name: s for s in sections}
-        self._clock = clock
-        self._start_thread = start_thread or self._thread_start
-        self._lock = threading.Lock()
-        self._values: Dict[str, Any] = {}
-        self._ts: Dict[str, float] = {}
-        self._days: Dict[str, int] = {}
-        self._locks: Dict[tuple, threading.Lock] = {}
-        self._scan: Any = None
-        self._scan_paths: Optional[str] = None
-        self._inflight: set = set()   # keys with a worker running or queued
-
-    # -- internals -------------------------------------------------------
-    @staticmethod
-    def _thread_start(fn: Callable[[], None]) -> None:
-        t = threading.Thread(target=fn, daemon=True)
-        t.start()
-
-    def _age(self, name: str) -> Optional[float]:
-        ts = self._ts.get(name)
-        return None if ts is None else self._clock() - ts
-
-    def _fresh(self, sec: Section, days: int) -> bool:
-        age = self._age(sec.name)
-        return age is not None and age < sec.ttl and self._days.get(sec.name) == days
-
-    def _vault(self, paths: Any) -> Any:
-        """One VaultScan per store: every section reuses its file list and parses.
-
-        The scan's list TTL (30s) is shorter than the longest section TTL, so a dashboard
-        collection never walks the vault more than once per half minute, while an edited
-        file is still re-read immediately (content cache is keyed by mtime+size).
-        """
-        from spool.core import vault
-        key = "|".join(str(r) for r in getattr(paths, "scan_roots_str", []) or [])
-        with self._lock:
-            if self._scan is None or self._scan_paths != key:
-                self._scan = vault.open_scan(getattr(paths, "scan_roots_str", []) or [], ttl=30.0)
-                self._scan_paths = key
-            return self._scan
-
-    def _compute(self, sec: Section, gateway: Any, paths: Any, days: int, source: str) -> Any:
-        try:
-            return sec.compute(gateway, paths, days, source, scan=self._vault(paths))
-        except Exception as exc:  # never raises: sections degrade independently
-            return section_fallback(sec.name, exc, source)
-
-    def _key_lock(self, key: tuple) -> threading.Lock:
-        with self._lock:
-            lock = self._locks.get(key)
-            if lock is None:
-                lock = self._locks[key] = threading.Lock()
-            return lock
-
-    def _refresh(self, sec: Section, gateway: Any, paths: Any, days: int,
-                 source: Optional[str], force: bool = False) -> None:
-        """Compute one section under its single-flight key lock.
-
-        `force=False` (the complete path) re-checks freshness after acquiring the lock, so
-        a concurrent request that just computed the value is not recomputed. A waiter
-        blocks until the in-flight compute finishes — that is what keeps the complete
-        payload complete even when a fast path started the same section first.
-        """
-        key = (sec.name, days)
-        with self._key_lock(key):
-            if not force and self._fresh(sec, days):
-                return
-            value = self._compute(sec, gateway, paths, days, source or "none")
-            with self._lock:
-                self._values[sec.name] = value
-                self._ts[sec.name] = self._clock()
-                self._days[sec.name] = days
-
-    def _refresh_async(self, sec: Section, gateway: Any, paths: Any, days: int,
-                       source: Optional[str]) -> None:
-        """Queue a background refresh unless one is already running for this key.
-
-        The `_inflight` set is the *spawn* guard (40 polls must not mean 40 threads); the
-        per-key lock inside `_refresh` is the *work* guard. `force=False` means a worker
-        that waited on the lock skips the compute when the value just became fresh.
-        """
-        key = (sec.name, days)
-        with self._lock:
-            if key in self._inflight:
-                return
-            self._inflight.add(key)
-
-        def run() -> None:
-            try:
-                self._refresh(sec, gateway, paths, days, source)
-            finally:
-                with self._lock:
-                    self._inflight.discard(key)
-
-        self._start_thread(run)
-
-    def source(self, gateway_factory: Callable[[], Any], wait: bool = True) -> Optional[str]:
-        """Cached gateway.channel() probe.
-
-        The probe talks to AnkiConnect (~50-330ms observed), so a stale-but-known value is
-        served as-is on the fast path and refreshed in the background; only a completely
-        unknown source blocks.
-        """
-        age = self._age("source")
-        if age is not None and (age < SOURCE_TTL or not wait):
-            if age >= SOURCE_TTL:
-                self._start_thread(lambda: self.source(gateway_factory, wait=True))
-            return self._values["source"]
-        if not wait:
-            # unknown source on the fast path: answer now, probe in the background
-            self._start_thread(lambda: self.source(gateway_factory, wait=True))
-            return None
-        try:
-            value = gateway_factory().channel
-        except Exception:
-            value = "none"
-        with self._lock:
-            self._values["source"] = value
-            self._ts["source"] = self._clock()
-        return value
-
-    # -- assembly --------------------------------------------------------
-    def payload(self, gateway_factory: Callable[[], Any], paths: Any, days: int,
-                wait: bool = True) -> Any:
-        t0 = time.perf_counter()
-        out: Dict[str, Any] = {"generated_at": int(time.time())}
-        timings: Dict[str, float] = {}
-        pending = []
-        computed: list = []
-        source = self.source(gateway_factory, wait=wait)
-        if source:
-            out["source"] = source
-        gateway = None
-
-        def gw() -> Any:
-            nonlocal gateway
-            if gateway is None:
-                gateway = gateway_factory()
-            return gateway
-
-        for sec in self.sections.values():
-            hit = self._values.get(sec.name) if self._days.get(sec.name) == days else None
-            fresh = self._fresh(sec, days)
-            if fresh or (hit is not None and not wait):
-                out[sec.name] = hit
-                timings[sec.name] = 0.0
-                if not fresh:
-                    self._refresh_async(sec, gw(), paths, days, source)  # SWR
-                continue
-            if not wait and not sec.cheap:
-                pending.append(sec.name)          # never block the fast path
-                self._refresh_async(sec, gw(), paths, days, source)
-                continue
-            sec_t0 = time.perf_counter()
-            self._refresh(sec, gw(), paths, days, source)
-            timings[sec.name] = round((time.perf_counter() - sec_t0) * 1000, 1)
-            computed.append(sec.name)
-            out[sec.name] = self._values.get(sec.name)
-
-        out["pending"] = pending
-        timings["total"] = round((time.perf_counter() - t0) * 1000, 1)
-        out["_timings"] = timings    # both stripped before serialisation
-        out["_computed"] = computed
-        return out
-
-    def warm(self, gateway_factory: Callable[[], Any], paths: Any, days: int) -> None:
-        """Fire one background refresh per stale/missing section, in parallel.
-
-        Sequential warming let the slowest section (doctor, measured >100s under
-        AnkiConnect contention) delay lint and drafts behind it; one thread per section
-        means every section lands as soon as its own source answers.
-        """
-        gateway = gateway_factory()
-        source = self.source(gateway_factory)
-        for sec in self.sections.values():
-            if not self._fresh(sec, days):
-                self._refresh_async(sec, gateway, paths, days, source)
-
-    def ages(self) -> Dict[str, Any]:
-        with self._lock:
-            return {name: (None if ts is None else round(self._clock() - ts, 1))
-                    for name, ts in self._ts.items()}
+from spool.dash_cache import SOURCE_TTL, SectionStore  # noqa: E402  (FUT-021: shared with the TUI)
 
 
 def make_handler(days: int, paths: Optional[Paths] = None,
diff --git c/src/spool/tui.py i/src/spool/tui.py
index 6d7307c..c9ccc9d 100755
--- c/src/spool/tui.py
+++ i/src/spool/tui.py
@@ -29,11 +29,13 @@ if _SRC_ROOT not in _sys.path:
 
 import argparse
 import sys
+import threading
 import time
 from pathlib import Path
 from typing import Any, Dict, List, Optional
 
 from spool.core.paths import default_paths
+from spool.dash_cache import SectionStore
 from spool.dash_data import build_gateway, collect_dashboard
 
 VIEWS = ["overview", "decks", "forecast", "leeches", "drafts", "doctor", "lint"]
@@ -101,7 +103,8 @@ def _fits(a: int, b: int, width: int, gap: int = 1) -> bool:
 
 def render_header(d: Dict[str, Any], view: str, width: int) -> List[str]:
     ts = time.strftime("%H:%M:%S", time.localtime(d.get("generated_at", 0)))
-    src = str(d.get("source") or "none")
+    # an unknown source on the non-blocking first frame means "not probed yet", not "dead"
+    src = str(d.get("source") or ("connecting" if d.get("pending") else "none"))
     sched = str(d.get("scheduler") or "?")
     line1 = f"◈ spool-tui — {VIEW_TITLES.get(view, view)} · {src}/{sched} · {ts}"
     # tab bar: active view in brackets, loom-style; compact digits when narrow
@@ -279,9 +282,34 @@ def render_lint_rows(li: Dict[str, Any], width: int) -> List[str]:
     return _panel("LINT · CARD QUALITY (L1–L8)", body, width - 2)
 
 
+VIEW_SECTIONS = {
+    "overview": ("nudge", "stats", "doctor"),
+    "decks": ("stats",),
+    "forecast": ("stats",),
+    "leeches": ("nudge",),
+    "drafts": ("drafts",),
+    "doctor": ("doctor",),
+    "lint": ("lint",),
+}
+
+
+def _pending(d: Dict[str, Any]) -> List[str]:
+    return [p for p in (d.get("pending") or []) if p]
+
+
+def _collecting_line(d: Dict[str, Any]) -> str:
+    pending = _pending(d)
+    return f"  ◐ collecting {', '.join(pending)} — the rest is already live, r refreshes"
+
+
 def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
     header = render_header(d, view, width)
-    if view == "overview":
+    pending = set(_pending(d))
+    needs = VIEW_SECTIONS.get(view, ())
+    if needs and all((s in pending) or (d.get(s) is None) for s in needs):
+        # nothing usable for this view yet: say so instead of drawing zeros
+        body = [_collecting_line(d)]
+    elif view == "overview":
         body = render_overview(d, width)
     elif view == "decks":
         st = d.get("stats") or {}
@@ -304,6 +332,8 @@ def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
         sec = d.get(name)
         if isinstance(sec, dict) and sec.get("error"):
             body = [f"  ! {name}: {sec['error']}"] + body
+    if pending and not (needs and all((s in pending) or (d.get(s) is None) for s in needs)):
+        body = [_collecting_line(d)] + body
     footer = ["─" * max(20, width - 1),
               "keys: 1-7 views · Tab next · r refresh · j/k scroll · q quit"]
     return header + body + footer
@@ -360,6 +390,9 @@ def build_parser() -> argparse.ArgumentParser:
     p.add_argument("--screen", default="overview", choices=VIEWS, help="initial view")
     p.add_argument("--print", action="store_true",
                    help="render one frame to stdout and exit (headless/testing)")
+    p.add_argument("--no-wait", action="store_true",
+                   help="render from the section cache without waiting for slow sections "
+                        "(they show as 'collecting'); interactive mode is always non-blocking")
     return p
 
 
@@ -367,8 +400,23 @@ def main(argv: Optional[list] = None, paths: Optional[Any] = None,
          gateway_factory: Optional[Any] = None) -> int:
     args = build_parser().parse_args(argv)
     paths = paths or default_paths()  # REV-001: injectable for hermetic tests
-    gw = gateway_factory(paths) if gateway_factory else build_gateway(paths)  # REV-002: dead-end gateway in tests
-    data = collect_dashboard(gw, paths, days=args.days)
+
+    def gw() -> Any:
+        # REV-002: tests inject a dead-end gateway; never a module global
+        return gateway_factory(paths) if gateway_factory else build_gateway(paths)
+
+    store = SectionStore()
+
+    def payload(wait: bool) -> Dict[str, Any]:
+        d = store.payload(gw, paths, args.days, wait=wait)
+        d.pop("_timings", None)
+        d.pop("_computed", None)
+        return d
+
+    # FUT-021: --print keeps the complete payload by default (scripts/tests want a full
+    # frame); --no-wait and the interactive TUI answer from the cache immediately and let
+    # the slow sections land in the background.
+    data = payload(wait=args.print and not args.no_wait)
     if args.print:
         width = 110
         for line in render_view(args.screen, data, width):
@@ -379,15 +427,14 @@ def main(argv: Optional[list] = None, paths: Optional[Any] = None,
         return 2
     import curses
     view_idx = VIEWS.index(args.screen) if args.screen in VIEWS else 0
+    threading.Thread(target=lambda: store.warm(gw, paths, args.days), daemon=True).start()
 
     def run(stdscr):
         import curses as c
         _init_colors(c)
 
-        def refresh():
-            gw2 = gateway_factory(paths) if gateway_factory else build_gateway(paths)
-            state["data"] = collect_dashboard(gw2, paths, days=args.days)
-            state["off"] = 0
+        def refresh() -> None:
+            state["data"] = payload(wait=False)   # never blocks: cache + pending
 
         state = {"idx": view_idx, "data": data, "off": 0}
         try:
@@ -413,7 +460,15 @@ def main(argv: Optional[list] = None, paths: Optional[Any] = None,
             except Exception:
                 pass
             stdscr.refresh()
+            pending_now = bool(_pending(state["data"]))
+            try:
+                stdscr.timeout(2000 if pending_now else 10000)
+            except Exception:
+                pass
             ch = stdscr.getch()
+            if ch == -1:            # tick: nothing pressed, just re-read the cache
+                state["data"] = payload(wait=False)
+                continue
             if ch in (ord("q"), 27):
                 break
             elif ch == ord("r"):
diff --git c/tests/test_dashboard.py i/tests/test_dashboard.py
index 3562ed2..2f500b0 100644
--- c/tests/test_dashboard.py
+++ i/tests/test_dashboard.py
@@ -157,6 +157,35 @@ class TuiVisualTests(unittest.TestCase):
         gw = AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
         return dash_data.collect_dashboard(gw, self.paths, days=30)
 
+    def test_non_blocking_frame_says_collecting(self) -> None:
+        """FUT-021: a cold TUI frame renders from the cache and names what is still coming
+        instead of blocking on the full collection (measured 91s for --print on live Anki)."""
+        import io
+        from contextlib import redirect_stdout
+        gw = AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
+        buf = io.StringIO()
+        started = time.perf_counter()
+        with redirect_stdout(buf):
+            rc = tui.main(["--print", "--no-wait", "--screen", "leeches"],
+                          paths=self.paths, gateway_factory=lambda paths: gw)
+        first_frame_ms = (time.perf_counter() - started) * 1000
+        out = buf.getvalue()
+        self.assertEqual(rc, 0)
+        self.assertIn("collecting", out)
+        self.assertIn("spool-tui", out.splitlines()[0])
+        self.assertLess(first_frame_ms, 2000, f"first frame took {first_frame_ms:.0f}ms")
+
+    def test_complete_print_frame_never_says_collecting(self) -> None:
+        gw = AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
+        import io
+        from contextlib import redirect_stdout
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = tui.main(["--print", "--screen", "overview"],
+                          paths=self.paths, gateway_factory=lambda paths: gw)
+        self.assertEqual(rc, 0)
+        self.assertNotIn("collecting", buf.getvalue())
+
     def test_panels_bars_sparklines_tabs_footer(self) -> None:
         d = self._d()
         for view in tui.VIEWS:
```

## Items flagged for APC AI attention

1. **Decision ID** was self-assigned as D-26 and is **D-27** after the merge (REV-009 landed first
   and kept D-26). The diff below still shows the original D-26 text, as it was committed.
2. **`--print` without `--no-wait` is still 91 s on live Anki** — deliberate: scripts and the
   existing tests assert a complete frame. If that becomes a problem, the honest fix is to
   make `--no-wait` the default and add `--wait` for the scripted case (a contract change,
   not a bug).
3. The interactive loop now redraws on a timer while sections are pending; on a terminal that
   sends no input this is one `getch()` timeout per 2 s, which is negligible but is the first
   timed redraw in the TUI — worth watching on slow SSH sessions.
4. Remaining upstream cost is unchanged by this task: lint rule evaluation over 3.5k cards and
   doctor's AnkiConnect probes (see D-25's note).
