#!/usr/bin/env python3
"""
anki_bridge.py - Cross-Domain Polymath Synthesis ("Bridge Cards") Generator.

Samples mature cards (falling back to any available cards) from two distinct
top-level decks via AnkiConnect or read-only SQLite, and prompts Loom Shuttle
to synthesize optional cross-disciplinary analogy/transfer cards.
"""

from __future__ import annotations

import argparse
import random
import re
import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spool import capture as anki_capture
from spool import sync_md as anki_sync_md


DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "Anki2" / "lukexodus" / "collection.anki2"
DEFAULT_OUT = Path.home() / "Documents" / "Knowledge" / "Flashcards" / "anki-bridges.cards.md"


def strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def sample_two_domains_ankiconnect(url: str) -> Tuple[Optional[Dict[str, str]], Optional[Dict[str, str]]]:
    client = anki_sync_md.AnkiConnectClient(url=url, timeout=1.5)
    cids = client.invoke("findCards", query="prop:ivl>=21") or []
    if len(cids) < 2:
        cids = client.invoke("findCards", query="-is:suspended") or []
    if len(cids) < 2:
        return None, None
    sample_ids = random.sample(cids, min(len(cids), 40))
    infos = client.invoke("cardsInfo", cards=sample_ids) or []
    by_root: Dict[str, List[Dict[str, str]]] = {}
    for c in infos:
        deck = str(c.get("deckName") or "Default")
        root = deck.split("::")[0]
        fields = c.get("fields") or {}
        content = " | ".join(
            f"{k}: {strip_html(v.get('value', ''))}" for k, v in fields.items()
        )
        by_root.setdefault(root, []).append({"deck": deck, "content": content[:350]})
    if len(by_root) < 2:
        return None, None
    r1, r2 = random.sample(list(by_root.keys()), 2)
    return random.choice(by_root[r1]), random.choice(by_root[r2])


def sample_two_domains_sqlite(db_path: Path) -> Tuple[Optional[Dict[str, str]], Optional[Dict[str, str]]]:
    if not db_path.is_file():
        return None, None
    con = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
    try:
        rows = con.execute(
            """
            SELECT replace(d.name, char(31), '::') AS name, n.flds
            FROM cards c
            JOIN notes n ON c.nid = n.id
            JOIN decks d ON c.did = d.id
            WHERE c.ivl >= 21 AND c.queue >= 0
            ORDER BY RANDOM()
            LIMIT 60
            """
        ).fetchall()
        if len(rows) < 2:
            rows = con.execute(
                """
                SELECT replace(d.name, char(31), '::') AS name, n.flds
                FROM cards c
                JOIN notes n ON c.nid = n.id
                JOIN decks d ON c.did = d.id
                WHERE c.queue >= 0
                ORDER BY RANDOM()
                LIMIT 60
                """
            ).fetchall()
    finally:
        con.close()

    by_root: Dict[str, List[Dict[str, str]]] = {}
    for deck, flds in rows:
        root = str(deck).split("::")[0]
        parts = [strip_html(p) for p in flds.split("\x1f") if p.strip()]
        by_root.setdefault(root, []).append(
            {"deck": str(deck), "content": " | ".join(parts)[:350]}
        )
    if len(by_root) < 2:
        return None, None
    r1, r2 = random.sample(list(by_root.keys()), 2)
    return random.choice(by_root[r1]), random.choice(by_root[r2])


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-bridge",
        description="Synthesize cross-domain Polymath 'Bridge Cards' from two distinct Anki domains.",
    )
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
        c1, c2 = sample_two_domains_ankiconnect(args.url)
        mode = "ankiconnect"
    except Exception:
        c1, c2 = sample_two_domains_sqlite(args.db)
        mode = "sqlite-ro"

    if not c1 or not c2:
        print(f"Need cards from at least 2 distinct top-level decks (checked via {mode}).")
        return 0

    prompt = (
        "You are a polymath synthesis coach. Given two concepts from different domains below, "
        "identify a genuine structural analogy, shared mechanism, or insightful contrast between them, "
        "and draft 1 to 2 crisp `.cards.md` flashcards (`Q:`/`A:` separated by `---`, no frontmatter).\n\n"
        f"CONCEPT A ({c1['deck']}):\n{c1['content']}\n\n"
        f"CONCEPT B ({c2['deck']}):\n{c2['content']}\n"
    )
    raw_pair = f"[{c1['deck']}] {c1['content']}\n<-->\n[{c2['deck']}] {c2['content']}"
    cards_md, used_backend = anki_capture.generate_cards_markdown(
        source_text=raw_pair,
        domain="cvg",
        backend=args.backend,
        is_document=False,
        custom_prompt=prompt,
    )

    count = anki_capture.write_cards_output(
        out_path=args.out.expanduser(),
        cards_md=cards_md,
        deck="CVG::Polymath-Bridges",
        tags=["polymath-bridge"],
        append=True,
        force=False,
    )
    print(
        f"Bridged '{c1['deck']}' <-> '{c2['deck']}' via {mode}/{used_backend}: "
        f"wrote {count} card(s) -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
