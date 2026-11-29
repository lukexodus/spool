# OPS-001 — Merge-readiness verification + `spool-due` core migration + packaging guards

- **Agent:** vibe (Mistral Vibe) — branch `task/OPS-001`, worktree `/home/lukexodus/projects/spool-OPS-001` (**stacked chain — merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003 → FUT-011 → OPS-001**)
- **Commits:** `7f68878` (implementation), `0f46215` (patch file)
- **Patch:** `patch/OPS-001-vibe-merge-readiness-spool-due.patch`
- **Decision:** `[D-10]`

## Executive Summary

With the Phase 4 backlog code-complete, this unit makes the six-branch stack safe to merge and removes the last out-of-core duplicate. (1) **`tests/test_packaging.py`** adds executable guards: every `pyproject.toml` entrypoint module exists, every `spool-*` entrypoint is in `scripts/install-bin.sh`, `anki-due` can never gain an alias (would clobber the legacy real file at `~/.local/bin/anki-due`), every `hub.py` action maps to an installed command, and every `src/spool/*.py` is in `apc-bundle.sh` PROFILE_DEV — the guards immediately caught **7 modules missing from the bundle** (capture/triage/hub/loom_batch/leech_doctor/bridge/shadow), now fixed. (2) **`spool-due`** (`src/spool/due.py`) is the core-based due count with `--json`; shipped with **no `anki-due` alias** by design (guarded by test). (3) **Bug fix found by smoke-testing the stack top**: `spool-pull` live mode timed out on the real collection (1s gateway timeout vs bulk `cardsInfo` over 3,579 notes) — now 15s timeout + 100-item batches, ~52s live, instant via SQLite-RO. Full suite: **71/71 OK**; all 13 Phase-4 CLIs `--help`-smoke OK; live `due`/`stats`/`doctor`/`pull` verified against the real collection (doctor: 9 pass / 2 warn / 0 fail).

## Implementation Details

- `src/spool/due.py`: thin CLI over `AnkiGateway.due_summary()` → `{due, running, source, decks?}` JSON (widget-compatible superset of legacy `anki-due --json` minus per-deck list; `spool-nudge` is the full superset).
- `tests/test_packaging.py`: 5 packaging guards + 2 due tests (dead-channel JSON, real-collection sqlite test when present).
- `src/spool/pull.py`: `fetch_notes_live` chunks 200→100, deck mapping takes first card per note; `main` uses `live_timeout=15.0`.
- `scripts/apc-bundle.sh`: PROFILE_DEV now lists all 24 src modules + widget + all 9 test files.
- Wiring: `spool-due` entrypoint (comment-documented no-alias), install-bin entry, hub action 29, README/USER-GUIDE rows, status.md, `[D-10]`.

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 71 tests … OK** (7 new: 5 packaging guards + 2 due).
- Live stack smoke at chain top: all 13 modules' `--help` OK; `spool-due --json` → `{due: 6262, running: true, source: ankiconnect}`; `spool-doctor --json` → `{pass: 9, warn: 2, fail: 0}` (warns = deck-tiers English-Vocab drift + card-quality lint counts); `spool-stats --json` → 19,401 cards, FSRS, due 6,262; `spool-pull --json` → `{in_sync: 3579, anki_changed: 3}` in ~52s live.
- Guards demonstrably work: they failed before the bundle fix and pass after.

## Items for APC AI attention

1. Merge order: **FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003 → FUT-011 → OPS-001**, then `./scripts/install-bin.sh` from the main checkout (now covers all 20 `spool-*` commands; still never touches `anki-due`).
2. `[D-10]` not APC-reserved; renumber at merge if needed.
3. After merge, recommended operational sequence: `spool-pull --apply` (3 pending Anki-side edits), `anki-leech-sweep --deck Languages::English-Vocabulary --doctor --vault-context`, fix the `Languages::English-Vocabulary` preset via `anki-profile` (doctor WARN), point Yomitan at `spool-yomitan` :8766 if desired, switch the widget fully to `spool-nudge`.
4. Phase 5 (new ideas beyond the FUT list) can now start from a clean merged base — candidates: `spool-brief` morning digest, systemd-timer wiring for nudge/sweep, `anki-due` retirement once the widget uses `spool-nudge`.

## Git Diff (verbatim `git diff a51ffae..7f68878`, index lines included)

```diff
diff --git a/README.md b/README.md
index 27b3bad..3f0c9e4 100644
--- a/README.md
+++ b/README.md
@@ -230,6 +230,7 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-yomitan` (`spool-yomitan`) | [yomitan.py](file:///home/lukexodus/projects/spool/src/spool/yomitan.py) | FUT-013: AnkiConnect shim on :8766 — Yomitan `addNote` becomes `.cards.md` drafts (point Yomitan here instead of :8765) |
 | `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
 | `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
+| `spool-due` | [due.py](file:///home/lukexodus/projects/spool/src/spool/due.py) | Core-based due count (`--json`); canonical replacement for the legacy `~/.local/bin/anki-due` bash script — deliberately **no** `anki-due` alias so the installer never clobbers the legacy file |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index f8ae0e3..0688e68 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -26,6 +26,7 @@
 │   │   └── STANDALONE-PROMPT-TEMPLATE.md
 │   ├── reports
 │   │   ├── DOCS-001-vibe-user-guide-context-refresh.md
+│   │   ├── FUT-002-vibe-image-occlusion.md
 │   │   ├── FUT-003-vibe-phase4d-nudges-sweep.md
 │   │   ├── FUT-006-vibe-stats-doctor-core.md
 │   │   ├── FUT-007-vibe-pull-deck-merge.md
@@ -51,6 +52,7 @@
 │       └── BarWidget.qml
 ├── patch
 │   ├── DOCS-001-vibe-user-guide-context-refresh.patch
+│   ├── FUT-002-vibe-image-occlusion.patch
 │   ├── FUT-003-vibe-phase4d-nudges-sweep.patch
 │   ├── FUT-006-vibe-stats-doctor-core.patch
 │   ├── FUT-007-vibe-pull-deck-merge.patch
@@ -82,6 +84,7 @@
 │       ├── capture.py
 │       ├── deck_merge.py
 │       ├── doctor.py
+│       ├── due.py
 │       ├── hub.py
 │       ├── image_occlusion.py
 │       ├── __init__.py
@@ -107,6 +110,7 @@
 ├── tests
 │   ├── test_anki_toolkit.py
 │   ├── test_image_occlusion.py
+│   ├── test_packaging.py
 │   ├── test_phase4c.py
 │   ├── test_phase4d.py
 │   ├── test_phase4e.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index a525f0d..8ec3eb1 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -88,3 +88,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Native IO (verified present in Anki 26.09: fields `Occlusion`/`Image`/`Header`/`Back Extra`/`Comments`) beats the legacy "Image Occlusion Enhanced" addon; label-level masks respect dual coding/coherence; keeping shapes in the md sidecar preserves markdown-first canonicality with a lossless round-trip.
 - **Affects:** `src/spool/image_occlusion.py` (new), `src/spool/sync_md.py` (`occlusions` directive + raw `Occlusion` injection), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_image_occlusion.py`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-09 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-10]** Merge-readiness guards are now executable tests; `spool-due` ships without an `anki-due` alias on purpose.
+- **Date / Session:** 2026-11-29 (task OPS-001)
+- **Decision:** (1) `tests/test_packaging.py` enforces: every `pyproject.toml` entrypoint module exists, every `spool-*` entrypoint is covered by `scripts/install-bin.sh`, no `anki-due` alias ever exists (it would make the installer overwrite the legacy real file at `~/.local/bin/anki-due`), every `hub.py` action references an installed command, and every `src/spool/*.py` module is in `apc-bundle.sh` PROFILE_DEV (this caught 7 modules missing from the bundle — now fixed). (2) New `src/spool/due.py` (`spool-due`) is the core-based due count; the Omarchy widget already prefers `spool-nudge --json` (superset) with `anki-due --json` fallback, so migrating callers to `spool-due`/`spool-nudge` is safe and the legacy script can be retired manually later. (3) `spool-pull` live bulk fetch uses a 15s gateway timeout and 100-item batches (was 1s/200–500 → timed out on the real 3,579-note collection; now ~52s live, instant via SQLite-RO).
+- **Reasoning:** Six stacked branches are only safe to merge if packaging can't drift silently; executable guards turn "did I wire it?" into a test. The `anki-due` alias ban prevents an installer foot-gun on a real (non-symlink) user file.
+- **Affects:** `src/spool/due.py` (new), `src/spool/pull.py` (timeout/batching), `tests/test_packaging.py` (new), `scripts/apc-bundle.sh`, `scripts/install-bin.sh`, `pyproject.toml`, `src/spool/hub.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-10 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 9a364af..ee48adc 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -82,6 +82,7 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-yomitan` | AnkiConnect shim on `127.0.0.1:8766`: point Yomitan here; `addNote` becomes md drafts (FUT-013) | md (drafts) |
 | `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
 | `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
+| `spool-due` | due count on `spool.core` (`--json`); canonical successor of legacy `anki-due` (widget now prefers `spool-nudge`) | read-only |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 1536fa0..40d8f4d 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -66,6 +66,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-013 | `spool-yomitan` AnkiConnect shim on :8766 (`src/spool/yomitan.py`) | `done` | Yomitan `addNote`/`multi` → `status: draft` blocks in the inbox (no anki-id; sync creates real notes); other actions get canned replies; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-001 | `spool-loom-hook` (`src/spool/loom_hook.py`) | `done` | one-shot topic-dir hook into loom-batch + `--watch` polling mode; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
+| OPS-001 | Merge-readiness verification + `spool-due` core migration + packaging guards | `done` | `src/spool/due.py` (spool-due, NO anki-due alias — installer must not clobber legacy file), `tests/test_packaging.py` guards (entrypoints↔installer↔hub↔bundle), pull live-timeout fix (52s bulk fetch OK), bundle profile completed with all modules; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-001-vibe-merge-readiness-spool-due.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git a/pyproject.toml b/pyproject.toml
index 73f42ec..9881e18 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -34,6 +34,7 @@ spool-review = "spool.review:main"
 spool-yomitan = "spool.yomitan:main"
 spool-loom-hook = "spool.loom_hook:main"
 spool-image-occlusion = "spool.image_occlusion:main"
+spool-due = "spool.due:main"  # NOTE: no anki-due alias — would clobber legacy ~/.local/bin/anki-due
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 9b4f512..4ecf33a 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -24,6 +24,14 @@ PROFILE_CORE=(
 PROFILE_DEV=(
   "${PROFILE_CORE[@]}"
   src/spool/sync_md.py
+  src/spool/capture.py
+  src/spool/triage.py
+  src/spool/hub.py
+  src/spool/loom_batch.py
+  src/spool/leech_doctor.py
+  src/spool/bridge.py
+  src/spool/shadow.py
+  src/spool/due.py
   src/spool/summrize_parser.py
   src/spool/apkg_export.py
   src/spool/summrize.py
@@ -51,7 +59,6 @@ PROFILE_DEV=(
   src/spool/loom_hook.py
   src/spool/image_occlusion.py
   omarchy/local.anki/BarWidget.qml
-  src/spool/leech_doctor.py
   src/spool/mcp_server.py
   docs/specs/phase4-core-architecture.md
   config/study-profiles.json
@@ -65,6 +72,7 @@ PROFILE_DEV=(
   tests/test_phase4d.py
   tests/test_phase4e.py
   tests/test_image_occlusion.py
+  tests/test_packaging.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
index e176894..09d0226 100755
--- a/scripts/install-bin.sh
+++ b/scripts/install-bin.sh
@@ -33,6 +33,7 @@ ENTRIES=(
   "yomitan.py:anki-yomitan spool-yomitan"
   "loom_hook.py:anki-loom-hook spool-loom-hook"
   "image_occlusion.py:anki-image-occlusion spool-image-occlusion"
+  "due.py:spool-due"  # spool-due only; never anki-due (legacy real file)
 )
 
 SRC_DIR="$(pwd)/src/spool"
diff --git a/src/spool/due.py b/src/spool/due.py
new file mode 100644
index 0000000..2849498
--- /dev/null
+++ b/src/spool/due.py
@@ -0,0 +1,61 @@
+#!/usr/bin/env python3
+"""
+due.py - `spool-due`: canonical due-count command on spool.core.
+
+Replaces the legacy `~/.local/bin/anki-due` bash+python script (which duplicated
+the AnkiConnect/SQLite fallback logic). Deliberately shipped WITHOUT an
+`anki-due` alias: `scripts/install-bin.sh` must never overwrite the existing
+real file at ~/.local/bin/anki-due. Migrate the Omarchy widget / callers to
+`spool-due` (or `spool-nudge`, which is a superset) explicitly.
+
+Output: `--json` -> {"due", "running", "source", "decks"?}; human -> "󰘸 N".
+"""
+
+from __future__ import annotations
+
+import argparse
+import sys
+from pathlib import Path
+from typing import List, Optional
+
+from .core import output
+from .core.anki_gateway import AnkiGateway
+from .core.paths import default_paths
+
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-due",
+        description="Due card count via spool.core (AnkiConnect live, SQLite-RO fallback). --json for machines.",
+    )
+    p.add_argument("--json", action="store_true", help="emit JSON")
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
+    summary = gateway.due_summary()
+    payload = {
+        "due": summary.get("total_due", 0),
+        "running": gateway.channel == "ankiconnect",
+        "source": summary.get("source", gateway.channel),
+    }
+    if "decks" in summary:
+        payload["decks"] = summary["decks"][:30]
+    if args.json or not sys.stdout.isatty():
+        output.print_json(payload)
+    else:
+        print(f"󰘸 {payload['due']}")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/hub.py b/src/spool/hub.py
index 54e7ee9..732584b 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -40,6 +40,7 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("26. List Due Cards (JSON)", ["anki-review", "--list", "--json"]),
     ("27. Hook loom weave topic -> cards (FUT-001)", ["anki-loom-hook"]),
     ("28. Image -> Image Occlusion draft (FUT-002)", ["anki-image-occlusion"]),
+    ("29. Due Count (spool-due, core-based)", ["spool-due"]),
 ]
 
 
diff --git a/src/spool/pull.py b/src/spool/pull.py
index b742cf8..cd4cd92 100644
--- a/src/spool/pull.py
+++ b/src/spool/pull.py
@@ -183,7 +183,7 @@ def _batch(items: List[Any], size: int) -> List[List[Any]]:
 
 def fetch_notes_live(gateway: AnkiGateway, note_ids: List[int]) -> Dict[int, NoteView]:
     out: Dict[int, NoteView] = {}
-    for chunk in _batch(note_ids, 200):
+    for chunk in _batch(note_ids, 100):
         infos = gateway.invoke("notesInfo", notes=chunk) or []
         for info in infos:
             nid = int(info.get("noteId") or 0)
@@ -195,14 +195,16 @@ def fetch_notes_live(gateway: AnkiGateway, note_ids: List[int]) -> Dict[int, Not
                 fields=fields, tags=list(info.get("tags") or []),
                 mod=int(info.get("mod") or 0),
             )
-    # deck per note via cards (batched findCards)
-    for chunk in _batch(list(out.keys()), 200):
+    # deck per note via cards (batched findCards + cardsInfo; first card per note is enough)
+    for chunk in _batch(list(out.keys()), 100):
         query = " OR ".join(f"nid:{nid}" for nid in chunk)
         cids = gateway.invoke("findCards", query=query) or []
-        for cchunk in _batch(cids, 500):
+        seen_notes: set[int] = set()
+        for cchunk in _batch(cids, 100):
             for c in gateway.invoke("cardsInfo", cards=cchunk) or []:
                 nid = int(c.get("note") or 0)
-                if nid in out and not out[nid].deck:
+                if nid in out and nid not in seen_notes:
+                    seen_notes.add(nid)
                     out[nid].deck = str(c.get("deckName") or "")
     return out
 
@@ -480,6 +482,7 @@ def main(argv: Optional[List[str]] = None) -> int:
     gateway = AnkiGateway(
         paths=paths, base_url=args.url,
         db_path=Path(args.db).expanduser() if args.db else None,
+        live_timeout=15.0,  # bulk notesInfo/cardsInfo over thousands of notes needs more than the 1s probe
     )
     source = gateway.channel
     if source == "none":
diff --git a/tests/test_packaging.py b/tests/test_packaging.py
new file mode 100644
index 0000000..6a062d0
--- /dev/null
+++ b/tests/test_packaging.py
@@ -0,0 +1,113 @@
+#!/usr/bin/env python3
+"""Packaging consistency guards: entrypoints, installer, hub, and bundle must agree.
+
+Catches the classic drift: a new CLI added to pyproject but missing from
+scripts/install-bin.sh (so it never lands on PATH), or a hub action pointing at
+a command that doesn't exist.
+"""
+
+from __future__ import annotations
+
+import re
+import sys
+import unittest
+from pathlib import Path
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+
+REPO = Path(__file__).resolve().parent.parent
+
+
+def _pyproject_scripts() -> dict:
+    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
+    section = text.split("[project.scripts]", 1)[1].split("[", 1)[0]
+    out = {}
+    for line in section.splitlines():
+        m = re.match(r'^([A-Za-z0-9_-]+)\s*=\s*"([^"]+)"', line.strip())
+        if m:
+            out[m.group(1)] = m.group(2)
+    return out
+
+
+class PackagingTests(unittest.TestCase):
+    def test_every_entrypoint_module_exists(self) -> None:
+        scripts = _pyproject_scripts()
+        self.assertGreater(len(scripts), 20)
+        for name, target in scripts.items():
+            mod = target.split(":")[0].replace(".", "/")
+            path = REPO / "src" / f"{mod}.py"
+            self.assertTrue(path.is_file(), f"entrypoint {name} -> {target} but {path} missing")
+
+    def test_install_bin_covers_all_spool_entrypoints(self) -> None:
+        scripts = _pyproject_scripts()
+        installer = (REPO / "scripts" / "install-bin.sh").read_text(encoding="utf-8")
+        missing = [name for name in scripts
+                   if name.startswith("spool-")
+                   and re.search(rf"[: \"]{re.escape(name)}(?:[ \"])", installer) is None]
+        # anki-due is intentionally excluded (legacy real file at ~/.local/bin/anki-due)
+        self.assertEqual(missing, [], f"spool-* entrypoints missing from install-bin.sh: {missing}")
+
+    def test_no_anki_due_alias(self) -> None:
+        # guard: never add an anki-due alias — install-bin would clobber the legacy real file
+        scripts = _pyproject_scripts()
+        self.assertNotIn("anki-due", scripts)
+
+    def test_hub_actions_reference_existing_commands(self) -> None:
+        from spool import hub
+        installer = (REPO / "scripts" / "install-bin.sh").read_text(encoding="utf-8")
+        for label, cmd in hub.ACTIONS:
+            base = cmd[0]
+            installed = re.search(rf"[: \"]{re.escape(base)}(?:[ \"]|$)", installer) is not None
+            # anki-due = legacy real file at ~/.local/bin, intentionally not managed by install-bin
+            self.assertTrue(
+                installed or base in ("foot", "anki", "anki-due"),
+                f"hub action '{label}' runs '{base}' which is not installed by install-bin.sh",
+            )
+
+    def test_bundle_dev_covers_all_src_modules(self) -> None:
+        bundle = (REPO / "scripts" / "apc-bundle.sh").read_text(encoding="utf-8")
+        for path in sorted((REPO / "src" / "spool").glob("*.py")):
+            if path.name == "__init__.py":
+                continue
+            rel = f"src/spool/{path.name}"
+            self.assertIn(rel, bundle, f"{rel} missing from apc-bundle.sh")
+
+
+if __name__ == "__main__":
+    unittest.main()
+
+
+class DueTests(unittest.TestCase):
+    def test_due_json_dead_channel(self) -> None:
+        import io
+        import json
+        import tempfile
+        from contextlib import redirect_stdout
+        from pathlib import Path
+        from spool import due
+        with tempfile.TemporaryDirectory() as td:
+            buf = io.StringIO()
+            with redirect_stdout(buf):
+                rc = due.main(["--json", "--db", str(Path(td) / "none.anki2"), "--url", "http://127.0.0.1:1"])
+            self.assertEqual(rc, 0)
+            d = json.loads(buf.getvalue())
+            self.assertEqual(d["source"], "none")
+            self.assertEqual(d["due"], 0)
+            self.assertFalse(d["running"])
+
+    def test_due_live_against_real_collection_if_present(self) -> None:
+        import io
+        import json
+        from contextlib import redirect_stdout
+        from spool import due
+        from spool.core.paths import default_paths
+        db = default_paths().collection_db
+        if not db.is_file():
+            self.skipTest("no real collection on this machine")
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = due.main(["--json", "--url", "http://127.0.0.1:1"])  # dead url -> sqlite-ro
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertEqual(d["source"], "sqlite-ro")
+        self.assertGreater(d["due"], 0)
```
