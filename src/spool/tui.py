#!/usr/bin/env python3
"""
tui.py - `spool-tui`: curses dashboard for spool (stdlib-only, loom-TUI-grade visuals).

Views: 1 Overview · 2 Decks · 3 Forecast · 4 Leeches · 5 Drafts · 6 Doctor · 7 Lint
Keys: 1-7/Tab switch view · r refresh · j/k or ↑/↓ scroll · q quit.

FUT-017 visual language (mirrors loom's TUI within curses, zero dependencies):
  · loom-style top bar: ◈ mark, view tabs with the active one highlighted, badges
  · boxed panels with unicode box-drawing borders and accent titles
  · unicode data bars (█ ░) and sparklines (▁▂▃▄▅▆▇) for retention/forecast
  · status glyphs ✓ ⚠ ✗ · for doctor/lint rows
  · 256-color amber theme with graceful fallback (16-color → monochrome + dim)

Data comes from the same dash_data.collect_dashboard payload as the web
dashboard. Rendering is split into pure `render_*` functions (data -> plain
text lines, unit-tested headless); the curses shell adds color + scrolling.
ANSI escapes never appear in rendered lines — color is applied by the shell.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


import argparse
import sys
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool.core.paths import default_paths
from spool.dash_cache import SectionStore
from spool.dash_data import build_gateway, collect_dashboard

VIEWS = ["overview", "decks", "forecast", "leeches", "drafts", "doctor", "lint"]
VIEW_TITLES = {"overview": "OVERVIEW", "decks": "DECKS", "forecast": "FORECAST",
               "leeches": "LEECHES", "drafts": "DRAFTS", "doctor": "DOCTOR", "lint": "LINT"}

SPARK = "▁▂▃▄▅▆▇█"
GLYPH = {"pass": "✓", "warn": "⚠", "fail": "✗", "skip": "·"}


# ---------------------------------------------------------------------------
# Small text-craft helpers (pure, no curses)
# ---------------------------------------------------------------------------

def _pct(x: Optional[float]) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def _bar(ratio: Optional[float], width: int = 20) -> str:
    """Unicode bar: █ filled, ░ empty (dim on color terminals)."""
    if ratio is None:
        return " " * width
    n = int(round(max(0.0, min(1.0, ratio)) * width))
    return "█" * n + "░" * (width - n)


def _sparkline(values: List[int], width: int) -> str:
    """▁▂▃▄▅▆▇█ trend strip for non-negative series."""
    vals = [max(0, int(v)) for v in values] or [0]
    mx = max(vals) or 1
    return "".join(SPARK[min(7, int(v / mx * 8))] for v in vals[:max(1, width)]).ljust(width, "▁")


def _panel(title: str, rows: List[str], width: int, min_w: int = 30) -> List[str]:
    """Wrap rows in a unicode box with an accent title, clipped to width."""
    content = max((len(r.rstrip()) for r in rows), default=0)
    inner = max(min_w, min(width - 4, max(len(title) + 4, content)))
    title = title[: max(4, inner - 4)]
    top = f"┌─ {title} " + "─" * max(1, inner - len(title) - 1) + "┐"
    body = [f"│ {r.rstrip()[:inner]:<{inner}} │" for r in rows] or [f"│ {'':<{inner}} │"]
    bot = "└" + "─" * (inner + 2) + "┘"
    return [top] + body + [bot]


def _columns(left: List[str], right: List[str], gap: int = 1) -> List[str]:
    """Zip two already-boxed panels side-by-side (line-by-line)."""
    height = max(len(left), len(right))
    lw = max((len(l.rstrip()) for l in left), default=0)
    pad = " " * gap
    out: List[str] = []
    for i in range(height):
        a = left[i] if i < len(left) else " " * lw
        b = right[i] if i < len(right) else ""
        out.append((a + pad + b).rstrip())
    return out


def _fits(a: int, b: int, width: int, gap: int = 1) -> bool:
    return a + b + gap <= width


# ---------------------------------------------------------------------------
# Header: loom-style top bar + view tabs
# ---------------------------------------------------------------------------

def render_header(d: Dict[str, Any], view: str, width: int) -> List[str]:
    ts = time.strftime("%H:%M:%S", time.localtime(d.get("generated_at", 0)))
    # an unknown source on the non-blocking first frame means "not probed yet", not "dead"
    src = str(d.get("source") or ("connecting" if d.get("pending") else "none"))
    sched = str(d.get("scheduler") or "?")
    line1 = f"◈ spool-tui — {VIEW_TITLES.get(view, view)} · {src}/{sched} · {ts}"
    # tab bar: active view in brackets, loom-style; compact digits when narrow
    tabs = "  ".join(f"[{i+1} {v}]" if v == view else f"{i+1} {v}"
                     for i, v in enumerate(VIEWS))
    if len(tabs) + 1 > width:  # narrow terminal: digit-only tab bar
        tabs = " ".join(f"[{i+1}]" if v == view else f"{i+1}"
                        for i, v in enumerate(VIEWS))
    return [line1, (" " + tabs)[: max(1, width - 1)], "─" * max(20, width - 1)]


# ---------------------------------------------------------------------------
# Pure renderers: payload -> lines (unit-tested without curses)
# ---------------------------------------------------------------------------

def _kpi_row(n: Dict[str, Any], s: Dict[str, Any], dr: Dict[str, Any], dc: Dict[str, Any]) -> List[str]:
    leeches = len(n.get("leeches") or [])
    return [f"DUE {n.get('due', '-')}   NEW {s.get('new_now', '-')}   CARDS {s.get('total_cards', '-')}",
            f"DRAFTS {dr.get('drafts', 0)}   LEECHES {leeches}   "
            f"DOCTOR ✓{dc.get('pass', 0)} ⚠{dc.get('warn', 0)} ✗{dc.get('fail', 0)}"]


def render_overview(d: Dict[str, Any], width: int) -> List[str]:
    n = d.get("nudge") or {}
    s = d.get("stats") or {}
    dr = d.get("drafts") or {}
    dc = (d.get("doctor") or {}).get("counts") or {}
    li = (d.get("lint") or {}).get("counts") or {}

    kpis = _kpi_row(n, s, dr, dc)
    kpis.append(f"LINT ✗{li.get('error', 0)} ⚠{li.get('warn', 0)} · unsynced approved {dr.get('unsynced_approved', 0)}")

    pw = width // 2 - 2 if width >= 96 else width
    rows = _deck_body((s.get("deck_retention") or [])[:10], pw - 4)
    left = _panel("RETENTION VS TIER TARGET", rows, pw)
    fc = s.get("forecast") or []
    fc_rows = _forecast_body(fc, pw - 6)
    fc_rows.append("")
    fc_rows.append(f"trend  {_sparkline([f.get('due_reviews', 0) + f.get('due_new', 0) for f in fc], 28)}")
    right = _panel("FORECAST · NEXT DAYS", fc_rows, pw)

    lines = _panel("NOW", kpis, width - 2)
    if _fits(pw, pw, width):
        lines += _columns(left, right)
    else:
        lines += left + right
    return lines


def _deck_body(rows: List[Dict[str, Any]], width: int) -> List[str]:
    """Width-adaptive deck table: full → drop AGAIN → drop TGT/AGAIN."""
    if width >= 66:
        deck_w = max(20, min(40, width - 50))
        out = [f"{'DECK':<{deck_w}} {'TIER':<9} {'TGT':>6} {'RET':>6} {'AGAIN':>6}  BAR"]
        for r in rows:
            rev = r.get("reviews", 0)
            ret = _pct(r.get("retention")) if rev else "-"      # REV-001: no reviews -> "-"
            again = _pct(r.get("again_rate")) if rev else "-"
            marker = _tier_marker(r, rev)
            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} {str(r.get('tier') or ''):<9} "
                       f"{_pct(r.get('target_retention')):>6} {ret:>6} {again:>6}  {_bar(r.get('retention'), 12)}{marker}")
    elif width >= 54:
        deck_w = max(18, min(40, width - 38))
        out = [f"{'DECK':<{deck_w}} {'TIER':<9} {'TGT':>6} {'RET':>6}  BAR"]
        for r in rows:
            rev = r.get("reviews", 0)
            ret = _pct(r.get("retention")) if rev else "-"
            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} {str(r.get('tier') or ''):<9} "
                       f"{_pct(r.get('target_retention')):>6} {ret:>6}  {_bar(r.get('retention'), 12)}{_tier_marker(r, rev)}")
    else:
        deck_w = max(20, min(40, width - 20))
        out = [f"{'DECK':<{deck_w}} {'RET':>6}  BAR"]
        for r in rows:
            rev = r.get("reviews", 0)
            ret = _pct(r.get("retention")) if rev else "-"
            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} "
                       f"{ret:>6}  {_bar(r.get('retention'), 10)}{_tier_marker(r, rev)}")
    return out


def _tier_marker(r: Dict[str, Any], rev: int) -> str:
    """⚠ below tier target (2pp grace), ✓ on target, blank when no reviews."""
    tgt = r.get("target_retention")
    ret = r.get("retention")
    if rev and tgt is not None and ret is not None:
        return " ⚠" if ret < tgt - 0.02 else " ✓"
    return ""


def render_deck_rows(rows: List[Dict[str, Any]], width: int, total: Optional[int] = None) -> List[str]:
    note = f"showing {len(rows)} of {total} decks" if total is not None and total > len(rows) else ""
    body = ([note, ""] if note else []) + _deck_body(rows, width - 8)
    return _panel("DECKS · RETENTION VS TIER", body, width - 2)


def _forecast_body(fc: List[Dict[str, Any]], width: int) -> List[str]:
    out = [f"{'DAY':<7} {'REV':>5} {'NEW':>5} {'MIN':>5}  LOAD"]
    mx = max([(f.get("due_reviews", 0) + f.get("due_new", 0)) for f in fc] or [1]) or 1
    for f in fc:
        n = f.get("due_reviews", 0) + f.get("due_new", 0)
        bar = _bar(n / mx, 14) if n else "░" * 3
        day = "today" if f.get("day_offset") == 0 else f"+{f.get('day_offset')}d"
        out.append(f"{day:<7} {f.get('due_reviews', 0):>5} {f.get('due_new', 0):>5} "
                   f"{int(f.get('est_minutes', 0)):>5}  {bar}")
    return out


def render_forecast_rows(fc: List[Dict[str, Any]], width: int) -> List[str]:
    body = _forecast_body(fc, width - 6)
    body += ["", f"weekly trend  {_sparkline([f.get('due_reviews', 0) + f.get('due_new', 0) for f in fc], 32)}"]
    body += [f"est minutes   {_sparkline([f.get('est_minutes', 0) for f in fc], 32)}"]
    return _panel("FORECAST · WORKLOAD", body, width - 2)


def render_leech_rows(leeches: List[Dict[str, Any]], alerts: List[Dict[str, Any]], width: int) -> List[str]:
    body: List[str] = []
    if leeches:
        body.append(f"{'NOTE':>12}  {'DECK':<34} {'LAPSES':>6}  PREVIEW")
        for l in leeches:
            body.append(f"{l.get('note_id', 0):>12}  {str(l.get('deck', ''))[:34]:<34} "
                         f"{l.get('lapses', 0):>6}  {str(l.get('preview', ''))[:50]}")
    else:
        body.append("no leeches — nothing is eating your thread ✨")
    if alerts:
        body += ["", "retention alerts:"]
        for a in alerts:
            body.append(f"⚠ {str(a.get('deck', ''))[:40]:<40} ret={_pct(a.get('retention'))} "
                        f"target={_pct(a.get('target'))} ({a.get('reviews')} reviews)")
    lines = _panel("LEECH HOTSPOTS", body, width - 2)
    note = _panel("LAW 5 · LEACH REPAIR",
                  ["leech = card-design/comprehension bug, not learner failure",
                   "(LEARNING-CONSTITUTION Law 5)",
                   "diagnose & repair — split / re-cue / contrast card /",
                   "dual-coding / delete: spool-leech-doctor"], width - 2)
    return lines + note


def render_draft_rows(dr: Dict[str, Any], width: int) -> List[str]:
    body = [f"status=draft {dr.get('drafts', 0)} · approved-unsynced {dr.get('unsynced_approved', 0)} · files {dr.get('files', 0)}"]
    if dr.get("top"):
        body += ["", f"{'FILE':<28} {'#':>3}  {'DECK':<22} PREVIEW"]
        for x in dr["top"]:
            body.append(f"{Path(x['file']).name[:28]:<28} {x['index'] + 1:>3}  "
                        f"{str(x.get('deck', ''))[:22]:<22} {str(x.get('preview', ''))[:50]}")
    else:
        body += ["", "inbox clear — no drafts waiting"]
    lines = _panel("DRAFT BACKLOG", body, width - 2)
    lines += _panel("HUMAN APPROVAL GATE (CONSTITUTION §1)",
                    ["approve: spool-triage · sync: spool-sync-md",
                     "nothing enters Anki without your review"], width - 2)
    return lines


def render_doctor_rows(doc: Dict[str, Any], width: int) -> List[str]:
    c = doc.get("counts") or {}
    body = [f"✓ PASS={c.get('pass', 0)}   ⚠ WARN={c.get('warn', 0)}   "
            f"✗ FAIL={c.get('fail', 0)}   · SKIP={c.get('skip', 0)}", ""]
    for r in doc.get("results") or []:
        g = GLYPH.get(str(r.get("status", "")).lower(), "·")
        body.append(f"{g} {r.get('check_id', ''):<22} {str(r.get('detail', ''))[:60]}")
    return _panel("DOCTOR · STACK HEALTH", body, width - 2)


def render_lint_rows(li: Dict[str, Any], width: int) -> List[str]:
    c = li.get("counts") or {}
    body = [f"✗ errors={c.get('error', 0)}   ⚠ warns={c.get('warn', 0)}   "
            f"over {li.get('cards', 0)} cards in {li.get('files', 0)} files"]
    for i in li.get("top") or []:
        sev = str(i.get("severity", "")).upper()
        g = "✗" if sev == "ERROR" else "⚠"
        body.append(f"{g} {i.get('rule', ''):<4} {Path(i.get('file', '')).name[:26]:<26} "
                     f"{i.get('index', 0) + 1:>3}  {str(i.get('message', ''))[:50]}")
    if not li.get("top"):
        body += ["", "clean — no lint findings"]
    return _panel("LINT · CARD QUALITY (L1–L8)", body, width - 2)


VIEW_SECTIONS = {
    "overview": ("nudge", "stats", "doctor"),
    "decks": ("stats",),
    "forecast": ("stats",),
    "leeches": ("nudge",),
    "drafts": ("drafts",),
    "doctor": ("doctor",),
    "lint": ("lint",),
}


def _pending(d: Dict[str, Any]) -> List[str]:
    return [p for p in (d.get("pending") or []) if p]


def _collecting_line(d: Dict[str, Any]) -> str:
    pending = _pending(d)
    return f"  ◐ collecting {', '.join(pending)} — the rest is already live, r refreshes"


def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
    header = render_header(d, view, width)
    pending = set(_pending(d))
    needs = VIEW_SECTIONS.get(view, ())
    if needs and all((s in pending) or (d.get(s) is None) for s in needs):
        # nothing usable for this view yet: say so instead of drawing zeros
        body = [_collecting_line(d)]
    elif view == "overview":
        body = render_overview(d, width)
    elif view == "decks":
        st = d.get("stats") or {}
        body = render_deck_rows(st.get("deck_retention") or [], width, total=st.get("deck_retention_total"))
    elif view == "forecast":
        body = render_forecast_rows(d.get("stats", {}).get("forecast") or [], width)
    elif view == "leeches":
        n = d.get("nudge") or {}
        body = render_leech_rows(n.get("leeches") or [], n.get("retention_alerts") or [], width)
    elif view == "drafts":
        body = render_draft_rows(d.get("drafts") or {}, width)
    elif view == "doctor":
        body = render_doctor_rows(d.get("doctor") or {}, width)
    elif view == "lint":
        body = render_lint_rows(d.get("lint") or {}, width)
    else:
        body = ["unknown view"]
    # REV-001: surface per-section degradation (dash_data emits {\"error\": ...})
    for name in ("nudge", "stats", "doctor", "lint", "drafts"):
        sec = d.get(name)
        if isinstance(sec, dict) and sec.get("error"):
            body = [f"  ! {name}: {sec['error']}"] + body
    if pending and not (needs and all((s in pending) or (d.get(s) is None) for s in needs)):
        body = [_collecting_line(d)] + body
    footer = ["─" * max(20, width - 1),
              "keys: 1-7 views · Tab next · r refresh · j/k scroll · q quit"]
    return header + body + footer


# ---------------------------------------------------------------------------
# curses shell (thin: color + scrolling; rendering stays pure above)
# ---------------------------------------------------------------------------

ACCENT, OK, WARN, BAD, DIM = 214, 114, 221, 203, 245  # xterm-256 palette


def _init_colors(curses) -> None:
    """Set up color pairs with graceful degradation (256 -> 16 -> mono)."""
    if not curses.has_colors():
        return
    curses.start_color()
    try:
        curses.use_default_colors()
        bg = -1
    except Exception:
        bg = curses.COLOR_BLACK
    if curses.COLORS >= 256:
        pairs = [(1, ACCENT, bg), (2, OK, bg), (3, WARN, bg), (4, BAD, bg), (5, DIM, bg)]
    else:  # 16-color fallback: amber->yellow, soft green->green, red stays red
        pairs = [(1, curses.COLOR_YELLOW, bg), (2, curses.COLOR_GREEN, bg),
                 (3, curses.COLOR_YELLOW, bg), (4, curses.COLOR_RED, bg),
                 (5, curses.COLOR_WHITE, bg)]
    for idx, fg, b in pairs:
        curses.init_pair(idx, fg, b)


def _line_style(line: str) -> int:
    """Pick a curses color pair + attribute for a rendered line (prefix-based)."""
    # REV-009 (F1): `curses` is imported inside the shell functions, so the old
    # module-level attribute lookups raised NameError on every styled line — and
    # the per-line `except Exception: pass` in the draw loop swallowed it, leaving
    # the interactive view blank.
    import curses
    s = line.lstrip()
    if s.startswith(("✗", "!")) or "FAIL=" in s or s.startswith("✘"):
        return 4 | curses.A_BOLD
    if s.startswith("⚠"):
        return 3
    if s.startswith("✓") or s.startswith("clean") or s.startswith("inbox clear"):
        return 2
    if s.startswith(("┌", "└", "│", "─")) or s.startswith("▁") or s == "":
        return 5 | curses.A_DIM if s.startswith(("│",)) else 5
    if "◈" in line or (line.startswith(" [") and "]" in line):
        return 1 | curses.A_BOLD
    if s.startswith(("▁", "▂", "▃", "▄", "▅", "▆", "▇", "█")):
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="spool-tui", description="curses dashboard for spool (stdlib curses).")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--screen", default="overview", choices=VIEWS, help="initial view")
    p.add_argument("--print", action="store_true",
                   help="render one frame to stdout and exit (headless/testing)")
    p.add_argument("--no-wait", action="store_true",
                   help="render from the section cache without waiting for slow sections "
                        "(they show as 'collecting'); interactive mode is always non-blocking")
    return p


def main(argv: Optional[list] = None, paths: Optional[Any] = None,
         gateway_factory: Optional[Any] = None) -> int:
    args = build_parser().parse_args(argv)
    paths = paths or default_paths()  # REV-001: injectable for hermetic tests

    def gw() -> Any:
        # REV-002: tests inject a dead-end gateway; never a module global
        return gateway_factory(paths) if gateway_factory else build_gateway(paths)

    store = SectionStore()

    def payload(wait: bool) -> Dict[str, Any]:
        d = store.payload(gw, paths, args.days, wait=wait)
        d.pop("_timings", None)
        d.pop("_computed", None)
        return d

    # FUT-021: --print keeps the complete payload by default (scripts/tests want a full
    # frame); --no-wait and the interactive TUI answer from the cache immediately and let
    # the slow sections land in the background.
    data = payload(wait=args.print and not args.no_wait)
    if args.print:
        width = 110
        for line in render_view(args.screen, data, width):
            print(line)
        return 0
    if not sys.stdout.isatty():
        print("spool-tui: needs a tty — use --print for a headless frame", file=sys.stderr)
        return 2
    import curses
    view_idx = VIEWS.index(args.screen) if args.screen in VIEWS else 0
    threading.Thread(target=lambda: store.warm(gw, paths, args.days), daemon=True).start()

    def run(stdscr):
        import curses as c
        _init_colors(c)

        def refresh() -> None:
            state["data"] = payload(wait=False)   # never blocks: cache + pending

        state = {"idx": view_idx, "data": data, "off": 0}
        try:
            c.curs_set(0)  # REV-001: not all terminals support cursor visibility
        except Exception:
            pass
        while True:
            stdscr.erase()
            h, w = stdscr.getmaxyx()
            lines = render_view(VIEWS[state["idx"]], state["data"], w)
            vis = lines[state["off"]: max(state["off"], h - 2 + state["off"])]  # leave footer row
            for i, line in enumerate(vis[: h - 2]):
                try:
                    attr = _line_style(line)
                    stdscr.addnstr(i, 0, line, w - 1,
                                   c.color_pair(attr & 0xF) | (attr & ~0xF) if attr else c.A_NORMAL)
                except Exception:
                    pass
            # bottom status row: scroll position + total lines
            pos = f" {state['off'] + 1}/{len(lines)} lines · {VIEWS[state['idx']]} "
            try:
                stdscr.addnstr(h - 1, max(0, w - 1 - len(pos)), pos[: w - 1], c.color_pair(5))
            except Exception:
                pass
            stdscr.refresh()
            pending_now = bool(_pending(state["data"]))
            try:
                stdscr.timeout(2000 if pending_now else 10000)
            except Exception:
                pass
            ch = stdscr.getch()
            if ch == -1:            # tick: nothing pressed, just re-read the cache
                state["data"] = payload(wait=False)
                continue
            if ch in (ord("q"), 27):
                break
            elif ch == ord("r"):
                refresh()
            elif ch == ord("\t") or ch == c.KEY_RIGHT:
                state["idx"] = (state["idx"] + 1) % len(VIEWS); state["off"] = 0
            elif ch == c.KEY_LEFT:
                state["idx"] = (state["idx"] - 1) % len(VIEWS); state["off"] = 0
            elif ch in (c.KEY_DOWN, ord("j")):
                state["off"] = min(max(0, len(lines) - (h - 2)), state["off"] + 1)
            elif ch in (c.KEY_UP, ord("k")):
                state["off"] = max(0, state["off"] - 1)
            elif ord("1") <= ch <= ord("9"):
                i = ch - ord("1")
                if i < len(VIEWS):
                    state["idx"] = i; state["off"] = 0

    curses.wrapper(run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
