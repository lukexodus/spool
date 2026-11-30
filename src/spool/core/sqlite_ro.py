#!/usr/bin/env python3
"""
core/sqlite_ro.py - The ONLY place in spool that runs read-only SQL against
the Anki collection database (`?mode=ro&immutable=1`).

Every query returns core.models dataclasses. Future migration target for the
duplicated SQL in mcp_server.py / profile_adapter.py / anki-due.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional

from .models import CardRow, ColInfo, DeckRow, NoteFull, NoteRow, RevlogRow


class SqliteROError(RuntimeError):
    """Raised when the collection DB is missing or unreadable."""


def _unicase(a: str, b: str) -> int:
    """Fallback for Anki's custom `unicase` collation (used by decks.name etc.)."""
    fa, fb = a.casefold(), b.casefold()
    return (fa > fb) - (fa < fb)


def connect_ro(db_path: Path) -> sqlite3.Connection:
    if not db_path.is_file():
        raise SqliteROError(f"Anki collection DB not found at {db_path}")
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
        # The real collection declares custom collations (unicase); register a
        # Python fallback so ORDER BY on text columns never fails.
        con.create_collation("unicase", _unicase)
        return con
    except sqlite3.Error as exc:
        raise SqliteROError(f"Cannot open {db_path} read-only: {exc}") from exc


def fetch_col_info(con: sqlite3.Connection) -> ColInfo:
    row = con.execute("SELECT crt FROM col LIMIT 1").fetchone()
    if not row:
        raise SqliteROError("col table is empty — not a valid Anki collection")
    return ColInfo(crt=int(row[0]))


def fetch_config_flag(con: sqlite3.Connection, key: str) -> Optional[str]:
    """Read a key from the `config` table (Anki >= 23.10); None if absent."""
    try:
        row = con.execute("SELECT val FROM config WHERE key = ?", (key,)).fetchone()
    except sqlite3.Error:
        return None
    if row is None:
        return None
    val = row[0]
    if isinstance(val, bytes):
        return val.decode("utf-8", "replace")
    return str(val)


def fetch_decks(con: sqlite3.Connection) -> List[DeckRow]:
    decks = [
        DeckRow(id=int(r[0]), name=str(r[1]).replace("\x1f", "::"))
        for r in con.execute("SELECT id, name FROM decks").fetchall()
    ]
    decks.sort(key=lambda d: d.name.lower())  # sort in Python (collation-safe)
    return decks


def fetch_cards(con: sqlite3.Connection, did: Optional[int] = None) -> List[CardRow]:
    sql = (
        "SELECT id, nid, did, queue, due, ivl, reps, lapses, type FROM cards"
    )
    params: tuple = ()
    if did is not None:
        sql += " WHERE did = ?"
        params = (did,)
    return [
        CardRow(id=int(r[0]), nid=int(r[1]), did=int(r[2]), queue=int(r[3]),
                due=int(r[4]), ivl=int(r[5]), reps=int(r[6]), lapses=int(r[7]),
                type=int(r[8]))
        for r in con.execute(sql, params).fetchall()
    ]


def fetch_notes(con: sqlite3.Connection, note_ids: Optional[List[int]] = None) -> List[NoteRow]:
    sql = "SELECT id, flds, tags FROM notes"
    params: tuple = ()
    if note_ids:
        placeholders = ",".join("?" for _ in note_ids)
        sql += f" WHERE id IN ({placeholders})"
        params = tuple(note_ids)
    return [
        NoteRow(id=int(r[0]), flds=str(r[1]), tags=str(r[2] or ""))
        for r in con.execute(sql, params).fetchall()
    ]


def fetch_notes_full(con: sqlite3.Connection) -> List[NoteFull]:
    """All notes with mod + model id (for pull/conflict detection offline)."""
    return [
        NoteFull(id=int(r[0]), mid=int(r[1]), mod=int(r[2]), tags=str(r[3] or ""), flds=str(r[4]))
        for r in con.execute("SELECT id, mid, mod, tags, flds FROM notes").fetchall()
    ]


def fetch_models(con: sqlite3.Connection) -> Dict[int, str]:
    """notes.mid -> model name. REV-003: modern Anki has no `models` table — use `notetypes`."""
    try:
        return {int(r[0]): str(r[1]) for r in con.execute("SELECT id, name FROM notetypes").fetchall()}
    except sqlite3.Error:
        pass
    try:
        return {int(r[0]): str(r[1]) for r in con.execute("SELECT id, name FROM models").fetchall()}
    except sqlite3.Error:
        return {}


def fetch_model_field_names(con: sqlite3.Connection) -> Dict[int, List[str]]:
    """Decode real field names from notetypes.config (mid -> [names]).

    The legacy `models` table is gone in modern Anki; `notetypes.config` holds the
    schema JSON with a `flds` list. Without this, offline consumers map fields to
    positional Field1/Field2 and produce blank Q/A bodies (data loss on apply).
    """
    out: Dict[int, List[str]] = {}
    try:
        rows = con.execute("SELECT id, config FROM notetypes").fetchall()
    except sqlite3.Error:
        return out
    for mid, cfg in rows:
        try:
            if isinstance(cfg, (bytes, bytearray)):  # some collections store blobs
                cfg = bytes(cfg).decode("utf-8", errors="ignore")
            flds = json.loads(cfg).get("flds") or []
            names = [str(f.get("name") or f"Field{i + 1}") for i, f in enumerate(flds)]
            if names:
                out[int(mid)] = names
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError, TypeError):
            continue
    return out


def fetch_due_counts(con: sqlite3.Connection, days_since_crt: int) -> dict:
    """Per-deck (deck_id, deck_name, due, new, total) counts.

    due  = queue=1 OR (queue IN (2,3) AND due <= today)   — same semantics as anki-due
    new  = queue=0 AND due <= today
    """
    rows = con.execute(
        """
        SELECT d.id, d.name,
               SUM(CASE WHEN c.queue = 1 OR (c.queue IN (2, 3) AND c.due <= ?) THEN 1 ELSE 0 END),
               SUM(CASE WHEN c.queue = 0 AND c.due <= ? THEN 1 ELSE 0 END),
               COUNT(*)
        FROM cards c JOIN decks d ON c.did = d.id
        WHERE c.queue >= 0
        GROUP BY d.id
        """,
        (days_since_crt, days_since_crt),
    ).fetchall()
    return {
        int(r[0]): {
            "deck": str(r[1]).replace("\x1f", "::"),
            "due": int(r[2] or 0), "new": int(r[3] or 0), "total": int(r[4] or 0),
        }
        for r in rows
    }


def fetch_forecast(con: sqlite3.Connection, days_since_crt: int, horizon_days: int,
                   epoch_now: Optional[int] = None) -> dict:
    """Per-day-offset (0..horizon) counts of due review + new cards.

    REV-002 (neon round 2): overdue review cards (queue 2/3, due < today) fold
    into day_offset 0 instead of being dropped; queue=1 learning cards carry
    epoch-second due values, so they are converted to day offsets explicitly.
    queue=0 new cards keep the ordinal-vs-today semantics (matches Anki's
    daily-new accounting — verified against live AnkiConnect: 3082).
    """
    epoch_now = epoch_now if epoch_now is not None else int(time.time())
    rows = con.execute(
        """
        SELECT MAX(0, CASE WHEN c.queue = 1 THEN CAST((c.due - ?) / 86400 AS INTEGER)
                           ELSE c.due - ? END) AS day_off,
               SUM(CASE WHEN c.queue IN (1, 2, 3) THEN 1 ELSE 0 END) AS reviews,
               SUM(CASE WHEN c.queue = 0 THEN 1 ELSE 0 END) AS newbies
        FROM cards c
        WHERE c.queue >= 0
          AND ((c.queue = 1 AND c.due <= ? + 86400 * ?)
               OR (c.queue = 0 AND c.due <= ? + ?)
               OR (c.queue IN (2, 3) AND c.due <= ? + ?))
        GROUP BY day_off
        """,
        (epoch_now, days_since_crt,
         epoch_now, horizon_days,
         days_since_crt, horizon_days,
         days_since_crt, horizon_days),
    ).fetchall()
    return {
        int(r[0]): {"reviews": int(r[1] or 0), "new": int(r[2] or 0)}
        for r in rows
        if 0 <= int(r[0]) <= horizon_days
    }


def fetch_due_card_ids(con: sqlite3.Connection, days_since_crt: int,
                       did: Optional[int] = None) -> List[int]:
    """Card ids due now (queue=1 or review/day-learning due <= today), optional deck."""
    sql = (
        "SELECT id FROM cards WHERE (queue = 1 OR (queue IN (2, 3) AND due <= ?))"
    )
    params: tuple = (days_since_crt,)
    if did is not None:
        sql += " AND did = ?"  # REV-003: parenthesized — AND must not leak queue=1 across decks
        params = (days_since_crt, did)
    return [int(r[0]) for r in con.execute(sql, params).fetchall()]


def fetch_revlog(con: sqlite3.Connection, since_ms: int) -> List[RevlogRow]:
    return [
        RevlogRow(id=int(r[0]), cid=int(r[1]), ease=int(r[2]), ivl=int(r[3]),
                  last_ivl=int(r[4]), factor=int(r[5]), time_ms=int(r[6]), type=int(r[7]))
        for r in con.execute(
            """
            SELECT id, cid, ease, ivl, lastIvl, factor, time, type
            FROM revlog WHERE id >= ? ORDER BY id
            """,
            (since_ms,),
        ).fetchall()
    ]


def fetch_leech_notes(con: sqlite3.Connection, min_lapses: int, limit: int) -> List[dict]:
    rows = con.execute(
        """
        SELECT n.id, replace(d.name, char(31), '::') AS deck, MAX(c.lapses) AS max_lapses, n.tags, n.flds
        FROM cards c
        JOIN notes n ON c.nid = n.id
        JOIN decks d ON c.did = d.id
        -- REV-005/006: no queue>=0 filter; leech matched as a whole tag token
        -- (substring LIKE '%leech%' would also match 'leech-fix' forever)
        -- REV-005: no queue>=0 filter — auto-suspended leeches (queue=-1) must stay
        -- discoverable for repair (Law 5); live `tag:leech OR prop:lapses>=N` includes them
        WHERE (c.lapses >= ? OR (' ' || n.tags || ' ') LIKE '% leech %')
        GROUP BY n.id
        ORDER BY max_lapses DESC
        LIMIT ?
        """,
        (min_lapses, limit),
    ).fetchall()
    out = []
    for nid, deck, lapses, tags, flds in rows:
        note = NoteRow(id=int(nid), flds=str(flds), tags=str(tags or ""))
        out.append({
            "note_id": int(nid),
            "deck": str(deck).replace("\x1f", "::"),
            "lapses": int(lapses or 0),
            "tags": (tags or "").strip(),
            "preview": note.preview(),
            # REV-008: raw fields so legacy consumers (leech_doctor) can build
            # their own content without re-implementing the whole-tag leech SQL
            "flds": str(flds or ""),
        })
    return out
