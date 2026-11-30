#!/usr/bin/env python3
"""
dash_data.py - shared data layer for `spool-dashboard` (web) and `spool-tui` (curses).

Aggregates every spool telemetry source into ONE JSON-able dict via spool.core:
nudge (due/leeches/alerts), stats (retention/forecast), doctor checks, lint,
draft backlog. Pure aggregation over gateway + modules — unit-testable with a
fixture DB. Both UIs render from this single payload.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool import lint, nudge, stats
from spool.core.anki_gateway import AnkiGateway
from spool.core.checks import CheckContext, run_checks
from spool.core.paths import Paths, default_paths


def collect_drafts(paths: Paths, limit: int = 20) -> Dict[str, Any]:
    """md-only draft backlog (cheap; full pull classification is too slow live)."""
    from spool import sync_md
    files = sync_md.collect_target_files(paths.scan_roots_str)
    drafts: List[Dict[str, Any]] = []
    unsynced = 0
    approved = 0
    for f in files:
        try:
            meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            continue  # REV-001: unreadable/invalid file degrades to skip, not section failure
        for i, raw in enumerate(sync_md.split_card_blocks(body)):
            card = sync_md.parse_card_block(raw, i, meta)
            if card.status == "draft":
                drafts.append({"file": str(f), "index": i, "deck": card.deck,
                               "preview": card.body[:120].replace("\n", " ")})
            elif card.status == "approved":
                approved += 1
                if card.anki_id is None:
                    unsynced += 1
    return {"files": len(files), "drafts": len(drafts), "approved": approved,
            "unsynced_approved": unsynced, "top": drafts[:limit]}


def collect_dashboard(
    gateway: AnkiGateway,
    paths: Paths,
    days: int = 30,
    horizon: int = 7,
    top: int = 30,
    lint_issues: int = 15,
) -> Dict[str, Any]:
    """One payload for both UIs. Never raises — every section degrades to source:'none'."""
    try:
        source = gateway.channel
    except Exception:  # REV-002: channel detection itself must not break never-raises
        source = "none"
    out: Dict[str, Any] = {
        "generated_at": int(time.time()),
        "source": source,
        "scheduler": "unknown",
        "tiers": {},
    }
    from spool.core import tiers
    out["tiers"] = tiers.tier_targets()

    try:
        out["scheduler"] = gateway.scheduler()
    except Exception:
        pass

    try:
        out["nudge"] = nudge.build_nudge(gateway, days=days)
    except Exception as exc:
        out["nudge"] = {"source": source, "due": 0, "leeches": [],
                        "retention_alerts": [], "error": str(exc)}

    try:
        rep = stats.build_report(gateway, days=days, horizon_days=horizon)
        out["stats"] = {
            "total_cards": rep.total_cards, "due_now": rep.due_now, "new_now": rep.new_now,
            "avg_review_ms": round(rep.avg_review_ms, 1),
            "deck_retention": [d.to_dict() for d in rep.deck_retention[:top]],
            "deck_retention_total": len(rep.deck_retention),
            "forecast": [f.to_dict() for f in rep.forecast],
        }
    except Exception as exc:
        out["stats"] = {"error": str(exc), "deck_retention": [], "forecast": []}

    try:
        ctx = CheckContext(paths=paths, gateway=gateway,
                           extra={"scan_roots": paths.scan_roots_str})
        from spool import doctor
        rep = run_checks(doctor.REGISTRY, ctx)
        out["doctor"] = rep.to_dict()
    except Exception as exc:
        out["doctor"] = {"counts": {}, "results": [], "error": str(exc)}

    try:
        lr = lint.lint_paths(paths.scan_roots_str)
        out["lint"] = {"counts": lr.counts(), "files": lr.files_scanned,
                       "cards": lr.cards_scanned,
                       "top": [i.to_dict() for i in lr.issues[:lint_issues]]}
    except Exception as exc:
        out["lint"] = {"counts": {"error": 0, "warn": 0}, "top": [], "error": str(exc)}

    try:
        out["drafts"] = collect_drafts(paths)
    except Exception as exc:
        out["drafts"] = {"drafts": 0, "error": str(exc)}

    return out


def build_gateway(paths: Optional[Paths] = None, url: str = "http://127.0.0.1:8765",
                  db_path: Optional[Path] = None) -> AnkiGateway:
    paths = paths or default_paths()
    return AnkiGateway(paths=paths, base_url=url,
                       db_path=db_path or paths.collection_db, live_timeout=1.5)
