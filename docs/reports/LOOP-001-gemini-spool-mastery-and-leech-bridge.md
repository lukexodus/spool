# Task Report: LOOP-001 — Spool FSRS Mastery Export, `fields` Schema Recovery & Multilingual Leech Doctor

**Date:** 2026-12-03  
**Agent:** gemini  
**Task ID:** LOOP-001  
**Status:** done  
**Commit:** `7306ca6` (`feat(LOOP-001): expose FSRS mastery/lemmas export, fields schema recovery, and multilingual leech doctor`)  
**Patch File:** `patch/LOOP-001-gemini-spool-mastery-and-leech-bridge.patch`

---

## 1. Executive Summary

Implemented the Spool side of the closed-loop Spool <-> Loom mastery bridge (`[D-31]`) while keeping Spool 100% stdlib-only (`[D-04]`) and decoupled from Loom (`[D-03]`):
- Fixed `fetch_model_field_names(con)` in `src/spool/core/sqlite_ro.py` to query `fields(ntid, ord, name)` first (recovering real field names across all modern Anki 26+ protobuf-encoded `notetypes.config` rows) with legacy JSON fallback.
- Added `fetch_deck_fsrs_summary(con, days_since_crt)` and `fetch_deck_lemmas(con, deck_prefix, days_since_crt, limit=12)` in `sqlite_ro.py` plus thin `AnkiGateway` wrappers (`deck_fsrs_summary`, `deck_lemmas`).
- Added `build_mastery_export`, `render_mastery_human`, `--mastery`, `--lemmas-deck`, and `--lemma-limit` to `src/spool/stats.py`.
- Updated `src/spool/leech_doctor.py` to extract multilingual tokens (Hebrew, CJK, Kana, Latin 5+) and support opt-in `--visual` dual-coding diagnostic prompts (`LEARNING-CONSTITUTION Law 4 & Law 5`) while preserving Constitution §1 draft sanitization (`status="draft"`, `allowed_replaces_nids`).

---

## 2. Implementation Details

### 2.1 Changes Made
- `src/spool/core/sqlite_ro.py`: Added `_strip_card_html`, `_parse_fsrs_data`, `_table_columns`, updated `fetch_model_field_names`, and added `fetch_deck_fsrs_summary` & `fetch_deck_lemmas`.
- `src/spool/core/anki_gateway.py`: Exposed `deck_fsrs_summary()` and `deck_lemmas()` on `AnkiGateway`.
- `src/spool/stats.py`: Added `build_mastery_export()`, `render_mastery_human()`, and `--mastery` / `--lemmas-deck` / `--lemma-limit` CLI flags.
- `src/spool/leech_doctor.py`: Added `_MULTILINGUAL_TOKEN_RE` (Hebrew `\u0590-\u05FF`, CJK `\u4E00-\u9FFF`, Kana `\u3040-\u30FF`, Latin 5+) and opt-in `--visual` Law 4/5 cue flag on `build_prompt` while explicitly passing `status="draft"` to `write_cards_output`.
- `tests/test_loop001.py`: Offline `unittest` suite testing protobuf BLOB + `fields` schema recovery, FSRS `cards.data` mastery summary (`leech` vs `leech-fix` whole-tag exclusion), preferred `Word`/`Front` lemma extraction & weak-first ranking, and multilingual leech keyword + `--visual` prompt gating.

### 2.2 Conformance to Specifications & Decisions
- Preserves `[D-03]` decoupling (no Loom imports), `[D-04]` stdlib-only runtime, Constitution §1 draft gate, and `[D-31]`.

---

## 3. Verification & Test Evidence

### 3.1 Test Execution
```bash
python3 scripts/audit_hygiene.py
bash scripts/run-tests.sh
python3 -m unittest discover -s tests -q
```
**Results:**
- `python3 scripts/audit_hygiene.py`: `Spool hygiene audit OK (0 violations).`
- `bash scripts/run-tests.sh`: `modules: 21  workers: 8  wall: 25.5s  RESULT: all 21 modules OK` (`test_loop001` `1682ms ok`).
- `python3 -m unittest discover -s tests -q`: `Ran 239 tests in 65.267s  OK`.

---

## 4. Decisions Recorded
- **`[D-31]`**: Spool FSRS mastery export, `fields` schema recovery, and multilingual Law 5 leech doctor (`LOOP-001`).

---

## 5. Unified Git Diff

Excerpt from `patch/LOOP-001-gemini-spool-mastery-and-leech-bridge.patch` (`764` lines total across 5 files):

```diff
diff --git a/src/spool/core/anki_gateway.py b/src/spool/core/anki_gateway.py
index 7bad5c8..6b781e3 100755
--- a/src/spool/core/anki_gateway.py
+++ b/src/spool/core/anki_gateway.py
@@ -231,6 +231,32 @@ class AnkiGateway:
         finally:
             con.close()
 
+    def deck_fsrs_summary(self, leech_lapses: int = 3) -> List[dict]:
+        """Per-deck FSRS memory stability/difficulty + leech summary (SQLite-RO)."""
+        if not self.db_path.is_file():
+            return []
+        con = self.connect()
+        try:
+            info = sqlite_ro.fetch_col_info(con)
+            return sqlite_ro.fetch_deck_fsrs_summary(
+                con, info.days_since_crt, leech_lapses=leech_lapses
+            )
+        finally:
+            con.close()
```
