# FUT-017 — Loom-grade visual `spool-tui` (rich curses, zero-dep)

- **Task:** FUT-017 (operator request, 2026-11-30) · **Agent:** vibe
- **Branch/worktree:** `task/FUT-017` @ `../spool-FUT-017` (from master `a96f7f1`)
- **Status:** `done` — `docs/tasks/status.md` row FUT-017; decision **[D-21]**; patch `patch/FUT-017-vibe-visual-tui.patch`

## Executive Summary

`spool-tui` was rebuilt to look like loom's Textual TUI **without adding Textual** — the operator
explicitly chose "rich curses (zero-dep)" over adopting a dependency, preserving the core
`dependencies = []` constraint and the symlink deployment (system python3, PEP 668). The
rewrite (~350 lines changed in `src/spool/tui.py`) keeps the same `dash_data` payload and all
existing API/test contracts, and adds: a loom-style top bar (◈ mark + view tabs with the
active one highlighted, compact digit form on narrow terminals), unicode boxed panels with
accent titles, `█░` retention bars with ✓/⚠ tier markers, `▁▂▃▄▅▆▇█` forecast sparklines,
`✓/⚠/✗/·` status glyphs on doctor/lint rows, Law-5 / human-gate note panels, a footer keys
bar, and an xterm-256 amber theme (accent 214 / ok 114 / warn 221 / bad 203 / dim 245) with
16-color → monochrome fallback, applied by the curses shell only — rendered lines stay
plain text, so `--print` output (and tests) contain no ANSI escapes. **135/135 tests OK.**

## Implementation details

- **`src/spool/tui.py`** (rewritten around the same pure-renderer architecture):
  - helpers: `_bar` (█/░), `_sparkline` (▁▂▃▄▅▆▇█), `_panel` (box-drawing + accent title,
    width-clipped with correct chrome math), `_columns` (side-by-side zipping), `_tier_marker`
    (⚠ below target −2pp, ✓ on target).
  - `render_header` → top bar + tab bar (`[1 overview]  2 decks …`, digit-compact under width)
    + separator; `render_overview` → NOW panel + side-by-side RETENTION / FORECAST panels
    (stacked below 96 cols); `render_deck_rows` / `_deck_body` → three-tier width-adaptive
    table (full → drop AGAIN → drop TGT/AGAIN) so nothing overflows; forecast view adds two
    sparkline rows (load + est-minutes); leeches/drafts get Law-5 / human-gate note panels;
    doctor/lint rows carry glyphs.
  - curses shell: `_init_colors` (256 → 16 → mono fallbacks), `_line_style` prefix-based
    color routing (✗/! → bad, ⚠ → warn, ✓ → ok, box/tab/sparkline → dim/accent), bottom
    status row (`line X/Y · view`), same key bindings as before.
- **Contracts kept** (pinned by existing tests): `VIEWS`, `render_view(view, d, width)`,
  first-line `spool-tui`, `--print --screen`, "DUE 1" KPIs, "Law 5" / `spool-leech-doctor` /
  `spool-triage` constitution strings, `! name: error` degradation lines leading the body,
  injectable `paths`/`gateway_factory` for hermetic tests.
- **Tests:** +3 `TuiVisualTests` in `tests/test_dashboard.py` — panels/bars/sparklines/tab
  bar/footer present and ANSI-free across all 7 views; status glyphs + degradation-line
  ordering; narrow (70-col) overview stays within width. Suite: **135/135 OK** (132 + 3).
- **Docs:** USER-GUIDE §3 row + §4.5 TUI paragraph, README §9 `spool-tui` row,
  `status.md` FUT-017 row, `high-level-tasks.md` FUT-017 row, decision-log **[D-21]** (renumbered from D-20 at merge)
  (+ cleaned the stale "ID D-18" note under the merged D-19 entry).

## Verification & test evidence

- `python3 -m unittest discover -s tests` on `task/FUT-017`: **Ran 135 tests — OK**
  (full suite, including the pre-existing live-Anki-sensitive test, which passed this run).
- `python3 -m unittest tests.test_dashboard` → 16/16 OK (3 DashData + 10 asset/server + 3 new visual).
- Live smoke (real AnkiConnect): `spool tui --print --screen overview|decks|forecast|leeches|drafts|doctor|lint`
  all render boxed panels, bars, sparklines and glyphs; example overview frame in the diff below.
- Width checks: render at 40/60/70/90/110 columns — nothing overflows the requested width
  (new test pins the 70-col case).

## Git diff (verbatim `git diff` of the tracked changes)

```diff
diff --git i/README.md w/README.md
index 1658c18..98c4027 100644
--- i/README.md
+++ w/README.md
@@ -237,7 +237,7 @@ lists all commands). See [cli.py](file:///home/lukexodus/projects/spool/src/spoo
 | `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
 | `spool-due` | [due.py](file:///home/lukexodus/projects/spool/src/spool/due.py) | Core-based due count (`--json`); canonical replacement for the legacy `~/.local/bin/anki-due` bash script — deliberately **no** `anki-due` alias so the installer never clobbers the legacy file |
 | `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep loom-style): static frontend in [`src/spool/web/`](file:///home/lukexodus/projects/spool/src/spool/web/) (brand art in `web/assets/brand/`), JSON API `/api/data` — overview KPIs, per-deck retention vs tier targets, forecast, leeches, drafts, doctor, lint |
-| `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
+| `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI with loom-grade visuals (FUT-017): boxed panels, `█░` tier bars, `▁▂▃▄▅▆▇` sparklines, `✓/⚠/✗` glyphs, 256-color amber theme with graceful fallback (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
 
 ### Dashboards: web & terminal (live telemetry, read-only)
 
diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
index b06c693..5503aa6 100644
--- i/docs/decisions/decision-log.md
+++ w/docs/decisions/decision-log.md
@@ -182,4 +182,13 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Decision:** new `src/spool/cli.py` maps 25 command names (`tui`, `dashboard`, `stats`, `sync-md`, …) to the existing modules and calls their `main(rest)` — so `spool tui` is byte-identical in behavior to `spool-tui`/`anki-tui` (same argparse parsers, flags, exit codes; `spool <cmd> --help` passes through). Bare `spool` prints the command list (exit 0); unknown command exits 2 with help on stderr. No new dependencies (stdlib only — loom's Typer approach is unavailable under `dependencies = []`). Registered as `spool = "spool.cli:main"` in `pyproject.toml` `[project.scripts]` and as `"cli.py:spool"` in `scripts/install-bin.sh` (symlink-only; the REV-004 never-clobber guard applies). The module carries the `_SRC_ROOT` sys.path bootstrap so the `~/.local/bin/spool` symlink executes standalone (pinned by the existing `test_every_entrypoint_help_smoke` script-mode test). All existing `spool-*`/`anki-*` entrypoints are untouched — the umbrella is additive. Guards: `UmbrellaCliTests` in `tests/test_packaging.py` (entrypoint registered + installed + bundled, every `spool <cmd>` matches its `spool-<cmd>` script's module, help/unknown-command behavior, hermetic dispatch to `tui --print` with injected paths/gateway). `apc-bundle.sh` PROFILE_DEV lists `src/spool/cli.py`; README §9 documents it.
 - **Reasoning:** the operator wants one memorable entrypoint (`spool ...`) like loom's `loom weave run` UX, without forking behavior into two parsers — dispatching to the same `main()` guarantees the umbrella can never drift from the binaries. `hub` (fzf palette) and `mcp` (stdio) take no argv and are dispatched without args.
 - **Affects:** `src/spool/cli.py` (new), `pyproject.toml`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_packaging.py`, `README.md`, `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
-- **Note for APC:** ID D-18 was not APC-reserved; renumber at merge if needed.
+- **Note for APC:** originally recorded as D-18 on the task branch; renumbered to D-19 at merge because REV-006 (master) took D-18.
+
+---
+
+**[D-20]** `spool-tui` is rebuilt with loom-TUI-grade visuals — inside curses, still stdlib-only.
+- **Date / Session:** 2026-11-30 (task FUT-017, operator request)
+- **Decision:** the operator asked for `spool tui` to look like loom's Textual TUI; offered Textual (loom's stack) vs a rich-curses rebuild, the operator chose **rich curses** to preserve the zero-dependency core constraint and the symlink deployment. `src/spool/tui.py` was rewritten around the same `dash_data` payload with: loom-style top bar (◈ mark + view tabs, compact digit form under ~80 cols), unicode boxed panels (`┌─ TITLE ─┐`) with accent titles, `█░` retention bars with ✓/⚠ tier markers, `▁▂▃▄▅▆▇█` forecast sparklines, `✓/⚠/✗/·` status glyphs on doctor/lint rows, Law-5 / human-gate note panels, and a footer keys bar. The curses shell applies an xterm-256 amber theme (accent 214 / ok 114 / warn 221 / bad 203 / dim 245) with 16-color then monochrome fallbacks; color is shell-only — pure `render_*` lines stay plain text so `--print` output and tests are ANSI-free. Layout is width-adaptive: side-by-side overview panels ≥96 columns, stacked below, three-tier deck table (full → drop AGAIN → drop TGT/AGAIN) so nothing overflows the terminal width. All prior contracts kept: `VIEWS`, `render_view(view, d, width) -> list[str]`, first-line `spool-tui` header, `--print --screen`, the pinned constitution strings (Law 5, `spool-leech-doctor`, `spool-triage`), and `! name: error` degradation lines leading the body. Tests: +3 `TuiVisualTests` (panels/bars/sparklines/tabs/footer, status glyphs + degradation order, narrow-width no-overflow); 135/135 OK.
+- **Reasoning:** loom's visual language (box-drawing, bars, sparklines, accent headers, status glyphs) is terminal-art, not Textual magic — replicable in curses without breaking `dependencies = []`, the PEP-668-blocked deployment (symlinks to system python3), or the hermetic test suite.
+- **Affects:** `src/spool/tui.py`, `tests/test_dashboard.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`, `docs/tasks/high-level-tasks.md`.
+- **Note for APC:** ID D-20 was not APC-reserved; renumber at merge if needed.
diff --git i/docs/guide/USER-GUIDE.md w/docs/guide/USER-GUIDE.md
index 57429cf..e5c169b 100644
--- i/docs/guide/USER-GUIDE.md
+++ w/docs/guide/USER-GUIDE.md
@@ -90,7 +90,7 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
 | `spool-due` | due count on `spool.core` (`--json`); canonical successor of legacy `anki-due` (widget now prefers `spool-nudge`) | read-only |
 | `spool-dashboard` | web dashboard at `http://127.0.0.1:8090` — see [§4.5](#45-dashboards--web-spool-dashboard--terminal-spool-tui): 7 tabs, `/api/data` auto-refresh every 10 s, static UI from `src/spool/web/` | read-only |
-| `spool-tui` | same payload as a curses TUI (1–7 views, `Tab`, `r`, `q`; `--print --screen` headless) — [§4.5](#45-dashboards--web-spool-dashboard--terminal-spool-tui) | read-only |
+| `spool-tui` | same payload as a curses TUI (1–7 views, `Tab`, `r`, `q`; loom-style boxed panels, unicode bars/sparklines, 256-color amber theme; `--print --screen` headless) — [§4.5](#45-dashboards--web-spool-dashboard--terminal-spool-tui) | read-only |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
 | `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
@@ -182,7 +182,7 @@ spool-tui --print --screen leeches       # headless frame, for scripts/logs
 
 **Web UI** — tabs `1..7` / click: **Overview** (KPIs: due, new, cards, drafts, leeches, doctor fail, lint err/warn; top-12 retention vs tier target; doctor; forecast), **Decks**, **Forecast** (7-day workload), **Leeches**, **Drafts**, **Doctor**, **Lint**. The page polls `/api/data` every 10 s (plus `?days=N`), shows a source/scheduler badge (`ankiconnect`/`sqlite-ro`, `fsrs`), and each section degrades independently with an error chip when Anki is closed. Routes: `/` (static UI from `src/spool/web/`), `/api/data`, `/api/health`, `/favicon.ico`. Serving is path-traversal-guarded; if `web/` is missing the server falls back to a tiny inline page that still serves the JSON API.
 
-**TUI** — keys `1`–`7` switch views, `Tab` cycles, `r` refresh, `j`/`k` or ↑/↓ scroll, `q` quit; `--print [--screen VIEW]` renders one frame without a TTY (used by tests and scripts). Views mirror the web tabs.
+**TUI** — keys `1`–`7` switch views, `Tab` cycles, `r` refresh, `j`/`k` or ↑/↓ scroll, `q` quit; `--print [--screen VIEW]` renders one frame without a TTY (used by tests and scripts). Views mirror the web tabs, rendered loom-style (FUT-017): unicode boxed panels with accent titles, view-tab top bar, `█░` retention bars with ✓/⚠ tier markers, `▁▂▃▄▅▆▇` forecast sparklines, `✓/⚠/✗` status glyphs on doctor/lint rows, and a 256-color amber theme that degrades gracefully to 16-color or monochrome (ANSI color is applied by the curses shell only — `--print` output stays plain text).
 
 **Constitution pointers in the UI** (pinned by tests): drafts render as *“approve via spool-triage · sync via spool-sync-md”* (human approval gate, LEARNING-CONSTITUTION §1), and the leeches views carry the Law 5 framing — *leech = card-design/comprehension bug, not learner failure — diagnose & repair via `spool-leech-doctor`*.
 
diff --git i/docs/tasks/high-level-tasks.md w/docs/tasks/high-level-tasks.md
index fa45698..4434f67 100644
--- i/docs/tasks/high-level-tasks.md
+++ w/docs/tasks/high-level-tasks.md
@@ -32,3 +32,4 @@ This document logs **completed architecture** and **future feature ideas / integ
 | `FUT-014` | **MCP Write Tools** | Expose capture / triage / leech-doctor as write tools through `anki-mcp` so agents can draft cards directly (human-gated). |
 | `FUT-015` | **Sync Conflict Resolution** | `anki-pull --on-conflict skip|pull|push` + `--interactive` fzf picker for cards changed on both sides. |
 | `FUT-016` | **Unified `spool` umbrella CLI** | Loom-style `spool <command> [args...]` (`spool tui`, `spool dashboard`, …) dispatching to the existing per-tool `main()`s, alongside the `spool-*`/`anki-*` binaries — stdlib-only, no new deps. |
+| `FUT-017` | **Loom-grade visual `spool-tui`** | Rebuild the curses TUI with loom-TUI-grade visuals — boxed panels, unicode bars/sparklines, status glyphs, 256-color amber theme — while staying stdlib-only (operator decision vs adopting Textual). |
diff --git i/docs/tasks/status.md w/docs/tasks/status.md
index f5c88b8..a90e909 100644
--- i/docs/tasks/status.md
+++ w/docs/tasks/status.md
@@ -80,6 +80,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | REV-006 | Apply neon round-6 review (unsuspend-on-approve + status in hash, mid-file crash flush, summrize/capture directive-injection strips, pull rebuild/robustness, leech whole-tag, shadow -l/rc, gateway substring + due_note_rows, hub --help, bulk-approve confirmation) | `done` | 128/128 tests OK after master merge; decision **D-18**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-006-vibe-neon-round6-fixes.md) |
 | DOCS-002 | Dashboard/TUI usage docs: USER-GUIDE §4.5 (launch, flags, tabs/keys, API shape, degradation, branding workflow, troubleshooting) + README §9 quickstart | `done` | read-only UIs documented with constitution pointers (human gate, Law 5 leech framing); see [report](file:///home/lukexodus/projects/spool/docs/reports/DOCS-002-vibe-dashboard-tui-usage-docs.md) |
 | FUT-016 | Unified umbrella CLI: `spool <command> [args...]` (loom-style), e.g. `spool tui`, `spool dashboard`, `spool stats --json` | `done` | `src/spool/cli.py` dispatches to the same module `main()` as every `spool-*`/`anki-*` binary (identical flags/exit codes; `spool <cmd> --help` passes through); registered in `pyproject.toml` (`spool = "spool.cli:main"`), `install-bin.sh` (`cli.py:spool`, symlink-only, never clobbers), `apc-bundle.sh` PROFILE_DEV; packaging guards + 4 new `UmbrellaCliTests`; decision **D-19** (renumbered from D-18 at merge — REV-006 took D-18); see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-016-vibe-umbrella-cli.md) |
+| FUT-017 | Loom-grade visual `spool-tui` (rich curses, zero-dep) — operator chose curses over adding Textual | `done` | `src/spool/tui.py` rebuilt: unicode boxed panels + accent titles, view-tab top bar (compact on narrow terminals), `█░` tier bars with ✓/⚠ markers, `▁▂▃▄▅▆▇` sparklines, `✓/⚠/✗` doctor/lint glyphs, Law-5/human-gate note panels, footer keys bar; 256-color amber theme with 16-color/mono fallback; width-adaptive tables (side-by-side overview ≥96 cols, nothing overflows); `--print` stays plain (no ANSI); `render_view`/`VIEWS`/`--print` contracts kept, +3 `TuiVisualTests`; 135/135 tests OK; decision **D-20**; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-017-vibe-visual-tui.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git i/src/spool/tui.py w/src/spool/tui.py
index 82cc20e..6d7307c 100755
--- i/src/spool/tui.py
+++ w/src/spool/tui.py
@@ -1,12 +1,21 @@
 #!/usr/bin/env python3
 """
-tui.py - `spool-tui`: curses dashboard for spool (stdlib-only, loom-tui-style views).
+tui.py - `spool-tui`: curses dashboard for spool (stdlib-only, loom-TUI-grade visuals).
 
 Views: 1 Overview · 2 Decks · 3 Forecast · 4 Leeches · 5 Drafts · 6 Doctor · 7 Lint
-Keys: 1-7/Tab switch view · r refresh · q quit. Data comes from the same
-dash_data.collect_dashboard payload as the web dashboard. Rendering is split
-into pure `render_*` functions (data -> list[str]) so it is unit-testable
-headless; the curses loop is a thin shell.
+Keys: 1-7/Tab switch view · r refresh · j/k or ↑/↓ scroll · q quit.
+
+FUT-017 visual language (mirrors loom's TUI within curses, zero dependencies):
+  · loom-style top bar: ◈ mark, view tabs with the active one highlighted, badges
+  · boxed panels with unicode box-drawing borders and accent titles
+  · unicode data bars (█ ░) and sparklines (▁▂▃▄▅▆▇) for retention/forecast
+  · status glyphs ✓ ⚠ ✗ · for doctor/lint rows
+  · 256-color amber theme with graceful fallback (16-color → monochrome + dim)
+
+Data comes from the same dash_data.collect_dashboard payload as the web
+dashboard. Rendering is split into pure `render_*` functions (data -> plain
+text lines, unit-tested headless); the curses shell adds color + scrolling.
+ANSI escapes never appear in rendered lines — color is applied by the shell.
 """
 
 from __future__ import annotations
@@ -28,23 +37,91 @@ from spool.core.paths import default_paths
 from spool.dash_data import build_gateway, collect_dashboard
 
 VIEWS = ["overview", "decks", "forecast", "leeches", "drafts", "doctor", "lint"]
+VIEW_TITLES = {"overview": "OVERVIEW", "decks": "DECKS", "forecast": "FORECAST",
+               "leeches": "LEECHES", "drafts": "DRAFTS", "doctor": "DOCTOR", "lint": "LINT"}
+
+SPARK = "▁▂▃▄▅▆▇█"
+GLYPH = {"pass": "✓", "warn": "⚠", "fail": "✗", "skip": "·"}
 
 
 # ---------------------------------------------------------------------------
-# Pure renderers: payload -> lines (unit-tested without curses)
+# Small text-craft helpers (pure, no curses)
 # ---------------------------------------------------------------------------
 
 def _pct(x: Optional[float]) -> str:
     return "-" if x is None else f"{x * 100:.1f}%"
 
 
+def _bar(ratio: Optional[float], width: int = 20) -> str:
+    """Unicode bar: █ filled, ░ empty (dim on color terminals)."""
+    if ratio is None:
+        return " " * width
+    n = int(round(max(0.0, min(1.0, ratio)) * width))
+    return "█" * n + "░" * (width - n)
+
+
+def _sparkline(values: List[int], width: int) -> str:
+    """▁▂▃▄▅▆▇█ trend strip for non-negative series."""
+    vals = [max(0, int(v)) for v in values] or [0]
+    mx = max(vals) or 1
+    return "".join(SPARK[min(7, int(v / mx * 8))] for v in vals[:max(1, width)]).ljust(width, "▁")
+
+
+def _panel(title: str, rows: List[str], width: int, min_w: int = 30) -> List[str]:
+    """Wrap rows in a unicode box with an accent title, clipped to width."""
+    content = max((len(r.rstrip()) for r in rows), default=0)
+    inner = max(min_w, min(width - 4, max(len(title) + 4, content)))
+    title = title[: max(4, inner - 4)]
+    top = f"┌─ {title} " + "─" * max(1, inner - len(title) - 1) + "┐"
+    body = [f"│ {r.rstrip()[:inner]:<{inner}} │" for r in rows] or [f"│ {'':<{inner}} │"]
+    bot = "└" + "─" * (inner + 2) + "┘"
+    return [top] + body + [bot]
+
+
+def _columns(left: List[str], right: List[str], gap: int = 1) -> List[str]:
+    """Zip two already-boxed panels side-by-side (line-by-line)."""
+    height = max(len(left), len(right))
+    lw = max((len(l.rstrip()) for l in left), default=0)
+    pad = " " * gap
+    out: List[str] = []
+    for i in range(height):
+        a = left[i] if i < len(left) else " " * lw
+        b = right[i] if i < len(right) else ""
+        out.append((a + pad + b).rstrip())
+    return out
+
+
+def _fits(a: int, b: int, width: int, gap: int = 1) -> bool:
+    return a + b + gap <= width
+
+
+# ---------------------------------------------------------------------------
+# Header: loom-style top bar + view tabs
+# ---------------------------------------------------------------------------
+
 def render_header(d: Dict[str, Any], view: str, width: int) -> List[str]:
     ts = time.strftime("%H:%M:%S", time.localtime(d.get("generated_at", 0)))
-    return [
-        f"◈ spool-tui  [{view}]  source={d.get('source')} scheduler={d.get('scheduler')}  {ts}",
-        "keys: 1-7 views · Tab next · r refresh · j/k scroll · q quit",
-        "─" * max(20, width - 1),
-    ]
+    src = str(d.get("source") or "none")
+    sched = str(d.get("scheduler") or "?")
+    line1 = f"◈ spool-tui — {VIEW_TITLES.get(view, view)} · {src}/{sched} · {ts}"
+    # tab bar: active view in brackets, loom-style; compact digits when narrow
+    tabs = "  ".join(f"[{i+1} {v}]" if v == view else f"{i+1} {v}"
+                     for i, v in enumerate(VIEWS))
+    if len(tabs) + 1 > width:  # narrow terminal: digit-only tab bar
+        tabs = " ".join(f"[{i+1}]" if v == view else f"{i+1}"
+                        for i, v in enumerate(VIEWS))
+    return [line1, (" " + tabs)[: max(1, width - 1)], "─" * max(20, width - 1)]
+
+
+# ---------------------------------------------------------------------------
+# Pure renderers: payload -> lines (unit-tested without curses)
+# ---------------------------------------------------------------------------
+
+def _kpi_row(n: Dict[str, Any], s: Dict[str, Any], dr: Dict[str, Any], dc: Dict[str, Any]) -> List[str]:
+    leeches = len(n.get("leeches") or [])
+    return [f"DUE {n.get('due', '-')}   NEW {s.get('new_now', '-')}   CARDS {s.get('total_cards', '-')}",
+            f"DRAFTS {dr.get('drafts', 0)}   LEECHES {leeches}   "
+            f"DOCTOR ✓{dc.get('pass', 0)} ⚠{dc.get('warn', 0)} ✗{dc.get('fail', 0)}"]
 
 
 def render_overview(d: Dict[str, Any], width: int) -> List[str]:
@@ -53,88 +130,153 @@ def render_overview(d: Dict[str, Any], width: int) -> List[str]:
     dr = d.get("drafts") or {}
     dc = (d.get("doctor") or {}).get("counts") or {}
     li = (d.get("lint") or {}).get("counts") or {}
-    lines = [
-        f"DUE {n.get('due', '-')}   NEW {s.get('new_now', '-')}   CARDS {s.get('total_cards', '-')}   "
-        f"DRAFTS {dr.get('drafts', 0)}   LEECHES {len(n.get('leeches') or [])}",
-        f"DOCTOR pass={dc.get('pass', 0)} warn={dc.get('warn', 0)} fail={dc.get('fail', 0)}   "
-        f"LINT err={li.get('error', 0)} warn={li.get('warn', 0)}",
-        "",
-        "retention vs tier target:",
-    ]
-    lines += render_deck_rows((s.get("deck_retention") or [])[:10], width)
-    lines += ["", "forecast (next days):"]
-    lines += render_forecast_rows(s.get("forecast") or [], width)
+
+    kpis = _kpi_row(n, s, dr, dc)
+    kpis.append(f"LINT ✗{li.get('error', 0)} ⚠{li.get('warn', 0)} · unsynced approved {dr.get('unsynced_approved', 0)}")
+
+    pw = width // 2 - 2 if width >= 96 else width
+    rows = _deck_body((s.get("deck_retention") or [])[:10], pw - 4)
+    left = _panel("RETENTION VS TIER TARGET", rows, pw)
+    fc = s.get("forecast") or []
+    fc_rows = _forecast_body(fc, pw - 6)
+    fc_rows.append("")
+    fc_rows.append(f"trend  {_sparkline([f.get('due_reviews', 0) + f.get('due_new', 0) for f in fc], 28)}")
+    right = _panel("FORECAST · NEXT DAYS", fc_rows, pw)
+
+    lines = _panel("NOW", kpis, width - 2)
+    if _fits(pw, pw, width):
+        lines += _columns(left, right)
+    else:
+        lines += left + right
     return lines
 
 
+def _deck_body(rows: List[Dict[str, Any]], width: int) -> List[str]:
+    """Width-adaptive deck table: full → drop AGAIN → drop TGT/AGAIN."""
+    if width >= 66:
+        deck_w = max(20, min(40, width - 50))
+        out = [f"{'DECK':<{deck_w}} {'TIER':<9} {'TGT':>6} {'RET':>6} {'AGAIN':>6}  BAR"]
+        for r in rows:
+            rev = r.get("reviews", 0)
+            ret = _pct(r.get("retention")) if rev else "-"      # REV-001: no reviews -> "-"
+            again = _pct(r.get("again_rate")) if rev else "-"
+            marker = _tier_marker(r, rev)
+            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} {str(r.get('tier') or ''):<9} "
+                       f"{_pct(r.get('target_retention')):>6} {ret:>6} {again:>6}  {_bar(r.get('retention'), 12)}{marker}")
+    elif width >= 54:
+        deck_w = max(18, min(40, width - 38))
+        out = [f"{'DECK':<{deck_w}} {'TIER':<9} {'TGT':>6} {'RET':>6}  BAR"]
+        for r in rows:
+            rev = r.get("reviews", 0)
+            ret = _pct(r.get("retention")) if rev else "-"
+            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} {str(r.get('tier') or ''):<9} "
+                       f"{_pct(r.get('target_retention')):>6} {ret:>6}  {_bar(r.get('retention'), 12)}{_tier_marker(r, rev)}")
+    else:
+        deck_w = max(20, min(40, width - 20))
+        out = [f"{'DECK':<{deck_w}} {'RET':>6}  BAR"]
+        for r in rows:
+            rev = r.get("reviews", 0)
+            ret = _pct(r.get("retention")) if rev else "-"
+            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} "
+                       f"{ret:>6}  {_bar(r.get('retention'), 10)}{_tier_marker(r, rev)}")
+    return out
+
+
+def _tier_marker(r: Dict[str, Any], rev: int) -> str:
+    """⚠ below tier target (2pp grace), ✓ on target, blank when no reviews."""
+    tgt = r.get("target_retention")
+    ret = r.get("retention")
+    if rev and tgt is not None and ret is not None:
+        return " ⚠" if ret < tgt - 0.02 else " ✓"
+    return ""
+
+
 def render_deck_rows(rows: List[Dict[str, Any]], width: int, total: Optional[int] = None) -> List[str]:
-    deck_w = max(20, min(44, width - 70))  # REV-001: adapt to terminal width
-    note = f"  (showing {len(rows)} of {total})" if total is not None and total > len(rows) else ""
-    out = [note, f"  {'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  {'bar':<20} {'AGAIN':>6} {'DUE':>4}"] if note else [
-        f"  {'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  {'bar':<20} {'AGAIN':>6} {'DUE':>4}"]
-    for r in rows:
-        bar = "#" * int(round((r.get("retention") or 0) * 20))
-        rev = r.get("reviews", 0)
-        ret = _pct(r.get("retention")) if rev else "-"      # REV-001: no reviews -> "-"
-        again = _pct(r.get("again_rate")) if rev else "-"
-        out.append(
-            f"  {r['deck'][:deck_w]:<{deck_w}} {str(r.get('tier') or ''):<10} "
-            f"{_pct(r.get('target_retention')):>6} {rev:>5} "
-            f"{ret:>6}  {bar:<20} {again:>6} {r.get('due_now', 0):>4}"
-        )
+    note = f"showing {len(rows)} of {total} decks" if total is not None and total > len(rows) else ""
+    body = ([note, ""] if note else []) + _deck_body(rows, width - 8)
+    return _panel("DECKS · RETENTION VS TIER", body, width - 2)
+
+
+def _forecast_body(fc: List[Dict[str, Any]], width: int) -> List[str]:
+    out = [f"{'DAY':<7} {'REV':>5} {'NEW':>5} {'MIN':>5}  LOAD"]
+    mx = max([(f.get("due_reviews", 0) + f.get("due_new", 0)) for f in fc] or [1]) or 1
+    for f in fc:
+        n = f.get("due_reviews", 0) + f.get("due_new", 0)
+        bar = _bar(n / mx, 14) if n else "░" * 3
+        day = "today" if f.get("day_offset") == 0 else f"+{f.get('day_offset')}d"
+        out.append(f"{day:<7} {f.get('due_reviews', 0):>5} {f.get('due_new', 0):>5} "
+                   f"{int(f.get('est_minutes', 0)):>5}  {bar}")
     return out
 
 
 def render_forecast_rows(fc: List[Dict[str, Any]], width: int) -> List[str]:
-    out = [f"  {'DAY':<8} {'REVIEWS':>7} {'NEW':>4} {'EST MIN':>7}  bar"]
-    mx = max([(f.get("due_reviews", 0) + f.get("due_new", 0)) for f in fc] or [1]) or 1
-    for f in fc:
-        n = f.get("due_reviews", 0) + f.get("due_new", 0)
-        bar = "#" * max(1, int(round(n / mx * 30))) if n else ""
-        day = "today" if f.get("day_offset") == 0 else f"+{f.get('day_offset')}d"
-        out.append(f"  {day:<8} {f.get('due_reviews', 0):>7} {f.get('due_new', 0):>4} "
-                   f"{int(f.get('est_minutes', 0)):>7}  {bar}")
-    return out
+    body = _forecast_body(fc, width - 6)
+    body += ["", f"weekly trend  {_sparkline([f.get('due_reviews', 0) + f.get('due_new', 0) for f in fc], 32)}"]
+    body += [f"est minutes   {_sparkline([f.get('est_minutes', 0) for f in fc], 32)}"]
+    return _panel("FORECAST · WORKLOAD", body, width - 2)
 
 
 def render_leech_rows(leeches: List[Dict[str, Any]], alerts: List[Dict[str, Any]], width: int) -> List[str]:
-    out = [f"  {'NOTE':>14} {'DECK':<36} {'LAPSES':>6}  PREVIEW"]
-    for l in leeches:
-        out.append(f"  {l.get('note_id', 0):>14} {str(l.get('deck', ''))[:36]:<36} "
-                   f"{l.get('lapses', 0):>6}  {str(l.get('preview', ''))[:60]}")
-    out += ["", "retention alerts:"]
-    for a in alerts:
-        out.append(f"  {str(a.get('deck', ''))[:44]:<44} ret={_pct(a.get('retention'))} target={_pct(a.get('target'))} ({a.get('reviews')} reviews)")
-    out += ["", "  leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5)",
-            "  diagnose & repair — split / re-cue / contrast card / dual-coding / delete: spool-leech-doctor"]
-    return out
+    body: List[str] = []
+    if leeches:
+        body.append(f"{'NOTE':>12}  {'DECK':<34} {'LAPSES':>6}  PREVIEW")
+        for l in leeches:
+            body.append(f"{l.get('note_id', 0):>12}  {str(l.get('deck', ''))[:34]:<34} "
+                         f"{l.get('lapses', 0):>6}  {str(l.get('preview', ''))[:50]}")
+    else:
+        body.append("no leeches — nothing is eating your thread ✨")
+    if alerts:
+        body += ["", "retention alerts:"]
+        for a in alerts:
+            body.append(f"⚠ {str(a.get('deck', ''))[:40]:<40} ret={_pct(a.get('retention'))} "
+                        f"target={_pct(a.get('target'))} ({a.get('reviews')} reviews)")
+    lines = _panel("LEECH HOTSPOTS", body, width - 2)
+    note = _panel("LAW 5 · LEACH REPAIR",
+                  ["leech = card-design/comprehension bug, not learner failure",
+                   "(LEARNING-CONSTITUTION Law 5)",
+                   "diagnose & repair — split / re-cue / contrast card /",
+                   "dual-coding / delete: spool-leech-doctor"], width - 2)
+    return lines + note
 
 
 def render_draft_rows(dr: Dict[str, Any], width: int) -> List[str]:
-    out = [f"  drafts={dr.get('drafts', 0)}  approved-unsynced={dr.get('unsynced_approved', 0)}  files={dr.get('files', 0)}",
-           f"  {'FILE':<30} {'#':>3} {'DECK':<24} PREVIEW"]
-    for x in dr.get("top") or []:
-        out.append(f"  {Path(x['file']).name[:30]:<30} {x['index'] + 1:>3} {str(x.get('deck', ''))[:24]:<24} {str(x.get('preview', ''))[:60]}")
-    out.append("  (approve: spool-triage · sync: spool-sync-md — human approval gate)")
-    return out
+    body = [f"status=draft {dr.get('drafts', 0)} · approved-unsynced {dr.get('unsynced_approved', 0)} · files {dr.get('files', 0)}"]
+    if dr.get("top"):
+        body += ["", f"{'FILE':<28} {'#':>3}  {'DECK':<22} PREVIEW"]
+        for x in dr["top"]:
+            body.append(f"{Path(x['file']).name[:28]:<28} {x['index'] + 1:>3}  "
+                        f"{str(x.get('deck', ''))[:22]:<22} {str(x.get('preview', ''))[:50]}")
+    else:
+        body += ["", "inbox clear — no drafts waiting"]
+    lines = _panel("DRAFT BACKLOG", body, width - 2)
+    lines += _panel("HUMAN APPROVAL GATE (CONSTITUTION §1)",
+                    ["approve: spool-triage · sync: spool-sync-md",
+                     "nothing enters Anki without your review"], width - 2)
+    return lines
 
 
 def render_doctor_rows(doc: Dict[str, Any], width: int) -> List[str]:
     c = doc.get("counts") or {}
-    out = [f"  PASS={c.get('pass', 0)} WARN={c.get('warn', 0)} FAIL={c.get('fail', 0)} SKIP={c.get('skip', 0)}",
-           f"  {'STATUS':<6} {'CHECK':<22} DETAIL"]
+    body = [f"✓ PASS={c.get('pass', 0)}   ⚠ WARN={c.get('warn', 0)}   "
+            f"✗ FAIL={c.get('fail', 0)}   · SKIP={c.get('skip', 0)}", ""]
     for r in doc.get("results") or []:
-        out.append(f"  {r['status'].upper():<6} {r['check_id']:<22} {r.get('detail', '')[:80]}")
-    return out
+        g = GLYPH.get(str(r.get("status", "")).lower(), "·")
+        body.append(f"{g} {r.get('check_id', ''):<22} {str(r.get('detail', ''))[:60]}")
+    return _panel("DOCTOR · STACK HEALTH", body, width - 2)
 
 
 def render_lint_rows(li: Dict[str, Any], width: int) -> List[str]:
     c = li.get("counts") or {}
-    out = [f"  errors={c.get('error', 0)} warns={c.get('warn', 0)} over {li.get('cards', 0)} cards in {li.get('files', 0)} files",
-           f"  {'SEV':<5} {'RULE':<4} {'FILE':<28} {'#':>3} MESSAGE"]
+    body = [f"✗ errors={c.get('error', 0)}   ⚠ warns={c.get('warn', 0)}   "
+            f"over {li.get('cards', 0)} cards in {li.get('files', 0)} files"]
     for i in li.get("top") or []:
-        out.append(f"  {i['severity'].upper():<5} {i['rule']:<4} {Path(i['file']).name[:28]:<28} {i['index'] + 1:>3} {i['message'][:70]}")
-    return out
+        sev = str(i.get("severity", "")).upper()
+        g = "✗" if sev == "ERROR" else "⚠"
+        body.append(f"{g} {i.get('rule', ''):<4} {Path(i.get('file', '')).name[:26]:<26} "
+                     f"{i.get('index', 0) + 1:>3}  {str(i.get('message', ''))[:50]}")
+    if not li.get("top"):
+        body += ["", "clean — no lint findings"]
+    return _panel("LINT · CARD QUALITY (L1–L8)", body, width - 2)
 
 
 def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
@@ -157,18 +299,61 @@ def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
         body = render_lint_rows(d.get("lint") or {}, width)
     else:
         body = ["unknown view"]
-    # REV-001: surface per-section degradation (dash_data emits {"error": ...})
+    # REV-001: surface per-section degradation (dash_data emits {\"error\": ...})
     for name in ("nudge", "stats", "doctor", "lint", "drafts"):
         sec = d.get(name)
         if isinstance(sec, dict) and sec.get("error"):
             body = [f"  ! {name}: {sec['error']}"] + body
-    return header + body
+    footer = ["─" * max(20, width - 1),
+              "keys: 1-7 views · Tab next · r refresh · j/k scroll · q quit"]
+    return header + body + footer
 
 
 # ---------------------------------------------------------------------------
-# curses shell (thin; rendering is the pure render_* functions above)
+# curses shell (thin: color + scrolling; rendering stays pure above)
 # ---------------------------------------------------------------------------
 
+ACCENT, OK, WARN, BAD, DIM = 214, 114, 221, 203, 245  # xterm-256 palette
+
+
+def _init_colors(curses) -> None:
+    """Set up color pairs with graceful degradation (256 -> 16 -> mono)."""
+    if not curses.has_colors():
+        return
+    curses.start_color()
+    try:
+        curses.use_default_colors()
+        bg = -1
+    except Exception:
+        bg = curses.COLOR_BLACK
+    if curses.COLORS >= 256:
+        pairs = [(1, ACCENT, bg), (2, OK, bg), (3, WARN, bg), (4, BAD, bg), (5, DIM, bg)]
+    else:  # 16-color fallback: amber->yellow, soft green->green, red stays red
+        pairs = [(1, curses.COLOR_YELLOW, bg), (2, curses.COLOR_GREEN, bg),
+                 (3, curses.COLOR_YELLOW, bg), (4, curses.COLOR_RED, bg),
+                 (5, curses.COLOR_WHITE, bg)]
+    for idx, fg, b in pairs:
+        curses.init_pair(idx, fg, b)
+
+
+def _line_style(line: str) -> int:
+    """Pick a curses color pair + attribute for a rendered line (prefix-based)."""
+    s = line.lstrip()
+    if s.startswith(("✗", "!")) or "FAIL=" in s or s.startswith("✘"):
+        return 4 | curses.A_BOLD
+    if s.startswith("⚠"):
+        return 3
+    if s.startswith("✓") or s.startswith("clean") or s.startswith("inbox clear"):
+        return 2
+    if s.startswith(("┌", "└", "│", "─")) or s.startswith("▁") or s == "":
+        return 5 | curses.A_DIM if s.startswith(("│",)) else 5
+    if "◈" in line or (line.startswith(" [") and "]" in line):
+        return 1 | curses.A_BOLD
+    if s.startswith(("▁", "▂", "▃", "▄", "▅", "▆", "▇", "█")):
+        return 1
+    return 0
+
+
 def build_parser() -> argparse.ArgumentParser:
     p = argparse.ArgumentParser(prog="spool-tui", description="curses dashboard for spool (stdlib curses).")
     p.add_argument("--days", type=int, default=30)
@@ -178,7 +363,7 @@ def build_parser() -> argparse.ArgumentParser:
     return p
 
 
-def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
+def main(argv: Optional[list] = None, paths: Optional[Any] = None,
          gateway_factory: Optional[Any] = None) -> int:
     args = build_parser().parse_args(argv)
     paths = paths or default_paths()  # REV-001: injectable for hermetic tests
@@ -197,10 +382,13 @@ def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
 
     def run(stdscr):
         import curses as c
+        _init_colors(c)
+
         def refresh():
             gw2 = gateway_factory(paths) if gateway_factory else build_gateway(paths)
             state["data"] = collect_dashboard(gw2, paths, days=args.days)
             state["off"] = 0
+
         state = {"idx": view_idx, "data": data, "off": 0}
         try:
             c.curs_set(0)  # REV-001: not all terminals support cursor visibility
@@ -210,12 +398,20 @@ def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
             stdscr.erase()
             h, w = stdscr.getmaxyx()
             lines = render_view(VIEWS[state["idx"]], state["data"], w)
-            vis = lines[state["off"]: max(state["off"], h - 1 + state["off"])]  # REV-001: scroll window
-            for i, line in enumerate(vis[: h - 1]):
+            vis = lines[state["off"]: max(state["off"], h - 2 + state["off"])]  # leave footer row
+            for i, line in enumerate(vis[: h - 2]):
                 try:
-                    stdscr.addnstr(i, 0, line, w - 1)
+                    attr = _line_style(line)
+                    stdscr.addnstr(i, 0, line, w - 1,
+                                   c.color_pair(attr & 0xF) | (attr & ~0xF) if attr else c.A_NORMAL)
                 except Exception:
                     pass
+            # bottom status row: scroll position + total lines
+            pos = f" {state['off'] + 1}/{len(lines)} lines · {VIEWS[state['idx']]} "
+            try:
+                stdscr.addnstr(h - 1, max(0, w - 1 - len(pos)), pos[: w - 1], c.color_pair(5))
+            except Exception:
+                pass
             stdscr.refresh()
             ch = stdscr.getch()
             if ch in (ord("q"), 27):
@@ -227,7 +423,7 @@ def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
             elif ch == c.KEY_LEFT:
                 state["idx"] = (state["idx"] - 1) % len(VIEWS); state["off"] = 0
             elif ch in (c.KEY_DOWN, ord("j")):
-                state["off"] = min(max(0, len(lines) - (h - 1)), state["off"] + 1)
+                state["off"] = min(max(0, len(lines) - (h - 2)), state["off"] + 1)
             elif ch in (c.KEY_UP, ord("k")):
                 state["off"] = max(0, state["off"] - 1)
             elif ord("1") <= ch <= ord("9"):
diff --git i/tests/test_dashboard.py w/tests/test_dashboard.py
index d3bdd3f..01cc99f 100644
--- i/tests/test_dashboard.py
+++ w/tests/test_dashboard.py
@@ -131,6 +131,73 @@ class DashDataTests(unittest.TestCase):
         self.assertIn("spool-tui", buf.getvalue())
 
 
+class TuiVisualTests(unittest.TestCase):
+    """FUT-017: loom-grade visual layer — box-drawing panels, unicode bars,
+    sparklines, status glyphs, tab bar, footer. Pure renderers only (no curses
+    needed); ANSI escapes must never appear in rendered lines."""
+
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_tui_visual_"))
+        self.db = self.tmp / "collection.anki2"
+        build_db(self.db)
+        scan = self.tmp / "scan"
+        scan.mkdir()
+        (scan / "a.cards.md").write_text(
+            "---\ndeck: Tech::OS\nstatus: approved\n---\n\n<!-- status: draft -->\nQ: draft q?\nA: draft a\n",
+            encoding="utf-8",
+        )
+        import dataclasses
+        self.paths = dataclasses.replace(default_paths(), scan_roots=[scan],
+                                         flashcards_root=scan, collection_db=self.db)
+
+    def tearDown(self) -> None:
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    def _d(self) -> dict:
+        gw = AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
+        return dash_data.collect_dashboard(gw, self.paths, days=30)
+
+    def test_panels_bars_sparklines_tabs_footer(self) -> None:
+        d = self._d()
+        for view in tui.VIEWS:
+            lines = tui.render_view(view, d, 110)
+            text = "\n".join(lines)
+            self.assertNotIn("\x1b", text, f"ANSI escapes leaked into {view}")  # color is shell-only
+            self.assertIn("spool-tui", lines[0], view)
+        overview = tui.render_view("overview", d, 110)
+        text = "\n".join(overview)
+        self.assertIn("┌", text) and self.assertIn("└", text)   # boxed panels
+        self.assertIn("█", text) and self.assertIn("░", text)   # unicode bars
+        self.assertIn("▁", text)                               # sparkline alphabet
+        self.assertIn("[1 overview]", text)                    # active tab highlighted
+        for v in tui.VIEWS:
+            self.assertIn(v, overview[1])                       # tab bar lists every view
+        self.assertIn("keys: 1-7 views", text)                 # footer keys bar
+
+    def test_status_glyphs_and_degradation_lines(self) -> None:
+        d = self._d()
+        doctor = "\n".join(tui.render_view("doctor", d, 110))
+        self.assertIn("✓", doctor)
+        self.assertIn("⚠", doctor)   # summary row always carries the glyph
+        decks = "\n".join(tui.render_view("decks", d, 110))
+        self.assertIn("RETENTION VS TIER", decks)
+        self.assertIn("█", decks)     # tier bars
+        lint = "\n".join(tui.render_view("lint", d, 110))
+        self.assertTrue("✗" in lint or "⚠" in lint)
+        # REV-001 contract kept: degradation lines lead the body, before panels
+        d2 = dict(d)
+        d2["lint"] = {"error": "boom", "counts": {"error": 0, "warn": 0}, "top": []}
+        lint2 = tui.render_view("lint", d2, 110)
+        self.assertIn("! lint: boom", "\n".join(lint2))
+        self.assertTrue(lint2[3].lstrip().startswith("!"), "degradation line must lead the body")
+
+    def test_narrow_terminal_stacks_panels(self) -> None:
+        d = self._d()
+        lines = tui.render_view("overview", d, 70)   # below side-by-side threshold
+        self.assertTrue(all(len(l.rstrip()) <= 70 for l in lines))  # nothing overflows width
+        self.assertIn("┌─ NOW", "\n".join(lines))
+
+
 class DashboardServerTests(unittest.TestCase):
     def setUp(self) -> None:
         import dataclasses
```

## Items flagged for APC AI attention

1. Decision **[D-21]** was self-assigned as D-20 and renumbered at merge because REV-007 took D-20.
   Task ID **FUT-017** likewise (next free after FUT-016).
2. The operator explicitly declined Textual to keep `dependencies = []` — if that stance ever
   changes, the renderer/shell split (pure lines + shell color) makes a Textual port straightforward.
3. Panel clipping at very narrow widths (<40 cols) falls back to min panel width 30 — the
   curses shell scrolls, so no data is lost, but panels may exceed the screen width below ~34 cols.
