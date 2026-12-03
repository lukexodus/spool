# Task Report: SPOOL-UX-001 — Forecast Backlog Burn-Down Simulator, Copy-CLI (`--note`/`--file`) & `obsidian://open` Bridges

**Date:** 2026-12-03  
**Agent:** gemini  
**Task ID:** SPOOL-UX-001  
**Status:** done  
**Commit:** `0b811e5` (`feat(SPOOL-UX-001): add Forecast Backlog Burn-Down Simulator, Copy-CLI (--note/--file), and obsidian://open bridges`)  
**Patch File:** `patch/SPOOL-UX-001-gemini-burndown-simulator-and-action-bridges.patch`

---

## 1. Executive Summary

Implemented `SPOOL-UX-001` in `/home/lukexodus/projects/spool` (`[D-32]`) while keeping Spool 100% stdlib-only (`[D-04]`), zero remote URLs, amber palette (`#e0a458`/`#b45309`, zero `#e2552d`), and read-only HTTP endpoints (`GET` only):
- **CLI Flag Parity (`src/spool/leech_doctor.py`, `src/spool/lint.py`)**: Added `--note <nid>` to `spool-leech-doctor` (with `fetch_note_by_id_ankiconnect` & `fetch_note_by_id_sqlite`, recovering resolved field names and strictly preserving `status="draft"` + `allowed_replaces_nids` §1 isolation) and repeatable `--file <path>` to `spool-lint` so copied dashboard CLI commands work out-of-the-box.
- **Forecast Backlog Burn-Down Simulator (`src/spool/web/{app.js,styles.css}`)**: Added pure client-side `simulateBurndown(...)` with Daily review cap, Daily new cards, and Pace (s/card) sliders, quick budget presets (`15m Steady`, `30m Focused`, `60m Sprint`), clearance KPIs, and an inline SVG burn-down chart updating without losing slider focus or resetting across 10s polls.
- **Read-Only Copy-CLI & `obsidian://open` Action Bridges**: Added POSIX-safe `shellQuote` and vault-aware `obsidianHref` (`obsidian://open?vault=...&file=...`), wired `Copy CLI` (`spool-leech-doctor --note <id>`, `spool-triage <file>`, `spool-lint --file <file>`) and `Obsidian` deep links across the Leeches, Drafts, and Lint views.

All verification gates pass cleanly after the final edit: `scripts/audit_hygiene.py` reported `0` violations, `bash scripts/run-tests.sh` passed all `22/22` modules (`test_spool_ux001` ok), and `python3 -m unittest discover -s tests -q` passed all `242` tests.

---

## 2. Implementation Details

### 2.1 Changes Made
- `src/spool/leech_doctor.py`: Added `--note`, `fetch_note_by_id_ankiconnect()`, and `fetch_note_by_id_sqlite()`.
- `src/spool/lint.py`: Added repeatable `--file` option merged ahead of `paths`.
- `src/spool/web/app.js` & `styles.css`: Added `shellQuote`, `obsidianHref`, `simulateBurndown`, `renderBurndownOutput`, `simBaseline`, Forecast Burn-Down Simulator card, fixed `.copy-btn` original-label restoration (`data-label`), added Copy-CLI & Obsidian action columns in Leeches/Drafts/Lint, and added responsive `.sim-*` / `.act-row` CSS rules.
- `tests/test_spool_ux001.py`: Offline tests for `leech_doctor --note` (`status: draft` + `replaces-nid` allowlist), `lint --file --json`, and web asset contract checks (zero `#e2552d`, zero remote URLs).

### 2.2 Conformance to Specifications & Decisions
- Preserves `[D-03]`/`[D-04]` stdlib-only runtime, read-only dashboard server (`[D-22]`), Constitution §1 draft gates, and `[D-32]`.

---

## 3. Verification & Test Evidence

```bash
python3 scripts/audit_hygiene.py
bash scripts/run-tests.sh
python3 -m unittest discover -s tests -q
```
**Results:**
- `python3 scripts/audit_hygiene.py`: `Spool hygiene audit OK (0 violations).`
- `bash scripts/run-tests.sh`: `modules: 22  workers: 8  wall: 39.7s  RESULT: all 22 modules OK` (`test_spool_ux001` `4250ms ok`).
- `python3 -m unittest discover -s tests -q`: `Ran 242 tests in 71.347s  OK`.

---

## 4. Decisions Recorded
- **`[D-32]`**: Client-side Forecast Backlog Burn-Down Simulator & read-only Copy-CLI (`--note`/`--file`) / `obsidian://open` bridges (`SPOOL-UX-001`).

---

## 5. Unified Git Diff

Excerpt from `patch/SPOOL-UX-001-gemini-burndown-simulator-and-action-bridges.patch` (`521` lines across 5 files):

```diff
diff --git a/src/spool/leech_doctor.py b/src/spool/leech_doctor.py
index 47e2b52..15683ed 100755
--- a/src/spool/leech_doctor.py
+++ b/src/spool/leech_doctor.py
@@ -94,6 +94,74 @@ def fetch_leeches_sqlite(db_path: Path, min_lapses: int, limit: int) -> List[Dic
     return results
 
 
+def fetch_note_by_id_ankiconnect(url: str, note_id: int) -> List[Dict[str, str]]:
+    """Fetch one specific note via AnkiConnect `notesInfo` for `--note <id>`."""
+    client = anki_sync_md.AnkiConnectClient(url=url, timeout=1.5)
+    notes_info = client.invoke("notesInfo", notes=[note_id]) or []
```
