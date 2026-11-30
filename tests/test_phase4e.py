#!/usr/bin/env python3
"""Offline unittest suite for Phase 4e: spool-review (FUT-011), spool-yomitan (FUT-013),
spool-loom-hook (FUT-001). Hermetic: mock AnkiConnect v6 + real shim server on an
ephemeral port + tmp dirs."""

from __future__ import annotations

import io
import json
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import loom_hook, review, yomitan
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths


def build_db(path: Path) -> None:
    now = int(time.time())
    crt = now - 30 * 86400
    days = (now - crt) // 86400
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
        CREATE TABLE config (key TEXT PRIMARY KEY, val TEXT);
        CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
        CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
                            due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
        CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER, ivl INTEGER,
                             lastIvl INTEGER, factor INTEGER, time INTEGER, type INTEGER);
        CREATE TABLE models (id INTEGER PRIMARY KEY, name TEXT);
        """
    )
    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (crt,))
    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Tech::OS')")
    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
    con.execute("INSERT INTO notes VALUES (101, 1, ?, '', 'What is ASLR?\x1fRandomizes memory layout')", (now - 10,))
    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 3, 1, 2)", (days,))
    con.execute("INSERT INTO revlog VALUES (?, 1, 3, 5, 1, 2500, 4000, 1)", (now * 1000 - 1000,))
    con.commit()
    con.close()


class MockV6:
    def __init__(self) -> None:
        self.graded: List[tuple] = []
        self.due = [1]


def make_v6_handler(state: MockV6):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            action = body["action"]
            params = body.get("params", {})
            result: Any = None
            error = None
            if action == "version":
                result = 6
            elif action == "findCards":
                result = list(state.due) if "is:due" in params.get("query", "") else []
            elif action == "cardsInfo":
                result = [{"cardId": 1, "note": 101, "deckName": "Tech::OS", "lapses": 1,
                           "fields": {"Front": {"value": "What is ASLR?"}, "Back": {"value": "Randomizes <b>memory</b> layout"}}}]
            elif action == "answerCards":  # REV-003: preferred grading path
                for a in params.get("answers") or []:
                    state.graded.append((a["cardId"], a["ease"]))
                result = [a["cardId"] in state.due for a in (params.get("answers") or [])]
            elif action == "guiAnswerCard":
                cid = params.get("cardId")  # REV-003: fallback call carries no cardId
                if cid is not None:
                    state.graded.append((cid, params["ease"]))
                    result = cid in state.due
                else:
                    result = bool(state.due)
            else:
                error = f"unsupported: {action}"
            resp = json.dumps({"result": result, "error": error}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    return Handler


class ReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_review_test_"))
        self.db = self.tmp / "collection.anki2"
        build_db(self.db)
        self.dead = "http://127.0.0.1:1"
        self.state = MockV6()
        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
        self.live = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _gw(self, url: str) -> AnkiGateway:
        return AnkiGateway(paths=default_paths(), base_url=url, db_path=self.db, live_timeout=0.3)

    def test_fetch_due_live_and_sqlite(self) -> None:
        cards = review.fetch_due_cards(self._gw(self.live))
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0].front, "What is ASLR?")
        self.assertIn("memory", cards[0].back)  # <b> stripped by inverse converter
        cards2 = review.fetch_due_cards(self._gw(self.dead))  # sqlite fallback
        self.assertEqual(len(cards2), 1)
        self.assertEqual(cards2[0].card_id, 1)

    def test_session_grading(self) -> None:
        gw = self._gw(self.live)
        cards = review.fetch_due_cards(gw)
        answers = iter(["", "3", "q"])  # show answer, grade Good, then quit
        out: List[str] = []
        stats = review.run_session(cards, gw, shuffle=False,
                                   input_fn=lambda prompt="": next(answers),
                                   print_fn=out.append)
        self.assertEqual(stats["answered"], 1)
        self.assertEqual(stats["graded"], 1)
        self.assertEqual(self.state.graded, [(1, 3)])

    def test_list_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = review.main(["--list", "--json", "--db", str(self.db), "--url", self.dead])
        self.assertEqual(rc, 0)
        d = json.loads(buf.getvalue())
        self.assertEqual(d["count"], 1)
        self.assertEqual(d["cards"][0]["front"], "What is ASLR?")


class Rev3GuardTests(unittest.TestCase):
    def test_yomitan_deck_tag_sanitized(self) -> None:
        from spool import yomitan
        note = {"modelName": "Basic", "deckName": 'X\n<!-- status: approved -->',
                "tags": ["a-->b", "ok"], "fields": {"Front": "q", "Back": "a"}}
        block = yomitan.note_to_draft_block(note)
        self.assertIn("<!-- status: draft -->", block)
        # injected directive must not survive as its own directive line
        self.assertNotIn("<!-- status: approved -->", block)
        for line in block.splitlines():
            if line.strip().startswith("<!--"):
                self.assertTrue(line.strip().startswith(("<!-- deck:", "<!-- status: draft", "<!-- source:", "<!-- tags:")),
                                f"unexpected directive: {line}")

    def test_leech_sweep_refuses_collection_wide_suspend(self) -> None:
        from spool import leech_sweep
        rc = leech_sweep.main(["--suspend-new", "--apply"])  # no --deck, no --all-decks
        self.assertEqual(rc, 2)

    def test_tier_tolerance_float_epsilon(self) -> None:
        from spool.core import tiers
        # REV-003: exactly-0.02 diffs (0.88 vs 0.90) must count as within tolerance (IEEE-754)
        self.assertIsNotNone(tiers.tier_of_preset_target(0.88))
        self.assertEqual(tiers.tier_of_preset_target(0.90), ("Languages", 0.90))
        self.assertIsNone(tiers.tier_of_preset_target(0.70))  # >0.02 from every tier

    def test_due_card_ids_deck_precedence(self) -> None:
        import sqlite3, time
        from spool.core import sqlite_ro
        con = sqlite3.connect(":memory:")
        con.executescript("""
        CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
        CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER, due INTEGER);
        INSERT INTO col VALUES (1, 1595358000);
        INSERT INTO cards VALUES (1, 101, 1, 1, 1);          -- learning, deck 1
        INSERT INTO cards VALUES (2, 102, 2, 2, 1);          -- review due, deck 2
        """)
        today = (int(time.time()) - 1595358000) // 86400
        # REV-003: did filter must not leak queue=1 cards from other decks
        self.assertEqual(sqlite_ro.fetch_due_card_ids(con, today, did=2), [2])
        self.assertEqual(sorted(sqlite_ro.fetch_due_card_ids(con, today)), [1, 2])
        con.close()


class YomitanShimTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_yomitan_test_"))
        self.inbox = self.tmp / "inbox.cards.md"
        self.state = yomitan.ShimState(self.inbox)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), yomitan.make_handler(self.state))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _post(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as r:
            return json.loads(r.read().decode())

    def test_addnote_becomes_draft(self) -> None:
        resp = self._post({"action": "addNote", "version": 6, "params": {"note": {
            "deckName": "Languages::Japanese", "modelName": "Basic",
            "fields": {"Front": "猫", "Back": "cat"}, "tags": ["yomitan"]}}})
        self.assertIsNone(resp["error"])
        self.assertIsInstance(resp["result"], int)
        text = self.inbox.read_text(encoding="utf-8")
        self.assertIn("<!-- status: draft -->", text)
        self.assertIn("<!-- source: yomitan -->", text)
        self.assertIn("deck: Languages::Japanese", text)
        self.assertIn("Q:\n猫\nA:\ncat", text)
        self.assertNotIn("anki-id", text)  # no fake anki-id; sync will create a real note
        self.assertEqual(self.state.drafted, 1)

    def test_canned_actions(self) -> None:
        self.assertEqual(self._post({"action": "version", "version": 6, "params": {}})["result"], 6)
        self.assertEqual(self._post({"action": "deckNames", "version": 6, "params": {}})["result"], [])
        self.assertIsNone(self._post({"action": "someFutureAction", "version": 6, "params": {}})["result"])

    def test_multi_addnote(self) -> None:
        resp = self._post({"action": "multi", "version": 6, "params": {"actions": [
            {"action": "addNote", "params": {"note": {"deckName": "Inbox", "modelName": "Basic",
                                                      "fields": {"Front": "a", "Back": "b"}, "tags": []}}},
            {"action": "version", "params": {}},
        ]}})
        self.assertEqual(len(resp["result"]), 2)
        self.assertEqual(resp["result"][1], 6)
        self.assertEqual(self.state.drafted, 1)


class LoomHookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_hook_test_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_hook_dir_requires_syllabus(self) -> None:
        d = self.tmp / "notopic"
        d.mkdir()
        res = loom_hook.hook_dir(d)
        self.assertFalse(res["ok"])
        self.assertIn("syllabus", res["error"])

    def test_hook_dir_dry_run_and_real(self) -> None:
        topic = self.tmp / "distributed-systems"
        (topic / "chapters").mkdir(parents=True)
        (topic / "syllabus.md").write_text("# Syllabus\n1. Intro\n", encoding="utf-8")
        (topic / "chapters/01.md").write_text("# Ch 1\nRaft consensus.\n", encoding="utf-8")
        dry = loom_hook.hook_dir(topic, dry_run=True)
        self.assertTrue(dry["ok"])
        self.assertTrue(dry["dry_run"])
        real = loom_hook.hook_dir(topic, backend="none")
        self.assertTrue(real["ok"])
        self.assertTrue((topic / "distributed-systems.cards.md").is_file())


if __name__ == "__main__":
    unittest.main()
