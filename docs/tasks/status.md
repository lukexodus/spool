# Task Status — Anki Forge

Live tracker of what is **implemented, verified, and live** right now vs. what is planned next (`docs/tasks/high-level-tasks.md`).

**Status values:** `open` | `in-progress` | `blocked` | `needs-review` | `done`

---

## Phase 0 & 1 — Foundation, Packaging & Core Sync (`done`)

| ID | Task | Status | Notes |
| :--- | :--- | :--- | :--- |
| ARCH-001 | Migrate Anki to official Arch `extra/anki` (`26.09.3-1`) | `done` | `/usr/bin/anki`, auto-updates via `omarchy update` / `yay` |
| ARCH-002 | Initialize APC project repo (`~/projects/anki-forge`) | `done` | `pyproject.toml`, `src/anki_forge/`, `tests/`, git `main` |
| ADDON-001 | Install & fix AnkiConnect (`2055492159`), FSRS Helper (`759844606`), HyperTTS (`111623432`) | `done` | Fixed `meta.json` `"config": {}` & HyperTTS `sentry_sdk` Arch Python 3.14 `eventlet` guard |
| DECK-001 | Reorganize 15,826 cards into 4-tier FSRS hierarchy | `done` | `CVG::*`, `Languages::*`, `Scriptures::*`, `Tech::*`; 7 empty legacy trees deleted |
| CORE-001 | `anki-sync-md` (`src/anki_forge/sync_md.py`) | `done` | Bidirectional `.cards.md` <-> AnkiConnect, `anki-hash` skip, `<!-- status: delete -->`, `--delete-superseded`, Obsidian `obsidian://open` backlinks, Kokoro TTS, custom models |
| CORE-002 | `anki-capture` (`src/anki_forge/capture.py`) | `done` | Loom Shuttle (`cl-shuttle` -> `cg-shuttle` -> `ds-shuttle` -> `none`), `--headless`/`--no-headless` (`False` default), `--ocr-lang`, `--pick` (`fzf`), vault auto-deck/domain inference |
| CORE-003 | Offline `unittest` suite (`tests/test_anki_toolkit.py`) | `done` | 4/4 tests passing with mock AnkiConnect + mock Loom Shuttle failover |

---

## Phase 2 — Daily Multipliers & Desktop Ergonomics (`done`)

| ID | Task | Status | Notes |
| :--- | :--- | :--- | :--- |
| UX-001 | `anki-triage` (`src/anki_forge/triage.py`) | `done` | Interactive `fzf` + `bat` TUI (`Enter`/`Ctrl-A`, `Ctrl-Y` approve all, `Ctrl-E`, `Ctrl-D`, `Ctrl-S`), `--list`, `--approve-all` |
| UX-002 | `anki-hub` (`src/anki_forge/hub.py`) | `done` | Unified `fzf` command palette across all toolkit actions |
| LOOM-001 | `anki-loom-batch` (`src/anki_forge/loom_batch.py`) | `done` | Syllabus-aware Loom `weave` topic -> single `<topic>.cards.md` (with `fzf` topic picker) |
| DESK-001 | Hyprland bindings (`hypr/anki-binds.lua`) | `done` | Fixed `anki %f` bug; added `SUPER+CTRL+ALT+K`, `SUPER+CTRL+SHIFT+K`, `SUPER+SHIFT+ALT+K` |
| DESK-002 | Omarchy bar widget (`local.anki`) + `anki-due --json` | `done` | Live AnkiConnect + read-only SQLite fallback |
| EDIT-001 | Neovim keymaps (`<leader>ak`, `<leader>aK`) | `done` | Visual selection & current buffer sidecar capture |

---

## Phase 3 — Agentic & Polymath Frontier (`done` v1 / `open` enhancements)

| ID | Task | Status | Notes |
| :--- | :--- | :--- | :--- |
| AGT-001 | `anki-leech-doctor` (`src/anki_forge/leech_doctor.py`) | `done` | Diagnoses `tag:leech` / high-lapse cards & drafts replacements |
| AGT-002 | `anki-bridge` (`src/anki_forge/bridge.py`) | `done` | Cross-domain Polymath synthesis cards from 2 distinct decks |
| AGT-003 | `anki-shadow` (`src/anki_forge/shadow.py`) | `done` | Kokoro TTS + `pw-record` + `ffmpeg` + `whisper-cli` + Loom Shuttle feedback |
| MCP-001 | `anki-mcp` (`src/anki_forge/mcp_server.py`) | `done` | Registered as `anki-memory` in `~/.gemini/config/mcp_config.json` & `~/.claude.json` |
| SPLIT-001 | Split 8 bloated `Books`/`Proverbs` notes into 41 atomic cards | `done` | Synced from `~/Documents/Knowledge/Flashcards/anki-bloated-splits.cards.md` |
| SCRAPE-001 | `anki-summrize` (`src/anki_forge/summrize.py`, `summrize_parser.py`, `apkg_export.py`) | `done` | Resumable, idempotent Summrize.com scraper (131 books, 3,541 cards) + `.cards.md` / `--sync` / `--apkg`; see [report](file:///home/lukexodus/projects/anki-forge/docs/reports/SCRAPE-001-gemini-summrize-scraper.md) |
| PROF-001 | `anki-profile` (`src/anki_forge/profiles.py`, `profile_compiler.py`, `profile_adapter.py`) | `done` | Declarative Anki Study Profile manager, compiler, constitutional validator & `/api/v1` + SQLite-RO adapter; see [report](file:///home/lukexodus/projects/anki-forge/docs/reports/PROF-001-gemini-study-profiles.md) |

---

## Phase 4 — Future Backlog & Improvement Ideas (`open`)

See `docs/tasks/high-level-tasks.md` and `docs/ROADMAP-AND-IDEAS.md` for full details on upcoming tracks (`FUT-001` through `FUT-008`).
