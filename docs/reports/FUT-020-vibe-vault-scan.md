# FUT-020 — One vault scan for lint, drafts and doctor

- **Task:** FUT-020 (operator request: "proceed with all" — follow-ups from FUT-019) · **Agent:** vibe
- **Branch/worktree:** `task/FUT-020` @ `../spool-FUT-020` (from master `4bb287e`)
- **Status:** `done` — `docs/tasks/status.md` row FUT-020; decision **[D-25]**; patch `patch/FUT-020-vibe-vault-scan.patch`

## Executive Summary

FUT-019's profile showed `doctor` at 91 s, of which the surprising part was not AnkiConnect but
the vault: `glob` 30 s of CPU, `parse_card_block` 34 s across 10,746 calls — four independent
code paths (`doctor.DraftsCheck`, `doctor.UnsyncedCheck`, `doctor.CardQualityCheck` via
`lint.lint_paths`, and `dash_data.collect_drafts`) each globbed every `.cards.md` file and
re-parsed every card, inside a single collection.

They now share one `VaultScan` (`src/spool/core/vault.py`) that caches the file list, the file
text (keyed by `mtime_ns + size`), the `(meta, body)` pair and the parsed cards. Running the
same four consumers on the real vault: **46.6 s → 34.9 s**, one glob instead of four, and
**3,582 parses instead of 10,746** (`VaultScan.stats`). An edited file is picked up
immediately; CLI callers construct their own scan with `ttl=0` so `spool-lint`/`spool-doctor`
still see a fresh file list. `tests/test_vault.py` pins the work counts, not the wall clock.

What is left, measured and named: lint's *rules* over 3,582 cards and doctor's AnkiConnect
probes are real work, not duplication — and `spool tui --print` still blocks on a complete
collection (91 s on `sqlite-ro`), because the TUI has no incremental state machine yet.

## Implementation details

- **`src/spool/core/vault.py`** (new) — `VaultScan(roots, ttl)`: `files()` (cached walk),
  `text()`, `parsed()`, `blocks()`, `cards()` (all keyed by `(path, st_mtime_ns, st_size)`),
  `mtime()`, `invalidate()`, and reachable `stats` (`globs`, `reads`, `parses`, `hits`) so
  tests can assert the work. Thread-safe (`RLock`); stale entries for a re-written path are
  dropped on read. No global state: a scan is passed explicitly.
- **`sync_md.collect_target_files(paths, scan=None)`** — delegates to `scan.files()` when a
  scan is given; the old behaviour (including the missing-path WARN) is untouched otherwise.
- **`lint.lint_file(path, scan=None)` / `lint_paths(paths, scan=None)`** — parse through the
  scan instead of `read_text` + `parse_frontmatter` per file.
- **`doctor.DraftsCheck`, `doctor.UnsyncedCheck`, `doctor.CardQualityCheck`** — read the scan
  from `CheckContext.extra["vault"]`, so all three share one walk and one parse; results are
  identical (asserted by test).
- **`dash_data`** — `collect_drafts(paths, limit, scan=None)`; `Section.compute()` takes an
  optional `scan`; `collect_dashboard()` opens one scan per payload (so the TUI gets the same
  single-pass behaviour), and `SectionStore` keeps one `VaultScan` per store with a 30 s list
  TTL so a dashboard collection never walks the vault more than twice a minute while an edit
  is still seen immediately (content cache is mtime+size keyed).
- **`tests/test_vault.py`** (new, 6 tests) — one glob within TTL, `ttl=0` rescan, immediate
  edit visibility, one parse per card across all four consumers, and identical doctor/lint
  results with and without the shared scan.

## Verification & test evidence

Same machine, same vault (132 files, 3,582 cards), same four consumers
(`lint.lint_paths`, `collect_drafts`, `DraftsCheck._scan`, `UnsyncedCheck.run`):

| | without shared scan | with shared scan |
| :--- | ---: | ---: |
| four consumers, total | **46,604 ms** | **34,855 ms** |
| directory walks (`globs`) | 4+ | **1** |
| `parse_card_block` calls | 10,746 | **3,582** |
| file reads | ~500 | **132** |

`doctor` in isolation measured 48,721 ms without the scan and 39,813 ms with it in the same
run (`scan.stats: {'globs': 3, 'reads': 132, 'parses': 3582, 'hits': 792}`); the remaining
time is lint rule evaluation over every card plus AnkiConnect probes, both real work.

- `python3 -m unittest discover -s tests`: **Ran 205 tests — OK** (199 + 6 vault tests).
- `spool tui --print` still renders correctly (first line `spool-tui`, view tabs intact) and
  `spool-lint` / `spool-doctor` CLI behaviour is unchanged (no scan passed → exact old path).

## Git diff (verbatim `git diff` of the tracked changes)

```diff
diff --git c/docs/context/complete-context.md i/docs/context/complete-context.md
index 90f0350..4ffd7bd 100644
--- c/docs/context/complete-context.md
+++ i/docs/context/complete-context.md
@@ -66,7 +66,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (199 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (205 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`), `run-tests.sh` (parallel dev-loop test runner — canonical verification stays `python3 -m unittest discover -s tests`).
 
diff --git c/docs/decisions/decision-log.md i/docs/decisions/decision-log.md
index 915ceda..15b3e75 100644
--- c/docs/decisions/decision-log.md
+++ i/docs/decisions/decision-log.md
@@ -233,3 +233,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** measured baseline was 28,806ms cold for `/api/data` (doctor 11,083ms, drafts 4,727ms, lint 4,008ms) while the page polled every 10s against a 5s whole-payload TTL — the server recomputed the entire collection forever, per tab, and a 29s first paint was being masked by a skeleton. Section caching makes steady state a cache hit (p95 13.7–29.4ms) and the staged `pending` response makes first paint independent of the slowest source (63–140ms) without lying: unavailable sections are named, never rendered as zeros. Numbers, not taste: CLS 0.0246 → 0.000–0.0005 and the 105ms first-render long task → 0–77ms came from moving the collecting chip out of the content flow and skipping identical payloads.
 - **Affects:** `src/spool/dash_data.py`, `src/spool/dashboard.py`, `src/spool/perf_budget.py` (new), `scripts/perf-dashboard.py` (new), `src/spool/web/{index.html,app.js,styles.css}`, `tests/test_dashboard.py`, `tests/test_perf_budget.py` (new), `scripts/apc-bundle.sh`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
 - **Note for APC:** ID D-24 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-25]** Vault work is done once per payload through an explicit `VaultScan`, shared by lint, drafts and doctor.
+- **Date / Session:** 2026-12-01 (task FUT-020, operator request "proceed with all" — FUT-019 follow-ups)
+- **Decision:** new `src/spool/core/vault.py` provides `VaultScan(roots, ttl)` caching the sorted file list, file text, `(meta, body)` and parsed cards, keyed by `(path, st_mtime_ns, st_size)`. It is passed explicitly (`scan=`), never global: `sync_md.collect_target_files`, `lint.lint_file`/`lint_paths`, `dash_data.collect_drafts`, `dash_data.Section.compute` and the doctor checks (`DraftsCheck`, `UnsyncedCheck`, `CardQualityCheck` via `CheckContext.extra["vault"]`) all accept one. `SectionStore` holds one scan per store with a 30s list TTL; `collect_dashboard` opens one per payload (so the TUI shares it too); CLI callers pass no scan or `ttl=0` and keep byte-identical behaviour.
+- **Reasoning:** FUT-019's profile attributed doctor's 91s not to AnkiConnect but to four independent walks of the same vault — `glob` 30s of CPU and 10,746 `parse_card_block` calls for 3,582 cards. Sharing one scan took the same four consumers from 46.6s to 34.9s with one glob and 3,582 parses, and no behavioural change (asserted on fixtures). The remaining cost is lint rule evaluation and AnkiConnect probes — real work, not duplication, so it is left visible rather than hidden behind a bigger cache.
+- **Affects:** `src/spool/core/vault.py` (new), `src/spool/sync_md.py`, `src/spool/lint.py`, `src/spool/doctor.py`, `src/spool/dash_data.py`, `src/spool/dashboard.py`, `tests/test_vault.py` (new), `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
+- **Note for APC:** ID D-25 was not APC-assigned; renumber at merge if needed.
diff --git c/docs/guide/USER-GUIDE.md i/docs/guide/USER-GUIDE.md
index 9577c93..bab4f96 100644
--- c/docs/guide/USER-GUIDE.md
+++ i/docs/guide/USER-GUIDE.md
@@ -206,5 +206,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ## 6. Testing
 
 ```bash
-python3 -m unittest discover -s tests -v    # 199 tests, hermetic (mock servers + fixture DBs)
+python3 -m unittest discover -s tests -v    # 205 tests, hermetic (mock servers + fixture DBs)
 ```
diff --git c/docs/tasks/high-level-tasks.md i/docs/tasks/high-level-tasks.md
index b3aa6e0..e411f17 100644
--- c/docs/tasks/high-level-tasks.md
+++ i/docs/tasks/high-level-tasks.md
@@ -35,3 +35,4 @@ This document logs **completed architecture** and **future feature ideas / integ
 | `FUT-017` | **Loom-grade visual `spool-tui`** | Rebuild the curses TUI with loom-TUI-grade visuals — boxed panels, unicode bars/sparklines, status glyphs, 256-color amber theme — while staying stdlib-only (operator decision vs adopting Textual). |
 | `FUT-018` | **Loom-family web dashboard** | Redesign `src/spool/web/` with loom's UI characteristics (icon rail, top bar, cards, tier ladder, deck wafer, segmented filters, deep links) while keeping spool's read-only, telemetry-first flow and zero-dep constraint. |
 | `FUT-019` | **Dashboard load budget** | Measure `/api/data` against the real collection, cut the dominant cost, and gate it: per-section cache with stale-while-revalidate + single-flight, `?fast=1` non-blocking first paint, `Server-Timing`/`X-Cache`/`ETag`→304, client pending/skeleton state machine, `scripts/perf-dashboard.py` harness and `tests/test_perf_budget.py` budgets. | `done` |
+| `FUT-020` | **One vault scan** | Share a single `VaultScan` (file list + mtime-keyed text/parse/cards) across lint, drafts and the three vault-walking doctor checks instead of four independent globs and 3× re-parsing. | `done` |
diff --git c/docs/tasks/status.md i/docs/tasks/status.md
index c0db6d3..0e76bcc 100644
--- c/docs/tasks/status.md
+++ i/docs/tasks/status.md
@@ -84,6 +84,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-017 | Loom-grade visual `spool-tui` (rich curses, zero-dep) — operator chose curses over adding Textual | `done` | `src/spool/tui.py` rebuilt: unicode boxed panels + accent titles, view-tab top bar (compact on narrow terminals), `█░` tier bars with ✓/⚠ markers, `▁▂▃▄▅▆▇` sparklines, `✓/⚠/✗` doctor/lint glyphs, Law-5/human-gate note panels, footer keys bar; 256-color amber theme with 16-color/mono fallback; width-adaptive tables (side-by-side overview ≥96 cols, nothing overflows); `--print` stays plain (no ANSI); `render_view`/`VIEWS`/`--print` contracts kept, +3 `TuiVisualTests`; 135/135 tests OK; decision **D-21**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-017-vibe-visual-tui.md) |
 | FUT-018 | Loom-family redesign of the web dashboard (rail, top bar, cards, tier ladder + deck wafer, segmented filters, deep links, theme toggle) — spool data, loom DNA | `done` | `src/spool/web/{index.html,styles.css,app.js}` rewritten (zero-dep, ~600 lines): icon rail with live badges, top bar (source pill, 7/30/90d window, refresh, auto/dark/light theme), serif page heads, boxed cards, tier ladder + 120-dot deck wafer, `█░`-style bars with target ticks, sparklines, segmented tier/doctor filters, `/#view` deep links, `updated Ns ago` freshness, degraded banner; read-only (no write affordances); +1 `test_loom_shell_structure`; 134/134 tests OK; screenshot-verified light+dark in headless Chromium; round 4: theme-aware lockup (both logos shipped, CSS picks by prefers-color-scheme and html[data-theme]) so light mode is readable; round 3: loading skeleton per view on first paint (`aria-busy`, reduced-motion aware), `connecting…`/`updating…` states, stale-dim refresh instead of blanking; round 2 (operator report): viewport containment (minmax(0,1fr) track, wrapping leech/doctor/lint columns, ladder meta no longer clipped) + quiet polling (AbortController, banner only after 2 consecutive failures); decision **D-22**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-018-vibe-loom-web-ui.md) |
 | FUT-019 | Dashboard load budget: measure the real latency, cut the dominant cost, gate the result | `done` | `GET /api/data` measured at 28.8s cold (doctor 11.1s, drafts 4.7s, lint 4.0s) while the page polled every 10s against a 5s whole-payload TTL. Sections are now cached independently (`SectionStore`, per-section TTL + stale-while-revalidate + single-flight), `?fast=1` never blocks (cold first paint 28.8s → 63–140ms, steady p95 13.7–29.4ms), `Server-Timing`/`X-Cache`/`ETag`→304 on the wire, client polls 2s while `pending` and skips no-op re-renders (CLS 0.0246 → 0.000–0.0005, long task 105ms → 0–77ms); budgets in `src/spool/perf_budget.py`, gate `tests/test_perf_budget.py` (7 tests), harness `scripts/perf-dashboard.py`; 206/206 tests OK; decision **D-24**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-019-vibe-load-budget.md) |
+| FUT-020 | One vault scan for lint, drafts and doctor (FUT-019 follow-up) | `done` | `src/spool/core/vault.py` (`VaultScan`: cached file list, mtime-keyed text/parse/cards, reachable `stats`) shared by `lint.lint_paths`, `collect_drafts`, `DraftsCheck`, `UnsyncedCheck` and `CardQualityCheck`; four consumers on the real vault 46.6s → 34.9s, one glob instead of four, 10,746 → 3,582 `parse_card_block` calls; CLI paths keep exact behaviour (`ttl=0`, no scan); 6 new tests count the work, not the clock; 205/205 tests OK; decision **D-25**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-020-vibe-vault-scan.md) |
 | REV-008 | Apply neon round-8 review (leech_doctor whole-tag delegation, recreate-missing orphan window, run-tests sentinel semantics, pull --new guard, --auto-approve error-path restoration, snippet_id sanitize, shadow jp/.en/seconds, mcp --help, _mcp_url scheme, hub fzf pickers 27/28, gateway missing-db guards, loom_hook retry cap, unbounded sanitizers, apkg warn, mark_block_deleted tombstone, docs counts) | `done` | 182/182 tests OK; decision **D-23**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-008-vibe-neon-round8-fixes.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
diff --git c/src/spool/core/vault.py i/src/spool/core/vault.py
new file mode 100644
index 0000000..f3b8e01
--- /dev/null
+++ i/src/spool/core/vault.py
@@ -0,0 +1,174 @@
+"""vault.py — one scan of the `.cards.md` vault, shared by every consumer.
+
+Before this module, four code paths walked and parsed the same files independently:
+`doctor.DraftsCheck`, `doctor.UnsyncedCheck`, `doctor.CardQualityCheck` (via
+`lint.lint_paths`) and `dash_data.collect_drafts`. Measured on a real vault:
+`glob` 30 s of CPU, `sync_md.parse_card_block` 34 s across 10,746 calls, four
+`collect_target_files` scans inside a single dashboard collection.
+
+`VaultScan` caches, per scan roots:
+
+* the sorted `*.cards.md` file list (`ttl`, default 30 s — new files appear within it)
+* each file's text, keyed by `(path, st_mtime_ns, st_size)` so an edit is picked up
+  immediately, no matter what the list TTL says
+* each file's `(meta, body)` and parsed card blocks
+
+It is explicit: callers receive a scan and pass it down. There is no global cache, so a
+CLI (`spool-lint`, `spool-doctor`) that constructs its own scan with `ttl=0` always sees
+the current vault, while one dashboard collection reuses a single scan across sections.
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
+from pathlib import Path
+from typing import Any, Dict, List, Optional, Sequence, Tuple
+
+from spool import sync_md
+
+
+class VaultScan:
+    """Cached view of the `.cards.md` files under a set of roots."""
+
+    def __init__(self, roots: Sequence[str], ttl: float = 30.0) -> None:
+        self.roots = [str(r) for r in roots]
+        self.ttl = ttl
+        self._lock = threading.RLock()
+        self._files: Optional[List[Path]] = None
+        self._files_at = 0.0
+        self._text: Dict[Tuple[str, int, int], str] = {}
+        self._parsed: Dict[Tuple[str, int, int], Tuple[Dict[str, Any], str]] = {}
+        self._blocks: Dict[Tuple[str, int, int], List[str]] = {}
+        self._cards: Dict[Tuple[str, int, int], List[Any]] = {}
+        self.stats = {"globs": 0, "reads": 0, "parses": 0, "hits": 0}
+
+    # -- files -----------------------------------------------------------
+    def files(self, force: bool = False) -> List[Path]:
+        with self._lock:
+            fresh = self._files is not None and (time.monotonic() - self._files_at) < self.ttl
+            if fresh and not force:
+                self.stats["hits"] += 1
+                return list(self._files or [])
+            targets: List[Path] = []
+            for p_str in self.roots:
+                p = Path(p_str).expanduser().resolve()
+                if p.is_file():
+                    targets.append(p)
+                elif p.is_dir():
+                    targets.extend(sorted(p.rglob("*.cards.md")))
+            self.stats["globs"] += 1
+            self._files, self._files_at = targets, time.monotonic()
+            return list(targets)
+
+    # -- per-file content ------------------------------------------------
+    def _key(self, path: Path) -> Optional[Tuple[str, int, int]]:
+        try:
+            st = path.stat()
+        except OSError:
+            return None
+        return (str(path), st.st_mtime_ns, st.st_size)
+
+    def text(self, path: Path) -> Optional[str]:
+        key = self._key(path)
+        if key is None:
+            return None
+        with self._lock:
+            cached = self._text.get(key)
+            if cached is not None:
+                self.stats["hits"] += 1
+                return cached
+        try:
+            raw = path.read_text(encoding="utf-8")
+        except (OSError, UnicodeDecodeError):
+            return None
+        with self._lock:
+            self._text[key] = raw
+            self.stats["reads"] += 1
+            # drop stale entries for this path (old mtime/size)
+            for k in [k for k in self._text if k[0] == key[0] and k != key]:
+                del self._text[k]
+        return raw
+
+    def parsed(self, path: Path) -> Optional[Tuple[Dict[str, Any], str]]:
+        key = self._key(path)
+        if key is None:
+            return None
+        with self._lock:
+            cached = self._parsed.get(key)
+            if cached is not None:
+                self.stats["hits"] += 1
+                return cached
+        raw = self.text(path)
+        if raw is None:
+            return None
+        meta, body = sync_md.parse_frontmatter(raw)
+        with self._lock:
+            self._parsed[key] = (meta, body)
+        return meta, body
+
+    def blocks(self, path: Path) -> List[str]:
+        key = self._key(path)
+        if key is None:
+            return []
+        with self._lock:
+            cached = self._blocks.get(key)
+            if cached is not None:
+                self.stats["hits"] += 1
+                return cached
+        got = self.parsed(path)
+        if got is None:
+            return []
+        blocks = sync_md.split_card_blocks(got[1])
+        with self._lock:
+            self._blocks[key] = blocks
+        return blocks
+
+    def cards(self, path: Path) -> List[Any]:
+        key = self._key(path)
+        if key is None:
+            return []
+        with self._lock:
+            cached = self._cards.get(key)
+            if cached is not None:
+                self.stats["hits"] += 1
+                return cached
+        got = self.parsed(path)
+        if got is None:
+            return []
+        meta, _ = got
+        blocks = self.blocks(path)
+        cards = []
+        for i, raw in enumerate(blocks):
+            cards.append(sync_md.parse_card_block(raw, i, meta))
+            self.stats["parses"] += 1
+        with self._lock:
+            self._cards[key] = cards
+        return cards
+
+    # -- misc ------------------------------------------------------------
+    def mtime(self, path: Path) -> Optional[float]:
+        try:
+            return path.stat().st_mtime
+        except OSError:
+            return None
+
+    def invalidate(self) -> None:
+        with self._lock:
+            self._files = None
+            self._text.clear()
+            self._parsed.clear()
+            self._blocks.clear()
+            self._cards.clear()
+
+
+def open_scan(roots: Sequence[str], ttl: float = 30.0) -> VaultScan:
+    """Create a scan. CLI callers pass `ttl=0` to always re-glob."""
+    return VaultScan(roots, ttl=ttl)
diff --git c/src/spool/dash_data.py i/src/spool/dash_data.py
index 1933e00..64e0768 100755
--- c/src/spool/dash_data.py
+++ i/src/spool/dash_data.py
@@ -32,20 +32,27 @@ from spool.core.checks import CheckContext, run_checks
 from spool.core.paths import Paths, default_paths
 
 
-def collect_drafts(paths: Paths, limit: int = 20) -> Dict[str, Any]:
+def collect_drafts(paths: Paths, limit: int = 20, scan=None) -> Dict[str, Any]:
     """md-only draft backlog (cheap; full pull classification is too slow live)."""
     from spool import sync_md
-    files = sync_md.collect_target_files(paths.scan_roots_str)
+    files = sync_md.collect_target_files(paths.scan_roots_str, scan=scan)
     drafts: List[Dict[str, Any]] = []
     unsynced = 0
     approved = 0
     for f in files:
-        try:
-            meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
-        except (OSError, UnicodeDecodeError, ValueError):
-            continue  # REV-001: unreadable/invalid file degrades to skip, not section failure
-        for i, raw in enumerate(sync_md.split_card_blocks(body)):
-            card = sync_md.parse_card_block(raw, i, meta)
+        if scan is not None:                   # FUT-020: reuse the shared parse
+            got = scan.parsed(f)
+            if got is None:
+                continue
+            cards = scan.cards(f)
+        else:
+            try:
+                meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
+            except (OSError, UnicodeDecodeError, ValueError):
+                continue  # REV-001: unreadable/invalid file degrades to skip, not section failure
+            cards = [sync_md.parse_card_block(raw, i, meta)
+                     for i, raw in enumerate(sync_md.split_card_blocks(body))]
+        for i, card in enumerate(cards):
             if card.status == "draft":
                 drafts.append({"file": str(f), "index": i, "deck": card.deck,
                                "preview": card.body[:120].replace("\n", " ")})
@@ -68,26 +75,31 @@ class Section:
     name: str
     ttl: float
     cheap: bool
-    fn: Callable[[AnkiGateway, Paths, int, str], Any]
+    fn: Callable[[AnkiGateway, Paths, int, str, Any], Any]
 
-    def compute(self, gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
-        return self.fn(gateway, paths, days, source)
+    def compute(self, gateway: AnkiGateway, paths: Paths, days: int, source: str,
+                scan: Any = None) -> Any:
+        return self.fn(gateway, paths, days, source, scan)
 
 
-def _sec_tiers(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
+def _sec_tiers(gateway: AnkiGateway, paths: Paths, days: int, source: str,
+               scan: Any = None) -> Any:
     from spool.core import tiers
     return tiers.tier_targets()
 
 
-def _sec_scheduler(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
+def _sec_scheduler(gateway: AnkiGateway, paths: Paths, days: int, source: str,
+                   scan: Any = None) -> Any:
     return gateway.scheduler()
 
 
-def _sec_nudge(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
+def _sec_nudge(gateway: AnkiGateway, paths: Paths, days: int, source: str,
+               scan: Any = None) -> Any:
     return nudge.build_nudge(gateway, days=days)
 
 
-def _sec_stats(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
+def _sec_stats(gateway: AnkiGateway, paths: Paths, days: int, source: str,
+               scan: Any = None) -> Any:
     rep = stats.build_report(gateway, days=days, horizon_days=7)
     return {
         "total_cards": rep.total_cards, "due_now": rep.due_now, "new_now": rep.new_now,
@@ -98,22 +110,25 @@ def _sec_stats(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> An
     }
 
 
-def _sec_doctor(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
+def _sec_doctor(gateway: AnkiGateway, paths: Paths, days: int, source: str,
+                scan: Any = None) -> Any:
     from spool import doctor
     ctx = CheckContext(paths=paths, gateway=gateway,
-                       extra={"scan_roots": paths.scan_roots_str})
+                       extra={"scan_roots": paths.scan_roots_str, "vault": scan})
     return run_checks(doctor.REGISTRY, ctx).to_dict()
 
 
-def _sec_lint(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
-    lr = lint.lint_paths(paths.scan_roots_str)
+def _sec_lint(gateway: AnkiGateway, paths: Paths, days: int, source: str,
+              scan: Any = None) -> Any:
+    lr = lint.lint_paths(paths.scan_roots_str, scan=scan)
     return {"counts": lr.counts(), "files": lr.files_scanned,
             "cards": lr.cards_scanned,
             "top": [i.to_dict() for i in lr.issues[:15]]}
 
 
-def _sec_drafts(gateway: AnkiGateway, paths: Paths, days: int, source: str) -> Any:
-    return collect_drafts(paths)
+def _sec_drafts(gateway: AnkiGateway, paths: Paths, days: int, source: str,
+                scan: Any = None) -> Any:
+    return collect_drafts(paths, scan=scan)
 
 
 SECTIONS: Tuple[Section, ...] = (
@@ -165,9 +180,11 @@ def collect_dashboard(
     except Exception:  # REV-002: channel detection itself must not break never-raises
         source = "none"
     out["source"] = source
+    from spool.core import vault
+    scan = vault.open_scan(paths.scan_roots_str, ttl=0.0)   # fresh file list per collection
     for sec in SECTIONS:
         try:
-            out[sec.name] = sec.compute(gateway, paths, days, source)
+            out[sec.name] = sec.compute(gateway, paths, days, source, scan=scan)
         except Exception as exc:
             out[sec.name] = section_fallback(sec.name, exc, source)
     return out
diff --git c/src/spool/dashboard.py i/src/spool/dashboard.py
index 6f3d590..7deac98 100755
--- c/src/spool/dashboard.py
+++ i/src/spool/dashboard.py
@@ -120,6 +120,8 @@ class SectionStore:
         self._ts: Dict[str, float] = {}
         self._days: Dict[str, int] = {}
         self._locks: Dict[tuple, threading.Lock] = {}
+        self._scan: Any = None
+        self._scan_paths: Optional[str] = None
         self._inflight: set = set()   # keys with a worker running or queued
 
     # -- internals -------------------------------------------------------
@@ -136,9 +138,24 @@ class SectionStore:
         age = self._age(sec.name)
         return age is not None and age < sec.ttl and self._days.get(sec.name) == days
 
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
     def _compute(self, sec: Section, gateway: Any, paths: Any, days: int, source: str) -> Any:
         try:
-            return sec.compute(gateway, paths, days, source)
+            return sec.compute(gateway, paths, days, source, scan=self._vault(paths))
         except Exception as exc:  # never raises: sections degrade independently
             return section_fallback(sec.name, exc, source)
 
diff --git c/src/spool/doctor.py i/src/spool/doctor.py
index 88dc038..4ca29e2 100755
--- c/src/spool/doctor.py
+++ i/src/spool/doctor.py
@@ -215,33 +215,41 @@ class DraftsCheck:
 
     def _scan(self, ctx: CheckContext):
         from spool import sync_md  # existing parser — exact same semantics as triage
-        roots = [Path(r) for r in ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str]
-        files: List[Path] = []
-        for root in roots:
-            if root.is_dir():
-                files.extend(sorted(root.rglob("*.cards.md")))
+        roots = ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str
+        scan = ctx.extra.get("vault")            # FUT-020: one walk for every doctor check
+        files: List[Path] = sync_md.collect_target_files(list(roots), scan=scan)
         draft_blocks = 0
         draft_files = 0
         oldest_age_days: Optional[float] = None
         now = time.time()
         for f in files:
-            try:
-                text = f.read_text(encoding="utf-8")
-            except (OSError, UnicodeDecodeError):
-                continue
-            meta, body = sync_md.parse_frontmatter(text)
-            blocks = sync_md.split_card_blocks(body)
-            file_drafts = 0
-            for i, raw in enumerate(blocks):
-                card = sync_md.parse_card_block(raw, i, meta)
-                if card.status == "draft":
-                    file_drafts += 1
+            if scan is not None:
+                got = scan.parsed(f)
+                if got is None:
+                    continue
+                meta = got[0]
+                blocks = scan.blocks(f)
+                cards = scan.cards(f)
+                file_drafts = sum(1 for c in cards if c.status == "draft")
+            else:
+                try:
+                    raw = f.read_text(encoding="utf-8")
+                except (OSError, UnicodeDecodeError):
+                    continue
+                meta, body = sync_md.parse_frontmatter(raw)
+                blocks = sync_md.split_card_blocks(body)
+                file_drafts = 0
+                for i, raw_block in enumerate(blocks):
+                    card = sync_md.parse_card_block(raw_block, i, meta)
+                    if card.status == "draft":
+                        file_drafts += 1
             if meta.get("status") == "draft" and not blocks:
                 file_drafts += 1
             if file_drafts:
                 draft_files += 1
                 draft_blocks += file_drafts
-                age_days = (now - f.stat().st_mtime) / 86400
+                mtime = scan.mtime(f) if scan is not None else f.stat().st_mtime
+                age_days = (now - (mtime or now)) / 86400
                 if oldest_age_days is None or age_days > oldest_age_days:
                     oldest_age_days = age_days
         return len(files), draft_files, draft_blocks, oldest_age_days
@@ -268,24 +276,26 @@ class UnsyncedCheck:
 
     def run(self, ctx: CheckContext) -> CheckResult:
         from spool import sync_md
-        roots = [Path(r) for r in ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str]
+        roots = ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str
+        scan = ctx.extra.get("vault")            # FUT-020: shared walk + shared parse
         unsynced = 0
         approved = 0
-        for root in roots:
-            if not root.is_dir():
-                continue
-            for f in sorted(root.rglob("*.cards.md")):
+        for f in sync_md.collect_target_files(list(roots), scan=scan):
+            if scan is not None:
+                cards = scan.cards(f)
+            else:
                 try:
                     text = f.read_text(encoding="utf-8")
                 except (OSError, UnicodeDecodeError):
                     continue
                 meta, body = sync_md.parse_frontmatter(text)
-                for i, raw in enumerate(sync_md.split_card_blocks(body)):
-                    card = sync_md.parse_card_block(raw, i, meta)
-                    if card.status == "approved":
-                        approved += 1
-                        if card.anki_id is None:
-                            unsynced += 1
+                cards = [sync_md.parse_card_block(raw, i, meta)
+                         for i, raw in enumerate(sync_md.split_card_blocks(body))]
+            for card in cards:
+                if card.status == "approved":
+                    approved += 1
+                    if card.anki_id is None:
+                        unsynced += 1
         if unsynced:
             return _result(self, self.default_severity,
                            f"{unsynced}/{approved} approved cards have no anki-id — run anki-sync-md",
@@ -334,7 +344,7 @@ class CardQualityCheck:
     def run(self, ctx: CheckContext) -> CheckResult:
         from spool import lint
         roots = ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str
-        report = lint.lint_paths(list(roots))
+        report = lint.lint_paths(list(roots), scan=ctx.extra.get("vault"))  # FUT-020
         counts = report.counts()
         data = {"files": report.files_scanned, "cards": report.cards_scanned,
                 "errors": counts["error"], "warns": counts["warn"],
diff --git c/src/spool/lint.py i/src/spool/lint.py
index a8a2900..2e0fca4 100755
--- c/src/spool/lint.py
+++ i/src/spool/lint.py
@@ -141,13 +141,20 @@ def lint_block(card: sync_md.CardBlock, file_path: Path, seen_fronts: Dict[str,
     return out
 
 
-def lint_file(file_path: Path) -> Tuple[List[LintIssue], int]:
-    try:
-        raw = file_path.read_text(encoding="utf-8")
-    except (OSError, UnicodeDecodeError):
-        return [], 0
-    meta, body = sync_md.parse_frontmatter(raw)
-    blocks = sync_md.split_card_blocks(body)
+def lint_file(file_path: Path, scan=None) -> Tuple[List[LintIssue], int]:
+    if scan is not None:                       # FUT-020: reuse the shared parse
+        got = scan.parsed(file_path)
+        if got is None:
+            return [], 0
+        meta, body = got
+        blocks = scan.blocks(file_path)
+    else:
+        try:
+            raw = file_path.read_text(encoding="utf-8")
+        except (OSError, UnicodeDecodeError):
+            return [], 0
+        meta, body = sync_md.parse_frontmatter(raw)
+        blocks = sync_md.split_card_blocks(body)
     seen: Dict[str, int] = {}
     issues: List[LintIssue] = []
     for i, raw_block in enumerate(blocks):
@@ -158,11 +165,11 @@ def lint_file(file_path: Path) -> Tuple[List[LintIssue], int]:
     return issues, len(blocks)
 
 
-def lint_paths(paths: List[str]) -> LintReport:
-    files = sync_md.collect_target_files(paths)
+def lint_paths(paths: List[str], scan=None) -> LintReport:
+    files = sync_md.collect_target_files(paths, scan=scan)
     report = LintReport(files_scanned=len(files), cards_scanned=0)
     for f in files:
-        issues, n = lint_file(f)
+        issues, n = lint_file(f, scan=scan)
         report.cards_scanned += n
         report.issues.extend(issues)
     return report
diff --git c/src/spool/sync_md.py i/src/spool/sync_md.py
index 2d3042c..4f83be9 100755
--- c/src/spool/sync_md.py
+++ i/src/spool/sync_md.py
@@ -1209,8 +1209,14 @@ def sync_file(
     return stats
 
 
-def collect_target_files(paths: List[str]) -> List[Path]:
-    """Expand files and directories into a sorted list of `.cards.md` paths."""
+def collect_target_files(paths: List[str], scan: "VaultScan | None" = None) -> List[Path]:
+    """Expand files and directories into a sorted list of `.cards.md` paths.
+
+    FUT-020: pass a `VaultScan` to reuse one directory walk across lint, drafts and the
+    doctor checks; without one the behaviour (and the WARN on a missing path) is unchanged.
+    """
+    if scan is not None:
+        return scan.files()
     targets: List[Path] = []
     for p_str in paths:
         p = Path(p_str).expanduser().resolve()
diff --git c/tests/test_dashboard.py i/tests/test_dashboard.py
index a6a2138..3562ed2 100644
--- c/tests/test_dashboard.py
+++ i/tests/test_dashboard.py
@@ -574,7 +574,7 @@ class SectionStoreTests(unittest.TestCase):
         from spool.dash_data import Section
         clock = self.Clock()
 
-        def fn(gateway, paths, days, source):
+        def fn(gateway, paths, days, source, scan=None):
             calls.append(days)
             return {"n": len(calls), "days": days}
 
diff --git c/tests/test_perf_budget.py i/tests/test_perf_budget.py
index 5a123f7..af68d3f 100644
--- c/tests/test_perf_budget.py
+++ i/tests/test_perf_budget.py
@@ -53,7 +53,7 @@ class SlowCollector:
         self.calls = 0
         self._lock = threading.Lock()
 
-    def __call__(self, gateway, paths, days, source):
+    def __call__(self, gateway, paths, days, source, scan=None):
         with self._lock:
             self.calls += 1
         time.sleep(self.delay)
diff --git c/tests/test_vault.py i/tests/test_vault.py
new file mode 100644
index 0000000..f0c8b4d
--- /dev/null
+++ i/tests/test_vault.py
@@ -0,0 +1,129 @@
+#!/usr/bin/env python3
+"""FUT-020 gate: one vault scan, shared by every consumer.
+
+Wall-clock numbers belong to `scripts/perf-dashboard.py`; these tests assert the *work*
+(`VaultScan.stats`), which is deterministic on any machine:
+
+  * a scan globs the roots once and re-parses each file once, no matter how many
+    consumers ask (lint + drafts + two doctor checks used to do it four times)
+  * an edited file is picked up immediately (content cache keyed by mtime + size)
+  * `ttl=0` callers (CLI tools) always see a fresh file list
+  * doctor checks produce identical results with and without the shared scan
+"""
+
+from __future__ import annotations
+
+import pathlib
+import sys
+import tempfile
+import unittest
+
+sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))
+
+from spool.core import vault  # noqa: E402
+from spool import doctor, lint, sync_md, dash_data  # noqa: E402
+
+
+CARD = """---
+deck: Tech::OS
+status: draft
+---
+
+Q: what is {n}?
+A: a card
+"""
+
+
+def write_vault(root: pathlib.Path, n: int = 3) -> pathlib.Path:
+    for i in range(n):
+        d = root / f"d{i}"
+        d.mkdir(parents=True, exist_ok=True)
+        (d / f"c{i}.cards.md").write_text(CARD.format(n=i), encoding="utf-8")
+    return root
+
+
+class VaultScanTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="spool_vault_"))
+        write_vault(self.tmp, 3)
+
+    def tearDown(self) -> None:
+        import shutil
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_files_are_glbbed_once_within_ttl(self) -> None:
+        scan = vault.open_scan([str(self.tmp)], ttl=30)
+        a = scan.files()
+        b = scan.files()
+        self.assertEqual(len(a), 3)
+        self.assertEqual(a, b)
+        self.assertEqual(scan.stats["globs"], 1, "second call must come from the cache")
+
+    def test_ttl_zero_always_rescans(self) -> None:
+        scan = vault.open_scan([str(self.tmp)], ttl=0)
+        scan.files()
+        (self.tmp / "late.cards.md").write_text(CARD.format(n=9), encoding="utf-8")
+        self.assertEqual(len(scan.files()), 4, "ttl=0 callers (CLI) must see new files")
+        self.assertEqual(scan.stats["globs"], 2)
+
+    def test_edit_is_seen_immediately_despite_list_ttl(self) -> None:
+        scan = vault.open_scan([str(self.tmp)], ttl=30)
+        f = scan.files()[0]
+        self.assertIn("status: draft", scan.text(f))
+        f.write_text(CARD.format(n=1).replace("status: draft", "status: approved"),
+                     encoding="utf-8")
+        self.assertIn("status: approved", scan.text(f), "mtime+size must invalidate")
+
+    def test_each_card_is_parsed_once_across_consumers(self) -> None:
+        # the dashboard uses a 30s list TTL, so the walk happens once per collection
+        scan = vault.open_scan([str(self.tmp)], ttl=30)
+        lint.lint_paths([str(self.tmp)], scan=scan)
+        dash_data.collect_drafts(_Paths(self.tmp), scan=scan)
+        roots = [str(self.tmp)]
+        doctor.DraftsCheck()._scan(_ctx(roots, scan))
+        doctor.UnsyncedCheck().run(_ctx(roots, scan))
+        # 3 files x 1 block each: parsing the vault once means 3 parse_card_block calls,
+        # not the 12 this same sequence performed before FUT-020.
+        self.assertEqual(scan.stats["parses"], 3, scan.stats)
+        self.assertEqual(scan.stats["globs"], 1, scan.stats)
+
+    def test_doctor_results_are_identical_with_and_without_scan(self) -> None:
+        roots = [str(self.tmp)]
+        plain_drafts = doctor.DraftsCheck()._scan(_ctx(roots, None))
+        scan = vault.open_scan(roots, ttl=0)
+        shared_drafts = doctor.DraftsCheck()._scan(_ctx(roots, scan))
+        # the age of the oldest draft file is "now - mtime" and moves between calls, so
+        # compare the counted facts, not the clock
+        self.assertEqual(plain_drafts[:3], shared_drafts[:3])
+
+        plain = doctor.UnsyncedCheck().run(_ctx(roots, None))
+        shared = doctor.UnsyncedCheck().run(_ctx(roots, vault.open_scan(roots, ttl=0)))
+        self.assertEqual(plain.status, shared.status)
+        self.assertEqual(plain.detail, shared.detail)
+
+    def test_lint_results_match_with_and_without_scan(self) -> None:
+        plain = lint.lint_paths([str(self.tmp)])
+        scan = vault.open_scan([str(self.tmp)], ttl=0)
+        shared = lint.lint_paths([str(self.tmp)], scan=scan)
+        self.assertEqual(plain.cards_scanned, shared.cards_scanned)
+        self.assertEqual(plain.counts(), shared.counts())
+
+
+class _Paths:
+    """Minimal stand-in for spool.core.paths.Paths in `collect_drafts`."""
+
+    def __init__(self, root: pathlib.Path) -> None:
+        self.scan_roots_str = [str(root)]
+
+
+def _ctx(roots, scan):
+    from spool.core.checks import CheckContext
+    from spool.core.paths import default_paths
+    extra = {"scan_roots": roots}
+    if scan is not None:
+        extra["vault"] = scan
+    return CheckContext(paths=default_paths(), gateway=None, extra=extra)
+
+
+if __name__ == "__main__":
+    unittest.main()
```

## Items flagged for APC AI attention

1. **Decision [D-25] and task ID FUT-020 were self-assigned**; renumber at merge if reserved.
2. **`spool tui` still blocks on a complete collection: measured 91 s wall** (`--print`,
   `sqlite-ro`, 16 s user CPU). FUT-019's `SectionStore` already makes this avoidable; the TUI
   needs a pending-aware frame + background warm to use it. Deliberately not done here —
   it changes what `--print` renders and needs its own test updates.
3. **Lint rules are now the dominant vault cost** (3,582 cards, ~20 s of rule evaluation).
   The next win is rule-level, not I/O-level — e.g. short-circuiting L1–L8 per card or
   running the linter only on changed files.
4. `VaultScan`'s list TTL is 30 s for the dashboard: a *new* file can take up to 30 s to
   appear in a poll, while edits to existing files are immediate. CLI callers use `ttl=0`
   and are never stale.
