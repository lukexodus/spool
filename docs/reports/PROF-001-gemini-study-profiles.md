# PROF-001: Declarative Anki Study Profile System (`anki-profile`)

## Executive Summary

Built the **Declarative Anki Study Profile System** (`anki-profile`) across three clean layers:
1. **Layer A — Profile Catalog & Deck Assignments** (`config/study-profiles.json`, `config/deck-assignments.json`): 9 curated study profiles aligned with `LEARNING-CONSTITUTION.md` (`[P1–P24]`) and Luke's 20–45 min/day Polymath + Polyglot workflow (`polyglot-grounded`, `polyglot-vocab-random`, `technical-sequential`, `polymath-broad`, `scripture-verbatim`, plus `balanced-learning`, `high-retention`, `backlog-recovery`, `light-workload`), with prefix/glob deck rules isolating each language and major domain into its own FSRS optimization bucket from day 1.
2. **Layer B — Configuration Compiler, Constitutional Validator & Drift Reconciler** (`src/anki_forge/profile_compiler.py`): Translates declarative profiles + per-rule overrides into canonical Anki `/api/v1` preset settings, deduplicates presets by `(fsrs_bucket, canonical_settings_hash)` so profile name is never preset identity, enforces `LEARNING-CONSTITUTION.md` guardrails (hard error on steps `>= 1d` or disabled FSRS; warnings on disabled sibling burying, `> 0.90` broad retention, or `tagOnly` leech policy), preserves Anki-optimized `fsrsParameters4/5/6`, and reconciles drift in-place.
3. **Layer C — Dual-Channel Adapter & CLI** (`src/anki_forge/profile_adapter.py`, `src/anki_forge/profiles.py`): Reads/writes live via installed AnkiConnect (`2055492159`) JSON-RPC 2.0 `/api/v1` (`deckPresets.list/get/create/update/assign/delete`) and falls back to read-only SQLite (`?mode=ro&immutable=1` + Anki `26.09.3` protobuf decoding) for `plan`, `status`, `drift`, and dry-run `prune` when Anki is closed. Includes interactive `fzf` `assign` and `anki-hub` integration.

## Implementation Details

- **`config/study-profiles.json` & `config/deck-assignments.json`**: Version-controlled catalog and specificity-ranked matching rules (`Languages::English-Vocabulary*` beats `Languages::*`; `auto_subdeck` isolates each language into `languages-japanese`, `languages-mandarin-tw`, `languages-hebrew-modern`, etc.).
- **`src/anki_forge/profile_adapter.py`**: `AnkiConnectV1Client` (`POST /api/v1` JSON-RPC 2.0 with string entity IDs) and `SqliteReadOnlyReader` (decodes `decks` & `deck_config` protobufs into identical public `/api/v1` keys & enum names).
- **`src/anki_forge/profile_compiler.py`**: `compile_plan`, `validate_compiled_settings`, `canonical_settings_hash`, and `FSRS_PROTECTED_KEYS` guard guaranteeing `fsrsParameters*` are never overwritten.
- **`src/anki_forge/profiles.py` (`~/.local/bin/anki-profile`)**: Subcommands `catalog`, `status`, `plan`, `drift`, `apply` (`--dry-run`, `--allow-warnings`, `--reschedule-fsrs`), `assign` (`fzf` or CLI flags), and `prune` (dry-run by default; `--apply`; `--include-legacy` for unused legacy presets).
- **Wiring**: Added to `pyproject.toml`, `src/anki_forge/hub.py`, `scripts/apc-bundle.sh` (`PROFILE_DEV`), `README.md`, and `docs/tasks/status.md`.

## Verification & Test Evidence

### Offline Unit & Integration Suite (`python3 -m unittest discover -s tests -v`)
- **Result**: `Ran 15 tests in 6.380s` — **OK** (4 `test_anki_toolkit.py` + 6 `test_summrize.py` + 5 `test_profiles.py` tests).
- `test_profiles.py` verified:
  - Catalog & rule specificity (`Languages::English-Vocabulary` > `Languages::*`), `auto_subdeck` FSRS isolation, and 131-style `Summrize::*` deduplication.
  - Constitutional hygiene validator (hard error on `steps: ["1d"]`, warnings on `buryNew=False` / `0.95` broad retention / `tagOnly`).
  - Mock AnkiConnect `/api/v1` end-to-end: `apply` creates 5 deduplicated presets & assigns 7 decks, second `apply` is a zero-mutation no-op, manual GUI drift is reconciled in-place without sending `fsrsParameters6`, and `prune --include-legacy --apply` deletes unused legacy presets.
  - `SqliteReadOnlyReader` decodes real `anki.decks_pb2` & `anki.deck_config_pb2` blobs identically to `/api/v1`.
  - Non-interactive `assign` updates `deck-assignments.json` cleanly.

### Live Read-Only Verification (`anki-profile plan` & `anki-profile prune --include-legacy`)
- Executed against live `~/.local/share/Anki2/lukexodus/collection.anki2` (`Anki 26.09.3`, `Scheduler: FSRS`):
  - **180/180** normal decks matched cleanly with **0 validation errors** and **0 warnings** (`0` unmatched decks).
  - Collapsed 180 decks into **9** isolated `AF:` presets (e.g. `148` `Summrize::*` decks -> 1 preset `AF: summrize [82% · 87f069]`; `13` `CVG::*` decks -> 1 preset; `11` `Scriptures::*` decks -> 1 preset; `3` `Tech::*` decks -> 1 preset; each `Languages::*` subdeck isolated).
  - `anki-profile prune --include-legacy` cleanly identified all **31 unused legacy Windows presets** in dry-run mode without mutating the collection.

## Git Diff

Full patch including all new files (`config/study-profiles.json`, `config/deck-assignments.json`, `src/anki_forge/profile_adapter.py`, `src/anki_forge/profile_compiler.py`, `src/anki_forge/profiles.py`, `tests/test_profiles.py`) is exported at `patch/PROF-001-gemini-study-profiles.patch` (commit `5355200`). Verbatim diff of modified tracked files:

```diff
diff --git c/README.md w/README.md
index ed48e6b..19c64c1 100644
--- c/README.md
+++ w/README.md
@@ -212,6 +212,7 @@ All tools live in `~/projects/anki-forge/` and are symlinked into `~/.local/bin/
 | `anki-shadow` | [anki_shadow.py](file:///home/lukexodus/projects/anki-forge/anki_shadow.py) | Active speaking & shadowing drill (Kokoro TTS + `pw-record` + `whisper-cli` + Loom Shuttle) |
 | `anki-mcp` | [anki_mcp.py](file:///home/lukexodus/projects/anki-forge/anki_mcp.py) | MCP JSON-RPC 2.0 stdio server (`anki-memory`) for Antigravity / Claude Code |
 | `anki-summrize` | [summrize.py](file:///home/lukexodus/projects/anki-forge/src/anki_forge/summrize.py) | Resumable, idempotent Summrize.com scraper -> organized `.cards.md` / AnkiConnect / `.apkg` |
+| `anki-profile` | [profiles.py](file:///home/lukexodus/projects/anki-forge/src/anki_forge/profiles.py) | Declarative Anki Study Profile manager, compiler, drift reconciler, and `fzf` assigner |
 | `anki-due` | [anki-due.sh](file:///home/lukexodus/projects/anki-forge/anki-due.sh) | Due card count check (`--json` for Omarchy bar widget; SQLite fallback when Anki is closed) |
 | `anki-add-card` | [anki-add-card.sh](file:///home/lukexodus/projects/anki-forge/anki-add-card.sh) | Instant one-liner Basic card injection via AnkiConnect |
 
diff --git c/docs/tasks/status.md w/docs/tasks/status.md
index c23b694..dcb992e 100644
--- c/docs/tasks/status.md
+++ w/docs/tasks/status.md
@@ -43,6 +43,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | MCP-001 | `anki-mcp` (`src/anki_forge/mcp_server.py`) | `done` | Registered as `anki-memory` in `~/.gemini/config/mcp_config.json` & `~/.claude.json` |
 | SPLIT-001 | Split 8 bloated `Books`/`Proverbs` notes into 41 atomic cards | `done` | Synced from `~/Documents/Knowledge/Flashcards/anki-bloated-splits.cards.md` |
 | SCRAPE-001 | `anki-summrize` (`src/anki_forge/summrize.py`, `summrize_parser.py`, `apkg_export.py`) | `done` | Resumable, idempotent Summrize.com scraper (131 books, 3,541 cards) + `.cards.md` / `--sync` / `--apkg`; see [report](file:///home/lukexodus/projects/anki-forge/docs/reports/SCRAPE-001-gemini-summrize-scraper.md) |
+| PROF-001 | `anki-profile` (`src/anki_forge/profiles.py`, `profile_compiler.py`, `profile_adapter.py`) | `done` | Declarative Anki Study Profile manager, compiler, constitutional validator & `/api/v1` + SQLite-RO adapter; see [report](file:///home/lukexodus/projects/anki-forge/docs/reports/PROF-001-gemini-study-profiles.md) |
 
 ---
 
diff --git c/pyproject.toml w/pyproject.toml
index fe22a20..833fa66 100644
--- c/pyproject.toml
+++ w/pyproject.toml
@@ -21,6 +21,7 @@ anki-shadow = "anki_forge.shadow:main"
 anki-mcp = "anki_forge.mcp_server:main"
 anki-hub = "anki_forge.hub:main"
 anki-summrize = "anki_forge.summrize:main"
+anki-profile = "anki_forge.profiles:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/anki_forge"]
diff --git c/scripts/apc-bundle.sh w/scripts/apc-bundle.sh
index 1b8cb4d..68ec398 100755
--- c/scripts/apc-bundle.sh
+++ w/scripts/apc-bundle.sh
@@ -26,8 +26,14 @@ PROFILE_DEV=(
   src/anki_forge/summrize_parser.py
   src/anki_forge/apkg_export.py
   src/anki_forge/summrize.py
+  src/anki_forge/profile_adapter.py
+  src/anki_forge/profile_compiler.py
+  src/anki_forge/profiles.py
+  config/study-profiles.json
+  config/deck-assignments.json
   tests/test_anki_toolkit.py
   tests/test_summrize.py
+  tests/test_profiles.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git c/src/anki_forge/hub.py w/src/anki_forge/hub.py
index 14cbba9..bfa8dd0 100755
--- c/src/anki_forge/hub.py
+++ w/src/anki_forge/hub.py
@@ -25,6 +25,8 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("11. Polymath Bridge Cards (cross-domain)", ["anki-bridge"]),
     ("12. Check Due Count", ["anki-due"]),
     ("13. Scrape Summrize.com Books -> Cards", ["anki-summrize"]),
+    ("14. Study Profiles: Plan / Drift Check", ["anki-profile", "plan"]),
+    ("15. Study Profiles: Assign Profile (fzf)", ["anki-profile", "assign"]),
 ]
```

## Patch File Reference
- [PROF-001-gemini-study-profiles.patch](file:///home/lukexodus/projects/anki-forge/patch/PROF-001-gemini-study-profiles.patch)
