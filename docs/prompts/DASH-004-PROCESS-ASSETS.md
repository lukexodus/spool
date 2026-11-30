# Standalone prompt — DASH-004: process the designer's Pack A/B/D asset delivery

> For a local vibe/agent thread with repo access. Self-contained; read the repo
> files named below for the authoritative contracts.

## What arrived

`artifacts/files.zip` (gitignored drop) contains 12 SVGs from the external
designer (Claude), per `docs/specs/brand-assets-roadmap.md`:

- `tools.svg` — Pack A tool-glyph sprite (should have `t-*` symbols)
- `empty-drafts-{dark,light}.svg`, `empty-leeches-{dark,light}.svg`,
  `offline-{dark,light}.svg`, `error-{dark,light}.svg` — Pack D empty-states
- `icon.svg`, `icon-alert.svg`, `icon-offline.svg` — Pack B Omarchy widget icons

## Your task

1. **Read first:** `AGENTS.md` (worktree + 4 deliverables rules),
   `docs/specs/brand-assets-roadmap.md` (the pack contracts),
   `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (style rules + palette),
   `tests/test_dashboard.py` (`WebAssetTests` — the enforcement point),
   `scripts/design-bundle.sh` (Pack-A-ready since REV-002).
2. **Audit** every file in the zip before installing: `tools.svg` must define
   symbols with the `t-*` ids listed in the roadmap (24×24 viewBox,
   `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, sprite root
   `style="display:none"`); Pack D files ~240×160 dark+light pairs; Pack B 24×24
   standalone. Hard rules: no `<script>`, no external hrefs, no `<text>`,
   palette hexes only (see `brand-notes.md` table; never loom's `#E2552D`).
   XML-parse them; report anything off-spec instead of silently fixing.
3. **Minify** each SVG (strip comments + C2PA namespace, collapse whitespace,
   round coordinates to 3 decimals) — the DASH-002 art went 74 KB → 12 KB this way.
4. **Install:** `tools.svg` + `empty-*.svg` → `src/spool/web/assets/icons/`;
   `icon*.svg` → `omarchy/local.anki/`. Do not touch `assets/brand/` (frozen).
5. **Tests:** extend `tests/test_dashboard.py` — XML-parse every sprite under
   `assets/` (brand + icons), assert all `t-*` ids from the roadmap exist with
   `viewBox="0 0 24 24"`; the existing remote-URL scan already covers new files
   (it skips only `.md`). Add an existence check for the 3 widget icons.
   Nothing in `app.js` references `t-*` yet (no new tabs) — that's expected.
6. **Verify:** `python3 -m unittest discover -s tests` must pass; regenerate the
   design bundle (`./scripts/design-bundle.sh`) and confirm the preview page now
   lists the `t-*` glyphs (REV-002 made the generator parse all sprites); serve
   `spool-dashboard` and smoke `/`, `/assets/icons/tools.svg` (200, svg mime).
7. **Deliver per AGENTS.md:** worktree `task/DASH-004` from master, commit
   `feat(DASH-004): install designer Pack A/B/D assets (tools sprite, empty-states, widget icons)`,
   patch `patch/DASH-004-<agent>-asset-packs.patch`, report
   `docs/reports/DASH-004-<agent>-asset-packs.md` (validate with
   `python3 scripts/validate-report.py <report> --require-patch`), status.md
   row `DASH-004` → `done`, decision-log addendum under **D-12**. Leave the
   branch/worktree for the operator to merge (`./scripts/task-worktree.sh merge DASH-004`).

## Notes

- The zip itself stays in `artifacts/` (gitignored) — never commit it.
- If any file violates the contract, stop and report rather than patching the art.
