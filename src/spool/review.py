#!/usr/bin/env python3
"""
review.py - `spool-review` (FUT-011): lightweight desktop review TUI.

Review due cards from the terminal (foot/kitty) without opening the Anki GUI.
Line-based loop: shows the front, Enter reveals the back, then grade
1=Again 2=Hard 3=Good 4=Easy. Grading goes through AnkiConnect `guiAnswerCard`
(live Anki required); with Anki closed, use `--list` (read-only via SQLite-RO).

Honest grading is the point of retrieval practice (LEARNING-CONSTITUTION
[P11]): grade what you actually recalled, not what you wish you knew.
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
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool import pull as spool_pull
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths

EASE_LABELS = {1: "Again", 2: "Hard", 3: "Good", 4: "Easy"}


@dataclass
class ReviewCard:
    card_id: int
    note_id: int
    deck: str
    front: str
    back: str
    lapses: int

    def to_dict(self) -> Dict[str, Any]:
        return {"card_id": self.card_id, "note_id": self.note_id, "deck": self.deck,
                "front": self.front[:200], "back": self.back[:200], "lapses": self.lapses}


def _plain(html_text: str) -> str:
    return spool_pull.anki_html_to_md(html_text)


def fetch_due_cards(gateway: AnkiGateway, deck_filter: str = "", limit: int = 50) -> List[ReviewCard]:
    if gateway.live_available():
        q = "is:due" + (f' deck:"{deck_filter}"' if deck_filter else "")
        cids = gateway.invoke("findCards", query=q) or []
        out: List[ReviewCard] = []
        for chunk in [cids[i:i + 100] for i in range(0, len(cids), 100)]:
            for c in gateway.invoke("cardsInfo", cards=chunk) or []:
                fields = c.get("fields") or {}
                front_key = next((k for k in fields if k.lower() in ("front", "text", "expression")), None)
                front = fields[front_key]["value"] if front_key else (next(iter(fields.values()))["value"] if fields else "")
                back_keys = [k for k in fields if k != front_key and k.lower() in ("back", "extra", "meaning", "reading", "definition")]
                if back_keys:
                    back = " | ".join(fields[k]["value"] for k in back_keys)
                else:
                    back = " | ".join(v["value"] for k, v in fields.items() if k != front_key)
                out.append(ReviewCard(
                    card_id=int(c["cardId"]), note_id=int(c.get("note") or 0),
                    deck=str(c.get("deckName") or ""), front=_plain(front), back=_plain(back),
                    lapses=int(c.get("lapses") or 0),
                ))
                if len(out) >= limit:
                    return out
        return out
    # sqlite fallback (Anki closed): due cards + note fields
    con = gateway.connect()
    try:
        from spool.core import sqlite_ro
        info = sqlite_ro.fetch_col_info(con)
        did = None
        decks = sqlite_ro.fetch_decks(con)
        if deck_filter:
            # REV-003: collect ALL matching (sub)decks, not just the first substring hit
            dids = [d.id for d in decks if deck_filter.lower() in d.name.lower()]
            cids = []
            for d in dids:
                cids += sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=d)[:limit]
            cids = cids[:limit]
        else:
            cids = sqlite_ro.fetch_due_card_ids(con, info.days_since_crt)[:limit]
        cards = {c.id: c for c in sqlite_ro.fetch_cards(con) if c.id in set(cids)}
        deck_of = {d.id: d.name for d in decks}
        notes = {n.id: n for n in sqlite_ro.fetch_notes_full(con)}
        models = sqlite_ro.fetch_models(con)
        out = []
        for cid in cids:
            c = cards.get(cid)
            if c is None:
                continue
            n = notes.get(c.nid)
            if n is None:
                continue
            flds = [spool_pull.SOUND_RE.sub("", p) for p in n.flds.split("\x1f")]
            front = _plain(flds[0]) if flds else ""
            back = _plain(" | ".join(flds[1:])) if len(flds) > 1 else ""
            out.append(ReviewCard(card_id=cid, note_id=n.id, deck=deck_of.get(c.did, ""),
                                  front=front, back=back, lapses=c.lapses))
        return out
    finally:
        con.close()


def grade_live(gateway: AnkiGateway, card_id: int, ease: int) -> bool:
    """Grade via AnkiConnect. REV-003: prefer `answerCards` (grades by cardId,
    supported by the installed 2055492159); fall back to guiAnswerCard."""
    try:
        res = gateway.invoke("answerCards", answers=[{"cardId": card_id, "ease": ease}])
        ok = bool(res) and all(bool(r) for r in (res if isinstance(res, list) else [res]))
        if ok:
            return True
    except Exception:
        pass
    # REV-004: no blind guiAnswerCard fallback — it grades whatever card the GUI
    # currently shows, possibly the WRONG card. Verify guiCurrentCard first.
    try:
        cur = gateway.invoke("guiCurrentCard") or {}
        if int(cur.get("cardId") or 0) == card_id:
            return bool(gateway.invoke("guiAnswerCard", ease=ease))
        print(f"  [grade skipped: GUI shows card {cur.get('cardId')}, wanted {card_id}]", file=sys.stderr)
        return False
    except Exception as exc:
        print(f"  [grade failed: {exc}] — grade this card in the Anki GUI", file=sys.stderr)
        return False


def run_session(cards: List[ReviewCard], gateway: AnkiGateway, shuffle: bool,
                input_fn=input, print_fn=print) -> Dict[str, int]:
    import random
    queue = list(cards)
    if shuffle:
        random.shuffle(queue)
    stats = {"answered": 0, "again": 0, "skipped": 0, "graded": 0, "grade_failed": 0}
    live = gateway.live_available()
    if not live:
        print_fn("Anki is closed — showing cards only (grade them in the Anki GUI). Use --list for a plain list.")
    print_fn(f"\n{len(queue)} due card(s). Enter=show answer · grade 1/2/3/4 · s=skip · q=quit\n")
    for i, card in enumerate(queue, 1):
        print_fn(f"── {i}/{len(queue)} [{card.deck}] (lapses={card.lapses}) card={card.card_id}")
        print_fn(f"FRONT: {card.front}\n")
        try:
            ans = input_fn("[Enter] show answer · q quit · s skip: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print_fn("\nsession ended")
            return stats
        if ans == "q":
            break
        if ans == "s":
            stats["skipped"] += 1
            continue
        print_fn(f"BACK: {card.back}\n")
        try:
            g = input_fn("grade 1=Again 2=Hard 3=Good 4=Easy (s=skip, q=quit): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print_fn("\nsession ended")
            return stats
        if g == "q":
            break
        if g == "s":
            stats["skipped"] += 1
            continue
        if g not in ("1", "2", "3", "4"):
            print_fn("  (invalid grade, skipped)")
            stats["skipped"] += 1
            continue
        ease = int(g)
        stats["answered"] += 1
        if ease == 1:
            stats["again"] += 1
        if live:
            ok = grade_live(gateway, card.card_id, ease)
            if ok:
                stats["graded"] += 1
            else:
                stats["grade_failed"] += 1
    return stats


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-review",
        description="FUT-011: lightweight terminal review of due cards (grades via AnkiConnect guiAnswerCard; --list is read-only).",
    )
    p.add_argument("--deck", default="", help="deck substring filter")
    p.add_argument("--limit", type=int, default=50, help="max cards (default 50)")
    p.add_argument("--shuffle", action="store_true", help="shuffle the queue")
    p.add_argument("--list", action="store_true", help="list due cards only (read-only, works with Anki closed)")
    p.add_argument("--json", action="store_true", help="with --list: emit JSON")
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
    cards = fetch_due_cards(gateway, deck_filter=args.deck, limit=max(1, args.limit))
    if args.list:
        if args.json:
            from spool.core import output
            output.print_json({"source": gateway.channel, "count": len(cards),
                               "cards": [c.to_dict() for c in cards]})
        else:
            for c in cards:
                print(f"[{c.deck}] card={c.card_id} lapses={c.lapses} :: {c.front[:100]}")
        return 0
    if not cards:
        print("No due cards. 🎉")
        return 0
    if not sys.stdin.isatty():
        print("spool-review: interactive mode needs a tty — use --list / --json instead.", file=sys.stderr)
        return 2
    stats = run_session(cards, gateway, shuffle=args.shuffle)
    print(f"\nsession: answered={stats['answered']} again={stats['again']} "
          f"graded={stats['graded']} grade_failed={stats['grade_failed']} skipped={stats['skipped']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
