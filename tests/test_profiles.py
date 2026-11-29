#!/usr/bin/env python3
"""Offline unittest suite for Declarative Anki Study Profiles (`anki-profile`)."""

from __future__ import annotations

import copy
import json
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from anki_forge import profile_adapter, profile_compiler, profiles


REPO_ROOT = Path(__file__).resolve().parent.parent
REAL_CATALOG = REPO_ROOT / "config" / "study-profiles.json"
REAL_ASSIGNMENTS = REPO_ROOT / "config" / "deck-assignments.json"


def _default_preset_settings() -> dict:
    return {
        "desiredRetention": 0.90,
        "newGatherOrder": "deck",
        "newSortOrder": "template",
        "reviewOrder": "day",
        "newMix": "mixed",
        "dayLearningMix": "mixed",
        "learnStepsMinutes": [1.0, 10.0],
        "relearnStepsMinutes": [10.0],
        "newPerDay": 20,
        "reviewsPerDay": 200,
        "maximumIntervalDays": 36500,
        "buryNew": False,
        "buryReviews": False,
        "buryDayLearning": False,
        "leechAction": "suspend",
        "leechThreshold": 8,
        "fsrsParameters6": [],
    }


class MockAnkiV1State:
    def __init__(self) -> None:
        self.scheduler = "fsrs"
        self.next_pid = 2000
        self.next_op = 1
        self.operations: dict[str, dict] = {}
        self.presets = {
            "1": {"id": "1", "name": "Default", "settings": _default_preset_settings()},
            "999": {"id": "999", "name": "OldLegacyUnused", "settings": _default_preset_settings()},
        }
        self.decks = {
            "1": {"id": "1", "name": "Default", "kind": "normal", "presetId": "1"},
            "10": {"id": "10", "name": "Languages::Japanese", "kind": "normal", "presetId": "1"},
            "11": {"id": "11", "name": "Languages::Japanese::Core", "kind": "normal", "presetId": "1"},
            "12": {"id": "12", "name": "Languages::Hebrew-Modern", "kind": "normal", "presetId": "1"},
            "13": {"id": "13", "name": "Languages::English-Vocabulary", "kind": "normal", "presetId": "1"},
            "14": {"id": "14", "name": "Tech::Lukes-Dev", "kind": "normal", "presetId": "1"},
            "15": {"id": "15", "name": "Summrize::Psychology::Book1", "kind": "normal", "presetId": "1"},
            "16": {"id": "16", "name": "Summrize::Business::Book2", "kind": "normal", "presetId": "1"},
        }
        self.calls: list[tuple[str, dict]] = []


def make_v1_handler(state: MockAnkiV1State):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def do_POST(self) -> None:
            if self.path != "/api/v1":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            method = req["method"]
            params = req.get("params", {})
            state.calls.append((method, copy.deepcopy(params)))

            result = None
            err = None

            if method == "collection.get":
                result = {"profile": "test", "session": "s1", "scheduler": state.scheduler}
            elif method == "decks.list":
                result = list(state.decks.values())
            elif method == "deckPresets.list":
                result = [{"id": p["id"], "name": p["name"]} for p in state.presets.values()]
            elif method == "deckPresets.get":
                ref = params["preset"]
                found = next(
                    (
                        p
                        for p in state.presets.values()
                        if p["id"] == ref.get("id") or p["name"] == ref.get("name")
                    ),
                    None,
                )
                if found is None:
                    err = {"code": -32000, "message": "Preset not found"}
                else:
                    result = copy.deepcopy(found)
            elif method == "deckPresets.create":
                pid = str(state.next_pid)
                state.next_pid += 1
                clone_id = str((params.get("cloneFrom") or {}).get("id") or "1")
                base_settings = copy.deepcopy(state.presets[clone_id]["settings"])
                state.presets[pid] = {
                    "id": pid,
                    "name": params["name"],
                    "settings": base_settings,
                }
                result = copy.deepcopy(state.presets[pid])
            elif method == "operations.get":
                op_id = params["operationId"]
                if op_id not in state.operations:
                    err = {"code": -32000, "message": "Operation not found"}
                else:
                    result = copy.deepcopy(state.operations[op_id])
            elif method == "deckPresets.update":
                ref = params["preset"]
                pid = str(ref["id"])
                p = state.presets[pid]
                if params.get("name"):
                    p["name"] = params["name"]
                if params.get("settings"):
                    p["settings"].update(copy.deepcopy(params["settings"]))
                op_id = f"op-{state.next_op}"
                state.next_op += 1
                state.operations[op_id] = {
                    "operationId": op_id,
                    "state": "succeeded",
                    "result": copy.deepcopy(p),
                }
                result = {"operationId": op_id, "method": method, "session": "s1"}
            elif method == "deckPresets.assign":
                pid = str(params["preset"]["id"])
                for dref in params["decks"]:
                    did = str(dref["id"])
                    state.decks[did]["presetId"] = pid
                op_id = f"op-{state.next_op}"
                state.next_op += 1
                state.operations[op_id] = {
                    "operationId": op_id,
                    "state": "succeeded",
                    "result": {"items": []},
                }
                result = {"operationId": op_id, "method": method, "session": "s1"}
            elif method == "deckPresets.delete":
                pid = str(params["preset"]["id"])
                rep = str((params.get("replacement") or {}).get("id") or "1")
                for d in state.decks.values():
                    if d["presetId"] == pid:
                        d["presetId"] = rep
                state.presets.pop(pid, None)
                op_id = f"op-{state.next_op}"
                state.next_op += 1
                state.operations[op_id] = {
                    "operationId": op_id,
                    "state": "succeeded",
                    "result": {"changed": True},
                }
                result = {"operationId": op_id, "method": method, "session": "s1"}
            else:
                err = {"code": -32601, "message": f"Unknown method {method}"}

            resp_obj = {"jsonrpc": "2.0", "id": req.get("id")}
            if err:
                resp_obj["error"] = err
            else:
                resp_obj["result"] = result
            raw = json.dumps(resp_obj).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    return Handler


class ProfileSystemTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="anki_prof_test_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_catalog_and_specificity_and_fsrs_bucket_isolation(self) -> None:
        catalog = profile_compiler.load_catalog(REAL_CATALOG)
        assignments = profile_compiler.load_assignments(REAL_ASSIGNMENTS)

        snap = profile_adapter.CollectionSnapshot(
            source="test",
            scheduler="fsrs",
            decks=[
                profile_adapter.DeckRecord("10", "Languages::Japanese", "normal", "1"),
                profile_adapter.DeckRecord("11", "Languages::Japanese::Core2k", "normal", "1"),
                profile_adapter.DeckRecord("12", "Languages::Hebrew-Modern", "normal", "1"),
                profile_adapter.DeckRecord("13", "Languages::English-Vocabulary", "normal", "1"),
                profile_adapter.DeckRecord("14", "Summrize::Psychology::A", "normal", "1"),
                profile_adapter.DeckRecord("15", "Summrize::Business::B", "normal", "1"),
            ],
            presets=[
                profile_adapter.PresetRecord("1", "Default", _default_preset_settings()),
            ],
        )

        plan = profile_compiler.compile_plan(snap, catalog, assignments)
        self.assertEqual(plan.errors, [])
        self.assertEqual(plan.warnings, [])

        by_deck = {d.deck_name: d for d in plan.deck_actions}
        # English-Vocabulary beats Languages::*
        self.assertEqual(by_deck["Languages::English-Vocabulary"].profile_id, "polyglot-vocab-random")
        self.assertEqual(by_deck["Languages::English-Vocabulary"].fsrs_bucket, "languages-english-vocab")
        # Japanese subdecks share languages-japanese bucket, separate from Hebrew
        self.assertEqual(by_deck["Languages::Japanese"].fsrs_bucket, "languages-japanese")
        self.assertEqual(by_deck["Languages::Japanese::Core2k"].fsrs_bucket, "languages-japanese")
        self.assertEqual(by_deck["Languages::Hebrew-Modern"].fsrs_bucket, "languages-hebrew-modern")
        # Summrize subdecks collapse into 1 preset
        summrize_specs = [a.spec for a in plan.preset_actions if a.spec.bucket == "summrize"]
        self.assertEqual(len(summrize_specs), 1)
        self.assertEqual(len(summrize_specs[0].deck_ids), 2)
        self.assertEqual(summrize_specs[0].settings["newPerDay"], 5)

    def test_constitutional_hygiene_validator(self) -> None:
        catalog = profile_compiler.load_catalog(REAL_CATALOG)
        bad_catalog = copy.deepcopy(catalog)
        bad_catalog["profiles"]["bad-step"] = copy.deepcopy(catalog["profiles"]["polymath-broad"])
        bad_catalog["profiles"]["bad-step"]["learning"]["steps"] = ["1d"]
        bad_catalog["profiles"]["warn-broad"] = copy.deepcopy(catalog["profiles"]["polymath-broad"])
        bad_catalog["profiles"]["warn-broad"]["fsrs"]["desired_retention"] = 0.95
        bad_catalog["profiles"]["warn-broad"]["burying"]["new"] = False
        bad_catalog["profiles"]["warn-broad"]["leeches"]["action"] = "tagOnly"

        snap = profile_adapter.CollectionSnapshot(
            source="test",
            scheduler="fsrs",
            decks=[
                profile_adapter.DeckRecord("2", "Tech::Test", "normal", "1"),
                profile_adapter.DeckRecord("3", "CVG::Test", "normal", "1"),
            ],
            presets=[profile_adapter.PresetRecord("1", "Default", _default_preset_settings())],
        )
        assignments = {
            "managed_prefix": "AF:",
            "rules": [
                {"match": "Tech::*", "profile": "bad-step", "fsrs_bucket": "tech"},
                {"match": "CVG::*", "profile": "warn-broad", "fsrs_bucket": "cvg"},
            ],
        }
        plan = profile_compiler.compile_plan(snap, bad_catalog, assignments)
        self.assertTrue(any("Law 4" in e.message for e in plan.errors))
        self.assertGreaterEqual(len(plan.warnings), 3)

    def test_mock_ankiconnect_v1_apply_idempotency_drift_and_prune(self) -> None:
        state = MockAnkiV1State()
        server = HTTPServer(("127.0.0.1", 0), make_v1_handler(state))
        port = server.server_address[1]
        url = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            # 1. Apply from clean state
            rc1 = profiles.main(["--url", url, "apply"])
            self.assertEqual(rc1, 0)
            # 5 distinct buckets: languages-japanese (2 decks), languages-hebrew-modern, languages-english-vocab, tech, summrize (2 decks)
            af_presets = [p for p in state.presets.values() if p["name"].startswith("AF:")]
            self.assertEqual(len(af_presets), 5)

            # 2. Second apply is a complete no-op
            state.calls.clear()
            rc2 = profiles.main(["--url", url, "apply"])
            self.assertEqual(rc2, 0)
            mutating = [m for m, _ in state.calls if m in ("deckPresets.create", "deckPresets.update", "deckPresets.assign")]
            self.assertEqual(mutating, [])

            # 3. Simulate FSRS optimization + manual GUI drift on tech preset
            tech_preset = next(p for p in state.presets.values() if "AF: tech" in p["name"])
            tech_pid = tech_preset["id"]
            tech_preset["settings"]["fsrsParameters6"] = [0.21, 1.18, 3.04]
            tech_preset["settings"]["newPerDay"] = 99

            # Plan detects drift
            rc_drift = profiles.main(["--url", url, "plan", "--check-drift"])
            self.assertEqual(rc_drift, 3)

            # Reconcile updates in-place and NEVER sends fsrsParameters6
            state.calls.clear()
            rc3 = profiles.main(["--url", url, "apply"])
            self.assertEqual(rc3, 0)
            update_calls = [params for m, params in state.calls if m == "deckPresets.update"]
            self.assertEqual(len(update_calls), 1)
            self.assertEqual(update_calls[0]["preset"]["id"], tech_pid)
            for protected in profile_compiler.FSRS_PROTECTED_KEYS:
                self.assertNotIn(protected, update_calls[0]["settings"])
            self.assertEqual(state.presets[tech_pid]["settings"]["fsrsParameters6"], [0.21, 1.18, 3.04])
            self.assertEqual(state.presets[tech_pid]["settings"]["newPerDay"], 10)

            # 4. Prune legacy unused preset
            rc_p_dry = profiles.main(["--url", url, "prune", "--include-legacy"])
            self.assertEqual(rc_p_dry, 0)
            self.assertIn("999", state.presets)

            rc_p_apply = profiles.main(["--url", url, "prune", "--include-legacy", "--apply"])
            self.assertEqual(rc_p_apply, 0)
            self.assertNotIn("999", state.presets)
        finally:
            server.shutdown()
            server.server_close()

    def test_sqlite_readonly_reader_decodes_protobuf(self) -> None:
        from anki import deck_config_pb2, decks_pb2

        db_path = self.tmp / "collection.anki2"
        con = sqlite3.connect(str(db_path))
        con.executescript(
            """
            CREATE TABLE config (key text PRIMARY KEY, usn integer, mtime_secs integer, val blob);
            CREATE TABLE decks (id integer PRIMARY KEY, name text, mtime_secs integer, usn integer, common blob, kind blob);
            CREATE TABLE deck_config (id integer PRIMARY KEY, name text, mtime_secs integer, usn integer, config blob);
            """
        )
        con.execute("INSERT INTO config VALUES ('fsrs', 0, 0, ?)", (b"true",))

        cfg = deck_config_pb2.DeckConfig.Config()
        cfg.desired_retention = 0.88
        cfg.new_per_day = 12
        cfg.reviews_per_day = 9999
        cfg.maximum_review_interval = 36500
        cfg.learn_steps.extend([10.0])
        cfg.relearn_steps.extend([10.0])
        cfg.bury_new = True
        cfg.bury_reviews = True
        cfg.bury_interday_learning = True
        cfg.new_card_gather_priority = deck_config_pb2.DeckConfig.Config.NEW_CARD_GATHER_PRIORITY_RANDOM_NOTES
        cfg.new_card_sort_order = deck_config_pb2.DeckConfig.Config.NEW_CARD_SORT_ORDER_TEMPLATE_THEN_RANDOM
        cfg.review_order = deck_config_pb2.DeckConfig.Config.REVIEW_CARD_ORDER_RETRIEVABILITY_ASCENDING
        cfg.new_mix = deck_config_pb2.DeckConfig.Config.REVIEW_MIX_AFTER_REVIEWS
        cfg.interday_learning_mix = deck_config_pb2.DeckConfig.Config.REVIEW_MIX_MIX_WITH_REVIEWS
        cfg.leech_action = deck_config_pb2.DeckConfig.Config.LEECH_ACTION_SUSPEND
        cfg.leech_threshold = 5
        cfg.fsrs_params_6.extend([0.5, 1.2])
        con.execute("INSERT INTO deck_config VALUES (42, 'AF: tech [88% · deadbe]', 0, 0, ?)", (cfg.SerializeToString(),))

        kind = decks_pb2.Deck.KindContainer()
        kind.normal.config_id = 42
        con.execute("INSERT INTO decks VALUES (100, 'Tech\x1fLukes-Dev', 0, 0, X'', ?)", (kind.SerializeToString(),))
        con.commit()
        con.close()

        snap = profile_adapter.SqliteReadOnlyReader(db_path).snapshot()
        self.assertEqual(snap.scheduler, "fsrs")
        self.assertEqual(len(snap.decks), 1)
        self.assertEqual(snap.decks[0].name, "Tech::Lukes-Dev")
        self.assertEqual(snap.decks[0].preset_id, "42")

        p = snap.presets[0]
        self.assertTrue(p.has_optimized_fsrs)
        self.assertAlmostEqual(p.settings["desiredRetention"], 0.88, places=4)
        self.assertEqual(p.settings["newGatherOrder"], "randomNotes")
        self.assertEqual(p.settings["newSortOrder"], "templateThenRandom")
        self.assertEqual(p.settings["reviewOrder"], "retrievabilityAscending")
        self.assertEqual(p.settings["newMix"], "afterReviews")
        self.assertEqual(p.settings["leechAction"], "suspend")

    def test_non_interactive_assign_updates_file(self) -> None:
        assign_copy = self.tmp / "deck-assignments.json"
        assign_copy.write_text(REAL_ASSIGNMENTS.read_text(encoding="utf-8"), encoding="utf-8")

        rc = profiles.main(
            [
                "--catalog",
                str(REAL_CATALOG),
                "--assignments",
                str(assign_copy),
                "assign",
                "--deck",
                "Languages::Spanish*",
                "--profile",
                "polyglot-grounded",
                "--bucket",
                "languages-spanish",
                "--retention",
                "0.91",
            ]
        )
        self.assertEqual(rc, 0)
        data = json.loads(assign_copy.read_text(encoding="utf-8"))
        rule = next(r for r in data["rules"] if r["match"] == "Languages::Spanish*")
        self.assertEqual(rule["profile"], "polyglot-grounded")
        self.assertEqual(rule["fsrs_bucket"], "languages-spanish")
        self.assertEqual(rule["overrides"]["desired_retention"], 0.91)


if __name__ == "__main__":
    unittest.main()
