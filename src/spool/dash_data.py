#!/usr/bin/env python3
"""dash_data.py - shared data layer for `spool-dashboard` (web) and `spool-tui` (curses).

Aggregates every spool telemetry source into ONE JSON-able dict via spool.core:
nudge (due/leeches/alerts), stats (retention/forecast), doctor checks, lint,
draft backlog. Pure aggregation over gateway + modules — unit-testable with a
fixture DB. Both UIs render from this single payload.

FUT-019: the sections are declared once here (name, TTL, cost class) so the
dashboard can cache each one independently instead of recomputing the whole
payload — see `SECTIONS`. `collect_dashboard` still builds the complete payload
in one pass (TUI, CLI, tests, `GET /api/data` without `fast=1`).
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from spool import lint, nudge, stats
from spool.core.anki_gateway import AnkiGateway
from spool.core.checks import CheckContext, run_checks
from spool.core.paths import Paths, default_paths


def collect_drafts(paths: Paths, limit: int = 20, scan=None) -> Dict[str, Any]:
    """md-only draft backlog (cheap; full pull classification is too slow live)."""
    from spool import sync_md
    files = sync_md.collect_target_files(paths.scan_roots_str, scan=scan)
    drafts: List[Dict[str, Any]] = []
    unsynced = 0
    approved = 0
    for f in files:
        if scan is not None:                   # FUT-020: reuse the shared parse
            got = scan.parsed(f)
            if got is None:
                continue
            cards = scan.cards(f)
        else:
            try:
                meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                continue  # REV-001: unreadable/invalid file degrades to skip, not section failure
            cards = [sync_md.parse_card_block(raw, i, meta)
                     for i, raw in enumerate(sync_md.split_card_blocks(body))]
        for i, card in enumerate(cards):
            if card.status == "draft":
                drafts.append({"file": str(f), "index": i, "deck": card.deck,
                               "preview": card.body[:120].replace("\n", " ")})
            elif card.status == "approved":
                approved += 1
                if card.anki_id is None:
                    unsynced += 1
    return {"files": len(files), "drafts": len(drafts), "approved": approved,
            "unsynced_approved": unsynced, "top": drafts[:limit]}


# ---------- sections (FUT-019) ----------
# `ttl` is how long a computed value counts as fresh. Long TTLs belong to sources that
# are expensive and change slowly (doctor probes AnkiConnect/add-ons, lint + drafts walk
# every .cards.md); short TTLs to live counts the page polls for.
# `cheap` sections may be computed inline on a cold fast-path request; expensive ones are
# returned as `pending` and filled by a background refresh.
@dataclass(frozen=True)
class Section:
    name: str
    ttl: float
    cheap: bool
    fn: Callable[[AnkiGateway, Paths, int, str, Any], Any]

    def compute(self, gateway: AnkiGateway, paths: Paths, days: int, source: str,
                scan: Any = None) -> Any:
        return self.fn(gateway, paths, days, source, scan)


def _sec_tiers(gateway: AnkiGateway, paths: Paths, days: int, source: str,
               scan: Any = None) -> Any:
    from spool.core import tiers
    return tiers.tier_targets()


def _sec_scheduler(gateway: AnkiGateway, paths: Paths, days: int, source: str,
                   scan: Any = None) -> Any:
    return gateway.scheduler()


def _sec_nudge(gateway: AnkiGateway, paths: Paths, days: int, source: str,
               scan: Any = None) -> Any:
    return nudge.build_nudge(gateway, days=days)


def _sec_stats(gateway: AnkiGateway, paths: Paths, days: int, source: str,
               scan: Any = None) -> Any:
    rep = stats.build_report(gateway, days=days, horizon_days=7)
    return {
        "total_cards": rep.total_cards, "due_now": rep.due_now, "new_now": rep.new_now,
        "avg_review_ms": round(rep.avg_review_ms, 1),
        "deck_retention": [d.to_dict() for d in rep.deck_retention],
        "deck_retention_total": len(rep.deck_retention),
        "forecast": [f.to_dict() for f in rep.forecast],
    }


def _sec_doctor(gateway: AnkiGateway, paths: Paths, days: int, source: str,
                scan: Any = None) -> Any:
    from spool import doctor
    ctx = CheckContext(paths=paths, gateway=gateway,
                       extra={"scan_roots": paths.scan_roots_str, "vault": scan})
    return run_checks(doctor.REGISTRY, ctx).to_dict()


def _sec_lint(gateway: AnkiGateway, paths: Paths, days: int, source: str,
              scan: Any = None) -> Any:
    lr = lint.lint_paths(paths.scan_roots_str, scan=scan)
    rule_counts: Dict[str, int] = {}
    for issue in lr.issues:
        rule_counts[issue.rule] = rule_counts.get(issue.rule, 0) + 1
    ordered = sorted(lr.issues, key=lambda i: 0 if str(i.severity).lower() == "error" else 1)
    return {"counts": lr.counts(), "rule_counts": rule_counts, "files": lr.files_scanned,
            "cards": lr.cards_scanned,
            "top": [i.to_dict() for i in ordered[:200]]}


def _sec_drafts(gateway: AnkiGateway, paths: Paths, days: int, source: str,
                scan: Any = None) -> Any:
    return collect_drafts(paths, scan=scan)


SECTIONS: Tuple[Section, ...] = (
    Section("tiers", 3600.0, True, _sec_tiers),
    Section("scheduler", 60.0, True, _sec_scheduler),
    Section("nudge", 5.0, False, _sec_nudge),
    Section("stats", 5.0, False, _sec_stats),
    Section("doctor", 900.0, False, _sec_doctor),
    Section("lint", 300.0, False, _sec_lint),
    Section("drafts", 60.0, False, _sec_drafts),
)
SECTION_BY_NAME = {s.name: s for s in SECTIONS}


def section_fallback(name: str, exc: Exception, source: str) -> Any:
    """Per-section degraded value — same shapes the UI already renders."""
    msg = str(exc)
    if name == "tiers":
        return {}
    if name == "scheduler":
        return "unknown"
    if name == "nudge":
        return {"source": source, "due": 0, "leeches": [],
                "retention_alerts": [], "error": msg}
    if name == "stats":
        return {"error": msg, "deck_retention": [], "forecast": []}
    if name == "doctor":
        return {"counts": {}, "results": [], "error": msg}
    if name == "lint":
        return {"counts": {"error": 0, "warn": 0}, "rule_counts": {}, "top": [], "error": msg}
    if name == "drafts":
        return {"drafts": 0, "error": msg}
    return {"error": msg}


def collect_dashboard(
    gateway: AnkiGateway,
    paths: Paths,
    days: int = 30,
    horizon: int = 7,
    top: int = 30,
    lint_issues: int = 15,
) -> Dict[str, Any]:
    """One complete payload for both UIs. Never raises — every section degrades."""
    del horizon, top, lint_issues  # kept for call-compatibility; defaults live in SECTIONS
    out: Dict[str, Any] = {"generated_at": int(time.time())}
    try:
        source = gateway.channel
    except Exception:  # REV-002: channel detection itself must not break never-raises
        source = "none"
    out["source"] = source
    from spool.core import vault
    scan = vault.open_scan(paths.scan_roots_str, ttl=0.0)   # fresh file list per collection
    for sec in SECTIONS:
        try:
            out[sec.name] = sec.compute(gateway, paths, days, source, scan=scan)
        except Exception as exc:
            out[sec.name] = section_fallback(sec.name, exc, source)
    return out


def build_gateway(paths: Optional[Paths] = None, url: str = "http://127.0.0.1:8765",
                  db_path: Optional[Path] = None) -> AnkiGateway:
    paths = paths or default_paths()
    return AnkiGateway(paths=paths, base_url=url,
                       db_path=db_path or paths.collection_db, live_timeout=1.5)
