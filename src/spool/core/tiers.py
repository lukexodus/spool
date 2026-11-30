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
#: float epsilon for retention comparisons. Anki stores desiredRetention as a
#: 32-bit float, so 0.88 comes back as 0.8799999952316284 (off by ~5e-9); 1e-6
#: absorbs both float32 storage rounding and IEEE-754 double noise.
_EPS = 1e-6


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


def within_tolerance(actual: float, target: float) -> bool:
    """REV-004: tolerance comparison with float epsilon — 0.88 vs 0.90 is exactly
    0.02 by intent; float32 storage (0.8799999952316284) and IEEE-754 double noise
    must not push it outside the band."""
    return abs(float(actual) - float(target)) <= TIER_TOLERANCE + _EPS


def tier_of_preset_target(target: Optional[float]) -> Optional[Tuple[str, float]]:
    """Reverse lookup: which tier (if any) does this desiredRetention belong to."""
    if target is None:
        return None
    # REV-005: closest tier by distance (0.88 belongs to Tech 0.88, not Languages 0.90)
    cands = [(p, tv) for p, tv in tier_targets().items() if within_tolerance(target, tv)]
    if not cands:
        return None
    return min(cands, key=lambda kv: abs(float(target) - kv[1]))
