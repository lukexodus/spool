#!/usr/bin/env python3
"""
stats.py - `spool-stats` (FUT-006): FSRS analytics & retention telemetry.

Read-only. Reports true retention per deck/tier from `revlog` (SQLite channel),
daily review-time forecast, and leech hotspots. Built entirely on `spool.core`
(see docs/specs/phase4-core-architecture.md) — pure computation is separated
from IO so it is unit-testable with a fixture DB.

Retention semantics: window = revlog rows of type=1 (review). retention =
share with ease >= 2 (Hard/Good/Easy pass; Again fails). again_rate = share
with ease == 1. avg_time_ms averages all revlog rows in the window.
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
from typing import Any, Dict, List, Optional

from spool.core import output, tiers
from spool.core.anki_gateway import AnkiGateway
from spool.core.models import (
    CardRow,
    DeckRetention,
    DeckRow,
    ForecastDay,
    LeechHotspot,
    RevlogRow,
    StatsReport,
)
from spool.core.paths import Paths, default_paths


# ---------------------------------------------------------------------------
# Pure computation (no IO) — unit-tested directly
# ---------------------------------------------------------------------------

def compute_deck_retention(
    revlog: List[RevlogRow],
    cards: List[CardRow],
    decks: List[DeckRow],
    due_counts: Dict[int, Dict[str, Any]],
    deck_filter: str = "",
) -> List[DeckRetention]:
    """Aggregate revlog review rows per deck into retention stats."""
    deck_by_id = {d.id: d.name for d in decks}
    deck_of_card = {c.id: c.did for c in cards}
    filt = deck_filter.lower()

    # per-deck accumulators: [reviews, passed, again, total_time_ms, all_rows]
    acc: Dict[int, List[float]] = {}
    all_time_ms = 0
    all_rows = 0
    for row in revlog:
        all_rows += 1
        all_time_ms += row.time_ms
        did = deck_of_card.get(row.cid)
        if did is None:
            continue
        if row.type == 1:  # review rows drive retention
            bucket = acc.setdefault(did, [0.0, 0.0, 0.0, 0.0, 0.0])
            bucket[0] += 1
            if row.passed:
                bucket[1] += 1
            if row.ease == 1:
                bucket[2] += 1
            bucket[3] += row.time_ms

    # F11 (round-8): pre-aggregate once — the old `sum(1 for c in cards ...)` was
    # O(decks x cards) per poll on the dashboard/TUI hot path
    cards_per_deck: Dict[int, int] = {}
    for c in cards:
        cards_per_deck[c.did] = cards_per_deck.get(c.did, 0) + 1

    out: List[DeckRetention] = []
    for did, name in deck_by_id.items():
        if filt and filt not in name.lower():
            continue
        counts = due_counts.get(did, {"due": 0, "total": 0})
        n_cards = cards_per_deck.get(did, 0)
        reviews, passed, again, rtime, _ = acc.get(did, [0.0, 0.0, 0.0, 0.0, 0.0])
        out.append(
            DeckRetention(
                deck=name,
                tier=tiers.tier_for_deck(name),
                target_retention=tiers.target_retention(name),
                reviews=int(reviews),
                retention=(passed / reviews) if reviews else 0.0,
                again_rate=(again / reviews) if reviews else 0.0,
                avg_time_ms=(rtime / reviews) if reviews else 0.0,
                cards=n_cards,
                due_now=counts.get("due", 0),
            )
        )
    out.sort(key=lambda d: (-d.reviews, d.deck.lower()))
    return out


def compute_forecast(
    forecast_map: Dict[int, Dict[str, int]],
    avg_review_ms: float,
    horizon_days: int,
) -> List[ForecastDay]:
    out: List[ForecastDay] = []
    for off in range(0, horizon_days + 1):
        cell = forecast_map.get(off, {"reviews": 0, "new": 0})
        reviews = cell["reviews"]
        new = cell["new"]
        out.append(
            ForecastDay(
                day_offset=off,
                due_reviews=reviews,
                due_new=new,
                est_minutes=((reviews + new) * avg_review_ms) / 60000.0,
            )
        )
    return out


def overall_avg_ms(revlog: List[RevlogRow]) -> float:
    if not revlog:
        return 0.0
    return sum(r.time_ms for r in revlog) / len(revlog)


# ---------------------------------------------------------------------------
# IO: build a StatsReport through the gateway
# ---------------------------------------------------------------------------

def build_report(
    gateway: AnkiGateway,
    days: int = 90,
    horizon_days: int = 7,
    deck_filter: str = "",
    min_lapses: int = 3,
    leech_limit: int = 15,
) -> StatsReport:
    channel = gateway.channel
    if channel == "none":
        return StatsReport(
            source="none", scheduler="unknown", generated_at=int(time.time()),
            window_days=days, total_cards=0, due_now=0, new_now=0, avg_review_ms=0.0,
        )

    revlog = gateway.revlog(days=days)
    cards = gateway.cards()
    decks = gateway.decks()
    due_counts = gateway.due_counts()
    forecast_map = gateway.forecast(horizon_days=horizon_days)
    avg_ms = overall_avg_ms(revlog)

    due_now = sum(c["due"] for c in due_counts.values())
    new_now = sum(c["new"] for c in due_counts.values())

    return StatsReport(
        source=channel,
        scheduler=gateway.scheduler(),
        generated_at=int(time.time()),
        window_days=days,
        total_cards=len(cards),
        due_now=due_now,
        new_now=new_now,
        avg_review_ms=avg_ms,
        deck_retention=compute_deck_retention(revlog, cards, decks, due_counts, deck_filter),
        forecast=compute_forecast(forecast_map, avg_ms, horizon_days),
        leeches=[
            # REV-008 (F1): fetch_leech_notes now also carries `flds` for legacy
            # consumers — filter to the dataclass's own fields at the unpack site
            LeechHotspot(**{k: v for k, v in n.items() if k in LeechHotspot.__dataclass_fields__})
            for n in gateway.leech_notes(min_lapses=min_lapses, limit=leech_limit)
        ],
    )


# ---------------------------------------------------------------------------
# Human rendering
# ---------------------------------------------------------------------------

def render_human(report: StatsReport, top: int = 15) -> str:
    lines: List[str] = []
    lines.append("== Spool Stats ==")
    lines.append(
        f"source: {report.source}   scheduler: {report.scheduler}   "
        f"window: last {report.window_days}d   generated: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(report.generated_at))}"
    )
    lines.append(
        f"cards: {report.total_cards}   due now: {report.due_now} (+{report.new_now} new)   "
        f"avg review time: {report.avg_review_ms / 1000:.1f}s"
    )
    lines.append("")

    lines.append("-- Retention by deck (review rows, ease>=2 = pass) --")
    rows = []
    for d in report.deck_retention[:top]:
        target = f"{d.target_retention:.0%}" if d.target_retention is not None else "-"
        delta = ""
        if d.target_retention is not None and d.reviews >= 20:
            diff = d.retention - d.target_retention
            delta = f"{'+' if diff >= 0 else ''}{diff:.1%}"
        rows.append([
            d.deck, d.tier or "-", target, str(d.reviews),
            f"{d.retention:.1%}" if d.reviews else "-",
            f"{d.again_rate:.1%}" if d.reviews else "-",
            delta or "-",
            f"{d.avg_time_ms / 1000:.1f}s" if d.reviews else "-",
            str(d.due_now),
        ])
    lines.append(output.render_table(
        ["DECK", "TIER", "TARGET", "REVIEWS", "RETENTION", "AGAIN", "VS TARGET", "AVG TIME", "DUE"],
        rows,
        aligns=["l", "l", "r", "r", "r", "r", "r", "r", "r"],
    ))
    if len(report.deck_retention) > top:
        lines.append(f"... {len(report.deck_retention) - top} more decks (use --json for all)")
    lines.append("")

    # REV-006: guard empty forecast (source=none showed "next -1d")
    lines.append(f"-- Review workload forecast (next {max(0, len(report.forecast) - 1)}d) --" if report.forecast
                 else "-- Review workload forecast (no data) --")
    lines.append(output.render_table(
        ["DAY", "REVIEWS", "NEW", "EST MIN"],
        [[("today" if f.day_offset == 0 else f"+{f.day_offset}d"), str(f.due_reviews),
          str(f.due_new), f"{f.est_minutes:.0f}"] for f in report.forecast],
        aligns=["l", "r", "r", "r"],
    ))
    lines.append("")

    lines.append("-- Leech hotspots (lapses / tag:leech) --")
    if report.leeches:
        lines.append(output.render_table(
            ["NOTE", "DECK", "LAPSES", "PREVIEW"],
            [[str(l.note_id), l.deck, str(l.lapses), l.preview[:80]] for l in report.leeches],
            aligns=["r", "l", "r", "l"],
        ))
    else:
        lines.append("(none)")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-stats",
        description="FSRS retention telemetry: per-deck true retention, workload forecast, leech hotspots (read-only).",
    )
    p.add_argument("--days", type=int, default=90, help="revlog window in days (default 90)")
    p.add_argument("--horizon", type=int, default=7, help="forecast horizon in days (default 7)")
    p.add_argument("--deck", default="", help="substring filter on deck name")
    p.add_argument("--top", type=int, default=15, help="max decks in human table (default 15)")
    p.add_argument("--min-lapses", type=int, default=3, help="leech threshold (default 3)")
    p.add_argument("--json", action="store_true", help="emit JSON instead of a human table")
    p.add_argument("--db", default=None, help="override collection.anki2 path")
    p.add_argument("--url", default=None, help="override AnkiConnect base URL")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths: Paths = default_paths()
    from pathlib import Path
    gateway = AnkiGateway(
        paths=paths,
        base_url=args.url or "http://127.0.0.1:8765",
        db_path=Path(args.db).expanduser() if args.db else None,
    )
    report = build_report(
        gateway,
        days=max(1, args.days),
        horizon_days=max(0, args.horizon),
        deck_filter=args.deck,
        min_lapses=max(1, args.min_lapses),
    )
    if args.json:
        output.print_json(report.to_dict())
    else:
        print(render_human(report, top=max(1, args.top)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
