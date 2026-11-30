# DOCS-002 — usage docs for `spool-dashboard` / `spool-tui`

- **Task ID:** DOCS-002
- **Agent:** vibe
- **Commits:** `5068d88` (docs), `8faaee4` (patch export)
- **Patch:** `patch/DOCS-002-vibe-dashboard-tui-usage-docs.patch`

## Summary

The dashboard pair had only one-line command-table rows. This adds real
"how to use" documentation in both places a user looks:

- **`docs/guide/USER-GUIDE.md` — new §4.5 "Dashboards — web (`spool-dashboard`) &
  terminal (`spool-tui`)"**: launch commands and flags (`--port`, `--days`,
  `--once`; `spool-tui --print --screen VIEW`), the 7 web tabs and TUI keys
  (`1–7`, `Tab`, `r`, `q`), the shared `/api/data` payload with its full key
  shape and semantics (ratios 0–1, truncated `deck_retention`, per-section
  `error` degradation, `source`/`scheduler` badges), the read-only stance with
  the constitution pointers (human approval gate for drafts, Law 5 leech
  framing), the branding workflow (`web/assets/brand/` contract,
  `DASH-002-WEB-ASSETS-PROMPT.md`, `brand-assets-roadmap.md`,
  `./scripts/design-bundle.sh`), and troubleshooting (port busy, Anki closed,
  TUI without a TTY). The command-reference rows now link to §4.5.
- **`README.md` — new "Dashboards: web & terminal" quickstart block in §9**
  (CLI Toolkit Reference): two copy-paste commands + one-line description +
  link to USER-GUIDE §4.5 and the design-bundle script.

## Implementation

- Docs-only change; anchor links verified against the actual headings.
- Every behavior documented was verified against the code/tests this session:
  routes and flags from `dashboard.py`, payload keys from a live
  `collect_dashboard()` dump, TUI keys from `tui.py`, degradation contract
  from `dash_data.py` ("never raises") and D-11/D-12.
- `docs/tasks/status.md`: `DOCS-002` row → `done`.

## Verification

- `python3 -m unittest discover -s tests` → **Ran 80 tests … OK** (docs-only).
- Cross-checks: the §4.5 flag list matches `dashboard.build_parser()` and
  `tui.build_parser()`; the payload key list matches the live dump used for the
  DASH-002 brief; the `?days=` passthrough matches `app.js`.
- Live smoke unchanged: `spool-dashboard --port 8094` served `/`, all brand
  assets, `/favicon.ico`, `/api/health` (200) and 404 on traversal (verified
  after the DASH-002 merge).

## Diff

```diff
diff --git a/README.md b/README.md
index 654a601..b384ea4 100644
--- a/README.md
+++ b/README.md
@@ -234,6 +234,15 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep loom-style): static frontend in [`src/spool/web/`](file:///home/lukexodus/projects/spool/src/spool/web/) (brand art in `web/assets/brand/`), JSON API `/api/data` — overview KPIs, per-deck retention vs tier targets, forecast, leeches, drafts, doctor, lint |
 | `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
 
+### Dashboards: web & terminal (live telemetry, read-only)
+
+```bash
+spool-dashboard    # http://127.0.0.1:8090 — Overview/Decks/Forecast/Leeches/Drafts/Doctor/Lint, auto-refresh 10s
+spool-tui          # same data as a curses TUI (keys 1–7, Tab, r, q);  spool-tui --print --screen overview  for headless
+```
+
+Both UIs render one shared JSON payload (`GET /api/data`, built by `src/spool/dash_data.py`), served from static files in `src/spool/web/` with the brand art in `web/assets/brand/`. Full usage (flags, API shape, degradation behavior, branding workflow): [USER-GUIDE §4.5](file:///home/lukexodus/projects/spool/docs/guide/USER-GUIDE.md). To regenerate the design bundle for new artwork: `./scripts/design-bundle.sh`.
+
 ### Key Flags & Environment Variables
 
 * **`anki-capture`**:
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 70c07fb..39f48a9 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -83,8 +83,8 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
 | `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
 | `spool-due` | due count on `spool.core` (`--json`); canonical successor of legacy `anki-due` (widget now prefers `spool-nudge`) | read-only |
-| `spool-dashboard` | web dashboard at `http://127.0.0.1:8090` — static UI from `src/spool/web/` (logo/favicon/glyphs in `web/assets/brand/`), data via `/api/data`: KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint, auto-refresh every 10 s | read-only |
-| `spool-tui` | the same dashboard as a curses TUI (1–7 views, `r` refresh, `q` quit; `--print` headless frame) | read-only |
+| `spool-dashboard` | web dashboard at `http://127.0.0.1:8090` — see [§4.5](#45-dashboards--web-spool-dashboard--terminal-spool-tui): 7 tabs, `/api/data` auto-refresh every 10 s, static UI from `src/spool/web/` | read-only |
+| `spool-tui` | same payload as a curses TUI (1–7 views, `Tab`, `r`, `q`; `--print --screen` headless) — [§4.5](#45-dashboards--web-spool-dashboard--terminal-spool-tui) | read-only |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
@@ -162,6 +162,30 @@ note.mod <= stored anki-mod?               │
 
 Every read goes: AnkiConnect live (1s timeout) → SQLite-RO → `source: none`. The Omarchy bar widget, `spool-stats`, `spool-doctor`, and `spool-pull` all behave identically with Anki closed.
 
+### 4.5 Dashboards — web (`spool-dashboard`) & terminal (`spool-tui`)
+
+Both render **one shared payload** (`src/spool/dash_data.py::collect_dashboard` → `GET /api/data`), so they can never disagree. Both are strictly **read-only**.
+
+```bash
+spool-dashboard                          # http://127.0.0.1:8090   (alias: anki-dashboard)
+spool-dashboard --port 8091 --days 60    # different port / revlog window
+spool-dashboard --once                   # serve a single request, then exit (smoke test)
+spool-tui                                # curses dashboard        (alias: anki-tui)
+spool-tui --print --screen leeches       # headless frame, for scripts/logs
+```
+
+**Web UI** — tabs `1..7` / click: **Overview** (KPIs: due, new, cards, drafts, leeches, doctor fail, lint err/warn; top-12 retention vs tier target; doctor; forecast), **Decks**, **Forecast** (7-day workload), **Leeches**, **Drafts**, **Doctor**, **Lint**. The page polls `/api/data` every 10 s (plus `?days=N`), shows a source/scheduler badge (`ankiconnect`/`sqlite-ro`, `fsrs`), and each section degrades independently with an error chip when Anki is closed. Routes: `/` (static UI from `src/spool/web/`), `/api/data`, `/api/health`, `/favicon.ico`. Serving is path-traversal-guarded; if `web/` is missing the server falls back to a tiny inline page that still serves the JSON API.
+
+**TUI** — keys `1`–`7` switch views, `Tab` cycles, `r` refresh, `q` quit; `--print [--screen VIEW]` renders one frame without a TTY (used by tests and scripts). Views mirror the web tabs.
+
+**Constitution pointers in the UI** (pinned by tests): drafts render as *“approve via spool-triage · sync via spool-sync-md”* (human approval gate, LEARNING-CONSTITUTION §1), and the leeches views carry the Law 5 framing — *leech = card-design/comprehension bug, not learner failure — diagnose & repair via `spool-leech-doctor`*.
+
+**API** — `GET /api/data?days=30` returns one JSON document: `{generated_at, source, scheduler, tiers, nudge{due, running, leeches[], retention_alerts[], window_days}, stats{total_cards, due_now, new_now, deck_retention[], deck_retention_total, forecast[]}, doctor{counts, results[]}, lint{counts, files, cards, top[]}, drafts{files, drafts, approved, unsynced_approved, top[]}}`. Retention values are ratios 0–1; `deck_retention` is truncated (`deck_retention_total` is the real count). Never raises — a failing section arrives with an `error` key.
+
+**Branding / custom assets** — replace files in `src/spool/web/assets/brand/` (contract: exact file names `logo|favicon|icon`-`{dark,light}.svg` + `glyphs.svg` with pinned symbol ids — enforced by `tests/test_dashboard.py`; rules + palette in `brand-notes.md` there). The design brief is `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md`; future icon packs are specced in `docs/specs/brand-assets-roadmap.md`; pack a fresh designer bundle with `./scripts/design-bundle.sh` → `bundles/design-bundle-*.tar.gz`.
+
+**Troubleshooting** — port busy → `--port`; Anki closed → page/TUI still load, sections show error chips and `source: sqlite-ro`/`none`; TUI over SSH without a TTY → use `--print`.
+
 ## 5. Troubleshooting
 
 | Symptom | First move |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 08a4ed9..d4b2682 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -72,6 +72,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
 | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
 | DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
+| DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 

```

## Notes for APC AI

- If the dashboard gains tabs (Pack A glyphs land), §4.5's tab list and the
  README quickstart should be updated in the same commit as the feature.
