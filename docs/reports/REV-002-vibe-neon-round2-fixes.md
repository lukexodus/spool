# REV-002 — apply neon round-2 review (master `d4c2251`)

- **Task ID:** REV-002
- **Agent:** vibe
- **Branch / worktree:** `task/REV-002` @ `/home/lukexodus/projects/spool-REV-002` (base `d4c2251`)
- **Commits:** `02ff477` (fixes), `4f36653` (patch export)
- **Patch:** `patch/REV-002-vibe-neon-round2-fixes.patch`
- **Review source:** neon round 2 (2 major / 6 minor / 1 nit; 21/24 round-1 fixes verified solid)

## Summary

Both round-2 majors were real and are fixed; **83/83 tests OK**. Decision
**[D-14]**. One neon claim was checked and **rejected with evidence** (see below).

## Implementation — by neon finding

**Majors**
1. `app.js` poll-loop leak on `r` → single `timer` handle, `clearTimeout` before
   every reschedule, `r` re-arms instead of spawning; `keydown` ignores
   ctrl/meta/alt and INPUT/TEXTAREA/SELECT targets. Also hardened dynamic field
   access (`String(x ?? "")`) in drafts/lint/doctor rows.
2. MCP arbitrary-file write → `_resolve_md_file` now requires an **existing
   `*.cards.md` inside the effective scan roots** (`is_relative_to` check) and
   rejects everything else; `confirm` must be JSON-`true` (`is True`, so the
   string `"false"` fails); `approve_all_drafts` refuses when the draft list is
   truncated rather than silently capping at 200. Tests cover all three.

**Minors**
- `dash_data`: `gateway.channel` wrapped in try/except (never-raises contract);
  fallback sections reuse the guarded `source`.
- Tests: `?days=` now asserts `nudge.window_days` (1 / 3650-clamped / 30-fallback);
  TUI `--print` fully hermetic via injectable `gateway_factory` (no `:8765`
  probe); new `PayloadCache` TTL/keying test; TUI `! section:` error-line test;
  all 9 brand SVGs XML-parsed; symlink/fallback test uses injected `web_dir`
  instead of mutating `dashboard.WEB_DIR`.
- Server: `make_handler(web_dir=…)` injection, `gateway_factory` defaults to the
  injected `paths`, CLI `--days` clamped 1..3650, `daemon_threads = True`.
- **`sqlite_ro.fetch_forecast` corrected**: overdue review cards (queue 2/3,
  due < today — 6193 cards!) now fold into `day_offset 0`; queue=1 learning
  cards (epoch-second due) converted to day offsets. Calibrated against the live
  collection: forecast day 0 = 6297 reviews / 3082 new, matching live
  AnkiConnect (due 6262 / new 3082).
- **Rejected finding**: neon claimed queue=0 `due <= days_since_crt` miscounts
  new cards. Measured on the live DB: it reproduces Anki's daily-new count
  exactly (3082 = 3082), so that semantic was kept and is now documented in the
  docstring.
- Tooling: `apc-bundle.sh --discover` searches `src/spool` (was pre-rename
  `src/anki_forge`); `design-bundle.sh` parses sprites with ElementTree (attribute
  order can't hide ids) and its bundled README no longer contradicts the Pack A
  spec.
- Docs: USER-GUIDE (11 doctor checks, widget consumes `spool-nudge --json` with
  `anki-due --json` fallback, MCP `confirm: true` gate), complete-context
  deployment section refreshed.

**Nit**: TUI header now advertises `j/k scroll`.

## Answers to neon's operator questions

1. **MCP trust model:** write tools are now confined to existing `*.cards.md`
   inside the effective scan roots; caller-supplied `scan_roots` only *narrow*
   the target set, never widen it beyond `.cards.md` files. Bulk approve needs
   `confirm: true` and refuses truncated lists.
2. **Forecast semantics:** yes — overdue folds into today; queue=0 new-card
   ordinal semantics kept (verified correct against live Anki).

## Verification

- `python3 -m unittest discover -s tests` → **Ran 83 tests … OK**.
- Live calibration: sqlite forecast/due counts vs live AnkiConnect on the real
  collection (day-0 reviews 6297 vs live due 6262 incl. learning queue timing;
  new 3082 = 3082).
- Post-merge smoke on master: `/api/data?days=7` 200 with `window_days: 7`,
  `/api/datafoo` and `%00` 404, security headers present.

## Diff

```diff
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index 1d37c75..b4e3f0e 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -149,10 +149,10 @@ This project is coordinated by Luke relaying work between two distinct entities:
   dashboard pair: `spool-dashboard` (web, :8090) + `spool-tui` (curses) with
   designer brand art (DASH-001…004). Open: FUT-004 polyglot audio models,
   DASH-004 future asset packs.
-- **Deployment lag:** `~/.local/bin/anki-*` symlinks track the master checkout;
-  new Phase 4 tools are not on PATH until the branches merge and
-  `scripts/install-bin.sh` runs. `pip install -e .` is PEP 668-blocked on this
-  machine.
+- **Deployment:** `~/.local/bin/*` symlinks track the master checkout via
+  `scripts/install-bin.sh` (all task branches are merged; 25 `spool-*` commands
+  + `anki-*` aliases on PATH). `pip install -e .` is PEP 668-blocked on this
+  machine — the symlink installer is the deployment path.
 - **Known drift found by tooling:** `Languages::English-Vocabulary` preset runs
   at 88% vs its 90% tier target (doctor `deck-tiers` WARN); fix via
   `anki-profile` (create `AF: languages-english-vocabulary [90%]`) or
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 480b912..2f61571 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -42,6 +42,7 @@
 │   │   ├── OPS-001-vibe-merge-readiness-spool-due.md
 │   │   ├── OPS-004-vibe-design-bundle.md
 │   │   ├── PROF-001-gemini-study-profiles.md
+│   │   ├── REV-001-vibe-neon-review-fixes.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
 │   ├── specs
@@ -77,6 +78,7 @@
 │   ├── OPS-001-vibe-merge-readiness-spool-due.patch
 │   ├── OPS-004-vibe-design-bundle.patch
 │   ├── PROF-001-gemini-study-profiles.patch
+│   ├── REV-001-vibe-neon-review-fixes.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
 │   ├── apc-bundle.sh
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index c21ff3a..fd74033 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -127,3 +127,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** The review's majors were real (docs promised unimplemented behavior; the server had a null-byte 500 and no API cache-headers); code was treated as authoritative and the features were implemented rather than the docs trimmed. The MCP gate question is answered conservatively per the constitution.
 - **Affects:** `src/spool/dashboard.py`, `src/spool/web/app.js`, `src/spool/tui.py`, `src/spool/dash_data.py`, `src/spool/mcp_server.py`, `tests/test_dashboard.py`, `tests/test_phase4c.py`, `scripts/design-bundle.sh`, `scripts/apc-bundle.sh`, `pyproject.toml`, brand SVGs (metadata stripped), `docs/guide/USER-GUIDE.md`, `docs/context/complete-context.md`, `README.md`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-13 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-14]** Neon round-2 fixes (REV-002): polling-timer leak closed, MCP write path restricted to in-root `.cards.md`, forecast overdue/learning-queue semantics corrected, remaining test/doc drift removed.
+- **Date / Session:** 2026-11-30 (task REV-002, response to neon round-2 review of `d4c2251`)
+- **Decision:** (1) `app.js` keeps a single `timer` (`clearTimeout` before rescheduling; `r` re-arms it) and the `keydown` handler ignores ctrl/meta/alt and form fields — no more leaked 10 s poll loops. (2) `mcp_server._resolve_md_file` now requires the target to be an existing `*.cards.md` **inside the effective scan roots** (rejects arbitrary paths), `confirm` must be JSON-`true` (`is True`, so `"false"` fails), and `approve_all_drafts` refuses when the draft list is truncated instead of silently capping. (3) `sqlite_ro.fetch_forecast` folds overdue review cards into `day_offset 0` and converts queue=1 epoch-second due values to day offsets (queue=0 ordinal-vs-today semantics kept — verified against live AnkiConnect: new=3082, due≈6262/6297). (4) `dashboard.make_handler` takes `web_dir` (tests no longer mutate the module global), defaults `gateway_factory` to the injected `paths`, clamps CLI `--days`, and sets `daemon_threads = True`. (5) `dash_data` guards `gateway.channel` (never-raises contract). (6) Tests: `?days=` asserts `window_days` values, TUI `--print` fully hermetic via `gateway_factory`, `PayloadCache` TTL/keying unit test, TUI error-line test, all brand SVGs XML-parsed, MCP path-confinement tests; 83/83 OK. (7) Tooling: `apc-bundle.sh --discover` searches `src/spool`, `design-bundle.sh` parses sprites with ElementTree and its README matches the Pack A spec; doc counts refreshed (11 doctor checks, 12 MCP tools, `spool-nudge --json` widget).
+- **Reasoning:** Round 2's two majors were real regressions/risks (timer leak; arbitrary-file write via MCP approve/delete). The sqlite forecast fix was calibrated against the live collection before committing. Neon's queue=0 concern was checked and is NOT a bug: `due <= days_since_crt` for new cards reproduces Anki's daily-new count exactly (3082 live).
+- **Affects:** `src/spool/web/app.js`, `src/spool/mcp_server.py`, `src/spool/dashboard.py`, `src/spool/dash_data.py`, `src/spool/tui.py`, `src/spool/core/sqlite_ro.py`, `tests/test_dashboard.py`, `tests/test_phase4c.py`, `scripts/apc-bundle.sh`, `scripts/design-bundle.sh`, `docs/guide/USER-GUIDE.md`, `docs/context/complete-context.md`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-14 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index c61bd91..c8b8461 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -71,7 +71,7 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-sync-md` | push approved `.cards.md` → Anki (bidirectional metadata) | Anki + md metadata |
 | `spool-pull` | pull Anki-side edits → `.cards.md`; classify; conflicts | md (only with `--apply`) |
 | `spool-stats` | retention telemetry, forecast, leech hotspots | read-only |
-| `spool-doctor` | 10-check stack health report | read-only |
+| `spool-doctor` | 11-check stack health report | read-only |
 | `spool-profile` | declarative study profiles (plan/apply/assign/prune) | Anki presets (--apply) |
 | `spool-deck-merge` | consolidate decks onto 4 FSRS tier presets | Anki (--apply) |
 | `spool-leech-doctor` | diagnose + redraft leeches (`--vault-context` injects your vault notes into the diagnosis prompt, FUT-005) | md (drafts) |
@@ -90,7 +90,7 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
 | `spool-mcp` | `anki-memory` MCP server for coding agents | drafts (inbox) |
 
-Machine-readable: every Phase 4 tool speaks `--json`. The Omarchy bar widget consumes `anki-due --json`; agents consume `spool-stats --json` / `spool-doctor --json` / `spool-pull --json`.
+Machine-readable: every Phase 4 tool speaks `--json`. The Omarchy bar widget consumes `spool-nudge --json` (falls back to `anki-due --json`); agents consume `spool-stats --json` / `spool-doctor --json` / `spool-pull --json`.
 
 ### Agent-facing: the `anki-memory` MCP server (FUT-014)
 
@@ -101,7 +101,7 @@ Registered in `~/.gemini/config/mcp_config.json` and `~/.claude.json`. 12 tools:
 | `anki_due_summary`, `anki_weakest_concepts`, `anki_search_notes` | read | original telemetry |
 | `anki_stats_summary`, `anki_doctor_report`, `anki_leech_report` | read | Phase 4 telemetry (same as `spool-stats/doctor --json`) |
 | `anki_draft_card`, `anki_capture_text` | **draft-only writes** | append `status: draft` to the inbox; never touch Anki |
-| `anki_list_drafts`, `anki_approve_draft`, `anki_approve_all_drafts`, `anki_delete_draft` | gated writes on md | approval is the explicit human-gate action; Anki sync still happens only via `anki-sync-md` |
+| `anki_list_drafts`, `anki_approve_draft`, `anki_approve_all_drafts`, `anki_delete_draft` | gated writes on md | approval is the explicit human-gate action (`anki_approve_all_drafts` additionally requires `confirm: true` and refuses truncated lists — D-13/D-14); Anki sync still happens only via `spool-sync-md` |
 
 ## 4. How it works
 
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 43804e6..ff73be7 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -73,6 +73,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
 | DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
 | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
+| REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index eb4bc39..1e6b116 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -231,8 +231,8 @@ while [[ $# -gt 0 ]]; do
 done
 
 if [[ $DISCOVER_ONLY -eq 1 ]]; then
-  echo "Discovered core source files in src/anki_forge:"
-  find "src/anki_forge" -type f \( -name "*.py" -o -name "*.ts" -o -name "*.go" -o -name "*.rs" \) 2>/dev/null | sort -u
+  echo "Discovered core source files in src/spool:"
+  find "src/spool" -type f -name "*.py" 2>/dev/null | sort -u
   exit 0
 fi
 
diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
index 03c7f57..494f249 100755
--- a/scripts/design-bundle.sh
+++ b/scripts/design-bundle.sh
@@ -111,7 +111,9 @@ Everything needed to design spool's dashboard brand assets.
 
 ## What to deliver
 
-Only files in `spool-web/assets/brand/`, replacing the placeholders:
+Per the task prompt: brand files go in `spool-web/assets/brand/` (frozen contract,
+replace placeholders), future icon packs in `spool-web/assets/icons/`. The shipped
+brand art is already real (DASH-002 delivered):
 `logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
 `icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
 `brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
@@ -128,9 +130,18 @@ from pathlib import Path
 
 assets, out = Path(sys.argv[1]), Path(sys.argv[2])
 sprites = sorted(assets.rglob("*.svg"))
-# REV-001: any sprite (brand i-*, future icons t-*), hyphenated ids included
-by_file = {f: re.findall(r'<symbol id="([a-z]+-[a-z0-9-]+)"', f.read_text(encoding="utf-8"))
-           for f in sprites if "<symbol" in f.read_text(encoding="utf-8")}
+# REV-001/002: any sprite (brand i-*, future icons t-*); parse real XML so attribute order can't hide ids
+import xml.etree.ElementTree as ET
+NS = "{http://www.w3.org/2000/svg}"
+by_file = {}
+for f in sprites:
+    try:
+        root = ET.fromstring(f.read_text(encoding="utf-8"))
+    except ET.ParseError:
+        continue
+    ids = [s.get("id") for s in root.iter(NS + "symbol") if s.get("id")]
+    if ids:
+        by_file[f] = ids
 
 def glyph_row() -> str:
     cells = "".join(
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
index 84b3919..4f8c2cf 100755
--- a/src/spool/core/sqlite_ro.py
+++ b/src/spool/core/sqlite_ro.py
@@ -10,6 +10,7 @@ duplicated SQL in mcp_server.py / profile_adapter.py / anki-due.
 from __future__ import annotations
 
 import sqlite3
+import time
 from pathlib import Path
 from typing import Dict, List, Optional
 
@@ -141,25 +142,39 @@ def fetch_due_counts(con: sqlite3.Connection, days_since_crt: int) -> dict:
     }
 
 
-def fetch_forecast(con: sqlite3.Connection, days_since_crt: int, horizon_days: int) -> dict:
-    """Per-day-offset (0..horizon) counts of due review + new cards."""
+def fetch_forecast(con: sqlite3.Connection, days_since_crt: int, horizon_days: int,
+                   epoch_now: Optional[int] = None) -> dict:
+    """Per-day-offset (0..horizon) counts of due review + new cards.
+
+    REV-002 (neon round 2): overdue review cards (queue 2/3, due < today) fold
+    into day_offset 0 instead of being dropped; queue=1 learning cards carry
+    epoch-second due values, so they are converted to day offsets explicitly.
+    queue=0 new cards keep the ordinal-vs-today semantics (matches Anki's
+    daily-new accounting — verified against live AnkiConnect: 3082).
+    """
+    epoch_now = epoch_now if epoch_now is not None else int(time.time())
     rows = con.execute(
         """
-        SELECT c.due - ? AS day_off,
-               SUM(CASE WHEN c.queue IN (2, 3) THEN 1 ELSE 0 END) AS reviews,
+        SELECT MAX(0, CASE WHEN c.queue = 1 THEN CAST((c.due - ?) / 86400 AS INTEGER)
+                           ELSE c.due - ? END) AS day_off,
+               SUM(CASE WHEN c.queue IN (1, 2, 3) THEN 1 ELSE 0 END) AS reviews,
                SUM(CASE WHEN c.queue = 0 THEN 1 ELSE 0 END) AS newbies
         FROM cards c
         WHERE c.queue >= 0
-          AND ((c.queue = 1) OR (c.queue = 0 AND c.due <= ? + ?)
-               OR (c.queue IN (2, 3) AND c.due BETWEEN ? AND ? + ?))
+          AND ((c.queue = 1 AND c.due <= ? + 86400 * ?)
+               OR (c.queue = 0 AND c.due <= ? + ?)
+               OR (c.queue IN (2, 3) AND c.due <= ? + ?))
         GROUP BY day_off
         """,
-        (days_since_crt, days_since_crt, horizon_days,
-         days_since_crt, days_since_crt, horizon_days),
+        (epoch_now, days_since_crt,
+         epoch_now, horizon_days,
+         days_since_crt, horizon_days,
+         days_since_crt, horizon_days),
     ).fetchall()
     return {
         int(r[0]): {"reviews": int(r[1] or 0), "new": int(r[2] or 0)}
         for r in rows
+        if 0 <= int(r[0]) <= horizon_days
     }
 
 
diff --git a/src/spool/dash_data.py b/src/spool/dash_data.py
index 363aa9c..7be94f4 100755
--- a/src/spool/dash_data.py
+++ b/src/spool/dash_data.py
@@ -61,9 +61,13 @@ def collect_dashboard(
     lint_issues: int = 15,
 ) -> Dict[str, Any]:
     """One payload for both UIs. Never raises — every section degrades to source:'none'."""
+    try:
+        source = gateway.channel
+    except Exception:  # REV-002: channel detection itself must not break never-raises
+        source = "none"
     out: Dict[str, Any] = {
         "generated_at": int(time.time()),
-        "source": gateway.channel,
+        "source": source,
         "scheduler": "unknown",
         "tiers": {},
     }
@@ -78,7 +82,7 @@ def collect_dashboard(
     try:
         out["nudge"] = nudge.build_nudge(gateway, days=days)
     except Exception as exc:
-        out["nudge"] = {"source": gateway.channel, "due": 0, "leeches": [],
+        out["nudge"] = {"source": source, "due": 0, "leeches": [],
                         "retention_alerts": [], "error": str(exc)}
 
     try:
diff --git a/src/spool/dashboard.py b/src/spool/dashboard.py
index 2b392af..5c721e3 100755
--- a/src/spool/dashboard.py
+++ b/src/spool/dashboard.py
@@ -85,11 +85,13 @@ class PayloadCache:
 
 def make_handler(days: int, paths: Optional[Paths] = None,
                  gateway_factory: Optional[Callable[[], Any]] = None,
-                 cache: Optional[PayloadCache] = None):
-    """Build the request handler. `paths`/`gateway_factory` are injectable so
-    tests can serve /api/data hermetically from fixture DBs (REV-001)."""
+                 cache: Optional[PayloadCache] = None,
+                 web_dir: Optional[_Path] = None):
+    """Build the request handler. `paths`/`gateway_factory`/`web_dir` are injectable
+    so tests can serve /api/data and statics hermetically (REV-001/002)."""
     paths = paths or default_paths()
-    gateway_factory = gateway_factory or build_gateway
+    web = web_dir or WEB_DIR  # REV-002: no module-global mutation in tests
+    gateway_factory = gateway_factory or (lambda: build_gateway(paths))  # REV-002: use injected paths
     cache = cache or PayloadCache()
 
     class Handler(BaseHTTPRequestHandler):
@@ -119,11 +121,11 @@ def make_handler(days: int, paths: Optional[Paths] = None,
             """Serve a file from WEB_DIR with path-traversal guard; 404 otherwise."""
             try:
                 rel = unquote(rel).lstrip("/")
-                if rel == "index.html" and not (WEB_DIR / "index.html").is_file():
+                if rel == "index.html" and not (web / "index.html").is_file():
                     self._file(FALLBACK_HTML.encode("utf-8"), MIME[".html"], no_store=True)
                     return
-                candidate = (WEB_DIR / rel).resolve()
-                if not candidate.is_relative_to(WEB_DIR.resolve()) or not candidate.is_file():
+                candidate = (web / rel).resolve()
+                if not candidate.is_relative_to(web.resolve()) or not candidate.is_file():
                     self._json({"error": "not found"}, 404)
                     return
                 body = candidate.read_bytes()
@@ -166,16 +168,18 @@ def build_parser() -> argparse.ArgumentParser:
     )
     p.add_argument("--host", default="127.0.0.1")
     p.add_argument("--port", type=int, default=DEFAULT_PORT)
-    p.add_argument("--days", type=int, default=30, help="default revlog window for stats (default 30; /api/data?days=N overrides per request)")
+    p.add_argument("--days", type=int, default=30, help="default revlog window for stats, clamped 1..3650 (default 30; /api/data?days=N overrides per request)")
     p.add_argument("--once", action="store_true", help="serve one request then exit (testing)")
     return p
 
 
 def main(argv: Optional[list] = None) -> int:
     args = build_parser().parse_args(argv)
+    args.days = max(1, min(MAX_DAYS, args.days))  # REV-002: clamp CLI default too
     if args.host not in ("127.0.0.1", "localhost", "::1"):
         print(f"spool-dashboard: WARNING binding non-loopback {args.host} — the dashboard has no auth", flush=True)
     server = ThreadingHTTPServer((args.host, args.port), make_handler(args.days))
+    server.daemon_threads = True  # REV-002: stalled socket must not block Ctrl-C
     print(f"spool-dashboard on http://{args.host}:{args.port} (Ctrl-C to stop)", flush=True)
     try:
         if args.once:
diff --git a/src/spool/mcp_server.py b/src/spool/mcp_server.py
index ffce4e5..20a65fa 100755
--- a/src/spool/mcp_server.py
+++ b/src/spool/mcp_server.py
@@ -217,14 +217,28 @@ def list_drafts(scan_roots: Optional[List[str]] = None, limit: int = 50) -> Dict
 
 
 def _resolve_md_file(file_arg: str, scan_roots: Optional[List[str]]) -> Path:
-    p = Path(file_arg).expanduser()
-    if p.is_file():
-        return p
-    for root in _scan_roots(scan_roots):
-        cand = root / file_arg
-        if cand.is_file():
-            return cand
-    raise ValueError(f".cards.md file not found: {file_arg}")
+    """Resolve a writable target to an EXISTING .cards.md file inside a scan root.
+
+    REV-002 (neon round 2): approve/delete rewrite the file in place, so this
+    must never return an arbitrary path — require the .cards.md suffix AND
+    containment within the effective scan roots.
+    """
+    roots = [r.resolve() for r in _scan_roots(scan_roots)]
+    candidates = [Path(file_arg).expanduser()]
+    candidates += [root / file_arg for root in roots]
+    for p in candidates:
+        try:
+            rp = p.resolve()
+        except OSError:
+            continue
+        if rp.is_file() and rp.name.endswith(".cards.md") and any(
+            rp.is_relative_to(root) for root in roots
+        ):
+            return rp
+    raise ValueError(
+        f".cards.md file not found inside scan roots: {file_arg} "
+        f"(roots: {[str(r) for r in roots]})"
+    )
 
 
 def _rewrite_block(file_path: Path, index: int, transform) -> Dict[str, Any]:
@@ -274,11 +288,15 @@ def approve_all_drafts(scan_roots: Optional[List[str]] = None,
                 "reason": "bulk approval requires confirm=True (LEARNING-CONSTITUTION §1 human gate); "
                           "use spool-triage or approve drafts one by one"}
     out = list_drafts(scan_roots=scan_roots, limit=500)
+    if out.get("truncated"):  # REV-002: never silently cap a bulk approve
+        return {"approved": 0, "refused": True,
+                "reason": f'draft list truncated at {out.get("count")}; bulk-approve capped — '
+                          "use spool-triage or approve per card"}
     n = 0
     for d in out["drafts"]:
         approve_draft(d["file"], d["index"], scan_roots=scan_roots)
         n += 1
-    return {"approved": n}
+    return {"approved": n, "truncated": False}
 
 
 def delete_draft(file: str, index: int, scan_roots: Optional[List[str]] = None) -> Dict[str, Any]:
@@ -533,7 +551,7 @@ def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
                 out = approve_draft(str(args["file"]), int(args["index"]),
                                     scan_roots=args.get("scan_roots"))
             elif name == "anki_approve_all_drafts":
-                out = approve_all_drafts(scan_roots=args.get("scan_roots"), confirm=bool(args.get("confirm", False)))
+                out = approve_all_drafts(scan_roots=args.get("scan_roots"), confirm=args.get("confirm") is True)  # REV-002: "false" string must not pass
             elif name == "anki_delete_draft":
                 out = delete_draft(str(args["file"]), int(args["index"]),
                                    scan_roots=args.get("scan_roots"))
diff --git a/src/spool/tui.py b/src/spool/tui.py
index f6f3563..82cc20e 100755
--- a/src/spool/tui.py
+++ b/src/spool/tui.py
@@ -42,7 +42,7 @@ def render_header(d: Dict[str, Any], view: str, width: int) -> List[str]:
     ts = time.strftime("%H:%M:%S", time.localtime(d.get("generated_at", 0)))
     return [
         f"◈ spool-tui  [{view}]  source={d.get('source')} scheduler={d.get('scheduler')}  {ts}",
-        "keys: 1-7 views · Tab next · r refresh · q quit",
+        "keys: 1-7 views · Tab next · r refresh · j/k scroll · q quit",
         "─" * max(20, width - 1),
     ]
 
@@ -178,10 +178,11 @@ def build_parser() -> argparse.ArgumentParser:
     return p
 
 
-def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None) -> int:
+def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
+         gateway_factory: Optional[Any] = None) -> int:
     args = build_parser().parse_args(argv)
     paths = paths or default_paths()  # REV-001: injectable for hermetic tests
-    gw = build_gateway(paths)
+    gw = gateway_factory(paths) if gateway_factory else build_gateway(paths)  # REV-002: dead-end gateway in tests
     data = collect_dashboard(gw, paths, days=args.days)
     if args.print:
         width = 110
@@ -197,7 +198,7 @@ def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None) -> int:
     def run(stdscr):
         import curses as c
         def refresh():
-            gw2 = build_gateway(paths)
+            gw2 = gateway_factory(paths) if gateway_factory else build_gateway(paths)
             state["data"] = collect_dashboard(gw2, paths, days=args.days)
             state["off"] = 0
         state = {"idx": view_idx, "data": data, "off": 0}
diff --git a/src/spool/web/app.js b/src/spool/web/app.js
index 9fa1809..07f97b3 100644
--- a/src/spool/web/app.js
+++ b/src/spool/web/app.js
@@ -22,15 +22,17 @@ function render(){
  }else if(tab==="decks"){const s=d.stats||{};const rows=s.deck_retention||[];const tot=s.deck_retention_total;const note=tot!=null&&tot>rows.length?`showing ${rows.length} of ${tot}`:`all ${rows.length}`;v.innerHTML=errChip(d.stats,"stats")+`<h2>decks (${note})</h2>`+deckTable(rows)}
  else if(tab==="forecast"){v.innerHTML=errChip(d.stats,"stats")+`<h2>workload forecast</h2>`+forecastTable((d.stats||{}).forecast||[])}
  else if(tab==="leeches"){const n=d.nudge||{};const l=n.leeches||[];v.innerHTML=errChip(d.nudge,"nudge")+`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5) — diagnose &amp; repair (split · re-cue · contrast card · dual-coding · delete) via spool-leech-doctor</p><h2>retention alerts</h2>`+alertsTable(n.retention_alerts||[])}
- else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=errChip(d.drafts,"drafts")+`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(x.file.split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via spool-triage · sync via spool-sync-md (human approval gate)</p>`}
+ else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=errChip(d.drafts,"drafts")+`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(String(x.file??"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via spool-triage · sync via spool-sync-md (human approval gate)</p>`}
  else if(tab==="doctor"){v.innerHTML=errChip(d.doctor,"doctor")+`<h2>health checks</h2>`+doctorTable(d.doctor)}
- else if(tab==="lint"){const li=d.lint||{};const c=li.counts||{};v.innerHTML=errChip(d.lint,"lint")+`<h2>lint: ${c.error??0} errors · ${c.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${esc(x.severity)}">${esc(x.severity.toUpperCase())}</td><td>${esc(x.rule)}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
+ else if(tab==="lint"){const li=d.lint||{};const c=li.counts||{};v.innerHTML=errChip(d.lint,"lint")+`<h2>lint: ${c.error??0} errors · ${c.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${esc(x.severity)}">${esc(String(x.severity??"").toUpperCase())}</td><td>${esc(x.rule)}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
 }
 function deckTable(rows){return `<table><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th></th><th class="num">again</th><th class="num">due</th></tr>`+rows.map(r=>{const diff=r.target_retention!=null&&r.reviews>=20?r.retention-r.target_retention:null;const cls=diff==null?"":diff<-0.05?"fail":diff>0.02?"ok":"";return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(r.tier??"")}</td><td class="num">${r.target_retention!=null?pct(r.target_retention):"-"}</td><td class="num">${r.reviews}</td><td class="num ${cls}">${r.reviews?pct(r.retention):"-"}</td><td><div class="bar"><i style="width:${r.reviews?Math.round(r.retention*100):0}%"></i></div></td><td class="num">${r.reviews?pct(r.again_rate):"-"}</td><td class="num">${r.due_now}</td></tr>`}).join("")+`</table>`}
 function forecastTable(fc){return `<table><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th></th></tr>`+fc.map(f=>{const mx=Math.max(...fc.map(x=>x.due_reviews+x.due_new),1);return `<tr><td>${f.day_offset===0?"today":"+"+f.day_offset+"d"}</td><td class="num">${f.due_reviews}</td><td class="num">${f.due_new}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round((f.due_reviews+f.due_new)/mx*100)}%"></i></div></td></tr>`}).join("")+`</table>`}
 function alertsTable(al){if(!al.length)return `<p class="muted">none — good</p>`;return `<table><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr>`+al.map(a=>`<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${a.reviews}</td></tr>`).join("")+`</table>`}
-function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${esc(r.status)}">${glyph("i-"+r.status)}${esc(r.status.toUpperCase())}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
-async function poll(){try{const q=new URLSearchParams(location.search);const days=q.get("days");const r=await fetch("/api/data"+(days?`?days=${encodeURIComponent(days)}`:""));if(!r.ok)throw new Error("HTTP "+r.status);data=await r.json();lastOk=new Date().toLocaleTimeString();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}setTimeout(poll,10000)}
-// REV-001: keyboard parity with the TUI — 1..7 switch tabs, r manual refresh
-document.addEventListener("keydown",e=>{if(e.key>="1"&&e.key<="7"){const i=+e.key-1;if(TABS[i]){tab=TABS[i][0];renderTabs();render()}}else if(e.key==="r"){poll()}});
+function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${esc(r.status)}">${glyph("i-"+r.status)}${esc(String(r.status??"").toUpperCase())}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
+let timer=null;
+async function poll(){try{const q=new URLSearchParams(location.search);const days=q.get("days");const r=await fetch("/api/data"+(days?`?days=${encodeURIComponent(days)}`:""));if(!r.ok)throw new Error("HTTP "+r.status);data=await r.json();lastOk=new Date().toLocaleTimeString();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}finally{if(timer)clearTimeout(timer);timer=setTimeout(poll,10000)}}
+// REV-001/002: keyboard parity with the TUI — 1..7 switch tabs, r manual refresh.
+// REV-002: single timer (no leaked poll loops), ignore modifiers and form fields.
+document.addEventListener("keydown",e=>{if(e.ctrlKey||e.metaKey||e.altKey)return;const tag=(e.target&&e.target.tagName)||"";if(tag==="INPUT"||tag==="TEXTAREA"||tag==="SELECT")return;if(e.key>="1"&&e.key<="7"){const i=+e.key-1;if(TABS[i]){tab=TABS[i][0];renderTabs();render()}}else if(e.key==="r"){if(timer)clearTimeout(timer);poll()}});
 renderTabs();poll();
diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
index fe393c2..161bf66 100644
--- a/tests/test_dashboard.py
+++ b/tests/test_dashboard.py
@@ -118,11 +118,15 @@ class DashDataTests(unittest.TestCase):
         self.assertIn("spool-leech-doctor", leeches)
         drafts = "\n".join(tui.render_view("drafts", d, 110))
         self.assertIn("spool-triage", drafts)
+        # REV-002: degraded sections surface as error lines
+        d2 = dict(d); d2["lint"] = {"error": "boom", "counts": {"error": 0, "warn": 0}, "top": []}
+        self.assertIn("! lint: boom", "\n".join(tui.render_view("lint", d2, 110)))
 
     def test_tui_print_headless(self) -> None:
         buf = io.StringIO()
         with redirect_stdout(buf):
-            rc = tui.main(["--print", "--screen", "overview"], paths=self.paths)  # REV-001: hermetic fixture
+            rc = tui.main(["--print", "--screen", "overview"], paths=self.paths,
+                          gateway_factory=lambda pp: AnkiGateway(paths=pp, base_url="http://127.0.0.1:1", live_timeout=0.2))  # REV-002: fully hermetic
         self.assertEqual(rc, 0)
         self.assertIn("spool-tui", buf.getvalue())
 
@@ -170,10 +174,12 @@ class DashboardServerTests(unittest.TestCase):
             self.assertIn(key, d)
         self.assertEqual(d["source"], "sqlite-ro")
         self.assertEqual(d["stats"]["total_cards"], 3)
-        # REV-001: ?days= query is honored / clamped / falls back, never 500
-        for q in ("?days=1", "?days=99999", "?days=abc"):
+        # REV-001/002: ?days= query is honored / clamped / falls back — assert the value, not just 200
+        for q, want in (("?days=1", 1), ("?days=99999", 3650), ("?days=abc", 30), ("", 30)):
             with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/data{q}", timeout=10) as r:
                 self.assertEqual(r.status, 200, q)
+                d2 = json.loads(r.read().decode())
+                self.assertEqual(d2["nudge"]["window_days"], want, q)
         # REV-001: exact route matching — /api/datafoo is a static 404, not the API
         try:
             urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/datafoo", timeout=5)
@@ -288,35 +294,30 @@ class WebAssetTests(unittest.TestCase):
         self.assertIn("spool-triage", appjs)
 
     def test_symlink_escape_and_fallback(self) -> None:
-        """REV-001: symlink inside web/ must 404; missing index.html -> FALLBACK_HTML."""
+        """REV-001/002: symlink inside web/ must 404; missing index.html -> FALLBACK_HTML."""
         import http.client
         tmp = Path(tempfile.mkdtemp(prefix="spool_web_guard_"))
         (tmp / "index.html").write_text("<title>spool dashboard</title>ok", encoding="utf-8")
         try:
             (tmp / "evil.svg").symlink_to("/etc/hostname")
         except OSError:
+            shutil.rmtree(tmp, ignore_errors=True)
             self.skipTest("symlinks unsupported")
-        old_dir = dashboard.WEB_DIR
+        server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30, web_dir=tmp))  # REV-002: inject, don't mutate global
+        port = server.server_address[1]
+        threading.Thread(target=server.serve_forever, daemon=True).start()
         try:
-            dashboard.WEB_DIR = tmp
-            server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30))
-            port = server.server_address[1]
-            threading.Thread(target=server.serve_forever, daemon=True).start()
-            try:
-                c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
-                c.request("GET", "/evil.svg")
-                r = c.getresponse(); r.read(); c.close()
-                self.assertEqual(r.status, 404)  # symlink escape blocked
-                # fallback: remove index.html -> FALLBACK_HTML (still references /api/data)
-                (tmp / "index.html").unlink()
-                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r2:
-                    body = r2.read().decode()
-                self.assertIn("/api/data", body)
-                self.assertIn("assets missing", body)
-            finally:
-                server.shutdown(); server.server_close()
+            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
+            c.request("GET", "/evil.svg")
+            r = c.getresponse(); r.read(); c.close()
+            self.assertEqual(r.status, 404)  # symlink escape blocked
+            (tmp / "index.html").unlink()    # fallback: missing index.html -> FALLBACK_HTML
+            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r2:
+                body = r2.read().decode()
+            self.assertIn("/api/data", body)
+            self.assertIn("assets missing", body)
         finally:
-            dashboard.WEB_DIR = old_dir
+            server.shutdown(); server.server_close()
             shutil.rmtree(tmp, ignore_errors=True)
 
     def test_brand_files_present(self) -> None:
@@ -332,5 +333,32 @@ class WebAssetTests(unittest.TestCase):
         self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")
 
 
+class HardeningTests(unittest.TestCase):
+    """REV-002: PayloadCache behavior + whole-brand XML validity."""
+
+    def test_payload_cache_ttl_and_keying(self) -> None:
+        c = dashboard.PayloadCache(ttl=0.2)
+        calls = []
+        def factory():
+            calls.append(1)
+            return {"n": len(calls)}
+        a = c.get(("data", 30), factory)
+        b = c.get(("data", 30), factory)          # same key, within TTL -> cached
+        self.assertIs(a, b)
+        self.assertEqual(len(calls), 1)
+        c.get(("data", 60), factory)               # different key -> recompute
+        self.assertEqual(len(calls), 2)
+        time.sleep(0.25)
+        c.get(("data", 30), factory)               # expired -> recompute
+        self.assertEqual(len(calls), 3)
+
+    def test_all_brand_svgs_are_valid_xml(self) -> None:
+        import xml.etree.ElementTree as ET
+        brand = dashboard.WEB_DIR / "assets" / "brand"
+        for f in sorted(brand.glob("*.svg")):
+            root = ET.fromstring(f.read_text(encoding="utf-8"))  # must parse
+            self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg", f.name)
+
+
 if __name__ == "__main__":
     unittest.main()
diff --git a/tests/test_phase4c.py b/tests/test_phase4c.py
index 4db9f23..76642fd 100644
--- a/tests/test_phase4c.py
+++ b/tests/test_phase4c.py
@@ -209,7 +209,7 @@ class McpToolTests(unittest.TestCase):
         self.assertEqual(out["count"], 2)
         self.assertEqual(out["drafts"][0]["index"], 0)
 
-        r = self._result(self._call("anki_approve_draft", {"file": str(self.md), "index": 0}))
+        r = self._result(self._call("anki_approve_draft", {"file": str(self.md), "index": 0, "scan_roots": [str(self.scan)]}))
         self.assertEqual(r["status"], "approved")
         meta, body = sync_md.parse_frontmatter(self.md.read_text(encoding="utf-8"))
         blocks = sync_md.split_card_blocks(body)
@@ -218,7 +218,7 @@ class McpToolTests(unittest.TestCase):
         self.assertEqual(c0.status, "approved")
         self.assertEqual(c1.status, "draft")  # block 1 untouched
 
-        r2 = self._result(self._call("anki_delete_draft", {"file": str(self.md), "index": 1}))
+        r2 = self._result(self._call("anki_delete_draft", {"file": str(self.md), "index": 1, "scan_roots": [str(self.scan)]}))
         self.assertEqual(r2["status"], "delete")
         meta, body = sync_md.parse_frontmatter(self.md.read_text(encoding="utf-8"))
         c1b = sync_md.parse_card_block(sync_md.split_card_blocks(body)[1], 1, meta)
@@ -235,6 +235,21 @@ class McpToolTests(unittest.TestCase):
         r3b = self._result(self._call("anki_approve_all_drafts",
                                       {"scan_roots": [str(self.scan)], "confirm": True}))
         self.assertEqual(r3b["approved"], 1)
+        # REV-002: confirm must be JSON-true, not a truthy string
+        self.md.write_text("---\ndeck: Tech::OS\nstatus: draft\n---\n\nQ: s?\nA: y\n", encoding="utf-8")
+        r3c = self._result(self._call("anki_approve_all_drafts",
+                                      {"scan_roots": [str(self.scan)], "confirm": "false"}))
+        self.assertEqual(r3c["approved"], 0)
+        self.assertTrue(r3c["refused"])
+        # REV-002: _resolve_md_file refuses non-.cards.md and out-of-root paths
+        secret = self.tmp / "secret.md"
+        secret.write_text("do not touch", encoding="utf-8")
+        with self.assertRaises(Exception):
+            mcp_server.approve_draft(str(secret), 0, scan_roots=[str(self.scan)])
+        outside = self.tmp / "outside.cards.md"
+        outside.write_text("---\ndeck: X\nstatus: draft\n---\n\nQ: o?\nA: y\n", encoding="utf-8")
+        with self.assertRaises(Exception):
+            mcp_server.approve_draft(str(outside), 0, scan_roots=[str(self.scan)])
 
     def test_leech_report_and_stats_and_doctor_tools(self) -> None:
         out = mcp_server.leech_report(min_lapses=4, limit=5, url="http://127.0.0.1:1", db_path=self.db)

```

## Notes for APC AI

- Round-2 review quality was high; the one rejected claim (queue=0) is documented
  in D-14 with the live-DB evidence so a future reviewer doesn't re-flag it.
- D-14 not APC-reserved; renumber at merge if needed.
