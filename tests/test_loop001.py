#!/usr/bin/env python3
"""Offline unittest suite for LOOP-001 (Spool mastery export, fields table, multilingual leeches)."""

from __future__ import annotations

import io
import json
import sqlite3
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from spool import leech_doctor, stats
from spool.core import sqlite_ro
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths


def _build_anki26_fixture(db_path: Path) -> None:
    now = int(time.time())
    crt = now - 30 * 86400
    days_since = 30
    con = sqlite3.connect(db_path)
    try:
        con.executescript(
            """
            CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
            CREATE TABLE config (key TEXT PRIMARY KEY, val TEXT);
            CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT, config BLOB);
            CREATE TABLE fields (ntid INTEGER, ord INTEGER, name TEXT, config BLOB);
            CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, flds TEXT, tags TEXT);
            CREATE TABLE cards (
                id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER,
                queue INTEGER, due INTEGER, ivl INTEGER,
                reps INTEGER, lapses INTEGER, type INTEGER, data TEXT
            );
            CREATE TABLE revlog (
                id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER,
                ivl INTEGER, lastIvl INTEGER, factor INTEGER,
                time INTEGER, type INTEGER
            );
            """
        )
        con.execute("INSERT INTO col VALUES (1, ?)", (crt,))
        con.execute("INSERT INTO config VALUES ('fsrs', 'true')")

        # Deck hierarchy uses \x1f in SQLite
        con.execute("INSERT INTO decks VALUES (10, ?)", ("Languages\x1fEnglish-Vocabulary",))
        con.execute("INSERT INTO decks VALUES (20, ?)", ("Languages\x1fMandarin-TW",))

        # Modern Anki protobuf-like binary config (NOT valid JSON) + populated fields table
        proto_blob = b"\x08\x01\x12\x0aVocabulary\x18\x00"
        con.execute("INSERT INTO notetypes VALUES (100, 'Vocabulary', ?)", (proto_blob,))
        con.execute("INSERT INTO notetypes VALUES (200, 'Basic', ?)", (proto_blob,))

        con.execute("INSERT INTO fields VALUES (100, 0, 'SortID', x'00')")
        con.execute("INSERT INTO fields VALUES (100, 1, 'Word', x'00')")
        con.execute("INSERT INTO fields VALUES (100, 2, 'Meaning', x'00')")
        con.execute("INSERT INTO fields VALUES (200, 0, 'Front', x'00')")
        con.execute("INSERT INTO fields VALUES (200, 1, 'Back', x'00')")

        # Note 1: English leech (suspended, lapses=5)
        con.execute(
            "INSERT INTO notes VALUES (1001, 100, ?, ?, ?)",
            (now, "1\x1f<b>ephemeral</b> [sound:ephem.mp3]\x1flasting a short time", " leech "),
        )
        # Note 2: English mature card with false-friend 'leech-fix' tag (must NOT count as leech)
        con.execute(
            "INSERT INTO notes VALUES (1002, 100, ?, ?, ?)",
            (now, "2\x1flucid\x1fclear and easy to understand", " leech-fix "),
        )
        # Note 3: Mandarin due weak card
        con.execute(
            "INSERT INTO notes VALUES (1003, 200, ?, ?, ?)",
            (now, "翻譯\x1ftranslate", " vocab "),
        )
        # Note 4: Mandarin mature card
        con.execute(
            "INSERT INTO notes VALUES (1004, 200, ?, ?, ?)",
            (now, "練習\x1fpractice", " vocab "),
        )

        # Cards
        con.execute(
            "INSERT INTO cards VALUES (1, 1001, 10, -1, ?, 1, 10, 5, 2, ?)",
            (days_since - 1, json.dumps({"s": 2.4, "d": 8.9})),
        )
        con.execute(
            "INSERT INTO cards VALUES (2, 1002, 10, 2, ?, 45, 12, 0, 2, ?)",
            (days_since + 15, json.dumps({"s": 48.0, "d": 4.2})),
        )
        con.execute(
            "INSERT INTO cards VALUES (3, 1003, 20, 2, ?, 3, 4, 2, 2, ?)",
            (days_since - 2, json.dumps({"s": 3.5, "d": 7.1})),
        )
        con.execute(
            "INSERT INTO cards VALUES (4, 1004, 20, 2, ?, 60, 15, 0, 2, ?)",
            (days_since + 20, json.dumps({"s": 62.0, "d": 3.8})),
        )
        con.commit()
    finally:
        con.close()


class TestLoop001(unittest.TestCase):
    def test_fetch_model_field_names_reads_fields_table_over_protobuf_blob(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "collection.anki2"
            _build_anki26_fixture(db)
            con = sqlite_ro.connect_ro(db)
            try:
                names = sqlite_ro.fetch_model_field_names(con)
            finally:
                con.close()
            self.assertEqual(names[100], ["SortID", "Word", "Meaning"])
            self.assertEqual(names[200], ["Front", "Back"])

    def test_mastery_export_and_cli_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "collection.anki2"
            _build_anki26_fixture(db)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = stats.main([
                    "--mastery",
                    "--lemmas-deck", "Languages::Mandarin-TW",
                    "--lemma-limit", "5",
                    "--json",
                    "--db", str(db),
                    "--url", "http://127.0.0.1:1",
                ])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["scheduler"], "fsrs")

            decks = {d["deck"]: d for d in payload["decks"]}
            self.assertIn("Languages::English-Vocabulary", decks)
            eng = decks["Languages::English-Vocabulary"]
            self.assertEqual(eng["suspended_cards"], 1)
            self.assertEqual(eng["active_cards"], 1)
            # Only Note 1001 counts as leech; Note 1002 has tag 'leech-fix'
            self.assertEqual(eng["leech_count"], 1)
            self.assertAlmostEqual(eng["avg_stability_days"], 48.0, places=2)
            self.assertEqual(eng["mastery_ratio"], 1.0)

            man = decks["Languages::Mandarin-TW"]
            self.assertEqual(man["active_cards"], 2)
            self.assertEqual(man["due_now"], 1)
            self.assertEqual(man["mature_cards"], 1)
            self.assertEqual(man["mastery_ratio"], 0.5)

            lemmas = payload["lemmas"]
            self.assertEqual(len(lemmas), 2)
            # Weak/due card (翻譯, lapses=2, due_now=True, stability=3.5) ranks before mature card
            self.assertEqual(lemmas[0]["lemma"], "翻譯")
            self.assertEqual(lemmas[0]["field_name"], "Front")
            self.assertTrue(lemmas[0]["due_now"])

    def test_preferred_word_field_selected_over_sort_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "collection.anki2"
            _build_anki26_fixture(db)
            gw = AnkiGateway(paths=default_paths(), base_url="http://127.0.0.1:1", db_path=db)
            lemmas = gw.deck_lemmas("Languages::English-Vocabulary", limit=5)
            by_nid = {item["note_id"]: item for item in lemmas}
            self.assertEqual(by_nid[1001]["field_name"], "Word")
            self.assertEqual(by_nid[1001]["lemma"], "ephemeral")
            self.assertNotIn("[sound:", by_nid[1001]["lemma"])

    def test_leech_doctor_multilingual_keywords_and_visual_flag(self) -> None:
        text = "Hebrew בראשית and Mandarin 繁體字 with Kana カタカナ plus procrastination"
        kws = leech_doctor.extract_keywords(text, max_terms=6)
        self.assertIn("בראשית", kws)
        self.assertIn("繁體字", kws)
        self.assertIn("カタカナ", kws)
        self.assertIn("procrastination", kws)

        sample = [{"nid": "1001", "deck": "Languages::Hebrew", "lapses": "5", "content": "בראשית"}]
        plain_prompt = leech_doctor.build_prompt(sample, "sqlite-ro", visual=False)
        visual_prompt = leech_doctor.build_prompt(sample, "sqlite-ro", visual=True)
        self.assertNotIn("Visual-Cue:", plain_prompt)
        self.assertIn("Visual-Cue:", visual_prompt)


if __name__ == "__main__":
    unittest.main()
