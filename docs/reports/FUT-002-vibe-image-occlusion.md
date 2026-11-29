# FUT-002 — Native Image Occlusion pipeline (`spool-image-occlusion`)

- **Agent:** vibe (Mistral Vibe) — branch `task/FUT-011` (same worktree as FUT-011; **stacked chain — merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003 → FUT-011**)
- **Commits:** `c1e2dfd` (implementation), `334eff3` (patch file)
- **Patch:** `patch/FUT-002-vibe-image-occlusion.patch`
- **Decision:** `[D-09]`

## Executive Summary

The last code item of the Phase 4 backlog is done. `spool-image-occlusion` turns any diagram image (grim/slurp screenshot, `loom tapestry` export, vault asset) into a **native Anki Image Occlusion** draft. Auto mode OCRs with tesseract TSV (psm 11), keeps confident words (conf ≥ 60, len ≥ 3), filters filler stopwords per the constitution (occlude meaningful labels, never filler — [P2,P8,P22]), merges same-line words into label-level boxes (spatial contiguity), and emits relative-coordinate shapes (native format, capped at 12) as a `status: draft` `.cards.md` block using a new generic `<!-- occlusions: <json> -->` directive. `--manual boxes.txt` takes explicit pixel boxes; `--to-anki` pushes a gated note live (media upload + `addNote`, suspended + `ai-draft`, anki-id/hash/mod stamped); `--preview` renders an HTML overlay. `sync_md` learned to pass the directive's raw JSON through as the `Occlusion` field **without HTML escaping** — additive change, full suite green. Live smoke with real tesseract on a rendered diagram produced a valid mask + md block + preview.

## Implementation Details

- `src/spool/image_occlusion.py`: `image_size` (PNG/JPEG header parse, no PIL), `run_tesseract_tsv` (injectable runner), `parse_tesseract_tsv`, `is_meaningful`, `merge_line_boxes`, `build_shapes`, `note_to_block`, `build_note_fields`, `write_preview`, `push_to_anki`, CLI. Verified live that Anki 26.09 ships native model `Image Occlusion` with fields `Occlusion/Image/Header/Back Extra/Comments`.
- `src/spool/sync_md.py`: `occlusions` added to `DIRECTIVE_RE` + `CardBlock`; `extract_fields` injects `fields["Occlusion"] = card.occlusions` raw for custom models carrying the directive (JSON must not be entity-escaped).
- Wiring: entrypoints (`spool-image-occlusion`/`anki-image-occlusion`), hub action 28, install-bin, apc-bundle, README, USER-GUIDE, status.md (FUT-002 done; only FUT-004 ops remains), `[D-09]`.

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 64 tests … OK** (7 new: PNG size parse, TSV parse + stopword/conf filtering, line merge, relative shapes + cap, dry-run JSON, md-write + `--to-anki` against mock v6 asserting raw JSON `Occlusion` field / suspended / ai-draft / stamped anki-id, sync_md raw-directive passthrough, manual boxes).
- Live: real tesseract on a PIL-rendered diagram → 1 mask, valid `occlusions` JSON in the written `.cards.md`, HTML preview written. Native IO model field names probed live via `modelFieldNames`.
- Not verifiable in sandbox: visual quality of masks on real diagrams (needs your eyeballs — that's what `--preview` is for) and the actual Anki IO editor round-trip.

## Items for APC AI attention

1. Merge order: FUT-006 → FUT-007 → DOCS-001 → FUT-014 → FUT-003 → FUT-011 (FUT-002 commits ride on the FUT-011 branch). `[D-09]` not APC-reserved.
2. `sync_md.py` was touched again (additive `occlusions` directive) — the hash-skip tests confirm no regression in existing sync behavior.
3. Backlog is now code-complete: only **FUT-004** remains (ops: download JP/ZH Whisper models into `~/tts/whisper-models/`, add HyperTTS `he-IL`/ar profiles — no repo code needed).
4. Suggested operational next steps (manual): merge the stack, run `./scripts/install-bin.sh`, then `anki-pull --apply` (3 pending Anki-side edits), `anki-leech-sweep --deck Languages::English-Vocabulary --doctor --vault-context`, and try `anki-image-occlusion --to-anki` on a real tapestry diagram.

## Git Diff (verbatim `git diff 74ce295..c1e2dfd`, index lines included)

```diff
diff --git a/README.md b/README.md
index 226223d..27b3bad 100644
--- a/README.md
+++ b/README.md
@@ -229,6 +229,7 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-review` (`spool-review`) | [review.py](file:///home/lukexodus/projects/spool/src/spool/review.py) | FUT-011: terminal review TUI for due cards (grades via AnkiConnect `guiAnswerCard`); `--list --json` read-only |
 | `anki-yomitan` (`spool-yomitan`) | [yomitan.py](file:///home/lukexodus/projects/spool/src/spool/yomitan.py) | FUT-013: AnkiConnect shim on :8766 — Yomitan `addNote` becomes `.cards.md` drafts (point Yomitan here instead of :8765) |
 | `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
+| `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 9936134..f8ae0e3 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -29,6 +29,7 @@
 │   │   ├── FUT-003-vibe-phase4d-nudges-sweep.md
 │   │   ├── FUT-006-vibe-stats-doctor-core.md
 │   │   ├── FUT-007-vibe-pull-deck-merge.md
+│   │   ├── FUT-011-vibe-phase4e-review-yomitan-hook.md
 │   │   ├── FUT-014-vibe-phase4c-drafting-friction.md
 │   │   ├── PROF-001-gemini-study-profiles.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
@@ -53,6 +54,7 @@
 │   ├── FUT-003-vibe-phase4d-nudges-sweep.patch
 │   ├── FUT-006-vibe-stats-doctor-core.patch
 │   ├── FUT-007-vibe-pull-deck-merge.patch
+│   ├── FUT-011-vibe-phase4e-review-yomitan-hook.patch
 │   ├── FUT-014-vibe-phase4c-drafting-friction.patch
 │   ├── PROF-001-gemini-study-profiles.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
@@ -81,6 +83,7 @@
 │       ├── deck_merge.py
 │       ├── doctor.py
 │       ├── hub.py
+│       ├── image_occlusion.py
 │       ├── __init__.py
 │       ├── leech_doctor.py
 │       ├── leech_sweep.py
@@ -103,6 +106,7 @@
 │       └── yomitan.py
 ├── tests
 │   ├── test_anki_toolkit.py
+│   ├── test_image_occlusion.py
 │   ├── test_phase4c.py
 │   ├── test_phase4d.py
 │   ├── test_phase4e.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index bb698c4..a525f0d 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -79,3 +79,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** Reviews must hit Anki's real scheduler to keep FSRS honest (constitution Law 4) — no local re-implementation of scheduling. Browser mining must respect the human approval gate, so the shim never writes to Anki. Loom integration stays decoupled: filesystem hooks only.
 - **Affects:** `src/spool/review.py`, `src/spool/yomitan.py`, `src/spool/loom_hook.py` (new), `src/spool/core/sqlite_ro.py` + `anki_gateway.py` (`due_card_ids`), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4e.py`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-08 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-09]** FUT-002 Image Occlusion: OCR auto-masks at label level; the `occlusions` directive carries raw shape JSON through `.cards.md` without HTML escaping; `--to-anki` is gated (suspended + `ai-draft`).
+- **Date / Session:** 2026-11-29 (task FUT-002)
+- **Decision:** `spool-image-occlusion` turns a diagram image (screenshot / tapestry export / vault asset) into a native `Image Occlusion` note. Auto mode runs tesseract TSV (psm 11), keeps words with conf ≥ 60 and len ≥ 3, filters filler stopwords (constitution: occlude meaningful labels, never filler [P2,P8,P22]), and merges words on the same visual line into label-level boxes (spatial contiguity). Boxes become native-Anki relative-coordinate shapes (capped at 12). The `.cards.md` block uses `<!-- model: Image Occlusion -->` + a new generic `<!-- occlusions: <json> -->` directive; `sync_md.extract_fields` injects the directive value as the raw `Occlusion` field **bypassing HTML escaping** (JSON quotes would otherwise corrupt it) — additive change, all existing tests pass. Default output is a `status: draft` md block (human gate); `--to-anki` additionally uploads media and `addNote`s a **suspended, `ai-draft`-tagged** note and stamps anki-id/anki-hash/anki-mod. `--preview` writes an HTML overlay for eyeballing masks.
+- **Reasoning:** Native IO (verified present in Anki 26.09: fields `Occlusion`/`Image`/`Header`/`Back Extra`/`Comments`) beats the legacy "Image Occlusion Enhanced" addon; label-level masks respect dual coding/coherence; keeping shapes in the md sidecar preserves markdown-first canonicality with a lossless round-trip.
+- **Affects:** `src/spool/image_occlusion.py` (new), `src/spool/sync_md.py` (`occlusions` directive + raw `Occlusion` injection), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_image_occlusion.py`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-09 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index b91d3ed..9a364af 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -81,6 +81,7 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-review` | terminal review TUI for due cards — grades via AnkiConnect `guiAnswerCard`; `--list --json` read-only (FUT-011) | Anki (grading only) |
 | `spool-yomitan` | AnkiConnect shim on `127.0.0.1:8766`: point Yomitan here; `addNote` becomes md drafts (FUT-013) | md (drafts) |
 | `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
+| `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index 45ae61e..1536fa0 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -65,12 +65,12 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-011 | `spool-review` terminal review TUI (`src/spool/review.py`) | `done` | Due cards via live/SQLite, grades through AnkiConnect `guiAnswerCard` (verified supported), `--list --json` read-only; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-013 | `spool-yomitan` AnkiConnect shim on :8766 (`src/spool/yomitan.py`) | `done` | Yomitan `addNote`/`multi` → `status: draft` blocks in the inbox (no anki-id; sync creates real notes); other actions get canned replies; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
 | FUT-001 | `spool-loom-hook` (`src/spool/loom_hook.py`) | `done` | one-shot topic-dir hook into loom-batch + `--watch` polling mode; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-011-vibe-phase4e-review-yomitan-hook.md) |
+| FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
 | ID | Idea |
 | :--- | :--- |
-| FUT-002 | Native Image Occlusion pipeline from tapestry/screenshots/OCR |
-| FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS |
+| FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS (ops: download models into `~/tts/whisper-models/`, add HyperTTS profiles — no code) |
 
 Architecture for all Phase 4+ work: `src/spool/core/` (see `docs/specs/phase4-core-architecture.md`, `[D-04]`).
diff --git a/pyproject.toml b/pyproject.toml
index 5d28e4f..73f42ec 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -33,6 +33,7 @@ spool-leech-sweep = "spool.leech_sweep:main"
 spool-review = "spool.review:main"
 spool-yomitan = "spool.yomitan:main"
 spool-loom-hook = "spool.loom_hook:main"
+spool-image-occlusion = "spool.image_occlusion:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
@@ -56,6 +57,7 @@ anki-leech-sweep = "spool.leech_sweep:main"
 anki-review = "spool.review:main"
 anki-yomitan = "spool.yomitan:main"
 anki-loom-hook = "spool.loom_hook:main"
+anki-image-occlusion = "spool.image_occlusion:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/spool"]
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 637cea8..9b4f512 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -49,6 +49,7 @@ PROFILE_DEV=(
   src/spool/review.py
   src/spool/yomitan.py
   src/spool/loom_hook.py
+  src/spool/image_occlusion.py
   omarchy/local.anki/BarWidget.qml
   src/spool/leech_doctor.py
   src/spool/mcp_server.py
@@ -63,6 +64,7 @@ PROFILE_DEV=(
   tests/test_phase4c.py
   tests/test_phase4d.py
   tests/test_phase4e.py
+  tests/test_image_occlusion.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/install-bin.sh b/scripts/install-bin.sh
index 28f919e..e176894 100755
--- a/scripts/install-bin.sh
+++ b/scripts/install-bin.sh
@@ -32,6 +32,7 @@ ENTRIES=(
   "review.py:anki-review spool-review"
   "yomitan.py:anki-yomitan spool-yomitan"
   "loom_hook.py:anki-loom-hook spool-loom-hook"
+  "image_occlusion.py:anki-image-occlusion spool-image-occlusion"
 )
 
 SRC_DIR="$(pwd)/src/spool"
diff --git a/src/spool/hub.py b/src/spool/hub.py
index 5a03f97..54e7ee9 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -39,6 +39,7 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("25. Review Due Cards in Terminal (FUT-011)", ["anki-review"]),
     ("26. List Due Cards (JSON)", ["anki-review", "--list", "--json"]),
     ("27. Hook loom weave topic -> cards (FUT-001)", ["anki-loom-hook"]),
+    ("28. Image -> Image Occlusion draft (FUT-002)", ["anki-image-occlusion"]),
 ]
 
 
diff --git a/src/spool/image_occlusion.py b/src/spool/image_occlusion.py
new file mode 100644
index 0000000..291a33c
--- /dev/null
+++ b/src/spool/image_occlusion.py
@@ -0,0 +1,352 @@
+#!/usr/bin/env python3
+"""
+image_occlusion.py - `spool-image-occlusion` (FUT-002): native Anki Image Occlusion
+pipeline.
+
+Input: a diagram image (grim/slurp screenshot, loom tapestry export, vault asset).
+Default mode OCRs the image with tesseract (TSV word boxes), merges words into
+label-level boxes, filters filler/stopwords (LEARNING-CONSTITUTION: occlude
+structurally meaningful labels, not filler words [P2,P8,P22]), and writes a
+`status: draft` `.cards.md` block with `<!-- model: Image Occlusion -->` +
+`<!-- occlusions: <json> -->` (relative-coordinate shapes, native Anki format).
+`--manual boxes.txt` takes explicit `x,y,w,h` pixel boxes instead of OCR.
+`--to-anki` additionally creates the note live via AnkiConnect (media upload +
+addNote, suspended + `ai-draft` tag = gated) and stamps anki-id/anki-hash.
+`--preview out.html` renders an HTML overlay to eyeball the masks.
+"""
+
+from __future__ import annotations
+
+import argparse
+import base64
+import json
+import struct
+import subprocess
+import sys
+from pathlib import Path
+from typing import Any, Callable, Dict, List, Optional, Tuple
+
+from . import sync_md
+from .core import output
+from .core.anki_gateway import AnkiGateway
+from .core.paths import default_paths
+
+IO_MODEL = "Image Occlusion"
+
+#: filler words never worth occluding [P4,P11,P22]
+OCCLUDE_STOPWORDS = {
+    "the", "a", "an", "of", "to", "in", "on", "and", "or", "is", "are", "was",
+    "be", "by", "at", "as", "for", "with", "from", "this", "that", "it", "its",
+    "if", "then", "than", "but", "not", "no", "yes", "do", "does", "did",
+}
+
+MIN_WORD_CONF = 60.0
+MIN_WORD_LEN = 3
+MIN_BOX_H = 8
+
+
+# ---------------------------------------------------------------------------
+# Image dimensions (PNG/JPEG without PIL)
+# ---------------------------------------------------------------------------
+
+def image_size(path: Path) -> Tuple[int, int]:
+    data = path.read_bytes()
+    if data[:8] == b"\x89PNG\r\n\x1a\n":
+        w, h = struct.unpack(">II", data[16:24])
+        return w, h
+    if data[:2] == b"\xff\xd8":  # JPEG: scan for SOF0/2
+        i = 2
+        while i < len(data) - 9:
+            if data[i] != 0xFF:
+                i += 1
+                continue
+            marker = data[i + 1]
+            if marker in (0xC0, 0xC1, 0xC2):
+                h, w = struct.unpack(">HH", data[i + 5:i + 9])
+                return w, h
+            seg_len = struct.unpack(">H", data[i + 2:i + 4])[0]
+            i += 2 + seg_len
+    raise ValueError(f"cannot determine image size of {path} (PNG/JPEG only)")
+
+
+# ---------------------------------------------------------------------------
+# OCR boxes (tesseract TSV), injectable runner for tests
+# ---------------------------------------------------------------------------
+
+Box = Tuple[int, int, int, int]  # x, y, w, h (pixels)
+
+
+def run_tesseract_tsv(image: Path, lang: str, psm: int,
+                      runner: Callable = subprocess.run) -> str:
+    proc = runner(
+        ["tesseract", str(image), "stdout", "-l", lang, "--psm", str(psm), "tsv"],
+        capture_output=True, text=True, timeout=60,
+    )
+    if proc.returncode != 0:
+        raise RuntimeError(f"tesseract failed: {proc.stderr[:300]}")
+    return proc.stdout
+
+
+def parse_tesseract_tsv(tsv: str) -> List[Tuple[Box, str, float]]:
+    """Return [(box, text, conf)] for word-level rows worth considering."""
+    out: List[Tuple[Box, str, float]] = []
+    for line in tsv.splitlines()[1:]:
+        cols = line.split("\t")
+        if len(cols) < 12:
+            continue
+        try:
+            level = int(cols[0])
+            left, top, width, height = (int(cols[6]), int(cols[7]), int(cols[8]), int(cols[9]))
+            conf = float(cols[10])
+        except ValueError:
+            continue
+        text = cols[11].strip()
+        if level == 5 and conf >= MIN_WORD_CONF and len(text) >= MIN_WORD_LEN:
+            out.append(((left, top, width, height), text, conf))
+    return out
+
+
+def is_meaningful(text: str) -> bool:
+    t = text.lower().strip(".,;:!?()[]\"'")
+    return len(t) >= MIN_WORD_LEN and t not in OCCLUDE_STOPWORDS and any(c.isalnum() for c in t)
+
+
+def merge_line_boxes(words: List[Tuple[Box, str, float]], y_tol: int = 12) -> List[Box]:
+    """Merge words on the same visual line into label-level boxes (spatial contiguity [P8])."""
+    lines: List[List[Tuple[Box, str]]] = []
+    for box, text in sorted(words, key=lambda w: (w[0][1], w[0][0])):
+        x, y, w, h = box
+        for line in lines:
+            _, ly, _, lh = line[0][0]
+            if abs(y - ly) <= y_tol or abs((y + h) - (ly + lh)) <= y_tol:
+                line.append((box, text))
+                break
+        else:
+            lines.append([(box, text)])
+    boxes: List[Box] = []
+    for line in lines:
+        line.sort(key=lambda w: w[0][0])
+        x0 = min(b[0] for b, _ in line)
+        y0 = min(b[1] for b, _ in line)
+        x1 = max(b[0] + b[2] for b, _ in line)
+        y1 = max(b[1] + b[3] for b, _ in line)
+        box = (x0, y0, x1 - x0, y1 - y0)
+        if box[3] >= MIN_BOX_H:
+            boxes.append(box)
+    return boxes
+
+
+def ocr_label_boxes(image: Path, lang: str = "eng", psm: int = 11,
+                    runner: Callable = subprocess.run) -> List[Box]:
+    words = [(b, t) for b, t, c in parse_tesseract_tsv(run_tesseract_tsv(image, lang, psm, runner))
+             if is_meaningful(t)]
+    return merge_line_boxes(words)
+
+
+def parse_manual_boxes(spec: str) -> List[Box]:
+    boxes: List[Box] = []
+    for line in spec.splitlines():
+        line = line.strip()
+        if not line or line.startswith("#"):
+            continue
+        parts = [p.strip() for p in line.replace(",", " ").split()]
+        if len(parts) != 4:
+            raise ValueError(f"bad box line (want 'x y w h'): {line!r}")
+        boxes.append(tuple(int(p) for p in parts))  # type: ignore[return-value]
+    return boxes
+
+
+def build_shapes(boxes: List[Box], img_w: int, img_h: int, max_masks: int = 12) -> List[Dict[str, float]]:
+    """Pixel boxes -> native Anki relative-coordinate shapes, sorted reading order, capped."""
+    shapes = []
+    for x, y, w, h in sorted(boxes, key=lambda b: (b[1], b[0]))[:max_masks]:
+        shapes.append({
+            "x": round(x / img_w, 4), "y": round(y / img_h, 4),
+            "w": round(w / img_w, 4), "h": round(h / img_h, 4),
+        })
+    return shapes
+
+
+# ---------------------------------------------------------------------------
+# Note / .cards.md block construction
+# ---------------------------------------------------------------------------
+
+def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header: str,
+                  extra: str, media_ref: str) -> str:
+    occlusions_json = json.dumps(shapes, separators=(",", ":"))
+    lines = [
+        f"<!-- model: {IO_MODEL} -->",
+        "<!-- status: draft -->",
+        f"<!-- deck: {deck} -->",
+        f"<!-- occlusions: {occlusions_json} -->",
+        f"<!-- source: image-occlusion -->",
+        "",
+        f"Image: ![{image.stem}]({media_ref})",
+        f"Header: {header or image.stem}",
+        f"Back Extra: {extra or 'Identify the occluded labels.'}",
+        "Comments: ",
+    ]
+    return "\n".join(lines)
+
+
+def build_note_fields(shapes_json: str, media_name: str, header: str, extra: str) -> Dict[str, str]:
+    return {
+        "Occlusion": shapes_json,  # raw JSON — must NOT be HTML-escaped
+        "Image": f'<img src="{media_name}">',
+        "Header": header,
+        "Back Extra": extra,
+        "Comments": "",
+    }
+
+
+def write_preview(html_path: Path, image: Path, shapes: List[Dict[str, float]],
+                  img_w: int, img_h: int) -> None:
+    divs = "\n".join(
+        f'<div style="position:absolute;left:{s["x"] * 100:.2f}%;top:{s["y"] * 100:.2f}%;'
+        f'width:{s["w"] * 100:.2f}%;height:{s["h"] * 100:.2f}%;'
+        f'background:rgba(255,80,80,.55);border:1px solid red;"></div>'
+        for s in shapes
+    )
+    html_path.write_text(
+        "<!doctype html><html><body style='margin:0'>"
+        f'<div style="position:relative;width:{img_w}px;height:{img_h}px">'
+        f'<img src="{image.name}" width="{img_w}">'
+        f"{divs}</div></body></html>",
+        encoding="utf-8",
+    )
+
+
+def append_block(out_path: Path, block: str) -> None:
+    if out_path.exists():
+        content = out_path.read_text(encoding="utf-8").rstrip("\n") + "\n\n---\n\n" + block + "\n"
+    else:
+        out_path.parent.mkdir(parents=True, exist_ok=True)
+        content = "---\nstatus: draft\n---\n\n" + block + "\n"
+    sync_md.atomic_write_text(out_path, content)
+
+
+def push_to_anki(gateway: AnkiGateway, deck: str, fields: Dict[str, str],
+                 image_path: Path, tags: List[str]) -> Dict[str, Any]:
+    """Upload media + addNote (suspended, ai-draft tag) — the gated live path."""
+    data = image_path.read_bytes()
+    digest = base64.b64encode(data).decode("ascii")
+    import hashlib
+    media_name = f"occlusion_{hashlib.sha1(data).hexdigest()[:8]}_{image_path.name}"
+    gateway.invoke("storeMediaFile", filename=media_name, data=digest)
+    fields = dict(fields)
+    fields["Image"] = f'<img src="{media_name}">'
+    gateway.v6().invoke("createDeck", deck=deck)
+    nid = gateway.invoke(
+        "addNote",
+        note={"deckName": deck, "modelName": IO_MODEL, "fields": fields,
+              "options": {"allowDuplicate": False}, "tags": tags + ["ai-draft"]},
+    )
+    cids = gateway.invoke("findCards", query=f"nid:{nid}") or []
+    if cids:
+        gateway.invoke("suspend", cards=cids)
+    mod = None
+    info = gateway.invoke("notesInfo", notes=[int(nid)])
+    if info and info[0]:
+        mod = info[0].get("mod")
+    return {"note_id": int(nid), "media": media_name, "mod": mod}
+
+
+# ---------------------------------------------------------------------------
+# CLI
+# ---------------------------------------------------------------------------
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-image-occlusion",
+        description="FUT-002: diagram image -> native Anki Image Occlusion draft (OCR auto-masks or manual boxes).",
+    )
+    p.add_argument("image", type=Path, help="diagram image (PNG/JPEG)")
+    p.add_argument("--deck", default="Tech::Diagrams", help="target deck (default Tech::Diagrams)")
+    p.add_argument("--out", type=Path, default=None,
+                   help="sidecar .cards.md (default: <image-stem>.cards.md next to the image)")
+    p.add_argument("--manual", type=Path, default=None,
+                   help="boxes file with 'x y w h' pixel lines (skips OCR)")
+    p.add_argument("--lang", default="eng", help="tesseract language(s) for OCR (default eng)")
+    p.add_argument("--psm", type=int, default=11, help="tesseract --psm (default 11, sparse text)")
+    p.add_argument("--max-masks", type=int, default=12, help="cap occlusion masks (default 12)")
+    p.add_argument("--header", default="", help="Header field text (default: image stem)")
+    p.add_argument("--extra", default="", help="Back Extra field text")
+    p.add_argument("--to-anki", action="store_true",
+                   help="also create the note live via AnkiConnect (suspended, ai-draft) and stamp anki-id")
+    p.add_argument("--dry-run", action="store_true", help="report masks only; write nothing")
+    p.add_argument("--preview", type=Path, default=None, help="write an HTML mask preview")
+    p.add_argument("--json", action="store_true", help="emit JSON")
+    p.add_argument("--url", default=None)
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    image = args.image.expanduser().resolve()
+    if not image.is_file():
+        print(f"spool-image-occlusion: image not found: {image}", file=sys.stderr)
+        return 2
+    img_w, img_h = image_size(image)
+
+    if args.manual:
+        boxes = parse_manual_boxes(args.manual.read_text(encoding="utf-8"))
+        source = "manual"
+    else:
+        boxes = ocr_label_boxes(image, lang=args.lang, psm=args.psm)
+        source = f"ocr:{args.lang}"
+    shapes = build_shapes(boxes, img_w, img_h, max_masks=args.max_masks)
+    shapes_json = json.dumps(shapes, separators=(",", ":"))
+
+    out_path = args.out or image.with_suffix(".cards.md")
+    block = note_to_block(image, shapes, args.deck,
+                          args.header or image.stem, args.extra, image.name)
+
+    result: Dict[str, Any] = {
+        "image": str(image), "size": [img_w, img_h], "mask_source": source,
+        "boxes": len(boxes), "masks": len(shapes), "shapes": shapes,
+        "deck": args.deck, "out": str(out_path), "dry_run": args.dry_run,
+    }
+
+    if args.preview:
+        write_preview(args.preview.expanduser(), image, shapes, img_w, img_h)
+        result["preview"] = str(args.preview)
+
+    if not args.dry_run:
+        append_block(out_path, block)
+        result["written"] = str(out_path)
+        if args.to_anki:
+            paths = default_paths()
+            gateway = AnkiGateway(paths=paths, base_url=args.url or "http://127.0.0.1:8765")
+            if not gateway.live_available():
+                print("spool-image-occlusion: --to-anki needs live AnkiConnect", file=sys.stderr)
+                return 2
+            fields = build_note_fields(shapes_json, "", args.header or image.stem,
+                                       args.extra or "Identify the occluded labels.")
+            pushed = push_to_anki(gateway, args.deck, fields, image, tags=["image-occlusion"])
+            result["anki"] = pushed
+            # stamp anki-id/anki-mod/anki-hash into the block we just wrote
+            card = sync_md.parse_card_block(block, 0, {"deck": args.deck})
+            model, flds = sync_md.extract_fields(card, out_path.parent, None, dry_run=True)
+            h = sync_md.compute_card_hash(args.deck, model, flds, card.tags, None)
+            stamped = sync_md.upsert_directive(block, "anki-id", str(pushed["note_id"]))
+            stamped = sync_md.upsert_directive(stamped, "anki-hash", h)
+            if pushed.get("mod") is not None:
+                stamped = sync_md.upsert_directive(stamped, "anki-mod", str(pushed["mod"]))
+            text = out_path.read_text(encoding="utf-8")
+            sync_md.atomic_write_text(out_path, text.replace(block, stamped))
+
+    if args.json:
+        output.print_json(result)
+    else:
+        print(f"== Image Occlusion ==  {image.name} ({img_w}x{img_h})")
+        print(f"masks: {len(shapes)} (source: {source})" +
+              (f" -> {out_path}" if not args.dry_run else " (dry-run)"))
+        for s in shapes[: args.max_masks]:
+            print(f"  mask x={s['x']:.3f} y={s['y']:.3f} w={s['w']:.3f} h={s['h']:.3f}")
+        if "anki" in result:
+            print(f"anki: note {result['anki']['note_id']} (suspended, ai-draft) media={result['anki']['media']}")
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index 966547c..f7214f2 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -62,7 +62,7 @@ KOKORO_LANG_DEFAULTS: Dict[str, Tuple[str, str]] = {
 }
 
 DIRECTIVE_RE = re.compile(
-    r"<!--\s*(anki-id|anki-hash|anki-mod|deck|tags|status|model|audio|source|replaces-nid|external-id)\s*:\s*(.*?)\s*-->",
+    r"<!--\s*(anki-id|anki-hash|anki-mod|deck|tags|status|model|audio|source|replaces-nid|external-id|occlusions)\s*:\s*(.*?)\s*-->",
     re.IGNORECASE,
 )
 CLOZE_RE = re.compile(r"\{\{c\d+::")
@@ -76,6 +76,7 @@ class CardBlock:
     anki_id: Optional[int] = None
     anki_hash: Optional[str] = None
     anki_mod: Optional[int] = None
+    occlusions: Optional[str] = None
     deck: str = "Default"
     tags: List[str] = field(default_factory=list)
     status: str = "approved"
@@ -233,6 +234,7 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
     anki_id: Optional[int] = None
     anki_hash: Optional[str] = None
     anki_mod: Optional[int] = None
+    occlusions: Optional[str] = None
 
     for match in DIRECTIVE_RE.finditer(raw_block):
         key = match.group(1).lower()
@@ -249,6 +251,8 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
                 anki_mod = int(val)
             except ValueError:
                 pass
+        elif key == "occlusions" and val:
+            occlusions = val
         elif key == "deck" and val:
             deck = val
         elif key == "tags":
@@ -273,6 +277,7 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
         anki_id=anki_id,
         anki_hash=anki_hash,
         anki_mod=anki_mod,
+        occlusions=occlusions,
         deck=deck,
         tags=tags,
         status=status,
@@ -481,6 +486,9 @@ def extract_fields(
             start = m.end()
             end = field_matches[i + 1].start() if i + 1 < len(field_matches) else len(body)
             fields[fname] = md_to_anki_html(body[start:end].strip(), md_dir, client, dry_run)
+        if card.occlusions:
+            # Image Occlusion shapes are raw JSON — must bypass HTML escaping
+            fields["Occlusion"] = card.occlusions
         return card.model, fields
 
     is_cloze = (
diff --git a/tests/test_image_occlusion.py b/tests/test_image_occlusion.py
new file mode 100644
index 0000000..58aa6b8
--- /dev/null
+++ b/tests/test_image_occlusion.py
@@ -0,0 +1,224 @@
+#!/usr/bin/env python3
+"""Offline unittest suite for FUT-002: spool-image-occlusion. Hermetic: fake PNG
+bytes, mocked tesseract runner, mock AnkiConnect v6 for --to-anki."""
+
+from __future__ import annotations
+
+import io
+import json
+import shutil
+import struct
+import subprocess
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
+from spool import image_occlusion as io_mod
+from spool import sync_md
+
+
+def make_png(path: Path, w: int = 400, h: int = 200) -> None:
+    # minimal PNG header with IHDR (content irrelevant — we never decode it)
+    sig = b"\x89PNG\r\n\x1a\n"
+    ihdr_data = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
+    ihdr = struct.pack(">I", 13) + b"IHDR" + ihdr_data
+    import zlib
+    ihdr += struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF)
+    path.write_bytes(sig + ihdr + b"\x00" * 32)
+
+
+SAMPLE_TSV = """level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext
+5\t1\t1\t1\t1\t1\t10\t20\t60\t18\t95.0\tRaft
+5\t1\t1\t1\t1\t2\t75\t22\t50\t16\t92.0\tLeader
+5\t1\t1\t1\t2\t1\t10\t50\t30\t14\t88.0\tthe
+5\t1\t1\t1\t3\t1\t10\t80\t40\t16\t90.0\tElection
+5\t1\t1\t1\t3\t2\t55\t82\t30\t14\t70.0\tof
+5\t1\t1\t1\t3\t3\t90\t80\t60\t16\t97.0\tTimeout
+5\t1\t2\t1\t1\t1\t200\t100\t20\t10\t30.0\tab
+"""
+
+
+class MockV6:
+    def __init__(self) -> None:
+        self.notes: Dict[int, Dict[str, Any]] = {}
+        self.media: Dict[str, str] = {}
+        self.suspended: List[int] = []
+        self.next_id = 5000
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
+            elif action == "storeMediaFile":
+                state.media[params["filename"]] = params["data"]
+                result = params["filename"]
+            elif action == "createDeck":
+                result = 1
+            elif action == "addNote":
+                nid = state.next_id
+                state.next_id += 1
+                state.notes[nid] = params["note"]
+                result = nid
+            elif action == "findCards":
+                nid = int(params["query"].split(":", 1)[1])
+                result = [nid * 10] if nid in state.notes else []
+            elif action == "suspend":
+                state.suspended.extend(int(c) for c in params["cards"])
+                result = True
+            elif action == "notesInfo":
+                res = []
+                for nid in params["notes"]:
+                    if nid in state.notes:
+                        res.append({"noteId": nid, "mod": 1700000000, "tags": state.notes[nid]["tags"]})
+                    else:
+                        res.append({})
+                result = res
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
+class ImageOcclusionTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_io_test_"))
+        self.img = self.tmp / "diagram.png"
+        make_png(self.img, 400, 200)
+        self.state = MockV6()
+        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _fake_runner(self, tsv: str):
+        def runner(cmd, **kwargs):
+            return subprocess.CompletedProcess(cmd, 0, stdout=tsv, stderr="")
+        return runner
+
+    def test_image_size_png(self) -> None:
+        self.assertEqual(io_mod.image_size(self.img), (400, 200))
+
+    def test_tsv_parse_and_merge(self) -> None:
+        words = [(b, t) for b, t, c in io_mod.parse_tesseract_tsv(SAMPLE_TSV)]
+        # "of" (len 2) and "ab" (conf 30) are dropped at parse
+        self.assertEqual(len(words), 5)
+        meaningful = [(b, t) for b, t in words if io_mod.is_meaningful(t)]
+        texts = [t for _, t in meaningful]
+        self.assertEqual(sorted(texts), ["Election", "Leader", "Raft", "Timeout"])
+        self.assertNotIn("the", texts)   # stopword filtered
+        boxes = io_mod.merge_line_boxes(meaningful)
+        # "Raft Leader" and "Election Timeout" each merge into one label box
+        self.assertEqual(len(boxes), 2)
+        self.assertTrue(any(b[2] > 100 for b in boxes), boxes)
+
+    def test_build_shapes_relative_and_capped(self) -> None:
+        boxes = [(10, 20, 110, 20), (10, 80, 140, 18), (0, 0, 4000, 4000)]
+        shapes = io_mod.build_shapes(boxes, 400, 200, max_masks=2)
+        self.assertEqual(len(shapes), 2)  # capped
+        xs = {(s["x"], s["w"]) for s in shapes}
+        # reading order: y=0 box first; the y=20 box is in the set
+        self.assertIn((10 / 400, 110 / 400), xs)
+        # reading order: y=0 box first, y=20 box second (y=80 dropped by the cap)
+        self.assertAlmostEqual(shapes[0]["y"], 0.0)
+        self.assertAlmostEqual(shapes[1]["y"], 20 / 200)
+
+    def test_cli_dry_run_json_with_fake_ocr(self) -> None:
+        import unittest.mock as mock
+        with mock.patch.object(io_mod, "run_tesseract_tsv", return_value=SAMPLE_TSV):
+            buf = io.StringIO()
+            with redirect_stdout(buf):
+                rc = io_mod.main([str(self.img), "--dry-run", "--json", "--deck", "Tech::OS"])
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertEqual(d["mask_source"], "ocr:eng")
+        self.assertEqual(d["masks"], 2)
+        self.assertFalse(d["dry_run"] is False)
+        self.assertNotIn("written", d)
+
+    def test_cli_writes_md_block_and_to_anki(self) -> None:
+        import unittest.mock as mock
+        out = self.tmp / "diagram.cards.md"
+        with mock.patch.object(io_mod, "run_tesseract_tsv", return_value=SAMPLE_TSV):
+            buf = io.StringIO()
+            with redirect_stdout(buf):
+                rc = io_mod.main([str(self.img), "--out", str(out), "--to-anki",
+                                  "--deck", "Tech::OS", "--url", self.url, "--json"])
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertEqual(d["written"], str(out))
+        self.assertEqual(d["anki"]["note_id"], 5000)
+        text = out.read_text(encoding="utf-8")
+        self.assertIn("<!-- model: Image Occlusion -->", text)
+        self.assertIn("<!-- occlusions: [", text)
+        self.assertIn("<!-- anki-id: 5000 -->", text)
+        self.assertIn("Image: ![diagram](diagram.png)", text)
+        # Anki side: raw JSON in Occlusion field, suspended + tagged
+        note = self.state.notes[5000]
+        self.assertEqual(note["modelName"], "Image Occlusion")
+        occl = json.loads(note["fields"]["Occlusion"])  # must parse as raw JSON
+        self.assertEqual(len(occl), 2)
+        self.assertNotIn("&quot;", note["fields"]["Occlusion"])
+        self.assertIn('src="occlusion_', note["fields"]["Image"])
+        self.assertIn("ai-draft", note["tags"])
+        self.assertEqual(self.state.suspended, [50000])
+
+    def test_sync_md_passes_occlusions_raw(self) -> None:
+        shapes = [{"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.1}]
+        raw_block = (
+            "<!-- model: Image Occlusion -->\n"
+            f"<!-- occlusions: {json.dumps(shapes, separators=(',', ':'))} -->\n\n"
+            "Image: ![d](d.png)\nHeader: h\n"
+        )
+        card = sync_md.parse_card_block(raw_block, 0, {"deck": "Tech::OS"})
+        self.assertIsNotNone(card.occlusions)
+        model, fields = sync_md.extract_fields(card, self.tmp, None, dry_run=True)
+        self.assertEqual(model, "Image Occlusion")
+        self.assertEqual(fields["Occlusion"], json.dumps(shapes, separators=(",", ":")))
+        self.assertNotIn("&quot;", fields["Occlusion"])
+        self.assertIn("<img", fields["Image"])
+
+    def test_manual_boxes(self) -> None:
+        spec = self.tmp / "boxes.txt"
+        spec.write_text("10 20 100 20\n# comment\n50 60 80 15\n", encoding="utf-8")
+        boxes = io_mod.parse_manual_boxes(spec.read_text(encoding="utf-8"))
+        self.assertEqual(boxes, [(10, 20, 100, 20), (50, 60, 80, 15)])
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = io_mod.main([str(self.img), "--manual", str(spec), "--dry-run", "--json"])
+        self.assertEqual(rc, 0)
+        d = json.loads(buf.getvalue())
+        self.assertEqual(d["mask_source"], "manual")
+        self.assertEqual(d["masks"], 2)
+
+
+if __name__ == "__main__":
+    unittest.main()
```
