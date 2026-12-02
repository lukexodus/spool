# Task Report: DASH-005 — Web Dashboard, Brand Spacing & Curses TUI Refinement

**Date:** 2026-12-03  
**Agent:** gemini  
**Task ID:** DASH-005  
**Status:** done  
**Commit:** `74f3284` (`feat(DASH-002): refine spool web dashboard, logo spacing & curses TUI ergonomics`)  
**Patch File:** `patch/DASH-005-gemini-dashboard-and-tui-refinement.patch`

---

## 1. Executive Summary

Refined both Spool read-only interfaces (`spool-dashboard` web UI and `spool-tui` curses UI) to eliminate data truncation, layout/color glitches, and logo kerning tightness while keeping `spool` 100% stdlib-only (`dependencies = []`, zero remote URLs, amber `#e0a458`/`#b45309` palette distinct from Loom `#e2552d`). Widened `logo-{dark,light}.svg` mark-to-wordmark spacing, removed the 30-row cap on `deck_retention`, added errors-first Lint sorting (`top[:200]`) + `rule_counts`, balanced Web KPIs to 6 cards, added `--bad-soft`/`--ok-soft` to explicit dark/light themes, added `fmtMinutes` + overdue backlog framing, rendered unformatted Note IDs with Copy buttons, added focus-preserving Decks/Lint filters, wired all 8 `assets/icons/*-{dark,light}.svg` illustrations, fixed `"LAW 5 · LEECH REPAIR"` in TUI, replaced line-level TUI coloring with per-span token styling (fixing `FAIL=0` red highlights and dimmed `'│'` rows), pinned the 3-line header and 2-line footer, and added `/` / `e` / `t` / `Enter` detail overlay interactions.

---

## 2. Implementation Details

### 2.1 Changes Made
- `src/spool/web/assets/brand/logo-{dark,light}.svg`: Adjusted `viewBox="0 0 120 32"` -> `viewBox="0 0 124.4 32"` and translated the wordmark path by `translate(4.4 0)`.
- `src/spool/dash_data.py`: Returned all `deck_retention` rows in `_sec_stats`, sorted Lint issues errors-first before capping at 200, and added `rule_counts` in `_sec_lint` / `section_fallback`.
- `src/spool/web/styles.css` & `src/spool/web/app.js`: Added explicit `--bad-soft`/`--ok-soft` dark+light tokens, mobile `#topbar` wrapping, 6-card `.kpis` grid, `fmtMinutes` & backlog label (`today (incl. backlog)`), unformatted monospace Note ID + Copy button, Decks/Lint filters with poll focus/caret restoration, and theme-toggled `.ill-dark`/`.ill-light` SVGs for `empty-drafts`, `empty-leeches`, `error`, and `offline`.
- `src/spool/tui.py`: Fixed `"LAW 5 · LEECH REPAIR"`, added `style_line_spans` per-span coloring, `layout_frame` pinning 3 header + 2 footer lines, narrow `width=70` clamping, `TuiState`, `apply_view_filters`, `cycle_tier`, `detail_candidates`, `build_detail_overlay`, and interactive key handling (`/`, `e`, `t`, `Enter`, `Esc`).
- `tests/test_dashboard.py`: Added tests covering logo SVGs, soft tokens, web formatters/filters/icons, unbounded decks + error-first lint sorting, TUI typo fix, per-span `FAIL=0` non-red styling, pinned layout frames, and filters/overlays at `width=70`.

### 2.2 Conformance to Specifications & Decisions
- Preserves `[D-04]` stdlib-only packaging, `[D-27]` cached non-blocking TUI rendering (`render_header` 3 lines, no `\x1b` escapes), and adds `[D-28]`.

---

## 3. Verification & Test Evidence

### 3.1 Test Execution
```bash
PYTHONPATH=src python3 -m unittest tests/test_dashboard.py -v && ./scripts/run-tests.sh
```
**Results:**
- `tests/test_dashboard.py`: 30/30 OK.
- `./scripts/run-tests.sh`: `modules: 19  workers: 8  wall: 9.4s  RESULT: all 19 modules OK`.

### 3.2 Edge Cases & Negative Testing
- Verified `style_line_spans("│ ✓ PASS=10  ⚠ WARN=0  ✗ FAIL=0   │")` produces zero `STYLE_BAD_BOLD` spans and keeps normal inner text `STYLE_NORMAL` rather than `STYLE_DIM`.
- Verified `layout_frame` pins 3 header + 2 footer lines across arbitrary scroll offsets at `width=70`.

---

## 4. Decisions Recorded
- **`[D-28]`**: Spool web dashboard & curses TUI ergonomics refinement while maintaining stdlib-only read-only TUI architecture.

---

## 5. Unified Git Diff

Excerpt from `patch/DASH-005-gemini-dashboard-and-tui-refinement.patch` (full 7-file patch saved alongside):

```diff
diff --git a/src/spool/dash_data.py b/src/spool/dash_data.py
index 64e0768..b3c12f3 100755
--- a/src/spool/dash_data.py
+++ b/src/spool/dash_data.py
@@ -104,7 +104,7 @@ def _sec_stats(gateway: AnkiGateway, paths: Paths, days: int, source: str,
     return {
         "total_cards": rep.total_cards, "due_now": rep.due_now, "new_now": rep.new_now,
         "avg_review_ms": round(rep.avg_review_ms, 1),
-        "deck_retention": [d.to_dict() for d in rep.deck_retention[:30]],
+        "deck_retention": [d.to_dict() for d in rep.deck_retention],
         "deck_retention_total": len(rep.deck_retention),
         "forecast": [f.to_dict() for f in rep.forecast],
     }
@@ -121,9 +121,13 @@ def _sec_doctor(gateway: AnkiGateway, paths: Paths, days: int, source: str,
 def _sec_lint(gateway: AnkiGateway, paths: Paths, days: int, source: str,
               scan: Any = None) -> Any:
     lr = lint.lint_paths(paths.scan_roots_str, scan=scan)
-    return {"counts": lr.counts(), "files": lr.files_scanned,
+    rule_counts: Dict[str, int] = {}
+    for issue in lr.issues:
+        rule_counts[issue.rule] = rule_counts.get(issue.rule, 0) + 1
+    ordered = sorted(lr.issues, key=lambda i: 0 if str(i.severity).lower() == "error" else 1)
+    return {"counts": lr.counts(), "rule_counts": rule_counts, "files": lr.files_scanned,
             "cards": lr.cards_scanned,
-            "top": [i.to_dict() for i in lr.issues[:15]]}
+            "top": [i.to_dict() for i in ordered[:200]]}
```

---

## 6. Flagged for APC / Operator Attention
- [ ] Optional: follow up with dedicated `DASH-005` headless browser screenshot check if Spool later adds a dev-only Playwright dev-dependency.
