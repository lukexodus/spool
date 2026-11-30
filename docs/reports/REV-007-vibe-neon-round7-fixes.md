# REV-007 — apply neon round-7 review (master `be07b73`, branch base `a96f7f1`)

- **Task ID:** REV-007
- **Agent:** vibe
- **Branch / worktree:** `task/REV-007` @ `/home/lukexodus/projects/spool-REV-007`
- **Commits:** impl (fixes + tests), then patch/report export. Base `a96f7f1` (master incl. FUT-016 umbrella CLI).
- **Patch:** `patch/REV-007-vibe-neon-round7-fixes.patch` (=`git diff a96f7f1..HEAD`, impl range only)
- **Review source:** neon round 7 (2 blockers F1/F2, 6 majors F3–F8, 4 minors F9–F12) + an independent
  in-session audit child (`rev007-audit`) that re-verified every fix adversarially (incl. a 3M-iteration
  sanitizer fuzz and a live pw-record run) and found one broken sub-claim + 5 new defects — all fixed here.

## Summary

All 12 findings (F1–F12) are fixed, plus 6 defects found by the audit child (1 high, 1 medium,
1 low-medium, 3 nits). **157/157 tests OK** (132 at branch base + 25 new in `tests/test_rev007.py`).
Decision **[D-20]**.

## Implementation — blockers

- **F1 triage ctrl-Y NameError:** `run_interactive(paths, yes=False)` — the ctrl-y handler now calls
  `approve_all(paths, yes=yes)` (parameter, not the undefined `args`), and `touched_files` is only
  updated when `approve_all(...) > 0`, so an aborted confirmation no longer marks files for the
  follow-up save prompt. Audit: functional `approve_all(yes=True)`/abort paths verified, pyflakes clean.
- **F2 shadow recording/lang:** (a) `pw-record` gets ONE `timeout -s INT <seconds>` wrapper (REV-006
  had double-wrapped it and rejected the wrapper's normal rc=124, breaking every PipeWire recording);
  rc `0/124/130` accepted when the WAV is non-empty; `subprocess.TimeoutExpired` caught; the `timeout`
  binary itself is now guarded (audit nit). (b) New `whisper_lang_code()` maps `--lang` to whisper.cpp
  ISO-639-1 (en/en-us → omit `-l`, `cmn→zh`, `iw→he`, `fr-fr→fr`). Audit live-verified rc=124 with a
  non-empty WAV is accepted.

## Implementation — majors

- **F3 profile_compiler custom prefix:** `_parse_managed_bucket(preset_name, managed_prefix="AF:")`
  matches via `managed_name_re(managed_prefix)`; both `compile_plan` call sites pass the configured
  prefix; the now-dead module-global `MANAGED_NAME_RE` was removed (audit nit #4). Audit round-tripped
  `XX:`, `PROF`, `p:`, `a.b*` prefixes.
- **F4 sync loop isolation:** the per-block `try/except` moved INSIDE the `for` loop; `AnkiConnectError`
  flushes via `_flush()` then **re-raises** (main's `[FATAL]` exit-2 intact); generic `Exception`
  isolates the block. **The audit child proved the first cut of F4(c) still broken** (the anki-id-stamped
  block was only appended AFTER the suspend call, so a suspend failure still orphaned the created note):
  the create branch now appends the anki-id-stamped block (and sets `file_modified`) IMMEDIATELY after
  `addNote`, before suspend — the outer handlers' `len < idx+1` guard makes the stamped block what gets
  flushed. Regression test: suspend raises → rc 2, anki-id on disk, re-run updates (no duplicate note).
- **F5 pull:** Basic branch of `fields_to_body` always emits the `A:` line (empty Back previously
  crashed `sync_md.extract_fields` mid-`--apply`); draft hashing mirrors sync_md's effective tags
  (`card.tags + ["ai-draft"]`). Audit found the related `--auto-approve` desync (below).
- **F6 nested-token sanitizer bypass:** single-pass `.replace("<!--","")` can RE-FORM a live
  directive (verified: `<!<!---- status: approved ---->>` → `<!-- status: approved -->` after one
  pass). All removal-based sanitizers now loop to a fixed point (bounded 10 iterations):
  `capture._sanitize_directive_value`, `capture.write_cards_output` gate strip, `summrize` LLM
  `_gate`, `summrize_parser.sanitize_directive_text`, `yomitan._sanitize_directive_value`,
  `pull._sanitize_pulled`, `image_occlusion._clean`. `pull.anki_html_to_md`'s escape-to-entity
  (`&lt;!--`) is already fixed-point by construction. Audit: 137k structured cases + 3M random fuzz
  found ZERO surviving live directives across all write paths.
- **F7 prune --json:** `cmd_prune` gates ALL prose behind `if not args.json:` (including the
  empty-targets early path); `--json --apply` deletes silently then prints exactly one JSON object;
  empty targets → `{"targets": [], "deleted": 0, "applied": true}`. Audit nit #6 fixed: a dead
  AnkiConnect under `--json --apply` now emits `{"ok": false, "error": …}` instead of a traceback.
- **F8 REV-006 patch regeneration:** the committed `patch/REV-006-vibe-neon-round6-fixes.patch` was
  built against a pre-DASH-004 base and contained 14 `deleted file` hunks (all DASH-004
  assets/reports/tests). Regenerated from the true REV-006 range `6b32b12..48d7619`: 30 files,
  0 deletions. Audit: byte-identical to `git diff 6b32b12..48d7619`; `git apply --check` clean at
  `6b32b12` in a scratch clone.

## Implementation — minors

- **F9 task-worktree.sh:** `TARGET_DIR` is absolute (`$(dirname "$REPO_ROOT")/…`), the script `cd`s
  to `REPO_ROOT` at startup (git calls no longer depend on caller cwd — verified from /tmp), and
  merge's guard checks `$REPO_ROOT/.git` is a real directory (worktrees carry a `.git` file). The
  audit caught that F9's own `cd` broke the merge path's `"$0" handoff` re-invocation when called
  via a relative path from a subdir — now re-invoked as `bash "$REPO_ROOT/scripts/task-worktree.sh"
  handoff …` (audit defect #3). Full start→status→diff→handoff→merge→cleanup lifecycle verified.
- **F10 apkg drafts:** drafts exported via `--include-drafts` land **suspended** (`queue = -1`) with
  an `ai-draft` tag (mirrors `--push-drafts-suspended`; Constitution §1 — drafts never enter the
  active queue). `tests/test_summrize.py` Run 3 now passes `--include-drafts` and asserts the
  exported `collection.anki2` contains field data (was a vacuous 0-note `.apkg`). Audit
  live-verified determinism: guids/tags/queues byte-identical across exports.
- **F11 v1 ping:** `AnkiConnectV1Client.ping()` called the v6-only `version` action on `/api/v1`
  (always failed). Now probes `collection.get` and catches `(AnkiAccessError, TypeError, ValueError)`.
  Live-verified against the real server: `{'profile': 'lukexodus', …, 'scheduler': 'fsrs'}`;
  dead port → None.
- **F12 docs drift:** README's Loom section no longer claims ollama auto-failover (explicit-only,
  matching `capture.py --help`); `review.py` docstring + `--help` say `answerCards`; test counts
  132→157 in `complete-context.md` and `USER-GUIDE.md`; `repo-tree.txt` regenerated; `test_rev007.py`
  added to `apc-bundle.sh` PROFILE_DEV.

## Audit-child findings (fixed)

1. **HIGH — sync create-branch orphan window (F4c):** suspend raising after a successful `addNote`
   still wrote the block without `anki-id` (the first F4 fix stamped the block but appended it after
   suspend). Proven by repro (note 1000 orphaned → duplicate 1001 on rerun). Fixed: append the
   anki-id-stamped block before suspend; regression test added.
2. **MEDIUM — `--auto-approve` hash desync:** sync_md pushed drafts ACTIVE while leaving
   `<!-- status: draft -->` on disk with a hash computed as approved → pull (and sync_md itself)
   re-derive draft+ai-draft and false-flag `md_changed` on a never-edited card. Fixed: `--auto-approve`
   persists `<!-- status: approved -->` into the rewritten block; regression test added.
3. **LOW-MEDIUM — task-worktree merge false abort:** `"$0" handoff` broke after F9's `cd` when
   invoked via a relative path from a subdir. Fixed with the absolute script path.
4. NIT: dead `MANAGED_NAME_RE` global removed; shadow `timeout` binary guarded; prune `--json
   --apply` dead-server JSON error object.

## Answers to neon's operator questions (round 7)

1. **Drafts in `.apkg` (F10):** draft cards enter the `.apkg` **suspended** (`queue = -1`) and tagged
   `ai-draft`, matching `--push-drafts-suspended` semantics — visible for triage, never in the active
   queue without the human gate (Constitution §1).
2. **Legacy Phase 0–3 modules on `spool.core`:** migration stays **deferred** per [D-04]
   (`bridge.py` is explicitly grandfathered). No behavior change for
   `SPOOL_KNOWLEDGE_ROOT`/`ANKI_COLLECTION_DB` consumers this round.

## Verification

- `python3 -m unittest discover -s tests` → **Ran 157 tests, OK** (branch base 132; +25 in
  `tests/test_rev007.py`, incl. per-block isolation, suspend-failure orphan, auto-approve
  persistence, fixed-point sanitizer, prune-JSON, apkg-draft-suspension, whisper-lang tests).
- Audit child re-ran the suite independently: 155 OK at audit time, 157 after audit fixes.
- Live: `AnkiConnectV1Client.ping()` → real collection summary (127.0.0.1:8765, `fsrs`);
  audit live-verified `timeout -s INT pw-record` rc=124 with non-empty WAV is accepted.
- F8: regenerated patch greps 0× `deleted file` (old had 14); `git apply --check` clean at base.
- F9: `task-worktree.sh list` verified from /tmp; full merge lifecycle from the main checkout.

## Diff

```diff
diff --git a/README.md b/README.md
index 1658c18..77ad110 100644
--- a/README.md
+++ b/README.md
@@ -158,7 +158,7 @@ Extra: Leaves kernel source untouched; powers Cilium, bpftrace, and Falco.
 
 ## 7. Loom Shuttle (`weave` / `shuttle`) & Vault Integration
 
-`anki-capture` defaults to **Loom Shuttle** (`cl-shuttle` -> `cg-shuttle` -> `ds-shuttle` from `~/projects/loom`), using your existing 42-profile Chromium web-interface pool at **zero API cost**. If one provider hits rate limits/timeouts/session expiry (exit codes `10`, `11`, `12`, `15`), it fails over automatically to the next shuttle provider, then local `ollama`, then raw offline draft.
+`anki-capture` defaults to **Loom Shuttle** (`cl-shuttle` -> `cg-shuttle` -> `ds-shuttle` from `~/projects/loom`), using your existing 42-profile Chromium web-interface pool at **zero API cost**. If one provider hits rate limits/timeouts/session expiry (exit codes `10`, `11`, `12`, `15`), it fails over automatically to the next shuttle provider, then a raw offline draft. Local `ollama` is never in the auto chain — request it explicitly with `--backend ollama`.
 
 ### Draft Cards from a Loom `weave` Chapter or Vault Note
 ```bash
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index 8d11efb..adf23f3 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -66,7 +66,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (132 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (157 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
 
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 57429cf..979d881 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -206,5 +206,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ## 6. Testing
 
 ```bash
-python3 -m unittest discover -s tests -v    # 132 tests, hermetic (mock servers + fixture DBs)
+python3 -m unittest discover -s tests -v    # 157 tests, hermetic (mock servers + fixture DBs)
 ```
diff --git a/patch/REV-006-vibe-neon-round6-fixes.patch b/patch/REV-006-vibe-neon-round6-fixes.patch
index 131018a..8bf7e09 100644
--- a/patch/REV-006-vibe-neon-round6-fixes.patch
+++ b/patch/REV-006-vibe-neon-round6-fixes.patch
@@ -1,101 +1,37 @@
 diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
-index d1f5002..78d71eb 100644
+index 2fd8ebd..78d71eb 100644
 --- a/docs/context/complete-context.md
 +++ b/docs/context/complete-context.md
 @@ -65,7 +65,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
  | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
  | `hub.py` | `spool-hub` | fzf command palette over all tools |
  
--- **`tests/`**: hermetic unittest suite (115 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+-- **`tests/`**: hermetic unittest suite (101 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 +- **`tests/`**: hermetic unittest suite (125 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
  - **`docs/`**: context, tasks, decisions, reports, guides, specs.
  - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
  
-@@ -148,7 +148,7 @@ This project is coordinated by Luke relaying work between two distinct entities:
-   (FUT-011), loom hook (FUT-001), image occlusion (FUT-002), plus the
-   dashboard pair: `spool-dashboard` (web, :8090) + `spool-tui` (curses) with
-   designer brand art (DASH-001…004). Open: FUT-004 polyglot audio models,
--  DASH-004 Packs A/B/D done; future packs C/E/F.
-+  DASH-004 future asset packs.
- - **Deployment:** `~/.local/bin/*` symlinks track the master checkout via
-   `scripts/install-bin.sh` (all task branches are merged; 25 `spool-*` commands
-   + `anki-*` aliases on PATH). `pip install -e .` is PEP 668-blocked on this
 diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
-index dc17604..92b7a88 100644
+index 2422a3b..92b7a88 100644
 --- a/docs/context/repo-tree.txt
 +++ b/docs/context/repo-tree.txt
-@@ -23,7 +23,6 @@
- │   │   └── USER-GUIDE.md
- │   ├── prompts
- │   │   ├── DASH-002-WEB-ASSETS-PROMPT.md
--│   │   ├── DASH-004-ADD-T-WRENCH.md
- │   │   ├── DASH-004-PROCESS-ASSETS.md
- │   │   ├── STANDALONE-ADOPTION-PROMPT.md
- │   │   └── STANDALONE-PROMPT-TEMPLATE.md
-@@ -32,7 +31,6 @@
- │   │   ├── DASH-002-claude-brand-graphics.md
- │   │   ├── DASH-002-vibe-asset-prompt.md
- │   │   ├── DASH-003-vibe-web-asset-pipeline.md
--│   │   ├── DASH-004-vibe-asset-packs.md
- │   │   ├── DASH-004-vibe-future-assets-spec.md
- │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
- │   │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.md
-@@ -67,16 +65,12 @@
- │   └── anki-binds.lua
- ├── omarchy
- │   └── local.anki
--│       ├── BarWidget.qml
--│       ├── icon-alert.svg
--│       ├── icon-offline.svg
--│       └── icon.svg
-+│       └── BarWidget.qml
- ├── patch
- │   ├── DASH-001-vibe-dashboard-tui.patch
- │   ├── DASH-002-claude-brand-graphics.patch
- │   ├── DASH-002-vibe-asset-prompt.patch
- │   ├── DASH-003-vibe-web-asset-pipeline.patch
--│   ├── DASH-004-vibe-asset-packs.patch
- │   ├── DASH-004-vibe-future-assets-spec.patch
- │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
- │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.patch
-@@ -117,26 +111,16 @@
- │       │   └── tiers.py
- │       ├── web
- │       │   ├── assets
--│       │   │   ├── brand
--│       │   │   │   ├── brand-notes.md
--│       │   │   │   ├── favicon-dark.svg
--│       │   │   │   ├── favicon-light.svg
--│       │   │   │   ├── glyphs.svg
--│       │   │   │   ├── icon-dark.svg
--│       │   │   │   ├── icon-light.svg
--│       │   │   │   ├── logo-dark.svg
--│       │   │   │   ├── logo-light.svg
--│       │   │   │   └── og-image.svg
--│       │   │   └── icons
--│       │   │       ├── empty-drafts-dark.svg
--│       │   │       ├── empty-drafts-light.svg
--│       │   │       ├── empty-leeches-dark.svg
--│       │   │       ├── empty-leeches-light.svg
--│       │   │       ├── error-dark.svg
--│       │   │       ├── error-light.svg
--│       │   │       ├── offline-dark.svg
--│       │   │       ├── offline-light.svg
--│       │   │       └── tools.svg
-+│       │   │   └── brand
-+│       │   │       ├── brand-notes.md
-+│       │   │       ├── favicon-dark.svg
-+│       │   │       ├── favicon-light.svg
-+│       │   │       ├── glyphs.svg
-+│       │   │       ├── icon-dark.svg
-+│       │   │       ├── icon-light.svg
-+│       │   │       ├── logo-dark.svg
-+│       │   │       ├── logo-light.svg
-+│       │   │       └── og-image.svg
- │       │   ├── app.js
- │       │   ├── index.html
- │       │   └── styles.css
-@@ -183,9 +167,9 @@
+@@ -47,6 +47,7 @@
+ │   │   ├── REV-002-vibe-neon-round2-fixes.md
+ │   │   ├── REV-003-vibe-neon-round3-fixes.md
+ │   │   ├── REV-004-vibe-neon-round4-fixes.md
++│   │   ├── REV-005-vibe-neon-round5-fixes.md
+ │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
+ │   │   └── TASK-TEMPLATE.md
+ │   ├── specs
+@@ -86,6 +87,7 @@
+ │   ├── REV-002-vibe-neon-round2-fixes.patch
+ │   ├── REV-003-vibe-neon-round3-fixes.patch
+ │   ├── REV-004-vibe-neon-round4-fixes.patch
++│   ├── REV-005-vibe-neon-round5-fixes.patch
+ │   └── SCRAPE-001-gemini-summrize-scraper.patch
+ ├── scripts
+ │   ├── apc-bundle.sh
+@@ -165,6 +167,7 @@
  │   ├── test_pull_deck_merge.py
  │   ├── test_rev004.py
  │   ├── test_rev005.py
@@ -103,25 +39,11 @@ index dc17604..92b7a88 100644
  │   ├── test_stats_doctor.py
  │   └── test_summrize.py
  ├── AGENTS.md
- ├── pyproject.toml
--├── README.md
--└── uv.lock
-+└── README.md
 diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
-index 5084293..24326fc 100644
+index b08cd1e..24326fc 100644
 --- a/docs/decisions/decision-log.md
 +++ b/docs/decisions/decision-log.md
-@@ -117,9 +117,6 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
- - **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.
- 
- - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
--- **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
--- **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
--- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
- - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
- 
- ---
-@@ -166,3 +163,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
+@@ -163,3 +163,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
  - **Reasoning:** Round 5's blocker was a self-inflicted REV-004 regression caught only because neon traced the function-local import; the static bootstrap guard now prevents the whole class. Suspended-leech visibility and deck-name decoding were verified against the live DB schema. **Correction to D-16:** the tier epsilon is `1e-6`, not `1e-9` (hotfix `b0149ce`) — 1e-9 still left float32-stored 0.88 outside the band.
  - **Affects:** `src/spool/capture.py`, `profile_compiler.py`, `leech_doctor.py`, `leech_sweep.py`, `core/sqlite_ro.py`, `core/tiers.py`, `pull.py`, `deck_merge.py`, `mcp_server.py`, `scripts/task-worktree.sh`, `omarchy/local.anki/BarWidget.qml`, tests, docs.
  - **Note for APC:** ID D-17 was not APC-reserved; renumber at merge if needed.
@@ -135,239 +57,21 @@ index 5084293..24326fc 100644
 +- **Affects:** `src/spool/sync_md.py`, `summrize.py`, `summrize_parser.py`, `capture.py`, `pull.py`, `core/sqlite_ro.py`, `core/anki_gateway.py`, `shadow.py`, `review.py`, `triage.py`, `hub.py`, `image_occlusion.py`, `profile_compiler.py`, `deck_merge.py`, `profiles.py`, `stats.py`, `apkg_export.py`, `leech_sweep.py`, `mcp_server.py`, `scripts/task-worktree.sh`, tests, docs.
 +- **Note for APC:** ID D-18 was not APC-reserved; renumber at merge if needed.
 diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
-index 4d52a21..50764c0 100644
+index 6402f07..50764c0 100644
 --- a/docs/guide/USER-GUIDE.md
 +++ b/docs/guide/USER-GUIDE.md
 @@ -200,5 +200,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
  ## 6. Testing
  
  ```bash
--python3 -m unittest discover -s tests -v    # 115 tests, hermetic (mock servers + fixture DBs)
+-python3 -m unittest discover -s tests -v    # 101 tests, hermetic (mock servers + fixture DBs)
 +python3 -m unittest discover -s tests -v    # 125 tests, hermetic (mock servers + fixture DBs)
  ```
-diff --git a/docs/prompts/DASH-004-ADD-T-WRENCH.md b/docs/prompts/DASH-004-ADD-T-WRENCH.md
-deleted file mode 100644
-index 9cf9e2a..0000000
---- a/docs/prompts/DASH-004-ADD-T-WRENCH.md
-+++ /dev/null
-@@ -1,54 +0,0 @@
--# Standalone prompt — DASH-004 follow-up: add the missing `t-wrench` glyph to Pack A
--
--> For the external designer agent (Claude). Self-contained; the repo files named
--> below are the authoritative contracts. This is the **only** open item from the
--> DASH-004 Pack A/B/D delivery (audit report:
--> `docs/reports/DASH-004-vibe-asset-packs.md`, status `needs-review`).
--
--## What happened
--
--You delivered 12 SVGs (Pack A sprite `tools.svg`, Pack D empty-state illustrations,
--Pack B widget icons). Pack B and Pack D passed the audit and are installed.
--`tools.svg` passed every check **except one**: the Pack A table in
--`docs/specs/brand-assets-roadmap.md` lists **27** `t-*` symbol ids and your sprite has
--**26** — `t-wrench` is missing.
--
--## What to deliver
--
--One new symbol **appended** to `tools.svg` — nothing else changes:
--
--- `<symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">…</symbol>`
--- Depicts a **wrench** (alt icon for the doctor tab). Geometric, single-stroke style
--  like the other 26 symbols — look at `t-gear`, `t-plus`, `t-edit` in your sprite.
--- Designed to read at **13 px**: no hairlines — effective stroke ≥ ~1.5 px at the 24 px
--  viewBox, no detail thinner than that.
--- Keep the sprite **currentColor-only** (no hex fills) — glyphs inherit tab/status colors.
--- If an inner element must override fill/stroke-width for legibility, say so in your
--  reply (two existing symbols do this and were accepted as documented deviations).
--
--## Hard rules (unchanged from the DASH-002 brief)
--
--1. SVG 1.1 only; `xmlns` required; no `<script>`, no external `href`/`xlink:href`, no
--   embedded rasters, no webfonts, no `<text>` in icons.
--2. Sprite root keeps `style="display:none"`.
--3. **Extend by adding only** — never rename, reorder, or remove the existing 26 ids.
--4. The minified sprite must stay ≤ 8 KB (currently 6.6 KB — ample room). Strip comments
--   and any C2PA `<metadata>` provenance block; round coordinates to 3 decimals.
--5. Never loom's vermilion `#E2552D`. If you use any hex at all, only the spool palette
--   table in `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (the sprite should not need any).
--
--## Where the reference material is
--
--Regenerate the design bundle from the repo (`./scripts/design-bundle.sh`) — it now ships
--your installed art at `spool-web/assets/icons/tools.svg` (append to that file),
--`prompt/FUTURE-ASSETS-SPEC.md` (the Pack A table with all 27 ids), and
--`prompt/DASH-002-WEB-ASSETS-PROMPT.md` (style rules + palette).
--
--## How to deliver
--
--Return the **complete updated `tools.svg`** (all 27 symbols) as full SVG source in a
--fresh `files.zip`, same drop location as before (`artifacts/files.zip` via the operator).
--The operator re-runs the audit + minify, installs it to
--`src/spool/web/assets/icons/tools.svg`, and runs `python3 -m unittest discover -s tests` —
--`test_icon_pack_sprites_and_widget_icons` already whitelists `t-wrench`, so no test change
--is needed. DASH-004 then flips from `needs-review` to `done`.
-diff --git a/docs/reports/DASH-004-vibe-asset-packs.md b/docs/reports/DASH-004-vibe-asset-packs.md
-deleted file mode 100644
-index c9b3431..0000000
---- a/docs/reports/DASH-004-vibe-asset-packs.md
-+++ /dev/null
-@@ -1,145 +0,0 @@
--# DASH-004 — Process designer Pack A/B/D asset delivery: installed and complete (27/27 Pack-A ids)
--
--- **Task:** DASH-004 (process `artifacts/files.zip` per `docs/prompts/DASH-004-PROCESS-ASSETS.md`)
--- **Agent:** vibe · **Date:** 2026-11-30 · **Branch/worktree:** `task/DASH-004` @ `../spool-DASH-004` (from master `34d626e`)
--- **Status:** `done` — all 27 Pack-A ids delivered and installed; `docs/tasks/status.md` row DASH-004; decision addenda under **[D-12]**; patch `patch/DASH-004-vibe-asset-packs.patch`
--
--## Executive Summary
--
--Audited all 12 delivered SVGs in `artifacts/files.zip` (gitignored; `/mnt/user-data/outputs/` was not present on this machine, so the zip named by the process prompt was audited) against `docs/specs/brand-assets-roadmap.md` + the DASH-002 contract. Round 1: one violation — `tools.svg` (Pack A) carried **26 of the 27 roadmap `t-*` ids (`t-wrench` missing)**; per the process prompt the delivery was first held (commit `7e1b025`), then the operator authorized proceeding with 26, and all 12 files were minified (comments + C2PA provenance stripped, whitespace collapsed, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/`. Round 2: the designer redelivered the zip with a **27-symbol `tools.svg`** — audited clean (below) — installed, test tightened to assert all 27 roadmap ids, and DASH-004 is now **`done`**. `assets/brand/` untouched; zips stay in gitignored `artifacts/`. Tests green (92/92), design bundle regenerated (preview lists 40 glyphs), dashboard smoke-tested.
--
--## Audit findings
--
--Method: each file XML-parsed (raw and minified) with ElementTree; symbol ids/attributes extracted; hex colors checked against the DASH-002 palette table; scans for `<script>`, `<text>`, `<image>`, event handlers, external/protocol-relative hrefs, remote URLs.
--
--| File | Raw → min (bytes) | Result |
--| :--- | :--- | :--- |
--| `tools.svg` (Pack A) | 14369 → 6594 (round 1) / 14686 → 6911 (round 2) | Round 1: **26/27 ids — `t-wrench` missing** (the one violation; operator approved proceeding). Round 2: **27/27 — complete**. All 27 symbols conform: `viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"` round caps/joins; root `style="display:none"`; currentColor-only. ≤ 8 KB sprite budget OK |
--| `empty-drafts` / `empty-leeches` / `offline` / `error` × dark/light (Pack D) | 8508–8859 → 733–1084 ea | OK: `viewBox="0 0 240 160"`, `role="img"` + `aria-label` + `<title>`, transparent bg, palette-only hexes; `error-*` uses `--bad` (`#e06c5b`/`#dc2626`) for the snapped thread |
--| `icon.svg`, `icon-alert.svg`, `icon-offline.svg` (Pack B) | 8191/8292/8366 → 416/517/591 | OK: 24×24 (`width`/`height` + `viewBox`), `role="img"` + `<title>`, **no `<use>`, no `<g>`, no transforms, no `currentColor`** — flat palette hexes (Qt-safe), dark-only palette (bar is dark-only today); alert = `--bad` dot, offline = dimmed mark + × |
--
--Hard rules across all 12 files: no `<script>`/`<text>`/`<image>`/event handlers/external hrefs; **every hex is in the DASH-002 palette table and loom's vermilion `#E2552D` appears nowhere**; C2PA `<metadata><c2pa:manifest>` provenance blocks stripped at minify (mandatory — `test_no_remote_urls_in_assets` rejects non-`w3.org` URLs). Budgets after minify: `tools.svg` 6,911 B installed (round 2; round 1 was 6,594 B) ≤ 8 KB; whole `assets/` tree ≈ 25 KB ≤ 60 KB.
--
--Round-2 audit of the redelivered `tools.svg`: id set == the full 27-id roadmap Pack A set, first 26 symbols **byte-identical** to round 1, `t-wrench` appended last with the full contract attrs and **no fill/stroke overrides** (no new deviation); currentColor-only (no hexes), no script/`<text>`/hrefs/comments, well-formed XML, root `style="display:none"`, 6,912 B ≤ 8 KB (the outer raw copy in the zip carried a re-attached C2PA block — stripped by the minify step, exactly as designed; `minify(raw)` differs from the designer's clean copy by one trailing byte).
--
--Non-blocking inner-element deviations in `tools.svg` (symbol-level contract intact; reported, not patched): `t-occlusion` `<rect fill="currentColor">` mask, `t-hub` `<path stroke-width="3.4">` dots — deliberate 13 px legibility choices flagged by the designer.
--
--## Implementation details (what changed)
--
--- **Install:** 12 minified SVGs — 9 → `src/spool/web/assets/icons/` (`tools.svg`, `empty-drafts-{dark,light}`, `empty-leeches-{dark,light}`, `offline-{dark,light}`, `error-{dark,light}`), 3 → `omarchy/local.anki/` (`icon.svg`, `icon-alert.svg`, `icon-offline.svg`). No existing file overwritten; `assets/brand/` frozen.
--- **`tests/test_dashboard.py`** — new `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/` (brand + icons); asserts **all 27 roadmap `t-*` ids** exist with `viewBox="0 0 24 24"` + full glyph contract attrs and that no non-roadmap id appears (round 1 asserted the 26 delivered ids with `t-wrench` as documented gap; tightened to all 27 after the round-2 delivery); asserts the 4 Pack D 240×160 dark/light pairs; asserts roadmap budgets (sprite ≤ 8 KB, `assets/` tree ≤ 60 KB); asserts the 3 widget icons exist, parse, are 24×24 and flat (no `<use>`/transform/`currentColor`). The existing remote-URL scan covers the new files automatically (rglobs `web/`).
--- **`scripts/apc-bundle.sh`** — `PROFILE_DEV` lists the 12 new files (dev bundles stay representative); running it also auto-refreshed `docs/context/repo-tree.txt` (new `assets/icons/`, widget icons, this report/patch, plus pre-existing REV-003 drift).
--- **Packaging:** no change needed — hatchling `packages = ["src/spool"]` ships all of `web/assets/` in the wheel; `test_packaging.py` green.
--- **Docs:** `docs/tasks/status.md` DASH-004 → `done`; three **[D-12]** addenda in `docs/decisions/decision-log.md` (blocked audit, operator-authorized install, round-2 `t-wrench` completion).
--
--## Neon round-7 review (gemini neon, web) — verdict APPROVE, cleanup applied
--
--Review bundle: `artifacts/review/dash-004/` (`REVIEW-PROMPT.md` + `spool-dash004-context.txt`).
--Verdicts: assets PASS, serving PASS, process PASS; tests / packaging / docs PASS WITH MINOR GAPS; overall **APPROVE — safe to merge after minor cleanup**. All six findings fixed in this branch:
--
--1. `docs/context/repo-tree.txt` omitted `docs/prompts/DASH-004-ADD-T-WRENCH.md` → `repo-tree.txt` regenerated via `./scripts/apc-bundle.sh dev`.
--2. Hygiene scan now covers `omarchy/local.anki/*.svg` (outside `web/`) and additionally rejects `<text`/`<foreignObject`/`#e2552d` in every scanned SVG (`test_no_remote_urls_in_assets`).
--3. `test_static_assets_served` now GETs `/assets/icons/tools.svg` (asserts `image/svg+xml` + `id="t-wrench"`) and `/assets/icons/empty-drafts-dark.svg` — no longer reliant on a manual smoke.
--4. Stale round-1 lines in this report (sprite size, status/addenda count) corrected.
--5. `docs/context/complete-context.md` + `docs/guide/USER-GUIDE.md`: test count 91 → 92.
--6. `scripts/design-bundle.sh` generated README generalized: frozen `assets/brand/` vs extensible `assets/icons/` packs.
--
--Pass 2 (deeper symbol-by-symbol audit) re-confirmed **APPROVE** and added three low/info findings, also fixed in this branch: duplicate `<symbol>` ids now fail the test (`len(sym_list) == len(symbols) == len(ROADMAP_T)`); the SVG hygiene scan additionally rejects `<style`, `data:`/`javascript:` URIs (alongside the round-7 `<text`/`<foreignObject`/`#e2552d`); Pack B widget-icon checks now also assert no `<g>`; and the `design-bundle.sh` preview page now renders Pack D illustrations on both dark and light panes plus `.ok`/`.bad` sprite rows (`preview: 40 glyphs in 2 sprites, 8 illustrations`).
--
--Also resolved neon's `unverifiable-here` wheel item locally: `uv build --wheel` → `spool-0.1.0-py3-none-any.whl` contains all 9 `spool/web/assets/icons/*.svg` (and all 9 brand files) — `packages = ["src/spool"]` ships the new dir with no packaging change. Neon's two operator questions: (a) wiring Pack B into `BarWidget.qml` / Pack D into `app.js` empty states is **not** done — proposed as a DASH-005 follow-up for the operator to schedule (assets are installed-ready, `BarWidget.qml` still renders a Nerd Font glyph); (b) DASH-004 stays as **D-12 addenda** (the reserved slot for this task chain) — renumber at merge if the APC prefers, per the existing note.
--
--## Neon round-8 (FINAL, merge gate) — verdict MERGE WITH NOTES
--
--Final review bundle: `artifacts/review/dash-004-final/` (`REVIEW-PROMPT.md` + `spool-dash004-final-context.txt`, snapshot @ `89eefbd`). All 9 round-7 findings verified fixed; assets/tests/serving/tooling PASS. Three info findings, all addressed here: the two stale report lines above, and `complete-context.md` §6 now says Packs A/B/D done (C/E/F future). Neon's optional test gaps (`url(//…)` presentation-attr case, `role="img"`/`<title>` pinning on Pack B/D) deferred to when Packs C/E/F land — no change for merge. Merge-conflict guidance for the operator (branch forks from `34d626e`, master at `6b32b12`): shared-doc conflicts expected in `status.md` / `repo-tree.txt` / `complete-context.md` / `USER-GUIDE.md` — keep both sides' rows, regenerate `repo-tree.txt`, re-run the suite post-merge and re-stamp the true combined test count. Neon's `unverifiable-here` brand-SVG regex question is covered locally: `test_no_remote_urls_in_assets` scans `web/**/*.svg` incl. `assets/brand/*` and the suite is 92/92 OK. Open follow-up proposed for the operator: **DASH-005** — wire Pack B icons into `BarWidget.qml` and Pack D empty/offline/error illustrations into `app.js` (assets installed, currently unwired).
--
--## Verification & test evidence
--
--- `python3 -m unittest discover -s tests` on `task/DASH-004`: **Ran 92 tests — OK** (was 91; +1 new test; includes remote-URL scan over the new SVGs). Re-run after the round-2 `tools.svg` swap with the tightened 27-id assertion: still **92/92 OK**.
--- `./scripts/design-bundle.sh` → regenerated after cleanup; generator prints `preview: 40 glyphs in 2 sprites, 8 illustrations` and `reference/brand-preview.html` lists all 27 `#t-*` ids (incl. `#t-wrench`) + 13 `#i-*` plus the 8 Pack D illustrations on dark/light panes.
--- `./scripts/apc-bundle.sh dev` → dev bundle (91 files) contains all 12 new assets; `repo-tree.txt` refreshed.
--- Live smoke: `PYTHONPATH=src python3 -m spool.dashboard` → `/` 200 `text/html`, `/assets/icons/tools.svg` 200 `image/svg+xml` (round 2: served body contains `id="t-wrench"`), `/assets/icons/empty-drafts-dark.svg` 200 svg, `/app.js` 200 js, `/assets/..%2f..%2fpyproject.toml` 404 (traversal guard intact).
--- `python3 scripts/validate-report.py docs/reports/DASH-004-vibe-asset-packs.md --require-patch` → PASSED.
--- Wheel packaging (neon `unverifiable-here`, resolved locally): `uv build --wheel` → all 9 `assets/icons/*.svg` present in `spool-0.1.0-py3-none-any.whl`.
--- No `app.js`/`index.html` changes — nothing references `t-*` yet (expected per prompt).
--
--## Round-2 resolution (t-wrench → done)
--
--Designer prompt `docs/prompts/DASH-004-ADD-T-WRENCH.md` was sent; the redelivered zip's 27-symbol `tools.svg` passed the full audit (see above), was minified and installed, the test was tightened to assert all 27 roadmap ids, the suite (92/92), bundle (40 glyphs) and server smoke were re-run, and status flipped `needs-review` → `done`.
--
--## Git diff (round 2; tracked modifications — verbatim `git diff` with index lines)
--
--```diff
--diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
--index 32ce61a..c3e5bd1 100644
----- i/docs/decisions/decision-log.md
--+++ w/docs/decisions/decision-log.md
--@@ -119,6 +119,7 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
-- - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
-- - **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
-- - **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
--+- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
-- - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
-- 
-- ---
--diff --git i/docs/tasks/status.md w/docs/tasks/status.md
--index 29a7361..557bc8b 100644
----- i/docs/tasks/status.md
--+++ w/docs/tasks/status.md
--@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
-- | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
-- | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
-- | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
---| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `needs-review` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Pack A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 14.9 KB): `tools.svg` + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. new `test_icon_pack_sprites_and_widget_icons`; design-bundle preview lists 39 glyphs (13 `i-*` + 26 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg. **needs-review** only for `t-wrench` (26/27 Pack-A ids delivered; designer to append it per extend-by-adding rule, then → `done`); see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
--+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
-- | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
-- | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
-- | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
--diff --git i/src/spool/web/assets/icons/tools.svg w/src/spool/web/assets/icons/tools.svg
--index b56d206..682bea9 100644
----- i/src/spool/web/assets/icons/tools.svg
--+++ w/src/spool/web/assets/icons/tools.svg
--@@ -1 +1 @@
---<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol></svg>
--\ No newline at end of file
--+<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
--\ No newline at end of file
--diff --git i/tests/test_dashboard.py w/tests/test_dashboard.py
--index 130760d..0f46687 100644
----- i/tests/test_dashboard.py
--+++ w/tests/test_dashboard.py
--@@ -345,21 +345,20 @@ class WebAssetTests(unittest.TestCase):
--         for f in svgs:
--             root = ET.fromstring(f.read_text(encoding="utf-8"))
--             self.assertEqual(root.tag, NS + "svg", f.name)
---        # Pack A sprite — ids from docs/specs/brand-assets-roadmap.md. t-wrench is a
---        # known gap (designer delivered 26/27; operator approved proceeding, tracked in
---        # status.md + D-12 addendum); the sprite may only grow by adding roadmap ids.
--+        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
--+        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
--+        # grow by adding roadmap ids, never rename/remove).
--         ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
--                      "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
--                      "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
--                      "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
--                      "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
---        DELIVERED_T = [i for i in ROADMAP_T if i != "t-wrench"]
--         tools = assets / "icons" / "tools.svg"
--         self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
--         root = ET.fromstring(tools.read_text(encoding="utf-8"))
--         self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
--         symbols = {s.get("id"): s for s in root.iter(NS + "symbol")}
---        for tid in DELIVERED_T:
--+        for tid in ROADMAP_T:
--             self.assertIn(tid, symbols, tid)
--             s = symbols[tid]
--             self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
--```
--
--New files added by the same commit (full contents in `patch/DASH-004-vibe-asset-packs.patch`): `src/spool/web/assets/icons/` — `tools.svg`, `empty-drafts-dark.svg`, `empty-drafts-light.svg`, `empty-leeches-dark.svg`, `empty-leeches-light.svg`, `offline-dark.svg`, `offline-light.svg`, `error-dark.svg`, `error-light.svg`; `omarchy/local.anki/` — `icon.svg`, `icon-alert.svg`, `icon-offline.svg`.
--
--## Items flagged for APC AI attention
--
--1. ~~`t-wrench` gap~~ — **resolved in round 2**: 27/27 Pack-A ids delivered, audited, installed; status `done`.
--2. **Inner-element deviations** (`t-occlusion` filled rect, `t-hub` stroke-width 3.4) — decide whether the glyph contract should formally allow per-element overrides (cf. DASH-002's `i-dot` exception) or pull them back to 1.8/none.
--3. The design bundle lacked `brand-notes.md`; palette audited against the DASH-002 prompt table (identical to `src/spool/web/assets/brand/brand-notes.md`). Bundle README "What to deliver" described round one only — **fixed in `8740f53`**: it now separates the frozen `assets/brand/` contract from the extensible `assets/icons/` packs.
--4. `BarWidget.qml` does not reference `icon*.svg` yet (renders a nerd-font glyph + text); Pack B is installed-ready for the future widget state icons (FUT-010 follow-up).
 diff --git a/docs/tasks/status.md b/docs/tasks/status.md
-index feb8d90..856a611 100644
+index 9d8c626..856a611 100644
 --- a/docs/tasks/status.md
 +++ b/docs/tasks/status.md
-@@ -71,12 +71,13 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
- | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
- | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
- | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
--| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
-+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
- | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
- | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
+@@ -77,6 +77,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
  | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
  | REV-004 | Apply neon round-4 review (stale anki-mod, sync atomicity, capture/summrize human-gate, tier epsilon callers, offline schema in core, script/test hardening) | `done` | 101/101 tests OK; decision **D-16**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-004-vibe-neon-round4-fixes.md) |
  | REV-005 | Apply neon round-5 review (capture bootstrap blocker, replaces-nid allowlist, append metadata stamping, suspended-leech visibility, --- escaping, \x1f deck names, MCP url/db_path guards, AF-name tier routing) | `done` | 114/114 tests OK; decision **D-17**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-005-vibe-neon-round5-fixes.md) |
@@ -375,797 +79,11 @@ index feb8d90..856a611 100644
  | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
  
  ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
-diff --git a/omarchy/local.anki/icon-alert.svg b/omarchy/local.anki/icon-alert.svg
-deleted file mode 100644
-index 8615402..0000000
---- a/omarchy/local.anki/icon-alert.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: leech or retention alert"><title>spool: leech or retention alert</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><circle cx="21" cy="3.2" r="2.8" fill="#e06c5b"/></svg>
-\ No newline at end of file
-diff --git a/omarchy/local.anki/icon-offline.svg b/omarchy/local.anki/icon-offline.svg
-deleted file mode 100644
-index e545d7b..0000000
---- a/omarchy/local.anki/icon-offline.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: AnkiConnect unreachable"><title>spool: AnkiConnect unreachable</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#9a917f" fill-opacity=".55"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><path d="M19 1.2l4 4M23 1.2l-4 4" stroke="#9a917f" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg>
-\ No newline at end of file
-diff --git a/omarchy/local.anki/icon.svg b/omarchy/local.anki/icon.svg
-deleted file mode 100644
-index ce50a7c..0000000
---- a/omarchy/local.anki/icon.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool"><title>spool</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/></svg>
-\ No newline at end of file
-diff --git a/patch/DASH-004-vibe-asset-packs.patch b/patch/DASH-004-vibe-asset-packs.patch
-deleted file mode 100644
-index 831a19f..0000000
---- a/patch/DASH-004-vibe-asset-packs.patch
-+++ /dev/null
-@@ -1,730 +0,0 @@
--diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
--index e16508f..8a5ccce 100644
----- a/docs/context/complete-context.md
--+++ b/docs/context/complete-context.md
--@@ -65,7 +65,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
-- | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
-- | `hub.py` | `spool-hub` | fzf command palette over all tools |
-- 
---- **`tests/`**: hermetic unittest suite (91 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
--+- **`tests/`**: hermetic unittest suite (92 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
-- - **`docs/`**: context, tasks, decisions, reports, guides, specs.
-- - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`).
-- 
--@@ -148,7 +148,7 @@ This project is coordinated by Luke relaying work between two distinct entities:
--   (FUT-011), loom hook (FUT-001), image occlusion (FUT-002), plus the
--   dashboard pair: `spool-dashboard` (web, :8090) + `spool-tui` (curses) with
--   designer brand art (DASH-001…004). Open: FUT-004 polyglot audio models,
---  DASH-004 future asset packs.
--+  DASH-004 Packs A/B/D done; future packs C/E/F.
-- - **Deployment:** `~/.local/bin/*` symlinks track the master checkout via
--   `scripts/install-bin.sh` (all task branches are merged; 25 `spool-*` commands
--   + `anki-*` aliases on PATH). `pip install -e .` is PEP 668-blocked on this
--diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
--index 5eda056..40aa29e 100644
----- a/docs/context/repo-tree.txt
--+++ b/docs/context/repo-tree.txt
--@@ -23,6 +23,8 @@
-- │   │   └── USER-GUIDE.md
-- │   ├── prompts
-- │   │   ├── DASH-002-WEB-ASSETS-PROMPT.md
--+│   │   ├── DASH-004-ADD-T-WRENCH.md
--+│   │   ├── DASH-004-PROCESS-ASSETS.md
-- │   │   ├── STANDALONE-ADOPTION-PROMPT.md
-- │   │   └── STANDALONE-PROMPT-TEMPLATE.md
-- │   ├── reports
--@@ -30,6 +32,7 @@
-- │   │   ├── DASH-002-claude-brand-graphics.md
-- │   │   ├── DASH-002-vibe-asset-prompt.md
-- │   │   ├── DASH-003-vibe-web-asset-pipeline.md
--+│   │   ├── DASH-004-vibe-asset-packs.md
-- │   │   ├── DASH-004-vibe-future-assets-spec.md
-- │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
-- │   │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.md
--@@ -44,6 +47,7 @@
-- │   │   ├── PROF-001-gemini-study-profiles.md
-- │   │   ├── REV-001-vibe-neon-review-fixes.md
-- │   │   ├── REV-002-vibe-neon-round2-fixes.md
--+│   │   ├── REV-003-vibe-neon-round3-fixes.md
-- │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
-- │   │   └── TASK-TEMPLATE.md
-- │   ├── specs
--@@ -61,12 +65,16 @@
-- │   └── anki-binds.lua
-- ├── omarchy
-- │   └── local.anki
---│       └── BarWidget.qml
--+│       ├── BarWidget.qml
--+│       ├── icon-alert.svg
--+│       ├── icon-offline.svg
--+│       └── icon.svg
-- ├── patch
-- │   ├── DASH-001-vibe-dashboard-tui.patch
-- │   ├── DASH-002-claude-brand-graphics.patch
-- │   ├── DASH-002-vibe-asset-prompt.patch
-- │   ├── DASH-003-vibe-web-asset-pipeline.patch
--+│   ├── DASH-004-vibe-asset-packs.patch
-- │   ├── DASH-004-vibe-future-assets-spec.patch
-- │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
-- │   ├── DOCS-002-vibe-dashboard-tui-usage-docs.patch
--@@ -81,6 +89,7 @@
-- │   ├── PROF-001-gemini-study-profiles.patch
-- │   ├── REV-001-vibe-neon-review-fixes.patch
-- │   ├── REV-002-vibe-neon-round2-fixes.patch
--+│   ├── REV-003-vibe-neon-round3-fixes.patch
-- │   └── SCRAPE-001-gemini-summrize-scraper.patch
-- ├── scripts
-- │   ├── apc-bundle.sh
--@@ -104,16 +113,26 @@
-- │       │   └── tiers.py
-- │       ├── web
-- │       │   ├── assets
---│       │   │   └── brand
---│       │   │       ├── brand-notes.md
---│       │   │       ├── favicon-dark.svg
---│       │   │       ├── favicon-light.svg
---│       │   │       ├── glyphs.svg
---│       │   │       ├── icon-dark.svg
---│       │   │       ├── icon-light.svg
---│       │   │       ├── logo-dark.svg
---│       │   │       ├── logo-light.svg
---│       │   │       └── og-image.svg
--+│       │   │   ├── brand
--+│       │   │   │   ├── brand-notes.md
--+│       │   │   │   ├── favicon-dark.svg
--+│       │   │   │   ├── favicon-light.svg
--+│       │   │   │   ├── glyphs.svg
--+│       │   │   │   ├── icon-dark.svg
--+│       │   │   │   ├── icon-light.svg
--+│       │   │   │   ├── logo-dark.svg
--+│       │   │   │   ├── logo-light.svg
--+│       │   │   │   └── og-image.svg
--+│       │   │   └── icons
--+│       │   │       ├── empty-drafts-dark.svg
--+│       │   │       ├── empty-drafts-light.svg
--+│       │   │       ├── empty-leeches-dark.svg
--+│       │   │       ├── empty-leeches-light.svg
--+│       │   │       ├── error-dark.svg
--+│       │   │       ├── error-light.svg
--+│       │   │       ├── offline-dark.svg
--+│       │   │       ├── offline-light.svg
--+│       │   │       └── tools.svg
-- │       │   ├── app.js
-- │       │   ├── index.html
-- │       │   └── styles.css
--diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
--index af1d64e..c3e5bd1 100644
----- a/docs/decisions/decision-log.md
--+++ b/docs/decisions/decision-log.md
--@@ -117,6 +117,9 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
-- - **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.
-- 
-- - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
--+- **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
--+- **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
--+- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
-- - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
-- 
-- ---
--diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
--index 102affb..815830a 100644
----- a/docs/guide/USER-GUIDE.md
--+++ b/docs/guide/USER-GUIDE.md
--@@ -200,5 +200,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
-- ## 6. Testing
-- 
-- ```bash
---python3 -m unittest discover -s tests -v    # 91 tests, hermetic (mock servers + fixture DBs)
--+python3 -m unittest discover -s tests -v    # 92 tests, hermetic (mock servers + fixture DBs)
-- ```
--diff --git a/docs/prompts/DASH-004-ADD-T-WRENCH.md b/docs/prompts/DASH-004-ADD-T-WRENCH.md
--new file mode 100644
--index 0000000..9cf9e2a
----- /dev/null
--+++ b/docs/prompts/DASH-004-ADD-T-WRENCH.md
--@@ -0,0 +1,54 @@
--+# Standalone prompt — DASH-004 follow-up: add the missing `t-wrench` glyph to Pack A
--+
--+> For the external designer agent (Claude). Self-contained; the repo files named
--+> below are the authoritative contracts. This is the **only** open item from the
--+> DASH-004 Pack A/B/D delivery (audit report:
--+> `docs/reports/DASH-004-vibe-asset-packs.md`, status `needs-review`).
--+
--+## What happened
--+
--+You delivered 12 SVGs (Pack A sprite `tools.svg`, Pack D empty-state illustrations,
--+Pack B widget icons). Pack B and Pack D passed the audit and are installed.
--+`tools.svg` passed every check **except one**: the Pack A table in
--+`docs/specs/brand-assets-roadmap.md` lists **27** `t-*` symbol ids and your sprite has
--+**26** — `t-wrench` is missing.
--+
--+## What to deliver
--+
--+One new symbol **appended** to `tools.svg` — nothing else changes:
--+
--+- `<symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">…</symbol>`
--+- Depicts a **wrench** (alt icon for the doctor tab). Geometric, single-stroke style
--+  like the other 26 symbols — look at `t-gear`, `t-plus`, `t-edit` in your sprite.
--+- Designed to read at **13 px**: no hairlines — effective stroke ≥ ~1.5 px at the 24 px
--+  viewBox, no detail thinner than that.
--+- Keep the sprite **currentColor-only** (no hex fills) — glyphs inherit tab/status colors.
--+- If an inner element must override fill/stroke-width for legibility, say so in your
--+  reply (two existing symbols do this and were accepted as documented deviations).
--+
--+## Hard rules (unchanged from the DASH-002 brief)
--+
--+1. SVG 1.1 only; `xmlns` required; no `<script>`, no external `href`/`xlink:href`, no
--+   embedded rasters, no webfonts, no `<text>` in icons.
--+2. Sprite root keeps `style="display:none"`.
--+3. **Extend by adding only** — never rename, reorder, or remove the existing 26 ids.
--+4. The minified sprite must stay ≤ 8 KB (currently 6.6 KB — ample room). Strip comments
--+   and any C2PA `<metadata>` provenance block; round coordinates to 3 decimals.
--+5. Never loom's vermilion `#E2552D`. If you use any hex at all, only the spool palette
--+   table in `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (the sprite should not need any).
--+
--+## Where the reference material is
--+
--+Regenerate the design bundle from the repo (`./scripts/design-bundle.sh`) — it now ships
--+your installed art at `spool-web/assets/icons/tools.svg` (append to that file),
--+`prompt/FUTURE-ASSETS-SPEC.md` (the Pack A table with all 27 ids), and
--+`prompt/DASH-002-WEB-ASSETS-PROMPT.md` (style rules + palette).
--+
--+## How to deliver
--+
--+Return the **complete updated `tools.svg`** (all 27 symbols) as full SVG source in a
--+fresh `files.zip`, same drop location as before (`artifacts/files.zip` via the operator).
--+The operator re-runs the audit + minify, installs it to
--+`src/spool/web/assets/icons/tools.svg`, and runs `python3 -m unittest discover -s tests` —
--+`test_icon_pack_sprites_and_widget_icons` already whitelists `t-wrench`, so no test change
--+is needed. DASH-004 then flips from `needs-review` to `done`.
--diff --git a/docs/reports/DASH-004-vibe-asset-packs.md b/docs/reports/DASH-004-vibe-asset-packs.md
--new file mode 100644
--index 0000000..c9b3431
----- /dev/null
--+++ b/docs/reports/DASH-004-vibe-asset-packs.md
--@@ -0,0 +1,145 @@
--+# DASH-004 — Process designer Pack A/B/D asset delivery: installed and complete (27/27 Pack-A ids)
--+
--+- **Task:** DASH-004 (process `artifacts/files.zip` per `docs/prompts/DASH-004-PROCESS-ASSETS.md`)
--+- **Agent:** vibe · **Date:** 2026-11-30 · **Branch/worktree:** `task/DASH-004` @ `../spool-DASH-004` (from master `34d626e`)
--+- **Status:** `done` — all 27 Pack-A ids delivered and installed; `docs/tasks/status.md` row DASH-004; decision addenda under **[D-12]**; patch `patch/DASH-004-vibe-asset-packs.patch`
--+
--+## Executive Summary
--+
--+Audited all 12 delivered SVGs in `artifacts/files.zip` (gitignored; `/mnt/user-data/outputs/` was not present on this machine, so the zip named by the process prompt was audited) against `docs/specs/brand-assets-roadmap.md` + the DASH-002 contract. Round 1: one violation — `tools.svg` (Pack A) carried **26 of the 27 roadmap `t-*` ids (`t-wrench` missing)**; per the process prompt the delivery was first held (commit `7e1b025`), then the operator authorized proceeding with 26, and all 12 files were minified (comments + C2PA provenance stripped, whitespace collapsed, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/`. Round 2: the designer redelivered the zip with a **27-symbol `tools.svg`** — audited clean (below) — installed, test tightened to assert all 27 roadmap ids, and DASH-004 is now **`done`**. `assets/brand/` untouched; zips stay in gitignored `artifacts/`. Tests green (92/92), design bundle regenerated (preview lists 40 glyphs), dashboard smoke-tested.
--+
--+## Audit findings
--+
--+Method: each file XML-parsed (raw and minified) with ElementTree; symbol ids/attributes extracted; hex colors checked against the DASH-002 palette table; scans for `<script>`, `<text>`, `<image>`, event handlers, external/protocol-relative hrefs, remote URLs.
--+
--+| File | Raw → min (bytes) | Result |
--+| :--- | :--- | :--- |
--+| `tools.svg` (Pack A) | 14369 → 6594 (round 1) / 14686 → 6911 (round 2) | Round 1: **26/27 ids — `t-wrench` missing** (the one violation; operator approved proceeding). Round 2: **27/27 — complete**. All 27 symbols conform: `viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"` round caps/joins; root `style="display:none"`; currentColor-only. ≤ 8 KB sprite budget OK |
--+| `empty-drafts` / `empty-leeches` / `offline` / `error` × dark/light (Pack D) | 8508–8859 → 733–1084 ea | OK: `viewBox="0 0 240 160"`, `role="img"` + `aria-label` + `<title>`, transparent bg, palette-only hexes; `error-*` uses `--bad` (`#e06c5b`/`#dc2626`) for the snapped thread |
--+| `icon.svg`, `icon-alert.svg`, `icon-offline.svg` (Pack B) | 8191/8292/8366 → 416/517/591 | OK: 24×24 (`width`/`height` + `viewBox`), `role="img"` + `<title>`, **no `<use>`, no `<g>`, no transforms, no `currentColor`** — flat palette hexes (Qt-safe), dark-only palette (bar is dark-only today); alert = `--bad` dot, offline = dimmed mark + × |
--+
--+Hard rules across all 12 files: no `<script>`/`<text>`/`<image>`/event handlers/external hrefs; **every hex is in the DASH-002 palette table and loom's vermilion `#E2552D` appears nowhere**; C2PA `<metadata><c2pa:manifest>` provenance blocks stripped at minify (mandatory — `test_no_remote_urls_in_assets` rejects non-`w3.org` URLs). Budgets after minify: `tools.svg` 6,911 B installed (round 2; round 1 was 6,594 B) ≤ 8 KB; whole `assets/` tree ≈ 25 KB ≤ 60 KB.
--+
--+Round-2 audit of the redelivered `tools.svg`: id set == the full 27-id roadmap Pack A set, first 26 symbols **byte-identical** to round 1, `t-wrench` appended last with the full contract attrs and **no fill/stroke overrides** (no new deviation); currentColor-only (no hexes), no script/`<text>`/hrefs/comments, well-formed XML, root `style="display:none"`, 6,912 B ≤ 8 KB (the outer raw copy in the zip carried a re-attached C2PA block — stripped by the minify step, exactly as designed; `minify(raw)` differs from the designer's clean copy by one trailing byte).
--+
--+Non-blocking inner-element deviations in `tools.svg` (symbol-level contract intact; reported, not patched): `t-occlusion` `<rect fill="currentColor">` mask, `t-hub` `<path stroke-width="3.4">` dots — deliberate 13 px legibility choices flagged by the designer.
--+
--+## Implementation details (what changed)
--+
--+- **Install:** 12 minified SVGs — 9 → `src/spool/web/assets/icons/` (`tools.svg`, `empty-drafts-{dark,light}`, `empty-leeches-{dark,light}`, `offline-{dark,light}`, `error-{dark,light}`), 3 → `omarchy/local.anki/` (`icon.svg`, `icon-alert.svg`, `icon-offline.svg`). No existing file overwritten; `assets/brand/` frozen.
--+- **`tests/test_dashboard.py`** — new `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/` (brand + icons); asserts **all 27 roadmap `t-*` ids** exist with `viewBox="0 0 24 24"` + full glyph contract attrs and that no non-roadmap id appears (round 1 asserted the 26 delivered ids with `t-wrench` as documented gap; tightened to all 27 after the round-2 delivery); asserts the 4 Pack D 240×160 dark/light pairs; asserts roadmap budgets (sprite ≤ 8 KB, `assets/` tree ≤ 60 KB); asserts the 3 widget icons exist, parse, are 24×24 and flat (no `<use>`/transform/`currentColor`). The existing remote-URL scan covers the new files automatically (rglobs `web/`).
--+- **`scripts/apc-bundle.sh`** — `PROFILE_DEV` lists the 12 new files (dev bundles stay representative); running it also auto-refreshed `docs/context/repo-tree.txt` (new `assets/icons/`, widget icons, this report/patch, plus pre-existing REV-003 drift).
--+- **Packaging:** no change needed — hatchling `packages = ["src/spool"]` ships all of `web/assets/` in the wheel; `test_packaging.py` green.
--+- **Docs:** `docs/tasks/status.md` DASH-004 → `done`; three **[D-12]** addenda in `docs/decisions/decision-log.md` (blocked audit, operator-authorized install, round-2 `t-wrench` completion).
--+
--+## Neon round-7 review (gemini neon, web) — verdict APPROVE, cleanup applied
--+
--+Review bundle: `artifacts/review/dash-004/` (`REVIEW-PROMPT.md` + `spool-dash004-context.txt`).
--+Verdicts: assets PASS, serving PASS, process PASS; tests / packaging / docs PASS WITH MINOR GAPS; overall **APPROVE — safe to merge after minor cleanup**. All six findings fixed in this branch:
--+
--+1. `docs/context/repo-tree.txt` omitted `docs/prompts/DASH-004-ADD-T-WRENCH.md` → `repo-tree.txt` regenerated via `./scripts/apc-bundle.sh dev`.
--+2. Hygiene scan now covers `omarchy/local.anki/*.svg` (outside `web/`) and additionally rejects `<text`/`<foreignObject`/`#e2552d` in every scanned SVG (`test_no_remote_urls_in_assets`).
--+3. `test_static_assets_served` now GETs `/assets/icons/tools.svg` (asserts `image/svg+xml` + `id="t-wrench"`) and `/assets/icons/empty-drafts-dark.svg` — no longer reliant on a manual smoke.
--+4. Stale round-1 lines in this report (sprite size, status/addenda count) corrected.
--+5. `docs/context/complete-context.md` + `docs/guide/USER-GUIDE.md`: test count 91 → 92.
--+6. `scripts/design-bundle.sh` generated README generalized: frozen `assets/brand/` vs extensible `assets/icons/` packs.
--+
--+Pass 2 (deeper symbol-by-symbol audit) re-confirmed **APPROVE** and added three low/info findings, also fixed in this branch: duplicate `<symbol>` ids now fail the test (`len(sym_list) == len(symbols) == len(ROADMAP_T)`); the SVG hygiene scan additionally rejects `<style`, `data:`/`javascript:` URIs (alongside the round-7 `<text`/`<foreignObject`/`#e2552d`); Pack B widget-icon checks now also assert no `<g>`; and the `design-bundle.sh` preview page now renders Pack D illustrations on both dark and light panes plus `.ok`/`.bad` sprite rows (`preview: 40 glyphs in 2 sprites, 8 illustrations`).
--+
--+Also resolved neon's `unverifiable-here` wheel item locally: `uv build --wheel` → `spool-0.1.0-py3-none-any.whl` contains all 9 `spool/web/assets/icons/*.svg` (and all 9 brand files) — `packages = ["src/spool"]` ships the new dir with no packaging change. Neon's two operator questions: (a) wiring Pack B into `BarWidget.qml` / Pack D into `app.js` empty states is **not** done — proposed as a DASH-005 follow-up for the operator to schedule (assets are installed-ready, `BarWidget.qml` still renders a Nerd Font glyph); (b) DASH-004 stays as **D-12 addenda** (the reserved slot for this task chain) — renumber at merge if the APC prefers, per the existing note.
--+
--+## Neon round-8 (FINAL, merge gate) — verdict MERGE WITH NOTES
--+
--+Final review bundle: `artifacts/review/dash-004-final/` (`REVIEW-PROMPT.md` + `spool-dash004-final-context.txt`, snapshot @ `89eefbd`). All 9 round-7 findings verified fixed; assets/tests/serving/tooling PASS. Three info findings, all addressed here: the two stale report lines above, and `complete-context.md` §6 now says Packs A/B/D done (C/E/F future). Neon's optional test gaps (`url(//…)` presentation-attr case, `role="img"`/`<title>` pinning on Pack B/D) deferred to when Packs C/E/F land — no change for merge. Merge-conflict guidance for the operator (branch forks from `34d626e`, master at `6b32b12`): shared-doc conflicts expected in `status.md` / `repo-tree.txt` / `complete-context.md` / `USER-GUIDE.md` — keep both sides' rows, regenerate `repo-tree.txt`, re-run the suite post-merge and re-stamp the true combined test count. Neon's `unverifiable-here` brand-SVG regex question is covered locally: `test_no_remote_urls_in_assets` scans `web/**/*.svg` incl. `assets/brand/*` and the suite is 92/92 OK. Open follow-up proposed for the operator: **DASH-005** — wire Pack B icons into `BarWidget.qml` and Pack D empty/offline/error illustrations into `app.js` (assets installed, currently unwired).
--+
--+## Verification & test evidence
--+
--+- `python3 -m unittest discover -s tests` on `task/DASH-004`: **Ran 92 tests — OK** (was 91; +1 new test; includes remote-URL scan over the new SVGs). Re-run after the round-2 `tools.svg` swap with the tightened 27-id assertion: still **92/92 OK**.
--+- `./scripts/design-bundle.sh` → regenerated after cleanup; generator prints `preview: 40 glyphs in 2 sprites, 8 illustrations` and `reference/brand-preview.html` lists all 27 `#t-*` ids (incl. `#t-wrench`) + 13 `#i-*` plus the 8 Pack D illustrations on dark/light panes.
--+- `./scripts/apc-bundle.sh dev` → dev bundle (91 files) contains all 12 new assets; `repo-tree.txt` refreshed.
--+- Live smoke: `PYTHONPATH=src python3 -m spool.dashboard` → `/` 200 `text/html`, `/assets/icons/tools.svg` 200 `image/svg+xml` (round 2: served body contains `id="t-wrench"`), `/assets/icons/empty-drafts-dark.svg` 200 svg, `/app.js` 200 js, `/assets/..%2f..%2fpyproject.toml` 404 (traversal guard intact).
--+- `python3 scripts/validate-report.py docs/reports/DASH-004-vibe-asset-packs.md --require-patch` → PASSED.
--+- Wheel packaging (neon `unverifiable-here`, resolved locally): `uv build --wheel` → all 9 `assets/icons/*.svg` present in `spool-0.1.0-py3-none-any.whl`.
--+- No `app.js`/`index.html` changes — nothing references `t-*` yet (expected per prompt).
--+
--+## Round-2 resolution (t-wrench → done)
--+
--+Designer prompt `docs/prompts/DASH-004-ADD-T-WRENCH.md` was sent; the redelivered zip's 27-symbol `tools.svg` passed the full audit (see above), was minified and installed, the test was tightened to assert all 27 roadmap ids, the suite (92/92), bundle (40 glyphs) and server smoke were re-run, and status flipped `needs-review` → `done`.
--+
--+## Git diff (round 2; tracked modifications — verbatim `git diff` with index lines)
--+
--+```diff
--+diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
--+index 32ce61a..c3e5bd1 100644
--+--- i/docs/decisions/decision-log.md
--++++ w/docs/decisions/decision-log.md
--+@@ -119,6 +119,7 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
--+ - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
--+ - **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
--+ - **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
--++- **D-12 addendum (DASH-004 round 2 — `t-wrench` delivered, 2026-11-30, DONE):** the designer redelivered `artifacts/files.zip` with a 27-symbol `tools.svg` (clean 6,912-byte copy nested in the zip; the outer raw copy carried a re-attached C2PA block, stripped by the operator's minify step as designed). Audit: all 27 ids == the roadmap Pack A set, first 26 symbols byte-identical to round 1, `t-wrench` appended last with the full contract attrs and no fill/stroke overrides (no new deviation), currentColor-only, no script/text/href/comments, sprite 6.9 KB ≤ 8 KB. Installed (minified 6,911 B) to `src/spool/web/assets/icons/tools.svg`; `test_icon_pack_sprites_and_widget_icons` tightened to assert **all 27** roadmap ids. Verified: 92/92 tests OK, design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*` incl. `t-wrench`), `spool-dashboard` smoke `/` + `/assets/icons/tools.svg` → 200 `image/svg+xml`. DASH-004 → `done`. Report: `docs/reports/DASH-004-vibe-asset-packs.md`; designer prompt archived at `docs/prompts/DASH-004-ADD-T-WRENCH.md`.
--+ - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
--+ 
--+ ---
--+diff --git i/docs/tasks/status.md w/docs/tasks/status.md
--+index 29a7361..557bc8b 100644
--+--- i/docs/tasks/status.md
--++++ w/docs/tasks/status.md
--+@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
--+ | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
--+ | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
--+ | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
--+-| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `needs-review` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Pack A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 14.9 KB): `tools.svg` + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. new `test_icon_pack_sprites_and_widget_icons`; design-bundle preview lists 39 glyphs (13 `i-*` + 26 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg. **needs-review** only for `t-wrench` (26/27 Pack-A ids delivered; designer to append it per extend-by-adding rule, then → `done`); see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
--++| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
--+ | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
--+ | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
--+ | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
--+diff --git i/src/spool/web/assets/icons/tools.svg w/src/spool/web/assets/icons/tools.svg
--+index b56d206..682bea9 100644
--+--- i/src/spool/web/assets/icons/tools.svg
--++++ w/src/spool/web/assets/icons/tools.svg
--+@@ -1 +1 @@
--+-<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol></svg>
--+\ No newline at end of file
--++<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
--+\ No newline at end of file
--+diff --git i/tests/test_dashboard.py w/tests/test_dashboard.py
--+index 130760d..0f46687 100644
--+--- i/tests/test_dashboard.py
--++++ w/tests/test_dashboard.py
--+@@ -345,21 +345,20 @@ class WebAssetTests(unittest.TestCase):
--+         for f in svgs:
--+             root = ET.fromstring(f.read_text(encoding="utf-8"))
--+             self.assertEqual(root.tag, NS + "svg", f.name)
--+-        # Pack A sprite — ids from docs/specs/brand-assets-roadmap.md. t-wrench is a
--+-        # known gap (designer delivered 26/27; operator approved proceeding, tracked in
--+-        # status.md + D-12 addendum); the sprite may only grow by adding roadmap ids.
--++        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
--++        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
--++        # grow by adding roadmap ids, never rename/remove).
--+         ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
--+                      "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
--+                      "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
--+                      "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
--+                      "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
--+-        DELIVERED_T = [i for i in ROADMAP_T if i != "t-wrench"]
--+         tools = assets / "icons" / "tools.svg"
--+         self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
--+         root = ET.fromstring(tools.read_text(encoding="utf-8"))
--+         self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
--+         symbols = {s.get("id"): s for s in root.iter(NS + "symbol")}
--+-        for tid in DELIVERED_T:
--++        for tid in ROADMAP_T:
--+             self.assertIn(tid, symbols, tid)
--+             s = symbols[tid]
--+             self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
--+```
--+
--+New files added by the same commit (full contents in `patch/DASH-004-vibe-asset-packs.patch`): `src/spool/web/assets/icons/` — `tools.svg`, `empty-drafts-dark.svg`, `empty-drafts-light.svg`, `empty-leeches-dark.svg`, `empty-leeches-light.svg`, `offline-dark.svg`, `offline-light.svg`, `error-dark.svg`, `error-light.svg`; `omarchy/local.anki/` — `icon.svg`, `icon-alert.svg`, `icon-offline.svg`.
--+
--+## Items flagged for APC AI attention
--+
--+1. ~~`t-wrench` gap~~ — **resolved in round 2**: 27/27 Pack-A ids delivered, audited, installed; status `done`.
--+2. **Inner-element deviations** (`t-occlusion` filled rect, `t-hub` stroke-width 3.4) — decide whether the glyph contract should formally allow per-element overrides (cf. DASH-002's `i-dot` exception) or pull them back to 1.8/none.
--+3. The design bundle lacked `brand-notes.md`; palette audited against the DASH-002 prompt table (identical to `src/spool/web/assets/brand/brand-notes.md`). Bundle README "What to deliver" described round one only — **fixed in `8740f53`**: it now separates the frozen `assets/brand/` contract from the extensible `assets/icons/` packs.
--+4. `BarWidget.qml` does not reference `icon*.svg` yet (renders a nerd-font glyph + text); Pack B is installed-ready for the future widget state icons (FUT-010 follow-up).
--diff --git a/docs/tasks/status.md b/docs/tasks/status.md
--index 9fd8d18..557bc8b 100644
----- a/docs/tasks/status.md
--+++ b/docs/tasks/status.md
--@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
-- | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
-- | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
-- | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
---| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `open` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md) |
--+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `done` | Spec: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F; shipped in `design-bundle.sh` as `prompt/FUTURE-ASSETS-SPEC.md`); see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Packs A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 15.0 KB): `tools.svg` (27/27 `t-*` ids — `t-wrench` appended in the round-2 zip) + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. `test_icon_pack_sprites_and_widget_icons` (asserts all 27 roadmap ids + budgets + flat widget icons); design-bundle preview lists 40 glyphs (13 `i-*` + 27 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
-- | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
-- | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
-- | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
--diff --git a/omarchy/local.anki/icon-alert.svg b/omarchy/local.anki/icon-alert.svg
--new file mode 100644
--index 0000000..8615402
----- /dev/null
--+++ b/omarchy/local.anki/icon-alert.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: leech or retention alert"><title>spool: leech or retention alert</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><circle cx="21" cy="3.2" r="2.8" fill="#e06c5b"/></svg>
--\ No newline at end of file
--diff --git a/omarchy/local.anki/icon-offline.svg b/omarchy/local.anki/icon-offline.svg
--new file mode 100644
--index 0000000..e545d7b
----- /dev/null
--+++ b/omarchy/local.anki/icon-offline.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool: AnkiConnect unreachable"><title>spool: AnkiConnect unreachable</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#9a917f" fill-opacity=".55"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#9a917f"/><path d="M19 1.2l4 4M23 1.2l-4 4" stroke="#9a917f" stroke-width="1.8" stroke-linecap="round" fill="none"/></svg>
--\ No newline at end of file
--diff --git a/omarchy/local.anki/icon.svg b/omarchy/local.anki/icon.svg
--new file mode 100644
--index 0000000..ce50a7c
----- /dev/null
--+++ b/omarchy/local.anki/icon.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" role="img" aria-label="spool"><title>spool</title><path d="M5.6 6L15.2 8.4V11.44L5.6 9.04zM5.6 10.4L15.2 12.8V15.84L5.6 13.44zM5.6 14.8L15.2 17.2V20.24L5.6 17.84z" fill="#e0a458"/><rect x="2.8" y="4.4" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/><rect x="2.8" y="18.8" width="15.2" height="3.2" rx="1.6" fill="#e8e2d9"/></svg>
--\ No newline at end of file
--diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
--index 1e6b116..7642b4e 100755
----- a/scripts/apc-bundle.sh
--+++ b/scripts/apc-bundle.sh
--@@ -59,6 +59,9 @@ PROFILE_DEV=(
--   src/spool/loom_hook.py
--   src/spool/image_occlusion.py
--   omarchy/local.anki/BarWidget.qml
--+  omarchy/local.anki/icon.svg
--+  omarchy/local.anki/icon-alert.svg
--+  omarchy/local.anki/icon-offline.svg
--   src/spool/mcp_server.py
--   src/spool/dash_data.py
--   src/spool/dashboard.py
--@@ -75,6 +78,15 @@ PROFILE_DEV=(
--   src/spool/web/assets/brand/glyphs.svg
--   src/spool/web/assets/brand/og-image.svg
--   src/spool/web/assets/brand/brand-notes.md
--+  src/spool/web/assets/icons/tools.svg
--+  src/spool/web/assets/icons/empty-drafts-dark.svg
--+  src/spool/web/assets/icons/empty-drafts-light.svg
--+  src/spool/web/assets/icons/empty-leeches-dark.svg
--+  src/spool/web/assets/icons/empty-leeches-light.svg
--+  src/spool/web/assets/icons/offline-dark.svg
--+  src/spool/web/assets/icons/offline-light.svg
--+  src/spool/web/assets/icons/error-dark.svg
--+  src/spool/web/assets/icons/error-light.svg
--   docs/specs/phase4-core-architecture.md
--   docs/specs/brand-assets-roadmap.md
--   config/study-profiles.json
--diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
--index 494f249..73cd0b4 100755
----- a/scripts/design-bundle.sh
--+++ b/scripts/design-bundle.sh
--@@ -91,7 +91,7 @@ fi
-- 
-- # --- README for the designer ------------------------------------------------
-- cat >"$STAGE/README.md" <<'EOF'
---# spool dashboard — brand graphics brief (DASH-002)
--+# spool dashboard — design bundle (frozen brand + extensible icon packs)
-- 
-- Everything needed to design spool's dashboard brand assets.
-- 
--@@ -111,12 +111,14 @@ Everything needed to design spool's dashboard brand assets.
-- 
-- ## What to deliver
-- 
---Per the task prompt: brand files go in `spool-web/assets/brand/` (frozen contract,
---replace placeholders), future icon packs in `spool-web/assets/icons/`. The shipped
---brand art is already real (DASH-002 delivered):
---`logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
---`icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
---`brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
--+Two asset areas, different rules:
--+- `spool-web/assets/brand/` — **frozen contract** (already shipped by DASH-002:
--+  `logo|favicon|icon` dark+light pairs, `glyphs.svg` with pinned `i-*` ids,
--+  `og-image.svg`, `brand-notes.md`). Do not modify — tests pin it.
--+- `spool-web/assets/icons/` — **extensible packs** per `prompt/FUTURE-ASSETS-SPEC.md`
--+  (Pack A `tools.svg` with `t-*` symbols, Pack D empty-state illustrations).
--+  DASH-004 packs are already delivered there; extend by adding ids/files only.
--+Do not modify `.py` / `.html` / `.css` / `.js`.
-- 
-- Return each as complete SVG source. The operator drops them in place and runs
-- `python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
--@@ -150,6 +152,25 @@ def glyph_row() -> str:
--         for f, ids in by_file.items() for g in ids)
--     return f'<div class="row">{cells}</div>'
-- 
--+# DASH-004: non-sprite SVGs under assets/icons/ are the Pack D illustrations
--+illus = []
--+for f in sprites:
--+    if f.parent.name != "icons":
--+        continue
--+    try:
--+        r = ET.fromstring(f.read_text(encoding="utf-8"))
--+    except ET.ParseError:
--+        continue
--+    if not any(s.get("id") for s in r.iter(NS + "symbol")):
--+        illus.append(f)
--+
--+def illus_row(variant: str) -> str:
--+    cells = "".join(
--+        f'<figure><img class="il" src="../spool-web/assets/{f.relative_to(assets)}" alt="{f.stem}">'
--+        f"<figcaption>{f.name}</figcaption></figure>"
--+        for f in illus if f.name.endswith(f"-{variant}.svg"))
--+    return f'<div class="row">{cells}</div>'
--+
-- html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
-- <style>
-- body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
--@@ -162,6 +183,7 @@ figcaption{{font-size:10px;opacity:.6}}
-- img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
-- .gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
--      stroke-linecap:round;stroke-linejoin:round}}
--+.il{{width:240px;height:160px}}
-- .accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
-- </style>
-- <section class="pane dark">
--@@ -171,9 +193,13 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
--     <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
--     <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
--   </div>
---  <h2>glyph sprite at 13px (currentColor: default / accent / ok / bad)</h2>
--+  <h2>glyph sprites at 13px (currentColor: default / accent / ok / bad)</h2>
--   {glyph_row()}
--   <div class="row accent">{glyph_row()}</div>
--+  <div class="row ok">{glyph_row()}</div>
--+  <div class="row bad">{glyph_row()}</div>
--+  <h2>empty-state illustrations · 240×160 (dark variants)</h2>
--+  {illus_row("dark")}
-- </section>
-- <section class="pane light">
--   <h2>light canvas #f3eee4</h2>
--@@ -182,10 +208,13 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
--     <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
--     <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
--   </div>
--+  <h2>glyph sprites at 13px + illustrations (light variants)</h2>
--+  {glyph_row()}
--+  {illus_row("light")}
-- </section>
-- """
-- out.write_text(html, encoding="utf-8")
---print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites")
--+print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites, {len(illus)} illustrations")
-- PY
-- 
-- # --- manifest ---------------------------------------------------------------
--diff --git a/src/spool/web/assets/icons/empty-drafts-dark.svg b/src/spool/web/assets/icons/empty-drafts-dark.svg
--new file mode 100644
--index 0000000..433c57d
----- /dev/null
--+++ b/src/spool/web/assets/icons/empty-drafts-dark.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#332c26"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#e0a458"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#9a917f"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#9a917f"/></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/empty-drafts-light.svg b/src/spool/web/assets/icons/empty-drafts-light.svg
--new file mode 100644
--index 0000000..74e4b0f
----- /dev/null
--+++ b/src/spool/web/assets/icons/empty-drafts-light.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#cfc6b6"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#b45309"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#6b6258"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#6b6258"/></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/empty-leeches-dark.svg b/src/spool/web/assets/icons/empty-leeches-dark.svg
--new file mode 100644
--index 0000000..6aa1b20
----- /dev/null
--+++ b/src/spool/web/assets/icons/empty-leeches-dark.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#332c26" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#332c26" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#e8e2d9" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#e0a458" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#e0a458"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#9a917f"/></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/empty-leeches-light.svg b/src/spool/web/assets/icons/empty-leeches-light.svg
--new file mode 100644
--index 0000000..8966958
----- /dev/null
--+++ b/src/spool/web/assets/icons/empty-leeches-light.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#cfc6b6" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#cfc6b6" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#14110f" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#b45309" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#b45309"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#6b6258"/></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/error-dark.svg b/src/spool/web/assets/icons/error-dark.svg
--new file mode 100644
--index 0000000..b4ed33b
----- /dev/null
--+++ b/src/spool/web/assets/icons/error-dark.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#332c26"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#e0a458"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#e06c5b" stroke="#e06c5b" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#e06c5b" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/error-light.svg b/src/spool/web/assets/icons/error-light.svg
--new file mode 100644
--index 0000000..d31cbd9
----- /dev/null
--+++ b/src/spool/web/assets/icons/error-light.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#cfc6b6"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#b45309"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#dc2626" stroke="#dc2626" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#dc2626" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/offline-dark.svg b/src/spool/web/assets/icons/offline-dark.svg
--new file mode 100644
--index 0000000..2f1006c
----- /dev/null
--+++ b/src/spool/web/assets/icons/offline-dark.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#332c26"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#9a917f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#9a917f"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#e0a458" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#9a917f" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#9a917f" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#9a917f" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#9a917f"/><circle cx="189" cy="102" r="2.6" fill="#9a917f"/></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/offline-light.svg b/src/spool/web/assets/icons/offline-light.svg
--new file mode 100644
--index 0000000..5b7412b
----- /dev/null
--+++ b/src/spool/web/assets/icons/offline-light.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#cfc6b6"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#6b6258"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#6b6258"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#b45309" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#6b6258" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#6b6258" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#6b6258" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#6b6258"/><circle cx="189" cy="102" r="2.6" fill="#6b6258"/></svg>
--\ No newline at end of file
--diff --git a/src/spool/web/assets/icons/tools.svg b/src/spool/web/assets/icons/tools.svg
--new file mode 100644
--index 0000000..682bea9
----- /dev/null
--+++ b/src/spool/web/assets/icons/tools.svg
--@@ -0,0 +1 @@
--+<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
--\ No newline at end of file
--diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
--index 161bf66..d3bdd3f 100644
----- a/tests/test_dashboard.py
--+++ b/tests/test_dashboard.py
--@@ -229,6 +229,13 @@ class WebAssetTests(unittest.TestCase):
--             self.assertIn("image/svg+xml", r.headers["Content-Type"])
--         with self._get("/assets/brand/glyphs.svg") as r:
--             self.assertIn("i-overview", r.read().decode())
--+        # DASH-004 (neon round 7): Pack A sprite + Pack D illustrations are served too
--+        with self._get("/assets/icons/tools.svg") as r:
--+            body = r.read().decode()
--+            self.assertIn("image/svg+xml", r.headers["Content-Type"])
--+            self.assertIn('id="t-wrench"', body)
--+        with self._get("/assets/icons/empty-drafts-dark.svg") as r:
--+            self.assertIn("image/svg+xml", r.headers["Content-Type"])
--         with self._get("/assets/brand/icon-light.svg") as r:
--             self.assertIn("image/svg+xml", r.headers["Content-Type"])
-- 
--@@ -250,25 +257,35 @@ class WebAssetTests(unittest.TestCase):
--     def test_no_remote_urls_in_assets(self) -> None:
--         web = dashboard.WEB_DIR
--         self.assertTrue(web.is_dir(), "web/ assets must ship next to dashboard.py")
---        for f in web.rglob("*"):
---            if not f.is_file():
---                continue
---            if f.suffix == ".md":
---                continue  # prose docs (brand-notes.md) may mention http://; not loaded by the page
--+        repo = Path(__file__).resolve().parent.parent
--+        # DASH-004 (neon round 7): scan SVGs outside web/ too — the Pack B widget
--+        # icons in omarchy/local.anki/ are loaded by the bar widget, not the page
--+        svg_files = [f for f in web.rglob("*.svg") if f.is_file()]
--+        svg_files += sorted((repo / "omarchy" / "local.anki").glob("*.svg"))
--+        self.assertTrue(svg_files)
--+        for f in svg_files:
--             text = f.read_text(encoding="utf-8", errors="replace")
---            if f.suffix == ".svg":
---                # xmlns namespace is required and local; strip it, then forbid ANY remote ref
---                scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
---                self.assertNotRegex(scan, r'(?i)https?://', str(f))
---                self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
---                self.assertNotRegex(scan, r'(?i)<script', str(f))
---                self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
---                self.assertNotRegex(scan, r'(?i)<image\b', str(f))
---                self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
---            else:
---                self.assertNotRegex(text, r'(?i)https?://', str(f))
---                self.assertNotRegex(text, r'["\']//', str(f))
---                self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
--+            # xmlns namespace is required and local; strip it, then forbid ANY remote ref
--+            scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
--+            self.assertNotRegex(scan, r'(?i)https?://', str(f))
--+            self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
--+            self.assertNotRegex(scan, r'(?i)<script', str(f))
--+            self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
--+            self.assertNotRegex(scan, r'(?i)<image\b', str(f))
--+            self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
--+            # roadmap rule 1: no text/foreignObject/style in icons; rule 2: never loom's vermilion
--+            self.assertNotRegex(scan, r'(?i)<text\b', str(f))
--+            self.assertNotRegex(scan, r'(?i)<foreignobject\b', str(f))
--+            self.assertNotRegex(scan, r'(?i)<style\b', str(f))
--+            self.assertNotRegex(scan, r'(?i)(?:data|javascript)\s*:', str(f))
--+            self.assertNotRegex(scan, r'(?i)#e2552d', str(f))
--+        for f in web.rglob("*"):
--+            if not f.is_file() or f.suffix in (".md", ".svg"):
--+                continue  # prose docs (brand-notes.md) may mention http://; SVGs scanned above
--+            text = f.read_text(encoding="utf-8", errors="replace")
--+            self.assertNotRegex(text, r'(?i)https?://', str(f))
--+            self.assertNotRegex(text, r'["\']//', str(f))
--+            self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
-- 
--     def test_glyph_contract_and_payload_keys(self) -> None:
--         web = dashboard.WEB_DIR
--@@ -332,6 +349,70 @@ class WebAssetTests(unittest.TestCase):
--         total = sum(f.stat().st_size for f in brand.rglob("*") if f.is_file())
--         self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")
-- 
--+    def test_icon_pack_sprites_and_widget_icons(self) -> None:
--+        """DASH-004: Pack A tools sprite + Pack D illustrations under assets/icons/,
--+        Pack B widget icons in omarchy/local.anki/. Remote-URL scan above already
--+        covers the new files (it rglobs all of web/)."""
--+        import xml.etree.ElementTree as ET
--+        NS = "{http://www.w3.org/2000/svg}"
--+        assets = dashboard.WEB_DIR / "assets"
--+        # every SVG under assets/ (brand + icons) must be valid XML
--+        svgs = sorted(assets.rglob("*.svg"))
--+        self.assertTrue(svgs)
--+        for f in svgs:
--+            root = ET.fromstring(f.read_text(encoding="utf-8"))
--+            self.assertEqual(root.tag, NS + "svg", f.name)
--+        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
--+        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
--+        # grow by adding roadmap ids, never rename/remove).
--+        ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
--+                     "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
--+                     "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
--+                     "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
--+                     "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
--+        tools = assets / "icons" / "tools.svg"
--+        self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
--+        root = ET.fromstring(tools.read_text(encoding="utf-8"))
--+        self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
--+        sym_list = list(root.iter(NS + "symbol"))
--+        symbols = {s.get("id"): s for s in sym_list}
--+        self.assertEqual(len(sym_list), len(symbols), "duplicate <symbol> ids in tools.svg")
--+        self.assertEqual(len(symbols), len(ROADMAP_T), "sprite must define exactly the roadmap ids")
--+        for tid in ROADMAP_T:
--+            self.assertIn(tid, symbols, tid)
--+            s = symbols[tid]
--+            self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
--+            self.assertEqual(s.get("fill"), "none", tid)
--+            self.assertEqual(s.get("stroke"), "currentColor", tid)
--+            self.assertEqual(s.get("stroke-width"), "1.8", tid)
--+            self.assertEqual(s.get("stroke-linecap"), "round", tid)
--+            self.assertEqual(s.get("stroke-linejoin"), "round", tid)
--+        for tid in symbols:  # never rename/remove; only roadmap ids allowed
--+            self.assertIn(tid, ROADMAP_T, tid)
--+        # Pack D illustrations: 240x160 dark+light pairs
--+        for stem in ("empty-drafts", "empty-leeches", "offline", "error"):
--+            for variant in ("dark", "light"):
--+                f = assets / "icons" / f"{stem}-{variant}.svg"
--+                self.assertTrue(f.is_file(), f.name)
--+                r = ET.fromstring(f.read_text(encoding="utf-8"))
--+                self.assertEqual(r.get("viewBox"), "0 0 240 160", f.name)
--+        # roadmap rule 6: whole assets/ tree <= 60 KB
--+        total = sum(f.stat().st_size for f in assets.rglob("*") if f.is_file())
--+        self.assertLessEqual(total, 60 * 1024, f"assets tree is {total} bytes")
--+        # Pack B widget icons: exist, 24x24, flat (no <use>/transform/currentColor) for Qt SVG
--+        widget = Path(__file__).resolve().parent.parent / "omarchy" / "local.anki"
--+        for name in ("icon.svg", "icon-alert.svg", "icon-offline.svg"):
--+            f = widget / name
--+            self.assertTrue(f.is_file(), name)
--+            text = f.read_text(encoding="utf-8")
--+            r = ET.fromstring(text)
--+            self.assertEqual(r.get("viewBox"), "0 0 24 24", name)
--+            tags = [e.tag for e in r.iter()]
--+            self.assertNotIn(NS + "use", tags, name)
--+            self.assertNotIn(NS + "g", tags, name)  # flat: no groups either (Qt SVG)
--+            self.assertFalse(any(e.get("transform") for e in r.iter()), name)
--+            self.assertNotIn("currentColor", text, name)
--+
-- 
-- class HardeningTests(unittest.TestCase):
--     """REV-002: PayloadCache behavior + whole-brand XML validity."""
 diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
-index 39daf36..a8a9b53 100755
+index 05f1c5d..a8a9b53 100755
 --- a/scripts/apc-bundle.sh
 +++ b/scripts/apc-bundle.sh
-@@ -59,9 +59,6 @@ PROFILE_DEV=(
-   src/spool/loom_hook.py
-   src/spool/image_occlusion.py
-   omarchy/local.anki/BarWidget.qml
--  omarchy/local.anki/icon.svg
--  omarchy/local.anki/icon-alert.svg
--  omarchy/local.anki/icon-offline.svg
-   src/spool/mcp_server.py
-   src/spool/dash_data.py
-   src/spool/dashboard.py
-@@ -78,15 +75,6 @@ PROFILE_DEV=(
-   src/spool/web/assets/brand/glyphs.svg
-   src/spool/web/assets/brand/og-image.svg
-   src/spool/web/assets/brand/brand-notes.md
--  src/spool/web/assets/icons/tools.svg
--  src/spool/web/assets/icons/empty-drafts-dark.svg
--  src/spool/web/assets/icons/empty-drafts-light.svg
--  src/spool/web/assets/icons/empty-leeches-dark.svg
--  src/spool/web/assets/icons/empty-leeches-light.svg
--  src/spool/web/assets/icons/offline-dark.svg
--  src/spool/web/assets/icons/offline-light.svg
--  src/spool/web/assets/icons/error-dark.svg
--  src/spool/web/assets/icons/error-light.svg
-   docs/specs/phase4-core-architecture.md
-   docs/specs/brand-assets-roadmap.md
-   config/study-profiles.json
-@@ -104,6 +92,7 @@ PROFILE_DEV=(
+@@ -92,6 +92,7 @@ PROFILE_DEV=(
    tests/test_dashboard.py
    tests/test_rev004.py
    tests/test_rev005.py
@@ -1173,104 +91,6 @@ index 39daf36..a8a9b53 100755
  )
  
  # full: union of all profiles, de-duplicated during resolution
-diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
-index 73cd0b4..494f249 100755
---- a/scripts/design-bundle.sh
-+++ b/scripts/design-bundle.sh
-@@ -91,7 +91,7 @@ fi
- 
- # --- README for the designer ------------------------------------------------
- cat >"$STAGE/README.md" <<'EOF'
--# spool dashboard — design bundle (frozen brand + extensible icon packs)
-+# spool dashboard — brand graphics brief (DASH-002)
- 
- Everything needed to design spool's dashboard brand assets.
- 
-@@ -111,14 +111,12 @@ Everything needed to design spool's dashboard brand assets.
- 
- ## What to deliver
- 
--Two asset areas, different rules:
--- `spool-web/assets/brand/` — **frozen contract** (already shipped by DASH-002:
--  `logo|favicon|icon` dark+light pairs, `glyphs.svg` with pinned `i-*` ids,
--  `og-image.svg`, `brand-notes.md`). Do not modify — tests pin it.
--- `spool-web/assets/icons/` — **extensible packs** per `prompt/FUTURE-ASSETS-SPEC.md`
--  (Pack A `tools.svg` with `t-*` symbols, Pack D empty-state illustrations).
--  DASH-004 packs are already delivered there; extend by adding ids/files only.
--Do not modify `.py` / `.html` / `.css` / `.js`.
-+Per the task prompt: brand files go in `spool-web/assets/brand/` (frozen contract,
-+replace placeholders), future icon packs in `spool-web/assets/icons/`. The shipped
-+brand art is already real (DASH-002 delivered):
-+`logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
-+`icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
-+`brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
- 
- Return each as complete SVG source. The operator drops them in place and runs
- `python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
-@@ -152,25 +150,6 @@ def glyph_row() -> str:
-         for f, ids in by_file.items() for g in ids)
-     return f'<div class="row">{cells}</div>'
- 
--# DASH-004: non-sprite SVGs under assets/icons/ are the Pack D illustrations
--illus = []
--for f in sprites:
--    if f.parent.name != "icons":
--        continue
--    try:
--        r = ET.fromstring(f.read_text(encoding="utf-8"))
--    except ET.ParseError:
--        continue
--    if not any(s.get("id") for s in r.iter(NS + "symbol")):
--        illus.append(f)
--
--def illus_row(variant: str) -> str:
--    cells = "".join(
--        f'<figure><img class="il" src="../spool-web/assets/{f.relative_to(assets)}" alt="{f.stem}">'
--        f"<figcaption>{f.name}</figcaption></figure>"
--        for f in illus if f.name.endswith(f"-{variant}.svg"))
--    return f'<div class="row">{cells}</div>'
--
- html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
- <style>
- body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
-@@ -183,7 +162,6 @@ figcaption{{font-size:10px;opacity:.6}}
- img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
- .gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
-      stroke-linecap:round;stroke-linejoin:round}}
--.il{{width:240px;height:160px}}
- .accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
- </style>
- <section class="pane dark">
-@@ -193,13 +171,9 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
-     <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
-     <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
-   </div>
--  <h2>glyph sprites at 13px (currentColor: default / accent / ok / bad)</h2>
-+  <h2>glyph sprite at 13px (currentColor: default / accent / ok / bad)</h2>
-   {glyph_row()}
-   <div class="row accent">{glyph_row()}</div>
--  <div class="row ok">{glyph_row()}</div>
--  <div class="row bad">{glyph_row()}</div>
--  <h2>empty-state illustrations · 240×160 (dark variants)</h2>
--  {illus_row("dark")}
- </section>
- <section class="pane light">
-   <h2>light canvas #f3eee4</h2>
-@@ -208,13 +182,10 @@ img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;h
-     <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
-     <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
-   </div>
--  <h2>glyph sprites at 13px + illustrations (light variants)</h2>
--  {glyph_row()}
--  {illus_row("light")}
- </section>
- """
- out.write_text(html, encoding="utf-8")
--print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites, {len(illus)} illustrations")
-+print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites")
- PY
- 
- # --- manifest ---------------------------------------------------------------
 diff --git a/scripts/task-worktree.sh b/scripts/task-worktree.sh
 index 6ac1d0b..941e2e3 100755
 --- a/scripts/task-worktree.sh
@@ -2532,78 +1352,6 @@ index c9bed7b..e0765a3 100755
          return 0
      if args.list:
          drafts = collect_drafts(args.paths)
-diff --git a/src/spool/web/assets/icons/empty-drafts-dark.svg b/src/spool/web/assets/icons/empty-drafts-dark.svg
-deleted file mode 100644
-index 433c57d..0000000
---- a/src/spool/web/assets/icons/empty-drafts-dark.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#332c26"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#e0a458"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#9a917f"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#9a917f"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/empty-drafts-light.svg b/src/spool/web/assets/icons/empty-drafts-light.svg
-deleted file mode 100644
-index 74e4b0f..0000000
---- a/src/spool/web/assets/icons/empty-drafts-light.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Inbox clear: no drafts"><title>Inbox clear: no drafts</title><ellipse cx="120" cy="116" rx="50" ry="5.5" fill="#cfc6b6"/><g transform="translate(65.6 11.6) scale(1.7)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><path d="M177 38Q177 46 185 46Q177 46 177 54Q177 46 169 46Q177 46 177 38Z" fill="#b45309"/><path d="M66 78.5Q66 84 71.5 84Q66 84 66 89.5Q66 84 60.5 84Q66 84 66 78.5Z" fill="#6b6258"/><path d="M183 86.5Q183 90 186.5 90Q183 90 183 93.5Q183 90 179.5 90Q183 90 183 86.5Z" fill="#6b6258"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/empty-leeches-dark.svg b/src/spool/web/assets/icons/empty-leeches-dark.svg
-deleted file mode 100644
-index 6aa1b20..0000000
---- a/src/spool/web/assets/icons/empty-leeches-dark.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#332c26" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#332c26" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#e8e2d9" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#e0a458" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#e0a458"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#9a917f"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/empty-leeches-light.svg b/src/spool/web/assets/icons/empty-leeches-light.svg
-deleted file mode 100644
-index 8966958..0000000
---- a/src/spool/web/assets/icons/empty-leeches-light.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="No leeches"><title>No leeches</title><ellipse cx="120" cy="118" rx="46" ry="6" fill="none" stroke="#cfc6b6" stroke-width="3"/><ellipse cx="120" cy="118" rx="24" ry="3.2" fill="none" stroke="#cfc6b6" stroke-width="3"/><path d="M120 24C120 24 93 57 93 80a27 27 0 0 0 54 0C147 57 120 24 120 24Z" fill="none" stroke="#14110f" stroke-width="7" stroke-linejoin="round"/><path d="M106 80l10.5 10.5L136 67" fill="none" stroke="#b45309" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/><path d="M176 43Q176 50 183 50Q176 50 176 57Q176 50 169 50Q176 50 176 43Z" fill="#b45309"/><path d="M68 69.5Q68 74 72.5 74Q68 74 68 78.5Q68 74 63.5 74Q68 74 68 69.5Z" fill="#6b6258"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/error-dark.svg b/src/spool/web/assets/icons/error-dark.svg
-deleted file mode 100644
-index b4ed33b..0000000
---- a/src/spool/web/assets/icons/error-dark.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#332c26"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#e0a458"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#e06c5b" stroke="#e06c5b" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#e06c5b" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/error-light.svg b/src/spool/web/assets/icons/error-light.svg
-deleted file mode 100644
-index d31cbd9..0000000
---- a/src/spool/web/assets/icons/error-light.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Error: thread snapped"><title>Error: thread snapped</title><ellipse cx="124" cy="119" rx="56" ry="5" fill="#cfc6b6"/><g transform="translate(54.8 12.8) scale(1.6)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9z" fill="#b45309"/><path d="M20 31.5L31 34.25 27.5 39.6 20 36.9zM38.5 39.4L44 40.5V45.9L35 44z" fill="#dc2626" stroke="#dc2626" stroke-width=".8" stroke-linejoin="round"/><path d="M44 42C60 37 70 51 64 68" fill="none" stroke="#dc2626" stroke-width="3.6" stroke-linecap="round"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/offline-dark.svg b/src/spool/web/assets/icons/offline-dark.svg
-deleted file mode 100644
-index 2f1006c..0000000
---- a/src/spool/web/assets/icons/offline-dark.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#332c26"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#9a917f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#9a917f"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#e0a458" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#9a917f" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#9a917f" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#9a917f" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#9a917f"/><circle cx="189" cy="102" r="2.6" fill="#9a917f"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/offline-light.svg b/src/spool/web/assets/icons/offline-light.svg
-deleted file mode 100644
-index 5b7412b..0000000
---- a/src/spool/web/assets/icons/offline-light.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 160" role="img" aria-label="Offline: not connected to Anki"><title>Offline: not connected to Anki</title><ellipse cx="122" cy="120" rx="84" ry="4" fill="#cfc6b6"/><g transform="translate(25.6 21.6) scale(1.45)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309" fill-opacity=".55"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#6b6258"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#6b6258"/></g><path d="M92 94C102 114 112 101 124 98" fill="none" stroke="#b45309" stroke-opacity=".55" stroke-width="4" stroke-linecap="round"/><rect x="124" y="88" width="20" height="20" rx="5" fill="none" stroke="#6b6258" stroke-width="4"/><path d="M144 93h9M144 103h9" stroke="#6b6258" stroke-width="4" stroke-linecap="round"/><rect x="178" y="84" width="22" height="28" rx="6" fill="none" stroke="#6b6258" stroke-width="4"/><circle cx="189" cy="94" r="2.6" fill="#6b6258"/><circle cx="189" cy="102" r="2.6" fill="#6b6258"/></svg>
-\ No newline at end of file
-diff --git a/src/spool/web/assets/icons/tools.svg b/src/spool/web/assets/icons/tools.svg
-deleted file mode 100644
-index 682bea9..0000000
---- a/src/spool/web/assets/icons/tools.svg
-+++ /dev/null
-@@ -1 +0,0 @@
--<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="t-capture" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8.5a2 2 0 0 1 2-2h2.5l1.5-2.5h6l1.5 2.5H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/><circle cx="12" cy="13" r="3.6"/></symbol><symbol id="t-triage" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 5.9l1.6 1.6 3-3.2M3.5 12.1l1.6 1.6 3-3.2M3.5 18.3l1.6 1.6 3-3.2M12.5 6h8M12.5 12h8M12.5 18h8"/></symbol><symbol id="t-sync" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h16M16 4l4 4-4 4M20 16H4M8 12l-4 4 4 4"/></symbol><symbol id="t-conflict" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12H10M10 12 19.5 5M10 12l9.5 7M14.5 5h5v5M14.5 19h5v-5"/></symbol><symbol id="t-merge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4l7 8M19 4l-7 8M12 12v8M8.5 16.5 12 20l3.5-3.5"/></symbol><symbol id="t-loom" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3c.8 5.5 3.5 8.2 9 9-5.5.8-8.2 3.5-9 9-.8-5.5-3.5-8.2-9-9 5.5-.8 8.2-3.5 9-9Z"/></symbol><symbol id="t-yomitan" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9.5h18M12 12v5M9.5 14.5h5"/></symbol><symbol id="t-shadow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="3" width="6" height="10" rx="3"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3.5M3 9.5v3M21 9.5v3"/></symbol><symbol id="t-bridge" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.8" cy="5.8" r="2.8"/><circle cx="18.2" cy="18.2" r="2.8"/><path d="M8 8l8 8"/></symbol><symbol id="t-occlusion" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><rect x="8" y="9" width="8" height="6" rx="1" fill="currentColor"/></symbol><symbol id="t-mcp" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3v4M15 3v4M6.5 7h11v4a5.5 5.5 0 0 1-11 0ZM12 16.5V21"/></symbol><symbol id="t-review" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M8.8 12.2l2.3 2.3 4.2-5"/></symbol><symbol id="t-audio" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12.5 5v14l-5-4.5H4ZM16 9a4.5 4.5 0 0 1 0 6M18.8 6.5a8 8 0 0 1 0 11"/></symbol><symbol id="t-globe" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5a3.6 8.5 0 0 0 0 17 3.6 8.5 0 0 0 0-17Z"/></symbol><symbol id="t-book" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 6.5C10 5 6.5 4.5 3.5 5.5v13c3-1 6.5-.5 8.5 1 2-1.5 5.5-2 8.5-1v-13c-3-1-6.5-.5-8.5 1ZM12 6.5v13"/></symbol><symbol id="t-code" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 7.5 4 12l4.5 4.5M15.5 7.5 20 12l-4.5 4.5M13.5 5.5l-3 13"/></symbol><symbol id="t-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5a6 6 0 0 0-6 6v5l-1.7 2.5h15.4L18 14.5v-5a6 6 0 0 0-6-6ZM10 20.5a2 2 0 0 0 4 0"/></symbol><symbol id="t-calendar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></symbol><symbol id="t-search" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5l5 5"/></symbol><symbol id="t-refresh" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3l2.2 2.1M19.5 4v4.8h-4.8"/></symbol><symbol id="t-external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4H20v6.5M20 4l-9 9M18 14v3.5a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 4 17.5v-9A2.5 2.5 0 0 1 6.5 6H10"/></symbol><symbol id="t-hub" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 5.5h.01M12 5.5h.01M18.5 5.5h.01M5.5 12h.01M12 12h.01M18.5 12h.01M5.5 18.5h.01M12 18.5h.01M18.5 18.5h.01" stroke-width="3.4"/></symbol><symbol id="t-gear" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.52 5.57L10.58 2.51L13.42 2.51L13.48 5.57A6.6 6.6 0 0 1 16.83 7.5L19.51 6.02L20.93 8.48L18.31 10.07A6.6 6.6 0 0 1 18.31 13.93L20.93 15.52L19.51 17.98L16.83 16.5A6.6 6.6 0 0 1 13.48 18.43L13.42 21.49L10.58 21.49L10.52 18.43A6.6 6.6 0 0 1 7.17 16.5L4.49 17.98L3.07 15.52L5.69 13.93A6.6 6.6 0 0 1 5.69 10.07L3.07 8.48L4.49 6.02L7.17 7.5A6.6 6.6 0 0 1 10.52 5.57Z"/><circle cx="12" cy="12" r="2.9"/></symbol><symbol id="t-plus" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14"/></symbol><symbol id="t-trash" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9.5 7V4.5h5V7M6 7l1 13h10l1-13M10 11v5M14 11v5"/></symbol><symbol id="t-edit" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 3.8a2.1 2.1 0 0 1 3 3L8 18.3l-4.2 1 1-4.2ZM14.5 5.8l3.7 3.7"/></symbol><symbol id="t-wrench" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11.904 9.423A5.04 5.04 0 0 1 18.237 2.709L15.971 4.974L19.026 8.029L21.291 5.763A5.04 5.04 0 0 1 14.577 12.096L6.425 20.248A1.89 1.89 0 0 1 3.752 17.575Z"/></symbol></svg>
-\ No newline at end of file
 diff --git a/tests/test_anki_toolkit.py b/tests/test_anki_toolkit.py
 index 7c1b166..7f24ac0 100644
 --- a/tests/test_anki_toolkit.py
@@ -2619,148 +1367,6 @@ index 7c1b166..7f24ac0 100644
              else:
                  error = f"Unsupported mock action: {action}"
  
-diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
-index d3bdd3f..161bf66 100644
---- a/tests/test_dashboard.py
-+++ b/tests/test_dashboard.py
-@@ -229,13 +229,6 @@ class WebAssetTests(unittest.TestCase):
-             self.assertIn("image/svg+xml", r.headers["Content-Type"])
-         with self._get("/assets/brand/glyphs.svg") as r:
-             self.assertIn("i-overview", r.read().decode())
--        # DASH-004 (neon round 7): Pack A sprite + Pack D illustrations are served too
--        with self._get("/assets/icons/tools.svg") as r:
--            body = r.read().decode()
--            self.assertIn("image/svg+xml", r.headers["Content-Type"])
--            self.assertIn('id="t-wrench"', body)
--        with self._get("/assets/icons/empty-drafts-dark.svg") as r:
--            self.assertIn("image/svg+xml", r.headers["Content-Type"])
-         with self._get("/assets/brand/icon-light.svg") as r:
-             self.assertIn("image/svg+xml", r.headers["Content-Type"])
- 
-@@ -257,35 +250,25 @@ class WebAssetTests(unittest.TestCase):
-     def test_no_remote_urls_in_assets(self) -> None:
-         web = dashboard.WEB_DIR
-         self.assertTrue(web.is_dir(), "web/ assets must ship next to dashboard.py")
--        repo = Path(__file__).resolve().parent.parent
--        # DASH-004 (neon round 7): scan SVGs outside web/ too — the Pack B widget
--        # icons in omarchy/local.anki/ are loaded by the bar widget, not the page
--        svg_files = [f for f in web.rglob("*.svg") if f.is_file()]
--        svg_files += sorted((repo / "omarchy" / "local.anki").glob("*.svg"))
--        self.assertTrue(svg_files)
--        for f in svg_files:
--            text = f.read_text(encoding="utf-8", errors="replace")
--            # xmlns namespace is required and local; strip it, then forbid ANY remote ref
--            scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
--            self.assertNotRegex(scan, r'(?i)https?://', str(f))
--            self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
--            self.assertNotRegex(scan, r'(?i)<script', str(f))
--            self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
--            self.assertNotRegex(scan, r'(?i)<image\b', str(f))
--            self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
--            # roadmap rule 1: no text/foreignObject/style in icons; rule 2: never loom's vermilion
--            self.assertNotRegex(scan, r'(?i)<text\b', str(f))
--            self.assertNotRegex(scan, r'(?i)<foreignobject\b', str(f))
--            self.assertNotRegex(scan, r'(?i)<style\b', str(f))
--            self.assertNotRegex(scan, r'(?i)(?:data|javascript)\s*:', str(f))
--            self.assertNotRegex(scan, r'(?i)#e2552d', str(f))
-         for f in web.rglob("*"):
--            if not f.is_file() or f.suffix in (".md", ".svg"):
--                continue  # prose docs (brand-notes.md) may mention http://; SVGs scanned above
-+            if not f.is_file():
-+                continue
-+            if f.suffix == ".md":
-+                continue  # prose docs (brand-notes.md) may mention http://; not loaded by the page
-             text = f.read_text(encoding="utf-8", errors="replace")
--            self.assertNotRegex(text, r'(?i)https?://', str(f))
--            self.assertNotRegex(text, r'["\']//', str(f))
--            self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
-+            if f.suffix == ".svg":
-+                # xmlns namespace is required and local; strip it, then forbid ANY remote ref
-+                scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
-+                self.assertNotRegex(scan, r'(?i)https?://', str(f))
-+                self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
-+                self.assertNotRegex(scan, r'(?i)<script', str(f))
-+                self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
-+                self.assertNotRegex(scan, r'(?i)<image\b', str(f))
-+                self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
-+            else:
-+                self.assertNotRegex(text, r'(?i)https?://', str(f))
-+                self.assertNotRegex(text, r'["\']//', str(f))
-+                self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))
- 
-     def test_glyph_contract_and_payload_keys(self) -> None:
-         web = dashboard.WEB_DIR
-@@ -349,70 +332,6 @@ class WebAssetTests(unittest.TestCase):
-         total = sum(f.stat().st_size for f in brand.rglob("*") if f.is_file())
-         self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")
- 
--    def test_icon_pack_sprites_and_widget_icons(self) -> None:
--        """DASH-004: Pack A tools sprite + Pack D illustrations under assets/icons/,
--        Pack B widget icons in omarchy/local.anki/. Remote-URL scan above already
--        covers the new files (it rglobs all of web/)."""
--        import xml.etree.ElementTree as ET
--        NS = "{http://www.w3.org/2000/svg}"
--        assets = dashboard.WEB_DIR / "assets"
--        # every SVG under assets/ (brand + icons) must be valid XML
--        svgs = sorted(assets.rglob("*.svg"))
--        self.assertTrue(svgs)
--        for f in svgs:
--            root = ET.fromstring(f.read_text(encoding="utf-8"))
--            self.assertEqual(root.tag, NS + "svg", f.name)
--        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
--        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
--        # grow by adding roadmap ids, never rename/remove).
--        ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
--                     "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
--                     "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
--                     "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
--                     "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
--        tools = assets / "icons" / "tools.svg"
--        self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
--        root = ET.fromstring(tools.read_text(encoding="utf-8"))
--        self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
--        sym_list = list(root.iter(NS + "symbol"))
--        symbols = {s.get("id"): s for s in sym_list}
--        self.assertEqual(len(sym_list), len(symbols), "duplicate <symbol> ids in tools.svg")
--        self.assertEqual(len(symbols), len(ROADMAP_T), "sprite must define exactly the roadmap ids")
--        for tid in ROADMAP_T:
--            self.assertIn(tid, symbols, tid)
--            s = symbols[tid]
--            self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
--            self.assertEqual(s.get("fill"), "none", tid)
--            self.assertEqual(s.get("stroke"), "currentColor", tid)
--            self.assertEqual(s.get("stroke-width"), "1.8", tid)
--            self.assertEqual(s.get("stroke-linecap"), "round", tid)
--            self.assertEqual(s.get("stroke-linejoin"), "round", tid)
--        for tid in symbols:  # never rename/remove; only roadmap ids allowed
--            self.assertIn(tid, ROADMAP_T, tid)
--        # Pack D illustrations: 240x160 dark+light pairs
--        for stem in ("empty-drafts", "empty-leeches", "offline", "error"):
--            for variant in ("dark", "light"):
--                f = assets / "icons" / f"{stem}-{variant}.svg"
--                self.assertTrue(f.is_file(), f.name)
--                r = ET.fromstring(f.read_text(encoding="utf-8"))
--                self.assertEqual(r.get("viewBox"), "0 0 240 160", f.name)
--        # roadmap rule 6: whole assets/ tree <= 60 KB
--        total = sum(f.stat().st_size for f in assets.rglob("*") if f.is_file())
--        self.assertLessEqual(total, 60 * 1024, f"assets tree is {total} bytes")
--        # Pack B widget icons: exist, 24x24, flat (no <use>/transform/currentColor) for Qt SVG
--        widget = Path(__file__).resolve().parent.parent / "omarchy" / "local.anki"
--        for name in ("icon.svg", "icon-alert.svg", "icon-offline.svg"):
--            f = widget / name
--            self.assertTrue(f.is_file(), name)
--            text = f.read_text(encoding="utf-8")
--            r = ET.fromstring(text)
--            self.assertEqual(r.get("viewBox"), "0 0 24 24", name)
--            tags = [e.tag for e in r.iter()]
--            self.assertNotIn(NS + "use", tags, name)
--            self.assertNotIn(NS + "g", tags, name)  # flat: no groups either (Qt SVG)
--            self.assertFalse(any(e.get("transform") for e in r.iter()), name)
--            self.assertNotIn("currentColor", text, name)
--
- 
- class HardeningTests(unittest.TestCase):
-     """REV-002: PayloadCache behavior + whole-brand XML validity."""
 diff --git a/tests/test_image_occlusion.py b/tests/test_image_occlusion.py
 index 58aa6b8..98744ff 100644
 --- a/tests/test_image_occlusion.py
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index e6f8b9d..2749630 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -106,6 +106,7 @@ PROFILE_DEV=(
   tests/test_rev004.py
   tests/test_rev005.py
   tests/test_rev006.py
+  tests/test_rev007.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/task-worktree.sh b/scripts/task-worktree.sh
index 941e2e3..c970b29 100755
--- a/scripts/task-worktree.sh
+++ b/scripts/task-worktree.sh
@@ -7,6 +7,9 @@ set -euo pipefail
 # REV-006: resolve from this script's location, not the caller's cwd
 REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
 REPO_NAME="$(basename "$REPO_ROOT")"
+# REV-007 (F9): git calls below must operate on the checkout this script lives
+# in, never on the caller's cwd.
+cd "$REPO_ROOT"
 
 show_help() {
   cat <<'EOF'
@@ -43,7 +46,7 @@ start)
     echo "ERROR: Missing TASK_ID. Example: ./scripts/task-worktree.sh start CORE-001" >&2
     exit 1
   fi
-  TARGET_DIR="../${REPO_NAME}-${task_id}"
+  TARGET_DIR="$(dirname "$REPO_ROOT")/${REPO_NAME}-${task_id}"
   BRANCH_NAME="task/${task_id}"
 
   if [[ -d "$TARGET_DIR" ]]; then
@@ -63,7 +66,7 @@ status)
     echo "ERROR: Missing TASK_ID." >&2
     exit 1
   fi
-  TARGET_DIR="../${REPO_NAME}-${task_id}"
+  TARGET_DIR="$(dirname "$REPO_ROOT")/${REPO_NAME}-${task_id}"
   if [[ ! -d "$TARGET_DIR" ]]; then
     echo "ERROR: Worktree '$TARGET_DIR' does not exist." >&2
     exit 1
@@ -76,7 +79,7 @@ diff)
     echo "ERROR: Missing TASK_ID." >&2
     exit 1
   fi
-  TARGET_DIR="../${REPO_NAME}-${task_id}"
+  TARGET_DIR="$(dirname "$REPO_ROOT")/${REPO_NAME}-${task_id}"
   if [[ ! -d "$TARGET_DIR" ]]; then
     echo "ERROR: Worktree '$TARGET_DIR' does not exist." >&2
     exit 1
@@ -89,7 +92,7 @@ handoff)
     echo "ERROR: Missing TASK_ID." >&2
     exit 1
   fi
-  TARGET_DIR="../${REPO_NAME}-${task_id}"
+  TARGET_DIR="$(dirname "$REPO_ROOT")/${REPO_NAME}-${task_id}"
   if [[ ! -d "$TARGET_DIR" ]]; then
     echo "ERROR: Worktree '$TARGET_DIR' does not exist." >&2
     exit 1
@@ -150,11 +153,13 @@ merge)
     echo "ERROR: Missing TASK_ID. Example: ./scripts/task-worktree.sh merge CORE-001" >&2
     exit 1
   fi
-  TARGET_DIR="../${REPO_NAME}-${task_id}"
+  TARGET_DIR="$(dirname "$REPO_ROOT")/${REPO_NAME}-${task_id}"
   BRANCH_NAME="task/${task_id}"
 
-  # 1. Verify executed from main checkout
-  if [[ ! -d ".git" ]]; then
+  # 1. Verify executed from main checkout (.git is a real directory only in the
+  #    primary checkout; worktrees carry a .git *file*). REV-007: check REPO_ROOT,
+  #    not the caller's cwd.
+  if [[ ! -d "$REPO_ROOT/.git" ]]; then
     echo "ERROR: Run merge command from the main repository checkout, not from inside a worktree." >&2
     exit 1
   fi
@@ -187,7 +192,7 @@ merge)
   # 5. Run handoff audit check
   echo "Running pre-merge audit..."
   # REV-004: abort the merge if the handoff audit fails (e.g. report validation)
-  if ! "$0" handoff "$task_id"; then
+  if ! bash "$REPO_ROOT/scripts/task-worktree.sh" handoff "$task_id"; then
     echo "ERROR: Pre-merge audit failed for $task_id; merge aborted." >&2
     exit 1
   fi
@@ -224,7 +229,7 @@ remove)
     echo "ERROR: Missing TASK_ID." >&2
     exit 1
   fi
-  TARGET_DIR="../${REPO_NAME}-${task_id}"
+  TARGET_DIR="$(dirname "$REPO_ROOT")/${REPO_NAME}-${task_id}"
   if [[ ! -d "$TARGET_DIR" ]]; then
     echo "ERROR: Worktree '$TARGET_DIR' does not exist." >&2
     exit 1
diff --git a/src/spool/apkg_export.py b/src/spool/apkg_export.py
index fa880a1..ad611c9 100755
--- a/src/spool/apkg_export.py
+++ b/src/spool/apkg_export.py
@@ -278,7 +278,14 @@ def export_cards_md_to_apkg(
             seen_guids.add(guid)
 
             did = ensure_deck_hierarchy(card.deck)
-            tags_str = f" {' '.join(card.tags)} " if card.tags else ""
+            tags = list(card.tags)
+            # REV-007 (F10): drafts exported via --include-drafts must land in
+            # Anki SUSPENDED (queue=-1) with an ai-draft tag, mirroring
+            # `anki-sync-md --push-drafts-suspended`. They must never enter
+            # the active queue (LEARNING-CONSTITUTION §1 human gate).
+            if card.status == "draft" and "ai-draft" not in tags:
+                tags.append("ai-draft")
+            tags_str = f" {' '.join(tags)} " if tags else ""
             flds_joined = "\x1f".join(flds_list)
             sfld = _strip_html(flds_list[0])
             csum = _field_checksum(sfld)
@@ -295,7 +302,7 @@ def export_cards_md_to_apkg(
             )
             stats["notes"] += 1
 
-            queue = -1 if card.status == "suspend" else 0
+            queue = -1 if card.status in ("suspend", "draft") else 0
             for ord_idx in ords:
                 due_val = deck_due_counter.get(did, 0) + 1
                 deck_due_counter[did] = due_val
diff --git a/src/spool/capture.py b/src/spool/capture.py
index 01b4889..7a35e72 100755
--- a/src/spool/capture.py
+++ b/src/spool/capture.py
@@ -376,8 +376,16 @@ def generate_cards_markdown(
 
 
 def _sanitize_directive_value(v: object) -> str:
-    """REV-005: directive values must never inject newlines or comment terminators."""
-    return re.sub(r"[\r\n]+", " ", str(v)).replace("<!--", "").replace("-->", "")
+    """REV-005/007: directive values must never inject newlines or comment
+    terminators. Loop to a FIXED POINT — single-pass replace lets nested tokens
+    like `<!<!---- ... ---->>` re-form a live `<!-- ... -->` after removal."""
+    out = re.sub(r"[\r\n]+", " ", str(v))
+    for _ in range(10):
+        nxt = out.replace("<!--", "").replace("-->", "")
+        if nxt == out:
+            return out
+        out = nxt
+    return out
 
 
 def write_cards_output(
@@ -419,8 +427,14 @@ def write_cards_output(
 
     card_chunks = []
     for c in _sync_md.split_card_blocks(cards_md):
-        c = _gate_re.sub("", c)
-        c = _replaces_re.sub(_keep_replaces, c).strip()
+        # F6: loop to a fixed point — a single sub pass can leave re-formed
+        # directives behind nested tokens (e.g. `<!<!-- x -->-- status: approved -->`)
+        for _ in range(10):
+            nxt = _replaces_re.sub(_keep_replaces, _gate_re.sub("", c))
+            if nxt == c:
+                break
+            c = nxt
+        c = c.strip()
         if c:
             card_chunks.append(c)
 
diff --git a/src/spool/core/anki_connect.py b/src/spool/core/anki_connect.py
index 8ab656a..84617e0 100755
--- a/src/spool/core/anki_connect.py
+++ b/src/spool/core/anki_connect.py
@@ -123,9 +123,13 @@ class AnkiConnectV1Client:
                 )
             time.sleep(0.05)
 
-    def ping(self) -> Optional[int]:
-        """Return AnkiConnect version if live, else None."""
+    def ping(self) -> Optional[dict]:
+        """REV-007 (F11): probe the /api/v1 RPC surface. `version` is a legacy
+        v6-only action (not a v1 method — the v1 adapter dispatches dotted
+        names, e.g. `collection.get` -> `collection_get`); calling it always
+        failed. Return the collection summary if live, else None."""
         try:
-            return int(self.call("version"))
-        except AnkiAccessError:
+            result = self.call("collection.get")
+            return result if isinstance(result, dict) else None
+        except (AnkiAccessError, TypeError, ValueError):
             return None
diff --git a/src/spool/image_occlusion.py b/src/spool/image_occlusion.py
index 058d898..0c08f33 100755
--- a/src/spool/image_occlusion.py
+++ b/src/spool/image_occlusion.py
@@ -199,8 +199,17 @@ def build_shapes(boxes: List[Box], img_w: int, img_h: int, max_masks: int = 12)
 def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header: str,
                   extra: str, media_ref: str) -> str:
     occlusions_json = json.dumps(shapes, separators=(",", ":"))
-    # REV-006: sanitize directive interpolations (no newlines / comment terminators)
-    _clean = lambda v: re.sub(r"[\r\n]+", " ", str(v)).replace("<!--", "").replace("-->", "")
+    # REV-006/007: sanitize directive interpolations (no newlines / comment
+    # terminators). Loop to a fixed point — nested tokens would otherwise re-form
+    # a live `<!-- ... -->` directive after a single removal pass.
+    def _clean(v: object) -> str:
+        out = re.sub(r"[\r\n]+", " ", str(v))
+        for _ in range(10):
+            nxt = out.replace("<!--", "").replace("-->", "")
+            if nxt == out:
+                return out
+            out = nxt
+        return out
     deck, header, extra = _clean(deck), _clean(header), _clean(extra)
     lines = [
         f"<!-- model: {IO_MODEL} -->",
diff --git a/src/spool/profile_compiler.py b/src/spool/profile_compiler.py
index 4cc5e9a..0a3a620 100755
--- a/src/spool/profile_compiler.py
+++ b/src/spool/profile_compiler.py
@@ -67,9 +67,6 @@ def managed_name_re(managed_prefix: str = "AF:") -> "re.Pattern[str]":
     return re.compile(r"^" + re.escape(managed_prefix) + r"\s*([a-z0-9][a-z0-9_-]*)\s*\[")
 
 
-MANAGED_NAME_RE = managed_name_re("AF:")
-
-
 @dataclass
 class ValidationIssue:
     severity: str  # "error" | "warning"
@@ -302,8 +299,10 @@ def build_managed_preset_name(
     return f"{managed_prefix} {bucket} [{pct}% · {settings_hash}]"
 
 
-def _parse_managed_bucket(preset_name: str) -> Optional[str]:
-    m = MANAGED_NAME_RE.match(preset_name.strip())
+def _parse_managed_bucket(preset_name: str, managed_prefix: str = "AF:") -> Optional[str]:
+    # F3: match against the CONFIGURED prefix, not the hardcoded module-global —
+    # non-AF: managed prefixes must reuse their existing presets, not duplicate
+    m = managed_name_re(managed_prefix).match(preset_name.strip())
     return m.group(1) if m else None
 
 
@@ -531,7 +530,7 @@ def compile_plan(
         for p in managed_presets:
             if p.id in claimed_preset_ids:
                 continue
-            p_bucket = _parse_managed_bucket(p.name)
+            p_bucket = _parse_managed_bucket(p.name, managed_prefix)
             if p_bucket == spec.bucket and not settings_diff(p.settings, spec.settings):
                 claimed_preset_ids.add(p.id)
                 needs_rename = p.name != spec.target_name
@@ -553,7 +552,7 @@ def compile_plan(
         for p in managed_presets:
             if p.id in claimed_preset_ids:
                 continue
-            p_bucket = _parse_managed_bucket(p.name)
+            p_bucket = _parse_managed_bucket(p.name, managed_prefix)
             if p_bucket == spec.bucket:
                 claimed_preset_ids.add(p.id)
                 diffs = settings_diff(p.settings, spec.settings)
diff --git a/src/spool/profiles.py b/src/spool/profiles.py
index 14dfec3..0af8ce1 100755
--- a/src/spool/profiles.py
+++ b/src/spool/profiles.py
@@ -333,7 +333,13 @@ def cmd_prune(
 ) -> int:
     if args.apply:
         client = profile_adapter.AnkiConnectV1Client(base_url=args.url)
-        snapshot = client.snapshot()
+        try:
+            snapshot = client.snapshot()
+        except Exception as exc:  # dead server: JSON callers get a JSON error
+            if args.json:
+                print(json.dumps({"ok": False, "error": f"snapshot failed: {exc}"}))
+                return 1
+            raise
     else:
         snapshot = profile_adapter.load_snapshot_auto(
             base_url=args.url, db_path=Path(args.db).expanduser()
@@ -357,28 +363,33 @@ def cmd_prune(
         )
         return 0
 
-    if not targets:
-        print("No unused presets to prune.")
+    # REV-007 (F7): under --json, stdout must be exactly one JSON object in
+    # every path — no interleaved prose (including the empty-targets branch).
+    deleted = 0
+    if not args.json:
+        if not targets:
+            print("No unused presets to prune.")
+            return 0
+        mode = "PRUNING" if args.apply else "DRY-RUN PRUNE"
+        print(f"{mode} ({len(targets)} unused preset(s)):")
+        for p in targets:
+            kind = "managed" if p.name.startswith(plan.managed_prefix) else "legacy"
+            print(f"  [{kind:7s}] {p.name} (id={p.id})")
+            if args.apply and client is not None:
+                client.delete_preset(p.id, replacement_id="1")
+                deleted += 1
+        if not args.apply:
+            print("\nRe-run with --apply (while Anki is open) to delete these presets.")
+        else:
+            print(f"\nDeleted {deleted} unused preset(s).")
         return 0
 
-    mode = "PRUNING" if args.apply else "DRY-RUN PRUNE"
-    print(f"{mode} ({len(targets)} unused preset(s)):")
-    deleted = 0
-    for p in targets:
-        kind = "managed" if p.name.startswith(plan.managed_prefix) else "legacy"
-        print(f"  [{kind:7s}] {p.name} (id={p.id})")
-        if args.apply and client is not None:
+    for p in targets:  # --json --apply: delete silently, report once as JSON
+        if client is not None:
             client.delete_preset(p.id, replacement_id="1")
             deleted += 1
-
-    if not args.apply:
-        print("\nRe-run with --apply (while Anki is open) to delete these presets.")
-    else:
-        print(f"\nDeleted {deleted} unused preset(s).")
-    if args.json:  # REV-006: --json must also hold with --apply
-        import json as _json
-        print(_json.dumps({"targets": [p.name for p in targets], "deleted": deleted,
-                           "applied": bool(args.apply)}))
+    print(json.dumps({"targets": [p.name for p in targets], "deleted": deleted,
+                      "applied": bool(args.apply)}))
     return 0
 
 
diff --git a/src/spool/pull.py b/src/spool/pull.py
index ff45350..fa668a4 100755
--- a/src/spool/pull.py
+++ b/src/spool/pull.py
@@ -166,7 +166,8 @@ def fields_to_body(model: str, fields: Dict[str, str]) -> str:
     if m == "basic":
         front = anki_html_to_md(fields.get("Front", ""))
         back = anki_html_to_md(fields.get("Back", ""))
-        return _escape_block_separators(f"Q:\n{front}\nA:\n{back}" if back else f"Q:\n{front}")
+        # F5: always emit the A: line — a missing A: makes sync_md.extract_fields raise
+        return _escape_block_separators(f"Q:\n{front}\nA:\n{back}")
     if m == "cloze":
         text = anki_html_to_md(fields.get("Text", ""))
         extra = anki_html_to_md(fields.get("Extra", ""))
@@ -188,8 +189,13 @@ def derive_md_hash(card: sync_md.CardBlock, file_path: Path) -> Tuple[str, str,
     src_info = sync_md.resolve_obsidian_source(card.source, file_path)
     if src_info is not None:
         sync_md.append_obsidian_backlink(model, fields, src_info[0], src_info[1])
-    h = sync_md.compute_card_hash(card.deck, model, fields, card.tags, card.audio,
-                                  status=card.status)  # REV-006: keep in sync with sync_md
+    # F5: mirror sync_md's effective tags — a draft with an anki-id was necessarily
+    # pushed via --push-drafts-suspended, which hashes tags + ["ai-draft"]
+    eff_tags = list(card.tags)
+    if card.status == "draft" and "ai-draft" not in eff_tags:
+        eff_tags.append("ai-draft")
+    h = sync_md.compute_card_hash(card.deck, model, fields, eff_tags, card.audio,
+                                  status=card.status)  # keep in sync with sync_md
     return model, fields, h
 
 
@@ -310,8 +316,11 @@ def classify_card(card: sync_md.CardBlock, file_path: Path, note: Optional[NoteV
         base.detail = f"hash error: {exc}"
         return base
     md_changed = card.anki_hash is not None and card.anki_hash != md_now
-    anki_now = sync_md.compute_card_hash(card.deck, note.model, note.fields, note.tags, None,
-                                          status=card.status)  # REV-006
+    eff_tags = list(note.tags)
+    if card.status == "draft" and "ai-draft" not in eff_tags:
+        eff_tags.append("ai-draft")
+    anki_now = sync_md.compute_card_hash(card.deck, note.model, note.fields, eff_tags, None,
+                                          status=card.status)  # REV-006/F5
     if card.anki_mod is not None:
         anki_changed = note.mod > card.anki_mod
     else:
@@ -372,9 +381,17 @@ def scan_files(files: List[Path], notes: Dict[int, NoteView]) -> Tuple[List[Card
 # ---------------------------------------------------------------------------
 
 def _sanitize_pulled(v: str) -> str:
-    """REV-006: values coming back from Anki must not inject directives/newlines."""
+    """REV-006/007: values coming back from Anki must not inject directives/newlines.
+    Loop to a FIXED POINT — nested tokens can re-form a live directive after one
+    removal pass (`<!<!---- status: approved ---->>`)."""
     import re as _re
-    return _re.sub(r"[\r\n]+", " ", str(v)).replace("<!--", "").replace("-->", "").strip()
+    out = _re.sub(r"[\r\n]+", " ", str(v))
+    for _ in range(10):
+        nxt = out.replace("<!--", "").replace("-->", "")
+        if nxt == out:
+            return out.strip()
+        out = nxt
+    return out.strip()
 
 
 def rebuild_block(raw_block: str, card: sync_md.CardBlock, note: NoteView,
@@ -492,7 +509,8 @@ def apply_pull(files: List[Path], parsed, states: List[CardState], notes: Dict[i
             # stamp the hash/mod of the pulled note so the next sync sees in_sync
             _card = sync_md.parse_card_block(block, 0, {"deck": _deck})
             _m, _f = sync_md.extract_fields(_card, inbox.parent if inbox.parent.exists() else Path("."), None, dry_run=True)
-            _h = sync_md.compute_card_hash(_deck, _m, _f, _card.tags, None, status="draft")
+            _new_tags = list(_card.tags) + (["ai-draft"] if "ai-draft" not in _card.tags else [])
+            _h = sync_md.compute_card_hash(_deck, _m, _f, _new_tags, None, status="draft")  # F5
             block = sync_md.upsert_directive(block, "anki-hash", _h)
             block = sync_md.upsert_directive(block, "anki-mod", str(int(note.mod)))
             blocks.append(block)
diff --git a/src/spool/review.py b/src/spool/review.py
index 87149a1..310e409 100755
--- a/src/spool/review.py
+++ b/src/spool/review.py
@@ -4,7 +4,7 @@ review.py - `spool-review` (FUT-011): lightweight desktop review TUI.
 
 Review due cards from the terminal (foot/kitty) without opening the Anki GUI.
 Line-based loop: shows the front, Enter reveals the back, then grade
-1=Again 2=Hard 3=Good 4=Easy. Grading goes through AnkiConnect `guiAnswerCard`
+1=Again 2=Hard 3=Good 4=Easy. Grading goes through AnkiConnect `answerCards`
 (live Anki required); with Anki closed, use `--list` (read-only via SQLite-RO).
 
 Honest grading is the point of retrieval practice (LEARNING-CONSTITUTION
@@ -166,7 +166,7 @@ def run_session(cards: List[ReviewCard], gateway: AnkiGateway, shuffle: bool,
 def build_parser() -> argparse.ArgumentParser:
     p = argparse.ArgumentParser(
         prog="spool-review",
-        description="FUT-011: lightweight terminal review of due cards (grades via AnkiConnect guiAnswerCard; --list is read-only).",
+        description="FUT-011: lightweight terminal review of due cards (grades via AnkiConnect answerCards; --list is read-only).",
     )
     p.add_argument("--deck", default="", help="deck substring filter")
     p.add_argument("--limit", type=int, default=50, help="max cards (default 50)")
diff --git a/src/spool/shadow.py b/src/spool/shadow.py
index 6ae3ebb..09fba28 100755
--- a/src/spool/shadow.py
+++ b/src/spool/shadow.py
@@ -60,6 +60,16 @@ def build_parser() -> argparse.ArgumentParser:
     return parser
 
 
+def whisper_lang_code(lang: str) -> Optional[str]:
+    """F2: map --lang values (en-us, cmn, fr-fr, iw...) to whisper.cpp ISO-639-1
+    codes; return None for English (whisper's default) so no -l is passed."""
+    base = (lang or "").replace("_", "-").split("-")[0].lower()
+    if base in ("", "en"):
+        return None
+    # common overrides: cmn->zh, iw->he
+    return {"cmn": "zh", "iw": "he"}.get(base, base)
+
+
 def main(argv: Optional[List[str]] = None) -> int:
     args = build_parser().parse_args(argv)
     lang_key = args.lang.lower()
@@ -68,6 +78,9 @@ def main(argv: Optional[List[str]] = None) -> int:
     kokoro_supported = lang_key in anki_sync_md.KOKORO_LANG_DEFAULTS
 
     recorder = shutil.which("pw-record") or shutil.which("arecord")
+    if recorder and Path(recorder).name == "pw-record" and shutil.which("timeout") is None:
+        print("[ERROR] Missing 'timeout' binary (coreutils) — cannot bound pw-record.", file=sys.stderr)
+        return 1
     whisper_bin = shutil.which("whisper-cli")
     ffmpeg_bin = shutil.which("ffmpeg")
     mpv_bin = shutil.which("mpv")
@@ -123,15 +136,21 @@ def main(argv: Optional[List[str]] = None) -> int:
         raw_rec = tmp / "raw.wav"
         norm_rec = tmp / "rec_16k.wav"
         print(f"Speak now ({args.seconds}s)...")
-        rec_cmd = (
-            ["timeout", str(args.seconds), recorder, str(raw_rec)]
-            if Path(recorder).name == "pw-record"
-            else [recorder, "-d", str(args.seconds), "-f", "cd", str(raw_rec)]
-        )
-        # N6: bound every pipeline stage so a hung recorder cannot hang spool-shadow
-        rec_cmd = ["timeout", "-s", "INT", str(args.seconds + 5)] + rec_cmd if Path(recorder).name == "pw-record" else rec_cmd
-        rec_proc = subprocess.run(rec_cmd, check=False, capture_output=True, timeout=args.seconds + 10)
-        if rec_proc.returncode != 0 or not raw_rec.is_file() or raw_rec.stat().st_size == 0:
+        # F2: ONE timeout wrapper (REV-006 double-wrapped pw-record); timeout exits
+        # 124 (or 130 after SIGINT) on normal end-of-recording — only fail when we
+        # also got no audio; the subprocess timeout bounds a hung recorder.
+        if Path(recorder).name == "pw-record":
+            rec_cmd = ["timeout", "-s", "INT", str(args.seconds), recorder, str(raw_rec)]
+        else:
+            rec_cmd = [recorder, "-d", str(args.seconds), "-f", "cd", str(raw_rec)]
+        try:
+            rec_proc = subprocess.run(rec_cmd, check=False, capture_output=True,
+                                      timeout=args.seconds + 10)
+        except subprocess.TimeoutExpired:
+            print(f"ERROR: recorder '{recorder}' timed out — no audio captured", file=sys.stderr)
+            return 1
+        if (rec_proc.returncode not in (0, 124, 130)
+                or not raw_rec.is_file() or raw_rec.stat().st_size == 0):
             print(f"ERROR: recorder '{recorder}' failed (rc={rec_proc.returncode}) — no audio captured",
                   file=sys.stderr)
             return 1
@@ -150,8 +169,9 @@ def main(argv: Optional[List[str]] = None) -> int:
                   file=sys.stderr)
             return 1
         whisper_cmd = [whisper_bin, "-m", str(args.whisper_model), "-f", str(norm_rec), "-nt"]
-        if getattr(args, "lang", "en") and args.lang != "en":
-            whisper_cmd += ["-l", args.lang]  # REV-006: non-English transcription needs -l
+        wl = whisper_lang_code(getattr(args, "lang", "en"))
+        if wl:  # F2: whisper.cpp wants ISO-639-1 2-letter codes; omit for English
+            whisper_cmd += ["-l", wl]
         try:
             w_proc = subprocess.run(
                 whisper_cmd,
diff --git a/src/spool/summrize.py b/src/spool/summrize.py
index c46075a..d952858 100755
--- a/src/spool/summrize.py
+++ b/src/spool/summrize.py
@@ -368,7 +368,12 @@ def _generate_llm_cards_for_snippet(
         r"<!--\s*(status|anki-id|anki-hash|anki-mod|replaces-nid|deck|tags|model|source|audio|occlusions|external-id)\s*:.*?-->",
         re.IGNORECASE | re.DOTALL,
     )
-    generated_md = _gate.sub("", generated_md)
+    # F6: loop to a fixed point (single-pass sub misses nested directives)
+    for _ in range(10):
+        nxt = _gate.sub("", generated_md)
+        if nxt == generated_md:
+            break
+        generated_md = nxt
     raw_blocks = sync_md.split_card_blocks(generated_md)
     tags = summrize_parser.build_snippet_tags(book, snip)
     tags_str = ", ".join(tags)
diff --git a/src/spool/summrize_parser.py b/src/spool/summrize_parser.py
index ea8bd69..7e569ad 100755
--- a/src/spool/summrize_parser.py
+++ b/src/spool/summrize_parser.py
@@ -686,10 +686,16 @@ def sanitize_deck_segment(name: str) -> str:
 
 
 def sanitize_directive_text(name: str) -> str:
-    """REV-006: text interpolated into `<!-- ... -->` directives must not be able
-    to close the comment or inject a new directive."""
+    """REV-006/007: text interpolated into `<!-- ... -->` directives must not be
+    able to close the comment or inject a new directive — loop to a fixed point."""
     import re as _re
-    return _re.sub(r"[\r\n]+", " ", str(name)).replace("<!--", "").replace("-->", "")
+    out = _re.sub(r"[\r\n]+", " ", str(name))
+    for _ in range(10):
+        nxt = out.replace("<!--", "").replace("-->", "")
+        if nxt == out:
+            return out
+        out = nxt
+    return out
 
 
 def sanitize_fs_segment(name: str) -> str:
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index 9fd6a4b..dea2da2 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -936,172 +936,112 @@ def sync_file(
     md_dir = file_path.parent
     superseded_nids: set[int] = set()
 
-    try:
-        for idx, raw_block in enumerate(raw_blocks):
-            card = parse_card_block(raw_block, idx, meta)
-            effective_status = card.status
-            if auto_approve and effective_status == "draft":
-                effective_status = "approved"
+    # F4 (REV-007): the try/except moved INSIDE the loop — one bad block must
+    # not abort the remaining blocks; AnkiConnect (connectivity) errors are
+    # flushed and re-raised so main() still reports [FATAL] and exits 2.
+    def _flush() -> None:
+        """Write processed blocks (+ untouched remainder) iff the file changed."""
+        if file_modified and not dry_run:
+            if len(updated_blocks) < len(raw_blocks):
+                updated_blocks.extend(raw_blocks[len(updated_blocks):])
+            joined = "\n---\n".join(b.strip("\n") for b in updated_blocks)
+            new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
+            atomic_write_text(file_path, new_content)
 
-            if effective_status == "deleted":
-                updated_blocks.append(raw_block)
-                continue
+    for idx, raw_block in enumerate(raw_blocks):
+        try:
+                card = parse_card_block(raw_block, idx, meta)
+                effective_status = card.status
+                if auto_approve and effective_status == "draft":
+                    # audit#2: persist the approval — the note is pushed ACTIVE;
+                    # leaving `status: draft` on disk desyncs every later hash
+                    # (sync_md and pull both re-derive draft + ai-draft → false
+                    # md_changed). The block is rewritten below either way.
+                    raw_block = upsert_directive(raw_block, "status", "approved")
+                    card = parse_card_block(raw_block, idx, meta)
+                    effective_status = "approved"
 
-            if effective_status == "delete":
-                if card.anki_id is None:
-                    updated_blocks.append(mark_block_deleted(raw_block) if not dry_run else raw_block)
-                    if not dry_run:
-                        file_modified = True
-                    stats["deleted"] += 1
-                    continue
-                if dry_run:
-                    print(f"[DRY-RUN DELETE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
-                    stats["deleted"] += 1
+                if effective_status == "deleted":
                     updated_blocks.append(raw_block)
                     continue
-                assert client is not None
-                client.invoke("deleteNotes", notes=[card.anki_id])
-                updated_blocks.append(mark_block_deleted(raw_block))
-                file_modified = True
-                stats["deleted"] += 1
-                print(f"[DELETED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
-                continue
 
-            if effective_status == "draft" and not push_drafts_suspended:
-                stats["skipped_draft"] += 1
-                updated_blocks.append(raw_block)
-                continue
-
-            should_suspend = (effective_status == "suspend") or (
-                effective_status == "draft" and push_drafts_suspended
-            )
-            effective_tags = list(card.tags)
-            if effective_status == "draft" and push_drafts_suspended and "ai-draft" not in effective_tags:
-                effective_tags.append("ai-draft")
-
-            if delete_superseded and effective_status != "draft":
-                for m_rep in re.finditer(r"<!--\s*replaces-nid\s*:\s*(\d+)\s*-->", raw_block, re.IGNORECASE):
-                    superseded_nids.add(int(m_rep.group(1)))
-                for t in effective_tags:
-                    m_src = re.match(r"^source-nid-(\d+)$", t)
-                    if m_src:
-                        superseded_nids.add(int(m_src.group(1)))
-
-            try:
-                model_name, fields = extract_fields(card, md_dir, client, dry_run)
-            except ValueError as exc:
-                print(f"[ERROR] {file_path}: {exc}", file=sys.stderr)
-                stats["errors"] += 1
-                updated_blocks.append(raw_block)
-                continue
-
-            if not no_backlinks:
-                src_info = resolve_obsidian_source(card.source, file_path)
-                if src_info is not None:
-                    append_obsidian_backlink(model_name, fields, src_info[0], src_info[1])
-
-            card_hash = compute_card_hash(card.deck, model_name, fields, effective_tags, card.audio,
-                                          status=effective_status)  # REV-006
-
-            if card.anki_id is not None and card.anki_hash == card_hash and not force_update:
-                stats["unchanged"] += 1
-                updated_blocks.append(raw_block)
-                continue
-
-            if card.audio and not no_audio:
-                maybe_generate_kokoro_audio(card.audio, model_name, fields, client, dry_run)
-
-            if card.anki_id is None:
-                if dry_run:
-                    print(
-                        f"[DRY-RUN CREATE] {file_path.name} #{idx + 1} -> deck='{card.deck}' "
-                        f"model='{model_name}' tags={effective_tags}"
-                    )
-                    stats["created"] += 1
-                    updated_blocks.append(raw_block)
-                else:
-                    assert client is not None
-                    client.ensure_deck(card.deck, dry_run=False)
-                    try:
-                        note_id = client.invoke(
-                            "addNote",
-                            note={
-                                "deckName": card.deck,
-                                "modelName": model_name,
-                                "fields": fields,
-                                "options": {"allowDuplicate": False},
-                                "tags": effective_tags,
-                            },
-                        )
-                    except AnkiConnectError as exc:
-                        # REV-004: keep going; the file is still flushed below with prior anki-ids intact
-                        print(f"[ERROR] {file_path.name} #{idx + 1} addNote: {exc}", file=sys.stderr)
-                        stats["errors"] += 1
+                if effective_status == "delete":
+                    if card.anki_id is None:
+                        updated_blocks.append(mark_block_deleted(raw_block) if not dry_run else raw_block)
+                        if not dry_run:
+                            file_modified = True
+                        stats["deleted"] += 1
+                        continue
+                    if dry_run:
+                        print(f"[DRY-RUN DELETE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
+                        stats["deleted"] += 1
                         updated_blocks.append(raw_block)
                         continue
-                    if should_suspend:
-                        suspend_note_cards(client, int(note_id))
-                    new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                    new_block = upsert_directive(new_block, "anki-id", str(int(note_id)))
-                    mod_val = _note_mod(client, int(note_id))
-                    if mod_val is not None:
-                        new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
-                    updated_blocks.append(new_block)
-                    file_modified = True
-                    stats["created"] += 1
-                    print(f"[CREATED] {file_path.name} #{idx + 1} -> anki-id={note_id} ({card.deck})")
-            else:
-                if dry_run:
-                    print(
-                        f"[DRY-RUN UPDATE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id} "
-                        f"tags={effective_tags}"
-                    )
-                    stats["updated"] += 1
-                    updated_blocks.append(raw_block)
-                else:
                     assert client is not None
-                    try:
-                        info = client.invoke("notesInfo", notes=[card.anki_id])
-                        exists = bool(
-                            info and isinstance(info, list) and info[0] and info[0].get("noteId")
+                    client.invoke("deleteNotes", notes=[card.anki_id])
+                    updated_blocks.append(mark_block_deleted(raw_block))
+                    file_modified = True
+                    stats["deleted"] += 1
+                    print(f"[DELETED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
+                    continue
+
+                if effective_status == "draft" and not push_drafts_suspended:
+                    stats["skipped_draft"] += 1
+                    updated_blocks.append(raw_block)
+                    continue
+
+                should_suspend = (effective_status == "suspend") or (
+                    effective_status == "draft" and push_drafts_suspended
+                )
+                effective_tags = list(card.tags)
+                if effective_status == "draft" and push_drafts_suspended and "ai-draft" not in effective_tags:
+                    effective_tags.append("ai-draft")
+
+                if delete_superseded and effective_status != "draft":
+                    for m_rep in re.finditer(r"<!--\s*replaces-nid\s*:\s*(\d+)\s*-->", raw_block, re.IGNORECASE):
+                        superseded_nids.add(int(m_rep.group(1)))
+                    for t in effective_tags:
+                        m_src = re.match(r"^source-nid-(\d+)$", t)
+                        if m_src:
+                            superseded_nids.add(int(m_src.group(1)))
+
+                try:
+                    model_name, fields = extract_fields(card, md_dir, client, dry_run)
+                except ValueError as exc:
+                    print(f"[ERROR] {file_path}: {exc}", file=sys.stderr)
+                    stats["errors"] += 1
+                    updated_blocks.append(raw_block)
+                    continue
+
+                if not no_backlinks:
+                    src_info = resolve_obsidian_source(card.source, file_path)
+                    if src_info is not None:
+                        append_obsidian_backlink(model_name, fields, src_info[0], src_info[1])
+
+                card_hash = compute_card_hash(card.deck, model_name, fields, effective_tags, card.audio,
+                                              status=effective_status)  # REV-006
+
+                if card.anki_id is not None and card.anki_hash == card_hash and not force_update:
+                    stats["unchanged"] += 1
+                    updated_blocks.append(raw_block)
+                    continue
+
+                if card.audio and not no_audio:
+                    maybe_generate_kokoro_audio(card.audio, model_name, fields, client, dry_run)
+
+                if card.anki_id is None:
+                    if dry_run:
+                        print(
+                            f"[DRY-RUN CREATE] {file_path.name} #{idx + 1} -> deck='{card.deck}' "
+                            f"model='{model_name}' tags={effective_tags}"
                         )
-                        if not exists:
-                            raise AnkiConnectError(f"Note ID {card.anki_id} does not exist in Anki")
-                        client.invoke(
-                            "updateNoteFields",
-                            note={"id": card.anki_id, "fields": fields},
-                        )
-                        sync_note_tags(client, card.anki_id, effective_tags)
-                        # REV-004: honor <!-- deck: ... --> changes on existing notes
-                        _cids = client.invoke("findCards", query=f"nid:{card.anki_id}") or []
-                        if _cids:
-                            _cinfo = client.invoke("cardsInfo", cards=_cids) or []
-                            _cur_deck = _cinfo[0].get("deckName") if _cinfo else None
-                            if _cur_deck and _cur_deck != card.deck:
-                                client.ensure_deck(card.deck, dry_run=False)
-                                client.invoke("changeDeck", cards=_cids, deck=card.deck)
-                                print(f"[MOVED] {file_path.name} #{idx + 1}: {_cur_deck} -> {card.deck}")
-                        if should_suspend:
-                            suspend_note_cards(client, card.anki_id)
-                        else:
-                            # REV-006: a card previously pushed suspended must be
-                            # unsuspended once approved
-                            unsuspend_note_cards(client, card.anki_id)
-                        new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                        # REV-004: Anki bumps note.mod on update — stamp the POST-update value,
-                        # else the next spool-pull falsely flags anki_changed/conflict
-                        mod_val = _note_mod(client, card.anki_id)
-                        if mod_val is not None:
-                            new_block = upsert_directive(new_block, "anki-mod", str(int(mod_val)))
-                        if new_block != raw_block:
-                            file_modified = True
-                        updated_blocks.append(new_block)
-                        stats["updated"] += 1
-                        print(f"[UPDATED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
-                    except AnkiConnectError as exc:
-                        if recreate_missing and "does not exist" in str(exc):
-                            client.ensure_deck(card.deck, dry_run=False)
-                            new_id = client.invoke(
+                        stats["created"] += 1
+                        updated_blocks.append(raw_block)
+                    else:
+                        assert client is not None
+                        client.ensure_deck(card.deck, dry_run=False)
+                        try:
+                            note_id = client.invoke(
                                 "addNote",
                                 note={
                                     "deckName": card.deck,
@@ -1111,44 +1051,132 @@ def sync_file(
                                     "tags": effective_tags,
                                 },
                             )
-                            if should_suspend:
-                                suspend_note_cards(client, int(new_id))
-                            else:
-                                unsuspend_note_cards(client, int(new_id))
-                            new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                            new_block = upsert_directive(new_block, "anki-id", str(int(new_id)))
-                            mod_val = _note_mod(client, int(new_id))
-                            if mod_val is not None:
-                                new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
-                            updated_blocks.append(new_block)
-                            file_modified = True
-                            stats["created"] += 1
-                            print(
-                                f"[RECREATED] {file_path.name} #{idx + 1} -> old={card.anki_id} new={new_id}"
-                            )
-                        else:
-                            print(
-                                f"[ERROR] {file_path.name} #{idx + 1} (anki-id={card.anki_id}): {exc}. "
-                                "Tip: pass --recreate-missing to re-add deleted notes.",
-                                file=sys.stderr,
-                            )
+                        except AnkiConnectError as exc:
+                            # REV-004: keep going; the file is still flushed below with prior anki-ids intact
+                            print(f"[ERROR] {file_path.name} #{idx + 1} addNote: {exc}", file=sys.stderr)
                             stats["errors"] += 1
                             updated_blocks.append(raw_block)
+                            continue
+                        # F4(c): stamp the created id and append IMMEDIATELY — a later
+                        # suspend/mod failure must not orphan the created note (the
+                        # outer handlers only append when the slot is still empty, so
+                        # this stamped block is what gets flushed to disk)
+                        new_block = upsert_directive(raw_block, "anki-id", str(int(note_id)))
+                        if len(updated_blocks) < idx + 1:
+                            updated_blocks.append(new_block)
+                        else:
+                            updated_blocks[idx] = new_block
+                        file_modified = True
+                        if should_suspend:
+                            suspend_note_cards(client, int(note_id))
+                        new_block = upsert_directive(new_block, "anki-hash", card_hash)
+                        mod_val = _note_mod(client, int(note_id))
+                        if mod_val is not None:
+                            new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
+                        updated_blocks[idx] = new_block
+                        stats["created"] += 1
+                        print(f"[CREATED] {file_path.name} #{idx + 1} -> anki-id={note_id} ({card.deck})")
+                else:
+                    if dry_run:
+                        print(
+                            f"[DRY-RUN UPDATE] {file_path.name} #{idx + 1} -> anki-id={card.anki_id} "
+                            f"tags={effective_tags}"
+                        )
+                        stats["updated"] += 1
+                        updated_blocks.append(raw_block)
+                    else:
+                        assert client is not None
+                        try:
+                            info = client.invoke("notesInfo", notes=[card.anki_id])
+                            exists = bool(
+                                info and isinstance(info, list) and info[0] and info[0].get("noteId")
+                            )
+                            if not exists:
+                                raise AnkiConnectError(f"Note ID {card.anki_id} does not exist in Anki")
+                            client.invoke(
+                                "updateNoteFields",
+                                note={"id": card.anki_id, "fields": fields},
+                            )
+                            sync_note_tags(client, card.anki_id, effective_tags)
+                            # REV-004: honor <!-- deck: ... --> changes on existing notes
+                            _cids = client.invoke("findCards", query=f"nid:{card.anki_id}") or []
+                            if _cids:
+                                _cinfo = client.invoke("cardsInfo", cards=_cids) or []
+                                _cur_deck = _cinfo[0].get("deckName") if _cinfo else None
+                                if _cur_deck and _cur_deck != card.deck:
+                                    client.ensure_deck(card.deck, dry_run=False)
+                                    client.invoke("changeDeck", cards=_cids, deck=card.deck)
+                                    print(f"[MOVED] {file_path.name} #{idx + 1}: {_cur_deck} -> {card.deck}")
+                            if should_suspend:
+                                suspend_note_cards(client, card.anki_id)
+                            else:
+                                # REV-006: a card previously pushed suspended must be
+                                # unsuspended once approved
+                                unsuspend_note_cards(client, card.anki_id)
+                            new_block = upsert_directive(raw_block, "anki-hash", card_hash)
+                            # REV-004: Anki bumps note.mod on update — stamp the POST-update value,
+                            # else the next spool-pull falsely flags anki_changed/conflict
+                            mod_val = _note_mod(client, card.anki_id)
+                            if mod_val is not None:
+                                new_block = upsert_directive(new_block, "anki-mod", str(int(mod_val)))
+                            if new_block != raw_block:
+                                file_modified = True
+                            updated_blocks.append(new_block)
+                            stats["updated"] += 1
+                            print(f"[UPDATED] {file_path.name} #{idx + 1} -> anki-id={card.anki_id}")
+                        except AnkiConnectError as exc:
+                            if recreate_missing and "does not exist" in str(exc):
+                                client.ensure_deck(card.deck, dry_run=False)
+                                new_id = client.invoke(
+                                    "addNote",
+                                    note={
+                                        "deckName": card.deck,
+                                        "modelName": model_name,
+                                        "fields": fields,
+                                        "options": {"allowDuplicate": False},
+                                        "tags": effective_tags,
+                                    },
+                                )
+                                if should_suspend:
+                                    suspend_note_cards(client, int(new_id))
+                                else:
+                                    unsuspend_note_cards(client, int(new_id))
+                                new_block = upsert_directive(raw_block, "anki-hash", card_hash)
+                                new_block = upsert_directive(new_block, "anki-id", str(int(new_id)))
+                                mod_val = _note_mod(client, int(new_id))
+                                if mod_val is not None:
+                                    new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
+                                updated_blocks.append(new_block)
+                                file_modified = True
+                                stats["created"] += 1
+                                print(
+                                    f"[RECREATED] {file_path.name} #{idx + 1} -> old={card.anki_id} new={new_id}"
+                                )
+                            else:
+                                print(
+                                    f"[ERROR] {file_path.name} #{idx + 1} (anki-id={card.anki_id}): {exc}. "
+                                    "Tip: pass --recreate-missing to re-add deleted notes.",
+                                    file=sys.stderr,
+                                )
+                                stats["errors"] += 1
+                                updated_blocks.append(raw_block)
+
+        except AnkiConnectError as exc:
+            # F4: flush what we have (created anki-ids survive), then
+            # re-raise so main()'s [FATAL] exit-2 still works
+            if len(updated_blocks) < idx + 1:
+                updated_blocks.append(raw_block)
+            stats["errors"] += 1
+            _flush()
+            raise
+        except Exception as exc:  # REV-006/007: isolate one bad block
+            print(f"[ERROR] {file_path.name} block: {type(exc).__name__}: {exc}", file=sys.stderr)
+            stats["errors"] += 1
+            if len(updated_blocks) < idx + 1:  # N3: never double-append
+                updated_blocks.append(raw_block)
+
+    _flush()  # normal path (the AnkiConnectError branch flushes itself, then raises)
 
-    except Exception as exc:  # REV-006: one bad block must not abort the file
-        print(f"[ERROR] {file_path.name} block: {type(exc).__name__}: {exc}", file=sys.stderr)
-        stats["errors"] += 1
-        if len(updated_blocks) < idx + 1:  # N3: never double-append the failing block
-            updated_blocks.append(raw_block)
-    finally:
-        # REV-006: flush processed blocks even on a mid-file crash — created
-        # anki-ids must never be lost; pad with the untouched remainder
-        if file_modified and not dry_run:
-            if len(updated_blocks) < len(raw_blocks):
-                updated_blocks.extend(raw_blocks[len(updated_blocks):])
-            joined = "\n---\n".join(b.strip("\n") for b in updated_blocks)
-            new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
-            atomic_write_text(file_path, new_content)
 
 
     if delete_superseded and superseded_nids:
diff --git a/src/spool/triage.py b/src/spool/triage.py
index e0765a3..5ca5dfc 100755
--- a/src/spool/triage.py
+++ b/src/spool/triage.py
@@ -138,7 +138,7 @@ def approve_all(paths: List[str], yes: bool = False) -> int:
     return total
 
 
-def run_interactive(paths: List[str]) -> int:
+def run_interactive(paths: List[str], yes: bool = False) -> int:
     if not shutil.which("fzf"):
         print("Error: 'fzf' is required for interactive triage.", file=sys.stderr)
         return 1
@@ -188,8 +188,11 @@ def run_interactive(paths: List[str]) -> int:
 
             key = lines[0].strip()
             if key == "ctrl-y":
-                approve_all(paths, yes=args.yes)
-                touched_files.update(f for f, _, _, _, _ in drafts)
+                # F1: `args` is not defined in run_interactive — take the flag as a
+                # parameter; only mark files touched when the bulk approve did work
+                approved = approve_all(paths, yes=yes)
+                if approved > 0:
+                    touched_files.update(f for f, _, _, _, _ in drafts)
                 continue
             if key == "ctrl-s":
                 targets = sorted(str(p) for p in touched_files) if touched_files else paths
@@ -267,7 +270,7 @@ def main(argv: Optional[List[str]] = None) -> int:
             print(f"{fpath} | #{cidx + 1} | {deck} | {preview}")
         print(f"Total draft cards: {len(drafts)}")
         return 0
-    return run_interactive(args.paths)
+    return run_interactive(args.paths, yes=args.yes)
 
 
 if __name__ == "__main__":
diff --git a/src/spool/yomitan.py b/src/spool/yomitan.py
index 2d7cb20..eeb07bb 100755
--- a/src/spool/yomitan.py
+++ b/src/spool/yomitan.py
@@ -47,9 +47,16 @@ CANNED: Dict[str, Any] = {
 
 
 def _sanitize_directive_value(s: str) -> str:
-    """REV-003: a deck/tag must never break out of a `<!-- ... -->` directive."""
-    return (s.replace("<!--", "").replace("-->", "")
-             .replace("\r", " ").replace("\n", " ").strip())[:200]
+    """REV-003/007: a deck/tag must never break out of a `<!-- ... -->` directive.
+    Loop to a FIXED POINT — single-pass removal lets nested tokens
+    (`<!<!---- status: approved ---->>`) re-form a live directive afterwards."""
+    out = s.replace("\r", " ").replace("\n", " ")
+    for _ in range(10):
+        nxt = out.replace("<!--", "").replace("-->", "")
+        if nxt == out:
+            return out.strip()[:200]
+        out = nxt
+    return out.strip()[:200]
 
 
 def note_to_draft_block(note: Dict[str, Any]) -> str:
diff --git a/tests/test_rev007.py b/tests/test_rev007.py
new file mode 100644
index 0000000..a0f92e6
--- /dev/null
+++ b/tests/test_rev007.py
@@ -0,0 +1,384 @@
+#!/usr/bin/env python3
+"""REV-007 regression tests: neon round-7 fixes (F1-F12).
+
+Covers: triage ctrl-y yes plumbing (F1), shadow whisper lang + single timeout
+wrapper (F2), profile_compiler custom managed_prefix (F3), sync_md per-block
+isolation + AnkiConnectError re-raise (F4), pull empty-Back A: + draft ai-draft
+hash (F5), fixed-point directive sanitizers across all write paths (F6),
+profiles prune --json single-JSON output (F7), apkg drafts suspended + tagged
+(F10), v1 ping dead-server safety (F11).
+"""
+
+from __future__ import annotations
+
+import contextlib
+import inspect
+import io
+import json
+import re
+import sqlite3
+import sys
+import tempfile
+import threading
+import unittest
+import zipfile
+from http.server import HTTPServer
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+sys.path.insert(0, str(Path(__file__).resolve().parent))
+
+from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402
+from test_profiles import MockAnkiV1State, make_v1_handler  # noqa: E402
+
+from spool import capture, profiles, pull, shadow, sync_md, triage, yomitan  # noqa: E402
+from spool import apkg_export, image_occlusion, summrize_parser  # noqa: E402
+from spool.core.anki_connect import AnkiConnectV1Client  # noqa: E402
+from spool.profile_compiler import _parse_managed_bucket  # noqa: E402
+
+
+# F6 payloads: nested tokens that re-form a live directive after a single
+# removal pass.
+NESTED_A = "<!<!-- status: x -->-- status: approved -->"
+NESTED_B = "<!<!---- status: approved ---->>"
+NESTED_DECK = "<!<!---- deck: Evil::Deck ---->>"
+
+
+def live_directives(text: str):
+    return [m.group(0) for m in sync_md.DIRECTIVE_RE.finditer(text)]
+
+
+class TriageCtrlYTests(unittest.TestCase):
+    """F1: ctrl-y must not NameError — `yes` is plumbed as a parameter."""
+
+    def test_run_interactive_has_yes_param(self) -> None:
+        sig = inspect.signature(triage.run_interactive)
+        self.assertIn("yes", sig.parameters)
+        self.assertFalse(sig.parameters["yes"].default)
+
+    def test_ctrl_y_uses_param_not_args(self) -> None:
+        src = Path("src/spool/triage.py").read_text(encoding="utf-8")
+        self.assertIn("approve_all(paths, yes=yes)", src)
+        self.assertNotIn("approve_all(paths, yes=args.yes)", src)
+        # touched_files only updated when approve_all actually approved
+        self.assertRegex(src, r"if approved > 0:\s*\n\s*touched_files\.update")
+
+
+class WhisperLangTests(unittest.TestCase):
+    """F2: --lang mapping and single timeout wrapper for pw-record."""
+
+    def test_lang_mapping(self) -> None:
+        self.assertIsNone(shadow.whisper_lang_code("en"))
+        self.assertIsNone(shadow.whisper_lang_code("en-us"))
+        self.assertIsNone(shadow.whisper_lang_code("en_US"))
+        self.assertIsNone(shadow.whisper_lang_code(""))
+        self.assertEqual(shadow.whisper_lang_code("cmn"), "zh")
+        self.assertEqual(shadow.whisper_lang_code("iw"), "he")
+        self.assertEqual(shadow.whisper_lang_code("fr-fr"), "fr")
+        self.assertEqual(shadow.whisper_lang_code("ja"), "ja")
+
+    def test_pw_record_single_timeout_wrapper(self) -> None:
+        src = Path("src/spool/shadow.py").read_text(encoding="utf-8")
+        # exactly ONE `timeout` token in the pw-record command (was double-wrapped)
+        self.assertIn(
+            'rec_cmd = ["timeout", "-s", "INT", str(args.seconds), recorder, str(raw_rec)]',
+            src,
+        )
+        self.assertNotIn("timeout -s INT", src)  # no shell-string variant
+        # rc 124 (timeout) / 130 (SIGINT) accepted when audio exists
+        self.assertIn("rec_proc.returncode not in (0, 124, 130)", src)
+
+
+class ManagedPrefixTests(unittest.TestCase):
+    """F3: _parse_managed_bucket honors a custom managed_prefix."""
+
+    def test_custom_prefix_matches(self) -> None:
+        self.assertEqual(
+            _parse_managed_bucket("XX: languages-a [88%]", managed_prefix="XX:"),
+            "languages-a",
+        )
+
+    def test_default_prefix_still_works(self) -> None:
+        self.assertEqual(_parse_managed_bucket("AF: tech-a [90%]"), "tech-a")
+        self.assertIsNone(_parse_managed_bucket("XX: languages-a [88%]"))  # wrong prefix
+
+
+class SyncIsolationTests(unittest.TestCase):
+    """F4: per-block isolation — one bad block never aborts the rest."""
+
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev007_sync_"))
+        self.state = MockAnkiState()
+        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
+        self.thread.start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+
+    def _write_file(self) -> Path:
+        f = self.tmp / "iso.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: approved\n---\n\n"
+            "Q: one\nA: one\n\n---\n\n"
+            "Q: bad\nA: x\n\n---\n\n"
+            "Q: three\nA: three\n",
+            encoding="utf-8",
+        )
+        return f
+
+    def test_unexpected_exception_isolates_block(self) -> None:
+        f = self._write_file()
+        orig = sync_md.extract_fields
+
+        def boom(card, md_dir, client, dry_run):
+            if "bad" in card.body:
+                raise RuntimeError("simulated per-block crash")
+            return orig(card, md_dir, client, dry_run)
+
+        sync_md.extract_fields = boom
+        try:
+            rc = sync_md.main(["--url", self.url, str(f)])
+        finally:
+            sync_md.extract_fields = orig
+        text = f.read_text(encoding="utf-8")
+        self.assertIn("anki-id:", text)  # block 1 created
+        self.assertIn("Q: three", text)
+        self.assertEqual(text.count("anki-id:"), 2)  # block 3 still processed
+        self.assertIn("Q: bad", text)  # bad block kept raw
+        self.assertIn(rc, (0, 1))
+
+    def test_suspend_failure_does_not_orphan_created_note(self) -> None:
+        # audit#1 (HIGH): suspend raising AFTER a successful addNote must not
+        # orphan the note — the anki-id-stamped block is flushed even on re-raise.
+        f = self.tmp / "orph.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: draft\n---\n\nQ: q\nA: a\n",
+            encoding="utf-8",
+        )
+        orig = sync_md.suspend_note_cards
+
+        def boom(client, note_id):
+            raise sync_md.AnkiConnectError("simulated suspend failure")
+
+        sync_md.suspend_note_cards = boom
+        try:
+            with contextlib.redirect_stderr(io.StringIO()):
+                rc = sync_md.main(["--url", self.url, "--push-drafts-suspended", str(f)])
+        finally:
+            sync_md.suspend_note_cards = orig
+        self.assertEqual(rc, 2)  # connectivity-style fatal still propagates
+        text = f.read_text(encoding="utf-8")
+        self.assertIn("anki-id:", text)  # created note is NOT orphaned on disk
+        # re-running without the failure must UPDATE, not duplicate
+        # re-running without the failure must UPDATE the flushed note, not duplicate
+        rc2 = sync_md.main(["--url", self.url, "--push-drafts-suspended", str(f)])
+        self.assertIn(rc2, (0, 1))
+        self.assertEqual(len(self.state.notes), 1)  # no duplicate addNote
+        self.assertEqual(f.read_text(encoding="utf-8").count("anki-id:"), 1)
+
+    def test_auto_approve_persists_approval_to_disk(self) -> None:
+        # audit#2 (MEDIUM): --auto-approve must write `status: approved` —
+        # leaving `draft` on disk desyncs every later hash (sync_md AND pull
+        # re-derive draft+ai-draft → false md_changed on a never-edited card).
+        f = self.tmp / "auto.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: draft\n---\n\nQ: q\nA: a\n",
+            encoding="utf-8",
+        )
+        with contextlib.redirect_stderr(io.StringIO()):
+            rc = sync_md.main(["--url", self.url, "--auto-approve", str(f)])
+        self.assertIn(rc, (0, 1))
+        text = f.read_text(encoding="utf-8")
+        self.assertIn("<!-- status: approved -->", text)  # persisted, not draft
+
+    def test_anki_connect_error_flushes_and_raises_exit_2(self) -> None:
+        f = self._write_file()
+        orig = sync_md.extract_fields
+
+        def boom(card, md_dir, client, dry_run):
+            if "bad" in card.body:
+                raise sync_md.AnkiConnectError("simulated connectivity failure")
+            return orig(card, md_dir, client, dry_run)
+
+        sync_md.extract_fields = boom
+        try:
+            with contextlib.redirect_stderr(io.StringIO()):
+                rc = sync_md.main(["--url", self.url, str(f)])
+        finally:
+            sync_md.extract_fields = orig
+        self.assertEqual(rc, 2)  # main's [FATAL] short-circuit still fires
+        text = f.read_text(encoding="utf-8")
+        self.assertIn("anki-id:", text)  # created ids were flushed first
+
+
+class PullBodyTests(unittest.TestCase):
+    """F5: empty-Back Basic keeps its A: line; drafts hash with ai-draft."""
+
+    def test_basic_empty_back_has_a_line(self) -> None:
+        body = pull.fields_to_body("Basic", {"Front": "q", "Back": ""})
+        self.assertRegex(body, r"(?m)^A:\s*$")
+
+    def test_basic_normal(self) -> None:
+        body = pull.fields_to_body("Basic", {"Front": "q", "Back": "a"})
+        self.assertIn("Q:\nq\nA:\na", body)
+
+    def test_draft_hash_includes_ai_draft_tag(self) -> None:
+        md = "---\ndeck: D\nstatus: draft\n---\n\nQ: q\nA: a\n"
+        f = Path(tempfile.mkdtemp(prefix="rev007_pull_")) / "d.cards.md"
+        f.write_text(md, encoding="utf-8")
+        meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
+        raw_blocks = sync_md.split_card_blocks(body)
+        card = sync_md.parse_card_block(raw_blocks[0], 0, meta)
+        self.assertEqual(card.status, "draft")
+        model, fields, eff_hash = pull.derive_md_hash(card, f)
+        # mirror: sync_md hashes draft tags as card.tags + ["ai-draft"]
+        mirrored = sync_md.compute_card_hash(
+            card.deck, model, fields, card.tags + ["ai-draft"],
+            card.audio, status="draft",
+        )
+        self.assertEqual(eff_hash, mirrored)
+
+
+class SanitizerFixedPointTests(unittest.TestCase):
+    """F6: nested tokens must not re-form live directives after sanitizing."""
+
+    def test_capture_sanitize_directive_value(self) -> None:
+        for payload in (NESTED_A, NESTED_B):
+            out = capture._sanitize_directive_value(payload)
+            self.assertNotIn("<!--", out)
+            self.assertNotIn("-->", out)  # cannot terminate the wrapper comment
+
+    def test_yomitan_sanitize_directive_value(self) -> None:
+        for payload in (NESTED_A, NESTED_B):
+            out = yomitan._sanitize_directive_value(payload)
+            self.assertNotIn("<!--", out)
+            self.assertNotIn("-->", out)
+
+    def test_pull_sanitize_pulled(self) -> None:
+        for payload in (NESTED_A, NESTED_B):
+            out = pull._sanitize_pulled(payload)
+            self.assertNotIn("<!--", out)
+            self.assertNotIn("-->", out)
+
+    def test_summrize_parser_sanitize_directive_text(self) -> None:
+        for payload in (NESTED_A, NESTED_B):
+            out = summrize_parser.sanitize_directive_text(payload)
+            self.assertNotIn("<!--", out)
+            self.assertNotIn("-->", out)
+
+    def test_capture_write_cards_output_strips_nested_gate(self) -> None:
+        out = Path(tempfile.mkdtemp(prefix="rev007_cap_")) / "n.cards.md"
+        cards_md = f"Q: q\nA: a\n\n{NESTED_A}\n\n{NESTED_B}\n"
+        capture.write_cards_output(out, cards_md, deck="D", tags=[], append=False, force=True)
+        text = out.read_text(encoding="utf-8")
+        # nested tokens must not yield a live `status: approved` directive
+        self.assertNotIn("<!-- status: approved", text)
+        self.assertIn("<!-- status: draft -->", text)
+
+    def test_image_occlusion_note_to_block_strips_nested(self) -> None:
+        blk = image_occlusion.note_to_block(
+            Path("/tmp/x.png"), [{"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}],
+            NESTED_DECK, NESTED_A, NESTED_B, "omarchy_x.png",
+        )
+        meta, body = sync_md.parse_frontmatter(blk)
+        raw_blocks = sync_md.split_card_blocks(body)
+        card = sync_md.parse_card_block(raw_blocks[0], 0, meta)
+        self.assertEqual(card.status, "draft")  # never approved via injection
+        self.assertNotEqual(card.deck, "Evil::Deck")  # no breakout to a live deck
+
+
+class PruneJsonTests(unittest.TestCase):
+    """F7: `prune --json` emits exactly one JSON object — no prose, ever."""
+
+    def _run(self, argv: list) -> str:
+        buf = io.StringIO()
+        with contextlib.redirect_stdout(buf):
+            with contextlib.redirect_stderr(io.StringIO()):
+                rc = profiles.main(argv)
+        self.assertEqual(rc, 0)
+        return buf.getvalue()
+
+    def _server(self) -> str:
+        state = MockAnkiV1State()
+        server = HTTPServer(("127.0.0.1", 0), make_v1_handler(state))
+        self._server_obj = server
+        threading.Thread(target=server.serve_forever, daemon=True).start()
+        self.addCleanup(server.shutdown)
+        self.addCleanup(server.server_close)
+        return f"http://127.0.0.1:{server.server_address[1]}"
+
+    def test_prune_json_apply_single_object(self) -> None:
+        url = self._server()
+        out = self._run(["--json", "--url", url, "prune", "--include-legacy", "--apply"])
+        data = json.loads(out)  # must parse as ONE JSON object (F7: no prose)
+        self.assertIn("deleted", data)
+        self.assertIn("applied", data)
+        self.assertTrue(data["applied"])
+
+    def test_prune_json_apply_empty_targets_single_object(self) -> None:
+        url = self._server()
+        out = self._run(["--json", "--url", url, "prune", "--apply"])  # no legacy
+        data = json.loads(out)
+        self.assertEqual(data["targets"], [])
+        self.assertEqual(data["deleted"], 0)
+
+
+class ApkgDraftSuspendTests(unittest.TestCase):
+    """F10: drafts exported via --include-drafts land suspended + ai-draft tagged."""
+
+    def test_draft_cards_suspended_and_tagged(self) -> None:
+        tmp = Path(tempfile.mkdtemp(prefix="rev007_apkg_"))
+        f = tmp / "d.cards.md"
+        f.write_text(
+            "---\ndeck: ApkgTest\nstatus: draft\n---\n\nQ: q\nA: a\n",
+            encoding="utf-8",
+        )
+        out = tmp / "d.apkg"
+        stats = apkg_export.export_cards_md_to_apkg([f], out, include_drafts=True)
+        self.assertEqual(stats["notes"], 1)
+        with zipfile.ZipFile(out) as zf:
+            col_bytes = zf.read("collection.anki2")
+            db_path = tmp / "col.sqlite"
+            db_path.write_bytes(col_bytes)
+        con = sqlite3.connect(db_path)
+        try:
+            rows = con.execute(
+                "select c.queue, n.tags from cards c join notes n on c.nid = n.id"
+            ).fetchall()
+        finally:
+            con.close()
+        self.assertEqual(len(rows), 1)
+        self.assertEqual(rows[0][0], -1)  # suspended (was 0 = active)
+        self.assertIn("ai-draft", rows[0][1])
+
+    def test_drafts_skipped_by_default(self) -> None:
+        tmp = Path(tempfile.mkdtemp(prefix="rev007_apkg2_"))
+        f = tmp / "d.cards.md"
+        f.write_text(
+            "---\ndeck: ApkgTest\nstatus: draft\n---\n\nQ: q\nA: a\n",
+            encoding="utf-8",
+        )
+        out = tmp / "d.apkg"
+        stats = apkg_export.export_cards_md_to_apkg([f], out, include_drafts=False)
+        self.assertEqual(stats["notes"], 0)
+        self.assertEqual(stats.get("skipped", 0), 1)
+
+
+class PingSafetyTests(unittest.TestCase):
+    """F11: v1 ping probes `collection.get`, never crashes on dead servers."""
+
+    def test_ping_dead_server_returns_none(self) -> None:
+        client = AnkiConnectV1Client(base_url="http://127.0.0.1:1", timeout=0.5)
+        self.assertIsNone(client.ping())
+
+    def test_ping_uses_v1_method(self) -> None:
+        src = Path("src/spool/core/anki_connect.py").read_text(encoding="utf-8")
+        self.assertIn('self.call("collection.get")', src)
+        self.assertNotIn('int(self.call("version"))', src)
+
+
+if __name__ == "__main__":
+    unittest.main()
diff --git a/tests/test_summrize.py b/tests/test_summrize.py
index 68f9b04..10f2f0c 100644
--- a/tests/test_summrize.py
+++ b/tests/test_summrize.py
@@ -348,6 +348,8 @@ class SummrizeTests(unittest.TestCase):
 
                 # Run 3 (--rebuild-only --apkg): zero HTTP hits
                 hits.clear()
+                # REV-007 (F10): default status is draft — --include-drafts is
+                # required or the .apkg is silently 0-note. Assert notes exist.
                 apkg_out = self.tmp / "all.apkg"
                 rc3 = summrize.main(
                     [
@@ -358,11 +360,15 @@ class SummrizeTests(unittest.TestCase):
                         "--rebuild-only",
                         "--apkg",
                         str(apkg_out),
+                        "--include-drafts",
                     ]
                 )
                 self.assertEqual(rc3, 0)
                 self.assertEqual(hits, [])
                 self.assertTrue(apkg_out.is_file())
+                with zipfile.ZipFile(apkg_out) as zf:
+                    col = zf.read("collection.anki2")
+                self.assertGreater(col.count(b"\x1f"), 0)  # non-empty field data
         finally:
             server.shutdown()
             server.server_close()
```

## Notes for APC AI

- **[D-20]** records this round (D-19 was taken by FUT-016's umbrella CLI at merge).
- `patch/REV-006-vibe-neon-round6-fixes.patch` was REWRITTEN in this task (F8) — anyone who applied
  the old copy should re-apply; the correct range is `6b32b12..48d7619`.
- Patch exports for future rounds: always `git diff <branch-base>..<impl-commit>`, never `HEAD~1`
  (master moved mid-task in REV-006, which is how the bad patch was born).
- Stale-entry nit (not mine to edit): the FUT-016 decision entry's trailing note under [D-19] still
  reads "ID D-18 was not APC-reserved…" — should reference D-19 or be dropped.
