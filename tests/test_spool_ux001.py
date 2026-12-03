#!/usr/bin/env python3
"""Offline unittest suite for SPOOL-UX-001 (Forecast burn-down simulator, Copy-CLI, obsidian://)."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from spool import leech_doctor, lint
from spool.web import __file__ as _WEB_INIT  # noqa: F401


def _seed_note_db(db_path: Path) -> None:
    con = sqlite3.connect(db_path)
    try:
        con.executescript(
            """
            CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
            CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT, config BLOB);
            CREATE TABLE fields (ntid INTEGER, ord INTEGER, name TEXT, config BLOB);
            CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, flds TEXT, tags TEXT);
            CREATE TABLE cards (
                id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER,
                queue INTEGER, due INTEGER, ivl INTEGER,
                reps INTEGER, lapses INTEGER, type INTEGER, data TEXT
            );
            """
        )
        con.execute("INSERT INTO col VALUES (1, 1700000000)")
        con.execute("INSERT INTO decks VALUES (1, 'Languages\x1fEnglish-Vocabulary')")
        con.execute("INSERT INTO notetypes VALUES (10, 'Vocab', ?)", (b"\x08\x01",))
        con.execute("INSERT INTO fields VALUES (10, 0, 'Word', x'00')")
        con.execute("INSERT INTO fields VALUES (10, 1, 'Meaning', x'00')")
        con.execute(
            "INSERT INTO notes VALUES (4242, 10, 1700000000, 'Ephemeral\x1flasting shortly', 'leech')"
        )
        con.execute(
            "INSERT INTO notes VALUES (9999, 10, 1700000000, 'Other\x1fanother note', 'leech')"
        )
        con.execute("INSERT INTO cards VALUES (1, 4242, 1, 2, 10, 2, 5, 6, 2, '{}')")
        con.execute("INSERT INTO cards VALUES (2, 9999, 1, 2, 10, 2, 5, 9, 2, '{}')")
        con.commit()
    finally:
        con.close()


class TestSpoolUx001(unittest.TestCase):
    def test_leech_doctor_note_targets_single_note_only_and_stamps_draft(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            db = tdir / "collection.anki2"
            out_md = tdir / "single_repair.cards.md"
            _seed_note_db(db)

            single = leech_doctor.fetch_note_by_id_sqlite(db, 4242)
            self.assertEqual(len(single), 1)
            self.assertEqual(single[0]["nid"], "4242")
            self.assertIn("Word: Ephemeral", single[0]["content"])

            with mock.patch(
                "spool.capture.generate_cards_markdown",
                return_value=(
                    "<!-- status: approved -->\n"
                    "<!-- replaces-nid: 4242 -->\n"
                    "<!-- replaces-nid: 9999 -->\n"
                    "Q: Single target prompt?\nA: Yes.\n",
                    "none",
                ),
            ):
                rc = leech_doctor.main([
                    "--note", "4242",
                    "--db", str(db),
                    "--url", "http://127.0.0.1:1",
                    "--out", str(out_md),
                    "--backend", "none",
                ])
            self.assertEqual(rc, 0)
            written = out_md.read_text(encoding="utf-8")
            self.assertIn("status: draft", written)
            self.assertNotIn("status: approved", written)
            self.assertIn("<!-- replaces-nid: 4242 -->", written)
            self.assertNotIn("replaces-nid: 9999", written)

    def test_lint_single_file_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cards_file = Path(tmp) / "sample.cards.md"
            cards_file.write_text(
                "---\ndeck: Tech::Systems\ntags: [systems]\nstatus: draft\n---\n\n"
                "Q: Tiny?\nA: Short.\n",
                encoding="utf-8",
            )
            with mock.patch("sys.stdout") as fake_out:
                chunks: list[str] = []
                fake_out.write.side_effect = chunks.append
                rc = lint.main(["--file", str(cards_file), "--json"])
            self.assertEqual(rc, 0)
            payload = json.loads("".join(chunks))
            self.assertEqual(payload["files_scanned"], 1)
            self.assertEqual(payload["cards_scanned"], 1)

    def test_dashboard_burndown_simulator_and_action_bridges_contract(self) -> None:
        web_dir = Path(__file__).resolve().parent.parent / "src" / "spool" / "web"
        app_js = (web_dir / "app.js").read_text(encoding="utf-8")
        styles_css = (web_dir / "styles.css").read_text(encoding="utf-8")

        for symbol in (
            "function simulateBurndown(",
            "function obsidianHref(",
            "const shellQuote =",
            "Backlog Burn-Down Simulator",
            "spool-leech-doctor --note",
            "spool-lint --file",
            "spool-triage",
            "obsidian://open",
            "data-label=",
        ):
            self.assertIn(symbol, app_js)

        self.assertIn(".sim-grid", styles_css)
        self.assertIn(".act-row", styles_css)
        self.assertNotIn("#e2552d", app_js.lower())
        self.assertNotIn("#e2552d", styles_css.lower())
        self.assertNotIn("http://", app_js.lower())
        self.assertNotIn("https://", app_js.lower())


if __name__ == "__main__":
    unittest.main()
