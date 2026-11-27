#!/usr/bin/env python3
"""
anki_mcp.py - Read-only + Safe-Draft MCP JSON-RPC 2.0 server over stdio.

Exposes Anki memory telemetry to Antigravity, Claude Code, and Codex so coding
and research agents know what you are due to review or keep forgetting.
Tries AnkiConnect (localhost:8765) first, falling back to read-only SQLite
(`?mode=ro&immutable=1`) when Anki GUI is closed.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from anki_forge import capture as anki_capture
from anki_forge import sync_md as anki_sync_md


DEFAULT_DB_PATH = Path(
    os.environ.get(
        "ANKI_COLLECTION_DB",
        str(Path.home() / ".local" / "share" / "Anki2" / "lukexodus" / "collection.anki2"),
    )
)


def strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()


def _sqlite_ro(db_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)


def get_due_summary(db_path: Path = DEFAULT_DB_PATH, url: str = anki_sync_md.DEFAULT_ANKICONNECT_URL) -> Dict[str, Any]:
    try:
        client = anki_sync_md.AnkiConnectClient(url=url, timeout=1.0)
        due_ids = client.invoke("findCards", query="is:due") or []
        decks = client.invoke("deckNames") or []
        return {
            "source": "ankiconnect",
            "total_due": len(due_ids),
            "deck_count": len(decks),
            "decks": decks[:40],
        }
    except Exception:
        pass

    if not db_path.is_file():
        return {"source": "none", "total_due": 0, "decks": []}

    con = _sqlite_ro(db_path)
    try:
        crt_row = con.execute("SELECT crt FROM col LIMIT 1").fetchone()
        crt = int(crt_row[0]) if crt_row else int(time.time())
        days_since_crt = max(0, int((time.time() - crt) // 86400))
        rows = con.execute(
            """
            SELECT d.name,
                   SUM(CASE WHEN c.queue = 1 OR (c.queue IN (2, 3) AND c.due <= ?) THEN 1 ELSE 0 END) AS due_cnt,
                   COUNT(*) AS total_cnt
            FROM cards c
            JOIN decks d ON c.did = d.id
            WHERE c.queue >= 0
            GROUP BY d.id
            ORDER BY due_cnt DESC, total_cnt DESC
            """,
            (days_since_crt,),
        ).fetchall()
    finally:
        con.close()

    total_due = sum(int(r[1] or 0) for r in rows)
    return {
        "source": "sqlite-ro",
        "total_due": total_due,
        "decks": [{"deck": r[0], "due": int(r[1] or 0), "total": int(r[2] or 0)} for r in rows[:30]],
    }


def get_weakest_concepts(
    limit: int = 10,
    deck_filter: str = "",
    db_path: Path = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    if not db_path.is_file():
        return {"source": "none", "items": []}
    con = _sqlite_ro(db_path)
    try:
        like_pat = f"%{deck_filter}%" if deck_filter else "%"
        rows = con.execute(
            """
            SELECT n.id, d.name, MAX(c.lapses) AS max_lapses, n.tags, n.flds
            FROM cards c
            JOIN notes n ON c.nid = n.id
            JOIN decks d ON c.did = d.id
            WHERE c.queue >= 0 AND d.name LIKE ? AND (c.lapses >= 1 OR n.tags LIKE '%leech%')
            GROUP BY n.id
            ORDER BY max_lapses DESC
            LIMIT ?
            """,
            (like_pat, max(1, min(limit, 50))),
        ).fetchall()
    finally:
        con.close()

    items = []
    for nid, deck, lapses, tags, flds in rows:
        parts = [strip_html(p) for p in flds.split("\x1f") if p.strip()]
        items.append(
            {
                "note_id": nid,
                "deck": deck,
                "lapses": lapses,
                "tags": tags.strip(),
                "preview": " | ".join(parts)[:300],
            }
        )
    return {"source": "sqlite-ro", "items": items}


def search_notes(query: str, limit: int = 10, db_path: Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    if not db_path.is_file():
        return {"source": "none", "items": []}
    con = _sqlite_ro(db_path)
    try:
        pat = f"%{query}%"
        rows = con.execute(
            """
            SELECT DISTINCT n.id, d.name, n.tags, n.flds
            FROM notes n
            JOIN cards c ON c.nid = n.id
            JOIN decks d ON c.did = d.id
            WHERE n.flds LIKE ? OR n.tags LIKE ?
            LIMIT ?
            """,
            (pat, pat, max(1, min(limit, 50))),
        ).fetchall()
    finally:
        con.close()

    items = []
    for nid, deck, tags, flds in rows:
        parts = [strip_html(p) for p in flds.split("\x1f") if p.strip()]
        items.append({"note_id": nid, "deck": deck, "tags": tags.strip(), "preview": " | ".join(parts)[:300]})
    return {"source": "sqlite-ro", "items": items}


def draft_card_to_inbox(
    front: str = "",
    back: str = "",
    cloze: str = "",
    deck: str = "Inbox",
    tags: Optional[List[str]] = None,
    inbox_path: Optional[Path] = None,
) -> Dict[str, Any]:
    target = inbox_path or Path(os.environ.get("ANKI_INBOX_MD", str(anki_capture.DEFAULT_INBOX_PATH))).expanduser()
    if cloze.strip():
        card_md = cloze.strip()
    elif front.strip() and back.strip():
        card_md = f"Q: {front.strip()}\nA: {back.strip()}"
    else:
        raise ValueError("Provide either `cloze` or both `front` and `back`.")

    count = anki_capture.write_cards_output(
        out_path=target,
        cards_md=card_md,
        deck=deck,
        tags=tags or ["mcp-draft"],
        append=True,
        force=False,
    )
    return {"drafted": count, "file": str(target), "status": "draft"}


TOOLS = [
    {
        "name": "anki_due_summary",
        "description": "Return due card counts and total cards grouped by Anki deck (works even when Anki GUI is closed).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "anki_weakest_concepts",
        "description": "Return the user's most frequently lapsed or leech Anki notes so agents know what concepts need reinforcement.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 10},
                "deck_filter": {"type": "string", "default": ""},
            },
        },
    },
    {
        "name": "anki_search_notes",
        "description": "Search existing Anki notes by keyword or tag.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "anki_draft_card",
        "description": "Append a `status: draft` flashcard to the user's Markdown inbox (`anki-inbox.cards.md`) for approval.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "front": {"type": "string", "default": ""},
                "back": {"type": "string", "default": ""},
                "cloze": {"type": "string", "default": ""},
                "deck": {"type": "string", "default": "Inbox"},
                "tags": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
]


def handle_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "anki-memory", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "anki_due_summary":
                out = get_due_summary()
            elif name == "anki_weakest_concepts":
                out = get_weakest_concepts(
                    limit=int(args.get("limit", 10)),
                    deck_filter=str(args.get("deck_filter", "")),
                )
            elif name == "anki_search_notes":
                out = search_notes(
                    query=str(args["query"]),
                    limit=int(args.get("limit", 10)),
                )
            elif name == "anki_draft_card":
                out = draft_card_to_inbox(
                    front=str(args.get("front", "")),
                    back=str(args.get("back", "")),
                    cloze=str(args.get("cloze", "")),
                    deck=str(args.get("deck", "Inbox")),
                    tags=args.get("tags"),
                )
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {name}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True},
            }

    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError:
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
