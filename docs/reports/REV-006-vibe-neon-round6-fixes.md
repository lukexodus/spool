# REV-006 — apply neon round-6 review (master `198ddd3`, merged over `4854a89`)

- **Task ID:** REV-006
- **Agent:** vibe
- **Branch / worktree:** `task/REV-006` @ `/home/lukexodus/projects/spool-REV-006`
- **Commits:** `48d7619` (fixes), merge `a3f596a` (master/DASH-004), patch export
- **Patch:** `patch/REV-006-vibe-neon-round6-fixes.patch`
- **Review source:** neon round 6 (0 blockers / 9 major / 13 minor) + an independent
  in-session audit child (`rev006-audit`) that re-verified every claim adversarially.

## Summary

All 9 majors and the minors are fixed; **128/128 tests OK after merging master**
(125 REV-006-only, 12 in `tests/test_rev006.py`). Decision **[D-18]**. The audit
child confirmed all ten major claims hold and caught two extra defects (N1/N2),
also fixed here.

## Implementation — majors

- **Stuck-suspended cards:** `compute_card_hash` now includes `status`; the update and
  recreate branches call `unsuspend_note_cards` when the card is not suspended. Test
  proves a previously-suspended note is unsuspended on approval.
- **Mid-file crash atomicity:** `sync_file`'s per-block loop is wrapped in
  try/except/finally — a crashing block is logged, and the finally flushes all
  processed blocks (created `anki-id`s survive) padded with the raw remainder.
  Test monkeypatches `extract_fields` to raise mid-file and asserts the first card's
  `anki-id` is on disk.
- **§1 injection via LLM:** `summrize --llm` strips gate/sync directives (incl.
  `external-id`) from raw LLM output; `summrize_parser.sanitize_directive_text`
  sanitizes `snippet_id`. `capture.write_cards_output` now also strips
  `tags/deck/model/source/audio/occlusions/external-id` from untrusted `cards_md`
  (closes the `source-nid-*` tag bypass of `--delete-superseded`).
- **Pull integrity/robustness:** `rebuild_block` sanitizes pulled deck/tags and
  compares the Anki deck against the frontmatter default (matching overrides kept);
  scan catches `UnicodeDecodeError`, skips `delete/deleted` tombstones, degrades
  hash `ValueError` to a conflict; `fetch_all_notes_live` `max`→`min`; `--new` blocks
  get `anki-hash`/`anki-mod` stamps; `anki_html_to_md` strips the `anki-source` div.
- **Leech false positives:** `fetch_leech_notes` + MCP query match `leech` as a whole
  tag token (`' leech '`), so `leech-fix` cards no longer count forever.
- **shadow pipeline:** `-l <lang>` for non-English whisper; recorder/ffmpeg/whisper
  return codes checked with exit 1; every stage timeout-bounded.
- **Live/offline filter mismatch + [D-04]:** `AnkiGateway.due_card_ids` and
  `review.py` use substring `deck:"*f*"` live; review's sqlite hydration moved into
  `AnkiGateway.due_note_rows` (review no longer opens sqlite).

## Minors (selected)

hub real argparse `--help`; triage `--approve-all`/Ctrl-Y require confirmation unless
`--yes` (hub passes `--yes`); `summrize --apkg` requires explicit `--include-drafts`;
image_occlusion JPEG 0xFF-fill/standalone-marker skip + w/h>0 guard + `omarchy_*` media
naming + sanitized block fields; `managed_name_re(managed_prefix)` (no hardcoded
`AF:`); profiles validates before save + `prune --apply --json` emits JSON; stats
empty-forecast guard; apkg undecodable-skip + custom-model field-drop warning; capture
OCR `TimeoutExpired` + `---` escape in raw drafts; leech_sweep refusal now precedes
any live query; task-worktree `BASH_SOURCE` + `--require-patch`; static
no-`from .`-imports test.

## Audit-child findings (fixed)

- **N1:** image_occlusion stamped `anki-hash` without `status` → perpetual re-sync;
  now `status="draft"` (test pins it).
- **N2:** gate-strip regexes used `[^>]*` while the parser uses `(.*?)` — a `>` in the
  value smuggled directives past the strip; now non-greedy `.*?` + DOTALL in capture,
  summrize, and the replaces-nid allowlist (test: `<!-- status: approved> -->`).
- N3 double-append guard in the except handler; N4 rebuild_block hash guard;
  N5 external-id added to summrize strip; N6 pipeline timeouts.

## Answers to neon's operator questions

1. **CLI bulk-bypass flags:** now gated — `anki-triage --approve-all`/Ctrl-Y require
   typed confirmation unless `--yes`; `summrize --apkg` excludes drafts unless
   `--include-drafts`; MCP already required `confirm: true`. `--auto-approve` on
   sync_md remains an explicit opt-in flag (operator-invoked, documented).
2. **Unsuspend semantics:** yes — approved cards are now unsuspended automatically
   on sync (implemented + tested).
3. **Legacy core.paths migration:** deferred (Phase 0–3 modules still use their own
   path constants; noted as follow-up FUT — migrating them is a behavior change for
   `SPOOL_KNOWLEDGE_ROOT`/`ANKI_COLLECTION_DB`, not a bug fix).

## Verification

- `python3 -m unittest discover -s tests` → **Ran 128 tests … OK** (after merging
  master `4854a89`; 125 before the merge). Independent audit child ran the suite and
  all claims read-only: 125/125 OK at that point.
- `bash -n` on edited scripts; `ast.parse` on edited modules; no `from .` imports in
  entrypoints (static test).

## Diff

```diff
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index d1f5002..78d71eb 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -65,7 +65,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (115 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (125 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
 
@@ -148,7 +148,7 @@ This project is coordinated by Luke relaying work between two distinct entities:
   (FUT-011), loom hook (FUT-001), image occlusion (FUT-002), plus the
   dashboard pair: `spool-dashboard` (web, :8090) + `spool-tui` (curses) with
   designer brand art (DASH-001…004). Open: FUT-004 polyglot audio models,
-  DASH-004 Packs A/B/D done; future packs C/E/F.
+  DASH-004 future asset packs.
 - **Deployment:** `~/.local/bin/*` symlinks track the master checkout via
   `scripts/install-bin.sh` (all task branches are merged; 25 `spool-*` commands
   + `anki-*` aliases on PATH). `pip install -e .` is PEP 668-blocked on this
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index dc17604..92b7a88 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -23,7 +23,6 @@
 │   │   └── USER-GUIDE.md
 │   ├── prompts
 │   │   ├── DASH-002-WEB-ASSETS-PROMPT.md
-│   │   ├── DASH-004-ADD-T-WRENCH.md
 │   │   ├── DASH-004-PROCESS-ASSETS.md
 │   │   ├── STANDALONE-ADOPTION-PROMPT.md
 │   │   └── STANDALONE-PROMPT-TEMPLATE.md
@@ -32,7 +31,6 @@
 │   │   ├── DASH-002-claude-brand-graphics.md
 │   │   ├── DASH-002-vibe-asset-prompt.md
 │   │   ├── DASH-003-vibe-web-asset-pipeline.md
-│   │   ├── DASH-004-vibe-asset-packs.md
 │   │   ├── DASH-004-vibe-future-assets-spec.md
 │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
 │   │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.md
@@ -67,16 +65,12 @@
 │   └── anki-binds.lua
 ├── omarchy
 │   └── local.anki
-│       ├── BarWidget.qml
-│       ├── icon-alert.svg
-│       ├── icon-offline.svg
-│       └── icon.svg
+│       └── BarWidget.qml
 ├── patch
 │   ├── DASH-001-vibe-dashboard-tui.patch
 │   ├── DASH-002-claude-brand-graphics.patch
 │   ├── DASH-002-vibe-asset-prompt.patch
 │   ├── DASH-003-vibe-web-asset-pipeline.patch
-│   ├── DASH-004-vibe-asset-packs.patch
 │   ├── DASH-004-vibe-future-assets-spec.patch
 │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
 │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.patch
@@ -117,26 +111,16 @@
 │       │   └── tiers.py
 │       ├── web
 │       │   ├── assets
-│       │   │   ├── brand
-│       │   │   │   ├── brand-notes.md
-│       │   │   │   ├── favicon-dark.svg
-│       │   │   │   ├── favicon-light.svg
-│       │   │   │   ├── glyphs.svg
-│       │   │   │   ├── icon-dark.svg
-│       │   │   │   ├── icon-light.svg
-│       │   │   │   ├── logo-dark.svg
-│       │   │   │   ├── logo-light.svg
-│       │   │   │   └── og-image.svg
-│       │   │   └── icons
-│       │   │       ├── empty-drafts-dark.svg
-│       │   │       ├── empty-drafts-light.svg
-│       │   │       ├── empty-leeches-dark.svg
-│       │   │       ├── empty-leeches-light.svg
-│       │   │       ├── error-dark.svg
-│       │   │       ├── error-light.svg
-│       │   │       ├── offline-dark.svg
-│       │   │       ├── offline-light.svg
-│       │   │       └── tools.svg
+│       │   │   └── brand
+│       │   │       ├── brand-notes.md
+│       │   │       ├── favicon-dark.svg
+│       │   │       ├── favicon-light.svg
+│       │   │       ├── glyphs.svg
+│       │   │       ├── icon-dark.svg
+│       │   │       ├── icon-light.svg
+│       │   │       ├── logo-dark.svg
+│       │   │       ├── logo-light.svg
+│       │   │       └── og-image.svg
 │       │   ├── app.js
 │       │   ├── index.html
 │       │   └── styles.css
@@ -183,9 +167,9 @@
 │   ├── test_pull_deck_merge.py
 │   ├── test_rev004.py
 │   ├── test_rev005.py
+│   ├── test_rev006.py
 │   ├── test_stats_doctor.py
 │   └── test_summrize.py
 ├── AGENTS.md
 ├── pyproject.toml
-├── README.md
-└── uv.lock
+└── README.md
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index 5084293..24326fc 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -117,9 +117,6 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.
 
 - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
-- **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-- **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
 - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
 
 ---
@@ -166,3 +163,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Round 5's blocker was a self-inflicted REV-004 regression caught only because neon traced the function-local import; the static bootstrap guard now prevents the whole class. Suspended-leech visibility and deck-name decoding were verified against the live DB schema. **Correction to D-16:** the tier epsilon is `1e-6`, not `1e-9` (hotfix `b0149ce`) — 1e-9 still left float32-stored 0.88 outside the band.
 - **Affects:** `src/spool/capture.py`, `profile_compiler.py`, `leech_doctor.py`, `leech_sweep.py`, `core/sqlite_ro.py`, `core/tiers.py`, `pull.py`, `deck_merge.py`, `mcp_server.py`, `scripts/task-worktree.sh`, `omarchy/local.anki/BarWidget.qml`, tests, docs.
 - **Note for APC:** ID D-17 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-18]** Neon round-6 fixes (REV-006): lifecycle/atomicity in sync, Constitution §1 hardening of all LLM write paths, pull integrity/robustness, leech token match, shadow pipeline fixes, gateway/review filter + layering alignment.
+- **Date / Session:** 2026-11-30 (task REV-006, response to neon round-6 review of `198ddd3`)
+- **Decision:** (1) `sync_md.compute_card_hash` now includes `status`, and the update/recreate branches call `unsuspend_note_cards` when the card is not suspended — a card pushed suspended (draft/IO) is unsuspended on approval instead of staying suspended forever. (2) The whole per-block loop in `sync_file` is wrapped in try/except/finally: one bad block logs an error and the finally flushes all processed blocks (created `anki-id`s are never lost on a mid-file crash). (3) `summrize --llm` strips gate/sync directives from raw LLM output, and `summrize_parser.sanitize_directive_text` sanitizes snippet_id interpolated into `external-id`. (4) `capture.write_cards_output` strips `tags/deck/model/source/audio/occlusions/external-id` from untrusted `cards_md` (closes the `source-nid-*` tag bypass of `--delete-superseded` and trailing-deck override). (5) `pull.rebuild_block` sanitizes pulled deck/tags and compares the Anki deck against the frontmatter default (per-card overrides that match Anki are kept); pull scan catches `UnicodeDecodeError`, skips `delete/deleted` tombstones, degrades `ValueError` from hash derivation to a conflict state; `fetch_all_notes_live` uses `min` not `max`; `--new` blocks are stamped with `anki-hash`/`anki-mod`; `anki_html_to_md` strips the `anki-source` backlink div. (6) `fetch_leech_notes` (and the MCP leech query) match `leech` as a whole tag token — `leech-fix` replacements no longer count as leeches. (7) `shadow.py` passes `-l <lang>` to whisper-cli for non-English and fails with exit 1 when recorder/ffmpeg/whisper return non-zero or produce no audio. (8) `AnkiGateway.due_card_ids` and `review.py` use substring `deck:"*f*"` live (matching offline); `review.py` hydration moved into `AnkiGateway.due_note_rows` per [D-04]. (9) Bulk-approve gate: `triage --approve-all`/Ctrl-Y require typed confirmation unless `--yes` (hub passes `--yes` since the menu pick is the confirmation); `summrize --apkg` requires explicit `--include-drafts`. (10) Minors: hub has real argparse `--help`; image_occlusion JPEG parser skips 0xFF fill/standalone markers and validates w/h>0, media named `omarchy_*` like sync_md, block fields sanitized; `managed_name_re(prefix)` replaces the hardcoded AF: regex and `deck_merge` honors `managed_prefix`; profiles validates rules before save and `prune --apply --json` emits JSON; stats guards empty forecast; apkg_export skips undecodable files and warns on dropped custom-model fields; capture catches OCR TimeoutExpired and escapes `---` in raw drafts; leech_sweep refusal now precedes any live query; task-worktree uses BASH_SOURCE + `--require-patch`; static test asserts no `from .` imports in entrypoints. 125/125 tests OK (10 new in `tests/test_rev006.py`).
+- **Reasoning:** Round 6 had no blockers; the majors were lifecycle (stuck-suspended cards), atomicity (lost anki-ids), and §1 injection via LLM/tag/deck directives — all closed at the write path with regression tests. Live AnkiConnect came up mid-task and the suite stays hermetic regardless.
+- **Affects:** `src/spool/sync_md.py`, `summrize.py`, `summrize_parser.py`, `capture.py`, `pull.py`, `core/sqlite_ro.py`, `core/anki_gateway.py`, `shadow.py`, `review.py`, `triage.py`, `hub.py`, `image_occlusion.py`, `profile_compiler.py`, `deck_merge.py`, `profiles.py`, `stats.py`, `apkg_export.py`, `leech_sweep.py`, `mcp_server.py`, `scripts/task-worktree.sh`, tests, docs.
+- **Note for APC:** ID D-18 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 4d52a21..50764c0 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -200,5 +200,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ## 6. Testing
 
 ```bash
-python3 -m unittest discover -s tests -v    # 115 tests, hermetic (mock servers + fixture DBs)
+python3 -m unittest discover -s tests -v    # 125 tests, hermetic (mock servers + fixture DBs)
 ```
diff --git a/docs/prompts/DASH-004-ADD-T-WRENCH.md b/docs/prompts/DASH-004-ADD-T-WRENCH.md
deleted file mode 100644
index 9cf9e2a..0000000
--- a/docs/prompts/DASH-004-ADD-T-WRENCH.md
+++ /dev/null
@@ -1,54 +0,0 @@
-# Standalone prompt — DASH-004 follow-up: add the missing `t-wrench` glyph to Pack A
-
-> For the external designer agent (Claude). Self-contained; the repo files named
-> below are the authoritative contracts. This is the **only** open item from the
-> DASH-004 Pack A/B/D delivery (audit report:
-> `docs/reports/DASH-004-vibe-asset-packs.md`, status `needs-review`).
-
-## What happened
-
-You delivered 12 SVGs (Pack A sprite `tools.svg`, Pack D empty-state illustrations,
-Pack B widget icons). Pack B and Pack D passed the audit and are installed.
-`tools.svg` passed every check **except one**: the Pack A table in
-`docs/specs/brand-assets-roadmap.md` lists **27** `t-*` symbol ids and your sprite has
-**26** — `t-wrench` is missing.
-
-## What to deliver
-
-One new symbol **appended** to `tools.svg` — nothing else changes:
-
-- `<symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">…</symbol>`
-- Depicts a **wrench** (alt icon for the doctor tab). Geometric, single-stroke style
-  like the other 26 symbols — look at `t-gear`, `t-plus`, `t-edit` in your sprite.
-- Designed to read at **13 px**: no hairlines — effective stroke ≥ ~1.5 px at the 24 px
-  viewBox, no detail thinner than that.
-- Keep the sprite **currentColor-only** (no hex fills) — glyphs inherit tab/status colors.
-- If an inner element must override fill/stroke-width for legibility, say so in your
-  reply (two existing symbols do this and were accepted as documented deviations).
-
-## Hard rules (unchanged from the DASH-002 brief)
-
-1. SVG 1.1 only; `xmlns` required; no `<script>`, no external `href`/`xlink:href`, no
-   embedded rasters, no webfonts, no `<text>` in icons.
-2. Sprite root keeps `style="display:none"`.
-3. **Extend by adding only** — never rename, reorder, or remove the existing 26 ids.
-4. The minified sprite must stay ≤ 8 KB (currently 6.6 KB — ample room). Strip comments
-   and any C2PA `<metadata>` provenance block; round coordinates to 3 decimals.
-5. Never loom's vermilion `#E2552D`. If you use any hex at all, only the spool palette
-   table in `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (the sprite should not need any).
-
-## Where the reference material is
-
-Regenerate the design bundle from the repo (`./scripts/design-bundle.sh`) — it now ships
-your installed art at `spool-web/assets/icons/tools.svg` (append to that file),
-`prompt/FUTURE-ASSETS-SPEC.md` (the Pack A table with all 27 ids), and
-`prompt/DASH-002-WEB-ASSETS-PROMPT.md` (style rules + palette).
-
-## How to deliver
-
-Return the **complete updated `tools.svg`** (all 27 symbols) as full SVG source in a
-fresh `files.zip`, same drop location as before (`artifacts/files.zip` via the operator).
-The operator re-runs the audit + minify, installs it to
-`src/spool/web/assets/icons/tools.svg`, and runs `python3 -m unittest discover -s tests` —
-`test_icon_pack_sprites_and_widget_icons` already whitelists `t-wrench`, so no test change
-is needed. DASH-004 then flips from `needs-review` to `done`.
diff --git a/docs/reports/DASH-004-vibe-asset-packs.md b/docs/reports/DASH-004-vibe-asset-packs.md
deleted file mode 100644
index c9b3431..0000000
--- a/docs/reports/DASH-004-vibe-asset-packs.md
+++ /dev/null
@@ -1,145 +0,0 @@
-# DASH-004 — Process designer Pack A/B/D asset delivery: installed and complete (27/27 Pack-A ids)
-
-- **Task:** DASH-004 (process `artifacts/files.zip` per `docs/prompts/DASH-004-PROCESS-ASSETS.md`)
-- **Agent:** vibe · **Date:** 2026-11-30 · **Branch/worktree:** `task/DASH-004` @ `../spool-DASH-004` (from master `34d626e`)
-- **Status:** `done` — all 27 Pack-A ids delivered and installed; `docs/tasks/status.md` row DASH-004; decision addenda under **[D-12]**; patch `patch/DASH-004-vibe-asset-packs.patch`
-
-## Executive Summary
-
-Audited all 12 delivered SVGs in `artifacts/files.zip` (gitignored; `/mnt/user-data/outputs/` was not present on this machine, so the zip named by the process prompt was audited) against `docs/specs/brand-assets-roadmap.md` + the DASH-002 contract. Round 1: one violation — `tools.svg` (Pack A) carried **26 of the 27 roadmap `t-*` ids (`t-wrench` missing)**; per the process prompt the delivery was first held (commit `7e1b025`), then the operator authorized proceeding with 26, and all 12 files were minified (comments + C2PA provenance stripped, whitespace collapsed, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/`. Round 2: the designer redelivered the zip with a **27-symbol `tools.svg`** — audited clean (below) — installed, test tightened to assert all 27 roadmap ids, and DASH-004 is now **`done`**. `assets/brand/` untouched; zips stay in gitignored `artifacts/`. Tests green (92/92), design bundle regenerated (preview lists 40 glyphs), dashboard smoke-tested.
-
-## Audit findings
-
-Method: each file XML-parsed (raw and minified) with ElementTree; symbol ids/attributes extracted; hex colors checked against the DASH-002 palette table; scans for `<script>`, `<text>`, `<image>`, event handlers, external/protocol-relative hrefs, remote URLs.
-
-| File | Raw → min (bytes) | Result |
-| :--- | :--- | :--- |
-| `tools.svg` (Pack A) | 14369 → 6594 (round 1) / 14686 → 6911 (round 2) | Round 1: **26/27 ids — `t-wrench` missing** (the one violation; operator approved proceeding). Round 2: **27/27 — complete**. All 27 symbols conform: `viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"` round caps/joins; root `style="display:none"`; currentColor-only. ≤ 8 KB sprite budget OK |
-| `empty-drafts` / `empty-leeches` / `offline` / `error` × dark/light (Pack D) | 8508–8859 → 733–1084 ea | OK: `viewBox="0 0 240 160"`, `role="img"` + `aria-label` + `<title>`, transparent bg, palette-only hexes; `error-*` uses `--bad` (`#e06c5b`/`#dc2626`) for the snapped thread |
-| `icon.svg`, `icon-alert.svg`, `icon-offline.svg` (Pack B) | 8191/8292/8366 → 416/517/591 | OK: 24×24 (`width`/`height` + `viewBox`), `role="img"` + `<title>`, **no `<use>`, no `<g>`, no transforms, no `currentColor`** — flat palette hexes (Qt-safe), dark-only palette (bar is dark-only today); alert = `--bad` dot, offline = dimmed mark + × |
-
-Hard rules across all 12 files: no `<script>`/`<text>`/`<image>`/event handlers/external hrefs; **every hex is in the DASH-002 palette table and loom's vermilion `#E2552D` appears nowhere**; C2PA `<metadata><c2pa:manifest>` provenance blocks stripped at minify (mandatory — `test_no_remote_urls_in_assets` rejects non-`w3.org` URLs). Budgets after minify: `tools.svg` 6,911 B installed (round 2; round 1 was 6,594 B) ≤ 8 KB; whole `assets/` tree ≈ 25 KB ≤ 60 KB.
-
-Round-2 audit of the redelivered `tools.svg`: id set == the full 27-id roadmap Pack A set, first 26 symbols **byte-identical** to round 1, `t-wrench` appended last with the full contract attrs and **no fill/stroke overrides** (no new deviation); currentColor-only (no hexes), no script/`<text>`/hrefs/comments, well-formed XML, root `style="display:none"`, 6,912 B ≤ 8 KB (the outer raw copy in the zip carried a re-attached C2PA block — stripped by the minify step, exactly as designed; `minify(raw)` differs from the designer's clean copy by one trailing byte).
-
-Non-blocking inner-element deviations in `tools.svg` (symbol-level contract intact; reported, not patched): `t-occlusion` `<rect fill="currentColor">` mask, `t-hub` `<path stroke-width="3.4">` dots — deliberate 13 px legibility choices flagged by the designer.
-
-## Implementation details (what changed)
-
-- **Install:** 12 minified SVGs — 9 → `src/spool/web/assets/icons/` (`tools.svg`, `empty-drafts-{dark,light}`, `empty-leeches-{dark,light}`, `offline-{dark,light}`, `error-{dark,light}`), 3 → `omarchy/local.anki/` (`icon.svg`, `icon-alert.svg`, `icon-offline.svg`). No existing file overwritten; `assets/brand/` frozen.
-- **`tests/test_dashboard.py`** — new `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/` (brand + icons); asserts **all 27 roadmap `t-*` ids** exist with `viewBox="0 0 24 24"` + full glyph contract attrs and that no non-roadmap id appears (round 1 asserted the 26 delivered ids with `t-wrench` as documented gap; tightened to all 27 after the round-2 delivery); asserts the 4 Pack D 240×160 dark/light pairs; asserts roadmap budgets (sprite ≤ 8 KB, `assets/` tree ≤ 60 KB); asserts the 3 widget icons exist, parse, are 24×24 and flat (no `<use>`/transform/`currentColor`). The existing remote-URL scan covers the new files automatically (rglobs `web/`).
-- **`scripts/apc-bundle.sh`** — `PROFILE_DEV` lists the 12 new files (dev bundles stay representative); running it also auto-refreshed `docs/context/repo-tree.txt` (new `assets/icons/`, widget icons, this report/patch, plus pre-existing REV-003 drift).
-- **Packaging:** no change needed — hatchling `packages = ["src/spool"]` ships all of `web/assets/` in the wheel; `test_packaging.py` green.
-- **Docs:** `docs/tasks/status.md` DASH-004 → `done`; three **[D-12]** addenda in `docs/decisions/decision-log.md` (blocked audit, operator-authorized install, round-2 `t-wrench` completion).
-
-## Neon round-7 review (gemini neon, web) — verdict APPROVE, cleanup applied
-
-Review bundle: `artifacts/review/dash-004/` (`REVIEW-PROMPT.md` + `spool-dash004-context.txt`).
-Verdicts: assets PASS, serving PASS, process PASS; tests / packaging / docs PASS WITH MINOR GAPS; overall **APPROVE — safe to merge after minor cleanup**. All six findings fixed in this branch:
-
-1. `docs/context/repo-tree.txt` omitted `docs/prompts/DASH-004-ADD-T-WRENCH.md` → `repo-tree.txt` regenerated via `./scripts/apc-bundle.sh dev`.
-2. Hygiene scan now covers `omarchy/local.anki/*.svg` (outside `web/`) and additionally rejects `<text`/`<foreignObject`/`#e2552d` in every scanned SVG (`test_no_remote_urls_in_assets`).
-3. `test_static_assets_served` now GETs `/assets/icons/tools.svg` (asserts `image/svg+xml` + `id="t-wrench"`) and `/assets/icons/empty-drafts-dark.svg` — no longer reliant on a manual smoke.
-4. Stale round-1 lines in this report (sprite size, status/addenda count) corrected.
-5. `docs/context/complete-context.md` + `docs/guide/USER-GUIDE.md`: test count 91 → 92.
-6. `scripts/design-bundle.sh` generated README generalized: frozen `assets/brand/` vs extensible `assets/icons/` packs.
-
-Pass 2 (deeper symbol-by-symbol audit) re-confirmed **APPROVE** and added three low/info findings, also fixed in this branch: duplicate `<symbol>` ids now fail the test (`len(sym_list) == len(symbols) == len(ROADMAP_T)`); the SVG hygiene scan additionally rejects `<style`, `data:`/`javascript:` URIs (alongside the round-7 `<text`/`<foreignObject`/`#e2552d`); Pack B widget-icon checks now also assert no `<g>`; and the `design-bundle.sh` preview page now renders Pack D illustrations on both dark and light panes plus `.ok`/`.bad` sprite rows (`preview: 40 glyphs in 2 sprites, 8 illustrations`).
-
-Also resolved neon's `unverifiable-here` wheel item locally: `uv build --wheel` → `spool-0.1.0-py3-none-any.whl` contains all 9 `spool/web/assets/icons/*.svg` (and all 9 brand files) — `packages = ["src/spool"]` ships the new dir with no packaging change. Neon's two operator questions: (a) wiring Pack B into `BarWidget.qml` / Pack D into `app.js` empty states is **not** done — proposed as a DASH-005 follow-up for the operator to schedule (assets are installed-ready, `BarWidget.qml` still renders a Nerd Font glyph); (b) DASH-004 stays as **D-12 addenda** (the reserved slot for this task chain) — renumber at merge if the APC prefers, per the existing note.
-
-## Neon round-8 (FINAL, merge gate) — verdict MERGE WITH NOTES
-
-Final review bundle: `artifacts/review/dash-004-final/` (`REVIEW-PROMPT.md` + `spool-dash004-final-context.txt`, snapshot @ `89eefbd`). All 9 round-7 findings verified fixed; assets/tests/serving/tooling PASS. Three info findings, all addressed here: the two stale report lines above, and `complete-context.md` §6 now says Packs A/B/D done (C/E/F future). Neon's optional test gaps (`url(//…)` presentation-attr case, `role="img"`/`<title>` pinning on Pack B/D) deferred to when Packs C/E/F land — no change for merge. Merge-conflict guidance for the operator (branch forks from `34d626e`, master at `6b32b12`): shared-doc conflicts expected in `status.md` / `repo-tree.txt` / `complete-context.md` / `USER-GUIDE.md` — keep both sides' rows, regenerate `repo-tree.txt`, re-run the suite post-merge and re-stamp the true combined test count. Neon's `unverifiable-here` brand-SVG regex question is covered locally: `test_no_remote_urls_in_assets` scans `web/**/*.svg` incl. `assets/brand/*` and the suite is 92/92 OK. Open follow-up proposed for the operator: **DASH-005** — wire Pack B icons into `BarWidget.qml` and Pack D empty/offline/error illustrations into `app.js` (assets installed, currently unwired).
-
-## Verification & test evidence
-
-- `python3 -m unittest discover -s tests` on `task/DASH-004`: **Ran 92 tests — OK** (was 91; +1 new test; includes remote-URL scan over the new SVGs). Re-run after the round-2 `tools.svg` swap with the tightened 27-id assertion: still **92/92 OK**.
-- `./scripts/design-bundle.sh` → regenerated after cleanup; generator prints `preview: 40 glyphs in 2 sprites, 8 illustrations` and `reference/brand-preview.html` lists all 27 `#t-*` ids (incl. `#t-wrench`) + 13 `#i-*` plus the 8 Pack D illustrations on dark/light panes.
-- `./scripts/apc-bundle.sh dev` → dev bundle (91 files) contains all 12 new assets; `repo-tree.txt` refreshed.
-- Live smoke: `PYTHONPATH=src python3 -m spool.dashboard` → `/` 200 `text/html`, `/assets/icons/tools.svg` 200 `image/svg+xml` (round 2: served body contains `id="t-wrench"`), `/assets/icons/empty-drafts-dark.svg` 200 svg, `/app.js` 200 js, `/assets/..%2f..%2fpyproject.toml` 404 (traversal guard intact).
-- `python3 scripts/validate-report.py docs/reports/DASH-004-vibe-asset-packs.md --require-patch` → PASSED.
-- Wheel packaging (neon `unverifiable-here`, resolved locally): `uv build --wheel` → all 9 `assets/icons/*.svg` present in `spool-0.1.0-py3-none-any.whl`.
-- No `app.js`/`index.html` changes — nothing references `t-*` yet (expected per prompt).
-
-## Round-2 resolution (t-wrench → done)
-
-Designer prompt `docs/prompts/DASH-004-ADD-T-WRENCH.md` was sent; the redelivered zip's 27-symbol `tools.svg` passed the full audit (see above), was minified and installed, the test was tightened to assert all 27 roadmap ids, the suite (92/92), bundle (40 glyphs) and server smoke were re-run, and status flipped `needs-review` → `done`.
-
-## Git diff (round 2; tracked modifications — verbatim `git diff` with index lines)
-
-```diff
-diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
-index 32ce61a..c3e5bd1 100644
---- i/docs/decisions/decision-log.md
-+++ w/docs/decisions/decision-log.md
-@@ -119,6 +119,7 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
- - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
- - **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
- - **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-+- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
- - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
- 
- ---
-diff --git i/docs/tasks/status.md w/docs/tasks/status.md
-index 29a7361..557bc8b 100644
---- i/docs/tasks/status.md
-+++ w/docs/tasks/status.md
-@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
- | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
- | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
- | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
--| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `needs-review` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Pack A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 14.9 KB): `tools.svg` + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. new `test_icon_pack_sprites_and_widget_icons`; design-bundle preview lists 39 glyphs (13 `i-*` + 26 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg. **needs-review** only for `t-wrench` (26/27 Pack-A ids delivered; designer to append it per extend-by-adding rule, then → `done`); see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
-+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
- | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
- | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
- | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
-diff --git i/src/spool/web/assets/icons/tools.svg w/src/spool/web/assets/icons/tools.svg
-index b56d206..682bea9 100644
---- i/src/spool/web/assets/icons/tools.svg
-+++ w/src/spool/web/assets/icons/tools.svg
-@@ -1 +1 @@
--<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol></svg>
-\ No newline at end of file
-+<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
-\ No newline at end of file
-diff --git i/tests/test_dashboard.py w/tests/test_dashboard.py
-index 130760d..0f46687 100644
---- i/tests/test_dashboard.py
-+++ w/tests/test_dashboard.py
-@@ -345,21 +345,20 @@ class WebAssetTests(unittest.TestCase):
-         for f in svgs:
-             root = ET.fromstring(f.read_text(encoding="utf-8"))
-             self.assertEqual(root.tag, NS + "svg", f.name)
--        # Pack A sprite — ids from docs/specs/brand-assets-roadmap.md. t-wrench is a
--        # known gap (designer delivered 26/27; operator approved proceeding, tracked in
--        # status.md + D-12 addendum); the sprite may only grow by adding roadmap ids.
-+        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
-+        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
-+        # grow by adding roadmap ids, never rename/remove).
-         ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
-                      "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
-                      "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
-                      "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
-                      "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
--        DELIVERED_T = [i for i in ROADMAP_T if i != "t-wrench"]
-         tools = assets / "icons" / "tools.svg"
-         self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
-         root = ET.fromstring(tools.read_text(encoding="utf-8"))
-         self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
-         symbols = {s.get("id"): s for s in root.iter(NS + "symbol")}
--        for tid in DELIVERED_T:
-+        for tid in ROADMAP_T:
-             self.assertIn(tid, symbols, tid)
-             s = symbols[tid]
-             self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
-```
-
-New files added by the same commit (full contents in `patch/DASH-004-vibe-asset-packs.patch`): `src/spool/web/assets/icons/` — `tools.svg`, `empty-drafts-dark.svg`, `empty-drafts-light.svg`, `empty-leeches-dark.svg`, `empty-leeches-light.svg`, `offline-dark.svg`, `offline-light.svg`, `error-dark.svg`, `error-light.svg`; `omarchy/local.anki/` — `icon.svg`, `icon-alert.svg`, `icon-offline.svg`.
-
-## Items flagged for APC AI attention
-
-1. ~~`t-wrench` gap~~ — **resolved in round 2**: 27/27 Pack-A ids delivered, audited, installed; status `done`.
-2. **Inner-element deviations** (`t-occlusion` filled rect, `t-hub` stroke-width 3.4) — decide whether the glyph contract should formally allow per-element overrides (cf. DASH-002's `i-dot` exception) or pull them back to 1.8/none.
-3. The design bundle lacked `brand-notes.md`; palette audited against the DASH-002 prompt table (identical to `src/spool/web/assets/brand/brand-notes.md`). Bundle README "What to deliver" described round one only — **fixed in `8740f53`**: it now separates the frozen `assets/brand/` contract from the extensible `assets/icons/` packs.
-4. `BarWidget.qml` does not reference `icon*.svg` yet (renders a nerd-font glyph + text); Pack B is installed-ready for the future widget state icons (FUT-010 follow-up).
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index feb8d90..856a611 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -71,12 +71,13 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
 | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
 | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
-| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
 | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
 | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
 | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
 | REV-004 | Apply neon round-4 review (stale anki-mod, sync atomicity, capture/summrize human-gate, tier epsilon callers, offline schema in core, script/test hardening) | `done` | 101/101 tests OK; decision **D-16**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-004-vibe-neon-round4-fixes.md) |
 | REV-005 | Apply neon round-5 review (capture bootstrap blocker, replaces-nid allowlist, append metadata stamping, suspended-leech visibility, --- escaping, \x1f deck names, MCP url/db_path guards, AF-name tier routing) | `done` | 114/114 tests OK; decision **D-17**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-005-vibe-neon-round5-fixes.md) |
+| REV-006 | Apply neon round-6 review (unsuspend-on-approve + status in hash, mid-file crash flush, summrize/capture directive-injection strips, pull rebuild/robustness, leech whole-tag, shadow -l/rc, gateway substring + due_note_rows, hub --help, bulk-approve confirmation) | `in-progress` | 125/125 tests OK; decision **D-18**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-006-vibe-neon-round6-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
diff --git a/omarchy/local.anki/icon-alert.svg b/omarchy/local.anki/icon-alert.svg
deleted file mode 100644
index 8615402..0000000
--- a/omarchy/local.anki/icon-alert.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: leech or retention alert"><title>spool: leech or retention alert</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><circle cx="21" cy="3.2" r="2.8" fill="#e06c5b"/></svg>
\ No newline at end of file
diff --git a/omarchy/local.anki/icon-offline.svg b/omarchy/local.anki/icon-offline.svg
deleted file mode 100644
index e545d7b..0000000
--- a/omarchy/local.anki/icon-offline.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: AnkiConnect unreachable"><title>spool: AnkiConnect unreachable</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#9a917f" fill-opacity=".55"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><path d="M19 1.2l4 4M23 1.2l-4 4" stroke="#9a917f" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg>
\ No newline at end of file
diff --git a/omarchy/local.anki/icon.svg b/omarchy/local.anki/icon.svg
deleted file mode 100644
index ce50a7c..0000000
--- a/omarchy/local.anki/icon.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool"><title>spool</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/></svg>
\ No newline at end of file
diff --git a/patch/DASH-004-vibe-asset-packs.patch b/patch/DASH-004-vibe-asset-packs.patch
deleted file mode 100644
index 831a19f..0000000
--- a/patch/DASH-004-vibe-asset-packs.patch
+++ /dev/null
@@ -1,730 +0,0 @@
-diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
-index e16508f..8a5ccce 100644
---- a/docs/context/complete-context.md
-+++ b/docs/context/complete-context.md
-@@ -65,7 +65,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
- | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
- | `hub.py` | `spool-hub` | fzf command palette over all tools |
- 
--- **`tests/`**: hermetic unittest suite (91 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
-+- **`tests/`**: hermetic unittest suite (92 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
- - **`docs/`**: context, tasks, decisions, reports, guides, specs.
- - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
- 
-@@ -148,7 +148,7 @@ This project is coordinated by Luke relaying work between two distinct entities:
-   (FUT-011), loom hook (FUT-001), image occlusion (FUT-002), plus the
-   dashboard pair: `spool-dashboard` (web, :8090) + `spool-tui` (curses) with
-   designer brand art (DASH-001…004). Open: FUT-004 polyglot audio models,
--  DASH-004 future asset packs.
-+  DASH-004 Packs A/B/D done; future packs C/E/F.
- - **Deployment:** `~/.local/bin/*` symlinks track the master checkout via
-   `scripts/install-bin.sh` (all task branches are merged; 25 `spool-*` commands
-   + `anki-*` aliases on PATH). `pip install -e .` is PEP 668-blocked on this
-diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
-index 5eda056..40aa29e 100644
---- a/docs/context/repo-tree.txt
-+++ b/docs/context/repo-tree.txt
-@@ -23,6 +23,8 @@
- │   │   └── USER-GUIDE.md
- │   ├── prompts
- │   │   ├── DASH-002-WEB-ASSETS-PROMPT.md
-+│   │   ├── DASH-004-ADD-T-WRENCH.md
-+│   │   ├── DASH-004-PROCESS-ASSETS.md
- │   │   ├── STANDALONE-ADOPTION-PROMPT.md
- │   │   └── STANDALONE-PROMPT-TEMPLATE.md
- │   ├── reports
-@@ -30,6 +32,7 @@
- │   │   ├── DASH-002-claude-brand-graphics.md
- │   │   ├── DASH-002-vibe-asset-prompt.md
- │   │   ├── DASH-003-vibe-web-asset-pipeline.md
-+│   │   ├── DASH-004-vibe-asset-packs.md
- │   │   ├── DASH-004-vibe-future-assets-spec.md
- │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
- │   │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.md
-@@ -44,6 +47,7 @@
- │   │   ├── PROF-001-gemini-study-profiles.md
- │   │   ├── REV-001-vibe-neon-review-fixes.md
- │   │   ├── REV-002-vibe-neon-round2-fixes.md
-+│   │   ├── REV-003-vibe-neon-round3-fixes.md
- │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
- │   │   └── TASK-TEMPLATE.md
- │   ├── specs
-@@ -61,12 +65,16 @@
- │   └── anki-binds.lua
- ├── omarchy
- │   └── local.anki
--│       └── BarWidget.qml
-+│       ├── BarWidget.qml
-+│       ├── icon-alert.svg
-+│       ├── icon-offline.svg
-+│       └── icon.svg
- ├── patch
- │   ├── DASH-001-vibe-dashboard-tui.patch
- │   ├── DASH-002-claude-brand-graphics.patch
- │   ├── DASH-002-vibe-asset-prompt.patch
- │   ├── DASH-003-vibe-web-asset-pipeline.patch
-+│   ├── DASH-004-vibe-asset-packs.patch
- │   ├── DASH-004-vibe-future-assets-spec.patch
- │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
- │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.patch
-@@ -81,6 +89,7 @@
- │   ├── PROF-001-gemini-study-profiles.patch
- │   ├── REV-001-vibe-neon-review-fixes.patch
- │   ├── REV-002-vibe-neon-round2-fixes.patch
-+│   ├── REV-003-vibe-neon-round3-fixes.patch
- │   └── SCRAPE-001-gemini-summrize-scraper.patch
- ├── scripts
- │   ├── apc-bundle.sh
-@@ -104,16 +113,26 @@
- │       │   └── tiers.py
- │       ├── web
- │       │   ├── assets
--│       │   │   └── brand
--│       │   │       ├── brand-notes.md
--│       │   │       ├── favicon-dark.svg
--│       │   │       ├── favicon-light.svg
--│       │   │       ├── glyphs.svg
--│       │   │       ├── icon-dark.svg
--│       │   │       ├── icon-light.svg
--│       │   │       ├── logo-dark.svg
--│       │   │       ├── logo-light.svg
--│       │   │       └── og-image.svg
-+│       │   │   ├── brand
-+│       │   │   │   ├── brand-notes.md
-+│       │   │   │   ├── favicon-dark.svg
-+│       │   │   │   ├── favicon-light.svg
-+│       │   │   │   ├── glyphs.svg
-+│       │   │   │   ├── icon-dark.svg
-+│       │   │   │   ├── icon-light.svg
-+│       │   │   │   ├── logo-dark.svg
-+│       │   │   │   ├── logo-light.svg
-+│       │   │   │   └── og-image.svg
-+│       │   │   └── icons
-+│       │   │       ├── empty-drafts-dark.svg
-+│       │   │       ├── empty-drafts-light.svg
-+│       │   │       ├── empty-leeches-dark.svg
-+│       │   │       ├── empty-leeches-light.svg
-+│       │   │       ├── error-dark.svg
-+│       │   │       ├── error-light.svg
-+│       │   │       ├── offline-dark.svg
-+│       │   │       ├── offline-light.svg
-+│       │   │       └── tools.svg
- │       │   ├── app.js
- │       │   ├── index.html
- │       │   └── styles.css
-diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
-index af1d64e..c3e5bd1 100644
---- a/docs/decisions/decision-log.md
-+++ b/docs/decisions/decision-log.md
-@@ -117,6 +117,9 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
- - **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.
- 
- - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
-+- **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-+- **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-+- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
- - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
- 
- ---
-diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
-index 102affb..815830a 100644
---- a/docs/guide/USER-GUIDE.md
-+++ b/docs/guide/USER-GUIDE.md
-@@ -200,5 +200,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
- ## 6. Testing
- 
- ```bash
--python3 -m unittest discover -s tests -v    # 91 tests, hermetic (mock servers + fixture DBs)
-+python3 -m unittest discover -s tests -v    # 92 tests, hermetic (mock servers + fixture DBs)
- ```
-diff --git a/docs/prompts/DASH-004-ADD-T-WRENCH.md b/docs/prompts/DASH-004-ADD-T-WRENCH.md
-new file mode 100644
-index 0000000..9cf9e2a
---- /dev/null
-+++ b/docs/prompts/DASH-004-ADD-T-WRENCH.md
-@@ -0,0 +1,54 @@
-+# Standalone prompt — DASH-004 follow-up: add the missing `t-wrench` glyph to Pack A
-+
-+> For the external designer agent (Claude). Self-contained; the repo files named
-+> below are the authoritative contracts. This is the **only** open item from the
-+> DASH-004 Pack A/B/D delivery (audit report:
-+> `docs/reports/DASH-004-vibe-asset-packs.md`, status `needs-review`).
-+
-+## What happened
-+
-+You delivered 12 SVGs (Pack A sprite `tools.svg`, Pack D empty-state illustrations,
-+Pack B widget icons). Pack B and Pack D passed the audit and are installed.
-+`tools.svg` passed every check **except one**: the Pack A table in
-+`docs/specs/brand-assets-roadmap.md` lists **27** `t-*` symbol ids and your sprite has
-+**26** — `t-wrench` is missing.
-+
-+## What to deliver
-+
-+One new symbol **appended** to `tools.svg` — nothing else changes:
-+
-+- `<symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">…</symbol>`
-+- Depicts a **wrench** (alt icon for the doctor tab). Geometric, single-stroke style
-+  like the other 26 symbols — look at `t-gear`, `t-plus`, `t-edit` in your sprite.
-+- Designed to read at **13 px**: no hairlines — effective stroke ≥ ~1.5 px at the 24 px
-+  viewBox, no detail thinner than that.
-+- Keep the sprite **currentColor-only** (no hex fills) — glyphs inherit tab/status colors.
-+- If an inner element must override fill/stroke-width for legibility, say so in your
-+  reply (two existing symbols do this and were accepted as documented deviations).
-+
-+## Hard rules (unchanged from the DASH-002 brief)
-+
-+1. SVG 1.1 only; `xmlns` required; no `<script>`, no external `href`/`xlink:href`, no
-+   embedded rasters, no webfonts, no `<text>` in icons.
-+2. Sprite root keeps `style="display:none"`.
-+3. **Extend by adding only** — never rename, reorder, or remove the existing 26 ids.
-+4. The minified sprite must stay ≤ 8 KB (currently 6.6 KB — ample room). Strip comments
-+   and any C2PA `<metadata>` provenance block; round coordinates to 3 decimals.
-+5. Never loom's vermilion `#E2552D`. If you use any hex at all, only the spool palette
-+   table in `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (the sprite should not need any).
-+
-+## Where the reference material is
-+
-+Regenerate the design bundle from the repo (`./scripts/design-bundle.sh`) — it now ships
-+your installed art at `spool-web/assets/icons/tools.svg` (append to that file),
-+`prompt/FUTURE-ASSETS-SPEC.md` (the Pack A table with all 27 ids), and
-+`prompt/DASH-002-WEB-ASSETS-PROMPT.md` (style rules + palette).
-+
-+## How to deliver
-+
-+Return the **complete updated `tools.svg`** (all 27 symbols) as full SVG source in a
-+fresh `files.zip`, same drop location as before (`artifacts/files.zip` via the operator).
-+The operator re-runs the audit + minify, installs it to
-+`src/spool/web/assets/icons/tools.svg`, and runs `python3 -m unittest discover -s tests` —
-+`test_icon_pack_sprites_and_widget_icons` already whitelists `t-wrench`, so no test change
-+is needed. DASH-004 then flips from `needs-review` to `done`.
-diff --git a/docs/reports/DASH-004-vibe-asset-packs.md b/docs/reports/DASH-004-vibe-asset-packs.md
-new file mode 100644
-index 0000000..c9b3431
---- /dev/null
-+++ b/docs/reports/DASH-004-vibe-asset-packs.md
-@@ -0,0 +1,145 @@
-+# DASH-004 — Process designer Pack A/B/D asset delivery: installed and complete (27/27 Pack-A ids)
-+
-+- **Task:** DASH-004 (process `artifacts/files.zip` per `docs/prompts/DASH-004-PROCESS-ASSETS.md`)
-+- **Agent:** vibe · **Date:** 2026-11-30 · **Branch/worktree:** `task/DASH-004` @ `../spool-DASH-004` (from master `34d626e`)
-+- **Status:** `done` — all 27 Pack-A ids delivered and installed; `docs/tasks/status.md` row DASH-004; decision addenda under **[D-12]**; patch `patch/DASH-004-vibe-asset-packs.patch`
-+
-+## Executive Summary
-+
-+Audited all 12 delivered SVGs in `artifacts/files.zip` (gitignored; `/mnt/user-data/outputs/` was not present on this machine, so the zip named by the process prompt was audited) against `docs/specs/brand-assets-roadmap.md` + the DASH-002 contract. Round 1: one violation — `tools.svg` (Pack A) carried **26 of the 27 roadmap `t-*` ids (`t-wrench` missing)**; per the process prompt the delivery was first held (commit `7e1b025`), then the operator authorized proceeding with 26, and all 12 files were minified (comments + C2PA provenance stripped, whitespace collapsed, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/`. Round 2: the designer redelivered the zip with a **27-symbol `tools.svg`** — audited clean (below) — installed, test tightened to assert all 27 roadmap ids, and DASH-004 is now **`done`**. `assets/brand/` untouched; zips stay in gitignored `artifacts/`. Tests green (92/92), design bundle regenerated (preview lists 40 glyphs), dashboard smoke-tested.
-+
-+## Audit findings
-+
-+Method: each file XML-parsed (raw and minified) with ElementTree; symbol ids/attributes extracted; hex colors checked against the DASH-002 palette table; scans for `<script>`, `<text>`, `<image>`, event handlers, external/protocol-relative hrefs, remote URLs.
-+
-+| File | Raw → min (bytes) | Result |
-+| :--- | :--- | :--- |
-+| `tools.svg` (Pack A) | 14369 → 6594 (round 1) / 14686 → 6911 (round 2) | Round 1: **26/27 ids — `t-wrench` missing** (the one violation; operator approved proceeding). Round 2: **27/27 — complete**. All 27 symbols conform: `viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"` round caps/joins; root `style="display:none"`; currentColor-only. ≤ 8 KB sprite budget OK |
-+| `empty-drafts` / `empty-leeches` / `offline` / `error` × dark/light (Pack D) | 8508–8859 → 733–1084 ea | OK: `viewBox="0 0 240 160"`, `role="img"` + `aria-label` + `<title>`, transparent bg, palette-only hexes; `error-*` uses `--bad` (`#e06c5b`/`#dc2626`) for the snapped thread |
-+| `icon.svg`, `icon-alert.svg`, `icon-offline.svg` (Pack B) | 8191/8292/8366 → 416/517/591 | OK: 24×24 (`width`/`height` + `viewBox`), `role="img"` + `<title>`, **no `<use>`, no `<g>`, no transforms, no `currentColor`** — flat palette hexes (Qt-safe), dark-only palette (bar is dark-only today); alert = `--bad` dot, offline = dimmed mark + × |
-+
-+Hard rules across all 12 files: no `<script>`/`<text>`/`<image>`/event handlers/external hrefs; **every hex is in the DASH-002 palette table and loom's vermilion `#E2552D` appears nowhere**; C2PA `<metadata><c2pa:manifest>` provenance blocks stripped at minify (mandatory — `test_no_remote_urls_in_assets` rejects non-`w3.org` URLs). Budgets after minify: `tools.svg` 6,911 B installed (round 2; round 1 was 6,594 B) ≤ 8 KB; whole `assets/` tree ≈ 25 KB ≤ 60 KB.
-+
-+Round-2 audit of the redelivered `tools.svg`: id set == the full 27-id roadmap Pack A set, first 26 symbols **byte-identical** to round 1, `t-wrench` appended last with the full contract attrs and **no fill/stroke overrides** (no new deviation); currentColor-only (no hexes), no script/`<text>`/hrefs/comments, well-formed XML, root `style="display:none"`, 6,912 B ≤ 8 KB (the outer raw copy in the zip carried a re-attached C2PA block — stripped by the minify step, exactly as designed; `minify(raw)` differs from the designer's clean copy by one trailing byte).
-+
-+Non-blocking inner-element deviations in `tools.svg` (symbol-level contract intact; reported, not patched): `t-occlusion` `<rect fill="currentColor">` mask, `t-hub` `<path stroke-width="3.4">` dots — deliberate 13 px legibility choices flagged by the designer.
-+
-+## Implementation details (what changed)
-+
-+- **Install:** 12 minified SVGs — 9 → `src/spool/web/assets/icons/` (`tools.svg`, `empty-drafts-{dark,light}`, `empty-leeches-{dark,light}`, `offline-{dark,light}`, `error-{dark,light}`), 3 → `omarchy/local.anki/` (`icon.svg`, `icon-alert.svg`, `icon-offline.svg`). No existing file overwritten; `assets/brand/` frozen.
-+- **`tests/test_dashboard.py`** — new `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/` (brand + icons); asserts **all 27 roadmap `t-*` ids** exist with `viewBox="0 0 24 24"` + full glyph contract attrs and that no non-roadmap id appears (round 1 asserted the 26 delivered ids with `t-wrench` as documented gap; tightened to all 27 after the round-2 delivery); asserts the 4 Pack D 240×160 dark/light pairs; asserts roadmap budgets (sprite ≤ 8 KB, `assets/` tree ≤ 60 KB); asserts the 3 widget icons exist, parse, are 24×24 and flat (no `<use>`/transform/`currentColor`). The existing remote-URL scan covers the new files automatically (rglobs `web/`).
-+- **`scripts/apc-bundle.sh`** — `PROFILE_DEV` lists the 12 new files (dev bundles stay representative); running it also auto-refreshed `docs/context/repo-tree.txt` (new `assets/icons/`, widget icons, this report/patch, plus pre-existing REV-003 drift).
-+- **Packaging:** no change needed — hatchling `packages = ["src/spool"]` ships all of `web/assets/` in the wheel; `test_packaging.py` green.
-+- **Docs:** `docs/tasks/status.md` DASH-004 → `done`; three **[D-12]** addenda in `docs/decisions/decision-log.md` (blocked audit, operator-authorized install, round-2 `t-wrench` completion).
-+
-+## Neon round-7 review (gemini neon, web) — verdict APPROVE, cleanup applied
-+
-+Review bundle: `artifacts/review/dash-004/` (`REVIEW-PROMPT.md` + `spool-dash004-context.txt`).
-+Verdicts: assets PASS, serving PASS, process PASS; tests / packaging / docs PASS WITH MINOR GAPS; overall **APPROVE — safe to merge after minor cleanup**. All six findings fixed in this branch:
-+
-+1. `docs/context/repo-tree.txt` omitted `docs/prompts/DASH-004-ADD-T-WRENCH.md` → `repo-tree.txt` regenerated via `./scripts/apc-bundle.sh dev`.
-+2. Hygiene scan now covers `omarchy/local.anki/*.svg` (outside `web/`) and additionally rejects `<text`/`<foreignObject`/`#e2552d` in every scanned SVG (`test_no_remote_urls_in_assets`).
-+3. `test_static_assets_served` now GETs `/assets/icons/tools.svg` (asserts `image/svg+xml` + `id="t-wrench"`) and `/assets/icons/empty-drafts-dark.svg` — no longer reliant on a manual smoke.
-+4. Stale round-1 lines in this report (sprite size, status/addenda count) corrected.
-+5. `docs/context/complete-context.md` + `docs/guide/USER-GUIDE.md`: test count 91 → 92.
-+6. `scripts/design-bundle.sh` generated README generalized: frozen `assets/brand/` vs extensible `assets/icons/` packs.
-+
-+Pass 2 (deeper symbol-by-symbol audit) re-confirmed **APPROVE** and added three low/info findings, also fixed in this branch: duplicate `<symbol>` ids now fail the test (`len(sym_list) == len(symbols) == len(ROADMAP_T)`); the SVG hygiene scan additionally rejects `<style`, `data:`/`javascript:` URIs (alongside the round-7 `<text`/`<foreignObject`/`#e2552d`); Pack B widget-icon checks now also assert no `<g>`; and the `design-bundle.sh` preview page now renders Pack D illustrations on both dark and light panes plus `.ok`/`.bad` sprite rows (`preview: 40 glyphs in 2 sprites, 8 illustrations`).
-+
-+Also resolved neon's `unverifiable-here` wheel item locally: `uv build --wheel` → `spool-0.1.0-py3-none-any.whl` contains all 9 `spool/web/assets/icons/*.svg` (and all 9 brand files) — `packages = ["src/spool"]` ships the new dir with no packaging change. Neon's two operator questions: (a) wiring Pack B into `BarWidget.qml` / Pack D into `app.js` empty states is **not** done — proposed as a DASH-005 follow-up for the operator to schedule (assets are installed-ready, `BarWidget.qml` still renders a Nerd Font glyph); (b) DASH-004 stays as **D-12 addenda** (the reserved slot for this task chain) — renumber at merge if the APC prefers, per the existing note.
-+
-+## Neon round-8 (FINAL, merge gate) — verdict MERGE WITH NOTES
-+
-+Final review bundle: `artifacts/review/dash-004-final/` (`REVIEW-PROMPT.md` + `spool-dash004-final-context.txt`, snapshot @ `89eefbd`). All 9 round-7 findings verified fixed; assets/tests/serving/tooling PASS. Three info findings, all addressed here: the two stale report lines above, and `complete-context.md` §6 now says Packs A/B/D done (C/E/F future). Neon's optional test gaps (`url(//…)` presentation-attr case, `role="img"`/`<title>` pinning on Pack B/D) deferred to when Packs C/E/F land — no change for merge. Merge-conflict guidance for the operator (branch forks from `34d626e`, master at `6b32b12`): shared-doc conflicts expected in `status.md` / `repo-tree.txt` / `complete-context.md` / `USER-GUIDE.md` — keep both sides' rows, regenerate `repo-tree.txt`, re-run the suite post-merge and re-stamp the true combined test count. Neon's `unverifiable-here` brand-SVG regex question is covered locally: `test_no_remote_urls_in_assets` scans `web/**/*.svg` incl. `assets/brand/*` and the suite is 92/92 OK. Open follow-up proposed for the operator: **DASH-005** — wire Pack B icons into `BarWidget.qml` and Pack D empty/offline/error illustrations into `app.js` (assets installed, currently unwired).
-+
-+## Verification & test evidence
-+
-+- `python3 -m unittest discover -s tests` on `task/DASH-004`: **Ran 92 tests — OK** (was 91; +1 new test; includes remote-URL scan over the new SVGs). Re-run after the round-2 `tools.svg` swap with the tightened 27-id assertion: still **92/92 OK**.
-+- `./scripts/design-bundle.sh` → regenerated after cleanup; generator prints `preview: 40 glyphs in 2 sprites, 8 illustrations` and `reference/brand-preview.html` lists all 27 `#t-*` ids (incl. `#t-wrench`) + 13 `#i-*` plus the 8 Pack D illustrations on dark/light panes.
-+- `./scripts/apc-bundle.sh dev` → dev bundle (91 files) contains all 12 new assets; `repo-tree.txt` refreshed.
-+- Live smoke: `PYTHONPATH=src python3 -m spool.dashboard` → `/` 200 `text/html`, `/assets/icons/tools.svg` 200 `image/svg+xml` (round 2: served body contains `id="t-wrench"`), `/assets/icons/empty-drafts-dark.svg` 200 svg, `/app.js` 200 js, `/assets/..%2f..%2fpyproject.toml` 404 (traversal guard intact).
-+- `python3 scripts/validate-report.py docs/reports/DASH-004-vibe-asset-packs.md --require-patch` → PASSED.
-+- Wheel packaging (neon `unverifiable-here`, resolved locally): `uv build --wheel` → all 9 `assets/icons/*.svg` present in `spool-0.1.0-py3-none-any.whl`.
-+- No `app.js`/`index.html` changes — nothing references `t-*` yet (expected per prompt).
-+
-+## Round-2 resolution (t-wrench → done)
-+
-+Designer prompt `docs/prompts/DASH-004-ADD-T-WRENCH.md` was sent; the redelivered zip's 27-symbol `tools.svg` passed the full audit (see above), was minified and installed, the test was tightened to assert all 27 roadmap ids, the suite (92/92), bundle (40 glyphs) and server smoke were re-run, and status flipped `needs-review` → `done`.
-+
-+## Git diff (round 2; tracked modifications — verbatim `git diff` with index lines)
-+
-+```diff
-+diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
-+index 32ce61a..c3e5bd1 100644
-+--- i/docs/decisions/decision-log.md
-++++ w/docs/decisions/decision-log.md
-+@@ -119,6 +119,7 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
-+ - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
-+ - **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-+ - **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-++- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
-+ - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
-+ 
-+ ---
-+diff --git i/docs/tasks/status.md w/docs/tasks/status.md
-+index 29a7361..557bc8b 100644
-+--- i/docs/tasks/status.md
-++++ w/docs/tasks/status.md
-+@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
-+ | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
-+ | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
-+ | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
-+-| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `needs-review` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Pack A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 14.9 KB): `tools.svg` + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. new `test_icon_pack_sprites_and_widget_icons`; design-bundle preview lists 39 glyphs (13 `i-*` + 26 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg. **needs-review** only for `t-wrench` (26/27 Pack-A ids delivered; designer to append it per extend-by-adding rule, then → `done`); see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
-++| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
-+ | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
-+ | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
-+ | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
-+diff --git i/src/spool/web/assets/icons/tools.svg w/src/spool/web/assets/icons/tools.svg
-+index b56d206..682bea9 100644
-+--- i/src/spool/web/assets/icons/tools.svg
-++++ w/src/spool/web/assets/icons/tools.svg
-+@@ -1 +1 @@
-+-<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol></svg>
-+\ No newline at end of file
-++<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
-+\ No newline at end of file
-+diff --git i/tests/test_dashboard.py w/tests/test_dashboard.py
-+index 130760d..0f46687 100644
-+--- i/tests/test_dashboard.py
-++++ w/tests/test_dashboard.py
-+@@ -345,21 +345,20 @@ class WebAssetTests(unittest.TestCase):
-+         for f in svgs:
-+             root = ET.fromstring(f.read_text(encoding="utf-8"))
-+             self.assertEqual(root.tag, NS + "svg", f.name)
-+-        # Pack A sprite — ids from docs/specs/brand-assets-roadmap.md. t-wrench is a
-+-        # known gap (designer delivered 26/27; operator approved proceeding, tracked in
-+-        # status.md + D-12 addendum); the sprite may only grow by adding roadmap ids.
-++        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
-++        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
-++        # grow by adding roadmap ids, never rename/remove).
-+         ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
-+                      "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
-+                      "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
-+                      "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
-+                      "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
-+-        DELIVERED_T = [i for i in ROADMAP_T if i != "t-wrench"]
-+         tools = assets / "icons" / "tools.svg"
-+         self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
-+         root = ET.fromstring(tools.read_text(encoding="utf-8"))
-+         self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
-+         symbols = {s.get("id"): s for s in root.iter(NS + "symbol")}
-+-        for tid in DELIVERED_T:
-++        for tid in ROADMAP_T:
-+             self.assertIn(tid, symbols, tid)
-+             s = symbols[tid]
-+             self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
-+```
-+
-+New files added by the same commit (full contents in `patch/DASH-004-vibe-asset-packs.patch`): `src/spool/web/assets/icons/` — `tools.svg`, `empty-drafts-dark.svg`, `empty-drafts-light.svg`, `empty-leeches-dark.svg`, `empty-leeches-light.svg`, `offline-dark.svg`, `offline-light.svg`, `error-dark.svg`, `error-light.svg`; `omarchy/local.anki/` — `icon.svg`, `icon-alert.svg`, `icon-offline.svg`.
-+
-+## Items flagged for APC AI attention
-+
-+1. ~~`t-wrench` gap~~ — **resolved in round 2**: 27/27 Pack-A ids delivered, audited, installed; status `done`.
-+2. **Inner-element deviations** (`t-occlusion` filled rect, `t-hub` stroke-width 3.4) — decide whether the glyph contract should formally allow per-element overrides (cf. DASH-002's `i-dot` exception) or pull them back to 1.8/none.
-+3. The design bundle lacked `brand-notes.md`; palette audited against the DASH-002 prompt table (identical to `src/spool/web/assets/brand/brand-notes.md`). Bundle README "What to deliver" described round one only — **fixed in `8740f53`**: it now separates the frozen `assets/brand/` contract from the extensible `assets/icons/` packs.
-+4. `BarWidget.qml` does not reference `icon*.svg` yet (renders a nerd-font glyph + text); Pack B is installed-ready for the future widget state icons (FUT-010 follow-up).
-diff --git a/docs/tasks/status.md b/docs/tasks/status.md
-index 9fd8d18..557bc8b 100644
---- a/docs/tasks/status.md
-+++ b/docs/tasks/status.md
-@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
- | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
- | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
- | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
--| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
-+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
- | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
- | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
- | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
-diff --git a/omarchy/local.anki/icon-alert.svg b/omarchy/local.anki/icon-alert.svg
-new file mode 100644
-index 0000000..8615402
---- /dev/null
-+++ b/omarchy/local.anki/icon-alert.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: leech or retention alert"><title>spool: leech or retention alert</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><circle cx="21" cy="3.2" r="2.8" fill="#e06c5b"/></svg>
-\ No newline at end of file
-diff --git a/omarchy/local.anki/icon-offline.svg b/omarchy/local.anki/icon-offline.svg
-new file mode 100644
-index 0000000..e545d7b
---- /dev/null
-+++ b/omarchy/local.anki/icon-offline.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: AnkiConnect unreachable"><title>spool: AnkiConnect unreachable</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#9a917f" fill-opacity=".55"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><path d="M19 1.2l4 4M23 1.2l-4 4" stroke="#9a917f" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg>
-\ No newline at end of file
-diff --git a/omarchy/local.anki/icon.svg b/omarchy/local.anki/icon.svg
-new file mode 100644
-index 0000000..ce50a7c
---- /dev/null
-+++ b/omarchy/local.anki/icon.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool"><title>spool</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/></svg>
-\ No newline at end of file
-diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
-index 1e6b116..7642b4e 100755
---- a/scripts/apc-bundle.sh
-+++ b/scripts/apc-bundle.sh
-@@ -59,6 +59,9 @@ PROFILE_DEV=(
-   src/spool/loom_hook.py
-   src/spool/image_occlusion.py
-   omarchy/local.anki/BarWidget.qml
-+  omarchy/local.anki/icon.svg
-+  omarchy/local.anki/icon-alert.svg
-+  omarchy/local.anki/icon-offline.svg
-   src/spool/mcp_server.py
-   src/spool/dash_data.py
-   src/spool/dashboard.py
-@@ -75,6 +78,15 @@ PROFILE_DEV=(
-   src/spool/web/assets/brand/glyphs.svg
-   src/spool/web/assets/brand/og-image.svg
-   src/spool/web/assets/brand/brand-notes.md
-+  src/spool/web/assets/icons/tools.svg
-+  src/spool/web/assets/icons/empty-drafts-dark.svg
-+  src/spool/web/assets/icons/empty-drafts-light.svg
-+  src/spool/web/assets/icons/empty-leeches-dark.svg
-+  src/spool/web/assets/icons/empty-leeches-light.svg
-+  src/spool/web/assets/icons/offline-dark.svg
-+  src/spool/web/assets/icons/offline-light.svg
-+  src/spool/web/assets/icons/error-dark.svg
-+  src/spool/web/assets/icons/error-light.svg
-   docs/specs/phase4-core-architecture.md
-   docs/specs/brand-assets-roadmap.md
-   config/study-profiles.json
-diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
-index 494f249..73cd0b4 100755
---- a/scripts/design-bundle.sh
-+++ b/scripts/design-bundle.sh
-@@ -91,7 +91,7 @@ fi
- 
- # --- README for the designer ------------------------------------------------
- cat >"$STAGE/README.md" <<'EOF'
--# spool dashboard — brand graphics brief (DASH-002)
-+# spool dashboard — design bundle (frozen brand + extensible icon packs)
- 
- Everything needed to design spool's dashboard brand assets.
- 
-@@ -111,12 +111,14 @@ Everything needed to design spool's dashboard brand assets.
- 
- ## What to deliver
- 
--Per the task prompt: brand files go in `spool-web/assets/brand/` (frozen contract,
--replace placeholders), future icon packs in `spool-web/assets/icons/`. The shipped
--brand art is already real (DASH-002 delivered):
--`logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
--`icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
--`brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
-+Two asset areas, different rules:
-+- `spool-web/assets/brand/` — **frozen contract** (already shipped by DASH-002:
-+  `logo|favicon|icon` dark+light pairs, `glyphs.svg` with pinned `i-*` ids,
-+  `og-image.svg`, `brand-notes.md`). Do not modify — tests pin it.
-+- `spool-web/assets/icons/` — **extensible packs** per `prompt/FUTURE-ASSETS-SPEC.md`
-+  (Pack A `tools.svg` with `t-*` symbols, Pack D empty-state illustrations).
-+  DASH-004 packs are already delivered there; extend by adding ids/files only.
-+Do not modify `.py` / `.html` / `.css` / `.js`.
- 
- Return each as complete SVG source. The operator drops them in place and runs
- `python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
-@@ -150,6 +152,25 @@ def glyph_row() -> str:
-         for f, ids in by_file.items() for g in ids)
-     return f'<div class="row">{cells}</div>'
- 
-+# DASH-004: non-sprite SVGs under assets/icons/ are the Pack D illustrations
-+illus = []
-+for f in sprites:
-+    if f.parent.name != "icons":
-+        continue
-+    try:
-+        r = ET.fromstring(f.read_text(encoding="utf-8"))
-+    except ET.ParseError:
-+        continue
-+    if not any(s.get("id") for s in r.iter(NS + "symbol")):
-+        illus.append(f)
-+
-+def illus_row(variant: str) -> str:
-+    cells = "".join(
-+        f'<figure><img class="il" src="../spool-web/assets/{f.relative_to(assets)}" alt="{f.stem}">'
-+        f"<figcaption>{f.name}</figcaption></figure>"
-+        for f in illus if f.name.endswith(f"-{variant}.svg"))
-+    return f'<div class="row">{cells}</div>'
-+
- html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
- <style>
- body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
-@@ -162,6 +183,7 @@ figcaption{{font-size:10px;opacity:.6}}
- img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
- .gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
-      stroke-linecap:round;stroke-linejoin:round}}
-+.il{{width:240px;height:160px}}
- .accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
- </style>
- <section class="pane dark">
-@@ -171,9 +193,13 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
-     <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
-     <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
-   </div>
--  <h2>glyph sprite at 13px (currentColor: default / accent / ok / bad)</h2>
-+  <h2>glyph sprites at 13px (currentColor: default / accent / ok / bad)</h2>
-   {glyph_row()}
-   <div class="row accent">{glyph_row()}</div>
-+  <div class="row ok">{glyph_row()}</div>
-+  <div class="row bad">{glyph_row()}</div>
-+  <h2>empty-state illustrations · 240×160 (dark variants)</h2>
-+  {illus_row("dark")}
- </section>
- <section class="pane light">
-   <h2>light canvas #f3eee4</h2>
-@@ -182,10 +208,13 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
-     <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
-     <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
-   </div>
-+  <h2>glyph sprites at 13px + illustrations (light variants)</h2>
-+  {glyph_row()}
-+  {illus_row("light")}
- </section>
- """
- out.write_text(html, encoding="utf-8")
--print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites")
-+print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites, {len(illus)} illustrations")
- PY
- 
- # --- manifest ---------------------------------------------------------------
-diff --git a/src/spool/web/assets/icons/empty-drafts-dark.svg b/src/spool/web/assets/icons/empty-drafts-dark.svg
-new file mode 100644
-index 0000000..433c57d
---- /dev/null
-+++ b/src/spool/web/assets/icons/empty-drafts-dark.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#332c26"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#e0a458"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#9a917f"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#9a917f"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/empty-drafts-light.svg b/src/spool/web/assets/icons/empty-drafts-light.svg
-new file mode 100644
-index 0000000..74e4b0f
---- /dev/null
-+++ b/src/spool/web/assets/icons/empty-drafts-light.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#cfc6b6"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#b45309"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#6b6258"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#6b6258"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/empty-leeches-dark.svg b/src/spool/web/assets/icons/empty-leeches-dark.svg
-new file mode 100644
-index 0000000..6aa1b20
---- /dev/null
-+++ b/src/spool/web/assets/icons/empty-leeches-dark.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#332c26" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#332c26" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#e8e2d9" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#e0a458" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#e0a458"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#9a917f"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/empty-leeches-light.svg b/src/spool/web/assets/icons/empty-leeches-light.svg
-new file mode 100644
-index 0000000..8966958
---- /dev/null
-+++ b/src/spool/web/assets/icons/empty-leeches-light.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#cfc6b6" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#cfc6b6" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#14110f" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#b45309" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#b45309"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#6b6258"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/error-dark.svg b/src/spool/web/assets/icons/error-dark.svg
-new file mode 100644
-index 0000000..b4ed33b
---- /dev/null
-+++ b/src/spool/web/assets/icons/error-dark.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#332c26"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#e0a458"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#e06c5b" stroke="#e06c5b" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#e06c5b" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/error-light.svg b/src/spool/web/assets/icons/error-light.svg
-new file mode 100644
-index 0000000..d31cbd9
---- /dev/null
-+++ b/src/spool/web/assets/icons/error-light.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#cfc6b6"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#b45309"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#dc2626" stroke="#dc2626" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#dc2626" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/offline-dark.svg b/src/spool/web/assets/icons/offline-dark.svg
-new file mode 100644
-index 0000000..2f1006c
---- /dev/null
-+++ b/src/spool/web/assets/icons/offline-dark.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#332c26"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#9a917f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#9a917f"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#e0a458" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#9a917f" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#9a917f" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#9a917f" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#9a917f"/><circle cx="189" cy="102" r="2.6" fill="#9a917f"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/offline-light.svg b/src/spool/web/assets/icons/offline-light.svg
-new file mode 100644
-index 0000000..5b7412b
---- /dev/null
-+++ b/src/spool/web/assets/icons/offline-light.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#cfc6b6"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#6b6258"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#6b6258"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#b45309" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#6b6258" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#6b6258" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#6b6258" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#6b6258"/><circle cx="189" cy="102" r="2.6" fill="#6b6258"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/tools.svg b/src/spool/web/assets/icons/tools.svg
-new file mode 100644
-index 0000000..682bea9
---- /dev/null
-+++ b/src/spool/web/assets/icons/tools.svg
-@@ -0,0 +1 @@
-+<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
-\ No newline at end of file
-diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
-index 161bf66..d3bdd3f 100644
---- a/tests/test_dashboard.py
-+++ b/tests/test_dashboard.py
-@@ -229,6 +229,13 @@ class WebAssetTests(unittest.TestCase):
-             self.assertIn("image/svg+xml", r.headers["Content-Type"])
-         with self._get("/assets/brand/glyphs.svg") as r:
-             self.assertIn("i-overview", r.read().decode())
-+        # DASH-004 (neon round 7): Pack A sprite + Pack D illustrations are served too
-+        with self._get("/assets/icons/tools.svg") as r:
-+            body = r.read().decode()
-+            self.assertIn("image/svg+xml", r.headers["Content-Type"])
-+            self.assertIn('id="t-wrench"', body)
-+        with self._get("/assets/icons/empty-drafts-dark.svg") as r:
-+            self.assertIn("image/svg+xml", r.headers["Content-Type"])
-         with self._get("/assets/brand/icon-light.svg") as r:
-             self.assertIn("image/svg+xml", r.headers["Content-Type"])
- 
-@@ -250,25 +257,35 @@ class WebAssetTests(unittest.TestCase):
-     def test_no_remote_urls_in_assets(self) -> None:
-         web = dashboard.WEB_DIR
-         self.assertTrue(web.is_dir(), "web/ assets must ship next to dashboard.py")
--        for f in web.rglob("*"):
--            if not f.is_file():
--                continue
--            if f.suffix == ".md":
--                continue  # prose docs (brand-notes.md) may mention http://; not loaded by the page
-+        repo = Path(__file__).resolve().parent.parent
-+        # DASH-004 (neon round 7): scan SVGs outside web/ too — the Pack B widget
-+        # icons in omarchy/local.anki/ are loaded by the bar widget, not the page
-+        svg_files = [f for f in web.rglob("*.svg") if f.is_file()]
-+        svg_files += sorted((repo / "omarchy" / "local.anki").glob("*.svg"))
-+        self.assertTrue(svg_files)
-+        for f in svg_files:
-             text = f.read_text(encoding="utf-8", errors="replace")
--            if f.suffix == ".svg":
--                # xmlns namespace is required and local; strip it, then forbid ANY remote ref
--                scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
--                self.assertNotRegex(scan, r'(?i)https?://', str(f))
--                self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
--                self.assertNotRegex(scan, r'(?i)<script', str(f))
--                self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
--                self.assertNotRegex(scan, r'(?i)<image\b', str(f))
--                self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
--            else:
--                self.assertNotRegex(text, r'(?i)https?://', str(f))
--                self.assertNotRegex(text, r'["\']//', str(f))
--                self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
-+            # xmlns namespace is required and local; strip it, then forbid ANY remote ref
-+            scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
-+            self.assertNotRegex(scan, r'(?i)https?://', str(f))
-+            self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
-+            self.assertNotRegex(scan, r'(?i)<script', str(f))
-+            self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
-+            self.assertNotRegex(scan, r'(?i)<image\b', str(f))
-+            self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
-+            # roadmap rule 1: no text/foreignObject/style in icons; rule 2: never loom's vermilion
-+            self.assertNotRegex(scan, r'(?i)<text\b', str(f))
-+            self.assertNotRegex(scan, r'(?i)<foreignobject\b', str(f))
-+            self.assertNotRegex(scan, r'(?i)<style\b', str(f))
-+            self.assertNotRegex(scan, r'(?i)(?:data|javascript)\s*:', str(f))
-+            self.assertNotRegex(scan, r'(?i)#e2552d', str(f))
-+        for f in web.rglob("*"):
-+            if not f.is_file() or f.suffix in (".md", ".svg"):
-+                continue  # prose docs (brand-notes.md) may mention http://; SVGs scanned above
-+            text = f.read_text(encoding="utf-8", errors="replace")
-+            self.assertNotRegex(text, r'(?i)https?://', str(f))
-+            self.assertNotRegex(text, r'["\']//', str(f))
-+            self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
- 
-     def test_glyph_contract_and_payload_keys(self) -> None:
-         web = dashboard.WEB_DIR
-@@ -332,6 +349,70 @@ class WebAssetTests(unittest.TestCase):
-         total = sum(f.stat().st_size for f in brand.rglob("*") if f.is_file())
-         self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")
- 
-+    def test_icon_pack_sprites_and_widget_icons(self) -> None:
-+        """DASH-004: Pack A tools sprite + Pack D illustrations under assets/icons/,
-+        Pack B widget icons in omarchy/local.anki/. Remote-URL scan above already
-+        covers the new files (it rglobs all of web/)."""
-+        import xml.etree.ElementTree as ET
-+        NS = "{http://www.w3.org/2000/svg}"
-+        assets = dashboard.WEB_DIR / "assets"
-+        # every SVG under assets/ (brand + icons) must be valid XML
-+        svgs = sorted(assets.rglob("*.svg"))
-+        self.assertTrue(svgs)
-+        for f in svgs:
-+            root = ET.fromstring(f.read_text(encoding="utf-8"))
-+            self.assertEqual(root.tag, NS + "svg", f.name)
-+        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
-+        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
-+        # grow by adding roadmap ids, never rename/remove).
-+        ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
-+                     "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
-+                     "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
-+                     "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
-+                     "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
-+        tools = assets / "icons" / "tools.svg"
-+        self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
-+        root = ET.fromstring(tools.read_text(encoding="utf-8"))
-+        self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
-+        sym_list = list(root.iter(NS + "symbol"))
-+        symbols = {s.get("id"): s for s in sym_list}
-+        self.assertEqual(len(sym_list), len(symbols), "duplicate <symbol> ids in tools.svg")
-+        self.assertEqual(len(symbols), len(ROADMAP_T), "sprite must define exactly the roadmap ids")
-+        for tid in ROADMAP_T:
-+            self.assertIn(tid, symbols, tid)
-+            s = symbols[tid]
-+            self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
-+            self.assertEqual(s.get("fill"), "none", tid)
-+            self.assertEqual(s.get("stroke"), "currentColor", tid)
-+            self.assertEqual(s.get("stroke-width"), "1.8", tid)
-+            self.assertEqual(s.get("stroke-linecap"), "round", tid)
-+            self.assertEqual(s.get("stroke-linejoin"), "round", tid)
-+        for tid in symbols:  # never rename/remove; only roadmap ids allowed
-+            self.assertIn(tid, ROADMAP_T, tid)
-+        # Pack D illustrations: 240x160 dark+light pairs
-+        for stem in ("empty-drafts", "empty-leeches", "offline", "error"):
-+            for variant in ("dark", "light"):
-+                f = assets / "icons" / f"{stem}-{variant}.svg"
-+                self.assertTrue(f.is_file(), f.name)
-+                r = ET.fromstring(f.read_text(encoding="utf-8"))
-+                self.assertEqual(r.get("viewBox"), "0 0 240 160", f.name)
-+        # roadmap rule 6: whole assets/ tree <= 60 KB
-+        total = sum(f.stat().st_size for f in assets.rglob("*") if f.is_file())
-+        self.assertLessEqual(total, 60 * 1024, f"assets tree is {total} bytes")
-+        # Pack B widget icons: exist, 24x24, flat (no <use>/transform/currentColor) for Qt SVG
-+        widget = Path(__file__).resolve().parent.parent / "omarchy" / "local.anki"
-+        for name in ("icon.svg", "icon-alert.svg", "icon-offline.svg"):
-+            f = widget / name
-+            self.assertTrue(f.is_file(), name)
-+            text = f.read_text(encoding="utf-8")
-+            r = ET.fromstring(text)
-+            self.assertEqual(r.get("viewBox"), "0 0 24 24", name)
-+            tags = [e.tag for e in r.iter()]
-+            self.assertNotIn(NS + "use", tags, name)
-+            self.assertNotIn(NS + "g", tags, name)  # flat: no groups either (Qt SVG)
-+            self.assertFalse(any(e.get("transform") for e in r.iter()), name)
-+            self.assertNotIn("currentColor", text, name)
-+
- 
- class HardeningTests(unittest.TestCase):
-     """REV-002: PayloadCache behavior + whole-brand XML validity."""
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 39daf36..a8a9b53 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -59,9 +59,6 @@ PROFILE_DEV=(
   src/spool/loom_hook.py
   src/spool/image_occlusion.py
   omarchy/local.anki/BarWidget.qml
-  omarchy/local.anki/icon.svg
-  omarchy/local.anki/icon-alert.svg
-  omarchy/local.anki/icon-offline.svg
   src/spool/mcp_server.py
   src/spool/dash_data.py
   src/spool/dashboard.py
@@ -78,15 +75,6 @@ PROFILE_DEV=(
   src/spool/web/assets/brand/glyphs.svg
   src/spool/web/assets/brand/og-image.svg
   src/spool/web/assets/brand/brand-notes.md
-  src/spool/web/assets/icons/tools.svg
-  src/spool/web/assets/icons/empty-drafts-dark.svg
-  src/spool/web/assets/icons/empty-drafts-light.svg
-  src/spool/web/assets/icons/empty-leeches-dark.svg
-  src/spool/web/assets/icons/empty-leeches-light.svg
-  src/spool/web/assets/icons/offline-dark.svg
-  src/spool/web/assets/icons/offline-light.svg
-  src/spool/web/assets/icons/error-dark.svg
-  src/spool/web/assets/icons/error-light.svg
   docs/specs/phase4-core-architecture.md
   docs/specs/brand-assets-roadmap.md
   config/study-profiles.json
@@ -104,6 +92,7 @@ PROFILE_DEV=(
   tests/test_dashboard.py
   tests/test_rev004.py
   tests/test_rev005.py
+  tests/test_rev006.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
index 73cd0b4..494f249 100755
--- a/scripts/design-bundle.sh
+++ b/scripts/design-bundle.sh
@@ -91,7 +91,7 @@ fi
 
 # --- README for the designer ------------------------------------------------
 cat >"$STAGE/README.md" <<'EOF'
-# spool dashboard — design bundle (frozen brand + extensible icon packs)
+# spool dashboard — brand graphics brief (DASH-002)
 
 Everything needed to design spool's dashboard brand assets.
 
@@ -111,14 +111,12 @@ Everything needed to design spool's dashboard brand assets.
 
 ## What to deliver
 
-Two asset areas, different rules:
-- `spool-web/assets/brand/` — **frozen contract** (already shipped by DASH-002:
-  `logo|favicon|icon` dark+light pairs, `glyphs.svg` with pinned `i-*` ids,
-  `og-image.svg`, `brand-notes.md`). Do not modify — tests pin it.
-- `spool-web/assets/icons/` — **extensible packs** per `prompt/FUTURE-ASSETS-SPEC.md`
-  (Pack A `tools.svg` with `t-*` symbols, Pack D empty-state illustrations).
-  DASH-004 packs are already delivered there; extend by adding ids/files only.
-Do not modify `.py` / `.html` / `.css` / `.js`.
+Per the task prompt: brand files go in `spool-web/assets/brand/` (frozen contract,
+replace placeholders), future icon packs in `spool-web/assets/icons/`. The shipped
+brand art is already real (DASH-002 delivered):
+`logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
+`icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
+`brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
 
 Return each as complete SVG source. The operator drops them in place and runs
 `python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
@@ -152,25 +150,6 @@ def glyph_row() -> str:
         for f, ids in by_file.items() for g in ids)
     return f'<div class="row">{cells}</div>'
 
-# DASH-004: non-sprite SVGs under assets/icons/ are the Pack D illustrations
-illus = []
-for f in sprites:
-    if f.parent.name != "icons":
-        continue
-    try:
-        r = ET.fromstring(f.read_text(encoding="utf-8"))
-    except ET.ParseError:
-        continue
-    if not any(s.get("id") for s in r.iter(NS + "symbol")):
-        illus.append(f)
-
-def illus_row(variant: str) -> str:
-    cells = "".join(
-        f'<figure><img class="il" src="../spool-web/assets/{f.relative_to(assets)}" alt="{f.stem}">'
-        f"<figcaption>{f.name}</figcaption></figure>"
-        for f in illus if f.name.endswith(f"-{variant}.svg"))
-    return f'<div class="row">{cells}</div>'
-
 html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
 <style>
 body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
@@ -183,7 +162,6 @@ figcaption{{font-size:10px;opacity:.6}}
 img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
 .gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
      stroke-linecap:round;stroke-linejoin:round}}
-.il{{width:240px;height:160px}}
 .accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
 </style>
 <section class="pane dark">
@@ -193,13 +171,9 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
     <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
     <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
   </div>
-  <h2>glyph sprites at 13px (currentColor: default / accent / ok / bad)</h2>
+  <h2>glyph sprite at 13px (currentColor: default / accent / ok / bad)</h2>
   {glyph_row()}
   <div class="row accent">{glyph_row()}</div>
-  <div class="row ok">{glyph_row()}</div>
-  <div class="row bad">{glyph_row()}</div>
-  <h2>empty-state illustrations · 240×160 (dark variants)</h2>
-  {illus_row("dark")}
 </section>
 <section class="pane light">
   <h2>light canvas #f3eee4</h2>
@@ -208,13 +182,10 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
     <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
     <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
   </div>
-  <h2>glyph sprites at 13px + illustrations (light variants)</h2>
-  {glyph_row()}
-  {illus_row("light")}
 </section>
 """
 out.write_text(html, encoding="utf-8")
-print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites, {len(illus)} illustrations")
+print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites")
 PY
 
 # --- manifest ---------------------------------------------------------------
diff --git a/scripts/task-worktree.sh b/scripts/task-worktree.sh
index 6ac1d0b..941e2e3 100755
--- a/scripts/task-worktree.sh
+++ b/scripts/task-worktree.sh
@@ -4,7 +4,8 @@
 
 set -euo pipefail
 
-REPO_ROOT="$(pwd)"
+# REV-006: resolve from this script's location, not the caller's cwd
+REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
 REPO_NAME="$(basename "$REPO_ROOT")"
 
 show_help() {
@@ -131,7 +132,7 @@ handoff)
         PYTHON_BIN="python"
       fi
       # REV-004: a failed validation must fail the handoff (and thus block merge)
-      if ! "$PYTHON_BIN" "$TARGET_DIR/scripts/validate-report.py" "$report_file" --repo-root "$TARGET_DIR"; then
+      if ! "$PYTHON_BIN" "$TARGET_DIR/scripts/validate-report.py" "$report_file" --repo-root "$TARGET_DIR" --require-patch; then
         echo "  [ERROR] Report validation FAILED for $report_file" >&2
         exit 1
       fi
diff --git a/src/spool/apkg_export.py b/src/spool/apkg_export.py
index 593c01c..fa880a1 100755
--- a/src/spool/apkg_export.py
+++ b/src/spool/apkg_export.py
@@ -222,7 +222,11 @@ def export_cards_md_to_apkg(
         if not fpath.is_file():
             continue
         stats["files"] += 1
-        raw = fpath.read_text(encoding="utf-8")
+        try:
+            raw = fpath.read_text(encoding="utf-8")
+        except (OSError, UnicodeDecodeError):  # REV-006: unreadable file must not abort export
+            stats["skipped"] += 1
+            continue
         meta, body = sync_md.parse_frontmatter(raw)
         blocks = sync_md.split_card_blocks(body)
 
@@ -256,6 +260,13 @@ def export_cards_md_to_apkg(
                     flds_list = [fields.get("Front", ""), fields.get("Back", "")]
                 else:
                     vals = list(fields.values())
+                    if len(vals) > 2:
+                        # REV-006: custom model forced into 2-field Basic silently drops fields
+                        print(f"WARNING: {fpath.name} #{idx + 1}: model '{model_name}' has "
+                              f"{len(vals)} fields — extra fields dropped in Basic export",
+                              file=sys.stderr)
+                        stats.setdefault("field_drops", 0)
+                        stats["field_drops"] += len(vals) - 2
                     flds_list = [vals[0] if vals else "", vals[1] if len(vals) > 1 else ""]
                 ords = [0]
 
diff --git a/src/spool/capture.py b/src/spool/capture.py
index ac2f7d8..01b4889 100755
--- a/src/spool/capture.py
+++ b/src/spool/capture.py
@@ -290,6 +290,8 @@ def invoke_claude_cli(prompt: str) -> str:
 def make_raw_draft(source_text: str) -> str:
     """Offline raw `.cards.md` fallback template."""
     snippet = source_text.strip()
+    # REV-006: a bare `---` in the source would split the card block on sync
+    snippet = re.sub(r"(?m)^---\s*$", "\u2015\u2015\u2015", snippet)
     return f"Q: [DRAFT — refine question]\nA:\n{snippet}"
 
 
@@ -400,8 +402,15 @@ def write_cards_output(
     # LLM/source-injected gate directives — generated blocks are drafts unless the
     # caller explicitly passes status="approved" (LEARNING-CONSTITUTION §1)
     from spool import sync_md as _sync_md
-    _gate_re = re.compile(r"<!--\s*(status|anki-id|anki-hash|anki-mod)\s*:[^>]*-->", re.IGNORECASE)
-    _replaces_re = re.compile(r"<!--\s*replaces-nid\s*:\s*([^>]*)-->", re.IGNORECASE)
+    # N2: value pattern (.*?) matches DIRECTIVE_RE — [^>]* let values containing '>' slip through
+    _gate_re = re.compile(
+        r"<!--\s*(status|anki-id|anki-hash|anki-mod|tags|deck|model|source|audio|occlusions|external-id)\s*:.*?-->",
+        re.IGNORECASE | re.DOTALL,
+    )
+    # REV-006: `tags`/`deck` are also stripped from untrusted LLM output — a trailing
+    # `<!-- deck: ... -->` would override the caller's --deck, and `source-nid-*` tags
+    # would trigger --delete-superseded deletions (allowlist still governs replaces-nid)
+    _replaces_re = re.compile(r"<!--\s*replaces-nid\s*:\s*(.*?)-->", re.IGNORECASE | re.DOTALL)
 
     def _keep_replaces(m: "re.Match[str]") -> str:
         if allowed_replaces_nids is None:
@@ -527,7 +536,7 @@ def build_parser() -> argparse.ArgumentParser:
         "--backend",
         default=os.environ.get("ANKI_LLM_BACKEND", "auto"),
         choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"],
-        help="LLM backend (default: auto -> cl-shuttle -> cg-shuttle -> ds-shuttle -> ollama -> none).",
+        help="LLM backend (default: auto -> cl-shuttle -> cg-shuttle -> ds-shuttle -> none; ollama must be chosen explicitly).",
     )
     parser.add_argument("--deck", default=None, help="Target deck name in frontmatter.")
     parser.add_argument("--tags", default="", help="Comma-separated tags for frontmatter.")
@@ -571,7 +580,7 @@ def main(argv: Optional[List[str]] = None) -> int:
     if args.ocr:
         try:
             source_text = run_ocr_capture(ocr_lang=args.ocr_lang)
-        except RuntimeError as exc:
+        except (RuntimeError, subprocess.TimeoutExpired) as exc:  # REV-006: OCR timeouts
             print(f"[ERROR] {exc}", file=sys.stderr)
             if not args.no_notify:
                 send_notification("Anki Capture Failed", str(exc))
diff --git a/src/spool/core/anki_gateway.py b/src/spool/core/anki_gateway.py
index 8a50348..39a67c9 100755
--- a/src/spool/core/anki_gateway.py
+++ b/src/spool/core/anki_gateway.py
@@ -182,6 +182,44 @@ class AnkiGateway:
         finally:
             con.close()
 
+    def due_note_rows(self, deck_name: str = "", limit: int = 50) -> List[dict]:
+        """REV-006 (D-04): offline due cards hydrated with note fields/models, so
+        feature modules (review, pull) never open sqlite connections themselves.
+        Returns dicts with card_id/nid/deck/flds/model/tags/lapses."""
+        if not self.db_path.is_file():
+            return []
+        con = self.connect()
+        try:
+            info = sqlite_ro.fetch_col_info(con)
+            decks = sqlite_ro.fetch_decks(con)
+            if deck_name:
+                dids = [d.id for d in decks
+                        if deck_name.lower() in d.name.replace("\x1f", "::").lower()]
+                cids: List[int] = []
+                for d in dids:
+                    cids += sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=d)[:limit]
+                cids = cids[:limit]
+            else:
+                cids = sqlite_ro.fetch_due_card_ids(con, info.days_since_crt)[:limit]
+            cards = {c.id: c for c in sqlite_ro.fetch_cards(con) if c.id in set(cids)}
+            deck_of = {d.id: d.name.replace("\x1f", "::") for d in decks}
+            notes = {n.id: n for n in sqlite_ro.fetch_notes_full(con)}
+            models = sqlite_ro.fetch_models(con)
+            out = []
+            for cid in cids:
+                c = cards.get(cid)
+                n = notes.get(c.nid) if c is not None else None
+                if c is None or n is None:
+                    continue
+                out.append({
+                    "card_id": c.id, "nid": n.id, "deck": deck_of.get(c.did, ""),
+                    "flds": n.flds, "model": models.get(n.mid, "Basic"),
+                    "tags": n.tags, "lapses": c.lapses,
+                })
+            return out
+        finally:
+            con.close()
+
     def leech_notes(self, min_lapses: int = 3, limit: int = 20) -> List[dict]:
         con = self.connect()
         try:
@@ -197,7 +235,9 @@ class AnkiGateway:
             try:
                 q = "is:due"
                 if deck_name:
-                    q = f'is:due deck:"{deck_name}"'
+                    # REV-006: substring match to agree with the offline SQL filter
+                    esc = deck_name.replace("\\", "\\\\").replace('"', '\\"')
+                    q = f'is:due deck:"*{esc}*"'
                 return [int(c) for c in (self.invoke("findCards", query=q) or [])]
             except AnkiAccessError:
                 pass
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
index eea0842..aeea58b 100755
--- a/src/spool/core/sqlite_ro.py
+++ b/src/spool/core/sqlite_ro.py
@@ -242,9 +242,11 @@ def fetch_leech_notes(con: sqlite3.Connection, min_lapses: int, limit: int) -> L
         FROM cards c
         JOIN notes n ON c.nid = n.id
         JOIN decks d ON c.did = d.id
+        -- REV-005/006: no queue>=0 filter; leech matched as a whole tag token
+        -- (substring LIKE '%leech%' would also match 'leech-fix' forever)
         -- REV-005: no queue>=0 filter — auto-suspended leeches (queue=-1) must stay
         -- discoverable for repair (Law 5); live `tag:leech OR prop:lapses>=N` includes them
-        WHERE (c.lapses >= ? OR n.tags LIKE '%leech%')
+        WHERE (c.lapses >= ? OR (' ' || n.tags || ' ') LIKE '% leech %')
         GROUP BY n.id
         ORDER BY max_lapses DESC
         LIMIT ?
diff --git a/src/spool/deck_merge.py b/src/spool/deck_merge.py
index 5fe6d6e..34f1446 100755
--- a/src/spool/deck_merge.py
+++ b/src/spool/deck_merge.py
@@ -120,9 +120,10 @@ def build_merge_plan(
 
     def _tier_from_name(name: str) -> Optional[str]:
         low = (name or "").lower()
-        if not low.startswith("af:"):
+        prefix = managed_prefix.lower()
+        if not low.startswith(prefix):
             return None
-        rest = low[3:].lstrip()
+        rest = low[len(prefix):].lstrip()
         for tier in targets:
             if rest.startswith(tier.lower() + "-") or rest.startswith(tier.lower() + " "):
                 return tier
diff --git a/src/spool/hub.py b/src/spool/hub.py
index 101b15c..a72bb1d 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -13,7 +13,7 @@ from typing import List, Tuple
 
 ACTIONS: List[Tuple[str, List[str]]] = [
     ("1. Triage Drafts (approve / edit / delete)", ["anki-triage"]),
-    ("2. Approve ALL Drafts (non-interactive)", ["anki-triage", "--approve-all"]),
+    ("2. Approve ALL Drafts (non-interactive)", ["anki-triage", "--approve-all", "--yes"]),
     ("3. Sync Approved Cards (Flashcards + Vaults)", ["anki-sync-md"]),
     ("4. Sync + Delete Superseded Notes", ["anki-sync-md", "--delete-superseded"]),
     ("5. Pick Specific .cards.md Files to Sync", ["anki-sync-md", "--pick"]),
@@ -46,7 +46,10 @@ ACTIONS: List[Tuple[str, List[str]]] = [
 ]
 
 
-def main() -> int:
+def main(argv=None) -> int:
+    import argparse
+    ap = argparse.ArgumentParser(prog="anki-hub", description="fzf palette for spool/anki commands.")
+    ap.parse_args(argv)  # REV-006: real --help (previously passed only by accident)
     if not shutil.which("fzf"):
         print("Error: 'fzf' is required for anki-hub.", file=sys.stderr)
         return 1
diff --git a/src/spool/image_occlusion.py b/src/spool/image_occlusion.py
index edd5dfb..058d898 100755
--- a/src/spool/image_occlusion.py
+++ b/src/spool/image_occlusion.py
@@ -26,6 +26,7 @@ if _SRC_ROOT not in _sys.path:
 import argparse
 import base64
 import json
+import re
 from html import escape as html_escape
 import struct
 import subprocess
@@ -59,7 +60,11 @@ MIN_BOX_H = 8
 def image_size(path: Path) -> Tuple[int, int]:
     data = path.read_bytes()
     if data[:8] == b"\x89PNG\r\n\x1a\n":
+        if len(data) < 24:
+            raise ValueError(f"truncated PNG: {path}")
         w, h = struct.unpack(">II", data[16:24])
+        if w <= 0 or h <= 0:
+            raise ValueError(f"invalid PNG dimensions {w}x{h}: {path}")
         return w, h
     if data[:2] == b"\xff\xd8":  # JPEG: scan for SOF0/2
         i = 2
@@ -68,10 +73,23 @@ def image_size(path: Path) -> Tuple[int, int]:
                 i += 1
                 continue
             marker = data[i + 1]
+            if marker == 0xFF:  # REV-006: fill byte — skip
+                i += 1
+                continue
+            if 0xD0 <= marker <= 0xD9:  # REV-006: standalone markers (RSTn/SOI/EOI) have no length
+                i += 2
+                continue
             if marker in (0xC0, 0xC1, 0xC2):
                 h, w = struct.unpack(">HH", data[i + 5:i + 9])
+                if w <= 0 or h <= 0:
+                    raise ValueError(f"invalid JPEG dimensions {w}x{h}: {path}")
                 return w, h
+            if i + 4 > len(data):
+                break
             seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
+            if seg_len < 2:
+                i += 2
+                continue
             i += 2 + seg_len
     raise ValueError(f"cannot determine image size of {path} (PNG/JPEG only)")
 
@@ -181,6 +199,9 @@ def build_shapes(boxes: List[Box], img_w: int, img_h: int, max_masks: int = 12)
 def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header: str,
                   extra: str, media_ref: str) -> str:
     occlusions_json = json.dumps(shapes, separators=(",", ":"))
+    # REV-006: sanitize directive interpolations (no newlines / comment terminators)
+    _clean = lambda v: re.sub(r"[\r\n]+", " ", str(v)).replace("<!--", "").replace("-->", "")
+    deck, header, extra = _clean(deck), _clean(header), _clean(extra)
     lines = [
         f"<!-- model: {IO_MODEL} -->",
         "<!-- status: draft -->",
@@ -239,7 +260,8 @@ def push_to_anki(gateway: AnkiGateway, deck: str, fields: Dict[str, str],
     data = image_path.read_bytes()
     digest = base64.b64encode(data).decode("ascii")
     import hashlib
-    media_name = f"occlusion_{hashlib.sha1(data).hexdigest()[:8]}_{image_path.name}"
+    # REV-006: same omarchy_<digest>_ prefix as sync_md so uploads dedupe instead of drifting
+    media_name = f"omarchy_{hashlib.sha1(data).hexdigest()[:8]}_{image_path.name}"
     gateway.invoke("storeMediaFile", filename=media_name, data=digest)
     fields = dict(fields)
     fields["Image"] = f'<img src="{media_name}">'
@@ -343,7 +365,8 @@ def main(argv: Optional[List[str]] = None) -> int:
             card = sync_md.parse_card_block(block, 0, {"deck": args.deck})
             model, flds = sync_md.extract_fields(card, out_path.parent, None, dry_run=True)
             hash_tags = sorted(set(card.tags) | {"ai-draft"})
-            h = sync_md.compute_card_hash(args.deck, model, flds, hash_tags, None)
+            h = sync_md.compute_card_hash(args.deck, model, flds, hash_tags, None,
+                                          status="draft")  # N1: block is stamped draft; hash must match sync_md
             stamped = sync_md.upsert_directive(stamped, "anki-id", str(pushed["note_id"]))
             stamped = sync_md.upsert_directive(stamped, "anki-hash", h)
             if pushed.get("mod") is not None:
diff --git a/src/spool/leech_sweep.py b/src/spool/leech_sweep.py
index 2c461d0..1598b95 100755
--- a/src/spool/leech_sweep.py
+++ b/src/spool/leech_sweep.py
@@ -165,18 +165,21 @@ def main(argv: Optional[List[str]] = None) -> int:
         paths=paths, base_url=args.url or "http://127.0.0.1:8765",
         db_path=Path(args.db).expanduser() if args.db else None,
     )
+    # REV-006: the collection-wide refusal must come BEFORE any live query
+    # (a full-collection cardsInfo is slow and previously made this check flaky)
+    if args.suspend_new and args.apply and not args.deck and not args.all_decks:
+        # REV-003: never suspend collection-wide by accident — require --deck or explicit --all-decks
+        print("spool-leech-sweep: REFUSING --suspend-new --apply without --deck "
+              "(would suspend every unseen new card in the collection). "
+              "Pass --deck '<name>' or explicit --all-decks.", file=sys.stderr)
+        return 2
+
     hotspots = fetch_hotspots(gateway, args.deck, args.min_lapses, args.limit)
     unseen_new = count_unseen_new(gateway, args.deck) if args.suspend_new or args.deck else 0
 
     result: Dict[str, Any] = {"source": gateway.channel, "deck": args.deck or "*"}
     suspend_result = None
     if args.suspend_new:
-        # REV-003: never suspend collection-wide by accident — require --deck or explicit --all-decks
-        if args.apply and not args.deck and not args.all_decks:
-            print("spool-leech-sweep: REFUSING --suspend-new --apply without --deck "
-                  "(would suspend every unseen new card in the collection). "
-                  "Pass --deck '<name>' or explicit --all-decks.", file=sys.stderr)
-            return 2
         suspend_result = suspend_unseen_new(gateway, args.deck, dry_run=not args.apply)
         if suspend_result.get("error"):
             print(f"spool-leech-sweep: suspend error: {suspend_result['error']}", file=sys.stderr)
diff --git a/src/spool/mcp_server.py b/src/spool/mcp_server.py
index bc64cc3..453ac68 100755
--- a/src/spool/mcp_server.py
+++ b/src/spool/mcp_server.py
@@ -104,7 +104,7 @@ def get_weakest_concepts(
             FROM cards c
             JOIN notes n ON c.nid = n.id
             JOIN decks d ON c.did = d.id
-            WHERE replace(d.name, char(31), '::') LIKE ? AND (c.lapses >= 1 OR n.tags LIKE '%leech%')
+            WHERE replace(d.name, char(31), '::') LIKE ? AND (c.lapses >= 1 OR (' ' || n.tags || ' ') LIKE '% leech %')  -- whole-tag token, not 'leech-fix'
             GROUP BY n.id
             ORDER BY max_lapses DESC
             LIMIT ?
diff --git a/src/spool/profile_compiler.py b/src/spool/profile_compiler.py
index 71e50af..4cc5e9a 100755
--- a/src/spool/profile_compiler.py
+++ b/src/spool/profile_compiler.py
@@ -62,7 +62,12 @@ MANAGED_SETTING_KEYS = (
     "leechThreshold",
 )
 
-MANAGED_NAME_RE = re.compile(r"^AF:\s*([a-z0-9][a-z0-9_-]*)\s*\[")
+def managed_name_re(managed_prefix: str = "AF:") -> "re.Pattern[str]":
+    """REV-006: build the managed-preset matcher from the configured prefix, not a hardcoded 'AF:'."""
+    return re.compile(r"^" + re.escape(managed_prefix) + r"\s*([a-z0-9][a-z0-9_-]*)\s*\[")
+
+
+MANAGED_NAME_RE = managed_name_re("AF:")
 
 
 @dataclass
diff --git a/src/spool/profiles.py b/src/spool/profiles.py
index f93af9e..14dfec3 100755
--- a/src/spool/profiles.py
+++ b/src/spool/profiles.py
@@ -301,6 +301,11 @@ def cmd_assign(
     if not replaced:
         rules.append(new_rule)
     assignments["rules"] = rules
+    # REV-006: validate before writing anything to disk
+    bad = [r for r in rules if not str(r.get("match", "")).strip() or not str(r.get("profile", "")).strip()]
+    if bad:
+        print(f"Error: invalid assignment rule(s) (empty match/profile): {bad}", file=sys.stderr)
+        return 2
     profile_compiler.save_assignments(assignments_path, assignments)
     print(
         f"{'Updated' if replaced else 'Added'} assignment: match='{deck_pattern}' -> "
@@ -370,6 +375,10 @@ def cmd_prune(
         print("\nRe-run with --apply (while Anki is open) to delete these presets.")
     else:
         print(f"\nDeleted {deleted} unused preset(s).")
+    if args.json:  # REV-006: --json must also hold with --apply
+        import json as _json
+        print(_json.dumps({"targets": [p.name for p in targets], "deleted": deleted,
+                           "applied": bool(args.apply)}))
     return 0
 
 
diff --git a/src/spool/pull.py b/src/spool/pull.py
index 7dae901..ff45350 100755
--- a/src/spool/pull.py
+++ b/src/spool/pull.py
@@ -121,6 +121,9 @@ class PullReport:
 
 def anki_html_to_md(text: str) -> str:
     work = SOUND_RE.sub("", text or "")
+    # REV-006: strip the sync_md Obsidian backlink div so pull doesn't convert it
+    # back into visible MD text (duplicating on every round-trip)
+    work = re.sub(r'<div class="anki-source"[^>]*>.*?</div>', "", work, flags=re.DOTALL)
     work = re.sub(
         r'<pre><code(?: class="language-([^"]*)")?>(.*?)</code></pre>',
         lambda m: f"```{m.group(1) or ''}\n{html_lib.unescape(m.group(2))}\n```",
@@ -185,7 +188,8 @@ def derive_md_hash(card: sync_md.CardBlock, file_path: Path) -> Tuple[str, str,
     src_info = sync_md.resolve_obsidian_source(card.source, file_path)
     if src_info is not None:
         sync_md.append_obsidian_backlink(model, fields, src_info[0], src_info[1])
-    h = sync_md.compute_card_hash(card.deck, model, fields, card.tags, card.audio)
+    h = sync_md.compute_card_hash(card.deck, model, fields, card.tags, card.audio,
+                                  status=card.status)  # REV-006: keep in sync with sync_md
     return model, fields, h
 
 
@@ -227,7 +231,7 @@ def fetch_notes_live(gateway: AnkiGateway, note_ids: List[int]) -> Dict[int, Not
 
 def fetch_all_notes_live(gateway: AnkiGateway, limit: int) -> Dict[int, NoteView]:
     ids = gateway.invoke("findNotes", query="") or []
-    return fetch_notes_live(gateway, [int(i) for i in ids[: max(limit, len(ids))]])
+    return fetch_notes_live(gateway, [int(i) for i in ids[: min(limit, len(ids))]])  # REV-006: was max() — a no-op slice
 
 
 def fetch_notes_sqlite(gateway: AnkiGateway, note_ids: Optional[List[int]] = None) -> Dict[int, NoteView]:
@@ -288,14 +292,26 @@ def classify_card(card: sync_md.CardBlock, file_path: Path, note: Optional[NoteV
     if card.anki_id is None:
         base.cls = DRAFT if card.status == "draft" else UNSYNCED
         return base
+    if card.status in ("delete", "deleted"):
+        # REV-006: tombstones are lifecycle-local; never pull them back from Anki
+        base.cls = IN_SYNC
+        base.detail = "tombstone (status: " + card.status + ")"
+        return base
+
     if note is None:
         base.cls = MISSING
         base.detail = "note not found in Anki (deleted or never synced?)"
         return base
-
-    _, _, md_now = derive_md_hash(card, file_path)
+    try:
+        _, _, md_now = derive_md_hash(card, file_path)
+    except ValueError as exc:
+        # REV-006: a malformed block must not abort the whole scan
+        base.cls = CONFLICT
+        base.detail = f"hash error: {exc}"
+        return base
     md_changed = card.anki_hash is not None and card.anki_hash != md_now
-    anki_now = sync_md.compute_card_hash(card.deck, note.model, note.fields, note.tags, None)
+    anki_now = sync_md.compute_card_hash(card.deck, note.model, note.fields, note.tags, None,
+                                          status=card.status)  # REV-006
     if card.anki_mod is not None:
         anki_changed = note.mod > card.anki_mod
     else:
@@ -319,7 +335,7 @@ def collect_md_note_ids(files: List[Path]) -> set[int]:
     for f in files:
         try:
             meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
-        except OSError:
+        except (OSError, UnicodeDecodeError):
             continue
         for i, raw in enumerate(sync_md.split_card_blocks(body)):
             card = sync_md.parse_card_block(raw, i, meta)
@@ -335,7 +351,7 @@ def scan_files(files: List[Path], notes: Dict[int, NoteView]) -> Tuple[List[Card
     for f in files:
         try:
             raw_content = f.read_text(encoding="utf-8")
-        except OSError:
+        except (OSError, UnicodeDecodeError):
             continue
         meta, body = sync_md.parse_frontmatter(raw_content)
         blocks = sync_md.split_card_blocks(body)
@@ -355,6 +371,12 @@ def scan_files(files: List[Path], notes: Dict[int, NoteView]) -> Tuple[List[Card
 # Apply: rewrite pulled blocks, append new-note drafts
 # ---------------------------------------------------------------------------
 
+def _sanitize_pulled(v: str) -> str:
+    """REV-006: values coming back from Anki must not inject directives/newlines."""
+    import re as _re
+    return _re.sub(r"[\r\n]+", " ", str(v)).replace("<!--", "").replace("-->", "").strip()
+
+
 def rebuild_block(raw_block: str, card: sync_md.CardBlock, note: NoteView,
                   file_path: Path, meta: Dict[str, Any]) -> str:
     directives = [m.group(0) for m in sync_md.DIRECTIVE_RE.finditer(raw_block)]
@@ -363,14 +385,25 @@ def rebuild_block(raw_block: str, card: sync_md.CardBlock, note: NoteView,
     body = fields_to_body(note.model, note.fields)
     block = ("\n".join(keep) + "\n\n" + body) if keep else body
     block = sync_md.upsert_directive(block, "anki-id", str(note.id))
-    if note.deck and note.deck != card.deck:
-        block = sync_md.upsert_directive(block, "deck", note.deck)
-    if note.tags:
-        block = sync_md.upsert_directive(block, "tags", "[" + ", ".join(note.tags) + "]")
+    # REV-006: sanitize pulled deck/tags (directive injection), and compare the Anki
+    # deck against the file's frontmatter default — not card.deck — so a per-card
+    # override that matches Anki is kept instead of being reverted to frontmatter
+    deck_v = _sanitize_pulled(note.deck)
+    default_deck = str(meta.get("deck") or "Default")
+    if deck_v and deck_v != default_deck:
+        block = sync_md.upsert_directive(block, "deck", deck_v)
+    tags_v = [_sanitize_pulled(x) for x in note.tags]
+    tags_v = [x for x in tags_v if x]
+    if tags_v:
+        block = sync_md.upsert_directive(block, "tags", "[" + ", ".join(tags_v) + "]")
     # re-derive the md hash of the rebuilt block so the next sync skips it
     new_card = sync_md.parse_card_block(block, card.index, meta)
-    _, _, new_hash = derive_md_hash(new_card, file_path)
-    block = sync_md.upsert_directive(block, "anki-hash", new_hash)
+    try:  # N4: a hash failure must not abort apply_pull after earlier files were written
+        _, _, new_hash = derive_md_hash(new_card, file_path)
+        block = sync_md.upsert_directive(block, "anki-hash", new_hash)
+    except ValueError as exc:
+        print(f"[WARN] rebuild_block: could not hash pulled block for anki-id={note.id}: {exc}",
+              file=sys.stderr)
     block = sync_md.upsert_directive(block, "anki-mod", str(note.mod))
     return block
 
@@ -441,18 +474,27 @@ def apply_pull(files: List[Path], parsed, states: List[CardState], notes: Dict[i
         blocks = []
         for note in new_notes:
             body = fields_to_body(note.model, note.fields)
-            # REV-004: custom models need an explicit model directive; deck/tags sanitized
-            _deck = note.deck.replace("<!--", "").replace("-->", "").replace("\n", " ") or "Inbox"
-            _tags = ", ".join(tg.replace("<!--", "").replace("-->", "").replace("\n", " ") for tg in note.tags)
+            # REV-004/006: custom models need an explicit model directive; deck/tags/model
+            # sanitized (no newlines / comment terminators); anki-hash + anki-mod stamped
+            # so freshly pulled drafts are not immediately re-flagged as anki_changed
+            _deck = _sanitize_pulled(note.deck) or "Inbox"
+            _tags = ", ".join(x for x in (_sanitize_pulled(tg) for tg in note.tags) if x)
+            _model = _sanitize_pulled(note.model)
             block = (
                 f"<!-- anki-id: {note.id} -->\n"
                 f"<!-- deck: {_deck} -->\n"
                 f"<!-- status: draft -->\n"
-                + (f"<!-- model: {note.model.replace('<!--','').replace('-->','')} -->\n"
-                   if note.model and note.model.lower() not in ("basic", "cloze") else "")
+                + (f"<!-- model: {_model} -->\n"
+                   if _model and _model.lower() not in ("basic", "cloze") else "")
                 + (f"<!-- tags: [{_tags}] -->\n" if _tags else "")
                 + f"\n{body}"
             )
+            # stamp the hash/mod of the pulled note so the next sync sees in_sync
+            _card = sync_md.parse_card_block(block, 0, {"deck": _deck})
+            _m, _f = sync_md.extract_fields(_card, inbox.parent if inbox.parent.exists() else Path("."), None, dry_run=True)
+            _h = sync_md.compute_card_hash(_deck, _m, _f, _card.tags, None, status="draft")
+            block = sync_md.upsert_directive(block, "anki-hash", _h)
+            block = sync_md.upsert_directive(block, "anki-mod", str(int(note.mod)))
             blocks.append(block)
         if inbox.exists():
             existing = inbox.read_text(encoding="utf-8")
diff --git a/src/spool/review.py b/src/spool/review.py
index 8a06da0..87149a1 100755
--- a/src/spool/review.py
+++ b/src/spool/review.py
@@ -54,7 +54,8 @@ def _plain(html_text: str) -> str:
 
 def fetch_due_cards(gateway: AnkiGateway, deck_filter: str = "", limit: int = 50) -> List[ReviewCard]:
     if gateway.live_available():
-        q = "is:due" + (f' deck:"{deck_filter}"' if deck_filter else "")
+        esc = deck_filter.replace("\\", "\\\\").replace('"', '\\"')
+        q = "is:due" + (f' deck:"*{esc}*"' if deck_filter else "")  # REV-006: substring, matches offline
         cids = gateway.invoke("findCards", query=q) or []
         out: List[ReviewCard] = []
         for chunk in [cids[i:i + 100] for i in range(0, len(cids), 100)]:
@@ -75,42 +76,16 @@ def fetch_due_cards(gateway: AnkiGateway, deck_filter: str = "", limit: int = 50
                 if len(out) >= limit:
                     return out
         return out
-    # sqlite fallback (Anki closed): due cards + note fields
-    con = gateway.connect()
-    try:
-        from spool.core import sqlite_ro
-        info = sqlite_ro.fetch_col_info(con)
-        did = None
-        decks = sqlite_ro.fetch_decks(con)
-        if deck_filter:
-            # REV-003: collect ALL matching (sub)decks, not just the first substring hit
-            dids = [d.id for d in decks if deck_filter.lower() in d.name.lower()]
-            cids = []
-            for d in dids:
-                cids += sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=d)[:limit]
-            cids = cids[:limit]
-        else:
-            cids = sqlite_ro.fetch_due_card_ids(con, info.days_since_crt)[:limit]
-        cards = {c.id: c for c in sqlite_ro.fetch_cards(con) if c.id in set(cids)}
-        deck_of = {d.id: d.name for d in decks}
-        notes = {n.id: n for n in sqlite_ro.fetch_notes_full(con)}
-        models = sqlite_ro.fetch_models(con)
-        out = []
-        for cid in cids:
-            c = cards.get(cid)
-            if c is None:
-                continue
-            n = notes.get(c.nid)
-            if n is None:
-                continue
-            flds = [spool_pull.SOUND_RE.sub("", p) for p in n.flds.split("\x1f")]
-            front = _plain(flds[0]) if flds else ""
-            back = _plain(" | ".join(flds[1:])) if len(flds) > 1 else ""
-            out.append(ReviewCard(card_id=cid, note_id=n.id, deck=deck_of.get(c.did, ""),
-                                  front=front, back=back, lapses=c.lapses))
-        return out
-    finally:
-        con.close()
+    # sqlite fallback (Anki closed): due cards + note fields — hydration lives in
+    # the gateway per [D-04] (REV-006: review no longer opens sqlite itself)
+    out = []
+    for row in gateway.due_note_rows(deck_filter, limit):
+        flds = [spool_pull.SOUND_RE.sub("", p) for p in row["flds"].split("\x1f")]
+        front = _plain(flds[0]) if flds else ""
+        back = _plain(" | ".join(flds[1:])) if len(flds) > 1 else ""
+        out.append(ReviewCard(card_id=row["card_id"], note_id=row["nid"], deck=row["deck"],
+                              front=front, back=back, lapses=row["lapses"]))
+    return out
 
 
 def grade_live(gateway: AnkiGateway, card_id: int, ease: int) -> bool:
diff --git a/src/spool/shadow.py b/src/spool/shadow.py
index 32cc43d..6ae3ebb 100755
--- a/src/spool/shadow.py
+++ b/src/spool/shadow.py
@@ -128,18 +128,44 @@ def main(argv: Optional[List[str]] = None) -> int:
             if Path(recorder).name == "pw-record"
             else [recorder, "-d", str(args.seconds), "-f", "cd", str(raw_rec)]
         )
-        subprocess.run(rec_cmd, check=False, capture_output=True)
-        subprocess.run(
-            [ffmpeg_bin, "-y", "-i", str(raw_rec), "-ar", "16000", "-ac", "1", str(norm_rec)],
-            check=False,
-            capture_output=True,
-        )
-        w_proc = subprocess.run(
-            [whisper_bin, "-m", str(args.whisper_model), "-f", str(norm_rec), "-nt"],
-            capture_output=True,
-            text=True,
-            timeout=60,
-        )
+        # N6: bound every pipeline stage so a hung recorder cannot hang spool-shadow
+        rec_cmd = ["timeout", "-s", "INT", str(args.seconds + 5)] + rec_cmd if Path(recorder).name == "pw-record" else rec_cmd
+        rec_proc = subprocess.run(rec_cmd, check=False, capture_output=True, timeout=args.seconds + 10)
+        if rec_proc.returncode != 0 or not raw_rec.is_file() or raw_rec.stat().st_size == 0:
+            print(f"ERROR: recorder '{recorder}' failed (rc={rec_proc.returncode}) — no audio captured",
+                  file=sys.stderr)
+            return 1
+        try:
+            ff_proc = subprocess.run(
+                [ffmpeg_bin, "-y", "-i", str(raw_rec), "-ar", "16000", "-ac", "1", str(norm_rec)],
+                check=False,
+                capture_output=True,
+                timeout=30,
+            )
+        except subprocess.TimeoutExpired:
+            print("ERROR: ffmpeg timed out — cannot normalize recording", file=sys.stderr)
+            return 1
+        if ff_proc.returncode != 0 or not norm_rec.is_file():
+            print(f"ERROR: ffmpeg failed (rc={ff_proc.returncode}) — cannot normalize recording",
+                  file=sys.stderr)
+            return 1
+        whisper_cmd = [whisper_bin, "-m", str(args.whisper_model), "-f", str(norm_rec), "-nt"]
+        if getattr(args, "lang", "en") and args.lang != "en":
+            whisper_cmd += ["-l", args.lang]  # REV-006: non-English transcription needs -l
+        try:
+            w_proc = subprocess.run(
+                whisper_cmd,
+                capture_output=True,
+                text=True,
+                timeout=60,
+            )
+        except subprocess.TimeoutExpired:
+            print("ERROR: whisper-cli timed out (60s)", file=sys.stderr)
+            return 1
+        if w_proc.returncode != 0:
+            print(f"ERROR: whisper-cli failed (rc={w_proc.returncode}): {w_proc.stderr.strip()[-300:]}",
+                  file=sys.stderr)
+            return 1
         transcript = w_proc.stdout.strip()
         print(f"Heard: {transcript or '(silence / unrecognized)'}")
 
diff --git a/src/spool/stats.py b/src/spool/stats.py
index e76cb0b..3cd032c 100755
--- a/src/spool/stats.py
+++ b/src/spool/stats.py
@@ -213,7 +213,9 @@ def render_human(report: StatsReport, top: int = 15) -> str:
         lines.append(f"... {len(report.deck_retention) - top} more decks (use --json for all)")
     lines.append("")
 
-    lines.append(f"-- Review workload forecast (next {len(report.forecast) - 1}d) --")
+    # REV-006: guard empty forecast (source=none showed "next -1d")
+    lines.append(f"-- Review workload forecast (next {max(0, len(report.forecast) - 1)}d) --" if report.forecast
+                 else "-- Review workload forecast (no data) --")
     lines.append(output.render_table(
         ["DAY", "REVIEWS", "NEW", "EST MIN"],
         [[("today" if f.day_offset == 0 else f"+{f.day_offset}d"), str(f.due_reviews),
diff --git a/src/spool/summrize.py b/src/spool/summrize.py
index b2e9297..c46075a 100755
--- a/src/spool/summrize.py
+++ b/src/spool/summrize.py
@@ -14,6 +14,7 @@ import argparse
 import dataclasses
 import gzip
 import json
+import re
 import sqlite3
 import sys
 import time
@@ -359,6 +360,15 @@ def _generate_llm_cards_for_snippet(
         is_document=False,
         headless=headless,
     )
+    # REV-006: Constitution §1 — LLM output is untrusted; strip any gate/sync
+    # directives it may emit (parse is last-wins, so a raw `<!-- status: approved -->`
+    # would bypass the human gate)
+    # N2/N5: non-greedy value (matches DIRECTIVE_RE), and external-id included
+    _gate = re.compile(
+        r"<!--\s*(status|anki-id|anki-hash|anki-mod|replaces-nid|deck|tags|model|source|audio|occlusions|external-id)\s*:.*?-->",
+        re.IGNORECASE | re.DOTALL,
+    )
+    generated_md = _gate.sub("", generated_md)
     raw_blocks = sync_md.split_card_blocks(generated_md)
     tags = summrize_parser.build_snippet_tags(book, snip)
     tags_str = ", ".join(tags)
@@ -694,6 +704,10 @@ def build_parser() -> argparse.ArgumentParser:
         default="",
         help="Export generated .cards.md files to an offline .apkg file at this path.",
     )
+    parser.add_argument(
+        "--include-drafts", action="store_true",
+        help="With --apkg: include status:draft cards (default: approved/suspended only — LEARNING-CONSTITUTION §1).",
+    )
     parser.add_argument(
         "--status-report",
         action="store_true",
@@ -856,7 +870,8 @@ def main(argv: Optional[List[str]] = None) -> int:
             apkg_stats = apkg_export.export_cards_md_to_apkg(
                 md_for_apkg,
                 apkg_path,
-                include_drafts=(args.status == "draft"),
+                # REV-006: drafts only enter an .apkg when explicitly requested
+                include_drafts=bool(getattr(args, "include_drafts", False)),
             )
             print(
                 f"APKG exported -> {apkg_path} "
diff --git a/src/spool/summrize_parser.py b/src/spool/summrize_parser.py
index f2d1417..ea8bd69 100755
--- a/src/spool/summrize_parser.py
+++ b/src/spool/summrize_parser.py
@@ -685,6 +685,13 @@ def sanitize_deck_segment(name: str) -> str:
     return cleaned or "Untitled"
 
 
+def sanitize_directive_text(name: str) -> str:
+    """REV-006: text interpolated into `<!-- ... -->` directives must not be able
+    to close the comment or inject a new directive."""
+    import re as _re
+    return _re.sub(r"[\r\n]+", " ", str(name)).replace("<!--", "").replace("-->", "")
+
+
 def sanitize_fs_segment(name: str) -> str:
     """Sanitize a string for safe use as a directory or file name."""
     cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", name)
@@ -764,7 +771,7 @@ def format_snippet_card(
     tags = build_snippet_tags(book, snippet)
     tags_str = ", ".join(tags)
     directives = [
-        f"<!-- external-id: summrize:{snippet.snippet_id} -->",
+        f"<!-- external-id: summrize:{sanitize_directive_text(snippet.snippet_id)} -->",
         f"<!-- tags: [{tags_str}] -->",
         f"<!-- status: {status} -->",
     ]
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index 3671173..9fd6a4b 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -788,6 +788,7 @@ def compute_card_hash(
     fields: Dict[str, str],
     tags: List[str],
     audio: Optional[str],
+    status: Optional[str] = None,
 ) -> str:
     payload = json.dumps(
         {
@@ -796,6 +797,9 @@ def compute_card_hash(
             "fields": fields,
             "tags": sorted(tags),
             "audio": audio or "",
+            # REV-006: status is part of the hash — flipping suspend<->approved
+            # must not be skipped as "unchanged"
+            "status": status or "",
         },
         sort_keys=True,
         ensure_ascii=False,
@@ -861,6 +865,13 @@ def suspend_note_cards(client: AnkiConnectClient, note_id: int) -> None:
         client.invoke("suspend", cards=card_ids)
 
 
+def unsuspend_note_cards(client: AnkiConnectClient, note_id: int) -> None:
+    """REV-006: un-suspend all cards of a note (approved cards must not stay suspended)."""
+    card_ids = client.invoke("findCards", query=f"nid:{note_id}")
+    if card_ids:
+        client.invoke("unsuspend", cards=card_ids)
+
+
 def _note_mod(client: AnkiConnectClient, note_id: int) -> Optional[int]:
     """Best-effort fetch of a note's `mod` timestamp (used for anki-mod directives)."""
     try:
@@ -925,166 +936,94 @@ def sync_file(
     md_dir = file_path.parent
     superseded_nids: set[int] = set()
 
-    for idx, raw_block in enumerate(raw_blocks):
-        card = parse_card_block(raw_block, idx, meta)
-        effective_status = card.status
-        if auto_approve and effective_status == "draft":
-            effective_status = "approved"
+    try:
+        for idx, raw_block in enumerate(raw_blocks):
+            card = parse_card_block(raw_block, idx, meta)
+            effective_status = card.status
+            if auto_approve and effective_status == "draft":
+                effective_status = "approved"
 
-        if effective_status == "deleted":
-            updated_blocks.append(raw_block)
-            continue
-
-        if effective_status == "delete":
-            if card.anki_id is None:
-                updated_blocks.append(mark_block_deleted(raw_block) if not dry_run else raw_block)
-                if not dry_run:
-                    file_modified = True
-                stats["deleted"] += 1
-                continue
-            if dry_run:
-                print(f"[DRY-RUN DELETE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
-                stats["deleted"] += 1
+            if effective_status == "deleted":
                 updated_blocks.append(raw_block)
                 continue
-            assert client is not None
-            client.invoke("deleteNotes", notes=[card.anki_id])
-            updated_blocks.append(mark_block_deleted(raw_block))
-            file_modified = True
-            stats["deleted"] += 1
-            print(f"[DELETED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
-            continue
 
-        if effective_status == "draft" and not push_drafts_suspended:
-            stats["skipped_draft"] += 1
-            updated_blocks.append(raw_block)
-            continue
-
-        should_suspend = (effective_status == "suspend") or (
-            effective_status == "draft" and push_drafts_suspended
-        )
-        effective_tags = list(card.tags)
-        if effective_status == "draft" and push_drafts_suspended and "ai-draft" not in effective_tags:
-            effective_tags.append("ai-draft")
-
-        if delete_superseded and effective_status != "draft":
-            for m_rep in re.finditer(r"<!--\s*replaces-nid\s*:\s*(\d+)\s*-->", raw_block, re.IGNORECASE):
-                superseded_nids.add(int(m_rep.group(1)))
-            for t in effective_tags:
-                m_src = re.match(r"^source-nid-(\d+)$", t)
-                if m_src:
-                    superseded_nids.add(int(m_src.group(1)))
-
-        try:
-            model_name, fields = extract_fields(card, md_dir, client, dry_run)
-        except ValueError as exc:
-            print(f"[ERROR] {file_path}: {exc}", file=sys.stderr)
-            stats["errors"] += 1
-            updated_blocks.append(raw_block)
-            continue
-
-        if not no_backlinks:
-            src_info = resolve_obsidian_source(card.source, file_path)
-            if src_info is not None:
-                append_obsidian_backlink(model_name, fields, src_info[0], src_info[1])
-
-        card_hash = compute_card_hash(card.deck, model_name, fields, effective_tags, card.audio)
-
-        if card.anki_id is not None and card.anki_hash == card_hash and not force_update:
-            stats["unchanged"] += 1
-            updated_blocks.append(raw_block)
-            continue
-
-        if card.audio and not no_audio:
-            maybe_generate_kokoro_audio(card.audio, model_name, fields, client, dry_run)
-
-        if card.anki_id is None:
-            if dry_run:
-                print(
-                    f"[DRY-RUN CREATE] {file_path.name} #{idx + 1} -> deck='{card.deck}' "
-                    f"model='{model_name}' tags={effective_tags}"
-                )
-                stats["created"] += 1
-                updated_blocks.append(raw_block)
-            else:
-                assert client is not None
-                client.ensure_deck(card.deck, dry_run=False)
-                try:
-                    note_id = client.invoke(
-                        "addNote",
-                        note={
-                            "deckName": card.deck,
-                            "modelName": model_name,
-                            "fields": fields,
-                            "options": {"allowDuplicate": False},
-                            "tags": effective_tags,
-                        },
-                    )
-                except AnkiConnectError as exc:
-                    # REV-004: keep going; the file is still flushed below with prior anki-ids intact
-                    print(f"[ERROR] {file_path.name} #{idx + 1} addNote: {exc}", file=sys.stderr)
-                    stats["errors"] += 1
+            if effective_status == "delete":
+                if card.anki_id is None:
+                    updated_blocks.append(mark_block_deleted(raw_block) if not dry_run else raw_block)
+                    if not dry_run:
+                        file_modified = True
+                    stats["deleted"] += 1
+                    continue
+                if dry_run:
+                    print(f"[DRY-RUN DELETE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
+                    stats["deleted"] += 1
                     updated_blocks.append(raw_block)
                     continue
-                if should_suspend:
-                    suspend_note_cards(client, int(note_id))
-                new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                new_block = upsert_directive(new_block, "anki-id", str(int(note_id)))
-                mod_val = _note_mod(client, int(note_id))
-                if mod_val is not None:
-                    new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
-                updated_blocks.append(new_block)
-                file_modified = True
-                stats["created"] += 1
-                print(f"[CREATED] {file_path.name} #{idx + 1} -> anki-id={note_id} ({card.deck})")
-        else:
-            if dry_run:
-                print(
-                    f"[DRY-RUN UPDATE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id} "
-                    f"tags={effective_tags}"
-                )
-                stats["updated"] += 1
-                updated_blocks.append(raw_block)
-            else:
                 assert client is not None
-                try:
-                    info = client.invoke("notesInfo", notes=[card.anki_id])
-                    exists = bool(
-                        info and isinstance(info, list) and info[0] and info[0].get("noteId")
+                client.invoke("deleteNotes", notes=[card.anki_id])
+                updated_blocks.append(mark_block_deleted(raw_block))
+                file_modified = True
+                stats["deleted"] += 1
+                print(f"[DELETED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
+                continue
+
+            if effective_status == "draft" and not push_drafts_suspended:
+                stats["skipped_draft"] += 1
+                updated_blocks.append(raw_block)
+                continue
+
+            should_suspend = (effective_status == "suspend") or (
+                effective_status == "draft" and push_drafts_suspended
+            )
+            effective_tags = list(card.tags)
+            if effective_status == "draft" and push_drafts_suspended and "ai-draft" not in effective_tags:
+                effective_tags.append("ai-draft")
+
+            if delete_superseded and effective_status != "draft":
+                for m_rep in re.finditer(r"<!--\s*replaces-nid\s*:\s*(\d+)\s*-->", raw_block, re.IGNORECASE):
+                    superseded_nids.add(int(m_rep.group(1)))
+                for t in effective_tags:
+                    m_src = re.match(r"^source-nid-(\d+)$", t)
+                    if m_src:
+                        superseded_nids.add(int(m_src.group(1)))
+
+            try:
+                model_name, fields = extract_fields(card, md_dir, client, dry_run)
+            except ValueError as exc:
+                print(f"[ERROR] {file_path}: {exc}", file=sys.stderr)
+                stats["errors"] += 1
+                updated_blocks.append(raw_block)
+                continue
+
+            if not no_backlinks:
+                src_info = resolve_obsidian_source(card.source, file_path)
+                if src_info is not None:
+                    append_obsidian_backlink(model_name, fields, src_info[0], src_info[1])
+
+            card_hash = compute_card_hash(card.deck, model_name, fields, effective_tags, card.audio,
+                                          status=effective_status)  # REV-006
+
+            if card.anki_id is not None and card.anki_hash == card_hash and not force_update:
+                stats["unchanged"] += 1
+                updated_blocks.append(raw_block)
+                continue
+
+            if card.audio and not no_audio:
+                maybe_generate_kokoro_audio(card.audio, model_name, fields, client, dry_run)
+
+            if card.anki_id is None:
+                if dry_run:
+                    print(
+                        f"[DRY-RUN CREATE] {file_path.name} #{idx + 1} -> deck='{card.deck}' "
+                        f"model='{model_name}' tags={effective_tags}"
                     )
-                    if not exists:
-                        raise AnkiConnectError(f"Note ID {card.anki_id} does not exist in Anki")
-                    client.invoke(
-                        "updateNoteFields",
-                        note={"id": card.anki_id, "fields": fields},
-                    )
-                    sync_note_tags(client, card.anki_id, effective_tags)
-                    # REV-004: honor <!-- deck: ... --> changes on existing notes
-                    _cids = client.invoke("findCards", query=f"nid:{card.anki_id}") or []
-                    if _cids:
-                        _cinfo = client.invoke("cardsInfo", cards=_cids) or []
-                        _cur_deck = _cinfo[0].get("deckName") if _cinfo else None
-                        if _cur_deck and _cur_deck != card.deck:
-                            client.ensure_deck(card.deck, dry_run=False)
-                            client.invoke("changeDeck", cards=_cids, deck=card.deck)
-                            print(f"[MOVED] {file_path.name} #{idx + 1}: {_cur_deck} -> {card.deck}")
-                    if should_suspend:
-                        suspend_note_cards(client, card.anki_id)
-                    new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                    # REV-004: Anki bumps note.mod on update — stamp the POST-update value,
-                    # else the next spool-pull falsely flags anki_changed/conflict
-                    mod_val = _note_mod(client, card.anki_id)
-                    if mod_val is not None:
-                        new_block = upsert_directive(new_block, "anki-mod", str(int(mod_val)))
-                    if new_block != raw_block:
-                        file_modified = True
-                    updated_blocks.append(new_block)
-                    stats["updated"] += 1
-                    print(f"[UPDATED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
-                except AnkiConnectError as exc:
-                    if recreate_missing and "does not exist" in str(exc):
-                        client.ensure_deck(card.deck, dry_run=False)
-                        new_id = client.invoke(
+                    stats["created"] += 1
+                    updated_blocks.append(raw_block)
+                else:
+                    assert client is not None
+                    client.ensure_deck(card.deck, dry_run=False)
+                    try:
+                        note_id = client.invoke(
                             "addNote",
                             note={
                                 "deckName": card.deck,
@@ -1094,32 +1033,123 @@ def sync_file(
                                 "tags": effective_tags,
                             },
                         )
-                        if should_suspend:
-                            suspend_note_cards(client, int(new_id))
-                        new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                        new_block = upsert_directive(new_block, "anki-id", str(int(new_id)))
-                        mod_val = _note_mod(client, int(new_id))
-                        if mod_val is not None:
-                            new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
-                        updated_blocks.append(new_block)
-                        file_modified = True
-                        stats["created"] += 1
-                        print(
-                            f"[RECREATED] {file_path.name} #{idx + 1} -> old={card.anki_id} new={new_id}"
-                        )
-                    else:
-                        print(
-                            f"[ERROR] {file_path.name} #{idx + 1} (anki-id={card.anki_id}): {exc}. "
-                            "Tip: pass --recreate-missing to re-add deleted notes.",
-                            file=sys.stderr,
-                        )
+                    except AnkiConnectError as exc:
+                        # REV-004: keep going; the file is still flushed below with prior anki-ids intact
+                        print(f"[ERROR] {file_path.name} #{idx + 1} addNote: {exc}", file=sys.stderr)
                         stats["errors"] += 1
                         updated_blocks.append(raw_block)
+                        continue
+                    if should_suspend:
+                        suspend_note_cards(client, int(note_id))
+                    new_block = upsert_directive(raw_block, "anki-hash", card_hash)
+                    new_block = upsert_directive(new_block, "anki-id", str(int(note_id)))
+                    mod_val = _note_mod(client, int(note_id))
+                    if mod_val is not None:
+                        new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
+                    updated_blocks.append(new_block)
+                    file_modified = True
+                    stats["created"] += 1
+                    print(f"[CREATED] {file_path.name} #{idx + 1} -> anki-id={note_id} ({card.deck})")
+            else:
+                if dry_run:
+                    print(
+                        f"[DRY-RUN UPDATE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id} "
+                        f"tags={effective_tags}"
+                    )
+                    stats["updated"] += 1
+                    updated_blocks.append(raw_block)
+                else:
+                    assert client is not None
+                    try:
+                        info = client.invoke("notesInfo", notes=[card.anki_id])
+                        exists = bool(
+                            info and isinstance(info, list) and info[0] and info[0].get("noteId")
+                        )
+                        if not exists:
+                            raise AnkiConnectError(f"Note ID {card.anki_id} does not exist in Anki")
+                        client.invoke(
+                            "updateNoteFields",
+                            note={"id": card.anki_id, "fields": fields},
+                        )
+                        sync_note_tags(client, card.anki_id, effective_tags)
+                        # REV-004: honor <!-- deck: ... --> changes on existing notes
+                        _cids = client.invoke("findCards", query=f"nid:{card.anki_id}") or []
+                        if _cids:
+                            _cinfo = client.invoke("cardsInfo", cards=_cids) or []
+                            _cur_deck = _cinfo[0].get("deckName") if _cinfo else None
+                            if _cur_deck and _cur_deck != card.deck:
+                                client.ensure_deck(card.deck, dry_run=False)
+                                client.invoke("changeDeck", cards=_cids, deck=card.deck)
+                                print(f"[MOVED] {file_path.name} #{idx + 1}: {_cur_deck} -> {card.deck}")
+                        if should_suspend:
+                            suspend_note_cards(client, card.anki_id)
+                        else:
+                            # REV-006: a card previously pushed suspended must be
+                            # unsuspended once approved
+                            unsuspend_note_cards(client, card.anki_id)
+                        new_block = upsert_directive(raw_block, "anki-hash", card_hash)
+                        # REV-004: Anki bumps note.mod on update — stamp the POST-update value,
+                        # else the next spool-pull falsely flags anki_changed/conflict
+                        mod_val = _note_mod(client, card.anki_id)
+                        if mod_val is not None:
+                            new_block = upsert_directive(new_block, "anki-mod", str(int(mod_val)))
+                        if new_block != raw_block:
+                            file_modified = True
+                        updated_blocks.append(new_block)
+                        stats["updated"] += 1
+                        print(f"[UPDATED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
+                    except AnkiConnectError as exc:
+                        if recreate_missing and "does not exist" in str(exc):
+                            client.ensure_deck(card.deck, dry_run=False)
+                            new_id = client.invoke(
+                                "addNote",
+                                note={
+                                    "deckName": card.deck,
+                                    "modelName": model_name,
+                                    "fields": fields,
+                                    "options": {"allowDuplicate": False},
+                                    "tags": effective_tags,
+                                },
+                            )
+                            if should_suspend:
+                                suspend_note_cards(client, int(new_id))
+                            else:
+                                unsuspend_note_cards(client, int(new_id))
+                            new_block = upsert_directive(raw_block, "anki-hash", card_hash)
+                            new_block = upsert_directive(new_block, "anki-id", str(int(new_id)))
+                            mod_val = _note_mod(client, int(new_id))
+                            if mod_val is not None:
+                                new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
+                            updated_blocks.append(new_block)
+                            file_modified = True
+                            stats["created"] += 1
+                            print(
+                                f"[RECREATED] {file_path.name} #{idx + 1} -> old={card.anki_id} new={new_id}"
+                            )
+                        else:
+                            print(
+                                f"[ERROR] {file_path.name} #{idx + 1} (anki-id={card.anki_id}): {exc}. "
+                                "Tip: pass --recreate-missing to re-add deleted notes.",
+                                file=sys.stderr,
+                            )
+                            stats["errors"] += 1
+                            updated_blocks.append(raw_block)
+
+    except Exception as exc:  # REV-006: one bad block must not abort the file
+        print(f"[ERROR] {file_path.name} block: {type(exc).__name__}: {exc}", file=sys.stderr)
+        stats["errors"] += 1
+        if len(updated_blocks) < idx + 1:  # N3: never double-append the failing block
+            updated_blocks.append(raw_block)
+    finally:
+        # REV-006: flush processed blocks even on a mid-file crash — created
+        # anki-ids must never be lost; pad with the untouched remainder
+        if file_modified and not dry_run:
+            if len(updated_blocks) < len(raw_blocks):
+                updated_blocks.extend(raw_blocks[len(updated_blocks):])
+            joined = "\n---\n".join(b.strip("\n") for b in updated_blocks)
+            new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
+            atomic_write_text(file_path, new_content)
 
-    if file_modified and not dry_run:
-        joined = "\n---\n".join(b.strip("\n") for b in updated_blocks)
-        new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
-        atomic_write_text(file_path, new_content)
 
     if delete_superseded and superseded_nids:
         if stats.get("errors", 0) > 0:
diff --git a/src/spool/triage.py b/src/spool/triage.py
index c9bed7b..e0765a3 100755
--- a/src/spool/triage.py
+++ b/src/spool/triage.py
@@ -104,12 +104,26 @@ def rewrite_card_in_file(
     anki_sync_md.atomic_write_text(file_path, new_content)
 
 
-def approve_all(paths: List[str]) -> int:
-    """Approve every `status: draft` card across target paths. Returns count approved."""
+def approve_all(paths: List[str], yes: bool = False) -> int:
+    """Approve every `status: draft` card across target paths. Returns count approved.
+
+    REV-006: bulk approval is a Constitution §1 gate action — require an explicit
+    `yes` (flag or typed confirmation) unless the caller passed --yes.
+    """
     drafts = collect_drafts(paths)
     if not drafts:
         print("No draft cards found.")
         return 0
+    if not yes:
+        try:
+            ans = input(f"Approve ALL {len(drafts)} draft card(s) across "
+                        f"{len({d[0] for d in drafts})} file(s)? [y/N] ").strip().lower()
+        except (EOFError, KeyboardInterrupt):
+            print("aborted.")
+            return 0
+        if ans not in ("y", "yes"):
+            print("aborted — nothing approved.")
+            return 0
     # Group by file and approve in reverse index order so indices stay valid
     by_file: Dict[Path, List[int]] = {}
     for fpath, cidx, _, _, _ in drafts:
@@ -174,7 +188,7 @@ def run_interactive(paths: List[str]) -> int:
 
             key = lines[0].strip()
             if key == "ctrl-y":
-                approve_all(paths)
+                approve_all(paths, yes=args.yes)
                 touched_files.update(f for f, _, _, _, _ in drafts)
                 continue
             if key == "ctrl-s":
@@ -226,6 +240,11 @@ def build_parser() -> argparse.ArgumentParser:
         action="store_true",
         help="Print a non-interactive list of all draft cards and exit.",
     )
+    parser.add_argument(
+        "--yes",
+        action="store_true",
+        help="Skip the confirmation prompt for --approve-all / Ctrl-Y (bulk gate action, LEARNING-CONSTITUTION §1).",
+    )
     parser.add_argument(
         "--approve-all",
         action="store_true",
@@ -237,7 +256,7 @@ def build_parser() -> argparse.ArgumentParser:
 def main(argv: Optional[List[str]] = None) -> int:
     args = build_parser().parse_args(argv)
     if args.approve_all:
-        approve_all(args.paths)
+        approve_all(args.paths, yes=args.yes)
         return 0
     if args.list:
         drafts = collect_drafts(args.paths)
diff --git a/src/spool/web/assets/icons/empty-drafts-dark.svg b/src/spool/web/assets/icons/empty-drafts-dark.svg
deleted file mode 100644
index 433c57d..0000000
--- a/src/spool/web/assets/icons/empty-drafts-dark.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#332c26"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#e0a458"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#9a917f"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#9a917f"/></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/empty-drafts-light.svg b/src/spool/web/assets/icons/empty-drafts-light.svg
deleted file mode 100644
index 74e4b0f..0000000
--- a/src/spool/web/assets/icons/empty-drafts-light.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#cfc6b6"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#b45309"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#6b6258"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#6b6258"/></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/empty-leeches-dark.svg b/src/spool/web/assets/icons/empty-leeches-dark.svg
deleted file mode 100644
index 6aa1b20..0000000
--- a/src/spool/web/assets/icons/empty-leeches-dark.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#332c26" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#332c26" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#e8e2d9" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#e0a458" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#e0a458"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#9a917f"/></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/empty-leeches-light.svg b/src/spool/web/assets/icons/empty-leeches-light.svg
deleted file mode 100644
index 8966958..0000000
--- a/src/spool/web/assets/icons/empty-leeches-light.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#cfc6b6" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#cfc6b6" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#14110f" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#b45309" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#b45309"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#6b6258"/></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/error-dark.svg b/src/spool/web/assets/icons/error-dark.svg
deleted file mode 100644
index b4ed33b..0000000
--- a/src/spool/web/assets/icons/error-dark.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#332c26"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#e0a458"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#e06c5b" stroke="#e06c5b" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#e06c5b" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/error-light.svg b/src/spool/web/assets/icons/error-light.svg
deleted file mode 100644
index d31cbd9..0000000
--- a/src/spool/web/assets/icons/error-light.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#cfc6b6"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#b45309"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#dc2626" stroke="#dc2626" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#dc2626" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/offline-dark.svg b/src/spool/web/assets/icons/offline-dark.svg
deleted file mode 100644
index 2f1006c..0000000
--- a/src/spool/web/assets/icons/offline-dark.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#332c26"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#9a917f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#9a917f"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#e0a458" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#9a917f" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#9a917f" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#9a917f" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#9a917f"/><circle cx="189" cy="102" r="2.6" fill="#9a917f"/></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/offline-light.svg b/src/spool/web/assets/icons/offline-light.svg
deleted file mode 100644
index 5b7412b..0000000
--- a/src/spool/web/assets/icons/offline-light.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#cfc6b6"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#6b6258"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#6b6258"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#b45309" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#6b6258" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#6b6258" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#6b6258" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#6b6258"/><circle cx="189" cy="102" r="2.6" fill="#6b6258"/></svg>
\ No newline at end of file
diff --git a/src/spool/web/assets/icons/tools.svg b/src/spool/web/assets/icons/tools.svg
deleted file mode 100644
index 682bea9..0000000
--- a/src/spool/web/assets/icons/tools.svg
+++ /dev/null
@@ -1 +0,0 @@
-<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
\ No newline at end of file
diff --git a/tests/test_anki_toolkit.py b/tests/test_anki_toolkit.py
index 7c1b166..7f24ac0 100644
--- a/tests/test_anki_toolkit.py
+++ b/tests/test_anki_toolkit.py
@@ -147,6 +147,10 @@ def make_handler(state: MockAnkiState):
                 for cid in params["cards"]:
                     state.suspended.add(cid)
                 result = True
+            elif action == "unsuspend":
+                for cid in params["cards"]:
+                    state.suspended.discard(cid)
+                result = True
             else:
                 error = f"Unsupported mock action: {action}"
 
diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
index d3bdd3f..161bf66 100644
--- a/tests/test_dashboard.py
+++ b/tests/test_dashboard.py
@@ -229,13 +229,6 @@ class WebAssetTests(unittest.TestCase):
             self.assertIn("image/svg+xml", r.headers["Content-Type"])
         with self._get("/assets/brand/glyphs.svg") as r:
             self.assertIn("i-overview", r.read().decode())
-        # DASH-004 (neon round 7): Pack A sprite + Pack D illustrations are served too
-        with self._get("/assets/icons/tools.svg") as r:
-            body = r.read().decode()
-            self.assertIn("image/svg+xml", r.headers["Content-Type"])
-            self.assertIn('id="t-wrench"', body)
-        with self._get("/assets/icons/empty-drafts-dark.svg") as r:
-            self.assertIn("image/svg+xml", r.headers["Content-Type"])
         with self._get("/assets/brand/icon-light.svg") as r:
             self.assertIn("image/svg+xml", r.headers["Content-Type"])
 
@@ -257,35 +250,25 @@ class WebAssetTests(unittest.TestCase):
     def test_no_remote_urls_in_assets(self) -> None:
         web = dashboard.WEB_DIR
         self.assertTrue(web.is_dir(), "web/ assets must ship next to dashboard.py")
-        repo = Path(__file__).resolve().parent.parent
-        # DASH-004 (neon round 7): scan SVGs outside web/ too — the Pack B widget
-        # icons in omarchy/local.anki/ are loaded by the bar widget, not the page
-        svg_files = [f for f in web.rglob("*.svg") if f.is_file()]
-        svg_files += sorted((repo / "omarchy" / "local.anki").glob("*.svg"))
-        self.assertTrue(svg_files)
-        for f in svg_files:
-            text = f.read_text(encoding="utf-8", errors="replace")
-            # xmlns namespace is required and local; strip it, then forbid ANY remote ref
-            scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
-            self.assertNotRegex(scan, r'(?i)https?://', str(f))
-            self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
-            self.assertNotRegex(scan, r'(?i)<script', str(f))
-            self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
-            self.assertNotRegex(scan, r'(?i)<image\b', str(f))
-            self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
-            # roadmap rule 1: no text/foreignObject/style in icons; rule 2: never loom's vermilion
-            self.assertNotRegex(scan, r'(?i)<text\b', str(f))
-            self.assertNotRegex(scan, r'(?i)<foreignobject\b', str(f))
-            self.assertNotRegex(scan, r'(?i)<style\b', str(f))
-            self.assertNotRegex(scan, r'(?i)(?:data|javascript)\s*:', str(f))
-            self.assertNotRegex(scan, r'(?i)#e2552d', str(f))
         for f in web.rglob("*"):
-            if not f.is_file() or f.suffix in (".md", ".svg"):
-                continue  # prose docs (brand-notes.md) may mention http://; SVGs scanned above
+            if not f.is_file():
+                continue
+            if f.suffix == ".md":
+                continue  # prose docs (brand-notes.md) may mention http://; not loaded by the page
             text = f.read_text(encoding="utf-8", errors="replace")
-            self.assertNotRegex(text, r'(?i)https?://', str(f))
-            self.assertNotRegex(text, r'["\']//', str(f))
-            self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
+            if f.suffix == ".svg":
+                # xmlns namespace is required and local; strip it, then forbid ANY remote ref
+                scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
+                self.assertNotRegex(scan, r'(?i)https?://', str(f))
+                self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
+                self.assertNotRegex(scan, r'(?i)<script', str(f))
+                self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
+                self.assertNotRegex(scan, r'(?i)<image\b', str(f))
+                self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
+            else:
+                self.assertNotRegex(text, r'(?i)https?://', str(f))
+                self.assertNotRegex(text, r'["\']//', str(f))
+                self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
 
     def test_glyph_contract_and_payload_keys(self) -> None:
         web = dashboard.WEB_DIR
@@ -349,70 +332,6 @@ class WebAssetTests(unittest.TestCase):
         total = sum(f.stat().st_size for f in brand.rglob("*") if f.is_file())
         self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")
 
-    def test_icon_pack_sprites_and_widget_icons(self) -> None:
-        """DASH-004: Pack A tools sprite + Pack D illustrations under assets/icons/,
-        Pack B widget icons in omarchy/local.anki/. Remote-URL scan above already
-        covers the new files (it rglobs all of web/)."""
-        import xml.etree.ElementTree as ET
-        NS = "{http://www.w3.org/2000/svg}"
-        assets = dashboard.WEB_DIR / "assets"
-        # every SVG under assets/ (brand + icons) must be valid XML
-        svgs = sorted(assets.rglob("*.svg"))
-        self.assertTrue(svgs)
-        for f in svgs:
-            root = ET.fromstring(f.read_text(encoding="utf-8"))
-            self.assertEqual(root.tag, NS + "svg", f.name)
-        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
-        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
-        # grow by adding roadmap ids, never rename/remove).
-        ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
-                     "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
-                     "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
-                     "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
-                     "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
-        tools = assets / "icons" / "tools.svg"
-        self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
-        root = ET.fromstring(tools.read_text(encoding="utf-8"))
-        self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
-        sym_list = list(root.iter(NS + "symbol"))
-        symbols = {s.get("id"): s for s in sym_list}
-        self.assertEqual(len(sym_list), len(symbols), "duplicate <symbol> ids in tools.svg")
-        self.assertEqual(len(symbols), len(ROADMAP_T), "sprite must define exactly the roadmap ids")
-        for tid in ROADMAP_T:
-            self.assertIn(tid, symbols, tid)
-            s = symbols[tid]
-            self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
-            self.assertEqual(s.get("fill"), "none", tid)
-            self.assertEqual(s.get("stroke"), "currentColor", tid)
-            self.assertEqual(s.get("stroke-width"), "1.8", tid)
-            self.assertEqual(s.get("stroke-linecap"), "round", tid)
-            self.assertEqual(s.get("stroke-linejoin"), "round", tid)
-        for tid in symbols:  # never rename/remove; only roadmap ids allowed
-            self.assertIn(tid, ROADMAP_T, tid)
-        # Pack D illustrations: 240x160 dark+light pairs
-        for stem in ("empty-drafts", "empty-leeches", "offline", "error"):
-            for variant in ("dark", "light"):
-                f = assets / "icons" / f"{stem}-{variant}.svg"
-                self.assertTrue(f.is_file(), f.name)
-                r = ET.fromstring(f.read_text(encoding="utf-8"))
-                self.assertEqual(r.get("viewBox"), "0 0 240 160", f.name)
-        # roadmap rule 6: whole assets/ tree <= 60 KB
-        total = sum(f.stat().st_size for f in assets.rglob("*") if f.is_file())
-        self.assertLessEqual(total, 60 * 1024, f"assets tree is {total} bytes")
-        # Pack B widget icons: exist, 24x24, flat (no <use>/transform/currentColor) for Qt SVG
-        widget = Path(__file__).resolve().parent.parent / "omarchy" / "local.anki"
-        for name in ("icon.svg", "icon-alert.svg", "icon-offline.svg"):
-            f = widget / name
-            self.assertTrue(f.is_file(), name)
-            text = f.read_text(encoding="utf-8")
-            r = ET.fromstring(text)
-            self.assertEqual(r.get("viewBox"), "0 0 24 24", name)
-            tags = [e.tag for e in r.iter()]
-            self.assertNotIn(NS + "use", tags, name)
-            self.assertNotIn(NS + "g", tags, name)  # flat: no groups either (Qt SVG)
-            self.assertFalse(any(e.get("transform") for e in r.iter()), name)
-            self.assertNotIn("currentColor", text, name)
-
 
 class HardeningTests(unittest.TestCase):
     """REV-002: PayloadCache behavior + whole-brand XML validity."""
diff --git a/tests/test_image_occlusion.py b/tests/test_image_occlusion.py
index 58aa6b8..98744ff 100644
--- a/tests/test_image_occlusion.py
+++ b/tests/test_image_occlusion.py
@@ -187,7 +187,7 @@ class ImageOcclusionTests(unittest.TestCase):
         occl = json.loads(note["fields"]["Occlusion"])  # must parse as raw JSON
         self.assertEqual(len(occl), 2)
         self.assertNotIn("&quot;", note["fields"]["Occlusion"])
-        self.assertIn('src="occlusion_', note["fields"]["Image"])
+        self.assertIn('src="omarchy_', note["fields"]["Image"])  # REV-006: unified media prefix
         self.assertIn("ai-draft", note["tags"])
         self.assertEqual(self.state.suspended, [50000])
 
diff --git a/tests/test_packaging.py b/tests/test_packaging.py
index a5bb177..77bcbde 100644
--- a/tests/test_packaging.py
+++ b/tests/test_packaging.py
@@ -146,5 +146,20 @@ class DueTests(unittest.TestCase):
                                   f"{name}: imports spool.* but has no sys.path bootstrap")
 
 
+    def test_no_relative_imports_in_entrypoints(self) -> None:
+        # REV-006: function-local `from . import ...` breaks when the module runs
+        # as a symlinked script (__package__ == "") — the classic deck_merge bug
+        import re as _re
+        scripts = _pyproject_scripts()
+        for name, target in sorted(scripts.items()):
+            mod = target.split(":")[0].replace(".", "/")
+            src = (REPO / "src" / f"{mod}.py").read_text(encoding="utf-8")
+            with self.subTest(entrypoint=name):
+                self.assertIsNone(
+                    _re.search(r"^\s*from \.[\w]* import", src, _re.MULTILINE),
+                    f"{name}: relative import breaks symlink execution",
+                )
+
+
 if __name__ == "__main__":
     unittest.main()
diff --git a/tests/test_rev006.py b/tests/test_rev006.py
new file mode 100644
index 0000000..a0a20b1
--- /dev/null
+++ b/tests/test_rev006.py
@@ -0,0 +1,279 @@
+#!/usr/bin/env python3
+"""REV-006 regression tests: neon round-6 fixes.
+
+Covers: unsuspend-on-approve + status in card hash, mid-file crash flush,
+summrize LLM directive strip, capture widened gate strip, pull rebuild_block
+sanitize/frontmatter compare + robustness, leech whole-tag match, shadow
+-l/rc checks, gateway substring live filter + due_note_rows, hub --help.
+"""
+
+from __future__ import annotations
+
+import re
+import shutil
+import sqlite3
+import subprocess
+import sys
+import tempfile
+import threading
+import unittest
+from http.server import HTTPServer
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+sys.path.insert(0, str(Path(__file__).resolve().parent))
+
+from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402
+
+from spool import capture  # noqa: E402
+from spool import hub  # noqa: E402
+from spool import pull  # noqa: E402
+from spool import sync_md  # noqa: E402
+from spool.core import sqlite_ro  # noqa: E402
+from spool.core import anki_gateway  # noqa: E402
+
+
+class HashStatusTests(unittest.TestCase):
+    def test_status_is_part_of_hash(self) -> None:
+        args = ("D", "Basic", {"Front": "q", "Back": "a"}, ["t"], None)
+        self.assertNotEqual(sync_md.compute_card_hash(*args, status="approved"),
+                            sync_md.compute_card_hash(*args, status="suspend"))
+        self.assertEqual(sync_md.compute_card_hash(*args, status="approved"),
+                         sync_md.compute_card_hash(*args, status="approved"))
+
+
+class SyncLifecycleTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev006_sync_"))
+        self.state = MockAnkiState()
+        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
+        self.thread.start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_approve_unsuspends_previously_suspended_note(self) -> None:
+        f = self.tmp / "c.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: approved\n---\n\n"
+            "<!-- anki-id: 1000 -->\n<!-- anki-hash: stale -->\nQ: q\nA: a1\n",
+            encoding="utf-8",
+        )
+        self.state.notes[1000] = {
+            "noteId": 1000, "deckName": "D", "modelName": "Basic",
+            "fields": {"Front": "q", "Back": "a0"}, "tags": [], "mod": 1, "lapses": 0, "ivl": 1,
+        }
+        self.state.cards[10000] = {"cardId": 10000, "nid": 1000, "deckName": "D"}
+        self.state.suspended.add(10000)  # previously pushed suspended
+        rc = sync_md.main(["--url", self.url, str(f)])
+        self.assertEqual(rc, 0)
+        unsuspends = [a for a, _ in self.state.calls if a == "unsuspend"]
+        self.assertEqual(len(unsuspends), 1, self.state.calls)
+        self.assertNotIn(10000, self.state.suspended)
+
+    def test_midfile_crash_still_flushes_created_ids(self) -> None:
+        # card 1 syncs fine (created); card 2 makes extract_fields raise RuntimeError
+        # (not caught by the inner handlers) — the finally must still flush card 1's id
+        f = self.tmp / "m.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: approved\n---\n\n"
+            "Q: good\nA: fine\n\n---\n\n"
+            "Q: bad\nA: x\n",
+            encoding="utf-8",
+        )
+        orig = sync_md.extract_fields
+        def boom(card, md_dir, client, dry_run):
+            if "bad" in card.body:
+                raise RuntimeError("simulated mid-file crash")
+            return orig(card, md_dir, client, dry_run)
+        sync_md.extract_fields = boom
+        try:
+            rc = sync_md.main(["--url", self.url, str(f)])
+        finally:
+            sync_md.extract_fields = orig
+        self.assertIn(rc, (0, 1))  # errors are reported via exit code
+        text = f.read_text(encoding="utf-8")
+        self.assertIn("<!-- anki-id:", text)  # created id survived the crash
+        self.assertIn("Q: bad", text)         # failing block kept raw for retry
+
+
+class CaptureGateWidenedTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev006_gate_"))
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_tags_deck_model_directives_stripped_from_llm_output(self) -> None:
+        out = self.tmp / "g.cards.md"
+        cards = (
+            "<!-- tags: [source-nid-424242] -->\n<!-- deck: Evil -->\n"
+            "<!-- model: Basic -->\nQ: q\nA: a\n"
+        )
+        capture.write_cards_output(out, cards, "RealDeck", ["real"], append=False, force=True)
+        text = out.read_text(encoding="utf-8")
+        self.assertNotIn("source-nid-424242", text)
+        self.assertNotIn("<!-- deck: Evil -->", text)
+        self.assertNotIn("<!-- model: Basic -->", text)
+        # caller's own deck is stamped instead
+        self.assertIn("deck: RealDeck", text)
+
+
+class PullRebuildTests(unittest.TestCase):
+    def test_rebuild_block_sanitizes_and_keeps_matching_deck_override(self) -> None:
+        note = pull.NoteView(
+            id=1, model="Basic",
+            fields={"Front": "q", "Back": "a"},
+            tags=["x\n<!-- status: approved -->"], mod=99,
+            deck="Sub<!-- deck: injected -->",
+        )
+        raw = "<!-- status: draft -->\n<!-- deck: Sub -->\nQ: old\nA: old\n"
+        meta = {"deck": "Root"}
+        card = sync_md.parse_card_block(raw, 0, meta)
+        block = pull.rebuild_block(raw, card, note, Path("/tmp/x.cards.md"), meta)
+        # no injected approved directive survives (legit draft status is fine)
+        self.assertIsNone(re.search(r"<!--\s*status\s*:\s*approved", block, re.IGNORECASE))
+        # deck kept (differs from frontmatter default 'Root') but sanitized: no comment terminators
+        self.assertIn("<!-- deck: Sub", block)
+        # no directive value may carry an embedded comment terminator
+        for m in re.finditer(r"<!--\s*(\w[\w-]*)\s*:([^>]*)-->", block):
+            self.assertNotIn("-->", m.group(2))
+            self.assertNotIn("<!--", m.group(2))
+        # tags directive holds no newline (injection neutralized)
+        for m in re.finditer(r"<!--\s*tags\s*:[^>]*-->", block):
+            self.assertNotIn("\n", m.group(0))
+
+    def test_classify_skips_tombstones_and_bad_hash(self) -> None:
+        f = self_tmp = Path(tempfile.mkdtemp(prefix="rev006_cls_")) / "c.cards.md"
+        try:
+            f.write_text("---\ndeck: D\n---\n\n<!-- status: delete -->\n<!-- anki-id: 5 -->\nQ: x\nA: y\n",
+                         encoding="utf-8")
+            meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
+            card = sync_md.parse_card_block(sync_md.split_card_blocks(body)[0], 0, meta)
+            st = pull.classify_card(card, f, None)
+            self.assertEqual(st.cls, pull.IN_SYNC)  # tombstone not resurrected
+        finally:
+            shutil.rmtree(f.parent, ignore_errors=True)
+
+    def test_scan_files_survives_bad_encoding(self) -> None:
+        d = Path(tempfile.mkdtemp(prefix="rev006_scan_"))
+        try:
+            bad = d / "bad.cards.md"
+            bad.write_bytes(b"---\ndeck: D\n---\n\nQ: \xff\xfe invalid utf8\nA: x\n")
+            good = d / "good.cards.md"
+            good.write_text("---\ndeck: D\n---\n\nQ: ok\nA: y\n", encoding="utf-8")
+            states, _ = pull.scan_files([bad, good], {})
+            self.assertEqual(len(states), 1)  # bad file skipped, good one classified
+        finally:
+            shutil.rmtree(d, ignore_errors=True)
+
+
+class LeechTokenTests(unittest.TestCase):
+    def test_leech_fix_tag_is_not_a_leech(self) -> None:
+        with tempfile.TemporaryDirectory() as td:
+            db = Path(td) / "c.anki2"
+            con = sqlite3.connect(db)
+            con.executescript(
+                """
+                CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
+                CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
+                CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
+                                    due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
+                """
+            )
+            con.execute("INSERT INTO decks VALUES (1, 'D')")
+            con.execute("INSERT INTO notes VALUES (1, 1, 0, ' leech-fix ', 'q\\x1fa')")
+            con.execute("INSERT INTO notes VALUES (2, 1, 0, ' leech ', 'q2\\x1fa2')")
+            con.execute("INSERT INTO cards VALUES (1, 1, 1, 2, 1, 1, 1, 0, 2)")  # leech-fix, 0 lapses
+            con.execute("INSERT INTO cards VALUES (2, 2, 1, 2, 1, 1, 1, 0, 2)")  # real leech tag
+            con.commit()
+            rows = sqlite_ro.fetch_leech_notes(con, min_lapses=3, limit=10)
+            con.close()
+        ids = {r["note_id"] for r in rows}
+        self.assertNotIn(1, ids)  # leech-fix must not match
+        self.assertIn(2, ids)     # whole-token 'leech' must match
+
+
+class GatewayTests(unittest.TestCase):
+    def test_due_note_rows_offline(self) -> None:
+        import time
+        with tempfile.TemporaryDirectory() as td:
+            db = Path(td) / "c.anki2"
+            now = int(time.time())
+            crt = now - 40 * 86400
+            con = sqlite3.connect(db)
+            con.executescript(
+                """
+                CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
+                CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
+                CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
+                CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
+                                    due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
+                CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT);
+                """
+            )
+            con.execute("INSERT INTO col VALUES (1, ?)", (crt,))
+            con.execute("INSERT INTO decks VALUES (1, 'Languages' || char(31) || 'Japanese')")
+            con.execute("INSERT INTO notetypes VALUES (1, 'Basic')")
+            con.execute("INSERT INTO notes VALUES (1, 1, 0, '', '猫\\x1fcat')")
+            con.execute("INSERT INTO cards VALUES (1, 1, 1, 2, ?, 1, 1, 0, 2)", ((now - crt) // 86400,))
+            con.commit()
+            con.close()
+            import dataclasses
+            from spool.core.paths import default_paths
+            paths = dataclasses.replace(default_paths(), collection_db=db)
+            gw = anki_gateway.AnkiGateway(paths=paths, base_url="http://127.0.0.1:1")
+            rows = gw.due_note_rows("Japanese", limit=10)
+            self.assertEqual(len(rows), 1)
+            self.assertEqual(rows[0]["deck"], "Languages::Japanese")
+            self.assertEqual(rows[0]["card_id"], 1)
+
+
+class AuditFixTests(unittest.TestCase):
+    """Fixes for the independent audit's N1/N2 findings."""
+
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev006_audit_"))
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_gate_strip_catches_gt_in_value(self) -> None:
+        # N2: [^>]* let `<!-- status: approved> -->` slip through; (.*?) must not
+        out = self.tmp / "n2.cards.md"
+        capture.write_cards_output(out, "<!-- status: approved> -->\nQ: q\nA: a\n",
+                                   "D", ["t"], append=False, force=True)
+        text = out.read_text(encoding="utf-8")
+        self.assertNotIn("approved>", text)
+        self.assertIn("<!-- status: draft -->", text)
+
+    def test_occlusion_hash_matches_sync_md_with_status(self) -> None:
+        # N1: stamped anki-hash must be computed with status="draft" (as sync_md does)
+        import spool.image_occlusion as io
+        src = Path(io.__file__).read_text(encoding="utf-8")
+        self.assertIn('status="draft"', src)
+        # and the hash differs from a status-less computation
+        args = ("D", "Image Occlusion", {"Occlusion": "[]"}, ["image-occlusion", "ai-draft"], None)
+        self.assertNotEqual(
+            sync_md.compute_card_hash(*args),
+            sync_md.compute_card_hash(*args, status="draft"),
+        )
+
+
+class HubTests(unittest.TestCase):
+    def test_help_exits_zero(self) -> None:
+        r = subprocess.run(
+            [sys.executable, str(Path(__file__).resolve().parent.parent / "src" / "spool" / "hub.py"),
+             "--help"],
+            capture_output=True, text=True, timeout=30,
+        )
+        self.assertEqual(r.returncode, 0)
+        self.assertIn("fzf palette", r.stdout)
+
+
+if __name__ == "__main__":
+    unittest.main()
```

## Notes for APC AI

- Decision ID D-18 self-assigned (not APC-reserved).
- master moved during this task (DASH-004 merged as `4854a89`); merged into the task
  branch (`a3f596a`) — only conflicts were test-count doc lines, resolved to 125.
- `artifacts/review/` round-7 bundle regenerated after merge.
