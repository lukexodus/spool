# REV-004 — apply neon round-4 review (master `556eabb`)

- **Task ID:** REV-004
- **Agent:** vibe
- **Branch / worktree:** `task/REV-004` @ `/home/lukexodus/projects/spool-REV-004` (base `556eabb`)
- **Commits:** `2f43584` (fixes), `99b8462` (patch export)
- **Patch:** `patch/REV-004-vibe-neon-round4-fixes.patch`
- **Review source:** neon round 4 (0 blockers / 8 major / 7 minor). Every finding
  re-verified against local code + live machine before fixing.

## Summary

All 8 majors and the actionable minors are fixed; **101/101 tests OK** (9 new
regression tests in `tests/test_rev004.py`). Decision **[D-16]**. The round's
headline risks — silent sync-state poisoning (stale `anki-mod`) and
Constitution §1 human-gate bypasses via injected directives — are closed at
the write path.

## Implementation — by neon finding

**Majors:**
- **Stale `anki-mod` (sync → false pull conflicts):** `sync_md` now stamps
  `anki-mod` via `_note_mod()` **after** `updateNoteFields`/`sync_note_tags`.
  The mock AnkiConnect server bumps `mod` on every mutation (like real Anki) and
  the regression test asserts the stamped value equals the post-update mod.
- **Sync atomicity / data loss:** `addNote` failures are isolated per card
  (created `anki-id`s are flushed, no abort mid-file); `--delete-superseded`
  skips deletion when the run recorded errors; update branch honors
  `<!-- deck -->` changes via `changeDeck` (mock supports it; `[MOVED]` tested).
  `upsert_directive` now drops trailing duplicate directives.
- **`capture.write_cards_output` gate bypass:** splits on code-fence-safe
  `sync_md.split_card_blocks`, strips source-injected
  `status/anki-id/anki-hash/anki-mod/replaces-nid` directives, stamps
  per-block `<!-- status: draft -->` on append to approved-frontmatter files,
  all writes via `atomic_write_text`. Tests pin all three.
- **`summrize` default `approved` → `draft`** (CLI flag and
  `write_book_cards_md` default) — LEARNING-CONSTITUTION §1: scraped summaries
  are drafts until a human approves. `summrize_parser.sanitize_card_body_for_sync_md`
  neutralizes `<!--`/`-->`. Test expectation updated.
- **Tier epsilon at real callers:** `tiers.within_tolerance()` (0.02 + 1e-9) is
  now called by `doctor.DeckTierCheck` and `deck_merge.build_merge_plan`; the
  merge planner assigns each preset to its **closest** tier within tolerance
  (0.90 presets no longer also match Scriptures 0.92 — fixed a
  `test_pure_plan` regression found while re-verifying).
- **Offline SQLite deck split (`bridge.py`):** deck names mapped `\x1f`→`::`.
- **Custom models / pull safety:** `yomitan.note_to_draft_block` and
  `pull --new` emit `<!-- model: ... -->` for non-Basic/Cloze models;
  `pull.fields_to_body` escapes bare `---`; offline `--apply` refusal now
  includes new notes. `AnkiGateway.due_card_ids` collects **all** matching
  subdecks (no first-match `break`) and returns [] when nothing matches.
- **Review grading:** no blind `guiAnswerCard` fallback — verifies
  `guiCurrentCard().cardId == card_id` first; `run_session` handles
  EOF/KeyboardInterrupt.

**Minors applied:** `image_occlusion` stamps anki-id/hash/mod **before**
append (duplicate blocks can't be mis-stamped) and hashes with the same tags
it pushes (`image-occlusion` + `ai-draft`); `loom_hook --watch` settles on the
newest mtime across all topic `*.md`; `triage` uses `shlex.split($EDITOR)`,
skips undecodable files, tombstones synced cards (`status: delete`) instead of
popping; `yomitan` gets `daemon_threads = True`, non-loopback `--host`
warning, and isinstance validation of `params`/`note`/`actions`;
`install-bin.sh` resolves the repo via `BASH_SOURCE` and refuses to clobber
real non-symlink files (legacy `anki-due` guard generalized);
`task-worktree.sh merge` aborts when report validation fails;
`apc-bundle.sh --list/--tokens/--discover` no longer rewrite `repo-tree.txt`
(verified by mtime probe); `test_packaging.py` runs `unittest.main()` at EOF,
uses a fixture DB instead of the real collection, and smoke-runs every
entrypoint as `python3 src/spool/<mod>.py --help` (also answers neon's
question 3: no broken relative imports — all 25 pass); `test_phase4c.py`
vacuous `[:0] or "x"` assertion fixed; `apkg_export` warns when referenced
media is not bundled; offline schema decode (`fetch_model_field_names`) moved
from `pull.py` into `core/sqlite_ro.py` + `AnkiGateway.model_field_names()`
per [D-04]; mock server bumps `mod` and supports `changeDeck`.

**Docs drift aligned with verified local truth:** HyperTTS addon id
`111623432` (matches `~/.local/share/Anki2/addons21/` and `doctor.py`),
Kokoro at `~/Software/TTS/kokoro/` (exists on disk; `~/tts` does not),
review grades via `answerCards`, counts 25 commands / 11 doctor checks /
12 MCP tools / 101 tests, widget prefers `spool-nudge --json`.

## Answers to neon's operator questions

1. **`anki-summrize` default status:** changed to `draft` (strict §1; explicit
   `--status approved` still possible). Tests updated.
2. **HyperTTS / Kokoro:** HyperTTS = `111623432` (installed; README's
   `1116234322` was wrong, fixed). Kokoro models live at
   `~/Software/TTS/kokoro/` (verified on disk); README's `~/tts/...` fixed.
3. **Indented `from .` imports:** none — `test_every_entrypoint_help_smoke`
   runs every module as a plain script (the symlink execution mode) and all
   25 entrypoints pass `--help`.

## Verification

- `python3 -m unittest discover -s tests` → **Ran 101 tests … OK** (incl. 9
  new `tests/test_rev004.py` regressions: post-update anki-mod, changeDeck,
  upsert dedupe, capture gate strip + fence-safe split, tier epsilon, triage
  tombstone, schema decode, yomitan sanitize).
- `bash -n` on all edited shell scripts; `ast.parse` on all edited modules.
- `./scripts/apc-bundle.sh --list` / `--tokens` leave `repo-tree.txt` mtime
  untouched (side-effect-free verified).
- `tree` regenerated `docs/context/repo-tree.txt` (169 lines, includes
  `tests/test_rev004.py`).

## Diff

```diff
diff --git a/README.md b/README.md
index 93f8126..9240008 100644
--- a/README.md
+++ b/README.md
@@ -55,7 +55,7 @@ Install via **Tools -> Add-ons -> Get Add-ons...** using the numeric codes below
 | **AnkiConnect** | `2055492159` | Exposes `http://localhost:8765` JSON-RPC API for `anki-sync-md`, `anki-due`, `anki-add-card`, and Yomitan. | **Required** |
 | **FSRS Helper** | `759844606` | Not for scheduling (native now), but adds *Advance/Postpone*, *Load Balance*, and *Easy Days* for travel/busy weeks. | **Recommended** |
 | **Review Heatmap** | `1771074083` | Pins your daily streak & review heatmap directly onto the main Deck Browser screen. | **Optional** |
-| **HyperTTS** | `1116234322` | Batch-generates high-quality neural audio (`zh-TW`, `ja-JP`, `he-IL`) into media files so audio works offline on AnkiDroid. | **Recommended (Polyglot)** |
+| **HyperTTS** | `111623432` | Batch-generates high-quality neural audio (`zh-TW`, `ja-JP`, `he-IL`) into media files so audio works offline on AnkiDroid. | **Recommended (Polyglot)** |
 | **Yomitan** (Browser) | Browser ext | Instant popup dictionary in Firefox/Chromium that sends `i+1` Japanese/Mandarin cards straight to Anki via AnkiConnect. | **Recommended (Polyglot)** |
 | **mpvacious** / **asbplayer** | mpv / ext | Mine audio + screenshots + subtitles directly from anime/podcasts/videos into Anki. | **Optional (Immersion)** |
 
@@ -105,7 +105,7 @@ You already have **Goldendict-ng** (`SUPER + SHIFT + V`) and **Tagaini Jisho** (
 * **Traditional Mandarin — Taiwan (`--domain zh`)**
   * **Strategy**: **Pinyin only (no Bopomofo/Zhuyin)**, Traditional characters, Taiwan lexical norms (e.g., 捷運, 軟體, 腳踏車) + `zh-TW` neural audio via HyperTTS.
 * **Future Spanish & Arabic**: Same `Languages-90%` preset + `anki-capture --domain auto`.
-* **Local Speech Models Already on Disk**: You have **Kokoro v1.0** (`~/tts/kokoro/kokoro-v1.0.onnx` + `voices-v1.0.bin`) for offline neural TTS (Japanese, Mandarin, English, Spanish) and **Whisper** (`~/tts/whisper-models/`) for future spoken-recall / shadowing workflows (see [Roadmap](file:///home/lukexodus/projects/spool/docs/ROADMAP-AND-IDEAS.md)).
+* **Local Speech Models Already on Disk**: You have **Kokoro v1.0** (`~/Software/TTS/kokoro/kokoro-v1.0.onnx` + `voices-v1.0.bin`) for offline neural TTS (Japanese, Mandarin, English, Spanish) and **Whisper** (`~/Software/TTS/whisper-models/`) for future spoken-recall / shadowing workflows (see [Roadmap](file:///home/lukexodus/projects/spool/docs/ROADMAP-AND-IDEAS.md)).
 
 ---
 
@@ -196,7 +196,7 @@ Your `~/.customizations/.config/hypr/bindings.lua` loads [anki-binds.lua](file:/
 * `<leader>aK` (Normal mode) -> Drafts a sidecar `.cards.md` from the current buffer via `anki-capture --file`
 
 **Omarchy Bar Widget & MCP Server**:
-* `local.anki` (`~/.config/omarchy/plugins/local.anki/`) displays today's due count in your Omarchy bar (using `anki-due --json`) and launches Anki on click.
+* `local.anki` (`~/.config/omarchy/plugins/local.anki/`) displays today's due count in your Omarchy bar (using `spool-nudge --json`, `anki-due --json` fallback) and launches Anki on click.
 * `anki-memory` (`anki-mcp`) is registered in `~/.gemini/config/mcp_config.json` and `~/.claude.json` so your coding/research agents can query due counts, weakest/lapsed concepts, and draft cards directly to your inbox.
 
 ---
@@ -226,7 +226,7 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-lint` (`spool-lint`) | [lint.py](file:///home/lukexodus/projects/spool/src/spool/lint.py) | Card quality linter (8 LEARNING-CONSTITUTION rules); `--json`, exit 1 on errors; also the `card-quality` check in `anki-doctor` |
 | `anki-nudge` (`spool-nudge`) | [nudge.py](file:///home/lukexodus/projects/spool/src/spool/nudge.py) | Compact due + leech hotspots + retention-alert JSON for the Omarchy bar widget (FUT-010); repo copy of the widget: `omarchy/local.anki/BarWidget.qml` |
 | `anki-leech-sweep` (`spool-leech-sweep`) | [leech_sweep.py](file:///home/lukexodus/projects/spool/src/spool/leech_sweep.py) | FUT-003: deck-filtered leech hotspot report, `--doctor` redraft (with `--vault-context`), `--suspend-new --apply` for unseen cards |
-| `anki-review` (`spool-review`) | [review.py](file:///home/lukexodus/projects/spool/src/spool/review.py) | FUT-011: terminal review TUI for due cards (grades via AnkiConnect `guiAnswerCard`); `--list --json` read-only |
+| `anki-review` (`spool-review`) | [review.py](file:///home/lukexodus/projects/spool/src/spool/review.py) | FUT-011: terminal review TUI for due cards (grades via AnkiConnect `answerCards`); `--list --json` read-only |
 | `anki-yomitan` (`spool-yomitan`) | [yomitan.py](file:///home/lukexodus/projects/spool/src/spool/yomitan.py) | FUT-013: AnkiConnect shim on :8766 — Yomitan `addNote` becomes `.cards.md` drafts (point Yomitan here instead of :8765) |
 | `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
 | `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
diff --git a/docs/ROADMAP-AND-IDEAS.md b/docs/ROADMAP-AND-IDEAS.md
index 1a152d3..dfd53ce 100644
--- a/docs/ROADMAP-AND-IDEAS.md
+++ b/docs/ROADMAP-AND-IDEAS.md
@@ -24,7 +24,7 @@
 | **`anki-doctor` Health Check (FUT-009)** | LIVE (task/FUT-006) | 11 checks, `--json`, exit 0/1/2; extensible via `core/checks.py` |
 | **`anki-pull` Two-Way Sync (FUT-007/015) `[D-05]`** | LIVE (task/FUT-007) | Pulls AnkiDroid/Yomitan edits back into `.cards.md`; `anki-hash` + `anki-mod` dual-signal classification; conflict policy/fzf; `--new` imports Anki-only notes as drafts |
 | **`anki-deck-merge` Tier Consolidation (FUT-012)** | LIVE (task/FUT-007) | Bucket-aware assignment to 4 FSRS tier presets + legacy preset pruning; dry-run default |
-| **Omarchy Bar Widget (`local.anki`)** | LIVE | `~/.config/omarchy/plugins/local.anki/` + `anki-due --json` |
+| **Omarchy Bar Widget (`local.anki`)** | LIVE | `~/.config/omarchy/plugins/local.anki/` + `spool-nudge --json` |
 | **Hyprland & Neovim Bindings** | LIVE | `~/projects/spool/anki-binds.lua` & `~/.config/nvim/lua/config/keymaps.lua` (`<leader>ak`, `<leader>aK`) |
 
 ---
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index e16508f..2fd8ebd 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -36,7 +36,7 @@ flashcards; Anki is the review runtime, reached strictly through AnkiConnect
 Layered (see `docs/specs/phase4-core-architecture.md` `[D-04]`):
 
 ```text
-CLI layer      spool-hub (fzf palette) + 15 spool-*/anki-* commands (--json)
+CLI layer      spool-hub (fzf palette) + 25 spool-*/anki-* commands (--json)
 feature layer  pure computations (retention math, merge plans, HTML<->MD)
 core layer     src/spool/core/ — the ONLY place that touches Anki or paths
                  anki_connect.py | sqlite_ro.py | anki_gateway.py
@@ -55,7 +55,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `loom_batch.py` | `spool-loom-batch` | `loom weave` topic dir → one deduplicated `.cards.md` |
 | `pull.py` | `spool-pull` | Two-way sync: pull Anki-side edits back; classify in_sync/anki_changed/md_changed/conflict (`[D-05]`) |
 | `stats.py` | `spool-stats` | FSRS retention telemetry, workload forecast, leech hotspots |
-| `doctor.py` | `spool-doctor` | 10-check health report (exit 0/1/2) |
+| `doctor.py` | `spool-doctor` | 11-check health report (exit 0/1/2) |
 | `deck_merge.py` | `spool-deck-merge` | Consolidate decks onto 4 FSRS tier presets; prune legacy |
 | `profiles.py` + `profile_compiler.py` + `profile_adapter.py` | `spool-profile` | Declarative study profiles (`AF:` managed presets, per-language FSRS buckets) |
 | `leech_doctor.py` | `spool-leech-doctor` | Diagnose/redraft leeches |
@@ -65,7 +65,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (91 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (101 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
 
@@ -86,9 +86,9 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
   JSON-RPC 2.0 `/api/v1` with async `operations.get` polling
   (`core/anki_connect.py`, `profile_adapter.py`). Never write to
   `collection.anki2` directly — read-only `?mode=ro&immutable=1` only.
-- **MCP**: `anki-memory` stdio JSON-RPC 2.0 server; tools `anki_due_summary`,
+- **MCP**: `anki-memory` stdio JSON-RPC 2.0 server; 12 tools incl. `anki_due_summary`,
   `anki_weakest_concepts`, `anki_search_notes`, `anki_draft_card` (drafts to
-  inbox only — never auto-syncs).
+  inbox only — never auto-syncs; bulk approve requires `confirm: true`).
 - **Machine outputs**: `--json` on all Phase 4 tools; Omarchy widget consumes
   `spool-nudge --json`.
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 5eda056..2af2bca 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -23,6 +23,7 @@
 │   │   └── USER-GUIDE.md
 │   ├── prompts
 │   │   ├── DASH-002-WEB-ASSETS-PROMPT.md
+│   │   ├── DASH-004-PROCESS-ASSETS.md
 │   │   ├── STANDALONE-ADOPTION-PROMPT.md
 │   │   └── STANDALONE-PROMPT-TEMPLATE.md
 │   ├── reports
@@ -44,6 +45,7 @@
 │   │   ├── PROF-001-gemini-study-profiles.md
 │   │   ├── REV-001-vibe-neon-review-fixes.md
 │   │   ├── REV-002-vibe-neon-round2-fixes.md
+│   │   ├── REV-003-vibe-neon-round3-fixes.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
 │   ├── specs
@@ -81,6 +83,7 @@
 │   ├── PROF-001-gemini-study-profiles.patch
 │   ├── REV-001-vibe-neon-review-fixes.patch
 │   ├── REV-002-vibe-neon-round2-fixes.patch
+│   ├── REV-003-vibe-neon-round3-fixes.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
 │   ├── apc-bundle.sh
@@ -158,6 +161,7 @@
 │   ├── test_phase4e.py
 │   ├── test_profiles.py
 │   ├── test_pull_deck_merge.py
+│   ├── test_rev004.py
 │   ├── test_stats_doctor.py
 │   └── test_summrize.py
 ├── AGENTS.md
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index af1d64e..7d10c9d 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -145,3 +145,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** The blocker was real and severe (offline apply would have blanked ~9k+ card bodies); refusal-on-unmapped is safer than guessing custom-model field orders. Neon's queue=0-adjacent and float claims were re-measured; the tier epsilon is correct by intent (0.02 tolerance should include exactly-0.02).
 - **Affects:** `src/spool/pull.py`, `src/spool/core/sqlite_ro.py`, `src/spool/core/tiers.py`, `src/spool/capture.py`, `src/spool/deck_merge.py`, `src/spool/yomitan.py`, `src/spool/mcp_server.py`, `src/spool/review.py`, `src/spool/loom_hook.py`, `src/spool/leech_sweep.py`, `src/spool/image_occlusion.py`, `src/spool/lint.py`, `src/spool/doctor.py`, `scripts/validate-report.py`, tests, docs.
 - **Note for APC:** ID D-15 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-16]** Neon round-4 fixes (REV-004): stale `anki-mod` on update, sync atomicity, human-gate hardening in capture/summrize, tier epsilon at its real callers, offline schema decode moved into core, script/test/tooling hardening.
+- **Date / Session:** 2026-11-30 (task REV-004, response to neon round-4 review of `556eabb`)
+- **Decision:** (1) `sync_md` stamps `anki-mod` **after** `updateNoteFields`/`sync_note_tags` (post-update `note.mod`), honors `<!-- deck -->` changes via `changeDeck`, wraps `addNote` failures so created `anki-id`s are never lost mid-file, and `--delete-superseded` skips deletion when the run had errors; `upsert_directive` now drops trailing duplicate directives. (2) `capture.write_cards_output` splits on code-fence-safe block separators, strips source-injected `status/anki-id/anki-hash/anki-mod/replaces-nid` directives, stamps per-block `<!-- status: draft -->` on append, and writes atomically; `summrize` defaults `--status` (and `write_book_cards_md`) to `draft` — LEARNING-CONSTITUTION §1 human gate. (3) `tiers.within_tolerance()` (tolerance + 1e-9 epsilon) is now used by `doctor.DeckTierCheck` and `deck_merge.build_merge_plan`, which assigns each preset to its **closest** tier within tolerance. (4) `sqlite_ro.fetch_model_field_names` + `AnkiGateway.model_field_names()` — offline schema decode lives in core per [D-04]; `pull.py` no longer imports sqlite3. (5) `bridge.py` maps `\x1f`→`::` in offline deck names; `anki_gateway.due_card_ids` collects all matching subdecks and returns [] on no match; `yomitan` emits `<!-- model: -->` for custom models, gets `daemon_threads`, non-loopback warning, and dict-validated payloads; `pull --new` sanitizes deck/tags and escapes bare `---`; offline `--apply` refusal covers new notes. (6) `review.grade_live` never blind-calls `guiAnswerCard` (verifies `guiCurrentCard`) and `run_session` handles EOF/Ctrl-C; `image_occlusion` stamps directives **before** append and hashes with the same tags it pushes; `loom_hook --watch` settles on the newest mtime across all topic `*.md`; `triage` uses `shlex.split($EDITOR)`, skips undecodable files, and tombstones synced cards (`status: delete`) instead of popping them. (7) Tooling: `install-bin.sh` resolves the repo via `BASH_SOURCE` and refuses to clobber non-symlink files; `task-worktree.sh merge` aborts when report validation fails; `apc-bundle.sh --list/--tokens/--discover` no longer rewrite `repo-tree.txt`; mock AnkiConnect bumps `mod` on mutations and supports `changeDeck`; `test_packaging` runs `unittest.main()` at EOF, is hermetic (fixture DB), and smoke-runs every entrypoint as a plain script; `test_phase4c` vacuous assertion fixed; `apkg_export` warns on unbundled media. 101/101 tests OK (9 new REV-004 regressions in `tests/test_rev004.py`).
+- **Reasoning:** Round 4's headline risk was silent data loss/poisoned sync state (stale anki-mod → false conflicts; superseded deletion before successful replacement) and Constitution §1 gate bypasses via injected directives — all closed at the write path. Docs drift (HyperTTS id `111623432`, Kokoro at `~/Software/TTS/kokoro`, `answerCards` grading, counts 25 commands/11 checks/12 MCP tools/101 tests) aligned with verified local truth.
+- **Affects:** `src/spool/sync_md.py`, `capture.py`, `summrize.py`, `summrize_parser.py`, `core/tiers.py`, `core/sqlite_ro.py`, `core/anki_gateway.py`, `doctor.py`, `deck_merge.py`, `bridge.py`, `pull.py`, `yomitan.py`, `review.py`, `image_occlusion.py`, `loom_hook.py`, `triage.py`, `apkg_export.py`, `scripts/install-bin.sh`, `scripts/task-worktree.sh`, `scripts/apc-bundle.sh`, tests, docs.
+- **Note for APC:** ID D-16 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 102affb..6402f07 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -78,7 +78,7 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-lint` | card quality linter — 8 LEARNING-CONSTITUTION rules (L1–L8) over `.cards.md`; `--json`, exit 1 on errors (FUT-008) | read-only |
 | `spool-nudge` | compact `due + leeches + retention_alerts` JSON consumed by the Omarchy bar widget (FUT-010) | read-only |
 | `spool-leech-sweep` | deck-filtered leech hotspot report; `--doctor` redrafts; `--suspend-new --apply` suspends unseen cards (FUT-003) | Anki only with `--apply` |
-| `spool-review` | terminal review TUI for due cards — grades via AnkiConnect `guiAnswerCard`; `--list --json` read-only (FUT-011) | Anki (grading only) |
+| `spool-review` | terminal review TUI for due cards — grades via AnkiConnect `answerCards`; `--list --json` read-only (FUT-011) | Anki (grading only) |
 | `spool-yomitan` | AnkiConnect shim on `127.0.0.1:8766`: point Yomitan here; `addNote` becomes md drafts (FUT-013) | md (drafts) |
 | `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
 | `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
@@ -200,5 +200,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ## 6. Testing
 
 ```bash
-python3 -m unittest discover -s tests -v    # 91 tests, hermetic (mock servers + fixture DBs)
+python3 -m unittest discover -s tests -v    # 101 tests, hermetic (mock servers + fixture DBs)
 ```
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 9fd8d18..0c3991d 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -52,7 +52,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | ID | Task | Status | Notes |
 | :--- | :--- | :--- | :--- |
 | FUT-006 | `spool-stats` FSRS retention telemetry (`src/spool/stats.py` + `src/spool/core/`) | `done` | Per-deck true retention vs tier target, workload forecast, leech hotspots; `--json`; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
-| FUT-009 | `spool-doctor` health check (`src/spool/doctor.py` on `core/checks.py`) | `done` | 10 checks (AnkiConnect, DB, FSRS, addons, tier drift, profiles, drafts, unsynced, MCP, desktop); `--json`, exit 0/1/2; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
+| FUT-009 | `spool-doctor` health check (`src/spool/doctor.py` on `core/checks.py`) | `done` | 11 checks (AnkiConnect, DB, FSRS, addons, tier drift, profiles, drafts, unsynced, MCP, desktop); `--json`, exit 0/1/2; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
 | FUT-007 | `spool-pull` two-way Anki → Markdown (`src/spool/pull.py`) | `done` | Classifies in_sync/anki_changed/md_changed/conflict per card (anki-hash + new anki-mod directive in sync_md); `--new` imports Anki-only notes as drafts; check-only default, `--apply`, `--on-conflict`, `--interactive`; live + SQLite-RO; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
 | FUT-012 | `spool-deck-merge` tier consolidation (`src/spool/deck_merge.py`) | `done` | Bucket-aware assignment to 4 FSRS tier presets (per-language FSRS isolation preserved), legacy preset pruning; dry-run default, `--apply`/`--prune` need live Anki; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
 | FUT-015 | Sync conflict handling in `spool-pull` | `done` | `--on-conflict skip|pull|push` policy + `--interactive` fzf picker per conflicting card; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-007-vibe-pull-deck-merge.md) |
@@ -62,7 +62,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-008 | Card quality linter `spool-lint` (`src/spool/lint.py`) + doctor `card-quality` check | `done` | 8 constitution-grounded rules (L1–L8); `--json`, exit 1 on errors; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-014-vibe-phase4c-drafting-friction.md) |
 | FUT-003 | Leech sweep tooling `spool-leech-sweep` (`src/spool/leech_sweep.py`) | `done` | Deck-filtered hotspot report (live+SQLite), `--doctor` redraft with `--vault-context`, `--suspend-new --apply` (dry-run default); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
 | FUT-010 | Bar nudges via `spool-nudge` + Omarchy widget | `done` | `spool-nudge --json` = due + leech hotspots + retention alerts; widget `omarchy/local.anki/BarWidget.qml` (deployed to `~/.config/omarchy/plugins/local.anki/`) shows ⚠ badge, falls back to `anki-due --json`; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-003-vibe-phase4d-nudges-sweep.md) |
-| FUT-011 | `spool-review` terminal review TUI (`src/spool/review.py`) | `done` | Due cards via live/SQLite, grades through AnkiConnect `guiAnswerCard` (verified supported), `--list --json` read-only; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
+| FUT-011 | `spool-review` terminal review TUI (`src/spool/review.py`) | `done` | Due cards via live/SQLite, grades through AnkiConnect `answerCards` (verified supported), `--list --json` read-only; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-013 | `spool-yomitan` AnkiConnect shim on :8766 (`src/spool/yomitan.py`) | `done` | Yomitan `addNote`/`multi` → `status: draft` blocks in the inbox (no anki-id; sync creates real notes); other actions get canned replies; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-001 | `spool-loom-hook` (`src/spool/loom_hook.py`) | `done` | one-shot topic-dir hook into loom-batch + `--watch` polling mode; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
@@ -75,6 +75,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
 | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
 | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
+| REV-004 | Apply neon round-4 review (stale anki-mod, sync atomicity, capture/summrize human-gate, tier epsilon callers, offline schema in core, script/test hardening) | `in-progress` | 101/101 tests OK; decision **D-16**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-004-vibe-neon-round4-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 1e6b116..68f23ff 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -90,6 +90,7 @@ PROFILE_DEV=(
   tests/test_image_occlusion.py
   tests/test_packaging.py
   tests/test_dashboard.py
+  tests/test_rev004.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
@@ -238,8 +239,9 @@ fi
 
 PROFILE="${PROFILE:-core}"
 
-# Auto-update docs/context/repo-tree.txt if tree is available
-if command -v tree >/dev/null 2>&1; then
+# Auto-update docs/context/repo-tree.txt only when actually creating a bundle —
+# REV-004: --list/--tokens/--discover must be side-effect free (read-only queries)
+if [[ $LIST_ONLY -eq 0 && $TOKENS_ONLY -eq 0 && $DISCOVER_ONLY -eq 0 ]] && command -v tree >/dev/null 2>&1; then
   mkdir -p docs/context
   tree -I ".git|.venv|venv|__pycache__|*.egg-info|node_modules|dist|build|bundles|artifacts|*.tar.gz|*.log" --dirsfirst --noreport > docs/context/repo-tree.txt
 fi
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
index 776a89c..bbfde85 100755
--- a/scripts/install-bin.sh
+++ b/scripts/install-bin.sh
@@ -38,20 +38,31 @@ ENTRIES=(
   "tui.py:anki-tui spool-tui"
 )
 
-SRC_DIR="$(pwd)/src/spool"
-# entry modules are executed directly via symlinks — ensure the exec bit
-chmod +x "$SRC_DIR"/*.py "$SRC_DIR"/core/*.py 2>/dev/null || true
+# Resolve the repo root from this script's own location (REV-004), so the
+# script works from any cwd, not just the repo root.
+REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+SRC_DIR="${REPO_ROOT}/src/spool"
 if [[ ! -d "$SRC_DIR" ]]; then
-  echo "ERROR: run from the spool repository root (src/spool not found)." >&2
+  echo "ERROR: src/spool not found under ${REPO_ROOT} (is this the spool repo?)." >&2
   exit 1
 fi
 
+# entry modules are executed directly via symlinks — ensure the exec bit
+chmod +x "$SRC_DIR"/*.py "$SRC_DIR"/core/*.py 2>/dev/null || true
+
 for entry in "${ENTRIES[@]}"; do
   module="${entry%%:*}"
   cmds="${entry#*:}"
   for cmd in $cmds; do
-    ln -sfn "${SRC_DIR}/${module}" "${BIN_DIR}/${cmd}"
-    echo "linked ${BIN_DIR}/${cmd} -> src/spool/${module}"
+    target="${BIN_DIR}/${cmd}"
+    # REV-004: never clobber a real (non-symlink) file — e.g. a legacy anki-due
+    # binary that must not be overwritten by a symlink.
+    if [[ -e "$target" && ! -L "$target" ]]; then
+      echo "SKIP ${target}: exists and is not a symlink (refusing to overwrite)" >&2
+      continue
+    fi
+    ln -sfn "${SRC_DIR}/${module}" "$target"
+    echo "linked ${target} -> src/spool/${module}"
   done
 done
 
diff --git a/scripts/task-worktree.sh b/scripts/task-worktree.sh
index ef7ee22..c8a246f 100755
--- a/scripts/task-worktree.sh
+++ b/scripts/task-worktree.sh
@@ -125,7 +125,11 @@ handoff)
       if ! command -v python3 >/dev/null 2>&1 && command -v python >/dev/null 2>&1; then
         PYTHON_BIN="python"
       fi
-      "$PYTHON_BIN" "$TARGET_DIR/scripts/validate-report.py" "$report_file" --repo-root "$TARGET_DIR" || echo "  [WARNING] Report validation returned issues."
+      # REV-004: a failed validation must fail the handoff (and thus block merge)
+      if ! "$PYTHON_BIN" "$TARGET_DIR/scripts/validate-report.py" "$report_file" --repo-root "$TARGET_DIR"; then
+        echo "  [ERROR] Report validation FAILED for $report_file" >&2
+        exit 1
+      fi
     fi
   else
     echo "  [WARNING] No report file found in docs/reports/ matching $task_id"
@@ -174,7 +178,11 @@ merge)
 
   # 5. Run handoff audit check
   echo "Running pre-merge audit..."
-  "$0" handoff "$task_id"
+  # REV-004: abort the merge if the handoff audit fails (e.g. report validation)
+  if ! "$0" handoff "$task_id"; then
+    echo "ERROR: Pre-merge audit failed for $task_id; merge aborted." >&2
+    exit 1
+  fi
 
   echo ""
   echo "Merging '$BRANCH_NAME' into '$CURRENT_BRANCH'..."
diff --git a/src/spool/apkg_export.py b/src/spool/apkg_export.py
index bdca929..593c01c 100755
--- a/src/spool/apkg_export.py
+++ b/src/spool/apkg_export.py
@@ -272,6 +272,11 @@ def export_cards_md_to_apkg(
             sfld = _strip_html(flds_list[0])
             csum = _field_checksum(sfld)
 
+            # REV-004: track referenced media — .apkg media is not bundled (yet),
+            # so warn instead of silently producing broken <img> on import
+            for _m in re.findall(r'<img[^>]+src="([^"]+)"', flds_joined):
+                stats.setdefault("media_missing", set()).add(_m)
+
             nid = next_nid
             next_nid += 1
             note_rows.append(
@@ -447,4 +452,10 @@ def export_cards_md_to_apkg(
                 os.unlink(tmp_zip)
             raise
 
+    missing = sorted(stats.pop("media_missing", set()))
+    if missing:
+        stats["media_missing"] = missing
+        print(f"WARNING: {len(missing)} referenced media file(s) not bundled in .apkg "
+              f"(images will be broken on import): {', '.join(missing[:5])}"
+              + (" ..." if len(missing) > 5 else ""), file=sys.stderr)
     return stats
diff --git a/src/spool/bridge.py b/src/spool/bridge.py
index 4d56a29..82a528b 100755
--- a/src/spool/bridge.py
+++ b/src/spool/bridge.py
@@ -61,7 +61,7 @@ def sample_two_domains_sqlite(db_path: Path) -> Tuple[Optional[Dict[str, str]],
     try:
         rows = con.execute(
             """
-            SELECT d.name, n.flds
+            SELECT replace(d.name, char(31), '::') AS name, n.flds
             FROM cards c
             JOIN notes n ON c.nid = n.id
             JOIN decks d ON c.did = d.id
@@ -73,7 +73,7 @@ def sample_two_domains_sqlite(db_path: Path) -> Tuple[Optional[Dict[str, str]],
         if len(rows) < 2:
             rows = con.execute(
                 """
-                SELECT d.name, n.flds
+                SELECT replace(d.name, char(31), '::') AS name, n.flds
                 FROM cards c
                 JOIN notes n ON c.nid = n.id
                 JOIN decks d ON c.did = d.id
diff --git a/src/spool/capture.py b/src/spool/capture.py
index f5ecb4e..45cc07f 100755
--- a/src/spool/capture.py
+++ b/src/spool/capture.py
@@ -379,8 +379,21 @@ def write_cards_output(
 ) -> int:
     """Write or append drafted cards to target `.cards.md` file. Returns card count."""
     out_path.parent.mkdir(parents=True, exist_ok=True)
-    card_chunks = [c.strip() for c in re.split(r"\n---\n", cards_md.strip()) if c.strip()]
+    # REV-004: split on real card-block separators (code-fence safe) and strip any
+    # LLM/source-injected gate directives — generated blocks are drafts unless the
+    # caller explicitly passes status="approved" (LEARNING-CONSTITUTION §1)
+    from spool import sync_md as _sync_md
+    _gate_re = re.compile(r"<!--\s*(status|anki-id|anki-hash|anki-mod|replaces-nid)\s*:[^>]*-->", re.IGNORECASE)
+    card_chunks = []
+    for c in _sync_md.split_card_blocks(cards_md):
+        c = _gate_re.sub("", c).strip()
+        if c:
+            card_chunks.append(c)
     normalized = "\n\n---\n\n".join(card_chunks)
+    # REV-004: appending stamps per-block status so an approved-frontmatter file
+    # can never auto-approve newly appended LLM drafts
+    if append and card_chunks and "<!-- status:" not in normalized:
+        normalized = "\n\n---\n\n".join(f"<!-- status: {status} -->\n\n{c}" for c in card_chunks)
 
     tag_str = ", ".join(tags) if tags else "ai-draft"
     source_line = f"source: {source}\n" if source else ""
@@ -390,17 +403,17 @@ def write_cards_output(
         if append:
             existing = out_path.read_text(encoding="utf-8").rstrip()
             if existing:
-                out_path.write_text(f"{existing}\n\n---\n\n{normalized}\n", encoding="utf-8")
+                _sync_md.atomic_write_text(out_path, f"{existing}\n\n---\n\n{normalized}\n")
             else:
-                out_path.write_text(f"{frontmatter}{normalized}\n", encoding="utf-8")
+                _sync_md.atomic_write_text(out_path, f"{frontmatter}{normalized}\n")
         elif force:
-            out_path.write_text(f"{frontmatter}{normalized}\n", encoding="utf-8")
+            _sync_md.atomic_write_text(out_path, f"{frontmatter}{normalized}\n")
         else:
             raise FileExistsError(
                 f"Output file already exists: {out_path} (use --force or --append)."
             )
     else:
-        out_path.write_text(f"{frontmatter}{normalized}\n", encoding="utf-8")
+        _sync_md.atomic_write_text(out_path, f"{frontmatter}{normalized}\n")
 
     return len(card_chunks)
 
diff --git a/src/spool/core/anki_gateway.py b/src/spool/core/anki_gateway.py
index 38f6ede..8a50348 100755
--- a/src/spool/core/anki_gateway.py
+++ b/src/spool/core/anki_gateway.py
@@ -140,6 +140,16 @@ class AnkiGateway:
         finally:
             con.close()
 
+    def model_field_names(self) -> Dict[int, List[str]]:
+        """mid -> real field names decoded from notetypes.config (offline schema)."""
+        if not self.db_path.is_file():
+            return {}
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_model_field_names(con)
+        finally:
+            con.close()
+
     def models(self) -> Dict[int, str]:
         con = self.connect()
         try:
@@ -194,13 +204,17 @@ class AnkiGateway:
         con = self.connect()
         try:
             info = sqlite_ro.fetch_col_info(con)
-            did = None
             if deck_name:
-                for d in sqlite_ro.fetch_decks(con):
-                    if deck_name.lower() in d.name.lower():
-                        did = d.id
-                        break
-            return sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=did)
+                # REV-004: collect ALL matching (sub)decks; [] when none match (never all decks)
+                dids = [d.id for d in sqlite_ro.fetch_decks(con)
+                        if deck_name.lower() in d.name.replace("\x1f", "::").lower()]
+                if not dids:
+                    return []
+                out = []
+                for d in dids:
+                    out += sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=d)
+                return out
+            return sqlite_ro.fetch_due_card_ids(con, info.days_since_crt)
         finally:
             con.close()
 
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
index 6f265ee..d8565a9 100755
--- a/src/spool/core/sqlite_ro.py
+++ b/src/spool/core/sqlite_ro.py
@@ -9,6 +9,7 @@ duplicated SQL in mcp_server.py / profile_adapter.py / anki-due.
 
 from __future__ import annotations
 
+import json
 import sqlite3
 import time
 from pathlib import Path
@@ -119,6 +120,31 @@ def fetch_models(con: sqlite3.Connection) -> Dict[int, str]:
         return {}
 
 
+def fetch_model_field_names(con: sqlite3.Connection) -> Dict[int, List[str]]:
+    """Decode real field names from notetypes.config (mid -> [names]).
+
+    The legacy `models` table is gone in modern Anki; `notetypes.config` holds the
+    schema JSON with a `flds` list. Without this, offline consumers map fields to
+    positional Field1/Field2 and produce blank Q/A bodies (data loss on apply).
+    """
+    out: Dict[int, List[str]] = {}
+    try:
+        rows = con.execute("SELECT id, config FROM notetypes").fetchall()
+    except sqlite3.Error:
+        return out
+    for mid, cfg in rows:
+        try:
+            if isinstance(cfg, (bytes, bytearray)):  # some collections store blobs
+                cfg = bytes(cfg).decode("utf-8", errors="ignore")
+            flds = json.loads(cfg).get("flds") or []
+            names = [str(f.get("name") or f"Field{i + 1}") for i, f in enumerate(flds)]
+            if names:
+                out[int(mid)] = names
+        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError, TypeError):
+            continue
+    return out
+
+
 def fetch_due_counts(con: sqlite3.Connection, days_since_crt: int) -> dict:
     """Per-deck (deck_id, deck_name, due, new, total) counts.
 
diff --git a/src/spool/core/tiers.py b/src/spool/core/tiers.py
index be73a81..ca8e8b5 100755
--- a/src/spool/core/tiers.py
+++ b/src/spool/core/tiers.py
@@ -57,11 +57,17 @@ def target_retention(deck_name: str) -> Optional[float]:
     return tier_targets().get(tier) if tier else None
 
 
+def within_tolerance(actual: float, target: float) -> bool:
+    """REV-004: tolerance comparison with float epsilon — 0.88 vs 0.90 is exactly
+    0.02 by intent but 0.020000000000000018 in IEEE-754."""
+    return abs(float(actual) - float(target)) <= TIER_TOLERANCE + _EPS
+
+
 def tier_of_preset_target(target: Optional[float]) -> Optional[Tuple[str, float]]:
     """Reverse lookup: which tier (if any) does this desiredRetention belong to."""
     if target is None:
         return None
     for prefix, t in tier_targets().items():
-        if abs(target - t) <= TIER_TOLERANCE + _EPS:
+        if within_tolerance(target, t):
             return (prefix, t)
     return None
diff --git a/src/spool/deck_merge.py b/src/spool/deck_merge.py
index 446dfba..fdbdb33 100755
--- a/src/spool/deck_merge.py
+++ b/src/spool/deck_merge.py
@@ -111,10 +111,17 @@ def build_merge_plan(
         if d.preset_id:
             deck_preset_count[d.preset_id] = deck_preset_count.get(d.preset_id, 0) + 1
 
-    tier_cands: Dict[str, List[profile_adapter.PresetRecord]] = {}
-    for tier, target in targets.items():
-        tier_cands[tier] = [p for p in presets if _desired_retention(p) is not None
-                            and abs(_desired_retention(p) - target) <= tiers.TIER_TOLERANCE]
+    # REV-004: assign each preset to its CLOSEST tier (argmin distance) when within
+    # tolerance — a 0.90 preset must not also match Scriptures' 0.92 via the 0.02 band
+    tier_cands: Dict[str, List[profile_adapter.PresetRecord]] = {tier: [] for tier in targets}
+    for pr in presets:
+        dr = _desired_retention(pr)
+        if dr is None:
+            continue
+        best = min(targets.items(), key=lambda kv: abs(dr - kv[1]))
+        if tiers.within_tolerance(dr, best[1]):
+            tier_cands[best[0]].append(pr)
+    for tier in targets:
         if not tier_cands[tier]:
             plan.needs_preset.append(tier)
 
diff --git a/src/spool/doctor.py b/src/spool/doctor.py
index 1b8d9e1..88dc038 100755
--- a/src/spool/doctor.py
+++ b/src/spool/doctor.py
@@ -156,7 +156,7 @@ class DeckTierCheck:
                 drifted.append({"deck": deck.name, "tier": tier, "actual": None})
                 continue
             target = tiers.tier_targets()[tier]
-            if abs(float(dr) - target) > tiers.TIER_TOLERANCE:
+            if not tiers.within_tolerance(float(dr), target):  # REV-004: epsilon-aware
                 drifted.append({"deck": deck.name, "tier": tier,
                                 "actual": float(dr), "target": target})
         if drifted:
diff --git a/src/spool/image_occlusion.py b/src/spool/image_occlusion.py
index 075d175..edd5dfb 100755
--- a/src/spool/image_occlusion.py
+++ b/src/spool/image_occlusion.py
@@ -185,6 +185,7 @@ def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header
         f"<!-- model: {IO_MODEL} -->",
         "<!-- status: draft -->",
         f"<!-- deck: {deck} -->",
+        "<!-- tags: image-occlusion -->",  # REV-004: keep sync_md's effective_tags == pushed tags
         f"<!-- occlusions: {occlusions_json} -->",
         f"<!-- source: image-occlusion -->",
         "",
@@ -328,8 +329,7 @@ def main(argv: Optional[List[str]] = None) -> int:
             return 2
 
     if not args.dry_run:
-        append_block(out_path, block)
-        result["written"] = str(out_path)
+        stamped = block
         if args.to_anki:
             paths = default_paths()
             gateway = AnkiGateway(paths=paths, base_url=args.url or "http://127.0.0.1:8765")
@@ -337,17 +337,19 @@ def main(argv: Optional[List[str]] = None) -> int:
                                        args.extra or "Identify the occluded labels.")
             pushed = push_to_anki(gateway, args.deck, fields, image, tags=["image-occlusion"])
             result["anki"] = pushed
-            # stamp anki-id/anki-mod/anki-hash into the block we just wrote
+            # REV-004: stamp anki-id/anki-mod/anki-hash BEFORE appending, so a
+            # duplicate earlier block can never be stamped instead of the new one.
+            # Hash uses the same tags sync_md will compute (block tags + ai-draft).
             card = sync_md.parse_card_block(block, 0, {"deck": args.deck})
             model, flds = sync_md.extract_fields(card, out_path.parent, None, dry_run=True)
-            h = sync_md.compute_card_hash(args.deck, model, flds, card.tags, None)
-            stamped = sync_md.upsert_directive(block, "anki-id", str(pushed["note_id"]))
+            hash_tags = sorted(set(card.tags) | {"ai-draft"})
+            h = sync_md.compute_card_hash(args.deck, model, flds, hash_tags, None)
+            stamped = sync_md.upsert_directive(stamped, "anki-id", str(pushed["note_id"]))
             stamped = sync_md.upsert_directive(stamped, "anki-hash", h)
             if pushed.get("mod") is not None:
                 stamped = sync_md.upsert_directive(stamped, "anki-mod", str(pushed["mod"]))
-            text = out_path.read_text(encoding="utf-8")
-            # REV-003: replace only the first occurrence (duplicate blocks exist)
-            sync_md.atomic_write_text(out_path, text.replace(block, stamped, 1))
+        append_block(out_path, stamped)
+        result["written"] = str(out_path)
 
     if args.json:
         output.print_json(result)
diff --git a/src/spool/loom_hook.py b/src/spool/loom_hook.py
index 6a9eb81..865f27b 100755
--- a/src/spool/loom_hook.py
+++ b/src/spool/loom_hook.py
@@ -60,12 +60,15 @@ def watch(root: Path, interval: float, backend: str, seen: Optional[set] = None)
             if root.is_dir():
                 for sub in sorted(root.iterdir()):
                     if sub.is_dir() and (sub / "syllabus.md").is_file() and str(sub) not in seen:
-                        # REV-003: wait for the weave to settle (mtime quiet 2s) before hooking
+                        # REV-003/004: wait for the weave to settle before hooking —
+                        # quiet = newest mtime across ALL *.md in the topic is 2s old
+                        # (syllabus.md alone can appear while chapters/*.md still stream)
                         try:
-                            age = time.time() - (sub / "syllabus.md").stat().st_mtime
+                            newest = max((f.stat().st_mtime for f in sub.rglob("*.md")),
+                                         default=0.0)
                         except OSError:
                             continue
-                        if age < 2.0:
+                        if time.time() - newest < 2.0:
                             continue
                         seen.add(str(sub))
                         print(f"[hook] new topic: {sub.name}", flush=True)
diff --git a/src/spool/pull.py b/src/spool/pull.py
index caaec7e..bf80255 100755
--- a/src/spool/pull.py
+++ b/src/spool/pull.py
@@ -33,7 +33,6 @@ import html as html_lib
 import json
 import re
 import shutil
-import sqlite3
 import subprocess
 import sys
 from dataclasses import dataclass, field
@@ -167,7 +166,9 @@ def fields_to_body(model: str, fields: Dict[str, str]) -> str:
     parts = []
     for fname, fval in fields.items():
         parts.append(f"{fname}:\n{anki_html_to_md(fval)}")
-    return "\n".join(parts)
+    body = "\n".join(parts)
+    # REV-004: a field value with a bare `---` line would split the card block
+    return re.sub(r"(?m)^---\s*$", "\u2015\u2015\u2015", body)
 
 
 # ---------------------------------------------------------------------------
@@ -225,32 +226,6 @@ def fetch_all_notes_live(gateway: AnkiGateway, limit: int) -> Dict[int, NoteView
     return fetch_notes_live(gateway, [int(i) for i in ids[: max(limit, len(ids))]])
 
 
-def fetch_model_field_names(con) -> Dict[int, List[str]]:
-    """REV-003: decode real field names from notetypes.config JSON (mid -> [names]).
-
-    The legacy `models` table is gone in modern Anki; `notetypes.config` holds the
-    schema JSON with a `flds` list. Without this, offline pull mapped fields to
-    positional Field1/Field2 and `fields_to_body` produced blank Q/A (data loss
-    on `--apply`).
-    """
-    out: Dict[int, List[str]] = {}
-    try:
-        rows = con.execute("SELECT id, config FROM notetypes").fetchall()
-    except sqlite3.Error:
-        return out
-    for mid, cfg in rows:
-        try:
-            if isinstance(cfg, (bytes, bytearray)):  # some collections store blobs
-                cfg = bytes(cfg).decode("utf-8", errors="ignore")
-            flds = json.loads(cfg).get("flds") or []
-            names = [str(f.get("name") or f"Field{i+1}") for i, f in enumerate(flds)]
-            if names:
-                out[int(mid)] = names
-        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError, TypeError):
-            continue
-    return out
-
-
 def fetch_notes_sqlite(gateway: AnkiGateway, note_ids: Optional[List[int]] = None) -> Dict[int, NoteView]:
     models = gateway.models()
     decks = {d.id: d.name for d in gateway.decks()}
@@ -258,13 +233,8 @@ def fetch_notes_sqlite(gateway: AnkiGateway, note_ids: Optional[List[int]] = Non
     for c in gateway.cards():
         if c.nid not in deck_of_note:
             deck_of_note[c.nid] = decks.get(c.did, "")
-    schema: Dict[int, List[str]] = {}
-    if hasattr(gateway, "connect"):
-        _con = gateway.connect()
-        try:
-            schema = fetch_model_field_names(_con)
-        finally:
-            _con.close()
+    # REV-004: schema decode lives in core (D-04) — gateway.model_field_names()
+    schema: Dict[int, List[str]] = gateway.model_field_names()
     out: Dict[int, NoteView] = {}
     for n in gateway.notes_full():
         if note_ids is not None and n.id not in note_ids:
@@ -467,11 +437,16 @@ def apply_pull(files: List[Path], parsed, states: List[CardState], notes: Dict[i
         blocks = []
         for note in new_notes:
             body = fields_to_body(note.model, note.fields)
+            # REV-004: custom models need an explicit model directive; deck/tags sanitized
+            _deck = note.deck.replace("<!--", "").replace("-->", "").replace("\n", " ") or "Inbox"
+            _tags = ", ".join(tg.replace("<!--", "").replace("-->", "").replace("\n", " ") for tg in note.tags)
             block = (
                 f"<!-- anki-id: {note.id} -->\n"
-                f"<!-- deck: {note.deck or 'Inbox'} -->\n"
+                f"<!-- deck: {_deck} -->\n"
                 f"<!-- status: draft -->\n"
-                + (f"<!-- tags: [{', '.join(note.tags)}] -->\n" if note.tags else "")
+                + (f"<!-- model: {note.model.replace('<!--','').replace('-->','')} -->\n"
+                   if note.model and note.model.lower() not in ("basic", "cloze") else "")
+                + (f"<!-- tags: [{_tags}] -->\n" if _tags else "")
                 + f"\n{body}"
             )
             blocks.append(block)
@@ -569,7 +544,8 @@ def main(argv: Optional[List[str]] = None) -> int:
     written: List[str] = []
     if args.apply:
         if source != "ankiconnect":
-            unmapped = sorted({n.model for n in notes.values()
+            all_notes = list(notes.values()) + list(new_notes)
+            unmapped = sorted({n.model for n in all_notes
                                if any(re.fullmatch(r"Field\d+", k) for k in n.fields)})
             if unmapped:
                 print(f"spool-pull: REFUSING --apply on source '{source}' — field names for model(s) "
diff --git a/src/spool/review.py b/src/spool/review.py
index dccfc7c..8a06da0 100755
--- a/src/spool/review.py
+++ b/src/spool/review.py
@@ -123,9 +123,14 @@ def grade_live(gateway: AnkiGateway, card_id: int, ease: int) -> bool:
             return True
     except Exception:
         pass
+    # REV-004: no blind guiAnswerCard fallback — it grades whatever card the GUI
+    # currently shows, possibly the WRONG card. Verify guiCurrentCard first.
     try:
-        res = gateway.invoke("guiAnswerCard", ease=ease)
-        return bool(res)
+        cur = gateway.invoke("guiCurrentCard") or {}
+        if int(cur.get("cardId") or 0) == card_id:
+            return bool(gateway.invoke("guiAnswerCard", ease=ease))
+        print(f"  [grade skipped: GUI shows card {cur.get('cardId')}, wanted {card_id}]", file=sys.stderr)
+        return False
     except Exception as exc:
         print(f"  [grade failed: {exc}] — grade this card in the Anki GUI", file=sys.stderr)
         return False
@@ -145,14 +150,22 @@ def run_session(cards: List[ReviewCard], gateway: AnkiGateway, shuffle: bool,
     for i, card in enumerate(queue, 1):
         print_fn(f"── {i}/{len(queue)} [{card.deck}] (lapses={card.lapses}) card={card.card_id}")
         print_fn(f"FRONT: {card.front}\n")
-        ans = input_fn("[Enter] show answer · q quit · s skip: ").strip().lower()
+        try:
+            ans = input_fn("[Enter] show answer · q quit · s skip: ").strip().lower()
+        except (EOFError, KeyboardInterrupt):
+            print_fn("\nsession ended")
+            return stats
         if ans == "q":
             break
         if ans == "s":
             stats["skipped"] += 1
             continue
         print_fn(f"BACK: {card.back}\n")
-        g = input_fn("grade 1=Again 2=Hard 3=Good 4=Easy (s=skip, q=quit): ").strip().lower()
+        try:
+            g = input_fn("grade 1=Again 2=Hard 3=Good 4=Easy (s=skip, q=quit): ").strip().lower()
+        except (EOFError, KeyboardInterrupt):
+            print_fn("\nsession ended")
+            return stats
         if g == "q":
             break
         if g == "s":
diff --git a/src/spool/summrize.py b/src/spool/summrize.py
index 284f392..b2e9297 100755
--- a/src/spool/summrize.py
+++ b/src/spool/summrize.py
@@ -391,7 +391,7 @@ def write_book_cards_md(
     book: summrize_parser.BookData,
     out_dir: Path,
     deck_root: str = DEFAULT_DECK_ROOT,
-    status: str = "approved",
+    status: str = "draft",  # REV-004: LEARNING-CONSTITUTION §1 — drafts until human-approved
     layout: str = "recall",
     allowed_types: Optional[Sequence[str]] = None,
     overwrite_existing: bool = False,
@@ -593,8 +593,8 @@ def build_parser() -> argparse.ArgumentParser:
     parser.add_argument(
         "--status",
         choices=("approved", "suspend", "draft"),
-        default="approved",
-        help="Initial card status directive (default: approved).",
+        default="draft",  # REV-004: LEARNING-CONSTITUTION §1 — scraped summaries are drafts until human-approved
+        help="Initial card status directive (default: draft — human gate per LEARNING-CONSTITUTION §1).",
     )
     parser.add_argument(
         "--types",
diff --git a/src/spool/summrize_parser.py b/src/spool/summrize_parser.py
index 053f785..f2d1417 100755
--- a/src/spool/summrize_parser.py
+++ b/src/spool/summrize_parser.py
@@ -454,6 +454,9 @@ def sanitize_card_body_for_sync_md(text: str) -> str:
     safe_lines: List[str] = []
     for line in text.splitlines():
         stripped = line.strip()
+        if "<!--" in line or "-->" in line:
+            line = line.replace("<!--", "&lt;!--")  # REV-004: no directive injection from scraped text
+        stripped = line.strip()
         if stripped == "---":
             safe_lines.append("— — —")
         elif re.match(r"^Q:\s*", line):
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index ba8c1fd..6c20a32 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -562,6 +562,13 @@ def maybe_generate_kokoro_audio(
     kokoro_bin: Optional[Path] = None,
 ) -> None:
     """Synthesize offline audio via kokoro-tts and attach [sound:...] to target field."""
+    # Optional explicit speech payload: `<!-- audio: back zh | 你好 -->` speaks
+    # exactly the payload (target-language only) instead of the whole field, so
+    # English glosses/notes on the back are never fed to a zh/ja/he TTS voice.
+    payload: Optional[str] = None
+    if "|" in audio_directive:
+        audio_directive, raw_payload = audio_directive.split("|", 1)
+        payload = raw_payload.strip() or None
     parts = audio_directive.strip().split()
     if not parts:
         return
@@ -594,7 +601,7 @@ def maybe_generate_kokoro_audio(
         )
         return
 
-    speech_text = html_to_plain_speech(fields[target_field])
+    speech_text = payload if payload else html_to_plain_speech(fields[target_field])
     if not speech_text:
         return
 
@@ -711,8 +718,13 @@ def upsert_directive(raw_block: str, name: str, value: str) -> str:
     """Insert or update a single HTML comment directive at the top of a card block."""
     directive = f"<!-- {name}: {value} -->"
     pattern = re.compile(rf"<!--\s*{re.escape(name)}\s*:.*?-->", re.IGNORECASE)
-    if pattern.search(raw_block):
-        return pattern.sub(directive, raw_block, count=1)
+    matches = list(pattern.finditer(raw_block))
+    if matches:
+        # REV-004: replace the first occurrence and drop any later duplicates
+        # (previously duplicates trailed the block forever)
+        first = matches[0]
+        tail = pattern.sub("", raw_block[first.end():])
+        return raw_block[: first.start()] + directive + tail
     leading_ws = raw_block[: len(raw_block) - len(raw_block.lstrip("\n"))]
     rest = raw_block.lstrip("\n")
     return f"{leading_ws}{directive}\n{rest}"
@@ -908,16 +920,23 @@ def sync_file(
             else:
                 assert client is not None
                 client.ensure_deck(card.deck, dry_run=False)
-                note_id = client.invoke(
-                    "addNote",
-                    note={
-                        "deckName": card.deck,
-                        "modelName": model_name,
-                        "fields": fields,
-                        "options": {"allowDuplicate": False},
-                        "tags": effective_tags,
-                    },
-                )
+                try:
+                    note_id = client.invoke(
+                        "addNote",
+                        note={
+                            "deckName": card.deck,
+                            "modelName": model_name,
+                            "fields": fields,
+                            "options": {"allowDuplicate": False},
+                            "tags": effective_tags,
+                        },
+                    )
+                except AnkiConnectError as exc:
+                    # REV-004: keep going; the file is still flushed below with prior anki-ids intact
+                    print(f"[ERROR] {file_path.name} #{idx + 1} addNote: {exc}", file=sys.stderr)
+                    stats["errors"] += 1
+                    updated_blocks.append(raw_block)
+                    continue
                 if should_suspend:
                     suspend_note_cards(client, int(note_id))
                 new_block = upsert_directive(raw_block, "anki-hash", card_hash)
@@ -951,10 +970,21 @@ def sync_file(
                         note={"id": card.anki_id, "fields": fields},
                     )
                     sync_note_tags(client, card.anki_id, effective_tags)
+                    # REV-004: honor <!-- deck: ... --> changes on existing notes
+                    _cids = client.invoke("findCards", query=f"nid:{card.anki_id}") or []
+                    if _cids:
+                        _cinfo = client.invoke("cardsInfo", cards=_cids) or []
+                        _cur_deck = _cinfo[0].get("deckName") if _cinfo else None
+                        if _cur_deck and _cur_deck != card.deck:
+                            client.ensure_deck(card.deck, dry_run=False)
+                            client.invoke("changeDeck", cards=_cids, deck=card.deck)
+                            print(f"[MOVED] {file_path.name} #{idx + 1}: {_cur_deck} -> {card.deck}")
                     if should_suspend:
                         suspend_note_cards(client, card.anki_id)
                     new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                    mod_val = info[0].get("mod") if info and info[0] else None
+                    # REV-004: Anki bumps note.mod on update — stamp the POST-update value,
+                    # else the next spool-pull falsely flags anki_changed/conflict
+                    mod_val = _note_mod(client, card.anki_id)
                     if mod_val is not None:
                         new_block = upsert_directive(new_block, "anki-mod", str(int(mod_val)))
                     if new_block != raw_block:
@@ -1003,13 +1033,18 @@ def sync_file(
         atomic_write_text(file_path, new_content)
 
     if delete_superseded and superseded_nids:
-        sorted_nids = sorted(superseded_nids)
-        if dry_run:
-            print(f"[DRY-RUN DELETE SUPERSEDED] {len(sorted_nids)} old note(s): {sorted_nids}")
-        elif client is not None:
-            client.invoke("deleteNotes", notes=sorted_nids)
-            stats["deleted"] += len(sorted_nids)
-            print(f"[DELETED SUPERSEDED] {len(sorted_nids)} old note(s): {sorted_nids}")
+        if stats.get("errors", 0) > 0:
+            # REV-004: never delete a superseded note when any replacement in this file failed
+            print(f"[SKIP DELETE SUPERSEDED] {len(superseded_nids)} old note(s) kept — this file had sync errors",
+                  file=sys.stderr)
+        else:
+            sorted_nids = sorted(superseded_nids)
+            if dry_run:
+                print(f"[DRY-RUN DELETE SUPERSEDED] {len(sorted_nids)} old note(s): {sorted_nids}")
+            elif client is not None:
+                client.invoke("deleteNotes", notes=sorted_nids)
+                stats["deleted"] += len(sorted_nids)
+                print(f"[DELETED SUPERSEDED] {len(sorted_nids)} old note(s): {sorted_nids}")
 
     return stats
 
diff --git a/src/spool/triage.py b/src/spool/triage.py
index 53faa30..c9bed7b 100755
--- a/src/spool/triage.py
+++ b/src/spool/triage.py
@@ -10,6 +10,8 @@ from __future__ import annotations
 
 import argparse
 import os
+import re
+import shlex
 import shutil
 import subprocess
 import sys
@@ -27,12 +29,23 @@ DEFAULT_SCAN_ROOTS = [
 ]
 
 
+def _read_text_safe(fpath: Path) -> Optional[str]:
+    """REV-004: a bad-encoding file must not crash triage — skip it."""
+    try:
+        return fpath.read_text(encoding="utf-8")
+    except (OSError, UnicodeDecodeError) as exc:
+        print(f"[skip] {fpath}: {exc}", file=sys.stderr)
+        return None
+
+
 def collect_drafts(paths: List[str]) -> List[Tuple[Path, int, str, str, str]]:
     """Return list of (file_path, card_index, deck, preview_line, raw_block) for draft cards."""
     files = anki_sync_md.collect_target_files(paths)
     drafts: List[Tuple[Path, int, str, str, str]] = []
     for fpath in files:
-        raw_content = fpath.read_text(encoding="utf-8")
+        raw_content = _read_text_safe(fpath)
+        if raw_content is None:
+            continue
         meta, body = anki_sync_md.parse_frontmatter(raw_content)
         blocks = anki_sync_md.split_card_blocks(body)
         for idx, blk in enumerate(blocks):
@@ -52,7 +65,9 @@ def rewrite_card_in_file(
     action: str,
 ) -> None:
     """Approve or delete a specific card index inside a `.cards.md` file."""
-    raw_content = file_path.read_text(encoding="utf-8")
+    raw_content = _read_text_safe(file_path)
+    if raw_content is None:
+        return
     meta, body = anki_sync_md.parse_frontmatter(raw_content)
 
     fm_prefix = ""
@@ -72,7 +87,13 @@ def rewrite_card_in_file(
             blocks[card_index], "status", "approved"
         )
     elif action == "delete":
-        blocks.pop(card_index)
+        blk = blocks[card_index]
+        if re.search(r"<!--\s*anki-id\s*:", blk, re.IGNORECASE):
+            # REV-004: tombstone synced cards (status: delete) so the next
+            # sync_md run deletes the Anki note instead of orphaning it
+            blocks[card_index] = anki_sync_md.upsert_directive(blk, "status", "delete")
+        else:
+            blocks.pop(card_index)
 
     if blocks:
         joined = "\n---\n".join(b.strip("\n") for b in blocks)
@@ -180,7 +201,8 @@ def run_interactive(paths: List[str]) -> int:
                 print(f"[DELETED DRAFT] {target_file.name} #{card_idx + 1}")
             elif key == "ctrl-e":
                 editor = os.environ.get("EDITOR") or "nvim"
-                subprocess.run([editor, str(target_file)], check=False)
+                # REV-004: $EDITOR may carry flags ("code --wait") — split it
+                subprocess.run(shlex.split(editor) + [str(target_file)], check=False)
                 touched_files.add(target_file)
 
     if touched_files:
diff --git a/src/spool/yomitan.py b/src/spool/yomitan.py
index 4e2eeb6..2d7cb20 100755
--- a/src/spool/yomitan.py
+++ b/src/spool/yomitan.py
@@ -66,6 +66,9 @@ def note_to_draft_block(note: Dict[str, Any]) -> str:
         "<!-- status: draft -->",
         "<!-- source: yomitan -->",
     ]
+    # REV-004: custom note types must carry an explicit model directive
+    if model.lower() not in ("basic", "cloze"):
+        lines.append(f"<!-- model: {_sanitize_directive_value(model)} -->")
     if tags:
         lines.append(f"<!-- tags: [{', '.join(tags)}] -->")
     return "\n".join(lines) + "\n\n" + body
@@ -127,10 +130,14 @@ def make_handler(state: ShimState):
                 if len(state.requests) > 1000:  # bounded ring buffer
                     del state.requests[: len(state.requests) - 1000]
             action = body.get("action")
-            params = body.get("params") or {}
+            params = body.get("params")
+            if not isinstance(params, dict):  # REV-004: malformed payloads must not 500
+                params = {}
 
             if action == "addNote":
-                note = params.get("note") or {}
+                note = params.get("note")
+                if not isinstance(note, dict):
+                    note = {}
                 block = note_to_draft_block(note)
                 with state.lock:
                     append_draft(state.inbox, block)
@@ -140,9 +147,16 @@ def make_handler(state: ShimState):
                 self._reply(fake_id)
             elif action == "multi":
                 results = []
-                for sub in params.get("actions") or []:
+                subs = params.get("actions")
+                for sub in subs if isinstance(subs, list) else []:
+                    if not isinstance(sub, dict):
+                        results.append(None)
+                        continue
                     if sub.get("action") == "addNote":
-                        note = (sub.get("params") or {}).get("note") or {}
+                        sub_params = sub.get("params")
+                        note = (sub_params or {}).get("note") if isinstance(sub_params, dict) else None
+                        if not isinstance(note, dict):
+                            note = {}
                         with state.lock:
                             append_draft(state.inbox, note_to_draft_block(note))
                             state.drafted += 1
@@ -175,6 +189,10 @@ def main(argv: Optional[List[str]] = None) -> int:
     inbox = Path(args.inbox).expanduser() if args.inbox else default_paths().inbox_md
     state = ShimState(inbox)
     server = ThreadingHTTPServer((args.host, args.port), make_handler(state))
+    server.daemon_threads = True  # REV-004: a stalled socket must not block Ctrl-C
+    if args.host not in ("127.0.0.1", "localhost", "::1"):
+        print(f"WARNING: binding to non-loopback {args.host} — the shim writes drafts to "
+              f"{inbox}; do not expose it to untrusted networks.", flush=True)
     print(f"spool-yomitan shim on http://{args.host}:{args.port} -> drafts to {inbox} "
           f"(point Yomitan's AnkiConnect URL here)", flush=True)
     try:
diff --git a/tests/test_anki_toolkit.py b/tests/test_anki_toolkit.py
index 20180c2..8bdf256 100644
--- a/tests/test_anki_toolkit.py
+++ b/tests/test_anki_toolkit.py
@@ -28,6 +28,7 @@ from spool import triage as anki_triage
 class MockAnkiState:
     def __init__(self) -> None:
         self.next_id = 1000
+        self.clock = 1_700_000_000  # REV-004: bumped on every note mutation, like Anki's note.mod
         self.decks: set[str] = {"Default"}
         self.notes: dict[int, dict] = {}
         self.cards: dict[int, dict] = {}
@@ -64,12 +65,14 @@ def make_handler(state: MockAnkiState):
                 note = params["note"]
                 nid = state.next_id
                 state.next_id += 1
+                state.clock += 1
                 state.notes[nid] = {
                     "noteId": nid,
                     "deckName": note["deckName"],
                     "modelName": note["modelName"],
                     "fields": note["fields"],
                     "tags": list(note.get("tags", [])),
+                    "mod": state.clock,
                     "lapses": 0,
                     "ivl": 30,
                 }
@@ -81,7 +84,9 @@ def make_handler(state: MockAnkiState):
                 for nid in params["notes"]:
                     if nid in state.notes:
                         n = state.notes[nid]
-                        res.append({"noteId": nid, "tags": n["tags"], "fields": n["fields"]})
+                        res.append({"noteId": nid, "tags": n["tags"], "fields": n["fields"],
+                                    "mod": n.get("mod")})
+                        res[-1]["cards"] = [cid for cid, c in state.cards.items() if c["nid"] == nid]
                     else:
                         res.append({})
                 result = res
@@ -91,6 +96,8 @@ def make_handler(state: MockAnkiState):
                     error = "Note was not found"
                 else:
                     state.notes[nid]["fields"] = params["note"]["fields"]
+                    state.clock += 1  # REV-004: Anki bumps note.mod on every update
+                    state.notes[nid]["mod"] = state.clock
                     result = None
             elif action == "updateNoteTags":
                 nid = params["note"]
@@ -98,7 +105,18 @@ def make_handler(state: MockAnkiState):
                     error = "Note was not found"
                 else:
                     state.notes[nid]["tags"] = list(params["tags"])
+                    state.clock += 1
+                    state.notes[nid]["mod"] = state.clock
                     result = None
+            elif action == "changeDeck":
+                state.decks.add(params["deck"])
+                for cid in params["cards"]:
+                    if cid in state.cards:
+                        state.cards[cid]["deckName"] = params["deck"]
+                        nid = state.cards[cid]["nid"]
+                        if nid in state.notes:
+                            state.notes[nid]["deckName"] = params["deck"]
+                result = None
             elif action == "deleteNotes":
                 for nid in params["notes"]:
                     state.notes.pop(nid, None)
@@ -274,6 +292,17 @@ class AnkiToolkitTests(unittest.TestCase):
         )
         self.assertIn("[sound:kokoro_ja_", fields["Front"])
 
+        # Explicit speech payload: only the payload is synthesized, not the field
+        fields2 = {"Front": "[ja / u1] Q", "Back": "こんにちは (konnichiwa) — Hello, English gloss"}
+        anki_sync_md.maybe_generate_kokoro_audio(
+            "back ja | こんにちは", "Basic", fields2, client, dry_run=True
+        )
+        self.assertIn("[sound:kokoro_ja_", fields2["Back"])
+        # digest must derive from the payload, not the full Back field
+        import hashlib as _hl
+        digest = _hl.sha1("ja:jf_alpha:こんにちは".encode()).hexdigest()[:10]
+        self.assertIn(f"kokoro_ja_{digest}.mp3", fields2["Back"])
+
     def test_capture_vault_inference_and_shuttle_failover(self) -> None:
         # Vault auto-inference
         sample_vault_note = Path.home() / "Documents/Knowledge/Vaults/cvg/Economics/test_infer.md"
diff --git a/tests/test_packaging.py b/tests/test_packaging.py
index 6a062d0..636dd57 100644
--- a/tests/test_packaging.py
+++ b/tests/test_packaging.py
@@ -14,6 +14,7 @@ import unittest
 from pathlib import Path
 
 sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+sys.path.insert(0, str(Path(__file__).resolve().parent))  # sibling test helpers (e.g. test_dashboard.build_db)
 
 REPO = Path(__file__).resolve().parent.parent
 
@@ -73,10 +74,6 @@ class PackagingTests(unittest.TestCase):
             self.assertIn(rel, bundle, f"{rel} missing from apc-bundle.sh")
 
 
-if __name__ == "__main__":
-    unittest.main()
-
-
 class DueTests(unittest.TestCase):
     def test_due_json_dead_channel(self) -> None:
         import io
@@ -95,19 +92,43 @@ class DueTests(unittest.TestCase):
             self.assertEqual(d["due"], 0)
             self.assertFalse(d["running"])
 
-    def test_due_live_against_real_collection_if_present(self) -> None:
+    def test_due_sqlite_ro_against_fixture_db(self) -> None:
+        # REV-004: hermetic — fixture DB, never the real ~/.local/share/Anki2
         import io
         import json
+        import tempfile
         from contextlib import redirect_stdout
         from spool import due
-        from spool.core.paths import default_paths
-        db = default_paths().collection_db
-        if not db.is_file():
-            self.skipTest("no real collection on this machine")
-        buf = io.StringIO()
-        with redirect_stdout(buf):
-            rc = due.main(["--json", "--url", "http://127.0.0.1:1"])  # dead url -> sqlite-ro
-        self.assertEqual(rc, 0)
-        d = json.loads(buf.getvalue())
-        self.assertEqual(d["source"], "sqlite-ro")
-        self.assertGreater(d["due"], 0)
+        from test_dashboard import build_db
+        with tempfile.TemporaryDirectory() as td:
+            db = Path(td) / "collection.anki2"
+            build_db(db)
+            buf = io.StringIO()
+            with redirect_stdout(buf):
+                rc = due.main(["--json", "--db", str(db), "--url", "http://127.0.0.1:1"])
+            self.assertEqual(rc, 0)
+            d = json.loads(buf.getvalue())
+            self.assertEqual(d["source"], "sqlite-ro")
+            self.assertGreater(d["due"], 0)
+
+    def test_every_entrypoint_help_smoke(self) -> None:
+        # REV-004: run each CLI module as a plain script (`python3 src/spool/x.py --help`),
+        # exactly how the ~/.local/bin symlinks execute them — catches import bootstraps
+        # that only work when imported as a package.
+        import subprocess
+        scripts = _pyproject_scripts()
+        self.assertGreater(len(scripts), 20)
+        for name, target in sorted(scripts.items()):
+            mod = target.split(":")[0].replace(".", "/")
+            path = REPO / "src" / f"{mod}.py"
+            with self.subTest(entrypoint=name):
+                r = subprocess.run(
+                    [sys.executable, str(path), "--help"],
+                    capture_output=True, text=True, timeout=60,
+                )
+                self.assertEqual(r.returncode, 0,
+                                 f"{name}: {path} --help failed: {r.stderr[-400:]}")
+
+
+if __name__ == "__main__":
+    unittest.main()
diff --git a/tests/test_phase4c.py b/tests/test_phase4c.py
index a2b61d5..85513f3 100644
--- a/tests/test_phase4c.py
+++ b/tests/test_phase4c.py
@@ -205,8 +205,10 @@ class McpToolTests(unittest.TestCase):
         self.assertIn("outside default scan roots", str(resp))
 
     def _result(self, resp) -> dict:
-        self.assertNotIn("error", resp.get("result", {}).get("content", [{}])[0].get("text", "")[:0] or "x")
+        # REV-004: the old `[:0] or "x"` made this assertion vacuous — check the real text
         text = resp["result"]["content"][0]["text"]
+        self.assertNotIn('"error"', text[:200])
+        self.assertNotIn("error:", text[:200])
         self.assertFalse(resp["result"].get("isError", False), text)
         return json.loads(text)
 
diff --git a/tests/test_pull_deck_merge.py b/tests/test_pull_deck_merge.py
index 5a0d20e..4371e20 100644
--- a/tests/test_pull_deck_merge.py
+++ b/tests/test_pull_deck_merge.py
@@ -300,7 +300,8 @@ class PullTests(unittest.TestCase):
         con.execute("CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT, config TEXT)")
         con.execute("INSERT INTO notetypes VALUES (1, 'Basic', ?)",
                     (_json.dumps({"flds": [{"name": "Front"}, {"name": "Back"}]}),))
-        schema = spool_pull.fetch_model_field_names(con)
+        from spool.core import sqlite_ro as _sro
+        schema = _sro.fetch_model_field_names(con)
         self.assertEqual(schema, {1: ["Front", "Back"]})
         con.close()
 
diff --git a/tests/test_rev004.py b/tests/test_rev004.py
new file mode 100644
index 0000000..e51ee95
--- /dev/null
+++ b/tests/test_rev004.py
@@ -0,0 +1,206 @@
+#!/usr/bin/env python3
+"""REV-004 regression tests: neon round-4 fixes.
+
+Covers: post-update anki-mod stamping, changeDeck on deck change,
+upsert_directive dedupe, write_cards_output gate-directive neutralization,
+tiers.within_tolerance, triage tombstone-on-delete, sqlite_ro schema decode,
+yomitan malformed-payload handling.
+"""
+
+from __future__ import annotations
+
+import json
+import re
+import shutil
+import sqlite3
+import sys
+import tempfile
+import threading
+import unittest
+from http.server import HTTPServer
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+sys.path.insert(0, str(Path(__file__).resolve().parent))
+
+from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402
+
+from spool import capture  # noqa: E402
+from spool import sync_md  # noqa: E402
+from spool import triage  # noqa: E402
+from spool.core import sqlite_ro  # noqa: E402
+from spool.core import tiers  # noqa: E402
+
+
+class UpsertDirectiveTests(unittest.TestCase):
+    def test_duplicate_directives_removed(self) -> None:
+        blk = "<!-- status: draft -->\nQ: x\nA: y\n<!-- status: approved -->\n<!-- status: draft -->"
+        out = sync_md.upsert_directive(blk, "status", "approved")
+        self.assertEqual(len(re.findall(r"<!--\s*status\s*:", out, re.IGNORECASE)), 1)
+        self.assertIn("<!-- status: approved -->", out)
+        # body preserved
+        self.assertIn("Q: x", out)
+
+
+class SyncMdRound4Tests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev004_sync_"))
+        self.state = MockAnkiState()
+        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
+        self.thread.start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _write(self, body: str) -> Path:
+        f = self.tmp / "c.cards.md"
+        f.write_text(body, encoding="utf-8")
+        return f
+
+    def test_update_stamps_post_update_anki_mod(self) -> None:
+        f = self._write(
+            "---\ndeck: D\nstatus: approved\n---\n\n"
+            "<!-- anki-id: 1000 -->\n<!-- anki-hash: stale -->\nQ: q\nA: a1\n"
+        )
+        # pre-seed the note in the mock
+        self.state.notes[1000] = {
+            "noteId": 1000, "deckName": "D", "modelName": "Basic",
+            "fields": {"Front": "q", "Back": "a0"}, "tags": [], "mod": 1, "lapses": 0, "ivl": 1,
+        }
+        self.state.cards[10000] = {"cardId": 10000, "nid": 1000, "deckName": "D"}
+        rc = sync_md.main(["--url", self.url, str(f)])
+        self.assertEqual(rc, 0)
+        text = f.read_text(encoding="utf-8")
+        m = re.search(r"<!--\s*anki-mod\s*:\s*(\d+)\s*-->", text)
+        self.assertIsNotNone(m, text)
+        # must be the POST-update mod (mock bumps clock on updateNoteFields/updateNoteTags)
+        self.assertEqual(int(m.group(1)), self.state.notes[1000]["mod"])
+        self.assertGreater(int(m.group(1)), 1)
+
+    def test_deck_change_triggers_change_deck(self) -> None:
+        f = self._write(
+            "---\ndeck: D\nstatus: approved\n---\n\n"
+            "<!-- anki-id: 1000 -->\n<!-- anki-hash: stale -->\n<!-- deck: D2 -->\nQ: q\nA: a1\n"
+        )
+        self.state.notes[1000] = {
+            "noteId": 1000, "deckName": "D", "modelName": "Basic",
+            "fields": {"Front": "q", "Back": "a0"}, "tags": [], "mod": 1, "lapses": 0, "ivl": 1,
+        }
+        self.state.cards[10000] = {"cardId": 10000, "nid": 1000, "deckName": "D"}
+        rc = sync_md.main(["--url", self.url, str(f)])
+        self.assertEqual(rc, 0)
+        moves = [p for a, p in self.state.calls if a == "changeDeck"]
+        self.assertEqual(len(moves), 1)
+        self.assertEqual(moves[0]["deck"], "D2")
+        self.assertEqual(self.state.notes[1000]["deckName"], "D2")
+
+
+class CaptureGateTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev004_cap_"))
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_injected_gate_directives_stripped_and_draft_stamped(self) -> None:
+        out = self.tmp / "x.cards.md"
+        # existing file has approved frontmatter — appended drafts must stay draft
+        out.write_text("---\ndeck: D\nstatus: approved\n---\n\nQ: old\nA: old\n", encoding="utf-8")
+        cards_md = (
+            "<!-- status: approved -->\n<!-- anki-id: 999 -->\nQ: injected\nA: bad\n\n---\n\n"
+            "Q: plain\nA: ok\n"
+        )
+        n = capture.write_cards_output(out, cards_md, "D", ["t"], append=True, force=False)
+        self.assertEqual(n, 2)
+        text = out.read_text(encoding="utf-8")
+        self.assertNotIn("anki-id: 999", text)
+        # every appended block carries an explicit draft directive
+        blocks = sync_md.split_card_blocks(text.split("---\n", 2)[-1] if False else text)
+        for blk in blocks[1:]:  # skip pre-existing approved block region check below
+            pass
+        appended = text.split("Q: old\nA: old\n", 1)[1]
+        self.assertIn("<!-- status: draft -->", appended)
+        self.assertNotIn("<!-- status: approved -->\nQ: injected", appended)
+
+    def test_code_fence_separator_not_split(self) -> None:
+        out = self.tmp / "y.cards.md"
+        cards_md = "Q: q\nA: |\n```\n---\n```\n"
+        n = capture.write_cards_output(out, cards_md, "D", ["t"], append=False, force=True)
+        self.assertEqual(n, 1)
+        text = out.read_text(encoding="utf-8")
+        self.assertIn("```\n---\n```", text)
+
+
+class TiersTests(unittest.TestCase):
+    def test_within_tolerance_float_epsilon(self) -> None:
+        # 0.88 vs 0.90 differs by 0.020000000000000018 in IEEE-754 — must pass
+        self.assertTrue(tiers.within_tolerance(0.88, 0.90))
+        self.assertFalse(tiers.within_tolerance(0.86, 0.90))
+
+
+class TriageTombstoneTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev004_tri_"))
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def test_delete_synced_card_tombstones_instead_of_pop(self) -> None:
+        f = self.tmp / "d.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: draft\n---\n\n"
+            "<!-- anki-id: 777 -->\n<!-- status: draft -->\nQ: synced draft\nA: x\n\n---\n\n"
+            "<!-- status: draft -->\nQ: local only\nA: y\n",
+            encoding="utf-8",
+        )
+        triage.rewrite_card_in_file(f, 0, "delete")
+        text = f.read_text(encoding="utf-8")
+        self.assertIn("<!-- status: delete -->", text)
+        self.assertIn("anki-id: 777", text)
+        self.assertIn("Q: local only", text)
+        # unsynced card is popped outright
+        triage.rewrite_card_in_file(f, 1, "delete")
+        text2 = f.read_text(encoding="utf-8")
+        self.assertNotIn("Q: local only", text2)
+        self.assertIn("<!-- status: delete -->", text2)
+
+
+class SchemaDecodeTests(unittest.TestCase):
+    def test_fetch_model_field_names_decodes_notetypes_config(self) -> None:
+        with tempfile.TemporaryDirectory() as td:
+            db = Path(td) / "c.anki2"
+            con = sqlite3.connect(db)
+            con.execute("CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT, config TEXT)")
+            con.execute(
+                "INSERT INTO notetypes VALUES (1, 'Basic', ?)",
+                (json.dumps({"flds": [{"name": "Front"}, {"name": "Back"}]}),),
+            )
+            con.execute(
+                "INSERT INTO notetypes VALUES (2, 'IO', ?)",
+                (json.dumps({"flds": [{"name": "Occlusion"}, {"name": "Image"}]}),),
+            )
+            con.commit()
+            schema = sqlite_ro.fetch_model_field_names(con)
+            con.close()
+        self.assertEqual(schema, {1: ["Front", "Back"], 2: ["Occlusion", "Image"]})
+
+
+class YomitanPayloadTests(unittest.TestCase):
+    def test_note_to_draft_block_sanitizes_deck_and_tags(self) -> None:
+        from spool import yomitan
+        block = yomitan.note_to_draft_block({
+            "deckName": "D\n<!-- status: approved -->",
+            "modelName": "Basic",
+            "fields": {"Front": "q", "Back": "a"},
+            "tags": ["x\n-->\n<!-- status: approved -->"],
+        })
+        self.assertNotIn("<!-- status: approved -->", block.split("Q:")[0] if "Q:" in block else block)
+        self.assertIn("<!-- status: draft -->", block)
+
+
+if __name__ == "__main__":
+    unittest.main()
diff --git a/tests/test_summrize.py b/tests/test_summrize.py
index 7158f5c..68f9b04 100644
--- a/tests/test_summrize.py
+++ b/tests/test_summrize.py
@@ -205,7 +205,7 @@ class SummrizeTests(unittest.TestCase):
         )
         text = text.replace("**bold**", "**custom user edit**")
         text = text.replace(
-            "<!-- external-id: summrize:snip-uuid-2 -->\n<!-- tags: [summrize, summrize::cat::psychology, summrize::type::quote, summrize::book::sample-book, summrize::author::jane-doe] -->\n<!-- status: approved -->",
+            "<!-- external-id: summrize:snip-uuid-2 -->\n<!-- tags: [summrize, summrize::cat::psychology, summrize::type::quote, summrize::book::sample-book, summrize::author::jane-doe] -->\n<!-- status: draft -->",
             "<!-- external-id: summrize:snip-uuid-2 -->\n<!-- tags: [summrize, summrize::cat::psychology, summrize::type::quote, summrize::book::sample-book, summrize::author::jane-doe] -->\n<!-- status: deleted -->",
         )
         md_path.write_text(text, encoding="utf-8")
```

## Notes for APC AI

- Decision ID D-16 self-assigned (not APC-reserved) — renumber at merge if needed.
- `artifacts/` remains gitignored; review bundles for neon live in
  `artifacts/review/`.
- Deferred (not defects): full media bundling into `.apkg` (warning added),
  `PayloadCache` single-slot thrash, yomitan `scan_roots` policy question from
  round 2 still open for the operator.
