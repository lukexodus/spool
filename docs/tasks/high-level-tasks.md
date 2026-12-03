# High-Level Tasks & Future Roadmap — Spool

This document logs **completed architecture** and **future feature ideas / integration tracks** (ready to share with another AI for brainstorming or APC delegation).

---

## Completed Foundation (Phases 0–3)
- **Markdown-First Source of Truth**: `.cards.md` files in `~/Documents/Knowledge/Flashcards/` and sidecar `.cards.md` in `~/Documents/Knowledge/Vaults/` (`cvg`, `Luke's Dev`, `@CA`, `Luke's`).
- **Loom Shuttle Integration**: Zero-API-cost drafting via `cl-shuttle` $\rightarrow$ `cg-shuttle` $\rightarrow$ `ds-shuttle` (`headless=False` default, PUA/UI chrome sanitizer).
- **Zero-Path-Typing CLI + TUI**: `anki-hub`, `anki-triage` (`fzf`+`bat`, `--approve-all`), `anki-capture --pick`, `anki-loom-batch`, `anki-sync-md` (`--pick`, `--delete-superseded`, `anki-hash`, Kokoro ONNX audio, Obsidian backlinks).
- **Desktop & Agent Ecosystem**: Hyprland bindings, Omarchy `local.anki` bar widget, Neovim `<leader>ak`/`<leader>aK`, and `anki-memory` MCP server.

---

## Future Backlog & Candidate Improvements (Phase 4+)

| ID | Idea / Feature | Description & Value |
| :--- | :--- | :--- |
| `FUT-001` | **Loom Direct Integration (Event / Hook / `loom-pipeline`)** | Trigger `anki-loom-batch` automatically after `loom weave` completes a topic or `export_to_vault.py` exports to `Knowledge/Vaults`, without merging the two repos. |
| `FUT-002` | **Native Image Occlusion Pipeline** | Capture diagrams from `loom tapestry` or `grim`/`slurp` screenshots and auto-generate Anki native Image Occlusion notes (or bounding-box masks via OCR/vision). |
| `FUT-003` | **English Vocabulary Leech Sweep** | Run `anki-leech-doctor` over the ~285 high-lapse GRE/SAT cards in `Languages::English-Vocabulary` (and optionally suspend the ~4,400 unseen `new` cards). |
| `FUT-004` | **Polyglot Audio & Multilingual Whisper** | Add Japanese/Mandarin Whisper models to `~/Software/TTS/whisper-models/` for `anki-shadow`, plus HyperTTS batch profiles for Modern Hebrew (`he-IL`) and future Arabic. |
| `FUT-005` | **Vault-Wide Context Injection for Leech Doctor** | Have `anki-leech-doctor` search `~/Documents/Knowledge/Vaults/` with `ripgrep` for matching concepts and feed that personal note context into Loom Shuttle's diagnosis. |
| `FUT-006` | **FSRS Analytics & Retention Telemetry** | Add a CLI/MCP tool querying `revlog` (read-only SQLite) to report true retention per tier (`Languages-90%`, `Technical-Active-88%`, `Polymath-Broad-82%`, `Scripture-92%`), daily review time forecast, and leech hotspots. |
| `FUT-007` | **Two-Way Anki $\rightarrow$ Markdown Sync (`anki-pull`)** | Pull edits or new cards created on mobile (AnkiDroid) / Yomitan / asbplayer back into `.cards.md` files in `~/Documents/Knowledge/Flashcards/` so Markdown remains the true canonical archive. |
| `FUT-008` | **Smart Card Quality Linter** | Pre-sync validator in `anki-sync-md` / `anki-triage` flagging overly long answers, multi-fact questions, missing context, or duplicate concepts before they enter Anki. |
| `FUT-009` | **`spool-doctor` Health Check** | One-shot 10-check stack report (AnkiConnect liveness, collection DB, FSRS scheduler, addons, tier drift, profiles, drafts, unsynced-approved, MCP registration, desktop binds); `--json`, exit 0 (no FAIL) / 1 (FAIL) / 2 (nothing ran); extensible via `src/spool/core/checks.py`. |
| `FUT-010` | **Smart Scheduling Nudges (Bar Widget)** | Predicted-lapse warnings surfaced in the Omarchy `local.anki` bar widget, fed by `anki-stats --json` (beyond today's due counts). |
| `FUT-011` | **`spool-review` Desktop Review TUI** | Lightweight keyboard review of due cards (grading, lapses, lapse predictions) without opening the Anki GUI. |
| `FUT-012` | **Deck Consolidation (`spool-deck-merge`)** | Bucket-aware consolidation of all decks onto the 4 FSRS tier presets; per-language `AF:` preset isolation preserved; prune legacy presets; dry-run default, `--apply` requires live Anki. |
| `FUT-013` | **`spool-yomitan` Browser Mining** | Route Yomitan / asbplayer AnkiConnect captures into `.cards.md` drafts with vault backlinks (builds on FUT-007's `--new`). |
| `FUT-014` | **MCP Write Tools** | Expose capture / triage / leech-doctor as write tools through `anki-mcp` so agents can draft cards directly (human-gated). |
| `FUT-015` | **Sync Conflict Resolution** | `anki-pull --on-conflict skip|pull|push` + `--interactive` fzf picker for cards changed on both sides. |
| `FUT-016` | **Unified `spool` umbrella CLI** | Loom-style `spool <command> [args...]` (`spool tui`, `spool dashboard`, …) dispatching to the existing per-tool `main()`s, alongside the `spool-*`/`anki-*` binaries — stdlib-only, no new deps. |
| `FUT-017` | **Loom-grade visual `spool-tui`** | Rebuild the curses TUI with loom-TUI-grade visuals — boxed panels, unicode bars/sparklines, status glyphs, 256-color amber theme — while staying stdlib-only (operator decision vs adopting Textual). |
| `FUT-018` | **Loom-family web dashboard** | Redesign `src/spool/web/` with loom's UI characteristics (icon rail, top bar, cards, tier ladder, deck wafer, segmented filters, deep links) while keeping spool's read-only, telemetry-first flow and zero-dep constraint. |
| `FUT-019` | **Dashboard load budget** | Measure `/api/data` against the real collection, cut the dominant cost, and gate it: per-section cache with stale-while-revalidate + single-flight, `?fast=1` non-blocking first paint, `Server-Timing`/`X-Cache`/`ETag`→304, client pending/skeleton state machine, `scripts/perf-dashboard.py` harness and `tests/test_perf_budget.py` budgets. | `done` |
| `FUT-020` | **One vault scan** | Share a single `VaultScan` (file list + mtime-keyed text/parse/cards) across lint, drafts and the three vault-walking doctor checks instead of four independent globs and 3× re-parsing. | `done` |
| `FUT-021` | **Instant TUI first frame** | Render the curses TUI from the section cache instead of blocking on the full collection: `◐ collecting …` frame in 0.2s, background warm, 2s tick until sections land. | `done` |
| `GUARD-001` | **Antigravity guardrails & CI hygiene auditor** | Add stdlib-only `scripts/audit_hygiene.py` wired into `scripts/run-tests.sh`, `.agents/` hooks & directory `AGENTS.md` micro-rules (`src/spool/`, `tests/`), and `tests/test_hygiene.py` enforcing stdlib-only, theme palette (`#e2552d` ban), zero remote URLs, and anti-cheat AST checks. | `done` |
| `DASH-006` | **Dashboard & Curses TUI Section 1 residual closure** | Wire `tools.svg` & SVG theme/refresh icons, `aria-current="page"`, `:focus-visible`, `1–7` keycaps & `?` modal, `Untiered` tier filter, compact Overview summary cards, Forecast `Upcoming 7-day load` + steady-state sparkline split, Decks sort, Lint pagination, and TUI `"Scriptures"` width (`<10`) + dynamic width columns. | `done` |
| `LOOP-001` | **Closed-loop Spool <-> Loom mastery engine** | Bridge live FSRS retention & high-lapse lemmas between Spool (read-only SQLite + `.cards.md`) and Loom (`weave` calibration, `braid` recycling, Law 5 visual leech drafts keeping §1 human approval gate). | `done` |
| `SPOOL-UX-001` | **Backlog Burn-Down Simulator & Read-Only Copy-CLI / `obsidian://open` bridges** | Zero-dep client-side Backlog Burn-Down Simulator sliders in Forecast tab + 1-click Copy CLI (`spool-leech-doctor --note <id>`, `spool-lint --file <f>`) and `obsidian://open` links. | `done` |
