# FUT-003 — Phase 4d: bar nudges (FUT-010) + leech sweep (FUT-003)

- **Agent:** vibe (Mistral Vibe) — branch `task/FUT-003`, worktree `/home/lukexodus/projects/spool-FUT-003` (**stacked chain — merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003**)
- **Commits:** `4325e3f` (implementation), `44a5d6a` (patch file)
- **Patch:** `patch/FUT-003-vibe-phase4d-nudges-sweep.patch`
- **Decision:** `[D-07]` — **includes one out-of-repo change** (live Omarchy widget), flagged per AGENTS.md

## Executive Summary

Phase 4d done. **(FUT-010)** New `spool-nudge` CLI emits compact widget JSON (`due`, `leeches`, `retention_alerts` — decks ≥50 reviews running >5pts below their tier target) via `spool.core`, and the Omarchy `local.anki` bar widget now polls it (with `anki-due --json` fallback) and shows a `⚠n` badge when leech hotspots or retention alerts exist. The widget is now version-controlled in-repo at `omarchy/local.anki/BarWidget.qml` and deployed to `~/.config/omarchy/plugins/local.anki/BarWidget.qml` (identical, diff-verified). **(FUT-003)** New `spool-leech-sweep`: deck-filtered hotspot report (live + SQLite-RO), `--doctor` redraft pipeline with `--vault-context`, and `--suspend-new` for unseen cards — report-first, suspension only with `--apply` + live Anki (dry-run default). Live run against the real collection: `spool-nudge` → due 6,262, 5 leech hotspots; `spool-leech-sweep --deck English-Vocabulary` → 20 hotspots (Specious, Brash, Tawdry… matching `spool-stats`).

## Implementation Details

- `src/spool/nudge.py`: `build_nudge(gateway, days=30)` → `{source, due, running, leeches[≤5], retention_alerts[≤10], window_days}`; reuses `stats.compute_deck_retention`; CLI `--json` (default when piped), human mode otherwise.
- `src/spool/leech_sweep.py`: `fetch_hotspots` (live `findCards deck:"X" (tag:leech OR prop:lapses>=N)` batched `cardsInfo`, or SQLite fallback with normalized `nid/deck/lapses/content`), `count_unseen_new`, `suspend_unseen_new` (batched `suspend`, dry-run unless applied), `run_doctor` (build_prompt + vault snippets + `capture.generate_cards_markdown` + inbox-style out file with `leech-fix` tag).
- `omarchy/local.anki/BarWidget.qml`: `Process` command → `sh -c "command -v spool-nudge … && spool-nudge --json || anki-due --json"`; parses `leeches`/`retention_alerts`; ⚠ badge `Text` visible when non-empty; click still opens Anki. Deployed copy verified identical via `diff`.
- Wiring: entrypoints (`spool-nudge`/`spool-leech-sweep` + `anki-*`), hub actions 23–24, install-bin, apc-bundle (incl. widget), README, USER-GUIDE, status.md, `[D-07]`.

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 49 tests … OK** (6 new in `tests/test_phase4d.py`: nudge JSON on fixture DB with a 0%-retention deck producing an alert; sweep deck filter; suspend dry-run vs apply against mock v6 (asserts `suspend` called with [3,4,5] only on apply); `--doctor --backend none` end-to-end writing the fixes file).
- Live read-only: `python3 -m spool.nudge --json` → `due 6262, leeches 5, alerts []` (30d window: no deck with ≥50 reviews below margin — alerts appear with `--days 90`); `python3 -m spool.leech_sweep --deck English-Vocabulary --json` → 20 hotspots, `source: sqlite-ro`.
- Widget: `diff` repo copy vs live `~/.config/omarchy/plugins/local.anki/BarWidget.qml` → identical. QML not executed (no Quickshell runtime in sandbox) — the JSON contract it consumes is unit-tested via `nudge.main --json`.
- Full suite green after wiring: 49/49 OK; `apc-bundle.sh --list` OK; `install-bin.sh` syntax OK.

## Items for APC AI attention

1. Merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003. `[D-07]` not APC-reserved.
2. **Out-of-repo change**: `~/.config/omarchy/plugins/local.anki/BarWidget.qml` was modified (widget now polls `spool-nudge`). Revert = restore old `command: ["anki-due", "--json"]` line.
3. After merge + `install-bin.sh`, the bar needs `spool-nudge` on PATH to show the ⚠ badge; until then it silently falls back to `anki-due --json` (old behavior).
4. FUT-003 operational follow-up (manual, reversible): `anki-leech-sweep --deck Languages::English-Vocabulary --doctor --vault-context` to redraft the 20 hottest leeches; `--suspend-new --apply` only if you want the ~3,082 unseen new cards suspended.
5. Remaining backlog: 4e — FUT-011 review TUI, FUT-001 loom hooks, FUT-002 image occlusion, FUT-013 yomitan, FUT-004 polyglot audio.

## Git Diff (verbatim `git diff d1237c4..4325e3f`, index lines included)

```diff
diff --git a/README.md b/README.md
index b7fee51..1b8fa65 100644
--- a/README.md
+++ b/README.md
@@ -224,6 +224,8 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-pull` (`spool-pull`) | [pull.py](file:///home/lukexodus/projects/spool/src/spool/pull.py) | Two-way sync: pull Anki-side edits (AnkiDroid/Yomitan) back into `.cards.md`; classifies in_sync / anki_changed / md_changed / conflict; `--new` imports Anki-only notes as drafts; check-only by default, `--apply` writes |
 | `anki-deck-merge` (`spool-deck-merge`) | [deck_merge.py](file:///home/lukexodus/projects/spool/src/spool/deck_merge.py) | Consolidate decks onto the 4 FSRS tier presets (bucket-aware), prune legacy presets; dry-run plan by default, `--apply` needs live Anki |
 | `anki-lint` (`spool-lint`) | [lint.py](file:///home/lukexodus/projects/spool/src/spool/lint.py) | Card quality linter (8 LEARNING-CONSTITUTION rules); `--json`, exit 1 on errors; also the `card-quality` check in `anki-doctor` |
+| `anki-nudge` (`spool-nudge`) | [nudge.py](file:///home/lukexodus/projects/spool/src/spool/nudge.py) | Compact due + leech hotspots + retention-alert JSON for the Omarchy bar widget (FUT-010); repo copy of the widget: `omarchy/local.anki/BarWidget.qml` |
+| `anki-leech-sweep` (`spool-leech-sweep`) | [leech_sweep.py](file:///home/lukexodus/projects/spool/src/spool/leech_sweep.py) | FUT-003: deck-filtered leech hotspot report, `--doctor` redraft (with `--vault-context`), `--suspend-new --apply` for unseen cards |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 54ab540..e6f1a05 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -28,6 +28,7 @@
 │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
 │   │   ├── FUT-006-vibe-stats-doctor-core.md
 │   │   ├── FUT-007-vibe-pull-deck-merge.md
+│   │   ├── FUT-014-vibe-phase4c-drafting-friction.md
 │   │   ├── PROF-001-gemini-study-profiles.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
@@ -43,10 +44,14 @@
 │   └── ROADMAP-AND-IDEAS.md
 ├── hypr
 │   └── anki-binds.lua
+├── omarchy
+│   └── local.anki
+│       └── BarWidget.qml
 ├── patch
 │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
 │   ├── FUT-006-vibe-stats-doctor-core.patch
 │   ├── FUT-007-vibe-pull-deck-merge.patch
+│   ├── FUT-014-vibe-phase4c-drafting-friction.patch
 │   ├── PROF-001-gemini-study-profiles.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
@@ -76,9 +81,11 @@
 │       ├── hub.py
 │       ├── __init__.py
 │       ├── leech_doctor.py
+│       ├── leech_sweep.py
 │       ├── lint.py
 │       ├── loom_batch.py
 │       ├── mcp_server.py
+│       ├── nudge.py
 │       ├── profile_adapter.py
 │       ├── profile_compiler.py
 │       ├── profiles.py
@@ -92,6 +99,7 @@
 ├── tests
 │   ├── test_anki_toolkit.py
 │   ├── test_phase4c.py
+│   ├── test_phase4d.py
 │   ├── test_profiles.py
 │   ├── test_pull_deck_merge.py
 │   ├── test_stats_doctor.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index e7bb1cc..d3eaed1 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -61,3 +61,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Drafting friction was a named pain point; giving agents gated write access (draft-only) plus telemetry (stats/doctor/leech) removes manual steps without weakening the approval airlock. Linter-as-advisory avoids blocking existing workflows on legacy content (2,291 long-answer warns exist in the current corpus) while still flagging hard errors (694).
 - **Affects:** `src/spool/mcp_server.py`, `src/spool/leech_doctor.py`, `src/spool/lint.py` (new), `src/spool/doctor.py` (card-quality check), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4c.py`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-06 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-07]** Phase 4d: bar widget consumes `spool-nudge --json`; leech sweep is report-first with explicit `--apply`.
+- **Date / Session:** 2026-11-29 (task FUT-003)
+- **Decision:** (1) FUT-010: new `spool-nudge` CLI emits compact widget JSON `{due, running, source, leeches[], retention_alerts[]}` (due via live/SQLite, leeches = lapses≥3 hotspots, retention alerts = decks with ≥50 reviews in the window running >5pts below their `core/tiers.py` target). The Omarchy `local.anki` widget now polls `spool-nudge --json` via a `sh -c` fallback chain (`spool-nudge` → `anki-due --json`) and renders a `⚠n` badge next to the due count when leeches/alerts exist. The widget source is version-controlled in-repo at `omarchy/local.anki/BarWidget.qml` (mirroring `hypr/anki-binds.lua`) and deployed to `~/.config/omarchy/plugins/local.anki/`. (2) FUT-003: `spool-leech-sweep` is report-first — default prints deck-filtered hotspots + unseen-new count; `--doctor` runs the leech-doctor redraft pipeline (optional `--vault-context`); `--suspend-new` only reports unless `--apply` is passed and Anki is live (suspension is reversible via Anki browse).
+- **Reasoning:** The bar is a read-only surface, so it must never block or crash when Anki is closed — hence the fallback chain and `source` field. Suspension of ~4,400 unseen cards is a reversible but user-visible Anki mutation, so it stays behind an explicit `--apply` + live-Anki requirement.
+- **Affects:** `src/spool/nudge.py`, `src/spool/leech_sweep.py` (new), `omarchy/local.anki/BarWidget.qml` (new repo copy) + live `~/.config/omarchy/plugins/local.anki/BarWidget.qml`, `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4d.py`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-07 was not APC-reserved; renumber at merge if needed. NOTE: this task modified a file OUTSIDE the repo (`~/.config/omarchy/plugins/local.anki/BarWidget.qml`) — the only out-of-repo change in the stack; flagged per AGENTS.md worktree rules.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 7c56acb..21fc9c3 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -55,7 +55,7 @@ Quick start in one command: **`anki-hub`** — a single fzf palette listing all
 | 3. Sync | `anki-sync-md` | Push approved cards; hash-skip unchanged; Obsidian backlinks; Kokoro TTS audio; `--dry-run` to preview |
 | 4. Pull | `anki-pull --apply --on-conflict skip` | Bring mobile/Anki edits back into `.cards.md`; `--new` imports AnkiDroid/Yomitan captures as drafts (see [Two-Way Sync Guide](TWO-WAY-SYNC-GUIDE.md)) |
 | 5. Check | `anki-stats` | Per-deck true retention vs tier target, 7-day workload forecast, leech hotspots (see [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md)) |
-| 6. Repair | `anki-leech-doctor` | Diagnoses leeches (design bug, not learner bug) and drafts replacements |
+| 6. Repair | `anki-leech-doctor --vault-context` / `anki-leech-sweep --deck … --doctor` | Diagnoses leeches (design bug, not learner bug) with your vault notes as context, and drafts replacements |
 
 Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift), `anki-deck-merge` (tier consolidation plan), `anki-bridge` (cross-domain synthesis cards), `anki-shadow` (speaking drills).
 
@@ -75,6 +75,8 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-deck-merge` | consolidate decks onto 4 FSRS tier presets | Anki (--apply) |
 | `spool-leech-doctor` | diagnose + redraft leeches (`--vault-context` injects your vault notes into the diagnosis prompt, FUT-005) | md (drafts) |
 | `spool-lint` | card quality linter — 8 LEARNING-CONSTITUTION rules (L1–L8) over `.cards.md`; `--json`, exit 1 on errors (FUT-008) | read-only |
+| `spool-nudge` | compact `due + leeches + retention_alerts` JSON consumed by the Omarchy bar widget (FUT-010) | read-only |
+| `spool-leech-sweep` | deck-filtered leech hotspot report; `--doctor` redrafts; `--suspend-new --apply` suspends unseen cards (FUT-003) | Anki only with `--apply` |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index dc3d49b..32663e1 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -60,6 +60,8 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-014 | MCP write/read tools on `anki-mcp` (`src/spool/mcp_server.py`) | `done` | +8 tools (list/approve/delete drafts, capture_text, leech_report, stats_summary, doctor_report); drafts stay `status: draft` (human gate); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
 | FUT-005 | Vault context injection in `anki-leech-doctor` (`--vault-context`) | `done` | ripgreps vaults for each leech's key terms, injects personal-note snippets into the Loom prompt; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
 | FUT-008 | Card quality linter `spool-lint` (`src/spool/lint.py`) + doctor `card-quality` check | `done` | 8 constitution-grounded rules (L1–L8); `--json`, exit 1 on errors; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
+| FUT-003 | Leech sweep tooling `spool-leech-sweep` (`src/spool/leech_sweep.py`) | `done` | Deck-filtered hotspot report (live+SQLite), `--doctor` redraft with `--vault-context`, `--suspend-new --apply` (dry-run default); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
+| FUT-010 | Bar nudges via `spool-nudge` + Omarchy widget | `done` | `spool-nudge --json` = due + leech hotspots + retention alerts; widget `omarchy/local.anki/BarWidget.qml` (deployed to `~/.config/omarchy/plugins/local.anki/`) shows ⚠ badge, falls back to `anki-due --json`; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
@@ -67,9 +69,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | :--- | :--- |
 | FUT-001 | Loom direct integration (auto `loom-batch` after `loom weave` / vault export) |
 | FUT-002 | Native Image Occlusion pipeline from tapestry/screenshots/OCR |
-| FUT-003 | English vocabulary leech sweep (target via `spool-stats` hotspots + `spool-lint`) |
 | FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS |
-| FUT-010 | Bar nudges: predicted-lapse warnings (feeds from `spool-stats --json`) |
 | FUT-011 | `spool-review` desktop review TUI |
 | FUT-013 | `spool-yomitan` browser mining into `.cards.md` drafts |
 
diff --git a/omarchy/local.anki/BarWidget.qml b/omarchy/local.anki/BarWidget.qml
new file mode 100644
index 0000000..c10e355
--- /dev/null
+++ b/omarchy/local.anki/BarWidget.qml
@@ -0,0 +1,101 @@
+import QtQuick
+import Quickshell
+import Quickshell.Io
+import qs.Commons
+import qs.Ui
+
+BarWidget {
+  id: root
+  moduleName: "local.anki"
+
+  property int dueCount: 0
+  property int leechCount: 0
+  property var leechPreviews: []
+  property var retentionAlerts: []
+  property bool ankiRunning: false
+  readonly property color fg: bar ? bar.foreground : Color.foreground
+
+  Commons.Translations {
+    id: strings
+    directory: Qt.resolvedUrl("i18n")
+  }
+
+  function refresh() {
+    if (!dueProc.running) dueProc.running = true
+  }
+
+  implicitWidth: row.implicitWidth + 10
+  implicitHeight: Style.bar.statusSlot
+
+  // FUT-010: spool-nudge --json (due + leech hotspots + retention alerts),
+  // falling back to plain anki-due --json when the new tool is not installed yet.
+  Process {
+    id: dueProc
+    command: ["sh", "-c", "command -v spool-nudge >/dev/null 2>&1 && spool-nudge --json || anki-due --json"]
+    stdout: StdioCollector {
+      onStreamFinished: {
+        try {
+          var raw = text ? text.trim() : ""
+          if (raw.length > 0 && raw.length < 8192) {
+            var data = JSON.parse(raw)
+            var parsedDue = parseInt(data.due, 10)
+            if (!isNaN(parsedDue) && parsedDue >= 0 && parsedDue <= 999999) {
+              root.dueCount = parsedDue
+            }
+            root.ankiRunning = Boolean(data.running)
+            var leeches = data.leeches || []
+            root.leechCount = leeches.length
+            root.leechPreviews = leeches.slice(0, 5).map(function (l) {
+              return "⚠ " + (l.deck || "?") + " lapses=" + l.lapses + " — " + (l.preview || "").slice(0, 60)
+            })
+            root.retentionAlerts = (data.retention_alerts || []).slice(0, 5).map(function (a) {
+              return "⚠ " + a.deck + ": " + Math.round(a.retention * 100) + "% vs target " + Math.round(a.target * 100) + "%"
+            })
+          }
+        } catch (e) {}
+      }
+    }
+  }
+
+  Timer {
+    interval: 300000
+    running: true
+    repeat: true
+    triggeredOnStart: true
+    onTriggered: root.refresh()
+  }
+
+  Row {
+    id: row
+    anchors.centerIn: parent
+    spacing: 4
+
+    Text {
+      anchors.verticalCenter: parent.verticalCenter
+      textFormat: Text.PlainText
+      text: root.dueCount > 0 ? ("󰘸 " + Commons.I18n.formatNumber(root.dueCount)) : "󰘸 0"
+      color: root.dueCount > 0 ? root.fg : Qt.darker(root.fg, 1.45)
+      font.family: root.bar ? root.bar.fontFamily : Style.font.family
+      font.pixelSize: Style.font.size.sm
+    }
+
+    // FUT-010 nudge badge: predicted-lapse / leech hotspots from spool-nudge
+    Text {
+      anchors.verticalCenter: parent.verticalCenter
+      visible: root.leechCount > 0 || root.retentionAlerts.length > 0
+      textFormat: Text.PlainText
+      text: "⚠" + (root.leechCount + root.retentionAlerts.length)
+      color: Color.mError || Qt.darker(root.fg, 1.2)
+      font.family: root.bar ? root.bar.fontFamily : Style.font.family
+      font.pixelSize: Style.font.size.sm
+    }
+  }
+
+  MouseArea {
+    anchors.fill: parent
+    cursorShape: Qt.PointingHandCursor
+    onClicked: {
+      if (root.bar) root.bar.run("anki")
+    }
+  }
+}
diff --git a/pyproject.toml b/pyproject.toml
index 4f0ef71..d998157 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -28,6 +28,8 @@ spool-doctor = "spool.doctor:main"
 spool-pull = "spool.pull:main"
 spool-deck-merge = "spool.deck_merge:main"
 spool-lint = "spool.lint:main"
+spool-nudge = "spool.nudge:main"
+spool-leech-sweep = "spool.leech_sweep:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
@@ -46,6 +48,8 @@ anki-doctor = "spool.doctor:main"
 anki-pull = "spool.pull:main"
 anki-deck-merge = "spool.deck_merge:main"
 anki-lint = "spool.lint:main"
+anki-nudge = "spool.nudge:main"
+anki-leech-sweep = "spool.leech_sweep:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/spool"]
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 6442722..b9ecafc 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -44,6 +44,9 @@ PROFILE_DEV=(
   src/spool/pull.py
   src/spool/deck_merge.py
   src/spool/lint.py
+  src/spool/nudge.py
+  src/spool/leech_sweep.py
+  omarchy/local.anki/BarWidget.qml
   src/spool/leech_doctor.py
   src/spool/mcp_server.py
   docs/specs/phase4-core-architecture.md
@@ -55,6 +58,7 @@ PROFILE_DEV=(
   tests/test_stats_doctor.py
   tests/test_pull_deck_merge.py
   tests/test_phase4c.py
+  tests/test_phase4d.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
index 338991f..cc13f12 100755
--- a/scripts/install-bin.sh
+++ b/scripts/install-bin.sh
@@ -27,6 +27,8 @@ ENTRIES=(
   "pull.py:anki-pull spool-pull"
   "deck_merge.py:anki-deck-merge spool-deck-merge"
   "lint.py:anki-lint spool-lint"
+  "nudge.py:anki-nudge spool-nudge"
+  "leech_sweep.py:anki-leech-sweep spool-leech-sweep"
 )
 
 SRC_DIR="$(pwd)/src/spool"
diff --git a/src/spool/hub.py b/src/spool/hub.py
index 0953cc3..c57a046 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -34,6 +34,8 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("20. Deck Merge Plan (4 FSRS tiers, dry-run)", ["anki-deck-merge"]),
     ("21. Card Quality Lint (LEARNING-CONSTITUTION rules)", ["anki-lint"]),
     ("22. Leech Doctor + Vault Context (FUT-005)", ["anki-leech-doctor", "--vault-context"]),
+    ("23. Leech Sweep Report (deck-filtered hotspots)", ["anki-leech-sweep"]),
+    ("24. Bar Nudge JSON (due + leeches + retention alerts)", ["anki-nudge", "--json"]),
 ]
 
 
diff --git a/src/spool/leech_sweep.py b/src/spool/leech_sweep.py
new file mode 100644
index 0000000..e5e93c1
--- /dev/null
+++ b/src/spool/leech_sweep.py
@@ -0,0 +1,195 @@
+#!/usr/bin/env python3
+"""
+leech_sweep.py - `spool-leech-sweep` (FUT-003): targeted leech sweep.
+
+Default = report mode (read-only): hotspots (tag:leech / lapses >= N) filtered
+by deck, plus the count of unseen `new` cards in that deck. `--doctor` runs the
+leech-doctor redraft pipeline (with --vault-context) over the hotspots.
+`--suspend-new --apply` suspends unseen new cards in the deck (live Anki only,
+dry-run without --apply) — reversible via Anki's browse/unsuspend.
+"""
+
+from __future__ import annotations
+
+import argparse
+import sys
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from . import leech_doctor
+from .core import output
+from .core.anki_gateway import AnkiGateway
+from .core.paths import default_paths
+
+
+def _deck_query(deck_filter: str, extra: str = "") -> str:
+    q = f'deck:"{deck_filter}"' if deck_filter else ""
+    if extra:
+        q = f"{q} {extra}".strip()
+    return q or "*"
+
+
+def fetch_hotspots(gateway: AnkiGateway, deck_filter: str, min_lapses: int, limit: int) -> List[Dict[str, Any]]:
+    """Leech hotspots (optionally deck-filtered). Live AnkiConnect first, SQLite fallback."""
+    if gateway.live_available():
+        q = _deck_query(deck_filter, f"(tag:leech OR prop:lapses>={min_lapses})")
+        cids = gateway.invoke("findCards", query=q) or []
+        out: List[Dict[str, Any]] = []
+        seen: set[int] = set()
+        for chunk in [cids[i:i + 200] for i in range(0, len(cids), 200)]:
+            for c in gateway.invoke("cardsInfo", cards=chunk) or []:
+                nid = int(c.get("note") or 0)
+                if not nid or nid in seen:
+                    continue
+                seen.add(nid)
+                fields = c.get("fields") or {}
+                joined = " | ".join(
+                    f"{k}: {leech_doctor.strip_html_simple(v.get('value', ''))}"
+                    for k, v in fields.items()
+                )
+                out.append({
+                    "nid": str(nid), "deck": str(c.get("deckName") or ""),
+                    "lapses": str(c.get("lapses") or 0), "content": joined[:500],
+                })
+                if len(out) >= limit:
+                    return out
+        return out
+    # sqlite fallback
+    notes = gateway.leech_notes(min_lapses=min_lapses, limit=1000)
+    decks = {d.id: d.name for d in gateway.decks()}
+    deck_of_note: Dict[int, str] = {}
+    for c in gateway.cards():
+        deck_of_note.setdefault(c.nid, decks.get(c.did, ""))
+    out = []
+    for n in notes:
+        deck = deck_of_note.get(n["note_id"], n["deck"])
+        if deck_filter and deck_filter.lower() not in deck.lower():
+            continue
+        out.append({
+            "nid": str(n["note_id"]), "deck": deck,
+            "lapses": str(n["lapses"]), "content": n["preview"],
+        })
+        if len(out) >= limit:
+            break
+    return out
+
+
+def count_unseen_new(gateway: AnkiGateway, deck_filter: str) -> int:
+    if gateway.live_available():
+        cids = gateway.invoke("findCards", query=_deck_query(deck_filter, "is:new")) or []
+        return len(cids)
+    cards = gateway.cards()
+    decks = {d.id: d.name for d in gateway.decks()}
+    n = 0
+    for c in cards:
+        if c.queue != 0:
+            continue
+        deck = decks.get(c.did, "")
+        if deck_filter and deck_filter.lower() not in deck.lower():
+            continue
+        n += 1
+    return n
+
+
+def suspend_unseen_new(gateway: AnkiGateway, deck_filter: str, dry_run: bool) -> Dict[str, Any]:
+    if not gateway.live_available():
+        return {"suspended": 0, "error": "requires live AnkiConnect (open Anki)"}
+    cids = gateway.invoke("findCards", query=_deck_query(deck_filter, "is:new")) or []
+    if dry_run or not cids:
+        return {"suspended": 0, "would_suspend": len(cids), "dry_run": dry_run}
+    for chunk in [cids[i:i + 500] for i in range(0, len(cids), 500)]:
+        gateway.invoke("suspend", cards=chunk)
+    return {"suspended": len(cids), "dry_run": False}
+
+
+def run_doctor(gateway: AnkiGateway, hotspots: List[Dict[str, Any]], out: Path,
+               backend: str, vault_context: bool, vaults_root: Optional[Path]) -> Dict[str, Any]:
+    from . import capture as anki_capture
+    vc: Optional[Dict[str, List[str]]] = None
+    if vault_context:
+        root = vaults_root or default_paths().vaults_root
+        vc = {}
+        for h in hotspots:
+            snips = leech_doctor.search_vaults(leech_doctor.extract_keywords(h["content"]), root)
+            if snips:
+                vc[h["nid"]] = snips
+    prompt = leech_doctor.build_prompt(hotspots, "sweep", vault_context=vc)
+    formatted = "\n".join(
+        f"- [nid={h['nid']} | deck={h['deck']} | lapses={h['lapses']}] {h['content']}" for h in hotspots
+    )
+    cards_md, used_backend = anki_capture.generate_cards_markdown(
+        source_text=formatted, domain="auto", backend=backend, is_document=True, custom_prompt=prompt,
+    )
+    count = anki_capture.write_cards_output(
+        out_path=out, cards_md=cards_md, deck="Inbox", tags=["leech-fix"], append=True, force=False,
+    )
+    return {"drafted": count, "out": str(out), "backend": used_backend}
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-leech-sweep",
+        description="FUT-003: targeted leech sweep — report hotspots, redraft via leech-doctor, optionally suspend unseen new cards.",
+    )
+    p.add_argument("--deck", default="", help="deck substring filter (e.g. 'Languages::English-Vocabulary')")
+    p.add_argument("--min-lapses", type=int, default=4)
+    p.add_argument("--limit", type=int, default=20)
+    p.add_argument("--json", action="store_true")
+    p.add_argument("--doctor", action="store_true", help="redraft hotspots via leech-doctor pipeline")
+    p.add_argument("--vault-context", action="store_true", help="with --doctor: inject vault snippets")
+    p.add_argument("--backend", default="auto", help="LLM backend for --doctor (default auto)")
+    p.add_argument("--out", default=None, help="output .cards.md for --doctor (default: Flashcards/anki-leech-fixes.cards.md)")
+    p.add_argument("--suspend-new", action="store_true", help="suspend unseen new cards in the deck (needs --apply, live Anki)")
+    p.add_argument("--apply", action="store_true", help="perform the suspension (default: dry-run)")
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
+    hotspots = fetch_hotspots(gateway, args.deck, args.min_lapses, args.limit)
+    unseen_new = count_unseen_new(gateway, args.deck) if args.suspend_new or args.deck else 0
+
+    result: Dict[str, Any] = {"source": gateway.channel, "deck": args.deck or "*"}
+    suspend_result = None
+    if args.suspend_new:
+        suspend_result = suspend_unseen_new(gateway, args.deck, dry_run=not args.apply)
+    if args.doctor and hotspots:
+        out = Path(args.out).expanduser() if args.out else paths.flashcards_root / "anki-leech-fixes.cards.md"
+        result["doctor"] = run_doctor(
+            gateway, hotspots, out, args.backend, args.vault_context, None,
+        )
+
+    result.update({
+        "hotspots": hotspots,
+        "hotspot_count": len(hotspots),
+        "unseen_new": unseen_new if args.suspend_new else None,
+        "suspend": suspend_result,
+    })
+
+    if args.json:
+        output.print_json(result)
+    else:
+        print(f"== Leech Sweep ==  source: {result['source']}  deck: {result['deck']}")
+        print(f"hotspots: {len(hotspots)}   unseen new (if requested): {result['unseen_new']}")
+        for h in hotspots[: max(1, args.limit)]:
+            print(f"  ⚠ nid={h['nid']} lapses={h['lapses']} [{h['deck']}] {h['content'][:80]}")
+        if suspend_result:
+            if suspend_result.get("would_suspend"):
+                print(f"would suspend {suspend_result['would_suspend']} unseen new cards (dry-run; use --apply)")
+            else:
+                print(f"suspended {suspend_result.get('suspended', 0)} cards")
+        if "doctor" in result:
+            d = result["doctor"]
+            print(f"doctor: drafted {d['drafted']} replacement(s) via {d['backend']} -> {d['out']}")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/nudge.py b/src/spool/nudge.py
new file mode 100644
index 0000000..bdf5e07
--- /dev/null
+++ b/src/spool/nudge.py
@@ -0,0 +1,112 @@
+#!/usr/bin/env python3
+"""
+nudge.py - `spool-nudge` (FUT-010): compact JSON for the Omarchy bar widget.
+
+Extends the old `anki-due --json` payload with predicted-lapse warnings
+(leech hotspots) and retention alerts (decks running below their FSRS tier
+target), all computed read-only via spool.core. The bar widget polls this
+instead of plain `anki-due --json`.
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
+from . import stats
+from .core import output
+from .core.anki_gateway import AnkiGateway
+from .core.paths import default_paths
+
+#: a deck is "alerting" when its retention is this far below target
+ALERT_MARGIN = 0.05
+MIN_REVIEWS_FOR_ALERT = 50
+
+
+def build_nudge(
+    gateway: AnkiGateway,
+    days: int = 30,
+    leech_min_lapses: int = 3,
+    leech_limit: int = 5,
+    alert_margin: float = ALERT_MARGIN,
+    min_reviews: int = MIN_REVIEWS_FOR_ALERT,
+) -> Dict[str, Any]:
+    channel = gateway.channel
+    due = gateway.due_summary()
+    out: Dict[str, Any] = {
+        "source": channel,
+        "generated_at": int(time.time()),
+        "due": due.get("total_due", 0),
+        "running": channel == "ankiconnect",
+        "leeches": [],
+        "retention_alerts": [],
+    }
+    if channel == "none":
+        return out
+
+    out["leeches"] = gateway.leech_notes(min_lapses=leech_min_lapses, limit=leech_limit)
+
+    revlog = gateway.revlog(days=days)
+    cards = gateway.cards()
+    decks = gateway.decks()
+    due_counts = gateway.due_counts()
+    rows = stats.compute_deck_retention(revlog, cards, decks, due_counts)
+    alerts: List[Dict[str, Any]] = []
+    for d in rows:
+        if d.target_retention is None or d.reviews < min_reviews:
+            continue
+        if d.retention < d.target_retention - alert_margin:
+            alerts.append({
+                "deck": d.deck, "tier": d.tier,
+                "retention": round(d.retention, 4),
+                "target": d.target_retention,
+                "reviews": d.reviews,
+            })
+    alerts.sort(key=lambda a: (a["retention"] - a["target"]))
+    out["retention_alerts"] = alerts[:10]
+    out["window_days"] = days
+    return out
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-nudge",
+        description="Compact due + leech + retention-alert JSON for the Omarchy bar widget (FUT-010).",
+    )
+    p.add_argument("--days", type=int, default=30, help="revlog window for retention alerts (default 30)")
+    p.add_argument("--leech-limit", type=int, default=5)
+    p.add_argument("--json", action="store_true", help="emit JSON (default when stdout is not a tty)")
+    p.add_argument("--db", default=None, help="override collection.anki2 path")
+    p.add_argument("--url", default=None, help="override AnkiConnect base URL")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    paths = default_paths()
+    gateway = AnkiGateway(
+        paths=paths,
+        base_url=args.url or "http://127.0.0.1:8765",
+        db_path=Path(args.db).expanduser() if args.db else None,
+    )
+    nudge = build_nudge(gateway, days=max(1, args.days), leech_limit=max(1, args.leech_limit))
+    if args.json or not sys.stdout.isatty():
+        output.print_json(nudge)
+    else:
+        print(f"due: {nudge['due']}  source: {nudge['source']}")
+        if nudge["leeches"]:
+            print(f"leeches ({len(nudge['leeches'])}):")
+            for l in nudge["leeches"]:
+                print(f"  ⚠ {l['deck']} lapses={l['lapses']} — {l['preview'][:60]}")
+        if nudge["retention_alerts"]:
+            print("retention alerts:")
+            for a in nudge["retention_alerts"]:
+                print(f"  ⚠ {a['deck']}: {a['retention']:.0%} vs target {a['target']:.0%} ({a['reviews']} reviews)")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/tests/test_phase4d.py b/tests/test_phase4d.py
new file mode 100644
index 0000000..a89d54e
--- /dev/null
+++ b/tests/test_phase4d.py
@@ -0,0 +1,200 @@
+#!/usr/bin/env python3
+"""Offline unittest suite for Phase 4d: spool-nudge (FUT-010) + spool-leech-sweep (FUT-003).
+Hermetic: fixture SQLite DB + mock AnkiConnect v6 server."""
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
+from contextlib import redirect_stdout
+from http.server import BaseHTTPRequestHandler, HTTPServer
+from pathlib import Path
+from typing import Any, Dict, List
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+from spool import leech_sweep, nudge
+
+
+def build_db(path: Path) -> None:
+    now = int(time.time())
+    crt = now - 60 * 86400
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
+    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::English-Vocabulary')")
+    con.execute("INSERT INTO decks (id, name) VALUES (2, 'Tech::OS')")
+    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
+    con.execute("INSERT INTO notes VALUES (101, 1, ?, ' leech ', 'Specious\\x1fplausible but wrong')", (now - 50,))
+    con.execute("INSERT INTO notes VALUES (102, 1, ?, '', 'ASLR\\x1frandomizes layout')", (now - 40,))
+    # card 1: leech review card due today; card 2: review card due today; card 3: unseen new
+    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 9, 6, 2)", (days,))
+    con.execute("INSERT INTO cards VALUES (2, 102, 1, 2, ?, 10, 60, 0, 2)", (days,))
+    con.execute("INSERT INTO cards VALUES (3, 102, 2, 0, ?, 0, 0, 0, 0)", (days,))
+    # 60 Again reviews on card 2 in last 30d -> retention 0% vs 90% target => alert
+    for i in range(60):
+        con.execute("INSERT INTO revlog VALUES (?, 2, 1, 1, 10, 2500, 8000, 1)",
+                    (now * 1000 - i * 3600 * 1000,))
+    # 10 Good reviews on card 1 (offset to avoid id collisions with the loop above)
+    for i in range(10):
+        con.execute("INSERT INTO revlog VALUES (?, 1, 3, 5, 1, 2500, 5000, 1)",
+                    (now * 1000 - 100000 * 1000 - i * 7200 * 1000,))
+    con.commit()
+    con.close()
+
+
+class MockV6:
+    def __init__(self) -> None:
+        self.new_card_ids = [3, 4, 5]
+        self.suspended: List[int] = []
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
+            elif action == "findCards":
+                q = params.get("query", "")
+                if "is:new" in q:
+                    result = list(state.new_card_ids)
+                elif "tag:leech" in q or "prop:lapses" in q:
+                    result = [1]
+                else:
+                    result = []
+            elif action == "cardsInfo":
+                result = [{"cardId": 1, "note": 101, "deckName": "Languages::English-Vocabulary",
+                           "lapses": 6, "fields": {"Front": {"value": "Specious"}, "Back": {"value": "plausible but wrong"}}}]
+            elif action == "suspend":
+                state.suspended.extend(int(c) for c in params["cards"])
+                result = True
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
+class Phase4dTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_p4d_test_"))
+        self.db = self.tmp / "collection.anki2"
+        build_db(self.db)
+        self.dead = "http://127.0.0.1:1"
+        self.state = MockV6()
+        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
+        self.live_url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _gw(self, url: str):
+        from spool.core.anki_gateway import AnkiGateway
+        from spool.core.paths import default_paths
+        return AnkiGateway(paths=default_paths(), base_url=url, db_path=self.db, live_timeout=0.3)
+
+    def test_nudge_sqlite(self) -> None:
+        n = nudge.build_nudge(self._gw(self.dead), days=30)
+        self.assertEqual(n["source"], "sqlite-ro")
+        self.assertGreaterEqual(n["due"], 2)
+        self.assertTrue(any(l["note_id"] == 101 for l in n["leeches"]))
+        alerts = n["retention_alerts"]
+        self.assertTrue(any(a["deck"] == "Languages::English-Vocabulary" and a["retention"] < 0.5 for a in alerts), alerts)
+
+    def test_nudge_cli_json(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = nudge.main(["--json", "--db", str(self.db), "--url", self.dead])
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertIn("due", d)
+        self.assertIn("leeches", d)
+        self.assertIn("retention_alerts", d)
+
+    def test_sweep_report_sqlite_deck_filter(self) -> None:
+        gw = self._gw(self.dead)
+        hs = leech_sweep.fetch_hotspots(gw, "English-Vocabulary", 4, 20)
+        self.assertEqual(len(hs), 1)
+        self.assertEqual(hs[0]["deck"], "Languages::English-Vocabulary")
+        hs_all = leech_sweep.fetch_hotspots(gw, "", 4, 20)
+        self.assertEqual(len(hs_all), 1)
+        self.assertEqual(leech_sweep.count_unseen_new(gw, "Tech::OS"), 1)
+        self.assertEqual(leech_sweep.count_unseen_new(gw, "English"), 0)
+
+    def test_sweep_suspend_new_dry_run_and_apply(self) -> None:
+        gw = self._gw(self.live_url)
+        dry = leech_sweep.suspend_unseen_new(gw, "Tech::OS", dry_run=True)
+        self.assertEqual(dry["would_suspend"], 3)
+        self.assertEqual(self.state.suspended, [])
+        applied = leech_sweep.suspend_unseen_new(gw, "Tech::OS", dry_run=False)
+        self.assertEqual(applied["suspended"], 3)
+        self.assertEqual(sorted(self.state.suspended), [3, 4, 5])
+
+    def test_sweep_cli_doctor_backend_none(self) -> None:
+        out = self.tmp / "fixes.cards.md"
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = leech_sweep.main([
+                "--deck", "English-Vocabulary", "--doctor", "--backend", "none",
+                "--out", str(out), "--db", str(self.db), "--url", self.dead, "--json",
+            ])
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertEqual(d["hotspot_count"], 1)
+        self.assertIn("doctor", d)
+        self.assertTrue(out.is_file())
+        self.assertIn("Specious", out.read_text(encoding="utf-8"))
+
+    def test_sweep_cli_suspend_dry_run(self) -> None:
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = leech_sweep.main([
+                "--deck", "Tech::OS", "--suspend-new", "--db", str(self.db), "--url", self.live_url, "--json",
+            ])
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertEqual(d["suspend"]["would_suspend"], 3)
+        self.assertEqual(self.state.suspended, [])  # dry-run: nothing suspended
+
+
+if __name__ == "__main__":
+    unittest.main()
```
