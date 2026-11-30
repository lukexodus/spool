#!/usr/bin/env python3
"""
apkg_export.py - Pure-stdlib `.apkg` (Anki legacy collection.anki2 + ZIP) exporter
that consumes `.cards.md` files via `spool.sync_md`.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)

from spool import sync_md


BASE91_TABLE = (
    "abcdefghijklmnopqrstuvwxyz"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "0123456789"
    "!#$%&()*+,-./:;<=>?@[]^_`{|}~"
)

BASIC_MODEL_ID = 1700000001001
CLOZE_MODEL_ID = 1700000001002

BASIC_CSS = (
    ".card {\n"
    "  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;\n"
    "  font-size: 18px;\n"
    "  line-height: 1.55;\n"
    "  text-align: left;\n"
    "  color: #1e293b;\n"
    "  background-color: #ffffff;\n"
    "  max-width: 720px;\n"
    "  margin: 0 auto;\n"
    "  padding: 16px;\n"
    "}\n"
    "blockquote {\n"
    "  border-left: 3px solid #94a3b8;\n"
    "  margin: 8px 0;\n"
    "  padding: 4px 12px;\n"
    "  color: #475569;\n"
    "}\n"
    ".nightMode .card { color: #e2e8f0; background-color: #0f172a; }\n"
    ".nightMode blockquote { color: #cbd5e1; border-left-color: #64748b; }\n"
)


def deterministic_guid(seed: str) -> str:
    """Generate a deterministic 10-char Anki note GUID from a stable seed."""
    digest = hashlib.sha1(seed.encode("utf-8")).digest()
    val = int.from_bytes(digest[:8], "big")
    chars: List[str] = []
    for _ in range(10):  # NOT a sanitizer: extract 10 base91 digits (F13 touched sanitizers only)
        chars.append(BASE91_TABLE[val % len(BASE91_TABLE)])
        val //= len(BASE91_TABLE)
    return "".join(chars)


def deterministic_deck_id(deck_name: str) -> int:
    """Generate a deterministic positive 13-digit deck ID for `deck_name`."""
    if deck_name == "Default":
        return 1
    digest = hashlib.sha1(deck_name.encode("utf-8")).digest()
    return 1_000_000_000_000 + (int.from_bytes(digest[:6], "big") % 8_000_000_000_000)


def _strip_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(txt)).strip()


def _field_checksum(sfld: str) -> int:
    return int(hashlib.sha1(sfld.encode("utf-8")).hexdigest()[:8], 16)


def _build_models_json(now_sec: int) -> Dict[str, Any]:
    return {
        str(BASIC_MODEL_ID): {
            "id": BASIC_MODEL_ID,
            "name": "Basic",
            "type": 0,
            "mod": now_sec,
            "usn": -1,
            "sortf": 0,
            "did": 1,
            "tmpls": [
                {
                    "name": "Card 1",
                    "ord": 0,
                    "qfmt": "{{Front}}",
                    "afmt": "{{FrontSide}}\n\n<hr id=answer>\n\n{{Back}}",
                    "bqfmt": "",
                    "bafmt": "",
                    "did": None,
                    "bfont": "",
                    "bsize": 0,
                }
            ],
            "flds": [
                {"name": "Front", "ord": 0, "sticky": False, "rtl": False, "font": "Arial", "size": 20, "media": []},
                {"name": "Back", "ord": 1, "sticky": False, "rtl": False, "font": "Arial", "size": 20, "media": []},
            ],
            "css": BASIC_CSS,
            "latexPre": "",
            "latexPost": "",
            "latexsvg": False,
            "req": [[0, "any", [0]]],
        },
        str(CLOZE_MODEL_ID): {
            "id": CLOZE_MODEL_ID,
            "name": "Cloze",
            "type": 1,
            "mod": now_sec,
            "usn": -1,
            "sortf": 0,
            "did": 1,
            "tmpls": [
                {
                    "name": "Cloze",
                    "ord": 0,
                    "qfmt": "{{cloze:Text}}",
                    "afmt": "{{cloze:Text}}<br>\n{{Extra}}",
                    "bqfmt": "",
                    "bafmt": "",
                    "did": None,
                    "bfont": "",
                    "bsize": 0,
                }
            ],
            "flds": [
                {"name": "Text", "ord": 0, "sticky": False, "rtl": False, "font": "Arial", "size": 20, "media": []},
                {"name": "Extra", "ord": 1, "sticky": False, "rtl": False, "font": "Arial", "size": 20, "media": []},
            ],
            "css": BASIC_CSS,
            "latexPre": "",
            "latexPost": "",
            "latexsvg": False,
            "req": [[0, "any", [0]]],
        },
    }


def _make_deck_entry(deck_id: int, name: str, now_sec: int) -> Dict[str, Any]:
    return {
        "id": deck_id,
        "mod": now_sec,
        "name": name,
        "usn": -1,
        "lrnToday": [0, 0],
        "revToday": [0, 0],
        "newToday": [0, 0],
        "timeToday": [0, 0],
        "collapsed": False,
        "browserCollapsed": False,
        "desc": "",
        "dyn": 0,
        "conf": 1,
        "extendNew": 0,
        "extendRev": 0,
    }


def export_cards_md_to_apkg(
    md_files: List[Path],
    output_apkg: Path,
    include_drafts: bool = False,
) -> Dict[str, int]:
    """
    Export one or more `.cards.md` files into a standalone Anki `.apkg` package.

    Notes receive deterministic GUIDs from `<!-- external-id: ... -->` when present,
    making repeated exports and re-imports idempotent.
    """
    now_sec = int(time.time())
    base_ms = now_sec * 1000
    stats = {"files": 0, "notes": 0, "cards": 0, "decks": 0, "skipped": 0}

    decks_json: Dict[str, Any] = {
        "1": _make_deck_entry(1, "Default", now_sec),
    }
    deck_ids_by_name: Dict[str, int] = {"Default": 1}
    deck_due_counter: Dict[int, int] = {}

    def ensure_deck_hierarchy(deck_name: str) -> int:
        parts = [p.strip() for p in deck_name.split("::") if p.strip()]
        if not parts:
            return 1
        cur = ""
        did = 1
        for p in parts:
            cur = f"{cur}::{p}" if cur else p
            if cur not in deck_ids_by_name:
                did = deterministic_deck_id(cur)
                while str(did) in decks_json:
                    did += 1
                deck_ids_by_name[cur] = did
                decks_json[str(did)] = _make_deck_entry(did, cur, now_sec)
            did = deck_ids_by_name[cur]
        return did

    note_rows: List[Tuple[Any, ...]] = []
    card_rows: List[Tuple[Any, ...]] = []
    seen_guids: set[str] = set()
    next_nid = base_ms
    next_cid = base_ms

    for fpath in sorted(md_files):
        if not fpath.is_file():
            continue
        stats["files"] += 1
        try:
            raw = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):  # REV-006: unreadable file must not abort export
            stats["skipped"] += 1
            continue
        meta, body = sync_md.parse_frontmatter(raw)
        blocks = sync_md.split_card_blocks(body)

        for idx, raw_block in enumerate(blocks):
            card = sync_md.parse_card_block(raw_block, idx, meta)
            if card.status in ("deleted", "delete"):
                stats["skipped"] += 1
                continue
            if card.status == "draft" and not include_drafts:
                stats["skipped"] += 1
                continue

            try:
                model_name, fields = sync_md.extract_fields(
                    card, fpath.parent, client=None, dry_run=True
                )
            except ValueError:
                stats["skipped"] += 1
                continue

            if model_name == "Cloze":
                mid = CLOZE_MODEL_ID
                flds_list = [fields.get("Text", ""), fields.get("Extra", "")]
                clz_nums = sorted(
                    {int(m) for m in re.findall(r"\{\{c(\d+)::", flds_list[0])}
                )
                ords = [n - 1 for n in clz_nums if n >= 1] or [0]
            else:
                mid = BASIC_MODEL_ID
                # N1 (round-8): warn for ANY >2-field custom model — the old
                # warning only fired in the positional branch, so models with
                # Front/Back PLUS extra fields dropped them silently.
                if len(fields) > 2:
                    print(f"WARNING: {fpath.name} #{idx + 1}: model '{model_name}' has "
                          f"{len(fields)} fields — extra fields dropped in Basic export",
                          file=sys.stderr)
                    stats.setdefault("field_drops", 0)
                    stats["field_drops"] += len(fields) - 2
                if "Front" in fields or "Back" in fields:
                    flds_list = [fields.get("Front", ""), fields.get("Back", "")]
                else:
                    vals = list(fields.values())
                    flds_list = [vals[0] if vals else "", vals[1] if len(vals) > 1 else ""]
                ords = [0]

            guid_seed = card.external_id or f"{card.deck}|{model_name}|{'|'.join(flds_list)}"
            guid = deterministic_guid(guid_seed)
            if guid in seen_guids:
                stats["skipped"] += 1
                continue
            seen_guids.add(guid)

            did = ensure_deck_hierarchy(card.deck)
            tags = list(card.tags)
            # REV-007 (F10): drafts exported via --include-drafts must land in
            # Anki SUSPENDED (queue=-1) with an ai-draft tag, mirroring
            # `anki-sync-md --push-drafts-suspended`. They must never enter
            # the active queue (LEARNING-CONSTITUTION §1 human gate).
            if card.status == "draft" and "ai-draft" not in tags:
                tags.append("ai-draft")
            tags_str = f" {' '.join(tags)} " if tags else ""
            flds_joined = "\x1f".join(flds_list)
            sfld = _strip_html(flds_list[0])
            csum = _field_checksum(sfld)

            # REV-004: track referenced media — .apkg media is not bundled (yet),
            # so warn instead of silently producing broken <img> on import
            for _m in re.findall(r'<img[^>]+src="([^"]+)"', flds_joined):
                stats.setdefault("media_missing", set()).add(_m)

            nid = next_nid
            next_nid += 1
            note_rows.append(
                (nid, guid, mid, now_sec, -1, tags_str, flds_joined, sfld, csum, 0, "")
            )
            stats["notes"] += 1

            queue = -1 if card.status in ("suspend", "draft") else 0
            for ord_idx in ords:
                due_val = deck_due_counter.get(did, 0) + 1
                deck_due_counter[did] = due_val
                cid = next_cid
                next_cid += 1
                card_rows.append(
                    (cid, nid, did, ord_idx, now_sec, -1, 0, queue, due_val, 0, 0, 0, 0, 0, 0, 0, 0, "")
                )
                stats["cards"] += 1

    stats["decks"] = len(decks_json)
    output_apkg.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="apkg_build_") as tmpdir:
        tmp_path = Path(tmpdir)
        db_path = tmp_path / "collection.anki2"
        con = sqlite3.connect(str(db_path))
        try:
            con.executescript(
                """
                CREATE TABLE col (
                    id integer primary key,
                    crt integer not null,
                    mod integer not null,
                    scm integer not null,
                    ver integer not null,
                    dty integer not null,
                    usn integer not null,
                    ls integer not null,
                    conf text not null,
                    models text not null,
                    decks text not null,
                    dconf text not null,
                    tags text not null
                );
                CREATE TABLE notes (
                    id integer primary key,
                    guid text not null,
                    mid integer not null,
                    mod integer not null,
                    usn integer not null,
                    tags text not null,
                    flds text not null,
                    sfld integer not null,
                    csum integer not null,
                    flags integer not null,
                    data text not null
                );
                CREATE TABLE cards (
                    id integer primary key,
                    nid integer not null,
                    did integer not null,
                    ord integer not null,
                    mod integer not null,
                    usn integer not null,
                    type integer not null,
                    queue integer not null,
                    due integer not null,
                    ivl integer not null,
                    factor integer not null,
                    reps integer not null,
                    lapses integer not null,
                    left integer not null,
                    odue integer not null,
                    odid integer not null,
                    flags integer not null,
                    data text not null
                );
                CREATE TABLE revlog (
                    id integer primary key,
                    cid integer not null,
                    usn integer not null,
                    ease integer not null,
                    ivl integer not null,
                    lastIvl integer not null,
                    factor integer not null,
                    time integer not null,
                    type integer not null
                );
                CREATE TABLE graves (
                    usn integer not null,
                    oid integer not null,
                    type integer not null
                );
                CREATE INDEX ix_notes_usn on notes (usn);
                CREATE INDEX ix_cards_usn on cards (usn);
                CREATE INDEX ix_revlog_usn on revlog (usn);
                CREATE INDEX ix_cards_nid on cards (nid);
                CREATE INDEX ix_cards_sched on cards (did, queue, due);
                CREATE INDEX ix_revlog_cid on revlog (cid);
                CREATE INDEX ix_notes_csum on notes (csum);
                """
            )
            conf = {
                "nextPos": 1,
                "estTimes": True,
                "activeDecks": [1],
                "sortType": "noteFld",
                "timeLim": 0,
                "sortBackwards": False,
                "addToCur": True,
                "curDeck": 1,
                "newBury": True,
                "newSpread": 0,
                "dueCounts": True,
                "curModel": str(BASIC_MODEL_ID),
                "collapseTime": 1200,
            }
            dconf = {
                "1": {
                    "id": 1,
                    "mod": 0,
                    "name": "Default",
                    "usn": 0,
                    "maxTaken": 60,
                    "autoplay": True,
                    "timer": 0,
                    "replayq": True,
                    "new": {"bury": True, "delays": [1, 10], "initialFactor": 2500, "ints": [1, 4, 7], "order": 1, "perDay": 20},
                    "rev": {"bury": True, "ease4": 1.3, "fuzz": 0.05, "ivlFct": 1, "maxIvl": 36500, "minSpace": 1, "perDay": 200},
                    "lapse": {"delays": [10], "leechAction": 0, "leechFails": 8, "minInt": 1, "mult": 0},
                }
            }
            con.execute(
                "INSERT INTO col VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    1,
                    now_sec,
                    base_ms,
                    base_ms,
                    11,
                    0,
                    0,
                    0,
                    json.dumps(conf),
                    json.dumps(_build_models_json(now_sec)),
                    json.dumps(decks_json),
                    json.dumps(dconf),
                    "{}",
                ),
            )
            con.executemany(
                "INSERT INTO notes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                note_rows,
            )
            con.executemany(
                "INSERT INTO cards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                card_rows,
            )
            con.commit()
        finally:
            con.close()

        fd, tmp_zip = tempfile.mkstemp(
            prefix=f".{output_apkg.name}.", dir=str(output_apkg.parent)
        )
        os.close(fd)
        try:
            with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.write(db_path, "collection.anki2")
                zf.writestr("media", "{}")
            os.replace(tmp_zip, output_apkg)
        except Exception:
            if os.path.exists(tmp_zip):
                os.unlink(tmp_zip)
            raise

    missing = sorted(stats.pop("media_missing", set()))
    if missing:
        stats["media_missing"] = missing
        print(f"WARNING: {len(missing)} referenced media file(s) not bundled in .apkg "
              f"(images will be broken on import): {', '.join(missing[:5])}"
              + (" ..." if len(missing) > 5 else ""), file=sys.stderr)
    return stats
