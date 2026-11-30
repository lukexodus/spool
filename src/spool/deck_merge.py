#!/usr/bin/env python3
"""
deck_merge.py - `spool-deck-merge` (FUT-012): consolidate decks onto the 4 FSRS
tier presets (core/tiers.py) and prune legacy presets.

Pure planning (`build_merge_plan`) is separated from IO so it is unit-testable.
Default is a dry-run plan; `--apply` requires live AnkiConnect and only then
calls `deckPresets.assign`; `--prune` additionally deletes unused *legacy*
presets (never the Default preset id "1", never managed `AF:` presets).
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from spool import profile_adapter
from spool.core import output, tiers
from spool.core.paths import Paths, default_paths


@dataclass
class Assignment:
    deck_id: str
    deck_name: str
    from_preset: Optional[str]
    to_preset: str
    to_preset_name: str
    tier: str
    target: float

    def to_dict(self) -> Dict[str, object]:
        return {"deck_id": self.deck_id, "deck_name": self.deck_name,
                "from_preset": self.from_preset, "to_preset": self.to_preset,
                "to_preset_name": self.to_preset_name, "tier": self.tier,
                "target": self.target}


@dataclass
class MergePlan:
    ok: int = 0
    assignments: List[Assignment] = field(default_factory=list)
    needs_preset: List[str] = field(default_factory=list)   # tiers with no matching preset
    prune_candidates: List[str] = field(default_factory=list)  # legacy preset ids
    prune_names: Dict[str, str] = field(default_factory=dict)
    unmatched_decks: int = 0

    def to_dict(self) -> Dict[str, object]:
        return {
            "ok": self.ok,
            "assignments": [a.to_dict() for a in self.assignments],
            "needs_preset": self.needs_preset,
            "prune_candidates": self.prune_candidates,
            "prune_names": self.prune_names,
            "unmatched_decks": self.unmatched_decks,
        }


def _desired_retention(preset: profile_adapter.PresetRecord) -> Optional[float]:
    dr = preset.settings.get("desiredRetention")
    try:
        return float(dr) if dr is not None else None
    except (TypeError, ValueError):
        return None


def _bucket_slug(deck_name: str) -> str:
    """'Languages::Japanese::N5' -> 'japanese' (matches `AF: languages-japanese ...`)."""
    from spool.profile_compiler import slugify_bucket
    parts = deck_name.split("::")
    sub = parts[1] if len(parts) > 1 else parts[0]
    return slugify_bucket(sub)


def _pick_candidate(cands: List[profile_adapter.PresetRecord], deck_name: str,
                    managed_prefix: str, deck_preset_count: Dict[str, int]) -> profile_adapter.PresetRecord:
    slug = _bucket_slug(deck_name)
    return sorted(cands, key=lambda p: (
        0 if (p.name.startswith(managed_prefix) and slug and slug in p.name.lower()) else 1,
        0 if p.name.startswith(managed_prefix) else 1,
        -deck_preset_count.get(p.id, 0),
        int(p.id) if p.id.isdigit() else 1 << 30,
    ))[0]


def build_merge_plan(
    decks: List[profile_adapter.DeckRecord],
    presets: List[profile_adapter.PresetRecord],
    managed_prefix: str = "AF:",
) -> MergePlan:
    """Pure: compute assignments to tier-matching presets + legacy prune list.

    Per deck, the preferred target preset is the managed (`AF:`) preset whose
    FSRS bucket slug matches the deck's sub-domain (per-language FSRS
    isolation), falling back to any managed tier-matching preset.
    """
    plan = MergePlan()
    targets = tiers.tier_targets()

    deck_preset_count: Dict[str, int] = {}
    for d in decks:
        if d.preset_id:
            deck_preset_count[d.preset_id] = deck_preset_count.get(d.preset_id, 0) + 1

    # REV-004/005: assign each preset to a tier when within tolerance. A managed
    # `AF: <tier-slug>-*` preset name wins over retention distance — otherwise
    # `AF: languages-english-vocab` (0.88) would be routed to Tech (0.88) instead of
    # Languages (0.90) and break per-language FSRS bucket isolation. Otherwise the
    # CLOSEST tier (argmin distance) so a 0.90 preset doesn't also match Scriptures 0.92.
    tier_cands: Dict[str, List[profile_adapter.PresetRecord]] = {tier: [] for tier in targets}

    def _tier_from_name(name: str) -> Optional[str]:
        low = (name or "").lower()
        prefix = managed_prefix.lower()
        if not low.startswith(prefix):
            return None
        rest = low[len(prefix):].lstrip()
        for tier in targets:
            if rest.startswith(tier.lower() + "-") or rest.startswith(tier.lower() + " "):
                return tier
        return None

    for pr in presets:
        dr = _desired_retention(pr)
        if dr is None:
            continue
        named = _tier_from_name(pr.name or "")
        if named is not None and tiers.within_tolerance(dr, targets[named]):
            tier_cands[named].append(pr)
            continue
        best = min(targets.items(), key=lambda kv: abs(dr - kv[1]))
        if tiers.within_tolerance(dr, best[1]):
            tier_cands[best[0]].append(pr)
    for tier in targets:
        if not tier_cands[tier]:
            plan.needs_preset.append(tier)

    used_after: set[str] = set()
    for d in decks:
        if d.kind != "normal" or d.name == "Default":
            continue
        tier = tiers.tier_for_deck(d.name)
        if tier is None:
            plan.unmatched_decks += 1
            if d.preset_id:
                used_after.add(d.preset_id)
            continue
        cands = tier_cands[tier]
        if not cands:
            if d.preset_id:
                used_after.add(d.preset_id)
            continue
        cand = _pick_candidate(cands, d.name, managed_prefix, deck_preset_count)
        used_after.add(cand.id)
        if d.preset_id == cand.id:
            plan.ok += 1
        else:
            plan.assignments.append(Assignment(
                deck_id=d.id, deck_name=d.name, from_preset=d.preset_id,
                to_preset=cand.id, to_preset_name=cand.name, tier=tier,
                target=targets[tier],
            ))

    chosen_ids = {a.to_preset for a in plan.assignments}
    for p in presets:
        if p.id == "1" or p.id in used_after:
            continue
        if p.name.startswith(managed_prefix):
            continue  # managed presets are owned by anki-profile; never prune here
        if p.id in chosen_ids:
            continue
        plan.prune_candidates.append(p.id)
        plan.prune_names[p.id] = p.name
    plan.prune_candidates.sort(key=lambda x: (not plan.prune_names[x].lower(), x))
    return plan


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-deck-merge",
        description="Consolidate decks onto 4 FSRS tier presets (dry-run plan by default; --apply needs live Anki).",
    )
    p.add_argument("--apply", action="store_true", help="assign decks via AnkiConnect /api/v1 (requires live Anki)")
    p.add_argument("--prune", action="store_true", help="with --apply, also delete unused legacy presets")
    p.add_argument("--managed-prefix", default="AF:", help="managed preset name prefix (default AF:)")
    p.add_argument("--json", action="store_true", help="emit JSON plan")
    p.add_argument("--url", default="http://127.0.0.1:8765", help="AnkiConnect base URL")
    p.add_argument("--db", default=None, help="override collection.anki2 path")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths: Paths = default_paths()
    db_path = Path(args.db).expanduser() if args.db else paths.collection_db
    snap = profile_adapter.load_snapshot_auto(base_url=args.url, db_path=db_path)
    plan = build_merge_plan(snap.decks, snap.presets, managed_prefix=args.managed_prefix)

    applied = False
    if args.apply:
        if not snap.source.startswith("ankiconnect"):
            print("spool-deck-merge: --apply requires live AnkiConnect (open Anki).", file=sys.stderr)
            return 2
        client = profile_adapter.AnkiConnectV1Client(base_url=args.url)
        # group assignments by target preset
        by_preset: Dict[str, List[str]] = {}
        for a in plan.assignments:
            by_preset.setdefault(a.to_preset, []).append(a.deck_id)
        for pid, deck_ids in by_preset.items():
            client.assign_decks(deck_ids, pid, reschedule_fsrs=False)
            print(f"[ASSIGN] {len(deck_ids)} deck(s) -> preset {pid}", file=sys.stderr)
        if args.prune:
            for pid in plan.prune_candidates:
                client.delete_preset(pid, replacement_id="1")
                print(f"[PRUNE] legacy preset {pid} ({plan.prune_names.get(pid, '?')})", file=sys.stderr)
        applied = True

    if args.json:
        d = plan.to_dict()
        d["applied"] = applied
        d["snapshot_source"] = snap.source
        output.print_json(d)
    else:
        print(f"== Deck Merge Plan ==  snapshot: {snap.source}  mode: {'APPLY' if applied else 'dry-run'}")
        print(f"  already on tier preset: {plan.ok}   to assign: {len(plan.assignments)}   "
              f"unmatched decks: {plan.unmatched_decks}")
        if plan.assignments:
            print("")
            print(output.render_table(
                ["DECK", "TIER", "TARGET", "FROM", "TO PRESET"],
                [[a.deck_name, a.tier, f"{a.target:.0%}", a.from_preset or "-",
                  f"{a.to_preset_name} ({a.to_preset})"] for a in plan.assignments],
            ))
        if plan.needs_preset:
            print("")
            print(f"  tiers with NO matching preset (create via anki-profile first): {', '.join(plan.needs_preset)}")
        if plan.prune_candidates:
            print("")
            print(f"  legacy presets unused after merge (prune with --apply --prune): {len(plan.prune_candidates)}")
            for pid in plan.prune_candidates[:20]:
                print(f"    - {plan.prune_names[pid]} ({pid})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
