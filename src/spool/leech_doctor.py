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
    """REV-008 (round-8 F1): delegate to the canonical whole-tag query in
    `spool.core.sqlite_ro.fetch_leech_notes` — this module's private raw SQL had
    already drifted twice (raw `LIKE '%leech%'` matched `leech-fix` replacements
    forever). One query, one source of truth."""
    if not db_path.is_file():
        return []
    from spool.core import sqlite_ro

    con = sqlite_ro.connect_ro(db_path)
    try:
        rows = sqlite_ro.fetch_leech_notes(con, min_lapses, limit)
    finally:
        con.close()

    results: List[Dict[str, str]] = []
    for r in rows:
        parts = [strip_html_simple(p) for p in r.get("flds", "").split("\x1f") if p.strip()]
        results.append(
            {
                "nid": str(r["note_id"]),
                "deck": str(r.get("deck") or "Default"),
                "lapses": str(r.get("lapses") or 0),
                "content": " | ".join(parts)[:500],
            }
        )
    return results


def fetch_note_by_id_ankiconnect(url: str, note_id: int) -> List[Dict[str, str]]:
    """Fetch one specific note via AnkiConnect `notesInfo` for `--note <id>`."""
    client = anki_sync_md.AnkiConnectClient(url=url, timeout=1.5)
    notes_info = client.invoke("notesInfo", notes=[note_id]) or []
    if not notes_info or not notes_info[0]:
        return []
    info = notes_info[0]
    nid = int(info.get("noteId") or note_id)
    fields = info.get("fields") or {}
    joined = " | ".join(
        f"{k}: {strip_html_simple(v.get('value', ''))}" for k, v in fields.items()
    )
    cards = info.get("cards") or []
    deck = "Default"
    lapses = 0
    if cards:
        cinfo = client.invoke("cardsInfo", cards=[cards[0]]) or []
        if cinfo:
            deck = str(cinfo[0].get("deckName") or "Default")
            lapses = max(int(c.get("lapses") or 0) for c in cinfo)
    return [{"nid": str(nid), "deck": deck, "lapses": str(lapses), "content": joined[:500]}]


def fetch_note_by_id_sqlite(db_path: Path, note_id: int) -> List[Dict[str, str]]:
    """Fetch one specific note read-only from SQLite for `spool-leech-doctor --note`."""
    if not db_path.is_file():
        return []
    from spool.core import sqlite_ro

    con = sqlite_ro.connect_ro(db_path)
    try:
        row = con.execute(
            """
            SELECT n.id, n.mid, n.flds,
                   COALESCE(MAX(replace(d.name, char(31), '::')), 'Default') AS deck,
                   COALESCE(MAX(c.lapses), 0) AS max_lapses
            FROM notes n
            LEFT JOIN cards c ON c.nid = n.id
            LEFT JOIN decks d ON c.did = d.id
            WHERE n.id = ?
            GROUP BY n.id
            """,
            (note_id,),
        ).fetchone()
        if not row:
            return []
        field_names = sqlite_ro.fetch_model_field_names(con).get(int(row[1]), [])
    finally:
        con.close()

    raw_parts = str(row[2] or "").split("\x1f")
    joined_parts = []
    for idx, part in enumerate(raw_parts):
        cleaned = strip_html_simple(part)
        if not cleaned:
            continue
        fname = field_names[idx] if idx < len(field_names) else f"Field{idx + 1}"
        joined_parts.append(f"{fname}: {cleaned}")
    return [
        {
            "nid": str(row[0]),
            "deck": str(row[3] or "Default").replace("\x1f", "::"),
            "lapses": str(int(row[4] or 0)),
            "content": " | ".join(joined_parts)[:500],
        }
    ]


# ---------------------------------------------------------------------------
# FUT-005: vault-wide context injection
# ---------------------------------------------------------------------------

_MULTILINGUAL_TOKEN_RE = re.compile(
    r"[A-Za-z][A-Za-z\-']{4,}"
    r"|[\u0590-\u05FF]{2,}"
    r"|[\u4E00-\u9FFF]{1,}"
    r"|[\u3040-\u30FF]{2,}"
)


def extract_keywords(content: str, max_terms: int = 5) -> List[str]:
    """Distinctive search terms from a leech's content (Latin 5+, Hebrew/CJK/Kana tokens)."""
    words = _MULTILINGUAL_TOKEN_RE.findall(content)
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


def build_prompt(
    leeches: List[Dict[str, str]],
    source_mode: str,
    vault_context: Optional[Dict[str, List[str]]] = None,
    *,
    visual: bool = False,
) -> str:
    """Build the Loom Shuttle diagnosis prompt (pure; vault_context maps nid -> snippets)."""
    lines = []
    for l in leeches:
        lines.append(f"- [nid={l['nid']} | deck={l['deck']} | lapses={l['lapses']}] {l['content']}")
        if vault_context:
            for snip in vault_context.get(l["nid"], [])[:5]:
                lines.append(f"    vault-context: {snip}")
    formatted = "\n".join(lines)
    visual_instruction = (
        "When dual-coding clarifies interference or an abstract distinction (LEARNING-CONSTITUTION Law 4 & Law 5), "
        "add a concise `Visual-Cue:` spatial diagram/mnemonic description in the Extra note; omit any decorative imagery.\n"
        if visual
        else ""
    )
    return (
        "You are an expert spaced-repetition memory coach applying SuperMemo's 20 Rules.\n"
        "For each struggling Anki card below, diagnose why it is hard to remember (e.g. too broad, "
        "missing context, interference) and rewrite it into 1-2 ultra-clear atomic replacement cards.\n"
        "If `vault-context:` lines are present, ground the diagnosis in the user's own notes "
        "(upstream comprehension repair per LEARNING-CONSTITUTION Law 5).\n"
        f"{visual_instruction}"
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
    parser.add_argument("--note", type=int, default=None, help="Target one specific Anki note ID for diagnosis.")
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
    parser.add_argument(
        "--visual",
        action="store_true",
        help="Opt-in dual-coding diagnostic cue hint (Law 4 & Law 5; strictly non-decorative).",
    )
    parser.add_argument("--vaults-root", type=Path, default=None,
                        help="Vaults root for --vault-context (default: ~/Documents/Knowledge/Vaults).")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)

    if args.note is not None:
        try:
            leeches = fetch_note_by_id_ankiconnect(args.url, args.note)
            source_mode = "ankiconnect"
        except Exception:
            leeches = fetch_note_by_id_sqlite(args.db, args.note)
            source_mode = "sqlite-ro"
    else:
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

    prompt = build_prompt(leeches, source_mode, vault_context=vault_context, visual=args.visual)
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
        status="draft",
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
