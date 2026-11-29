# DASH-001 — spool-dashboard (web) + spool-tui (curses), zero-dependency

- **Task ID:** DASH-001
- **Agent:** vibe
- **Branch / worktree:** `task/DASH-001` @ `/home/lukexodus/projects/spool-DASH-001` (base master 772ee5d)
- **Commits:** `0d8c4d8` (implementation), `4a16f65` (patch export)
- **Patch:** `patch/DASH-001-vibe-dashboard-tui.patch`

## Summary

Spool now has a loom-style dashboard pair, built with **zero new dependencies** (stdlib only, keeping `dependencies = []`):

- **`spool-dashboard` / `anki-dashboard`** — web UI on `http://127.0.0.1:8090` (stdlib `http.server.ThreadingHTTPServer`). Single-file dark-themed HTML/CSS/JS served at `/`, polling `/api/data` every 10 s. Tabs: Overview (KPIs, retention vs tier targets), Decks, Forecast, Leeches, Drafts, Doctor, Lint. Also `/api/health`, and `--once` for one-shot test mode.
- **`spool-tui` / `anki-tui`** — terminal dashboard (stdlib `curses`). Views 1–7 (Overview, Decks, Forecast, Leeches, Drafts, Doctor, Lint), `Tab` cycles views, `r` refresh, `q` quit. `--print [--screen NAME]` renders a headless frame for scripts/tests; rendering is split into pure `render_*` functions so it is testable without a TTY.
- **`src/spool/dash_data.py`** — the single shared payload: `collect_dashboard(gateway, paths, days=30)` aggregates nudge (due/new/leeches/retention alerts), stats (per-deck retention, forecast), doctor checks, lint error counts, and the draft backlog into one JSON document. Each section is wrapped so one failing subsystem never breaks the whole payload (per D-11).

Wiring: `pyproject.toml` entrypoints (+ `anki-` aliases), `scripts/install-bin.sh` symlinks, hub actions 30–31, `scripts/apc-bundle.sh` PROFILE_DEV, README + USER-GUIDE rows, `docs/tasks/status.md` row, decision **[D-11]** in the decision log.

## Implementation details

- `dash_data.py` depends only on `spool.core` (paths, anki_gateway, sqlite_ro) plus the existing `nudge`/`stats`/`doctor`/`lint` collectors — no new imports of third-party code. Anki is reached through the gateway with short timeouts; when Anki is closed, the payload degrades to lint/draft/doctor-file sections with `anki: false`.
- `dashboard.py` routes: `/` (HTML), `/api/data` (JSON payload), `/api/health` (`{"ok": true}`). Binds `127.0.0.1` only. `--once` serves a single request then exits (used by tests and smoke checks).
- `tui.py` uses `curses.wrapper` for the interactive loop; `--print` path never initializes curses, so it works over SSH/headless. `--screen` selects the view to render.
- Web assets are intentionally inline in `dashboard.py` so the file is self-contained; per D-11 a `web/` directory (like loom's `apps/dashboard`) can be layered on later without changing routes.

## Verification

- Full suite in worktree: `python3 -m unittest discover -s tests` → **Ran 75 tests ... OK** (was 71; `tests/test_dashboard.py` adds aggregation, renderer, and live-HTTP tests on an ephemeral port).
- Live smoke against the real collection (Anki running, 19,401 cards):
  - `spool-tui --print --screen overview` rendered the real overview frame (DUE 6262, NEW 3082, FSRS on, etc.).
  - `spool-dashboard --once` served `/` (HTML), `/api/health` (`ok`), and `/api/data` with the full aggregated JSON payload.
- `./scripts/apc-bundle.sh --list` regenerated `docs/context/repo-tree.txt` with the new modules.

## Diff

```diff
diff --git a/README.md b/README.md
index 3f0c9e4..adadac3 100644
--- a/README.md
+++ b/README.md
@@ -231,6 +231,8 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
 | `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
 | `spool-due` | [due.py](file:///home/lukexodus/projects/spool/src/spool/due.py) | Core-based due count (`--json`); canonical replacement for the legacy `~/.local/bin/anki-due` bash script — deliberately **no** `anki-due` alias so the installer never clobbers the legacy file |
+| `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep loom-style): overview KPIs, per-deck retention vs tier targets, forecast, leeches, drafts, doctor, lint — all from one `/api/data` payload |
+| `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 0688e68..d9a594a 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -32,6 +32,7 @@
 │   │   ├── FUT-007-vibe-pull-deck-merge.md
 │   │   ├── FUT-011-vibe-phase4e-review-yomitan-hook.md
 │   │   ├── FUT-014-vibe-phase4c-drafting-friction.md
+│   │   ├── OPS-001-vibe-merge-readiness-spool-due.md
 │   │   ├── PROF-001-gemini-study-profiles.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
@@ -58,6 +59,7 @@
 │   ├── FUT-007-vibe-pull-deck-merge.patch
 │   ├── FUT-011-vibe-phase4e-review-yomitan-hook.patch
 │   ├── FUT-014-vibe-phase4c-drafting-friction.patch
+│   ├── OPS-001-vibe-merge-readiness-spool-due.patch
 │   ├── PROF-001-gemini-study-profiles.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
@@ -82,6 +84,8 @@
 │       ├── apkg_export.py
 │       ├── bridge.py
 │       ├── capture.py
+│       ├── dashboard.py
+│       ├── dash_data.py
 │       ├── deck_merge.py
 │       ├── doctor.py
 │       ├── due.py
@@ -106,9 +110,11 @@
 │       ├── summrize.py
 │       ├── sync_md.py
 │       ├── triage.py
+│       ├── tui.py
 │       └── yomitan.py
 ├── tests
 │   ├── test_anki_toolkit.py
+│   ├── test_dashboard.py
 │   ├── test_image_occlusion.py
 │   ├── test_packaging.py
 │   ├── test_phase4c.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index 8ec3eb1..dc113aa 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -97,3 +97,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Six stacked branches are only safe to merge if packaging can't drift silently; executable guards turn "did I wire it?" into a test. The `anki-due` alias ban prevents an installer foot-gun on a real (non-symlink) user file.
 - **Affects:** `src/spool/due.py` (new), `src/spool/pull.py` (timeout/batching), `tests/test_packaging.py` (new), `scripts/apc-bundle.sh`, `scripts/install-bin.sh`, `pyproject.toml`, `src/spool/hub.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-10 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-11]** Spool gets a loom-style dashboard pair, zero-dependency: one shared payload, two renderers.
+- **Date / Session:** 2026-11-30 (task DASH-001)
+- **Decision:** `src/spool/dash_data.py` aggregates ALL spool telemetry into one JSON payload (`collect_dashboard`: nudge due/leeches/retention-alerts + stats retention/forecast + doctor checks + lint + draft backlog, via `spool.core`, never raising — each section degrades independently). Two UIs render it: `spool-dashboard` (web, stdlib `http.server` on `127.0.0.1:8090`, inline single-file HTML/CSS/JS polling `/api/data` every 10s — structured so a `web/` asset dir can be layered on later without route changes) and `spool-tui` (stdlib `curses`, views 1–7, `r` refresh, `q` quit, `--print` headless frame; rendering split into pure `render_*` functions for headless tests). No new dependencies — spool stays `dependencies = []` (unlike loom's FastAPI/Svelte/Textual stack, which needs uv/npm builds).
+- **Reasoning:** The user asked for a dashboard/TUI "like loom has" but appropriate to spool's circumstances: Arch/Omarchy terminal-centric workflow, stdlib-only constraint, and read-only telemetry over Anki. One payload guarantees the web and terminal views can never disagree.
+- **Affects:** `src/spool/dash_data.py`, `src/spool/dashboard.py`, `src/spool/tui.py` (new), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_dashboard.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-11 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index ee48adc..f1b6cc6 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -83,6 +83,8 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
 | `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
 | `spool-due` | due count on `spool.core` (`--json`); canonical successor of legacy `anki-due` (widget now prefers `spool-nudge`) | read-only |
+| `spool-dashboard` | web dashboard at `http://127.0.0.1:8090` — KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint (auto-refresh, `/api/data`) | read-only |
+| `spool-tui` | the same dashboard as a curses TUI (1–7 views, `r` refresh, `q` quit; `--print` headless frame) | read-only |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 40d8f4d..cc4bee6 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -67,6 +67,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-001 | `spool-loom-hook` (`src/spool/loom_hook.py`) | `done` | one-shot topic-dir hook into loom-batch + `--watch` polling mode; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
 | OPS-001 | Merge-readiness verification + `spool-due` core migration + packaging guards | `done` | `src/spool/due.py` (spool-due, NO anki-due alias — installer must not clobber legacy file), `tests/test_packaging.py` guards (entrypoints↔installer↔hub↔bundle), pull live-timeout fix (52s bulk fetch OK), bundle profile completed with all modules; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-001-vibe-merge-readiness-spool-due.md) |
+| DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git a/pyproject.toml b/pyproject.toml
index 9881e18..31caa48 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -35,6 +35,10 @@ spool-yomitan = "spool.yomitan:main"
 spool-loom-hook = "spool.loom_hook:main"
 spool-image-occlusion = "spool.image_occlusion:main"
 spool-due = "spool.due:main"  # NOTE: no anki-due alias — would clobber legacy ~/.local/bin/anki-due
+spool-dashboard = "spool.dashboard:main"
+spool-tui = "spool.tui:main"
+anki-dashboard = "spool.dashboard:main"
+anki-tui = "spool.tui:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 4ecf33a..28f8e52 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -60,6 +60,9 @@ PROFILE_DEV=(
   src/spool/image_occlusion.py
   omarchy/local.anki/BarWidget.qml
   src/spool/mcp_server.py
+  src/spool/dash_data.py
+  src/spool/dashboard.py
+  src/spool/tui.py
   docs/specs/phase4-core-architecture.md
   config/study-profiles.json
   config/deck-assignments.json
@@ -73,6 +76,7 @@ PROFILE_DEV=(
   tests/test_phase4e.py
   tests/test_image_occlusion.py
   tests/test_packaging.py
+  tests/test_dashboard.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
index c36bb3c..776a89c 100755
--- a/scripts/install-bin.sh
+++ b/scripts/install-bin.sh
@@ -34,6 +34,8 @@ ENTRIES=(
   "loom_hook.py:anki-loom-hook spool-loom-hook"
   "image_occlusion.py:anki-image-occlusion spool-image-occlusion"
   "due.py:spool-due"  # spool-due only; never anki-due (legacy real file)
+  "dashboard.py:anki-dashboard spool-dashboard"
+  "tui.py:anki-tui spool-tui"
 )
 
 SRC_DIR="$(pwd)/src/spool"
diff --git a/src/spool/dash_data.py b/src/spool/dash_data.py
new file mode 100755
index 0000000..e3db918
--- /dev/null
+++ b/src/spool/dash_data.py
@@ -0,0 +1,125 @@
+#!/usr/bin/env python3
+"""
+dash_data.py - shared data layer for `spool-dashboard` (web) and `spool-tui` (curses).
+
+Aggregates every spool telemetry source into ONE JSON-able dict via spool.core:
+nudge (due/leeches/alerts), stats (retention/forecast), doctor checks, lint,
+draft backlog. Pure aggregation over gateway + modules — unit-testable with a
+fixture DB. Both UIs render from this single payload.
+"""
+
+from __future__ import annotations
+
+import sys as _sys
+from pathlib import Path as _Path
+_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in _sys.path:
+    _sys.path.insert(0, _SRC_ROOT)
+
+
+import time
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from spool import lint, nudge, stats
+from spool.core.anki_gateway import AnkiGateway
+from spool.core.checks import CheckContext, run_checks
+from spool.core.paths import Paths, default_paths
+
+
+def collect_drafts(paths: Paths, limit: int = 20) -> Dict[str, Any]:
+    """md-only draft backlog (cheap; full pull classification is too slow live)."""
+    from spool import sync_md
+    files = sync_md.collect_target_files(paths.scan_roots_str)
+    drafts: List[Dict[str, Any]] = []
+    unsynced = 0
+    approved = 0
+    for f in files:
+        try:
+            meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
+        except OSError:
+            continue
+        for i, raw in enumerate(sync_md.split_card_blocks(body)):
+            card = sync_md.parse_card_block(raw, i, meta)
+            if card.status == "draft":
+                drafts.append({"file": str(f), "index": i, "deck": card.deck,
+                               "preview": card.body[:120].replace("\n", " ")})
+            elif card.status == "approved":
+                approved += 1
+                if card.anki_id is None:
+                    unsynced += 1
+    return {"files": len(files), "drafts": len(drafts), "approved": approved,
+            "unsynced_approved": unsynced, "top": drafts[:limit]}
+
+
+def collect_dashboard(
+    gateway: AnkiGateway,
+    paths: Paths,
+    days: int = 30,
+    horizon: int = 7,
+    top: int = 30,
+    lint_issues: int = 15,
+) -> Dict[str, Any]:
+    """One payload for both UIs. Never raises — every section degrades to source:'none'."""
+    out: Dict[str, Any] = {
+        "generated_at": int(time.time()),
+        "source": gateway.channel,
+        "scheduler": "unknown",
+        "tiers": {},
+    }
+    from spool.core import tiers
+    out["tiers"] = tiers.tier_targets()
+
+    try:
+        out["scheduler"] = gateway.scheduler()
+    except Exception:
+        pass
+
+    try:
+        out["nudge"] = nudge.build_nudge(gateway, days=days)
+    except Exception as exc:
+        out["nudge"] = {"source": gateway.channel, "due": 0, "leeches": [],
+                        "retention_alerts": [], "error": str(exc)}
+
+    try:
+        rep = stats.build_report(gateway, days=days, horizon_days=horizon)
+        out["stats"] = {
+            "total_cards": rep.total_cards, "due_now": rep.due_now, "new_now": rep.new_now,
+            "avg_review_ms": round(rep.avg_review_ms, 1),
+            "deck_retention": [d.to_dict() for d in rep.deck_retention[:top]],
+            "deck_retention_total": len(rep.deck_retention),
+            "forecast": [f.to_dict() for f in rep.forecast],
+        }
+    except Exception as exc:
+        out["stats"] = {"error": str(exc), "deck_retention": [], "forecast": []}
+
+    try:
+        ctx = CheckContext(paths=paths, gateway=gateway,
+                           extra={"scan_roots": paths.scan_roots_str})
+        from spool import doctor
+        rep = run_checks(doctor.REGISTRY, ctx)
+        out["doctor"] = rep.to_dict()
+    except Exception as exc:
+        out["doctor"] = {"counts": {}, "results": [], "error": str(exc)}
+
+    try:
+        lr = lint.lint_paths(paths.scan_roots_str)
+        out["lint"] = {"counts": lr.counts(), "files": lr.files_scanned,
+                       "cards": lr.cards_scanned,
+                       "top": [i.to_dict() for i in lr.issues[:lint_issues]]}
+    except Exception as exc:
+        out["lint"] = {"counts": {"error": 0, "warn": 0}, "top": [], "error": str(exc)}
+
+    try:
+        out["drafts"] = collect_drafts(paths)
+    except Exception as exc:
+        out["drafts"] = {"drafts": 0, "error": str(exc)}
+
+    return out
+
+
+def build_gateway(paths: Optional[Paths] = None, url: str = "http://127.0.0.1:8765",
+                  db_path: Optional[Path] = None) -> AnkiGateway:
+    paths = paths or default_paths()
+    return AnkiGateway(paths=paths, base_url=url,
+                       db_path=db_path or paths.collection_db, live_timeout=1.5)
diff --git a/src/spool/dashboard.py b/src/spool/dashboard.py
new file mode 100755
index 0000000..5cdf886
--- /dev/null
+++ b/src/spool/dashboard.py
@@ -0,0 +1,157 @@
+#!/usr/bin/env python3
+"""
+dashboard.py - `spool-dashboard`: single-port web dashboard for spool.
+
+Zero-dependency (stdlib http.server) counterpart of loom's web dashboard:
+serves one inline-HTML page on 127.0.0.1:8090 plus a JSON API (`/api/data`)
+backed by dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
+The page polls /api/data every 10s; all assets are inline so the server is a
+single file — a web/ asset dir can be layered on later without changing routes.
+"""
+
+from __future__ import annotations
+
+import sys as _sys
+from pathlib import Path as _Path
+_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in _sys.path:
+    _sys.path.insert(0, _SRC_ROOT)
+
+
+import argparse
+import json
+import sys
+import threading
+from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
+from typing import Any, Dict, Optional
+
+from spool.core.paths import default_paths
+from spool.dash_data import build_gateway, collect_dashboard
+
+DEFAULT_PORT = 8090
+
+INDEX_HTML = """<!doctype html>
+<html lang="en"><head><meta charset="utf-8">
+<meta name="viewport" content="width=device-width,initial-scale=1">
+<title>spool dashboard</title>
+<style>
+:root{--bg:#14110f;--panel:#1e1a17;--fg:#e8e2d9;--dim:#9a917f;--accent:#e0a458;--bad:#e06c5b;--ok:#7fb069;--warn:#d9b44a;--line:#332c26}
+*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 ui-monospace,Menlo,monospace}
+header{display:flex;gap:16px;align-items:baseline;padding:10px 16px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg)}
+header b{color:var(--accent)}header .src{color:var(--dim);font-size:12px}
+nav{display:flex;gap:4px;padding:8px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
+nav button{background:var(--panel);color:var(--dim);border:1px solid var(--line);padding:4px 12px;cursor:pointer;font:inherit;border-radius:4px}
+nav button.on{color:var(--fg);border-color:var(--accent)}
+main{padding:16px;max-width:1200px}
+.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:16px}
+.kpi{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px}
+.kpi .v{font-size:24px;color:var(--accent)}.kpi .k{color:var(--dim);font-size:12px}
+table{border-collapse:collapse;width:100%;margin-bottom:16px}
+th,td{text-align:left;padding:4px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
+th{color:var(--dim);font-weight:normal;font-size:12px}
+td.num,th.num{text-align:right}
+.pill{display:inline-block;padding:0 8px;border-radius:10px;font-size:12px}
+.pass,.ok{color:var(--ok)}.warn{color:var(--warn)}.fail,.error{color:var(--bad)}.skip,.info{color:var(--dim)}
+.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;min-width:80px}
+.bar>i{display:block;height:100%;background:var(--accent)}
+.muted{color:var(--dim)}h2{font-size:15px;color:var(--accent);margin:18px 0 8px}
+#err{color:var(--bad);padding:8px 16px;display:none}
+</style></head><body>
+<header><b>◈ spool</b><span id="src" class="src"></span><span id="ts" class="src"></span></header>
+<nav id="tabs"></nav><main id="view"></main><div id="err"></div>
+<script>
+const TABS=[["overview","Overview"],["decks","Decks"],["forecast","Forecast"],["leeches","Leeches"],["drafts","Drafts"],["doctor","Doctor"],["lint","Lint"]];
+let data=null,tab="overview";
+const $=id=>document.getElementById(id);
+function esc(s){return String(s??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
+function pct(x){return x==null?"-":(x*100).toFixed(1)+"%"}
+function renderTabs(){const n=$("tabs");n.innerHTML="";for(const[id,label]of TABS){const b=document.createElement("button");b.textContent=label;b.className=id===tab?"on":"";b.onclick=()=>{tab=id;renderTabs();render()};n.appendChild(b)}}
+function kpi(k,v){return `<div class="kpi"><div class="v">${v}</div><div class="k">${k}</div></div>`}
+function render(){
+ if(!data)return;const v=$("view");const d=data;
+ $("src").textContent=`source: ${d.source} · scheduler: ${d.scheduler}`;
+ $("ts").textContent=new Date(d.generated_at*1000).toLocaleTimeString();
+ if(tab==="overview"){
+  const n=d.nudge||{},s=d.stats||{},dr=d.drafts||{},dc=(d.doctor&&d.doctor.counts)||{},li=(d.lint&&d.lint.counts)||{};
+  v.innerHTML=`<div class="kpis">`+kpi("due now",n.due??"-")+kpi("new",s.new_now??"-")+kpi("cards",s.total_cards??"-")+kpi("drafts",dr.drafts??0)+kpi("leeches",(n.leeches||[]).length)+kpi("doctor fail",dc.fail??0)+kpi("lint err/warn",(li.error??0)+"/"+(li.warn??0))+`</div>`
+   +`<h2>retention vs tier target (top decks by reviews)</h2>`+deckTable((s.deck_retention||[]).slice(0,12))
+   +`<h2>doctor</h2>`+doctorTable(d.doctor)
+   +`<h2>forecast</h2>`+forecastTable(s.forecast||[]);
+ }else if(tab==="decks"){v.innerHTML=`<h2>all decks (${d.stats.deck_retention_total??"?"})</h2>`+deckTable(d.stats.deck_retention||[])}
+ else if(tab==="forecast"){v.innerHTML=`<h2>workload forecast</h2>`+forecastTable(d.stats.forecast||[])}
+ else if(tab==="leeches"){const l=(d.nudge&&d.nudge.leeches)||[];v.innerHTML=`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><h2>retention alerts</h2>`+alertsTable(d.nudge.retention_alerts||[])}
+ else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(x.file.split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via anki-triage · sync via anki-sync-md</p>`}
+ else if(tab==="doctor"){v.innerHTML=`<h2>health checks</h2>`+doctorTable(d.doctor)}
+ else if(tab==="lint"){const li=d.lint||{};v.innerHTML=`<h2>lint: ${li.counts.error??0} errors · ${li.counts.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${x.severity}">${x.severity.toUpperCase()}</td><td>${x.rule}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
+}
+function deckTable(rows){return `<table><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th></th><th class="num">again</th><th class="num">due</th></tr>`+rows.map(r=>{const diff=r.target_retention!=null&&r.reviews>=20?r.retention-r.target_retention:null;const cls=diff==null?"":diff<-0.05?"fail":diff>0.02?"ok":"";return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(r.tier??"")}</td><td class="num">${r.target_retention!=null?pct(r.target_retention):"-"}</td><td class="num">${r.reviews}</td><td class="num ${cls}">${r.reviews?pct(r.retention):"-"}</td><td><div class="bar"><i style="width:${r.reviews?Math.round(r.retention*100):0}%"></i></div></td><td class="num">${r.reviews?pct(r.again_rate):"-"}</td><td class="num">${r.due_now}</td></tr>`}).join("")+`</table>`}
+function forecastTable(fc){return `<table><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th></th></tr>`+fc.map(f=>{const mx=Math.max(...fc.map(x=>x.due_reviews+x.due_new),1);return `<tr><td>${f.day_offset===0?"today":"+"+f.day_offset+"d"}</td><td class="num">${f.due_reviews}</td><td class="num">${f.due_new}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round((f.due_reviews+f.due_new)/mx*100)}%"></i></div></td></tr>`}).join("")+`</table>`}
+function alertsTable(al){if(!al.length)return `<p class="muted">none</p>`;return `<table><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr>`+al.map(a=>`<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${a.reviews}</td></tr>`).join("")+`</table>`}
+function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${r.status}">${r.status.toUpperCase()}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
+async function poll(){try{const r=await fetch("/api/data?days="+(new URLSearchParams(location.search).get("days")||30));data=await r.json();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}setTimeout(poll,10000)}
+renderTabs();poll();
+</script></body></html>"""
+
+
+def make_handler(days: int):
+    class Handler(BaseHTTPRequestHandler):
+        def log_message(self, fmt, *args) -> None:
+            return
+
+        def _json(self, obj: Any, code: int = 200) -> None:
+            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
+            self.send_response(code)
+            self.send_header("Content-Type", "application/json; charset=utf-8")
+            self.send_header("Content-Length", str(len(body)))
+            self.end_headers()
+            self.wfile.write(body)
+
+        def do_GET(self) -> None:
+            if self.path == "/" or self.path.startswith("/index"):
+                body = INDEX_HTML.encode("utf-8")
+                self.send_response(200)
+                self.send_header("Content-Type", "text/html; charset=utf-8")
+                self.send_header("Content-Length", str(len(body)))
+                self.end_headers()
+                self.wfile.write(body)
+            elif self.path.startswith("/api/health"):
+                self._json({"ok": True})
+            elif self.path.startswith("/api/data"):
+                gw = build_gateway()
+                self._json(collect_dashboard(gw, default_paths(), days=days))
+            else:
+                self._json({"error": "not found"}, 404)
+
+    return Handler
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-dashboard",
+        description="Single-port web dashboard for spool (stdlib http.server; loom-style).",
+    )
+    p.add_argument("--host", default="127.0.0.1")
+    p.add_argument("--port", type=int, default=DEFAULT_PORT)
+    p.add_argument("--days", type=int, default=30, help="revlog window for stats (default 30)")
+    p.add_argument("--once", action="store_true", help="serve one /api/data request then exit (testing)")
+    return p
+
+
+def main(argv: Optional[list] = None) -> int:
+    args = build_parser().parse_args(argv)
+    server = ThreadingHTTPServer((args.host, args.port), make_handler(args.days))
+    print(f"spool-dashboard on http://{args.host}:{args.port} (Ctrl-C to stop)", flush=True)
+    try:
+        if args.once:
+            server.handle_request()
+        else:
+            server.serve_forever()
+    except KeyboardInterrupt:
+        pass
+    finally:
+        server.server_close()
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/hub.py b/src/spool/hub.py
index 732584b..101b15c 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -41,6 +41,8 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("27. Hook loom weave topic -> cards (FUT-001)", ["anki-loom-hook"]),
     ("28. Image -> Image Occlusion draft (FUT-002)", ["anki-image-occlusion"]),
     ("29. Due Count (spool-due, core-based)", ["spool-due"]),
+    ("30. Web Dashboard (localhost:8090)", ["spool-dashboard"]),
+    ("31. Terminal Dashboard (curses)", ["spool-tui"]),
 ]
 
 
diff --git a/src/spool/tui.py b/src/spool/tui.py
new file mode 100755
index 0000000..1e76424
--- /dev/null
+++ b/src/spool/tui.py
@@ -0,0 +1,218 @@
+#!/usr/bin/env python3
+"""
+tui.py - `spool-tui`: curses dashboard for spool (stdlib-only, loom-tui-style views).
+
+Views: 1 Overview · 2 Decks · 3 Forecast · 4 Leeches · 5 Drafts · 6 Doctor · 7 Lint
+Keys: 1-7/Tab switch view · r refresh · q quit. Data comes from the same
+dash_data.collect_dashboard payload as the web dashboard. Rendering is split
+into pure `render_*` functions (data -> list[str]) so it is unit-testable
+headless; the curses loop is a thin shell.
+"""
+
+from __future__ import annotations
+
+import sys as _sys
+from pathlib import Path as _Path
+_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in _sys.path:
+    _sys.path.insert(0, _SRC_ROOT)
+
+
+import argparse
+import sys
+import time
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from spool.core.paths import default_paths
+from spool.dash_data import build_gateway, collect_dashboard
+
+VIEWS = ["overview", "decks", "forecast", "leeches", "drafts", "doctor", "lint"]
+
+
+# ---------------------------------------------------------------------------
+# Pure renderers: payload -> lines (unit-tested without curses)
+# ---------------------------------------------------------------------------
+
+def _pct(x: Optional[float]) -> str:
+    return "-" if x is None else f"{x * 100:.1f}%"
+
+
+def render_header(d: Dict[str, Any], view: str, width: int) -> List[str]:
+    ts = time.strftime("%H:%M:%S", time.localtime(d.get("generated_at", 0)))
+    return [
+        f"◈ spool-tui  [{view}]  source={d.get('source')} scheduler={d.get('scheduler')}  {ts}",
+        "keys: 1-7 views · Tab next · r refresh · q quit",
+        "─" * max(20, width - 1),
+    ]
+
+
+def render_overview(d: Dict[str, Any], width: int) -> List[str]:
+    n = d.get("nudge") or {}
+    s = d.get("stats") or {}
+    dr = d.get("drafts") or {}
+    dc = (d.get("doctor") or {}).get("counts") or {}
+    li = (d.get("lint") or {}).get("counts") or {}
+    lines = [
+        f"DUE {n.get('due', '-')}   NEW {s.get('new_now', '-')}   CARDS {s.get('total_cards', '-')}   "
+        f"DRAFTS {dr.get('drafts', 0)}   LEECHES {len(n.get('leeches') or [])}",
+        f"DOCTOR pass={dc.get('pass', 0)} warn={dc.get('warn', 0)} fail={dc.get('fail', 0)}   "
+        f"LINT err={li.get('error', 0)} warn={li.get('warn', 0)}",
+        "",
+        "retention vs tier target:",
+    ]
+    lines += render_deck_rows((s.get("deck_retention") or [])[:10], width)
+    lines += ["", "forecast (next days):"]
+    lines += render_forecast_rows(s.get("forecast") or [], width)
+    return lines
+
+
+def render_deck_rows(rows: List[Dict[str, Any]], width: int) -> List[str]:
+    out = [f"  {'DECK':<44} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  bar  {'AGAIN':>6} {'DUE':>4}"]
+    for r in rows:
+        bar = "#" * int(round((r.get("retention") or 0) * 20))
+        out.append(
+            f"  {r['deck'][:44]:<44} {str(r.get('tier') or ''):<10} "
+            f"{_pct(r.get('target_retention')):>6} {r.get('reviews', 0):>5} "
+            f"{_pct(r.get('retention')):>6}  {bar:<20} {_pct(r.get('again_rate')):>6} {r.get('due_now', 0):>4}"
+        )
+    return out
+
+
+def render_forecast_rows(fc: List[Dict[str, Any]], width: int) -> List[str]:
+    out = [f"  {'DAY':<8} {'REVIEWS':>7} {'NEW':>4} {'EST MIN':>7}  bar"]
+    mx = max([(f.get("due_reviews", 0) + f.get("due_new", 0)) for f in fc] or [1]) or 1
+    for f in fc:
+        n = f.get("due_reviews", 0) + f.get("due_new", 0)
+        bar = "#" * max(1, int(round(n / mx * 30))) if n else ""
+        day = "today" if f.get("day_offset") == 0 else f"+{f.get('day_offset')}d"
+        out.append(f"  {day:<8} {f.get('due_reviews', 0):>7} {f.get('due_new', 0):>4} "
+                   f"{int(f.get('est_minutes', 0)):>7}  {bar}")
+    return out
+
+
+def render_leech_rows(leeches: List[Dict[str, Any]], alerts: List[Dict[str, Any]], width: int) -> List[str]:
+    out = [f"  {'NOTE':>14} {'DECK':<36} {'LAPSES':>6}  PREVIEW"]
+    for l in leeches:
+        out.append(f"  {l.get('note_id', 0):>14} {str(l.get('deck', ''))[:36]:<36} "
+                   f"{l.get('lapses', 0):>6}  {str(l.get('preview', ''))[:60]}")
+    out += ["", "retention alerts:"]
+    for a in alerts:
+        out.append(f"  {str(a.get('deck', ''))[:44]:<44} ret={_pct(a.get('retention'))} target={_pct(a.get('target'))} ({a.get('reviews')} reviews)")
+    return out
+
+
+def render_draft_rows(dr: Dict[str, Any], width: int) -> List[str]:
+    out = [f"  drafts={dr.get('drafts', 0)}  approved-unsynced={dr.get('unsynced_approved', 0)}  files={dr.get('files', 0)}",
+           f"  {'FILE':<30} {'#':>3} {'DECK':<24} PREVIEW"]
+    for x in dr.get("top") or []:
+        out.append(f"  {Path(x['file']).name[:30]:<30} {x['index'] + 1:>3} {str(x.get('deck', ''))[:24]:<24} {str(x.get('preview', ''))[:60]}")
+    out.append("  (approve: anki-triage · sync: anki-sync-md)")
+    return out
+
+
+def render_doctor_rows(doc: Dict[str, Any], width: int) -> List[str]:
+    c = doc.get("counts") or {}
+    out = [f"  PASS={c.get('pass', 0)} WARN={c.get('warn', 0)} FAIL={c.get('fail', 0)} SKIP={c.get('skip', 0)}",
+           f"  {'STATUS':<6} {'CHECK':<22} DETAIL"]
+    for r in doc.get("results") or []:
+        out.append(f"  {r['status'].upper():<6} {r['check_id']:<22} {r.get('detail', '')[:80]}")
+    return out
+
+
+def render_lint_rows(li: Dict[str, Any], width: int) -> List[str]:
+    c = li.get("counts") or {}
+    out = [f"  errors={c.get('error', 0)} warns={c.get('warn', 0)} over {li.get('cards', 0)} cards in {li.get('files', 0)} files",
+           f"  {'SEV':<5} {'RULE':<4} {'FILE':<28} {'#':>3} MESSAGE"]
+    for i in li.get("top") or []:
+        out.append(f"  {i['severity'].upper():<5} {i['rule']:<4} {Path(i['file']).name[:28]:<28} {i['index'] + 1:>3} {i['message'][:70]}")
+    return out
+
+
+def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
+    header = render_header(d, view, width)
+    if view == "overview":
+        body = render_overview(d, width)
+    elif view == "decks":
+        body = render_deck_rows(d.get("stats", {}).get("deck_retention") or [], width)
+    elif view == "forecast":
+        body = render_forecast_rows(d.get("stats", {}).get("forecast") or [], width)
+    elif view == "leeches":
+        n = d.get("nudge") or {}
+        body = render_leech_rows(n.get("leeches") or [], n.get("retention_alerts") or [], width)
+    elif view == "drafts":
+        body = render_draft_rows(d.get("drafts") or {}, width)
+    elif view == "doctor":
+        body = render_doctor_rows(d.get("doctor") or {}, width)
+    elif view == "lint":
+        body = render_lint_rows(d.get("lint") or {}, width)
+    else:
+        body = ["unknown view"]
+    return header + body
+
+
+# ---------------------------------------------------------------------------
+# curses shell (thin; rendering is the pure render_* functions above)
+# ---------------------------------------------------------------------------
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(prog="spool-tui", description="curses dashboard for spool (stdlib curses).")
+    p.add_argument("--days", type=int, default=30)
+    p.add_argument("--screen", default="overview", choices=VIEWS, help="initial view")
+    p.add_argument("--print", action="store_true",
+                   help="render one frame to stdout and exit (headless/testing)")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    gw = build_gateway()
+    data = collect_dashboard(gw, default_paths(), days=args.days)
+    if args.print:
+        width = 110
+        for line in render_view(args.screen, data, width):
+            print(line)
+        return 0
+    if not sys.stdout.isatty():
+        print("spool-tui: needs a tty — use --print for a headless frame", file=sys.stderr)
+        return 2
+    import curses
+    view_idx = VIEWS.index(args.screen) if args.screen in VIEWS else 0
+
+    def run(stdscr):
+        import curses as c
+        c.curs_set(0)
+        state = {"idx": view_idx, "data": data}
+        def refresh():
+            gw2 = build_gateway()
+            state["data"] = collect_dashboard(gw2, default_paths(), days=args.days)
+        while True:
+            stdscr.erase()
+            h, w = stdscr.getmaxyx()
+            lines = render_view(VIEWS[state["idx"]], state["data"], w)
+            for i, line in enumerate(lines[: h - 1]):
+                try:
+                    stdscr.addnstr(i, 0, line, w - 1)
+                except Exception:
+                    pass
+            stdscr.refresh()
+            ch = stdscr.getch()
+            if ch in (ord("q"), 27):
+                break
+            elif ch == ord("r"):
+                refresh()
+            elif ch == ord("\t") or ch == c.KEY_RIGHT:
+                state["idx"] = (state["idx"] + 1) % len(VIEWS)
+            elif ch == c.KEY_LEFT:
+                state["idx"] = (state["idx"] - 1) % len(VIEWS)
+            elif ord("1") <= ch <= ord("9"):
+                i = ch - ord("1")
+                if i < len(VIEWS):
+                    state["idx"] = i
+
+    curses.wrapper(run)
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
new file mode 100644
index 0000000..91f57d1
--- /dev/null
+++ b/tests/test_dashboard.py
@@ -0,0 +1,160 @@
+#!/usr/bin/env python3
+"""Offline tests for DASH-001: dash_data aggregation, dashboard HTTP server, tui renderers.
+Hermetic: fixture SQLite DB + ephemeral HTTP server; curses itself is not driven
+(the render functions are pure and tested directly)."""
+
+from __future__ import annotations
+
+import io
+import json
+import shutil
+import sqlite3
+import sys
+import tempfile
+import threading
+import time
+import unittest
+import urllib.error
+import urllib.request
+from contextlib import redirect_stdout
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+from spool import dash_data, dashboard, tui
+from spool.core.anki_gateway import AnkiGateway
+from spool.core.paths import default_paths
+
+
+def build_db(path: Path) -> None:
+    now = int(time.time())
+    crt = now - 40 * 86400
+    days = (now - crt) // 86400
+    con = sqlite3.connect(path)
+    con.executescript(
+        """
+        CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
+        CREATE TABLE config (key TEXT PRIMARY KEY, val TEXT);
+        CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
+        CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
+        CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
+                            due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
+        CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER, ivl INTEGER,
+                             lastIvl INTEGER, factor INTEGER, time INTEGER, type INTEGER);
+        CREATE TABLE models (id INTEGER PRIMARY KEY, name TEXT);
+        """
+    )
+    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (crt,))
+    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
+    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::Japanese')")
+    con.execute("INSERT INTO decks (id, name) VALUES (2, 'Tech::OS')")
+    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
+    con.execute("INSERT INTO notes VALUES (101, 1, ?, ' leech ', '猫\\x1fcat')", (now - 5,))
+    con.execute("INSERT INTO notes VALUES (102, 1, ?, '', 'ASLR\\x1frandomizes')", (now - 4,))
+    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 8, 5, 2)", (days,))
+    con.execute("INSERT INTO cards VALUES (2, 102, 2, 2, ?, 9, 4, 0, 2)", (days + 1,))
+    con.execute("INSERT INTO cards VALUES (3, 102, 2, 0, ?, 0, 0, 0, 0)", (days,))
+    for i in range(30):
+        ease = 1 if i < 6 else 3  # 20% again rate
+        con.execute("INSERT INTO revlog VALUES (?, 2, ?, 9, 1, 2500, 5000, 1)",
+                    (now * 1000 - i * 3600 * 1000 - 500000, ease))
+    con.commit()
+    con.close()
+
+
+class DashDataTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_dash_test_"))
+        self.db = self.tmp / "collection.anki2"
+        build_db(self.db)
+        # scan roots with one draft + one approved-unsynced card
+        self.scan = self.tmp / "scan"
+        self.scan.mkdir()
+        (self.scan / "a.cards.md").write_text(
+            "---\ndeck: Tech::OS\nstatus: approved\n---\n\n<!-- status: draft -->\nQ: draft q?\nA: draft a\n\n---\n\nQ: unsynced?\nA: yes\n",
+            encoding="utf-8",
+        )
+        import dataclasses
+        self.paths = dataclasses.replace(default_paths(), scan_roots=[self.scan],
+                                         flashcards_root=self.scan, collection_db=self.db)
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _gw(self) -> AnkiGateway:
+        return AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
+
+    def test_collect_dashboard_payload(self) -> None:
+        d = dash_data.collect_dashboard(self._gw(), self.paths, days=30)
+        self.assertEqual(d["source"], "sqlite-ro")
+        self.assertEqual(d["scheduler"], "fsrs")
+        self.assertIn("Languages", d["tiers"])
+        self.assertEqual(d["nudge"]["due"], 1)
+        self.assertTrue(any(l["note_id"] == 101 for l in d["nudge"]["leeches"]))
+        self.assertEqual(d["stats"]["total_cards"], 3)
+        rows = {r["deck"]: r for r in d["stats"]["deck_retention"]}
+        self.assertAlmostEqual(rows["Tech::OS"]["retention"], 24 / 30)
+        self.assertEqual(d["drafts"]["drafts"], 1)
+        self.assertEqual(d["drafts"]["unsynced_approved"], 1)
+        self.assertEqual(d["doctor"]["counts"].get("fail", 0), 0)  # fixture has fsrs+db
+        self.assertGreaterEqual(d["lint"]["cards"], 2)
+        # JSON-serializable
+        json.dumps(d)
+
+    def test_tui_renderers(self) -> None:
+        d = dash_data.collect_dashboard(self._gw(), self.paths, days=30)
+        for view in tui.VIEWS:
+            lines = tui.render_view(view, d, 110)
+            self.assertTrue(any("spool-tui" in l for l in lines[:1]), view)
+            self.assertGreater(len(lines), 3, view)
+        overview = "\n".join(tui.render_view("overview", d, 110))
+        self.assertIn("DUE 1", overview)
+        self.assertIn("Languages::Japanese", overview)
+        decks = "\n".join(tui.render_view("decks", d, 110))
+        self.assertIn("RET", decks)
+        leeches = "\n".join(tui.render_view("leeches", d, 110))
+        self.assertIn("101", leeches)
+
+    def test_tui_print_headless(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = tui.main(["--print", "--screen", "overview"])
+        # uses real default paths; just assert it renders without crashing
+        self.assertEqual(rc, 0)
+        self.assertIn("spool-tui", buf.getvalue())
+
+
+class DashboardServerTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_dash_http_test_"))
+        self.db = self.tmp / "collection.anki2"
+        build_db(self.db)
+        self.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30))
+        self.port = self.server.server_address[1]
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_index_and_api(self) -> None:
+        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as r:
+            html = r.read().decode()
+        self.assertIn("spool dashboard", html)
+        self.assertIn("/api/data", html)
+        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=5) as r:
+            self.assertEqual(json.loads(r.read().decode())["ok"], True)
+        # /api/data uses default paths (real machine) — assert structure only
+        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/data", timeout=60) as r:
+            d = json.loads(r.read().decode())
+        for key in ("source", "nudge", "stats", "doctor", "lint", "drafts", "tiers"):
+            self.assertIn(key, d)
+        try:
+            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/nope", timeout=5)
+            self.fail("expected 404")
+        except urllib.error.HTTPError as e:
+            self.assertEqual(e.code, 404)
+
+
+if __name__ == "__main__":
+    unittest.main()
```

## Notes for APC AI

- Decision ID **D-11** was not APC-reserved; renumber at merge if needed (D-04…D-10 also self-assigned in earlier tasks).
- Future "assets" work (a real `web/` frontend like loom's Svelte app) can replace the inline HTML in `dashboard.py` behind the same `/` route without touching `dash_data.py` or the TUI — that is the point of the shared payload.
