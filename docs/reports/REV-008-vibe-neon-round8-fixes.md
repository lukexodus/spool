# REV-008 — apply neon round-8 review (master `e794b5e`, branch base `e794b5e`)

- **Task ID:** REV-008
- **Agent:** vibe
- **Branch / worktree:** `task/REV-008` @ `/home/lukexodus/projects/spool-REV-008`
- **Commits:** impl (fixes + tests), then patch/report export.
- **Patch:** `patch/REV-008-vibe-neon-round8-fixes.patch` (=`git diff e794b5e..HEAD`)
- **Review source:** neon round 8 (0 blockers, 4 majors F1–F4, 9 minors F5–F13, 4 nits N1–N4).

## Summary

All 17 findings fixed. **182/182 tests OK** (158 at branch base + 24 new in `tests/test_rev008.py`);
parallel runner 16/16 modules OK in ~12s. Decision **[D-21]**. The parallel runner added last round
immediately paid for itself: it caught the `LeechHotspot(**n)` unpack regression introduced by the
`flds` addition in F1 — before commit.

## Implementation — majors

- **F1 leech_doctor whole-tag (drifted twice):** `fetch_leeches_sqlite` now delegates to the
  canonical `sqlite_ro.fetch_leech_notes` (whole-tag `' leech '` match) — the module's private raw
  SQL is gone for good. The shared query now also returns `flds` (raw fields) so leech_doctor
  builds its prompt content unchanged; `stats.py` filters to `LeechHotspot`'s dataclass fields at
  the unpack site so the additive key cannot break the dataclass again. Answers operator Q2
  structurally.
- **F2 recreate-missing orphan window:** the recreate branch now stamps `anki-id`, appends the
  stamped block, and sets `file_modified` IMMEDIATELY after `addNote` — BEFORE suspend (the same
  window REV-007 closed for the create branch). The redundant `unsuspend_note_cards` on a
  brand-new note is dropped. Regression test: suspend raises mid-recreate → rc 2, new id on disk,
  re-run updates (no duplicate note).
- **F3 run-tests.sh sentinel semantics:** the `.ok` sentinel is written only on a clean exit — a
  killed/crashed worker leaves no sentinel and counts as FAIL, never a silent pass; `xargs` is
  guarded with `|| true` so failure output prints before exit; module names are passed as
  `bash -c 'run_module "$1"' _ {}` (no `{}` interpolation into shell code); `nullglob` before the
  row glob. Pinned by `RunTestsScriptTests` (bash -n + static sentinel assertions).
- **F4 pull --new guard:** the hash-stamping `extract_fields` call is wrapped — one undecodable
  field (non-ASCII / >30-char name) now warns and keeps the block WITHOUT `anki-hash` instead of
  aborting `--new` after earlier files were already written (one bug in the fix itself — `note.nid`
  → `note.id` — caught by the new test).

## Implementation — minors

- **F5 --auto-approve error paths:** `orig_block` is kept; every error path (extract_fields
  ValueError, addNote AnkiConnectError, the two outer per-block handlers) restores the draft block —
  a failed card can no longer be phantom-approved on disk by a sibling's write. The approval stamp
  marks the file modified so it flushes even on the `unchanged` early-continue path (`_flush`
  still no-ops in dry-run).
- **F6 snippet_id sanitize:** `summrize --llm` wraps scraped `snip.snippet_id` in
  `summrize_parser.sanitize_directive_text` before the `external-id` directive.
- **F7 shadow:** `jp→ja` added to `whisper_lang_code`; an English-only (`.en`) whisper model now
  refuses non-English langs with exit 2 (was silent garbling); `--seconds <= 0` rejected. The
  pre-existing toolkit shadow test updated to pass a multilingual model name.
- **F8 mcp argparse:** `mcp_server.main(argv=None)` has a minimal argparse surface — `spool mcp
  --help` prints usage and exits 0 (the umbrella CLI passes argv automatically now that the
  signature accepts it), `--bad` exits 2 instead of blocking on stdin.
- **F9 _mcp_url scheme:** requires `http`/`https` — `file://localhost/...` no longer passes the
  loopback-only check into `urlopen`.
- **F10 hub pickers (operator Q1):** actions 27/28 carry a `None` argument slot that hub resolves
  via fzf before launching — 27 picks a loom topic dir (dirs with `syllabus.md` under the loom
  checkout + knowledge scan roots; 183 found live), 28 picks an image (knowledge roots +
  `~/Pictures`; 1004 found live). Chosen over removal: consistent with hub's interactive palette
  (actions 6/15) and both actions' whole point is their argument.
- **F11 gateway guards:** `revlog`/`leech_notes` return `[]` when the DB is absent while
  AnkiConnect is up (explicit-empty, matching `due_note_rows`); `stats.compute_deck_retention`
  pre-aggregates cards per deck (was O(decks×cards) per poll).
- **F12 loom_hook retry:** a topic joins `seen` only on hook success, with a 3-failure retry cap
  (a transient shuttle timeout no longer permanently suppresses a topic; a permanently-broken one
  cannot retry-storm); `--backend` choices mirror `loom_batch` — invalid values fail at the parser
  instead of SystemExit-killing `--watch`.
- **F13 unbounded sanitizer loops:** all 7 fixed-point sanitizers use `while True` (each changing
  pass strictly shrinks, guaranteeing termination) — 11-deep nested tokens verified clean at every
  site. One hazard self-inflicted and caught: the blanket replace also hit `apkg_export`'s
  base91 GUID extractor (NOT a sanitizer) and hung the suite — reverted, and the test pins that
  no `range(10)` remains in any sanitizer module.

## Implementation — nits

- **N1:** apkg field-drop warning fires for ANY >2-field custom model (Front/Back + extra
  previously slipped through the positional-only branch silently).
- **N2:** test_rev007 hygiene — REPO-resolved source paths (no cwd dependence), tmpdir cleanups on
  all classes, exact rc asserts (0 clean / 1 error / 2 AnkiConnectError).
- **N3:** docs — test counts → 182 in complete-context/USER-GUIDE (REV-007's own report keeps its
  period-accurate 157); shadow docstring says the real Kokoro path; the [D-19] trailing note
  corrected (it said D-18); `repo-tree.txt` regenerated (now includes `run-tests.sh`).
- **N4:** `mark_block_deleted` upserts the per-block `<!-- status: deleted -->` tombstone even when
  the delete status came from file frontmatter — the next sync no longer re-attempts the delete.

## Neon's unverifiable claims — checked locally

- `tests/test_packaging.py` (incl. the new parallel smoke) IS present in the round-8 chunks
  (`part-06.txt`); the "missing" test files neon listed were **gemini-web upload truncation**, not
  bundle-generation gaps. Round 9's bundle will use smaller parts (~550KB) plus a dedicated
  `tests-tail.txt` to close that blind spot.
- Actual suite count at review time was 158 (neon guessed 157/158 "unverifiable") — now 182.

## Verification

- `python3 -m unittest discover -s tests` → **Ran 182 tests, OK** (branch base 158; +24 in
  `tests/test_rev008.py`).
- `./scripts/run-tests.sh` → 16/16 modules OK, ~12s wall (also caught the F1 unpack regression
  mid-round).
- Live: `hub._loom_topic_dirs()` → 183 candidates; `hub._image_candidates()` → 1004;
  `spool mcp --help` → usage + exit 0; `spool-loom-hook --backend bogus` → argparse exit 2;
  `shadow --seconds 0` → exit 2; `.en`+`ja` → exit 2 with guidance.

## Diff

```diff
diff --git a/docs/context/complete-context.md b/docs/context/complete-context.md
index 65ba1cc..e6ef505 100644
--- a/docs/context/complete-context.md
+++ b/docs/context/complete-context.md
@@ -66,7 +66,7 @@ Key modules in `src/spool/` (one tool per file, `main(argv) -> int` + `--json`):
 | `mcp_server.py` | `spool-mcp` | `anki-memory` MCP stdio server (query + draft to inbox) |
 | `hub.py` | `spool-hub` | fzf command palette over all tools |
 
-- **`tests/`**: hermetic unittest suite (157 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
+- **`tests/`**: hermetic unittest suite (182 tests; mock AnkiConnect v6 + /api/v1 servers, fixture SQLite collections) — `python3 -m unittest discover -s tests -v`.
 - **`docs/`**: context, tasks, decisions, reports, guides, specs.
 - **`scripts/`**: `apc-bundle.sh`, `task-worktree.sh`, `validate-report.py`, `install-bin.sh` (symlink entrypoints into `~/.local/bin`), `run-tests.sh` (parallel dev-loop test runner — canonical verification stays `python3 -m unittest discover -s tests`).
 
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index 979d881..25f0fd1 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -206,5 +206,5 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 ## 6. Testing
 
 ```bash
-python3 -m unittest discover -s tests -v    # 157 tests, hermetic (mock servers + fixture DBs)
+python3 -m unittest discover -s tests -v    # 182 tests, hermetic (mock servers + fixture DBs)
 ```
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 2749630..f7a6e41 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -107,6 +107,7 @@ PROFILE_DEV=(
   tests/test_rev005.py
   tests/test_rev006.py
   tests/test_rev007.py
+  tests/test_rev008.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/scripts/run-tests.sh b/scripts/run-tests.sh
index a6a156a..b9a9196 100755
--- a/scripts/run-tests.sh
+++ b/scripts/run-tests.sh
@@ -25,17 +25,20 @@ trap 'rm -rf "$RESULT_DIR"' EXIT
 export RESULT_DIR
 
 run_module() {
-  local mod="$1" t0 t1 ms
+  # REV-008 (round-8 F3): the .ok sentinel is written ONLY on a clean exit —
+  # a killed/crashed worker leaves no sentinel and MUST count as FAIL, never
+  # as a silent pass.
+  local mod="$1" t0 t1 ms status
   t0=$(date +%s%N)
   if python3 -m unittest "tests.${mod}" >"${RESULT_DIR}/${mod}.out" 2>&1; then
-    : >"${RESULT_DIR}/${mod}.rc"
+    : >"${RESULT_DIR}/${mod}.ok"
+    status=ok
   else
-    echo x >"${RESULT_DIR}/${mod}.rc"
+    status=FAIL
   fi
   t1=$(date +%s%N)
   ms=$(( (t1 - t0) / 1000000 ))
-  printf '%s %s %s\n' "${mod}" "${ms}" "$( [ -s "${RESULT_DIR}/${mod}.rc" ] && echo FAIL || echo ok )" \
-    >"${RESULT_DIR}/${mod}.row"
+  printf '%s %s %s\n' "${mod}" "${ms}" "${status}" >"${RESULT_DIR}/${mod}.row"
 }
 export -f run_module
 
@@ -50,20 +53,24 @@ if [ "${#mods[@]}" -eq 0 ]; then
 fi
 
 T0=$(date +%s%N)
-printf '%s\n' "${mods[@]}" | xargs -P "${WORKERS}" -I{} bash -c 'run_module "{}"'
+# REV-008 (round-8 F3): never interpolate {} into shell code; and do not let a
+# non-zero xargs (e.g. a worker died) abort before failure output is printed.
+printf '%s\n' "${mods[@]}" | xargs -P "${WORKERS}" -I{} bash -c 'run_module "$1"' _ {} || true
 T1=$(date +%s%N)
 
 failures=0
 echo
+shopt -s nullglob
 {
   cat "${RESULT_DIR}"/*.row | sort -k2 -nr -k1,1
 } | while read -r mod ms status; do
   printf '%-28s %8sms  %s\n' "${mod}" "${ms}" "${status}"
 done
 
-# print full output for every failing module (sorted for stable reports)
+# print full output for every failing module (sorted for stable reports).
+# MISSING .ok sentinel == failed (killed worker), same as a non-zero rc.
 for mod in $(printf '%s\n' "${mods[@]}" | sort); do
-  if [ -s "${RESULT_DIR}/${mod}.rc" ]; then
+  if [ ! -f "${RESULT_DIR}/${mod}.ok" ]; then
     failures=$((failures + 1))
     echo
     echo "================ tests.${mod} FAILED ================"
diff --git a/src/spool/apkg_export.py b/src/spool/apkg_export.py
index ad611c9..75872b4 100755
--- a/src/spool/apkg_export.py
+++ b/src/spool/apkg_export.py
@@ -64,7 +64,7 @@ def deterministic_guid(seed: str) -> str:
     digest = hashlib.sha1(seed.encode("utf-8")).digest()
     val = int.from_bytes(digest[:8], "big")
     chars: List[str] = []
-    for _ in range(10):
+    for _ in range(10):  # NOT a sanitizer: extract 10 base91 digits (F13 touched sanitizers only)
         chars.append(BASE91_TABLE[val % len(BASE91_TABLE)])
         val //= len(BASE91_TABLE)
     return "".join(chars)
@@ -256,17 +256,19 @@ def export_cards_md_to_apkg(
                 ords = [n - 1 for n in clz_nums if n >= 1] or [0]
             else:
                 mid = BASIC_MODEL_ID
+                # N1 (round-8): warn for ANY >2-field custom model — the old
+                # warning only fired in the positional branch, so models with
+                # Front/Back PLUS extra fields dropped them silently.
+                if len(fields) > 2:
+                    print(f"WARNING: {fpath.name} #{idx + 1}: model '{model_name}' has "
+                          f"{len(fields)} fields — extra fields dropped in Basic export",
+                          file=sys.stderr)
+                    stats.setdefault("field_drops", 0)
+                    stats["field_drops"] += len(fields) - 2
                 if "Front" in fields or "Back" in fields:
                     flds_list = [fields.get("Front", ""), fields.get("Back", "")]
                 else:
                     vals = list(fields.values())
-                    if len(vals) > 2:
-                        # REV-006: custom model forced into 2-field Basic silently drops fields
-                        print(f"WARNING: {fpath.name} #{idx + 1}: model '{model_name}' has "
-                              f"{len(vals)} fields — extra fields dropped in Basic export",
-                              file=sys.stderr)
-                        stats.setdefault("field_drops", 0)
-                        stats["field_drops"] += len(vals) - 2
                     flds_list = [vals[0] if vals else "", vals[1] if len(vals) > 1 else ""]
                 ords = [0]
 
diff --git a/src/spool/capture.py b/src/spool/capture.py
index 7a35e72..3d1b205 100755
--- a/src/spool/capture.py
+++ b/src/spool/capture.py
@@ -380,7 +380,7 @@ def _sanitize_directive_value(v: object) -> str:
     terminators. Loop to a FIXED POINT — single-pass replace lets nested tokens
     like `<!<!---- ... ---->>` re-form a live `<!-- ... -->` after removal."""
     out = re.sub(r"[\r\n]+", " ", str(v))
-    for _ in range(10):
+    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
         nxt = out.replace("<!--", "").replace("-->", "")
         if nxt == out:
             return out
@@ -429,7 +429,7 @@ def write_cards_output(
     for c in _sync_md.split_card_blocks(cards_md):
         # F6: loop to a fixed point — a single sub pass can leave re-formed
         # directives behind nested tokens (e.g. `<!<!-- x -->-- status: approved -->`)
-        for _ in range(10):
+        while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
             nxt = _replaces_re.sub(_keep_replaces, _gate_re.sub("", c))
             if nxt == c:
                 break
diff --git a/src/spool/core/anki_gateway.py b/src/spool/core/anki_gateway.py
index 39a67c9..7bad5c8 100755
--- a/src/spool/core/anki_gateway.py
+++ b/src/spool/core/anki_gateway.py
@@ -159,6 +159,8 @@ class AnkiGateway:
 
     def revlog(self, days: int = 90) -> List[RevlogRow]:
         """Revlog is SQLite-only. `days` back from now, in ms epochs."""
+        if not self.db_path.is_file():  # F11: live channel up but DB absent -> explicit empty
+            return []
         since_ms = int((time.time() - days * 86400) * 1000)
         con = self.connect()
         try:
@@ -221,6 +223,8 @@ class AnkiGateway:
             con.close()
 
     def leech_notes(self, min_lapses: int = 3, limit: int = 20) -> List[dict]:
+        if not self.db_path.is_file():  # F11: live channel up but DB absent -> explicit empty
+            return []
         con = self.connect()
         try:
             return sqlite_ro.fetch_leech_notes(con, min_lapses, limit)
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
index aeea58b..79e227a 100755
--- a/src/spool/core/sqlite_ro.py
+++ b/src/spool/core/sqlite_ro.py
@@ -262,5 +262,8 @@ def fetch_leech_notes(con: sqlite3.Connection, min_lapses: int, limit: int) -> L
             "lapses": int(lapses or 0),
             "tags": (tags or "").strip(),
             "preview": note.preview(),
+            # REV-008: raw fields so legacy consumers (leech_doctor) can build
+            # their own content without re-implementing the whole-tag leech SQL
+            "flds": str(flds or ""),
         })
     return out
diff --git a/src/spool/hub.py b/src/spool/hub.py
index a72bb1d..c30710d 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -8,7 +8,14 @@ from __future__ import annotations
 import shutil
 import subprocess
 import sys
-from typing import List, Tuple
+from pathlib import Path
+from typing import List, Optional, Tuple
+
+_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
+if _SRC_ROOT not in sys.path:  # symlink-script execution (REV-005 class)
+    sys.path.insert(0, _SRC_ROOT)
+
+from spool.core.paths import default_paths  # noqa: E402
 
 
 ACTIONS: List[Tuple[str, List[str]]] = [
@@ -38,14 +45,51 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("24. Bar Nudge JSON (due + leeches + retention alerts)", ["anki-nudge", "--json"]),
     ("25. Review Due Cards in Terminal (FUT-011)", ["anki-review"]),
     ("26. List Due Cards (JSON)", ["anki-review", "--list", "--json"]),
-    ("27. Hook loom weave topic -> cards (FUT-001)", ["anki-loom-hook"]),
-    ("28. Image -> Image Occlusion draft (FUT-002)", ["anki-image-occlusion"]),
+    # F10 (round-8): None = hub fzf-picks this argument before launching
+    # (bare invocations always failed: loom-hook exited 0 doing nothing,
+    # image-occlusion exited 2 on the missing required `image`)
+    ("27. Hook loom weave topic -> cards (FUT-001)", ["anki-loom-hook", None]),
+    ("28. Image -> Image Occlusion draft (FUT-002)", ["anki-image-occlusion", None]),
     ("29. Due Count (spool-due, core-based)", ["spool-due"]),
     ("30. Web Dashboard (localhost:8090)", ["spool-dashboard"]),
     ("31. Terminal Dashboard (curses)", ["spool-tui"]),
 ]
 
 
+def _fzf_pick(candidates: List[str], header: str) -> Optional[str]:
+    proc = subprocess.run(
+        ["fzf", f"--header={header}", "--height=50%", "--reverse"],
+        input="\n".join(candidates),
+        capture_output=True,
+        text=True,
+    )
+    if proc.returncode != 0 or not proc.stdout.strip():
+        return None
+    return proc.stdout.strip()
+
+
+def _loom_topic_dirs() -> List[str]:
+    """F10: dirs carrying a syllabus.md under the loom checkout + knowledge root."""
+    paths = default_paths()
+    roots = [Path.home() / "projects" / "loom", *paths.scan_roots]
+    out: List[str] = []
+    for root in roots:
+        if root.is_dir():
+            out += [str(p.parent) for p in root.rglob("syllabus.md")]
+    return sorted(set(out))
+
+
+def _image_candidates() -> List[str]:
+    """F10: images under the knowledge roots + ~/Pictures."""
+    roots = [*default_paths().scan_roots, Path.home() / "Pictures"]
+    exts = {".png", ".jpg", ".jpeg", ".webp"}
+    out: List[str] = []
+    for root in roots:
+        if root.is_dir():
+            out += [str(p) for p in root.rglob("*") if p.suffix.lower() in exts]
+    return sorted(out)
+
+
 def main(argv=None) -> int:
     import argparse
     ap = argparse.ArgumentParser(prog="anki-hub", description="fzf palette for spool/anki commands.")
@@ -67,6 +111,17 @@ def main(argv=None) -> int:
     chosen = proc.stdout.strip()
     for label, cmd in ACTIONS:
         if label == chosen:
+            # F10: resolve fzf-picked argument slots (None) before launching
+            if None in cmd:
+                if "loom-hook" in cmd[0]:
+                    candidates = _loom_topic_dirs()
+                    picked = _fzf_pick(candidates, "pick a loom weave topic dir")
+                else:
+                    picked = _fzf_pick(_image_candidates(), "pick an image file")
+                if picked is None:
+                    print("aborted — no path picked.", file=sys.stderr)
+                    return 0
+                cmd = [picked if slot is None else slot for slot in cmd]
             return subprocess.run(cmd).returncode
     return 0
 
diff --git a/src/spool/image_occlusion.py b/src/spool/image_occlusion.py
index 0c08f33..f7792a6 100755
--- a/src/spool/image_occlusion.py
+++ b/src/spool/image_occlusion.py
@@ -204,7 +204,7 @@ def note_to_block(image: Path, shapes: List[Dict[str, float]], deck: str, header
     # a live `<!-- ... -->` directive after a single removal pass.
     def _clean(v: object) -> str:
         out = re.sub(r"[\r\n]+", " ", str(v))
-        for _ in range(10):
+        while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
             nxt = out.replace("<!--", "").replace("-->", "")
             if nxt == out:
                 return out
diff --git a/src/spool/leech_doctor.py b/src/spool/leech_doctor.py
index b1587e1..7563d76 100755
--- a/src/spool/leech_doctor.py
+++ b/src/spool/leech_doctor.py
@@ -11,7 +11,6 @@ from __future__ import annotations
 
 import argparse
 import re
-import sqlite3
 import sys
 import urllib.error
 from pathlib import Path
@@ -67,34 +66,28 @@ def fetch_leeches_ankiconnect(url: str, min_lapses: int, limit: int) -> List[Dic
 
 
 def fetch_leeches_sqlite(db_path: Path, min_lapses: int, limit: int) -> List[Dict[str, str]]:
+    """REV-008 (round-8 F1): delegate to the canonical whole-tag query in
+    `spool.core.sqlite_ro.fetch_leech_notes` — this module's private raw SQL had
+    already drifted twice (raw `LIKE '%leech%'` matched `leech-fix` replacements
+    forever). One query, one source of truth."""
     if not db_path.is_file():
         return []
-    con = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
+    from spool.core import sqlite_ro
+
+    con = sqlite_ro.connect_ro(db_path)
     try:
-        rows = con.execute(
-            """
-            SELECT n.id, replace(d.name, char(31), '::') AS deck_name, MAX(c.lapses) AS max_lapses, n.flds
-            FROM cards c
-            JOIN notes n ON c.nid = n.id
-            JOIN decks d ON c.did = d.id
-            WHERE c.lapses >= ? OR n.tags LIKE '%leech%'
-            GROUP BY n.id
-            ORDER BY max_lapses DESC
-            LIMIT ?
-            """,
-            (min_lapses, limit),
-        ).fetchall()
+        rows = sqlite_ro.fetch_leech_notes(con, min_lapses, limit)
     finally:
         con.close()
 
     results: List[Dict[str, str]] = []
-    for nid, deck, lapses, flds in rows:
-        parts = [strip_html_simple(p) for p in flds.split("\x1f") if p.strip()]
+    for r in rows:
+        parts = [strip_html_simple(p) for p in r.get("flds", "").split("\x1f") if p.strip()]
         results.append(
             {
-                "nid": str(nid),
-                "deck": str(deck),
-                "lapses": str(lapses),
+                "nid": str(r["note_id"]),
+                "deck": str(r.get("deck") or "Default"),
+                "lapses": str(r.get("lapses") or 0),
                 "content": " | ".join(parts)[:500],
             }
         )
diff --git a/src/spool/loom_hook.py b/src/spool/loom_hook.py
index 865f27b..c61a96c 100755
--- a/src/spool/loom_hook.py
+++ b/src/spool/loom_hook.py
@@ -54,6 +54,7 @@ def watch(root: Path, interval: float, backend: str, seen: Optional[set] = None)
     """Poll `root` for new */syllabus.md topic dirs and hook each once."""
     root = Path(root).expanduser().resolve()
     seen = seen if seen is not None else set()
+    fails: dict[str, int] = {}  # F12: per-topic failure count for the retry cap
     print(f"watching {root} every {interval}s for new loom topics (Ctrl-C to stop)", flush=True)
     try:
         while True:
@@ -70,10 +71,20 @@ def watch(root: Path, interval: float, backend: str, seen: Optional[set] = None)
                             continue
                         if time.time() - newest < 2.0:
                             continue
-                        seen.add(str(sub))
                         print(f"[hook] new topic: {sub.name}", flush=True)
                         res = hook_dir(sub, backend=backend)
                         print(f"[hook] {sub.name}: {'OK' if res.get('ok') else res.get('error')}", flush=True)
+                        # F12 (round-8): mark seen only on success — a transient
+                        # shuttle timeout used to permanently suppress the topic.
+                        # Cap failures at 3 so a permanently-broken topic cannot
+                        # retry-storm every poll.
+                        if res.get("ok"):
+                            seen.add(str(sub))
+                        else:
+                            fails[str(sub)] = fails.get(str(sub), 0) + 1
+                            if fails[str(sub)] >= 3:
+                                seen.add(str(sub))
+                                print(f"[hook] {sub.name}: giving up after 3 failures", flush=True)
             time.sleep(interval)
     except KeyboardInterrupt:
         print("watch stopped")
@@ -87,7 +98,12 @@ def build_parser() -> argparse.ArgumentParser:
     p.add_argument("paths", nargs="*", help="topic dir(s) to hook now")
     p.add_argument("--watch", metavar="ROOT", default=None, help="watch ROOT for new <topic>/syllabus.md dirs")
     p.add_argument("--interval", type=float, default=30.0, help="watch poll interval seconds")
-    p.add_argument("--backend", default="auto", help="LLM backend (default auto -> Loom Shuttle)")
+    p.add_argument(
+        "--backend",
+        default="auto",
+        choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"],
+        help="LLM backend (default auto -> Loom Shuttle)",
+    )  # F12: same choices as loom_batch — an invalid value must fail here, not kill --watch
     p.add_argument("--dry-run", action="store_true", help="validate dirs without drafting")
     return p
 
diff --git a/src/spool/mcp_server.py b/src/spool/mcp_server.py
index 453ac68..76fd6ac 100755
--- a/src/spool/mcp_server.py
+++ b/src/spool/mcp_server.py
@@ -10,6 +10,7 @@ Tries AnkiConnect (localhost:8765) first, falling back to read-only SQLite
 
 from __future__ import annotations
 
+import argparse
 import json
 import os
 import re
@@ -227,7 +228,10 @@ def _mcp_url(args: Dict[str, Any]) -> str:
     """REV-005: MCP boundary — caller-supplied url must be loopback (no SSRF)."""
     raw = str(args.get("url", "http://127.0.0.1:8765"))
     from urllib.parse import urlsplit
-    host = urlsplit(raw).hostname or ""
+    parsed = urlsplit(raw)
+    if parsed.scheme not in ("http", "https"):  # F9: file:// and friends must never reach urlopen
+        raise ValueError(f"url scheme must be http/https, got: {parsed.scheme!r}")
+    host = parsed.hostname or ""
     if host not in ("127.0.0.1", "localhost", "::1"):
         raise ValueError(f"url host must be loopback, got: {host!r}")
     return raw
@@ -640,7 +644,15 @@ def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
     }
 
 
-def main() -> int:
+def main(argv: Optional[List[str]] = None) -> int:
+    """REV-008 (round-8 F8): a minimal argparse surface so `spool mcp --help`
+    prints usage instead of silently blocking on stdin (the stdio server loop
+    only starts when stdin actually delivers lines)."""
+    parser = argparse.ArgumentParser(
+        prog="anki-mcp",
+        description="spool MCP stdio server (query + draft to inbox; JSON-RPC on stdin/stdout).",
+    )
+    parser.parse_args(argv)
     for line in sys.stdin:
         raw = line.strip()
         if not raw:
diff --git a/src/spool/pull.py b/src/spool/pull.py
index fa668a4..afb23a0 100755
--- a/src/spool/pull.py
+++ b/src/spool/pull.py
@@ -386,7 +386,7 @@ def _sanitize_pulled(v: str) -> str:
     removal pass (`<!<!---- status: approved ---->>`)."""
     import re as _re
     out = _re.sub(r"[\r\n]+", " ", str(v))
-    for _ in range(10):
+    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
         nxt = out.replace("<!--", "").replace("-->", "")
         if nxt == out:
             return out.strip()
@@ -507,12 +507,21 @@ def apply_pull(files: List[Path], parsed, states: List[CardState], notes: Dict[i
                 + f"\n{body}"
             )
             # stamp the hash/mod of the pulled note so the next sync sees in_sync
+            # F4 (round-8): one undecodable field (non-ASCII / >30-char custom name)
+            # raises ValueError from extract_fields — warn and keep the block
+            # WITHOUT anki-hash (next sync classifies it) instead of aborting
+            # --new after earlier files were already written.
             _card = sync_md.parse_card_block(block, 0, {"deck": _deck})
-            _m, _f = sync_md.extract_fields(_card, inbox.parent if inbox.parent.exists() else Path("."), None, dry_run=True)
-            _new_tags = list(_card.tags) + (["ai-draft"] if "ai-draft" not in _card.tags else [])
-            _h = sync_md.compute_card_hash(_deck, _m, _f, _new_tags, None, status="draft")  # F5
-            block = sync_md.upsert_directive(block, "anki-hash", _h)
-            block = sync_md.upsert_directive(block, "anki-mod", str(int(note.mod)))
+            try:
+                _m, _f = sync_md.extract_fields(
+                    _card, inbox.parent if inbox.parent.exists() else Path("."), None, dry_run=True
+                )
+                _new_tags = list(_card.tags) + (["ai-draft"] if "ai-draft" not in _card.tags else [])
+                _h = sync_md.compute_card_hash(_deck, _m, _f, _new_tags, None, status="draft")  # F5
+                block = sync_md.upsert_directive(block, "anki-hash", _h)
+                block = sync_md.upsert_directive(block, "anki-mod", str(int(note.mod)))
+            except ValueError as exc:
+                print(f"WARNING: --new note {note.id}: no anki-hash stamped ({exc})", file=_sys.stderr)
             blocks.append(block)
         if inbox.exists():
             existing = inbox.read_text(encoding="utf-8")
diff --git a/src/spool/shadow.py b/src/spool/shadow.py
index 09fba28..81ba398 100755
--- a/src/spool/shadow.py
+++ b/src/spool/shadow.py
@@ -3,7 +3,7 @@
 anki_shadow.py - Local active speaking & shadowing drill CLI.
 
 Combines:
-  1. Kokoro ONNX TTS (~/tts/kokoro/kokoro-v1.0.onnx) + mpv playback
+  1. Kokoro ONNX TTS (~/Software/TTS/kokoro/kokoro-v1.0.onnx) + mpv playback
   2. pw-record/arecord + ffmpeg + /usr/bin/whisper-cli local transcription
   3. Loom Shuttle pronunciation/grammar feedback
 """
@@ -39,7 +39,8 @@ def build_parser() -> argparse.ArgumentParser:
         help="Language code (en-us, en-gb, ja, cmn, fr-fr, it, he).",
     )
     parser.add_argument("--voice", default=None, help="Optional Kokoro voice override.")
-    parser.add_argument("--seconds", type=int, default=6, help="Recording duration in seconds (default: 6).")
+    parser.add_argument("--seconds", type=int, default=6,
+                        help="Recording duration in seconds, must be >= 1 (default: 6).")
     parser.add_argument(
         "--whisper-model",
         type=Path,
@@ -66,12 +67,27 @@ def whisper_lang_code(lang: str) -> Optional[str]:
     base = (lang or "").replace("_", "-").split("-")[0].lower()
     if base in ("", "en"):
         return None
-    # common overrides: cmn->zh, iw->he
-    return {"cmn": "zh", "iw": "he"}.get(base, base)
+    # common overrides: cmn->zh, iw->he, jp->ja (round-8 F7: 'jp' is not an
+    # ISO-639-1 code; whisper.cpp rejects it)
+    return {"cmn": "zh", "iw": "he", "jp": "ja"}.get(base, base)
 
 
 def main(argv: Optional[List[str]] = None) -> int:
     args = build_parser().parse_args(argv)
+    if args.seconds <= 0:  # F7: a non-positive recording window can never capture audio
+        print("ERROR: --seconds must be >= 1.", file=sys.stderr)
+        return 2
+    wl = whisper_lang_code(args.lang)
+    if wl and ".en." in str(args.whisper_model).lower():
+        # F7: an English-only (.en) whisper model cannot transcribe other
+        # languages — whisper.cpp silently garbles instead of failing
+        print(
+            f"ERROR: --lang {args.lang} needs -l {wl} but the whisper model "
+            f"'{args.whisper_model}' is English-only (.en). Pass a multilingual "
+            "--whisper-model (e.g. ggml-base.bin).",
+            file=sys.stderr,
+        )
+        return 2
     lang_key = args.lang.lower()
     lang_code, default_voice = anki_sync_md.KOKORO_LANG_DEFAULTS.get(lang_key, (lang_key, "af_heart"))
     voice = args.voice or default_voice
diff --git a/src/spool/stats.py b/src/spool/stats.py
index 3cd032c..66745d5 100755
--- a/src/spool/stats.py
+++ b/src/spool/stats.py
@@ -74,12 +74,18 @@ def compute_deck_retention(
                 bucket[2] += 1
             bucket[3] += row.time_ms
 
+    # F11 (round-8): pre-aggregate once — the old `sum(1 for c in cards ...)` was
+    # O(decks x cards) per poll on the dashboard/TUI hot path
+    cards_per_deck: Dict[int, int] = {}
+    for c in cards:
+        cards_per_deck[c.did] = cards_per_deck.get(c.did, 0) + 1
+
     out: List[DeckRetention] = []
     for did, name in deck_by_id.items():
         if filt and filt not in name.lower():
             continue
         counts = due_counts.get(did, {"due": 0, "total": 0})
-        n_cards = sum(1 for c in cards if c.did == did)
+        n_cards = cards_per_deck.get(did, 0)
         reviews, passed, again, rtime, _ = acc.get(did, [0.0, 0.0, 0.0, 0.0, 0.0])
         out.append(
             DeckRetention(
@@ -166,7 +172,10 @@ def build_report(
         deck_retention=compute_deck_retention(revlog, cards, decks, due_counts, deck_filter),
         forecast=compute_forecast(forecast_map, avg_ms, horizon_days),
         leeches=[
-            LeechHotspot(**n) for n in gateway.leech_notes(min_lapses=min_lapses, limit=leech_limit)
+            # REV-008 (F1): fetch_leech_notes now also carries `flds` for legacy
+            # consumers — filter to the dataclass's own fields at the unpack site
+            LeechHotspot(**{k: v for k, v in n.items() if k in LeechHotspot.__dataclass_fields__})
+            for n in gateway.leech_notes(min_lapses=min_lapses, limit=leech_limit)
         ],
     )
 
diff --git a/src/spool/summrize.py b/src/spool/summrize.py
index d952858..ce79a18 100755
--- a/src/spool/summrize.py
+++ b/src/spool/summrize.py
@@ -369,7 +369,7 @@ def _generate_llm_cards_for_snippet(
         re.IGNORECASE | re.DOTALL,
     )
     # F6: loop to a fixed point (single-pass sub misses nested directives)
-    for _ in range(10):
+    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
         nxt = _gate.sub("", generated_md)
         if nxt == generated_md:
             break
@@ -382,7 +382,9 @@ def _generate_llm_cards_for_snippet(
         clean_blk = blk.strip()
         if not clean_blk:
             continue
-        ext_id = f"summrize:{snip.snippet_id}#{idx + 1}"
+        # F6 (round-8): scraped snippet_id is untrusted — sanitize before
+        # interpolating into a directive (same treatment as format_snippet_card)
+        ext_id = f"summrize:{summrize_parser.sanitize_directive_text(snip.snippet_id)}#{idx + 1}"
         formatted = (
             f"<!-- external-id: {ext_id} -->\n"
             f"<!-- tags: [{tags_str}] -->\n"
diff --git a/src/spool/summrize_parser.py b/src/spool/summrize_parser.py
index 7e569ad..b945de6 100755
--- a/src/spool/summrize_parser.py
+++ b/src/spool/summrize_parser.py
@@ -690,7 +690,7 @@ def sanitize_directive_text(name: str) -> str:
     able to close the comment or inject a new directive — loop to a fixed point."""
     import re as _re
     out = _re.sub(r"[\r\n]+", " ", str(name))
-    for _ in range(10):
+    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
         nxt = out.replace("<!--", "").replace("-->", "")
         if nxt == out:
             return out
diff --git a/src/spool/sync_md.py b/src/spool/sync_md.py
index dea2da2..2d3042c 100755
--- a/src/spool/sync_md.py
+++ b/src/spool/sync_md.py
@@ -834,7 +834,10 @@ def mark_block_deleted(raw_block: str) -> str:
         out,
         flags=re.IGNORECASE,
     )
-    return out
+    # N4 (round-8): the delete status may come from FILE frontmatter (no
+    # per-block directive to rewrite) — upsert the tombstone regardless, so
+    # the next sync sees `deleted` instead of re-attempting the delete.
+    return upsert_directive(out, "status", "deleted")
 
 
 def sync_note_tags(client: AnkiConnectClient, note_id: int, target_tags: List[str]) -> None:
@@ -952,12 +955,15 @@ def sync_file(
         try:
                 card = parse_card_block(raw_block, idx, meta)
                 effective_status = card.status
+                orig_block = raw_block  # F5 (round-8): error paths restore the draft
                 if auto_approve and effective_status == "draft":
                     # audit#2: persist the approval — the note is pushed ACTIVE;
                     # leaving `status: draft` on disk desyncs every later hash
                     # (sync_md and pull both re-derive draft + ai-draft → false
                     # md_changed). The block is rewritten below either way.
                     raw_block = upsert_directive(raw_block, "status", "approved")
+                    if raw_block != orig_block:
+                        file_modified = True  # flush the approval even on the unchanged path
                     card = parse_card_block(raw_block, idx, meta)
                     effective_status = "approved"
 
@@ -1010,7 +1016,7 @@ def sync_file(
                 except ValueError as exc:
                     print(f"[ERROR] {file_path}: {exc}", file=sys.stderr)
                     stats["errors"] += 1
-                    updated_blocks.append(raw_block)
+                    updated_blocks.append(orig_block)  # F5: never persist a phantom approval
                     continue
 
                 if not no_backlinks:
@@ -1055,7 +1061,7 @@ def sync_file(
                             # REV-004: keep going; the file is still flushed below with prior anki-ids intact
                             print(f"[ERROR] {file_path.name} #{idx + 1} addNote: {exc}", file=sys.stderr)
                             stats["errors"] += 1
-                            updated_blocks.append(raw_block)
+                            updated_blocks.append(orig_block)  # F5: never persist a phantom approval
                             continue
                         # F4(c): stamp the created id and append IMMEDIATELY — a later
                         # suspend/mod failure must not orphan the created note (the
@@ -1137,17 +1143,24 @@ def sync_file(
                                         "tags": effective_tags,
                                     },
                                 )
+                                # F2 (round-8): stamp + append IMMEDIATELY after addNote —
+                                # a later suspend/mod failure must not orphan the recreated
+                                # note (same window REV-007 closed for the create branch).
+                                # No unsuspend needed: a brand-new note's cards are never
+                                # suspended (the old unsuspend call was a no-op at best).
+                                new_block = upsert_directive(raw_block, "anki-id", str(int(new_id)))
+                                if len(updated_blocks) < idx + 1:
+                                    updated_blocks.append(new_block)
+                                else:
+                                    updated_blocks[idx] = new_block
+                                file_modified = True
                                 if should_suspend:
                                     suspend_note_cards(client, int(new_id))
-                                else:
-                                    unsuspend_note_cards(client, int(new_id))
-                                new_block = upsert_directive(raw_block, "anki-hash", card_hash)
-                                new_block = upsert_directive(new_block, "anki-id", str(int(new_id)))
+                                new_block = upsert_directive(new_block, "anki-hash", card_hash)
                                 mod_val = _note_mod(client, int(new_id))
                                 if mod_val is not None:
                                     new_block = upsert_directive(new_block, "anki-mod", str(mod_val))
-                                updated_blocks.append(new_block)
-                                file_modified = True
+                                updated_blocks[idx] = new_block
                                 stats["created"] += 1
                                 print(
                                     f"[RECREATED] {file_path.name} #{idx + 1} -> old={card.anki_id} new={new_id}"
@@ -1165,7 +1178,7 @@ def sync_file(
             # F4: flush what we have (created anki-ids survive), then
             # re-raise so main()'s [FATAL] exit-2 still works
             if len(updated_blocks) < idx + 1:
-                updated_blocks.append(raw_block)
+                updated_blocks.append(orig_block)  # F5: never persist a phantom approval
             stats["errors"] += 1
             _flush()
             raise
@@ -1173,7 +1186,7 @@ def sync_file(
             print(f"[ERROR] {file_path.name} block: {type(exc).__name__}: {exc}", file=sys.stderr)
             stats["errors"] += 1
             if len(updated_blocks) < idx + 1:  # N3: never double-append
-                updated_blocks.append(raw_block)
+                updated_blocks.append(orig_block)  # F5: never persist a phantom approval
 
     _flush()  # normal path (the AnkiConnectError branch flushes itself, then raises)
 
diff --git a/src/spool/yomitan.py b/src/spool/yomitan.py
index eeb07bb..c670f23 100755
--- a/src/spool/yomitan.py
+++ b/src/spool/yomitan.py
@@ -51,7 +51,7 @@ def _sanitize_directive_value(s: str) -> str:
     Loop to a FIXED POINT — single-pass removal lets nested tokens
     (`<!<!---- status: approved ---->>`) re-form a live directive afterwards."""
     out = s.replace("\r", " ").replace("\n", " ")
-    for _ in range(10):
+    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
         nxt = out.replace("<!--", "").replace("-->", "")
         if nxt == out:
             return out.strip()[:200]
diff --git a/tests/test_anki_toolkit.py b/tests/test_anki_toolkit.py
index 7f24ac0..a5f2f33 100644
--- a/tests/test_anki_toolkit.py
+++ b/tests/test_anki_toolkit.py
@@ -393,8 +393,13 @@ class AnkiToolkitTests(unittest.TestCase):
         # anki-bridge --backend none
         self.assertEqual(anki_bridge.main(["--url", self.url, "--backend", "none"]), 0)
 
-        # anki-shadow --dry-run
-        self.assertEqual(anki_shadow.main(["--text", "おはようございます", "--lang", "ja", "--dry-run"]), 0)
+        # anki-shadow --dry-run (REV-008: pass a multilingual whisper model name —
+        # the default .en model now refuses non-English instead of garbling)
+        self.assertEqual(
+            anki_shadow.main(["--text", "おはようございます", "--lang", "ja", "--dry-run",
+                              "--whisper-model", "~/Software/TTS/whisper-models/ggml-base.bin"]),
+            0,
+        )
 
         # anki-mcp JSON-RPC 2.0 handshake + tools/list + tools/call
         init_resp = anki_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
diff --git a/tests/test_rev007.py b/tests/test_rev007.py
index a0f92e6..0290f59 100644
--- a/tests/test_rev007.py
+++ b/tests/test_rev007.py
@@ -16,6 +16,7 @@ import inspect
 import io
 import json
 import re
+import shutil
 import sqlite3
 import sys
 import tempfile
@@ -25,7 +26,8 @@ import zipfile
 from http.server import HTTPServer
 from pathlib import Path
 
-sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+REPO = Path(__file__).resolve().parent.parent
+sys.path.insert(0, str(REPO / "src"))
 sys.path.insert(0, str(Path(__file__).resolve().parent))
 
 from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402
@@ -57,7 +59,7 @@ class TriageCtrlYTests(unittest.TestCase):
         self.assertFalse(sig.parameters["yes"].default)
 
     def test_ctrl_y_uses_param_not_args(self) -> None:
-        src = Path("src/spool/triage.py").read_text(encoding="utf-8")
+        src = (REPO / "src" / "spool" / "triage.py").read_text(encoding="utf-8")
         self.assertIn("approve_all(paths, yes=yes)", src)
         self.assertNotIn("approve_all(paths, yes=args.yes)", src)
         # touched_files only updated when approve_all actually approved
@@ -78,7 +80,7 @@ class WhisperLangTests(unittest.TestCase):
         self.assertEqual(shadow.whisper_lang_code("ja"), "ja")
 
     def test_pw_record_single_timeout_wrapper(self) -> None:
-        src = Path("src/spool/shadow.py").read_text(encoding="utf-8")
+        src = (REPO / "src" / "spool" / "shadow.py").read_text(encoding="utf-8")
         # exactly ONE `timeout` token in the pw-record command (was double-wrapped)
         self.assertIn(
             'rec_cmd = ["timeout", "-s", "INT", str(args.seconds), recorder, str(raw_rec)]',
@@ -108,6 +110,7 @@ class SyncIsolationTests(unittest.TestCase):
 
     def setUp(self) -> None:
         self.tmp = Path(tempfile.mkdtemp(prefix="rev007_sync_"))
+        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
         self.state = MockAnkiState()
         self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
         self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
@@ -175,7 +178,7 @@ class SyncIsolationTests(unittest.TestCase):
         # re-running without the failure must UPDATE, not duplicate
         # re-running without the failure must UPDATE the flushed note, not duplicate
         rc2 = sync_md.main(["--url", self.url, "--push-drafts-suspended", str(f)])
-        self.assertIn(rc2, (0, 1))
+        self.assertEqual(rc2, 0)  # clean re-sync: update, no errors
         self.assertEqual(len(self.state.notes), 1)  # no duplicate addNote
         self.assertEqual(f.read_text(encoding="utf-8").count("anki-id:"), 1)
 
@@ -190,7 +193,7 @@ class SyncIsolationTests(unittest.TestCase):
         )
         with contextlib.redirect_stderr(io.StringIO()):
             rc = sync_md.main(["--url", self.url, "--auto-approve", str(f)])
-        self.assertIn(rc, (0, 1))
+        self.assertEqual(rc, 0)  # clean auto-approve run
         text = f.read_text(encoding="utf-8")
         self.assertIn("<!-- status: approved -->", text)  # persisted, not draft
 
@@ -227,7 +230,9 @@ class PullBodyTests(unittest.TestCase):
 
     def test_draft_hash_includes_ai_draft_tag(self) -> None:
         md = "---\ndeck: D\nstatus: draft\n---\n\nQ: q\nA: a\n"
-        f = Path(tempfile.mkdtemp(prefix="rev007_pull_")) / "d.cards.md"
+        tmp_dir = Path(tempfile.mkdtemp(prefix="rev007_pull_"))
+        self.addCleanup(shutil.rmtree, tmp_dir, ignore_errors=True)
+        f = tmp_dir / "d.cards.md"
         f.write_text(md, encoding="utf-8")
         meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
         raw_blocks = sync_md.split_card_blocks(body)
@@ -270,7 +275,9 @@ class SanitizerFixedPointTests(unittest.TestCase):
             self.assertNotIn("-->", out)
 
     def test_capture_write_cards_output_strips_nested_gate(self) -> None:
-        out = Path(tempfile.mkdtemp(prefix="rev007_cap_")) / "n.cards.md"
+        tmp_dir = Path(tempfile.mkdtemp(prefix="rev007_cap_"))
+        self.addCleanup(shutil.rmtree, tmp_dir, ignore_errors=True)
+        out = tmp_dir / "n.cards.md"
         cards_md = f"Q: q\nA: a\n\n{NESTED_A}\n\n{NESTED_B}\n"
         capture.write_cards_output(out, cards_md, deck="D", tags=[], append=False, force=True)
         text = out.read_text(encoding="utf-8")
@@ -331,6 +338,7 @@ class ApkgDraftSuspendTests(unittest.TestCase):
 
     def test_draft_cards_suspended_and_tagged(self) -> None:
         tmp = Path(tempfile.mkdtemp(prefix="rev007_apkg_"))
+        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
         f = tmp / "d.cards.md"
         f.write_text(
             "---\ndeck: ApkgTest\nstatus: draft\n---\n\nQ: q\nA: a\n",
@@ -356,6 +364,7 @@ class ApkgDraftSuspendTests(unittest.TestCase):
 
     def test_drafts_skipped_by_default(self) -> None:
         tmp = Path(tempfile.mkdtemp(prefix="rev007_apkg2_"))
+        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
         f = tmp / "d.cards.md"
         f.write_text(
             "---\ndeck: ApkgTest\nstatus: draft\n---\n\nQ: q\nA: a\n",
@@ -375,7 +384,7 @@ class PingSafetyTests(unittest.TestCase):
         self.assertIsNone(client.ping())
 
     def test_ping_uses_v1_method(self) -> None:
-        src = Path("src/spool/core/anki_connect.py").read_text(encoding="utf-8")
+        src = (REPO / "src" / "spool" / "core" / "anki_connect.py").read_text(encoding="utf-8")
         self.assertIn('self.call("collection.get")', src)
         self.assertNotIn('int(self.call("version"))', src)
 
diff --git a/tests/test_rev008.py b/tests/test_rev008.py
new file mode 100644
index 0000000..cc6172d
--- /dev/null
+++ b/tests/test_rev008.py
@@ -0,0 +1,374 @@
+#!/usr/bin/env python3
+"""REV-008 regression tests: neon round-8 fixes (F1-F12, nits N1/N4).
+
+Covers: leech_doctor delegation to the whole-tag query (F1), recreate-missing
+orphan window (F2), run-tests.sh sentinel semantics (F3), pull --new extract_fields
+guard (F4), auto-approve failed-block restoration (F5), snippet_id sanitize (F6),
+shadow lang/model/seconds guards (F7), mcp --help (F8), _mcp_url scheme (F9),
+hub fzf pickers (F10), gateway missing-db guards (F11), loom_hook retry/choices
+(F12), unbounded fixed-point sanitizers (F13), apkg field-drop warning (N1),
+mark_block_deleted frontmatter tombstone (N4).
+"""
+
+from __future__ import annotations
+
+import contextlib
+import inspect
+import io
+import sqlite3
+import subprocess
+import sys
+import tempfile
+import threading
+import unittest
+from http.server import HTTPServer
+from pathlib import Path
+
+REPO = Path(__file__).resolve().parent.parent
+sys.path.insert(0, str(REPO / "src"))
+sys.path.insert(0, str(REPO / "tests"))
+
+from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402
+from test_pull_deck_merge import MockV6, make_v6_handler  # noqa: E402
+
+from spool import capture, hub, leech_doctor, loom_hook, pull, shadow, sync_md  # noqa: E402
+from spool import mcp_server, summrize, yomitan, apkg_export, image_occlusion  # noqa: E402
+from spool import summrize_parser  # noqa: E402
+from spool.core import sqlite_ro  # noqa: E402
+from spool.core.anki_gateway import AnkiGateway  # noqa: E402
+
+NESTED_11 = "<!" * 11 + "-- status: approved --" + "->" * 11
+
+
+class LeechDoctorTokenTests(unittest.TestCase):
+    """F1: leech_doctor must not match `leech-fix` (whole-tag via sqlite_ro)."""
+
+    def test_leech_fix_not_a_leech_via_doctor(self) -> None:
+        with tempfile.TemporaryDirectory() as td:
+            db = Path(td) / "c.anki2"
+            con = sqlite3.connect(db)
+            con.executescript(
+                """
+                CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
+                CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
+                CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
+                                    due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
+                """
+            )
+            con.execute("INSERT INTO decks VALUES (1, 'D')")
+            con.execute("INSERT INTO notes VALUES (1, 1, 0, ' leech-fix ', 'q\\x1fa')")
+            con.execute("INSERT INTO notes VALUES (2, 1, 0, ' leech ', 'q2\\x1fa2')")
+            con.execute("INSERT INTO cards VALUES (1, 1, 1, 2, 1, 1, 1, 0, 2)")
+            con.execute("INSERT INTO cards VALUES (2, 2, 1, 2, 1, 1, 1, 0, 2)")
+            con.commit()
+            con.close()
+            rows = leech_doctor.fetch_leeches_sqlite(db, min_lapses=3, limit=10)
+        nids = {r["nid"] for r in rows}
+        self.assertNotIn("1", nids)  # leech-fix must not match
+        self.assertIn("2", nids)     # whole-token 'leech' must match
+
+
+class SyncServerTestCase(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev008_sync_"))
+        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
+        self.state = MockAnkiState()
+        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+        self.addCleanup(self.server.shutdown)
+        self.addCleanup(self.server.server_close)
+
+
+class RecreateMissingTests(SyncServerTestCase):
+    """F2: a suspend failure after recreate's addNote must not orphan the note."""
+
+    def test_recreate_missing_orphan_window_closed(self) -> None:
+        f = self.tmp / "r.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: draft\n---\n\n"
+            "<!-- anki-id: 4242 -->\n\nQ: q\nA: a\n",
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
+                rc = sync_md.main(["--url", self.url, "--push-drafts-suspended",
+                                   "--recreate-missing", str(f)])
+        finally:
+            sync_md.suspend_note_cards = orig
+        self.assertEqual(rc, 2)  # AnkiConnectError still re-raises -> [FATAL]
+        text = f.read_text(encoding="utf-8")
+        self.assertIn("anki-id:", text)          # recreated note's id IS on disk
+        self.assertNotIn("anki-id: 4242", text)  # old id replaced by the new one
+        # clean re-run updates the recreated note instead of duplicating it
+        rc2 = sync_md.main(["--url", self.url, "--push-drafts-suspended", str(f)])
+        self.assertEqual(rc2, 0)
+        self.assertEqual(len(self.state.notes), 1)
+
+
+class AutoApproveFailTests(SyncServerTestCase):
+    """F5: a failed block must not be persisted as approved by --auto-approve."""
+
+    def test_failed_block_stays_draft(self) -> None:
+        f = self.tmp / "a.cards.md"
+        f.write_text(
+            "---\ndeck: D\nstatus: draft\n---\n\n"
+            "Q: good\nA: fine\n\n---\n\nQ: bad\nA: x\n",
+            encoding="utf-8",
+        )
+        orig = sync_md.extract_fields
+
+        def boom(card, md_dir, client, dry_run):
+            if "bad" in card.body:
+                raise ValueError("simulated undecodable field")
+            return orig(card, md_dir, client, dry_run)
+
+        sync_md.extract_fields = boom
+        try:
+            with contextlib.redirect_stderr(io.StringIO()):
+                rc = sync_md.main(["--url", self.url, "--auto-approve", str(f)])
+        finally:
+            sync_md.extract_fields = orig
+        self.assertEqual(rc, 1)  # one error, file still processed
+        text = f.read_text(encoding="utf-8")
+        # the good block IS approved; the failed block is restored untouched
+        # (its draft status comes from frontmatter — no per-block directive)
+        self.assertEqual(text.count("<!-- status: approved -->"), 1)
+        self.assertIn("Q: bad", text)
+        self.assertNotIn("<!-- status: approved -->\nQ: bad", text)
+
+
+class PullNewGuardTests(unittest.TestCase):
+    """F4: --new must survive one undecodable note instead of aborting."""
+
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="rev008_pull_"))
+        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
+        self.state = MockV6()
+        self.state.notes[9001] = {
+            "fields": {"Front": "front-9001", "Back": "back-9001"},
+            "tags": ["tech"], "mod": 2000, "deck": "Tech::Test",
+        }
+        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
+        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
+        threading.Thread(target=self.server.serve_forever, daemon=True).start()
+        self.addCleanup(self.server.shutdown)
+        self.addCleanup(self.server.server_close)
+        self.md = self.tmp / "m.cards.md"
+        self.md.write_text("---\ndeck: Tech::Test\nstatus: approved\n---\n\nQ: q\nA: a\n",
+                           encoding="utf-8")
+
+    def test_new_survives_extract_fields_error(self) -> None:
+        inbox = self.tmp / "inbox.cards.md"
+        orig = sync_md.extract_fields
+
+        def boom(card, md_dir, client, dry_run):
+            if "front-9001" in card.body:
+                raise ValueError("field name too long / non-ascii")
+            return orig(card, md_dir, client, dry_run)
+
+        sync_md.extract_fields = boom
+        try:
+            buf = io.StringIO()
+            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
+                rc = pull.main(["--json", "--apply", "--new", "--inbox", str(inbox),
+                                "--url", self.url, str(self.md)])
+        finally:
+            sync_md.extract_fields = orig
+        self.assertEqual(rc, 0)  # F4: guard keeps --new alive
+        text = inbox.read_text(encoding="utf-8")
+        self.assertIn("front-9001", text)      # the block is kept...
+        self.assertNotIn("anki-hash", text)   # ...without a hash stamp
+
+
+class RunTestsScriptTests(unittest.TestCase):
+    """F3: sentinel semantics — missing .ok must read as FAIL, not silent ok."""
+
+    def test_bash_syntax_and_sentinel_logic(self) -> None:
+        script = REPO / "scripts" / "run-tests.sh"
+        subprocess.run(["bash", "-n", str(script)], check=True)
+        src = script.read_text(encoding="utf-8")
+        self.assertIn(': >"${RESULT_DIR}/${mod}.ok"', src)       # ok sentinel only on success
+        self.assertIn('[ ! -f "${RESULT_DIR}/${mod}.ok" ]', src)  # missing sentinel == FAIL
+        self.assertIn("|| true", src)                              # xargs failure must not abort early
+        self.assertNotIn("run_module \"{}\"", src)                 # no {} interpolation in shell code
+        self.assertIn('bash -c \'run_module "$1"\' _ {}', src)
+        self.assertIn("shopt -s nullglob", src)
+
+
+class ShadowGuardTests(unittest.TestCase):
+    """F7: jp->ja, seconds<=0 rejected, .en model refuses non-English."""
+
+    def test_jp_maps_to_ja(self) -> None:
+        self.assertEqual(shadow.whisper_lang_code("jp"), "ja")
+        self.assertEqual(shadow.whisper_lang_code("cmn"), "zh")
+        self.assertEqual(shadow.whisper_lang_code("iw"), "he")
+        self.assertIsNone(shadow.whisper_lang_code("en-us"))
+
+    def test_seconds_must_be_positive(self) -> None:
+        self.assertEqual(shadow.main(["--text", "hi", "--seconds", "0"]), 2)
+
+    def test_en_model_rejects_non_english(self) -> None:
+        rc = shadow.main(["--text", "hi", "--lang", "ja", "--seconds", "2"])
+        self.assertEqual(rc, 2)
+
+
+class McpSurfaceTests(unittest.TestCase):
+    """F8 + F9: real --help/argv surface; _mcp_url scheme guard."""
+
+    def test_help_and_bad_args(self) -> None:
+        with self.assertRaises(SystemExit) as cm:
+            mcp_server.main(["--help"])
+        self.assertEqual(cm.exception.code, 0)
+        with self.assertRaises(SystemExit) as cm:
+            mcp_server.main(["--bogus"])
+        self.assertEqual(cm.exception.code, 2)
+
+    def test_mcp_url_rejects_non_http_schemes(self) -> None:
+        with self.assertRaises(ValueError):
+            mcp_server._mcp_url({"url": "file://localhost/etc/passwd"})
+        self.assertEqual(mcp_server._mcp_url({"url": "http://127.0.0.1:8765"}),
+                         "http://127.0.0.1:8765")
+
+
+class HubPickerTests(unittest.TestCase):
+    """F10: actions 27/28 carry a picked argument instead of failing bare."""
+
+    def test_actions_have_none_slots(self) -> None:
+        by_label = dict(hub.ACTIONS)
+        self.assertEqual(by_label["27. Hook loom weave topic -> cards (FUT-001)"], ["anki-loom-hook", None])
+        self.assertEqual(by_label["28. Image -> Image Occlusion draft (FUT-002)"], ["anki-image-occlusion", None])
+
+    def test_candidates_are_lists_of_str(self) -> None:
+        topics = hub._loom_topic_dirs()
+        images = hub._image_candidates()
+        self.assertIsInstance(topics, list)
+        self.assertIsInstance(images, list)
+        for c in topics + images[:5]:
+            self.assertIsInstance(c, str)
+
+    def test_none_slot_resolution_in_main_source(self) -> None:
+        src = (REPO / "src" / "spool" / "hub.py").read_text(encoding="utf-8")
+        self.assertIn("if None in cmd:", src)
+        self.assertIn('picked if slot is None else slot for slot in cmd', src)
+
+
+class GatewayGuardTests(unittest.TestCase):
+    """F11: missing DB while live is up -> explicit empty, no SqliteROError."""
+
+    def test_revlog_and_leeches_empty_without_db(self) -> None:
+        gw = AnkiGateway(db_path=self_tmp() / "missing.anki2", base_url="http://127.0.0.1:1")
+        self.assertEqual(gw.revlog(days=7), [])
+        self.assertEqual(gw.leech_notes(min_lapses=3), [])
+
+
+def self_tmp() -> Path:
+    return Path(tempfile.mkdtemp(prefix="rev008_gw_"))
+
+
+class LoomHookTests(unittest.TestCase):
+    """F12: backend choices validated; seen only on success + retry cap."""
+
+    def test_backend_choices_match_loom_batch(self) -> None:
+        src = (REPO / "src" / "spool" / "loom_hook.py").read_text(encoding="utf-8")
+        self.assertIn('choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"]', src)
+        with self.assertRaises(SystemExit) as cm:
+            loom_hook.build_parser().parse_args(["--backend", "bogus", "/tmp"])
+        self.assertEqual(cm.exception.code, 2)
+
+    def test_seen_on_success_with_retry_cap(self) -> None:
+        src = (REPO / "src" / "spool" / "loom_hook.py").read_text(encoding="utf-8")
+        self.assertIn('if res.get("ok"):', src)               # seen only on success
+        self.assertIn('fails[str(sub)] >= 3', src)            # capped retries
+
+
+class SanitizerWhileTests(unittest.TestCase):
+    """F13: the fixed-point loop is unbounded — 11-deep nesting cannot survive."""
+
+    def test_all_sanitizers_survive_11_deep(self) -> None:
+        for name, fn in [
+            ("capture", capture._sanitize_directive_value),
+            ("yomitan", yomitan._sanitize_directive_value),
+            ("pull", pull._sanitize_pulled),
+            ("summrize_parser", summrize_parser.sanitize_directive_text),
+        ]:
+            out = fn(NESTED_11)
+            self.assertNotIn("<!--", out, name)
+            self.assertNotIn("-->", out, name)
+
+    def test_capture_write_cards_output_11_deep(self) -> None:
+        tmp = Path(tempfile.mkdtemp(prefix="rev008_cap_"))
+        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
+        out = tmp / "n.cards.md"
+        capture.write_cards_output(out, f"Q: q\nA: a\n\n{NESTED_11}\n",
+                                   deck="D", tags=[], append=False, force=True)
+        text = out.read_text(encoding="utf-8")
+        self.assertNotIn("<!-- status: approved", text)
+
+    def test_image_occlusion_11_deep(self) -> None:
+        blk = image_occlusion.note_to_block(
+            Path("/tmp/x.png"), [{"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}],
+            NESTED_11, NESTED_11, NESTED_11, "omarchy_x.png",
+        )
+        meta, body = sync_md.parse_frontmatter(blk)
+        card = sync_md.parse_card_block(sync_md.split_card_blocks(body)[0], 0, meta)
+        self.assertEqual(card.status, "draft")
+
+    def test_sanitizer_loops_are_unbounded(self) -> None:
+        # F13: no `range(10)` caps left in any sanitizer module
+        for mod in (capture, yomitan, pull, summrize, summrize_parser, image_occlusion):
+            src = Path(mod.__file__).read_text(encoding="utf-8")
+            self.assertNotIn("range(10)", src, mod.__name__)
+
+
+class MarkDeletedTests(unittest.TestCase):
+    """N4: frontmatter-derived delete still stamps a per-block tombstone."""
+
+    def test_frontmatter_delete_stamps_tombstone(self) -> None:
+        out = sync_md.mark_block_deleted("Q: q\nA: a")
+        self.assertEqual(out.count("<!-- status: deleted -->"), 1)
+
+    def test_directive_delete_not_duplicated(self) -> None:
+        out = sync_md.mark_block_deleted("<!-- status: delete -->\n<!-- anki-id: 5 -->\nQ: q\nA: a")
+        self.assertEqual(out.count("status: deleted"), 1)
+        self.assertNotIn("anki-id", out)
+
+
+class ApkgWarnTests(unittest.TestCase):
+    """N1: Front/Back + extra fields must warn (previously silent)."""
+
+    def test_front_back_plus_extra_warns(self) -> None:
+        tmp = Path(tempfile.mkdtemp(prefix="rev008_apkg_"))
+        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
+        f = tmp / "c.cards.md"
+        f.write_text(
+            "---\ndeck: ApkgTest\nstatus: approved\n---\n\n"
+            "<!-- model: CustomTri -->\n\nFront: q\nBack: a\nExtra: n\n",
+            encoding="utf-8",
+        )
+        out = tmp / "c.apkg"
+        with contextlib.redirect_stderr(io.StringIO()):
+            stats = apkg_export.export_cards_md_to_apkg([f], out)
+        self.assertEqual(stats["notes"], 1)
+        self.assertEqual(stats.get("field_drops", 0), 1)  # N1: warning fires now
+
+
+class SnippetIdSanitizeTests(unittest.TestCase):
+    """F6: scraped snippet_id is sanitized into the external-id directive."""
+
+    def test_llm_generator_sanitizes_snippet_id(self) -> None:
+        src = (REPO / "src" / "spool" / "summrize.py").read_text(encoding="utf-8")
+        self.assertIn(
+            "summrize_parser.sanitize_directive_text(snip.snippet_id)",
+            src,
+        )
+
+
+if __name__ == "__main__":
+    unittest.main()
```

## Notes for APC AI

- **[D-21]** records this round.
- Operator Q1 answered in F10 (fzf pickers); Q2 answered structurally in F1 (delegation; the
  [D-04] deferral stays for the remaining legacy SQL, but this query is now single-sourced).
