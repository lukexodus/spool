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


def _strip_card_html(raw: str) -> str:
    """Strip HTML tags, Anki [sound:...] markers, and collapse whitespace."""
    import html as _html
    import re as _re

    cleaned = _re.sub(r"\[sound:[^\]]+\]", " ", raw)
    cleaned = _re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = _html.unescape(cleaned)
    return _re.sub(r"\s+", " ", cleaned).strip()


def _parse_fsrs_data(raw: object) -> tuple[Optional[float], Optional[float]]:
    """Extract (stability_days, difficulty) from Anki 23+/26+ `cards.data` JSON."""
    if raw is None:
        return None, None
    try:
        text = bytes(raw).decode("utf-8", errors="ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
        if not text or not text.lstrip().startswith("{"):
            return None, None
        payload = json.loads(text)
        if not isinstance(payload, dict):
            return None, None
        stab = payload.get("s")
        diff = payload.get("d")
        return (
            float(stab) if isinstance(stab, (int, float)) else None,
            float(diff) if isinstance(diff, (int, float)) else None,
        )
    except (json.JSONDecodeError, TypeError, ValueError):
        return None, None


def _table_columns(con: sqlite3.Connection, table: str) -> set[str]:
    try:
        rows = con.execute(f"PRAGMA table_info({table})").fetchall()
        return {str(r[1]) for r in rows}
    except sqlite3.Error:
        return set()


def fetch_model_field_names(con: sqlite3.Connection) -> Dict[int, List[str]]:
    """Decode real field names (mid -> [names]) from `fields` table, with JSON fallback.

    Anki 23+/26+ stores notetype schemas in protobuf-encoded `notetypes.config`
    while exposing canonical field definitions in `fields(ntid, ord, name)`.
    Querying `fields` first recovers all modern schemas, falling back to legacy
    JSON in `notetypes.config` when needed.
    """
    out: Dict[int, List[str]] = {}
    try:
        f_rows = con.execute(
            "SELECT ntid, ord, name FROM fields ORDER BY ntid, ord"
        ).fetchall()
        for ntid, _ord, name in f_rows:
            out.setdefault(int(ntid), []).append(str(name))
    except sqlite3.Error:
        pass

    try:
        rows = con.execute("SELECT id, config FROM notetypes").fetchall()
    except sqlite3.Error:
        return out
    for mid, cfg in rows:
        mid_int = int(mid)
        if mid_int in out:
            continue
        try:
            if isinstance(cfg, (bytes, bytearray)):
                cfg = bytes(cfg).decode("utf-8", errors="ignore")
            flds = json.loads(cfg).get("flds") or []
            names = [str(f.get("name") or f"Field{i + 1}") for i, f in enumerate(flds)]
            if names:
                out[mid_int] = names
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


_PREFERRED_LEMMA_FIELDS = (
    "word",
    "term",
    "lemma",
    "expression",
    "vocabulary",
    "vocab",
    "front",
    "hanzi",
    "kanji",
    "hebrew",
    "target",
    "question",
)


def fetch_deck_fsrs_summary(
    con: sqlite3.Connection,
    days_since_crt: int,
    *,
    leech_lapses: int = 3,
) -> List[dict]:
    """Read-only per-deck FSRS memory state + leech density from Anki SQLite."""
    cols = _table_columns(con, "cards")
    data_expr = "c.data" if "data" in cols else "NULL"
    sql = (
        f"SELECT replace(d.name, char(31), '::') AS deck, c.nid, c.queue, c.due, "
        f"c.ivl, c.lapses, n.tags, {data_expr} "
        "FROM cards c "
        "JOIN decks d ON c.did = d.id "
        "JOIN notes n ON c.nid = n.id"
    )
    rows = con.execute(sql).fetchall()

    acc: Dict[str, dict] = {}
    for deck_raw, nid, queue, due, ivl, lapses, tags, raw_data in rows:
        deck = str(deck_raw or "Default").replace("\x1f", "::")
        b = acc.get(deck)
        if b is None:
            b = {
                "deck": deck,
                "total_cards": 0,
                "active_cards": 0,
                "review_cards": 0,
                "learning_cards": 0,
                "new_cards": 0,
                "suspended_cards": 0,
                "due_now": 0,
                "lapse_total": 0,
                "leech_nids": set(),
                "stab_sum": 0.0,
                "stab_n": 0,
                "diff_sum": 0.0,
                "diff_n": 0,
                "mature_cards": 0,
            }
            acc[deck] = b

        q = int(queue or 0)
        d_val = int(due or 0)
        i_val = int(ivl or 0)
        l_val = int(lapses or 0)
        tag_str = f" {tags or ''} "
        is_leech = (" leech " in tag_str) or (l_val >= leech_lapses)

        b["total_cards"] += 1
        b["lapse_total"] += l_val
        if is_leech:
            b["leech_nids"].add(int(nid))

        if q < 0:
            b["suspended_cards"] += 1
            continue

        b["active_cards"] += 1
        if q == 0:
            b["new_cards"] += 1
        elif q in (1, 3):
            b["learning_cards"] += 1
        elif q == 2:
            b["review_cards"] += 1

        if q == 1 or (q in (2, 3) and d_val <= days_since_crt):
            b["due_now"] += 1

        stab, diff = _parse_fsrs_data(raw_data)
        if stab is not None:
            b["stab_sum"] += stab
            b["stab_n"] += 1
        if diff is not None:
            b["diff_sum"] += diff
            b["diff_n"] += 1

        if (stab is not None and stab >= 21.0) or (stab is None and q == 2 and i_val >= 21):
            b["mature_cards"] += 1

    out: List[dict] = []
    for deck, b in acc.items():
        active = b["active_cards"]
        out.append({
            "deck": deck,
            "total_cards": b["total_cards"],
            "active_cards": active,
            "review_cards": b["review_cards"],
            "learning_cards": b["learning_cards"],
            "new_cards": b["new_cards"],
            "suspended_cards": b["suspended_cards"],
            "due_now": b["due_now"],
            "lapse_total": b["lapse_total"],
            "leech_count": len(b["leech_nids"]),
            "fsrs_cards": b["stab_n"],
            "mature_cards": b["mature_cards"],
            "avg_stability_days": round(b["stab_sum"] / b["stab_n"], 2) if b["stab_n"] else None,
            "avg_difficulty": round(b["diff_sum"] / b["diff_n"], 3) if b["diff_n"] else None,
            "mastery_ratio": round(b["mature_cards"] / active, 4) if active else 0.0,
        })
    out.sort(key=lambda r: (-r["total_cards"], r["deck"].lower()))
    return out


def fetch_deck_lemmas(
    con: sqlite3.Connection,
    deck_prefix: str,
    days_since_crt: int,
    *,
    limit: int = 12,
) -> List[dict]:
    """Return top due/weak vocabulary items from decks matching `deck_prefix`."""
    if limit <= 0:
        return []
    cols = _table_columns(con, "cards")
    data_expr = "c.data" if "data" in cols else "NULL"
    field_names_map = fetch_model_field_names(con)

    sql = (
        f"SELECT c.id, c.nid, replace(d.name, char(31), '::') AS deck, "
        f"c.queue, c.due, c.ivl, c.lapses, {data_expr}, n.mid, n.tags, n.flds "
        "FROM cards c "
        "JOIN decks d ON c.did = d.id "
        "JOIN notes n ON c.nid = n.id"
    )
    rows = con.execute(sql).fetchall()
    needle = deck_prefix.strip().lower()

    best_by_nid: Dict[int, tuple[tuple, dict]] = {}
    for cid, nid, deck_raw, queue, due, ivl, lapses, raw_data, mid, tags, flds in rows:
        deck = str(deck_raw or "Default").replace("\x1f", "::")
        if needle:
            d_low = deck.lower()
            if not (d_low == needle or d_low.startswith(needle + "::") or needle in d_low):
                continue

        q = int(queue or 0)
        d_val = int(due or 0)
        i_val = int(ivl or 0)
        l_val = int(lapses or 0)
        is_due = q == 1 or (q in (2, 3) and d_val <= days_since_crt)
        stab, diff = _parse_fsrs_data(raw_data)

        raw_parts = str(flds or "").split("\x1f")
        clean_parts = [_strip_card_html(p) for p in raw_parts]
        names = field_names_map.get(int(mid), [])

        chosen_name = ""
        chosen_lemma = ""
        for idx, name in enumerate(names):
            if idx < len(clean_parts) and clean_parts[idx] and name.strip().lower() in _PREFERRED_LEMMA_FIELDS:
                chosen_name = name
                chosen_lemma = clean_parts[idx]
                break
        if not chosen_lemma:
            for idx, val in enumerate(clean_parts):
                if val:
                    chosen_name = names[idx] if idx < len(names) else f"Field{idx + 1}"
                    chosen_lemma = val
                    break
        if not chosen_lemma:
            continue

        preview = " | ".join(p for p in clean_parts if p)[:200]
        is_leech = (" leech " in f" {tags or ''} ") or (l_val >= 3)
        weak_rank = 0 if (is_leech or l_val > 0) else (1 if is_due else (2 if q >= 0 else 3))
        rank_key = (
            0 if q >= 0 else 1,
            weak_rank,
            -l_val,
            stab if stab is not None else 9999.0,
            i_val,
            int(nid),
        )
        item = {
            "note_id": int(nid),
            "card_id": int(cid),
            "deck": deck,
            "field_name": chosen_name,
            "lemma": chosen_lemma[:120],
            "preview": preview,
            "lapses": l_val,
            "ivl": i_val,
            "queue": q,
            "due_now": is_due,
            "stability_days": round(stab, 2) if stab is not None else None,
            "difficulty": round(diff, 3) if diff is not None else None,
        }
        prev = best_by_nid.get(int(nid))
        if prev is None or rank_key < prev[0]:
            best_by_nid[int(nid)] = (rank_key, item)

    ordered = sorted(best_by_nid.values(), key=lambda pair: pair[0])
    return [item for _k, item in ordered[:limit]]
