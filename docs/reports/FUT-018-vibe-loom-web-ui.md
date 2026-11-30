# FUT-018 — Loom-family web dashboard (spool data, loom DNA)

- **Task:** FUT-018 (operator request, 2026-11-30) · **Agent:** vibe
- **Branch/worktree:** `task/FUT-018` @ `../spool-FUT-018` (from master `78d0219`)
- **Status:** `done` — `docs/tasks/status.md` row FUT-018; decision **[D-22]**; patch `patch/FUT-018-vibe-loom-web-ui.patch`

## Executive Summary

The web dashboard was rebuilt to share loom's UI language while keeping spool's read-only,
telemetry-first flow: an icon **rail** with live badges replaces the top tabs, a **top bar**
carries the mark, source status pill, 7/30/90-day window, refresh and a persisted
auto/dark/light theme toggle; page heads use an editorial serif; content sits in 16px-radius
**cards**. Spool-specific data gets a spool-specific language (the part loom doesn't have):
the **tier ladder** (retention vs target with tick marks and per-tier below-target counts)
and the 120-dot **deck-map wafer** (✓ on target / ⚠ below / dashed no-reviews), plus
`█░`-style bars with target ticks and a dependency-free SVG **sparkline** for workload.
Deliberately **not** borrowed: search/`Ctrl+K`, provider strips, pill-checkboxes/sliders and
any primary "launch" CTA — spool has no write flow, so those would be fake affordances
(violating the constitution's human-gate stance). Zero dependencies, static assets only;
`/api/data` shape untouched. **134/134 tests OK**, verified visually in light and dark via
headless Chromium across all seven views.

## Implementation details

- **`index.html`** (15 → 42 lines): `#topbar` (logo picture, `#src` status pill + label,
  `#days` segmented window, `#refresh`, `#theme`, `#fresh` chip), `#rail` aside, `#pagehead`
  (glyph, serif `h1`, subtitle, `read-only` chip), `#degraded`, `#view`, `#err`.
- **`styles.css`** (32 → 143 lines): DASH-002 tokens unchanged; adds spacing/radii scale
  (`--r-lg:16px`), grid shell (`72px rail | main`, topbar row), sticky top bar, rail active
  state + badge pills, `card`/`kpi` surfaces, `seg` segmented controls, `bar` with target
  `tick`, `wafer` dots (ok/warn/dashed), `.note` callouts, empty states, error toast,
  responsive collapse (rail → horizontal strip < 900px), `prefers-color-scheme` themes and
  explicit `html[data-theme=dark|light]` overrides.
- **`app.js`** (38 → 321 lines): `TABS` metadata (glyph + subtitle), `renderRail` with live
  badges (drafts, leeches, doctor FAIL, lint errors), `renderChrome` (source pill →
  green/amber/red, degraded banner, freshness), `tierLadder` (canonical tier order, avg
  retention vs target, below-target counts), `wafer` (top-120 decks, honest "N of M
  (top by reviews)" label), `sparkline` (SVG polyline), `bar` with target tick, segmented
  filters for Decks tier and Doctor issues-only, hash routing (`setTab` →
  `history.replaceState`, `/ #decks` deep links), theme cycle persisted to
  `localStorage`, single poll timer (REV-002 behaviour kept), keyboard `1–7`/`r`, `esc()`
  on every dynamic field, degradation chips per section.
- **Tests:** `test_loom_shell_structure` (new) pins the shell ids (`topbar`, `rail`,
  `pagehead`, `view`, `err`), the `read-only` contract, the CSS system (`#rail`, `.seg`,
  `.card`, `.kpi`, `.ladder`, `.wafer`, `--r-lg`, the 900px breakpoint), and the JS
  behaviours (`setTab`, `renderRail`, `tierLadder`, `wafer`, `sparkline`, `location.hash`,
  `localStorage`). Existing contracts untouched and green: pinned glyph ids,
  payload keys (`deck_retention_total`, `retention_alerts`, `unsynced_approved`,
  `again_rate`, `est_minutes`, `note_id`, `check_id`, `severity`), constitution copy
  (Law 5, `spool-leech-doctor`, `spool-triage`), remote-URL/`<script>`/event-handler scans,
  traversal/MIME/cache tests.
- **Docs:** README §9 dashboard row, USER-GUIDE §4.5 web-UI paragraph, status.md FUT-018,
  high-level-tasks.md FUT-018, decision-log **[D-22]** (renumbered from D-21 at merge).

## Verification & test evidence

- `python3 -m unittest discover -s tests` on `task/FUT-018`: **Ran 134 tests — OK**
  (133 + the new structure test); `tests.test_dashboard` 15/15.
- Headless-Chromium screenshots (real AnkiConnect data, 1440px): overview light **and**
  dark, decks (tier filter), leeches (Law-5 note), doctor (glyph table, issues filter) —
  all render the shell and data correctly; the first pass caught and fixed a sticky-header
  offset, a stray "—" tier row, an over-broad deck-map label and uncolored lint KPIs.
- Live server: `spool-dashboard` serves the new `index.html`/`styles.css`/`app.js`;
  `/api/data` unchanged; no console errors observed in the headless runs.
- Round 2 (below) re-verified layout with a headless probe at 1920/1440/1280/1024/820/640px
  and poll behaviour with a stubbed `fetch`.

## Round 2 — viewport containment + quiet polling (operator report, same session)

**Symptom (operator, live :8098):** `/?days=30#overview`, `#leeches` and `#doctor` scrolled
horizontally — KPI cards, the tier-ladder meta column, the leech `preview`, doctor `detail`
and lint `message` columns ran past the right edge and the footer showed a horizontal
scrollbar — and a red toast read `fetch failed: TypeError: NetworkError when attempting to
fetch resource.` on pages that already had data.

**Root causes (measured with a headless layout probe, not guessed):**

1. `body` used `grid-template-columns:72px 1fr`. A `1fr` track's automatic minimum is its
   content's min-content width, so one wide child widened the whole page instead of
   scrolling inside its card.
2. `main` had `width:100%` but `min-width:auto`, so it grew to its own min-content width
   (974px at a 1024px viewport, 954px at 820px) and carried the top bar and rail with it.
3. Free-text cells (`preview`, `detail`, `message`) were `white-space:nowrap`; the leech
   table's min-content width measured 2161px.
4. `.lrow` pinned its meta column to `90px` while `100.0% / 82.0% · ⚠3` needs ~120px, so the
   text painted outside the card at every width.
5. Every failed poll printed the raw exception, so a single dropped request (reload, server
   closing a keep-alive socket) was enough to raise a toast that stayed until the next
   success.

**Fix:**

- `styles.css`: track → `minmax(0,1fr)`; `main`, `.card`, `.kpi` and `.tbl-wrap` get
  `min-width:0` (`max-width:100%` on the wrapper) so wide tables scroll inside their card
  instead of the page; `.lrow` meta → `minmax(78px,auto)` + `nowrap`; `.pagehead` wraps;
  `.legend`/`.card-h` wrap; `#err` is capped to `100vw - 32px`.
- New wrapping classes: `td.preview` (2-line clamp), `td.detail` (mono), `td.msg`; numbers
  and deck paths stay on one line.
- `app.js`: `tidy()` decodes the entity references Anki leaves in field text (`&nbsp;`
  → space, whitespace collapsed) before escaping, so previews no longer read
  `way;&nbsp; O…`; the doctor card header moved off inline styles to `.card-h`.
- `app.js` polling: superseded requests are aborted with `AbortController` (silent), an 8s
  cutoff stops a wedged server from stalling the loop, a failure retries at 5s, hidden tabs
  stop polling and catch up on `visibilitychange`, and the banner only appears after **two
  consecutive** real failures (`connection lost — retrying…`); a raw `TypeError` is never
  shown.
- `tests/test_dashboard.py`: `test_loom_shell_structure` now also pins the width discipline
  (`grid-template-columns:72px minmax(0,1fr)`, `td.preview`/`td.detail`/`td.msg`,
  `min-width:0`), the abort-based polling (`AbortController`, `connection lost`) and the
  absence of the old `"fetch failed: "` string.

**Verification (headless Chromium, real `/api/data` payload, page `scrollWidth` vs viewport):**

| viewport | before | after |
| :--- | :--- | :--- |
| 1920 | ok (leeches table 2161 inside a 1190px wrapper) | ok |
| 1440 | ok | ok |
| 1280 | **1352** (leeches) | 1280 |
| 1024 | **1046** (overview, doctor), **1352** (leeches) | 1024 |
| 820 | **954** (overview, doctor), **1280** (leeches), **826** (lint) | 820 |
| 640 | **954** (overview, doctor), **1280** (leeches), **826** (lint), **751** (decks) | 640 |

No view overflows at any tested width now; the only remaining horizontal scrolling is
intentional and inside `.tbl-wrap` cards below ~700px (e.g. the decks table at 640px).
Poll behaviour was checked by stubbing `fetch`: one transient failure → banner stays hidden
and the next poll recovers; repeated failures → banner appears on the second failure with
the human message, never the exception text.

## Round 3 — loading skeleton (operator request: "implement a loading ui or a skeleton, since when loading the content is empty")

**Symptom:** before the first `/api/data` answer the page head rendered but `#view` stayed
empty, the source pill read `none · ?` with a red dot (as if the data channel were dead) and
the freshness chip showed `–`. Nothing told the reader whether the page was loading or broken.

**Change (web assets only, still zero dependencies):**

- `styles.css`: `.sk` shimmer primitive (a `background-image` sweep over `--panel2`, 1.5s
  `@keyframes sk-shimmer`), `.sk-row` grid rows, `.sk-ladder` variant, `.sk-kpi` stacking,
  `#view[aria-busy="true"]` cursor and `#view.is-stale` dimming; every animation is disabled
  under `prefers-reduced-motion: reduce`.
- `app.js`: `renderSkeleton()` builds a view-shaped placeholder for each of the seven views
  (overview: 7 KPI blocks + ladder rows + dashed deck-map dots + forecast/top-deck rows;
  decks: segmented control + 10 rows; forecast: sparkline block + 6 rows; leeches, drafts,
  doctor, lint: their own column shapes). `render()` paints that skeleton whenever `data` is
  null and sets `aria-busy`; `render()` also runs once at startup so the first paint is
  never empty. `renderChrome()` keeps the source pill at `connecting…` with a neutral dot
  until a payload names the source, `tickFresh()` says `connecting…` before the first
  success, and `setPending()` dims the last good content (`is-stale`) with an `updating…`
  chip for user-triggered refetches (day window, refresh button, `r`).
- `tests/test_dashboard.py`: pins `renderSkeleton`, `aria-busy`, `@keyframes sk-shimmer` and
  the reduced-motion fallback.

**Verification:**

- Stalled API (fetch never resolves): skeleton on all seven views at 1280px and 640px with
  `scrollWidth == clientWidth` (no overflow) and `aria-busy="true"`.
- 1.2s-delayed API, real payload: `300ms` → 90 `.sk` blocks, chip and pill `connecting…`;
  `2000ms` → data, `updated 1s ago`, `ankiconnect · fsrs`, zero skeleton blocks; after a `7d`
  click → content kept but dimmed with `updating…`; `3800ms` → settled, `updated 0s ago`.
- Screenshots: `artifacts/fut-018-shots/skeleton-{overview,decks,doctor}.png`.

## Round 4 — light-mode lockup contrast (operator report, with screenshot)

**Symptom:** with the page toggled to **light** the wordmark rendered in the dark-canvas ink
(`#e8e2d9`) on the cream canvas (`#f3eee4`) — a contrast ratio of about 1.05:1, i.e. invisible.

**Root cause:** the top bar used `<picture><source media="(prefers-color-scheme: light)">`,
which only follows the *OS* preference. The dashboard's own `auto → dark → light` toggle
writes `html[data-theme=…]`, which a `<source media>` cannot see — so "OS dark + page light"
painted `logo-dark.svg` (light ink) on the light canvas. Both artwork files were correct;
the switcher was the bug.

**Fix:** `index.html` now ships both lockups inside `#topbar .logo-set` and `styles.css`
decides which one is painted — `prefers-color-scheme` for the `auto` theme, plus
`html[data-theme="dark"|"light"]` rules that override it for the in-page toggle.
`brand-notes.md` records why both layers are required (and warns off `<picture>` for this).
`test_loom_shell_structure` pins the two `data-theme` rules and asserts the `<picture>` form
is gone.

**Verification (headless, computed styles):**

| OS preference | page theme | painted |
| :--- | :--- | :--- |
| dark | light (**the bug**) | `logo-light.svg` (dark ink) |
| light | auto | `logo-light.svg` |
| light | dark | `logo-dark.svg` (light ink) |

Screenshots: `artifacts/fut-018-shots/logo-light-forced.png` (OS dark + page light),
`artifacts/fut-018-shots/logo-dark-forced.png`.

## Git diff (verbatim `git diff` of the tracked changes)

```diff
diff --git c/README.md i/README.md
index 1658c18..78b7b7d 100644
--- c/README.md
+++ i/README.md
@@ -236,7 +236,7 @@ lists all commands). See [cli.py](file:///home/lukexodus/projects/spool/src/spoo
 | `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
 | `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
 | `spool-due` | [due.py](file:///home/lukexodus/projects/spool/src/spool/due.py) | Core-based due count (`--json`); canonical replacement for the legacy `~/.local/bin/anki-due` bash script — deliberately **no** `anki-due` alias so the installer never clobbers the legacy file |
-| `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep loom-style): static frontend in [`src/spool/web/`](file:///home/lukexodus/projects/spool/src/spool/web/) (brand art in `web/assets/brand/`), JSON API `/api/data` — overview KPIs, per-deck retention vs tier targets, forecast, leeches, drafts, doctor, lint |
+| `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep): **loom-family shell** (FUT-018) — icon rail with live badges, top bar with source pill / 7-30-90 day window / theme toggle, serif page heads, cards, tier ladder + deck-map wafer, segmented filters, deep-linked views (`/#decks`); static frontend in [`src/spool/web/`](file:///home/lukexodus/projects/spool/src/spool/web/), JSON API `/api/data`, view-shaped loading skeleton on first paint; read-only |
 | `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
 
 ### Dashboards: web & terminal (live telemetry, read-only)
diff --git c/docs/decisions/decision-log.md i/docs/decisions/decision-log.md
index b06c693..6a0de3c 100644
--- c/docs/decisions/decision-log.md
+++ i/docs/decisions/decision-log.md
@@ -183,3 +183,18 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** the operator wants one memorable entrypoint (`spool ...`) like loom's `loom weave run` UX, without forking behavior into two parsers — dispatching to the same `main()` guarantees the umbrella can never drift from the binaries. `hub` (fzf palette) and `mcp` (stdio) take no argv and are dispatched without args.
 - **Affects:** `src/spool/cli.py` (new), `pyproject.toml`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_packaging.py`, `README.md`, `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
 - **Note for APC:** ID D-18 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-22]** The web dashboard adopts loom's UI characteristics as a *shell*, while keeping spool's read-only telemetry flow.
+- **Date / Session:** 2026-11-30 (task FUT-018, operator request: "make spool dashboard similar/consistent with some characteristics of loom dashboard, considering spool's unique data/flow")
+- **Decision:** `src/spool/web/{index.html,styles.css,app.js}` rewritten (~600 lines total, still zero-dependency static assets served by the stdlib server) around a loom-family shell: left **icon rail** with the 7 section glyphs + live count badges (drafts, leeches, doctor FAIL, lint errors); **top bar** (spool mark, source status pill `ankic·connect`→green / `sqlite-ro`→amber / none→red, 7/30/90-day segmented window driving `?days=`, refresh, theme toggle auto→dark→light persisted in `localStorage`); **serif page heads** with subtitles; **cards** (16px radius, 1px warm borders, layered surfaces); **tier ladder** (retention avg vs target with tick marks, per-tier below-target counts) and a 120-dot **deck-map wafer** (✓ on target / ⚠ below / dashed no-reviews) built from spool's unique retention-vs-target data; `█░`-style bars with target ticks; a forecast **sparkline** (hand-rolled SVG, no deps); segmented **tier filter** (Decks) and **all/issues-only filter** (Doctor); **deep-linked views** (`/#decks`…, `1`–`7` keys kept); `updated Ns ago` freshness chip and a **degraded** banner. Deliberately **not** adopted from loom (spool has no matching flow): search/`Ctrl+K` and provider strips (no corpus/providers), pill-checkboxes and sliders (no write inputs), and any primary "launch" CTA — the dashboard stays strictly read-only per LEARNING-CONSTITUTION §1; action hints remain copyable CLI chips (`spool-triage`, `spool-sync-md`, `spool-leech-doctor`). Both `prefers-color-scheme` themes kept; palette unchanged (DASH-002 tokens).
+- **Reasoning:** loom and spool are cousins, so the shell grammar (rail/topbar/cards/serif heads) transfers cleanly, while spool's data is telemetry (retention vs targets, workload, health) rather than launch/config — so the *content* language (tier ladder, deck wafer, target ticks) is spool-specific. Fidelity was verified by headless-Chromium screenshots in light and dark, all seven views.
+- **Follow-up (same task, round 2):** width discipline is part of this decision - the shell's
+  main grid track is `minmax(0,1fr)` with `min-width:0` on `main`/`.card`/`.kpi`/`.tbl-wrap`, long
+  free-text columns wrap (`td.preview` 2-line clamp, `td.detail`, `td.msg`) instead of forcing
+  `white-space:nowrap` page-wide, polling aborts superseded requests (`AbortController`) so a dropped poll
+  never surfaces a raw fetch exception (banner only after two consecutive failures), and the first paint is a
+  view-shaped skeleton (never an empty page) with `aria-busy` and a reduced-motion fallback.
+- **Affects:** `src/spool/web/index.html`, `styles.css`, `app.js`, `tests/test_dashboard.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
+- **Note for APC:** recorded as D-21 on the task branch; renumbered to D-22 at merge because FUT-017 (merged first) took D-21 for the TUI decision.
diff --git c/docs/guide/USER-GUIDE.md i/docs/guide/USER-GUIDE.md
index 57429cf..c2dc2af 100644
--- c/docs/guide/USER-GUIDE.md
+++ i/docs/guide/USER-GUIDE.md
@@ -180,7 +180,7 @@ spool-tui                                # curses dashboard        (alias: anki-
 spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ```
 
-**Web UI** — tabs `1..7` / click: **Overview** (KPIs: due, new, cards, drafts, leeches, doctor fail, lint err/warn; top-12 retention vs tier target; doctor; forecast), **Decks**, **Forecast** (7-day workload), **Leeches**, **Drafts**, **Doctor**, **Lint**. The page polls `/api/data` every 10 s (plus `?days=N`), shows a source/scheduler badge (`ankiconnect`/`sqlite-ro`, `fsrs`), and each section degrades independently with an error chip when Anki is closed. Routes: `/` (static UI from `src/spool/web/`), `/api/data`, `/api/health`, `/favicon.ico`. Serving is path-traversal-guarded; if `web/` is missing the server falls back to a tiny inline page that still serves the JSON API.
+**Web UI** — loom-family shell (FUT-018), read-only: a left **icon rail** with the seven views and live badges (drafts, leeches, doctor FAIL, lint errors), a **top bar** with the spool mark, a source pill (`● ankiconnect` green / `● sqlite-ro` amber when Anki is closed), a 7/30/90-day window (drives `?days=`), refresh (`r`) and a theme toggle (auto → dark → light, persisted). Views: **Overview** (KPI row, tier ladder with target ticks, deck-map wafer, workload sparkline, top decks, doctor), **Decks** (tier filter segmented control, retention bars with target ticks, `⚠` below / `✓` on target), **Forecast**, **Leeches** (Law-5 repair note), **Drafts** (human-gate note), **Doctor** (all / issues-only filter), **Lint**. Views are deep-linkable (`/#decks`, `/#doctor`) and keyboard-switchable (`1`–`7`). First paint is a **view-shaped skeleton** (KPI blocks, ladder rows, dashed deck-map dots, table rows) rather than an empty page, and the source pill / freshness chip read `connecting…` until the first payload lands. The page then polls `/api/data` every 10 s with an `updated Ns ago` chip; a manual refresh (`r`) or a day-window change keeps the last numbers on screen and dims them while the request is in flight (`updating…` chip). Each section degrades independently with an error chip, plus a `degraded` banner when any section fails. Routes: `/` (static UI from `src/spool/web/`), `/api/data`, `/api/health`, `/favicon.ico`. Serving is path-traversal-guarded; if `web/` is missing the server falls back to a tiny inline page that still serves the JSON API.
 
 **TUI** — keys `1`–`7` switch views, `Tab` cycles, `r` refresh, `j`/`k` or ↑/↓ scroll, `q` quit; `--print [--screen VIEW]` renders one frame without a TTY (used by tests and scripts). Views mirror the web tabs.
 
diff --git c/docs/tasks/high-level-tasks.md i/docs/tasks/high-level-tasks.md
index fa45698..3b299cd 100644
--- c/docs/tasks/high-level-tasks.md
+++ i/docs/tasks/high-level-tasks.md
@@ -32,3 +32,4 @@ This document logs **completed architecture** and **future feature ideas / integ
 | `FUT-014` | **MCP Write Tools** | Expose capture / triage / leech-doctor as write tools through `anki-mcp` so agents can draft cards directly (human-gated). |
 | `FUT-015` | **Sync Conflict Resolution** | `anki-pull --on-conflict skip|pull|push` + `--interactive` fzf picker for cards changed on both sides. |
 | `FUT-016` | **Unified `spool` umbrella CLI** | Loom-style `spool <command> [args...]` (`spool tui`, `spool dashboard`, …) dispatching to the existing per-tool `main()`s, alongside the `spool-*`/`anki-*` binaries — stdlib-only, no new deps. |
+| `FUT-018` | **Loom-family web dashboard** | Redesign `src/spool/web/` with loom's UI characteristics (icon rail, top bar, cards, tier ladder, deck wafer, segmented filters, deep links) while keeping spool's read-only, telemetry-first flow and zero-dep constraint. |
diff --git c/docs/tasks/status.md i/docs/tasks/status.md
index f5c88b8..2fb0303 100644
--- c/docs/tasks/status.md
+++ i/docs/tasks/status.md
@@ -80,6 +80,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | REV-006 | Apply neon round-6 review (unsuspend-on-approve + status in hash, mid-file crash flush, summrize/capture directive-injection strips, pull rebuild/robustness, leech whole-tag, shadow -l/rc, gateway substring + due_note_rows, hub --help, bulk-approve confirmation) | `done` | 128/128 tests OK after master merge; decision **D-18**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-006-vibe-neon-round6-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 | FUT-016 | Unified umbrella CLI: `spool <command> [args...]` (loom-style), e.g. `spool tui`, `spool dashboard`, `spool stats --json` | `done` | `src/spool/cli.py` dispatches to the same module `main()` as every `spool-*`/`anki-*` binary (identical flags/exit codes; `spool <cmd> --help` passes through); registered in `pyproject.toml` (`spool = "spool.cli:main"`), `install-bin.sh` (`cli.py:spool`, symlink-only, never clobbers), `apc-bundle.sh` PROFILE_DEV; packaging guards + 4 new `UmbrellaCliTests`; decision **D-19** (renumbered from D-18 at merge — REV-006 took D-18); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-016-vibe-umbrella-cli.md) |
+| FUT-018 | Loom-family redesign of the web dashboard (rail, top bar, cards, tier ladder + deck wafer, segmented filters, deep links, theme toggle) — spool data, loom DNA | `done` | `src/spool/web/{index.html,styles.css,app.js}` rewritten (zero-dep, ~600 lines): icon rail with live badges, top bar (source pill, 7/30/90d window, refresh, auto/dark/light theme), serif page heads, boxed cards, tier ladder + 120-dot deck wafer, `█░`-style bars with target ticks, sparklines, segmented tier/doctor filters, `/#view` deep links, `updated Ns ago` freshness, degraded banner; read-only (no write affordances); +1 `test_loom_shell_structure`; 134/134 tests OK; screenshot-verified light+dark in headless Chromium; round 4: theme-aware lockup (both logos shipped, CSS picks by prefers-color-scheme and html[data-theme]) so light mode is readable; round 3: loading skeleton per view on first paint (`aria-busy`, reduced-motion aware), `connecting…`/`updating…` states, stale-dim refresh instead of blanking; round 2 (operator report): viewport containment (minmax(0,1fr) track, wrapping leech/doctor/lint columns, ladder meta no longer clipped) + quiet polling (AbortController, banner only after 2 consecutive failures); decision **D-22**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-018-vibe-loom-web-ui.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git c/src/spool/web/app.js i/src/spool/web/app.js
index 07f97b3..85bb59e 100644
--- c/src/spool/web/app.js
+++ i/src/spool/web/app.js
@@ -1,38 +1,378 @@
-const TABS=[["overview","Overview","i-overview"],["decks","Decks","i-decks"],["forecast","Forecast","i-forecast"],["leeches","Leeches","i-leeches"],["drafts","Drafts","i-drafts"],["doctor","Doctor","i-doctor"],["lint","Lint","i-lint"]];
-let data=null,tab="overview",lastOk=null;
-const $=id=>document.getElementById(id);
-function esc(s){return String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
-function pct(x){return x==null?"-":(x*100).toFixed(1)+"%"}
-function glyph(id){return `<svg class="gi" aria-hidden="true"><use href="/assets/brand/glyphs.svg#${esc(id)}"/></svg>`}
-// REV-001: per-section degradation chip — dash_data emits {error: "…"} on section failure
-function errChip(sec,name){return sec&&sec.error?`<p class="error">${esc(name)}: ${esc(sec.error)}</p>`:""}
-function renderTabs(){const n=$("tabs");n.innerHTML="";for(const[id,label,icon]of TABS){const b=document.createElement("button");b.innerHTML=glyph(icon)+esc(label);b.className=id===tab?"on":"";b.onclick=()=>{tab=id;renderTabs();render()};n.appendChild(b)}}
-function kpi(k,v){return `<div class="kpi"><div class="v">${v}</div><div class="k">${k}</div></div>`}
-function render(){
- if(!data)return;const v=$("view");const d=data;
- $("src").textContent=`source: ${d.source??"?"} · scheduler: ${d.scheduler??"?"}`;
- $("ts").textContent=new Date((d.generated_at??0)*1000).toLocaleTimeString()+(lastOk?` · ok ${lastOk}`:"");
- if(tab==="overview"){
-  const n=d.nudge||{},s=d.stats||{},dr=d.drafts||{},dc=(d.doctor&&d.doctor.counts)||{},li=(d.lint&&d.lint.counts)||{};
-  v.innerHTML=errChip(d.nudge,"nudge")+errChip(d.stats,"stats")+errChip(d.drafts,"drafts")+errChip(d.doctor,"doctor")+errChip(d.lint,"lint")
-   +`<div class="kpis">`+kpi("due now",n.due??"-")+kpi("new",s.new_now??"-")+kpi("cards",s.total_cards??"-")+kpi("drafts",dr.drafts??0)+kpi("leeches",(n.leeches||[]).length)+kpi("doctor fail",dc.fail??0)+kpi("lint err/warn",(li.error??0)+"/"+(li.warn??0))+`</div>`
-   +`<h2>retention vs tier target (top decks by reviews)</h2>`+deckTable((s.deck_retention||[]).slice(0,12))
-   +`<h2>doctor</h2>`+doctorTable(d.doctor)
-   +`<h2>forecast</h2>`+forecastTable(s.forecast||[]);
- }else if(tab==="decks"){const s=d.stats||{};const rows=s.deck_retention||[];const tot=s.deck_retention_total;const note=tot!=null&&tot>rows.length?`showing ${rows.length} of ${tot}`:`all ${rows.length}`;v.innerHTML=errChip(d.stats,"stats")+`<h2>decks (${note})</h2>`+deckTable(rows)}
- else if(tab==="forecast"){v.innerHTML=errChip(d.stats,"stats")+`<h2>workload forecast</h2>`+forecastTable((d.stats||{}).forecast||[])}
- else if(tab==="leeches"){const n=d.nudge||{};const l=n.leeches||[];v.innerHTML=errChip(d.nudge,"nudge")+`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5) — diagnose &amp; repair (split · re-cue · contrast card · dual-coding · delete) via spool-leech-doctor</p><h2>retention alerts</h2>`+alertsTable(n.retention_alerts||[])}
- else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=errChip(d.drafts,"drafts")+`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(String(x.file??"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via spool-triage · sync via spool-sync-md (human approval gate)</p>`}
- else if(tab==="doctor"){v.innerHTML=errChip(d.doctor,"doctor")+`<h2>health checks</h2>`+doctorTable(d.doctor)}
- else if(tab==="lint"){const li=d.lint||{};const c=li.counts||{};v.innerHTML=errChip(d.lint,"lint")+`<h2>lint: ${c.error??0} errors · ${c.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${esc(x.severity)}">${esc(String(x.severity??"").toUpperCase())}</td><td>${esc(x.rule)}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
+// spool dashboard — vanilla ES module, zero deps. Loom-family shell, spool data.
+const TABS = [
+  ["overview", "Overview", "i-overview", "Everything at a glance — due, retention vs tier targets, health"],
+  ["decks", "Decks", "i-decks", "True retention per deck against its FSRS tier target"],
+  ["forecast", "Forecast", "i-forecast", "Upcoming review workload — reviews, new cards, estimated minutes"],
+  ["leeches", "Leeches", "i-leeches", "Cards that keep failing — design bugs to repair, not learner failure"],
+  ["drafts", "Drafts", "i-drafts", "Draft backlog waiting for the human approval gate"],
+  ["doctor", "Doctor", "i-doctor", "Stack health — AnkiConnect, DB, FSRS, addons, tiers, MCP…"],
+  ["lint", "Lint", "i-lint", "Card quality linter — LEARNING-CONSTITUTION rules L1–L8"],
+];
+let data = null, lastOkMs = null, pending = false, deckTier = "all", doctorIssues = false;
+// deep-linkable views: /#decks, /#doctor …
+let tab = TABS.some((t) => t[0] === location.hash.slice(1)) ? location.hash.slice(1) : "overview";
+const $ = (id) => document.getElementById(id);
+const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
+const pct = (x) => (x == null ? "-" : (x * 100).toFixed(1) + "%");
+const fmt = (n) => (n == null ? "-" : Number(n).toLocaleString());
+const glyph = (id) => `<svg class="gi" aria-hidden="true"><use href="/assets/brand/glyphs.svg#${esc(id)}"/></svg>`;
+const errChip = (sec, name) => (sec && sec.error ? `<p class="error">${esc(name)}: ${esc(sec.error)}</p>` : "");
+const note = (html) => `<div class="note">${html}</div>`;
+// Anki field text keeps entity references even once tags are stripped upstream, so
+// previews read "way;&nbsp;" — decode the few that occur, then collapse whitespace.
+const ENTS = { "&nbsp;": " ", "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&#039;": "'" };
+const tidy = (s) => String(s ?? "").replace(/&nbsp;|&amp;|&lt;|&gt;|&quot;|&#0?39;/gi, (m) => ENTS[m.toLowerCase()] ?? m).replace(/\s+/g, " ").trim();
+
+// ---------- theme: auto → dark → light (persisted) ----------
+const THEMES = ["auto", "dark", "light"];
+let theme = localStorage.getItem("spool-theme") || "auto";
+function applyTheme() {
+  if (theme === "auto") delete document.documentElement.dataset.theme;
+  else document.documentElement.dataset.theme = theme;
+  const b = $("theme");
+  if (b) { b.textContent = theme === "auto" ? "◐" : theme === "dark" ? "●" : "○"; b.title = `theme: ${theme} (click to cycle)`; }
 }
-function deckTable(rows){return `<table><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th></th><th class="num">again</th><th class="num">due</th></tr>`+rows.map(r=>{const diff=r.target_retention!=null&&r.reviews>=20?r.retention-r.target_retention:null;const cls=diff==null?"":diff<-0.05?"fail":diff>0.02?"ok":"";return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(r.tier??"")}</td><td class="num">${r.target_retention!=null?pct(r.target_retention):"-"}</td><td class="num">${r.reviews}</td><td class="num ${cls}">${r.reviews?pct(r.retention):"-"}</td><td><div class="bar"><i style="width:${r.reviews?Math.round(r.retention*100):0}%"></i></div></td><td class="num">${r.reviews?pct(r.again_rate):"-"}</td><td class="num">${r.due_now}</td></tr>`}).join("")+`</table>`}
-function forecastTable(fc){return `<table><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th></th></tr>`+fc.map(f=>{const mx=Math.max(...fc.map(x=>x.due_reviews+x.due_new),1);return `<tr><td>${f.day_offset===0?"today":"+"+f.day_offset+"d"}</td><td class="num">${f.due_reviews}</td><td class="num">${f.due_new}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round((f.due_reviews+f.due_new)/mx*100)}%"></i></div></td></tr>`}).join("")+`</table>`}
-function alertsTable(al){if(!al.length)return `<p class="muted">none — good</p>`;return `<table><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr>`+al.map(a=>`<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${a.reviews}</td></tr>`).join("")+`</table>`}
-function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${esc(r.status)}">${glyph("i-"+r.status)}${esc(String(r.status??"").toUpperCase())}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
-let timer=null;
-async function poll(){try{const q=new URLSearchParams(location.search);const days=q.get("days");const r=await fetch("/api/data"+(days?`?days=${encodeURIComponent(days)}`:""));if(!r.ok)throw new Error("HTTP "+r.status);data=await r.json();lastOk=new Date().toLocaleTimeString();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}finally{if(timer)clearTimeout(timer);timer=setTimeout(poll,10000)}}
-// REV-001/002: keyboard parity with the TUI — 1..7 switch tabs, r manual refresh.
-// REV-002: single timer (no leaked poll loops), ignore modifiers and form fields.
-document.addEventListener("keydown",e=>{if(e.ctrlKey||e.metaKey||e.altKey)return;const tag=(e.target&&e.target.tagName)||"";if(tag==="INPUT"||tag==="TEXTAREA"||tag==="SELECT")return;if(e.key>="1"&&e.key<="7"){const i=+e.key-1;if(TABS[i]){tab=TABS[i][0];renderTabs();render()}}else if(e.key==="r"){if(timer)clearTimeout(timer);poll()}});
-renderTabs();poll();
+$("theme").onclick = () => { theme = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length]; localStorage.setItem("spool-theme", theme); applyTheme(); };
+
+// ---------- days window (?days= passthrough) ----------
+const q = new URLSearchParams(location.search);
+let days = Math.min(3650, Math.max(1, parseInt(q.get("days") || "30", 10) || 30));
+function renderDays() {
+  for (const b of document.querySelectorAll("#days button")) b.classList.toggle("on", +b.dataset.days === days);
+  $("days").querySelectorAll("button").forEach((b) => (b.onclick = () => {
+    days = +b.dataset.days;
+    const u = new URL(location.href); u.searchParams.set("days", days); history.replaceState(null, "", u);
+    renderDays(); poll(true);
+  }));
+}
+
+// ---------- rail (loom-style icon rail with live badges) ----------
+function badges(d) {
+  const dc = (d.doctor && d.doctor.counts) || {};
+  const li = (d.lint && d.lint.counts) || {};
+  return {
+    drafts: (d.drafts && d.drafts.drafts) || 0,
+    leeches: ((d.nudge && d.nudge.leeches) || []).length,
+    doctor: dc.fail || 0,
+    lint: li.error || 0,
+  };
+}
+function setTab(id) {
+  tab = id;
+  const u = new URL(location.href);
+  u.hash = id;
+  history.replaceState(null, "", u);
+  renderRail();
+  render();
+}
+function renderRail() {
+  const d = data || {};
+  const b = badges(d);
+  const rail = $("rail");
+  rail.innerHTML = "";
+  for (const [id, label, icon] of TABS) {
+    const btn = document.createElement("button");
+    const n = b[id] || 0;
+    btn.innerHTML = glyph(icon) + (n ? `<span class="bdg ${id === "leeches" ? "warn" : ""}">${n > 99 ? "99+" : n}</span>` : "");
+    btn.title = label + (n ? ` · ${n}` : "");
+    btn.setAttribute("aria-label", label);
+    btn.className = id === tab ? "on" : "";
+    btn.onclick = () => setTab(id);
+    rail.appendChild(btn);
+  }
+}
+
+// ---------- top bar / page head ----------
+function renderChrome() {
+  const d = data || {};
+  const src = d.source || "";
+  const dot = $("src").querySelector(".dot");
+  if (!src) {                       // first paint: the source is not known yet
+    $("src-label").textContent = "connecting…";
+    dot.className = "dot";
+    $("src").title = "waiting for the dashboard API";
+  } else {
+    $("src-label").textContent = `${src} · ${d.scheduler || "?"}`;
+    dot.className = "dot " + (src === "ankiconnect" ? "ok" : src === "sqlite-ro" ? "warn" : "bad");
+    $("src").title = src === "ankiconnect" ? "live AnkiConnect" : src === "sqlite-ro" ? "Anki closed — read-only SQLite" : "no data channel";
+  }
+  const [, label, icon, sub] = TABS.find((t) => t[0] === tab);
+  $("ph-icon").innerHTML = glyph(icon);
+  $("ph-title").textContent = label;
+  $("ph-sub").textContent = sub;
+  const bad = ["nudge", "stats", "drafts", "doctor", "lint"].filter((k) => d[k] && d[k].error);
+  $("degraded").innerHTML = bad.length
+    ? `<div class="degraded">${bad.map((k) => `<span class="chip">⚠ ${esc(k)} degraded</span>`).join("")}</div>` : "";
+}
+function tickFresh() {
+  if (pending) return;                       // "updating…" owns the chip mid-refresh
+  if (!lastOkMs) { $("fresh").textContent = "connecting…"; return; }
+  const s = Math.max(0, Math.round((Date.now() - lastOkMs) / 1000));
+  $("fresh").textContent = s < 60 ? `updated ${s}s ago` : `updated ${Math.round(s / 60)}m ago`;
+}
+// A user-triggered refetch keeps the last good numbers on screen but dims them, so the
+// page never flashes empty just because the day window changed.
+function setPending(on) {
+  pending = on;
+  $("view").classList.toggle("is-stale", on && !!data);
+  if (on) $("fresh").textContent = "updating…";
+  else tickFresh();
+}
+setInterval(tickFresh, 1000);
+$("refresh").onclick = () => poll(true);
+
+// ---------- shared table helpers ----------
+function bar(ret, target, extra = "") {
+  const w = ret == null ? 0 : Math.round(ret * 100);
+  const cls = target != null && ret != null ? (ret < target - 0.02 ? "bad" : ret > target + 0.02 ? "ok" : "") : "";
+  const tick = target != null ? `<span class="tick" style="left:${Math.round(target * 100)}%"></span>` : "";
+  return `<div class="bar ${extra}"><i class="${cls}" style="width:${w}%"></i>${tick}</div>`;
+}
+function tierOf(r) { return r.tier || "—"; }
+function tierClasses(r) {
+  if (!r.reviews || r.retention == null || r.target_retention == null) return ["", "· no reviews"];
+  if (r.retention < r.target_retention - 0.02) return ["fail", "⚠ below target"];
+  return ["ok", "✓ on target"];
+}
+function deckTable(rows) {
+  return `<div class="tbl-wrap"><table><thead><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th style="width:170px"></th><th class="num">again</th><th class="num">due</th></tr></thead><tbody>` +
+    rows.map((r) => {
+      const [cls, label] = tierClasses(r);
+      return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(tierOf(r))}</td><td class="num">${r.target_retention != null ? pct(r.target_retention) : "-"}</td><td class="num">${fmt(r.reviews)}</td><td class="num ${cls}">${r.reviews ? pct(r.retention) : "-"}</td><td>${bar(r.reviews ? r.retention : null, r.target_retention)}</td><td class="num">${r.reviews ? pct(r.again_rate) : "-"}</td><td class="num">${fmt(r.due_now)}</td></tr>`;
+    }).join("") + `</tbody></table></div>`;
+}
+function forecastTable(fc) {
+  const mx = Math.max(...fc.map((f) => f.due_reviews + f.due_new), 1);
+  return `<div class="tbl-wrap"><table><thead><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th style="width:220px"></th></tr></thead><tbody>` +
+    fc.map((f) => `<tr><td>${f.day_offset === 0 ? "today" : "+" + f.day_offset + "d"}</td><td class="num">${fmt(f.due_reviews)}</td><td class="num">${fmt(f.due_new)}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round(Math.sqrt((f.due_reviews + f.due_new) / mx) * 100)}%"></i></div></td></tr>`).join("") + `</tbody></table></div>`;
+}
+function sparkline(fc, key) {
+  const vals = fc.map((f) => f[key] || 0);
+  const mx = Math.max(...vals, 1);
+  const pts = vals.map((v, i) => `${(i / Math.max(1, vals.length - 1)) * 100},${28 - (v / mx) * 26}`).join(" ");
+  return `<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true" style="width:100%;height:42px"><polyline points="${pts}" fill="none" stroke="var(--accent)" stroke-width="1.6" stroke-linejoin="round"/><line x1="0" y1="29" x2="100" y2="29" stroke="var(--line)" stroke-width="1"/></svg>`;
+}
+function alertsTable(al) {
+  if (!al.length) return `<div class="empty">none — every tier is holding ✨</div>`;
+  return `<div class="tbl-wrap"><table><thead><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr></thead><tbody>` +
+    al.map((a) => `<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${fmt(a.reviews)}</td></tr>`).join("") + `</tbody></table></div>`;
+}
+function doctorTable(doc) {
+  if (!doc || !doc.results) return `<div class="empty">unavailable</div>`;
+  const c = doc.counts || {};
+  const rows = doc.results.filter((r) => !doctorIssues || r.status !== "pass");
+  return `<p class="muted">PASS ${c.pass ?? 0} · WARN ${c.warn ?? 0} · FAIL ${c.fail ?? 0} · SKIP ${c.skip ?? 0}</p>` +
+    `<div class="tbl-wrap"><table><thead><tr><th>status</th><th>check</th><th>detail</th></tr></thead><tbody>` +
+    rows.map((r) => `<tr><td class="${esc(r.status)}">${glyph("i-" + r.status)}${esc(String(r.status ?? "").toUpperCase())}</td><td>${esc(r.check_id)}</td><td class="detail muted">${esc(r.detail)}</td></tr>`).join("") +
+    `</tbody></table></div>`;
+}
+
+// ---------- tier ladder + wafer (spool signature) ----------
+function tierLadder(s) {
+  const rows = s.deck_retention || [];
+  const targets = data.tiers || {};
+  const byTier = {};
+  for (const r of rows) (byTier[tierOf(r)] ||= []).push(r);
+  const ORDER = ["CVG", "Languages", "Tech", "Scriptures"];
+  const tiers = Object.keys(byTier).filter((x) => x !== "—")
+    .sort((a, b) => (ORDER.indexOf(a) + 1 || 99) - (ORDER.indexOf(b) + 1 || 99));
+  return `<div class="ladder">` + tiers.map((t) => {
+    const rs = byTier[t].filter((r) => r.reviews);
+    const avg = rs.length ? rs.reduce((a, r) => a + (r.retention || 0), 0) / rs.length : null;
+    const tgt = targets[t] ?? (byTier[t][0] && byTier[t][0].target_retention) ?? null;
+    const below = rs.filter((r) => r.target_retention != null && r.retention < r.target_retention - 0.02).length;
+    const cls = avg != null && tgt != null ? (avg < tgt - 0.02 ? "bad" : "ok") : "";
+    return `<div class="lrow"><span class="name">${esc(t)}</span><div>${bar(avg, tgt)}</div>
+      <span class="meta">${avg != null ? pct(avg) : "-"} / ${tgt != null ? pct(tgt) : "-"}${below ? ` · ⚠${below}` : ""}</span></div>`;
+  }).join("") + `</div>`;
+}
+function wafer(s) {
+  const rows = (s.deck_retention || []).slice(0, 120);
+  return `<div class="wafer">` + rows.map((r) => {
+    const [cls] = tierClasses(r);
+    const c = !r.reviews ? "none" : cls === "fail" ? "warn" : cls === "ok" ? "ok" : "none";
+    return `<span class="wdot ${c}" title="${esc(r.deck)} · ${r.reviews ? pct(r.retention) : "no reviews"} vs ${r.target_retention != null ? pct(r.target_retention) : "-"}"></span>`;
+  }).join("") + `</div><div class="legend"><span><i class="dot ok"></i>on target</span><span><i class="dot warn"></i>below target</span><span><i class="dot" style="border:1.5px dashed var(--dim);background:transparent"></i>no reviews</span></div>`;
+}
+
+// ---------- views ----------
+function renderOverview(d) {
+  const n = d.nudge || {}, s = d.stats || {}, dr = d.drafts || {}, dc = (d.doctor && d.doctor.counts) || {}, li = (d.lint && d.lint.counts) || {};
+  const fc = s.forecast || [];
+  return `<div class="kpis">
+    <div class="kpi"><div class="v">${fmt(n.due)}</div><div class="k">due now</div></div>
+    <div class="kpi"><div class="v">${fmt(s.new_now)}</div><div class="k">new</div></div>
+    <div class="kpi"><div class="v">${fmt(s.total_cards)}</div><div class="k">cards</div></div>
+    <div class="kpi"><div class="v">${fmt(dr.drafts ?? 0)}</div><div class="k">drafts</div></div>
+    <div class="kpi ${((n.leeches || []).length) ? "bad" : ""}"><div class="v">${fmt((n.leeches || []).length)}</div><div class="k">leeches</div></div>
+    <div class="kpi ${dc.fail ? "bad" : ""}"><div class="v">${dc.fail ?? 0}</div><div class="k">doctor fail</div></div>
+    <div class="kpi ${li.error ? "bad" : ""}"><div class="v">${li.error ?? 0}<span class="muted" style="font-size:16px">/${li.warn ?? 0}</span></div><div class="k">lint err/warn</div></div>
+  </div>
+  <div class="card"><h2>Retention vs tier target</h2>${tierLadder(s)}</div>
+  <div class="card"><h2>Deck map · ${(s.deck_retention || []).length} of ${fmt(s.deck_retention_total ?? (s.deck_retention || []).length)} decks (top by reviews)</h2>${wafer(s)}</div>
+  <div class="card"><h2>Workload forecast</h2>${fc.length ? sparkline(fc, "est_minutes") + forecastTable(fc) : `<div class="empty">no forecast</div>`}</div>
+  <div class="card"><h2>Top decks by reviews</h2>${deckTable((s.deck_retention || []).slice(0, 10))}</div>
+  <div class="card"><h2>Doctor</h2>${doctorTable(d.doctor)}</div>`;
+}
+function renderDecks(d) {
+  const s = d.stats || {}, rows = s.deck_retention || [];
+  const tiers = [...new Set(rows.map((r) => tierOf(r)))].sort();
+  const filt = deckTier === "all" ? rows : rows.filter((r) => tierOf(r) === deckTier);
+  const tot = s.deck_retention_total;
+  const noteTxt = tot != null && tot > rows.length ? `showing ${rows.length} of ${tot}` : `all ${rows.length}`;
+  return `<div class="card"><h2>Decks · ${noteTxt}</h2>
+    <div class="seg" id="tier-filter" style="margin-bottom:12px">${["all", ...tiers].map((t) => `<button data-tier="${esc(t)}" class="${deckTier === t ? "on" : ""}">${esc(t)}</button>`).join("")}</div>
+    ${deckTable(filt)}</div>`;
+}
+function renderForecast(d) {
+  const fc = (d.stats || {}).forecast || [];
+  if (!fc.length) return `<div class="card"><div class="empty">no forecast — is the revlog empty?</div></div>`;
+  return `<div class="card"><h2>Load · last days trend</h2>${sparkline(fc, "est_minutes")}${forecastTable(fc)}</div>`;
+}
+function renderLeeches(d) {
+  const n = d.nudge || {}, l = n.leeches || [];
+  return `<div class="card"><h2>Leech hotspots · ${l.length}</h2>${l.length ? `<div class="tbl-wrap"><table><thead><tr><th class="num">note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr></thead><tbody>` +
+    l.map((x) => `<tr><td class="num">${fmt(x.note_id)}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td class="preview muted"><span>${esc(tidy(x.preview))}</span></td></tr>`).join("") + `</tbody></table></div>` : `<div class="empty">no leeches — nothing is eating the thread ✨</div>`}
+    ${note(`<b>Law 5</b> — leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5). Diagnose &amp; repair: split · re-cue · contrast card · dual-coding · delete via <code>spool-leech-doctor</code>.`)}</div>
+    <div class="card"><h2>Retention alerts</h2>${alertsTable(n.retention_alerts || [])}</div>`;
+}
+function renderDrafts(d) {
+  const dr = d.drafts || {};
+  return `<div class="card"><h2>Draft backlog · ${dr.drafts ?? 0} drafts · ${dr.unsynced_approved ?? 0} approved-unsynced · ${dr.files ?? 0} files</h2>
+    ${(dr.top || []).length ? `<div class="tbl-wrap"><table><thead><tr><th>file</th><th class="num">#</th><th>deck</th><th>preview</th></tr></thead><tbody>` +
+      dr.top.map((x) => `<tr><td>${esc(String(x.file ?? "").split("/").pop())}</td><td class="num">${x.index + 1}</td><td>${esc(x.deck)}</td><td class="preview muted"><span>${esc(tidy(x.preview))}</span></td></tr>`).join("") + `</tbody></table></div>` : `<div class="empty">inbox clear — no drafts waiting</div>`}
+    ${note(`Human approval gate (constitution §1): approve via <code>spool-triage</code> · sync via <code>spool-sync-md</code> — nothing enters Anki without your review.`)}</div>`;
+}
+function renderDoctor(d) {
+  return `<div class="card"><div class="card-h">
+    <h2>Health checks</h2>
+    <div class="seg" id="doc-filter"><button data-only="0" class="${!doctorIssues ? "on" : ""}">all</button><button data-only="1" class="${doctorIssues ? "on" : ""}">issues only</button></div></div>
+    ${doctorTable(d.doctor)}</div>`;
+}
+function renderLint(d) {
+  const li = d.lint || {}, c = li.counts || {};
+  return `<div class="card"><h2>Lint · ${c.error ?? 0} errors · ${c.warn ?? 0} warns over ${fmt(li.cards)} cards in ${li.files} files</h2>
+    ${(li.top || []).length ? `<div class="tbl-wrap"><table><thead><tr><th>sev</th><th>rule</th><th>file</th><th class="num">#</th><th>message</th></tr></thead><tbody>` +
+      li.top.map((x) => `<tr><td class="${esc(x.severity)}">${esc(String(x.severity ?? "").toUpperCase())}</td><td>${esc(x.rule)}</td><td>${esc(String(x.file || "").split("/").pop())}</td><td class="num">${x.index + 1}</td><td class="msg muted">${esc(x.message)}</td></tr>`).join("") + `</tbody></table></div>` : `<div class="empty">clean — no findings 🎉</div>`}</div>`;
+}
+
+// ---------- loading skeleton (first paint, before /api/data answers) ----------
+const sk = (w, h = "12px") => `<span class="sk" style="width:${w};height:${h}"></span>`;
+function skRows(n, cols) {
+  return `<div aria-hidden="true">` + Array.from({ length: n }, () =>
+    `<div class="sk-row" style="grid-template-columns:${cols}">` +
+    cols.split(" ").map((c) => sk(c)).join("") + `</div>`).join("") + `</div>`;
+}
+const skCard = (title, body) => `<div class="card"><h2>${title}</h2>${body}</div>`;
+function renderSkeleton() {
+  const kpi = () => `<div class="kpi sk-kpi" aria-hidden="true">${sk("62%", "26px")}${sk("44%", "9px")}</div>`;
+  if (tab === "decks") {
+    return skCard("Decks", `<div class="seg" style="margin-bottom:12px">${sk("46px", "26px")}${sk("40px", "26px")}${sk("64px", "26px")}</div>` +
+      skRows(10, "2.2fr 1fr 1fr 0.8fr 1.4fr 1fr 0.7fr"));
+  }
+  if (tab === "forecast") return skCard("Workload forecast", sk("100%", "42px") + skRows(6, "1.2fr 1fr 0.8fr 0.8fr 3fr"));
+  if (tab === "leeches") return skCard("Leech hotspots", skRows(5, "1.4fr 2.2fr 0.8fr 4fr"));
+  if (tab === "drafts") return skCard("Draft backlog", skRows(5, "1.8fr 0.6fr 2fr 3.6fr"));
+  if (tab === "doctor") return skCard("Health checks", skRows(8, "1.2fr 2fr 5fr"));
+  if (tab === "lint") return skCard("Lint", skRows(8, "0.8fr 0.8fr 2.2fr 0.6fr 5fr"));
+  // overview
+  return `<div class="kpis">${kpi().repeat(7)}</div>` +
+    skCard("Retention vs tier target", `<div class="sk-ladder" aria-hidden="true">` +
+      [0, 1, 2].map(() => `<div class="sk-row">${sk("62%", "14px")}${sk("100%", "8px")}${sk("78%")}</div>`).join("") +
+      `</div>`) +
+    skCard("Deck map", `<div class="wafer" aria-hidden="true">` +
+      Array.from({ length: 60 }, () => `<span class="wdot none"></span>`).join("") + `</div>`) +
+    skCard("Workload forecast", skRows(5, "1.2fr 1fr 0.8fr 0.8fr 3fr")) +
+    skCard("Top decks by reviews", skRows(6, "2.2fr 1fr 1fr 0.8fr 1.4fr 1fr 0.7fr"));
+}
+
+function render() {
+  renderChrome();
+  const view = $("view");
+  if (!data) {
+    view.setAttribute("aria-busy", "true");
+    view.innerHTML = renderSkeleton();
+    return;
+  }
+  view.setAttribute("aria-busy", "false");
+  const d = data;
+  let html = errChip(d.nudge, "nudge") + errChip(d.stats, "stats") + errChip(d.drafts, "drafts") + errChip(d.doctor, "doctor") + errChip(d.lint, "lint");
+  if (tab === "overview") html += renderOverview(d);
+  else if (tab === "decks") html += renderDecks(d);
+  else if (tab === "forecast") html += renderForecast(d);
+  else if (tab === "leeches") html += renderLeeches(d);
+  else if (tab === "drafts") html += renderDrafts(d);
+  else if (tab === "doctor") html += renderDoctor(d);
+  else if (tab === "lint") html += renderLint(d);
+  view.innerHTML = html;
+  // wire per-view filters (re-render on click)
+  document.querySelectorAll("#tier-filter button").forEach((b) => (b.onclick = () => { deckTier = b.dataset.tier; render(); }));
+  document.querySelectorAll("#doc-filter button").forEach((b) => (b.onclick = () => { doctorIssues = b.dataset.only === "1"; render(); }));
+}
+
+// ---------- polling (single timer, ?days= passthrough) ----------
+// A dropped poll is routine — the browser aborts in-flight requests on reload, and the
+// server can close a keep-alive socket between polls. Neither is something the reader can
+// act on, so superseded requests stay silent and the banner only appears once two real
+// failures in a row have happened (it clears itself on the next good payload).
+let timer = null, inflight = null, fails = 0;
+function showErr(msg) {
+  const el = $("err");
+  el.textContent = msg || "";
+  el.style.display = msg ? "block" : "none";
+}
+function schedule(ms) {
+  if (timer) clearTimeout(timer);
+  timer = setTimeout(poll, fails ? 5000 : (ms || 10000));
+}
+async function poll(user = false) {
+  if (inflight) inflight.abort();            // newer poll wins: days change, r, refresh
+  if (user) setPending(true);
+  const ac = new AbortController();
+  inflight = ac;
+  const cut = setTimeout(() => ac.abort(), 8000);   // a wedged server must not stall the loop
+  try {
+    const p = new URLSearchParams(location.search);
+    const r = await fetch("/api/data" + (p.get("days") ? `?days=${encodeURIComponent(p.get("days"))}` : ""),
+      { signal: ac.signal, cache: "no-store" });
+    if (!r.ok) throw new Error("HTTP " + r.status);
+    data = await r.json();
+    lastOkMs = Date.now();
+    fails = 0;
+    showErr(null);
+    render();
+  } catch (e) {
+    if (inflight !== ac) return;             // superseded: the newer poll owns the state
+    fails++;
+    if (fails >= 2) {
+      showErr(e && e.name === "AbortError"
+        ? "dashboard server not responding — retrying…"
+        : "connection lost — retrying…");
+    }
+  } finally {
+    clearTimeout(cut);
+    if (inflight === ac) {
+      inflight = null;
+      setPending(false);
+      schedule();
+    }
+  }
+}
+// no polling in a background tab; catch up immediately when the tab comes back
+document.addEventListener("visibilitychange", () => {
+  if (document.hidden) { if (timer) { clearTimeout(timer); timer = null; } }
+  else if (!timer) poll();
+});
+// REV-001/002: keyboard parity with the TUI — 1..7 tabs, r refresh; single timer; ignore modifiers/fields.
+document.addEventListener("keydown", (e) => {
+  if (e.ctrlKey || e.metaKey || e.altKey) return;
+  const tag = (e.target && e.target.tagName) || "";
+  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
+  if (e.key >= "1" && e.key <= "7") { const i = +e.key - 1; if (TABS[i]) setTab(TABS[i][0]); }
+  else if (e.key === "r") { if (timer) clearTimeout(timer); poll(true); }
+});
+applyTheme();
+renderDays();
+renderRail();
+render();          // first paint: page head + skeleton until /api/data answers
+poll();
diff --git c/src/spool/web/assets/brand/brand-notes.md i/src/spool/web/assets/brand/brand-notes.md
index c3cd720..20a81dd 100644
--- c/src/spool/web/assets/brand/brand-notes.md
+++ i/src/spool/web/assets/brand/brand-notes.md
@@ -19,6 +19,10 @@ spool's amber instead of vermilion. The thread bands descend left→right and tu
 
 - **dark** variants on `#14110f` (and `#1e1a17` panels). **light** variants on `#f3eee4` (and `#fbf8f1` panels).
 - Never put a dark logo on a light canvas or vice-versa; there is no mono/inverted version.
+- The dashboard picks the lockup in CSS (`#topbar .logo-set`): `prefers-color-scheme` serves the
+  `auto` theme, and `html[data-theme="dark"|"light"]` overrides it for the in-page toggle. Both
+  layers are required — a `<picture><source media=…>` alone leaves the light-ink logo on the cream
+  canvas whenever the OS prefers dark but the page is toggled light.
 - Tile icons carry their own canvas-colour tile plus a 1 px `--line` edge, so they stay visible on a same-colour page.
 
 ## Palette (exact values, from `styles.css`)
diff --git c/src/spool/web/index.html i/src/spool/web/index.html
index 48e05f6..295ae5d 100644
--- c/src/spool/web/index.html
+++ i/src/spool/web/index.html
@@ -9,7 +9,34 @@
 <meta property="og:image" content="/assets/brand/og-image.svg">
 <link rel="stylesheet" href="/styles.css">
 </head><body>
-<header><picture><source srcset="/assets/brand/logo-light.svg" media="(prefers-color-scheme: light)"><img class="logo" src="/assets/brand/logo-dark.svg" alt="spool"></picture><span id="src" class="src"></span><span id="ts" class="src"></span></header>
-<nav id="tabs"></nav><main id="view"></main><div id="err"></div>
+<header id="topbar">
+  <span class="logo-set"><img class="logo logo-dark" src="/assets/brand/logo-dark.svg" alt="spool"><img class="logo logo-light" src="/assets/brand/logo-light.svg" alt="spool"></span>
+  <span id="src" class="src-pill"><i class="dot"></i><span id="src-label">connecting…</span></span>
+  <span class="grow"></span>
+  <div id="days" class="seg" role="group" aria-label="revlog window">
+    <button data-days="7" title="last 7 days">7d</button>
+    <button data-days="30" title="last 30 days">30d</button>
+    <button data-days="90" title="last 90 days">90d</button>
+  </div>
+  <button id="refresh" class="iconbtn" title="refresh (r)" aria-label="refresh">↻</button>
+  <button id="theme" class="iconbtn" title="theme: auto / dark / light" aria-label="theme">◐</button>
+  <span id="fresh" class="chip ghost" title="data timestamp">connecting…</span>
+</header>
+
+<aside id="rail" aria-label="views"></aside>
+
+<main>
+  <div id="pagehead" class="pagehead">
+    <div class="ph-l">
+      <span id="ph-icon" class="ph-icon"></span>
+      <div><h1 id="ph-title">Overview</h1><p id="ph-sub" class="sub"></p></div>
+    </div>
+    <div class="ph-r"><span class="chip ghost" title="this dashboard never writes">read-only</span></div>
+  </div>
+  <div id="degraded"></div>
+  <div id="view"></div>
+</main>
+
+<div id="err" role="alert"></div>
 <script type="module" src="/app.js"></script>
 </body></html>
diff --git c/src/spool/web/styles.css i/src/spool/web/styles.css
index 9c2bbfc..1670d58 100644
--- c/src/spool/web/styles.css
+++ i/src/spool/web/styles.css
@@ -1,32 +1,170 @@
-:root{--bg:#14110f;--panel:#1e1a17;--fg:#e8e2d9;--dim:#9a917f;--accent:#e0a458;--bad:#e06c5b;--ok:#7fb069;--warn:#d9b44a;--line:#332c26}
-*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 ui-monospace,Menlo,monospace}
-header{display:flex;gap:16px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg)}
-header img.logo{height:22px;width:auto;display:block}
-header .src{color:var(--dim);font-size:12px}
-nav{display:flex;gap:4px;padding:8px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
-nav button{background:var(--panel);color:var(--dim);border:1px solid var(--line);padding:4px 12px;cursor:pointer;font:inherit;border-radius:4px;display:inline-flex;align-items:center;gap:6px}
-nav button.on{color:var(--fg);border-color:var(--accent)}
+/* spool dashboard — loom-family design system, spool data. No webfonts, no JS deps.
+   Palette: DASH-002 tokens (dark canvas #14110f / light #f3eee4, amber #e0a458/#b45309). */
+:root{
+  --bg:#14110f; --panel:#1e1a17; --panel2:#241f1b; --fg:#e8e2d9; --dim:#9a917f;
+  --accent:#e0a458; --bad:#e06c5b; --ok:#7fb069; --warn:#d9b44a; --line:#332c26;
+  --accent-soft:rgba(224,164,88,.14); --bad-soft:rgba(224,108,91,.12); --ok-soft:rgba(127,176,105,.12);
+  --r-lg:16px; --r-md:10px; --r-sm:8px; --pad:16px;
+  --font:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
+  --mono:ui-monospace,Menlo,monospace;
+  --display:ui-serif,Georgia,"Times New Roman",serif;
+}
+*{box-sizing:border-box}
+body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 var(--font);
+  display:grid;grid-template-columns:72px minmax(0,1fr);grid-template-rows:56px 1fr;
+  grid-template-areas:"top top" "rail main";min-height:100vh}
+a{color:var(--accent)}
+h1,h2,h3{margin:0}
+/* ---------- top bar (loom-style: brand · status pill · window seg · actions) ---------- */
+#topbar{grid-area:top;display:flex;align-items:center;gap:12px;padding:0 16px;min-width:0;
+  border-bottom:1px solid var(--line);background:var(--bg);position:sticky;top:0;z-index:5}
+#topbar .logo-set{display:flex;align-items:center}
+#topbar .logo{height:22px;width:auto;display:block}
+/* the lockup has one artwork per canvas: only the matching one is painted. The OS
+   preference alone is not enough — the auto/dark/light toggle must swap it too, or
+   the light-ink logo lands on the cream canvas and vanishes. */
+#topbar .logo-light{display:none}
+@media (prefers-color-scheme:light){
+  #topbar .logo-dark{display:none}
+  #topbar .logo-light{display:block}
+}
+html[data-theme="dark"] #topbar .logo-dark{display:block}
+html[data-theme="dark"] #topbar .logo-light{display:none}
+html[data-theme="light"] #topbar .logo-dark{display:none}
+html[data-theme="light"] #topbar .logo-light{display:block}
+#topbar>*{flex:none}
+.grow{flex:1 1 auto;min-width:0}
+.src-pill{display:inline-flex;align-items:center;gap:7px;padding:3px 12px;border:1px solid var(--line);
+  border-radius:999px;color:var(--dim);font-size:12px;background:var(--panel)}
+.dot{width:8px;height:8px;border-radius:50%;background:var(--dim);display:inline-block;flex:none}
+.dot.ok{background:var(--ok)} .dot.warn{background:var(--warn)} .dot.bad{background:var(--bad)}
+.seg{display:inline-flex;background:var(--panel);border:1px solid var(--line);border-radius:var(--r-md);padding:3px;gap:2px}
+.seg button{border:0;background:transparent;color:var(--dim);padding:4px 12px;border-radius:7px;
+  cursor:pointer;font:inherit;font-size:12px}
+.seg button.on{background:var(--accent-soft);color:var(--accent);box-shadow:inset 0 -2px 0 var(--accent)}
+.iconbtn{border:1px solid var(--line);background:var(--panel);color:var(--dim);width:34px;height:34px;
+  border-radius:var(--r-md);cursor:pointer;font-size:15px;line-height:1}
+.iconbtn:hover{color:var(--fg);border-color:var(--dim)}
+.chip{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;border:1px solid var(--line);
+  border-radius:999px;font-size:12px;color:var(--dim);white-space:nowrap}
+.chip.ghost{background:transparent}
+/* ---------- left rail (loom's icon rail: glyph + live badge) ---------- */
+#rail{grid-area:rail;display:flex;flex-direction:column;gap:6px;padding:14px 10px;
+  border-right:1px solid var(--line);align-items:center;position:sticky;top:56px;height:calc(100vh - 56px)}
+#rail button{position:relative;width:46px;height:44px;border:0;border-radius:12px;background:transparent;
+  color:var(--dim);cursor:pointer;display:grid;place-items:center}
+#rail button:hover{background:var(--panel);color:var(--fg)}
+#rail button.on{background:var(--accent-soft);color:var(--accent);box-shadow:inset 2px 0 0 var(--accent)}
+#rail .gi{width:18px;height:18px}
+#rail .bdg{position:absolute;top:4px;right:3px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;
+  background:var(--bad);color:#fff;font:600 10px/16px var(--mono);text-align:center}
+#rail .bdg.warn{background:var(--warn);color:#14110f}
 .gi{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none}
-main{padding:16px;max-width:1200px}
-.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:16px}
-.kpi{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px}
-.kpi .v{font-size:24px;color:var(--accent)}.kpi .k{color:var(--dim);font-size:12px}
-table{border-collapse:collapse;width:100%;margin-bottom:16px}
-th,td{text-align:left;padding:4px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
-th{color:var(--dim);font-weight:normal;font-size:12px}
-td.num,th.num{text-align:right}
-.pill{display:inline-block;padding:0 8px;border-radius:10px;font-size:12px}
-.pass,.ok{color:var(--ok)}.warn{color:var(--warn)}.fail,.error{color:var(--bad)}.skip,.info{color:var(--dim)}
+/* ---------- page header (serif title, looms editorial calm) ---------- */
+main{grid-area:main;padding:22px 26px 40px;max-width:1280px;width:100%;min-width:0}
+.pagehead{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;margin:0 0 16px;flex-wrap:wrap}
+.ph-l{display:flex;align-items:center;gap:12px;min-width:0}
+.ph-icon{color:var(--accent);display:grid;place-items:center}
+.ph-icon .gi{width:22px;height:22px}
+.pagehead h1{font:600 26px/1.15 var(--display);letter-spacing:.2px}
+.pagehead .sub{color:var(--dim);font-size:13px;margin:3px 0 0}
+.ph-r{display:flex;gap:8px;align-items:center}
+/* ---------- cards + KPI ---------- */
+.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r-lg);padding:16px 18px;margin:0 0 16px;min-width:0}
+.card>h2{font-size:12px;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--dim);margin:0 0 12px}
+.card-h{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;flex-wrap:wrap}
+.card-h>h2{margin:0}
+.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:12px;margin-bottom:16px}
+.kpi{background:var(--panel);border:1px solid var(--line);border-radius:var(--r-lg);padding:14px 16px;min-width:0}
+.kpi .v{font:600 26px/1.1 var(--mono);color:var(--accent)}
+.kpi .k{color:var(--dim);font-size:11px;letter-spacing:.08em;text-transform:uppercase;margin-top:4px}
+.kpi.bad .v{color:var(--bad)}
+/* ---------- tier ladder + wafer (spool signature: retention vs target) ---------- */
+.ladder{display:grid;gap:12px}
+.lrow{display:grid;grid-template-columns:minmax(84px,120px) minmax(0,1fr) minmax(78px,auto);gap:12px;align-items:center}
+.lrow .name{font-weight:600;overflow-wrap:anywhere}
+.lrow .meta{color:var(--dim);font-size:12px;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
+.bar{position:relative;height:8px;background:var(--line);border-radius:999px;overflow:hidden}
+.bar>i{display:block;height:100%;background:var(--accent);border-radius:999px}
+.bar>i.ok{background:var(--ok)} .bar>i.bad{background:var(--bad)}
+.bar .tick{position:absolute;top:-2px;bottom:-2px;width:2px;background:var(--fg);opacity:.55}
+.wafer{display:flex;flex-wrap:wrap;gap:6px}
+.wafer .wdot{width:12px;height:12px;border-radius:50%;background:transparent;border:1.5px solid var(--line)}
+.wafer .wdot.ok{background:var(--ok);border-color:var(--ok)}
+.wafer .wdot.warn{background:var(--warn);border-color:var(--warn)}
+.wafer .wdot.none{border-style:dashed;border-color:var(--dim)}
+.legend{display:flex;flex-wrap:wrap;gap:14px;color:var(--dim);font-size:12px;margin-top:10px}
+.legend span{display:inline-flex;align-items:center;gap:6px}
+/* ---------- tables (dense, sticky header, tabular numerics) ---------- */
+.tbl-wrap{overflow-x:auto;min-width:0;max-width:100%}
+table{width:100%;border-collapse:collapse;font-size:13px}
+thead th{background:var(--panel);color:var(--dim);font-weight:500;
+  font-size:11px;letter-spacing:.07em;text-transform:uppercase;text-align:left;
+  padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
+tbody td{padding:7px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
+/* long free-text columns wrap instead of pushing the page wide (leech preview,
+   doctor detail, lint message); numbers and deck paths stay on one line. */
+tbody td.preview,tbody td.detail,tbody td.msg{white-space:normal;overflow-wrap:anywhere}
+td.preview{min-width:200px;max-width:520px}
+td.preview>span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
+td.detail{min-width:220px;max-width:640px;font:12px/1.45 var(--mono)}
+td.msg{min-width:220px;max-width:560px}
+tbody tr:last-child td{border-bottom:0}
+tbody tr:hover td{background:var(--panel2)}
+td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
 td .gi{width:12px;height:12px;vertical-align:-2px;margin-right:5px}
-.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;min-width:80px}
-.bar>i{display:block;height:100%;background:var(--accent)}
-.muted{color:var(--dim)}h2{font-size:15px;color:var(--accent);margin:18px 0 8px}
-#err{color:var(--bad);padding:8px 16px;display:none}
+.pass,.ok{color:var(--ok)}.warn{color:var(--warn)}.fail,.error{color:var(--bad)}.skip,.info{color:var(--dim)}
+/* ---------- loading skeleton (first paint, before /api/data answers) ---------- */
+.sk{display:block;border-radius:6px;background-color:var(--panel2);
+  background-image:linear-gradient(90deg,transparent 25%,var(--line) 37%,transparent 63%);
+  background-size:400% 100%;animation:sk-shimmer 1.5s ease-in-out infinite}
+@keyframes sk-shimmer{0%{background-position:100% 0}100%{background-position:0 0}}
+.sk-kpi .sk+.sk{margin-top:9px}
+.sk-row{display:grid;align-items:center;gap:12px;padding:9px 0;border-bottom:1px solid var(--line)}
+.sk-row:last-child{border-bottom:0}
+.sk-ladder{display:grid;gap:12px}
+.sk-ladder .sk-row{grid-template-columns:minmax(84px,120px) minmax(0,1fr) 96px;padding:0;border:0}
+.sk-ladder .sk-row span:nth-child(2){height:8px;border-radius:999px}
+#view[aria-busy="true"]{cursor:progress}
+#view.is-stale{opacity:.55;transition:opacity .12s ease}
+@media (prefers-reduced-motion:reduce){.sk{animation:none;background-image:none}}
+/* ---------- tips / empty states / errors ---------- */
+.note{border-left:3px solid var(--accent);background:var(--panel);border-radius:0 var(--r-md) var(--r-md) 0;
+  padding:10px 14px;color:var(--dim);font-size:13px;margin:12px 0 0;overflow-wrap:anywhere}
+.note b{color:var(--fg)}
+.empty{padding:34px 10px;text-align:center;color:var(--dim)}
+.note code{background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:1px 6px;color:var(--accent);font:12px var(--mono);white-space:nowrap}
+.empty code{background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:2px 7px;color:var(--accent);font:12px var(--mono)}
+.degraded{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}
+.degraded .chip{border-color:var(--bad);color:var(--bad);background:var(--bad-soft)}
+#err{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);background:var(--bad);color:#fff;
+  padding:8px 16px;border-radius:999px;font-size:13px;display:none;z-index:20;
+  max-width:calc(100vw - 32px);text-align:center}
+.muted{color:var(--dim)}
+/* ---------- responsive: rail collapses to a top strip ---------- */
+@media (max-width:900px){
+  body{grid-template-columns:1fr;grid-template-areas:"top" "rail" "main"}
+  #rail{flex-direction:row;height:auto;position:static;border-right:0;border-bottom:1px solid var(--line);
+    padding:8px 12px;overflow-x:auto}
+  #rail button{width:42px;height:38px}
+  main{padding:16px}
+  .pagehead h1{font-size:22px}
+}
 @media (max-width:640px){
-  th,td{white-space:normal}
   .kpis{grid-template-columns:repeat(2,1fr)}
+  .lrow{grid-template-columns:1fr;gap:4px}
+  .lrow .meta{text-align:left}
 }
-/* light theme — mirrors loom's dashboard light palette (apps/dashboard/web/src/app.css) */
-@media (prefers-color-scheme: light){
-  :root{--bg:#f3eee4;--panel:#fbf8f1;--fg:#14110f;--dim:#6b6258;--accent:#b45309;--bad:#dc2626;--ok:#15803d;--warn:#b45309;--line:#cfc6b6}
+/* ---------- light theme — loom light palette ---------- */
+@media (prefers-color-scheme:light){
+  :root{--bg:#f3eee4;--panel:#fbf8f1;--panel2:#f1ebdf;--fg:#14110f;--dim:#6b6258;
+    --accent:#b45309;--bad:#dc2626;--ok:#15803d;--warn:#b45309;--line:#cfc6b6;
+    --accent-soft:rgba(180,83,9,.10);--bad-soft:rgba(220,38,38,.08);--ok-soft:rgba(21,128,61,.10)}
 }
+/* explicit theme override (toggle cycles auto→dark→light) */
+html[data-theme="dark"]{--bg:#14110f;--panel:#1e1a17;--panel2:#241f1b;--fg:#e8e2d9;--dim:#9a917f;
+  --accent:#e0a458;--bad:#e06c5b;--ok:#7fb069;--warn:#d9b44a;--line:#332c26;
+  --accent-soft:rgba(224,164,88,.14)}
+html[data-theme="light"]{--bg:#f3eee4;--panel:#fbf8f1;--panel2:#f1ebdf;--fg:#14110f;--dim:#6b6258;
+  --accent:#b45309;--bad:#dc2626;--ok:#15803d;--warn:#b45309;--line:#cfc6b6;
+  --accent-soft:rgba(180,83,9,.10)}
diff --git c/tests/test_dashboard.py i/tests/test_dashboard.py
index 95f2a4d..e287243 100644
--- c/tests/test_dashboard.py
+++ i/tests/test_dashboard.py
@@ -337,6 +337,49 @@ class WebAssetTests(unittest.TestCase):
             server.shutdown(); server.server_close()
             shutil.rmtree(tmp, ignore_errors=True)
 
+    def test_loom_shell_structure(self) -> None:
+        """FUT-018: loom-family shell — rail, top bar, page head, cards,
+        segmented controls, theme persistence, deep-linked views."""
+        web = dashboard.WEB_DIR
+        html = (web / "index.html").read_text(encoding="utf-8")
+        css = (web / "styles.css").read_text(encoding="utf-8")
+        js = (web / "app.js").read_text(encoding="utf-8")
+        for fid in ("topbar", "rail", "pagehead", "view", "err"):
+            self.assertIn(f'id="{fid}"', html, fid)
+        self.assertIn("read-only", html)          # constitution: no write affordances
+        self.assertIn("prefers-color-scheme", css)
+        for cls in ("#rail", ".seg", ".card", ".kpi", ".ladder", ".wafer", "--r-lg"):
+            self.assertIn(cls, css, cls)
+        self.assertIn("@media (max-width:900px)", css)   # rail collapses on narrow screens
+        for fn in ("setTab", "renderRail", "tierLadder", "wafer", "sparkline"):
+            self.assertIn(fn, js, fn)
+        self.assertIn("location.hash", js)        # /#decks deep links
+        self.assertIn("localStorage", js)         # theme choice persists
+        # width discipline: the main grid track must be allowed to shrink below its
+        # content (minmax(0,1fr)), long free-text columns must wrap, and the poll loop
+        # must abort superseded requests instead of surfacing a raw TypeError.
+        self.assertIn("grid-template-columns:72px minmax(0,1fr)", css)
+        for cls in ("td.preview", "td.detail", "td.msg", "min-width:0"):
+            self.assertIn(cls, css, cls)
+        self.assertIn("AbortController", js)
+        self.assertIn("connection lost", js)
+        self.assertNotIn('"fetch failed: "', js)   # never surface a raw fetch TypeError
+        # first paint must never be an empty page: a view-shaped skeleton renders
+        # before /api/data answers, marked busy for AT, and its shimmer respects
+        # reduced-motion preferences.
+        self.assertIn("renderSkeleton", js)
+        self.assertIn("aria-busy", js)
+        # theme-aware lockup: the OS preference alone is not enough — the in-page
+        # auto/dark/light toggle must swap the artwork too, or the light-ink logo
+        # lands on the cream canvas and disappears (operator report, round 4).
+        self.assertIn("logo-light.svg", html)
+        self.assertIn("logo-dark.svg", html)
+        self.assertIn('html[data-theme="light"] #topbar .logo-light', css)
+        self.assertIn('html[data-theme="dark"] #topbar .logo-dark', css)
+        self.assertNotIn("<picture><source", html)
+        self.assertIn("@keyframes sk-shimmer", css)
+        self.assertIn("prefers-reduced-motion", css)
+
     def test_brand_files_present(self) -> None:
         brand = dashboard.WEB_DIR / "assets" / "brand"
         for name in ("logo-dark.svg", "logo-light.svg", "favicon-dark.svg",
```

## Items flagged for APC AI attention

1. Decision **[D-22]** (recorded as D-21, renumbered when FUT-017 merged first) and task ID **FUT-018** were self-assigned.
2. Loom-parity gaps left intentionally: no search/`Ctrl+K` (no cross-view corpus), no
   provider strip (spool has no providers), no write CTAs (read-only constitution). If a
   command palette is ever wanted, it should *copy* CLI commands, not execute them.
3. `deck_retention` in the payload is capped at the top 30 rows (`top=30` default), so the
   deck wafer/map shows the top decks by reviews, labelled honestly; showing all 181 would
   need a payload change (out of scope, `/api` shape is frozen).
4. **Decision-ID collision, resolved at merge:** REV-007 owns D-20 and FUT-017 (merged first)
   took D-21, so this entry shipped as **D-22**; the report, status row and log entry all
   agree on that ID.
5. `&nbsp;` (and friends) still leak into *any* surface that uses the shared
   `bridge.strip_html` / `leech_doctor.strip_html_simple` — the web view now decodes them
   client-side (`tidy()`), but the curses TUI and CLI print the raw entities. A shared
   `unescape` in those helpers is the durable fix; left out of scope for this UI task.
