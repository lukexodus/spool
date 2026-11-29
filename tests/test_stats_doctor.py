#!/usr/bin/env python3
"""Offline unittest suite for Phase 4a: spool.core + spool-stats (FUT-006) + spool-doctor (FUT-009).

Hermetic: builds a fixture collection.anki2 in a temp dir and a mock
AnkiConnect v6 HTTP server. Never touches the real ~/.local/share/Anki2.
"""

from __future__ import annotations

import dataclasses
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
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from spool import doctor, stats
from spool.core import output, tiers
from spool.core.anki_gateway import AnkiGateway
from spool.core.checks import CheckContext, health_exit_code, run_checks
from spool.core.models import CardRow, DeckRow, RevlogRow, Severity
from spool.core.paths import default_paths


# ---------------------------------------------------------------------------
# Fixture: fake Anki collection DB
# ---------------------------------------------------------------------------

def build_fixture_db(path: Path, now: Optional[int] = None) -> None:
    now = now or int(time.time())
    crt = now - 30 * 86400
    con = sqlite3.connect(path)
    con.executescript(
        """
        CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
        CREATE TABLE config (key TEXT PRIMARY KEY, val TEXT);
        CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE notes (id INTEGER PRIMARY KEY, flds TEXT, tags TEXT);
        CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER,
                            queue INTEGER, due INTEGER, ivl INTEGER,
                            reps INTEGER, lapses INTEGER, type INTEGER);
        CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER,
                             ivl INTEGER, lastIvl INTEGER, factor INTEGER,
                             time INTEGER, type INTEGER);
        """
    )
    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (crt,))
    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::Japanese')")
    con.execute("INSERT INTO decks (id, name) VALUES (2, 'Tech::OS')")
    con.execute("INSERT INTO notes (id, flds, tags) VALUES (101, 'Q front\\x1fA back', '[]')")
    con.execute("INSERT INTO notes (id, flds, tags) VALUES (102, 'leech\\x1fcard', ' leech ')")
    # card 1: review card in deck 1, due today; card 2: due tomorrow; card 3: new today; card 4: leech
    days = (now - crt) // 86400
    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 10, 5, 0, 2)", (days,))
    con.execute("INSERT INTO cards VALUES (2, 101, 1, 2, ?, 20, 6, 0, 2)", (days + 1,))
    con.execute("INSERT INTO cards VALUES (3, 101, 1, 0, ?, 0, 0, 0, 0)", (days,))
    con.execute("INSERT INTO cards VALUES (4, 102, 2, 2, ?, 5, 8, 5, 2)", (days,))
    # revlog: card 1 -> 10 Good (ease 3, 5000ms), 2 Again (ease 1, 8000ms)  => retention 10/12
    for i in range(10):
        con.execute("INSERT INTO revlog VALUES (?, 1, 3, 10, 5, 2500, 5000, 1)",
                    (now * 1000 - (20 - i) * 3600 * 1000,))
    for i in range(2):
        con.execute("INSERT INTO revlog VALUES (?, 1, 1, 1, 10, 2500, 8000, 1)",
                    (now * 1000 - (10 - i) * 3600 * 1000,))
    # card 4 leech reviews
    for i in range(4):
        con.execute("INSERT INTO revlog VALUES (?, 4, 1, 1, 5, 2500, 9000, 1)",
                    (now * 1000 - (5 - i) * 3600 * 1000,))
    con.commit()
    con.close()


# ---------------------------------------------------------------------------
# Fixture: mock AnkiConnect v6 server
# ---------------------------------------------------------------------------

class MockV6State:
    def __init__(self) -> None:
        self.calls: List[tuple] = []


def make_v6_handler(state: MockV6State, due_ids: List[int], decks: List[str]):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            action = body["action"]
            params = body.get("params", {})
            state.calls.append((action, params))
            if action == "version":
                result: Any = 6
            elif action == "findCards":
                result = due_ids if params.get("query") == "is:due" else []
            elif action == "deckNames":
                result = decks
            else:
                resp = json.dumps({"result": None, "error": f"unsupported: {action}"}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(resp)))
                self.end_headers()
                self.wfile.write(resp)
                return
            resp = json.dumps({"result": result, "error": None}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    return Handler


class StatsDoctorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_stats_doctor_test_"))
        self.db = self.tmp / "collection.anki2"
        build_fixture_db(self.db)
        # mock live AnkiConnect
        self.state = MockV6State()
        self.server = HTTPServer(
            ("127.0.0.1", 0),
            make_v6_handler(self.state, due_ids=[1, 2, 4], decks=["Languages::Japanese", "Tech::OS"]),
        )
        self.port = self.server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        # dead url for offline tests
        self.dead_url = "http://127.0.0.1:1"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- tiers ---------------------------------------------------------------

    def test_tiers_mapping(self) -> None:
        self.assertEqual(tiers.tier_for_deck("Languages::Japanese::N5"), "Languages")
        self.assertAlmostEqual(tiers.target_retention("Tech::OS"), 0.88)
        self.assertAlmostEqual(tiers.target_retention("Scriptures::Torah"), 0.92)
        self.assertAlmostEqual(tiers.target_retention("CVG::Econ"), 0.82)
        self.assertIsNone(tiers.tier_for_deck("Random::Deck"))

    # -- output --------------------------------------------------------------

    def test_render_table_alignment(self) -> None:
        t = output.render_table(["A", "B"], [["1", "22"], ["333", "4"]], aligns=["r", "l"])
        lines = t.splitlines()
        self.assertEqual(lines[0], "  A  B")
        self.assertIn("  1  22", lines)
        self.assertIn("333  4", lines)

    # -- pure stats computation ----------------------------------------------

    def test_compute_deck_retention(self) -> None:
        now_ms = int(time.time() * 1000)
        revlog = [RevlogRow(id=now_ms - i * 1000, cid=1, ease=e, ivl=1, last_ivl=1,
                            factor=2500, time_ms=t, type=1)
                  for i, (e, t) in enumerate([(3, 5000)] * 10 + [(1, 8000)] * 2)]
        cards = [CardRow(id=1, nid=101, did=1, queue=2, due=30, ivl=10, reps=12, lapses=2, type=2)]
        decks = [DeckRow(id=1, name="Languages::Japanese")]
        due = {1: {"due": 2, "new": 1, "total": 3}}
        rows = stats.compute_deck_retention(revlog, cards, decks, due)
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r.reviews, 12)
        self.assertAlmostEqual(r.retention, 10 / 12)
        self.assertAlmostEqual(r.again_rate, 2 / 12)
        self.assertAlmostEqual(r.avg_time_ms, (10 * 5000 + 2 * 8000) / 12)
        self.assertEqual(r.tier, "Languages")
        self.assertEqual(r.due_now, 2)
        # filter excludes
        self.assertEqual(stats.compute_deck_retention(revlog, cards, decks, due, deck_filter="tech"), [])

    def test_compute_forecast(self) -> None:
        fmap = {0: {"reviews": 5, "new": 2}, 1: {"reviews": 3, "new": 0}}
        fc = stats.compute_forecast(fmap, avg_review_ms=6000, horizon_days=2)
        self.assertEqual(len(fc), 3)
        self.assertEqual(fc[0].due_reviews, 5)
        self.assertAlmostEqual(fc[0].est_minutes, 7 * 6000 / 60000.0)
        self.assertEqual(fc[2].due_reviews, 0)

    # -- gateway --------------------------------------------------------------

    def test_gateway_live_channel_and_due_summary(self) -> None:
        gw = AnkiGateway(base_url=self.url, db_path=self.db)
        self.assertTrue(gw.live_available())
        self.assertEqual(gw.channel, "ankiconnect")
        summary = gw.due_summary()
        self.assertEqual(summary["source"], "ankiconnect")
        self.assertEqual(summary["total_due"], 3)
        self.assertEqual(summary["deck_count"], 2)

    def test_gateway_sqlite_fallback(self) -> None:
        gw = AnkiGateway(base_url=self.dead_url, db_path=self.db, live_timeout=0.3)
        self.assertFalse(gw.live_available())
        self.assertEqual(gw.channel, "sqlite-ro")
        self.assertEqual(gw.scheduler(), "fsrs")
        summary = gw.due_summary()
        self.assertEqual(summary["source"], "sqlite-ro")
        self.assertGreaterEqual(summary["total_due"], 2)  # cards 1 and 4 due today
        revlog = gw.revlog(days=90)
        self.assertEqual(len(revlog), 16)
        decks = gw.decks()
        self.assertEqual(len(decks), 2)

    def test_gateway_none_channel(self) -> None:
        gw = AnkiGateway(base_url=self.dead_url, db_path=self.tmp / "nope.anki2", live_timeout=0.3)
        self.assertEqual(gw.channel, "none")
        report = stats.build_report(gw)
        self.assertEqual(report.source, "none")
        self.assertEqual(report.total_cards, 0)

    # -- stats end-to-end ------------------------------------------------------

    def test_build_report_and_json_cli(self) -> None:
        gw = AnkiGateway(base_url=self.dead_url, db_path=self.db, live_timeout=0.3)
        report = stats.build_report(gw, days=90, horizon_days=3)
        self.assertEqual(report.source, "sqlite-ro")
        self.assertEqual(report.scheduler, "fsrs")
        self.assertEqual(report.total_cards, 4)
        by_deck = {d.deck: d for d in report.deck_retention}
        self.assertAlmostEqual(by_deck["Languages::Japanese"].retention, 10 / 12)
        self.assertEqual(by_deck["Tech::OS"].tier, "Tech")
        self.assertTrue(any(l.note_id == 102 and l.lapses == 5 for l in report.leeches))
        self.assertEqual(len(report.forecast), 4)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = stats.main(["--json", "--db", str(self.db), "--url", self.dead_url,
                             "--days", "90", "--horizon", "3"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["source"], "sqlite-ro")
        self.assertEqual(data["scheduler"], "fsrs")
        self.assertIn("deck_retention", data)

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = stats.main(["--db", str(self.db), "--url", self.dead_url])
        self.assertEqual(rc2, 0)
        human = buf2.getvalue()
        self.assertIn("Retention by deck", human)
        self.assertIn("Languages::Japanese", human)
        self.assertIn("Leech hotspots", human)

    # -- doctor ----------------------------------------------------------------

    def _ctx(self, scan_root: Path, config_dir: Path) -> CheckContext:
        base = default_paths()
        paths = dataclasses.replace(
            base,
            collection_db=self.db,
            addons_dir=self.tmp / "addons21",
            scan_roots=[scan_root],
            config_dir=config_dir,
            hypr_binds=self.tmp / "no-binds.lua",
            omarchy_widget=self.tmp / "no-widget",
            gemini_mcp_config=self.tmp / "no-gemini.json",
            claude_config=self.tmp / "no-claude.json",
        )
        gw = AnkiGateway(paths=paths, base_url=self.dead_url, live_timeout=0.3)
        return CheckContext(paths=paths, gateway=gw, extra={"scan_roots": [str(scan_root)]})

    def test_doctor_checks_against_fixtures(self) -> None:
        scan = self.tmp / "scan"
        scan.mkdir()
        (scan / "a.cards.md").write_text(
            "---\ndeck: Tech::OS\nstatus: approved\n---\n\nQ: synced?\nA: yes\n<!-- anki-id: 1 -->\n\n"
            "---\n\nQ: not synced?\nA: no\n",
            encoding="utf-8",
        )
        (scan / "b.cards.md").write_text(
            "---\ndeck: Tech::OS\nstatus: draft\n---\n\nQ: draft?\nA: wip\n",
            encoding="utf-8",
        )
        ctx = self._ctx(scan, config_dir=self.tmp / "empty-config")
        (ctx.paths.addons_dir / "2055492159").mkdir(parents=True)
        (ctx.paths.addons_dir / "2055492159" / "meta.json").write_text("{}", encoding="utf-8")

        report = run_checks(doctor.REGISTRY, ctx)
        by_id = {r.check_id: r for r in report.results}
        self.assertEqual(by_id["collection-db"].status, Severity.PASS)
        self.assertEqual(by_id["scheduler-fsrs"].status, Severity.PASS)
        self.assertEqual(by_id["ankiconnect"].status, Severity.SKIP)  # dead url -> skip
        self.assertEqual(by_id["addons"].status, Severity.WARN)        # 2 of 3 missing
        self.assertEqual(by_id["drafts"].data["draft_blocks"], 1)
        self.assertEqual(by_id["unsynced-approved"].data["unsynced"], 1)
        self.assertIn(by_id["deck-tiers"].status, (Severity.SKIP, Severity.WARN, Severity.PASS))
        self.assertEqual(report.source, "sqlite-ro")
        self.assertFalse(report.has_fail)
        self.assertEqual(health_exit_code(report), 0)

    def test_doctor_cli_json_and_exit_code(self) -> None:
        scan = self.tmp / "scan2"
        scan.mkdir()
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = doctor.main(["--json", "--db", str(self.db), "--url", self.dead_url,
                              "--root", str(scan)])
        self.assertIn(rc, (0, 1, 2))
        data = json.loads(buf.getvalue())
        self.assertIn("results", data)
        ids = {r["check_id"] for r in data["results"]}
        self.assertIn("collection-db", ids)
        self.assertIn("drafts", ids)

        # missing DB -> collection-db FAIL -> exit 1
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = doctor.main(["--json", "--db", str(self.tmp / "missing.anki2"),
                               "--url", self.dead_url, "--root", str(scan)])
        self.assertEqual(rc2, 1)
        data2 = json.loads(buf2.getvalue())
        by_id = {r["check_id"]: r for r in data2["results"]}
        self.assertEqual(by_id["collection-db"]["status"], "fail")

        # check filter
        buf3 = io.StringIO()
        with redirect_stdout(buf3):
            rc3 = doctor.main(["--json", "--db", str(self.db), "--url", self.dead_url,
                               "--root", str(scan), "--check", "scheduler-fsrs"])
        data3 = json.loads(buf3.getvalue())
        self.assertEqual([r["check_id"] for r in data3["results"]], ["scheduler-fsrs"])
        self.assertEqual(rc3, 0)


if __name__ == "__main__":
    unittest.main()
