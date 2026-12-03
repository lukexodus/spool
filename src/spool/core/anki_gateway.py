#!/usr/bin/env python3
"""
core/anki_gateway.py - AnkiGateway: the single facade feature code uses for ALL
Anki access. Tries live AnkiConnect first (short timeout), falls back to
read-only SQLite when the Anki GUI is closed — the semantics the Omarchy bar
widget (`anki-due`) and `anki-mcp` already rely on.

Read paths NEVER write to Anki or the DB. Revlog only exists in SQLite, so
revlog-backed methods are explicitly SQLite-channel.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Optional  # Dict used in notes_full/models returns

from . import sqlite_ro
from .anki_connect import (
    DEFAULT_BASE_URL,
    AnkiAccessError,
    AnkiConnectV1Client,
    AnkiConnectV6Client,
)
from .models import CardRow, ColInfo, DeckRow, NoteFull, NoteRow, RevlogRow
from .paths import Paths, default_paths


class AnkiGateway:
    """Unified read access to Anki: AnkiConnect (live) + SQLite-RO (offline)."""

    def __init__(
        self,
        paths: Optional[Paths] = None,
        base_url: str = DEFAULT_BASE_URL,
        db_path: Optional[Path] = None,
        live_timeout: float = 1.0,
    ) -> None:
        self.paths = paths or default_paths()
        self.base_url = base_url
        self.db_path = db_path or self.paths.collection_db
        self.live_timeout = live_timeout
        self._v6: Optional[AnkiConnectV6Client] = None
        self._v1: Optional[AnkiConnectV1Client] = None
        self._live: Optional[bool] = None

    # -- channel detection --------------------------------------------------

    def live_available(self) -> bool:
        if self._live is None:
            try:
                self.v6().invoke("version")
                self._live = True
            except AnkiAccessError:
                self._live = False
        return self._live

    @property
    def channel(self) -> str:
        if self.live_available():
            return "ankiconnect"
        if self.db_path.is_file():
            return "sqlite-ro"
        return "none"

    def v6(self) -> AnkiConnectV6Client:
        if self._v6 is None:
            self._v6 = AnkiConnectV6Client(self.base_url, timeout=self.live_timeout)
        return self._v6

    def v1(self) -> AnkiConnectV1Client:
        if self._v1 is None:
            self._v1 = AnkiConnectV1Client(self.base_url, timeout=max(self.live_timeout, 5.0))
        return self._v1

    def invoke(self, action: str, **params: Any) -> Any:
        """Live v6 call. Raises AnkiAccessError if Anki is closed."""
        return self.v6().invoke(action, **params)

    def version(self) -> Optional[int]:
        try:
            return int(self.v6().invoke("version"))
        except (AnkiAccessError, TypeError, ValueError):
            return None

    # -- SQLite channel -----------------------------------------------------

    def connect(self):
        return sqlite_ro.connect_ro(self.db_path)

    def col_info(self) -> ColInfo:
        con = self.connect()
        try:
            return sqlite_ro.fetch_col_info(con)
        finally:
            con.close()

    def config_flag(self, key: str) -> Optional[str]:
        if not self.db_path.is_file():
            return None
        con = self.connect()
        try:
            return sqlite_ro.fetch_config_flag(con, key)
        finally:
            con.close()

    def scheduler(self) -> str:
        flag = self.config_flag("fsrs")
        if flag in ("true", "1"):
            return "fsrs"
        if flag is not None:
            return "sm2"
        return "unknown"

    def decks(self) -> List[DeckRow]:
        con = self.connect()
        try:
            return sqlite_ro.fetch_decks(con)
        finally:
            con.close()

    def cards(self, did: Optional[int] = None) -> List[CardRow]:
        con = self.connect()
        try:
            return sqlite_ro.fetch_cards(con, did=did)
        finally:
            con.close()

    def notes(self, note_ids: Optional[List[int]] = None) -> List[NoteRow]:
        con = self.connect()
        try:
            return sqlite_ro.fetch_notes(con, note_ids=note_ids)
        finally:
            con.close()

    def notes_full(self) -> List[NoteFull]:
        con = self.connect()
        try:
            return sqlite_ro.fetch_notes_full(con)
        finally:
            con.close()

    def model_field_names(self) -> Dict[int, List[str]]:
        """mid -> real field names decoded from notetypes.config (offline schema)."""
        if not self.db_path.is_file():
            return {}
        con = self.connect()
        try:
            return sqlite_ro.fetch_model_field_names(con)
        finally:
            con.close()

    def models(self) -> Dict[int, str]:
        con = self.connect()
        try:
            return sqlite_ro.fetch_models(con)
        finally:
            con.close()

    def revlog(self, days: int = 90) -> List[RevlogRow]:
        """Revlog is SQLite-only. `days` back from now, in ms epochs."""
        if not self.db_path.is_file():  # F11: live channel up but DB absent -> explicit empty
            return []
        since_ms = int((time.time() - days * 86400) * 1000)
        con = self.connect()
        try:
            return sqlite_ro.fetch_revlog(con, since_ms)
        finally:
            con.close()

    def due_counts(self) -> Dict[int, Dict[str, Any]]:
        con = self.connect()
        try:
            info = sqlite_ro.fetch_col_info(con)
            return sqlite_ro.fetch_due_counts(con, info.days_since_crt)
        finally:
            con.close()

    def forecast(self, horizon_days: int = 7) -> Dict[int, Dict[str, int]]:
        con = self.connect()
        try:
            info = sqlite_ro.fetch_col_info(con)
            return sqlite_ro.fetch_forecast(con, info.days_since_crt, horizon_days)
        finally:
            con.close()

    def due_note_rows(self, deck_name: str = "", limit: int = 50) -> List[dict]:
        """REV-006 (D-04): offline due cards hydrated with note fields/models, so
        feature modules (review, pull) never open sqlite connections themselves.
        Returns dicts with card_id/nid/deck/flds/model/tags/lapses."""
        if not self.db_path.is_file():
            return []
        con = self.connect()
        try:
            info = sqlite_ro.fetch_col_info(con)
            decks = sqlite_ro.fetch_decks(con)
            if deck_name:
                dids = [d.id for d in decks
                        if deck_name.lower() in d.name.replace("\x1f", "::").lower()]
                cids: List[int] = []
                for d in dids:
                    cids += sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=d)[:limit]
                cids = cids[:limit]
            else:
                cids = sqlite_ro.fetch_due_card_ids(con, info.days_since_crt)[:limit]
            cards = {c.id: c for c in sqlite_ro.fetch_cards(con) if c.id in set(cids)}
            deck_of = {d.id: d.name.replace("\x1f", "::") for d in decks}
            notes = {n.id: n for n in sqlite_ro.fetch_notes_full(con)}
            models = sqlite_ro.fetch_models(con)
            out = []
            for cid in cids:
                c = cards.get(cid)
                n = notes.get(c.nid) if c is not None else None
                if c is None or n is None:
                    continue
                out.append({
                    "card_id": c.id, "nid": n.id, "deck": deck_of.get(c.did, ""),
                    "flds": n.flds, "model": models.get(n.mid, "Basic"),
                    "tags": n.tags, "lapses": c.lapses,
                })
            return out
        finally:
            con.close()

    def leech_notes(self, min_lapses: int = 3, limit: int = 20) -> List[dict]:
        if not self.db_path.is_file():  # F11: live channel up but DB absent -> explicit empty
            return []
        con = self.connect()
        try:
            return sqlite_ro.fetch_leech_notes(con, min_lapses, limit)
        finally:
            con.close()

    def deck_fsrs_summary(self, leech_lapses: int = 3) -> List[dict]:
        """Per-deck FSRS memory stability/difficulty + leech summary (SQLite-RO)."""
        if not self.db_path.is_file():
            return []
        con = self.connect()
        try:
            info = sqlite_ro.fetch_col_info(con)
            return sqlite_ro.fetch_deck_fsrs_summary(
                con, info.days_since_crt, leech_lapses=leech_lapses
            )
        finally:
            con.close()

    def deck_lemmas(self, deck_prefix: str = "", limit: int = 12) -> List[dict]:
        """Top due/weak vocabulary items from decks matching `deck_prefix` (SQLite-RO)."""
        if not self.db_path.is_file():
            return []
        con = self.connect()
        try:
            info = sqlite_ro.fetch_col_info(con)
            return sqlite_ro.fetch_deck_lemmas(
                con, deck_prefix, info.days_since_crt, limit=limit
            )
        finally:
            con.close()

    # -- live-first high-level reads ----------------------------------------

    def due_card_ids(self, deck_name: str = "") -> List[int]:
        """Card ids due now. Live findCards first; SQLite fallback. deck_name filters by substring."""
        if self.live_available():
            try:
                q = "is:due"
                if deck_name:
                    # REV-006: substring match to agree with the offline SQL filter
                    esc = deck_name.replace("\\", "\\\\").replace('"', '\\"')
                    q = f'is:due deck:"*{esc}*"'
                return [int(c) for c in (self.invoke("findCards", query=q) or [])]
            except AnkiAccessError:
                pass
        con = self.connect()
        try:
            info = sqlite_ro.fetch_col_info(con)
            if deck_name:
                # REV-004: collect ALL matching (sub)decks; [] when none match (never all decks)
                dids = [d.id for d in sqlite_ro.fetch_decks(con)
                        if deck_name.lower() in d.name.replace("\x1f", "::").lower()]
                if not dids:
                    return []
                out = []
                for d in dids:
                    out += sqlite_ro.fetch_due_card_ids(con, info.days_since_crt, did=d)
                return out
            return sqlite_ro.fetch_due_card_ids(con, info.days_since_crt)
        finally:
            con.close()

    def due_summary(self) -> Dict[str, Any]:
        """Total due + per-deck breakdown. Live AnkiConnect first, SQLite fallback."""
        if self.live_available():
            try:
                due_ids = self.invoke("findCards", query="is:due") or []
                decks = self.invoke("deckNames") or []
                return {
                    "source": "ankiconnect",
                    "total_due": len(due_ids),
                    "deck_count": len(decks),
                }
            except AnkiAccessError:
                pass
        if self.db_path.is_file():
            counts = self.due_counts()
            return {
                "source": "sqlite-ro",
                "total_due": sum(c["due"] for c in counts.values()),
                "decks": [
                    {"deck": c["deck"], "due": c["due"], "new": c["new"], "total": c["total"]}
                    for c in sorted(counts.values(), key=lambda c: -c["due"])
                ],
            }
        return {"source": "none", "total_due": 0, "decks": []}
