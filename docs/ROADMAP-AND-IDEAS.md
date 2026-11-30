# Agentic Anki Roadmap & Architecture Status

> *Phase 1, Phase 2, and Phase 3 core infrastructure are now LIVE in `~/projects/spool/`, `~/.local/share/Anki2/addons21/`, `~/.config/omarchy/plugins/local.anki/`, Neovim, Hyprland, and MCP.*

---

## Implemented & Live

| Component | Status | Location / Notes |
| :--- | :--- | :--- |
| **Official Arch Anki (`26.09.3-1`)** | LIVE | `/usr/bin/anki` (auto-updates via `omarchy update` / `yay`) |
| **AnkiConnect (`2055492159`)** | INSTALLED | `~/.local/share/Anki2/addons21/2055492159/` |
| **FSRS4Anki Helper (`759844606`)** | INSTALLED | `~/.local/share/Anki2/addons21/759844606/` |
| **Bidirectional `.cards.md` Sync** | LIVE | `anki-sync-md` (hash-skip, `<!-- status: delete -->`, Obsidian backlinks, Kokoro audio, custom models) |
| **Agentic Capture (Loom Shuttle)** | LIVE | `anki-capture` (clipboard/OCR `--ocr-lang`, vault auto-deck/domain inference, Loom Shuttle failover) |
| **Interactive Approval TUI** | LIVE | `anki-triage` (`fzf` + `bat` approve/edit/delete/sync) |
| **Loom Batch-Weave Sidecar** | LIVE | `anki-loom-batch` (`syllabus.md` + `chapters/*.md` -> single `<topic>.cards.md`) |
| **Leech Doctor Agent** | LIVE | `anki-leech-doctor` (diagnoses `tag:leech` / high-lapse cards & drafts atomic replacements) |
| **Cross-Domain Bridge Cards** | LIVE | `anki-bridge` (samples 2 distinct decks -> synthesis cards) |
| **Active Speaking & Shadowing** | LIVE | `anki-shadow` (Kokoro TTS + `pw-record`/`ffmpeg` + `whisper-cli` + Loom Shuttle feedback) |
| **Anki-Memory MCP Server** | LIVE | `anki-mcp` registered as `anki-memory` in `~/.gemini/config/mcp_config.json` & `~/.claude.json` |
| **`spool.core` Foundation Layer `[D-04]`** | LIVE (task/FUT-006) | `src/spool/core/`: single home for AnkiConnect v6 + /api/v1 clients, read-only SQLite (unicase fallback), `AnkiGateway` (live-first, SQLite fallback), paths, 4-tier map, check framework, output — see `docs/specs/phase4-core-architecture.md` |
| **`anki-stats` FSRS Retention Telemetry (FUT-006)** | LIVE (task/FUT-006) | `spool-stats`: per-deck true retention vs tier target, workload forecast, leech hotspots; `--json` |
| **`anki-doctor` Health Check (FUT-009)** | LIVE (task/FUT-006) | 11 checks, `--json`, exit 0/1/2; extensible via `core/checks.py` |
| **`anki-pull` Two-Way Sync (FUT-007/015) `[D-05]`** | LIVE (task/FUT-007) | Pulls AnkiDroid/Yomitan edits back into `.cards.md`; `anki-hash` + `anki-mod` dual-signal classification; conflict policy/fzf; `--new` imports Anki-only notes as drafts |
| **`anki-deck-merge` Tier Consolidation (FUT-012)** | LIVE (task/FUT-007) | Bucket-aware assignment to 4 FSRS tier presets + legacy preset pruning; dry-run default |
| **Omarchy Bar Widget (`local.anki`)** | LIVE | `~/.config/omarchy/plugins/local.anki/` + `spool-nudge --json` |
| **Hyprland & Neovim Bindings** | LIVE | `~/projects/spool/anki-binds.lua` & `~/.config/nvim/lua/config/keymaps.lua` (`<leader>ak`, `<leader>aK`) |

---

## Only You Can Do (Manual / Account-Gated Steps)

1. **Launch Anki GUI & Configure UI Settings**:
   * Open Anki once so it loads the newly installed **AnkiConnect** and **FSRS Helper** addons.
   * Enable native **FSRS** in *Deck Options -> FSRS* and consolidate your 30+ legacy deck presets into the 4 retention tiers (`Languages-90%`, `Technical-Active-88%`, `Polymath-Broad-82%`, `Scripture-Verbatim-92%`).
   * Optional GUI addons if you want them: **HyperTTS** (`111623432` for Modern Hebrew `he-IL` & future Arabic) and **Review Heatmap** (`1771074083`).
   * Sign in to **AnkiWeb** on Desktop + AnkiDroid/AnkiMobile.
2. **Browser Extensions (Optional for Immersion)**:
   * Install **Yomitan** (and optionally **asbplayer**) in Firefox/Chromium and point its AnkiConnect URL to `http://localhost:8765` (or the `spool-yomitan` shim on `http://localhost:8766` when Anki is closed).
