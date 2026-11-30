#!/usr/bin/env python3
"""
anki_mcp.py - Read-only + Safe-Draft MCP JSON-RPC 2.0 server over stdio.

Exposes Anki memory telemetry to Antigravity, Claude Code, and Codex so coding
and research agents know what you are due to review or keep forgetting.
Tries AnkiConnect (localhost:8765) first, falling back to read-only SQLite
(`?mode=ro&immutable=1`) when Anki GUI is closed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spool import capture as anki_capture
from spool import sync_md as anki_sync_md
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths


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
            SELECT replace(d.name, char(31), '::') AS deck_name,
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
            SELECT n.id, replace(d.name, char(31), '::') AS deck_name, MAX(c.lapses) AS max_lapses, n.tags, n.flds
            FROM cards c
            JOIN notes n ON c.nid = n.id
            JOIN decks d ON c.did = d.id
            WHERE replace(d.name, char(31), '::') LIKE ? AND (c.lapses >= 1 OR (' ' || n.tags || ' ') LIKE '% leech %')  -- whole-tag token, not 'leech-fix'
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
            SELECT DISTINCT n.id, replace(d.name, char(31), '::') AS deck_name, n.tags, n.flds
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


# ---------------------------------------------------------------------------
# FUT-014: gated write tools + read tools built on spool.core
# ---------------------------------------------------------------------------

def _scan_roots(roots: Optional[List[str]] = None) -> List[Path]:
    if roots:
        return [Path(r).expanduser() for r in roots]
    return default_paths().scan_roots


def _mcp_scan_roots(args: Dict[str, Any]) -> List[Path]:
    """REV-003: MCP boundary — caller-supplied scan_roots may only NARROW the
    default roots, never widen them (else approve/delete could touch any
    *.cards.md on disk). Raises ValueError on widening."""
    raw = args.get("scan_roots")  # direct access — dispatch sites use _mcp_scan_roots(args)
    defaults = [r.resolve() for r in default_paths().scan_roots]
    if not raw:
        return defaults
    out = []
    for r in raw:
        rp = Path(str(r)).expanduser().resolve()
        if not any(rp.is_relative_to(d) for d in defaults):
            raise ValueError(f"scan_roots entry outside default scan roots: {rp}")
        out.append(rp)
    return out


def _mcp_db_path(args: Dict[str, Any]) -> Optional[Path]:
    """REV-005: MCP boundary — caller-supplied db_path is confined to the default
    Anki2 profile dir (read-only SQLite); arbitrary file reads are not allowed."""
    raw = args.get("db_path")
    if not raw:
        return None
    p = Path(str(raw)).expanduser().resolve()
    anki_root = default_paths().collection_db.parent.resolve()
    if not p.is_relative_to(anki_root):
        raise ValueError(f"db_path outside the Anki2 profile dir: {p}")
    return p


def _mcp_url(args: Dict[str, Any]) -> str:
    """REV-005: MCP boundary — caller-supplied url must be loopback (no SSRF)."""
    raw = str(args.get("url", "http://127.0.0.1:8765"))
    from urllib.parse import urlsplit
    parsed = urlsplit(raw)
    if parsed.scheme not in ("http", "https"):  # F9: file:// and friends must never reach urlopen
        raise ValueError(f"url scheme must be http/https, got: {parsed.scheme!r}")
    host = parsed.hostname or ""
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"url host must be loopback, got: {host!r}")
    return raw


def list_drafts(scan_roots: Optional[List[str]] = None, limit: int = 50) -> Dict[str, Any]:
    """List pending `status: draft` card blocks across scan roots (read-only)."""
    items: List[Dict[str, Any]] = []
    for root in _scan_roots(scan_roots):
        if not root.is_dir():
            continue
        for f in sorted(root.rglob("*.cards.md")):
            try:
                meta, body = anki_sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, ValueError):
                continue
            for i, raw in enumerate(anki_sync_md.split_card_blocks(body)):
                card = anki_sync_md.parse_card_block(raw, i, meta)
                if card.status == "draft":
                    items.append({
                        "file": str(f), "index": i, "deck": card.deck,
                        "anki_id": card.anki_id, "preview": card.body[:200].replace("\n", " "),
                    })
                    if len(items) >= max(1, min(limit, 200)):
                        return {"drafts": items, "truncated": True, "count": len(items)}
    return {"drafts": items, "truncated": False, "count": len(items)}


def _resolve_md_file(file_arg: str, scan_roots: Optional[List[str]]) -> Path:
    """Resolve a writable target to an EXISTING .cards.md file inside a scan root.

    REV-002 (neon round 2): approve/delete rewrite the file in place, so this
    must never return an arbitrary path — require the .cards.md suffix AND
    containment within the effective scan roots.
    """
    roots = [r.resolve() for r in _scan_roots(scan_roots)]
    candidates = [Path(file_arg).expanduser()]
    candidates += [root / file_arg for root in roots]
    for p in candidates:
        try:
            rp = p.resolve()
        except OSError:
            continue
        if rp.is_file() and rp.name.endswith(".cards.md") and any(
            rp.is_relative_to(root) for root in roots
        ):
            return rp
    raise ValueError(
        f".cards.md file not found inside scan roots: {file_arg} "
        f"(roots: {[str(r) for r in roots]})"
    )


def _rewrite_block(file_path: Path, index: int, transform) -> Dict[str, Any]:
    raw_content = file_path.read_text(encoding="utf-8")
    meta, body = anki_sync_md.parse_frontmatter(raw_content)
    blocks = anki_sync_md.split_card_blocks(body)
    if not (0 <= index < len(blocks)):
        raise ValueError(f"block index {index} out of range (0..{len(blocks) - 1}) in {file_path}")
    blocks[index] = transform(blocks[index])
    lines = raw_content.splitlines(keepends=True)
    fm_prefix = ""
    if meta:
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                fm_prefix = "".join(lines[: idx + 1])
                break
    joined = "\n---\n".join(b.strip("\n") for b in blocks)
    new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
    anki_sync_md.atomic_write_text(file_path, new_content)
    return {"file": str(file_path), "index": index}


def approve_draft(file: str, index: int, scan_roots: Optional[List[str]] = None) -> Dict[str, Any]:
    """Approve ONE draft block (status: draft -> approved).

    This is the explicit approval action of the human review gate
    (LEARNING-CONSTITUTION §1): drafts never reach Anki until approved here
    or in `anki-triage`.
    """
    fp = _resolve_md_file(file, scan_roots)
    res = _rewrite_block(fp, int(index), lambda b: anki_sync_md.upsert_directive(b, "status", "approved"))
    res["status"] = "approved"
    return res


def approve_all_drafts(scan_roots: Optional[List[str]] = None,
                       confirm: bool = False) -> Dict[str, Any]:
    """Approve ALL drafts at once.

    LEARNING-CONSTITUTION §1: human review before Anki sync is mandatory, so a
    bulk approve is refused unless the caller explicitly passes confirm=True
    (REV-001 / decision D-13). Prefer `spool-triage` for interactive review or
    `anki_approve_draft` per card.
    """
    if not confirm:
        return {"approved": 0, "refused": True,
                "reason": "bulk approval requires confirm=True (LEARNING-CONSTITUTION §1 human gate); "
                          "use spool-triage or approve drafts one by one"}
    out = list_drafts(scan_roots=scan_roots, limit=500)
    if out.get("truncated"):  # REV-002: never silently cap a bulk approve
        return {"approved": 0, "refused": True,
                "reason": f'draft list truncated at {out.get("count")}; bulk-approve capped — '
                          "use spool-triage or approve per card"}
    n = 0
    for d in out["drafts"]:
        approve_draft(d["file"], d["index"], scan_roots=scan_roots)
        n += 1
    return {"approved": n, "truncated": False}


def delete_draft(file: str, index: int, scan_roots: Optional[List[str]] = None) -> Dict[str, Any]:
    """Mark a draft block `status: delete` (tombstone; sync-md removes it from Anki if synced)."""
    fp = _resolve_md_file(file, scan_roots)
    res = _rewrite_block(fp, int(index), lambda b: anki_sync_md.upsert_directive(b, "status", "delete"))
    res["status"] = "delete"
    return res


def capture_text(
    text: str,
    domain: str = "auto",
    deck: str = "Inbox",
    tags: Optional[List[str]] = None,
    backend: str = "auto",
) -> Dict[str, Any]:
    """Draft cards from arbitrary text via Loom Shuttle into the inbox (status: draft)."""
    cards_md, used_backend = anki_capture.generate_cards_markdown(
        source_text=text, domain=domain, backend=backend, is_document=False,
    )
    target = Path(os.environ.get("ANKI_INBOX_MD", str(default_paths().inbox_md))).expanduser()
    count = anki_capture.write_cards_output(
        out_path=target, cards_md=cards_md, deck=deck,
        tags=tags or ["mcp-draft"], append=True, force=False,
    )
    return {"drafted": count, "file": str(target), "backend": used_backend, "status": "draft"}


def leech_report(min_lapses: int = 4, limit: int = 10,
                 url: str = anki_sync_md.DEFAULT_ANKICONNECT_URL,
                 db_path: Optional[Path] = None) -> Dict[str, Any]:
    from spool import leech_doctor
    db = db_path or DEFAULT_DB_PATH
    try:
        items = leech_doctor.fetch_leeches_ankiconnect(url, min_lapses, limit)
        source = "ankiconnect"
    except Exception:
        items = leech_doctor.fetch_leeches_sqlite(db, min_lapses, limit)
        source = "sqlite-ro"
    return {"source": source, "min_lapses": min_lapses, "items": items}


def stats_summary(days: int = 90, horizon: int = 7,
                  db_path: Optional[Path] = None, url: str = "http://127.0.0.1:8765") -> Dict[str, Any]:
    from spool import stats
    gw = AnkiGateway(paths=default_paths(), base_url=url,
                     db_path=db_path or default_paths().collection_db)
    return stats.build_report(gw, days=days, horizon_days=horizon).to_dict()


def doctor_report(only: Optional[List[str]] = None,
                  db_path: Optional[Path] = None, url: str = "http://127.0.0.1:8765") -> Dict[str, Any]:
    from spool import doctor as spool_doctor
    from spool.core.checks import CheckContext, run_checks
    paths = default_paths()
    gw = AnkiGateway(paths=paths, base_url=url, db_path=db_path or paths.collection_db)
    ctx = CheckContext(paths=paths, gateway=gw)
    return run_checks(spool_doctor.REGISTRY, ctx, only=only).to_dict()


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
    {
        "name": "anki_list_drafts",
        "description": "List pending `status: draft` card blocks across the vault scan roots (file, index, deck, preview).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "default": 50},
                "scan_roots": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    {
        "name": "anki_approve_draft",
        "description": "Approve ONE draft block (status: draft -> approved). This is the explicit approval step of the human review gate; approved cards sync on the next `anki-sync-md`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "index": {"type": "integer"},
                "scan_roots": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["file", "index"],
        },
    },
    {
        "name": "anki_approve_all_drafts",
        "description": "Approve every pending draft (status: draft -> approved). REFUSED without confirm=true — LEARNING-CONSTITUTION §1 human review gate; prefer spool-triage or anki_approve_draft per card.",
        "inputSchema": {"type": "object", "properties": {"scan_roots": {"type": "array", "items": {"type": "string"}},
                                                        "confirm": {"type": "boolean", "description": "must be true to bulk-approve"}}},
    },
    {
        "name": "anki_delete_draft",
        "description": "Mark a draft block `status: delete` (tombstone; removed from Anki on next sync if it was synced).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file": {"type": "string"},
                "index": {"type": "integer"},
                "scan_roots": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["file", "index"],
        },
    },
    {
        "name": "anki_capture_text",
        "description": "Draft cards from arbitrary text via Loom Shuttle into the Markdown inbox as `status: draft` (never auto-synced).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "domain": {"type": "string", "default": "auto"},
                "deck": {"type": "string", "default": "Inbox"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "backend": {"type": "string", "default": "auto"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "anki_leech_report",
        "description": "List leech / high-lapse notes (tag:leech or lapses >= min_lapses) for targeted repair by anki-leech-doctor.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "min_lapses": {"type": "integer", "default": 4},
                "limit": {"type": "integer", "default": 10},
            },
        },
    },
    {
        "name": "anki_stats_summary",
        "description": "FSRS retention telemetry: per-deck retention vs tier target, workload forecast, leech hotspots (same as `spool-stats --json`).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "default": 90},
                "horizon": {"type": "integer", "default": 7},
                "db_path": {"type": "string"},
                "url": {"type": "string"},
            },
        },
    },
    {
        "name": "anki_doctor_report",
        "description": "Run the spool-doctor health checks and return the JSON report (same as `spool-doctor --json`).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "only": {"type": "array", "items": {"type": "string"},
                         "description": "optional subset of check ids, e.g. ['scheduler-fsrs', 'deck-tiers']"},
                "db_path": {"type": "string"},
                "url": {"type": "string"},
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
            elif name == "anki_list_drafts":
                out = list_drafts(scan_roots=_mcp_scan_roots(args),
                                 limit=int(args.get("limit", 50)))
            elif name == "anki_approve_draft":
                out = approve_draft(str(args["file"]), int(args["index"]),
                                    scan_roots=_mcp_scan_roots(args))
            elif name == "anki_approve_all_drafts":
                out = approve_all_drafts(scan_roots=_mcp_scan_roots(args), confirm=args.get("confirm") is True)  # REV-002: "false" string must not pass
            elif name == "anki_delete_draft":
                out = delete_draft(str(args["file"]), int(args["index"]),
                                   scan_roots=_mcp_scan_roots(args))
            elif name == "anki_capture_text":
                out = capture_text(
                    text=str(args["text"]), domain=str(args.get("domain", "auto")),
                    deck=str(args.get("deck", "Inbox")), tags=args.get("tags"),
                    backend=str(args.get("backend", "auto")),
                )
            elif name == "anki_leech_report":
                out = leech_report(min_lapses=int(args.get("min_lapses", 4)),
                                   limit=int(args.get("limit", 10)))
            elif name == "anki_stats_summary":
                out = stats_summary(days=int(args.get("days", 90)),
                                    horizon=int(args.get("horizon", 7)),
                                    db_path=_mcp_db_path(args),
                                    url=_mcp_url(args))
            elif name == "anki_doctor_report":
                out = doctor_report(only=args.get("only"),
                                    db_path=_mcp_db_path(args),
                                    url=_mcp_url(args))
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


def main(argv: Optional[List[str]] = None) -> int:
    """REV-008 (round-8 F8): a minimal argparse surface so `spool mcp --help`
    prints usage instead of silently blocking on stdin (the stdio server loop
    only starts when stdin actually delivers lines)."""
    parser = argparse.ArgumentParser(
        prog="anki-mcp",
        description="spool MCP stdio server (query + draft to inbox; JSON-RPC on stdin/stdout).",
    )
    parser.parse_args(argv)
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
