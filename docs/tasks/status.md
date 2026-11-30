# Task Status — Spool

Live tracker of what is **implemented, verified, and live** right now vs. what is planned next (`docs/tasks/high-level-tasks.md`).

**Status values:** `open` | `in-progress` | `blocked` | `needs-review` | `done`

---

## Phase 0 & 1 — Foundation, Packaging & Core Sync (`done`)

| ID | Task | Status | Notes |
| :--- | :--- | :--- | :--- |
| ARCH-001 | Migrate Anki to official Arch `extra/anki` (`26.09.3-1`) | `done` | `/usr/bin/anki`, auto-updates via `omarchy update` / `yay` |
| ARCH-002 | Initialize APC project repo (`~/projects/spool`) | `done` | `pyproject.toml`, `src/spool/`, `tests/`, git `main` |
| ADDON-001 | Install & fix AnkiConnect (`2055492159`), FSRS Helper (`759844606`), HyperTTS (`111623432`) | `done` | Fixed `meta.json` `"config": {}` & HyperTTS `sentry_sdk` Arch Python 3.14 `eventlet` guard |
| DECK-001 | Reorganize 15,826 cards into 4-tier FSRS hierarchy | `done` | `CVG::*`, `Languages::*`, `Scriptures::*`, `Tech::*`; 7 empty legacy trees deleted |
| CORE-001 | `anki-sync-md` (`src/spool/sync_md.py`) | `done` | Bidirectional `.cards.md` <-> AnkiConnect, `anki-hash` skip, `<!-- status: delete -->`, `--delete-superseded`, Obsidian `obsidian://open` backlinks, Kokoro TTS, custom models |
| CORE-002 | `anki-capture` (`src/spool/capture.py`) | `done` | Loom Shuttle (`cl-shuttle` -> `cg-shuttle` -> `ds-shuttle` -> `none`), `--headless`/`--no-headless` (`False` default), `--ocr-lang`, `--pick` (`fzf`), vault auto-deck/domain inference |
| CORE-003 | Offline `unittest` suite (`tests/test_anki_toolkit.py`) | `done` | 4/4 tests passing with mock AnkiConnect + mock Loom Shuttle failover |

---

## Phase 2 — Daily Multipliers & Desktop Ergonomics (`done`)

| ID | Task | Status | Notes |
| :--- | :--- | :--- | :--- |
| UX-001 | `anki-triage` (`src/spool/triage.py`) | `done` | Interactive `fzf` + `bat` TUI (`Enter`/`Ctrl-A`, `Ctrl-Y` approve all, `Ctrl-E`, `Ctrl-D`, `Ctrl-S`), `--list`, `--approve-all` |
| UX-002 | `anki-hub` (`src/spool/hub.py`) | `done` | Unified `fzf` command palette across all toolkit actions |
| LOOM-001 | `anki-loom-batch` (`src/spool/loom_batch.py`) | `done` | Syllabus-aware Loom `weave` topic -> single `<topic>.cards.md` (with `fzf` topic picker) |
| DESK-001 | Hyprland bindings (`hypr/anki-binds.lua`) | `done` | Fixed `anki %f` bug; added `SUPER+CTRL+ALT+K`, `SUPER+CTRL+SHIFT+K`, `SUPER+SHIFT+ALT+K` |
| DESK-002 | Omarchy bar widget (`local.anki`) + `anki-due --json` | `done` | Live AnkiConnect + read-only SQLite fallback |
| EDIT-001 | Neovim keymaps (`<leader>ak`, `<leader>aK`) | `done` | Visual selection & current buffer sidecar capture |

---

## Phase 3 — Agentic & Polymath Frontier (`done` v1 / `open` enhancements)

| ID | Task | Status | Notes |
| :--- | :--- | :--- | :--- |
| AGT-001 | `anki-leech-doctor` (`src/spool/leech_doctor.py`) | `done` | Diagnoses `tag:leech` / high-lapse cards & drafts replacements |
| AGT-002 | `anki-bridge` (`src/spool/bridge.py`) | `done` | Cross-domain Polymath synthesis cards from 2 distinct decks |
| AGT-003 | `anki-shadow` (`src/spool/shadow.py`) | `done` | Kokoro TTS + `pw-record` + `ffmpeg` + `whisper-cli` + Loom Shuttle feedback |
| MCP-001 | `anki-mcp` (`src/spool/mcp_server.py`) | `done` | Registered as `anki-memory` in `~/.gemini/config/mcp_config.json` & `~/.claude.json` |
| SPLIT-001 | Split 8 bloated `Books`/`Proverbs` notes into 41 atomic cards | `done` | Synced from `~/Documents/Knowledge/Flashcards/anki-bloated-splits.cards.md` |
| SCRAPE-001 | `anki-summrize` (`src/spool/summrize.py`, `summrize_parser.py`, `apkg_export.py`) | `done` | Resumable, idempotent Summrize.com scraper (131 books, 3,541 cards) + `.cards.md` / `--sync` / `--apkg`; see [report](file:///home/lukexodus/projects/spool/docs/reports/SCRAPE-001-gemini-summrize-scraper.md) |
| PROF-001 | `anki-profile` (`src/spool/profiles.py`, `profile_compiler.py`, `profile_adapter.py`) | `done` | Declarative Anki Study Profile manager, compiler, constitutional validator & `/api/v1` + SQLite-RO adapter; see [report](file:///home/lukexodus/projects/spool/docs/reports/PROF-001-gemini-study-profiles.md) |

---

## Phase 4 — Analytics Foundation & Backlog

| ID | Task | Status | Notes |
| :--- | :--- | :--- | :--- |
| FUT-006 | `spool-stats` FSRS retention telemetry (`src/spool/stats.py` + `src/spool/core/`) | `done` | Per-deck true retention vs tier target, workload forecast, leech hotspots; `--json`; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
| FUT-009 | `spool-doctor` health check (`src/spool/doctor.py` on `core/checks.py`) | `done` | 11 checks (AnkiConnect, DB, FSRS, addons, tier drift, profiles, drafts, unsynced, MCP, desktop); `--json`, exit 0/1/2; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
| FUT-007 | `spool-pull` two-way Anki → Markdown (`src/spool/pull.py`) | `done` | Classifies in_sync/anki_changed/md_changed/conflict per card (anki-hash + new anki-mod directive in sync_md); `--new` imports Anki-only notes as drafts; check-only default, `--apply`, `--on-conflict`, `--interactive`; live + SQLite-RO; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
| FUT-012 | `spool-deck-merge` tier consolidation (`src/spool/deck_merge.py`) | `done` | Bucket-aware assignment to 4 FSRS tier presets (per-language FSRS isolation preserved), legacy preset pruning; dry-run default, `--apply`/`--prune` need live Anki; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
| FUT-015 | Sync conflict handling in `spool-pull` | `done` | `--on-conflict skip|pull|push` policy + `--interactive` fzf picker per conflicting card; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
| DOCS-001 | Documentation pass: User Guide, context refresh, roadmap sync, installer | `done` | `docs/guide/USER-GUIDE.md` (daily loop + how-it-works), `complete-context.md` rewritten (real objectives/architecture/risks), `high-level-tasks.md` + `ROADMAP-AND-IDEAS.md` extended to FUT-015, README links fixed, `scripts/install-bin.sh`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-001-vibe-user-guide-context-refresh.md) |
| FUT-014 | MCP write/read tools on `anki-mcp` (`src/spool/mcp_server.py`) | `done` | +8 tools (list/approve/delete drafts, capture_text, leech_report, stats_summary, doctor_report); drafts stay `status: draft` (human gate); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
| FUT-005 | Vault context injection in `anki-leech-doctor` (`--vault-context`) | `done` | ripgreps vaults for each leech's key terms, injects personal-note snippets into the Loom prompt; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
| FUT-008 | Card quality linter `spool-lint` (`src/spool/lint.py`) + doctor `card-quality` check | `done` | 8 constitution-grounded rules (L1–L8); `--json`, exit 1 on errors; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
| FUT-003 | Leech sweep tooling `spool-leech-sweep` (`src/spool/leech_sweep.py`) | `done` | Deck-filtered hotspot report (live+SQLite), `--doctor` redraft with `--vault-context`, `--suspend-new --apply` (dry-run default); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
| FUT-010 | Bar nudges via `spool-nudge` + Omarchy widget | `done` | `spool-nudge --json` = due + leech hotspots + retention alerts; widget `omarchy/local.anki/BarWidget.qml` (deployed to `~/.config/omarchy/plugins/local.anki/`) shows ⚠ badge, falls back to `anki-due --json`; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
| FUT-011 | `spool-review` terminal review TUI (`src/spool/review.py`) | `done` | Due cards via live/SQLite, grades through AnkiConnect `answerCards` (verified supported), `--list --json` read-only; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
| FUT-013 | `spool-yomitan` AnkiConnect shim on :8766 (`src/spool/yomitan.py`) | `done` | Yomitan `addNote`/`multi` → `status: draft` blocks in the inbox (no anki-id; sync creates real notes); other actions get canned replies; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
| FUT-001 | `spool-loom-hook` (`src/spool/loom_hook.py`) | `done` | one-shot topic-dir hook into loom-batch + `--watch` polling mode; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
| FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
| OPS-001 | Merge-readiness verification + `spool-due` core migration + packaging guards | `done` | `src/spool/due.py` (spool-due, NO anki-due alias — installer must not clobber legacy file), `tests/test_packaging.py` guards (entrypoints↔installer↔hub↔bundle), pull live-timeout fix (52s bulk fetch OK), bundle profile completed with all modules; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-001-vibe-merge-readiness-spool-due.md) |
| DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
| DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
| DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
| OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
| REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
| REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
| REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
| REV-004 | Apply neon round-4 review (stale anki-mod, sync atomicity, capture/summrize human-gate, tier epsilon callers, offline schema in core, script/test hardening) | `done` | 101/101 tests OK; decision **D-16**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-004-vibe-neon-round4-fixes.md) |
| REV-005 | Apply neon round-5 review (capture bootstrap blocker, replaces-nid allowlist, append metadata stamping, suspended-leech visibility, --- escaping, \x1f deck names, MCP url/db_path guards, AF-name tier routing) | `done` | 114/114 tests OK; decision **D-17**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-005-vibe-neon-round5-fixes.md) |
| REV-006 | Apply neon round-6 review (unsuspend-on-approve + status in hash, mid-file crash flush, summrize/capture directive-injection strips, pull rebuild/robustness, leech whole-tag, shadow -l/rc, gateway substring + due_note_rows, hub --help, bulk-approve confirmation) | `done` | 128/128 tests OK after master merge; decision **D-18**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-006-vibe-neon-round6-fixes.md) |
| DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
| FUT-016 | Unified umbrella CLI: `spool <command> [args...]` (loom-style), e.g. `spool tui`, `spool dashboard`, `spool stats --json` | `done` | `src/spool/cli.py` dispatches to the same module `main()` as every `spool-*`/`anki-*` binary (identical flags/exit codes; `spool <cmd> --help` passes through); registered in `pyproject.toml` (`spool = "spool.cli:main"`), `install-bin.sh` (`cli.py:spool`, symlink-only, never clobbers), `apc-bundle.sh` PROFILE_DEV; packaging guards + 4 new `UmbrellaCliTests`; decision **D-19** (renumbered from D-18 at merge — REV-006 took D-18); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-016-vibe-umbrella-cli.md) |
| FUT-018 | Loom-family redesign of the web dashboard (rail, top bar, cards, tier ladder + deck wafer, segmented filters, deep links, theme toggle) — spool data, loom DNA | `done` | `src/spool/web/{index.html,styles.css,app.js}` rewritten (zero-dep, ~600 lines): icon rail with live badges, top bar (source pill, 7/30/90d window, refresh, auto/dark/light theme), serif page heads, boxed cards, tier ladder + 120-dot deck wafer, `█░`-style bars with target ticks, sparklines, segmented tier/doctor filters, `/#view` deep links, `updated Ns ago` freshness, degraded banner; read-only (no write affordances); +1 `test_loom_shell_structure`; 134/134 tests OK; screenshot-verified light+dark in headless Chromium; round 4: theme-aware lockup (both logos shipped, CSS picks by prefers-color-scheme and html[data-theme]) so light mode is readable; round 3: loading skeleton per view on first paint (`aria-busy`, reduced-motion aware), `connecting…`/`updating…` states, stale-dim refresh instead of blanking; round 2 (operator report): viewport containment (minmax(0,1fr) track, wrapping leech/doctor/lint columns, ladder meta no longer clipped) + quiet polling (AbortController, banner only after 2 consecutive failures); decision **D-22**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-018-vibe-loom-web-ui.md) |

### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`

| ID | Idea |
| :--- | :--- |
| FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS (ops: download models into `~/Software/TTS/whisper-models/`, add HyperTTS profiles — no code) |

Architecture for all Phase 4+ work: `src/spool/core/` (see `docs/specs/phase4-core-architecture.md`, `[D-04]`).
