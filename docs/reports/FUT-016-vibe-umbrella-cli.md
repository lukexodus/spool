# FUT-016 — Unified umbrella CLI: `spool <command> [args...]` (loom-style)

- **Task:** FUT-016 (operator request, 2026-11-30) · **Agent:** vibe
- **Branch/worktree:** `task/FUT-016` @ `../spool-FUT-016` (from master `6b32b12`)
- **Status:** `done` — `docs/tasks/status.md` row FUT-016; decision **[D-19]** (renumbered from D-18 at merge — REV-006 took D-18); patch `patch/FUT-016-vibe-umbrella-cli.patch`

## Executive Summary

Spool now has a loom-style umbrella CLI: **`spool <command> [args...]`** — e.g.
`spool tui`, `spool dashboard --port 8091`, `spool stats --json`, `spool sync-md --dry-run`.
New `src/spool/cli.py` maps 25 command names to the existing modules and calls their
`main(rest)`, so the umbrella is **behavior-identical** to the `spool-*`/`anki-*` binaries
(same argparse parsers, flags, exit codes; `spool <cmd> --help` passes straight through).
Bare `spool` lists all commands (exit 0); unknown command → help on stderr, exit 2.
Stdlib-only (`dependencies = []` stays — loom's Typer pattern is not available). All
existing entrypoints are untouched; the umbrella is purely additive and registered in
`pyproject.toml` (`spool = "spool.cli:main"`) and `scripts/install-bin.sh` (`cli.py:spool`,
symlink-only — the REV-004 never-clobber guard applies, so a real `~/.local/bin/spool`
file would be skipped, not overwritten).

## Implementation details

- **`src/spool/cli.py`** (new, ~120 lines): `COMMANDS` table (name → module + one-line help,
  names mirroring the `spool-<name>` scripts), lazy `importlib` import per command (so
  `spool stats --json` never imports curses), `inspect.signature` forwarding of injectable
  test hooks (`paths`/`gateway_factory`, used by `tui`) to subcommands that accept them,
  no-argv modules (`hub`, `mcp`) dispatched without args. Carries the `_SRC_ROOT` sys.path
  bootstrap so the `~/.local/bin/spool` symlink runs standalone (pinned by the existing
  script-mode `test_every_entrypoint_help_smoke`).
- **`pyproject.toml`**: `spool = "spool.cli:main"` first in `[project.scripts]` (note: the
  comment deliberately avoids `[` — `tests/test_packaging._pyproject_scripts` splits the
  section on `[`).
- **`scripts/install-bin.sh`**: `"cli.py:spool"` entry (spool only; no `anki-` alias).
- **`scripts/apc-bundle.sh`**: `src/spool/cli.py` added to `PROFILE_DEV` (required by
  `test_bundle_dev_covers_all_src_modules`).
- **`tests/test_packaging.py`**: new `UmbrellaCliTests` — entrypoint registered + installed +
  bundled; every `spool <cmd>` matches its `spool-<cmd>` script's module (drift guard);
  help/unknown-command exit codes; hermetic dispatch `spool tui --print --screen overview`
  with fixture DB + dead-end gateway (proves the umbrella reaches the real module main).
- **Docs**: README §9 umbrella paragraph; USER-GUIDE §2 note + §3 command table row
  ("all 25 + umbrella"); `complete-context.md` CLI-layer line; `status.md` FUT-016 row;
  `high-level-tasks.md` FUT-016 row; decision-log **[D-19]** (originally D-18; note for APC: not
  APC-reserved, renumber at merge if needed).

## Verification & test evidence

- `python3 -m unittest discover -s tests`: **118 tests, 1 pre-existing environmental error**
  (`test_phase4e...test_leech_sweep_refuses_collection_wide_suspend` — a `cardsInfo` call
  that times out against the **live** AnkiConnect on `127.0.0.1:8765` on this machine;
  fails identically on clean master `6b32b12`, passes when Anki isn't hanging — not caused
  by this change; no FUT-016 file is involved).
- `tests.test_packaging` + `tests.test_dashboard`: **25/25 OK**, incl. all 4 new
  `UmbrellaCliTests` and the pre-existing entrypoint/installer/hub/bundle guards (now
  covering `cli.py`).
- Live smoke (this machine): `python3 src/spool/cli.py` prints the command list (rc 0);
  `spool tui --print --screen overview` renders a real frame (`◈ spool-tui [overview]
  source=ankiconnect scheduler=fsrs`, rc 0); `spool bogus` → rc 2 with "unknown command".
- `python3 scripts/validate-report.py docs/reports/FUT-016-vibe-umbrella-cli.md --require-patch` → PASSED.

## Git diff (verbatim `git diff`, tracked modifications + new cli.py via intent-to-add)

```diff
diff --git i/README.md w/README.md
index 9240008..1658c18 100644
--- i/README.md
+++ w/README.md
@@ -203,7 +203,12 @@ Your `~/.customizations/.config/hypr/bindings.lua` loads [anki-binds.lua](file:/
 
 ## 9. CLI Toolkit Reference
 
-All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on `$PATH`):
+All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on `$PATH`).
+There is also a loom-style umbrella CLI: **`spool <command> [args...]`** (e.g.
+`spool tui`, `spool dashboard --port 8091`, `spool stats --json`) — it dispatches to
+the exact same tools as the `spool-*`/`anki-*` binaries below, so flags and exit
+codes are identical (`spool <command> --help` shows a tool's flags; bare `spool`
+lists all commands). See [cli.py](file:///home/lukexodus/projects/spool/src/spool/cli.py).
 
 | Command | Script | Purpose |
 | :--- | :--- | :--- |
diff --git i/docs/context/complete-context.md w/docs/context/complete-context.md
index 2fd8ebd..76e6dbf 100644
--- i/docs/context/complete-context.md
+++ w/docs/context/complete-context.md
@@ -36,7 +36,8 @@ flashcards; Anki is the review runtime, reached strictly through AnkiConnect
 Layered (see `docs/specs/phase4-core-architecture.md` `[D-04]`):
 
 ```text
-CLI layer      spool-hub (fzf palette) + 25 spool-*/anki-* commands (--json)
+CLI layer      `spool <command>` umbrella (src/spool/cli.py, loom-style) over spool-hub
+               (fzf palette) + 25 spool-*/anki-* commands (--json) — same module main()s
 feature layer  pure computations (retention math, merge plans, HTML<->MD)
 core layer     src/spool/core/ — the ONLY place that touches Anki or paths
                  anki_connect.py | sqlite_ro.py | anki_gateway.py
diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
index b08cd1e..c6f5b39 100644
--- i/docs/decisions/decision-log.md
+++ w/docs/decisions/decision-log.md
@@ -163,3 +163,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Round 5's blocker was a self-inflicted REV-004 regression caught only because neon traced the function-local import; the static bootstrap guard now prevents the whole class. Suspended-leech visibility and deck-name decoding were verified against the live DB schema. **Correction to D-16:** the tier epsilon is `1e-6`, not `1e-9` (hotfix `b0149ce`) — 1e-9 still left float32-stored 0.88 outside the band.
 - **Affects:** `src/spool/capture.py`, `profile_compiler.py`, `leech_doctor.py`, `leech_sweep.py`, `core/sqlite_ro.py`, `core/tiers.py`, `pull.py`, `deck_merge.py`, `mcp_server.py`, `scripts/task-worktree.sh`, `omarchy/local.anki/BarWidget.qml`, tests, docs.
 - **Note for APC:** ID D-17 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-18]** Spool gains a loom-style unified umbrella CLI: `spool <command> [args...]`.
+- **Date / Session:** 2026-11-30 (task FUT-016, operator request)
+- **Decision:** new `src/spool/cli.py` maps 25 command names (`tui`, `dashboard`, `stats`, `sync-md`, …) to the existing modules and calls their `main(rest)` — so `spool tui` is byte-identical in behavior to `spool-tui`/`anki-tui` (same argparse parsers, flags, exit codes; `spool <cmd> --help` passes through). Bare `spool` prints the command list (exit 0); unknown command exits 2 with help on stderr. No new dependencies (stdlib only — loom's Typer approach is unavailable under `dependencies = []`). Registered as `spool = "spool.cli:main"` in `pyproject.toml` `[project.scripts]` and as `"cli.py:spool"` in `scripts/install-bin.sh` (symlink-only; the REV-004 never-clobber guard applies). The module carries the `_SRC_ROOT` sys.path bootstrap so the `~/.local/bin/spool` symlink executes standalone (pinned by the existing `test_every_entrypoint_help_smoke` script-mode test). All existing `spool-*`/`anki-*` entrypoints are untouched — the umbrella is additive. Guards: `UmbrellaCliTests` in `tests/test_packaging.py` (entrypoint registered + installed + bundled, every `spool <cmd>` matches its `spool-<cmd>` script's module, help/unknown-command behavior, hermetic dispatch to `tui --print` with injected paths/gateway). `apc-bundle.sh` PROFILE_DEV lists `src/spool/cli.py`; README §9 documents it.
+- **Reasoning:** the operator wants one memorable entrypoint (`spool ...`) like loom's `loom weave run` UX, without forking behavior into two parsers — dispatching to the same `main()` guarantees the umbrella can never drift from the binaries. `hub` (fzf palette) and `mcp` (stdio) take no argv and are dispatched without args.
+- **Affects:** `src/spool/cli.py` (new), `pyproject.toml`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_packaging.py`, `README.md`, `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
+- **Note for APC:** ID D-18 was not APC-reserved; renumber at merge if needed.
diff --git i/docs/guide/USER-GUIDE.md w/docs/guide/USER-GUIDE.md
index 6402f07..a29b6c9 100644
--- i/docs/guide/USER-GUIDE.md
+++ w/docs/guide/USER-GUIDE.md
@@ -45,6 +45,11 @@ read/understand (vault, PDF, loom weave)
 
 Quick start in one command: **`anki-hub`** — a single fzf palette listing all 31 actions (drafting, triage, sync, pull, stats, doctor, profiles, scraping).
 
+Every tool also answers to the loom-style umbrella CLI: **`spool <command> [args...]`**
+(e.g. `spool triage`, `spool sync-md --dry-run`, `spool dashboard`, `spool tui --print`) —
+same tools, same flags, same exit codes as the `spool-*`/`anki-*` binaries; bare `spool`
+lists all commands.
+
 ### Step by step
 
 | Step | Command | What happens |
@@ -60,10 +65,11 @@ Quick start in one command: **`anki-hub`** — a single fzf palette listing all
 
 Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift), `anki-deck-merge` (tier consolidation plan), `anki-bridge` (cross-domain synthesis cards), `anki-shadow` (speaking drills).
 
-## 3. Command reference (all 25)
+## 3. Command reference (all 25 + umbrella)
 
 | Command | One-liner | Writes? |
 | :--- | :--- | :--- |
+| `spool` | umbrella CLI — `spool <command> [args...]` runs any row below (loom-style); bare `spool` lists commands | via subcommands |
 | `spool-hub` | fzf palette of everything | via subcommands |
 | `spool-capture` | clipboard/stdin/OCR/vault-note → draft `.cards.md` | md (drafts) |
 | `spool-loom-batch` | loom topic dir → deduplicated `.cards.md` | md (drafts) |
diff --git i/docs/tasks/high-level-tasks.md w/docs/tasks/high-level-tasks.md
index 7baaa06..fa45698 100644
--- i/docs/tasks/high-level-tasks.md
+++ w/docs/tasks/high-level-tasks.md
@@ -31,3 +31,4 @@ This document logs **completed architecture** and **future feature ideas / integ
 | `FUT-013` | **`spool-yomitan` Browser Mining** | Route Yomitan / asbplayer AnkiConnect captures into `.cards.md` drafts with vault backlinks (builds on FUT-007's `--new`). |
 | `FUT-014` | **MCP Write Tools** | Expose capture / triage / leech-doctor as write tools through `anki-mcp` so agents can draft cards directly (human-gated). |
 | `FUT-015` | **Sync Conflict Resolution** | `anki-pull --on-conflict skip|pull|push` + `--interactive` fzf picker for cards changed on both sides. |
+| `FUT-016` | **Unified `spool` umbrella CLI** | Loom-style `spool <command> [args...]` (`spool tui`, `spool dashboard`, …) dispatching to the existing per-tool `main()`s, alongside the `spool-*`/`anki-*` binaries — stdlib-only, no new deps. |
diff --git i/docs/tasks/status.md w/docs/tasks/status.md
index 9d8c626..6d6d732 100644
--- i/docs/tasks/status.md
+++ w/docs/tasks/status.md
@@ -78,6 +78,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | REV-004 | Apply neon round-4 review (stale anki-mod, sync atomicity, capture/summrize human-gate, tier epsilon callers, offline schema in core, script/test hardening) | `done` | 101/101 tests OK; decision **D-16**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-004-vibe-neon-round4-fixes.md) |
 | REV-005 | Apply neon round-5 review (capture bootstrap blocker, replaces-nid allowlist, append metadata stamping, suspended-leech visibility, --- escaping, \x1f deck names, MCP url/db_path guards, AF-name tier routing) | `done` | 114/114 tests OK; decision **D-17**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-005-vibe-neon-round5-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
+| FUT-016 | Unified umbrella CLI: `spool <command> [args...]` (loom-style), e.g. `spool tui`, `spool dashboard`, `spool stats --json` | `done` | `src/spool/cli.py` dispatches to the same module `main()` as every `spool-*`/`anki-*` binary (identical flags/exit codes; `spool <cmd> --help` passes through); registered in `pyproject.toml` (`spool = "spool.cli:main"`), `install-bin.sh` (`cli.py:spool`, symlink-only, never clobbers), `apc-bundle.sh` PROFILE_DEV; packaging guards + 4 new `UmbrellaCliTests`; decision **D-18**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-016-vibe-umbrella-cli.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git i/pyproject.toml w/pyproject.toml
index 27e8912..6a47717 100644
--- i/pyproject.toml
+++ w/pyproject.toml
@@ -11,6 +11,9 @@ requires-python = ">=3.11"
 dependencies = []
 
 [project.scripts]
+# Unified umbrella CLI (loom-style): `spool <command> ...` — dispatches to
+# the same module main() as the spool-<command> aliases below.
+spool = "spool.cli:main"
 # Primary Spool CLI aliases
 spool-sync-md = "spool.sync_md:main"
 spool-capture = "spool.capture:main"
diff --git i/scripts/apc-bundle.sh w/scripts/apc-bundle.sh
index 05f1c5d..24dd5be 100755
--- i/scripts/apc-bundle.sh
+++ w/scripts/apc-bundle.sh
@@ -23,6 +23,7 @@ PROFILE_CORE=(
 
 PROFILE_DEV=(
   "${PROFILE_CORE[@]}"
+  src/spool/cli.py
   src/spool/sync_md.py
   src/spool/capture.py
   src/spool/triage.py
diff --git i/scripts/install-bin.sh w/scripts/install-bin.sh
index bbfde85..1628eef 100755
--- i/scripts/install-bin.sh
+++ w/scripts/install-bin.sh
@@ -11,6 +11,7 @@ mkdir -p "$BIN_DIR"
 
 # module file -> list of command names (spool-* primary, anki-* compatibility)
 ENTRIES=(
+  "cli.py:spool"  # umbrella CLI `spool <command>` (no anki- alias); symlink only, never clobbers a real file
   "sync_md.py:anki-sync-md spool-sync-md"
   "capture.py:anki-capture spool-capture"
   "triage.py:anki-triage spool-triage"
diff --git i/src/spool/cli.py w/src/spool/cli.py
new file mode 100644
index 0000000..323175b
--- /dev/null
+++ w/src/spool/cli.py
@@ -0,0 +1,104 @@
+#!/usr/bin/env python3
+"""
+cli.py - `spool`: unified umbrella CLI (loom-style), stdlib-only.
+
+    spool <command> [args...]      e.g. `spool tui`, `spool dashboard --port 8091`,
+                                  `spool stats --json`, `spool sync-md --dry-run`
+
+Each command dispatches to the SAME module main() as its `spool-<cmd>` /
+`anki-<cmd>` entrypoint, so behavior, flags and exit codes are identical —
+the per-command argparse parsers stay in their own modules and `spool <cmd>
+--help` passes straight through. Bare `spool` prints the command list.
+
+Installed as `spool` via pyproject [project.scripts] and scripts/install-bin.sh
+(symlink to this file, like the other entry modules).
+"""
+
+from __future__ import annotations
+
+import importlib
+import inspect
+import sys
+from pathlib import Path as _Path
+from typing import Any, Callable, Dict, List, Optional, Tuple
+
+_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in sys.path:
+    sys.path.insert(0, _SRC_ROOT)  # when executed via the ~/.local/bin/spool symlink
+
+# command name -> (module, one-line help). Names mirror the `spool-<name>` scripts.
+COMMANDS: Dict[str, Tuple[str, str]] = {
+    "sync-md": ("spool.sync_md", "push approved .cards.md -> Anki (stamps anki-id/hash/mod, TTS, backlinks)"),
+    "capture": ("spool.capture", "clipboard/stdin/OCR/vault note -> draft cards (Loom Shuttle)"),
+    "triage": ("spool.triage", "fzf + bat approval TUI for status: draft cards"),
+    "loom-batch": ("spool.loom_batch", "loom weave topic dir -> one deduplicated .cards.md"),
+    "loom-hook": ("spool.loom_hook", "one-shot / --watch hook from loom into loom-batch"),
+    "leech-doctor": ("spool.leech_doctor", "diagnose + redraft leech cards (--vault-context)"),
+    "leech-sweep": ("spool.leech_sweep", "deck-filtered leech hotspot report; --suspend-new --apply"),
+    "bridge": ("spool.bridge", "cross-domain synthesis cards from two decks"),
+    "shadow": ("spool.shadow", "speaking drills (Kokoro TTS + pw-record + whisper-cli)"),
+    "summrize": ("spool.summrize", "Summrize.com scraper -> .cards.md / --sync / --apkg"),
+    "profile": ("spool.profiles", "declarative study profiles (AF: presets, FSRS buckets)"),
+    "stats": ("spool.stats", "FSRS retention telemetry, forecast, leech hotspots (--json)"),
+    "doctor": ("spool.doctor", "stack health report, exit 0/1/2 (--json)"),
+    "pull": ("spool.pull", "two-way Anki -> Markdown sync with conflict policy"),
+    "deck-merge": ("spool.deck_merge", "consolidate decks onto the 4 FSRS tier presets"),
+    "lint": ("spool.lint", "card quality linter L1-L8 (--json, exit 1 on errors)"),
+    "nudge": ("spool.nudge", "due + leech hotspots + retention alerts as JSON (bar widget)"),
+    "review": ("spool.review", "terminal review TUI for due cards (--list --json read-only)"),
+    "yomitan": ("spool.yomitan", "AnkiConnect shim on :8766 routing Yomitan captures to drafts"),
+    "image-occlusion": ("spool.image_occlusion", "native Image Occlusion pipeline (tesseract masks / --manual)"),
+    "due": ("spool.due", "due/new card counts (--json)"),
+    "dashboard": ("spool.dashboard", "web dashboard on http://127.0.0.1:8090"),
+    "tui": ("spool.tui", "curses dashboard (views 1-7; --print headless frame)"),
+    "mcp": ("spool.mcp_server", "anki-memory MCP stdio server for coding agents"),
+    "hub": ("spool.hub", "fzf command palette over all spool tools"),
+}
+
+
+def help_text() -> str:
+    lines = [
+        "spool - markdown-first, Loom-powered spaced-repetition suite",
+        "",
+        "usage: spool <command> [args...]        (each `spool-<command>` / `anki-<command>`",
+        "       binary is the same tool; `spool <command> --help` shows its flags)",
+        "",
+        "commands:",
+    ]
+    width = max(len(c) for c in COMMANDS)
+    for name in sorted(COMMANDS):
+        lines.append(f"  {name:<{width}}  {COMMANDS[name][1]}")
+    lines += [
+        "",
+        "read-only telemetry UIs: dashboard (web :8090), tui (curses); actions stay human-gated:",
+        "triage (approve) -> sync-md (push to Anki). See README / docs/guide/USER-GUIDE.md.",
+    ]
+    return "\n".join(lines)
+
+
+def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
+         gateway_factory: Optional[Callable] = None) -> int:
+    args = list(sys.argv[1:] if argv is None else argv)
+    if not args or args[0] in ("-h", "--help"):
+        print(help_text())
+        return 0
+    cmd, rest = args[0], args[1:]
+    if cmd not in COMMANDS:
+        print(f"spool: unknown command '{cmd}'", file=sys.stderr)
+        print(help_text(), file=sys.stderr)
+        return 2
+    module = importlib.import_module(COMMANDS[cmd][0])
+    # forward injectable test hooks when the subcommand supports them (e.g. tui)
+    kwargs: Dict[str, Any] = {}
+    params = inspect.signature(module.main).parameters
+    if paths is not None and "paths" in params:
+        kwargs["paths"] = paths
+    if gateway_factory is not None and "gateway_factory" in params:
+        kwargs["gateway_factory"] = gateway_factory
+    if "argv" in params:
+        return module.main(rest, **kwargs)
+    return module.main(**kwargs)  # hub / mcp take no argv
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git i/tests/test_packaging.py w/tests/test_packaging.py
index a5bb177..9df65ba 100644
--- i/tests/test_packaging.py
+++ w/tests/test_packaging.py
@@ -74,6 +74,72 @@ class PackagingTests(unittest.TestCase):
             self.assertIn(rel, bundle, f"{rel} missing from apc-bundle.sh")
 
 
+class UmbrellaCliTests(unittest.TestCase):
+    """FUT-016: `spool <command>` umbrella CLI (loom-style) dispatching to the
+    same module main() as the spool-<command> / anki-<command> entrypoints."""
+
+    def test_umbrella_entrypoint_registered_installed_bundled(self) -> None:
+        scripts = _pyproject_scripts()
+        self.assertEqual(scripts.get("spool"), "spool.cli:main")
+        installer = (REPO / "scripts" / "install-bin.sh").read_text(encoding="utf-8")
+        self.assertRegex(installer, r'cli\.py:spool\b')
+        bundle = (REPO / "scripts" / "apc-bundle.sh").read_text(encoding="utf-8")
+        self.assertIn("src/spool/cli.py", bundle)
+
+    def test_commands_match_spool_scripts(self) -> None:
+        from spool import cli
+        scripts = _pyproject_scripts()
+        for name, (mod, _help) in cli.COMMANDS.items():
+            self.assertIn(f"spool-{name}", scripts, f"`spool {name}` has no spool-{name} script")
+            self.assertEqual(scripts[f"spool-{name}"].split(":")[0], mod,
+                             f"`spool {name}` dispatches to {mod} but spool-{name} uses another module")
+
+    def test_help_and_unknown_command(self) -> None:
+        import io
+        from contextlib import redirect_stderr, redirect_stdout
+        from spool import cli
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = cli.main([])
+        self.assertEqual(rc, 0)
+        self.assertIn("spool <command>", buf.getvalue())
+        for cmd in ("tui", "dashboard", "stats", "doctor", "sync-md"):
+            self.assertIn(cmd, buf.getvalue())
+        err = io.StringIO()
+        with redirect_stderr(err):
+            rc = cli.main(["bogus"])
+        self.assertEqual(rc, 2)
+        self.assertIn("unknown command", err.getvalue())
+
+    def test_dispatch_tui_print_hermetic(self) -> None:
+        # dispatch reaches the real module main(), forwarding injectable hooks
+        import dataclasses
+        import io
+        import tempfile
+        from contextlib import redirect_stdout
+        from pathlib import Path
+        from spool import cli
+        from spool.core.anki_gateway import AnkiGateway
+        from spool.core.paths import default_paths
+        from test_dashboard import build_db
+        with tempfile.TemporaryDirectory() as td:
+            db = Path(td) / "collection.anki2"
+            build_db(db)
+            scan = Path(td) / "scan"
+            scan.mkdir()
+            (scan / "a.cards.md").write_text(
+                "---\ndeck: Tech::OS\nstatus: approved\n---\n\nQ: x?\nA: y\n", encoding="utf-8")
+            paths = dataclasses.replace(default_paths(), scan_roots=[scan],
+                                        flashcards_root=scan, collection_db=db)
+            buf = io.StringIO()
+            with redirect_stdout(buf):
+                rc = cli.main(["tui", "--print", "--screen", "overview"], paths=paths,
+                              gateway_factory=lambda pp: AnkiGateway(
+                                  paths=pp, base_url="http://127.0.0.1:1", live_timeout=0.2))
+            self.assertEqual(rc, 0)
+            self.assertIn("spool-tui", buf.getvalue())
+
+
 class DueTests(unittest.TestCase):
     def test_due_json_dead_channel(self) -> None:
         import io
```

## Items flagged for APC AI attention

1. Decision ID **D-18** was self-assigned (next free after D-17); **renumbered to D-19 at merge** because REV-006 (merged to master first) took D-18.
2. Task ID **FUT-016** was self-assigned (next free after FUT-015) since the operator request carried no ID.
3. `spool-hub`'s fzf palette still lists the `spool-*` binaries — optionally add a row for the umbrella later; not required.
4. Pre-existing flake on machines with live Anki: `test_leech_sweep_refuses_collection_wide_suspend`
  can hit the real `:8765` — worth a mock hardening pass in a future REV round (fails on
  master `6b32b12` too).
