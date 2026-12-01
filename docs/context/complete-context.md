# Complete Context — Spool

Welcome to Spool. This document is the primary orientation file for both
the APC AI (Analyzer, Planner, Controller) and all local coding agents. Read this
before reading individual task specs.

---

## 1. What this project is

**Spool** (formerly `anki-forge`) is a markdown-first, Loom-powered agentic
spaced-repetition suite for Arch Linux + Omarchy Quattro. Markdown `.cards.md`
files under `~/Documents/Knowledge/` are the **canonical archive** of all
flashcards; Anki is the review runtime, reached strictly through AnkiConnect
(writes) or read-only SQLite (reads when Anki is closed).

### Core Objectives
1. **Primary Goal:** Keep a single human-approved Markdown source of truth for
   15k+ flashcards across four domains (`CVG::*`, `Languages::*`, `Tech::*`,
   `Scriptures::*`), with zero-API-cost LLM drafting (Loom Shuttle), a strict
   human approval gate, and bidirectional Anki synchronization.
2. **Success Metrics:** (a) every approved `.cards.md` card is provably synced
   (`anki-hash`/`anki-mod` directives); (b) per-tier FSRS true retention holds
   at target (Languages 90%, Tech 88%, Scriptures 92%, CVG 82%) — measurable via
   `spool-stats`; (c) the whole stack passes `spool-doctor` clean.
3. **Key Constraints:** Arch `extra/anki` (`26.09.3-1`) with native FSRS;
   AnkiConnect (`2055492159`) on `127.0.0.1:8765` for all writes; stdlib-only
   Python (`>=3.11`), no runtime dependencies; offline-capable (SQLite-RO
   fallback) for all reads; pedagogy governed by `docs/specs/LEARNING-CONSTITUTION.md`
   (`[P1–P24]`, Understand-Before-Memorize, human approval gate).

---

## 2. System Architecture & Components

Layered (see `docs/specs/phase4-core-architecture.md` `[D-04]`):

```text
CLI layer      `spool <command>` umbrella (src/spool/cli.py, loom-style) over spool-hub
               (fzf palette) + 25 spool-*/anki-* commands (--json) — same module main()s
feature layer  pure computations (retention math, merge plans, HTML<->MD)
core layer     src/spool/core/ — the ONLY place that touches Anki or paths
                 anki_connect.py | sqlite_ro.py | anki_gateway.py
                 paths.py | tiers.py | checks.py | output.py | models.py
desktop        Hyprland binds, Omarchy local.anki bar widget, Neovim keymaps
agents         anki-memory MCP server (anki-mcp) for coding agents
```

Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):

| Module | Command | Role |
| :--- | :--- | :--- |
| `sync_md.py` | `spool-sync-md` | Push approved `.cards.md` → Anki; stamps `anki-id`/`anki-hash`/`anki-mod`; Kokoro TTS; Obsidian backlinks |
| `capture.py` | `spool-capture` | Clipboard/stdin/OCR/vault note → draft cards via Loom Shuttle (`cl-`→`cg-`→`ds-` failover) |
| `triage.py` | `spool-triage` | fzf + bat approval TUI for `status: draft` |
| `loom_batch.py` | `spool-loom-batch` | `loom weave` topic dir → one deduplicated `.cards.md` |
| `pull.py` | `spool-pull` | Two-way sync: pull Anki-side edits back; classify in_sync/anki_changed/md_changed/conflict (`[D-05]`) |
| `stats.py` | `spool-stats` | FSRS retention telemetry, workload forecast, leech hotspots |
| `doctor.py` | `spool-doctor` | 11-check health report (exit 0/1/2) |
| `deck_merge.py` | `spool-deck-merge` | Consolidate decks onto 4 FSRS tier presets; prune legacy |
| `profiles.py` + `profile_compiler.py` + `profile_adapter.py` | `spool-profile` | Declarative study profiles (`AF:` managed presets, per-language FSRS buckets) |
| `leech_doctor.py` | `spool-leech-doctor` | Diagnose/redraft leeches |
| `bridge.py` | `spool-bridge` | Cross-domain synthesis cards |
| `shadow.py` | `spool-shadow` | Speaking drills (Kokoro TTS + pw-record + whisper-cli) |
| `summrize.py` + `summrize_parser.py` + `apkg_export.py` | `spool-summrize` | Summrize.com scraper → cards |
| `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
| `hub.py` | `spool-hub` | fzf command palette over all tools |

- **`tests/`**: hermetic unittest suite (199 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
- **`docs/`**: context, tasks, decisions, reports, guides, specs.
- **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`), `run-tests.sh` (parallel dev-loop test runner — canonical verification stays `python3 -m unittest discover -s tests`).

---

## 3. Data Sources, Interfaces, and External Contracts

- **`.cards.md` format** (canonical): YAML frontmatter (`deck`, `tags`, `status:
  draft|approved|suspend|delete`, `model`, `audio`, `source`) + blocks separated
  by `---`. Directives: `<!-- anki-id -->`, `<!-- anki-hash -->` (sync-skip
  signal), `<!-- anki-mod -->` (pull signal, `[D-05]`). Models: `Basic` (`Q:`/`A:`),
  `Cloze` (`{{c1::…}}` + `Extra:`), custom via `FieldName:` headers. Full spec:
  README §6.
- **Loom Shuttle contract** (`CONTRACT v1.1`): external `loom` repo's shuttles
  (`cl-shuttle` → `cg-shuttle` → `ds-shuttle`) draft cards; exit codes 10/11/12/15
  trigger failover. Spool stays decoupled from `loom` (no repo merge).
- **AnkiConnect**: legacy v6 API (`sync_md.AnkiConnectClient`, writes) and
  JSON-RPC 2.0 `/api/v1` with async `operations.get` polling
  (`core/anki_connect.py`, `profile_adapter.py`). Never write to
  `collection.anki2` directly — read-only `?mode=ro&immutable=1` only.
- **MCP**: `anki-memory` stdio JSON-RPC 2.0 server; 12 tools incl. `anki_due_summary`,
  `anki_weakest_concepts`, `anki_search_notes`, `anki_draft_card` (drafts to
  inbox only — never auto-syncs; bulk approve requires `confirm: true`).
- **Machine outputs**: `--json` on all Phase 4 tools; Omarchy widget consumes
  `spool-nudge --json`.

---

## 4. Project Structure & Where Things Live

```text
├── AGENTS.md                   # Operational constitution for local agents
├── README.md                   # User-facing blueprint (deck tiers, .cards.md spec, CLI ref)
├── docs/
│   ├── context/                # This file, apc-handoff-template.md, repo-tree.txt
│   ├── specs/                  # LEARNING-CONSTITUTION.md, phase4-core-architecture.md, evidence/
│   ├── tasks/                  # high-level-tasks.md (roadmap), status.md (live tracker)
│   ├── decisions/decision-log.md  # Append-only [D-xx]
│   ├── guide/                  # USER-GUIDE, TWO-WAY-SYNC, STATS-DOCTOR, STUDY-PROFILES, SUMMRIZE
│   ├── reports/                # One report per completed task
│   └── prompts/                # Standalone prompt archive
├── patch/                      # Exported per-task patch files
├── config/                     # study-profiles.json, deck-assignments.json (declarative)
├── scripts/                    # apc-bundle.sh, task-worktree.sh, validate-report.py, install-bin.sh
├── hypr/anki-binds.lua         # Hyprland bindings (loaded by ~/.customizations)
├── src/spool/                  # Package: core/ + one module per tool (see §2)
└── tests/                      # Hermetic unittest suite mirroring src/spool
```

---

## 5. The Coordination Model (Why this setup exists)

This project is coordinated by Luke relaying work between two distinct entities:

1. **The APC AI ("Analyzer, Planner, Controller")**:
   - High-reasoning AI running in an external chat or API session (Claude Web, ChatGPT, Gemini, etc.).
   - Has **NO filesystem access** to this repository.
   - Plans phases, designs architecture, inspects reports/diffs, enforces consistency, reserves decision IDs, and generates **STANDALONE PROMPTS**.
   - Ephemeral memory: Context resets across sessions or when credit limits are reached. Handoffs are managed via `apc-handoff-template.md`.
2. **Local Coding Agents** (Claude Code, Gemini, opencode, Cursor, etc.):
   - Run on Luke's local machine with **full filesystem access and CLI execution**.
   - Implement features, run tests, verify assumptions against actual files, and generate unified git diffs.
   - Ephemeral memory: Each invocation is zero-memory. Agents must consult repo files to discover state.

### Key Operational Rules:
- **The Repo is the Sole Source of Truth (SSOT):** No chat transcript or AI memory is authoritative. If a statement conflicts with what is on disk, the disk is right.
- **Deltas, Not Full Files:** Code and documentation changes are reported as unified git diffs (`git diff`) to conserve context and prevent merge hazards.
- **Mandatory Reporting:** Every completed task must generate a dedicated report file in `docs/reports/`. An undocumented task is equivalent to a task that never happened.
- **Isolated Parallel Worktrees:** Concurrent tasks must operate in dedicated git worktrees (`task/<TASK-ID>`).

---

## 6. Open Items & Active Risks

- **Phase 4+ done and merged on master** (`docs/tasks/status.md`): analytics
  (FUT-006/009), two-way pull + conflicts (FUT-007/015), deck-merge (FUT-012),
  MCP write tools (FUT-014), vault-context leech doctor (FUT-005), linter
  (FUT-008), leech sweep (FUT-003), bar nudges (FUT-010), review TUI
  (FUT-011), loom hook (FUT-001), image occlusion (FUT-002), plus the
  dashboard pair: `spool-dashboard` (web, :8090) + `spool-tui` (curses) with
  designer brand art (DASH-001…004). Open: FUT-004 polyglot audio models,
  DASH-004 Packs A/B/D done; future packs C/E/F.
- **Deployment:** `~/.local/bin/*` symlinks track the master checkout via
  `scripts/install-bin.sh` (all task branches are merged; 25 `spool-*` commands
  + `anki-*` aliases on PATH). `pip install -e .` is PEP 668-blocked on this
  machine — the symlink installer is the deployment path.
- **Known drift found by tooling:** `Languages::English-Vocabulary` preset runs
  at 88% vs its 90% tier target (doctor `deck-tiers` WARN); fix via
  `anki-profile` (create `AF: languages-english-vocabulary [90%]`) or
  `spool-deck-merge --apply`. 148 non-tiered decks (mostly `Summrize::*`) are
  outside the 4-tier map by design.
- **Legacy note types:** ~85 legacy note types from Windows-era decks remain in
  the collection (see README §1); low risk, prune candidates only.
- **`anki-due` duplication:** `~/.local/bin/anki-due` (bash+python) predates
  `spool.core`; candidate to migrate onto the gateway later.
