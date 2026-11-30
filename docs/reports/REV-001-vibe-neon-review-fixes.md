# REV-001 — apply the neon independent review (master `ddeda9f`)

- **Task ID:** REV-001
- **Agent:** vibe
- **Branch / worktree:** `task/REV-001` @ `/home/lukexodus/projects/spool-REV-001` (base `ddeda9f`)
- **Commits:** `2348a6c` (fixes), `5f08808` (patch export)
- **Patch:** `patch/REV-001-vibe-neon-review-fixes.patch`
- **Review source:** neon's report (4 major / 9 minor / 3 nit); every finding re-verified against local code before fixing.

## Summary

All actionable findings applied; **81/81 tests OK**. Decision **[D-13]** records
the changes. Neon's three operator questions are answered below.

## Implementation — by neon finding

**Majors**
1. `?days=` ignored server-side → `dashboard.py` now parses the query per
   request (`parse_qs`, clamp 1–3650, CLI `--days` = default); `app.js` only
   appends `?days=` when present in the page URL. Tested (`?days=1/99999/abc` → 200).
2. Degraded-section `error` keys unrendered + `app.js` crash paths → both UIs
   now render per-section error chips/lines (`errChip()` in web, `! section: …`
   lines in TUI); `app.js` guards with optional chaining, checks `r.ok` before
   `r.json()`, and `esc()` now covers `"`/`'` with **all** dynamic fields escaped
   (severity/rule/status included).
3. USER-GUIDE §4.5 overclaimed → features **implemented** instead of trimming
   docs: web `1`–`7` + `r` keyboard shortcuts via `keydown`, error chips, `?days=`
   passthrough. §4.5 now matches code.
4. MCP `anki_approve_all_drafts` bypassed the human gate → now **refused
   without `confirm=true`** (tool schema + dispatch updated; test asserts both
   refusal and confirmed success). Single-card approve and `spool-triage`
   unchanged. → **D-13**.

**Minors**
- Server hardening: `%00`/null-byte, symlink escape, and IO races → 404 (never a
  500); `Cache-Control: no-store` on `/api/*`; `X-Content-Type-Options: nosniff`
  on all responses; fallback page when `index.html` (not just `web/`) is
  missing; exact `/api/data`/`/api/health` matching (`/api/datafoo` → 404);
  non-loopback `--host` prints a no-auth warning; 5 s TTL `PayloadCache` so 10 s
  polls don't re-scan the vault each request.
- Tests: `/api/data` and TUI `--print` are now **hermetic** (fixture DB +
  injectable `paths`/`gateway_factory` — no real Anki/vault reads); glyph
  contract XML-parsed via ElementTree (all 13 ids incl. `i-dot`, `viewBox` checked);
  asset scan case-insensitive, strips `xmlns`, catches single-quoted/protocol-
  relative hrefs, `<script`, `on*=` handlers, `<image`, `url(http…)`; new tests
  for `%00`, symlink escape, fallback page, days clamp.
- TUI: deck header aligned (`bar:<20`), width-adaptive deck column, `-` instead
  of `0.0%` at zero reviews, `j`/`k`/↑/↓ scrolling, guarded `curs_set`,
  `spool-triage`/`spool-sync-md` copy (test updated).
- `dash_data.collect_drafts` skips undecodable files (`UnicodeDecodeError`,
  `ValueError`) instead of failing the whole section.
- Decks views show "showing N of M" when `deck_retention` is truncated (web +
  TUI).
- `design-bundle.sh` Pack-A ready: packs `brand-notes.md` + `assets/icons/*`,
  preview generator scans all sprites with `([a-z]+-[a-z0-9-]+)` ids, README
  wording fixed.
- `pyproject.toml`: `anki-dashboard`/`anki-tui` moved under the backward-compat
  alias block. Brand SVGs: empty `<metadata>` stripped. `apc-bundle.sh` tree
  excludes `artifacts/`; `repo-tree.txt` regenerated. Doc counts refreshed
  (25 commands, 31 hub actions, 81 tests; complete-context Phase-4 section now
  says merged + dashboards live).

**Nits**: all addressed except PNG og/favicon conversion (loopback-only — noted,
not needed).

## Answers to neon's operator questions

1. **MCP gate:** bulk approval is now confirm-gated (D-13); per-card approve and
   `spool-triage` remain the review paths. Constitution §1 enforced in code.
2. **§4.5 features:** implemented in code (keys, chips, `?days=`); docs kept.
3. **`--host`:** loopback default stays; non-loopback bind now prints a loud
   no-auth warning at startup.

## Verification

- `python3 -m unittest discover -s tests` → **Ran 81 tests … OK** (was 80; +1
  net new hardening test, all dashboard/MCP tests hermetic now).
- Live smoke after merge on master: `/`, assets, `/api/data?days=7` and
  `?days=99999` → 200 JSON; `/api/datafoo` and `/index.html%00` → 404;
  `X-Content-Type-Options`/`Cache-Control` headers present.

## Diff

```diff
diff --git a/README.md b/README.md
index b384ea4..93f8126 100644
--- a/README.md
+++ b/README.md
@@ -1,6 +1,6 @@
 # Polymath & Polyglot Agentic Anki Blueprint (Arch Linux + Omarchy Quattro)
 
-> **Start here for day-to-day usage:** [docs/guide/USER-GUIDE.md](file:///home/lukexodus/projects/spool/docs/guide/USER-GUIDE.md) — the daily loop (capture → triage → sync → pull → stats), all 15 commands, and how it works under the hood.
+> **Start here for day-to-day usage:** [docs/guide/USER-GUIDE.md](file:///home/lukexodus/projects/spool/docs/guide/USER-GUIDE.md) — the daily loop (capture → triage → sync → pull → stats), all 25 commands, and how it works under the hood.
 
 > *Understand first in Markdown, PDF, or EPUB. Let Loom Shuttle synthesize draft `.cards.md` files at zero API cost. Approve only what you want to remember, then sync bidirectionally into Anki.*
 
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index c2227ef..1d37c75 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -65,7 +65,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (32 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (81 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
 
@@ -141,13 +141,14 @@ This project is coordinated by Luke relaying work between two distinct entities:
 
 ## 6. Open Items & Active Risks
 
-- **Phase 4 in progress** (`docs/tasks/status.md`): 4a analytics (FUT-006 stats,
-  FUT-009 doctor) and 4b hygiene (FUT-007 pull, FUT-012 deck-merge, FUT-015
-  conflicts) are `done` on branches `task/FUT-006` → `task/FUT-007` (stacked —
-  merge in that order). Next: 4c drafting friction (FUT-014 MCP write tools,
-  FUT-005 vault context, FUT-008 card linter), then 4d/4e (FUT-003 leech sweep,
-  FUT-010 bar nudges, FUT-011 review TUI, FUT-001 loom hooks, FUT-002 image
-  occlusion, FUT-004 polyglot audio).
+- **Phase 4+ done and merged on master** (`docs/tasks/status.md`): analytics
+  (FUT-006/009), two-way pull + conflicts (FUT-007/015), deck-merge (FUT-012),
+  MCP write tools (FUT-014), vault-context leech doctor (FUT-005), linter
+  (FUT-008), leech sweep (FUT-003), bar nudges (FUT-010), review TUI
+  (FUT-011), loom hook (FUT-001), image occlusion (FUT-002), plus the
+  dashboard pair: `spool-dashboard` (web, :8090) + `spool-tui` (curses) with
+  designer brand art (DASH-001…004). Open: FUT-004 polyglot audio models,
+  DASH-004 future asset packs.
 - **Deployment lag:** `~/.local/bin/anki-*` symlinks track the master checkout;
   new Phase 4 tools are not on PATH until the branches merge and
   `scripts/install-bin.sh` runs. `pip install -e .` is PEP 668-blocked on this
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 4c9eca1..480b912 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -1,6 +1,4 @@
 .
-├── artifacts
-│   └── files.zip
 ├── bin
 │   ├── anki-add-card.sh
 │   ├── anki-due.sh
@@ -32,7 +30,9 @@
 │   │   ├── DASH-002-claude-brand-graphics.md
 │   │   ├── DASH-002-vibe-asset-prompt.md
 │   │   ├── DASH-003-vibe-web-asset-pipeline.md
+│   │   ├── DASH-004-vibe-future-assets-spec.md
 │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
+│   │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.md
 │   │   ├── FUT-002-vibe-image-occlusion.md
 │   │   ├── FUT-003-vibe-phase4d-nudges-sweep.md
 │   │   ├── FUT-006-vibe-stats-doctor-core.md
@@ -65,7 +65,9 @@
 │   ├── DASH-002-claude-brand-graphics.patch
 │   ├── DASH-002-vibe-asset-prompt.patch
 │   ├── DASH-003-vibe-web-asset-pipeline.patch
+│   ├── DASH-004-vibe-future-assets-spec.patch
 │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
+│   ├── DOCS-002-vibe-dashboard-tui-usage-docs.patch
 │   ├── FUT-002-vibe-image-occlusion.patch
 │   ├── FUT-003-vibe-phase4d-nudges-sweep.patch
 │   ├── FUT-006-vibe-stats-doctor-core.patch
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index 4586ea9..c21ff3a 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -118,3 +118,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 
 - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
 - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-13]** Neon review (REV-001) fixes: hardened dashboard server, working `?days=`, rendered degradation, MCP bulk-approve gate.
+- **Date / Session:** 2026-11-30 (task REV-001, in response to the independent neon review of master `ddeda9f`)
+- **Decision:** (1) `dashboard.py` honors `/api/data?days=N` per request (clamped 1–3650, CLI `--days` is only the default), matches `/api/*` routes exactly, guards path resolution against null bytes/symlink escapes/IO races (404, never a stack trace), sends `Cache-Control: no-store` on API + `X-Content-Type-Options: nosniff` everywhere, falls back to the inline JSON page when `index.html` is missing, warns on non-loopback `--host`, and TTL-caches payloads 5 s so 10 s polls don't re-scan the vault. (2) Web UI now matches USER-GUIDE §4.5: `1`–`7`/`r` keyboard shortcuts, per-section error chips for degraded payloads, `?days=` passthrough, "showing N of M" on truncated decks, `esc()` covers quotes and all dynamic fields are escaped, `poll()` checks `r.ok`. (3) TUI: aligned deck header, width-adaptive columns, `-` instead of `0.0%` at zero reviews, section error lines, `j`/`k`/↑/↓ scrolling, guarded `curs_set`, `spool-*` copy, hermetic `paths=` injection. (4) **MCP `anki_approve_all_drafts` now requires `confirm=true`** — LEARNING-CONSTITUTION §1's human review gate is not bypassable by a bulk call; single-card `anki_approve_draft` and `spool-triage` remain the review paths. (5) `collect_drafts` skips undecodable files instead of failing the section. (6) Tests: hermetic `/api/data` via handler injection, XML-parsed glyph contract incl. `i-dot`, stronger remote-URL/script/event-handler scan, `%00`/symlink/fallback hardening tests; 81/81 OK.
+- **Reasoning:** The review's majors were real (docs promised unimplemented behavior; the server had a null-byte 500 and no API cache-headers); code was treated as authoritative and the features were implemented rather than the docs trimmed. The MCP gate question is answered conservatively per the constitution.
+- **Affects:** `src/spool/dashboard.py`, `src/spool/web/app.js`, `src/spool/tui.py`, `src/spool/dash_data.py`, `src/spool/mcp_server.py`, `tests/test_dashboard.py`, `tests/test_phase4c.py`, `scripts/design-bundle.sh`, `scripts/apc-bundle.sh`, `pyproject.toml`, brand SVGs (metadata stripped), `docs/guide/USER-GUIDE.md`, `docs/context/complete-context.md`, `README.md`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-13 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 39f48a9..c61bd91 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -1,6 +1,6 @@
 # Spool User Guide — Daily Workflow & How It Works
 
-> *Everything you need to run spool day-to-day: the draft → triage → sync → review loop, all 15 commands, the machine interfaces (bar widget, MCP), and an explanation of the machinery underneath.*
+> *Everything you need to run spool day-to-day: the draft → triage → sync → review loop, all 25 commands, the machine interfaces (bar widget, MCP), and an explanation of the machinery underneath.*
 
 Companion docs: [Two-Way Sync Guide](TWO-WAY-SYNC-GUIDE.md) · [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md) · [Study Profiles Guide](STUDY-PROFILES-GUIDE.md) · [Summrize Guide](SUMMRIZE-GUIDE.md) · [Core Architecture](../specs/phase4-core-architecture.md) (`[D-04]`) · [Learning Constitution](../specs/LEARNING-CONSTITUTION.md)
 
@@ -43,7 +43,7 @@ read/understand (vault, PDF, loom weave)
   anki-stats / anki-doctor            verify retention & stack health
 ```
 
-Quick start in one command: **`anki-hub`** — a single fzf palette listing all 20 actions (drafting, triage, sync, pull, stats, doctor, profiles, scraping).
+Quick start in one command: **`anki-hub`** — a single fzf palette listing all 31 actions (drafting, triage, sync, pull, stats, doctor, profiles, scraping).
 
 ### Step by step
 
@@ -60,7 +60,7 @@ Quick start in one command: **`anki-hub`** — a single fzf palette listing all
 
 Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift), `anki-deck-merge` (tier consolidation plan), `anki-bridge` (cross-domain synthesis cards), `anki-shadow` (speaking drills).
 
-## 3. Command reference (all 15)
+## 3. Command reference (all 25)
 
 | Command | One-liner | Writes? |
 | :--- | :--- | :--- |
@@ -176,7 +176,7 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 
 **Web UI** — tabs `1..7` / click: **Overview** (KPIs: due, new, cards, drafts, leeches, doctor fail, lint err/warn; top-12 retention vs tier target; doctor; forecast), **Decks**, **Forecast** (7-day workload), **Leeches**, **Drafts**, **Doctor**, **Lint**. The page polls `/api/data` every 10 s (plus `?days=N`), shows a source/scheduler badge (`ankiconnect`/`sqlite-ro`, `fsrs`), and each section degrades independently with an error chip when Anki is closed. Routes: `/` (static UI from `src/spool/web/`), `/api/data`, `/api/health`, `/favicon.ico`. Serving is path-traversal-guarded; if `web/` is missing the server falls back to a tiny inline page that still serves the JSON API.
 
-**TUI** — keys `1`–`7` switch views, `Tab` cycles, `r` refresh, `q` quit; `--print [--screen VIEW]` renders one frame without a TTY (used by tests and scripts). Views mirror the web tabs.
+**TUI** — keys `1`–`7` switch views, `Tab` cycles, `r` refresh, `j`/`k` or ↑/↓ scroll, `q` quit; `--print [--screen VIEW]` renders one frame without a TTY (used by tests and scripts). Views mirror the web tabs.
 
 **Constitution pointers in the UI** (pinned by tests): drafts render as *“approve via spool-triage · sync via spool-sync-md”* (human approval gate, LEARNING-CONSTITUTION §1), and the leeches views carry the Law 5 framing — *leech = card-design/comprehension bug, not learner failure — diagnose & repair via `spool-leech-doctor`*.
 
@@ -200,5 +200,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ## 6. Testing
 
 ```bash
-python3 -m unittest discover -s tests -v    # 32 tests, hermetic (mock servers + fixture DBs)
+python3 -m unittest discover -s tests -v    # 81 tests, hermetic (mock servers + fixture DBs)
 ```
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index d4b2682..43804e6 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -72,6 +72,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
 | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
 | DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
+| REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
diff --git a/pyproject.toml b/pyproject.toml
index 31caa48..27e8912 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -37,8 +37,6 @@ spool-image-occlusion = "spool.image_occlusion:main"
 spool-due = "spool.due:main"  # NOTE: no anki-due alias — would clobber legacy ~/.local/bin/anki-due
 spool-dashboard = "spool.dashboard:main"
 spool-tui = "spool.tui:main"
-anki-dashboard = "spool.dashboard:main"
-anki-tui = "spool.tui:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
@@ -63,6 +61,8 @@ anki-review = "spool.review:main"
 anki-yomitan = "spool.yomitan:main"
 anki-loom-hook = "spool.loom_hook:main"
 anki-image-occlusion = "spool.image_occlusion:main"
+anki-dashboard = "spool.dashboard:main"
+anki-tui = "spool.tui:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/spool"]
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 703e935..eb4bc39 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -241,7 +241,7 @@ PROFILE="${PROFILE:-core}"
 # Auto-update docs/context/repo-tree.txt if tree is available
 if command -v tree >/dev/null 2>&1; then
   mkdir -p docs/context
-  tree -I ".git|.venv|venv|__pycache__|*.egg-info|node_modules|dist|build|bundles|*.tar.gz|*.log" --dirsfirst --noreport > docs/context/repo-tree.txt
+  tree -I ".git|.venv|venv|__pycache__|*.egg-info|node_modules|dist|build|bundles|artifacts|*.tar.gz|*.log" --dirsfirst --noreport > docs/context/repo-tree.txt
 fi
 
 # Select profile array
diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
index 8f22ac2..03c7f57 100755
--- a/scripts/design-bundle.sh
+++ b/scripts/design-bundle.sh
@@ -51,6 +51,12 @@ SPEC="$REPO_ROOT/docs/specs/brand-assets-roadmap.md"
 [[ -f "$SPEC" ]] && cp "$SPEC" "$STAGE/prompt/FUTURE-ASSETS-SPEC.md"
 cp "$WEB/index.html" "$WEB/app.js" "$WEB/styles.css" "$STAGE/spool-web/"
 cp "$BRAND"/*.svg "$STAGE/spool-web/assets/brand/"
+cp "$BRAND"/brand-notes.md "$STAGE/spool-web/assets/brand/" 2>/dev/null || true
+# REV-001: future icon packs (assets/icons/, e.g. tools.svg) ship too, if present
+if [[ -d "$WEB/assets/icons" ]]; then
+  mkdir -p "$STAGE/spool-web/assets/icons"
+  cp "$WEB"/assets/icons/* "$STAGE/spool-web/assets/icons/" 2>/dev/null || true
+fi
 cp "$REPO_ROOT/src/spool/dashboard.py" "$STAGE/spool-code/"
 cp "$REPO_ROOT/src/spool/tui.py" "$STAGE/spool-code/"
 
@@ -93,7 +99,7 @@ Everything needed to design spool's dashboard brand assets.
 | :--- | :--- |
 | `prompt/DASH-002-WEB-ASSETS-PROMPT.md` | **The task.** Read this first; it is the authoritative spec. |
 | `prompt/FUTURE-ASSETS-SPEC.md` | Forward-looking inventory of icons/graphics for future features (Pack A–F) — use when the task is not the shipped brand |
-| `spool-web/` | The live dashboard frontend. `assets/brand/*.svg` are **placeholders you replace** — same file names, same glyph ids. |
+| `spool-web/` | The live dashboard frontend. `assets/brand/` holds the shipped brand art (frozen contract); `assets/icons/` is where future packs (e.g. `tools.svg` `t-*` glyphs) go. |
 | `spool-code/dashboard.py` | How the files are served (static from `src/spool/web/`, `/favicon.ico` → `favicon-dark.svg`). |
 | `spool-code/tui.py` | spool's curses TUI — same `◈` header mark; glyphs must feel consistent with it. |
 | `loom-reference/brand/` | loom's brand SVGs (mark / wordmark / app icon, dark+light). spool is loom's cousin: borrow the *structure*, not the hue. |
@@ -115,19 +121,22 @@ Return each as complete SVG source. The operator drops them in place and runs
 EOF
 
 # --- preview page (generated from the real brand dir) -----------------------
-python3 - "$BRAND" "$STAGE/reference/brand-preview.html" <<'PY'
+python3 - "$STAGE/spool-web/assets" "$STAGE/reference/brand-preview.html" <<'PY'
 import re
 import sys
 from pathlib import Path
 
-brand, out = Path(sys.argv[1]), Path(sys.argv[2])
-glyphs = (brand / "glyphs.svg").read_text(encoding="utf-8")
-ids = re.findall(r'<symbol id="(i-[a-z]+)"', glyphs)
+assets, out = Path(sys.argv[1]), Path(sys.argv[2])
+sprites = sorted(assets.rglob("*.svg"))
+# REV-001: any sprite (brand i-*, future icons t-*), hyphenated ids included
+by_file = {f: re.findall(r'<symbol id="([a-z]+-[a-z0-9-]+)"', f.read_text(encoding="utf-8"))
+           for f in sprites if "<symbol" in f.read_text(encoding="utf-8")}
 
 def glyph_row() -> str:
     cells = "".join(
-        f'<figure><svg class="gi"><use href="../spool-web/assets/brand/glyphs.svg#{g}"/></svg>'
-        f"<figcaption>{g}</figcaption></figure>" for g in ids)
+        f'<figure><svg class="gi"><use href="../spool-web/assets/{f.relative_to(assets)}#{g}"/></svg>'
+        f"<figcaption>{g}</figcaption></figure>"
+        for f, ids in by_file.items() for g in ids)
     return f'<div class="row">{cells}</div>'
 
 html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
@@ -165,7 +174,7 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
 </section>
 """
 out.write_text(html, encoding="utf-8")
-print(f"preview: {len(ids)} glyphs")
+print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites")
 PY
 
 # --- manifest ---------------------------------------------------------------
diff --git a/src/spool/dash_data.py b/src/spool/dash_data.py
index e3db918..363aa9c 100755
--- a/src/spool/dash_data.py
+++ b/src/spool/dash_data.py
@@ -37,8 +37,8 @@ def collect_drafts(paths: Paths, limit: int = 20) -> Dict[str, Any]:
     for f in files:
         try:
             meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
-        except OSError:
-            continue
+        except (OSError, UnicodeDecodeError, ValueError):
+            continue  # REV-001: unreadable/invalid file degrades to skip, not section failure
         for i, raw in enumerate(sync_md.split_card_blocks(body)):
             card = sync_md.parse_card_block(raw, i, meta)
             if card.status == "draft":
diff --git a/src/spool/dashboard.py b/src/spool/dashboard.py
index 24ed730..2b392af 100755
--- a/src/spool/dashboard.py
+++ b/src/spool/dashboard.py
@@ -8,6 +8,12 @@ styles.css, assets/brand/*) plus a JSON API (`/api/data`) backed by
 dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
 The page polls /api/data every 10s. If `web/` is missing (e.g. a wheel built
 without assets) a tiny inline fallback still exposes the JSON API.
+
+Hardening (REV-001): query-string `?days=` is honored per request (clamped),
+`/api/*` routes match exactly, path resolution is guarded against null bytes /
+symlink escapes / IO races, API responses are `Cache-Control: no-store`, all
+responses carry `X-Content-Type-Options: nosniff`, and /api/data payloads are
+TTL-cached (5s) so 10s polls don't re-scan the vault every request.
 """
 
 from __future__ import annotations
@@ -22,14 +28,18 @@ if _SRC_ROOT not in _sys.path:
 import argparse
 import json
 import sys
+import threading
+import time
 from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
-from typing import Any, Dict, Optional
-from urllib.parse import unquote, urlsplit
+from typing import Any, Callable, Dict, Optional
+from urllib.parse import parse_qs, unquote, urlsplit
 
-from spool.core.paths import default_paths
+from spool.core.paths import Paths, default_paths
 from spool.dash_data import build_gateway, collect_dashboard
 
 DEFAULT_PORT = 8090
+MAX_DAYS = 3650
+CACHE_TTL = 5.0  # seconds; the page polls every 10s
 
 WEB_DIR = _Path(__file__).resolve().parent / "web"
 
@@ -54,7 +64,34 @@ FALLBACK_HTML = """<!doctype html><meta charset="utf-8"><title>spool dashboard</
 </body>"""
 
 
-def make_handler(days: int):
+class PayloadCache:
+    """Tiny thread-safe TTL cache for /api/data payloads."""
+
+    def __init__(self, ttl: float = CACHE_TTL) -> None:
+        self.ttl = ttl
+        self._lock = threading.Lock()
+        self._key: Optional[tuple] = None
+        self._ts = 0.0
+        self._value: Any = None
+
+    def get(self, key: tuple, factory: Callable[[], Any]) -> Any:
+        with self._lock:
+            if self._key == key and (time.monotonic() - self._ts) < self.ttl and self._value is not None:
+                return self._value
+            value = factory()
+            self._key, self._ts, self._value = key, time.monotonic(), value
+            return value
+
+
+def make_handler(days: int, paths: Optional[Paths] = None,
+                 gateway_factory: Optional[Callable[[], Any]] = None,
+                 cache: Optional[PayloadCache] = None):
+    """Build the request handler. `paths`/`gateway_factory` are injectable so
+    tests can serve /api/data hermetically from fixture DBs (REV-001)."""
+    paths = paths or default_paths()
+    gateway_factory = gateway_factory or build_gateway
+    cache = cache or PayloadCache()
+
     class Handler(BaseHTTPRequestHandler):
         def log_message(self, fmt, *args) -> None:
             return
@@ -64,6 +101,8 @@ def make_handler(days: int):
             self.send_response(code)
             self.send_header("Content-Type", "application/json; charset=utf-8")
             self.send_header("Content-Length", str(len(body)))
+            self.send_header("Cache-Control", "no-store")
+            self.send_header("X-Content-Type-Options", "nosniff")
             self.end_headers()
             self.wfile.write(body)
 
@@ -72,33 +111,48 @@ def make_handler(days: int):
             self.send_header("Content-Type", ctype)
             self.send_header("Content-Length", str(len(body)))
             self.send_header("Cache-Control", "no-store" if no_store else "max-age=300")
+            self.send_header("X-Content-Type-Options", "nosniff")
             self.end_headers()
             self.wfile.write(body)
 
         def _serve_web(self, rel: str) -> None:
             """Serve a file from WEB_DIR with path-traversal guard; 404 otherwise."""
-            rel = unquote(rel).lstrip("/")
-            if rel == "index.html" and not WEB_DIR.is_dir():
-                self._file(FALLBACK_HTML.encode("utf-8"), MIME[".html"], no_store=True)
-                return
-            candidate = (WEB_DIR / rel).resolve()
-            if not candidate.is_relative_to(WEB_DIR.resolve()) or not candidate.is_file():
+            try:
+                rel = unquote(rel).lstrip("/")
+                if rel == "index.html" and not (WEB_DIR / "index.html").is_file():
+                    self._file(FALLBACK_HTML.encode("utf-8"), MIME[".html"], no_store=True)
+                    return
+                candidate = (WEB_DIR / rel).resolve()
+                if not candidate.is_relative_to(WEB_DIR.resolve()) or not candidate.is_file():
+                    self._json({"error": "not found"}, 404)
+                    return
+                body = candidate.read_bytes()
+            except (ValueError, OSError):
+                # null bytes (%00), symlink escapes, IO races -> never leak, just 404
                 self._json({"error": "not found"}, 404)
                 return
             ctype = MIME.get(candidate.suffix.lower(), "application/octet-stream")
-            self._file(candidate.read_bytes(), ctype, no_store=candidate.suffix.lower() == ".html")
+            self._file(body, ctype, no_store=candidate.suffix.lower() == ".html")
 
         def do_GET(self) -> None:
-            path = urlsplit(self.path).path
+            split = urlsplit(self.path)
+            path = split.path
             if path in ("/", "/index.html"):
                 self._serve_web("index.html")
             elif path == "/favicon.ico":
                 self._serve_web("assets/brand/favicon-dark.svg")
-            elif path.startswith("/api/health"):
+            elif path == "/api/health":
                 self._json({"ok": True})
-            elif path.startswith("/api/data"):
-                gw = build_gateway()
-                self._json(collect_dashboard(gw, default_paths(), days=days))
+            elif path == "/api/data":
+                q_days = parse_qs(split.query).get("days")
+                req_days = days
+                if q_days:
+                    try:
+                        req_days = max(1, min(MAX_DAYS, int(q_days[0])))
+                    except (ValueError, IndexError):
+                        req_days = days
+                self._json(cache.get(("data", req_days), lambda: collect_dashboard(
+                    gateway_factory(), paths, days=req_days)))
             else:
                 self._serve_web(path)
 
@@ -112,13 +166,15 @@ def build_parser() -> argparse.ArgumentParser:
     )
     p.add_argument("--host", default="127.0.0.1")
     p.add_argument("--port", type=int, default=DEFAULT_PORT)
-    p.add_argument("--days", type=int, default=30, help="revlog window for stats (default 30)")
+    p.add_argument("--days", type=int, default=30, help="default revlog window for stats (default 30; /api/data?days=N overrides per request)")
     p.add_argument("--once", action="store_true", help="serve one request then exit (testing)")
     return p
 
 
 def main(argv: Optional[list] = None) -> int:
     args = build_parser().parse_args(argv)
+    if args.host not in ("127.0.0.1", "localhost", "::1"):
+        print(f"spool-dashboard: WARNING binding non-loopback {args.host} — the dashboard has no auth", flush=True)
     server = ThreadingHTTPServer((args.host, args.port), make_handler(args.days))
     print(f"spool-dashboard on http://{args.host}:{args.port} (Ctrl-C to stop)", flush=True)
     try:
diff --git a/src/spool/mcp_server.py b/src/spool/mcp_server.py
index 081b051..ffce4e5 100755
--- a/src/spool/mcp_server.py
+++ b/src/spool/mcp_server.py
@@ -260,7 +260,19 @@ def approve_draft(file: str, index: int, scan_roots: Optional[List[str]] = None)
     return res
 
 
-def approve_all_drafts(scan_roots: Optional[List[str]] = None) -> Dict[str, Any]:
+def approve_all_drafts(scan_roots: Optional[List[str]] = None,
+                       confirm: bool = False) -> Dict[str, Any]:
+    """Approve ALL drafts at once.
+
+    LEARNING-CONSTITUTION §1: human review before Anki sync is mandatory, so a
+    bulk approve is refused unless the caller explicitly passes confirm=True
+    (REV-001 / decision D-13). Prefer `spool-triage` for interactive review or
+    `anki_approve_draft` per card.
+    """
+    if not confirm:
+        return {"approved": 0, "refused": True,
+                "reason": "bulk approval requires confirm=True (LEARNING-CONSTITUTION §1 human gate); "
+                          "use spool-triage or approve drafts one by one"}
     out = list_drafts(scan_roots=scan_roots, limit=500)
     n = 0
     for d in out["drafts"]:
@@ -397,8 +409,9 @@ TOOLS = [
     },
     {
         "name": "anki_approve_all_drafts",
-        "description": "Approve every pending draft (status: draft -> approved). Explicit bulk approval — prefer reviewing via anki-triage first.",
-        "inputSchema": {"type": "object", "properties": {"scan_roots": {"type": "array", "items": {"type": "string"}}}},
+        "description": "Approve every pending draft (status: draft -> approved). REFUSED without confirm=true — LEARNING-CONSTITUTION §1 human review gate; prefer spool-triage or anki_approve_draft per card.",
+        "inputSchema": {"type": "object", "properties": {"scan_roots": {"type": "array", "items": {"type": "string"}},
+                                                        "confirm": {"type": "boolean", "description": "must be true to bulk-approve"}}},
     },
     {
         "name": "anki_delete_draft",
@@ -520,7 +533,7 @@ def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
                 out = approve_draft(str(args["file"]), int(args["index"]),
                                     scan_roots=args.get("scan_roots"))
             elif name == "anki_approve_all_drafts":
-                out = approve_all_drafts(scan_roots=args.get("scan_roots"))
+                out = approve_all_drafts(scan_roots=args.get("scan_roots"), confirm=bool(args.get("confirm", False)))
             elif name == "anki_delete_draft":
                 out = delete_draft(str(args["file"]), int(args["index"]),
                                    scan_roots=args.get("scan_roots"))
diff --git a/src/spool/tui.py b/src/spool/tui.py
index 277e074..f6f3563 100755
--- a/src/spool/tui.py
+++ b/src/spool/tui.py
@@ -67,14 +67,20 @@ def render_overview(d: Dict[str, Any], width: int) -> List[str]:
     return lines
 
 
-def render_deck_rows(rows: List[Dict[str, Any]], width: int) -> List[str]:
-    out = [f"  {'DECK':<44} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  bar  {'AGAIN':>6} {'DUE':>4}"]
+def render_deck_rows(rows: List[Dict[str, Any]], width: int, total: Optional[int] = None) -> List[str]:
+    deck_w = max(20, min(44, width - 70))  # REV-001: adapt to terminal width
+    note = f"  (showing {len(rows)} of {total})" if total is not None and total > len(rows) else ""
+    out = [note, f"  {'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  {'bar':<20} {'AGAIN':>6} {'DUE':>4}"] if note else [
+        f"  {'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  {'bar':<20} {'AGAIN':>6} {'DUE':>4}"]
     for r in rows:
         bar = "#" * int(round((r.get("retention") or 0) * 20))
+        rev = r.get("reviews", 0)
+        ret = _pct(r.get("retention")) if rev else "-"      # REV-001: no reviews -> "-"
+        again = _pct(r.get("again_rate")) if rev else "-"
         out.append(
-            f"  {r['deck'][:44]:<44} {str(r.get('tier') or ''):<10} "
-            f"{_pct(r.get('target_retention')):>6} {r.get('reviews', 0):>5} "
-            f"{_pct(r.get('retention')):>6}  {bar:<20} {_pct(r.get('again_rate')):>6} {r.get('due_now', 0):>4}"
+            f"  {r['deck'][:deck_w]:<{deck_w}} {str(r.get('tier') or ''):<10} "
+            f"{_pct(r.get('target_retention')):>6} {rev:>5} "
+            f"{ret:>6}  {bar:<20} {again:>6} {r.get('due_now', 0):>4}"
         )
     return out
 
@@ -109,7 +115,7 @@ def render_draft_rows(dr: Dict[str, Any], width: int) -> List[str]:
            f"  {'FILE':<30} {'#':>3} {'DECK':<24} PREVIEW"]
     for x in dr.get("top") or []:
         out.append(f"  {Path(x['file']).name[:30]:<30} {x['index'] + 1:>3} {str(x.get('deck', ''))[:24]:<24} {str(x.get('preview', ''))[:60]}")
-    out.append("  (approve: anki-triage · sync: anki-sync-md)")
+    out.append("  (approve: spool-triage · sync: spool-sync-md — human approval gate)")
     return out
 
 
@@ -136,7 +142,8 @@ def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
     if view == "overview":
         body = render_overview(d, width)
     elif view == "decks":
-        body = render_deck_rows(d.get("stats", {}).get("deck_retention") or [], width)
+        st = d.get("stats") or {}
+        body = render_deck_rows(st.get("deck_retention") or [], width, total=st.get("deck_retention_total"))
     elif view == "forecast":
         body = render_forecast_rows(d.get("stats", {}).get("forecast") or [], width)
     elif view == "leeches":
@@ -150,6 +157,11 @@ def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
         body = render_lint_rows(d.get("lint") or {}, width)
     else:
         body = ["unknown view"]
+    # REV-001: surface per-section degradation (dash_data emits {"error": ...})
+    for name in ("nudge", "stats", "doctor", "lint", "drafts"):
+        sec = d.get(name)
+        if isinstance(sec, dict) and sec.get("error"):
+            body = [f"  ! {name}: {sec['error']}"] + body
     return header + body
 
 
@@ -166,10 +178,11 @@ def build_parser() -> argparse.ArgumentParser:
     return p
 
 
-def main(argv: Optional[List[str]] = None) -> int:
+def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None) -> int:
     args = build_parser().parse_args(argv)
-    gw = build_gateway()
-    data = collect_dashboard(gw, default_paths(), days=args.days)
+    paths = paths or default_paths()  # REV-001: injectable for hermetic tests
+    gw = build_gateway(paths)
+    data = collect_dashboard(gw, paths, days=args.days)
     if args.print:
         width = 110
         for line in render_view(args.screen, data, width):
@@ -183,16 +196,21 @@ def main(argv: Optional[List[str]] = None) -> int:
 
     def run(stdscr):
         import curses as c
-        c.curs_set(0)
-        state = {"idx": view_idx, "data": data}
         def refresh():
-            gw2 = build_gateway()
-            state["data"] = collect_dashboard(gw2, default_paths(), days=args.days)
+            gw2 = build_gateway(paths)
+            state["data"] = collect_dashboard(gw2, paths, days=args.days)
+            state["off"] = 0
+        state = {"idx": view_idx, "data": data, "off": 0}
+        try:
+            c.curs_set(0)  # REV-001: not all terminals support cursor visibility
+        except Exception:
+            pass
         while True:
             stdscr.erase()
             h, w = stdscr.getmaxyx()
             lines = render_view(VIEWS[state["idx"]], state["data"], w)
-            for i, line in enumerate(lines[: h - 1]):
+            vis = lines[state["off"]: max(state["off"], h - 1 + state["off"])]  # REV-001: scroll window
+            for i, line in enumerate(vis[: h - 1]):
                 try:
                     stdscr.addnstr(i, 0, line, w - 1)
                 except Exception:
@@ -204,13 +222,17 @@ def main(argv: Optional[List[str]] = None) -> int:
             elif ch == ord("r"):
                 refresh()
             elif ch == ord("\t") or ch == c.KEY_RIGHT:
-                state["idx"] = (state["idx"] + 1) % len(VIEWS)
+                state["idx"] = (state["idx"] + 1) % len(VIEWS); state["off"] = 0
             elif ch == c.KEY_LEFT:
-                state["idx"] = (state["idx"] - 1) % len(VIEWS)
+                state["idx"] = (state["idx"] - 1) % len(VIEWS); state["off"] = 0
+            elif ch in (c.KEY_DOWN, ord("j")):
+                state["off"] = min(max(0, len(lines) - (h - 1)), state["off"] + 1)
+            elif ch in (c.KEY_UP, ord("k")):
+                state["off"] = max(0, state["off"] - 1)
             elif ord("1") <= ch <= ord("9"):
                 i = ch - ord("1")
                 if i < len(VIEWS):
-                    state["idx"] = i
+                    state["idx"] = i; state["off"] = 0
 
     curses.wrapper(run)
     return 0
diff --git a/src/spool/web/app.js b/src/spool/web/app.js
index 4571052..9fa1809 100644
--- a/src/spool/web/app.js
+++ b/src/spool/web/app.js
@@ -1,31 +1,36 @@
 const TABS=[["overview","Overview","i-overview"],["decks","Decks","i-decks"],["forecast","Forecast","i-forecast"],["leeches","Leeches","i-leeches"],["drafts","Drafts","i-drafts"],["doctor","Doctor","i-doctor"],["lint","Lint","i-lint"]];
-let data=null,tab="overview";
+let data=null,tab="overview",lastOk=null;
 const $=id=>document.getElementById(id);
-function esc(s){return String(s??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
+function esc(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
 function pct(x){return x==null?"-":(x*100).toFixed(1)+"%"}
-function glyph(id){return `<svg class="gi" aria-hidden="true"><use href="/assets/brand/glyphs.svg#${id}"/></svg>`}
+function glyph(id){return `<svg class="gi" aria-hidden="true"><use href="/assets/brand/glyphs.svg#${esc(id)}"/></svg>`}
+// REV-001: per-section degradation chip — dash_data emits {error: "…"} on section failure
+function errChip(sec,name){return sec&&sec.error?`<p class="error">${esc(name)}: ${esc(sec.error)}</p>`:""}
 function renderTabs(){const n=$("tabs");n.innerHTML="";for(const[id,label,icon]of TABS){const b=document.createElement("button");b.innerHTML=glyph(icon)+esc(label);b.className=id===tab?"on":"";b.onclick=()=>{tab=id;renderTabs();render()};n.appendChild(b)}}
 function kpi(k,v){return `<div class="kpi"><div class="v">${v}</div><div class="k">${k}</div></div>`}
 function render(){
  if(!data)return;const v=$("view");const d=data;
- $("src").textContent=`source: ${d.source} · scheduler: ${d.scheduler}`;
- $("ts").textContent=new Date(d.generated_at*1000).toLocaleTimeString();
+ $("src").textContent=`source: ${d.source??"?"} · scheduler: ${d.scheduler??"?"}`;
+ $("ts").textContent=new Date((d.generated_at??0)*1000).toLocaleTimeString()+(lastOk?` · ok ${lastOk}`:"");
  if(tab==="overview"){
   const n=d.nudge||{},s=d.stats||{},dr=d.drafts||{},dc=(d.doctor&&d.doctor.counts)||{},li=(d.lint&&d.lint.counts)||{};
-  v.innerHTML=`<div class="kpis">`+kpi("due now",n.due??"-")+kpi("new",s.new_now??"-")+kpi("cards",s.total_cards??"-")+kpi("drafts",dr.drafts??0)+kpi("leeches",(n.leeches||[]).length)+kpi("doctor fail",dc.fail??0)+kpi("lint err/warn",(li.error??0)+"/"+(li.warn??0))+`</div>`
+  v.innerHTML=errChip(d.nudge,"nudge")+errChip(d.stats,"stats")+errChip(d.drafts,"drafts")+errChip(d.doctor,"doctor")+errChip(d.lint,"lint")
+   +`<div class="kpis">`+kpi("due now",n.due??"-")+kpi("new",s.new_now??"-")+kpi("cards",s.total_cards??"-")+kpi("drafts",dr.drafts??0)+kpi("leeches",(n.leeches||[]).length)+kpi("doctor fail",dc.fail??0)+kpi("lint err/warn",(li.error??0)+"/"+(li.warn??0))+`</div>`
    +`<h2>retention vs tier target (top decks by reviews)</h2>`+deckTable((s.deck_retention||[]).slice(0,12))
    +`<h2>doctor</h2>`+doctorTable(d.doctor)
    +`<h2>forecast</h2>`+forecastTable(s.forecast||[]);
- }else if(tab==="decks"){v.innerHTML=`<h2>all decks (${d.stats.deck_retention_total??"?"})</h2>`+deckTable(d.stats.deck_retention||[])}
- else if(tab==="forecast"){v.innerHTML=`<h2>workload forecast</h2>`+forecastTable(d.stats.forecast||[])}
- else if(tab==="leeches"){const l=(d.nudge&&d.nudge.leeches)||[];v.innerHTML=`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5) — diagnose &amp; repair (split · re-cue · contrast card · dual-coding · delete) via spool-leech-doctor</p><h2>retention alerts</h2>`+alertsTable(d.nudge.retention_alerts||[])}
- else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(x.file.split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via spool-triage · sync via spool-sync-md</p>`}
- else if(tab==="doctor"){v.innerHTML=`<h2>health checks</h2>`+doctorTable(d.doctor)}
- else if(tab==="lint"){const li=d.lint||{};v.innerHTML=`<h2>lint: ${li.counts.error??0} errors · ${li.counts.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${x.severity}">${x.severity.toUpperCase()}</td><td>${x.rule}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
+ }else if(tab==="decks"){const s=d.stats||{};const rows=s.deck_retention||[];const tot=s.deck_retention_total;const note=tot!=null&&tot>rows.length?`showing ${rows.length} of ${tot}`:`all ${rows.length}`;v.innerHTML=errChip(d.stats,"stats")+`<h2>decks (${note})</h2>`+deckTable(rows)}
+ else if(tab==="forecast"){v.innerHTML=errChip(d.stats,"stats")+`<h2>workload forecast</h2>`+forecastTable((d.stats||{}).forecast||[])}
+ else if(tab==="leeches"){const n=d.nudge||{};const l=n.leeches||[];v.innerHTML=errChip(d.nudge,"nudge")+`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5) — diagnose &amp; repair (split · re-cue · contrast card · dual-coding · delete) via spool-leech-doctor</p><h2>retention alerts</h2>`+alertsTable(n.retention_alerts||[])}
+ else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=errChip(d.drafts,"drafts")+`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(x.file.split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via spool-triage · sync via spool-sync-md (human approval gate)</p>`}
+ else if(tab==="doctor"){v.innerHTML=errChip(d.doctor,"doctor")+`<h2>health checks</h2>`+doctorTable(d.doctor)}
+ else if(tab==="lint"){const li=d.lint||{};const c=li.counts||{};v.innerHTML=errChip(d.lint,"lint")+`<h2>lint: ${c.error??0} errors · ${c.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${esc(x.severity)}">${esc(x.severity.toUpperCase())}</td><td>${esc(x.rule)}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
 }
 function deckTable(rows){return `<table><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th></th><th class="num">again</th><th class="num">due</th></tr>`+rows.map(r=>{const diff=r.target_retention!=null&&r.reviews>=20?r.retention-r.target_retention:null;const cls=diff==null?"":diff<-0.05?"fail":diff>0.02?"ok":"";return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(r.tier??"")}</td><td class="num">${r.target_retention!=null?pct(r.target_retention):"-"}</td><td class="num">${r.reviews}</td><td class="num ${cls}">${r.reviews?pct(r.retention):"-"}</td><td><div class="bar"><i style="width:${r.reviews?Math.round(r.retention*100):0}%"></i></div></td><td class="num">${r.reviews?pct(r.again_rate):"-"}</td><td class="num">${r.due_now}</td></tr>`}).join("")+`</table>`}
 function forecastTable(fc){return `<table><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th></th></tr>`+fc.map(f=>{const mx=Math.max(...fc.map(x=>x.due_reviews+x.due_new),1);return `<tr><td>${f.day_offset===0?"today":"+"+f.day_offset+"d"}</td><td class="num">${f.due_reviews}</td><td class="num">${f.due_new}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round((f.due_reviews+f.due_new)/mx*100)}%"></i></div></td></tr>`}).join("")+`</table>`}
 function alertsTable(al){if(!al.length)return `<p class="muted">none — good</p>`;return `<table><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr>`+al.map(a=>`<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${a.reviews}</td></tr>`).join("")+`</table>`}
-function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${r.status}">${glyph("i-"+r.status)}${r.status.toUpperCase()}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
-async function poll(){try{const r=await fetch("/api/data?days="+(new URLSearchParams(location.search).get("days")||30));data=await r.json();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}setTimeout(poll,10000)}
+function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${esc(r.status)}">${glyph("i-"+r.status)}${esc(r.status.toUpperCase())}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
+async function poll(){try{const q=new URLSearchParams(location.search);const days=q.get("days");const r=await fetch("/api/data"+(days?`?days=${encodeURIComponent(days)}`:""));if(!r.ok)throw new Error("HTTP "+r.status);data=await r.json();lastOk=new Date().toLocaleTimeString();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}setTimeout(poll,10000)}
+// REV-001: keyboard parity with the TUI — 1..7 switch tabs, r manual refresh
+document.addEventListener("keydown",e=>{if(e.key>="1"&&e.key<="7"){const i=+e.key-1;if(TABS[i]){tab=TABS[i][0];renderTabs();render()}}else if(e.key==="r"){poll()}});
 renderTabs();poll();
diff --git a/src/spool/web/assets/brand/favicon-dark.svg b/src/spool/web/assets/brand/favicon-dark.svg
index 6da1687..842251f 100644
--- a/src/spool/web/assets/brand/favicon-dark.svg
+++ b/src/spool/web/assets/brand/favicon-dark.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool"><title>spool</title><rect width="32" height="32" rx="7" fill="#14110f"/><rect x=".5" y=".5" width="31" height="31" rx="6.5" fill="none" stroke="#332c26"/><g transform="translate(16 16) scale(0.58) translate(-32 -32)"><path d="M20 14L44 20v7.6L20 21.6zM20 25L44 31v7.6L20 32.6zM20 36L44 42v7.6L20 43.6z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool"><title>spool</title><rect width="32" height="32" rx="7" fill="#14110f"/><rect x=".5" y=".5" width="31" height="31" rx="6.5" fill="none" stroke="#332c26"/><g transform="translate(16 16) scale(0.58) translate(-32 -32)"><path d="M20 14L44 20v7.6L20 21.6zM20 25L44 31v7.6L20 32.6zM20 36L44 42v7.6L20 43.6z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g></svg>
diff --git a/src/spool/web/assets/brand/favicon-light.svg b/src/spool/web/assets/brand/favicon-light.svg
index 48f2436..957af0c 100644
--- a/src/spool/web/assets/brand/favicon-light.svg
+++ b/src/spool/web/assets/brand/favicon-light.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool"><title>spool</title><rect width="32" height="32" rx="7" fill="#f3eee4"/><rect x=".5" y=".5" width="31" height="31" rx="6.5" fill="none" stroke="#cfc6b6"/><g transform="translate(16 16) scale(0.58) translate(-32 -32)"><path d="M20 14L44 20v7.6L20 21.6zM20 25L44 31v7.6L20 32.6zM20 36L44 42v7.6L20 43.6z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool"><title>spool</title><rect width="32" height="32" rx="7" fill="#f3eee4"/><rect x=".5" y=".5" width="31" height="31" rx="6.5" fill="none" stroke="#cfc6b6"/><g transform="translate(16 16) scale(0.58) translate(-32 -32)"><path d="M20 14L44 20v7.6L20 21.6zM20 25L44 31v7.6L20 32.6zM20 36L44 42v7.6L20 43.6z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g></svg>
diff --git a/src/spool/web/assets/brand/glyphs.svg b/src/spool/web/assets/brand/glyphs.svg
index ce1c9a2..b778ad7 100644
--- a/src/spool/web/assets/brand/glyphs.svg
+++ b/src/spool/web/assets/brand/glyphs.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="i-overview" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/></symbol><symbol id="i-decks" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5 20.5 8 12 12.5 3.5 8Z"/><path d="M3.5 12.2 12 16.7l8.5-4.5"/><path d="M3.5 16.4 12 20.9l8.5-4.5"/></symbol><symbol id="i-forecast" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.6" y="11.5" width="4.6" height="9" rx="1.2"/><rect x="9.7" y="3.5" width="4.6" height="17" rx="1.2"/><rect x="15.8" y="8" width="4.6" height="12.5" rx="1.2"/></symbol><symbol id="i-leeches" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.2C12 3.2 5.2 10.2 5.2 14.8a6.8 6.8 0 0 0 13.6 0C18.8 10.2 12 3.2 12 3.2Z"/></symbol><symbol id="i-drafts" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h4"/><path d="M13.5 3.5 18 8v1.5"/><path d="M13.5 3.5V8H18"/><path d="M20.1 12.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4-3.1.7.7-3.1 6.4-6.4a1.5 1.5 0 0 1 2.4.3Z"/></symbol><symbol id="i-doctor" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.6v8.8M7.6 12h8.8"/></symbol><symbol id="i-lint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8 21.2 19.8H2.8Z"/><path d="M12 9.6v3.6"/><circle cx="12" cy="16.5" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-pass" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M7.9 12.4 10.8 15.3 16.2 9.3"/></symbol><symbol id="i-warn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8 21.2 19.8H2.8Z"/><path d="M12 9.6v3.6"/><circle cx="12" cy="16.5" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-fail" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8.8 8.8 15.2 15.2M15.2 8.8 8.8 15.2"/></symbol><symbol id="i-info" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="7.9" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-skip" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8 12h8"/></symbol><symbol id="i-dot" viewBox="0 0 24 24" fill="currentColor" stroke="none"><circle cx="12" cy="12" r="4.5" fill="currentColor" stroke="none"/></symbol><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="i-overview" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/></symbol><symbol id="i-decks" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5 20.5 8 12 12.5 3.5 8Z"/><path d="M3.5 12.2 12 16.7l8.5-4.5"/><path d="M3.5 16.4 12 20.9l8.5-4.5"/></symbol><symbol id="i-forecast" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.6" y="11.5" width="4.6" height="9" rx="1.2"/><rect x="9.7" y="3.5" width="4.6" height="17" rx="1.2"/><rect x="15.8" y="8" width="4.6" height="12.5" rx="1.2"/></symbol><symbol id="i-leeches" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.2C12 3.2 5.2 10.2 5.2 14.8a6.8 6.8 0 0 0 13.6 0C18.8 10.2 12 3.2 12 3.2Z"/></symbol><symbol id="i-drafts" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h4"/><path d="M13.5 3.5 18 8v1.5"/><path d="M13.5 3.5V8H18"/><path d="M20.1 12.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4-3.1.7.7-3.1 6.4-6.4a1.5 1.5 0 0 1 2.4.3Z"/></symbol><symbol id="i-doctor" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.6v8.8M7.6 12h8.8"/></symbol><symbol id="i-lint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8 21.2 19.8H2.8Z"/><path d="M12 9.6v3.6"/><circle cx="12" cy="16.5" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-pass" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M7.9 12.4 10.8 15.3 16.2 9.3"/></symbol><symbol id="i-warn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8 21.2 19.8H2.8Z"/><path d="M12 9.6v3.6"/><circle cx="12" cy="16.5" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-fail" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8.8 8.8 15.2 15.2M15.2 8.8 8.8 15.2"/></symbol><symbol id="i-info" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="7.9" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-skip" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8 12h8"/></symbol><symbol id="i-dot" viewBox="0 0 24 24" fill="currentColor" stroke="none"><circle cx="12" cy="12" r="4.5" fill="currentColor" stroke="none"/></symbol></svg>
diff --git a/src/spool/web/assets/brand/icon-dark.svg b/src/spool/web/assets/brand/icon-dark.svg
index f8fb28a..c0dda94 100644
--- a/src/spool/web/assets/brand/icon-dark.svg
+++ b/src/spool/web/assets/brand/icon-dark.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool"><title>spool</title><rect width="512" height="512" rx="112" fill="#14110f"/><rect x="2" y="2" width="508" height="508" rx="110" fill="none" stroke="#332c26" stroke-width="4"/><g transform="translate(256 256) scale(7) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool"><title>spool</title><rect width="512" height="512" rx="112" fill="#14110f"/><rect x="2" y="2" width="508" height="508" rx="110" fill="none" stroke="#332c26" stroke-width="4"/><g transform="translate(256 256) scale(7) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g></svg>
diff --git a/src/spool/web/assets/brand/icon-light.svg b/src/spool/web/assets/brand/icon-light.svg
index 5e393b6..46cc4cf 100644
--- a/src/spool/web/assets/brand/icon-light.svg
+++ b/src/spool/web/assets/brand/icon-light.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool"><title>spool</title><rect width="512" height="512" rx="112" fill="#f3eee4"/><rect x="2" y="2" width="508" height="508" rx="110" fill="none" stroke="#cfc6b6" stroke-width="4"/><g transform="translate(256 256) scale(7) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool"><title>spool</title><rect width="512" height="512" rx="112" fill="#f3eee4"/><rect x="2" y="2" width="508" height="508" rx="110" fill="none" stroke="#cfc6b6" stroke-width="4"/><g transform="translate(256 256) scale(7) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g></svg>
diff --git a/src/spool/web/assets/brand/logo-dark.svg b/src/spool/web/assets/brand/logo-dark.svg
index 920b951..efcc4c9 100644
--- a/src/spool/web/assets/brand/logo-dark.svg
+++ b/src/spool/web/assets/brand/logo-dark.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool"><title>spool</title><g transform="translate(13.6 16) scale(0.56) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><path d="M38.25 11.32 C37.47 9.63 35.91 8.85 34.09 8.85 C31.75 8.85 30.06 10.02 30.06 12.1 C30.06 14.31 32.01 15.09 34.09 15.87 C36.3 16.65 38.12 17.56 38.12 19.9 C38.12 21.98 36.43 23.15 34.09 23.15 C32.14 23.15 30.45 22.37 29.8 20.68 M46.05 8.85V29 M112.35 3V23.15 M46.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M68.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M90.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#e8e2d9" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool"><title>spool</title><g transform="translate(13.6 16) scale(0.56) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><path d="M38.25 11.32 C37.47 9.63 35.91 8.85 34.09 8.85 C31.75 8.85 30.06 10.02 30.06 12.1 C30.06 14.31 32.01 15.09 34.09 15.87 C36.3 16.65 38.12 17.56 38.12 19.9 C38.12 21.98 36.43 23.15 34.09 23.15 C32.14 23.15 30.45 22.37 29.8 20.68 M46.05 8.85V29 M112.35 3V23.15 M46.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M68.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M90.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#e8e2d9" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
diff --git a/src/spool/web/assets/brand/logo-light.svg b/src/spool/web/assets/brand/logo-light.svg
index a8a711f..0476869 100644
--- a/src/spool/web/assets/brand/logo-light.svg
+++ b/src/spool/web/assets/brand/logo-light.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool"><title>spool</title><g transform="translate(13.6 16) scale(0.56) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><path d="M38.25 11.32 C37.47 9.63 35.91 8.85 34.09 8.85 C31.75 8.85 30.06 10.02 30.06 12.1 C30.06 14.31 32.01 15.09 34.09 15.87 C36.3 16.65 38.12 17.56 38.12 19.9 C38.12 21.98 36.43 23.15 34.09 23.15 C32.14 23.15 30.45 22.37 29.8 20.68 M46.05 8.85V29 M112.35 3V23.15 M46.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M68.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M90.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#14110f" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool"><title>spool</title><g transform="translate(13.6 16) scale(0.56) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><path d="M38.25 11.32 C37.47 9.63 35.91 8.85 34.09 8.85 C31.75 8.85 30.06 10.02 30.06 12.1 C30.06 14.31 32.01 15.09 34.09 15.87 C36.3 16.65 38.12 17.56 38.12 19.9 C38.12 21.98 36.43 23.15 34.09 23.15 C32.14 23.15 30.45 22.37 29.8 20.68 M46.05 8.85V29 M112.35 3V23.15 M46.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M68.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M90.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#14110f" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
diff --git a/src/spool/web/assets/brand/og-image.svg b/src/spool/web/assets/brand/og-image.svg
index 9af2e93..0bdc8a2 100644
--- a/src/spool/web/assets/brand/og-image.svg
+++ b/src/spool/web/assets/brand/og-image.svg
@@ -1 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" role="img" aria-label="spool"><title>spool</title><rect width="1200" height="630" fill="#14110f"/><g transform="translate(350 315) scale(8) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><g transform="translate(520 225.4) scale(5.6)"><path d="M10.25 11.32 C9.47 9.63 7.91 8.85 6.09 8.85 C3.75 8.85 2.06 10.02 2.06 12.1 C2.06 14.31 4.01 15.09 6.09 15.87 C8.3 16.65 10.12 17.56 10.12 19.9 C10.12 21.98 8.43 23.15 6.09 23.15 C4.14 23.15 2.45 22.37 1.8 20.68 M18.05 8.85V29 M84.35 3V23.15 M18.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M40.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M62.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#e8e2d9" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></g><path d="M372 491C500 575 650 590 870 562S1130 525 1230 565" fill="none" stroke="#e0a458" stroke-width="5" stroke-linecap="round"/><metadata></metadata></svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" role="img" aria-label="spool"><title>spool</title><rect width="1200" height="630" fill="#14110f"/><g transform="translate(350 315) scale(8) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><g transform="translate(520 225.4) scale(5.6)"><path d="M10.25 11.32 C9.47 9.63 7.91 8.85 6.09 8.85 C3.75 8.85 2.06 10.02 2.06 12.1 C2.06 14.31 4.01 15.09 6.09 15.87 C8.3 16.65 10.12 17.56 10.12 19.9 C10.12 21.98 8.43 23.15 6.09 23.15 C4.14 23.15 2.45 22.37 1.8 20.68 M18.05 8.85V29 M84.35 3V23.15 M18.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M40.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M62.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#e8e2d9" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></g><path d="M372 491C500 575 650 590 870 562S1130 525 1230 565" fill="none" stroke="#e0a458" stroke-width="5" stroke-linecap="round"/></svg>
diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
index 4163068..fe393c2 100644
--- a/tests/test_dashboard.py
+++ b/tests/test_dashboard.py
@@ -117,23 +117,32 @@ class DashDataTests(unittest.TestCase):
         self.assertIn("Law 5", leeches)
         self.assertIn("spool-leech-doctor", leeches)
         drafts = "\n".join(tui.render_view("drafts", d, 110))
-        self.assertIn("anki-triage", drafts)
+        self.assertIn("spool-triage", drafts)
 
     def test_tui_print_headless(self) -> None:
         buf = io.StringIO()
         with redirect_stdout(buf):
-            rc = tui.main(["--print", "--screen", "overview"])
-        # uses real default paths; just assert it renders without crashing
+            rc = tui.main(["--print", "--screen", "overview"], paths=self.paths)  # REV-001: hermetic fixture
         self.assertEqual(rc, 0)
         self.assertIn("spool-tui", buf.getvalue())
 
 
 class DashboardServerTests(unittest.TestCase):
     def setUp(self) -> None:
+        import dataclasses
         self.tmp = Path(tempfile.mkdtemp(prefix="spool_dash_http_test_"))
         self.db = self.tmp / "collection.anki2"
         build_db(self.db)
-        self.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30))
+        scan = self.tmp / "scan"
+        scan.mkdir()
+        (scan / "a.cards.md").write_text("---\ndeck: Tech::OS\nstatus: approved\n---\n\nQ: x?\nA: y\n", encoding="utf-8")
+        self.paths = dataclasses.replace(default_paths(), scan_roots=[scan],
+                                         flashcards_root=scan, collection_db=self.db)
+        # REV-001: hermetic handler — fixture paths + dead-end gateway, no real Anki/vault reads
+        self.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(
+            30, paths=self.paths,
+            gateway_factory=lambda: AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1",
+                                                live_timeout=0.2)))
         self.port = self.server.server_address[1]
         threading.Thread(target=self.server.serve_forever, daemon=True).start()
 
@@ -152,11 +161,25 @@ class DashboardServerTests(unittest.TestCase):
         self.assertIn("/api/data", js)
         with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=5) as r:
             self.assertEqual(json.loads(r.read().decode())["ok"], True)
-        # /api/data uses default paths (real machine) — assert structure only
-        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/data", timeout=60) as r:
+        # /api/data now served from the fixture (hermetic); assert structure + fixture values
+        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/data", timeout=10) as r:
+            self.assertEqual(r.headers.get("Cache-Control"), "no-store")
+            self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
             d = json.loads(r.read().decode())
         for key in ("source", "nudge", "stats", "doctor", "lint", "drafts", "tiers"):
             self.assertIn(key, d)
+        self.assertEqual(d["source"], "sqlite-ro")
+        self.assertEqual(d["stats"]["total_cards"], 3)
+        # REV-001: ?days= query is honored / clamped / falls back, never 500
+        for q in ("?days=1", "?days=99999", "?days=abc"):
+            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/data{q}", timeout=10) as r:
+                self.assertEqual(r.status, 200, q)
+        # REV-001: exact route matching — /api/datafoo is a static 404, not the API
+        try:
+            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/datafoo", timeout=5)
+            self.fail("expected 404")
+        except urllib.error.HTTPError as e:
+            self.assertEqual(e.code, 404)
         try:
             urllib.request.urlopen(f"http://127.0.0.1:{self.port}/nope", timeout=5)
             self.fail("expected 404")
@@ -207,7 +230,8 @@ class WebAssetTests(unittest.TestCase):
         import http.client
         for raw in ("/../pyproject.toml", "/%2e%2e/pyproject.toml",
                     "/assets/..%2f..%2fspool%2fdashboard.py", "/../../etc/passwd",
-                    "/assets/brand/../../../pyproject.toml"):
+                    "/assets/brand/../../../pyproject.toml", "/index.html%00",
+                    "/%00", "/assets/brand/%00logo.svg"):
             c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
             c.request("GET", raw)
             r = c.getresponse()
@@ -227,24 +251,33 @@ class WebAssetTests(unittest.TestCase):
                 continue  # prose docs (brand-notes.md) may mention http://; not loaded by the page
             text = f.read_text(encoding="utf-8", errors="replace")
             if f.suffix == ".svg":
-                # xmlns namespace is required and local; no external references allowed
-                self.assertNotRegex(text, r'(?:xlink:)?href\s*=\s*"https?://', str(f))
-                self.assertNotIn("<script", text, str(f))
+                # xmlns namespace is required and local; strip it, then forbid ANY remote ref
+                scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
+                self.assertNotRegex(scan, r'(?i)https?://', str(f))
+                self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
+                self.assertNotRegex(scan, r'(?i)<script', str(f))
+                self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
+                self.assertNotRegex(scan, r'(?i)<image\b', str(f))
+                self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
             else:
-                self.assertNotRegex(text, r'https?://', str(f))
-                self.assertNotIn("//cdn", text, str(f))
-                self.assertNotRegex(text, r'<script[^>]+src\s*=\s*"https?://', str(f))
+                self.assertNotRegex(text, r'(?i)https?://', str(f))
+                self.assertNotRegex(text, r'["\']//', str(f))
+                self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
 
     def test_glyph_contract_and_payload_keys(self) -> None:
         web = dashboard.WEB_DIR
         appjs = (web / "app.js").read_text(encoding="utf-8")
         glyphs = (web / "assets" / "brand" / "glyphs.svg").read_text(encoding="utf-8")
+        import xml.etree.ElementTree as ET
+        root = ET.fromstring(glyphs)  # REV-001: real XML parse, not substring matching
+        symbols = {s.get("id"): s for s in root.iter("{http://www.w3.org/2000/svg}symbol")}
         for icon in ("i-overview", "i-decks", "i-forecast", "i-leeches",
                      "i-drafts", "i-doctor", "i-lint",
-                     "i-pass", "i-warn", "i-fail", "i-info", "i-skip"):
-            self.assertIn(f'id="{icon}"', glyphs, icon)
-            if icon.startswith("i-") and icon not in ("i-pass", "i-warn", "i-fail", "i-info", "i-skip"):
-                self.assertIn(icon, appjs, icon)
+                     "i-pass", "i-warn", "i-fail", "i-info", "i-skip", "i-dot"):
+            self.assertIn(icon, symbols, icon)
+            self.assertEqual(symbols[icon].get("viewBox"), "0 0 24 24", icon)
+            if icon.startswith("i-") and icon not in ("i-pass", "i-warn", "i-fail", "i-info", "i-skip", "i-dot"):
+                self.assertIn(icon, appjs, icon)  # tab icons must be referenced; status/dot glyphs are contract-only
         # drift alarm: payload keys the frontend renders must stay referenced
         for key in ("deck_retention_total", "retention_alerts", "unsynced_approved",
                     "again_rate", "est_minutes", "note_id", "check_id", "severity"):
@@ -254,6 +287,38 @@ class WebAssetTests(unittest.TestCase):
         self.assertIn("Law 5", appjs)
         self.assertIn("spool-triage", appjs)
 
+    def test_symlink_escape_and_fallback(self) -> None:
+        """REV-001: symlink inside web/ must 404; missing index.html -> FALLBACK_HTML."""
+        import http.client
+        tmp = Path(tempfile.mkdtemp(prefix="spool_web_guard_"))
+        (tmp / "index.html").write_text("<title>spool dashboard</title>ok", encoding="utf-8")
+        try:
+            (tmp / "evil.svg").symlink_to("/etc/hostname")
+        except OSError:
+            self.skipTest("symlinks unsupported")
+        old_dir = dashboard.WEB_DIR
+        try:
+            dashboard.WEB_DIR = tmp
+            server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30))
+            port = server.server_address[1]
+            threading.Thread(target=server.serve_forever, daemon=True).start()
+            try:
+                c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
+                c.request("GET", "/evil.svg")
+                r = c.getresponse(); r.read(); c.close()
+                self.assertEqual(r.status, 404)  # symlink escape blocked
+                # fallback: remove index.html -> FALLBACK_HTML (still references /api/data)
+                (tmp / "index.html").unlink()
+                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r2:
+                    body = r2.read().decode()
+                self.assertIn("/api/data", body)
+                self.assertIn("assets missing", body)
+            finally:
+                server.shutdown(); server.server_close()
+        finally:
+            dashboard.WEB_DIR = old_dir
+            shutil.rmtree(tmp, ignore_errors=True)
+
     def test_brand_files_present(self) -> None:
         brand = dashboard.WEB_DIR / "assets" / "brand"
         for name in ("logo-dark.svg", "logo-light.svg", "favicon-dark.svg",
diff --git a/tests/test_phase4c.py b/tests/test_phase4c.py
index 1544b3a..4db9f23 100644
--- a/tests/test_phase4c.py
+++ b/tests/test_phase4c.py
@@ -228,8 +228,13 @@ class McpToolTests(unittest.TestCase):
         self.md.write_text(
             "---\ndeck: Tech::OS\nstatus: draft\n---\n\nQ: Only draft?\nA: y\n", encoding="utf-8"
         )
+        # REV-001 / D-13: bulk approve is refused without explicit confirm (constitution §1 gate)
         r3 = self._result(self._call("anki_approve_all_drafts", {"scan_roots": [str(self.scan)]}))
-        self.assertEqual(r3["approved"], 1)
+        self.assertEqual(r3["approved"], 0)
+        self.assertTrue(r3["refused"])
+        r3b = self._result(self._call("anki_approve_all_drafts",
+                                      {"scan_roots": [str(self.scan)], "confirm": True}))
+        self.assertEqual(r3b["approved"], 1)
 
     def test_leech_report_and_stats_and_doctor_tools(self) -> None:
         out = mcp_server.leech_report(min_lapses=4, limit=5, url="http://127.0.0.1:1", db_path=self.db)

```

## Notes for APC AI

- Neon could not verify `mcp_server.py`, `test_packaging.py`, core modules, and
  some scripts because its uploaded snapshots truncated before `src/`. The fixes
  above were verified locally; a re-review with a non-truncated build
  (`artifacts/review/spool-full-context.txt` split into chunks if needed) can
  confirm.
- D-13 not APC-reserved; renumber at merge if needed.
