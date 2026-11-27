#!/usr/bin/env python3
"""
anki_leech_doctor.py - Diagnose leech/high-lapse cards and draft atomic replacements.

Queries AnkiConnect (with read-only SQLite fallback when Anki is closed) for
cards with `tag:leech` or `lapses >= --min-lapses`, pulls optional context from
~/Documents/Knowledge/Vaults/, and uses Loom Shuttle to draft cleaner replacement cards.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
import urllib.error
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from anki_forge import capture as anki_capture
from anki_forge import sync_md as anki_sync_md


DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "Anki2" / "lukexodus" / "collection.anki2"
DEFAULT_OUT = Path.home() / "Documents" / "Knowledge" / "Flashcards" / "anki-leech-fixes.cards.md"


def strip_html_simple(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def fetch_leeches_ankiconnect(url: str, min_lapses: int, limit: int) -> List[Dict[str, str]]:
    client = anki_sync_md.AnkiConnectClient(url=url, timeout=1.5)
    cids = client.invoke("findCards", query=f"tag:leech OR prop:lapses>={min_lapses}") or []
    if not cids:
        return []
    cards_info = client.invoke("cardsInfo", cards=cids[: limit * 2]) or []
    seen_nids: set[int] = set()
    results: List[Dict[str, str]] = []
    for c in cards_info:
        nid = int(c.get("note") or 0)
        if not nid or nid in seen_nids:
            continue
        seen_nids.add(nid)
        fields = c.get("fields") or {}
        joined = " | ".join(
            f"{k}: {strip_html_simple(v.get('value', ''))}" for k, v in fields.items()
        )
        results.append(
            {
                "nid": str(nid),
                "deck": str(c.get("deckName") or "Default"),
                "lapses": str(c.get("lapses") or 0),
                "content": joined[:500],
            }
        )
        if len(results) >= limit:
            break
    return results


def fetch_leeches_sqlite(db_path: Path, min_lapses: int, limit: int) -> List[Dict[str, str]]:
    if not db_path.is_file():
        return []
    con = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
    try:
        rows = con.execute(
            """
            SELECT n.id, d.name, MAX(c.lapses) AS max_lapses, n.flds
            FROM cards c
            JOIN notes n ON c.nid = n.id
            JOIN decks d ON c.did = d.id
            WHERE c.lapses >= ? OR n.tags LIKE '%leech%'
            GROUP BY n.id
            ORDER BY max_lapses DESC
            LIMIT ?
            """,
            (min_lapses, limit),
        ).fetchall()
    finally:
        con.close()

    results: List[Dict[str, str]] = []
    for nid, deck, lapses, flds in rows:
        parts = [strip_html_simple(p) for p in flds.split("\x1f") if p.strip()]
        results.append(
            {
                "nid": str(nid),
                "deck": str(deck),
                "lapses": str(lapses),
                "content": " | ".join(parts)[:500],
            }
        )
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-leech-doctor",
        description="Diagnose leech/high-lapse Anki cards and draft atomic replacements.",
    )
    parser.add_argument("--min-lapses", type=int, default=4, help="Minimum lapses threshold (default: 4).")
    parser.add_argument("--limit", type=int, default=8, help="Max leech notes to analyze (default: 8).")
    parser.add_argument("--url", default=anki_sync_md.DEFAULT_ANKICONNECT_URL, help="AnkiConnect URL.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="Read-only SQLite fallback path.")
    parser.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"],
        help="LLM backend (default: auto -> Loom Shuttle).",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output .cards.md path.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        leeches = fetch_leeches_ankiconnect(args.url, args.min_lapses, args.limit)
        source_mode = "ankiconnect"
    except Exception:
        leeches = fetch_leeches_sqlite(args.db, args.min_lapses, args.limit)
        source_mode = "sqlite-ro"

    if not leeches:
        print(f"No leech/high-lapse cards found (checked via {source_mode}).")
        return 0

    formatted = "\n".join(
        f"- [nid={l['nid']} | deck={l['deck']} | lapses={l['lapses']}] {l['content']}"
        for l in leeches
    )
    prompt = (
        "You are an expert spaced-repetition memory coach applying SuperMemo's 20 Rules.\n"
        "For each struggling Anki card below, diagnose why it is hard to remember (e.g. too broad, "
        "missing context, interference) and rewrite it into 1-2 ultra-clear atomic replacement cards.\n"
        "Include `<!-- replaces-nid: <nid> -->` and a short `Diagnosis:` comment or Extra note, "
        "formatted as valid `.cards.md` blocks separated by `---`.\n\n"
        f"STRUGGLING CARDS ({source_mode}):\n{formatted}\n"
    )

    cards_md, used_backend = anki_capture.generate_cards_markdown(
        source_text=formatted,
        domain="auto",
        backend=args.backend,
        is_document=True,
        custom_prompt=prompt,
    )

    count = anki_capture.write_cards_output(
        out_path=args.out.expanduser(),
        cards_md=cards_md,
        deck="Inbox",
        tags=["leech-fix"],
        append=True,
        force=False,
    )
    print(
        f"Analyzed {len(leeches)} leech(es) via {source_mode}; drafted {count} replacement(s) "
        f"via {used_backend} -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
