# FUT-014 — Phase 4c: drafting friction (FUT-014 MCP tools + FUT-005 vault context + FUT-008 linter)

- **Agent:** vibe (Mistral Vibe) — branch `task/FUT-014`, worktree `/home/lukexodus/projects/spool-FUT-014` (**stacked chain — merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014**)
- **Commits:** `3e901a0` (implementation), `010db2f` (patch file)
- **Patch:** `patch/FUT-014-vibe-phase4c-drafting-friction.patch`
- **Decision:** `[D-06]`; guide updated in `docs/guide/USER-GUIDE.md`

## Executive Summary

Phase 4c (drafting friction) is implemented, all on `spool.core`. **(1) FUT-014:** `anki-mcp` grew from 4 to **12 tools** — draft-only writers (`anki_draft_card`, `anki_capture_text`), gated draft management (`anki_list_drafts` / `anki_approve_draft` / `anki_approve_all_drafts` / `anki_delete_draft`), and telemetry readers (`anki_leech_report`, `anki_stats_summary`, `anki_doctor_report`). The LEARNING-CONSTITUTION human gate stays structural: MCP can only ever write `status: draft` to Markdown; approval is a separate explicit action; Anki itself is touched only by `anki-sync-md`. **(2) FUT-005:** `anki-leech-doctor --vault-context` ripgreps `~/Documents/Knowledge/Vaults` for each leech's distinctive terms and injects matching personal-note snippets into the Loom Shuttle prompt (upstream-comprehension repair, Law 5). **(3) FUT-008:** new `spool-lint` runs 8 constitution-grounded quality rules (L1–L8) over `.cards.md`; advisory (never blocks sync), `--json`, exit 1 on errors, and surfaced as the `card-quality` check in `spool-doctor` (now 11 checks). Calibrated against the real 3,582-card corpus: 694 hard errors (mostly bloated Summrize long-form answers + multi-fact enumerations), 2,291 long-answer warnings.

## Implementation Details

- `src/spool/lint.py` (new): pure rules over `sync_md.CardBlock` — L1 bloated answer (error >1000 chars/>20 lines; warn 600–1000), L2 multi-fact (3+ enumeration or 2+ "?"), L3 vague cue, L4 missing anchor, L5 trivial cloze, L6 duplicate front, L7 polyglot modality (Languages::* without `audio`), L8 verbatim quote. `lint_paths` → `LintReport.to_dict()`.
- `src/spool/doctor.py`: `CardQualityCheck` appended to REGISTRY (one class, per the `core/checks.py` framework).
- `src/spool/leech_doctor.py`: `extract_keywords`, `search_vaults` (rg, injectable), `build_prompt` (pure; vault-context lines per nid); `--vault-context` / `--vaults-root` flags; default behavior unchanged.
- `src/spool/mcp_server.py`: 8 new tool schemas + dispatch; helpers `list_drafts`, `approve_draft(s)`, `delete_draft`, `capture_text`, `leech_report`, `stats_summary`, `doctor_report`; existing 4 tools untouched. Approve/delete rewrite blocks via `upsert_directive` + atomic write, resolving files against scan roots.
- Wiring: `spool-lint`/`anki-lint` entrypoints, hub actions 21–22, install-bin, apc-bundle PROFILE_DEV, README + USER-GUIDE (MCP tool table, lint row), status.md, `[D-06]`.

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 43 tests … OK** (11 new in `tests/test_phase4c.py`: all 8 lint rules firing + clean-file pass + JSON/exit codes; leech keyword extraction, rg vault search, prompt injection, end-to-end `--vault-context --backend none` run on fixture DB; MCP tools/list (12 tools), full list→approve→delete draft flow on tmp files, leech/stats/doctor tools against fixture DB, capture_text → inbox draft).
- Live smoke (read-only): `spool-lint --json` over the real vault → 132 files / 3,582 cards / 694 errors / 2,291 warns; `spool-doctor` → 11 checks, `card-quality` WARN with counts, no FAIL; MCP `tools/list` = 12; `anki_doctor_report` via tools/call returns pass rows.
- NOT verified: real Loom Shuttle call with injected vault context (no browser fleet in sandbox); `--vault-context` prompt path is unit-tested with a real `rg` against a tmp vault instead.

## Items for APC AI attention

1. `[D-06]` not APC-reserved; renumber at merge if needed. Merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014.
2. Linter calibration is a **policy decision now visible in numbers**: 694 hard errors / 2,291 warns exist in the current corpus (dominated by Summrize long-form cards). If the APC wants sync to *block* on errors later, that's a one-line change in `sync_md` — deliberately not done (advisory per D-06).
3. `anki_approve_all_drafts` exists for convenience but bypasses per-card review — recommend agents prefer `anki_list_drafts` + per-card approve; the constitution gate is "human approves", and an agent calling approve-all is the human's explicit instruction.
4. Next units: 4d (FUT-003 leech sweep now targetable via `spool-stats` hotspots + `spool-lint`; FUT-010 bar nudges) or 4e (FUT-011 review TUI, FUT-001 loom hooks, FUT-002 image occlusion).

## Git Diff (verbatim `git diff b5b9cd2..3e901a0`, index lines included)

```diff
diff --git a/README.md b/README.md
index aa2752b..b7fee51 100644
--- a/README.md
+++ b/README.md
@@ -223,6 +223,7 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-doctor` (`spool-doctor`) | [doctor.py](file:///home/lukexodus/projects/spool/src/spool/doctor.py) | One-shot health check: AnkiConnect, collection DB, FSRS, addons, tier drift, profiles, drafts, sync state (`--json`, exit 0/1/2) |
 | `anki-pull` (`spool-pull`) | [pull.py](file:///home/lukexodus/projects/spool/src/spool/pull.py) | Two-way sync: pull Anki-side edits (AnkiDroid/Yomitan) back into `.cards.md`; classifies in_sync / anki_changed / md_changed / conflict; `--new` imports Anki-only notes as drafts; check-only by default, `--apply` writes |
 | `anki-deck-merge` (`spool-deck-merge`) | [deck_merge.py](file:///home/lukexodus/projects/spool/src/spool/deck_merge.py) | Consolidate decks onto the 4 FSRS tier presets (bucket-aware), prune legacy presets; dry-run plan by default, `--apply` needs live Anki |
+| `anki-lint` (`spool-lint`) | [lint.py](file:///home/lukexodus/projects/spool/src/spool/lint.py) | Card quality linter (8 LEARNING-CONSTITUTION rules); `--json`, exit 1 on errors; also the `card-quality` check in `anki-doctor` |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 4c197aa..54ab540 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -25,6 +25,7 @@
 │   │   ├── STANDALONE-ADOPTION-PROMPT.md
 │   │   └── STANDALONE-PROMPT-TEMPLATE.md
 │   ├── reports
+│   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
 │   │   ├── FUT-006-vibe-stats-doctor-core.md
 │   │   ├── FUT-007-vibe-pull-deck-merge.md
 │   │   ├── PROF-001-gemini-study-profiles.md
@@ -43,6 +44,7 @@
 ├── hypr
 │   └── anki-binds.lua
 ├── patch
+│   ├── DOCS-001-vibe-user-guide-context-refresh.patch
 │   ├── FUT-006-vibe-stats-doctor-core.patch
 │   ├── FUT-007-vibe-pull-deck-merge.patch
 │   ├── PROF-001-gemini-study-profiles.patch
@@ -74,6 +76,7 @@
 │       ├── hub.py
 │       ├── __init__.py
 │       ├── leech_doctor.py
+│       ├── lint.py
 │       ├── loom_batch.py
 │       ├── mcp_server.py
 │       ├── profile_adapter.py
@@ -88,6 +91,7 @@
 │       └── triage.py
 ├── tests
 │   ├── test_anki_toolkit.py
+│   ├── test_phase4c.py
 │   ├── test_profiles.py
 │   ├── test_pull_deck_merge.py
 │   ├── test_stats_doctor.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index aea5c63..e7bb1cc 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -52,3 +52,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** A single hash cannot distinguish "Anki changed" from "Markdown changed" — the note.mod timestamp provides the missing second signal, making pull safe and idempotent. Keeping pulled new notes as drafts preserves the Understand-Before-Memorize airlock. Bucket-aware preset selection avoids collapsing per-language FSRS parameter pools into one preset.
 - **Affects:** `src/spool/sync_md.py` (anki-mod directive), `src/spool/pull.py` (FUT-007/015), `src/spool/deck_merge.py` (FUT-012), `src/spool/core/sqlite_ro.py` + `anki_gateway.py` (notes_full/models), `pyproject.toml`, `src/spool/hub.py`, `tests/test_pull_deck_merge.py`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-05 was not reserved by an APC prompt; renumber at merge time if the APC reserved it.
+
+---
+
+**[D-06]** Phase 4c drafting-friction tools: MCP write tools stay behind the draft gate; linter is advisory (warn/error, exit-coded) and never blocks sync.
+- **Date / Session:** 2026-11-29 (task FUT-014)
+- **Decision:** (1) `anki-mcp` gains 8 tools (FUT-014): `anki_list_drafts`, `anki_approve_draft`, `anki_approve_all_drafts`, `anki_delete_draft`, `anki_capture_text`, `anki_leech_report`, `anki_stats_summary`, `anki_doctor_report`. All card-creating tools write only `status: draft` blocks to the Markdown inbox — the LEARNING-CONSTITUTION human approval gate is structural: approval is a separate explicit MCP action (or `anki-triage`), and Anki is only touched by `anki-sync-md`. (2) `anki-leech-doctor --vault-context` (FUT-005) ripgreps `~/Documents/Knowledge/Vaults` for each leech's distinctive terms and injects matching snippets into the Loom Shuttle prompt as upstream-comprehension context (Law 5). (3) `spool-lint` (FUT-008) implements 8 constitution-grounded rules (L1 bloated answer [error only > 1000 chars / > 20 lines after calibration against the real 3,582-card corpus], L2 multi-fact, L3 vague cue, L4 missing anchor, L5 trivial cloze, L6 duplicate front, L7 polyglot modality, L8 verbatim quote); it is **advisory** — exit 1 on errors for CI, but `anki-sync-md`/`anki-triage` behavior is unchanged; it surfaces as the `card-quality` check in `spool-doctor`.
+- **Reasoning:** Drafting friction was a named pain point; giving agents gated write access (draft-only) plus telemetry (stats/doctor/leech) removes manual steps without weakening the approval airlock. Linter-as-advisory avoids blocking existing workflows on legacy content (2,291 long-answer warns exist in the current corpus) while still flagging hard errors (694).
+- **Affects:** `src/spool/mcp_server.py`, `src/spool/leech_doctor.py`, `src/spool/lint.py` (new), `src/spool/doctor.py` (card-quality check), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4c.py`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-06 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index a451583..7c56acb 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -73,7 +73,8 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-doctor` | 10-check stack health report | read-only |
 | `spool-profile` | declarative study profiles (plan/apply/assign/prune) | Anki presets (--apply) |
 | `spool-deck-merge` | consolidate decks onto 4 FSRS tier presets | Anki (--apply) |
-| `spool-leech-doctor` | diagnose + redraft leeches | md (drafts) |
+| `spool-leech-doctor` | diagnose + redraft leeches (`--vault-context` injects your vault notes into the diagnosis prompt, FUT-005) | md (drafts) |
+| `spool-lint` | card quality linter — 8 LEARNING-CONSTITUTION rules (L1–L8) over `.cards.md`; `--json`, exit 1 on errors (FUT-008) | read-only |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
@@ -81,6 +82,17 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 
 Machine-readable: every Phase 4 tool speaks `--json`. The Omarchy bar widget consumes `anki-due --json`; agents consume `spool-stats --json` / `spool-doctor --json` / `spool-pull --json`.
 
+### Agent-facing: the `anki-memory` MCP server (FUT-014)
+
+Registered in `~/.gemini/config/mcp_config.json` and `~/.claude.json`. 12 tools:
+
+| Tool | Kind | Notes |
+| :--- | :--- | :--- |
+| `anki_due_summary`, `anki_weakest_concepts`, `anki_search_notes` | read | original telemetry |
+| `anki_stats_summary`, `anki_doctor_report`, `anki_leech_report` | read | Phase 4 telemetry (same as `spool-stats/doctor --json`) |
+| `anki_draft_card`, `anki_capture_text` | **draft-only writes** | append `status: draft` to the inbox; never touch Anki |
+| `anki_list_drafts`, `anki_approve_draft`, `anki_approve_all_drafts`, `anki_delete_draft` | gated writes on md | approval is the explicit human-gate action; Anki sync still happens only via `anki-sync-md` |
+
 ## 4. How it works
 
 ### 4.1 Layered architecture
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index c0fb414..dc3d49b 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -57,6 +57,9 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-012 | `spool-deck-merge` tier consolidation (`src/spool/deck_merge.py`) | `done` | Bucket-aware assignment to 4 FSRS tier presets (per-language FSRS isolation preserved), legacy preset pruning; dry-run default, `--apply`/`--prune` need live Anki; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
 | FUT-015 | Sync conflict handling in `spool-pull` | `done` | `--on-conflict skip|pull|push` policy + `--interactive` fzf picker per conflicting card; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
 | DOCS-001 | Documentation pass: User Guide, context refresh, roadmap sync, installer | `done` | `docs/guide/USER-GUIDE.md` (daily loop + how-it-works), `complete-context.md` rewritten (real objectives/architecture/risks), `high-level-tasks.md` + `ROADMAP-AND-IDEAS.md` extended to FUT-015, README links fixed, `scripts/install-bin.sh`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-001-vibe-user-guide-context-refresh.md) |
+| FUT-014 | MCP write/read tools on `anki-mcp` (`src/spool/mcp_server.py`) | `done` | +8 tools (list/approve/delete drafts, capture_text, leech_report, stats_summary, doctor_report); drafts stay `status: draft` (human gate); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
+| FUT-005 | Vault context injection in `anki-leech-doctor` (`--vault-context`) | `done` | ripgreps vaults for each leech's key terms, injects personal-note snippets into the Loom prompt; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
+| FUT-008 | Card quality linter `spool-lint` (`src/spool/lint.py`) + doctor `card-quality` check | `done` | 8 constitution-grounded rules (L1–L8); `--json`, exit 1 on errors; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
@@ -64,13 +67,10 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | :--- | :--- |
 | FUT-001 | Loom direct integration (auto `loom-batch` after `loom weave` / vault export) |
 | FUT-002 | Native Image Occlusion pipeline from tapestry/screenshots/OCR |
-| FUT-003 | English vocabulary leech sweep (target via `spool-stats` hotspots) |
+| FUT-003 | English vocabulary leech sweep (target via `spool-stats` hotspots + `spool-lint`) |
 | FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS |
-| FUT-005 | Vault-wide context injection into leech-doctor |
-| FUT-008 | Smart card quality linter pre-sync |
 | FUT-010 | Bar nudges: predicted-lapse warnings (feeds from `spool-stats --json`) |
 | FUT-011 | `spool-review` desktop review TUI |
 | FUT-013 | `spool-yomitan` browser mining into `.cards.md` drafts |
-| FUT-014 | MCP write tools (capture/triage via `anki-mcp`) |
 
 Architecture for all Phase 4+ work: `src/spool/core/` (see `docs/specs/phase4-core-architecture.md`, `[D-04]`).
diff --git a/pyproject.toml b/pyproject.toml
index f60fad2..4f0ef71 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -27,6 +27,7 @@ spool-stats = "spool.stats:main"
 spool-doctor = "spool.doctor:main"
 spool-pull = "spool.pull:main"
 spool-deck-merge = "spool.deck_merge:main"
+spool-lint = "spool.lint:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
@@ -44,6 +45,7 @@ anki-stats = "spool.stats:main"
 anki-doctor = "spool.doctor:main"
 anki-pull = "spool.pull:main"
 anki-deck-merge = "spool.deck_merge:main"
+anki-lint = "spool.lint:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/spool"]
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 31bbf2d..6442722 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -43,6 +43,9 @@ PROFILE_DEV=(
   src/spool/doctor.py
   src/spool/pull.py
   src/spool/deck_merge.py
+  src/spool/lint.py
+  src/spool/leech_doctor.py
+  src/spool/mcp_server.py
   docs/specs/phase4-core-architecture.md
   config/study-profiles.json
   config/deck-assignments.json
@@ -51,6 +54,7 @@ PROFILE_DEV=(
   tests/test_profiles.py
   tests/test_stats_doctor.py
   tests/test_pull_deck_merge.py
+  tests/test_phase4c.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
index a4ddf73..338991f 100755
--- a/scripts/install-bin.sh
+++ b/scripts/install-bin.sh
@@ -26,6 +26,7 @@ ENTRIES=(
   "doctor.py:anki-doctor spool-doctor"
   "pull.py:anki-pull spool-pull"
   "deck_merge.py:anki-deck-merge spool-deck-merge"
+  "lint.py:anki-lint spool-lint"
 )
 
 SRC_DIR="$(pwd)/src/spool"
diff --git a/src/spool/doctor.py b/src/spool/doctor.py
index 479f9a9..7aaeeec 100644
--- a/src/spool/doctor.py
+++ b/src/spool/doctor.py
@@ -318,6 +318,31 @@ class DesktopBindsCheck:
         return _result(self, Severity.PASS, "hypr binds + omarchy widget present")
 
 
+class CardQualityCheck:
+    """FUT-008: run the card quality linter over scan roots."""
+
+    id = "card-quality"
+    title = "Card quality lint (LEARNING-CONSTITUTION rules)"
+    default_severity = Severity.WARN
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        from . import lint
+        roots = ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str
+        report = lint.lint_paths(list(roots))
+        counts = report.counts()
+        data = {"files": report.files_scanned, "cards": report.cards_scanned,
+                "errors": counts["error"], "warns": counts["warn"],
+                "top": [i.to_dict() for i in report.issues[:10]]}
+        if counts["error"]:
+            return _result(self, self.default_severity,
+                           f"{counts['error']} error(s), {counts['warn']} warn(s) — run spool-lint", data)
+        if counts["warn"]:
+            return _result(self, Severity.INFO,
+                           f"no errors; {counts['warn']} warn(s) across {report.cards_scanned} cards", data)
+        return _result(self, Severity.PASS,
+                       f"clean: {report.cards_scanned} cards in {report.files_scanned} files", data)
+
+
 REGISTRY = [
     AnkiConnectCheck(),
     CollectionDbCheck(),
@@ -327,6 +352,7 @@ REGISTRY = [
     ProfilesCheck(),
     DraftsCheck(),
     UnsyncedCheck(),
+    CardQualityCheck(),
     McpRegisteredCheck(),
     DesktopBindsCheck(),
 ]
diff --git a/src/spool/hub.py b/src/spool/hub.py
index edaebcc..0953cc3 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -32,6 +32,8 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("18. Pull Anki Edits -> .cards.md (check)", ["anki-pull"]),
     ("19. Pull Anki Edits -> .cards.md (APPLY)", ["anki-pull", "--apply", "--on-conflict", "skip"]),
     ("20. Deck Merge Plan (4 FSRS tiers, dry-run)", ["anki-deck-merge"]),
+    ("21. Card Quality Lint (LEARNING-CONSTITUTION rules)", ["anki-lint"]),
+    ("22. Leech Doctor + Vault Context (FUT-005)", ["anki-leech-doctor", "--vault-context"]),
 ]
 
 
diff --git a/src/spool/leech_doctor.py b/src/spool/leech_doctor.py
index a75f9c2..724c234 100755
--- a/src/spool/leech_doctor.py
+++ b/src/spool/leech_doctor.py
@@ -20,11 +20,17 @@ from typing import Dict, List, Optional
 sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
 from spool import capture as anki_capture
 from spool import sync_md as anki_sync_md
+from spool.core.paths import default_paths
 
 
 DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "Anki2" / "lukexodus" / "collection.anki2"
 DEFAULT_OUT = Path.home() / "Documents" / "Knowledge" / "Flashcards" / "anki-leech-fixes.cards.md"
 
+_LEECH_STOPWORDS = {
+    "what", "which", "does", "mean", "meaning", "card", "anki", "with", "from",
+    "that", "this", "have", "been", "were", "what's", "define", "definition",
+}
+
 
 def strip_html_simple(text: str) -> str:
     return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
@@ -95,6 +101,83 @@ def fetch_leeches_sqlite(db_path: Path, min_lapses: int, limit: int) -> List[Dic
     return results
 
 
+# ---------------------------------------------------------------------------
+# FUT-005: vault-wide context injection
+# ---------------------------------------------------------------------------
+
+def extract_keywords(content: str, max_terms: int = 5) -> List[str]:
+    """Distinctive search terms from a leech's content (long, non-stopword tokens)."""
+    words = re.findall(r"[A-Za-z][A-Za-z\-']{4,}", content)
+    seen: set[str] = set()
+    out: List[str] = []
+    for w in words:
+        lw = w.lower()
+        if lw in _LEECH_STOPWORDS or lw in seen:
+            continue
+        seen.add(lw)
+        out.append(w)
+        if len(out) >= max_terms:
+            break
+    return out
+
+
+def search_vaults(
+    terms: List[str],
+    vaults_root: Path,
+    per_term: int = 3,
+    max_chars: int = 1200,
+) -> List[str]:
+    """ripgrep the vaults for the given terms; returns 'file:line: text' snippets."""
+    if not terms or not vaults_root.is_dir():
+        return []
+    import shutil
+    import subprocess
+    rg = shutil.which("rg")
+    if rg is None:
+        return []
+    snippets: List[str] = []
+    total = 0
+    for term in terms:
+        try:
+            proc = subprocess.run(
+                [rg, "--no-heading", "--max-count", str(per_term), "-i", "--", term,
+                 str(vaults_root)],
+                capture_output=True, text=True, timeout=10,
+            )
+        except (OSError, subprocess.SubprocessError):
+            continue
+        for line in proc.stdout.splitlines():
+            if total >= 30:
+                break
+            snippets.append(line[:300])
+            total += 1
+            if len("\n".join(snippets)) >= max_chars:
+                return snippets
+    return snippets
+
+
+def build_prompt(leeches: List[Dict[str, str]], source_mode: str,
+                 vault_context: Optional[Dict[str, List[str]]] = None) -> str:
+    """Build the Loom Shuttle diagnosis prompt (pure; vault_context maps nid -> snippets)."""
+    lines = []
+    for l in leeches:
+        lines.append(f"- [nid={l['nid']} | deck={l['deck']} | lapses={l['lapses']}] {l['content']}")
+        if vault_context:
+            for snip in vault_context.get(l["nid"], [])[:5]:
+                lines.append(f"    vault-context: {snip}")
+    formatted = "\n".join(lines)
+    return (
+        "You are an expert spaced-repetition memory coach applying SuperMemo's 20 Rules.\n"
+        "For each struggling Anki card below, diagnose why it is hard to remember (e.g. too broad, "
+        "missing context, interference) and rewrite it into 1-2 ultra-clear atomic replacement cards.\n"
+        "If `vault-context:` lines are present, ground the diagnosis in the user's own notes "
+        "(upstream comprehension repair per LEARNING-CONSTITUTION Law 5).\n"
+        "Include `<!-- replaces-nid: <nid> -->` and a short `Diagnosis:` comment or Extra note, "
+        "formatted as valid `.cards.md` blocks separated by `---`.\n\n"
+        f"STRUGGLING CARDS ({source_mode}):\n{formatted}\n"
+    )
+
+
 def build_parser() -> argparse.ArgumentParser:
     parser = argparse.ArgumentParser(
         prog="anki-leech-doctor",
@@ -111,6 +194,14 @@ def build_parser() -> argparse.ArgumentParser:
         help="LLM backend (default: auto -> Loom Shuttle).",
     )
     parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output .cards.md path.")
+    parser.add_argument(
+        "--vault-context",
+        action="store_true",
+        help="FUT-005: ripgrep ~/Documents/Knowledge/Vaults for each leech's key terms and "
+             "inject matching personal-note snippets into the diagnosis prompt.",
+    )
+    parser.add_argument("--vaults-root", type=Path, default=None,
+                        help="Vaults root for --vault-context (default: ~/Documents/Knowledge/Vaults).")
     return parser
 
 
@@ -128,18 +219,24 @@ def main(argv: Optional[List[str]] = None) -> int:
         print(f"No leech/high-lapse cards found (checked via {source_mode}).")
         return 0
 
+    vault_context: Optional[Dict[str, List[str]]] = None
+    if args.vault_context:
+        vaults_root = args.vaults_root or default_paths().vaults_root
+        vault_context = {}
+        for l in leeches:
+            terms = extract_keywords(l["content"])
+            snippets = search_vaults(terms, vaults_root)
+            if snippets:
+                vault_context[l["nid"]] = snippets
+        if vault_context:
+            print(f"[vault-context] gathered {sum(len(v) for v in vault_context.values())} snippet(s) "
+                  f"for {len(vault_context)} leech(es) from {vaults_root}")
+
+    prompt = build_prompt(leeches, source_mode, vault_context=vault_context)
     formatted = "\n".join(
         f"- [nid={l['nid']} | deck={l['deck']} | lapses={l['lapses']}] {l['content']}"
         for l in leeches
     )
-    prompt = (
-        "You are an expert spaced-repetition memory coach applying SuperMemo's 20 Rules.\n"
-        "For each struggling Anki card below, diagnose why it is hard to remember (e.g. too broad, "
-        "missing context, interference) and rewrite it into 1-2 ultra-clear atomic replacement cards.\n"
-        "Include `<!-- replaces-nid: <nid> -->` and a short `Diagnosis:` comment or Extra note, "
-        "formatted as valid `.cards.md` blocks separated by `---`.\n\n"
-        f"STRUGGLING CARDS ({source_mode}):\n{formatted}\n"
-    )
 
     cards_md, used_backend = anki_capture.generate_cards_markdown(
         source_text=formatted,
diff --git a/src/spool/lint.py b/src/spool/lint.py
new file mode 100644
index 0000000..ba11d56
--- /dev/null
+++ b/src/spool/lint.py
@@ -0,0 +1,197 @@
+#!/usr/bin/env python3
+"""
+lint.py - `spool-lint` (FUT-008): smart card quality linter.
+
+Pre-sync validator enforcing LEARNING-CONSTITUTION.md card-engineering laws on
+`.cards.md` files. Pure rules over parsed CardBlocks — no IO beyond reading the
+md files — so it is hermetic-testable. Also exposed as the `card-quality` check
+in `spool-doctor`.
+
+Rules (severity: error = likely leech source, warn = quality smell):
+  L1 bloated-answer    Back field > 600 chars or > 12 lines            [P2,P7,P14]
+  L2 multi-fact        Q contains a 3+ item enumeration or 2+ "?"     [P2,P7]
+  L3 vague-cue         Q stripped < 10 chars (orphaned/ambiguous)      [P16]
+  L4 missing-anchor    no tags, no source, deck == Default             [P3,P16]
+  L5 trivial-cloze     cloze deletion < 3 chars or a stopword          [P4,P11,P22]
+  L6 duplicate         same normalized front twice in one file         [P13,P16]
+  L7 polyglot-modality Languages::* card without <!-- audio -->        [P8,P24]
+  L8 verbatim-quote    Q embeds a > 200-char quoted passage            [P4,P19,P20]
+"""
+
+from __future__ import annotations
+
+import argparse
+import re
+import sys
+from dataclasses import dataclass, field
+from pathlib import Path
+from typing import Dict, List, Optional, Tuple
+
+from . import sync_md
+
+MAX_BACK_CHARS = 600       # warn above this
+MAX_BACK_LINES = 12
+HARD_BACK_CHARS = 1000     # error above this (clearly bloated)
+HARD_BACK_LINES = 20
+MIN_Q_CHARS = 10
+MAX_QUOTE_CHARS = 200
+CLOZE_MIN_CHARS = 3
+STOPWORDS = {
+    "the", "a", "an", "is", "are", "of", "to", "in", "on", "and", "or", "it",
+    "that", "this", "be", "was", "for", "with", "as", "by", "at", "from",
+}
+
+
+@dataclass
+class LintIssue:
+    rule: str
+    severity: str          # "error" | "warn"
+    file: str
+    index: int
+    message: str
+    evidence: str = ""
+
+    def to_dict(self) -> Dict[str, object]:
+        return {"rule": self.rule, "severity": self.severity, "file": self.file,
+                "index": self.index, "message": self.message, "evidence": self.evidence}
+
+
+@dataclass
+class LintReport:
+    files_scanned: int
+    cards_scanned: int
+    issues: List[LintIssue] = field(default_factory=list)
+
+    def counts(self) -> Dict[str, int]:
+        out: Dict[str, int] = {"error": 0, "warn": 0}
+        for i in self.issues:
+            out[i.severity] = out.get(i.severity, 0) + 1
+        return out
+
+    def to_dict(self) -> Dict[str, object]:
+        return {
+            "files_scanned": self.files_scanned,
+            "cards_scanned": self.cards_scanned,
+            "counts": self.counts(),
+            "issues": [i.to_dict() for i in self.issues],
+        }
+
+
+def _norm_front(text: str) -> str:
+    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
+
+
+def lint_block(card: sync_md.CardBlock, file_path: Path, seen_fronts: Dict[str, int]) -> List[LintIssue]:
+    out: List[LintIssue] = []
+    f = str(file_path)
+
+    def add(rule: str, severity: str, msg: str, evidence: str = "") -> None:
+        out.append(LintIssue(rule=rule, severity=severity, file=f, index=card.index,
+                             message=msg, evidence=evidence[:200]))
+
+    body = card.body
+    q_match = re.search(r"(?m)^Q:\s*(.*)$", body)
+    q_text = q_match.group(1).strip() if q_match else ""
+    a_match = re.search(r"(?m)^A:\s*", body)
+    back = body[a_match.end():] if a_match else ""
+
+    # L1 bloated answer (error only when clearly bloated; warn when merely long)
+    if len(back) > HARD_BACK_CHARS or len(back.splitlines()) > HARD_BACK_LINES:
+        add("L1", "error", f"bloated answer ({len(back)} chars, {len(back.splitlines())} lines) — split into atomic cards [P2,P7,P14]")
+    elif len(back) > MAX_BACK_CHARS or len(back.splitlines()) > MAX_BACK_LINES:
+        add("L1", "warn", f"long answer ({len(back)} chars, {len(back.splitlines())} lines) — consider splitting [P2,P7,P14]")
+    # L2 multi-fact question
+    enum_items = re.findall(r"\d+[.)]\s+[A-Za-z]", q_text + "\n" + (back or ""))
+    if len(enum_items) >= 3 or q_text.count("?") >= 2:
+        add("L2", "error", "multi-fact question (enumeration or multiple '?') — one retrieval target per card [P2,P7]")
+    # L3 vague cue
+    if q_match and len(q_text) < MIN_Q_CHARS:
+        add("L3", "warn", f"vague/orphaned cue ({len(q_text)} chars) — constrain the answer space [P16]", q_text)
+    # L4 missing anchor
+    if not card.tags and not card.source and card.deck == "Default":
+        add("L4", "warn", "missing context anchor (no tags, no source, deck=Default) [P3,P16]")
+    # L5 trivial cloze
+    for m in re.finditer(r"\{\{c\d+::(.*?)(?:::[^}]*)?\}\}", body, flags=re.DOTALL):
+        target = m.group(1).strip()
+        if len(target) < CLOZE_MIN_CHARS or target.lower() in STOPWORDS:
+            add("L5", "error", f"trivial cloze deletion ({target!r}) — occlude a meaningful unit [P4,P11,P22]", target)
+    # L6 duplicate front within the same file
+    if q_text:
+        key = _norm_front(q_text)
+        if key in seen_fronts:
+            add("L6", "warn", f"duplicate of card #{seen_fronts[key] + 1} — merge or contrast explicitly [P13,P16]", q_text)
+        else:
+            seen_fronts[key] = card.index
+    # L7 polyglot modality
+    if card.deck.startswith("Languages::") and not card.audio and not card.model:
+        add("L7", "warn", "text-only card in a language deck — add <!-- audio: ... --> for spoken targets [P8,P24]")
+    # L8 verbatim quote in the prompt
+    if len(q_text) > MAX_QUOTE_CHARS:
+        add("L8", "warn", f"prompt embeds a {len(q_text)}-char passage — test meaning, not verbatim recall [P4,P19,P20]", q_text[:100])
+    return out
+
+
+def lint_file(file_path: Path) -> Tuple[List[LintIssue], int]:
+    try:
+        raw = file_path.read_text(encoding="utf-8")
+    except OSError:
+        return [], 0
+    meta, body = sync_md.parse_frontmatter(raw)
+    blocks = sync_md.split_card_blocks(body)
+    seen: Dict[str, int] = {}
+    issues: List[LintIssue] = []
+    for i, raw_block in enumerate(blocks):
+        card = sync_md.parse_card_block(raw_block, i, meta)
+        if card.status == "deleted":
+            continue
+        issues.extend(lint_block(card, file_path, seen))
+    return issues, len(blocks)
+
+
+def lint_paths(paths: List[str]) -> LintReport:
+    files = sync_md.collect_target_files(paths)
+    report = LintReport(files_scanned=len(files), cards_scanned=0)
+    for f in files:
+        issues, n = lint_file(f)
+        report.cards_scanned += n
+        report.issues.extend(issues)
+    return report
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-lint",
+        description="Card quality linter (FUT-008) — enforces LEARNING-CONSTITUTION card laws on .cards.md files. Read-only.",
+    )
+    p.add_argument("paths", nargs="*", default=None, help="Files/dirs (default: Flashcards + Vaults)")
+    p.add_argument("--json", action="store_true", help="emit JSON report")
+    p.add_argument("--errors-only", action="store_true", help="show only error-severity issues")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    from .core.paths import default_paths
+    args = build_parser().parse_args(argv)
+    paths = args.paths or default_paths().scan_roots_str
+    report = lint_paths(paths)
+    if args.json:
+        from .core import output
+        output.print_json(report.to_dict())
+    else:
+        from .core import output
+        print(f"== Spool Lint ==  files: {report.files_scanned}  cards: {report.cards_scanned}  "
+              f"errors: {report.counts()['error']}  warns: {report.counts()['warn']}")
+        issues = report.issues
+        if args.errors_only:
+            issues = [i for i in issues if i.severity == "error"]
+        if issues:
+            print(output.render_table(
+                ["SEV", "RULE", "FILE", "#", "MESSAGE"],
+                [[i.severity.upper(), i.rule, Path(i.file).name, str(i.index + 1), i.message]
+                 for i in issues[:100]],
+            ))
+    return 1 if report.counts()["error"] > 0 else 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/mcp_server.py b/src/spool/mcp_server.py
index 1b4a880..081b051 100755
--- a/src/spool/mcp_server.py
+++ b/src/spool/mcp_server.py
@@ -22,6 +22,8 @@ from typing import Any, Dict, List, Optional
 sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
 from spool import capture as anki_capture
 from spool import sync_md as anki_sync_md
+from spool.core.anki_gateway import AnkiGateway
+from spool.core.paths import default_paths
 
 
 DEFAULT_DB_PATH = Path(
@@ -181,6 +183,151 @@ def draft_card_to_inbox(
     return {"drafted": count, "file": str(target), "status": "draft"}
 
 
+# ---------------------------------------------------------------------------
+# FUT-014: gated write tools + read tools built on spool.core
+# ---------------------------------------------------------------------------
+
+def _scan_roots(roots: Optional[List[str]] = None) -> List[Path]:
+    if roots:
+        return [Path(r).expanduser() for r in roots]
+    return default_paths().scan_roots
+
+
+def list_drafts(scan_roots: Optional[List[str]] = None, limit: int = 50) -> Dict[str, Any]:
+    """List pending `status: draft` card blocks across scan roots (read-only)."""
+    items: List[Dict[str, Any]] = []
+    for root in _scan_roots(scan_roots):
+        if not root.is_dir():
+            continue
+        for f in sorted(root.rglob("*.cards.md")):
+            try:
+                meta, body = anki_sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
+            except OSError:
+                continue
+            for i, raw in enumerate(anki_sync_md.split_card_blocks(body)):
+                card = anki_sync_md.parse_card_block(raw, i, meta)
+                if card.status == "draft":
+                    items.append({
+                        "file": str(f), "index": i, "deck": card.deck,
+                        "anki_id": card.anki_id, "preview": card.body[:200].replace("\n", " "),
+                    })
+                    if len(items) >= max(1, min(limit, 200)):
+                        return {"drafts": items, "truncated": True, "count": len(items)}
+    return {"drafts": items, "truncated": False, "count": len(items)}
+
+
+def _resolve_md_file(file_arg: str, scan_roots: Optional[List[str]]) -> Path:
+    p = Path(file_arg).expanduser()
+    if p.is_file():
+        return p
+    for root in _scan_roots(scan_roots):
+        cand = root / file_arg
+        if cand.is_file():
+            return cand
+    raise ValueError(f".cards.md file not found: {file_arg}")
+
+
+def _rewrite_block(file_path: Path, index: int, transform) -> Dict[str, Any]:
+    raw_content = file_path.read_text(encoding="utf-8")
+    meta, body = anki_sync_md.parse_frontmatter(raw_content)
+    blocks = anki_sync_md.split_card_blocks(body)
+    if not (0 <= index < len(blocks)):
+        raise ValueError(f"block index {index} out of range (0..{len(blocks) - 1}) in {file_path}")
+    blocks[index] = transform(blocks[index])
+    lines = raw_content.splitlines(keepends=True)
+    fm_prefix = ""
+    if meta:
+        for idx in range(1, len(lines)):
+            if lines[idx].strip() == "---":
+                fm_prefix = "".join(lines[: idx + 1])
+                break
+    joined = "\n---\n".join(b.strip("\n") for b in blocks)
+    new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
+    anki_sync_md.atomic_write_text(file_path, new_content)
+    return {"file": str(file_path), "index": index}
+
+
+def approve_draft(file: str, index: int, scan_roots: Optional[List[str]] = None) -> Dict[str, Any]:
+    """Approve ONE draft block (status: draft -> approved).
+
+    This is the explicit approval action of the human review gate
+    (LEARNING-CONSTITUTION §1): drafts never reach Anki until approved here
+    or in `anki-triage`.
+    """
+    fp = _resolve_md_file(file, scan_roots)
+    res = _rewrite_block(fp, int(index), lambda b: anki_sync_md.upsert_directive(b, "status", "approved"))
+    res["status"] = "approved"
+    return res
+
+
+def approve_all_drafts(scan_roots: Optional[List[str]] = None) -> Dict[str, Any]:
+    out = list_drafts(scan_roots=scan_roots, limit=500)
+    n = 0
+    for d in out["drafts"]:
+        approve_draft(d["file"], d["index"], scan_roots=scan_roots)
+        n += 1
+    return {"approved": n}
+
+
+def delete_draft(file: str, index: int, scan_roots: Optional[List[str]] = None) -> Dict[str, Any]:
+    """Mark a draft block `status: delete` (tombstone; sync-md removes it from Anki if synced)."""
+    fp = _resolve_md_file(file, scan_roots)
+    res = _rewrite_block(fp, int(index), lambda b: anki_sync_md.upsert_directive(b, "status", "delete"))
+    res["status"] = "delete"
+    return res
+
+
+def capture_text(
+    text: str,
+    domain: str = "auto",
+    deck: str = "Inbox",
+    tags: Optional[List[str]] = None,
+    backend: str = "auto",
+) -> Dict[str, Any]:
+    """Draft cards from arbitrary text via Loom Shuttle into the inbox (status: draft)."""
+    cards_md, used_backend = anki_capture.generate_cards_markdown(
+        source_text=text, domain=domain, backend=backend, is_document=False,
+    )
+    target = Path(os.environ.get("ANKI_INBOX_MD", str(default_paths().inbox_md))).expanduser()
+    count = anki_capture.write_cards_output(
+        out_path=target, cards_md=cards_md, deck=deck,
+        tags=tags or ["mcp-draft"], append=True, force=False,
+    )
+    return {"drafted": count, "file": str(target), "backend": used_backend, "status": "draft"}
+
+
+def leech_report(min_lapses: int = 4, limit: int = 10,
+                 url: str = anki_sync_md.DEFAULT_ANKICONNECT_URL,
+                 db_path: Optional[Path] = None) -> Dict[str, Any]:
+    from spool import leech_doctor
+    db = db_path or DEFAULT_DB_PATH
+    try:
+        items = leech_doctor.fetch_leeches_ankiconnect(url, min_lapses, limit)
+        source = "ankiconnect"
+    except Exception:
+        items = leech_doctor.fetch_leeches_sqlite(db, min_lapses, limit)
+        source = "sqlite-ro"
+    return {"source": source, "min_lapses": min_lapses, "items": items}
+
+
+def stats_summary(days: int = 90, horizon: int = 7,
+                  db_path: Optional[Path] = None, url: str = "http://127.0.0.1:8765") -> Dict[str, Any]:
+    from spool import stats
+    gw = AnkiGateway(paths=default_paths(), base_url=url,
+                     db_path=db_path or default_paths().collection_db)
+    return stats.build_report(gw, days=days, horizon_days=horizon).to_dict()
+
+
+def doctor_report(only: Optional[List[str]] = None,
+                  db_path: Optional[Path] = None, url: str = "http://127.0.0.1:8765") -> Dict[str, Any]:
+    from spool import doctor as spool_doctor
+    from spool.core.checks import CheckContext, run_checks
+    paths = default_paths()
+    gw = AnkiGateway(paths=paths, base_url=url, db_path=db_path or paths.collection_db)
+    ctx = CheckContext(paths=paths, gateway=gw)
+    return run_checks(spool_doctor.REGISTRY, ctx, only=only).to_dict()
+
+
 TOOLS = [
     {
         "name": "anki_due_summary",
@@ -224,6 +371,100 @@ TOOLS = [
             },
         },
     },
+    {
+        "name": "anki_list_drafts",
+        "description": "List pending `status: draft` card blocks across the vault scan roots (file, index, deck, preview).",
+        "inputSchema": {
+            "type": "object",
+            "properties": {
+                "limit": {"type": "integer", "default": 50},
+                "scan_roots": {"type": "array", "items": {"type": "string"}},
+            },
+        },
+    },
+    {
+        "name": "anki_approve_draft",
+        "description": "Approve ONE draft block (status: draft -> approved). This is the explicit approval step of the human review gate; approved cards sync on the next `anki-sync-md`.",
+        "inputSchema": {
+            "type": "object",
+            "properties": {
+                "file": {"type": "string"},
+                "index": {"type": "integer"},
+                "scan_roots": {"type": "array", "items": {"type": "string"}},
+            },
+            "required": ["file", "index"],
+        },
+    },
+    {
+        "name": "anki_approve_all_drafts",
+        "description": "Approve every pending draft (status: draft -> approved). Explicit bulk approval — prefer reviewing via anki-triage first.",
+        "inputSchema": {"type": "object", "properties": {"scan_roots": {"type": "array", "items": {"type": "string"}}}},
+    },
+    {
+        "name": "anki_delete_draft",
+        "description": "Mark a draft block `status: delete` (tombstone; removed from Anki on next sync if it was synced).",
+        "inputSchema": {
+            "type": "object",
+            "properties": {
+                "file": {"type": "string"},
+                "index": {"type": "integer"},
+                "scan_roots": {"type": "array", "items": {"type": "string"}},
+            },
+            "required": ["file", "index"],
+        },
+    },
+    {
+        "name": "anki_capture_text",
+        "description": "Draft cards from arbitrary text via Loom Shuttle into the Markdown inbox as `status: draft` (never auto-synced).",
+        "inputSchema": {
+            "type": "object",
+            "properties": {
+                "text": {"type": "string"},
+                "domain": {"type": "string", "default": "auto"},
+                "deck": {"type": "string", "default": "Inbox"},
+                "tags": {"type": "array", "items": {"type": "string"}},
+                "backend": {"type": "string", "default": "auto"},
+            },
+            "required": ["text"],
+        },
+    },
+    {
+        "name": "anki_leech_report",
+        "description": "List leech / high-lapse notes (tag:leech or lapses >= min_lapses) for targeted repair by anki-leech-doctor.",
+        "inputSchema": {
+            "type": "object",
+            "properties": {
+                "min_lapses": {"type": "integer", "default": 4},
+                "limit": {"type": "integer", "default": 10},
+            },
+        },
+    },
+    {
+        "name": "anki_stats_summary",
+        "description": "FSRS retention telemetry: per-deck retention vs tier target, workload forecast, leech hotspots (same as `spool-stats --json`).",
+        "inputSchema": {
+            "type": "object",
+            "properties": {
+                "days": {"type": "integer", "default": 90},
+                "horizon": {"type": "integer", "default": 7},
+                "db_path": {"type": "string"},
+                "url": {"type": "string"},
+            },
+        },
+    },
+    {
+        "name": "anki_doctor_report",
+        "description": "Run the spool-doctor health checks and return the JSON report (same as `spool-doctor --json`).",
+        "inputSchema": {
+            "type": "object",
+            "properties": {
+                "only": {"type": "array", "items": {"type": "string"},
+                         "description": "optional subset of check ids, e.g. ['scheduler-fsrs', 'deck-tiers']"},
+                "db_path": {"type": "string"},
+                "url": {"type": "string"},
+            },
+        },
+    },
 ]
 
 
@@ -272,6 +513,35 @@ def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
                     deck=str(args.get("deck", "Inbox")),
                     tags=args.get("tags"),
                 )
+            elif name == "anki_list_drafts":
+                out = list_drafts(scan_roots=args.get("scan_roots"),
+                                 limit=int(args.get("limit", 50)))
+            elif name == "anki_approve_draft":
+                out = approve_draft(str(args["file"]), int(args["index"]),
+                                    scan_roots=args.get("scan_roots"))
+            elif name == "anki_approve_all_drafts":
+                out = approve_all_drafts(scan_roots=args.get("scan_roots"))
+            elif name == "anki_delete_draft":
+                out = delete_draft(str(args["file"]), int(args["index"]),
+                                   scan_roots=args.get("scan_roots"))
+            elif name == "anki_capture_text":
+                out = capture_text(
+                    text=str(args["text"]), domain=str(args.get("domain", "auto")),
+                    deck=str(args.get("deck", "Inbox")), tags=args.get("tags"),
+                    backend=str(args.get("backend", "auto")),
+                )
+            elif name == "anki_leech_report":
+                out = leech_report(min_lapses=int(args.get("min_lapses", 4)),
+                                   limit=int(args.get("limit", 10)))
+            elif name == "anki_stats_summary":
+                out = stats_summary(days=int(args.get("days", 90)),
+                                    horizon=int(args.get("horizon", 7)),
+                                    db_path=Path(args["db_path"]).expanduser() if args.get("db_path") else None,
+                                    url=str(args.get("url", "http://127.0.0.1:8765")))
+            elif name == "anki_doctor_report":
+                out = doctor_report(only=args.get("only"),
+                                    db_path=Path(args["db_path"]).expanduser() if args.get("db_path") else None,
+                                    url=str(args.get("url", "http://127.0.0.1:8765")))
             else:
                 return {
                     "jsonrpc": "2.0",
diff --git a/tests/test_phase4c.py b/tests/test_phase4c.py
new file mode 100644
index 0000000..1544b3a
--- /dev/null
+++ b/tests/test_phase4c.py
@@ -0,0 +1,265 @@
+#!/usr/bin/env python3
+"""Offline unittest suite for Phase 4c: spool-lint (FUT-008), leech-doctor vault
+context (FUT-005), MCP write/read tools (FUT-014). Hermetic: tmp files +
+fixture SQLite DB; never touches the real Anki profile or vaults."""
+
+from __future__ import annotations
+
+import io
+import json
+import shutil
+import sqlite3
+import sys
+import tempfile
+import time
+import unittest
+from unittest import mock
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+from spool import leech_doctor, lint, mcp_server, sync_md
+
+
+def build_min_db(path: Path) -> None:
+    now = int(time.time())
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
+    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (now - 30 * 86400,))
+    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
+    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::English-Vocabulary')")
+    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
+    con.execute("INSERT INTO notes VALUES (101, 1, ?, ' leech ', 'Specious\\x1fSuperficially plausible but wrong')", (now - 100,))
+    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 9, 6, 2)", ((now - (now - 30 * 86400)) // 86400,))
+    con.execute("INSERT INTO revlog VALUES (?, 1, 1, 1, 5, 2500, 9000, 1)", (now * 1000 - 3600000,))
+    con.commit()
+    con.close()
+
+
+class LintTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_lint_test_"))
+        blocks = [
+            # L1 bloated (hard error) + L2 multi-fact enumeration
+            "Q: List the causes?\nA: 1. demand shifts 2. supply shocks 3. policy " + "x" * 1200,
+            # L5 trivial cloze
+            "{{c1::the}} capital of France is Paris.",
+            # L6 duplicate of next
+            "Q: What is ASLR?\nA: Address space layout randomization.",
+            "Q: What is ASLR?\nA: Memory randomization technique.",
+        ]
+        self.md = self.tmp / "a.cards.md"
+        self.md.write_text(
+            "---\ndeck: Tech::OS\ntags: [os]\nstatus: approved\n---\n\n"
+            + "\n\n---\n\n".join(blocks) + "\n",
+            encoding="utf-8",
+        )
+        # L7 polyglot modality (no audio, no model)
+        self.lang = self.tmp / "b.cards.md"
+        self.lang.write_text(
+            "---\ndeck: Languages::Japanese\nstatus: approved\n---\n\nQ: 捷運?\nA: MRT\n",
+            encoding="utf-8",
+        )
+        # L3 vague cue + L4 missing anchor
+        self.vague = self.tmp / "c.cards.md"
+        self.vague.write_text("Q: ??\nA: something\n", encoding="utf-8")
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_rules_fire(self) -> None:
+        report = lint.lint_paths([str(self.tmp)])
+        rules = {(i.rule, i.file) for i in report.issues}
+        self.assertIn(("L1", str(self.md)), rules)
+        self.assertIn(("L2", str(self.md)), rules)
+        self.assertIn(("L5", str(self.md)), rules)
+        self.assertIn(("L6", str(self.md)), rules)
+        self.assertIn(("L7", str(self.lang)), rules)
+        self.assertIn(("L3", str(self.vague)), rules)
+        self.assertIn(("L4", str(self.vague)), rules)
+        self.assertGreaterEqual(report.counts()["error"], 3)
+
+    def test_cli_json_and_exit_code(self) -> None:
+        from contextlib import redirect_stdout
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = lint.main(["--json", str(self.tmp)])
+        self.assertEqual(rc, 1)  # errors present
+        data = json.loads(buf.getvalue())
+        self.assertGreater(data["counts"]["error"], 0)
+        self.assertEqual(data["files_scanned"], 3)
+
+    def test_clean_file_passes(self) -> None:
+        clean = self.tmp / "clean.cards.md"
+        clean.write_text(
+            "---\ndeck: Tech::OS\ntags: [os]\nstatus: approved\n---\n\n"
+            "Q: What does copy-on-write do on fork?\nA: Shares pages lazily; duplicates on first write.\n",
+            encoding="utf-8",
+        )
+        from contextlib import redirect_stdout
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = lint.main(["--json", str(clean)])
+        self.assertEqual(rc, 0)
+
+
+class LeechVaultContextTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_leech_test_"))
+        self.db = self.tmp / "collection.anki2"
+        build_min_db(self.db)
+        self.vault = self.tmp / "vaults"
+        (self.vault / "notes").mkdir(parents=True)
+        (self.vault / "notes" / "vocab.md").write_text(
+            "# Vocab\nSpecious means superficially plausible but wrong — see etymology.\n",
+            encoding="utf-8",
+        )
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_extract_keywords(self) -> None:
+        terms = leech_doctor.extract_keywords("Specious | superficially plausible, but actually wrong")
+        self.assertIn("Specious", terms)
+        self.assertNotIn("what", [t.lower() for t in terms])
+
+    def test_search_vaults_finds_snippet(self) -> None:
+        import shutil as sh
+        if sh.which("rg") is None:
+            self.skipTest("rg not installed")
+        snippets = leech_doctor.search_vaults(["Specious"], self.vault)
+        self.assertTrue(any("Specious" in s for s in snippets), snippets)
+
+    def test_build_prompt_includes_vault_context(self) -> None:
+        leeches = [{"nid": "101", "deck": "Languages::English-Vocabulary", "lapses": "6",
+                    "content": "Specious | superficially plausible"}]
+        p = leech_doctor.build_prompt(leeches, "sqlite-ro",
+                                      vault_context={"101": ["vaults/notes/vocab.md:2: Specious means..."]})
+        self.assertIn("vault-context: vaults/notes/vocab.md", p)
+        self.assertIn("upstream comprehension repair", p)
+        p2 = leech_doctor.build_prompt(leeches, "sqlite-ro")
+        self.assertNotIn("vault-context: vaults/notes/vocab.md", p2)  # no snippet lines injected
+
+    def test_main_with_vault_context_backend_none(self) -> None:
+        out = self.tmp / "fixes.cards.md"
+        rc = leech_doctor.main([
+            "--db", str(self.db), "--url", "http://127.0.0.1:1",
+            "--backend", "none", "--limit", "5",
+            "--vault-context", "--vaults-root", str(self.vault),
+            "--out", str(out),
+        ])
+        self.assertEqual(rc, 0)
+        self.assertTrue(out.is_file())
+        self.assertIn("Specious", out.read_text(encoding="utf-8"))
+
+
+class McpToolTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_mcp4c_test_"))
+        self.scan = self.tmp / "scan"
+        self.scan.mkdir()
+        self.md = self.scan / "drafts.cards.md"
+        self.md.write_text(
+            "---\ndeck: Tech::OS\nstatus: draft\n---\n\n"
+            "Q: Draft one?\nA: yes\n\n---\n\nQ: Draft two?\nA: no\n",
+            encoding="utf-8",
+        )
+        self.db = self.tmp / "collection.anki2"
+        build_min_db(self.db)
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _call(self, name: str, arguments: dict | None = None, rid: int = 1):
+        return mcp_server.handle_request({
+            "jsonrpc": "2.0", "id": rid, "method": "tools/call",
+            "params": {"name": name, "arguments": arguments or {}},
+        })
+
+    def _result(self, resp) -> dict:
+        self.assertNotIn("error", resp.get("result", {}).get("content", [{}])[0].get("text", "")[:0] or "x")
+        text = resp["result"]["content"][0]["text"]
+        self.assertFalse(resp["result"].get("isError", False), text)
+        return json.loads(text)
+
+    def test_tools_list_has_new_tools(self) -> None:
+        resp = mcp_server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
+        names = [t["name"] for t in resp["result"]["tools"]]
+        for n in ("anki_list_drafts", "anki_approve_draft", "anki_approve_all_drafts",
+                  "anki_delete_draft", "anki_capture_text", "anki_leech_report",
+                  "anki_stats_summary", "anki_doctor_report"):
+            self.assertIn(n, names)
+        # old tools still present
+        for n in ("anki_due_summary", "anki_weakest_concepts", "anki_search_notes", "anki_draft_card"):
+            self.assertIn(n, names)
+
+    def test_list_approve_delete_draft_flow(self) -> None:
+        out = self._result(self._call("anki_list_drafts", {"scan_roots": [str(self.scan)], "limit": 10}))
+        self.assertEqual(out["count"], 2)
+        self.assertEqual(out["drafts"][0]["index"], 0)
+
+        r = self._result(self._call("anki_approve_draft", {"file": str(self.md), "index": 0}))
+        self.assertEqual(r["status"], "approved")
+        meta, body = sync_md.parse_frontmatter(self.md.read_text(encoding="utf-8"))
+        blocks = sync_md.split_card_blocks(body)
+        c0 = sync_md.parse_card_block(blocks[0], 0, meta)
+        c1 = sync_md.parse_card_block(blocks[1], 1, meta)
+        self.assertEqual(c0.status, "approved")
+        self.assertEqual(c1.status, "draft")  # block 1 untouched
+
+        r2 = self._result(self._call("anki_delete_draft", {"file": str(self.md), "index": 1}))
+        self.assertEqual(r2["status"], "delete")
+        meta, body = sync_md.parse_frontmatter(self.md.read_text(encoding="utf-8"))
+        c1b = sync_md.parse_card_block(sync_md.split_card_blocks(body)[1], 1, meta)
+        self.assertEqual(c1b.status, "delete")
+
+        # approve-all on the remaining draft: recreate file state first
+        self.md.write_text(
+            "---\ndeck: Tech::OS\nstatus: draft\n---\n\nQ: Only draft?\nA: y\n", encoding="utf-8"
+        )
+        r3 = self._result(self._call("anki_approve_all_drafts", {"scan_roots": [str(self.scan)]}))
+        self.assertEqual(r3["approved"], 1)
+
+    def test_leech_report_and_stats_and_doctor_tools(self) -> None:
+        out = mcp_server.leech_report(min_lapses=4, limit=5, url="http://127.0.0.1:1", db_path=self.db)
+        self.assertEqual(out["source"], "sqlite-ro")
+        self.assertEqual(out["items"][0]["nid"], "101")
+
+        resp = self._call("anki_stats_summary", {"days": 30, "horizon": 3,
+                                                  "db_path": str(self.db),
+                                                  "url": "http://127.0.0.1:1"})
+        data = self._result(resp)
+        self.assertEqual(data["source"], "sqlite-ro")
+        self.assertEqual(data["scheduler"], "fsrs")
+
+        resp2 = self._call("anki_doctor_report", {"only": ["scheduler-fsrs", "collection-db"],
+                                                   "db_path": str(self.db),
+                                                   "url": "http://127.0.0.1:1"})
+        data2 = self._result(resp2)
+        ids = [r["check_id"] for r in data2["results"]]
+        self.assertEqual(ids, ["collection-db", "scheduler-fsrs"])
+        self.assertTrue(all(r["status"] == "pass" for r in data2["results"]))
+
+    def test_capture_text_drafts_to_inbox(self) -> None:
+        inbox = self.tmp / "inbox.cards.md"
+        with mock.patch.dict("os.environ", {"ANKI_INBOX_MD": str(inbox)}):
+            out = mcp_server.capture_text("CAP theorem: consistency availability partition tolerance",
+                                          backend="none")
+        self.assertEqual(out["status"], "draft")
+        self.assertGreaterEqual(out["drafted"], 1)
+        self.assertIn("CAP", inbox.read_text(encoding="utf-8"))
+
+
+if __name__ == "__main__":
+    unittest.main()
```
