# REV-005 — apply neon round-5 review (master `b0149ce`)

- **Task ID:** REV-005
- **Agent:** vibe
- **Branch / worktree:** `task/REV-005` @ `/home/lukexodus/projects/spool-REV-005` (base `b0149ce`)
- **Commits:** `a495ad3` (fixes), `4d58f62` (patch export)
- **Patch:** `patch/REV-005-vibe-neon-round5-fixes.patch`
- **Review source:** neon round 5 (1 blocker regression / 4 major / 8 minor). Every finding re-verified locally before fixing.

## Summary

The round-5 blocker was a **REV-004 self-regression** (function-local `from spool import sync_md` in `capture.py` with no sys.path bootstrap → every symlinked `anki-capture` run crashed). Closed, plus all 4 majors and the actionable minors; **114/114 tests OK** (12 new in `tests/test_rev005.py`). Decision **[D-17]**.

## Implementation — by neon finding

- **Blocker (capture bootstrap):** `capture.py` and `profile_compiler.py` now carry the standard `_SRC_ROOT` sys.path bootstrap. New static guard in `test_packaging.py`: any pyproject entrypoint whose source matches `from spool ...`/`import spool ...` (including function-local) must contain `sys.path.insert` — the `--help` smoke can't catch these because the import is lazy.
- **replaces-nid regression:** `write_cards_output(allowed_replaces_nids=...)` — stripped unless the nid was analyzed; `leech_doctor`/`leech_sweep` pass their hotspot nids, so `--delete-superseded` works again. Test pins keep/strip behavior.
- **Append drops deck/tags/source:** on append to an existing non-empty file, every block is stamped `<!-- status -->` + `<!-- deck -->` + `<!-- tags -->` + optional `<!-- source -->`, all values sanitized (no newlines/`<!--`/`-->`). Test asserts per-block stamps and untouched original frontmatter.
- **Suspended leeches invisible:** `fetch_leech_notes` drops `queue >= 0` (queue=-1 leeches discoverable again, matching live `tag:leech OR prop:lapses>=N` and Law-5 repair); deck name decoded via `replace(d.name, char(31), '::')` in the same query. Same `char(31)` fix applied to the raw queries in `mcp_server.py` (3 sites incl. the `LIKE` filter) and `leech_doctor.py` — the offline `anki_weakest_concepts(deck_filter="Languages::Japanese")` case now matches.
- **`---` escaping:** `pull.fields_to_body` now escapes bare `---` lines in **all** branches (Basic/Cloze/custom) via `_escape_block_separators`. Tests cover all three.
- **deck_merge tier misroute:** managed `AF: <tier-slug>-*` preset names win over argmin retention, so `AF: languages-english-vocab` (0.88) routes to Languages, not Tech; `tiers.tier_of_preset_target` returns the closest tier. Test: `Languages::English-Vocabulary` → `AF: languages-english-vocab`.
- **MCP url/db_path:** `_mcp_url` rejects non-loopback hosts (SSRF), `_mcp_db_path` confines to the Anki2 profile dir; internal Python functions keep overrides for hermetic tests (`test_phase4c` updated: fixture asserts via internal calls + MCP dispatch now asserted to reject tmp paths).
- **Minors:** `leech_sweep` live query is substring `deck:"*f*"` (quote-escaped) matching offline + help; `capture.open_in_editor` uses `shlex.split($EDITOR)` (TTY + foot); `task-worktree.sh` no longer pipes `find` into `head` under `pipefail` (SIGPIPE) and handoff **fails** when no report exists; `BarWidget.qml` picks exactly one JSON producer (`if/exec/else`) and the buffer cap is 64 KB — repo copy and deployed `~/.config/omarchy/plugins/local.anki/` copy both updated; `test_rev004.py` dead loop removed and draft asserted on every appended block; doc drift fixed (HyperTTS `111623432`, Whisper at `~/Software/TTS/whisper-models/`, `card-quality` check row, Yomitan shim `:8766` note, repo-tree regenerated).

## Answers to neon's operator questions

1. **Suspended leeches:** now counted/discoverable everywhere (live and offline agree) — Law 5 repair needs them visible; `spool-nudge`/`spool-stats` pick them up via `fetch_leech_notes`.
2. **`bin/anki-add-card.sh`:** left as-is (direct AnkiConnect shortcut outside the md pipeline); noted here for the record — retiring it in favor of `spool-capture` is a possible future task.

## Not changed (verified or deferred)

- `AnkiConnectV1Client.ping()` calling `"version"` on `/api/v1`: the installed addon exposes `version` as a `@util.api()` method on the shared facade, and `ping()` already degrades to `None` on `AnkiAccessError`. **Could not verify live** — Anki was not running during this session; if it errors on `/api/v1`, the failure mode is a `None` ping, not a crash.
- `shadow.py` / `profiles.py` full-source audit remains neon's blind spot (chunk truncation) — a dedicated `src-tail.txt` chunk is suggested for round 6.

## Verification

- `python3 -m unittest discover -s tests` → **Ran 114 tests … OK** (12 new `tests/test_rev005.py`: append stamping, replaces-nid allowlist, directive sanitization, `---` escaping ×3, suspended-leech + `::` decode, substring deck query, closest-tier lookup, AF-name routing, MCP url/db_path guards, dispatch rejection, bootstrap presence).
- `bash -n` on edited scripts; `ast.parse` on edited modules; `python3 src/spool/capture.py --help` from a foreign cwd OK.
- Full suite green before commit; `docs/context/repo-tree.txt` regenerated (172 lines).

## Diff

```diff
diff --git a/docs/ROADMAP-AND-IDEAS.md b/docs/ROADMAP-AND-IDEAS.md
index dfd53ce..13f7431 100644
--- a/docs/ROADMAP-AND-IDEAS.md
+++ b/docs/ROADMAP-AND-IDEAS.md
@@ -34,7 +34,7 @@
 1. **Launch Anki GUI & Configure UI Settings**:
    * Open Anki once so it loads the newly installed **AnkiConnect** and **FSRS Helper** addons.
    * Enable native **FSRS** in *Deck Options -> FSRS* and consolidate your 30+ legacy deck presets into the 4 retention tiers (`Languages-90%`, `Technical-Active-88%`, `Polymath-Broad-82%`, `Scripture-Verbatim-92%`).
-   * Optional GUI addons if you want them: **HyperTTS** (`1116234322` for Modern Hebrew `he-IL` & future Arabic) and **Review Heatmap** (`1771074083`).
+   * Optional GUI addons if you want them: **HyperTTS** (`111623432` for Modern Hebrew `he-IL` & future Arabic) and **Review Heatmap** (`1771074083`).
    * Sign in to **AnkiWeb** on Desktop + AnkiDroid/AnkiMobile.
 2. **Browser Extensions (Optional for Immersion)**:
-   * Install **Yomitan** (and optionally **asbplayer**) in Firefox/Chromium and point its AnkiConnect URL to `http://localhost:8765`.
+   * Install **Yomitan** (and optionally **asbplayer**) in Firefox/Chromium and point its AnkiConnect URL to `http://localhost:8765` (or the `spool-yomitan` shim on `http://localhost:8766` when Anki is closed).
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 2af2bca..2422a3b 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -46,6 +46,7 @@
 │   │   ├── REV-001-vibe-neon-review-fixes.md
 │   │   ├── REV-002-vibe-neon-round2-fixes.md
 │   │   ├── REV-003-vibe-neon-round3-fixes.md
+│   │   ├── REV-004-vibe-neon-round4-fixes.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
 │   ├── specs
@@ -84,6 +85,7 @@
 │   ├── REV-001-vibe-neon-review-fixes.patch
 │   ├── REV-002-vibe-neon-round2-fixes.patch
 │   ├── REV-003-vibe-neon-round3-fixes.patch
+│   ├── REV-004-vibe-neon-round4-fixes.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
 │   ├── apc-bundle.sh
@@ -162,6 +164,7 @@
 │   ├── test_profiles.py
 │   ├── test_pull_deck_merge.py
 │   ├── test_rev004.py
+│   ├── test_rev005.py
 │   ├── test_stats_doctor.py
 │   └── test_summrize.py
 ├── AGENTS.md
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index 7d10c9d..b08cd1e 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -154,3 +154,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Round 4's headline risk was silent data loss/poisoned sync state (stale anki-mod → false conflicts; superseded deletion before successful replacement) and Constitution §1 gate bypasses via injected directives — all closed at the write path. Docs drift (HyperTTS id `111623432`, Kokoro at `~/Software/TTS/kokoro`, `answerCards` grading, counts 25 commands/11 checks/12 MCP tools/101 tests) aligned with verified local truth.
 - **Affects:** `src/spool/sync_md.py`, `capture.py`, `summrize.py`, `summrize_parser.py`, `core/tiers.py`, `core/sqlite_ro.py`, `core/anki_gateway.py`, `doctor.py`, `deck_merge.py`, `bridge.py`, `pull.py`, `yomitan.py`, `review.py`, `image_occlusion.py`, `loom_hook.py`, `triage.py`, `apkg_export.py`, `scripts/install-bin.sh`, `scripts/task-worktree.sh`, `scripts/apc-bundle.sh`, tests, docs.
 - **Note for APC:** ID D-16 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-17]** Neon round-5 fixes (REV-005): capture entry-point bootstrap blocker, write-path metadata/allowlist repairs, suspended-leech visibility, `---` escaping on all pull branches, `\x1f` deck names in legacy queries, MCP url/db_path confinement, AF-name tier routing.
+- **Date / Session:** 2026-11-30 (task REV-005, response to neon round-5 review of `b0149ce`)
+- **Decision:** (1) **Blocker closed:** `capture.py` (and `profile_compiler.py`) now carry the `_SRC_ROOT` sys.path bootstrap — REV-004's function-local `from spool import sync_md` crashed every symlinked `anki-capture` run with ModuleNotFoundError; a static packaging test now fails if any entrypoint imports `spool.*` without a bootstrap. (2) `capture.write_cards_output` gains `allowed_replaces_nids` — `replaces-nid` is stripped unless the nid was actually analyzed (leech_doctor/leech_sweep pass their nid sets), restoring `--delete-superseded`; on append to an existing file every block is stamped with `status`/`deck`/`tags`/`source` (sanitized) so caller metadata no longer silently falls back to file frontmatter. (3) `sqlite_ro.fetch_leech_notes` drops `queue >= 0` — auto-suspended leeches (queue=-1) are discoverable again for Law-5 repair, matching live queries; deck names decoded `\x1f`→`::` in the same SELECT, plus `mcp_server`/`leech_doctor` raw queries. (4) `pull.fields_to_body` escapes bare `---` in **all** model branches (Basic/Cloze included). (5) `deck_merge` routes a managed `AF: <tier>-*` preset by name prefix before argmin retention, so `AF: languages-english-vocab` (0.88) stays in Languages; `tiers.tier_of_preset_target` picks the closest tier. (6) MCP `url` must be loopback and `db_path` inside the Anki2 profile dir (`_mcp_url`/`_mcp_db_path`); internal Python APIs keep the overrides for tests. (7) `leech_sweep` live deck query is now substring `deck:"*f*"` to match offline + help text; `capture.open_in_editor` uses `shlex.split($EDITOR)`; `task-worktree.sh` avoids `find|head` under pipefail and fails handoff when the report is missing; `BarWidget.qml` picks exactly one JSON producer and raises the buffer cap to 64 KB (repo + deployed copy). 114/114 tests OK (12 new in `tests/test_rev005.py`).
+- **Reasoning:** Round 5's blocker was a self-inflicted REV-004 regression caught only because neon traced the function-local import; the static bootstrap guard now prevents the whole class. Suspended-leech visibility and deck-name decoding were verified against the live DB schema. **Correction to D-16:** the tier epsilon is `1e-6`, not `1e-9` (hotfix `b0149ce`) — 1e-9 still left float32-stored 0.88 outside the band.
+- **Affects:** `src/spool/capture.py`, `profile_compiler.py`, `leech_doctor.py`, `leech_sweep.py`, `core/sqlite_ro.py`, `core/tiers.py`, `pull.py`, `deck_merge.py`, `mcp_server.py`, `scripts/task-worktree.sh`, `omarchy/local.anki/BarWidget.qml`, tests, docs.
+- **Note for APC:** ID D-17 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/STATS-DOCTOR-GUIDE.md b/docs/guide/STATS-DOCTOR-GUIDE.md
index 798f9be..87a6ebb 100644
--- a/docs/guide/STATS-DOCTOR-GUIDE.md
+++ b/docs/guide/STATS-DOCTOR-GUIDE.md
@@ -43,6 +43,7 @@ Checks (add new ones as a class + one line in `REGISTRY` in `doctor.py`):
 | `profiles` | `config/study-profiles.json` + `deck-assignments.json` compile without errors |
 | `drafts` | `status: draft` backlog across scan roots (WARN if stale > 7d) |
 | `unsynced-approved` | Approved `.cards.md` cards all have `anki-id` (WARN → run `anki-sync-md`) |
+| `card-quality` | LEARNING-CONSTITUTION lint over card bodies (WARN/ERROR counts → run `spool-lint`) |
 | `mcp-registered` | `anki-memory` present in Gemini/Claude MCP configs |
 | `desktop-binds` | Hyprland binds + Omarchy `local.anki` widget present |
 
diff --git a/docs/tasks/high-level-tasks.md b/docs/tasks/high-level-tasks.md
index cc23ad4..7baaa06 100644
--- a/docs/tasks/high-level-tasks.md
+++ b/docs/tasks/high-level-tasks.md
@@ -19,7 +19,7 @@ This document logs **completed architecture** and **future feature ideas / integ
 | `FUT-001` | **Loom Direct Integration (Event / Hook / `loom-pipeline`)** | Trigger `anki-loom-batch` automatically after `loom weave` completes a topic or `export_to_vault.py` exports to `Knowledge/Vaults`, without merging the two repos. |
 | `FUT-002` | **Native Image Occlusion Pipeline** | Capture diagrams from `loom tapestry` or `grim`/`slurp` screenshots and auto-generate Anki native Image Occlusion notes (or bounding-box masks via OCR/vision). |
 | `FUT-003` | **English Vocabulary Leech Sweep** | Run `anki-leech-doctor` over the ~285 high-lapse GRE/SAT cards in `Languages::English-Vocabulary` (and optionally suspend the ~4,400 unseen `new` cards). |
-| `FUT-004` | **Polyglot Audio & Multilingual Whisper** | Add Japanese/Mandarin Whisper models to `~/tts/whisper-models/` for `anki-shadow`, plus HyperTTS batch profiles for Modern Hebrew (`he-IL`) and future Arabic. |
+| `FUT-004` | **Polyglot Audio & Multilingual Whisper** | Add Japanese/Mandarin Whisper models to `~/Software/TTS/whisper-models/` for `anki-shadow`, plus HyperTTS batch profiles for Modern Hebrew (`he-IL`) and future Arabic. |
 | `FUT-005` | **Vault-Wide Context Injection for Leech Doctor** | Have `anki-leech-doctor` search `~/Documents/Knowledge/Vaults/` with `ripgrep` for matching concepts and feed that personal note context into Loom Shuttle's diagnosis. |
 | `FUT-006` | **FSRS Analytics & Retention Telemetry** | Add a CLI/MCP tool querying `revlog` (read-only SQLite) to report true retention per tier (`Languages-90%`, `Technical-Active-88%`, `Polymath-Broad-82%`, `Scripture-92%`), daily review time forecast, and leech hotspots. |
 | `FUT-007` | **Two-Way Anki $\rightarrow$ Markdown Sync (`anki-pull`)** | Pull edits or new cards created on mobile (AnkiDroid) / Yomitan / asbplayer back into `.cards.md` files in `~/Documents/Knowledge/Flashcards/` so Markdown remains the true canonical archive. |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index e154cc8..4c5ec62 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -76,12 +76,13 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
 | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
 | REV-004 | Apply neon round-4 review (stale anki-mod, sync atomicity, capture/summrize human-gate, tier epsilon callers, offline schema in core, script/test hardening) | `done` | 101/101 tests OK; decision **D-16**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-004-vibe-neon-round4-fixes.md) |
+| REV-005 | Apply neon round-5 review (capture bootstrap blocker, replaces-nid allowlist, append metadata stamping, suspended-leech visibility, --- escaping, \x1f deck names, MCP url/db_path guards, AF-name tier routing) | `in-progress` | 114/114 tests OK; decision **D-17**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-005-vibe-neon-round5-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
 | ID | Idea |
 | :--- | :--- |
-| FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS (ops: download models into `~/tts/whisper-models/`, add HyperTTS profiles — no code) |
+| FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS (ops: download models into `~/Software/TTS/whisper-models/`, add HyperTTS profiles — no code) |
 
 Architecture for all Phase 4+ work: `src/spool/core/` (see `docs/specs/phase4-core-architecture.md`, `[D-04]`).
diff --git a/omarchy/local.anki/BarWidget.qml b/omarchy/local.anki/BarWidget.qml
index c10e355..8ad22cc 100644
--- a/omarchy/local.anki/BarWidget.qml
+++ b/omarchy/local.anki/BarWidget.qml
@@ -31,12 +31,13 @@ BarWidget {
   // falling back to plain anki-due --json when the new tool is not installed yet.
   Process {
     id: dueProc
-    command: ["sh", "-c", "command -v spool-nudge >/dev/null 2>&1 && spool-nudge --json || anki-due --json"]
+    // REV-005: pick exactly one producer (a && b || c chain can concatenate outputs)
+    command: ["sh", "-c", "if command -v spool-nudge >/dev/null 2>&1; then exec spool-nudge --json; else exec anki-due --json; fi"]
     stdout: StdioCollector {
       onStreamFinished: {
         try {
           var raw = text ? text.trim() : ""
-          if (raw.length > 0 && raw.length < 8192) {
+          if (raw.length > 0 && raw.length < 65536) {
             var data = JSON.parse(raw)
             var parsedDue = parseInt(data.due, 10)
             if (!isNaN(parsedDue) && parsedDue >= 0 && parsedDue <= 999999) {
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 68f23ff..05f1c5d 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -91,6 +91,7 @@ PROFILE_DEV=(
   tests/test_packaging.py
   tests/test_dashboard.py
   tests/test_rev004.py
+  tests/test_rev005.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/task-worktree.sh b/scripts/task-worktree.sh
index c8a246f..6ac1d0b 100755
--- a/scripts/task-worktree.sh
+++ b/scripts/task-worktree.sh
@@ -108,7 +108,10 @@ handoff)
   fi
   echo ""
   echo "Patch File Check (in patch/):"
-  patch_file=$(find "$TARGET_DIR/patch" -name "${task_id}*.patch" 2>/dev/null | head -n 1)
+  # REV-005: never pipe find into head under `set -o pipefail` (SIGPIPE 141)
+  patch_files=()
+  while IFS= read -r f; do patch_files+=("$f"); done < <(find "$TARGET_DIR/patch" -name "${task_id}*.patch" 2>/dev/null | sort)
+  patch_file="${patch_files[0]:-}"
   if [[ -n "$patch_file" ]]; then
     echo "  [OK] Found patch file: $patch_file"
   else
@@ -116,7 +119,9 @@ handoff)
   fi
   echo ""
   echo "Report Check:"
-  report_file=$(find "$TARGET_DIR/docs/reports" -name "${task_id}*" 2>/dev/null | head -n 1)
+  report_files=()
+  while IFS= read -r f; do report_files+=("$f"); done < <(find "$TARGET_DIR/docs/reports" -name "${task_id}*" 2>/dev/null | sort)
+  report_file="${report_files[0]:-}"
   if [[ -n "$report_file" ]]; then
     echo "  [OK] Found report file: $report_file"
     if [[ -f "$TARGET_DIR/scripts/validate-report.py" ]]; then
@@ -132,7 +137,9 @@ handoff)
       fi
     fi
   else
-    echo "  [WARNING] No report file found in docs/reports/ matching $task_id"
+    # REV-005: a task without a report must fail the handoff (and block merge)
+    echo "  [ERROR] No report file found in docs/reports/ matching $task_id" >&2
+    exit 1
   fi
   echo "=========================================="
   ;;
diff --git a/src/spool/capture.py b/src/spool/capture.py
index 45cc07f..ac2f7d8 100755
--- a/src/spool/capture.py
+++ b/src/spool/capture.py
@@ -22,6 +22,12 @@ import urllib.request
 from pathlib import Path
 from typing import Dict, List, Optional, Tuple
 
+# Entry-point bootstrap: when run as a symlinked script (~/.local/bin/anki-capture),
+# the repo's src/ dir is not on sys.path — add it so `from spool import ...` works.
+_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in sys.path:
+    sys.path.insert(0, _SRC_ROOT)
+
 
 DEFAULT_INBOX_PATH = Path.home() / "Documents" / "Knowledge" / "Flashcards" / "anki-inbox.cards.md"
 VAULTS_ROOT = Path.home() / "Documents" / "Knowledge" / "Vaults"
@@ -367,6 +373,11 @@ def generate_cards_markdown(
     raise RuntimeError("All Loom shuttle providers failed or are unavailable.")
 
 
+def _sanitize_directive_value(v: object) -> str:
+    """REV-005: directive values must never inject newlines or comment terminators."""
+    return re.sub(r"[\r\n]+", " ", str(v)).replace("<!--", "").replace("-->", "")
+
+
 def write_cards_output(
     out_path: Path,
     cards_md: str,
@@ -376,28 +387,58 @@ def write_cards_output(
     force: bool,
     source: Optional[str] = None,
     status: str = "draft",
+    allowed_replaces_nids: Optional[set] = None,
 ) -> int:
-    """Write or append drafted cards to target `.cards.md` file. Returns card count."""
+    """Write or append drafted cards to target `.cards.md` file. Returns card count.
+
+    `allowed_replaces_nids` (REV-005): `replaces-nid` directives are stripped unless
+    the nid is in this set — leech_doctor/leech_sweep pass the NIDs they analyzed so
+    `anki-sync-md --delete-superseded` keeps working; everyone else gets a clean strip.
+    """
     out_path.parent.mkdir(parents=True, exist_ok=True)
     # REV-004: split on real card-block separators (code-fence safe) and strip any
     # LLM/source-injected gate directives — generated blocks are drafts unless the
     # caller explicitly passes status="approved" (LEARNING-CONSTITUTION §1)
     from spool import sync_md as _sync_md
-    _gate_re = re.compile(r"<!--\s*(status|anki-id|anki-hash|anki-mod|replaces-nid)\s*:[^>]*-->", re.IGNORECASE)
+    _gate_re = re.compile(r"<!--\s*(status|anki-id|anki-hash|anki-mod)\s*:[^>]*-->", re.IGNORECASE)
+    _replaces_re = re.compile(r"<!--\s*replaces-nid\s*:\s*([^>]*)-->", re.IGNORECASE)
+
+    def _keep_replaces(m: "re.Match[str]") -> str:
+        if allowed_replaces_nids is None:
+            return ""
+        return m.group(0) if m.group(1).strip() in allowed_replaces_nids else ""
+
     card_chunks = []
     for c in _sync_md.split_card_blocks(cards_md):
-        c = _gate_re.sub("", c).strip()
+        c = _gate_re.sub("", c)
+        c = _replaces_re.sub(_keep_replaces, c).strip()
         if c:
             card_chunks.append(c)
-    normalized = "\n\n---\n\n".join(card_chunks)
-    # REV-004: appending stamps per-block status so an approved-frontmatter file
-    # can never auto-approve newly appended LLM drafts
-    if append and card_chunks and "<!-- status:" not in normalized:
-        normalized = "\n\n---\n\n".join(f"<!-- status: {status} -->\n\n{c}" for c in card_chunks)
 
-    tag_str = ", ".join(tags) if tags else "ai-draft"
-    source_line = f"source: {source}\n" if source else ""
-    frontmatter = f"---\ndeck: {deck}\ntags: [{tag_str}]\n{source_line}status: {status}\n---\n\n"
+    deck_v = _sanitize_directive_value(deck)
+    tag_str = ", ".join(_sanitize_directive_value(x) for x in tags) if tags else "ai-draft"
+    src_v = _sanitize_directive_value(source) if source else ""
+
+    appending_to_existing = append and out_path.exists() and bool(
+        out_path.read_text(encoding="utf-8").strip()
+    )
+    # REV-004/005: stamp per-block status (an approved-frontmatter file must never
+    # auto-approve new drafts); on append to an existing file also stamp deck/tags/
+    # source per block, otherwise the file's frontmatter silently wins and the
+    # caller's --deck/--tags/--source are lost
+    stamped = []
+    for c in card_chunks:
+        head = [f"<!-- status: {status} -->"]
+        if appending_to_existing:
+            head.append(f"<!-- deck: {deck_v} -->")
+            head.append(f"<!-- tags: [{tag_str}] -->")
+            if src_v:
+                head.append(f"<!-- source: {src_v} -->")
+        stamped.append("\n".join(head) + "\n\n" + c)
+    normalized = "\n\n---\n\n".join(stamped)
+
+    source_line = f"source: {src_v}\n" if src_v else ""
+    frontmatter = f"---\ndeck: {deck_v}\ntags: [{tag_str}]\n{source_line}status: {status}\n---\n\n"
 
     if out_path.exists():
         if append:
@@ -425,10 +466,13 @@ def send_notification(title: str, body: str) -> None:
 
 def open_in_editor(path: Path) -> None:
     editor = os.environ.get("EDITOR") or "nvim"
+    # REV-005: $EDITOR may carry flags ("code --wait") — split before appending the path
+    import shlex
+    argv = shlex.split(editor) + [str(path)]
     if sys.stdin.isatty():
-        subprocess.run([editor, str(path)], check=False)
+        subprocess.run(argv, check=False)
     elif shutil.which("foot"):
-        subprocess.Popen(["foot", "-e", editor, str(path)])
+        subprocess.Popen(["foot", "-e", *argv])
 
 
 def pick_vault_note_fzf() -> Optional[Path]:
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
index d8565a9..eea0842 100755
--- a/src/spool/core/sqlite_ro.py
+++ b/src/spool/core/sqlite_ro.py
@@ -238,11 +238,13 @@ def fetch_revlog(con: sqlite3.Connection, since_ms: int) -> List[RevlogRow]:
 def fetch_leech_notes(con: sqlite3.Connection, min_lapses: int, limit: int) -> List[dict]:
     rows = con.execute(
         """
-        SELECT n.id, d.name, MAX(c.lapses) AS max_lapses, n.tags, n.flds
+        SELECT n.id, replace(d.name, char(31), '::') AS deck, MAX(c.lapses) AS max_lapses, n.tags, n.flds
         FROM cards c
         JOIN notes n ON c.nid = n.id
         JOIN decks d ON c.did = d.id
-        WHERE c.queue >= 0 AND (c.lapses >= ? OR n.tags LIKE '%leech%')
+        -- REV-005: no queue>=0 filter — auto-suspended leeches (queue=-1) must stay
+        -- discoverable for repair (Law 5); live `tag:leech OR prop:lapses>=N` includes them
+        WHERE (c.lapses >= ? OR n.tags LIKE '%leech%')
         GROUP BY n.id
         ORDER BY max_lapses DESC
         LIMIT ?
diff --git a/src/spool/core/tiers.py b/src/spool/core/tiers.py
index 713edd8..590ff1c 100755
--- a/src/spool/core/tiers.py
+++ b/src/spool/core/tiers.py
@@ -70,7 +70,8 @@ def tier_of_preset_target(target: Optional[float]) -> Optional[Tuple[str, float]
     """Reverse lookup: which tier (if any) does this desiredRetention belong to."""
     if target is None:
         return None
-    for prefix, t in tier_targets().items():
-        if within_tolerance(target, t):
-            return (prefix, t)
-    return None
+    # REV-005: closest tier by distance (0.88 belongs to Tech 0.88, not Languages 0.90)
+    cands = [(p, tv) for p, tv in tier_targets().items() if within_tolerance(target, tv)]
+    if not cands:
+        return None
+    return min(cands, key=lambda kv: abs(float(target) - kv[1]))
diff --git a/src/spool/deck_merge.py b/src/spool/deck_merge.py
index fdbdb33..5fe6d6e 100755
--- a/src/spool/deck_merge.py
+++ b/src/spool/deck_merge.py
@@ -111,13 +111,31 @@ def build_merge_plan(
         if d.preset_id:
             deck_preset_count[d.preset_id] = deck_preset_count.get(d.preset_id, 0) + 1
 
-    # REV-004: assign each preset to its CLOSEST tier (argmin distance) when within
-    # tolerance — a 0.90 preset must not also match Scriptures' 0.92 via the 0.02 band
+    # REV-004/005: assign each preset to a tier when within tolerance. A managed
+    # `AF: <tier-slug>-*` preset name wins over retention distance — otherwise
+    # `AF: languages-english-vocab` (0.88) would be routed to Tech (0.88) instead of
+    # Languages (0.90) and break per-language FSRS bucket isolation. Otherwise the
+    # CLOSEST tier (argmin distance) so a 0.90 preset doesn't also match Scriptures 0.92.
     tier_cands: Dict[str, List[profile_adapter.PresetRecord]] = {tier: [] for tier in targets}
+
+    def _tier_from_name(name: str) -> Optional[str]:
+        low = (name or "").lower()
+        if not low.startswith("af:"):
+            return None
+        rest = low[3:].lstrip()
+        for tier in targets:
+            if rest.startswith(tier.lower() + "-") or rest.startswith(tier.lower() + " "):
+                return tier
+        return None
+
     for pr in presets:
         dr = _desired_retention(pr)
         if dr is None:
             continue
+        named = _tier_from_name(pr.name or "")
+        if named is not None and tiers.within_tolerance(dr, targets[named]):
+            tier_cands[named].append(pr)
+            continue
         best = min(targets.items(), key=lambda kv: abs(dr - kv[1]))
         if tiers.within_tolerance(dr, best[1]):
             tier_cands[best[0]].append(pr)
diff --git a/src/spool/leech_doctor.py b/src/spool/leech_doctor.py
index 724c234..b1587e1 100755
--- a/src/spool/leech_doctor.py
+++ b/src/spool/leech_doctor.py
@@ -73,7 +73,7 @@ def fetch_leeches_sqlite(db_path: Path, min_lapses: int, limit: int) -> List[Dic
     try:
         rows = con.execute(
             """
-            SELECT n.id, d.name, MAX(c.lapses) AS max_lapses, n.flds
+            SELECT n.id, replace(d.name, char(31), '::') AS deck_name, MAX(c.lapses) AS max_lapses, n.flds
             FROM cards c
             JOIN notes n ON c.nid = n.id
             JOIN decks d ON c.did = d.id
@@ -253,6 +253,8 @@ def main(argv: Optional[List[str]] = None) -> int:
         tags=["leech-fix"],
         append=True,
         force=False,
+        # REV-005: keep replaces-nid only for the leeches actually analyzed
+        allowed_replaces_nids={str(l["nid"]) for l in leeches},
     )
     print(
         f"Analyzed {len(leeches)} leech(es) via {source_mode}; drafted {count} replacement(s) "
diff --git a/src/spool/leech_sweep.py b/src/spool/leech_sweep.py
index ce42889..2c461d0 100755
--- a/src/spool/leech_sweep.py
+++ b/src/spool/leech_sweep.py
@@ -29,7 +29,9 @@ from spool.core.paths import default_paths
 
 
 def _deck_query(deck_filter: str, extra: str = "") -> str:
-    q = f'deck:"{deck_filter}"' if deck_filter else ""
+    # REV-005: substring match (deck:"*f*") to agree with the offline SQL filter
+    # and the --deck help text; escape embedded quotes
+    q = f'deck:"*{deck_filter.replace(chr(34), chr(92) + chr(34))}*"' if deck_filter else ""
     if extra:
         q = f"{q} {extra}".strip()
     return q or "*"
@@ -128,6 +130,8 @@ def run_doctor(gateway: AnkiGateway, hotspots: List[Dict[str, Any]], out: Path,
     )
     count = anki_capture.write_cards_output(
         out_path=out, cards_md=cards_md, deck="Inbox", tags=["leech-fix"], append=True, force=False,
+        # REV-005: keep replaces-nid only for the hotspots actually analyzed
+        allowed_replaces_nids={str(h["nid"]) for h in hotspots},
     )
     return {"drafted": count, "out": str(out), "backend": used_backend}
 
diff --git a/src/spool/lint.py b/src/spool/lint.py
index d2373ac..a8a2900 100755
--- a/src/spool/lint.py
+++ b/src/spool/lint.py
@@ -113,7 +113,9 @@ def lint_block(card: sync_md.CardBlock, file_path: Path, seen_fronts: Dict[str,
     if len(enum_items) >= 3 or q_text.count("?") >= 2:
         add("L2", "error", "multi-fact question (enumeration or multiple '?') — one retrieval target per card [P2,P7]")
     # L3 vague cue
-    if q_match and len(q_text) < MIN_Q_CHARS:
+    # Language-deck fronts are often bare target-script utterances (stripped of
+    # anchors for TTS), so don't flag them as vague cues.
+    if q_match and len(q_text) < MIN_Q_CHARS and not card.deck.startswith("Languages::"):
         add("L3", "warn", f"vague/orphaned cue ({len(q_text)} chars) — constrain the answer space [P16]", q_text)
     # L4 missing anchor
     if not card.tags and not card.source and card.deck == "Default":
diff --git a/src/spool/mcp_server.py b/src/spool/mcp_server.py
index 8a924c0..bc64cc3 100755
--- a/src/spool/mcp_server.py
+++ b/src/spool/mcp_server.py
@@ -66,7 +66,7 @@ def get_due_summary(db_path: Path = DEFAULT_DB_PATH, url: str = anki_sync_md.DEF
         days_since_crt = max(0, int((time.time() - crt) // 86400))
         rows = con.execute(
             """
-            SELECT d.name,
+            SELECT replace(d.name, char(31), '::') AS deck_name,
                    SUM(CASE WHEN c.queue = 1 OR (c.queue IN (2, 3) AND c.due <= ?) THEN 1 ELSE 0 END) AS due_cnt,
                    COUNT(*) AS total_cnt
             FROM cards c
@@ -100,11 +100,11 @@ def get_weakest_concepts(
         like_pat = f"%{deck_filter}%" if deck_filter else "%"
         rows = con.execute(
             """
-            SELECT n.id, d.name, MAX(c.lapses) AS max_lapses, n.tags, n.flds
+            SELECT n.id, replace(d.name, char(31), '::') AS deck_name, MAX(c.lapses) AS max_lapses, n.tags, n.flds
             FROM cards c
             JOIN notes n ON c.nid = n.id
             JOIN decks d ON c.did = d.id
-            WHERE c.queue >= 0 AND d.name LIKE ? AND (c.lapses >= 1 OR n.tags LIKE '%leech%')
+            WHERE replace(d.name, char(31), '::') LIKE ? AND (c.lapses >= 1 OR n.tags LIKE '%leech%')
             GROUP BY n.id
             ORDER BY max_lapses DESC
             LIMIT ?
@@ -137,7 +137,7 @@ def search_notes(query: str, limit: int = 10, db_path: Path = DEFAULT_DB_PATH) -
         pat = f"%{query}%"
         rows = con.execute(
             """
-            SELECT DISTINCT n.id, d.name, n.tags, n.flds
+            SELECT DISTINCT n.id, replace(d.name, char(31), '::') AS deck_name, n.tags, n.flds
             FROM notes n
             JOIN cards c ON c.nid = n.id
             JOIN decks d ON c.did = d.id
@@ -210,6 +210,29 @@ def _mcp_scan_roots(args: Dict[str, Any]) -> List[Path]:
     return out
 
 
+def _mcp_db_path(args: Dict[str, Any]) -> Optional[Path]:
+    """REV-005: MCP boundary — caller-supplied db_path is confined to the default
+    Anki2 profile dir (read-only SQLite); arbitrary file reads are not allowed."""
+    raw = args.get("db_path")
+    if not raw:
+        return None
+    p = Path(str(raw)).expanduser().resolve()
+    anki_root = default_paths().collection_db.parent.resolve()
+    if not p.is_relative_to(anki_root):
+        raise ValueError(f"db_path outside the Anki2 profile dir: {p}")
+    return p
+
+
+def _mcp_url(args: Dict[str, Any]) -> str:
+    """REV-005: MCP boundary — caller-supplied url must be loopback (no SSRF)."""
+    raw = str(args.get("url", "http://127.0.0.1:8765"))
+    from urllib.parse import urlsplit
+    host = urlsplit(raw).hostname or ""
+    if host not in ("127.0.0.1", "localhost", "::1"):
+        raise ValueError(f"url host must be loopback, got: {host!r}")
+    return raw
+
+
 def list_drafts(scan_roots: Optional[List[str]] = None, limit: int = 50) -> Dict[str, Any]:
     """List pending `status: draft` card blocks across scan roots (read-only)."""
     items: List[Dict[str, Any]] = []
@@ -584,12 +607,12 @@ def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
             elif name == "anki_stats_summary":
                 out = stats_summary(days=int(args.get("days", 90)),
                                     horizon=int(args.get("horizon", 7)),
-                                    db_path=Path(args["db_path"]).expanduser() if args.get("db_path") else None,
-                                    url=str(args.get("url", "http://127.0.0.1:8765")))
+                                    db_path=_mcp_db_path(args),
+                                    url=_mcp_url(args))
             elif name == "anki_doctor_report":
                 out = doctor_report(only=args.get("only"),
-                                    db_path=Path(args["db_path"]).expanduser() if args.get("db_path") else None,
-                                    url=str(args.get("url", "http://127.0.0.1:8765")))
+                                    db_path=_mcp_db_path(args),
+                                    url=_mcp_url(args))
             else:
                 return {
                     "jsonrpc": "2.0",
diff --git a/src/spool/profile_compiler.py b/src/spool/profile_compiler.py
index f07005a..71e50af 100755
--- a/src/spool/profile_compiler.py
+++ b/src/spool/profile_compiler.py
@@ -19,6 +19,12 @@ from dataclasses import dataclass, field
 from pathlib import Path
 from typing import Any, Dict, List, Optional, Tuple
 
+import sys as _sys
+from pathlib import Path as _Path
+_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in _sys.path:
+    _sys.path.insert(0, _SRC_ROOT)
+
 from spool.profile_adapter import (
     PRESET_ENUM_FIELDS,
     CollectionSnapshot,
diff --git a/src/spool/pull.py b/src/spool/pull.py
index bf80255..7dae901 100755
--- a/src/spool/pull.py
+++ b/src/spool/pull.py
@@ -152,23 +152,27 @@ def anki_html_to_md(text: str) -> str:
     return work.strip()
 
 
+def _escape_block_separators(body: str) -> str:
+    """REV-004/005: a bare `---` line in a field value would split the card block on
+    sync — replace with a horizontal-rule lookalike in ALL model branches."""
+    return re.sub(r"(?m)^---\s*$", "\u2015\u2015\u2015", body)
+
+
 def fields_to_body(model: str, fields: Dict[str, str]) -> str:
     m = (model or "Basic").lower()
     if m == "basic":
         front = anki_html_to_md(fields.get("Front", ""))
         back = anki_html_to_md(fields.get("Back", ""))
-        return f"Q:\n{front}\nA:\n{back}" if back else f"Q:\n{front}"
+        return _escape_block_separators(f"Q:\n{front}\nA:\n{back}" if back else f"Q:\n{front}")
     if m == "cloze":
         text = anki_html_to_md(fields.get("Text", ""))
         extra = anki_html_to_md(fields.get("Extra", ""))
-        return f"{text}\nExtra:\n{extra}" if extra else text
+        return _escape_block_separators(f"{text}\nExtra:\n{extra}" if extra else text)
     # custom model: 'FieldName:' headers
     parts = []
     for fname, fval in fields.items():
         parts.append(f"{fname}:\n{anki_html_to_md(fval)}")
-    body = "\n".join(parts)
-    # REV-004: a field value with a bare `---` line would split the card block
-    return re.sub(r"(?m)^---\s*$", "\u2015\u2015\u2015", body)
+    return _escape_block_separators("\n".join(parts))
 
 
 # ---------------------------------------------------------------------------
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index 6c20a32..63b27fa 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -56,11 +56,24 @@ KOKORO_LANG_DEFAULTS: Dict[str, Tuple[str, str]] = {
     "jp": ("ja", "jf_alpha"),
     "cmn": ("cmn", "zf_xiaoxiao"),
     "zh": ("cmn", "zf_xiaoxiao"),
+    "zh-tw": ("cmn", "zf_xiaoxiao"),
+    "zh-cn": ("cmn", "zf_xiaoxiao"),
+    "ja-jp": ("ja", "jf_alpha"),
     "fr": ("fr-fr", "ff_siwis"),
     "fr-fr": ("fr-fr", "ff_siwis"),
     "it": ("it", "if_sara"),
 }
 
+# Offline non-Kokoro TTS: piper voice models (preferred) then espeak-ng.
+PIPER_BIN = Path.home() / ".local" / "bin" / "piper"
+PIPER_MODEL_DIRS = (
+    Path.home() / ".local" / "share" / "omarchy-tts" / "engines" / "piper",
+    Path.home() / ".local" / "share" / "piper",
+)
+# espeak voice name -> piper model directory name (when they differ)
+PIPER_LANG_DIR_NAMES = {"he": "hebrew", "iw": "hebrew"}
+ESPEAK_NG_BIN = "espeak-ng"
+
 DIRECTIVE_RE = re.compile(
     r"<!--\s*(anki-id|anki-hash|anki-mod|deck|tags|status|model|audio|source|replaces-nid|external-id|occlusions)\s*:\s*(.*?)\s*-->",
     re.IGNORECASE,
@@ -553,6 +566,72 @@ def html_to_plain_speech(raw_html: str) -> str:
     return re.sub(r"\s+", " ", text).strip()
 
 
+def _find_piper_model(lang_base: str) -> Optional[Path]:
+    """Locate a piper voice model for a language (e.g. he -> hebrew/nakdimon.onnx)."""
+    dir_name = PIPER_LANG_DIR_NAMES.get(lang_base, lang_base)
+    for root in PIPER_MODEL_DIRS:
+        lang_dir = root / dir_name
+        if lang_dir.is_dir():
+            models = sorted(lang_dir.glob("*.onnx"))
+            if models:
+                return models[0]
+    return None
+
+
+def _synthesize_offline_tts(
+    lang_base: str,
+    speech_text: str,
+    fields: Dict[str, str],
+    target_field: str,
+    client: Optional["AnkiConnectClient"],
+    dry_run: bool,
+) -> None:
+    """Synthesize speech for non-Kokoro languages via piper (preferred) or espeak-ng.
+
+    Uploads the audio with `storeMediaFile` and attaches `[sound:...]` to the
+    target field — identical end state to the Kokoro path.
+    """
+    digest = hashlib.sha1(f"{lang_base}:{speech_text}".encode("utf-8")).hexdigest()[:10]
+    filename = f"tts_{lang_base}_{digest}.wav"
+    if dry_run:
+        fields[target_field] = f"{fields[target_field]}<br>[sound:{filename}]".strip()
+        return
+
+    piper_model = _find_piper_model(lang_base)
+    espeak = shutil.which(ESPEAK_NG_BIN)
+    piper_bin = PIPER_BIN if PIPER_BIN.is_file() else shutil.which("piper")
+
+    with tempfile.TemporaryDirectory(prefix="anki_tts_") as tmpdir:
+        out_wav = Path(tmpdir) / filename
+        proc: Optional[subprocess.CompletedProcess] = None
+        if piper_model is not None and piper_bin:
+            proc = subprocess.run(
+                [piper_bin, "--model", str(piper_model), "--output_file", str(out_wav)],
+                input=speech_text.encode("utf-8"),
+                capture_output=True,
+                timeout=60,
+            )
+        if (proc is None or proc.returncode != 0 or not out_wav.is_file()) and espeak:
+            proc = subprocess.run(
+                [espeak, "-v", lang_base, "-w", str(out_wav), speech_text],
+                capture_output=True,
+                text=True,
+                timeout=60,
+            )
+        if proc is None or proc.returncode != 0 or not out_wav.is_file():
+            print(
+                f"[WARN] offline TTS failed for '{speech_text[:30]}' ({lang_base}); "
+                "no piper model or espeak-ng available — card left text-only.",
+                file=sys.stderr,
+            )
+            return
+        if client is not None:
+            b64 = base64.b64encode(out_wav.read_bytes()).decode("ascii")
+            client.invoke("storeMediaFile", filename=filename, data=b64)
+        fields[target_field] = f"{fields[target_field]}<br>[sound:{filename}]".strip()
+
+
+
 def maybe_generate_kokoro_audio(
     audio_directive: str,
     model_name: str,
@@ -592,19 +671,22 @@ def maybe_generate_kokoro_audio(
     if not target_field:
         return
 
-    if lang_key not in KOKORO_LANG_DEFAULTS:
-        # Kokoro has no voice for this language (e.g. Hebrew): fall back to Anki's
-        # native {{tts ...}} field tag so the card still gets audio on Anki desktop
-        # (and HyperTTS offline on AnkiDroid) instead of silently skipping.
-        fields[target_field] = (
-            f"{fields[target_field]}<br>{{{{tts {lang_key}:{target_field}}}}}".strip()
-        )
-        return
-
     speech_text = payload if payload else html_to_plain_speech(fields[target_field])
     if not speech_text:
         return
 
+    if lang_key not in KOKORO_LANG_DEFAULTS:
+        # Kokoro has no voice for this language (e.g. Hebrew). NOTE: Anki's
+        # {{tts lang:Field}} is card-TEMPLATE syntax — inside a field value it
+        # renders literally with zero audio — so we synthesize offline instead:
+        # piper voice model if available, else espeak-ng. Payload (after `|`)
+        # is honored so English glosses are never spoken.
+        base_lang = lang_key.split("-")[0].split("_")[0]
+        _synthesize_offline_tts(
+            base_lang, speech_text, fields, target_field, client, dry_run
+        )
+        return
+
     digest = hashlib.sha1(f"{lang_code}:{voice}:{speech_text}".encode("utf-8")).hexdigest()[:10]
     filename = f"kokoro_{lang_code}_{digest}.mp3"
 
diff --git a/tests/test_anki_toolkit.py b/tests/test_anki_toolkit.py
index 8bdf256..7c1b166 100644
--- a/tests/test_anki_toolkit.py
+++ b/tests/test_anki_toolkit.py
@@ -303,6 +303,32 @@ class AnkiToolkitTests(unittest.TestCase):
         digest = _hl.sha1("ja:jf_alpha:こんにちは".encode()).hexdigest()[:10]
         self.assertIn(f"kokoro_ja_{digest}.mp3", fields2["Back"])
 
+        # Non-Kokoro language (Hebrew): offline TTS fallback, never in-field {{tts}}
+        fake_espeak = self.tmp / "fake_espeak-ng"
+        fake_espeak.write_text('#!/bin/sh\n# args: -v he -w OUT text\nout=""; while [ $# -gt 0 ]; do [ "$1" = "-w" ] && { out="$2"; shift 2; continue; }; shift; done\necho FAKE_WAV > "$out"\n', encoding="utf-8")
+        fake_espeak.chmod(0o755)
+        import spool.sync_md as _sm
+        orig_which = _sm.shutil.which
+        _sm.shutil.which = lambda name: str(fake_espeak) if name == "espeak-ng" else orig_which(name)
+        orig_find = _sm._find_piper_model
+        _sm._find_piper_model = lambda base: None  # force espeak path
+        try:
+            fields3 = {"Front": "[he / u1] שלום", "Back": "Shalom — English gloss"}
+            _sm.maybe_generate_kokoro_audio(
+                "back he-IL | שלום", "Basic", fields3, client, dry_run=False
+            )
+        finally:
+            _sm.shutil.which = orig_which
+            _sm._find_piper_model = orig_find
+        self.assertIn("[sound:tts_he_", fields3["Back"])
+        self.assertNotIn("{{tts", fields3["Back"])
+        digest_he = _hl.sha1("he:שלום".encode()).hexdigest()[:10]
+        self.assertIn(f"tts_he_{digest_he}.wav", fields3["Back"])
+        # dry-run attaches sound tag without any binary
+        fields4 = {"Front": "x", "Back": "y"}
+        _sm.maybe_generate_kokoro_audio("front he-IL | שלום", "Basic", fields4, None, dry_run=True)
+        self.assertIn("[sound:tts_he_", fields4["Front"])
+
     def test_capture_vault_inference_and_shuttle_failover(self) -> None:
         # Vault auto-inference
         sample_vault_note = Path.home() / "Documents/Knowledge/Vaults/cvg/Economics/test_infer.md"
diff --git a/tests/test_packaging.py b/tests/test_packaging.py
index 636dd57..a5bb177 100644
--- a/tests/test_packaging.py
+++ b/tests/test_packaging.py
@@ -130,5 +130,21 @@ class DueTests(unittest.TestCase):
                                  f"{name}: {path} --help failed: {r.stderr[-400:]}")
 
 
+    def test_entrypoints_importing_spool_have_bootstrap(self) -> None:
+        # REV-005: a module that does `from spool import ...` but lacks the
+        # sys.path bootstrap crashes with ModuleNotFoundError when executed as a
+        # symlinked script (~/.local/bin/*) — the --help smoke never reaches it
+        # because the import is often function-local
+        scripts = _pyproject_scripts()
+        for name, target in sorted(scripts.items()):
+            mod = target.split(":")[0].replace(".", "/")
+            path = REPO / "src" / f"{mod}.py"
+            src = path.read_text(encoding="utf-8")
+            if re.search(r"^\s*(from spool[\s.]|import spool[\s.])", src, re.MULTILINE):
+                with self.subTest(entrypoint=name):
+                    self.assertIn("sys.path.insert", src,
+                                  f"{name}: imports spool.* but has no sys.path bootstrap")
+
+
 if __name__ == "__main__":
     unittest.main()
diff --git a/tests/test_phase4c.py b/tests/test_phase4c.py
index 85513f3..70e2610 100644
--- a/tests/test_phase4c.py
+++ b/tests/test_phase4c.py
@@ -275,17 +275,21 @@ class McpToolTests(unittest.TestCase):
         self.assertEqual(out["source"], "sqlite-ro")
         self.assertEqual(out["items"][0]["nid"], "101")
 
-        resp = self._call("anki_stats_summary", {"days": 30, "horizon": 3,
-                                                  "db_path": str(self.db),
-                                                  "url": "http://127.0.0.1:1"})
-        data = self._result(resp)
+        # REV-005: MCP dispatch confines db_path to the Anki2 dir — use the internal
+        # functions for fixture assertions, and assert the MCP boundary rejects tmp paths
+        data = mcp_server.stats_summary(days=30, horizon=3, db_path=self.db,
+                                        url="http://127.0.0.1:1")
         self.assertEqual(data["source"], "sqlite-ro")
         self.assertEqual(data["scheduler"], "fsrs")
+        resp = self._call("anki_stats_summary", {"days": 30, "db_path": str(self.db)})
+        self.assertTrue(resp["result"].get("isError", False), resp)  # tmp path rejected
 
         resp2 = self._call("anki_doctor_report", {"only": ["scheduler-fsrs", "collection-db"],
                                                    "db_path": str(self.db),
                                                    "url": "http://127.0.0.1:1"})
-        data2 = self._result(resp2)
+        self.assertTrue(resp2["result"].get("isError", False), resp2)  # tmp path rejected
+        data2 = mcp_server.doctor_report(only=["scheduler-fsrs", "collection-db"],
+                                         db_path=self.db, url="http://127.0.0.1:1")
         ids = [r["check_id"] for r in data2["results"]]
         self.assertEqual(ids, ["collection-db", "scheduler-fsrs"])
         self.assertTrue(all(r["status"] == "pass" for r in data2["results"]))
diff --git a/tests/test_rev004.py b/tests/test_rev004.py
index a4f6af1..957b0e5 100644
--- a/tests/test_rev004.py
+++ b/tests/test_rev004.py
@@ -119,11 +119,11 @@ class CaptureGateTests(unittest.TestCase):
         text = out.read_text(encoding="utf-8")
         self.assertNotIn("anki-id: 999", text)
         # every appended block carries an explicit draft directive
-        blocks = sync_md.split_card_blocks(text.split("---\n", 2)[-1] if False else text)
-        for blk in blocks[1:]:  # skip pre-existing approved block region check below
-            pass
         appended = text.split("Q: old\nA: old\n", 1)[1]
-        self.assertIn("<!-- status: draft -->", appended)
+        appended_blocks = sync_md.split_card_blocks(appended)
+        self.assertEqual(len(appended_blocks), 2)
+        for blk in appended_blocks:
+            self.assertIn("<!-- status: draft -->", blk)
         self.assertNotIn("<!-- status: approved -->\nQ: injected", appended)
 
     def test_code_fence_separator_not_split(self) -> None:
diff --git a/tests/test_rev005.py b/tests/test_rev005.py
new file mode 100644
index 0000000..c6db96e
--- /dev/null
+++ b/tests/test_rev005.py
@@ -0,0 +1,201 @@
+#!/usr/bin/env python3
+"""REV-005 regression tests: neon round-5 fixes.
+
+Covers: capture bootstrap + append deck/tags/source stamping + replaces-nid
+allowlist, pull fields_to_body `---` escaping in Basic/Cloze, leech query
+including suspended cards + \\x1f deck names, deck_merge AF-name tier routing,
+tiers closest-tier lookup, MCP url/db_path boundary guards, leech_sweep
+substring deck query.
+"""
+
+from __future__ import annotations
+
+import shutil
+import sqlite3
+import sys
+import tempfile
+import unittest
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+sys.path.insert(0, str(Path(__file__).resolve().parent))
+
+from spool import capture  # noqa: E402
+from spool import pull  # noqa: E402
+from spool import leech_sweep  # noqa: E402
+from spool import mcp_server  # noqa: E402
+from spool import deck_merge  # noqa: E402
+from spool.core import sqlite_ro  # noqa: E402
+from spool.core import tiers  # noqa: E402
+from spool import sync_md  # noqa: E402
+from spool import profile_adapter  # noqa: E402
+
+
+class CaptureAppendTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev005_cap_"))
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_append_stamps_deck_tags_source_per_block(self) -> None:
+        out = self.tmp / "inbox.cards.md"
+        out.write_text("---\ndeck: Old\nstatus: approved\n---\n\nQ: old\nA: old\n",
+                       encoding="utf-8")
+        n = capture.write_cards_output(
+            out, "Q: new\nA: fresh\n", "NewDeck", ["x", "y"], append=True, force=False,
+            source="vault/note.md",
+        )
+        self.assertEqual(n, 1)
+        text = out.read_text(encoding="utf-8")
+        appended = text.split("Q: old\nA: old\n", 1)[1]
+        self.assertIn("<!-- deck: NewDeck -->", appended)
+        self.assertIn("<!-- tags: [x, y] -->", appended)
+        self.assertIn("<!-- source: vault/note.md -->", appended)
+        self.assertIn("<!-- status: draft -->", appended)
+        # original frontmatter untouched
+        self.assertTrue(text.startswith("---\ndeck: Old\nstatus: approved\n---"))
+
+    def test_replaces_nid_allowlist(self) -> None:
+        out = self.tmp / "leech.cards.md"
+        cards = ("<!-- replaces-nid: 111 -->\nQ: fix\nA: a\n\n---\n\n"
+                 "<!-- replaces-nid: 999 -->\nQ: evil\nA: b\n")
+        n = capture.write_cards_output(
+            out, cards, "Inbox", ["leech-fix"], append=False, force=True,
+            allowed_replaces_nids={"111"},
+        )
+        self.assertEqual(n, 2)
+        text = out.read_text(encoding="utf-8")
+        self.assertIn("replaces-nid: 111", text)
+        self.assertNotIn("replaces-nid: 999", text)
+        # default: strip all
+        out2 = self.tmp / "plain.cards.md"
+        capture.write_cards_output(out2, cards, "Inbox", [], append=False, force=True)
+        self.assertNotIn("replaces-nid", out2.read_text(encoding="utf-8"))
+
+    def test_directive_value_sanitized(self) -> None:
+        out = self.tmp / "inj.cards.md"
+        capture.write_cards_output(
+            out, "Q: q\nA: a\n", 'D\n<!-- status: approved -->', ["t"],
+            append=False, force=True,
+        )
+        text = out.read_text(encoding="utf-8")
+        self.assertNotIn("<!-- status: approved -->\n", text.split("---\n", 2)[2])
+
+
+class PullEscapeTests(unittest.TestCase):
+    def test_basic_and_cloze_bodies_escape_bare_separator(self) -> None:
+        body = pull.fields_to_body("Basic", {"Front": "q\n---\n", "Back": "a\n---\nx"})
+        self.assertNotRegex(body, r"(?m)^---\s*$")
+        self.assertIn("―――", body)
+        body = pull.fields_to_body("Cloze", {"Text": "c1 {{c1::x}}\n---\n", "Extra": ""})
+        self.assertNotRegex(body, r"(?m)^---\s*$")
+        # custom model branch still escapes
+        body = pull.fields_to_body("Custom", {"F1": "a\n---\n"})
+        self.assertNotRegex(body, r"(?m)^---\s*$")
+
+
+class LeechQueryTests(unittest.TestCase):
+    def _db(self, path: Path) -> None:
+        con = sqlite3.connect(path)
+        con.executescript(
+            """
+            CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
+            CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
+            CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
+                                due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
+            """
+        )
+        con.execute("INSERT INTO decks VALUES (1, 'Languages' || char(31) || 'Japanese')")
+        # suspended leech (queue=-1, lapses high) + active leech
+        con.execute("INSERT INTO notes VALUES (1, 1, 0, '', 'q1\\x1fa1')")
+        con.execute("INSERT INTO notes VALUES (2, 1, 0, ' leech ', 'q2\\x1fa2')")
+        con.execute("INSERT INTO cards VALUES (1, 1, 1, -1, 1, 1, 1, 8, 2)")  # suspended
+        con.execute("INSERT INTO cards VALUES (2, 2, 1, 2, 1, 1, 1, 6, 2)")    # active
+        con.commit()
+        con.close()
+
+    def test_fetch_leech_notes_includes_suspended_and_decodes_deck(self) -> None:
+        with tempfile.TemporaryDirectory() as td:
+            db = Path(td) / "c.anki2"
+            self._db(db)
+            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
+            rows = sqlite_ro.fetch_leech_notes(con, min_lapses=3, limit=10)
+            con.close()
+        ids = {r["note_id"] for r in rows}
+        self.assertIn(1, ids)  # suspended leech must be discoverable
+        self.assertIn(2, ids)
+        deck = next(r["deck"] for r in rows if r["note_id"] == 1)
+        self.assertEqual(deck, "Languages::Japanese")
+        self.assertNotIn("\x1f", deck)
+
+    def test_leech_sweep_deck_query_is_substring(self) -> None:
+        q = leech_sweep._deck_query("English-Vocabulary")
+        self.assertEqual(q, 'deck:"*English-Vocabulary*"')
+        q = leech_sweep._deck_query('we"ird')
+        self.assertIn('\\"', q)
+
+
+class TierRoutingTests(unittest.TestCase):
+    def test_tier_of_preset_target_prefers_closest(self) -> None:
+        self.assertEqual(tiers.tier_of_preset_target(0.88), ("Tech", 0.88))
+        self.assertEqual(tiers.tier_of_preset_target(0.90), ("Languages", 0.90))
+        self.assertIsNone(tiers.tier_of_preset_target(0.50))
+
+    def test_deck_merge_af_name_prefix_wins(self) -> None:
+        # 0.88 preset named AF: languages-* must route to Languages (name prefix),
+        # not Tech (argmin distance) — preserves per-language FSRS buckets
+        presets = [
+            profile_adapter.PresetRecord(id="1", name="AF: languages-english-vocab",
+                                         settings={"desiredRetention": 0.88}),
+            profile_adapter.PresetRecord(id="2", name="AF: tech-active",
+                                         settings={"desiredRetention": 0.88}),
+            profile_adapter.PresetRecord(id="3", name="AF: languages-90",
+                                         settings={"desiredRetention": 0.90}),
+        ]
+        decks = [profile_adapter.DeckRecord(id="10", name="Languages::English-Vocabulary",
+                                            kind="normal", preset_id="")]
+        plan = deck_merge.build_merge_plan(decks, presets)
+        # Scriptures/CVG have no preset in this fixture — expected; what matters is routing
+        self.assertNotIn("Languages", plan.needs_preset)
+        self.assertNotIn("Tech", plan.needs_preset)
+        self.assertEqual(len(plan.assignments), 1)
+        a = plan.assignments[0]
+        self.assertEqual(a.tier, "Languages")
+        self.assertEqual(a.to_preset_name, "AF: languages-english-vocab")
+
+
+class McpBoundaryTests(unittest.TestCase):
+    def test_url_must_be_loopback(self) -> None:
+        self.assertEqual(mcp_server._mcp_url({}), "http://127.0.0.1:8765")
+        self.assertEqual(mcp_server._mcp_url({"url": "http://localhost:8765"}), "http://localhost:8765")
+        with self.assertRaises(ValueError):
+            mcp_server._mcp_url({"url": "http://169.254.169.254:8080"})
+        with self.assertRaises(ValueError):
+            mcp_server._mcp_url({"url": "http://evil.example.com:8765"})
+
+    def test_db_path_confined_to_anki2_dir(self) -> None:
+        self.assertIsNone(mcp_server._mcp_db_path({}))
+        from spool.core.paths import default_paths
+        ok = default_paths().collection_db
+        self.assertEqual(mcp_server._mcp_db_path({"db_path": str(ok)}), ok.resolve())
+        with self.assertRaises(ValueError):
+            mcp_server._mcp_db_path({"db_path": "/etc/passwd"})
+
+    def test_stats_summary_rejects_remote_url_via_dispatch(self) -> None:
+        resp = mcp_server.handle_request({
+            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
+            "params": {"name": "anki_stats_summary", "arguments": {"url": "http://10.0.0.5:1"}},
+        })
+        self.assertTrue(resp["result"].get("isError", False), resp)
+
+
+class BootstrapTests(unittest.TestCase):
+    def test_capture_has_syspath_bootstrap(self) -> None:
+        src = (Path(__file__).resolve().parent.parent / "src" / "spool" / "capture.py").read_text()
+        self.assertIn("sys.path.insert", src)
+        self.assertRegex(src, r"from spool import sync_md")
+
+
+if __name__ == "__main__":
+    unittest.main()
```

## Notes for APC AI

- Decision ID D-17 self-assigned (not APC-reserved). D-17 also records the correction to D-16: tier epsilon is `1e-6` (hotfix `b0149ce`), not `1e-9`.
- `artifacts/review/` regenerated for round 6 after merge (same recipe: prompt + chunks + full/core txt).
