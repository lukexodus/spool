# DASH-004 — Process designer Pack A/B/D asset delivery: audit BLOCKED on missing `t-wrench`

- **Task:** DASH-004 (process `artifacts/files.zip` per `docs/prompts/DASH-004-PROCESS-ASSETS.md`)
- **Agent:** vibe · **Date:** 2026-11-30 · **Branch/worktree:** `task/DASH-004` @ `../spool-DASH-004` (from master `34d626e`)
- **Status:** `blocked` — see `docs/tasks/status.md` row DASH-004; decision addendum under **[D-12]** in `docs/decisions/decision-log.md`; patch `patch/DASH-004-vibe-asset-packs.patch`

## Executive Summary

All 12 delivered SVGs in `artifacts/files.zip` (gitignored drop; the `/mnt/user-data/outputs/` copy was not present on this machine, so the zip named by the process prompt was audited) were XML-parsed and checked against `docs/specs/brand-assets-roadmap.md` and the DASH-002 contract. **11 of 12 files conform. `tools.svg` (Pack A) carries 26 of the 27 roadmap `t-*` ids — `t-wrench` is missing.** Per the process prompt ("if any file violates the contract, stop and report rather than patching the art"), the pipeline was halted at the audit step: **nothing was installed, `tests/test_dashboard.py` was not modified, `assets/brand/` was not touched, and no bundle was regenerated.** Unblock path: the designer appends a `t-wrench` symbol (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, and the operator reruns process-prompt steps 3–7 (minify → install → tests → bundle/smoke → deliverables). The operator chose "hold for t-wrench" over proceeding with 26 ids.

## Audit findings (work completed)

Method: each file XML-parsed (raw and after minification), symbol ids/attributes extracted with ElementTree, hex colors collected and checked against the DASH-002 palette table, and scans for `<script>`, `<text>`, `<image>`, event handlers, external/protocol-relative hrefs, and remote URLs (after stripping `xmlns`). Minify recipe (per prompt step 3, matching the DASH-002 convention): strip XML comments, the `<metadata><c2pa:manifest>…</c2pa:manifest></metadata>` provenance block and `xmlns:c2pa`, collapse whitespace, round numeric attributes to 3 decimals.

| File | Raw → min (bytes) | Result |
| :--- | :--- | :--- |
| `tools.svg` (Pack A) | 14369 → 6594 | **VIOLATION:** 26/27 ids, `t-wrench` missing. All 26 symbols have `viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"` round caps/joins; root `style="display:none"`; currentColor-only (no hexes). ≤ 8 KB sprite budget OK |
| `empty-drafts-{dark,light}.svg` | 8595 → 820 ea | OK: `viewBox="0 0 240 160"`, `role="img"` + `aria-label` + `<title>`, transparent bg, palette-only |
| `empty-leeches-{dark,light}.svg` | 8542 → 767 ea | OK (same) |
| `offline-{dark,light}.svg` | 8859 → 1084 ea | OK (same) |
| `error-{dark,light}.svg` | 8508 → 733 ea | OK; loose thread in `--bad` (`#e06c5b` dark / `#dc2626` light) |
| `icon.svg`, `icon-alert.svg`, `icon-offline.svg` (Pack B) | 8191/8292/8366 → 416/517/591 | OK: 24×24 (`width`/`height` + `viewBox`), `role="img"` + `<title>`, **no `<use>`, no `<g>`, no transforms, no `currentColor`** — flat palette hexes (Qt-safe); dark-only palette as the bar is dark-only; alert adds `#e06c5b` dot, offline dims to `#9a917f` + × |

Hard rules across all 12 files: no `<script>`, no `<text>`, no `<image>`, no inline event handlers, no external or protocol-relative hrefs, no remote URLs once `xmlns` is stripped; **every hex is in the DASH-002 palette table** (`#14110f #f3eee4 #1e1a17 #fbf8f1 #e8e2d9 #9a917f #6b6258 #e0a458 #b45309 #e06c5b #7fb069 #d9b44a #dc2626 #15803d #332c26 #cfc6b6`) and **loom's vermilion `#E2552D` appears nowhere**. All files carry a C2PA provenance block — stripped at minify (mandatory: `test_no_remote_urls_in_assets` rejects any non-`w3.org` `http://`). Budget check with minified sizes: `tools.svg` 6.6 KB ≤ 8 KB sprite cap; whole `assets/` tree would be ~11.9 KB brand + 13.4 KB icons ≈ 25 KB ≤ 60 KB cap.

Two non-blocking inner-element deviations inside `tools.svg` (symbol-level contract intact; reported, not patched): `t-occlusion` has `<rect fill="currentColor">` for the masked block (the one filled element in the sprite), and `t-hub` has `<path stroke-width="3.4">` for the nine dots — both deliberate for 13 px legibility, flagged by the designer.

## Verification & test evidence

- Baseline on master `34d626e`: `python3 -m unittest discover -s tests` → `Ran 91 tests … OK` (nothing changed by this task; re-confirming no drift).
- Audit script (scratchpad) re-parsed all 12 files before and after minification with `xml.etree.ElementTree` — all valid XML; palette/id/attribute assertions pass except the `t-wrench` id gap listed above.
- Deliberately **not** run because the install was halted at step 2: minify-install, `tests/test_dashboard.py` extension, full test run on the branch, `./scripts/design-bundle.sh` regeneration, and the `spool-dashboard` smoke (`/`, `/assets/icons/tools.svg`).

## Unblock path

1. Designer adds `<symbol id="t-wrench" …>` to `tools.svg` and redelivers `artifacts/files.zip`.
2. Operator reruns `docs/prompts/DASH-004-PROCESS-ASSETS.md` steps 3–7: minify → install (`tools.svg` + `empty-*.svg` → `src/spool/web/assets/icons/`, `icon*.svg` → `omarchy/local.anki/`) → extend `WebAssetTests` (XML-parse every sprite under `assets/`, assert all 27 roadmap `t-*` ids with `viewBox="0 0 24 24"`, assert the 3 widget icons exist) → `python3 -m unittest discover -s tests` + `./scripts/design-bundle.sh` + serve `spool-dashboard` and smoke `/` and `/assets/icons/tools.svg` (200, `image/svg+xml`) → commit/patch/report, status → `done`.

## Git diff (this blocked-audit unit of work)

```diff
diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
index af1d64e..903ae04 100644
--- i/docs/decisions/decision-log.md
+++ w/docs/decisions/decision-log.md
@@ -117,6 +117,7 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.
 
 - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
+- **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
 - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
 
 ---
diff --git i/docs/tasks/status.md w/docs/tasks/status.md
index 9fd8d18..33849d8 100644
--- i/docs/tasks/status.md
+++ w/docs/tasks/status.md
@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
 | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
 | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
-| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `blocked` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Pack A/B/D delivered in `artifacts/files.zip`; processing audit **blocked** — `tools.svg` has 26 of 27 Pack-A ids (`t-wrench` missing), nothing installed per `docs/prompts/DASH-004-PROCESS-ASSETS.md` stop rule; see [audit report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
 | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
 | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
 | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
```

(Verbatim `git diff` of the tracked edits; the new report file itself is added by the same commit. Standalone copy: `patch/DASH-004-vibe-asset-packs.patch`.)

## Items flagged for APC AI attention

1. **Blocker:** `t-wrench` missing from Pack A (26/27 ids). Designer said "I can add it" — awaiting redelivery; do not patch the art locally.
2. **Non-blocking deviations:** `t-occlusion` inner `<rect fill="currentColor">` and `t-hub` `stroke-width="3.4"` — inner-element overrides; symbol-level contract (`fill="none" stroke="currentColor" stroke-width="1.8"`, `viewBox="0 0 24 24"`) holds on all 26 symbols. Decide whether the glyph contract should formally allow per-element overrides (like DASH-002's `i-dot` exception) or whether the designer should pull them back to 1.8/none.
3. The design bundle did not contain `brand-notes.md`, so the palette audit used the DASH-002 prompt's table (identical values to `src/spool/web/assets/brand/brand-notes.md`). The bundle README's "What to deliver" still describes round one — cosmetic, left alone.
4. `omarchy/local.anki/BarWidget.qml` currently renders a nerd-font glyph + text and does **not** reference `icon*.svg` yet; the Pack B files are installed-ready but unwired (expected — widget state icons are a future FUT-010 enhancement).
