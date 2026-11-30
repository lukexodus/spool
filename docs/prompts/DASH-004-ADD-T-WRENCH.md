# Standalone prompt — DASH-004 follow-up: add the missing `t-wrench` glyph to Pack A

> For the external designer agent (Claude). Self-contained; the repo files named
> below are the authoritative contracts. This is the **only** open item from the
> DASH-004 Pack A/B/D delivery (audit report:
> `docs/reports/DASH-004-vibe-asset-packs.md`, status `needs-review`).

## What happened

You delivered 12 SVGs (Pack A sprite `tools.svg`, Pack D empty-state illustrations,
Pack B widget icons). Pack B and Pack D passed the audit and are installed.
`tools.svg` passed every check **except one**: the Pack A table in
`docs/specs/brand-assets-roadmap.md` lists **27** `t-*` symbol ids and your sprite has
**26** — `t-wrench` is missing.

## What to deliver

One new symbol **appended** to `tools.svg` — nothing else changes:

- `<symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">…</symbol>`
- Depicts a **wrench** (alt icon for the doctor tab). Geometric, single-stroke style
  like the other 26 symbols — look at `t-gear`, `t-plus`, `t-edit` in your sprite.
- Designed to read at **13 px**: no hairlines — effective stroke ≥ ~1.5 px at the 24 px
  viewBox, no detail thinner than that.
- Keep the sprite **currentColor-only** (no hex fills) — glyphs inherit tab/status colors.
- If an inner element must override fill/stroke-width for legibility, say so in your
  reply (two existing symbols do this and were accepted as documented deviations).

## Hard rules (unchanged from the DASH-002 brief)

1. SVG 1.1 only; `xmlns` required; no `<script>`, no external `href`/`xlink:href`, no
   embedded rasters, no webfonts, no `<text>` in icons.
2. Sprite root keeps `style="display:none"`.
3. **Extend by adding only** — never rename, reorder, or remove the existing 26 ids.
4. The minified sprite must stay ≤ 8 KB (currently 6.6 KB — ample room). Strip comments
   and any C2PA `<metadata>` provenance block; round coordinates to 3 decimals.
5. Never loom's vermilion `#E2552D`. If you use any hex at all, only the spool palette
   table in `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (the sprite should not need any).

## Where the reference material is

Regenerate the design bundle from the repo (`./scripts/design-bundle.sh`) — it now ships
your installed art at `spool-web/assets/icons/tools.svg` (append to that file),
`prompt/FUTURE-ASSETS-SPEC.md` (the Pack A table with all 27 ids), and
`prompt/DASH-002-WEB-ASSETS-PROMPT.md` (style rules + palette).

## How to deliver

Return the **complete updated `tools.svg`** (all 27 symbols) as full SVG source in a
fresh `files.zip`, same drop location as before (`artifacts/files.zip` via the operator).
The operator re-runs the audit + minify, installs it to
`src/spool/web/assets/icons/tools.svg`, and runs `python3 -m unittest discover -s tests` —
`test_icon_pack_sprites_and_widget_icons` already whitelists `t-wrench`, so no test change
is needed. DASH-004 then flips from `needs-review` to `done`.
