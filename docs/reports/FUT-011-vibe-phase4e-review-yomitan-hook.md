# FUT-011 — Phase 4e: `spool-review` TUI (FUT-011) + `spool-yomitan` shim (FUT-013) + `spool-loom-hook` (FUT-001)

- **Agent:** vibe (Mistral Vibe) — branch `task/FUT-011`, worktree `/home/lukexodus/projects/spool-FUT-011` (**stacked chain — merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003 → FUT-011**)
- **Commits:** `6a5baf7` (implementation), `28a91ec` (patch file)
- **Patch:** `patch/FUT-011-vibe-phase4e-review-yomitan-hook.patch`
- **Decision:** `[D-08]`

## Executive Summary

Phase 4e (desktop capture/review) done. **(FUT-011)** `spool-review` is a terminal review TUI: lists due cards (live `findCards is:due`, SQLite-RO fallback), Enter reveals the back, 1–4 grades go through AnkiConnect `guiAnswerCard` (support verified live against the running addon) so FSRS stays honest; `--list --json` is read-only. Live smoke against the real collection listed real due cards (`Morbidity`, `Admissible`, …) with backs. **(FUT-013)** `spool-yomitan` is a local AnkiConnect shim on `127.0.0.1:8766`: point Yomitan's AnkiConnect URL here and `addNote`/`multi` payloads become `status: draft` blocks in the Markdown inbox (`<!-- source: yomitan -->`, no anki-id — approval + `anki-sync-md` create the real note); all other actions get benign canned replies so the Yomitan UI keeps working. **(FUT-001)** `spool-loom-hook` triggers `loom-batch` drafting from a `loom weave` topic dir (one-shot) or polls a root with `--watch` — filesystem-only coupling to loom, per `[D-03]`.

## Implementation Details

- `src/spool/review.py`: `fetch_due_cards` (live batched `cardsInfo` with front/back field mapping incl. custom models; SQLite fallback joining all non-front fields), `run_session` (line-based loop, injectable input/print for tests), `grade_live` via `guiAnswerCard`, session stats; non-tty guard → suggests `--list`.
- `src/spool/yomitan.py`: `ThreadingHTTPServer` shim, `note_to_draft_block` (reuses `pull.fields_to_body`), `append_draft` (atomic, frontmatter if new), stable fake note ids (sha1 of payload) for Yomitan dedup, `--once` for testing, canned responses (`version`, `deckNames`, `canAddNote`, …).
- `src/spool/loom_hook.py`: `hook_dir` (requires `syllabus.md`, delegates to `loom_batch.main`, `--dry-run` validation), `watch` polling loop.
- `src/spool/core`: `sqlite_ro.fetch_due_card_ids` + `AnkiGateway.due_card_ids` (live-first, SQLite fallback, deck filter).
- Wiring: entrypoints (`spool-review`/`spool-yomitan`/`spool-loom-hook` + `anki-*`), hub actions 25–27, install-bin, apc-bundle, README, USER-GUIDE, status.md, `[D-08]`.

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 57 tests … OK** (8 new in `tests/test_phase4e.py`: due fetch live + sqlite, session grading asserts `guiAnswerCard(1, ease=3)` called exactly once, `--list --json`; shim: addNote→draft block with no anki-id, canned actions, multi; hook: missing-syllabus error, dry-run, real `--backend none` run producing `<topic>.cards.md`).
- Live probes: AnkiConnect `guiAnswerCard` supported (bogus id → `result: False`, not an error); `findCards is:due` → 6,262; `spool-review --list --json --limit 2` → real cards with front+back; `spool-loom-hook /nonexistent` → clean error exit 1.
- Not verifiable in sandbox: actual interactive TUI session (no tty) and Yomitan browser round-trip — both are thin layers over unit-tested functions; shim tested over real HTTP on an ephemeral port.

## Items for APC AI attention

1. Merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003 → FUT-011. `[D-08]` not APC-reserved.
2. To activate the Yomitan shim: set Yomitan → AnkiConnect URL to `http://127.0.0.1:8766` and run `anki-yomitan` (e.g., as a systemd user service); keep Anki GUI on :8765 for sync.
3. `spool-review` grading requires Anki open; with Anki closed it degrades to read-only `--list` (by design — no fake grading, constitution Law 4).
4. Remaining backlog: FUT-002 (image occlusion pipeline — the last big one) and FUT-004 (JP/ZH Whisper + HE/AR TTS models, ops not code).

## Git Diff (verbatim `git diff a332c6e..6a5baf7`, index lines included)

```diff
diff --git a/README.md b/README.md
index 1b8fa65..226223d 100644
--- a/README.md
+++ b/README.md
@@ -226,6 +226,9 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-lint` (`spool-lint`) | [lint.py](file:///home/lukexodus/projects/spool/src/spool/lint.py) | Card quality linter (8 LEARNING-CONSTITUTION rules); `--json`, exit 1 on errors; also the `card-quality` check in `anki-doctor` |
 | `anki-nudge` (`spool-nudge`) | [nudge.py](file:///home/lukexodus/projects/spool/src/spool/nudge.py) | Compact due + leech hotspots + retention-alert JSON for the Omarchy bar widget (FUT-010); repo copy of the widget: `omarchy/local.anki/BarWidget.qml` |
 | `anki-leech-sweep` (`spool-leech-sweep`) | [leech_sweep.py](file:///home/lukexodus/projects/spool/src/spool/leech_sweep.py) | FUT-003: deck-filtered leech hotspot report, `--doctor` redraft (with `--vault-context`), `--suspend-new --apply` for unseen cards |
+| `anki-review` (`spool-review`) | [review.py](file:///home/lukexodus/projects/spool/src/spool/review.py) | FUT-011: terminal review TUI for due cards (grades via AnkiConnect `guiAnswerCard`); `--list --json` read-only |
+| `anki-yomitan` (`spool-yomitan`) | [yomitan.py](file:///home/lukexodus/projects/spool/src/spool/yomitan.py) | FUT-013: AnkiConnect shim on :8766 — Yomitan `addNote` becomes `.cards.md` drafts (point Yomitan here instead of :8765) |
+| `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index e6f1a05..9936134 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -26,6 +26,7 @@
 │   │   └── STANDALONE-PROMPT-TEMPLATE.md
 │   ├── reports
 │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
+│   │   ├── FUT-003-vibe-phase4d-nudges-sweep.md
 │   │   ├── FUT-006-vibe-stats-doctor-core.md
 │   │   ├── FUT-007-vibe-pull-deck-merge.md
 │   │   ├── FUT-014-vibe-phase4c-drafting-friction.md
@@ -49,6 +50,7 @@
 │       └── BarWidget.qml
 ├── patch
 │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
+│   ├── FUT-003-vibe-phase4d-nudges-sweep.patch
 │   ├── FUT-006-vibe-stats-doctor-core.patch
 │   ├── FUT-007-vibe-pull-deck-merge.patch
 │   ├── FUT-014-vibe-phase4c-drafting-friction.patch
@@ -84,22 +86,26 @@
 │       ├── leech_sweep.py
 │       ├── lint.py
 │       ├── loom_batch.py
+│       ├── loom_hook.py
 │       ├── mcp_server.py
 │       ├── nudge.py
 │       ├── profile_adapter.py
 │       ├── profile_compiler.py
 │       ├── profiles.py
 │       ├── pull.py
+│       ├── review.py
 │       ├── shadow.py
 │       ├── stats.py
 │       ├── summrize_parser.py
 │       ├── summrize.py
 │       ├── sync_md.py
-│       └── triage.py
+│       ├── triage.py
+│       └── yomitan.py
 ├── tests
 │   ├── test_anki_toolkit.py
 │   ├── test_phase4c.py
 │   ├── test_phase4d.py
+│   ├── test_phase4e.py
 │   ├── test_profiles.py
 │   ├── test_pull_deck_merge.py
 │   ├── test_stats_doctor.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index d3eaed1..bb698c4 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -70,3 +70,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** The bar is a read-only surface, so it must never block or crash when Anki is closed — hence the fallback chain and `source` field. Suspension of ~4,400 unseen cards is a reversible but user-visible Anki mutation, so it stays behind an explicit `--apply` + live-Anki requirement.
 - **Affects:** `src/spool/nudge.py`, `src/spool/leech_sweep.py` (new), `omarchy/local.anki/BarWidget.qml` (new repo copy) + live `~/.config/omarchy/plugins/local.anki/BarWidget.qml`, `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4d.py`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-07 was not APC-reserved; renumber at merge if needed. NOTE: this task modified a file OUTSIDE the repo (`~/.config/omarchy/plugins/local.anki/BarWidget.qml`) — the only out-of-repo change in the stack; flagged per AGENTS.md worktree rules.
+
+---
+
+**[D-08]** Phase 4e desktop capture/review: review TUI grades only via AnkiConnect `guiAnswerCard`; Yomitan shim drafts to Markdown instead of Anki; loom hook is filesystem-triggered.
+- **Date / Session:** 2026-11-29 (task FUT-011)
+- **Decision:** (1) FUT-011 `spool-review`: due-card list comes from live `findCards is:due` with SQLite-RO fallback; grading goes **only** through AnkiConnect `guiAnswerCard` (verified supported on the live addon) — with Anki closed it degrades to `--list` read-only mode, never fake-grades. (2) FUT-013 `spool-yomitan`: a local shim on `127.0.0.1:8766` — Yomitan's AnkiConnect URL should point here; `addNote`/`multi` payloads are converted (via `pull.fields_to_body`) into `status: draft` blocks in the Markdown inbox with `<!-- source: yomitan -->` and **no anki-id** (approval + sync-md create the real note later); all other actions get benign canned replies so Yomitan UI keeps working. (3) FUT-001 `spool-loom-hook`: filesystem-triggered (one-shot topic dir or `--watch` polling for `*/syllabus.md`), delegating to `loom_batch` — no merge with the loom repo, per [D-03].
+- **Reasoning:** Reviews must hit Anki's real scheduler to keep FSRS honest (constitution Law 4) — no local re-implementation of scheduling. Browser mining must respect the human approval gate, so the shim never writes to Anki. Loom integration stays decoupled: filesystem hooks only.
+- **Affects:** `src/spool/review.py`, `src/spool/yomitan.py`, `src/spool/loom_hook.py` (new), `src/spool/core/sqlite_ro.py` + `anki_gateway.py` (`due_card_ids`), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4e.py`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-08 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 21fc9c3..b91d3ed 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -54,7 +54,8 @@ Quick start in one command: **`anki-hub`** — a single fzf palette listing all
 | 2. Triage | `anki-triage` | `fzf` + `bat` TUI: `Enter` approve, `Ctrl-A` all, `Ctrl-E` edit, `Ctrl-D` delete, `Ctrl-S` suspend |
 | 3. Sync | `anki-sync-md` | Push approved cards; hash-skip unchanged; Obsidian backlinks; Kokoro TTS audio; `--dry-run` to preview |
 | 4. Pull | `anki-pull --apply --on-conflict skip` | Bring mobile/Anki edits back into `.cards.md`; `--new` imports AnkiDroid/Yomitan captures as drafts (see [Two-Way Sync Guide](TWO-WAY-SYNC-GUIDE.md)) |
-| 5. Check | `anki-stats` | Per-deck true retention vs tier target, 7-day workload forecast, leech hotspots (see [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md)) |
+| 5. Review | `anki-review` | Terminal TUI: Enter reveals the back, 1–4 grades via AnkiConnect (FUT-011); `--list --json` to just see due cards |
+| 5b. Check | `anki-stats` | Per-deck true retention vs tier target, 7-day workload forecast, leech hotspots (see [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md)) |
 | 6. Repair | `anki-leech-doctor --vault-context` / `anki-leech-sweep --deck … --doctor` | Diagnoses leeches (design bug, not learner bug) with your vault notes as context, and drafts replacements |
 
 Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift), `anki-deck-merge` (tier consolidation plan), `anki-bridge` (cross-domain synthesis cards), `anki-shadow` (speaking drills).
@@ -77,6 +78,9 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-lint` | card quality linter — 8 LEARNING-CONSTITUTION rules (L1–L8) over `.cards.md`; `--json`, exit 1 on errors (FUT-008) | read-only |
 | `spool-nudge` | compact `due + leeches + retention_alerts` JSON consumed by the Omarchy bar widget (FUT-010) | read-only |
 | `spool-leech-sweep` | deck-filtered leech hotspot report; `--doctor` redrafts; `--suspend-new --apply` suspends unseen cards (FUT-003) | Anki only with `--apply` |
+| `spool-review` | terminal review TUI for due cards — grades via AnkiConnect `guiAnswerCard`; `--list --json` read-only (FUT-011) | Anki (grading only) |
+| `spool-yomitan` | AnkiConnect shim on `127.0.0.1:8766`: point Yomitan here; `addNote` becomes md drafts (FUT-013) | md (drafts) |
+| `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 32663e1..45ae61e 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -62,15 +62,15 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-008 | Card quality linter `spool-lint` (`src/spool/lint.py`) + doctor `card-quality` check | `done` | 8 constitution-grounded rules (L1–L8); `--json`, exit 1 on errors; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
 | FUT-003 | Leech sweep tooling `spool-leech-sweep` (`src/spool/leech_sweep.py`) | `done` | Deck-filtered hotspot report (live+SQLite), `--doctor` redraft with `--vault-context`, `--suspend-new --apply` (dry-run default); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
 | FUT-010 | Bar nudges via `spool-nudge` + Omarchy widget | `done` | `spool-nudge --json` = due + leech hotspots + retention alerts; widget `omarchy/local.anki/BarWidget.qml` (deployed to `~/.config/omarchy/plugins/local.anki/`) shows ⚠ badge, falls back to `anki-due --json`; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
+| FUT-011 | `spool-review` terminal review TUI (`src/spool/review.py`) | `done` | Due cards via live/SQLite, grades through AnkiConnect `guiAnswerCard` (verified supported), `--list --json` read-only; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
+| FUT-013 | `spool-yomitan` AnkiConnect shim on :8766 (`src/spool/yomitan.py`) | `done` | Yomitan `addNote`/`multi` → `status: draft` blocks in the inbox (no anki-id; sync creates real notes); other actions get canned replies; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
+| FUT-001 | `spool-loom-hook` (`src/spool/loom_hook.py`) | `done` | one-shot topic-dir hook into loom-batch + `--watch` polling mode; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
 | ID | Idea |
 | :--- | :--- |
-| FUT-001 | Loom direct integration (auto `loom-batch` after `loom weave` / vault export) |
 | FUT-002 | Native Image Occlusion pipeline from tapestry/screenshots/OCR |
 | FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS |
-| FUT-011 | `spool-review` desktop review TUI |
-| FUT-013 | `spool-yomitan` browser mining into `.cards.md` drafts |
 
 Architecture for all Phase 4+ work: `src/spool/core/` (see `docs/specs/phase4-core-architecture.md`, `[D-04]`).
diff --git a/pyproject.toml b/pyproject.toml
index d998157..5d28e4f 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -30,6 +30,9 @@ spool-deck-merge = "spool.deck_merge:main"
 spool-lint = "spool.lint:main"
 spool-nudge = "spool.nudge:main"
 spool-leech-sweep = "spool.leech_sweep:main"
+spool-review = "spool.review:main"
+spool-yomitan = "spool.yomitan:main"
+spool-loom-hook = "spool.loom_hook:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
@@ -50,6 +53,9 @@ anki-deck-merge = "spool.deck_merge:main"
 anki-lint = "spool.lint:main"
 anki-nudge = "spool.nudge:main"
 anki-leech-sweep = "spool.leech_sweep:main"
+anki-review = "spool.review:main"
+anki-yomitan = "spool.yomitan:main"
+anki-loom-hook = "spool.loom_hook:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/spool"]
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index b9ecafc..637cea8 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -46,6 +46,9 @@ PROFILE_DEV=(
   src/spool/lint.py
   src/spool/nudge.py
   src/spool/leech_sweep.py
+  src/spool/review.py
+  src/spool/yomitan.py
+  src/spool/loom_hook.py
   omarchy/local.anki/BarWidget.qml
   src/spool/leech_doctor.py
   src/spool/mcp_server.py
@@ -59,6 +62,7 @@ PROFILE_DEV=(
   tests/test_pull_deck_merge.py
   tests/test_phase4c.py
   tests/test_phase4d.py
+  tests/test_phase4e.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
index cc13f12..28f919e 100755
--- a/scripts/install-bin.sh
+++ b/scripts/install-bin.sh
@@ -29,6 +29,9 @@ ENTRIES=(
   "lint.py:anki-lint spool-lint"
   "nudge.py:anki-nudge spool-nudge"
   "leech_sweep.py:anki-leech-sweep spool-leech-sweep"
+  "review.py:anki-review spool-review"
+  "yomitan.py:anki-yomitan spool-yomitan"
+  "loom_hook.py:anki-loom-hook spool-loom-hook"
 )
 
 SRC_DIR="$(pwd)/src/spool"
diff --git a/src/spool/core/anki_gateway.py b/src/spool/core/anki_gateway.py
index 318aaed..38f6ede 100644
--- a/src/spool/core/anki_gateway.py
+++ b/src/spool/core/anki_gateway.py
@@ -181,6 +181,29 @@ class AnkiGateway:
 
     # -- live-first high-level reads ----------------------------------------
 
+    def due_card_ids(self, deck_name: str = "") -> List[int]:
+        """Card ids due now. Live findCards first; SQLite fallback. deck_name filters by substring."""
+        if self.live_available():
+            try:
+                q = "is:due"
+                if deck_name:
+                    q = f'is:due deck:"{deck_name}"'
+                return [int(c) for c in (self.invoke("findCards", query=q) or [])]
+            except AnkiAccessError:
+                pass
+        con = self.connect()
+        try:
+            info = sqlite_ro.fetch_col_info(con)
+            did = None
+            if deck_name:
+                for d in sqlite_ro.fetch_decks(con):
+                    if deck_name.lower() in d.name.lower():
+                        did = d.id
+                        break
+            return sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=did)
+        finally:
+            con.close()
+
     def due_summary(self) -> Dict[str, Any]:
         """Total due + per-deck breakdown. Live AnkiConnect first, SQLite fallback."""
         if self.live_available():
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
index c3b3530..84b3919 100644
--- a/src/spool/core/sqlite_ro.py
+++ b/src/spool/core/sqlite_ro.py
@@ -163,6 +163,19 @@ def fetch_forecast(con: sqlite3.Connection, days_since_crt: int, horizon_days: i
     }
 
 
+def fetch_due_card_ids(con: sqlite3.Connection, days_since_crt: int,
+                       did: Optional[int] = None) -> List[int]:
+    """Card ids due now (queue=1 or review/day-learning due <= today), optional deck."""
+    sql = (
+        "SELECT id FROM cards WHERE queue = 1 OR (queue IN (2, 3) AND due <= ?)"
+    )
+    params: tuple = (days_since_crt,)
+    if did is not None:
+        sql += " AND did = ?"
+        params = (days_since_crt, did)
+    return [int(r[0]) for r in con.execute(sql, params).fetchall()]
+
+
 def fetch_revlog(con: sqlite3.Connection, since_ms: int) -> List[RevlogRow]:
     return [
         RevlogRow(id=int(r[0]), cid=int(r[1]), ease=int(r[2]), ivl=int(r[3]),
diff --git a/src/spool/hub.py b/src/spool/hub.py
index c57a046..5a03f97 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -36,6 +36,9 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("22. Leech Doctor + Vault Context (FUT-005)", ["anki-leech-doctor", "--vault-context"]),
     ("23. Leech Sweep Report (deck-filtered hotspots)", ["anki-leech-sweep"]),
     ("24. Bar Nudge JSON (due + leeches + retention alerts)", ["anki-nudge", "--json"]),
+    ("25. Review Due Cards in Terminal (FUT-011)", ["anki-review"]),
+    ("26. List Due Cards (JSON)", ["anki-review", "--list", "--json"]),
+    ("27. Hook loom weave topic -> cards (FUT-001)", ["anki-loom-hook"]),
 ]
 
 
diff --git a/src/spool/loom_hook.py b/src/spool/loom_hook.py
new file mode 100644
index 0000000..cd2d2e2
--- /dev/null
+++ b/src/spool/loom_hook.py
@@ -0,0 +1,88 @@
+#!/usr/bin/env python3
+"""
+loom_hook.py - `spool-loom-hook` (FUT-001): trigger card drafting from loom output.
+
+Two modes:
+  spool-loom-hook <topic-dir>            one-shot: if <topic-dir>/syllabus.md exists,
+                                         run the loom-batch pipeline (same as anki-loom-batch)
+  spool-loom-hook --watch <dir> [...]    poll every --interval seconds for a new
+                                         <name>/syllabus.md under <dir> and hook it
+
+Designed to be called from loom's export step or a systemd/inotify watcher —
+spool stays decoupled from the loom repo; communication is via the filesystem.
+"""
+
+from __future__ import annotations
+
+import argparse
+import sys
+import time
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from . import loom_batch
+from .core.paths import default_paths
+
+
+def hook_dir(topic_dir: Path, backend: str = "auto", dry_run: bool = False) -> Dict[str, Any]:
+    """Run the loom-batch pipeline on a topic dir. Returns a result dict."""
+    topic_dir = Path(topic_dir).expanduser().resolve()
+    if not topic_dir.is_dir():
+        return {"ok": False, "error": f"not a directory: {topic_dir}"}
+    syllabus = topic_dir / "syllabus.md"
+    if not syllabus.is_file():
+        return {"ok": False, "error": f"no syllabus.md in {topic_dir} — not a loom weave topic?"}
+    if dry_run:
+        return {"ok": True, "dry_run": True, "topic": topic_dir.name}
+    rc = loom_batch.main([str(topic_dir), "--backend", backend])
+    out = topic_dir / f"{topic_dir.name}.cards.md"
+    return {"ok": rc == 0, "rc": rc, "topic": topic_dir.name, "cards_md": str(out) if out.is_file() else None}
+
+
+def watch(root: Path, interval: float, backend: str, seen: Optional[set] = None) -> None:
+    """Poll `root` for new */syllabus.md topic dirs and hook each once."""
+    root = Path(root).expanduser().resolve()
+    seen = seen if seen is not None else set()
+    print(f"watching {root} every {interval}s for new loom topics (Ctrl-C to stop)", flush=True)
+    try:
+        while True:
+            if root.is_dir():
+                for sub in sorted(root.iterdir()):
+                    if sub.is_dir() and (sub / "syllabus.md").is_file() and str(sub) not in seen:
+                        seen.add(str(sub))
+                        print(f"[hook] new topic: {sub.name}", flush=True)
+                        res = hook_dir(sub, backend=backend)
+                        print(f"[hook] {sub.name}: {'OK' if res.get('ok') else res.get('error')}", flush=True)
+            time.sleep(interval)
+    except KeyboardInterrupt:
+        print("watch stopped")
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-loom-hook",
+        description="FUT-001: hook loom weave topics -> .cards.md drafting (one-shot or --watch).",
+    )
+    p.add_argument("paths", nargs="*", help="topic dir(s) to hook now")
+    p.add_argument("--watch", metavar="ROOT", default=None, help="watch ROOT for new <topic>/syllabus.md dirs")
+    p.add_argument("--interval", type=float, default=30.0, help="watch poll interval seconds")
+    p.add_argument("--backend", default="auto", help="LLM backend (default auto -> Loom Shuttle)")
+    p.add_argument("--dry-run", action="store_true", help="validate dirs without drafting")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    rc = 0
+    for p in args.paths:
+        res = hook_dir(Path(p), backend=args.backend, dry_run=args.dry_run)
+        print(f"[hook] {p}: {res}")
+        if not res.get("ok"):
+            rc = 1
+    if args.watch:
+        watch(Path(args.watch), args.interval, args.backend)
+    return rc
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/review.py b/src/spool/review.py
new file mode 100644
index 0000000..0c28e6f
--- /dev/null
+++ b/src/spool/review.py
@@ -0,0 +1,206 @@
+#!/usr/bin/env python3
+"""
+review.py - `spool-review` (FUT-011): lightweight desktop review TUI.
+
+Review due cards from the terminal (foot/kitty) without opening the Anki GUI.
+Line-based loop: shows the front, Enter reveals the back, then grade
+1=Again 2=Hard 3=Good 4=Easy. Grading goes through AnkiConnect `guiAnswerCard`
+(live Anki required); with Anki closed, use `--list` (read-only via SQLite-RO).
+
+Honest grading is the point of retrieval practice (LEARNING-CONSTITUTION
+[P11]): grade what you actually recalled, not what you wish you knew.
+"""
+
+from __future__ import annotations
+
+import argparse
+import re
+import sys
+import time
+from dataclasses import dataclass
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from . import pull as spool_pull
+from .core.anki_gateway import AnkiGateway
+from .core.paths import default_paths
+
+EASE_LABELS = {1: "Again", 2: "Hard", 3: "Good", 4: "Easy"}
+
+
+@dataclass
+class ReviewCard:
+    card_id: int
+    note_id: int
+    deck: str
+    front: str
+    back: str
+    lapses: int
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {"card_id": self.card_id, "note_id": self.note_id, "deck": self.deck,
+                "front": self.front[:200], "back": self.back[:200], "lapses": self.lapses}
+
+
+def _plain(html_text: str) -> str:
+    return spool_pull.anki_html_to_md(html_text)
+
+
+def fetch_due_cards(gateway: AnkiGateway, deck_filter: str = "", limit: int = 50) -> List[ReviewCard]:
+    if gateway.live_available():
+        q = "is:due" + (f' deck:"{deck_filter}"' if deck_filter else "")
+        cids = gateway.invoke("findCards", query=q) or []
+        out: List[ReviewCard] = []
+        for chunk in [cids[i:i + 100] for i in range(0, len(cids), 100)]:
+            for c in gateway.invoke("cardsInfo", cards=chunk) or []:
+                fields = c.get("fields") or {}
+                front_key = next((k for k in fields if k.lower() in ("front", "text", "expression")), None)
+                front = fields[front_key]["value"] if front_key else (next(iter(fields.values()))["value"] if fields else "")
+                back_keys = [k for k in fields if k != front_key and k.lower() in ("back", "extra", "meaning", "reading", "definition")]
+                if back_keys:
+                    back = " | ".join(fields[k]["value"] for k in back_keys)
+                else:
+                    back = " | ".join(v["value"] for k, v in fields.items() if k != front_key)
+                out.append(ReviewCard(
+                    card_id=int(c["cardId"]), note_id=int(c.get("note") or 0),
+                    deck=str(c.get("deckName") or ""), front=_plain(front), back=_plain(back),
+                    lapses=int(c.get("lapses") or 0),
+                ))
+                if len(out) >= limit:
+                    return out
+        return out
+    # sqlite fallback (Anki closed): due cards + note fields
+    con = gateway.connect()
+    try:
+        from .core import sqlite_ro
+        info = sqlite_ro.fetch_col_info(con)
+        did = None
+        decks = sqlite_ro.fetch_decks(con)
+        if deck_filter:
+            for d in decks:
+                if deck_filter.lower() in d.name.lower():
+                    did = d.id
+                    break
+        cids = sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=did)[:limit]
+        cards = {c.id: c for c in sqlite_ro.fetch_cards(con) if c.id in set(cids)}
+        deck_of = {d.id: d.name for d in decks}
+        notes = {n.id: n for n in sqlite_ro.fetch_notes_full(con)}
+        models = sqlite_ro.fetch_models(con)
+        out = []
+        for cid in cids:
+            c = cards.get(cid)
+            if c is None:
+                continue
+            n = notes.get(c.nid)
+            if n is None:
+                continue
+            flds = [spool_pull.SOUND_RE.sub("", p) for p in n.flds.split("\x1f")]
+            front = _plain(flds[0]) if flds else ""
+            back = _plain(" | ".join(flds[1:])) if len(flds) > 1 else ""
+            out.append(ReviewCard(card_id=cid, note_id=n.id, deck=deck_of.get(c.did, ""),
+                                  front=front, back=back, lapses=c.lapses))
+        return out
+    finally:
+        con.close()
+
+
+def grade_live(gateway: AnkiGateway, card_id: int, ease: int) -> bool:
+    """Grade via AnkiConnect guiAnswerCard. Returns True on success."""
+    try:
+        res = gateway.invoke("guiAnswerCard", cardId=card_id, ease=ease)
+        return bool(res)
+    except Exception as exc:
+        print(f"  [grade failed: {exc}] — grade this card in the Anki GUI", file=sys.stderr)
+        return False
+
+
+def run_session(cards: List[ReviewCard], gateway: AnkiGateway, shuffle: bool,
+                input_fn=input, print_fn=print) -> Dict[str, int]:
+    import random
+    queue = list(cards)
+    if shuffle:
+        random.shuffle(queue)
+    stats = {"answered": 0, "again": 0, "skipped": 0, "graded": 0, "grade_failed": 0}
+    live = gateway.live_available()
+    if not live:
+        print_fn("Anki is closed — showing cards only (grade them in the Anki GUI). Use --list for a plain list.")
+    print_fn(f"\n{len(queue)} due card(s). Enter=show answer · grade 1/2/3/4 · s=skip · q=quit\n")
+    for i, card in enumerate(queue, 1):
+        print_fn(f"── {i}/{len(queue)} [{card.deck}] (lapses={card.lapses}) card={card.card_id}")
+        print_fn(f"FRONT: {card.front}\n")
+        ans = input_fn("[Enter] show answer · q quit · s skip: ").strip().lower()
+        if ans == "q":
+            break
+        if ans == "s":
+            stats["skipped"] += 1
+            continue
+        print_fn(f"BACK: {card.back}\n")
+        g = input_fn("grade 1=Again 2=Hard 3=Good 4=Easy (s=skip, q=quit): ").strip().lower()
+        if g == "q":
+            break
+        if g == "s":
+            stats["skipped"] += 1
+            continue
+        if g not in ("1", "2", "3", "4"):
+            print_fn("  (invalid grade, skipped)")
+            stats["skipped"] += 1
+            continue
+        ease = int(g)
+        stats["answered"] += 1
+        if ease == 1:
+            stats["again"] += 1
+        if live:
+            ok = grade_live(gateway, card.card_id, ease)
+            if ok:
+                stats["graded"] += 1
+            else:
+                stats["grade_failed"] += 1
+    return stats
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-review",
+        description="FUT-011: lightweight terminal review of due cards (grades via AnkiConnect guiAnswerCard; --list is read-only).",
+    )
+    p.add_argument("--deck", default="", help="deck substring filter")
+    p.add_argument("--limit", type=int, default=50, help="max cards (default 50)")
+    p.add_argument("--shuffle", action="store_true", help="shuffle the queue")
+    p.add_argument("--list", action="store_true", help="list due cards only (read-only, works with Anki closed)")
+    p.add_argument("--json", action="store_true", help="with --list: emit JSON")
+    p.add_argument("--db", default=None)
+    p.add_argument("--url", default=None)
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    paths = default_paths()
+    gateway = AnkiGateway(
+        paths=paths, base_url=args.url or "http://127.0.0.1:8765",
+        db_path=Path(args.db).expanduser() if args.db else None,
+    )
+    cards = fetch_due_cards(gateway, deck_filter=args.deck, limit=max(1, args.limit))
+    if args.list:
+        if args.json:
+            from .core import output
+            output.print_json({"source": gateway.channel, "count": len(cards),
+                               "cards": [c.to_dict() for c in cards]})
+        else:
+            for c in cards:
+                print(f"[{c.deck}] card={c.card_id} lapses={c.lapses} :: {c.front[:100]}")
+        return 0
+    if not cards:
+        print("No due cards. 🎉")
+        return 0
+    if not sys.stdin.isatty():
+        print("spool-review: interactive mode needs a tty — use --list / --json instead.", file=sys.stderr)
+        return 2
+    stats = run_session(cards, gateway, shuffle=args.shuffle)
+    print(f"\nsession: answered={stats['answered']} again={stats['again']} "
+          f"graded={stats['graded']} grade_failed={stats['grade_failed']} skipped={stats['skipped']}")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/yomitan.py b/src/spool/yomitan.py
new file mode 100644
index 0000000..27dd5b8
--- /dev/null
+++ b/src/spool/yomitan.py
@@ -0,0 +1,165 @@
+#!/usr/bin/env python3
+"""
+yomitan.py - `spool-yomitan` (FUT-013): local AnkiConnect shim for Yomitan/asbplayer.
+
+Point Yomitan's "AnkiConnect URL" at `http://127.0.0.1:8766` (this shim) instead
+of `:8765`. Instead of writing straight into Anki, `addNote` payloads are
+converted into `status: draft` blocks in the Markdown inbox (via
+pull.fields_to_body) — the human approval gate stays intact, and `anki-pull
+--new` remains the path for cards actually created in Anki. All other
+AnkiConnect actions get benign canned responses.
+"""
+
+from __future__ import annotations
+
+import argparse
+import hashlib
+import json
+import sys
+import threading
+from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from . import pull as spool_pull
+from . import sync_md
+from .core.paths import default_paths
+
+DEFAULT_PORT = 8766
+
+CANNED: Dict[str, Any] = {
+    "version": 6,
+    "deckNames": [],
+    "modelNames": [],
+    "findCards": [],
+    "findNotes": [],
+    "cardsInfo": [],
+    "notesInfo": [],
+    "canAddNote": True,
+}
+
+
+def note_to_draft_block(note: Dict[str, Any]) -> str:
+    """Convert a Yomitan addNote payload into a .cards.md draft block (no anki-id)."""
+    fields = {k: v for k, v in (note.get("fields") or {}).items()}
+    model = str(note.get("modelName") or "Basic")
+    deck = str(note.get("deckName") or "Inbox")
+    tags = [str(t) for t in (note.get("tags") or [])]
+    body = spool_pull.fields_to_body(model, fields)
+    lines = [
+        f"<!-- deck: {deck} -->",
+        "<!-- status: draft -->",
+        "<!-- source: yomitan -->",
+    ]
+    if tags:
+        lines.append(f"<!-- tags: [{', '.join(tags)}] -->")
+    return "\n".join(lines) + "\n\n" + body
+
+
+def append_draft(inbox: Path, block: str) -> None:
+    if inbox.exists():
+        content = inbox.read_text(encoding="utf-8").rstrip("\n") + "\n\n---\n\n" + block + "\n"
+    else:
+        inbox.parent.mkdir(parents=True, exist_ok=True)
+        content = "---\ndeck: Inbox\nstatus: draft\n---\n\n" + block + "\n"
+    sync_md.atomic_write_text(inbox, content)
+
+
+class ShimState:
+    def __init__(self, inbox: Path) -> None:
+        self.inbox = inbox
+        self.drafted = 0
+        self.lock = threading.Lock()
+        self.requests: List[Dict[str, Any]] = []
+
+
+def make_handler(state: ShimState):
+    class Handler(BaseHTTPRequestHandler):
+        def log_message(self, fmt, *args) -> None:
+            return
+
+        def _reply(self, result: Any, error: Any = None) -> None:
+            resp = json.dumps({"result": result, "error": error}).encode("utf-8")
+            self.send_response(200)
+            self.send_header("Content-Type", "application/json")
+            self.send_header("Content-Length", str(len(resp)))
+            self.end_headers()
+            self.wfile.write(resp)
+
+        def do_GET(self) -> None:
+            self._reply("spool-yomitan shim OK")
+
+        def do_POST(self) -> None:
+            length = int(self.headers.get("Content-Length", "0"))
+            try:
+                body = json.loads(self.rfile.read(length).decode("utf-8"))
+            except json.JSONDecodeError:
+                self._reply(None, "bad json")
+                return
+            state.requests.append(body)
+            action = body.get("action")
+            params = body.get("params") or {}
+
+            if action == "addNote":
+                note = params.get("note") or {}
+                block = note_to_draft_block(note)
+                with state.lock:
+                    append_draft(state.inbox, block)
+                    state.drafted += 1
+                # stable fake id so Yomitan's duplicate handling doesn't loop
+                fake_id = int(hashlib.sha1(json.dumps(note, sort_keys=True).encode()).hexdigest()[:8], 16)
+                self._reply(fake_id)
+            elif action == "multi":
+                results = []
+                for sub in params.get("actions") or []:
+                    if sub.get("action") == "addNote":
+                        note = (sub.get("params") or {}).get("note") or {}
+                        with state.lock:
+                            append_draft(state.inbox, note_to_draft_block(note))
+                            state.drafted += 1
+                        results.append(int(hashlib.sha1(json.dumps(note, sort_keys=True).encode()).hexdigest()[:8], 16))
+                    else:
+                        results.append(CANNED.get(sub.get("action"), None))
+                self._reply(results)
+            elif action in CANNED:
+                self._reply(CANNED[action])
+            else:
+                self._reply(None)  # benign no-op for anything else
+
+    return Handler
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-yomitan",
+        description="FUT-013: local AnkiConnect shim on :8766 — Yomitan addNote payloads become .cards.md drafts, not direct Anki writes.",
+    )
+    p.add_argument("--port", type=int, default=DEFAULT_PORT)
+    p.add_argument("--host", default="127.0.0.1")
+    p.add_argument("--inbox", default=None, help="draft inbox path (default: Flashcards/anki-inbox.cards.md)")
+    p.add_argument("--once", action="store_true", help="handle a single request then exit (testing)")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    inbox = Path(args.inbox).expanduser() if args.inbox else default_paths().inbox_md
+    state = ShimState(inbox)
+    server = ThreadingHTTPServer((args.host, args.port), make_handler(state))
+    print(f"spool-yomitan shim on http://{args.host}:{args.port} -> drafts to {inbox} "
+          f"(point Yomitan's AnkiConnect URL here)", flush=True)
+    try:
+        if args.once:
+            server.handle_request()
+        else:
+            server.serve_forever()
+    except KeyboardInterrupt:
+        pass
+    finally:
+        server.server_close()
+    print(f"drafted {state.drafted} card(s)")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/tests/test_phase4e.py b/tests/test_phase4e.py
new file mode 100644
index 0000000..0cea722
--- /dev/null
+++ b/tests/test_phase4e.py
@@ -0,0 +1,228 @@
+#!/usr/bin/env python3
+"""Offline unittest suite for Phase 4e: spool-review (FUT-011), spool-yomitan (FUT-013),
+spool-loom-hook (FUT-001). Hermetic: mock AnkiConnect v6 + real shim server on an
+ephemeral port + tmp dirs."""
+
+from __future__ import annotations
+
+import io
+import json
+import shutil
+import sqlite3
+import sys
+import tempfile
+import threading
+import time
+import unittest
+import urllib.request
+from contextlib import redirect_stdout
+from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
+from pathlib import Path
+from typing import Any, Dict, List
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+from spool import loom_hook, review, yomitan
+from spool.core.anki_gateway import AnkiGateway
+from spool.core.paths import default_paths
+
+
+def build_db(path: Path) -> None:
+    now = int(time.time())
+    crt = now - 30 * 86400
+    days = (now - crt) // 86400
+    con = sqlite3.connect(path)
+    con.executescript(
+        """
+        CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
+        CREATE TABLE config (key TEXT PRIMARY KEY, val TEXT);
+        CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
+        CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
+        CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
+                            due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
+        CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER, ivl INTEGER,
+                             lastIvl INTEGER, factor INTEGER, time INTEGER, type INTEGER);
+        CREATE TABLE models (id INTEGER PRIMARY KEY, name TEXT);
+        """
+    )
+    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (crt,))
+    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
+    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Tech::OS')")
+    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
+    con.execute("INSERT INTO notes VALUES (101, 1, ?, '', 'What is ASLR?\x1fRandomizes memory layout')", (now - 10,))
+    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 3, 1, 2)", (days,))
+    con.execute("INSERT INTO revlog VALUES (?, 1, 3, 5, 1, 2500, 4000, 1)", (now * 1000 - 1000,))
+    con.commit()
+    con.close()
+
+
+class MockV6:
+    def __init__(self) -> None:
+        self.graded: List[tuple] = []
+        self.due = [1]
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
+            result: Any = None
+            error = None
+            if action == "version":
+                result = 6
+            elif action == "findCards":
+                result = list(state.due) if "is:due" in params.get("query", "") else []
+            elif action == "cardsInfo":
+                result = [{"cardId": 1, "note": 101, "deckName": "Tech::OS", "lapses": 1,
+                           "fields": {"Front": {"value": "What is ASLR?"}, "Back": {"value": "Randomizes <b>memory</b> layout"}}}]
+            elif action == "guiAnswerCard":
+                state.graded.append((params["cardId"], params["ease"]))
+                result = params["cardId"] in state.due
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
+class ReviewTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_review_test_"))
+        self.db = self.tmp / "collection.anki2"
+        build_db(self.db)
+        self.dead = "http://127.0.0.1:1"
+        self.state = MockV6()
+        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
+        self.live = f"http://127.0.0.1:{self.server.server_address[1]}"
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _gw(self, url: str) -> AnkiGateway:
+        return AnkiGateway(paths=default_paths(), base_url=url, db_path=self.db, live_timeout=0.3)
+
+    def test_fetch_due_live_and_sqlite(self) -> None:
+        cards = review.fetch_due_cards(self._gw(self.live))
+        self.assertEqual(len(cards), 1)
+        self.assertEqual(cards[0].front, "What is ASLR?")
+        self.assertIn("memory", cards[0].back)  # <b> stripped by inverse converter
+        cards2 = review.fetch_due_cards(self._gw(self.dead))  # sqlite fallback
+        self.assertEqual(len(cards2), 1)
+        self.assertEqual(cards2[0].card_id, 1)
+
+    def test_session_grading(self) -> None:
+        gw = self._gw(self.live)
+        cards = review.fetch_due_cards(gw)
+        answers = iter(["", "3", "q"])  # show answer, grade Good, then quit
+        out: List[str] = []
+        stats = review.run_session(cards, gw, shuffle=False,
+                                   input_fn=lambda prompt="": next(answers),
+                                   print_fn=out.append)
+        self.assertEqual(stats["answered"], 1)
+        self.assertEqual(stats["graded"], 1)
+        self.assertEqual(self.state.graded, [(1, 3)])
+
+    def test_list_json(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = review.main(["--list", "--json", "--db", str(self.db), "--url", self.dead])
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertEqual(d["count"], 1)
+        self.assertEqual(d["cards"][0]["front"], "What is ASLR?")
+
+
+class YomitanShimTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_yomitan_test_"))
+        self.inbox = self.tmp / "inbox.cards.md"
+        self.state = yomitan.ShimState(self.inbox)
+        self.server = ThreadingHTTPServer(("127.0.0.1", 0), yomitan.make_handler(self.state))
+        self.port = self.server.server_address[1]
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _post(self, payload: Dict[str, Any]) -> Dict[str, Any]:
+        req = urllib.request.Request(
+            f"http://127.0.0.1:{self.port}/",
+            data=json.dumps(payload).encode(),
+            headers={"Content-Type": "application/json"}, method="POST")
+        with urllib.request.urlopen(req, timeout=3) as r:
+            return json.loads(r.read().decode())
+
+    def test_addnote_becomes_draft(self) -> None:
+        resp = self._post({"action": "addNote", "version": 6, "params": {"note": {
+            "deckName": "Languages::Japanese", "modelName": "Basic",
+            "fields": {"Front": "猫", "Back": "cat"}, "tags": ["yomitan"]}}})
+        self.assertIsNone(resp["error"])
+        self.assertIsInstance(resp["result"], int)
+        text = self.inbox.read_text(encoding="utf-8")
+        self.assertIn("<!-- status: draft -->", text)
+        self.assertIn("<!-- source: yomitan -->", text)
+        self.assertIn("deck: Languages::Japanese", text)
+        self.assertIn("Q:\n猫\nA:\ncat", text)
+        self.assertNotIn("anki-id", text)  # no fake anki-id; sync will create a real note
+        self.assertEqual(self.state.drafted, 1)
+
+    def test_canned_actions(self) -> None:
+        self.assertEqual(self._post({"action": "version", "version": 6, "params": {}})["result"], 6)
+        self.assertEqual(self._post({"action": "deckNames", "version": 6, "params": {}})["result"], [])
+        self.assertIsNone(self._post({"action": "someFutureAction", "version": 6, "params": {}})["result"])
+
+    def test_multi_addnote(self) -> None:
+        resp = self._post({"action": "multi", "version": 6, "params": {"actions": [
+            {"action": "addNote", "params": {"note": {"deckName": "Inbox", "modelName": "Basic",
+                                                      "fields": {"Front": "a", "Back": "b"}, "tags": []}}},
+            {"action": "version", "params": {}},
+        ]}})
+        self.assertEqual(len(resp["result"]), 2)
+        self.assertEqual(resp["result"][1], 6)
+        self.assertEqual(self.state.drafted, 1)
+
+
+class LoomHookTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_hook_test_"))
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_hook_dir_requires_syllabus(self) -> None:
+        d = self.tmp / "notopic"
+        d.mkdir()
+        res = loom_hook.hook_dir(d)
+        self.assertFalse(res["ok"])
+        self.assertIn("syllabus", res["error"])
+
+    def test_hook_dir_dry_run_and_real(self) -> None:
+        topic = self.tmp / "distributed-systems"
+        (topic / "chapters").mkdir(parents=True)
+        (topic / "syllabus.md").write_text("# Syllabus\n1. Intro\n", encoding="utf-8")
+        (topic / "chapters/01.md").write_text("# Ch 1\nRaft consensus.\n", encoding="utf-8")
+        dry = loom_hook.hook_dir(topic, dry_run=True)
+        self.assertTrue(dry["ok"])
+        self.assertTrue(dry["dry_run"])
+        real = loom_hook.hook_dir(topic, backend="none")
+        self.assertTrue(real["ok"])
+        self.assertTrue((topic / "distributed-systems.cards.md").is_file())
+
+
+if __name__ == "__main__":
+    unittest.main()
```
