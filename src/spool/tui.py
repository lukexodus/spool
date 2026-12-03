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
import re
import sys
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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
        deck_w = max(20, min(40, width - 51))
        out = [f"{'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'RET':>6} {'AGAIN':>6}  BAR"]
        for r in rows:
            rev = r.get("reviews", 0)
            ret = _pct(r.get("retention")) if rev else "-"      # REV-001: no reviews -> "-"
            again = _pct(r.get("again_rate")) if rev else "-"
            marker = _tier_marker(r, rev)
            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} {str(r.get('tier') or '')[:10]:<10} "
                       f"{_pct(r.get('target_retention')):>6} {ret:>6} {again:>6}  {_bar(r.get('retention'), 12)}{marker}")
    elif width >= 54:
        deck_w = max(18, min(40, width - 39))
        out = [f"{'DECK':<{deck_w}} {'TIER':<10} {'TGT':>6} {'RET':>6}  BAR"]
        for r in rows:
            rev = r.get("reviews", 0)
            ret = _pct(r.get("retention")) if rev else "-"
            out.append(f"{str(r.get('deck', ''))[:deck_w]:<{deck_w}} {str(r.get('tier') or '')[:10]:<10} "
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
        deck_w = max(16, min(34, (width - 28) // 2))
        prev_w = max(16, width - deck_w - 28)
        body.append(f"{'NOTE':>12}  {'DECK':<{deck_w}} {'LAPSES':>6}  PREVIEW")
        for l in leeches:
            body.append(f"{l.get('note_id', 0):>12}  {str(l.get('deck', ''))[:deck_w]:<{deck_w}} "
                         f"{l.get('lapses', 0):>6}  {str(l.get('preview', ''))[:prev_w]}")
    else:
        body.append("no leeches — nothing is eating your thread ✨")
    if alerts:
        alert_w = max(20, min(44, width - 38))
        body += ["", "retention alerts:"]
        for a in alerts:
            body.append(f"⚠ {str(a.get('deck', ''))[:alert_w]:<{alert_w}} ret={_pct(a.get('retention'))} "
                        f"target={_pct(a.get('target'))} ({a.get('reviews')} reviews)")
    lines = _panel("LEECH HOTSPOTS", body, width - 2)
    note = _panel("LAW 5 · LEECH REPAIR",
                  ["leech = card-design/comprehension bug, not learner failure",
                   "(LEARNING-CONSTITUTION Law 5)",
                   "diagnose & repair — split / re-cue / contrast card /",
                   "dual-coding / delete: spool-leech-doctor"], width - 2)
    return lines + note


def render_draft_rows(dr: Dict[str, Any], width: int) -> List[str]:
    body = [f"status=draft {dr.get('drafts', 0)} · approved-unsynced {dr.get('unsynced_approved', 0)} · files {dr.get('files', 0)}"]
    if dr.get("top"):
        file_w = max(16, min(28, (width - 24) // 3))
        deck_w = max(14, min(24, (width - 24) // 4))
        prev_w = max(16, width - file_w - deck_w - 16)
        body += ["", f"{'FILE':<{file_w}} {'#':>3}  {'DECK':<{deck_w}} PREVIEW"]
        for x in dr["top"]:
            body.append(f"{Path(x['file']).name[:file_w]:<{file_w}} {x['index'] + 1:>3}  "
                        f"{str(x.get('deck', ''))[:deck_w]:<{deck_w}} {str(x.get('preview', ''))[:prev_w]}")
    else:
        body += ["", "inbox clear — no drafts waiting"]
    lines = _panel("DRAFT BACKLOG", body, width - 2)
    lines += _panel("HUMAN APPROVAL GATE (CONSTITUTION §1)",
                    ["approve: spool-triage · sync: spool-sync-md",
                     "nothing enters Anki without your review"], width - 2)
    return lines


def render_doctor_rows(doc: Dict[str, Any], width: int) -> List[str]:
    c = doc.get("counts") or {}
    detail_w = max(32, width - 31)
    body = [f"✓ PASS={c.get('pass', 0)}   ⚠ WARN={c.get('warn', 0)}   "
            f"✗ FAIL={c.get('fail', 0)}   · SKIP={c.get('skip', 0)}", ""]
    for r in doc.get("results") or []:
        g = GLYPH.get(str(r.get("status", "")).lower(), "·")
        body.append(f"{g} {r.get('check_id', ''):<22} {str(r.get('detail', ''))[:detail_w]}")
    return _panel("DOCTOR · STACK HEALTH", body, width - 2)


def render_lint_rows(li: Dict[str, Any], width: int) -> List[str]:
    c = li.get("counts") or {}
    fname_w = max(16, min(32, (width - 22) // 3))
    msg_w = max(24, width - fname_w - 20)
    body = [f"✗ errors={c.get('error', 0)}   ⚠ warns={c.get('warn', 0)}   "
            f"over {li.get('cards', 0)} cards in {li.get('files', 0)} files"]
    for i in li.get("top") or []:
        sev = str(i.get("severity", "")).upper()
        g = "✗" if sev == "ERROR" else "⚠"
        body.append(f"{g} {i.get('rule', ''):<4} {Path(i.get('file', '')).name[:fname_w]:<{fname_w}} "
                     f"{i.get('index', 0) + 1:>3}  {str(i.get('message', ''))[:msg_w]}")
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


@dataclass(frozen=True)
class TuiState:
    """Interactive filter, tier, detail-overlay, and scroll state for spool-tui."""

    view_idx: int = 0
    off: int = 0
    filter_query: str = ""
    filter_active: bool = False
    lint_errors_only: bool = False
    tier_filter: str = "all"
    detail_idx: int = 0
    detail_open: bool = False


def available_tiers(data: Dict[str, Any]) -> List[str]:
    """Return sorted distinct tier labels present in deck retention rows."""
    rows = ((data.get("stats") or {}).get("deck_retention")) or []
    tiers = sorted({str(r.get("tier") or "") for r in rows if r.get("tier")})
    return ["all"] + tiers


def cycle_tier(data: Dict[str, Any], current: str) -> str:
    """Advance ``t`` tier filter through ``all`` and discovered tier names."""
    opts = available_tiers(data)
    if current not in opts:
        return "all"
    return opts[(opts.index(current) + 1) % len(opts)]


def apply_view_filters(view: str, d: Dict[str, Any], state: TuiState) -> Dict[str, Any]:
    """Return a filtered shallow copy of ``d`` tailored for ``view`` and ``state``."""
    out = dict(d)
    q = state.filter_query.strip().lower()
    if view in ("overview", "decks"):
        st = dict(d.get("stats") or {})
        rows = list(st.get("deck_retention") or [])
        if state.tier_filter != "all":
            rows = [r for r in rows if str(r.get("tier") or "") == state.tier_filter]
        if q and view == "decks":
            rows = [r for r in rows if q in str(r.get("deck") or "").lower()]
        st["deck_retention"] = rows
        out["stats"] = st
    elif view == "lint":
        li = dict(d.get("lint") or {})
        issues = list(li.get("top") or [])
        if state.lint_errors_only:
            issues = [i for i in issues if str(i.get("severity") or "").lower() == "error"]
        if q:
            issues = [
                i
                for i in issues
                if q in str(i.get("message") or "").lower()
                or q in str(i.get("file") or "").lower()
                or q in str(i.get("rule") or "").lower()
            ]
        li["top"] = issues
        out["lint"] = li
    elif view == "doctor" and q:
        doc = dict(d.get("doctor") or {})
        doc["results"] = [
            r
            for r in (doc.get("results") or [])
            if q in str(r.get("check_id") or "").lower()
            or q in str(r.get("detail") or "").lower()
        ]
        out["doctor"] = doc
    elif view == "leeches" and q:
        nu = dict(d.get("nudge") or {})
        nu["leeches"] = [
            x
            for x in (nu.get("leeches") or [])
            if q in str(x.get("deck") or "").lower()
            or q in str(x.get("preview") or "").lower()
            or q in str(x.get("note_id") or "").lower()
        ]
        out["nudge"] = nu
    elif view == "drafts" and q:
        dr = dict(d.get("drafts") or {})
        dr["top"] = [
            x
            for x in (dr.get("top") or [])
            if q in str(x.get("deck") or "").lower()
            or q in str(x.get("preview") or "").lower()
            or q in str(x.get("file") or "").lower()
        ]
        out["drafts"] = dr
    return out


def detail_candidates(view: str, d: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Return ``(title, detail_text)`` items selectable by ``Enter`` on ``view``."""
    if view == "decks":
        rows = ((d.get("stats") or {}).get("deck_retention")) or []
        return [
            (
                str(r.get("deck") or "Deck"),
                f"tier={r.get('tier') or '-'} target={_pct(r.get('target_retention'))} "
                f"retention={_pct(r.get('retention'))} reviews={r.get('reviews', 0)} due={r.get('due_now', 0)}",
            )
            for r in rows
        ]
    if view == "leeches":
        rows = ((d.get("nudge") or {}).get("leeches")) or []
        return [
            (f"Note {x.get('note_id')} · {x.get('deck')}", f"lapses={x.get('lapses', 0)}\n{x.get('preview', '')}")
            for x in rows
        ]
    if view == "drafts":
        rows = ((d.get("drafts") or {}).get("top")) or []
        return [
            (f"{Path(str(x.get('file', ''))).name} #{x.get('index', 0) + 1}", f"deck={x.get('deck')}\n{x.get('preview', '')}")
            for x in rows
        ]
    if view == "doctor":
        rows = ((d.get("doctor") or {}).get("results")) or []
        return [
            (f"{r.get('check_id')} [{str(r.get('status', '')).upper()}]", str(r.get("detail") or ""))
            for r in rows
        ]
    if view == "lint":
        rows = ((d.get("lint") or {}).get("top")) or []
        return [
            (
                f"{r.get('rule')} [{str(r.get('severity', '')).upper()}] {Path(str(r.get('file', ''))).name}:{r.get('index', 0) + 1}",
                str(r.get("message") or ""),
            )
            for r in rows
        ]
    return []


def build_detail_overlay(title: str, text: str, width: int) -> List[str]:
    """Render a bordered detail modal panel clamped cleanly to ``width``."""
    max_w = max(24, width - 6)
    wrapped: List[str] = []
    for raw_line in text.splitlines() or [""]:
        s = raw_line
        while len(s) > max_w:
            wrapped.append(s[:max_w])
            s = s[max_w:]
        wrapped.append(s)
    wrapped.extend(["", "Esc: close detail"])
    return _panel(f"DETAIL · {title[: max(8, max_w - 10)]}", wrapped, max(28, width - 2))


def render_view(view: str, d: Dict[str, Any], width: int, state: Optional[TuiState] = None) -> List[str]:
    eff = apply_view_filters(view, d, state) if state is not None else d
    header = render_header(eff, view, width)
    pending = set(_pending(eff))
    needs = VIEW_SECTIONS.get(view, ())
    if needs and all((s in pending) or (eff.get(s) is None) for s in needs):
        # nothing usable for this view yet: say so instead of drawing zeros
        body = [_collecting_line(eff)]
    elif view == "overview":
        body = render_overview(eff, width)
    elif view == "decks":
        st = eff.get("stats") or {}
        body = render_deck_rows(st.get("deck_retention") or [], width, total=st.get("deck_retention_total"))
    elif view == "forecast":
        body = render_forecast_rows(eff.get("stats", {}).get("forecast") or [], width)
    elif view == "leeches":
        n = eff.get("nudge") or {}
        body = render_leech_rows(n.get("leeches") or [], n.get("retention_alerts") or [], width)
    elif view == "drafts":
        body = render_draft_rows(eff.get("drafts") or {}, width)
    elif view == "doctor":
        body = render_doctor_rows(eff.get("doctor") or {}, width)
    elif view == "lint":
        body = render_lint_rows(eff.get("lint") or {}, width)
    else:
        body = ["unknown view"]
    # REV-001: surface per-section degradation (dash_data emits {\"error\": ...})
    for name in ("nudge", "stats", "doctor", "lint", "drafts"):
        sec = eff.get(name)
        if isinstance(sec, dict) and sec.get("error"):
            body = [f"  ! {name}: {sec['error']}"] + body
    if state is not None:
        tags: List[str] = []
        if state.filter_active:
            tags.append(f"filter=/{state.filter_query}_")
        elif state.filter_query:
            tags.append(f"filter={state.filter_query}")
        if view in ("overview", "decks") and state.tier_filter != "all":
            tags.append(f"tier={state.tier_filter}")
        if view == "lint" and state.lint_errors_only:
            tags.append("errors-only")
        if tags:
            body = [f"  [{' · '.join(tags)}]"[: max(20, width - 1)]] + body
    if pending and not (needs and all((s in pending) or (eff.get(s) is None) for s in needs)):
        body = [_collecting_line(eff)] + body
    full_keys = "keys: 1-7 views · Tab next · / filter · e err · t tier · Enter detail · r refresh · q quit"
    short_keys = "keys: 1-7 views · Tab · / · e · t · Enter · q"
    keys_line = full_keys if len(full_keys) <= max(20, width - 1) else short_keys[: max(20, width - 1)]
    footer = ["─" * max(20, width - 1), keys_line]
    clamped = [ln.rstrip()[: max(1, width)] for ln in header + body + footer]
    return clamped


def layout_frame(
    lines: List[str],
    height: int,
    width: int,
    off: int,
    overlay: Optional[List[str]] = None,
) -> Tuple[List[str], List[str], List[str], int]:
    """Pin 3-line header and 2-line footer while scrolling only the body slice."""
    del width
    header = lines[:3] if len(lines) >= 3 else lines
    footer = lines[-2:] if len(lines) >= 5 else []
    body = overlay if overlay is not None else (lines[3:-2] if len(lines) >= 5 else lines[3:])
    avail = max(1, height - len(header) - len(footer))
    max_off = max(0, len(body) - avail)
    clamped_off = max(0, min(off, max_off))
    vis_body = body[clamped_off : clamped_off + avail]
    return header, vis_body, footer, clamped_off


# ---------------------------------------------------------------------------
# curses shell (thin: color + scrolling; rendering stays pure above)
# ---------------------------------------------------------------------------

ACCENT, OK, WARN, BAD, DIM = 214, 114, 221, 203, 245  # xterm-256 palette
STYLE_NORMAL, STYLE_ACCENT_BOLD, STYLE_OK, STYLE_WARN, STYLE_BAD_BOLD, STYLE_DIM = range(6)

_OK_TOKEN_RE = re.compile(
    r"(?:✗\s*)?\b(?:FAIL|errors)=0\b|(?:⚠\s*)?\b(?:WARN|warns)=0\b|\bPASS\b|✓"
)
_NONZERO_BAD_RE = re.compile(
    r"(?:✗\s*)?\b(?:FAIL|errors)=[1-9]\d*\b|✗(?!\s*(?:FAIL|errors)=0\b)(?:\s*[1-9]\d*)?"
)
_NONZERO_WARN_RE = re.compile(
    r"(?:⚠\s*)?\b(?:WARN|warns)=[1-9]\d*\b|⚠(?!\s*(?:WARN|warns)=0\b)(?:\s*[1-9]\d*)?"
)


def _token_style(text: str) -> List[Tuple[str, int]]:
    """Colorize semantic status tokens inside a single line slice without false positives."""
    spans: List[Tuple[str, int]] = []
    pos = 0
    combined = re.compile(f"({_OK_TOKEN_RE.pattern})|({_NONZERO_BAD_RE.pattern})|({_NONZERO_WARN_RE.pattern})")
    for m in combined.finditer(text):
        if m.start() > pos:
            spans.append((text[pos : m.start()], STYLE_NORMAL))
        if m.group(1):
            spans.append((m.group(0), STYLE_OK))
        elif m.group(2):
            spans.append((m.group(0), STYLE_BAD_BOLD))
        else:
            spans.append((m.group(0), STYLE_WARN))
        pos = m.end()
    if pos < len(text):
        spans.append((text[pos:], STYLE_NORMAL))
    return spans or [("", STYLE_NORMAL)]


def style_line_spans(line: str) -> List[Tuple[str, int]]:
    """Split a rendered TUI line into ``(segment, style_id)`` spans for curses drawing."""
    if not line:
        return [("", STYLE_NORMAL)]
    s = line.lstrip()
    if s.startswith("┌─"):
        end_title = line.find("─┐")
        split_at = line.find(" ", 3)
        if split_at != -1:
            return [("┌─ ", STYLE_DIM), (line[3:].rstrip("─┐ "), STYLE_ACCENT_BOLD), (" " + line[len(line.rstrip("─┐ ")):], STYLE_DIM)] if end_title != -1 else [(line, STYLE_ACCENT_BOLD)]
        return [(line, STYLE_DIM)]
    if s.startswith(("└", "─")) or s.startswith("▁"):
        return [(line, STYLE_DIM)]
    if line.startswith("│ ") and line.endswith(" │"):
        inner = line[2:-2]
        return [("│ ", STYLE_DIM)] + _token_style(inner) + [(" │", STYLE_DIM)]
    if "◈" in line or (line.startswith(" [") and "]" in line):
        return [(line, STYLE_ACCENT_BOLD)]
    if s.startswith(("!", "✗", "✘")) or (s.startswith("  !")):
        return [(line, STYLE_BAD_BOLD)]
    if s.startswith(("clean", "inbox clear")):
        return [(line, STYLE_OK)]
    if s.startswith(("▁", "▂", "▃", "▄", "▅", "▆", "▇", "█")):
        return [(line, STYLE_ACCENT_BOLD)]
    return _token_style(line)


def _line_style(line: str) -> int:
    """Pick a single curses color pair + attribute for a rendered line cleanly."""
    import curses
    s = line.lstrip()
    if s.startswith(("✗", "!", "✘")) or _NONZERO_BAD_RE.search(s):
        return 4 | curses.A_BOLD
    if s.startswith("⚠") or _NONZERO_WARN_RE.search(s):
        return 3
    if s.startswith("✓") or s.startswith("clean") or s.startswith("inbox clear"):
        return 2
    if s.startswith(("┌", "└", "─")) or s.startswith("▁") or s == "":
        return 5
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

        style_attrs = {
            STYLE_NORMAL: c.A_NORMAL,
            STYLE_ACCENT_BOLD: c.color_pair(1) | c.A_BOLD,
            STYLE_OK: c.color_pair(2),
            STYLE_WARN: c.color_pair(3),
            STYLE_BAD_BOLD: c.color_pair(4) | c.A_BOLD,
            STYLE_DIM: c.color_pair(5),
        }

        def refresh() -> None:
            nonlocal live_data
            live_data = payload(wait=False)   # never blocks: cache + pending

        def draw_line(row: int, text: str, max_w: int) -> None:
            col = 0
            for seg, st_id in style_line_spans(text):
                if col >= max_w:
                    break
                piece = seg[: max_w - col]
                if not piece:
                    continue
                try:
                    stdscr.addnstr(row, col, piece, max_w - col, style_attrs.get(st_id, c.A_NORMAL))
                except Exception:
                    pass
                col += len(piece)

        live_data = data
        tui_state = TuiState(view_idx=view_idx)
        try:
            c.curs_set(0)  # REV-001: not all terminals support cursor visibility
        except Exception:
            pass
        while True:
            stdscr.erase()
            h, w = stdscr.getmaxyx()
            active_view = VIEWS[tui_state.view_idx]
            lines = render_view(active_view, live_data, w, state=tui_state)
            overlay: Optional[List[str]] = None
            if tui_state.detail_open:
                cands = detail_candidates(active_view, apply_view_filters(active_view, live_data, tui_state))
                if cands:
                    title, body_txt = cands[min(tui_state.detail_idx, len(cands) - 1)]
                    overlay = build_detail_overlay(title, body_txt, w)
                else:
                    overlay = build_detail_overlay(active_view, "No detail rows under current filter.", w)
            hdr, vis_body, ftr, new_off = layout_frame(lines, h, w, tui_state.off, overlay=overlay)
            tui_state = replace(tui_state, off=new_off)

            row_idx = 0
            for ln in hdr:
                draw_line(row_idx, ln, w - 1)
                row_idx += 1
            for ln in vis_body:
                if row_idx >= h - len(ftr):
                    break
                draw_line(row_idx, ln, w - 1)
                row_idx += 1
            for idx, ln in enumerate(ftr):
                draw_line(max(0, h - len(ftr) + idx), ln, w - 1)

            pos = f" {tui_state.off + 1}/{max(1, len(lines))} · {active_view} "
            try:
                stdscr.addnstr(h - 1, max(0, w - 1 - len(pos)), pos[: max(1, w - 1)], c.color_pair(5))
            except Exception:
                pass
            stdscr.refresh()
            pending_now = bool(_pending(live_data))
            try:
                stdscr.timeout(2000 if pending_now else 10000)
            except Exception:
                pass
            ch = stdscr.getch()
            if ch == -1:            # tick: nothing pressed, just re-read the cache
                live_data = payload(wait=False)
                continue
            if tui_state.filter_active:
                if ch in (27,):
                    tui_state = replace(tui_state, filter_active=False, filter_query="", off=0)
                elif ch in (10, 13, c.KEY_ENTER):
                    tui_state = replace(tui_state, filter_active=False)
                elif ch in (c.KEY_BACKSPACE, 127, 8):
                    tui_state = replace(tui_state, filter_query=tui_state.filter_query[:-1], off=0)
                elif 32 <= ch <= 126:
                    tui_state = replace(tui_state, filter_query=tui_state.filter_query + chr(ch), off=0)
                continue
            if ch in (10, 13, c.KEY_ENTER):
                tui_state = replace(tui_state, detail_open=not tui_state.detail_open, detail_idx=tui_state.off)
            elif ch == 27:
                if tui_state.detail_open:
                    tui_state = replace(tui_state, detail_open=False)
                elif tui_state.filter_query:
                    tui_state = replace(tui_state, filter_query="", off=0)
                else:
                    break
            elif ch == ord("q"):
                break
            elif ch == ord("/"):
                tui_state = replace(tui_state, filter_active=True, off=0)
            elif ch == ord("e"):
                tui_state = replace(tui_state, lint_errors_only=not tui_state.lint_errors_only, off=0)
            elif ch == ord("t"):
                tui_state = replace(tui_state, tier_filter=cycle_tier(live_data, tui_state.tier_filter), off=0)
            elif ch == ord("r"):
                refresh()
            elif ch == ord("\t") or ch == c.KEY_RIGHT:
                tui_state = replace(tui_state, view_idx=(tui_state.view_idx + 1) % len(VIEWS), off=0, detail_open=False)
            elif ch == c.KEY_LEFT:
                tui_state = replace(tui_state, view_idx=(tui_state.view_idx - 1) % len(VIEWS), off=0, detail_open=False)
            elif ch in (c.KEY_DOWN, ord("j")):
                tui_state = replace(tui_state, off=tui_state.off + 1)
            elif ch in (c.KEY_UP, ord("k")):
                tui_state = replace(tui_state, off=max(0, tui_state.off - 1))
            elif ord("1") <= ch <= ord("9"):
                i = ch - ord("1")
                if i < len(VIEWS):
                    tui_state = replace(tui_state, view_idx=i, off=0, detail_open=False)

    curses.wrapper(run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
