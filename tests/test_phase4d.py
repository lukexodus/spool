#!/usr/bin/env python3
"""Offline unittest suite for Phase 4d: spool-nudge (FUT-010) + spool-leech-sweep (FUT-003).
Hermetic: fixture SQLite DB + mock AnkiConnect v6 server."""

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
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import leech_sweep, nudge


def build_db(path: Path) -> None:
    now = int(time.time())
    crt = now - 60 * 86400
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
    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::English-Vocabulary')")
    con.execute("INSERT INTO decks (id, name) VALUES (2, 'Tech::OS')")
    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
    con.execute("INSERT INTO notes VALUES (101, 1, ?, ' leech ', 'Specious\\x1fplausible but wrong')", (now - 50,))
    con.execute("INSERT INTO notes VALUES (102, 1, ?, '', 'ASLR\\x1frandomizes layout')", (now - 40,))
    # card 1: leech review card due today; card 2: review card due today; card 3: unseen new
    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 9, 6, 2)", (days,))
    con.execute("INSERT INTO cards VALUES (2, 102, 1, 2, ?, 10, 60, 0, 2)", (days,))
    con.execute("INSERT INTO cards VALUES (3, 102, 2, 0, ?, 0, 0, 0, 0)", (days,))
    # 60 Again reviews on card 2 in last 30d -> retention 0% vs 90% target => alert
    for i in range(60):
        con.execute("INSERT INTO revlog VALUES (?, 2, 1, 1, 10, 2500, 8000, 1)",
                    (now * 1000 - i * 3600 * 1000,))
    # 10 Good reviews on card 1 (offset to avoid id collisions with the loop above)
    for i in range(10):
        con.execute("INSERT INTO revlog VALUES (?, 1, 3, 5, 1, 2500, 5000, 1)",
                    (now * 1000 - 100000 * 1000 - i * 7200 * 1000,))
    con.commit()
    con.close()


class MockV6:
    def __init__(self) -> None:
        self.new_card_ids = [3, 4, 5]
        self.suspended: List[int] = []
        self.calls: List[tuple] = []


def make_v6_handler(state: MockV6):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            action = body["action"]
            params = body.get("params", {})
            state.calls.append((action, params))
            result: Any = None
            error = None
            if action == "version":
                result = 6
            elif action == "findCards":
                q = params.get("query", "")
                if "is:new" in q:
                    result = list(state.new_card_ids)
                elif "tag:leech" in q or "prop:lapses" in q:
                    result = [1]
                else:
                    result = []
            elif action == "cardsInfo":
                result = [{"cardId": 1, "note": 101, "deckName": "Languages::English-Vocabulary",
                           "lapses": 6, "fields": {"Front": {"value": "Specious"}, "Back": {"value": "plausible but wrong"}}}]
            elif action == "suspend":
                state.suspended.extend(int(c) for c in params["cards"])
                result = True
            else:
                error = f"unsupported: {action}"
            resp = json.dumps({"result": result, "error": error}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    return Handler


class Phase4dTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_p4d_test_"))
        self.db = self.tmp / "collection.anki2"
        build_db(self.db)
        self.dead = "http://127.0.0.1:1"
        self.state = MockV6()
        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
        self.live_url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _gw(self, url: str):
        from spool.core.anki_gateway import AnkiGateway
        from spool.core.paths import default_paths
        return AnkiGateway(paths=default_paths(), base_url=url, db_path=self.db, live_timeout=0.3)

    def test_nudge_sqlite(self) -> None:
        n = nudge.build_nudge(self._gw(self.dead), days=30)
        self.assertEqual(n["source"], "sqlite-ro")
        self.assertGreaterEqual(n["due"], 2)
        self.assertTrue(any(l["note_id"] == 101 for l in n["leeches"]))
        alerts = n["retention_alerts"]
        self.assertTrue(any(a["deck"] == "Languages::English-Vocabulary" and a["retention"] < 0.5 for a in alerts), alerts)

    def test_nudge_cli_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = nudge.main(["--json", "--db", str(self.db), "--url", self.dead])
        self.assertEqual(rc, 0)
        d = json.loads(buf.getvalue())
        self.assertIn("due", d)
        self.assertIn("leeches", d)
        self.assertIn("retention_alerts", d)

    def test_sweep_report_sqlite_deck_filter(self) -> None:
        gw = self._gw(self.dead)
        hs = leech_sweep.fetch_hotspots(gw, "English-Vocabulary", 4, 20)
        self.assertEqual(len(hs), 1)
        self.assertEqual(hs[0]["deck"], "Languages::English-Vocabulary")
        hs_all = leech_sweep.fetch_hotspots(gw, "", 4, 20)
        self.assertEqual(len(hs_all), 1)
        self.assertEqual(leech_sweep.count_unseen_new(gw, "Tech::OS"), 1)
        self.assertEqual(leech_sweep.count_unseen_new(gw, "English"), 0)

    def test_sweep_suspend_new_dry_run_and_apply(self) -> None:
        gw = self._gw(self.live_url)
        dry = leech_sweep.suspend_unseen_new(gw, "Tech::OS", dry_run=True)
        self.assertEqual(dry["would_suspend"], 3)
        self.assertEqual(self.state.suspended, [])
        applied = leech_sweep.suspend_unseen_new(gw, "Tech::OS", dry_run=False)
        self.assertEqual(applied["suspended"], 3)
        self.assertEqual(sorted(self.state.suspended), [3, 4, 5])

    def test_sweep_cli_doctor_backend_none(self) -> None:
        out = self.tmp / "fixes.cards.md"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = leech_sweep.main([
                "--deck", "English-Vocabulary", "--doctor", "--backend", "none",
                "--out", str(out), "--db", str(self.db), "--url", self.dead, "--json",
            ])
        self.assertEqual(rc, 0)
        d = json.loads(buf.getvalue())
        self.assertEqual(d["hotspot_count"], 1)
        self.assertIn("doctor", d)
        self.assertTrue(out.is_file())
        self.assertIn("Specious", out.read_text(encoding="utf-8"))

    def test_sweep_cli_suspend_dry_run(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = leech_sweep.main([
                "--deck", "Tech::OS", "--suspend-new", "--db", str(self.db), "--url", self.live_url, "--json",
            ])
        self.assertEqual(rc, 0)
        d = json.loads(buf.getvalue())
        self.assertEqual(d["suspend"]["would_suspend"], 3)
        self.assertEqual(self.state.suspended, [])  # dry-run: nothing suspended


if __name__ == "__main__":
    unittest.main()
