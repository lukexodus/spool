#!/usr/bin/env python3
"""
profile_adapter.py - Dual-channel Anki adapter for Declarative Study Profiles.

Channel 1 (Live Read & Write): AnkiConnect JSON-RPC 2.0 `/api/v1` endpoint.
Channel 2 (Read-Only Fallback): Direct SQLite `?mode=ro&immutable=1` + Anki
protobuf decoding when Anki desktop is closed.
"""

from __future__ import annotations

import json
import sqlite3
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_ANKICONNECT_BASE_URL = "http://127.0.0.1:8765"
DEFAULT_COLLECTION_DB = (
    Path.home() / ".local" / "share" / "Anki2" / "lukexodus" / "collection.anki2"
)

# Public /api/v1 setting key -> native DeckConfig.Config protobuf field name
PRESET_SCALAR_FIELDS: Dict[str, str] = {
    "desiredRetention": "desired_retention",
    "learnStepsMinutes": "learn_steps",
    "relearnStepsMinutes": "relearn_steps",
    "newPerDay": "new_per_day",
    "reviewsPerDay": "reviews_per_day",
    "maximumIntervalDays": "maximum_review_interval",
    "buryNew": "bury_new",
    "buryReviews": "bury_reviews",
    "buryDayLearning": "bury_interday_learning",
    "leechThreshold": "leech_threshold",
}

PRESET_ENUM_FIELDS: Dict[str, tuple[str, Dict[str, str]]] = {
    "newGatherOrder": (
        "new_card_gather_priority",
        {
            "deck": "NEW_CARD_GATHER_PRIORITY_DECK",
            "lowestPosition": "NEW_CARD_GATHER_PRIORITY_LOWEST_POSITION",
            "highestPosition": "NEW_CARD_GATHER_PRIORITY_HIGHEST_POSITION",
            "randomNotes": "NEW_CARD_GATHER_PRIORITY_RANDOM_NOTES",
            "randomCards": "NEW_CARD_GATHER_PRIORITY_RANDOM_CARDS",
            "deckThenRandomNotes": "NEW_CARD_GATHER_PRIORITY_DECK_THEN_RANDOM_NOTES",
        },
    ),
    "newSortOrder": (
        "new_card_sort_order",
        {
            "template": "NEW_CARD_SORT_ORDER_TEMPLATE",
            "none": "NEW_CARD_SORT_ORDER_NO_SORT",
            "templateThenRandom": "NEW_CARD_SORT_ORDER_TEMPLATE_THEN_RANDOM",
            "randomNoteThenTemplate": "NEW_CARD_SORT_ORDER_RANDOM_NOTE_THEN_TEMPLATE",
            "randomCard": "NEW_CARD_SORT_ORDER_RANDOM_CARD",
        },
    ),
    "reviewOrder": (
        "review_order",
        {
            "day": "REVIEW_CARD_ORDER_DAY",
            "dayThenDeck": "REVIEW_CARD_ORDER_DAY_THEN_DECK",
            "deckThenDay": "REVIEW_CARD_ORDER_DECK_THEN_DAY",
            "intervalAscending": "REVIEW_CARD_ORDER_INTERVALS_ASCENDING",
            "intervalDescending": "REVIEW_CARD_ORDER_INTERVALS_DESCENDING",
            "easeAscending": "REVIEW_CARD_ORDER_EASE_ASCENDING",
            "easeDescending": "REVIEW_CARD_ORDER_EASE_DESCENDING",
            "retrievabilityAscending": "REVIEW_CARD_ORDER_RETRIEVABILITY_ASCENDING",
            "random": "REVIEW_CARD_ORDER_RANDOM",
            "added": "REVIEW_CARD_ORDER_ADDED",
            "reverseAdded": "REVIEW_CARD_ORDER_REVERSE_ADDED",
            "retrievabilityDescending": "REVIEW_CARD_ORDER_RETRIEVABILITY_DESCENDING",
            "relativeOverdueness": "REVIEW_CARD_ORDER_RELATIVE_OVERDUENESS",
        },
    ),
    "newMix": (
        "new_mix",
        {
            "mixed": "REVIEW_MIX_MIX_WITH_REVIEWS",
            "afterReviews": "REVIEW_MIX_AFTER_REVIEWS",
            "beforeReviews": "REVIEW_MIX_BEFORE_REVIEWS",
        },
    ),
    "dayLearningMix": (
        "interday_learning_mix",
        {
            "mixed": "REVIEW_MIX_MIX_WITH_REVIEWS",
            "afterReviews": "REVIEW_MIX_AFTER_REVIEWS",
            "beforeReviews": "REVIEW_MIX_BEFORE_REVIEWS",
        },
    ),
    "leechAction": (
        "leech_action",
        {
            "suspend": "LEECH_ACTION_SUSPEND",
            "tagOnly": "LEECH_ACTION_TAG_ONLY",
        },
    ),
}


class AnkiProfileAdapterError(RuntimeError):
    """Raised when AnkiConnect /api/v1 or read-only SQLite access fails."""


@dataclass
class DeckRecord:
    id: str
    name: str
    kind: str
    preset_id: Optional[str]


@dataclass
class PresetRecord:
    id: str
    name: str
    settings: Dict[str, Any] = field(default_factory=dict)
    has_optimized_fsrs: bool = False


@dataclass
class CollectionSnapshot:
    source: str
    scheduler: str
    decks: List[DeckRecord] = field(default_factory=list)
    presets: List[PresetRecord] = field(default_factory=list)


def _has_optimized_fsrs(settings: Dict[str, Any]) -> bool:
    for key in ("fsrsParameters6", "fsrsParameters5", "fsrsParameters4"):
        vals = settings.get(key)
        if isinstance(vals, list) and len(vals) > 0:
            return True
    return False


class AnkiConnectV1Client:
    """JSON-RPC 2.0 client for AnkiConnect `/api/v1`."""

    def __init__(
        self,
        base_url: str = DEFAULT_ANKICONNECT_BASE_URL,
        timeout: float = 5.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.endpoint = f"{self.base_url}/api/v1"
        self.timeout = timeout
        self._next_id = 1

    def call(self, method: str, **params: Any) -> Any:
        req_id = self._next_id
        self._next_id += 1
        payload = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": method,
                "params": params,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise AnkiProfileAdapterError(
                f"AnkiConnect /api/v1 HTTP {exc.code} for '{method}': {exc.reason}"
            ) from exc
        except urllib.error.URLError as exc:
            raise AnkiProfileAdapterError(
                f"Cannot reach AnkiConnect at {self.endpoint} ({exc.reason}). Is Anki running?"
            ) from exc
        except Exception as exc:
            raise AnkiProfileAdapterError(
                f"AnkiConnect /api/v1 request failed for '{method}': {exc}"
            ) from exc

        if not isinstance(data, dict):
            raise AnkiProfileAdapterError(f"Malformed JSON-RPC response for '{method}': {data}")
        if "error" in data and data["error"] is not None:
            err = data["error"]
            msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            raise AnkiProfileAdapterError(f"AnkiConnect '{method}' error: {msg}")
        result = data.get("result")
        if (
            method != "operations.get"
            and isinstance(result, dict)
            and "operationId" in result
            and "method" in result
        ):
            return self._await_operation(str(result["operationId"]), method)
        return result

    def _await_operation(
        self, op_id: str, method: str, timeout: float = 30.0
    ) -> Any:
        deadline = time.monotonic() + timeout
        while True:
            op = self.call("operations.get", operationId=op_id)
            state = op.get("state") if isinstance(op, dict) else None
            if state == "succeeded":
                return op.get("result")
            if state in ("failed", "cancelled"):
                err = op.get("error") or {}
                msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                raise AnkiProfileAdapterError(
                    f"AnkiConnect '{method}' operation {op_id} {state}: {msg}"
                )
            if time.monotonic() >= deadline:
                raise AnkiProfileAdapterError(
                    f"AnkiConnect '{method}' operation {op_id} timed out after {timeout}s"
                )
            time.sleep(0.05)

    def snapshot(self) -> CollectionSnapshot:
        col_info = self.call("collection.get")
        scheduler = str(col_info.get("scheduler") or "unknown")
        raw_decks = self.call("decks.list") or []
        raw_presets = self.call("deckPresets.list") or []

        decks = [
            DeckRecord(
                id=str(d["id"]),
                name=str(d["name"]),
                kind=str(d.get("kind") or "normal"),
                preset_id=str(d["presetId"]) if d.get("presetId") is not None else None,
            )
            for d in raw_decks
        ]

        presets: List[PresetRecord] = []
        for p in raw_presets:
            full = self.call("deckPresets.get", preset={"id": str(p["id"])})
            settings = dict(full.get("settings") or {})
            presets.append(
                PresetRecord(
                    id=str(full["id"]),
                    name=str(full["name"]),
                    settings=settings,
                    has_optimized_fsrs=_has_optimized_fsrs(settings),
                )
            )

        return CollectionSnapshot(
            source=f"ankiconnect:{self.endpoint}",
            scheduler=scheduler,
            decks=decks,
            presets=presets,
        )

    def create_preset(self, name: str, clone_from_id: str = "1") -> PresetRecord:
        res = self.call(
            "deckPresets.create",
            name=name,
            cloneFrom={"id": str(clone_from_id)},
        )
        settings = dict(res.get("settings") or {})
        return PresetRecord(
            id=str(res["id"]),
            name=str(res["name"]),
            settings=settings,
            has_optimized_fsrs=_has_optimized_fsrs(settings),
        )

    def update_preset(
        self,
        preset_id: str,
        name: Optional[str] = None,
        settings: Optional[Dict[str, Any]] = None,
        reschedule_fsrs: bool = False,
    ) -> PresetRecord:
        params: Dict[str, Any] = {
            "preset": {"id": str(preset_id)},
            "rescheduleFsrs": bool(reschedule_fsrs),
        }
        if name is not None:
            params["name"] = name
        if settings is not None:
            params["settings"] = settings
        res = self.call("deckPresets.update", **params)
        out_settings = dict(res.get("settings") or {})
        return PresetRecord(
            id=str(res["id"]),
            name=str(res["name"]),
            settings=out_settings,
            has_optimized_fsrs=_has_optimized_fsrs(out_settings),
        )

    def assign_decks(
        self,
        deck_ids: List[str],
        preset_id: str,
        reschedule_fsrs: bool = False,
    ) -> Any:
        return self.call(
            "deckPresets.assign",
            decks=[{"id": str(did)} for did in deck_ids],
            preset={"id": str(preset_id)},
            rescheduleFsrs=bool(reschedule_fsrs),
        )

    def delete_preset(self, preset_id: str, replacement_id: str = "1") -> Any:
        return self.call(
            "deckPresets.delete",
            preset={"id": str(preset_id)},
            replacement={"id": str(replacement_id)},
        )


class SqliteReadOnlyReader:
    """Read-only SQLite fallback (`?mode=ro&immutable=1`) for inspecting Anki when closed."""

    def __init__(self, db_path: Path = DEFAULT_COLLECTION_DB) -> None:
        self.db_path = db_path

    def snapshot(self) -> CollectionSnapshot:
        if not self.db_path.is_file():
            raise AnkiProfileAdapterError(f"Anki database not found at {self.db_path}")

        try:
            from anki import deck_config_pb2, decks_pb2
        except ImportError as exc:
            raise AnkiProfileAdapterError(
                "Python 'anki' protobuf module is required for offline SQLite inspection."
            ) from exc

        con = sqlite3.connect(f"file:{self.db_path}?mode=ro&immutable=1", uri=True)
        try:
            fsrs_row = con.execute("SELECT val FROM config WHERE key = 'fsrs'").fetchone()
            scheduler = (
                "fsrs"
                if fsrs_row and fsrs_row[0] in (b"true", "true", 1, b"1")
                else "sm2"
            )

            decks: List[DeckRecord] = []
            for did, raw_name, kind_blob in con.execute(
                "SELECT id, name, kind FROM decks"
            ).fetchall():
                name = str(raw_name).replace("\x1f", "::")
                kind_msg = decks_pb2.Deck.KindContainer()
                kind_msg.ParseFromString(kind_blob)
                if kind_msg.HasField("normal"):
                    decks.append(
                        DeckRecord(
                            id=str(did),
                            name=name,
                            kind="normal",
                            preset_id=str(kind_msg.normal.config_id),
                        )
                    )
                else:
                    decks.append(
                        DeckRecord(id=str(did), name=name, kind="filtered", preset_id=None)
                    )
            decks.sort(key=lambda d: d.name.lower())

            cfg_desc = deck_config_pb2.DeckConfig.Config.DESCRIPTOR
            presets: List[PresetRecord] = []
            for cid, cname, cfg_blob in con.execute(
                "SELECT id, name, config FROM deck_config"
            ).fetchall():
                cfg = deck_config_pb2.DeckConfig.Config()
                cfg.ParseFromString(cfg_blob)
                settings: Dict[str, Any] = {}
                for public_key, native_key in PRESET_SCALAR_FIELDS.items():
                    if native_key in cfg_desc.fields_by_name:
                        val = getattr(cfg, native_key)
                        settings[public_key] = (
                            list(val)
                            if cfg_desc.fields_by_name[native_key].is_repeated
                            else val
                        )
                for public_key, (native_key, enum_map) in PRESET_ENUM_FIELDS.items():
                    field_desc = cfg_desc.fields_by_name.get(native_key)
                    if field_desc is None or field_desc.enum_type is None:
                        continue
                    num = getattr(cfg, native_key)
                    enum_val = field_desc.enum_type.values_by_number.get(num)
                    if enum_val is None:
                        continue
                    rev_map = {v: k for k, v in enum_map.items()}
                    if enum_val.name in rev_map:
                        settings[public_key] = rev_map[enum_val.name]

                has_opt = any(
                    len(list(getattr(cfg, attr, []))) > 0
                    for attr in ("fsrs_params_6", "fsrs_params_5", "fsrs_params_4")
                )
                presets.append(
                    PresetRecord(
                        id=str(cid),
                        name=str(cname),
                        settings=settings,
                        has_optimized_fsrs=has_opt,
                    )
                )
            presets.sort(key=lambda p: (p.id != "1", p.name.lower()))

            return CollectionSnapshot(
                source=f"sqlite-ro:{self.db_path}",
                scheduler=scheduler,
                decks=decks,
                presets=presets,
            )
        finally:
            con.close()


def load_snapshot_auto(
    base_url: str = DEFAULT_ANKICONNECT_BASE_URL,
    db_path: Path = DEFAULT_COLLECTION_DB,
) -> CollectionSnapshot:
    """Try live AnkiConnect /api/v1 first; fall back to read-only SQLite if Anki is closed."""
    client = AnkiConnectV1Client(base_url=base_url, timeout=1.5)
    try:
        return client.snapshot()
    except AnkiProfileAdapterError:
        return SqliteReadOnlyReader(db_path=db_path).snapshot()
