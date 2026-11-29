# DOCS-001 — Documentation pass: User Guide, context refresh, roadmap sync

- **Agent:** vibe (Mistral Vibe) — branch `task/DOCS-001`, worktree `/home/lukexodus/projects/spool-DOCS-001` (**stacked on `task/FUT-007`** ← `task/FUT-006`; merge order: FUT-006 → FUT-007 → DOCS-001)
- **Commits:** `35f14b8` (docs), `d434ff7` (patch file)
- **Patch:** `patch/DOCS-001-vibe-user-guide-context-refresh.patch`
- **Decisions:** none new (documentation only; architecture already locked in `[D-04]`/`[D-05]`)

## Executive Summary

Closed the documentation debt found while auditing the repo: `docs/context/complete-context.md` still contained APC template placeholders (`[Specify the main deliverable...]`), the roadmap docs stopped at FUT-008, no end-to-end user guide existed, and the README's CLI table linked to pre-rename file paths (`anki_capture.py` at repo root) that no longer exist. This pass adds **`docs/guide/USER-GUIDE.md`** (daily loop, all 15 commands, machine interfaces, a "how it works" section covering the layered architecture / `.cards.md` contract / sync state machine / fallback chain, troubleshooting), **rewrites `complete-context.md`** with real objectives, architecture, data contracts, structure and open risks, extends **`high-level-tasks.md`** and **`ROADMAP-AND-IDEAS.md`** to FUT-015 with current status, fixes the README links, and adds **`scripts/install-bin.sh`** (symlinks all 15 entrypoints into `~/.local/bin`, matching the existing symlink convention). No code behavior changed; 32/32 tests still pass.

## Changes Made

| File | Change |
| :--- | :--- |
| `docs/guide/USER-GUIDE.md` | NEW — usage + how-it-works (see §Executive Summary) |
| `docs/context/complete-context.md` | Rewritten: real Core Objectives, architecture table (all 15 modules + core layer), data contracts (.cards.md, Loom Shuttle v1.1, AnkiConnect v6//api/v1, MCP), updated structure tree, Open Items & Active Risks (deployment lag, English-Vocab drift, anki-due duplication) |
| `docs/tasks/high-level-tasks.md` | Added FUT-009…FUT-015 rows; Phase 4 sequencing note (4a/4b done, 4c next) |
| `docs/ROADMAP-AND-IDEAS.md` | Added 5 rows to Implemented & Live (core layer, stats, doctor, pull, deck-merge) with branch pointers |
| `README.md` | Fixed 10 stale `file://` links (tools live in `src/spool/`); added User Guide pointer under the title |
| `scripts/install-bin.sh` | NEW — idempotent symlink installer for all entrypoints (`spool-*` + `anki-*`); syntax-checked with `bash -n` |
| `scripts/apc-bundle.sh` | USER-GUIDE added to PROFILE_CORE |
| `docs/tasks/status.md` | DOCS-001 row added (`done`, linked) |
| `docs/context/repo-tree.txt` | Regenerated via `apc-bundle.sh --list` |

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 32 tests … OK** (docs-only change; suite confirms no code regression).
- `bash -n scripts/install-bin.sh` → syntax OK; `chmod +x` applied.
- `./scripts/apc-bundle.sh --list` → succeeds with updated PROFILE_CORE/PROFILE_DEV.
- Cross-checked every claim in USER-GUIDE against the code (command names from `pyproject.toml [project.scripts]`, hub action count, tier targets from `core/tiers.py`, directive names from `sync_md.py`).
- NOT executed: `install-bin.sh` itself — it must run **after** FUT-006/FUT-007 merge to master (it symlinks files that don't exist on master yet); running it now would create dangling symlinks.

## Items for APC AI attention

1. Merge order matters: **FUT-006 → FUT-007 → DOCS-001** (docs reference Phase 4a/4b features).
2. After merging to master, run `./scripts/install-bin.sh` from the main checkout to put `anki-stats` / `anki-doctor` / `anki-pull` / `anki-deck-merge` (+ `spool-*`) on PATH.
3. `complete-context.md` §1 success metrics are now explicit and checkable — the APC should treat `spool-doctor` clean + per-tier retention as the standing definition of "healthy".
4. Remaining doc debt (low): README §9 "How It Works Under the Hood" predates `spool.core`; consider pointing it at `docs/specs/phase4-core-architecture.md` in a future pass.

## Git Diff (verbatim `git diff e87b873..35f14b8`, index lines included)

```diff
diff --git a/README.md b/README.md
index c75dbb1..aa2752b 100644
--- a/README.md
+++ b/README.md
@@ -1,5 +1,7 @@
 # Polymath & Polyglot Agentic Anki Blueprint (Arch Linux + Omarchy Quattro)
 
+> **Start here for day-to-day usage:** [docs/guide/USER-GUIDE.md](file:///home/lukexodus/projects/spool/docs/guide/USER-GUIDE.md) — the daily loop (capture → triage → sync → pull → stats), all 15 commands, and how it works under the hood.
+
 > *Understand first in Markdown, PDF, or EPUB. Let Loom Shuttle synthesize draft `.cards.md` files at zero API cost. Approve only what you want to remember, then sync bidirectionally into Anki.*
 
 ---
@@ -205,18 +207,18 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 
 | Command | Script | Purpose |
 | :--- | :--- | :--- |
-| `anki-capture` | [anki_capture.py](file:///home/lukexodus/projects/spool/anki_capture.py) | Capture clipboard/selection, `--ocr` (`--ocr-lang`), stdin, or `--file <note.md>` -> draft `.cards.md` via Loom Shuttle |
-| `anki-sync-md` | [anki_sync_md.py](file:///home/lukexodus/projects/spool/anki_sync_md.py) | Bidirectional sync with hash-skip, `<!-- status: delete -->`, Obsidian backlinks, Kokoro TTS (`<!-- audio: ... -->`), custom models |
-| `anki-triage` | [anki_triage.py](file:///home/lukexodus/projects/spool/anki_triage.py) | Interactive `fzf` + `bat` approval TUI for `status: draft` cards across vaults |
-| `anki-loom-batch` | [anki_loom_batch.py](file:///home/lukexodus/projects/spool/anki_loom_batch.py) | Syllabus-aware Loom `weave` topic folder $\rightarrow$ single deduplicated `<topic>.cards.md` |
-| `anki-leech-doctor` | [anki_leech_doctor.py](file:///home/lukexodus/projects/spool/anki_leech_doctor.py) | Diagnoses `tag:leech` / high-lapse cards and drafts atomic replacements |
-| `anki-bridge` | [anki_bridge.py](file:///home/lukexodus/projects/spool/anki_bridge.py) | Cross-domain Polymath "Bridge Cards" from two distinct decks |
-| `anki-shadow` | [anki_shadow.py](file:///home/lukexodus/projects/spool/anki_shadow.py) | Active speaking & shadowing drill (Kokoro TTS + `pw-record` + `whisper-cli` + Loom Shuttle) |
-| `anki-mcp` | [anki_mcp.py](file:///home/lukexodus/projects/spool/anki_mcp.py) | MCP JSON-RPC 2.0 stdio server (`anki-memory`) for Antigravity / Claude Code |
+| `anki-capture` | [capture.py](file:///home/lukexodus/projects/spool/src/spool/capture.py) | Capture clipboard/selection, `--ocr` (`--ocr-lang`), stdin, or `--file <note.md>` -> draft `.cards.md` via Loom Shuttle |
+| `anki-sync-md` | [sync_md.py](file:///home/lukexodus/projects/spool/src/spool/sync_md.py) | Bidirectional sync with hash-skip, `<!-- status: delete -->`, Obsidian backlinks, Kokoro TTS (`<!-- audio: ... -->`), custom models |
+| `anki-triage` | [triage.py](file:///home/lukexodus/projects/spool/src/spool/triage.py) | Interactive `fzf` + `bat` approval TUI for `status: draft` cards across vaults |
+| `anki-loom-batch` | [loom_batch.py](file:///home/lukexodus/projects/spool/src/spool/loom_batch.py) | Syllabus-aware Loom `weave` topic folder $\rightarrow$ single deduplicated `<topic>.cards.md` |
+| `anki-leech-doctor` | [leech_doctor.py](file:///home/lukexodus/projects/spool/src/spool/leech_doctor.py) | Diagnoses `tag:leech` / high-lapse cards and drafts atomic replacements |
+| `anki-bridge` | [bridge.py](file:///home/lukexodus/projects/spool/src/spool/bridge.py) | Cross-domain Polymath "Bridge Cards" from two distinct decks |
+| `anki-shadow` | [shadow.py](file:///home/lukexodus/projects/spool/src/spool/shadow.py) | Active speaking & shadowing drill (Kokoro TTS + `pw-record` + `whisper-cli` + Loom Shuttle) |
+| `anki-mcp` | [mcp_server.py](file:///home/lukexodus/projects/spool/src/spool/mcp_server.py) | MCP JSON-RPC 2.0 stdio server (`anki-memory`) for Antigravity / Claude Code |
 | `anki-summrize` | [summrize.py](file:///home/lukexodus/projects/spool/src/spool/summrize.py) | Resumable, idempotent Summrize.com scraper -> organized `.cards.md` / AnkiConnect / `.apkg` |
 | `anki-profile` | [profiles.py](file:///home/lukexodus/projects/spool/src/spool/profiles.py) | Declarative Anki Study Profile manager, compiler, drift reconciler, and `fzf` assigner |
-| `anki-due` | [anki-due.sh](file:///home/lukexodus/projects/spool/anki-due.sh) | Due card count check (`--json` for Omarchy bar widget; SQLite fallback when Anki is closed) |
-| `anki-add-card` | [anki-add-card.sh](file:///home/lukexodus/projects/spool/anki-add-card.sh) | Instant one-liner Basic card injection via AnkiConnect |
+| `anki-due` | `~/.local/bin/anki-due` (bash+python; migrate onto `spool.core` later) | Due card count check (`--json` for Omarchy bar widget; SQLite fallback when Anki is closed) |
+| `anki-add-card` | `~/.local/bin/anki-add-card` (bash+python) | Instant one-liner Basic card injection via AnkiConnect |
 | `anki-stats` (`spool-stats`) | [stats.py](file:///home/lukexodus/projects/spool/src/spool/stats.py) | FSRS retention telemetry: per-deck true retention vs tier target, workload forecast, leech hotspots (`--json`; read-only SQLite, AnkiConnect-aware) |
 | `anki-doctor` (`spool-doctor`) | [doctor.py](file:///home/lukexodus/projects/spool/src/spool/doctor.py) | One-shot health check: AnkiConnect, collection DB, FSRS, addons, tier drift, profiles, drafts, sync state (`--json`, exit 0/1/2) |
 | `anki-pull` (`spool-pull`) | [pull.py](file:///home/lukexodus/projects/spool/src/spool/pull.py) | Two-way sync: pull Anki-side edits (AnkiDroid/Yomitan) back into `.cards.md`; classifies in_sync / anki_changed / md_changed / conflict; `--new` imports Anki-only notes as drafts; check-only by default, `--apply` writes |
diff --git a/docs/ROADMAP-AND-IDEAS.md b/docs/ROADMAP-AND-IDEAS.md
index 854867c..d67527e 100644
--- a/docs/ROADMAP-AND-IDEAS.md
+++ b/docs/ROADMAP-AND-IDEAS.md
@@ -18,7 +18,12 @@
 | **Leech Doctor Agent** | LIVE | `anki-leech-doctor` (diagnoses `tag:leech` / high-lapse cards & drafts atomic replacements) |
 | **Cross-Domain Bridge Cards** | LIVE | `anki-bridge` (samples 2 distinct decks -> synthesis cards) |
 | **Active Speaking & Shadowing** | LIVE | `anki-shadow` (Kokoro TTS + `pw-record`/`ffmpeg` + `whisper-cli` + Loom Shuttle feedback) |
-| **Anki Memory MCP Server** | LIVE | `anki-mcp` registered as `anki-memory` in `~/.gemini/config/mcp_config.json` & `~/.claude.json` |
+| **Anki-Memory MCP Server** | LIVE | `anki-mcp` registered as `anki-memory` in `~/.gemini/config/mcp_config.json` & `~/.claude.json` |
+| **`spool.core` Foundation Layer `[D-04]`** | LIVE (task/FUT-006) | `src/spool/core/`: single home for AnkiConnect v6 + /api/v1 clients, read-only SQLite (unicase fallback), `AnkiGateway` (live-first, SQLite fallback), paths, 4-tier map, check framework, output — see `docs/specs/phase4-core-architecture.md` |
+| **`anki-stats` FSRS Retention Telemetry (FUT-006)** | LIVE (task/FUT-006) | `spool-stats`: per-deck true retention vs tier target, workload forecast, leech hotspots; `--json` |
+| **`anki-doctor` Health Check (FUT-009)** | LIVE (task/FUT-006) | 10 checks, `--json`, exit 0/1/2; extensible via `core/checks.py` |
+| **`anki-pull` Two-Way Sync (FUT-007/015) `[D-05]`** | LIVE (task/FUT-007) | Pulls AnkiDroid/Yomitan edits back into `.cards.md`; `anki-hash` + `anki-mod` dual-signal classification; conflict policy/fzf; `--new` imports Anki-only notes as drafts |
+| **`anki-deck-merge` Tier Consolidation (FUT-012)** | LIVE (task/FUT-007) | Bucket-aware assignment to 4 FSRS tier presets + legacy preset pruning; dry-run default |
 | **Omarchy Bar Widget (`local.anki`)** | LIVE | `~/.config/omarchy/plugins/local.anki/` + `anki-due --json` |
 | **Hyprland & Neovim Bindings** | LIVE | `~/projects/spool/anki-binds.lua` & `~/.config/nvim/lua/config/keymaps.lua` (`<leader>ak`, `<leader>aK`) |
 
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index 2f55d8d..c2227ef 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -8,32 +8,89 @@ before reading individual task specs.
 
 ## 1. What this project is
 
-Markdown-first, Loom-powered agentic spaced-repetition suite for Arch Linux and Omarchy Quattro.
+**Spool** (formerly `anki-forge`) is a markdown-first, Loom-powered agentic
+spaced-repetition suite for Arch Linux + Omarchy Quattro. Markdown `.cards.md`
+files under `~/Documents/Knowledge/` are the **canonical archive** of all
+flashcards; Anki is the review runtime, reached strictly through AnkiConnect
+(writes) or read-only SQLite (reads when Anki is closed).
 
 ### Core Objectives
-1. **Primary Goal:** [Specify the main deliverable or objective]
-2. **Success Metrics:** [Define quantitative or qualitative success criteria]
-3. **Key Constraints:** [Tech stack limits, performance budgets, dependencies]
+1. **Primary Goal:** Keep a single human-approved Markdown source of truth for
+   15k+ flashcards across four domains (`CVG::*`, `Languages::*`, `Tech::*`,
+   `Scriptures::*`), with zero-API-cost LLM drafting (Loom Shuttle), a strict
+   human approval gate, and bidirectional Anki synchronization.
+2. **Success Metrics:** (a) every approved `.cards.md` card is provably synced
+   (`anki-hash`/`anki-mod` directives); (b) per-tier FSRS true retention holds
+   at target (Languages 90%, Tech 88%, Scriptures 92%, CVG 82%) — measurable via
+   `spool-stats`; (c) the whole stack passes `spool-doctor` clean.
+3. **Key Constraints:** Arch `extra/anki` (`26.09.3-1`) with native FSRS;
+   AnkiConnect (`2055492159`) on `127.0.0.1:8765` for all writes; stdlib-only
+   Python (`>=3.11`), no runtime dependencies; offline-capable (SQLite-RO
+   fallback) for all reads; pedagogy governed by `docs/specs/LEARNING-CONSTITUTION.md`
+   (`[P1–P24]`, Understand-Before-Memorize, human approval gate).
 
 ---
 
 ## 2. System Architecture & Components
 
-[Provide an architectural overview of how the system is organized. Detail the core modules or layers.]
+Layered (see `docs/specs/phase4-core-architecture.md` `[D-04]`):
 
-- **`src/spool`**: Core implementation logic.
-- **`tests/`**: Unit, integration, and conformance suites.
-- **`docs/`**: Context, tasks, decision records, and per-task reports.
-- **`scripts/`**: Automation, deployment, bundling, and workflow helpers.
+```text
+CLI layer      spool-hub (fzf palette) + 15 spool-*/anki-* commands (--json)
+feature layer  pure computations (retention math, merge plans, HTML<->MD)
+core layer     src/spool/core/ — the ONLY place that touches Anki or paths
+                 anki_connect.py | sqlite_ro.py | anki_gateway.py
+                 paths.py | tiers.py | checks.py | output.py | models.py
+desktop        Hyprland binds, Omarchy local.anki bar widget, Neovim keymaps
+agents         anki-memory MCP server (anki-mcp) for coding agents
+```
+
+Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
+
+| Module | Command | Role |
+| :--- | :--- | :--- |
+| `sync_md.py` | `spool-sync-md` | Push approved `.cards.md` → Anki; stamps `anki-id`/`anki-hash`/`anki-mod`; Kokoro TTS; Obsidian backlinks |
+| `capture.py` | `spool-capture` | Clipboard/stdin/OCR/vault note → draft cards via Loom Shuttle (`cl-`→`cg-`→`ds-` failover) |
+| `triage.py` | `spool-triage` | fzf + bat approval TUI for `status: draft` |
+| `loom_batch.py` | `spool-loom-batch` | `loom weave` topic dir → one deduplicated `.cards.md` |
+| `pull.py` | `spool-pull` | Two-way sync: pull Anki-side edits back; classify in_sync/anki_changed/md_changed/conflict (`[D-05]`) |
+| `stats.py` | `spool-stats` | FSRS retention telemetry, workload forecast, leech hotspots |
+| `doctor.py` | `spool-doctor` | 10-check health report (exit 0/1/2) |
+| `deck_merge.py` | `spool-deck-merge` | Consolidate decks onto 4 FSRS tier presets; prune legacy |
+| `profiles.py` + `profile_compiler.py` + `profile_adapter.py` | `spool-profile` | Declarative study profiles (`AF:` managed presets, per-language FSRS buckets) |
+| `leech_doctor.py` | `spool-leech-doctor` | Diagnose/redraft leeches |
+| `bridge.py` | `spool-bridge` | Cross-domain synthesis cards |
+| `shadow.py` | `spool-shadow` | Speaking drills (Kokoro TTS + pw-record + whisper-cli) |
+| `summrize.py` + `summrize_parser.py` + `apkg_export.py` | `spool-summrize` | Summrize.com scraper → cards |
+| `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
+| `hub.py` | `spool-hub` | fzf command palette over all tools |
+
+- **`tests/`**: hermetic unittest suite (32 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`docs/`**: context, tasks, decisions, reports, guides, specs.
+- **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
 
 ---
 
 ## 3. Data Sources, Interfaces, and External Contracts
 
-[Document key data formats, schemas, API contracts, or protocols that agents must adhere to.]
-- Canonical schemas or data structures
-- Input/output contracts
-- External APIs or hardware requirements
+- **`.cards.md` format** (canonical): YAML frontmatter (`deck`, `tags`, `status:
+  draft|approved|suspend|delete`, `model`, `audio`, `source`) + blocks separated
+  by `---`. Directives: `<!-- anki-id -->`, `<!-- anki-hash -->` (sync-skip
+  signal), `<!-- anki-mod -->` (pull signal, `[D-05]`). Models: `Basic` (`Q:`/`A:`),
+  `Cloze` (`{{c1::…}}` + `Extra:`), custom via `FieldName:` headers. Full spec:
+  README §6.
+- **Loom Shuttle contract** (`CONTRACT v1.1`): external `loom` repo's shuttles
+  (`cl-shuttle` → `cg-shuttle` → `ds-shuttle`) draft cards; exit codes 10/11/12/15
+  trigger failover. Spool stays decoupled from `loom` (no repo merge).
+- **AnkiConnect**: legacy v6 API (`sync_md.AnkiConnectClient`, writes) and
+  JSON-RPC 2.0 `/api/v1` with async `operations.get` polling
+  (`core/anki_connect.py`, `profile_adapter.py`). Never write to
+  `collection.anki2` directly — read-only `?mode=ro&immutable=1` only.
+- **MCP**: `anki-memory` stdio JSON-RPC 2.0 server; tools `anki_due_summary`,
+  `anki_weakest_concepts`, `anki_search_notes`, `anki_draft_card` (drafts to
+  inbox only — never auto-syncs).
+- **Machine outputs**: `--json` on all Phase 4 tools; Omarchy widget consumes
+  `anki-due --json`.
 
 ---
 
@@ -41,29 +98,21 @@ Markdown-first, Loom-powered agentic spaced-repetition suite for Arch Linux and
 
 ```text
 ├── AGENTS.md                   # Operational constitution for local agents
+├── README.md                   # User-facing blueprint (deck tiers, .cards.md spec, CLI ref)
 ├── docs/
-│   ├── context/
-│   │   ├── complete-context.md # This orientation document
-│   │   ├── apc-handoff-template.md # Template for inter-session APC handoffs
-│   │   ├── apc-bundle-quickref.md  # Bundle command reference
-│   │   └── repo-tree.txt       # Auto-generated snapshot of repository layout
-│   ├── specs/                  # Detailed design specs, schemas & contracts (as needed)
-│   │   ├── LEARNING-CONSTITUTION.md  # Supreme spaced-repetition & pedagogical standard
-│   │   └── evidence/                 # Raw science-of-learning evidence base (P1–P24)
-│   ├── tasks/
-│   │   ├── high-level-tasks.md # Phased macro plan & roadmap
-│   │   └── status.md           # Live per-task status tracker
-│   ├── decisions/
-│   │   └── decision-log.md     # Append-only immutable architectural decision log
-│   ├── reports/                # Completed task reports (one per task)
+│   ├── context/                # This file, apc-handoff-template.md, repo-tree.txt
+│   ├── specs/                  # LEARNING-CONSTITUTION.md, phase4-core-architecture.md, evidence/
+│   ├── tasks/                  # high-level-tasks.md (roadmap), status.md (live tracker)
+│   ├── decisions/decision-log.md  # Append-only [D-xx]
+│   ├── guide/                  # USER-GUIDE, TWO-WAY-SYNC, STATS-DOCTOR, STUDY-PROFILES, SUMMRIZE
+│   ├── reports/                # One report per completed task
 │   └── prompts/                # Standalone prompt archive
-├── patch/                      # Exported per-task patch files (<TASK-ID>-*.patch)
-├── bundles/                    # Generated APC context bundles (gitignored)
-├── scripts/
-│   ├── apc-bundle.sh           # Safe packaging tool for APC context bundles
-│   └── task-worktree.sh        # Git worktree management script for parallel tasks
-├── src/spool                 # Source code (modularized by domain/layer)
-└── tests/                      # Automated test suites (mirroring src/spool)
+├── patch/                      # Exported per-task patch files
+├── config/                     # study-profiles.json, deck-assignments.json (declarative)
+├── scripts/                    # apc-bundle.sh, task-worktree.sh, validate-report.py, install-bin.sh
+├── hypr/anki-binds.lua         # Hyprland bindings (loaded by ~/.customizations)
+├── src/spool/                  # Package: core/ + one module per tool (see §2)
+└── tests/                      # Hermetic unittest suite mirroring src/spool
 ```
 
 ---
@@ -92,6 +141,23 @@ This project is coordinated by Luke relaying work between two distinct entities:
 
 ## 6. Open Items & Active Risks
 
-[List known ambiguities, unresolved design choices, or active risks being investigated.]
-- Open Item 1: ...
-- Open Item 2: ...
+- **Phase 4 in progress** (`docs/tasks/status.md`): 4a analytics (FUT-006 stats,
+  FUT-009 doctor) and 4b hygiene (FUT-007 pull, FUT-012 deck-merge, FUT-015
+  conflicts) are `done` on branches `task/FUT-006` → `task/FUT-007` (stacked —
+  merge in that order). Next: 4c drafting friction (FUT-014 MCP write tools,
+  FUT-005 vault context, FUT-008 card linter), then 4d/4e (FUT-003 leech sweep,
+  FUT-010 bar nudges, FUT-011 review TUI, FUT-001 loom hooks, FUT-002 image
+  occlusion, FUT-004 polyglot audio).
+- **Deployment lag:** `~/.local/bin/anki-*` symlinks track the master checkout;
+  new Phase 4 tools are not on PATH until the branches merge and
+  `scripts/install-bin.sh` runs. `pip install -e .` is PEP 668-blocked on this
+  machine.
+- **Known drift found by tooling:** `Languages::English-Vocabulary` preset runs
+  at 88% vs its 90% tier target (doctor `deck-tiers` WARN); fix via
+  `anki-profile` (create `AF: languages-english-vocabulary [90%]`) or
+  `spool-deck-merge --apply`. 148 non-tiered decks (mostly `Summrize::*`) are
+  outside the 4-tier map by design.
+- **Legacy note types:** ~85 legacy note types from Windows-era decks remain in
+  the collection (see README §1); low risk, prune candidates only.
+- **`anki-due` duplication:** `~/.local/bin/anki-due` (bash+python) predates
+  `spool.core`; candidate to migrate onto the gateway later.
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 23d84cb..4c197aa 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -19,12 +19,14 @@
 │   │   ├── STATS-DOCTOR-GUIDE.md
 │   │   ├── STUDY-PROFILES-GUIDE.md
 │   │   ├── SUMMRIZE-GUIDE.md
-│   │   └── TWO-WAY-SYNC-GUIDE.md
+│   │   ├── TWO-WAY-SYNC-GUIDE.md
+│   │   └── USER-GUIDE.md
 │   ├── prompts
 │   │   ├── STANDALONE-ADOPTION-PROMPT.md
 │   │   └── STANDALONE-PROMPT-TEMPLATE.md
 │   ├── reports
 │   │   ├── FUT-006-vibe-stats-doctor-core.md
+│   │   ├── FUT-007-vibe-pull-deck-merge.md
 │   │   ├── PROF-001-gemini-study-profiles.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
@@ -42,10 +44,12 @@
 │   └── anki-binds.lua
 ├── patch
 │   ├── FUT-006-vibe-stats-doctor-core.patch
+│   ├── FUT-007-vibe-pull-deck-merge.patch
 │   ├── PROF-001-gemini-study-profiles.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
 │   ├── apc-bundle.sh
+│   ├── install-bin.sh
 │   ├── manage-decisions.py
 │   ├── README.md
 │   ├── task-worktree.sh
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
new file mode 100644
index 0000000..a451583
--- /dev/null
+++ b/docs/guide/USER-GUIDE.md
@@ -0,0 +1,158 @@
+# Spool User Guide — Daily Workflow & How It Works
+
+> *Everything you need to run spool day-to-day: the draft → triage → sync → review loop, all 15 commands, the machine interfaces (bar widget, MCP), and an explanation of the machinery underneath.*
+
+Companion docs: [Two-Way Sync Guide](TWO-WAY-SYNC-GUIDE.md) · [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md) · [Study Profiles Guide](STUDY-PROFILES-GUIDE.md) · [Summrize Guide](SUMMRIZE-GUIDE.md) · [Core Architecture](../specs/phase4-core-architecture.md) (`[D-04]`) · [Learning Constitution](../specs/LEARNING-CONSTITUTION.md)
+
+---
+
+## 1. Install & verify
+
+Spool is a Python package in `~/projects/spool/` (`src/spool/`, stdlib-only — no
+dependencies to install). Commands are symlinked into `~/.local/bin/`:
+
+```bash
+cd ~/projects/spool
+./scripts/install-bin.sh        # creates anki-* and spool-* symlinks (idempotent)
+spool-doctor                    # one-shot health check of the whole stack
+```
+
+Every tool exists as **`spool-<name>`** (primary) and **`anki-<name>`** (compatibility alias for existing bindings). Most tools work **even when the Anki GUI is closed** — they fall back to read-only SQLite (`collection.anki2`, `?mode=ro&immutable=1`); only writes (`anki-sync-md`, `anki-profile apply/assign`, `spool-deck-merge --apply`) need Anki open.
+
+## 2. The daily loop
+
+```text
+read/understand (vault, PDF, loom weave)
+        │
+        ▼
+  anki-capture / anki-loom-batch      draft .cards.md (status: draft)  ← zero-API Loom Shuttle
+        │
+        ▼
+  anki-triage (fzf + bat)             review, prune, approve            ← HUMAN GATE (constitution)
+        │
+        ▼
+  anki-sync-md                        push approved → AnkiConnect
+        │                             (stamps anki-id / anki-hash / anki-mod)
+        ▼
+  Anki + AnkiDroid + Yomitan          FSRS reviews happen anywhere
+        │
+        ▼
+  anki-pull --apply                   mobile edits flow BACK into .cards.md
+        │
+        ▼
+  anki-stats / anki-doctor            verify retention & stack health
+```
+
+Quick start in one command: **`anki-hub`** — a single fzf palette listing all 20 actions (drafting, triage, sync, pull, stats, doctor, profiles, scraping).
+
+### Step by step
+
+| Step | Command | What happens |
+| :--- | :--- | :--- |
+| 1. Capture | `anki-capture --pick` / `--ocr` / `--edit` | Pick a vault note (or OCR screen region / stdin / clipboard) → Loom Shuttle drafts a sidecar `*.cards.md` with `status: draft` |
+| 1b. Batch | `anki-loom-batch <topic-dir>` | Whole `loom weave` topic (syllabus + chapters) → one `<topic>.cards.md` |
+| 2. Triage | `anki-triage` | `fzf` + `bat` TUI: `Enter` approve, `Ctrl-A` all, `Ctrl-E` edit, `Ctrl-D` delete, `Ctrl-S` suspend |
+| 3. Sync | `anki-sync-md` | Push approved cards; hash-skip unchanged; Obsidian backlinks; Kokoro TTS audio; `--dry-run` to preview |
+| 4. Pull | `anki-pull --apply --on-conflict skip` | Bring mobile/Anki edits back into `.cards.md`; `--new` imports AnkiDroid/Yomitan captures as drafts (see [Two-Way Sync Guide](TWO-WAY-SYNC-GUIDE.md)) |
+| 5. Check | `anki-stats` | Per-deck true retention vs tier target, 7-day workload forecast, leech hotspots (see [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md)) |
+| 6. Repair | `anki-leech-doctor` | Diagnoses leeches (design bug, not learner bug) and drafts replacements |
+
+Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift), `anki-deck-merge` (tier consolidation plan), `anki-bridge` (cross-domain synthesis cards), `anki-shadow` (speaking drills).
+
+## 3. Command reference (all 15)
+
+| Command | One-liner | Writes? |
+| :--- | :--- | :--- |
+| `spool-hub` | fzf palette of everything | via subcommands |
+| `spool-capture` | clipboard/stdin/OCR/vault-note → draft `.cards.md` | md (drafts) |
+| `spool-loom-batch` | loom topic dir → deduplicated `.cards.md` | md (drafts) |
+| `spool-triage` | fzf approval TUI for drafts | md (status changes) |
+| `spool-sync-md` | push approved `.cards.md` → Anki (bidirectional metadata) | Anki + md metadata |
+| `spool-pull` | pull Anki-side edits → `.cards.md`; classify; conflicts | md (only with `--apply`) |
+| `spool-stats` | retention telemetry, forecast, leech hotspots | read-only |
+| `spool-doctor` | 10-check stack health report | read-only |
+| `spool-profile` | declarative study profiles (plan/apply/assign/prune) | Anki presets (--apply) |
+| `spool-deck-merge` | consolidate decks onto 4 FSRS tier presets | Anki (--apply) |
+| `spool-leech-doctor` | diagnose + redraft leeches | md (drafts) |
+| `spool-bridge` | cross-domain synthesis cards | md (drafts) |
+| `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
+| `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
+| `spool-mcp` | `anki-memory` MCP server for coding agents | drafts (inbox) |
+
+Machine-readable: every Phase 4 tool speaks `--json`. The Omarchy bar widget consumes `anki-due --json`; agents consume `spool-stats --json` / `spool-doctor --json` / `spool-pull --json`.
+
+## 4. How it works
+
+### 4.1 Layered architecture
+
+```text
+CLI layer      spool-stats, spool-doctor, spool-pull, ...  (argparse, --json always)
+                 │
+feature layer  pure computations: retention math, merge plans, HTML⇄MD inverse
+                 │
+core layer     src/spool/core/  — THE only place that touches Anki or paths
+                 ├ anki_connect.py  HTTP: v6 legacy + /api/v1 JSON-RPC (async ops)
+                 ├ sqlite_ro.py     SQL: read-only collection.anki2 (unicase fallback)
+                 ├ anki_gateway.py  AnkiGateway: live-first, SQLite-RO fallback
+                 ├ paths.py         every filesystem location (env-overridable)
+                 ├ tiers.py         Languages 90 / Tech 88 / Scriptures 92 / CVG 82
+                 ├ checks.py        health-check framework
+                 └ output.py        tables + JSON
+```
+
+Rules: feature code never touches HTTP/SQL/paths directly; pure logic is tested hermetically (fixture DBs + mock AnkiConnect servers — see `tests/`); read paths are strictly read-only; every fallback is explicit (`source: ankiconnect | sqlite-ro | none`). Details: [phase4-core-architecture.md](../specs/phase4-core-architecture.md).
+
+### 4.2 The `.cards.md` contract
+
+Frontmatter (file-level defaults): `deck`, `tags`, `status` (`draft|approved|suspend`), `model`, `audio`, `source`. Blocks separated by `---`:
+
+```markdown
+---
+deck: Tech::OS
+status: approved
+---
+
+<!-- anki-id: 1759123456789 -->
+<!-- anki-hash: 3f2a1b9c8d -->
+<!-- anki-mod: 1764400000 -->
+Q: What does copy-on-write do on fork?
+A: Pages are shared lazily and duplicated on first write.
+```
+
+Directives: `anki-id` (note id), `anki-hash` (hash of rendered fields — skip signal), `anki-mod` (note mod time — pull signal), `status: delete` (tombstone). Models: `Basic` (`Q:`/`A:`), `Cloze` (`{{c1::…}}`, `Extra:`), or any custom model via `FieldName:` headers. Full spec: [README §6](../../README.md#6-markdown-first-source-of-truth-cardsmd-spec).
+
+### 4.3 Sync state machine (`[D-05]`)
+
+```text
+                stored anki-hash == hash(md now)?
+                        md side: UNCHANGED ─┬─ CHANGED
+note.mod <= stored anki-mod?               │
+  Anki side: UNCHANGED │ CHANGED           │
+           ▼            ▼                  ▼
+        in_sync    anki_changed ──pull──▶ rewritten, re-stamped
+                        │                  (next sync-md skips it)
+                     both changed = conflict
+                        ▼
+        --on-conflict skip|pull|push  or  --interactive fzf
+```
+
+### 4.4 Fallback chain
+
+Every read goes: AnkiConnect live (1s timeout) → SQLite-RO → `source: none`. The Omarchy bar widget, `spool-stats`, `spool-doctor`, and `spool-pull` all behave identically with Anki closed.
+
+## 5. Troubleshooting
+
+| Symptom | First move |
+| :--- | :--- |
+| Something feels broken | `spool-doctor` — check the FAIL/WARN rows |
+| Retention off-target | `spool-stats` (VS TARGET column) → `anki-leech-doctor` on the hotspots |
+| Anki says a card is missing | `spool-pull` → `missing_in_anki` rows; resync with `anki-sync-md --recreate-missing` |
+| Mobile edits not in Markdown | `anki-pull --new --apply` (drafts into inbox) then triage |
+| Too many decks on wrong preset | `anki-deck-merge` plan → `--apply` with Anki open |
+| New tools not on PATH | `./scripts/install-bin.sh` |
+
+## 6. Testing
+
+```bash
+python3 -m unittest discover -s tests -v    # 32 tests, hermetic (mock servers + fixture DBs)
+```
diff --git a/docs/tasks/high-level-tasks.md b/docs/tasks/high-level-tasks.md
index 40b70b3..cc23ad4 100644
--- a/docs/tasks/high-level-tasks.md
+++ b/docs/tasks/high-level-tasks.md
@@ -24,3 +24,10 @@ This document logs **completed architecture** and **future feature ideas / integ
 | `FUT-006` | **FSRS Analytics & Retention Telemetry** | Add a CLI/MCP tool querying `revlog` (read-only SQLite) to report true retention per tier (`Languages-90%`, `Technical-Active-88%`, `Polymath-Broad-82%`, `Scripture-92%`), daily review time forecast, and leech hotspots. |
 | `FUT-007` | **Two-Way Anki $\rightarrow$ Markdown Sync (`anki-pull`)** | Pull edits or new cards created on mobile (AnkiDroid) / Yomitan / asbplayer back into `.cards.md` files in `~/Documents/Knowledge/Flashcards/` so Markdown remains the true canonical archive. |
 | `FUT-008` | **Smart Card Quality Linter** | Pre-sync validator in `anki-sync-md` / `anki-triage` flagging overly long answers, multi-fact questions, missing context, or duplicate concepts before they enter Anki. |
+| `FUT-009` | **`spool-doctor` Health Check** | One-shot 10-check stack report (AnkiConnect liveness, collection DB, FSRS scheduler, addons, tier drift, profiles, drafts, unsynced-approved, MCP registration, desktop binds); `--json`, exit 0 (no FAIL) / 1 (FAIL) / 2 (nothing ran); extensible via `src/spool/core/checks.py`. |
+| `FUT-010` | **Smart Scheduling Nudges (Bar Widget)** | Predicted-lapse warnings surfaced in the Omarchy `local.anki` bar widget, fed by `anki-stats --json` (beyond today's due counts). |
+| `FUT-011` | **`spool-review` Desktop Review TUI** | Lightweight keyboard review of due cards (grading, lapses, lapse predictions) without opening the Anki GUI. |
+| `FUT-012` | **Deck Consolidation (`spool-deck-merge`)** | Bucket-aware consolidation of all decks onto the 4 FSRS tier presets; per-language `AF:` preset isolation preserved; prune legacy presets; dry-run default, `--apply` requires live Anki. |
+| `FUT-013` | **`spool-yomitan` Browser Mining** | Route Yomitan / asbplayer AnkiConnect captures into `.cards.md` drafts with vault backlinks (builds on FUT-007's `--new`). |
+| `FUT-014` | **MCP Write Tools** | Expose capture / triage / leech-doctor as write tools through `anki-mcp` so agents can draft cards directly (human-gated). |
+| `FUT-015` | **Sync Conflict Resolution** | `anki-pull --on-conflict skip|pull|push` + `--interactive` fzf picker for cards changed on both sides. |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 7f07759..c0fb414 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -56,6 +56,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-007 | `spool-pull` two-way Anki → Markdown (`src/spool/pull.py`) | `done` | Classifies in_sync/anki_changed/md_changed/conflict per card (anki-hash + new anki-mod directive in sync_md); `--new` imports Anki-only notes as drafts; check-only default, `--apply`, `--on-conflict`, `--interactive`; live + SQLite-RO; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
 | FUT-012 | `spool-deck-merge` tier consolidation (`src/spool/deck_merge.py`) | `done` | Bucket-aware assignment to 4 FSRS tier presets (per-language FSRS isolation preserved), legacy preset pruning; dry-run default, `--apply`/`--prune` need live Anki; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
 | FUT-015 | Sync conflict handling in `spool-pull` | `done` | `--on-conflict skip|pull|push` policy + `--interactive` fzf picker per conflicting card; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
+| DOCS-001 | Documentation pass: User Guide, context refresh, roadmap sync, installer | `done` | `docs/guide/USER-GUIDE.md` (daily loop + how-it-works), `complete-context.md` rewritten (real objectives/architecture/risks), `high-level-tasks.md` + `ROADMAP-AND-IDEAS.md` extended to FUT-015, README links fixed, `scripts/install-bin.sh`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-001-vibe-user-guide-context-refresh.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index b1a2d0c..31bbf2d 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -18,6 +18,7 @@ PROFILE_CORE=(
   docs/tasks/high-level-tasks.md
   docs/prompts/STANDALONE-ADOPTION-PROMPT.md
   docs/guide/COLLABORATOR-GUIDE.md
+  docs/guide/USER-GUIDE.md
 )
 
 PROFILE_DEV=(
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
new file mode 100755
index 0000000..a4ddf73
--- /dev/null
+++ b/scripts/install-bin.sh
@@ -0,0 +1,47 @@
+#!/usr/bin/env bash
+# install-bin.sh — Symlink every spool CLI entrypoint into ~/.local/bin.
+# Run from the repository root AFTER merging (tools must exist in this checkout).
+# Idempotent: re-running refreshes symlinks. Never copies files — the symlinks
+# always track the repo (same convention as the existing anki-* commands).
+
+set -euo pipefail
+
+BIN_DIR="${HOME}/.local/bin"
+mkdir -p "$BIN_DIR"
+
+# module file -> list of command names (spool-* primary, anki-* compatibility)
+ENTRIES=(
+  "sync_md.py:anki-sync-md spool-sync-md"
+  "capture.py:anki-capture spool-capture"
+  "triage.py:anki-triage spool-triage"
+  "loom_batch.py:anki-loom-batch spool-loom-batch"
+  "leech_doctor.py:anki-leech-doctor spool-leech-doctor"
+  "bridge.py:anki-bridge spool-bridge"
+  "shadow.py:anki-shadow spool-shadow"
+  "mcp_server.py:anki-mcp spool-mcp"
+  "hub.py:anki-hub spool-hub"
+  "summrize.py:anki-summrize spool-summrize"
+  "profiles.py:anki-profile spool-profile"
+  "stats.py:anki-stats spool-stats"
+  "doctor.py:anki-doctor spool-doctor"
+  "pull.py:anki-pull spool-pull"
+  "deck_merge.py:anki-deck-merge spool-deck-merge"
+)
+
+SRC_DIR="$(pwd)/src/spool"
+if [[ ! -d "$SRC_DIR" ]]; then
+  echo "ERROR: run from the spool repository root (src/spool not found)." >&2
+  exit 1
+fi
+
+for entry in "${ENTRIES[@]}"; do
+  module="${entry%%:*}"
+  cmds="${entry#*:}"
+  for cmd in $cmds; do
+    ln -sfn "${SRC_DIR}/${module}" "${BIN_DIR}/${cmd}"
+    echo "linked ${BIN_DIR}/${cmd} -> src/spool/${module}"
+  done
+done
+
+echo ""
+echo "Done. Ensure ~/.local/bin is on PATH."
```
