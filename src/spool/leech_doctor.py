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
from spool import capture as anki_capture
from spool import sync_md as anki_sync_md
from spool.core.paths import default_paths


DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "Anki2" / "lukexodus" / "collection.anki2"
DEFAULT_OUT = Path.home() / "Documents" / "Knowledge" / "Flashcards" / "anki-leech-fixes.cards.md"

_LEECH_STOPWORDS = {
    "what", "which", "does", "mean", "meaning", "card", "anki", "with", "from",
    "that", "this", "have", "been", "were", "what's", "define", "definition",
}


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
            SELECT n.id, replace(d.name, char(31), '::') AS deck_name, MAX(c.lapses) AS max_lapses, n.flds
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


# ---------------------------------------------------------------------------
# FUT-005: vault-wide context injection
# ---------------------------------------------------------------------------

def extract_keywords(content: str, max_terms: int = 5) -> List[str]:
    """Distinctive search terms from a leech's content (long, non-stopword tokens)."""
    words = re.findall(r"[A-Za-z][A-Za-z\-']{4,}", content)
    seen: set[str] = set()
    out: List[str] = []
    for w in words:
        lw = w.lower()
        if lw in _LEECH_STOPWORDS or lw in seen:
            continue
        seen.add(lw)
        out.append(w)
        if len(out) >= max_terms:
            break
    return out


def search_vaults(
    terms: List[str],
    vaults_root: Path,
    per_term: int = 3,
    max_chars: int = 1200,
) -> List[str]:
    """ripgrep the vaults for the given terms; returns 'file:line: text' snippets."""
    if not terms or not vaults_root.is_dir():
        return []
    import shutil
    import subprocess
    rg = shutil.which("rg")
    if rg is None:
        return []
    snippets: List[str] = []
    total = 0
    for term in terms:
        try:
            proc = subprocess.run(
                [rg, "--no-heading", "--max-count", str(per_term), "-i", "--", term,
                 str(vaults_root)],
                capture_output=True, text=True, timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        for line in proc.stdout.splitlines():
            if total >= 30:
                break
            snippets.append(line[:300])
            total += 1
            if len("\n".join(snippets)) >= max_chars:
                return snippets
    return snippets


def build_prompt(leeches: List[Dict[str, str]], source_mode: str,
                 vault_context: Optional[Dict[str, List[str]]] = None) -> str:
    """Build the Loom Shuttle diagnosis prompt (pure; vault_context maps nid -> snippets)."""
    lines = []
    for l in leeches:
        lines.append(f"- [nid={l['nid']} | deck={l['deck']} | lapses={l['lapses']}] {l['content']}")
        if vault_context:
            for snip in vault_context.get(l["nid"], [])[:5]:
                lines.append(f"    vault-context: {snip}")
    formatted = "\n".join(lines)
    return (
        "You are an expert spaced-repetition memory coach applying SuperMemo's 20 Rules.\n"
        "For each struggling Anki card below, diagnose why it is hard to remember (e.g. too broad, "
        "missing context, interference) and rewrite it into 1-2 ultra-clear atomic replacement cards.\n"
        "If `vault-context:` lines are present, ground the diagnosis in the user's own notes "
        "(upstream comprehension repair per LEARNING-CONSTITUTION Law 5).\n"
        "Include `<!-- replaces-nid: <nid> -->` and a short `Diagnosis:` comment or Extra note, "
        "formatted as valid `.cards.md` blocks separated by `---`.\n\n"
        f"STRUGGLING CARDS ({source_mode}):\n{formatted}\n"
    )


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
    parser.add_argument(
        "--vault-context",
        action="store_true",
        help="FUT-005: ripgrep ~/Documents/Knowledge/Vaults for each leech's key terms and "
             "inject matching personal-note snippets into the diagnosis prompt.",
    )
    parser.add_argument("--vaults-root", type=Path, default=None,
                        help="Vaults root for --vault-context (default: ~/Documents/Knowledge/Vaults).")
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

    vault_context: Optional[Dict[str, List[str]]] = None
    if args.vault_context:
        vaults_root = args.vaults_root or default_paths().vaults_root
        vault_context = {}
        for l in leeches:
            terms = extract_keywords(l["content"])
            snippets = search_vaults(terms, vaults_root)
            if snippets:
                vault_context[l["nid"]] = snippets
        if vault_context:
            print(f"[vault-context] gathered {sum(len(v) for v in vault_context.values())} snippet(s) "
                  f"for {len(vault_context)} leech(es) from {vaults_root}")

    prompt = build_prompt(leeches, source_mode, vault_context=vault_context)
    formatted = "\n".join(
        f"- [nid={l['nid']} | deck={l['deck']} | lapses={l['lapses']}] {l['content']}"
        for l in leeches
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
        # REV-005: keep replaces-nid only for the leeches actually analyzed
        allowed_replaces_nids={str(l["nid"]) for l in leeches},
    )
    print(
        f"Analyzed {len(leeches)} leech(es) via {source_mode}; drafted {count} replacement(s) "
        f"via {used_backend} -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
