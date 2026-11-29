# FUT-007 — Phase 4b: `spool-pull` two-way sync (FUT-007 + FUT-015) + `spool-deck-merge` (FUT-012)

- **Agent:** vibe (Mistral Vibe) — branch `task/FUT-007`, worktree `/home/lukexodus/projects/spool-FUT-007` (**stacked on `task/FUT-006`** — it builds on `spool.core`; merge FUT-006 first)
- **Commits:** `1285eab` (implementation), `b7ccc87` (patch file)
- **Patch:** `patch/FUT-007-vibe-pull-deck-merge.patch` (verbatim `git diff HEAD~1` of `1285eab`)
- **Decisions:** `[D-05]` in `docs/decisions/decision-log.md`; guide `docs/guide/TWO-WAY-SYNC-GUIDE.md`

## Executive Summary

Phase 4b (data hygiene) is implemented. **`spool-pull`** makes `.cards.md` truly canonical again: it detects edits made on the Anki side (AnkiDroid/Yomitan/desktop) using a new dual-signal scheme — the existing `anki-hash` (Markdown side) plus a new `<!-- anki-mod -->` directive stamped by `anki-sync-md` (Anki side) — classifies every synced card as `in_sync` / `anki_changed` / `md_changed` / `conflict` / `missing_in_anki`, and only pulls when Markdown is provably unchanged. Conflicts (FUT-015) are resolved via `--on-conflict skip|pull|push` or an `--interactive` fzf picker. `--new` imports Anki-only notes into the inbox as `status: draft` (human gate preserved per LEARNING-CONSTITUTION). **`spool-deck-merge`** (FUT-012) plans consolidation of all decks onto the 4 FSRS tier presets, choosing per-deck the managed `AF:` preset whose bucket slug matches the deck (per-language FSRS isolation preserved), and prunes only legacy presets; dry-run by default, `--apply` requires live Anki. Live smoke test against the real collection found **3 cards with Anki-side edits ready to pull** and a real 17→14-deck assignment plan.

## Implementation Details

- **`src/spool/sync_md.py`** (minimal, additive): new `anki-mod` directive (`DIRECTIVE_RE`, `CardBlock.anki_mod`, `mark_block_deleted`), stamped on create/update/recreate via `_note_mod()`; existing hash-skip behavior unchanged (all prior tests pass unmodified).
- **`src/spool/pull.py`**: pure-ish core + CLI. `derive_md_hash` mirrors `sync_file`'s rendering exactly; `classify_card` implements the dual-signal classification; `anki_html_to_md`/`fields_to_body` invert `md_to_anki_html` (idempotent, sound tags stripped); `rebuild_block` preserves directives, re-stamps hash+mod; apply writes atomically per file. Live channel (batched `notesInfo`/`findCards`/`cardsInfo`) or SQLite-RO channel (`core.sqlite_ro.fetch_notes_full`/`fetch_models`, added). `--new` appends draft blocks to the inbox.
- **`src/spool/deck_merge.py`**: `build_merge_plan` (pure, takes `profile_adapter` dataclasses) with `_pick_candidate` bucket-slug preference (`profile_compiler.slugify_bucket`); CLI dry-run default, `--apply`/`--prune` via `AnkiConnectV1Client` (assign/delete, Default and `AF:` presets never pruned).
- **Wiring**: entrypoints `spool-pull`/`spool-deck-merge` + `anki-*` aliases, hub actions 18–20, apc-bundle PROFILE_DEV, README rows, status.md (FUT-007/012/015 done), `[D-05]`, guide.

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 32 tests … OK** (7 new in `tests/test_pull_deck_merge.py`: mock v6 + v1 servers; classification of all 4 classes, apply+pull idempotent re-check, conflict policy, `--new` draft import, HTML inverse, pure merge plan with bucket-slug preference, CLI dry-run JSON + `--apply --prune` call verification).
- Live (Anki running): `python3 -m spool.pull --json` → `source: ankiconnect, files: 132, counts: {in_sync: 3579, anki_changed: 3}, new_notes: 0` — real mobile edits detected.
- Live: `python3 -m spool.deck_merge` → dry-run plan: 18 decks already on tier preset, 14 to assign (bucket-aware, e.g. per-language `AF:` presets), 148 unmatched (non-tiered) decks; exit 0.
- `./scripts/apc-bundle.sh --list` OK; imports OK.

### Not verified / notes

- `--interactive` fzf path is exercised only via unit-level `_fzf_pick` fallback (no tty in sandbox); policy path fully tested.
- `pip install -e .` still PEP 668-blocked; run via `PYTHONPATH=src python3 -m spool.pull` / `spool.deck_merge` until installed.
- Branch is stacked on `task/FUT-006` (needs `spool.core`); merge order: FUT-006 → FUT-007.

## Items for APC AI attention

1. `[D-05]` was not APC-reserved; renumber at merge if needed.
2. Live pull check found **3 `anki_changed` cards** in the real vault — real AnkiDroid/Yomitan edits waiting; safe to `--apply`.
3. `Languages::English-Vocabulary` has no own `AF:` bucket preset yet — `anki-profile` should create `AF: languages-english-vocabulary [90%]` (doctor `deck-tiers` WARN from FUT-006); deck-merge falls back to a generic 90% managed preset meanwhile.
4. Next suggested unit: **Phase 4c drafting friction** — FUT-014 (MCP write tools on `core`), FUT-005 (vault context in leech-doctor), FUT-008 (card quality linter via `core/checks`-style rules in triage/sync).

## Git Diff (verbatim `git diff 7c68c88..1285eab`, index lines included)

```diff
diff --git a/README.md b/README.md
index 994e4f3..c75dbb1 100644
--- a/README.md
+++ b/README.md
@@ -219,6 +219,8 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-add-card` | [anki-add-card.sh](file:///home/lukexodus/projects/spool/anki-add-card.sh) | Instant one-liner Basic card injection via AnkiConnect |
 | `anki-stats` (`spool-stats`) | [stats.py](file:///home/lukexodus/projects/spool/src/spool/stats.py) | FSRS retention telemetry: per-deck true retention vs tier target, workload forecast, leech hotspots (`--json`; read-only SQLite, AnkiConnect-aware) |
 | `anki-doctor` (`spool-doctor`) | [doctor.py](file:///home/lukexodus/projects/spool/src/spool/doctor.py) | One-shot health check: AnkiConnect, collection DB, FSRS, addons, tier drift, profiles, drafts, sync state (`--json`, exit 0/1/2) |
+| `anki-pull` (`spool-pull`) | [pull.py](file:///home/lukexodus/projects/spool/src/spool/pull.py) | Two-way sync: pull Anki-side edits (AnkiDroid/Yomitan) back into `.cards.md`; classifies in_sync / anki_changed / md_changed / conflict; `--new` imports Anki-only notes as drafts; check-only by default, `--apply` writes |
+| `anki-deck-merge` (`spool-deck-merge`) | [deck_merge.py](file:///home/lukexodus/projects/spool/src/spool/deck_merge.py) | Consolidate decks onto the 4 FSRS tier presets (bucket-aware), prune legacy presets; dry-run plan by default, `--apply` needs live Anki |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 67c6ea9..23d84cb 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -18,11 +18,13 @@
 │   │   ├── COLLABORATOR-GUIDE.md
 │   │   ├── STATS-DOCTOR-GUIDE.md
 │   │   ├── STUDY-PROFILES-GUIDE.md
-│   │   └── SUMMRIZE-GUIDE.md
+│   │   ├── SUMMRIZE-GUIDE.md
+│   │   └── TWO-WAY-SYNC-GUIDE.md
 │   ├── prompts
 │   │   ├── STANDALONE-ADOPTION-PROMPT.md
 │   │   └── STANDALONE-PROMPT-TEMPLATE.md
 │   ├── reports
+│   │   ├── FUT-006-vibe-stats-doctor-core.md
 │   │   ├── PROF-001-gemini-study-profiles.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
@@ -39,6 +41,7 @@
 ├── hypr
 │   └── anki-binds.lua
 ├── patch
+│   ├── FUT-006-vibe-stats-doctor-core.patch
 │   ├── PROF-001-gemini-study-profiles.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
@@ -62,6 +65,7 @@
 │       ├── apkg_export.py
 │       ├── bridge.py
 │       ├── capture.py
+│       ├── deck_merge.py
 │       ├── doctor.py
 │       ├── hub.py
 │       ├── __init__.py
@@ -71,6 +75,7 @@
 │       ├── profile_adapter.py
 │       ├── profile_compiler.py
 │       ├── profiles.py
+│       ├── pull.py
 │       ├── shadow.py
 │       ├── stats.py
 │       ├── summrize_parser.py
@@ -80,6 +85,7 @@
 ├── tests
 │   ├── test_anki_toolkit.py
 │   ├── test_profiles.py
+│   ├── test_pull_deck_merge.py
 │   ├── test_stats_doctor.py
 │   └── test_summrize.py
 ├── AGENTS.md
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index 09d38dc..aea5c63 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -43,3 +43,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Phase 0–3 duplicated AnkiConnect v6, `/api/v1`, and SQLite-RO fallback logic across `sync_md.py`, `profile_adapter.py`, `mcp_server.py`, and the external `anki-due` script (4 copies of the same three concerns). FUT-001…FUT-015 would each have copied a fifth variant. Centralizing makes future features (review TUI, `spool-pull`, conflict UI, MCP write tools, loom hooks, deck merge) small, uniform, and regression-safe, while leaving live entrypoints untouched.
 - **Affects:** `src/spool/core/*`, `src/spool/stats.py` (FUT-006), `src/spool/doctor.py` (FUT-009), `pyproject.toml` entrypoints (`spool-stats`/`spool-doctor` + `anki-*` aliases), `src/spool/hub.py`, `scripts/apc-bundle.sh`, `tests/test_stats_doctor.py`, `docs/specs/phase4-core-architecture.md`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-04 was not reserved by an APC prompt; if the APC reserved D-04 for another task, renumber this entry at merge time.
+
+---
+
+**[D-05]** Two-way sync model: `anki-hash` + `anki-mod` dual-signal classification; pulled Anki-only notes are always `status: draft`.
+- **Date / Session:** 2026-11-29 (task FUT-007)
+- **Decision:** (1) `sync_md` now stamps each synced card block with `<!-- anki-mod: <note.mod> -->` alongside the existing `<!-- anki-hash -->` (hash of the Markdown-rendered fields). `spool-pull` classifies every synced card as `in_sync` / `anki_changed` (note.mod newer than stored anki-mod) / `md_changed` (stored hash ≠ current md hash) / `conflict` (both) / `missing_in_anki`, and only pulls when the Markdown side is provably unchanged since last sync — conflicts go through `--on-conflict skip|pull|push` or an `--interactive` fzf picker (FUT-015). (2) Notes that exist only in Anki (AnkiDroid/Yomitan captures, `--new`) are appended to the inbox as `status: draft` blocks with their `anki-id` — the LEARNING-CONSTITUTION human approval gate is never bypassed by pull. (3) Pull rewrites `.cards.md` atomically (`atomic_write_text`) and re-stamps `anki-hash`/`anki-mod` so the next `anki-sync-md` run skips the pulled cards. (4) `spool-deck-merge` picks target presets per deck preferring the managed `AF:` preset whose FSRS bucket slug matches the deck's sub-domain (per-language FSRS isolation), and only prunes *legacy* (non-`AF:`) presets, never Default (`id 1`); `--apply` requires live AnkiConnect.
+- **Reasoning:** A single hash cannot distinguish "Anki changed" from "Markdown changed" — the note.mod timestamp provides the missing second signal, making pull safe and idempotent. Keeping pulled new notes as drafts preserves the Understand-Before-Memorize airlock. Bucket-aware preset selection avoids collapsing per-language FSRS parameter pools into one preset.
+- **Affects:** `src/spool/sync_md.py` (anki-mod directive), `src/spool/pull.py` (FUT-007/015), `src/spool/deck_merge.py` (FUT-012), `src/spool/core/sqlite_ro.py` + `anki_gateway.py` (notes_full/models), `pyproject.toml`, `src/spool/hub.py`, `tests/test_pull_deck_merge.py`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-05 was not reserved by an APC prompt; renumber at merge time if the APC reserved it.
diff --git a/docs/guide/TWO-WAY-SYNC-GUIDE.md b/docs/guide/TWO-WAY-SYNC-GUIDE.md
new file mode 100644
index 0000000..291d612
--- /dev/null
+++ b/docs/guide/TWO-WAY-SYNC-GUIDE.md
@@ -0,0 +1,63 @@
+# Two-Way Sync Guide (`anki-pull` / `anki-deck-merge`)
+
+> *Markdown `.cards.md` is the canonical archive. Edits made in Anki itself — AnkiDroid on the phone, Yomitan in the browser — flow back into your files safely, with conflicts surfaced instead of silently overwritten.*
+
+Built on `spool.core` (`[D-04]`); classification rules locked in `[D-05]`.
+
+---
+
+## 1. How change detection works
+
+Every card block synced by `anki-sync-md` carries two directives:
+
+- `<!-- anki-hash: … -->` — hash of the Markdown-rendered fields at last push
+- `<!-- anki-mod: … -->` — the Anki note's `mod` timestamp at last push/pull
+
+`spool-pull` compares both sides and classifies each synced card:
+
+| Class | Meaning | Action |
+| :--- | :--- | :--- |
+| `in_sync` | neither side changed | none |
+| `anki_changed` | only Anki changed (note.mod newer) | **pull** — Anki wins, safe |
+| `md_changed` | only Markdown edited | push pending — run `anki-sync-md` |
+| `conflict` | **both** changed | `--on-conflict` policy or `--interactive` |
+| `missing_in_anki` | anki-id gone from Anki | investigate / `--recreate-missing` on sync |
+
+## 2. `anki-pull`
+
+```bash
+anki-pull                          # check-only report over Flashcards + Vaults (default)
+anki-pull --json                   # machine-readable report
+anki-pull --apply                  # write pulled edits back into .cards.md (atomic)
+anki-pull --apply --on-conflict pull   # policy for conflicts: skip (default) | pull | push
+anki-pull --apply --interactive    # fzf picker per conflict
+anki-pull --new --apply            # import Anki-only notes as status: draft in the inbox
+anki-pull --new --new-limit 50     # cap imported notes per run
+```
+
+- Works with Anki open (AnkiConnect, live) **or closed** (read-only SQLite via `spool.core`).
+- Pulled blocks keep their directives; `anki-hash`/`anki-mod` are re-stamped so the next `anki-sync-md` skips them.
+- `--new` appends Anki-only notes (mobile/Yomitan) to `anki-inbox.cards.md` as **`status: draft`** — they still go through `anki-triage`. The human approval gate is never bypassed.
+
+Typical daily loop: `anki-pull --apply --on-conflict skip` → `anki-triage` (approve pulled drafts) → `anki-sync-md` (push local edits).
+
+## 3. `anki-deck-merge` (FUT-012)
+
+```bash
+anki-deck-merge                 # dry-run plan (works offline via SQLite)
+anki-deck-merge --json          # machine-readable plan
+anki-deck-merge --apply         # assign decks to tier presets (needs live Anki)
+anki-deck-merge --apply --prune # also delete unused LEGACY presets (never AF:*, never Default)
+```
+
+Target preset per deck = the managed `AF:` preset matching the deck's FSRS tier
+(retention target) **and** whose bucket slug matches the deck's sub-domain
+(`Languages::Japanese` → `AF: languages-japanese …`), preserving per-language
+FSRS parameter isolation. Tiers come from `core/tiers.py` (Languages 90%,
+Tech 88%, Scriptures 92%, CVG 82%).
+
+## 4. Extending
+
+- New sync direction or field mapping → edit `pull.py` (`anki_html_to_md`, `fields_to_body`); keep the inverse of `sync_md.md_to_anki_html` idempotent and add a test.
+- New merge rule → `deck_merge.build_merge_plan` (pure function, tested without Anki).
+- Both CLIs are registered in `anki-hub` (actions 18–20).
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index af640ca..7f07759 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -53,6 +53,9 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | :--- | :--- | :--- | :--- |
 | FUT-006 | `spool-stats` FSRS retention telemetry (`src/spool/stats.py` + `src/spool/core/`) | `done` | Per-deck true retention vs tier target, workload forecast, leech hotspots; `--json`; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
 | FUT-009 | `spool-doctor` health check (`src/spool/doctor.py` on `core/checks.py`) | `done` | 10 checks (AnkiConnect, DB, FSRS, addons, tier drift, profiles, drafts, unsynced, MCP, desktop); `--json`, exit 0/1/2; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
+| FUT-007 | `spool-pull` two-way Anki → Markdown (`src/spool/pull.py`) | `done` | Classifies in_sync/anki_changed/md_changed/conflict per card (anki-hash + new anki-mod directive in sync_md); `--new` imports Anki-only notes as drafts; check-only default, `--apply`, `--on-conflict`, `--interactive`; live + SQLite-RO; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
+| FUT-012 | `spool-deck-merge` tier consolidation (`src/spool/deck_merge.py`) | `done` | Bucket-aware assignment to 4 FSRS tier presets (per-language FSRS isolation preserved), legacy preset pruning; dry-run default, `--apply`/`--prune` need live Anki; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
+| FUT-015 | Sync conflict handling in `spool-pull` | `done` | `--on-conflict skip|pull|push` policy + `--interactive` fzf picker per conflicting card; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
@@ -63,13 +66,10 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-003 | English vocabulary leech sweep (target via `spool-stats` hotspots) |
 | FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS |
 | FUT-005 | Vault-wide context injection into leech-doctor |
-| FUT-007 | Two-way Anki → Markdown pull (`spool-pull`) |
 | FUT-008 | Smart card quality linter pre-sync |
 | FUT-010 | Bar nudges: predicted-lapse warnings (feeds from `spool-stats --json`) |
 | FUT-011 | `spool-review` desktop review TUI |
-| FUT-012 | Deck consolidation into 4 FSRS tiers (`core/tiers.py` ready) |
 | FUT-013 | `spool-yomitan` browser mining into `.cards.md` drafts |
 | FUT-014 | MCP write tools (capture/triage via `anki-mcp`) |
-| FUT-015 | Sync conflict three-way merge UI |
 
 Architecture for all Phase 4+ work: `src/spool/core/` (see `docs/specs/phase4-core-architecture.md`, `[D-04]`).
diff --git a/pyproject.toml b/pyproject.toml
index 4445796..f60fad2 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -25,6 +25,8 @@ spool-summrize = "spool.summrize:main"
 spool-profile = "spool.profiles:main"
 spool-stats = "spool.stats:main"
 spool-doctor = "spool.doctor:main"
+spool-pull = "spool.pull:main"
+spool-deck-merge = "spool.deck_merge:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
@@ -40,6 +42,8 @@ anki-summrize = "spool.summrize:main"
 anki-profile = "spool.profiles:main"
 anki-stats = "spool.stats:main"
 anki-doctor = "spool.doctor:main"
+anki-pull = "spool.pull:main"
+anki-deck-merge = "spool.deck_merge:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/spool"]
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 65430bd..b1a2d0c 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -40,6 +40,8 @@ PROFILE_DEV=(
   src/spool/core/output.py
   src/spool/stats.py
   src/spool/doctor.py
+  src/spool/pull.py
+  src/spool/deck_merge.py
   docs/specs/phase4-core-architecture.md
   config/study-profiles.json
   config/deck-assignments.json
@@ -47,6 +49,7 @@ PROFILE_DEV=(
   tests/test_summrize.py
   tests/test_profiles.py
   tests/test_stats_doctor.py
+  tests/test_pull_deck_merge.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/src/spool/core/anki_gateway.py b/src/spool/core/anki_gateway.py
index 6511d85..318aaed 100644
--- a/src/spool/core/anki_gateway.py
+++ b/src/spool/core/anki_gateway.py
@@ -13,7 +13,7 @@ from __future__ import annotations
 
 import time
 from pathlib import Path
-from typing import Any, Dict, List, Optional
+from typing import Any, Dict, List, Optional  # Dict used in notes_full/models returns
 
 from . import sqlite_ro
 from .anki_connect import (
@@ -22,7 +22,7 @@ from .anki_connect import (
     AnkiConnectV1Client,
     AnkiConnectV6Client,
 )
-from .models import CardRow, ColInfo, DeckRow, NoteRow, RevlogRow
+from .models import CardRow, ColInfo, DeckRow, NoteFull, NoteRow, RevlogRow
 from .paths import Paths, default_paths
 
 
@@ -133,6 +133,20 @@ class AnkiGateway:
         finally:
             con.close()
 
+    def notes_full(self) -> List[NoteFull]:
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_notes_full(con)
+        finally:
+            con.close()
+
+    def models(self) -> Dict[int, str]:
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_models(con)
+        finally:
+            con.close()
+
     def revlog(self, days: int = 90) -> List[RevlogRow]:
         """Revlog is SQLite-only. `days` back from now, in ms epochs."""
         since_ms = int((time.time() - days * 86400) * 1000)
diff --git a/src/spool/core/models.py b/src/spool/core/models.py
index b742aa9..083a862 100644
--- a/src/spool/core/models.py
+++ b/src/spool/core/models.py
@@ -63,6 +63,24 @@ class NoteRow:
         return {"id": self.id, "tags": self.tags.strip(), "preview": self.preview()}
 
 
+@dataclass
+class NoteFull:
+    """Full notes-table row (offline channel): includes mod + model id."""
+
+    id: int
+    mid: int
+    mod: int
+    tags: str
+    flds: str
+
+    def preview(self, limit: int = 300) -> str:
+        return NoteRow(id=self.id, flds=self.flds, tags=self.tags).preview(limit)
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {"id": self.id, "mid": self.mid, "mod": self.mod,
+                "tags": self.tags.strip(), "preview": self.preview()}
+
+
 @dataclass
 class RevlogRow:
     id: int             # ms epoch
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
index d538cb3..c3b3530 100644
--- a/src/spool/core/sqlite_ro.py
+++ b/src/spool/core/sqlite_ro.py
@@ -11,9 +11,9 @@ from __future__ import annotations
 
 import sqlite3
 from pathlib import Path
-from typing import List, Optional
+from typing import Dict, List, Optional
 
-from .models import CardRow, ColInfo, DeckRow, NoteRow, RevlogRow
+from .models import CardRow, ColInfo, DeckRow, NoteFull, NoteRow, RevlogRow
 
 
 class SqliteROError(RuntimeError):
@@ -98,6 +98,22 @@ def fetch_notes(con: sqlite3.Connection, note_ids: Optional[List[int]] = None) -
     ]
 
 
+def fetch_notes_full(con: sqlite3.Connection) -> List[NoteFull]:
+    """All notes with mod + model id (for pull/conflict detection offline)."""
+    return [
+        NoteFull(id=int(r[0]), mid=int(r[1]), mod=int(r[2]), tags=str(r[3] or ""), flds=str(r[4]))
+        for r in con.execute("SELECT id, mid, mod, tags, flds FROM notes").fetchall()
+    ]
+
+
+def fetch_models(con: sqlite3.Connection) -> Dict[int, str]:
+    """notes.mid -> model name."""
+    try:
+        return {int(r[0]): str(r[1]) for r in con.execute("SELECT id, name FROM models").fetchall()}
+    except sqlite3.Error:
+        return {}
+
+
 def fetch_due_counts(con: sqlite3.Connection, days_since_crt: int) -> dict:
     """Per-deck (deck_id, deck_name, due, new, total) counts.
 
diff --git a/src/spool/deck_merge.py b/src/spool/deck_merge.py
new file mode 100644
index 0000000..9233acd
--- /dev/null
+++ b/src/spool/deck_merge.py
@@ -0,0 +1,223 @@
+#!/usr/bin/env python3
+"""
+deck_merge.py - `spool-deck-merge` (FUT-012): consolidate decks onto the 4 FSRS
+tier presets (core/tiers.py) and prune legacy presets.
+
+Pure planning (`build_merge_plan`) is separated from IO so it is unit-testable.
+Default is a dry-run plan; `--apply` requires live AnkiConnect and only then
+calls `deckPresets.assign`; `--prune` additionally deletes unused *legacy*
+presets (never the Default preset id "1", never managed `AF:` presets).
+"""
+
+from __future__ import annotations
+
+import argparse
+import sys
+from dataclasses import dataclass, field
+from pathlib import Path
+from typing import Dict, List, Optional
+
+from . import profile_adapter
+from .core import output, tiers
+from .core.paths import Paths, default_paths
+
+
+@dataclass
+class Assignment:
+    deck_id: str
+    deck_name: str
+    from_preset: Optional[str]
+    to_preset: str
+    to_preset_name: str
+    tier: str
+    target: float
+
+    def to_dict(self) -> Dict[str, object]:
+        return {"deck_id": self.deck_id, "deck_name": self.deck_name,
+                "from_preset": self.from_preset, "to_preset": self.to_preset,
+                "to_preset_name": self.to_preset_name, "tier": self.tier,
+                "target": self.target}
+
+
+@dataclass
+class MergePlan:
+    ok: int = 0
+    assignments: List[Assignment] = field(default_factory=list)
+    needs_preset: List[str] = field(default_factory=list)   # tiers with no matching preset
+    prune_candidates: List[str] = field(default_factory=list)  # legacy preset ids
+    prune_names: Dict[str, str] = field(default_factory=dict)
+    unmatched_decks: int = 0
+
+    def to_dict(self) -> Dict[str, object]:
+        return {
+            "ok": self.ok,
+            "assignments": [a.to_dict() for a in self.assignments],
+            "needs_preset": self.needs_preset,
+            "prune_candidates": self.prune_candidates,
+            "prune_names": self.prune_names,
+            "unmatched_decks": self.unmatched_decks,
+        }
+
+
+def _desired_retention(preset: profile_adapter.PresetRecord) -> Optional[float]:
+    dr = preset.settings.get("desiredRetention")
+    try:
+        return float(dr) if dr is not None else None
+    except (TypeError, ValueError):
+        return None
+
+
+def _bucket_slug(deck_name: str) -> str:
+    """'Languages::Japanese::N5' -> 'japanese' (matches `AF: languages-japanese ...`)."""
+    from .profile_compiler import slugify_bucket
+    parts = deck_name.split("::")
+    sub = parts[1] if len(parts) > 1 else parts[0]
+    return slugify_bucket(sub)
+
+
+def _pick_candidate(cands: List[profile_adapter.PresetRecord], deck_name: str,
+                    managed_prefix: str, deck_preset_count: Dict[str, int]) -> profile_adapter.PresetRecord:
+    slug = _bucket_slug(deck_name)
+    return sorted(cands, key=lambda p: (
+        0 if (p.name.startswith(managed_prefix) and slug and slug in p.name.lower()) else 1,
+        0 if p.name.startswith(managed_prefix) else 1,
+        -deck_preset_count.get(p.id, 0),
+        int(p.id) if p.id.isdigit() else 1 << 30,
+    ))[0]
+
+
+def build_merge_plan(
+    decks: List[profile_adapter.DeckRecord],
+    presets: List[profile_adapter.PresetRecord],
+    managed_prefix: str = "AF:",
+) -> MergePlan:
+    """Pure: compute assignments to tier-matching presets + legacy prune list.
+
+    Per deck, the preferred target preset is the managed (`AF:`) preset whose
+    FSRS bucket slug matches the deck's sub-domain (per-language FSRS
+    isolation), falling back to any managed tier-matching preset.
+    """
+    plan = MergePlan()
+    targets = tiers.tier_targets()
+
+    deck_preset_count: Dict[str, int] = {}
+    for d in decks:
+        if d.preset_id:
+            deck_preset_count[d.preset_id] = deck_preset_count.get(d.preset_id, 0) + 1
+
+    tier_cands: Dict[str, List[profile_adapter.PresetRecord]] = {}
+    for tier, target in targets.items():
+        tier_cands[tier] = [p for p in presets if _desired_retention(p) is not None
+                            and abs(_desired_retention(p) - target) <= tiers.TIER_TOLERANCE]
+        if not tier_cands[tier]:
+            plan.needs_preset.append(tier)
+
+    used_after: set[str] = set()
+    for d in decks:
+        if d.kind != "normal" or d.name == "Default":
+            continue
+        tier = tiers.tier_for_deck(d.name)
+        if tier is None:
+            plan.unmatched_decks += 1
+            if d.preset_id:
+                used_after.add(d.preset_id)
+            continue
+        cands = tier_cands[tier]
+        if not cands:
+            if d.preset_id:
+                used_after.add(d.preset_id)
+            continue
+        cand = _pick_candidate(cands, d.name, managed_prefix, deck_preset_count)
+        used_after.add(cand.id)
+        if d.preset_id == cand.id:
+            plan.ok += 1
+        else:
+            plan.assignments.append(Assignment(
+                deck_id=d.id, deck_name=d.name, from_preset=d.preset_id,
+                to_preset=cand.id, to_preset_name=cand.name, tier=tier,
+                target=targets[tier],
+            ))
+
+    chosen_ids = {a.to_preset for a in plan.assignments}
+    for p in presets:
+        if p.id == "1" or p.id in used_after:
+            continue
+        if p.name.startswith(managed_prefix):
+            continue  # managed presets are owned by anki-profile; never prune here
+        if p.id in chosen_ids:
+            continue
+        plan.prune_candidates.append(p.id)
+        plan.prune_names[p.id] = p.name
+    plan.prune_candidates.sort(key=lambda x: (not plan.prune_names[x].lower(), x))
+    return plan
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-deck-merge",
+        description="Consolidate decks onto 4 FSRS tier presets (dry-run plan by default; --apply needs live Anki).",
+    )
+    p.add_argument("--apply", action="store_true", help="assign decks via AnkiConnect /api/v1 (requires live Anki)")
+    p.add_argument("--prune", action="store_true", help="with --apply, also delete unused legacy presets")
+    p.add_argument("--managed-prefix", default="AF:", help="managed preset name prefix (default AF:)")
+    p.add_argument("--json", action="store_true", help="emit JSON plan")
+    p.add_argument("--url", default="http://127.0.0.1:8765", help="AnkiConnect base URL")
+    p.add_argument("--db", default=None, help="override collection.anki2 path")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    paths: Paths = default_paths()
+    db_path = Path(args.db).expanduser() if args.db else paths.collection_db
+    snap = profile_adapter.load_snapshot_auto(base_url=args.url, db_path=db_path)
+    plan = build_merge_plan(snap.decks, snap.presets, managed_prefix=args.managed_prefix)
+
+    applied = False
+    if args.apply:
+        if not snap.source.startswith("ankiconnect"):
+            print("spool-deck-merge: --apply requires live AnkiConnect (open Anki).", file=sys.stderr)
+            return 2
+        client = profile_adapter.AnkiConnectV1Client(base_url=args.url)
+        # group assignments by target preset
+        by_preset: Dict[str, List[str]] = {}
+        for a in plan.assignments:
+            by_preset.setdefault(a.to_preset, []).append(a.deck_id)
+        for pid, deck_ids in by_preset.items():
+            client.assign_decks(deck_ids, pid, reschedule_fsrs=False)
+            print(f"[ASSIGN] {len(deck_ids)} deck(s) -> preset {pid}", file=sys.stderr)
+        if args.prune:
+            for pid in plan.prune_candidates:
+                client.delete_preset(pid, replacement_id="1")
+                print(f"[PRUNE] legacy preset {pid} ({plan.prune_names.get(pid, '?')})", file=sys.stderr)
+        applied = True
+
+    if args.json:
+        d = plan.to_dict()
+        d["applied"] = applied
+        d["snapshot_source"] = snap.source
+        output.print_json(d)
+    else:
+        print(f"== Deck Merge Plan ==  snapshot: {snap.source}  mode: {'APPLY' if applied else 'dry-run'}")
+        print(f"  already on tier preset: {plan.ok}   to assign: {len(plan.assignments)}   "
+              f"unmatched decks: {plan.unmatched_decks}")
+        if plan.assignments:
+            print("")
+            print(output.render_table(
+                ["DECK", "TIER", "TARGET", "FROM", "TO PRESET"],
+                [[a.deck_name, a.tier, f"{a.target:.0%}", a.from_preset or "-",
+                  f"{a.to_preset_name} ({a.to_preset})"] for a in plan.assignments],
+            ))
+        if plan.needs_preset:
+            print("")
+            print(f"  tiers with NO matching preset (create via anki-profile first): {', '.join(plan.needs_preset)}")
+        if plan.prune_candidates:
+            print("")
+            print(f"  legacy presets unused after merge (prune with --apply --prune): {len(plan.prune_candidates)}")
+            for pid in plan.prune_candidates[:20]:
+                print(f"    - {plan.prune_names[pid]} ({pid})")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/hub.py b/src/spool/hub.py
index 888bfe1..edaebcc 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -29,6 +29,9 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("15. Study Profiles: Assign Profile (fzf)", ["anki-profile", "assign"]),
     ("16. FSRS Stats: Retention / Forecast / Leeches", ["anki-stats"]),
     ("17. Health Check (spool-doctor)", ["anki-doctor"]),
+    ("18. Pull Anki Edits -> .cards.md (check)", ["anki-pull"]),
+    ("19. Pull Anki Edits -> .cards.md (APPLY)", ["anki-pull", "--apply", "--on-conflict", "skip"]),
+    ("20. Deck Merge Plan (4 FSRS tiers, dry-run)", ["anki-deck-merge"]),
 ]
 
 
diff --git a/src/spool/pull.py b/src/spool/pull.py
new file mode 100644
index 0000000..b742cf8
--- /dev/null
+++ b/src/spool/pull.py
@@ -0,0 +1,549 @@
+#!/usr/bin/env python3
+"""
+pull.py - `spool-pull` (FUT-007 + FUT-015): two-way Anki -> Markdown sync.
+
+Markdown `.cards.md` stays the canonical archive: edits made on mobile
+(AnkiDroid), Yomitan, or inside Anki itself are pulled back into the source
+files. Classification per synced card (needs `<!-- anki-id -->`):
+
+  in_sync       md hash == stored anki-hash AND note.mod <= stored anki-mod
+  anki_changed  Anki side newer (safe to pull: Anki wins)
+  md_changed    Markdown edited locally (push pending — anki-sync-md handles)
+  conflict      BOTH sides changed since last sync (FUT-015: policy/--interactive)
+  missing_in_anki  anki-id no longer exists in Anki
+
+`--new` imports Anki-only notes (created on mobile/Yomitan) as `status: draft`
+blocks in the inbox — the human approval gate (LEARNING-CONSTITUTION) is
+preserved: pulled drafts are never auto-approved.
+
+Default mode is check-only (no writes). `--apply` rewrites .cards.md atomically.
+Works live (AnkiConnect) or offline (SQLite-RO via spool.core gateway).
+"""
+
+from __future__ import annotations
+
+import argparse
+import html as html_lib
+import json
+import re
+import shutil
+import subprocess
+import sys
+from dataclasses import dataclass, field
+from pathlib import Path
+from typing import Any, Dict, List, Optional, Tuple
+
+from . import sync_md
+from .core import output
+from .core.anki_gateway import AnkiGateway
+from .core.paths import Paths, default_paths
+
+SOUND_RE = re.compile(r"\[sound:[^\]]+\]")
+
+# Classes
+IN_SYNC = "in_sync"
+ANKI_CHANGED = "anki_changed"
+MD_CHANGED = "md_changed"
+CONFLICT = "conflict"
+MISSING = "missing_in_anki"
+DRAFT = "draft"
+UNSYNCED = "unsynced"
+
+
+@dataclass
+class NoteView:
+    id: int
+    model: str
+    fields: Dict[str, str]      # sound tags stripped
+    tags: List[str]
+    mod: int
+    deck: str = ""
+
+    @property
+    def preview(self) -> str:
+        parts = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", v)).strip()
+                 for v in self.fields.values() if v.strip()]
+        return html_lib.unescape(" | ".join(parts))[:200]
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {"id": self.id, "model": self.model, "tags": self.tags,
+                "mod": self.mod, "deck": self.deck, "preview": self.preview}
+
+
+@dataclass
+class CardState:
+    file: str
+    index: int
+    anki_id: Optional[int]
+    cls: str
+    deck: str = ""
+    preview: str = ""
+    note_mod: Optional[int] = None
+    detail: str = ""
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {"file": self.file, "index": self.index, "anki_id": self.anki_id,
+                "class": self.cls, "deck": self.deck, "preview": self.preview,
+                "note_mod": self.note_mod, "detail": self.detail}
+
+
+@dataclass
+class PullReport:
+    source: str
+    apply: bool
+    on_conflict: str
+    files_scanned: int
+    counts: Dict[str, int]
+    states: List[CardState] = field(default_factory=list)
+    new_notes: List[Dict[str, Any]] = field(default_factory=list)
+    pulled: int = 0
+    written_files: List[str] = field(default_factory=list)
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "source": self.source, "apply": self.apply, "on_conflict": self.on_conflict,
+            "files_scanned": self.files_scanned, "counts": self.counts,
+            "states": [s.to_dict() for s in self.states],
+            "new_notes": self.new_notes, "pulled": self.pulled,
+            "written_files": self.written_files,
+        }
+
+
+# ---------------------------------------------------------------------------
+# HTML -> Markdown inverse of sync_md.md_to_anki_html (approximate, idempotent)
+# ---------------------------------------------------------------------------
+
+def anki_html_to_md(text: str) -> str:
+    work = SOUND_RE.sub("", text or "")
+    work = re.sub(
+        r'<pre><code(?: class="language-([^"]*)")?>(.*?)</code></pre>',
+        lambda m: f"```{m.group(1) or ''}\n{html_lib.unescape(m.group(2))}\n```",
+        work, flags=re.DOTALL,
+    )
+    work = re.sub(r"<code>(.*?)</code>", lambda m: f"`{html_lib.unescape(m.group(1))}`", work, flags=re.DOTALL)
+    work = re.sub(r'<img src="([^"]*)" alt="([^"]*)">', lambda m: f"![{html_lib.unescape(m.group(2))}]({m.group(1)})", work)
+    work = re.sub(r'<img src="([^"]*)">', lambda m: f"![]({m.group(1)})", work)
+    work = re.sub(r'<a href="([^"]+)">(.*?)</a>', lambda m: f"[{html_lib.unescape(m.group(2))}]({m.group(1)})", work, flags=re.DOTALL)
+    work = re.sub(r"<(b|strong)>(.*?)</\1>", r"**\2**", work, flags=re.DOTALL)
+    work = re.sub(r"<(i|em)>(.*?)</\1>", r"*\2*", work, flags=re.DOTALL)
+    # MathJax was stashed raw: \(..\) and \[..\]
+    work = re.sub(r"\\\((.+?)\\\)", r"$\1$", work, flags=re.DOTALL)
+    work = re.sub(r"\\\[(.+?)\\\]", r"$$\1$$", work, flags=re.DOTALL)
+    # block structure
+    work = re.sub(r"<blockquote>(.*?)</blockquote>",
+                  lambda m: "\n".join("> " + ln for ln in m.group(1).splitlines()), work, flags=re.DOTALL)
+    work = re.sub(r"</(ul|ol)>", "\n", work)
+    work = re.sub(r"<li>(.*?)</li>", lambda m: "- " + m.group(1).strip() + "\n", work, flags=re.DOTALL)
+    work = re.sub(r"<br\s*/?>", "\n", work)
+    work = re.sub(r"</(p|div)>", "\n\n", work)
+    work = re.sub(r"<[^>]+>", "", work)   # strip any remaining tags
+    work = html_lib.unescape(work)
+    work = re.sub(r"\n{3,}", "\n\n", work)
+    return work.strip()
+
+
+def fields_to_body(model: str, fields: Dict[str, str]) -> str:
+    m = (model or "Basic").lower()
+    if m == "basic":
+        front = anki_html_to_md(fields.get("Front", ""))
+        back = anki_html_to_md(fields.get("Back", ""))
+        return f"Q:\n{front}\nA:\n{back}" if back else f"Q:\n{front}"
+    if m == "cloze":
+        text = anki_html_to_md(fields.get("Text", ""))
+        extra = anki_html_to_md(fields.get("Extra", ""))
+        return f"{text}\nExtra:\n{extra}" if extra else text
+    # custom model: 'FieldName:' headers
+    parts = []
+    for fname, fval in fields.items():
+        parts.append(f"{fname}:\n{anki_html_to_md(fval)}")
+    return "\n".join(parts)
+
+
+# ---------------------------------------------------------------------------
+# Hash mirroring (must match sync_md.sync_file exactly)
+# ---------------------------------------------------------------------------
+
+def derive_md_hash(card: sync_md.CardBlock, file_path: Path) -> Tuple[str, str, Dict[str, str]]:
+    """Return (model, fields, hash) as sync_md would compute them right now."""
+    model, fields = sync_md.extract_fields(card, file_path.parent, None, dry_run=True)
+    src_info = sync_md.resolve_obsidian_source(card.source, file_path)
+    if src_info is not None:
+        sync_md.append_obsidian_backlink(model, fields, src_info[0], src_info[1])
+    h = sync_md.compute_card_hash(card.deck, model, fields, card.tags, card.audio)
+    return model, fields, h
+
+
+# ---------------------------------------------------------------------------
+# Note fetching (live AnkiConnect or SQLite-RO)
+# ---------------------------------------------------------------------------
+
+def _batch(items: List[Any], size: int) -> List[List[Any]]:
+    return [items[i:i + size] for i in range(0, len(items), size)]
+
+
+def fetch_notes_live(gateway: AnkiGateway, note_ids: List[int]) -> Dict[int, NoteView]:
+    out: Dict[int, NoteView] = {}
+    for chunk in _batch(note_ids, 200):
+        infos = gateway.invoke("notesInfo", notes=chunk) or []
+        for info in infos:
+            nid = int(info.get("noteId") or 0)
+            if not nid:
+                continue
+            fields = {k: SOUND_RE.sub("", v.get("value", "")) for k, v in (info.get("fields") or {}).items()}
+            out[nid] = NoteView(
+                id=nid, model=str(info.get("modelName") or "Basic"),
+                fields=fields, tags=list(info.get("tags") or []),
+                mod=int(info.get("mod") or 0),
+            )
+    # deck per note via cards (batched findCards)
+    for chunk in _batch(list(out.keys()), 200):
+        query = " OR ".join(f"nid:{nid}" for nid in chunk)
+        cids = gateway.invoke("findCards", query=query) or []
+        for cchunk in _batch(cids, 500):
+            for c in gateway.invoke("cardsInfo", cards=cchunk) or []:
+                nid = int(c.get("note") or 0)
+                if nid in out and not out[nid].deck:
+                    out[nid].deck = str(c.get("deckName") or "")
+    return out
+
+
+def fetch_all_notes_live(gateway: AnkiGateway, limit: int) -> Dict[int, NoteView]:
+    ids = gateway.invoke("findNotes", query="") or []
+    return fetch_notes_live(gateway, [int(i) for i in ids[: max(limit, len(ids))]])
+
+
+def fetch_notes_sqlite(gateway: AnkiGateway, note_ids: Optional[List[int]] = None) -> Dict[int, NoteView]:
+    models = gateway.models()
+    decks = {d.id: d.name for d in gateway.decks()}
+    deck_of_note: Dict[int, str] = {}
+    for c in gateway.cards():
+        if c.nid not in deck_of_note:
+            deck_of_note[c.nid] = decks.get(c.did, "")
+    out: Dict[int, NoteView] = {}
+    for n in gateway.notes_full():
+        if note_ids is not None and n.id not in note_ids:
+            continue
+        fields = dict(zip(_field_names(n.flds), [SOUND_RE.sub("", p) for p in n.flds.split("\x1f")]))
+        out[n.id] = NoteView(
+            id=n.id, model=models.get(n.mid, "Basic"),
+            fields=fields, tags=[t for t in n.tags.split() if t],
+            mod=n.mod, deck=deck_of_note.get(n.id, ""),
+        )
+    return out
+
+
+def _field_names(flds: str) -> List[str]:
+    # offline we don't know field names; Anki field order is model-defined, so use
+    # positional names — callers that need real names use the live channel.
+    return [f"Field{i + 1}" for i in range(len(flds.split("\x1f")))]
+
+
+def fetch_notes(gateway: AnkiGateway, note_ids: Optional[List[int]] = None, all_limit: int = 100000) -> Dict[int, NoteView]:
+    if gateway.live_available():
+        if note_ids is None:
+            return fetch_all_notes_live(gateway, all_limit)
+        return fetch_notes_live(gateway, note_ids)
+    return fetch_notes_sqlite(gateway, note_ids=note_ids)
+
+
+# ---------------------------------------------------------------------------
+# Classification
+# ---------------------------------------------------------------------------
+
+def classify_card(card: sync_md.CardBlock, file_path: Path, note: Optional[NoteView]) -> CardState:
+    base = CardState(file=str(file_path), index=card.index, anki_id=card.anki_id,
+                     cls=IN_SYNC, deck=card.deck, preview=card.body[:120].replace("\n", " "))
+    if card.anki_id is None:
+        base.cls = DRAFT if card.status == "draft" else UNSYNCED
+        return base
+    if note is None:
+        base.cls = MISSING
+        base.detail = "note not found in Anki (deleted or never synced?)"
+        return base
+
+    _, _, md_now = derive_md_hash(card, file_path)
+    md_changed = card.anki_hash is not None and card.anki_hash != md_now
+    anki_now = sync_md.compute_card_hash(card.deck, note.model, note.fields, note.tags, None)
+    if card.anki_mod is not None:
+        anki_changed = note.mod > card.anki_mod
+    else:
+        anki_changed = card.anki_hash is None or card.anki_hash != anki_now
+    base.note_mod = note.mod
+    if note.deck and note.deck != card.deck:
+        base.detail = f"deck moved: {card.deck} -> {note.deck}"
+    if md_changed and anki_changed:
+        base.cls = CONFLICT
+        base.detail = (base.detail + "; " if base.detail else "") + "both sides changed since last sync"
+    elif anki_changed:
+        base.cls = ANKI_CHANGED
+    elif md_changed:
+        base.cls = MD_CHANGED
+        base.detail = (base.detail + "; " if base.detail else "") + "local md edit pending push"
+    return base
+
+
+def collect_md_note_ids(files: List[Path]) -> set[int]:
+    known: set[int] = set()
+    for f in files:
+        try:
+            meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
+        except OSError:
+            continue
+        for i, raw in enumerate(sync_md.split_card_blocks(body)):
+            card = sync_md.parse_card_block(raw, i, meta)
+            if card.anki_id is not None:
+                known.add(card.anki_id)
+    return known
+
+
+def scan_files(files: List[Path], notes: Dict[int, NoteView]) -> Tuple[List[CardState], Dict[Path, List[Tuple[int, sync_md.CardBlock, str]]]]:
+    """Classify every block. Returns (states, per-file parsed cards for apply)."""
+    states: List[CardState] = []
+    parsed: Dict[Path, List[Tuple[int, sync_md.CardBlock, str]]] = {}
+    for f in files:
+        try:
+            raw_content = f.read_text(encoding="utf-8")
+        except OSError:
+            continue
+        meta, body = sync_md.parse_frontmatter(raw_content)
+        blocks = sync_md.split_card_blocks(body)
+        parsed[f] = []
+        for i, raw in enumerate(blocks):
+            card = sync_md.parse_card_block(raw, i, meta)
+            parsed[f].append((i, card, raw))
+            note = notes.get(card.anki_id) if card.anki_id is not None else None
+            if card.status == "draft" and card.anki_id is None:
+                states.append(CardState(file=str(f), index=i, anki_id=None, cls=DRAFT, deck=card.deck))
+                continue
+            states.append(classify_card(card, f, note))
+    return states, parsed
+
+
+# ---------------------------------------------------------------------------
+# Apply: rewrite pulled blocks, append new-note drafts
+# ---------------------------------------------------------------------------
+
+def rebuild_block(raw_block: str, card: sync_md.CardBlock, note: NoteView,
+                  file_path: Path, meta: Dict[str, Any]) -> str:
+    directives = [m.group(0) for m in sync_md.DIRECTIVE_RE.finditer(raw_block)]
+    keep = [d for d in directives
+            if not re.match(r"<!--\s*(anki-hash|anki-mod|tags|deck)\s*:", d, re.IGNORECASE)]
+    body = fields_to_body(note.model, note.fields)
+    block = ("\n".join(keep) + "\n\n" + body) if keep else body
+    block = sync_md.upsert_directive(block, "anki-id", str(note.id))
+    if note.deck and note.deck != card.deck:
+        block = sync_md.upsert_directive(block, "deck", note.deck)
+    if note.tags:
+        block = sync_md.upsert_directive(block, "tags", "[" + ", ".join(note.tags) + "]")
+    # re-derive the md hash of the rebuilt block so the next sync skips it
+    new_card = sync_md.parse_card_block(block, card.index, meta)
+    _, _, new_hash = derive_md_hash(new_card, file_path)
+    block = sync_md.upsert_directive(block, "anki-hash", new_hash)
+    block = sync_md.upsert_directive(block, "anki-mod", str(note.mod))
+    return block
+
+
+def _frontmatter_prefix(raw_content: str) -> str:
+    lines = raw_content.splitlines(keepends=True)
+    if lines and lines[0].strip() == "---":
+        for idx in range(1, len(lines)):
+            if lines[idx].strip() == "---":
+                return "".join(lines[: idx + 1])
+    return ""
+
+
+def apply_pull(files: List[Path], parsed, states: List[CardState], notes: Dict[int, NoteView],
+               on_conflict: str, interactive: bool, new_notes: List[NoteView],
+               inbox: Path, limit_states: int = 10000) -> Tuple[int, List[str]]:
+    """Rewrite .cards.md files for pull-decisions. Returns (pulled_count, written_files)."""
+    decisions: Dict[Tuple[str, int], str] = {}
+    for s in states:
+        if s.cls == ANKI_CHANGED:
+            decisions[(s.file, s.index)] = "pull"
+        elif s.cls == CONFLICT:
+            decisions[(s.file, s.index)] = on_conflict
+    if interactive and shutil.which("fzf"):
+        conflicts = [s for s in states if s.cls == CONFLICT]
+        for s in conflicts:
+            choice = _fzf_pick(
+                [f"pull  (Anki wins) — {s.preview[:60]}",
+                 f"push  (Markdown wins, sync-md will push) — {s.preview[:60]}",
+                 f"skip — {s.preview[:60]}"],
+                header=f"conflict {s.file} #{s.index + 1} anki-id={s.anki_id}",
+            )
+            if choice is None:
+                decisions[(s.file, s.index)] = "skip"
+            elif choice.startswith("pull"):
+                decisions[(s.file, s.index)] = "pull"
+            elif choice.startswith("push"):
+                decisions[(s.file, s.index)] = "push"
+            else:
+                decisions[(s.file, s.index)] = "skip"
+
+    pulled = 0
+    written: List[str] = []
+    state_by_key = {(s.file, s.index): s for s in states}
+    for f, entries in parsed.items():
+        raw_content = f.read_text(encoding="utf-8")
+        meta, body = sync_md.parse_frontmatter(raw_content)
+        fm_prefix = _frontmatter_prefix(raw_content)
+        new_blocks: List[str] = []
+        changed = False
+        for i, card, raw in entries:
+            st = state_by_key.get((str(f), i))
+            if st is not None and decisions.get((str(f), i)) == "pull" and card.anki_id is not None:
+                note = notes.get(card.anki_id)
+                if note is not None:
+                    new_blocks.append(rebuild_block(raw, card, note, f, meta))
+                    pulled += 1
+                    changed = True
+                    continue
+            new_blocks.append(raw)
+        if changed:
+            joined = "\n---\n".join(b.strip("\n") for b in new_blocks)
+            new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
+            sync_md.atomic_write_text(f, new_content)
+            written.append(str(f))
+
+    if new_notes:
+        blocks = []
+        for note in new_notes:
+            body = fields_to_body(note.model, note.fields)
+            block = (
+                f"<!-- anki-id: {note.id} -->\n"
+                f"<!-- deck: {note.deck or 'Inbox'} -->\n"
+                f"<!-- status: draft -->\n"
+                + (f"<!-- tags: [{', '.join(note.tags)}] -->\n" if note.tags else "")
+                + f"\n{body}"
+            )
+            blocks.append(block)
+        if inbox.exists():
+            existing = inbox.read_text(encoding="utf-8")
+            content = existing.rstrip("\n") + "\n\n---\n\n" + "\n\n---\n\n".join(blocks) + "\n"
+        else:
+            inbox.parent.mkdir(parents=True, exist_ok=True)
+            content = "---\ndeck: Inbox\nstatus: draft\n---\n\n" + "\n\n---\n\n".join(blocks) + "\n"
+        sync_md.atomic_write_text(inbox, content)
+        written.append(str(inbox))
+        pulled += len(new_notes)
+    return pulled, written
+
+
+def _fzf_pick(options: List[str], header: str) -> Optional[str]:
+    try:
+        proc = subprocess.run(
+            ["fzf", "--header", header, "--height=30%", "--reverse"],
+            input="\n".join(options), capture_output=True, text=True,
+        )
+    except OSError:
+        return None
+    if proc.returncode != 0:
+        return None
+    return proc.stdout.strip() or None
+
+
+# ---------------------------------------------------------------------------
+# CLI
+# ---------------------------------------------------------------------------
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-pull",
+        description="Pull Anki-side edits back into .cards.md (two-way sync, FUT-007/015). Check-only by default.",
+    )
+    p.add_argument("paths", nargs="*", default=None, help="Files/dirs to scan (default: Flashcards + Vaults)")
+    p.add_argument("--url", default="http://127.0.0.1:8765", help="AnkiConnect base URL")
+    p.add_argument("--db", default=None, help="override collection.anki2 path")
+    p.add_argument("--json", action="store_true", help="emit JSON report")
+    p.add_argument("--apply", action="store_true", help="write pulled changes to .cards.md (default: check only)")
+    p.add_argument("--on-conflict", choices=["skip", "pull", "push"], default="skip",
+                   help="policy for cards where both sides changed (default: skip)")
+    p.add_argument("--interactive", action="store_true",
+                   help="fzf picker per conflict when applying (overrides --on-conflict)")
+    p.add_argument("--new", action="store_true",
+                   help="also import Anki-only notes (not in any .cards.md) as draft blocks in the inbox")
+    p.add_argument("--inbox", default=None, help="inbox .cards.md for --new (default: paths.inbox_md)")
+    p.add_argument("--new-limit", type=int, default=200, help="max Anki-only notes to import per run")
+    p.add_argument("--limit", type=int, default=50, help="max states listed in human output")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    paths: Paths = default_paths()
+    files: List[Path]
+    if args.paths:
+        files = sync_md.collect_target_files(args.paths)
+    else:
+        files = sync_md.collect_target_files(paths.scan_roots_str)
+
+    gateway = AnkiGateway(
+        paths=paths, base_url=args.url,
+        db_path=Path(args.db).expanduser() if args.db else None,
+    )
+    source = gateway.channel
+    if source == "none":
+        print("spool-pull: neither AnkiConnect nor collection DB available.", file=sys.stderr)
+        return 2
+
+    known_ids = collect_md_note_ids(files)
+    needed = sorted(known_ids)
+    notes = fetch_notes(gateway, note_ids=needed)
+    states, parsed = scan_files(files, notes)
+
+    new_notes: List[NoteView] = []
+    if args.new:
+        all_notes = fetch_notes(gateway, note_ids=None)
+        fresh = [n for nid, n in sorted(all_notes.items()) if nid not in known_ids][: max(0, args.new_limit)]
+        new_notes = fresh
+
+    counts: Dict[str, int] = {}
+    for s in states:
+        counts[s.cls] = counts.get(s.cls, 0) + 1
+
+    pulled = 0
+    written: List[str] = []
+    if args.apply:
+        inbox = Path(args.inbox).expanduser() if args.inbox else paths.inbox_md
+        pulled, written = apply_pull(
+            files, parsed, states, notes,
+            on_conflict=args.on_conflict, interactive=args.interactive,
+            new_notes=new_notes if args.new else [], inbox=inbox,
+        )
+
+    report = PullReport(
+        source=source, apply=args.apply, on_conflict=args.on_conflict,
+        files_scanned=len(files), counts=counts, states=states,
+        new_notes=[n.to_dict() for n in new_notes], pulled=pulled, written_files=written,
+    )
+    if args.json:
+        output.print_json(report.to_dict())
+    else:
+        print(f"== Spool Pull ==  source: {source}  mode: {'APPLY' if args.apply else 'check'}  "
+              f"files: {len(files)}")
+        for k in (IN_SYNC, ANKI_CHANGED, MD_CHANGED, CONFLICT, MISSING, DRAFT, UNSYNCED):
+            if counts.get(k):
+                print(f"  {k}: {counts[k]}")
+        show = [s for s in states if s.cls in (ANKI_CHANGED, MD_CHANGED, CONFLICT, MISSING)]
+        if show:
+            print("")
+            print(output.render_table(
+                ["CLASS", "FILE", "#", "ANKI-ID", "DECK", "DETAIL"],
+                [[s.cls, Path(s.file).name, str(s.index + 1), str(s.anki_id), s.deck, s.detail]
+                 for s in show[: max(1, args.limit)]],
+            ))
+        if new_notes:
+            print("")
+            print(f"Anki-only notes (would import as drafts): {len(new_notes)}")
+            print(output.render_table(
+                ["ANKI-ID", "DECK", "MODEL", "PREVIEW"],
+                [[str(n.id), n.deck, n.model, n.preview[:80]] for n in new_notes[: max(1, args.limit)]],
+            ))
+        if args.apply:
+            print("")
+            print(f"pulled: {pulled}  written files: {len(written)}")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index 60cc851..966547c 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -62,7 +62,7 @@ KOKORO_LANG_DEFAULTS: Dict[str, Tuple[str, str]] = {
 }
 
 DIRECTIVE_RE = re.compile(
-    r"<!--\s*(anki-id|anki-hash|deck|tags|status|model|audio|source|replaces-nid|external-id)\s*:\s*(.*?)\s*-->",
+    r"<!--\s*(anki-id|anki-hash|anki-mod|deck|tags|status|model|audio|source|replaces-nid|external-id)\s*:\s*(.*?)\s*-->",
     re.IGNORECASE,
 )
 CLOZE_RE = re.compile(r"\{\{c\d+::")
@@ -75,6 +75,7 @@ class CardBlock:
     raw_text: str
     anki_id: Optional[int] = None
     anki_hash: Optional[str] = None
+    anki_mod: Optional[int] = None
     deck: str = "Default"
     tags: List[str] = field(default_factory=list)
     status: str = "approved"
@@ -231,6 +232,7 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
     external_id: Optional[str] = None
     anki_id: Optional[int] = None
     anki_hash: Optional[str] = None
+    anki_mod: Optional[int] = None
 
     for match in DIRECTIVE_RE.finditer(raw_block):
         key = match.group(1).lower()
@@ -242,6 +244,11 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
                 pass
         elif key == "anki-hash" and val:
             anki_hash = val
+        elif key == "anki-mod":
+            try:
+                anki_mod = int(val)
+            except ValueError:
+                pass
         elif key == "deck" and val:
             deck = val
         elif key == "tags":
@@ -265,6 +272,7 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
         raw_text=raw_block,
         anki_id=anki_id,
         anki_hash=anki_hash,
+        anki_mod=anki_mod,
         deck=deck,
         tags=tags,
         status=status,
@@ -678,9 +686,10 @@ def upsert_directive(raw_block: str, name: str, value: str) -> str:
 
 
 def mark_block_deleted(raw_block: str) -> str:
-    """Strip anki-id/anki-hash and rewrite status: delete -> status: deleted."""
+    """Strip anki-id/anki-hash/anki-mod and rewrite status: delete -> status: deleted."""
     out = re.sub(r"<!--\s*anki-id\s*:.*?-->\n?", "", raw_block, flags=re.IGNORECASE)
     out = re.sub(r"<!--\s*anki-hash\s*:.*?-->\n?", "", out, flags=re.IGNORECASE)
+    out = re.sub(r"<!--\s*anki-mod\s*:.*?-->\n?", "", out, flags=re.IGNORECASE)
     out = re.sub(
         r"<!--\s*status\s*:\s*delete\s*-->",
         "<!-- status: deleted -->",
@@ -718,6 +727,19 @@ def suspend_note_cards(client: AnkiConnectClient, note_id: int) -> None:
         client.invoke("suspend", cards=card_ids)
 
 
+def _note_mod(client: AnkiConnectClient, note_id: int) -> Optional[int]:
+    """Best-effort fetch of a note's `mod` timestamp (used for anki-mod directives)."""
+    try:
+        info = client.invoke("notesInfo", notes=[note_id])
+    except AnkiConnectError:
+        return None
+    if info and isinstance(info, list) and info[0]:
+        mod = info[0].get("mod")
+        if mod is not None:
+            return int(mod)
+    return None
+
+
 def atomic_write_text(path: Path, content: str) -> None:
     """Atomically overwrite a file via temporary sibling + os.replace."""
     fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
@@ -867,6 +889,9 @@ def sync_file(
                     suspend_note_cards(client, int(note_id))
                 new_block = upsert_directive(raw_block, "anki-hash", card_hash)
                 new_block = upsert_directive(new_block, "anki-id", str(int(note_id)))
+                mod_val = _note_mod(client, int(note_id))
+                if mod_val is not None:
+                    new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
                 updated_blocks.append(new_block)
                 file_modified = True
                 stats["created"] += 1
@@ -896,6 +921,9 @@ def sync_file(
                     if should_suspend:
                         suspend_note_cards(client, card.anki_id)
                     new_block = upsert_directive(raw_block, "anki-hash", card_hash)
+                    mod_val = info[0].get("mod") if info and info[0] else None
+                    if mod_val is not None:
+                        new_block = upsert_directive(new_block, "anki-mod", str(int(mod_val)))
                     if new_block != raw_block:
                         file_modified = True
                     updated_blocks.append(new_block)
@@ -918,6 +946,9 @@ def sync_file(
                             suspend_note_cards(client, int(new_id))
                         new_block = upsert_directive(raw_block, "anki-hash", card_hash)
                         new_block = upsert_directive(new_block, "anki-id", str(int(new_id)))
+                        mod_val = _note_mod(client, int(new_id))
+                        if mod_val is not None:
+                            new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
                         updated_blocks.append(new_block)
                         file_modified = True
                         stats["created"] += 1
diff --git a/tests/test_pull_deck_merge.py b/tests/test_pull_deck_merge.py
new file mode 100644
index 0000000..21ddc45
--- /dev/null
+++ b/tests/test_pull_deck_merge.py
@@ -0,0 +1,368 @@
+#!/usr/bin/env python3
+"""Offline unittest suite for Phase 4b: spool-pull (FUT-007/015) + spool-deck-merge (FUT-012).
+
+Hermetic: mock AnkiConnect v6 (pull) and /api/v1 (deck-merge) HTTP servers +
+tmp .cards.md files. Never touches the real Anki profile.
+"""
+
+from __future__ import annotations
+
+import copy
+import io
+import json
+import shutil
+import sys
+import tempfile
+import threading
+import unittest
+from contextlib import redirect_stdout
+from http.server import BaseHTTPRequestHandler, HTTPServer
+from pathlib import Path
+from typing import Any, Dict, List
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+from spool import deck_merge, pull, sync_md
+from spool import profile_adapter
+
+
+# ---------------------------------------------------------------------------
+# Mock AnkiConnect v6 (pull)
+# ---------------------------------------------------------------------------
+
+class MockV6:
+    def __init__(self) -> None:
+        # nid -> {"fields": {Front, Back}, "tags": [...], "mod": int, "deck": str}
+        self.notes: Dict[int, Dict[str, Any]] = {}
+        self.calls: List[tuple] = []
+
+
+def make_v6_handler(state: MockV6):
+    class Handler(BaseHTTPRequestHandler):
+        def log_message(self, fmt, *args) -> None:
+            return
+
+        def do_POST(self) -> None:
+            length = int(self.headers.get("Content-Length", "0"))
+            body = json.loads(self.rfile.read(length).decode("utf-8"))
+            action = body["action"]
+            params = body.get("params", {})
+            state.calls.append((action, params))
+            result: Any = None
+            error = None
+            if action == "version":
+                result = 6
+            elif action == "notesInfo":
+                res = []
+                for nid in params["notes"]:
+                    n = state.notes.get(int(nid))
+                    if n:
+                        res.append({
+                            "noteId": int(nid), "modelName": "Basic",
+                            "fields": {k: {"value": v} for k, v in n["fields"].items()},
+                            "tags": n["tags"], "mod": n["mod"],
+                        })
+                    else:
+                        res.append({})
+                result = res
+            elif action == "findCards":
+                q = params.get("query", "")
+                if " OR " in q:
+                    ids = [int(p.split(":", 1)[1]) for p in q.split(" OR ") if p.startswith("nid:")]
+                    result = [nid * 10 for nid in ids if nid in state.notes]
+                elif q.startswith("nid:"):
+                    nid = int(q.split(":", 1)[1])
+                    result = [nid * 10] if nid in state.notes else []
+                else:
+                    result = []
+            elif action == "cardsInfo":
+                res = []
+                for cid in params["cards"]:
+                    nid = cid // 10
+                    n = state.notes.get(nid)
+                    if n:
+                        res.append({"cardId": cid, "note": nid, "deckName": n["deck"]})
+                result = res
+            elif action == "findNotes":
+                result = sorted(state.notes.keys())
+            else:
+                error = f"unsupported: {action}"
+            resp = json.dumps({"result": result, "error": error}).encode()
+            self.send_response(200)
+            self.send_header("Content-Type", "application/json")
+            self.send_header("Content-Length", str(len(resp)))
+            self.end_headers()
+            self.wfile.write(resp)
+
+    return Handler
+
+
+# ---------------------------------------------------------------------------
+# Mock AnkiConnect /api/v1 (deck-merge)
+# ---------------------------------------------------------------------------
+
+class MockV1:
+    def __init__(self) -> None:
+        self.presets: Dict[str, Dict[str, Any]] = {}
+        self.decks: Dict[str, Dict[str, Any]] = {}
+        self.operations: Dict[str, Dict[str, Any]] = {}
+        self.next_op = 1
+        self.calls: List[tuple] = []
+
+
+def make_v1_handler(state: MockV1):
+    class Handler(BaseHTTPRequestHandler):
+        def log_message(self, fmt, *args) -> None:
+            return
+
+        def do_POST(self) -> None:
+            if self.path != "/api/v1":
+                self.send_response(404)
+                self.end_headers()
+                return
+            length = int(self.headers.get("Content-Length", "0"))
+            req = json.loads(self.rfile.read(length).decode("utf-8"))
+            method = req["method"]
+            params = req.get("params", {})
+            state.calls.append((method, copy.deepcopy(params)))
+            result: Any = None
+            err = None
+            if method == "collection.get":
+                result = {"profile": "t", "session": "s", "scheduler": "fsrs"}
+            elif method == "decks.list":
+                result = list(state.decks.values())
+            elif method == "deckPresets.list":
+                result = [{"id": p["id"], "name": p["name"]} for p in state.presets.values()]
+            elif method == "deckPresets.get":
+                ref = params["preset"]
+                found = state.presets.get(str(ref.get("id")))
+                result = copy.deepcopy(found) if found else None
+                if not found:
+                    err = {"code": -1, "message": "not found"}
+            elif method == "operations.get":
+                result = copy.deepcopy(state.operations.get(str(params["operationId"]), {"state": "failed"}))
+            elif method in ("deckPresets.assign", "deckPresets.delete", "deckPresets.update"):
+                op_id = f"op-{state.next_op}"
+                state.next_op += 1
+                if method == "deckPresets.assign":
+                    pid = str(params["preset"]["id"])
+                    for dref in params["decks"]:
+                        state.decks[str(dref["id"])]["presetId"] = pid
+                elif method == "deckPresets.delete":
+                    pid = str(params["preset"]["id"])
+                    rep = str((params.get("replacement") or {}).get("id") or "1")
+                    for d in state.decks.values():
+                        if d["presetId"] == pid:
+                            d["presetId"] = rep
+                    state.presets.pop(pid, None)
+                state.operations[op_id] = {"operationId": op_id, "state": "succeeded", "result": {}}
+                result = {"operationId": op_id, "method": method}
+            else:
+                err = {"code": -32601, "message": f"unknown {method}"}
+            resp = json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": result,
+                               "error": err}).encode()
+            self.send_response(200)
+            self.send_header("Content-Type", "application/json")
+            self.send_header("Content-Length", str(len(resp)))
+            self.end_headers()
+            self.wfile.write(resp)
+
+    return Handler
+
+
+def _preset(pid: str, name: str, dr: float) -> Dict[str, Any]:
+    return {"id": pid, "name": name, "settings": {"desiredRetention": dr}}
+
+
+# ---------------------------------------------------------------------------
+# Tests
+# ---------------------------------------------------------------------------
+
+class PullTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_pull_test_"))
+        self.state = MockV6()
+        # 4 notes: mod 2000, fields edited "on mobile"
+        for nid in (1, 2, 3, 4, 9001):
+            self.state.notes[nid] = {
+                "fields": {"Front": f"front-{nid}-anki", "Back": f"back-{nid}-anki"},
+                "tags": ["tech"], "mod": 2000, "deck": "Tech::Test",
+            }
+        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+
+        # build a .cards.md with 4 classified cards
+        self.md = self.tmp / "test.cards.md"
+
+        def block(nid: int, q: str, a: str, anki_mod: int, hash_of: Optional[tuple] = None) -> str:
+            # hash_of: (q, a) whose hash should be stored (to simulate md edits)
+            hq, ha = hash_of or (q, a)
+            probe = sync_md.parse_card_block(f"Q: {hq}\nA: {ha}", 0, {"deck": "Tech::Test"})
+            _, _, h = pull.derive_md_hash(probe, self.md)
+            return (f"<!-- anki-id: {nid} -->\n<!-- anki-hash: {h} -->\n<!-- anki-mod: {anki_mod} -->\n\n"
+                    f"Q: {q}\nA: {a}")
+
+        blocks = [
+            block(1, "q1", "a1", 2000),                       # in_sync
+            block(2, "q2", "a2", 1000),                       # anki_changed (mod newer)
+            block(3, "q3-edited", "a3", 2000, hash_of=("q3", "a3")),  # md_changed
+            block(4, "q4-edited", "a4", 1000, hash_of=("q4", "a4")),  # conflict
+        ]
+        self.md.write_text(
+            "---\ndeck: Tech::Test\nstatus: approved\n---\n\n" + "\n\n---\n\n".join(blocks) + "\n",
+            encoding="utf-8",
+        )
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_classification(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = pull.main(["--json", "--url", self.url, str(self.md)])
+        self.assertEqual(rc, 0)
+        data = json.loads(buf.getvalue())
+        self.assertEqual(data["source"], "ankiconnect")
+        by_id = {s["anki_id"]: s["class"] for s in data["states"]}
+        self.assertEqual(by_id[1], "in_sync")
+        self.assertEqual(by_id[2], "anki_changed")
+        self.assertEqual(by_id[3], "md_changed")
+        self.assertEqual(by_id[4], "conflict")
+        self.assertEqual(data["counts"]["conflict"], 1)
+
+    def test_apply_pull_and_recheck(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = pull.main(["--json", "--apply", "--on-conflict", "skip", "--url", self.url, str(self.md)])
+        self.assertEqual(rc, 0)
+        data = json.loads(buf.getvalue())
+        self.assertEqual(data["pulled"], 1)  # only card 2 (conflict skipped)
+        self.assertEqual(data["written_files"], [str(self.md)])
+
+        text = self.md.read_text(encoding="utf-8")
+        self.assertIn("back-2-anki", text)          # Anki side pulled into md
+        self.assertIn("<!-- anki-mod: 2000 -->", text)
+        # card 4 (conflict, policy skip) must still have its local edit
+        self.assertIn("q4-edited", text)
+
+        # re-run check: card 2 now in_sync
+        buf2 = io.StringIO()
+        with redirect_stdout(buf2):
+            pull.main(["--json", "--url", self.url, str(self.md)])
+        data2 = json.loads(buf2.getvalue())
+        by_id = {s["anki_id"]: s["class"] for s in data2["states"]}
+        self.assertEqual(by_id[2], "in_sync")
+
+    def test_apply_pull_conflict_policy(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = pull.main(["--json", "--apply", "--on-conflict", "pull", "--url", self.url, str(self.md)])
+        self.assertEqual(rc, 0)
+        data = json.loads(buf.getvalue())
+        self.assertEqual(data["pulled"], 2)  # card 2 + conflict card 4
+        self.assertIn("back-4-anki", self.md.read_text(encoding="utf-8"))
+
+    def test_new_notes_import_as_drafts(self) -> None:
+        inbox = self.tmp / "inbox.cards.md"
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = pull.main(["--json", "--apply", "--new", "--inbox", str(inbox),
+                            "--url", self.url, str(self.md)])
+        self.assertEqual(rc, 0)
+        data = json.loads(buf.getvalue())
+        self.assertEqual(len(data["new_notes"]), 1)  # only 9001 is unknown
+        self.assertEqual(data["new_notes"][0]["id"], 9001)
+        text = inbox.read_text(encoding="utf-8")
+        self.assertIn("<!-- anki-id: 9001 -->", text)
+        self.assertIn("<!-- status: draft -->", text)
+        self.assertIn("front-9001-anki", text)
+
+    def test_html_inverse(self) -> None:
+        self.assertEqual(pull.anki_html_to_md("<b>hi</b> <i>there</i>"), "**hi** *there*")
+        self.assertEqual(pull.anki_html_to_md("a<br>b"), "a\nb")
+        self.assertEqual(pull.anki_html_to_md("`x`"), "`x`")  # already md-safe passthrough
+        self.assertEqual(pull.anki_html_to_md("<code>x_1</code>"), "`x_1`")
+        self.assertEqual(pull.anki_html_to_md("\\(x^2\\)"), "$x^2$")
+        self.assertEqual(pull.anki_html_to_md("[sound:kokoro_ja_1.mp3]hi"), "hi")
+        self.assertEqual(pull.fields_to_body("Basic", {"Front": "Q?", "Back": "A."}), "Q:\nQ?\nA:\nA.")
+        self.assertEqual(pull.fields_to_body("Cloze", {"Text": "{{c1::x}} y", "Extra": "e"}),
+                         "{{c1::x}} y\nExtra:\ne")
+
+
+class DeckMergeTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_deckmerge_test_"))
+        self.state = MockV1()
+        self.state.presets = {
+            "1": _preset("1", "Default", 0.9),
+            "100": _preset("100", "AF: languages-hebrew-modern [90%]", 0.90),
+            "102": _preset("102", "AF: languages-japanese [90%]", 0.90),
+            "101": _preset("101", "AF: tech [88%]", 0.88),
+            "200": _preset("200", "Python", 0.90),      # legacy, wrong home for Languages deck
+            "999": _preset("999", "OldUnused", 0.50),    # legacy, unused
+        }
+        self.state.decks = {
+            "1": {"id": "1", "name": "Default", "kind": "normal", "presetId": "1"},
+            "10": {"id": "10", "name": "Languages::Japanese", "kind": "normal", "presetId": "200"},
+            "11": {"id": "11", "name": "Tech::OS", "kind": "normal", "presetId": "101"},
+            "12": {"id": "12", "name": "Random::Stuff", "kind": "normal", "presetId": "1"},
+        }
+        self.server = HTTPServer(("127.0.0.1", 0), make_v1_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_pure_plan(self) -> None:
+        decks = [profile_adapter.DeckRecord(id=d["id"], name=d["name"], kind=d["kind"], preset_id=d["presetId"])
+                 for d in self.state.decks.values()]
+        presets = [profile_adapter.PresetRecord(id=p["id"], name=p["name"], settings=p["settings"])
+                   for p in self.state.presets.values()]
+        plan = deck_merge.build_merge_plan(decks, presets)
+        self.assertEqual(plan.ok, 1)  # Tech::OS already on AF: tech
+        self.assertEqual(len(plan.assignments), 1)
+        a = plan.assignments[0]
+        self.assertEqual(a.deck_name, "Languages::Japanese")
+        self.assertEqual(a.to_preset, "102")  # bucket slug match wins over generic managed preset
+        self.assertEqual(a.tier, "Languages")
+        self.assertIn("Scriptures", plan.needs_preset)  # no 92% preset exists
+        self.assertIn("CVG", plan.needs_preset)
+        self.assertIn("999", plan.prune_candidates)
+        self.assertIn("200", plan.prune_candidates)  # legacy, unused after reassignment
+        self.assertNotIn("100", plan.prune_candidates)  # managed never pruned
+        self.assertNotIn("1", plan.prune_candidates)
+
+    def test_cli_dry_run_json_and_apply(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = deck_merge.main(["--json", "--url", self.url, "--db", str(self.tmp / "x.anki2")])
+        self.assertEqual(rc, 0)
+        data = json.loads(buf.getvalue())
+        self.assertFalse(data["applied"])
+        self.assertEqual(len(data["assignments"]), 1)
+
+        buf2 = io.StringIO()
+        with redirect_stdout(buf2):
+            rc2 = deck_merge.main(["--json", "--apply", "--prune", "--url", self.url,
+                                   "--db", str(self.tmp / "x.anki2")])
+        self.assertEqual(rc2, 0)
+        data2 = json.loads(buf2.getvalue())
+        self.assertTrue(data2["applied"])
+        # v1 calls: assign Languages::Japanese -> 100; prune 200 and 999
+        assigns = [c for c in self.state.calls if c[0] == "deckPresets.assign"]
+        self.assertEqual(len(assigns), 1)
+        self.assertEqual(str(assigns[0][1]["preset"]["id"]), "102")
+        self.assertEqual(self.state.decks["10"]["presetId"], "102")
+        deletes = [c for c in self.state.calls if c[0] == "deckPresets.delete"]
+        self.assertEqual(len(deletes), 2)
+        self.assertNotIn("999", self.state.presets)
+        self.assertNotIn("200", self.state.presets)
+
+
+if __name__ == "__main__":
+    unittest.main()
```
