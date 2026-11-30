# spool brand assets (DASH-002)

**Mark** — a spool of thread: two fg-colour flanges, a barrel wound with slanted
accent-colour thread. Same grammar as loom (rounded bars, one accent element),
spool's amber instead of vermilion. The thread bands descend left→right and tuck
*under* the flanges. `favicon-*` uses a bolder 3-band cut so it survives at 16 px.

## Files

| File | Use |
| :--- | :--- |
| `logo-dark.svg` / `logo-light.svg` | Header lockup (mark + outlined "spool"), viewBox `0 0 120 32`, shown at 22 px tall. Both are transparent-background. |
| `favicon-dark.svg` / `favicon-light.svg` | 32×32 tile. Dark also served at `/favicon.ico`. |
| `icon-dark.svg` / `icon-light.svg` | 512×512 app icon / apple-touch-icon. |
| `glyphs.svg` | 13-symbol sprite (ids are a test contract — do not rename). |
| `og-image.svg` | 1200×630 link-preview card (dark only). |

## Which variant where

- **dark** variants on `#14110f` (and `#1e1a17` panels). **light** variants on `#f3eee4` (and `#fbf8f1` panels).
- Never put a dark logo on a light canvas or vice-versa; there is no mono/inverted version.
- The dashboard picks the lockup in CSS (`#topbar .logo-set`): `prefers-color-scheme` serves the
  `auto` theme, and `html[data-theme="dark"|"light"]` overrides it for the in-page toggle. Both
  layers are required — a `<picture><source media=…>` alone leaves the light-ink logo on the cream
  canvas whenever the OS prefers dark but the page is toggled light.
- Tile icons carry their own canvas-colour tile plus a 1 px `--line` edge, so they stay visible on a same-colour page.

## Palette (exact values, from `styles.css`)

| token | dark | light |
| :--- | :--- | :--- |
| canvas `--bg` | `#14110f` | `#f3eee4` |
| surface `--panel` | `#1e1a17` | `#fbf8f1` |
| fg `--fg` | `#e8e2d9` | `#14110f` |
| dim `--dim` | `#9a917f` | `#6b6258` |
| accent `--accent` | `#e0a458` | `#b45309` |
| bad / ok / warn | `#e06c5b` / `#7fb069` / `#d9b44a` | `#dc2626` / `#15803d` / `#b45309` |
| line `--line` | `#332c26` | `#cfc6b6` |

The artwork uses only canvas, fg, accent and line from this table. Do not introduce loom's vermilion `#E2552D`.

## Clearspace and minimum sizes

- Unit **u** = thickness of one spool flange (8 units on the 64-unit design grid; ≈ 3 px in the 22 px header logo).
- Keep **1 u** clear around the mark and **2 u** around the full lockup.
- Lockup: min **18 px** tall. Mark alone: min **16 px** (use the favicon cut below 24 px). Below 16 px use the favicon art as-is.
- Wordmark is outlined strokes (3.6 / 32 of height); do not retype it in a font.

## Glyphs

- Sprite symbols are `viewBox 0 0 24 24`, `stroke-width 1.8`, round caps/joins, `currentColor`. `i-dot` is a filled disc.
- At 12–13 px the 1.8 stroke renders ≈ 1 px. Detail inside circles (check, ×, i) is sized to stay legible there; do not add finer detail.
- `i-lint` and `i-warn` intentionally share one triangle drawing (one is a tab, the other a status; they never sit side by side).
- Glyph colour comes from CSS (`--fg`, `--dim`, `--ok`, `--warn`, `--bad`, `--accent`) — never hard-code colour in the sprite.
- Preview note: browsers block external `<use href="…glyphs.svg#id">` from `file://` pages; view `reference/brand-preview.html` over `http://` (e.g. `python3 -m http.server`) or through `spool-dashboard`.
