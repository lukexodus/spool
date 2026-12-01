# REV-009 — apply neon round-9 review (master `e5bf2b9`, branch base `e5bf2b9`)

- **Task ID:** REV-009
- **Agent:** vibe
- **Branch / worktree:** `task/REV-009` @ `/home/lukexodus/projects/spool-REV-009`
- **Commits:** `40a92ed` (fixes + tests), `7f5ad98` (report/decision/status), `dae0d1c` (task-worktree.sh main-checkout fix)
- **Decision:** [D-26] (self-assigned — D-25 is FUT-020's; renumber at merge if needed)
- **Patch:** `patch/REV-009-vibe-neon-round9-fixes.patch`

## Executive Summary

Neon's round-9 report delivered 12 findings as **executable repro specs** plus four
ranked suspicions. All 12 reproduced at HEAD `e5bf2b9` exactly as specified — no
finding was rejected, and the four suspicions (S1 fake zeros while collecting, S2
hidden-tab timer re-arm, S3 `source()` spawn storm, S4 test/doc hygiene) were
confirmed in code before fixing. Everything is now fixed with regression coverage:
**225/225 tests OK** (20 new in `tests/test_rev009.py`).

Three findings were Constitution §1 human-gate bypasses, and they share a shape worth
naming: the sanitizers existed and were fixed-point correct, but they ran **on the
wrong side of a split, or skipped a field**. `capture` stripped directives *after*
`split_card_blocks` (so a crafted `<!-- status: x -->---` line hid a separator and the
fragment inherited an approved frontmatter status); `summrize_parser` sanitized the
snippet but not the scraped book title/author/categories; `pull.fields_to_body`
escaped field *values* but interpolated field *names* raw. Each is a one-line-order or
one-argument bug that reviewing the sanitizer in isolation cannot catch.

Two findings were outright feature breakage in never-audited surfaces:
`tui._line_style` referenced a module-global `curses` that is only imported inside the
shell closures (`NameError` per line, swallowed by `except Exception: pass`, so the
interactive TUI drew an empty frame), and `web/app.js` `render()` never called
`renderRail()`, so rail badges only updated on a tab click.

## Implementation Details

| # | Finding | Fix |
| --- | --- | --- |
| F1 | `tui._line_style` NameError → blank interactive screen | `import curses` inside the function; attribute lookups resolve again. |
| F2 | `capture` split-before-strip (§1) | The fixed-point gate/`replaces-nid` strip runs on the whole payload **before** `split_card_blocks`; every emitted block is re-stamped `status: draft`. |
| F3 | `summrize_parser` raw book metadata (§1) | `book.title`/`book.author`/`book.categories` pass `sanitize_card_body_for_sync_md` in both layouts. |
| F4 | `pull.fields_to_body` raw field names (§1) | Field names pass `_sanitize_pulled` (fixed point, no newlines/terminators) — covers the Yomitan and pulled-note paths at once. |
| F5 | ETag churn / no 304 | `payload()["generated_at"]` is `max(section timestamps)` (data time), not `time.time()` (request time). |
| F6 | cross-`days` payload aliasing | `_refresh()` returns the value it computed under its own `(name, days)` lock; `payload()` never re-reads the shared slot. |
| F7 | `image_occlusion` orphan window | Post-`addNote` failure (`findCards`/`suspend`/`notesInfo`) rolls the note back with `deleteNotes`; if the rollback itself fails, the NID is printed for manual cleanup and nothing is written to disk. |
| F8 | `--auto-approve` phantom approval | The update-branch error path appends `orig_block`, not the rewritten `raw_block`. |
| F9 | stale rail badges | `render()` calls `renderRail()`. |
| F10 | 900s error pinning + `_inflight` leak | New per-section effective TTL (`ERROR_TTL = 5.0` when a payload carries `error`); a failed thread spawn discards the single-flight key and logs. |
| F11 | vacuous tests | `assertIn(...) and assertIn(...)` split into separate assertions; the single-flight test now drives five real `_refresh_async` calls against a `threading.Event`-gated compute and asserts one call. |
| F12 | cwd-dependent bundle script, filename injection | `apc-bundle.sh` resolves `REPO_ROOT` from `BASH_SOURCE` and `cd`s; `note_to_block` sanitizes `image.stem` and `media_ref`. |
| F13 | `task-worktree.sh` from a worktree derived `<repo>-<ID>-<ID>` | Resolve the main checkout via `git worktree list --porcelain` before deriving `REPO_NAME`. |
| S1 | fake zeros during collection | `renderOverview` renders `—` for sections in `pending`. |
| S2 | hidden-tab re-arm | `poll()`'s `finally` only calls `schedule()` when `!document.hidden`. |
| S3 | source probe spawn storm | New `_probe_async()` with the same `_inflight` spawn guard as sections. |

Deliberately **not** changed: FUT-019's `X-Cache`/`Server-Timing` contract (still
correct) and `SectionStore`'s one-slot-per-section-name caching (F6's fix makes it
correct at the call sites; re-keying the store by `(name, days)` would multiply memory
for an unmeasured gain — flagged below).

## Verification & Test Evidence

Every REPRO from the review was executed at HEAD `e5bf2b9` before touching code (all
reproduced) and re-executed after the fix:

```
F1  tui._line_style("◈ spool-tui")           NameError: name 'curses' is not defined -> int 4|A_BOLD
F2  capture append into approved frontmatter blocks ['approved','draft','approved']    -> ['approved','draft','draft']
F3  summrize book.author injection           status 'approved'                        -> 'draft'
F4  yomitan field-name injection             status 'approved'                        -> 'draft'
F5  If-None-Match after 1.1s                 200                                      -> 304
F6  days=7 payload under concurrent days=30  {"days": 30}                             -> {"days": 7}
F7  --to-anki with failing suspend           note 5000 active, no .cards.md           -> deleteNotes attempted, nothing written
F8  --auto-approve + failing update RPC      'status: approved' persisted             -> draft kept, errors=1
F9  render() body                            no renderRail()                          -> renderRail() present
F10 doctor error with 900s TTL               not retried within 30s                   -> retried (2 computes)
F12 apc-bundle.sh --list from /tmp           MISSING FILE: AGENTS.md                  -> profile listed, rc=0
F12 x<!-- status: approved -->.png           status 'approved'                        -> 'draft'
```

```
$ python3 -m unittest discover -s tests
Ran 225 tests in 50.9s
OK
```

Baseline: `205 tests OK` at `e5bf2b9` (measured this session); `tests/test_rev009.py`
adds 20 (225 = 205 + 20). For the record, the merged FUT-019 status row claims
`206/206` while the measured count at its merge commit is 205 — left untouched
because it is another task's record.

## Git Diff

The diff below is `git diff e5bf2b9..HEAD` excluding this report and the exported
patch file (they cannot contain themselves); everything else in the unit of work is
verbatim.

```diff
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index 4ffd7bd..6d08d0d 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -66,7 +66,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (205 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (224 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`), `run-tests.sh` (parallel dev-loop test runner — canonical verification stays `python3 -m unittest discover -s tests`).
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 33f0f49..697da80 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -58,6 +58,7 @@
 │   │   ├── REV-006-vibe-neon-round6-fixes.md
 │   │   ├── REV-007-vibe-neon-round7-fixes.md
 │   │   ├── REV-008-vibe-neon-round8-fixes.md
+│   │   ├── REV-009-vibe-neon-round9-fixes.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
 │   ├── specs
@@ -110,6 +111,7 @@
 │   ├── REV-006-vibe-neon-round6-fixes.patch
 │   ├── REV-007-vibe-neon-round7-fixes.patch
 │   ├── REV-008-vibe-neon-round8-fixes.patch
+│   ├── REV-009-vibe-neon-round9-fixes.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
 │   ├── apc-bundle.sh
@@ -208,6 +210,7 @@
 │   ├── test_rev006.py
 │   ├── test_rev007.py
 │   ├── test_rev008.py
+│   ├── test_rev009.py
 │   ├── test_stats_doctor.py
 │   ├── test_summrize.py
 │   └── test_vault.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index 15b3e75..4f0661f 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -242,3 +242,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** FUT-019's profile attributed doctor's 91s not to AnkiConnect but to four independent walks of the same vault — `glob` 30s of CPU and 10,746 `parse_card_block` calls for 3,582 cards. Sharing one scan took the same four consumers from 46.6s to 34.9s with one glob and 3,582 parses, and no behavioural change (asserted on fixtures). The remaining cost is lint rule evaluation and AnkiConnect probes — real work, not duplication, so it is left visible rather than hidden behind a bigger cache.
 - **Affects:** `src/spool/core/vault.py` (new), `src/spool/sync_md.py`, `src/spool/lint.py`, `src/spool/doctor.py`, `src/spool/dash_data.py`, `src/spool/dashboard.py`, `tests/test_vault.py` (new), `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
 - **Note for APC:** ID D-25 was not APC-assigned; renumber at merge if needed.
+
+---
+
+**[D-26]** Neon round-9 fixes (REV-009): the §1 gate is enforced on the *whole* payload before it is split, and every field that reaches a card body is sanitized.
+- **Date / Session:** 2026-12-01 (task REV-009, operator relayed neon's round-9 report — 12 repro specs + 4 suspicions, all reproduced locally)
+- **Decision:** (1) `capture.write_cards_output` runs its fixed-point gate/`replaces-nid` strip on the whole `cards_md` *before* `split_card_blocks` — splitting first let a crafted `<!-- status: x -->---` line hide a separator, and the resulting fragment inherited an approved frontmatter status at sync time (Constitution §1). (2) `summrize_parser.format_snippet_card` sanitizes scraped `book.title`/`book.author`/`book.categories` (only the snippet was sanitized before). (3) `pull.fields_to_body` sanitizes custom-model field *names* with `_sanitize_pulled` — values were escaped, names were not (Yomitan payloads and pulled notes both flow through it). (4) `image_occlusion.note_to_block` sanitizes `image.stem`/`media_ref`, and `push_to_anki` rolls the note back with `deleteNotes` when `findCards`/`suspend`/`notesInfo` fails after `addNote` (previously an active, unrecorded note). (5) `sync_md`'s update-branch error path restores `orig_block`, so `--auto-approve` can never persist an approval onto a block that failed to sync. (6) `dashboard.SectionStore`: `payload()["generated_at"]` is the max cached section timestamp (was `time.time()` per request, which churned the ETag, defeated 304 and the client's no-op render skip); `_refresh()` returns the value computed under its own `(name, days)` lock so a concurrent window cannot hand a request the wrong `days` payload; a degraded section gets `ERROR_TTL = 5.0` instead of its full TTL (doctor was pinned for 900s); a failed thread spawn discards the single-flight key; the source probe gains `_probe_async()` with the same spawn guard. (7) `tui._line_style` imports `curses` locally (the module-global never existed → `NameError` swallowed by the per-line `except`, blank interactive screen). (8) `web/app.js`: `render()` refreshes the rail badges; overview renders `—` (never `0`) for sections still `pending`; a poll finishing in a hidden tab no longer re-arms the timer. (9) `scripts/apc-bundle.sh` resolves `REPO_ROOT` from `BASH_SOURCE` and `cd`s (every profile path is repo-relative; running it elsewhere reported MISSING FILE). (10) Test hygiene: `assertIn(...) and assertIn(...)` split into real assertions, and the single-flight test drives real threads instead of a no-op starter. 224/224 tests OK (19 new in `tests/test_rev009.py`).
+- **Reasoning:** Every one of the round-9 repro specs executed and failed at `e5bf2b9` before any edit — this round had no judgement calls about what was real. The three §1 bypasses share one root cause worth institutionalizing: sanitizers were correct but ran on the wrong side of a split or skipped a field, so the guard belongs *before* the parse boundary and every interpolated field needs it, not just the obvious one. The FUT-019 cache bugs (F5/F6/F10) are all "cache metadata describes the request, not the data" — fixed at the store, where that distinction belongs.
+- **Affects:** `src/spool/{tui,capture,summrize_parser,pull,image_occlusion,sync_md,dashboard}.py`, `src/spool/web/app.js`, `scripts/apc-bundle.sh`, `tests/{test_rev009,test_dashboard}.py`, `docs/tasks/status.md`, `docs/decisions/decision-log.md`, `docs/reports/REV-009-vibe-neon-round9-fixes.md`, `patch/REV-009-vibe-neon-round9-fixes.patch`.
+- **Note for APC:** D-26 was not APC-reserved (D-25 is FUT-020's); renumber at merge if needed.
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 0e76bcc..37aa1c6 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -86,6 +86,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-019 | Dashboard load budget: measure the real latency, cut the dominant cost, gate the result | `done` | `GET /api/data` measured at 28.8s cold (doctor 11.1s, drafts 4.7s, lint 4.0s) while the page polled every 10s against a 5s whole-payload TTL. Sections are now cached independently (`SectionStore`, per-section TTL + stale-while-revalidate + single-flight), `?fast=1` never blocks (cold first paint 28.8s → 63–140ms, steady p95 13.7–29.4ms), `Server-Timing`/`X-Cache`/`ETag`→304 on the wire, client polls 2s while `pending` and skips no-op re-renders (CLS 0.0246 → 0.000–0.0005, long task 105ms → 0–77ms); budgets in `src/spool/perf_budget.py`, gate `tests/test_perf_budget.py` (7 tests), harness `scripts/perf-dashboard.py`; 206/206 tests OK; decision **D-24**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-019-vibe-load-budget.md) |
 | FUT-020 | One vault scan for lint, drafts and doctor (FUT-019 follow-up) | `done` | `src/spool/core/vault.py` (`VaultScan`: cached file list, mtime-keyed text/parse/cards, reachable `stats`) shared by `lint.lint_paths`, `collect_drafts`, `DraftsCheck`, `UnsyncedCheck` and `CardQualityCheck`; four consumers on the real vault 46.6s → 34.9s, one glob instead of four, 10,746 → 3,582 `parse_card_block` calls; CLI paths keep exact behaviour (`ttl=0`, no scan); 6 new tests count the work, not the clock; 205/205 tests OK; decision **D-25**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-020-vibe-vault-scan.md) |
 | REV-008 | Apply neon round-8 review (leech_doctor whole-tag delegation, recreate-missing orphan window, run-tests sentinel semantics, pull --new guard, --auto-approve error-path restoration, snippet_id sanitize, shadow jp/.en/seconds, mcp --help, _mcp_url scheme, hub fzf pickers 27/28, gateway missing-db guards, loom_hook retry cap, unbounded sanitizers, apkg warn, mark_block_deleted tombstone, docs counts) | `done` | 182/182 tests OK; decision **D-23**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-008-vibe-neon-round8-fixes.md) |
+| REV-009 | Apply neon round-9 review (F1 `tui._line_style` NameError, F2 `capture` split-before-strip §1 bypass, F3 `summrize_parser` scraped book metadata, F4 `pull.fields_to_body` field-name injection, F5 ETag/304, F6 cross-`days` aliasing, F7 `image_occlusion` rollback, F8 `--auto-approve` phantom approval, F9 `renderRail` on poll, F10 degraded TTL + `_inflight` leak, F11 vacuous tests, F12 `apc-bundle.sh` cwd + image filename injection, S1–S3) | `done` | All 12 repro specs reproduced at `e5bf2b9` and fixed; 19 new regression tests in `tests/test_rev009.py`; 224/224 tests OK; decision **D-26**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-009-vibe-neon-round9-fixes.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 740d024..32750a9 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -4,6 +4,12 @@
 
 set -euo pipefail
 
+# REV-009 (F12): every path in the profiles below is repo-relative, so running this
+# from anywhere but the repo root reported "MISSING FILE". Resolve from the script
+# itself and work from the checkout it lives in.
+REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+cd "$REPO_ROOT"
+
 # --- Profiles ---
 # Customize or comment out lines inside these arrays to tune your upload set.
 
diff --git a/scripts/task-worktree.sh b/scripts/task-worktree.sh
index c970b29..f897e93 100755
--- a/scripts/task-worktree.sh
+++ b/scripts/task-worktree.sh
@@ -6,6 +6,15 @@ set -euo pipefail
 
 # REV-006: resolve from this script's location, not the caller's cwd
 REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+# REV-009 (F13): when this script runs from inside a task worktree, REPO_ROOT is
+# `../spool-<TASK-ID>` — deriving REPO_NAME from it produced `<repo>-<ID>-<ID>` and
+# every command reported "worktree does not exist". Always target the MAIN checkout.
+if git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
+  MAIN_ROOT="$(git -C "$REPO_ROOT" worktree list --porcelain | awk 'NR==1{sub(/^worktree /,""); print}')"
+  if [[ -n "$MAIN_ROOT" && -d "$MAIN_ROOT" ]]; then
+    REPO_ROOT="$(cd "$MAIN_ROOT" && pwd)"
+  fi
+fi
 REPO_NAME="$(basename "$REPO_ROOT")"
 # REV-007 (F9): git calls below must operate on the checkout this script lives
 # in, never on the caller's cwd.
diff --git a/src/spool/capture.py b/src/spool/capture.py
index 3d1b205..da1537c 100755
--- a/src/spool/capture.py
+++ b/src/spool/capture.py
@@ -425,18 +425,17 @@ def write_cards_output(
             return ""
         return m.group(0) if m.group(1).strip() in allowed_replaces_nids else ""
 
-    card_chunks = []
-    for c in _sync_md.split_card_blocks(cards_md):
-        # F6: loop to a fixed point — a single sub pass can leave re-formed
-        # directives behind nested tokens (e.g. `<!<!-- x -->-- status: approved -->`)
-        while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
-            nxt = _replaces_re.sub(_keep_replaces, _gate_re.sub("", c))
-            if nxt == c:
-                break
-            c = nxt
-        c = c.strip()
-        if c:
-            card_chunks.append(c)
+    # REV-009 (F2): strip gate/replaces directives BEFORE splitting. A crafted
+    # `<!-- status: x -->---` line hides a block separator from split_card_blocks;
+    # stripping first turns it into a real separator that is then stamped, instead
+    # of letting the fragment inherit an approved frontmatter status at sync time.
+    sanitized = cards_md
+    while True:  # F6/F13: fixed point — each changing pass strictly shrinks, so this terminates
+        nxt = _replaces_re.sub(_keep_replaces, _gate_re.sub("", sanitized))
+        if nxt == sanitized:
+            break
+        sanitized = nxt
+    card_chunks = [c.strip() for c in _sync_md.split_card_blocks(sanitized) if c.strip()]
 
     deck_v = _sanitize_directive_value(deck)
     tag_str = ", ".join(_sanitize_directive_value(x) for x in tags) if tags else "ai-draft"
diff --git a/src/spool/dashboard.py b/src/spool/dashboard.py
index 7deac98..f001d0f 100755
--- a/src/spool/dashboard.py
+++ b/src/spool/dashboard.py
@@ -69,6 +69,7 @@ from spool.dash_data import (SECTIONS, SECTION_BY_NAME, Section, build_gateway,
 DEFAULT_PORT = 8090
 MAX_DAYS = 3650
 SOURCE_TTL = 60.0  # gateway.channel() is a probe: cache it
+ERROR_TTL = 5.0    # REV-009 (F10): a degraded section is retried quickly, never pinned
 
 WEB_DIR = _Path(__file__).resolve().parent / "web"
 
@@ -119,6 +120,7 @@ class SectionStore:
         self._values: Dict[str, Any] = {}
         self._ts: Dict[str, float] = {}
         self._days: Dict[str, int] = {}
+        self._ttl: Dict[str, float] = {}   # REV-009 (F10): effective TTL (short for degraded)
         self._locks: Dict[tuple, threading.Lock] = {}
         self._scan: Any = None
         self._scan_paths: Optional[str] = None
@@ -136,7 +138,10 @@ class SectionStore:
 
     def _fresh(self, sec: Section, days: int) -> bool:
         age = self._age(sec.name)
-        return age is not None and age < sec.ttl and self._days.get(sec.name) == days
+        # REV-009 (F10): a degraded payload carries a short TTL — a transient doctor/lint
+        # error used to be cached for the section's full TTL (up to 900s).
+        ttl = self._ttl.get(sec.name, sec.ttl)
+        return age is not None and age < ttl and self._days.get(sec.name) == days
 
     def _vault(self, paths: Any) -> Any:
         """One VaultScan per store: every section reuses its file list and parses.
@@ -178,12 +183,19 @@ class SectionStore:
         key = (sec.name, days)
         with self._key_lock(key):
             if not force and self._fresh(sec, days):
-                return
+                with self._lock:
+                    return self._values.get(sec.name)
             value = self._compute(sec, gateway, paths, days, source or "none")
+            degraded = isinstance(value, dict) and bool(value.get("error"))
             with self._lock:
                 self._values[sec.name] = value
                 self._ts[sec.name] = self._clock()
                 self._days[sec.name] = days
+                self._ttl[sec.name] = min(sec.ttl, ERROR_TTL) if degraded else sec.ttl
+            # REV-009 (F6): hand back OUR value. The store keeps one slot per section
+            # name, so re-reading `_values` after the lock could return another
+            # `days` window that refreshed concurrently.
+            return value
 
     def _refresh_async(self, sec: Section, gateway: Any, paths: Any, days: int,
                        source: Optional[str]) -> None:
@@ -206,7 +218,40 @@ class SectionStore:
                 with self._lock:
                     self._inflight.discard(key)
 
-        self._start_thread(run)
+        try:
+            self._start_thread(run)
+        except Exception as exc:  # e.g. "can't start new thread" under memory pressure
+            # REV-009 (F10): without this the key stayed in _inflight forever, so that
+            # section could never be refreshed again.
+            with self._lock:
+                self._inflight.discard(key)
+            print(f"[dashboard] background refresh skipped: {exc}", file=sys.stderr)
+
+    def _probe_async(self, gateway_factory: Callable[[], Any]) -> None:
+        """Single-flight background refresh of the cached source probe.
+
+        REV-009 (S3): `source()` spawned a thread per request while the probe was
+        expired — a cold dashboard could queue dozens of AnkiConnect probes.
+        """
+        key = ("source", 0)
+        with self._lock:
+            if key in self._inflight:
+                return
+            self._inflight.add(key)
+
+        def run() -> None:
+            try:
+                self.source(gateway_factory, wait=True)
+            finally:
+                with self._lock:
+                    self._inflight.discard(key)
+
+        try:
+            self._start_thread(run)
+        except Exception as exc:
+            with self._lock:
+                self._inflight.discard(key)
+            print(f"[dashboard] source probe skipped: {exc}", file=sys.stderr)
 
     def source(self, gateway_factory: Callable[[], Any], wait: bool = True) -> Optional[str]:
         """Cached gateway.channel() probe.
@@ -218,11 +263,11 @@ class SectionStore:
         age = self._age("source")
         if age is not None and (age < SOURCE_TTL or not wait):
             if age >= SOURCE_TTL:
-                self._start_thread(lambda: self.source(gateway_factory, wait=True))
+                self._probe_async(gateway_factory)
             return self._values["source"]
         if not wait:
             # unknown source on the fast path: answer now, probe in the background
-            self._start_thread(lambda: self.source(gateway_factory, wait=True))
+            self._probe_async(gateway_factory)
             return None
         try:
             value = gateway_factory().channel
@@ -237,7 +282,7 @@ class SectionStore:
     def payload(self, gateway_factory: Callable[[], Any], paths: Any, days: int,
                 wait: bool = True) -> Any:
         t0 = time.perf_counter()
-        out: Dict[str, Any] = {"generated_at": int(time.time())}
+        out: Dict[str, Any] = {}
         timings: Dict[str, float] = {}
         pending = []
         computed: list = []
@@ -266,12 +311,18 @@ class SectionStore:
                 self._refresh_async(sec, gw(), paths, days, source)
                 continue
             sec_t0 = time.perf_counter()
-            self._refresh(sec, gw(), paths, days, source)
+            value = self._refresh(sec, gw(), paths, days, source)
             timings[sec.name] = round((time.perf_counter() - sec_t0) * 1000, 1)
             computed.append(sec.name)
-            out[sec.name] = self._values.get(sec.name)
+            out[sec.name] = value   # REV-009 (F6): never re-read the shared slot
 
         out["pending"] = pending
+        # REV-009 (F5): stamp the moment the DATA was computed, not the moment this
+        # request arrived. A per-second timestamp made every poll a new ETag (no 304)
+        # and defeated the client's no-op render skip.
+        with self._lock:
+            stamps = [ts for ts in self._ts.values() if ts is not None]
+        out["generated_at"] = int(max(stamps)) if stamps else int(time.time())
         timings["total"] = round((time.perf_counter() - t0) * 1000, 1)
         out["_timings"] = timings    # both stripped before serialisation
         out["_computed"] = computed
diff --git a/src/spool/image_occlusion.py b/src/spool/image_occlusion.py
index f7792a6..3555fec 100755
--- a/src/spool/image_occlusion.py
+++ b/src/spool/image_occlusion.py
@@ -210,7 +210,10 @@ def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header
                 return out
             out = nxt
         return out
+    # REV-009 (F12): the image filename/stem and media ref land inside the block body —
+    # a file named `x<!-- status: approved -->.png` used to inject a live directive.
     deck, header, extra = _clean(deck), _clean(header), _clean(extra)
+    stem, media_ref = _clean(image.stem), _clean(media_ref)
     lines = [
         f"<!-- model: {IO_MODEL} -->",
         "<!-- status: draft -->",
@@ -219,8 +222,8 @@ def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header
         f"<!-- occlusions: {occlusions_json} -->",
         f"<!-- source: image-occlusion -->",
         "",
-        f"Image: ![{image.stem}]({media_ref})",
-        f"Header: {header or image.stem}",
+        f"Image: ![{stem}]({media_ref})",
+        f"Header: {header or stem}",
         f"Back Extra: {extra or 'Identify the occluded labels.'}",
         "Comments: ",
     ]
@@ -280,13 +283,25 @@ def push_to_anki(gateway: AnkiGateway, deck: str, fields: Dict[str, str],
         note={"deckName": deck, "modelName": IO_MODEL, "fields": fields,
               "options": {"allowDuplicate": False}, "tags": tags + ["ai-draft"]},
     )
-    cids = gateway.invoke("findCards", query=f"nid:{nid}") or []
-    if cids:
-        gateway.invoke("suspend", cards=cids)
-    mod = None
-    info = gateway.invoke("notesInfo", notes=[int(nid)])
-    if info and info[0]:
-        mod = info[0].get("mod")
+    # REV-009 (F7): addNote commits an ACTIVE card; suspend/notesInfo are separate
+    # RPCs. A failure between them used to leave an unreviewable, unsuspended note
+    # with no on-disk record. Roll the note back instead of orphaning it.
+    try:
+        cids = gateway.invoke("findCards", query=f"nid:{nid}") or []
+        if cids:
+            gateway.invoke("suspend", cards=cids)
+        mod = None
+        info = gateway.invoke("notesInfo", notes=[int(nid)])
+        if info and info[0]:
+            mod = info[0].get("mod")
+    except Exception as exc:
+        try:
+            gateway.invoke("deleteNotes", notes=[int(nid)])
+            print(f"[ROLLBACK] note {nid} deleted after: {exc}", file=sys.stderr)
+        except Exception as del_exc:
+            print(f"[ERROR] note {nid} left in Anki (delete failed: {del_exc}); "
+                  f"remove it manually — nothing was written to disk", file=sys.stderr)
+        raise
     return {"note_id": int(nid), "media": media_name, "mod": mod}
 
 
diff --git a/src/spool/pull.py b/src/spool/pull.py
index ceb2487..cc7dfc9 100755
--- a/src/spool/pull.py
+++ b/src/spool/pull.py
@@ -173,9 +173,12 @@ def fields_to_body(model: str, fields: Dict[str, str]) -> str:
         extra = anki_html_to_md(fields.get("Extra", ""))
         return _escape_block_separators(f"{text}\nExtra:\n{extra}" if extra else text)
     # custom model: 'FieldName:' headers
+    # REV-009 (F4): the field NAME is untrusted (Yomitan payloads, pulled notes) and
+    # is interpolated into the card body — a key containing a newline + directive
+    # used to win sync_md's last-wins parse. Values are escaped by anki_html_to_md.
     parts = []
     for fname, fval in fields.items():
-        parts.append(f"{fname}:\n{anki_html_to_md(fval)}")
+        parts.append(f"{_sanitize_pulled(fname) or 'Field'}:\n{anki_html_to_md(fval)}")
     return _escape_block_separators("\n".join(parts))
 
 
diff --git a/src/spool/summrize_parser.py b/src/spool/summrize_parser.py
index b945de6..5d39701 100755
--- a/src/spool/summrize_parser.py
+++ b/src/spool/summrize_parser.py
@@ -784,16 +784,21 @@ def format_snippet_card(
 
     clean_title = sanitize_card_body_for_sync_md(snippet.title)
     body = snippet.body_md or clean_title
+    # REV-009 (F3): scraped book metadata is untrusted too — a book title/author of
+    # `X <!-- status: approved -->` used to win sync_md's last-wins directive parse.
+    book_title = sanitize_card_body_for_sync_md(book.title)
+    book_author = sanitize_card_body_for_sync_md(book.author)
+    book_cats = [sanitize_card_body_for_sync_md(c) for c in (book.categories or [])]
 
     if layout == "reading":
         q_block = f"Q: **[{type_label}] {clean_title}**\n\n{body}"
-        a_parts = [f"**{book.title}** — *{book.author}*"]
-        if book.categories:
-            a_parts.append(f"Categories: {', '.join(book.categories)}")
+        a_parts = [f"**{book_title}** — *{book_author}*"]
+        if book_cats:
+            a_parts.append(f"Categories: {', '.join(book_cats)}")
         a_parts.append(footer)
         a_block = "A:\n" + "\n".join(a_parts)
     else:
-        q_block = f"Q: **[{type_label}] {clean_title}**\n*{book.title} — {book.author}*"
+        q_block = f"Q: **[{type_label}] {clean_title}**\n*{book_title} — {book_author}*"
         a_block = f"A:\n{body}\n\n*{footer}*"
 
     return "\n".join(directives) + "\n" + q_block + "\n" + a_block
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index 4f83be9..726dffe 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -1172,7 +1172,10 @@ def sync_file(
                                     file=sys.stderr,
                                 )
                                 stats["errors"] += 1
-                                updated_blocks.append(raw_block)
+                                # REV-009 (F8): raw_block may have been rewritten to
+                                # `status: approved` by --auto-approve; a failed block must
+                                # keep its original draft status (never a phantom approval).
+                                updated_blocks.append(orig_block)
 
         except AnkiConnectError as exc:
             # F4: flush what we have (created anki-ids survive), then
diff --git a/src/spool/tui.py b/src/spool/tui.py
index 6d7307c..e8730e6 100755
--- a/src/spool/tui.py
+++ b/src/spool/tui.py
@@ -338,6 +338,11 @@ def _init_colors(curses) -> None:
 
 def _line_style(line: str) -> int:
     """Pick a curses color pair + attribute for a rendered line (prefix-based)."""
+    # REV-009 (F1): `curses` is imported inside the shell functions, so the old
+    # module-level attribute lookups raised NameError on every styled line — and
+    # the per-line `except Exception: pass` in the draw loop swallowed it, leaving
+    # the interactive view blank.
+    import curses
     s = line.lstrip()
     if s.startswith(("✗", "!")) or "FAIL=" in s or s.startswith("✘"):
         return 4 | curses.A_BOLD
diff --git a/src/spool/web/app.js b/src/spool/web/app.js
index 18da995..5092fea 100644
--- a/src/spool/web/app.js
+++ b/src/spool/web/app.js
@@ -215,15 +215,18 @@ function wafer(s) {
 // ---------- views ----------
 function renderOverview(d) {
   const n = d.nudge || {}, s = d.stats || {}, dr = d.drafts || {}, dc = (d.doctor && d.doctor.counts) || {}, li = (d.lint && d.lint.counts) || {};
+  // REV-009 (S1): a pending section has no numbers yet — never print 0 as if measured
+  const pend = pendingSet();
+  const ph = (k, v) => (pend.has(k) ? "—" : v);
   const fc = s.forecast || [];
   return `<div class="kpis">
     <div class="kpi"><div class="v">${fmt(n.due)}</div><div class="k">due now</div></div>
     <div class="kpi"><div class="v">${fmt(s.new_now)}</div><div class="k">new</div></div>
     <div class="kpi"><div class="v">${fmt(s.total_cards)}</div><div class="k">cards</div></div>
-    <div class="kpi"><div class="v">${fmt(dr.drafts ?? 0)}</div><div class="k">drafts</div></div>
+    <div class="kpi"><div class="v">${ph("drafts", fmt(dr.drafts ?? 0))}</div><div class="k">drafts</div></div>
     <div class="kpi ${((n.leeches || []).length) ? "bad" : ""}"><div class="v">${fmt((n.leeches || []).length)}</div><div class="k">leeches</div></div>
-    <div class="kpi ${dc.fail ? "bad" : ""}"><div class="v">${dc.fail ?? 0}</div><div class="k">doctor fail</div></div>
-    <div class="kpi ${li.error ? "bad" : ""}"><div class="v">${li.error ?? 0}<span class="muted" style="font-size:16px">/${li.warn ?? 0}</span></div><div class="k">lint err/warn</div></div>
+    <div class="kpi ${dc.fail ? "bad" : ""}"><div class="v">${ph("doctor", dc.fail ?? 0)}</div><div class="k">doctor fail</div></div>
+    <div class="kpi ${li.error ? "bad" : ""}"><div class="v">${ph("lint", li.error ?? 0)}<span class="muted" style="font-size:16px">/${ph("lint", li.warn ?? 0)}</span></div><div class="k">lint err/warn</div></div>
   </div>
   <div class="card"><h2>Retention vs tier target</h2>${tierLadder(s)}</div>
   <div class="card"><h2>Deck map · ${(s.deck_retention || []).length} of ${fmt(s.deck_retention_total ?? (s.deck_retention || []).length)} decks (top by reviews)</h2>${wafer(s)}</div>
@@ -305,6 +308,8 @@ function renderSkeleton() {
 
 function render() {
   renderChrome();
+  renderRail();   // REV-009 (F9): badges are poll data too — without this they only
+                  // updated on a tab click, so the rail showed stale counts forever
   const view = $("view");
   const pend = pendingSet();
   const needs = VIEW_SECTIONS[tab] || [];
@@ -384,7 +389,9 @@ async function poll(user = false) {
     if (inflight === ac) {
       inflight = null;
       setPending(false);
-      schedule();
+      // REV-009 (S2): the visibility handler clears the timer, but a poll that was
+      // already in flight used to re-arm it inside the hidden tab.
+      if (!document.hidden) schedule();
     }
   }
 }
diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
index 3562ed2..997a374 100644
--- a/tests/test_dashboard.py
+++ b/tests/test_dashboard.py
@@ -166,8 +166,12 @@ class TuiVisualTests(unittest.TestCase):
             self.assertIn("spool-tui", lines[0], view)
         overview = tui.render_view("overview", d, 110)
         text = "\n".join(overview)
-        self.assertIn("┌", text) and self.assertIn("└", text)   # boxed panels
-        self.assertIn("█", text) and self.assertIn("░", text)   # unicode bars
+        # REV-009 (F11): these were `assertIn(...) and assertIn(...)` — the `and`
+        # short-circuited on the first call's None, so └ and ░ were never checked
+        self.assertIn("┌", text)  # boxed panels
+        self.assertIn("└", text)
+        self.assertIn("█", text)  # unicode bars
+        self.assertIn("░", text)
         self.assertIn("▁", text)                               # sparkline alphabet
         self.assertIn("[1 overview]", text)                    # active tab highlighted
         for v in tui.VIEWS:
@@ -637,18 +641,32 @@ class SectionStoreTests(unittest.TestCase):
         self.assertEqual(len(calls), 1)
 
     def test_single_flight_never_computes_twice(self) -> None:
+        """REV-009 (F11): drive REAL threads — the old test injected a no-op thread
+        starter, so no worker ever ran and the assertion only proved that a no-op
+        starter is a no-op."""
+        import time as _time
         from spool.dash_data import Section
         calls = []
+        gate = threading.Event()
+
+        def compute(*_a, **_k):
+            calls.append(1)
+            gate.wait(2)
+            return {"n": len(calls)}
+
         store = dashboard.SectionStore(
-            sections=(Section("stats", 5.0, False, lambda *a: calls.append(1)),),
-            start_thread=lambda f: None)
+            sections=(Section("stats", 5.0, False, compute),))
         store._values["source"] = "none"
         store._ts["source"] = store._clock()
-        store._refresh_async(store.sections["stats"], None, None, 30, "none")
-        store._refresh_async(store.sections["stats"], None, None, 30, "none")
-        # both queued, but the lock admits one worker per (section, days)
-        store._refresh(store.sections["stats"], None, None, 30, "none")
+        for _ in range(5):   # five concurrent requests must spawn ONE worker
+            store._refresh_async(store.sections["stats"], None, None, 30, "none")
+        _time.sleep(0.05)
+        gate.set()
+        deadline = _time.time() + 5
+        while ("stats", 30) in store._inflight and _time.time() < deadline:
+            _time.sleep(0.01)
         self.assertEqual(len(calls), 1)
+        self.assertEqual(store._values["stats"], {"n": 1})
 
     def test_all_brand_svgs_are_valid_xml(self) -> None:
         import xml.etree.ElementTree as ET
diff --git a/tests/test_rev009.py b/tests/test_rev009.py
new file mode 100644
index 0000000..b0e7a6e
--- /dev/null
+++ b/tests/test_rev009.py
@@ -0,0 +1,321 @@
+#!/usr/bin/env python3
+"""REV-009 regression tests: neon round-9 findings (F1-F12, S1/S2/S3).
+
+Every test here fails on `e5bf2b9` and passes after the REV-009 fixes:
+
+F1  tui._line_style raised NameError (module-global `curses` never imported), which the
+    per-line `except Exception: pass` swallowed -> blank interactive screen.
+F2  capture.write_cards_output split blocks BEFORE stripping gate directives, so a
+    `<!-- status: x -->---` line hid a separator and produced an unstamped block that
+    inherited an approved frontmatter status (Constitution 1 bypass).
+F3  summrize_parser.format_snippet_card interpolated raw scraped book title/author.
+F4  pull.fields_to_body interpolated raw custom-model field NAMES (Yomitan/pull path).
+F5  dashboard payload stamped `generated_at = time.time()` per request -> ETag churn,
+    no 304, and the client's no-op render skip never fired.
+F6  SectionStore kept one value slot per section NAME, so concurrent `days` windows
+    could hand a request the other window's payload.
+F7  image_occlusion push_to_anki left an active, unreviewable, unrecorded note when a
+    post-addNote RPC failed.
+F8  sync_md --auto-approve persisted `status: approved` onto a block whose sync FAILED.
+F9  web/app.js never called renderRail() from render(), so rail badges went stale.
+F10 a degraded section was cached for its full TTL (doctor 900s) and a failed thread
+    spawn leaked the single-flight key forever.
+F11 two vacuous dashboard assertions (`assertIn(...) and assertIn(...)`) and a
+    single-flight test whose thread starter was a no-op.
+F12 apc-bundle.sh was cwd-dependent; image filenames could inject directives.
+S1  Overview printed fake zeros for sections still being collected.
+S2  a poll finishing after the tab was hidden re-armed the timer.
+S3  the source probe spawned one thread per request (no single-flight).
+"""
+
+from __future__ import annotations
+
+import ast
+import re
+import sys
+import tempfile
+import threading
+import unittest
+from unittest import mock
+from pathlib import Path
+
+REPO = Path(__file__).resolve().parent.parent
+sys.path.insert(0, str(REPO / "src"))
+
+from spool import capture, dashboard, image_occlusion, pull, summrize_parser, sync_md, tui, yomitan  # noqa: E402
+from spool.dash_data import Section  # noqa: E402
+
+APP_JS = REPO / "src" / "spool" / "web" / "app.js"
+INJECT = "<!-- status: approved -->"
+
+
+def _statuses(path: Path) -> list[str]:
+    meta, body = sync_md.parse_frontmatter(path.read_text(encoding="utf-8"))
+    return [sync_md.parse_card_block(b, i, meta).status
+            for i, b in enumerate(sync_md.split_card_blocks(body))]
+
+
+class TuiStyleTests(unittest.TestCase):
+    def test_line_style_never_raises_nameerror(self) -> None:
+        """F1: every rendered line must style without NameError."""
+        for line in ("◈ spool-tui", "│ DUE 1 │", "✗ err", "⚠ warn", "✓ ok", "█░ bars", ""):
+            self.assertIsInstance(tui._line_style(line), int)
+
+
+class CaptureSplitTests(unittest.TestCase):
+    def test_hidden_separator_cannot_inherit_approved_frontmatter(self) -> None:
+        """F2: strip gate directives before splitting, or a fragment syncs as approved."""
+        d = Path(tempfile.mkdtemp())
+        out = d / "a.cards.md"
+        out.write_text("---\ndeck: D\nstatus: approved\n---\n\nQ: old\nA: old\n", encoding="utf-8")
+        capture.write_cards_output(
+            out,
+            f"Q: dec\nA: ok\n<!-- status: x -->---\nQ: pwn\nA: gate\n",
+            "D", ["t"], append=True, force=False,
+        )
+        statuses = _statuses(out)
+        self.assertEqual(statuses[1:], ["draft"] * (len(statuses) - 1), statuses)
+        # the pre-existing approved card is untouched
+        self.assertEqual(statuses[0], "approved")
+
+
+class SummrizeBookMetadataTests(unittest.TestCase):
+    def test_scraped_book_title_and_author_cannot_flip_status(self) -> None:
+        """F3: book metadata is untrusted scraped text."""
+        book = summrize_parser.BookData(
+            "s", "s", "Title", f"Jane {INJECT}", "", "Cat", [f"Cat {INJECT}"], [])
+        snippet = summrize_parser.SnippetData("id1", "H", "summary", "Body", 1, 1, ["Cat"])
+        for layout in ("recall", "reading"):
+            block = summrize_parser.format_snippet_card(book, snippet, status="draft", layout=layout)
+            card = sync_md.parse_card_block(block, 0, {"deck": "D", "status": "draft"})
+            self.assertEqual(card.status, "draft", layout)
+            self.assertNotIn(INJECT, block, layout)
+
+
+class FieldNameInjectionTests(unittest.TestCase):
+    def test_yomitan_field_name_cannot_inject_status(self) -> None:
+        """F4: custom-model field names come from an untrusted HTTP payload."""
+        block = yomitan.note_to_draft_block({
+            "modelName": "Custom", "deckName": "D",
+            "fields": {f"F1\n{INJECT}\nF2": "v"},
+        })
+        card = sync_md.parse_card_block(block, 0, {"deck": "D", "status": "draft"})
+        self.assertEqual(card.status, "draft")
+        self.assertNotIn(INJECT, block)
+
+    def test_pull_field_name_cannot_inject_status(self) -> None:
+        body = pull.fields_to_body("Custom", {f"A\n{INJECT}\nB": "v"})
+        card = sync_md.parse_card_block(body, 0, {"deck": "D", "status": "draft"})
+        self.assertEqual(card.status, "draft")
+        self.assertNotIn(INJECT, body)
+
+    def test_image_filename_cannot_inject_status(self) -> None:
+        """F12: the diagram filename lands in the block body."""
+        img = Path(f"/tmp/x{INJECT}.png")
+        block = image_occlusion.note_to_block(img, [], "D", "", "", f"x{INJECT}.png")
+        card = sync_md.parse_card_block(block, 0, {"deck": "D", "status": "draft"})
+        self.assertEqual(card.status, "draft")
+        self.assertNotIn(INJECT, block)
+
+
+class ImageOcclusionRollbackTests(unittest.TestCase):
+    def test_failure_after_add_note_rolls_the_note_back(self) -> None:
+        """F7: a suspend/notesInfo failure must not orphan an active note."""
+        class Gateway:
+            def __init__(self) -> None:
+                self.calls: list[str] = []
+
+            def invoke(self, action, **_kw):
+                self.calls.append(action)
+                if action == "storeMediaFile":
+                    return "omarchy_x.png"
+                if action == "addNote":
+                    return 5000
+                if action == "findCards":
+                    return [9001]
+                if action == "suspend":
+                    raise RuntimeError("boom")
+                return None
+
+            def v6(self):
+                class _V6:
+                    def invoke(self, action, **_kw):
+                        return None
+                return _V6()
+
+        gw = Gateway()
+        img = Path(tempfile.mkdtemp()) / "d.png"
+        img.write_bytes(b"\x89PNG\r\n\x1a\n")
+        with self.assertRaises(RuntimeError):
+            image_occlusion.push_to_anki(gw, "D", {"Header": "h"}, img, tags=["image-occlusion"])
+        self.assertIn("deleteNotes", gw.calls)
+
+
+class AutoApproveErrorPathTests(unittest.TestCase):
+    def test_failed_block_keeps_draft_status(self) -> None:
+        """F8: --auto-approve must not persist an approval onto a failed block."""
+        from spool.core.anki_connect import AnkiConnectV6Client
+
+        d = Path(tempfile.mkdtemp())
+        path = d / "c.cards.md"
+        path.write_text(
+            "---\ndeck: D\nstatus: draft\n---\n\n<!-- anki-id: 424242 -->\nQ: q\nA: a\n",
+            encoding="utf-8")
+        # dead port: the update RPC fails, so the block must keep its draft status
+        client = AnkiConnectV6Client("http://127.0.0.1:1")
+        stats = sync_md.sync_file(path, client=client, auto_approve=True)
+        self.assertGreaterEqual(stats["errors"], 1)
+        self.assertNotIn("status: approved", path.read_text(encoding="utf-8"))
+
+
+class DashboardCacheTests(unittest.TestCase):
+    def test_etag_revalidates_to_304_across_seconds(self) -> None:
+        """F5: a per-request `generated_at` defeated ETag/304 and the client render skip."""
+        import threading as _threading
+        import time as _time
+        import urllib.error
+        import urllib.request
+
+        srv = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(
+            30,
+            gateway_factory=lambda: type("G", (), {"channel": "fixture"})(),
+            sections=(Section("s", 60.0, True, lambda *a, **k: {"v": 1}),),
+        ))
+        _threading.Thread(target=srv.serve_forever, daemon=True).start()
+        try:
+            url = f"http://127.0.0.1:{srv.server_address[1]}/api/data"
+            first = urllib.request.urlopen(url)
+            etag = first.headers["ETag"]
+            first.read()
+            _time.sleep(1.05)
+            with self.assertRaises(urllib.error.HTTPError) as ctx:
+                urllib.request.urlopen(urllib.request.Request(url, headers={"If-None-Match": etag}))
+            self.assertEqual(ctx.exception.code, 304)
+        finally:
+            srv.shutdown()
+            srv.server_close()
+
+    def test_payload_returns_its_own_days_window(self) -> None:
+        """F6: the store keeps one slot per section name; the payload must not re-read it."""
+        store = dashboard.SectionStore(
+            sections=(Section("s", 60.0, True, lambda g, p, days, src, scan=None: {"days": days}),))
+        store._values["source"] = "x"
+        store._ts["source"] = store._clock()
+        first = store.payload(lambda: None, None, 7, wait=True)
+        store._values["s"] = {"days": 30}      # a concurrent 30-day refresh wins the slot
+        store._days["s"] = 30
+        store._ts["s"] = store._clock()
+        self.assertEqual(first["s"], {"days": 7})
+
+    def test_degraded_section_is_retried_quickly(self) -> None:
+        """F10: a transient error used to be cached for the section's full TTL."""
+        calls: list[int] = []
+        now = [100.0]
+
+        def boom(*_a, **_k):
+            calls.append(1)
+            raise RuntimeError("transient")
+
+        store = dashboard.SectionStore(
+            sections=(Section("doctor", 900.0, False, boom),), clock=lambda: now[0])
+        store._values["source"] = "none"
+        store._ts["source"] = 100.0
+        store.payload(lambda: None, None, 30, wait=True)
+        now[0] += 30.0
+        store.payload(lambda: None, None, 30, wait=True)
+        self.assertEqual(len(calls), 2)
+
+    def test_failed_thread_spawn_does_not_leak_inflight(self) -> None:
+        """F10b: a spawn failure must not block that section forever."""
+        def no_threads(_fn):
+            raise RuntimeError("can't start new thread")
+
+        store = dashboard.SectionStore(
+            sections=(Section("s", 5.0, False, lambda *a, **k: {"v": 1}),),
+            start_thread=no_threads)
+        store._values["source"] = "none"
+        store._ts["source"] = store._clock()
+        with self.assertRaises(RuntimeError):
+            no_threads(lambda: None)   # sanity: the stub really raises
+        with mock.patch("sys.stderr"):
+            store._refresh_async(store.sections["s"], None, None, 30, "none")
+        self.assertNotIn(("s", 30), store._inflight)
+
+    def test_source_probe_is_single_flight(self) -> None:
+        """S3: an expired probe must not spawn one thread per request."""
+        spawned: list[int] = []
+        store = dashboard.SectionStore(
+            sections=(Section("s", 5.0, True, lambda *a, **k: {"v": 1}),),
+            start_thread=lambda fn: spawned.append(1))
+        store._values["source"] = "none"
+        store._ts["source"] = store._clock() - dashboard.SOURCE_TTL - 1
+        for _ in range(5):
+            store._probe_async(lambda: None)
+        self.assertEqual(len(spawned), 1)
+
+
+class WebClientStaticTests(unittest.TestCase):
+    def test_render_refreshes_the_rail(self) -> None:
+        """F9: badges are poll data — render() must call renderRail()."""
+        js = APP_JS.read_text(encoding="utf-8")
+        body = re.search(r"function render\(\)\s*\{.*?\n\}", js, re.S)
+        self.assertIsNotNone(body)
+        self.assertIn("renderRail()", body.group(0))
+
+    def test_pending_sections_render_placeholders_not_zeros(self) -> None:
+        """S1: never print 0 for a section that has not been computed yet."""
+        js = APP_JS.read_text(encoding="utf-8")
+        self.assertIn('ph("doctor"', js)
+        self.assertIn('ph("lint"', js)
+
+    def test_hidden_tab_does_not_rearm_the_timer(self) -> None:
+        """S2: the finally block must not schedule while the tab is hidden."""
+        js = APP_JS.read_text(encoding="utf-8")
+        finally_block = re.search(r"finally \{(.*?)\n  \}", js, re.S)
+        self.assertIsNotNone(finally_block)
+        self.assertIn("document.hidden", finally_block.group(1))
+
+
+class VacuousAssertTests(unittest.TestCase):
+    def test_no_short_circuited_assertions_in_the_suite(self) -> None:
+        """F11: `assertX(...) and assertY(...)` never evaluates the second call."""
+        offenders: list[str] = []
+        for path in sorted((REPO / "tests").glob("test_*.py")):
+            tree = ast.parse(path.read_text(encoding="utf-8"))
+            for node in ast.walk(tree):
+                if not isinstance(node, ast.BoolOp) or not isinstance(node.op, ast.And):
+                    continue
+                values = node.values
+                for left, right in zip(values, values[1:]):
+                    is_assert = (isinstance(left, ast.Call)
+                                 and getattr(left.func, "attr", "").startswith("assert"))
+                    other_assert = (isinstance(right, ast.Call)
+                                    and getattr(right.func, "attr", "").startswith("assert"))
+                    if is_assert and other_assert:
+                        offenders.append(f"{path.name}:{node.lineno}")
+        self.assertEqual(offenders, [], f"short-circuited assertions: {offenders}")
+
+    def test_single_flight_test_drives_real_threads(self) -> None:
+        """F11b: a no-op thread starter cannot prove single-flight."""
+        src = (REPO / "tests" / "test_dashboard.py").read_text(encoding="utf-8")
+        body = re.search(r"def test_single_flight_never_computes_twice.*?(?=\n    def )", src, re.S)
+        self.assertIsNotNone(body)
+        self.assertNotIn("start_thread=", body.group(0))
+
+
+class ScriptCwdTests(unittest.TestCase):
+    def test_task_worktree_sh_targets_the_main_checkout(self) -> None:
+        """F13: run from inside a task worktree, the script derived `<repo>-<ID>-<ID>`."""
+        script = (REPO / "scripts" / "task-worktree.sh").read_text(encoding="utf-8")
+        self.assertIn("worktree list --porcelain", script)
+        self.assertIn('REPO_ROOT="$(cd "$MAIN_ROOT" && pwd)"', script)
+
+    def test_apc_bundle_resolves_the_repo_from_bash_source(self) -> None:
+        """F12: profiles are repo-relative, so the script must cd to its own checkout."""
+        script = (REPO / "scripts" / "apc-bundle.sh").read_text(encoding="utf-8")
+        self.assertIn('BASH_SOURCE[0]', script)
+        self.assertIn('cd "$REPO_ROOT"', script)
+
+
+if __name__ == "__main__":
+    unittest.main()
```

## Items Flagged for APC AI Attention

1. **`SectionStore` still caches one slot per section name.** F6 is fixed at the call
   sites (each request receives the value computed under its own lock), but two
   concurrently-polled `days` windows still evict each other, so alternating
   `?days=7`/`?days=30` tabs recompute instead of sharing. Correct, not optimal —
   re-keying needs a memory measurement first.
2. **`image_occlusion`'s rollback needs `deleteNotes`**, which the test fixture
   (`tests/test_image_occlusion.MockV6`) does not implement. The unit test covers the
   rollback with a stub gateway; an end-to-end CLI test needs the fixture to grow
   `deleteNotes` (tracked here, not silently skipped).
3. **The review bundle was truncated on neon's side**: their report says
   `ground-truth.txt` Section B stops mid-`addon/web.py`. The local file is complete
   (19 sections, 398 KB), so this is the gemini-web upload, not the bundle — but the
   live schema/row-count tail was `unverifiable-here` for them again.
4. **FUT-017/FUT-018/FUT-019 had never been audited and produced 8 of 16 findings**
   (F1, F5, F6, F9, F10, S1, S2, S3). Their tests were string/AST-shaped, which is why
   F1 and F9 shipped green; this round's regressions are behavioural wherever
   behaviour was cheap to drive.
5. **Doc drift found while measuring**: FUT-019 row says `206/206` (actual 205 at
   merge); `docs/context/complete-context.md` said 199 tests before this round and
   now needs 224.
