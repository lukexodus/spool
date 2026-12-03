# Task Report: DASH-006 — Close Section 1 Residuals in Spool Web Dashboard & Curses TUI

**Date:** 2026-12-03  
**Agent:** gemini  
**Task ID:** DASH-006  
**Status:** done  
**Commit:** `ecbab95` (`feat(DASH-006): close Section 1 residuals in Spool web dashboard and curses TUI`)  
**Patch File:** `patch/DASH-006-gemini-dashboard-and-tui-polish.patch`

---

## 1. Executive Summary

Closed the remaining Section 1 UI/UX residuals across Spool's zero-dependency Web Dashboard (`src/spool/web/{index.html,styles.css,app.js}`) and stdlib curses TUI (`src/spool/tui.py`) while preserving `dependencies = []`, zero remote URLs, and read-only telemetry semantics (`[D-30]`).

All checks pass cleanly after the final edit: `scripts/audit_hygiene.py` reported `0` violations, `bash scripts/run-tests.sh` passed all `20/20` modules (`31/31` in `test_dashboard.py`), and `python3 -m unittest discover -s tests -q` passed all `235` tests.

---

## 2. Implementation Details

### 2.1 Changes Made
- `src/spool/web/index.html` & `src/spool/web/styles.css`: Added desktop `.keycap` `1–7` hints, `.help-btn` (`?`) button + native `<dialog id="help-dlg">` keyboard shortcut cheatsheet, explicit `:focus-visible` outline styles, SVG-ready icon buttons (`.icon-btn svg`), Overview executive quick-nav layout, and Forecast chart wrap styling.
- `src/spool/web/app.js`: Wired `/assets/icons/tools.svg` (`toolGlyph`, `t-refresh`, `t-sync`, tier icons `t-hub`/`t-globe`/`t-code`/`t-book`, action icons `t-wrench`/`t-triage`), inline `THEME_SVGS` (eliminating Unicode `↻`/`◐`/`●`/`○` from web chrome), `aria-current="page"` on active nav items, Overview compact cards with `[data-nav]` quick links, `"Upcoming 7-day load"` Forecast heading + steady-state `+1d..+6d` sparkline when overdue backlog is present, `"Untiered"` Decks label + `#deck-sort`, and 25-row Lint pagination (`#lint-prev`/`#lint-next`, `LINT_PAGE_SIZE = 25`).
- `src/spool/tui.py`: Expanded deck tier column from `{tier:<9}` to `{tier:<10}` (`'TIER':<10}`, adjusting `deck_w` by `-1`) so `"Scriptures"` never misaligns the right panel border, and replaced fixed slice widths in `render_leech_rows`, `render_draft_rows`, `render_doctor_rows`, and `render_lint_rows` with width-adaptive bounds.
- `tests/test_dashboard.py`: Added `test_dash006_web_polish_and_tui_dynamic_widths` asserting zero legacy Unicode glyphs in web assets, SVG & ARIA hooks, pagination/sort controls, and aligned `Scriptures` + wide (`width=140`) TUI row widths without fixed truncation.

### 2.2 Conformance to Specifications & Decisions
- Preserves `[D-03]`/`[D-04]` stdlib-only invariant, `[D-28]` warm amber palette (`#e0a458`/`#b45309`), Constitution §1 read-only surfaces, and `[D-30]`.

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
- `bash scripts/run-tests.sh`: `modules: 20  workers: 8  wall: 18.7s  RESULT: all 20 modules OK` (`test_dashboard` ok).
- `python3 -m unittest discover -s tests -q`: `Ran 235 tests in 58.022s  OK`.

---

## 4. Decisions Recorded
- **`[D-30]`**: Close Section 1 dashboard & curses TUI residuals (`DASH-006`).

---

## 5. Unified Git Diff

Excerpt from `patch/DASH-006-gemini-dashboard-and-tui-polish.patch` (`555` lines total across 5 files):

```diff
diff --git a/src/spool/tui.py b/src/spool/tui.py
index c406d1a..dd0e894 100755
--- a/src/spool/tui.py
+++ b/src/spool/tui.py
@@ -159,22 +159,22 @@ def render_overview(d: Dict[str, Any], width: int) -> List[str]:
 def _deck_body(rows: List[Dict[str, Any]], width: int) -> List[str]:
     """Width-adaptive deck table: full → drop AGAIN → drop TGT/AGAIN."""
     if width >= 66:
-        deck_w = max(20, min(40, width - 50))
-        out = [f"{'DECK':<{deck_w}} {'TIER':<9} {'TGT':>6} {'RET':>6} {'AGAIN':>6}  BAR"]
+        deck_w = max(20, min(40, width - 51))
+        out = [f"{'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'RET':>6} {'AGAIN':>6}  BAR"]
```
