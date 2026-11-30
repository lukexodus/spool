# Standalone prompt — DASH-002: brand graphics for the spool dashboard (design task)

> Hand this file to the designer agent (Claude). The **code is already done** —
> your job is only the artwork under `src/spool/web/assets/brand/`. A graphics
> pass cannot break the app: the test suite pins the file names and glyph IDs.

---

## 1. Context

**spool** (`~/projects/spool`) is a markdown-first, Loom-powered spaced-repetition
suite — a *cousin* of **loom** (`~/projects/loom`). Its web dashboard
(`spool-dashboard`, http://127.0.0.1:8090) is finished code-wise:

- `src/spool/dashboard.py` — stdlib server; serves static files from
  `src/spool/web/` with a path-traversal guard, plus JSON API `/api/data`.
- `src/spool/web/index.html`, `app.js`, `styles.css` — the working UI (7 tabs:
  Overview, Decks, Forecast, Leeches, Drafts, Doctor, Lint; dark-first with a
  light theme via `prefers-color-scheme`).
- `src/spool/web/assets/brand/` — **placeholder SVGs you will replace**.

Read `AGENTS.md` only if you also touch repo docs; for this task you touch
**nothing but** `src/spool/web/assets/brand/` (+ optionally `brand-notes.md`
there). Do not modify any `.py`, `.html`, `.css`, or `.js` file.

## 2. Design reference — copy loom's *structure*, keep spool's *palette*

spool is loom's cousin, so the brand should feel like a sibling, not a clone.
Reference material (ask the operator to upload these, or read them if you have
repo access):

| Loom file | What to borrow |
| :--- | :--- |
| `loom/apps/dashboard/web/public/brand/loom-mark-dark.svg` / `-light.svg`, `loom-wordmark-dark.svg` / `-light.svg`, `loom-app-icon-dark.svg` / `-light.svg` | The **dark + light variant pairs** convention; mark vs wordmark separation; rounded-square app icon grid |
| `loom/apps/dashboard/web/src/app.css` | Theme token structure: `--bg-canvas / --bg-surface / --bg-surface-hover / --border-default / --text-primary / --text-muted / --accent-primary`, plus a light theme and density scale |
| `loom/apps/dashboard/web/index.html` | favicon pattern: `<link rel="icon" … media="(prefers-color-scheme: dark)">` with a light fallback |
| `loom/apps/tui/src/loom_tui/theme.py`, `views/overview.py` | Terminal-side language: status glyph + `━`/`─` bars, sparklines, accent-colored section headers — spool's TUI (`src/spool/tui.py`) already uses the `◈` header, keep the glyphs consistent with it |

spool's palette (already in `styles.css`; **use these exact hex values**):

| token | dark | light |
| :--- | :--- | :--- |
| canvas (`--bg`) | `#14110f` | `#f3eee4` |
| surface (`--panel`) | `#1e1a17` | `#fbf8f1` |
| fg (`--fg`) | `#e8e2d9` | `#14110f` |
| dim (`--dim`) | `#9a917f` | `#6b6258` |
| accent (`--accent`) | `#e0a458` (amber) | `#b45309` |
| bad / ok / warn | `#e06c5b` / `#7fb069` / `#d9b44a` | `#dc2626` / `#15803d` / `#b45309` |
| line (`--line`) | `#332c26` | `#cfc6b6` |

Do **not** adopt loom's vermilion `#E2552D` — spool keeps its amber. Borrow the
*system*, not the hue.

## 3. Deliverables — exact file contract (the code references these paths)

All inside `src/spool/web/assets/brand/`:

| File | Contract |
| :--- | :--- |
| `logo-dark.svg`, `logo-light.svg` | Header wordmark, viewBox ≈ `0 0 120 32`, rendered at **22 px height** — must stay legible at 22 px. Prefer outlined `<path>`s over `<text>` (no font dependence). Used in `<picture>` with a light `<source>`. |
| `favicon-dark.svg`, `favicon-light.svg` | 32×32 viewBox; dark one is also served at `/favicon.ico`. Rounded-square tile like loom's app icons. |
| `icon-dark.svg`, `icon-light.svg` | 512×512 app icon (also apple-touch-icon), rounded-square background tile in canvas color, mark centered with clearspace. |
| `glyphs.svg` | SVG sprite. Symbols with **exactly these ids** (referenced from `app.js`): `i-overview`, `i-decks`, `i-forecast`, `i-leeches`, `i-drafts`, `i-doctor`, `i-lint`, `i-pass`, `i-warn`, `i-fail`, `i-info`, `i-skip`, `i-dot`. Each `<symbol>` viewBox `0 0 24 24`, `fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"` — **except `i-dot`**, which is a filled circle (`fill="currentColor" stroke="none"`). Rendered at **12–13 px**, so avoid hairlines: effective stroke ≥ ~1.5 px at 24 px, no detail thinner than that. |
| `og-image.svg` (optional) | 1200×630 link-preview card, dark canvas + wordmark + mark. |
| `brand-notes.md` (optional) | Usage rules: clearspace, minimum sizes, which variant on which canvas, the palette table above. |

Semantics of the glyphs (design them to read at 13 px): overview = 4-tile grid;
decks = stacked layers; forecast = bar chart; leeches = droplet (leech = water
creature) or flame — your call; drafts = document with pencil; doctor = cross
in circle; lint = warning triangle; pass/warn/fail/info/skip = circle with
check / triangle / × / i / minus; dot = filled dot.

## 4. Motif

spool = thread/yarn on a spool. The placeholder mark is a diamond `◈` (the same
glyph the TUI header uses) — keep the diamond/knot idea or evolve it into a
spool-of-thread glyph, but keep it **geometric, single-accent + fg color**,
recognizable at 16 px. One strong idea, not a detailed illustration.

## 5. Hard rules

1. SVG 1.1 only. No `<script>`, no external `href`/`xlink:href`, no embedded
   raster images, no webfonts, no CSS animations. `xmlns` required.
2. Glyphs use `currentColor` so they inherit tab/status colors.
3. `role="img"` + `<title>` (or `aria-label`) on standalone files.
4. Total size of the brand directory ≤ 40 KB. Optimize paths (round coordinates).
5. Dark variants must read on `#14110f`; light variants on `#f3eee4`.
6. Do not rename files or glyph ids, do not add required files beyond the
   contract — `tests/test_dashboard.py` (`WebAssetTests`) asserts all of them.

## 6. Verification (operator runs after you deliver)

```bash
cd ~/projects/spool
python3 -m unittest tests.test_dashboard -v     # glyph/brand contract tests must pass
spool-dashboard                                 # open http://127.0.0.1:8090
# check header logo + nav glyphs at 100% zoom, tab favicon,
# then toggle OS dark/light (prefers-color-scheme) and re-check
```

## 7. How to deliver

Return each file as **complete SVG source** (not a diff — the placeholders are
throwaway). The operator drops them into `src/spool/web/assets/brand/`, runs the
verification above, and commits. If you have repo access, work on branch
`task/DASH-002` in worktree `../spool-DASH-002` and follow the AGENTS.md four
deliverables (report `docs/reports/DASH-002-claude-brand-graphics.md`, decision
**D-12** in `docs/decisions/decision-log.md`).
