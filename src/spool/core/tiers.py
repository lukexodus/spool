#!/usr/bin/env python3
"""
core/tiers.py - Single source of truth for the 4-tier FSRS hierarchy (DECK-001).

Top-level deck prefix -> target desired retention. Shared by `spool-stats`
(expected-vs-actual retention), `spool-doctor` (preset drift), and later
`spool-deck-merge` (FUT-012). Override with env SPOOL_TIER_TARGETS as JSON,
e.g. '{"Languages": 0.9, "Tech": 0.88, "Scriptures": 0.92, "CVG": 0.82}'.
"""

from __future__ import annotations

import json
import os
from typing import Dict, Optional, Tuple

DEFAULT_TIER_TARGETS: Dict[str, float] = {
    "Languages": 0.90,    # Languages-90%
    "Tech": 0.88,         # Technical-Active-88%
    "Scriptures": 0.92,   # Scripture-Verbatim-92%
    "CVG": 0.82,          # Polymath-Broad-82%
}

#: tolerance when comparing a preset's desiredRetention against the tier target
TIER_TOLERANCE = 0.02
#: float epsilon for retention comparisons (0.88 vs 0.90 differs by 0.020000000000000018 in IEEE-754)
_EPS = 1e-9


def tier_targets() -> Dict[str, float]:
    raw = os.environ.get("SPOOL_TIER_TARGETS")
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return {str(k): float(v) for k, v in data.items()}
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
    return dict(DEFAULT_TIER_TARGETS)


def tier_for_deck(deck_name: str) -> Optional[str]:
    """Map a deck name like 'Languages::Japanese::N5' to its top-level tier."""
    top = deck_name.split("::", 1)[0].strip()
    targets = tier_targets()
    if top in targets:
        return top
    # case-insensitive fallback
    for prefix in targets:
        if top.lower() == prefix.lower():
            return prefix
    return None


def target_retention(deck_name: str) -> Optional[float]:
    tier = tier_for_deck(deck_name)
    return tier_targets().get(tier) if tier else None


def tier_of_preset_target(target: Optional[float]) -> Optional[Tuple[str, float]]:
    """Reverse lookup: which tier (if any) does this desiredRetention belong to."""
    if target is None:
        return None
    for prefix, t in tier_targets().items():
        if abs(target - t) <= TIER_TOLERANCE + _EPS:
            return (prefix, t)
    return None
