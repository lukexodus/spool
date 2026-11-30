# Brand & Icon Asset Roadmap — spool (forward-looking spec for design tasks)

> Companion to `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (which shipped the
> current dashboard brand). This doc inventories the **icons/graphics future
> features will need**, so they can be generated in batches by the design agent
> *before* the code lands. Base style = the delivered DASH-002 brand
> (spool-of-thread mark, amber accent `#e0a458` dark / `#b45309` light,
> dark+light variant pairs, `currentColor` glyphs, SVG-only, no scripts/fonts).

**Where assets live**

| Dir | Purpose |
| :--- | :--- |
| `src/spool/web/assets/brand/` | Brand only (mark, wordmark, favicon, app icons, og). **Frozen contract** — pinned by `tests/test_dashboard.py`. |
| `src/spool/web/assets/icons/` | Feature/tool glyph sprites + illustrations. New home; `dashboard.py` already serves any file under `web/`. |
| `omarchy/local.anki/` | Bar-widget icon(s) used by `BarWidget.qml` (`Image { source: … }`). |
| `docs/specs/diagrams/` | Inline SVG diagrams for guides/specs (sync flow, architecture). |

---

## Pack A — tool/feature glyph sprite (`assets/icons/tools.svg`)

One sprite, same contract as `brand/glyphs.svg`: `<symbol id="t-…" viewBox="0 0 24 24">`,
`fill="none" stroke="currentColor" stroke-width="1.8"` round caps/joins, designed to
read at **13 px**. Referenced as `<use href="/assets/icons/tools.svg#t-capture">`.
Extend by **adding** ids — never rename/remove (tests pin the brand sprite; keep
the same discipline here).

| id | depicts | used by (surface) | roadmap |
| :--- | :--- | :--- | :--- |
| `t-capture` | camera/aperture | hub, dashboard future "Capture" tab | existing `spool-capture` |
| `t-triage` | checklist with check | hub, dashboard "Drafts" actions | existing `spool-triage` |
| `t-sync` | two opposing arrows (bidirectional) | dashboard Sync/Pull panel, hub | FUT-007/015 (done — may surface in UI) |
| `t-conflict` | split arrows / ⚡ collision | pull conflict picker UI | FUT-015 |
| `t-merge` | two decks merging into one | deck-merge panel | FUT-012 |
| `t-loom` | shuttle/spark (loom family nod) | loom-hook status, dashboard | FUT-001 |
| `t-yomitan` | browser window with plus | yomitan shim indicator | FUT-013 |
| `t-shadow` | mic + waveform | shadow mode | `spool-shadow` |
| `t-bridge` | two nodes joined by a link | bridge card badge | `spool-bridge` |
| `t-occlusion` | picture frame with masked rect | image-occlusion preview/tab | FUT-002 |
| `t-mcp` | plug / socket | MCP status in doctor view | FUT-014 |
| `t-review` | card with check | review view (web companion of `spool-review`) | FUT-011 |
| `t-audio` | speaker + waves | audio-enabled cards (Kokoro/HyperTTS) | FUT-004 |
| `t-globe` | globe | Languages tier badge | tiers |
| `t-book` | open book | Scriptures/Polymath tiers, vault | tiers |
| `t-wrench` | wrench (alt doctor) | doctor tab alt | — |
| `t-code` | `</>` | Tech tier badge | tiers |
| `t-bell` | bell | nudge/alert badge | FUT-010 |
| `t-calendar` | calendar page | forecast/due views | FUT-006 |
| `t-search` | magnifier | dashboard filter box | dashboard |
| `t-refresh` | circular arrow | refresh button | dashboard |
| `t-external` | arrow out of box | Obsidian backlinks | sync_md |
| `t-hub` | 3×3 grid / command palette | hub launcher | `spool-hub` |
| `t-gear` | gear | settings | — |
| `t-plus` / `t-trash` / `t-edit` | plus / bin / pencil | generic CRUD affordances (read-only UI may show them disabled) | — |

## Pack B — Omarchy bar widget (`omarchy/local.anki/`)

QML `Image` sources, so **file-based SVGs** (no `<use>` indirection):

| file | size/viewBox | states |
| :--- | :--- | :--- |
| `icon.svg` | 24×24 | default (mark simplified for 16–24 px — reuse favicon cut) |
| `icon-alert.svg` | 24×24 | ⚠ leech/retention-alert state (accent or `--bad` dot) |
| `icon-offline.svg` | 24×24 | AnkiConnect unreachable (dim) |

Light/dark: ship `-dark`/`-light` pairs like the brand, selected in QML via
`Colors`/theme if the widget gains theming; today the bar is dark-only.

## Pack C — per-app icons (loom convention: one icon per app)

Following loom's `public/brand/<app>-icon-{dark,light}.svg` pattern, for when
each spool surface gets its own launcher/notification identity:

| file | app | base |
| :--- | :--- | :--- |
| `app-icon-dashboard-{dark,light}.svg` | `spool-dashboard` | spool mark on canvas tile (reuse `brand/icon-*`, new badge "web"?) |
| `app-icon-tui-{dark,light}.svg` | `spool-tui` | mark + terminal frame corner |
| `app-icon-review-{dark,light}.svg` | `spool-review` | mark + card/check |
| `app-icon-hub-{dark,light}.svg` | `spool-hub` | mark + grid |

512×512 (+ apple-touch 180/192), canvas tile + 1 px line edge, as `brand/icon-*`.

## Pack D — dashboard empty-state & status illustrations (`assets/icons/empty-*.svg`)

Canvas-coloured, mark-derived, ~240×160, dark+light pairs:

- `empty-drafts.svg` (clean inbox: spool with no thread out)
- `empty-leeches.svg` (droplet with check)
- `offline.svg` (unplugged spool / dim mark) for `source != ankiconnect`
- `error.svg` (band snapped) for section-level `error` keys

## Pack E — doc diagrams (`docs/specs/diagrams/`, referenced from USER-GUIDE)

Palette-token SVGs (canvas/surface/line/fg/accent only), dark+light:

- `sync-flow.svg` — `.cards.md` ⇄ AnkiConnect ⇄ Anki, with `anki-hash`/`anki-mod` labels and the human approval gate highlighted (constitution §1) — for USER-GUIDE "how it works"
- `architecture.svg` — `src/spool/core/` gateway fan-in diagram for `phase4-core-architecture.md`
- `dashboard-dataflow.svg` — `dash_data.collect_dashboard` → `/api/data` → web + TUI

## Pack F — notification icons (only if desktop notifications are added)

`notify-*.svg` at 48×48: `notify-due.svg`, `notify-leech.svg`, `notify-sync.svg` — mark + small badge glyph from Pack A.

---

## Rules for every pack (inherited from DASH-002 brief)

1. SVG 1.1 only; no scripts, external hrefs, rasters, `<text>` in icons; `xmlns` required.
2. Glyphs/illustrations: `currentColor` or palette hexes only (table in `brand-notes.md`); never loom's vermilion.
3. `role="img"` + `<title>`/`aria-label` on standalone files; `style="display:none"` on sprites.
4. dark variants read on `#14110f`, light on `#f3eee4`; tiles get canvas fill + 1 px `--line` edge.
5. Minify before committing (strip comments/C2PA ns, round coords to 3 dp) — DASH-002 art went 74 KB → 12 KB that way.
6. Budget: each sprite ≤ 8 KB minified; whole `assets/` tree ≤ 60 KB.
7. Tests: extend `tests/test_dashboard.py` `WebAssetTests` — new sprite ids referenced by any `.js`/`.html` must exist in the sprite; remote-URL scan already covers new files automatically (skip only `.md`).

## Delivery workflow (for the design agent)

1. Read `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (style rules) + this spec.
2. Reference material: loom `apps/dashboard/web/public/brand/*.svg`, `app.css`, TUI `theme.py` — same as DASH-002 bundle (`./scripts/design-bundle.sh` now includes this file as `prompt/FUTURE-ASSETS-SPEC.md`).
3. Deliver only files under the target dirs above, same names, minified.
4. Operator runs `python3 -m unittest discover -s tests` + `spool-dashboard` + `spool-tui --print` and eyeballs `reference/brand-preview.html` (regenerate bundle to preview).

## Priority mapping

- **P1 (do with next dashboard feature work):** Pack A core set (`t-sync`, `t-conflict`, `t-merge`, `t-review`, `t-occlusion`, `t-bell`, `t-search`, `t-refresh`, `t-external`), Pack D empty-states.
- **P2 (when the surface exists):** Pack B widget icons, Pack C per-app icons, Pack E diagrams.
- **P3 (only if the feature ships):** Pack F notifications.
