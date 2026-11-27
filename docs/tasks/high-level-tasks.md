# High-Level Tasks & Future Roadmap — Anki Forge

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
| `FUT-004` | **Polyglot Audio & Multilingual Whisper** | Add Japanese/Mandarin Whisper models to `~/tts/whisper-models/` for `anki-shadow`, plus HyperTTS batch profiles for Modern Hebrew (`he-IL`) and future Arabic. |
| `FUT-005` | **Vault-Wide Context Injection for Leech Doctor** | Have `anki-leech-doctor` search `~/Documents/Knowledge/Vaults/` with `ripgrep` for matching concepts and feed that personal note context into Loom Shuttle's diagnosis. |
| `FUT-006` | **FSRS Analytics & Retention Telemetry** | Add a CLI/MCP tool querying `revlog` (read-only SQLite) to report true retention per tier (`Languages-90%`, `Technical-Active-88%`, `Polymath-Broad-82%`, `Scripture-92%`), daily review time forecast, and leech hotspots. |
| `FUT-007` | **Two-Way Anki $\rightarrow$ Markdown Sync (`anki-pull`)** | Pull edits or new cards created on mobile (AnkiDroid) / Yomitan / asbplayer back into `.cards.md` files in `~/Documents/Knowledge/Flashcards/` so Markdown remains the true canonical archive. |
| `FUT-008` | **Smart Card Quality Linter** | Pre-sync validator in `anki-sync-md` / `anki-triage` flagging overly long answers, multi-fact questions, missing context, or duplicate concepts before they enter Anki. |
