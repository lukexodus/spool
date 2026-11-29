#!/usr/bin/env python3
"""
core/models.py - Dataclasses shared by every spool feature layer.

All report objects implement `to_dict()` so any CLI can emit `--json` via
`json.dumps(report.to_dict())`. Pure data — no IO here.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Anki collection rows (read-only views)
# ---------------------------------------------------------------------------

@dataclass
class DeckRow:
    id: int
    name: str

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name}


@dataclass
class CardRow:
    id: int
    nid: int
    did: int
    queue: int          # -1 suspended, 0 new, 1 learning, 2 review, 3 day-learning
    due: int            # day number (review/day-learning) or position (new/learning)
    ivl: int            # interval in days (review cards)
    reps: int
    lapses: int
    type: int           # 0 new, 1 learning, 2 review, 3 relearning

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "nid": self.nid, "did": self.did, "queue": self.queue,
            "due": self.due, "ivl": self.ivl, "reps": self.reps,
            "lapses": self.lapses, "type": self.type,
        }


@dataclass
class NoteRow:
    id: int
    flds: str           # \x1f-separated raw HTML fields
    tags: str

    def preview(self, limit: int = 300) -> str:
        import re
        parts = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p)).strip()
                 for p in self.flds.split("\x1f") if p.strip()]
        return " | ".join(parts)[:limit]

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "tags": self.tags.strip(), "preview": self.preview()}


@dataclass
class NoteFull:
    """Full notes-table row (offline channel): includes mod + model id."""

    id: int
    mid: int
    mod: int
    tags: str
    flds: str

    def preview(self, limit: int = 300) -> str:
        return NoteRow(id=self.id, flds=self.flds, tags=self.tags).preview(limit)

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "mid": self.mid, "mod": self.mod,
                "tags": self.tags.strip(), "preview": self.preview()}


@dataclass
class RevlogRow:
    id: int             # ms epoch
    cid: int
    ease: int           # 1 Again, 2 Hard, 3 Good, 4 Easy
    ivl: int
    last_ivl: int
    factor: int
    time_ms: int
    type: int           # 0 learn, 1 review, 2 relearn, 3 filtered, 4 manual

    @property
    def passed(self) -> bool:
        return self.ease >= 2

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "cid": self.cid, "ease": self.ease, "ivl": self.ivl,
            "last_ivl": self.last_ivl, "factor": self.factor,
            "time_ms": self.time_ms, "type": self.type, "passed": self.passed,
        }


@dataclass
class ColInfo:
    crt: int            # collection creation time (unix seconds)
    now: int = field(default_factory=lambda: int(time.time()))

    @property
    def days_since_crt(self) -> int:
        return max(0, (self.now - self.crt) // 86400)

    def to_dict(self) -> Dict[str, Any]:
        return {"crt": self.crt, "now": self.now, "days_since_crt": self.days_since_crt}


# ---------------------------------------------------------------------------
# Stats report (FUT-006)
# ---------------------------------------------------------------------------

@dataclass
class DeckRetention:
    deck: str
    tier: Optional[str]
    target_retention: Optional[float]
    reviews: int
    retention: float          # share of review-type revlog rows with ease >= 2
    again_rate: float         # share with ease == 1
    avg_time_ms: float
    cards: int
    due_now: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "deck": self.deck, "tier": self.tier,
            "target_retention": self.target_retention,
            "reviews": self.reviews, "retention": round(self.retention, 4),
            "again_rate": round(self.again_rate, 4), "avg_time_ms": round(self.avg_time_ms, 1),
            "cards": self.cards, "due_now": self.due_now,
        }


@dataclass
class ForecastDay:
    day_offset: int         # 0 = today
    due_reviews: int
    due_new: int
    est_minutes: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "day_offset": self.day_offset, "due_reviews": self.due_reviews,
            "due_new": self.due_new, "est_minutes": round(self.est_minutes, 1),
        }


@dataclass
class LeechHotspot:
    note_id: int
    deck: str
    lapses: int
    tags: str
    preview: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "note_id": self.note_id, "deck": self.deck, "lapses": self.lapses,
            "tags": self.tags, "preview": self.preview,
        }


@dataclass
class StatsReport:
    source: str                       # "ankiconnect" | "sqlite-ro" | "none"
    scheduler: str                    # "fsrs" | "sm2" | "unknown"
    generated_at: int
    window_days: int
    total_cards: int
    due_now: int
    new_now: int
    avg_review_ms: float
    deck_retention: List[DeckRetention] = field(default_factory=list)
    forecast: List[ForecastDay] = field(default_factory=list)
    leeches: List[LeechHotspot] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source, "scheduler": self.scheduler,
            "generated_at": self.generated_at, "window_days": self.window_days,
            "total_cards": self.total_cards, "due_now": self.due_now,
            "new_now": self.new_now, "avg_review_ms": round(self.avg_review_ms, 1),
            "deck_retention": [d.to_dict() for d in self.deck_retention],
            "forecast": [f.to_dict() for f in self.forecast],
            "leeches": [l.to_dict() for l in self.leeches],
        }


# ---------------------------------------------------------------------------
# Doctor health-check report (FUT-009)
# ---------------------------------------------------------------------------

class Severity(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    INFO = "info"
    SKIP = "skip"

    def glyph(self) -> str:
        return {
            Severity.PASS: "PASS",
            Severity.WARN: "WARN",
            Severity.FAIL: "FAIL",
            Severity.INFO: "INFO",
            Severity.SKIP: "SKIP",
        }[self]


@dataclass
class CheckResult:
    check_id: str
    title: str
    status: Severity
    detail: str = ""
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "check_id": self.check_id, "title": self.title,
            "status": self.status.value, "detail": self.detail, "data": self.data,
        }


@dataclass
class HealthReport:
    source: str
    generated_at: int
    results: List[CheckResult] = field(default_factory=list)

    def counts(self) -> Dict[str, int]:
        out = {s.value: 0 for s in Severity}
        for r in self.results:
            out[r.status.value] += 1
        return out

    @property
    def has_fail(self) -> bool:
        return any(r.status == Severity.FAIL for r in self.results)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source, "generated_at": self.generated_at,
            "counts": self.counts(),
            "results": [r.to_dict() for r in self.results],
        }
