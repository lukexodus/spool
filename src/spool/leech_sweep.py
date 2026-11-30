#!/usr/bin/env python3
"""
leech_sweep.py - `spool-leech-sweep` (FUT-003): targeted leech sweep.

Default = report mode (read-only): hotspots (tag:leech / lapses >= N) filtered
by deck, plus the count of unseen `new` cards in that deck. `--doctor` runs the
leech-doctor redraft pipeline (with --vault-context) over the hotspots.
`--suspend-new --apply` suspends unseen new cards in the deck (live Anki only,
dry-run without --apply) — reversible via Anki's browse/unsuspend.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool import leech_doctor
from spool.core import output
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths


def _deck_query(deck_filter: str, extra: str = "") -> str:
    # REV-005: substring match (deck:"*f*") to agree with the offline SQL filter
    # and the --deck help text; escape embedded quotes
    q = f'deck:"*{deck_filter.replace(chr(34), chr(92) + chr(34))}*"' if deck_filter else ""
    if extra:
        q = f"{q} {extra}".strip()
    return q or "*"


def fetch_hotspots(gateway: AnkiGateway, deck_filter: str, min_lapses: int, limit: int) -> List[Dict[str, Any]]:
    """Leech hotspots (optionally deck-filtered). Live AnkiConnect first, SQLite fallback."""
    if gateway.live_available():
        q = _deck_query(deck_filter, f"(tag:leech OR prop:lapses>={min_lapses})")
        cids = gateway.invoke("findCards", query=q) or []
        out: List[Dict[str, Any]] = []
        seen: set[int] = set()
        for chunk in [cids[i:i + 200] for i in range(0, len(cids), 200)]:
            for c in gateway.invoke("cardsInfo", cards=chunk) or []:
                nid = int(c.get("note") or 0)
                if not nid or nid in seen:
                    continue
                seen.add(nid)
                fields = c.get("fields") or {}
                joined = " | ".join(
                    f"{k}: {leech_doctor.strip_html_simple(v.get('value', ''))}"
                    for k, v in fields.items()
                )
                out.append({
                    "nid": str(nid), "deck": str(c.get("deckName") or ""),
                    "lapses": str(c.get("lapses") or 0), "content": joined[:500],
                })
                if len(out) >= limit:
                    return out
        return out
    # sqlite fallback
    notes = gateway.leech_notes(min_lapses=min_lapses, limit=1000)
    decks = {d.id: d.name for d in gateway.decks()}
    deck_of_note: Dict[int, str] = {}
    for c in gateway.cards():
        deck_of_note.setdefault(c.nid, decks.get(c.did, ""))
    out = []
    for n in notes:
        deck = deck_of_note.get(n["note_id"], n["deck"])
        if deck_filter and deck_filter.lower() not in deck.lower():
            continue
        out.append({
            "nid": str(n["note_id"]), "deck": deck,
            "lapses": str(n["lapses"]), "content": n["preview"],
        })
        if len(out) >= limit:
            break
    return out


def count_unseen_new(gateway: AnkiGateway, deck_filter: str) -> int:
    if gateway.live_available():
        cids = gateway.invoke("findCards", query=_deck_query(deck_filter, "is:new")) or []
        return len(cids)
    cards = gateway.cards()
    decks = {d.id: d.name for d in gateway.decks()}
    n = 0
    for c in cards:
        if c.queue != 0:
            continue
        deck = decks.get(c.did, "")
        if deck_filter and deck_filter.lower() not in deck.lower():
            continue
        n += 1
    return n


def suspend_unseen_new(gateway: AnkiGateway, deck_filter: str, dry_run: bool) -> Dict[str, Any]:
    if not gateway.live_available():
        return {"suspended": 0, "error": "requires live AnkiConnect (open Anki)"}
    cids = gateway.invoke("findCards", query=_deck_query(deck_filter, "is:new")) or []
    if dry_run or not cids:
        return {"suspended": 0, "would_suspend": len(cids), "dry_run": dry_run}
    for chunk in [cids[i:i + 500] for i in range(0, len(cids), 500)]:
        gateway.invoke("suspend", cards=chunk)
    return {"suspended": len(cids), "dry_run": False}


def run_doctor(gateway: AnkiGateway, hotspots: List[Dict[str, Any]], out: Path,
               backend: str, vault_context: bool, vaults_root: Optional[Path]) -> Dict[str, Any]:
    from spool import capture as anki_capture
    vc: Optional[Dict[str, List[str]]] = None
    if vault_context:
        root = vaults_root or default_paths().vaults_root
        vc = {}
        for h in hotspots:
            snips = leech_doctor.search_vaults(leech_doctor.extract_keywords(h["content"]), root)
            if snips:
                vc[h["nid"]] = snips
    prompt = leech_doctor.build_prompt(hotspots, "sweep", vault_context=vc)
    formatted = "\n".join(
        f"- [nid={h['nid']} | deck={h['deck']} | lapses={h['lapses']}] {h['content']}" for h in hotspots
    )
    cards_md, used_backend = anki_capture.generate_cards_markdown(
        source_text=formatted, domain="auto", backend=backend, is_document=True, custom_prompt=prompt,
    )
    count = anki_capture.write_cards_output(
        out_path=out, cards_md=cards_md, deck="Inbox", tags=["leech-fix"], append=True, force=False,
        # REV-005: keep replaces-nid only for the hotspots actually analyzed
        allowed_replaces_nids={str(h["nid"]) for h in hotspots},
    )
    return {"drafted": count, "out": str(out), "backend": used_backend}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-leech-sweep",
        description="FUT-003: targeted leech sweep — report hotspots, redraft via leech-doctor, optionally suspend unseen new cards.",
    )
    p.add_argument("--deck", default="", help="deck substring filter (e.g. 'Languages::English-Vocabulary')")
    p.add_argument("--all-decks", action="store_true",
                   help="explicit opt-in for collection-wide operations (required with --suspend-new --apply without --deck)")
    p.add_argument("--min-lapses", type=int, default=4)
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--json", action="store_true")
    p.add_argument("--doctor", action="store_true", help="redraft hotspots via leech-doctor pipeline")
    p.add_argument("--vault-context", action="store_true", help="with --doctor: inject vault snippets")
    p.add_argument("--backend", default="auto", help="LLM backend for --doctor (default auto)")
    p.add_argument("--out", default=None, help="output .cards.md for --doctor (default: Flashcards/anki-leech-fixes.cards.md)")
    p.add_argument("--suspend-new", action="store_true", help="suspend unseen new cards in the deck (needs --apply, live Anki)")
    p.add_argument("--apply", action="store_true", help="perform the suspension (default: dry-run)")
    p.add_argument("--db", default=None)
    p.add_argument("--url", default=None)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths = default_paths()
    gateway = AnkiGateway(
        paths=paths, base_url=args.url or "http://127.0.0.1:8765",
        db_path=Path(args.db).expanduser() if args.db else None,
    )
    # REV-006: the collection-wide refusal must come BEFORE any live query
    # (a full-collection cardsInfo is slow and previously made this check flaky)
    if args.suspend_new and args.apply and not args.deck and not args.all_decks:
        # REV-003: never suspend collection-wide by accident — require --deck or explicit --all-decks
        print("spool-leech-sweep: REFUSING --suspend-new --apply without --deck "
              "(would suspend every unseen new card in the collection). "
              "Pass --deck '<name>' or explicit --all-decks.", file=sys.stderr)
        return 2

    hotspots = fetch_hotspots(gateway, args.deck, args.min_lapses, args.limit)
    unseen_new = count_unseen_new(gateway, args.deck) if args.suspend_new or args.deck else 0

    result: Dict[str, Any] = {"source": gateway.channel, "deck": args.deck or "*"}
    suspend_result = None
    if args.suspend_new:
        suspend_result = suspend_unseen_new(gateway, args.deck, dry_run=not args.apply)
        if suspend_result.get("error"):
            print(f"spool-leech-sweep: suspend error: {suspend_result['error']}", file=sys.stderr)
            result["suspend"] = suspend_result
            if args.json:
                output.print_json(result)
            return 1
    if args.doctor and hotspots:
        out = Path(args.out).expanduser() if args.out else paths.flashcards_root / "anki-leech-fixes.cards.md"
        result["doctor"] = run_doctor(
            gateway, hotspots, out, args.backend, args.vault_context, None,
        )

    result.update({
        "hotspots": hotspots,
        "hotspot_count": len(hotspots),
        "unseen_new": unseen_new if args.suspend_new else None,
        "suspend": suspend_result,
    })

    if args.json:
        output.print_json(result)
    else:
        print(f"== Leech Sweep ==  source: {result['source']}  deck: {result['deck']}")
        print(f"hotspots: {len(hotspots)}   unseen new (if requested): {result['unseen_new']}")
        for h in hotspots[: max(1, args.limit)]:
            print(f"  ⚠ nid={h['nid']} lapses={h['lapses']} [{h['deck']}] {h['content'][:80]}")
        if suspend_result:
            if suspend_result.get("error"):
                print(f"suspend error: {suspend_result['error']}")
            elif suspend_result.get("would_suspend"):
                print(f"would suspend {suspend_result['would_suspend']} unseen new cards (dry-run; use --apply)")
            else:
                print(f"suspended {suspend_result.get('suspended', 0)} cards")
        if "doctor" in result:
            d = result["doctor"]
            print(f"doctor: drafted {d['drafted']} replacement(s) via {d['backend']} -> {d['out']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
