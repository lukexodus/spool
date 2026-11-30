#!/usr/bin/env python3
"""
tui.py - `spool-tui`: curses dashboard for spool (stdlib-only, loom-tui-style views).

Views: 1 Overview · 2 Decks · 3 Forecast · 4 Leeches · 5 Drafts · 6 Doctor · 7 Lint
Keys: 1-7/Tab switch view · r refresh · q quit. Data comes from the same
dash_data.collect_dashboard payload as the web dashboard. Rendering is split
into pure `render_*` functions (data -> list[str]) so it is unit-testable
headless; the curses loop is a thin shell.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool.core.paths import default_paths
from spool.dash_data import build_gateway, collect_dashboard

VIEWS = ["overview", "decks", "forecast", "leeches", "drafts", "doctor", "lint"]


# ---------------------------------------------------------------------------
# Pure renderers: payload -> lines (unit-tested without curses)
# ---------------------------------------------------------------------------

def _pct(x: Optional[float]) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def render_header(d: Dict[str, Any], view: str, width: int) -> List[str]:
    ts = time.strftime("%H:%M:%S", time.localtime(d.get("generated_at", 0)))
    return [
        f"◈ spool-tui  [{view}]  source={d.get('source')} scheduler={d.get('scheduler')}  {ts}",
        "keys: 1-7 views · Tab next · r refresh · j/k scroll · q quit",
        "─" * max(20, width - 1),
    ]


def render_overview(d: Dict[str, Any], width: int) -> List[str]:
    n = d.get("nudge") or {}
    s = d.get("stats") or {}
    dr = d.get("drafts") or {}
    dc = (d.get("doctor") or {}).get("counts") or {}
    li = (d.get("lint") or {}).get("counts") or {}
    lines = [
        f"DUE {n.get('due', '-')}   NEW {s.get('new_now', '-')}   CARDS {s.get('total_cards', '-')}   "
        f"DRAFTS {dr.get('drafts', 0)}   LEECHES {len(n.get('leeches') or [])}",
        f"DOCTOR pass={dc.get('pass', 0)} warn={dc.get('warn', 0)} fail={dc.get('fail', 0)}   "
        f"LINT err={li.get('error', 0)} warn={li.get('warn', 0)}",
        "",
        "retention vs tier target:",
    ]
    lines += render_deck_rows((s.get("deck_retention") or [])[:10], width)
    lines += ["", "forecast (next days):"]
    lines += render_forecast_rows(s.get("forecast") or [], width)
    return lines


def render_deck_rows(rows: List[Dict[str, Any]], width: int, total: Optional[int] = None) -> List[str]:
    deck_w = max(20, min(44, width - 70))  # REV-001: adapt to terminal width
    note = f"  (showing {len(rows)} of {total})" if total is not None and total > len(rows) else ""
    out = [note, f"  {'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  {'bar':<20} {'AGAIN':>6} {'DUE':>4}"] if note else [
        f"  {'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'REV':>5} {'RET':>6}  {'bar':<20} {'AGAIN':>6} {'DUE':>4}"]
    for r in rows:
        bar = "#" * int(round((r.get("retention") or 0) * 20))
        rev = r.get("reviews", 0)
        ret = _pct(r.get("retention")) if rev else "-"      # REV-001: no reviews -> "-"
        again = _pct(r.get("again_rate")) if rev else "-"
        out.append(
            f"  {r['deck'][:deck_w]:<{deck_w}} {str(r.get('tier') or ''):<10} "
            f"{_pct(r.get('target_retention')):>6} {rev:>5} "
            f"{ret:>6}  {bar:<20} {again:>6} {r.get('due_now', 0):>4}"
        )
    return out


def render_forecast_rows(fc: List[Dict[str, Any]], width: int) -> List[str]:
    out = [f"  {'DAY':<8} {'REVIEWS':>7} {'NEW':>4} {'EST MIN':>7}  bar"]
    mx = max([(f.get("due_reviews", 0) + f.get("due_new", 0)) for f in fc] or [1]) or 1
    for f in fc:
        n = f.get("due_reviews", 0) + f.get("due_new", 0)
        bar = "#" * max(1, int(round(n / mx * 30))) if n else ""
        day = "today" if f.get("day_offset") == 0 else f"+{f.get('day_offset')}d"
        out.append(f"  {day:<8} {f.get('due_reviews', 0):>7} {f.get('due_new', 0):>4} "
                   f"{int(f.get('est_minutes', 0)):>7}  {bar}")
    return out


def render_leech_rows(leeches: List[Dict[str, Any]], alerts: List[Dict[str, Any]], width: int) -> List[str]:
    out = [f"  {'NOTE':>14} {'DECK':<36} {'LAPSES':>6}  PREVIEW"]
    for l in leeches:
        out.append(f"  {l.get('note_id', 0):>14} {str(l.get('deck', ''))[:36]:<36} "
                   f"{l.get('lapses', 0):>6}  {str(l.get('preview', ''))[:60]}")
    out += ["", "retention alerts:"]
    for a in alerts:
        out.append(f"  {str(a.get('deck', ''))[:44]:<44} ret={_pct(a.get('retention'))} target={_pct(a.get('target'))} ({a.get('reviews')} reviews)")
    out += ["", "  leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5)",
            "  diagnose & repair — split / re-cue / contrast card / dual-coding / delete: spool-leech-doctor"]
    return out


def render_draft_rows(dr: Dict[str, Any], width: int) -> List[str]:
    out = [f"  drafts={dr.get('drafts', 0)}  approved-unsynced={dr.get('unsynced_approved', 0)}  files={dr.get('files', 0)}",
           f"  {'FILE':<30} {'#':>3} {'DECK':<24} PREVIEW"]
    for x in dr.get("top") or []:
        out.append(f"  {Path(x['file']).name[:30]:<30} {x['index'] + 1:>3} {str(x.get('deck', ''))[:24]:<24} {str(x.get('preview', ''))[:60]}")
    out.append("  (approve: spool-triage · sync: spool-sync-md — human approval gate)")
    return out


def render_doctor_rows(doc: Dict[str, Any], width: int) -> List[str]:
    c = doc.get("counts") or {}
    out = [f"  PASS={c.get('pass', 0)} WARN={c.get('warn', 0)} FAIL={c.get('fail', 0)} SKIP={c.get('skip', 0)}",
           f"  {'STATUS':<6} {'CHECK':<22} DETAIL"]
    for r in doc.get("results") or []:
        out.append(f"  {r['status'].upper():<6} {r['check_id']:<22} {r.get('detail', '')[:80]}")
    return out


def render_lint_rows(li: Dict[str, Any], width: int) -> List[str]:
    c = li.get("counts") or {}
    out = [f"  errors={c.get('error', 0)} warns={c.get('warn', 0)} over {li.get('cards', 0)} cards in {li.get('files', 0)} files",
           f"  {'SEV':<5} {'RULE':<4} {'FILE':<28} {'#':>3} MESSAGE"]
    for i in li.get("top") or []:
        out.append(f"  {i['severity'].upper():<5} {i['rule']:<4} {Path(i['file']).name[:28]:<28} {i['index'] + 1:>3} {i['message'][:70]}")
    return out


def render_view(view: str, d: Dict[str, Any], width: int) -> List[str]:
    header = render_header(d, view, width)
    if view == "overview":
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
    # REV-001: surface per-section degradation (dash_data emits {"error": ...})
    for name in ("nudge", "stats", "doctor", "lint", "drafts"):
        sec = d.get(name)
        if isinstance(sec, dict) and sec.get("error"):
            body = [f"  ! {name}: {sec['error']}"] + body
    return header + body


# ---------------------------------------------------------------------------
# curses shell (thin; rendering is the pure render_* functions above)
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="spool-tui", description="curses dashboard for spool (stdlib curses).")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--screen", default="overview", choices=VIEWS, help="initial view")
    p.add_argument("--print", action="store_true",
                   help="render one frame to stdout and exit (headless/testing)")
    return p


def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
         gateway_factory: Optional[Any] = None) -> int:
    args = build_parser().parse_args(argv)
    paths = paths or default_paths()  # REV-001: injectable for hermetic tests
    gw = gateway_factory(paths) if gateway_factory else build_gateway(paths)  # REV-002: dead-end gateway in tests
    data = collect_dashboard(gw, paths, days=args.days)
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

    def run(stdscr):
        import curses as c
        def refresh():
            gw2 = gateway_factory(paths) if gateway_factory else build_gateway(paths)
            state["data"] = collect_dashboard(gw2, paths, days=args.days)
            state["off"] = 0
        state = {"idx": view_idx, "data": data, "off": 0}
        try:
            c.curs_set(0)  # REV-001: not all terminals support cursor visibility
        except Exception:
            pass
        while True:
            stdscr.erase()
            h, w = stdscr.getmaxyx()
            lines = render_view(VIEWS[state["idx"]], state["data"], w)
            vis = lines[state["off"]: max(state["off"], h - 1 + state["off"])]  # REV-001: scroll window
            for i, line in enumerate(vis[: h - 1]):
                try:
                    stdscr.addnstr(i, 0, line, w - 1)
                except Exception:
                    pass
            stdscr.refresh()
            ch = stdscr.getch()
            if ch in (ord("q"), 27):
                break
            elif ch == ord("r"):
                refresh()
            elif ch == ord("\t") or ch == c.KEY_RIGHT:
                state["idx"] = (state["idx"] + 1) % len(VIEWS); state["off"] = 0
            elif ch == c.KEY_LEFT:
                state["idx"] = (state["idx"] - 1) % len(VIEWS); state["off"] = 0
            elif ch in (c.KEY_DOWN, ord("j")):
                state["off"] = min(max(0, len(lines) - (h - 1)), state["off"] + 1)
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
