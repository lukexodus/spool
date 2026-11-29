#!/usr/bin/env python3
"""
nudge.py - `spool-nudge` (FUT-010): compact JSON for the Omarchy bar widget.

Extends the old `anki-due --json` payload with predicted-lapse warnings
(leech hotspots) and retention alerts (decks running below their FSRS tier
target), all computed read-only via spool.core. The bar widget polls this
instead of plain `anki-due --json`.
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

from spool import stats
from spool.core import output
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths

#: a deck is "alerting" when its retention is this far below target
ALERT_MARGIN = 0.05
MIN_REVIEWS_FOR_ALERT = 50


def build_nudge(
    gateway: AnkiGateway,
    days: int = 30,
    leech_min_lapses: int = 3,
    leech_limit: int = 5,
    alert_margin: float = ALERT_MARGIN,
    min_reviews: int = MIN_REVIEWS_FOR_ALERT,
) -> Dict[str, Any]:
    channel = gateway.channel
    due = gateway.due_summary()
    out: Dict[str, Any] = {
        "source": channel,
        "generated_at": int(time.time()),
        "due": due.get("total_due", 0),
        "running": channel == "ankiconnect",
        "leeches": [],
        "retention_alerts": [],
    }
    if channel == "none":
        return out

    out["leeches"] = gateway.leech_notes(min_lapses=leech_min_lapses, limit=leech_limit)

    revlog = gateway.revlog(days=days)
    cards = gateway.cards()
    decks = gateway.decks()
    due_counts = gateway.due_counts()
    rows = stats.compute_deck_retention(revlog, cards, decks, due_counts)
    alerts: List[Dict[str, Any]] = []
    for d in rows:
        if d.target_retention is None or d.reviews < min_reviews:
            continue
        if d.retention < d.target_retention - alert_margin:
            alerts.append({
                "deck": d.deck, "tier": d.tier,
                "retention": round(d.retention, 4),
                "target": d.target_retention,
                "reviews": d.reviews,
            })
    alerts.sort(key=lambda a: (a["retention"] - a["target"]))
    out["retention_alerts"] = alerts[:10]
    out["window_days"] = days
    return out


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-nudge",
        description="Compact due + leech + retention-alert JSON for the Omarchy bar widget (FUT-010).",
    )
    p.add_argument("--days", type=int, default=30, help="revlog window for retention alerts (default 30)")
    p.add_argument("--leech-limit", type=int, default=5)
    p.add_argument("--json", action="store_true", help="emit JSON (default when stdout is not a tty)")
    p.add_argument("--db", default=None, help="override collection.anki2 path")
    p.add_argument("--url", default=None, help="override AnkiConnect base URL")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths = default_paths()
    gateway = AnkiGateway(
        paths=paths,
        base_url=args.url or "http://127.0.0.1:8765",
        db_path=Path(args.db).expanduser() if args.db else None,
    )
    nudge = build_nudge(gateway, days=max(1, args.days), leech_limit=max(1, args.leech_limit))
    if args.json or not sys.stdout.isatty():
        output.print_json(nudge)
    else:
        print(f"due: {nudge['due']}  source: {nudge['source']}")
        if nudge["leeches"]:
            print(f"leeches ({len(nudge['leeches'])}):")
            for l in nudge["leeches"]:
                print(f"  ⚠ {l['deck']} lapses={l['lapses']} — {l['preview'][:60]}")
        if nudge["retention_alerts"]:
            print("retention alerts:")
            for a in nudge["retention_alerts"]:
                print(f"  ⚠ {a['deck']}: {a['retention']:.0%} vs target {a['target']:.0%} ({a['reviews']} reviews)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
