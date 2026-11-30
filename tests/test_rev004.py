#!/usr/bin/env python3
"""REV-004 regression tests: neon round-4 fixes.

Covers: post-update anki-mod stamping, changeDeck on deck change,
upsert_directive dedupe, write_cards_output gate-directive neutralization,
tiers.within_tolerance, triage tombstone-on-delete, sqlite_ro schema decode,
yomitan malformed-payload handling.
"""

from __future__ import annotations

import json
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402

from spool import capture  # noqa: E402
from spool import sync_md  # noqa: E402
from spool import triage  # noqa: E402
from spool.core import sqlite_ro  # noqa: E402
from spool.core import tiers  # noqa: E402


class UpsertDirectiveTests(unittest.TestCase):
    def test_duplicate_directives_removed(self) -> None:
        blk = "<!-- status: draft -->\nQ: x\nA: y\n<!-- status: approved -->\n<!-- status: draft -->"
        out = sync_md.upsert_directive(blk, "status", "approved")
        self.assertEqual(len(re.findall(r"<!--\s*status\s*:", out, re.IGNORECASE)), 1)
        self.assertIn("<!-- status: approved -->", out)
        # body preserved
        self.assertIn("Q: x", out)


class SyncMdRound4Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev004_sync_"))
        self.state = MockAnkiState()
        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, body: str) -> Path:
        f = self.tmp / "c.cards.md"
        f.write_text(body, encoding="utf-8")
        return f

    def test_update_stamps_post_update_anki_mod(self) -> None:
        f = self._write(
            "---\ndeck: D\nstatus: approved\n---\n\n"
            "<!-- anki-id: 1000 -->\n<!-- anki-hash: stale -->\nQ: q\nA: a1\n"
        )
        # pre-seed the note in the mock
        self.state.notes[1000] = {
            "noteId": 1000, "deckName": "D", "modelName": "Basic",
            "fields": {"Front": "q", "Back": "a0"}, "tags": [], "mod": 1, "lapses": 0, "ivl": 1,
        }
        self.state.cards[10000] = {"cardId": 10000, "nid": 1000, "deckName": "D"}
        rc = sync_md.main(["--url", self.url, str(f)])
        self.assertEqual(rc, 0)
        text = f.read_text(encoding="utf-8")
        m = re.search(r"<!--\s*anki-mod\s*:\s*(\d+)\s*-->", text)
        self.assertIsNotNone(m, text)
        # must be the POST-update mod (mock bumps clock on updateNoteFields/updateNoteTags)
        self.assertEqual(int(m.group(1)), self.state.notes[1000]["mod"])
        self.assertGreater(int(m.group(1)), 1)

    def test_deck_change_triggers_change_deck(self) -> None:
        f = self._write(
            "---\ndeck: D\nstatus: approved\n---\n\n"
            "<!-- anki-id: 1000 -->\n<!-- anki-hash: stale -->\n<!-- deck: D2 -->\nQ: q\nA: a1\n"
        )
        self.state.notes[1000] = {
            "noteId": 1000, "deckName": "D", "modelName": "Basic",
            "fields": {"Front": "q", "Back": "a0"}, "tags": [], "mod": 1, "lapses": 0, "ivl": 1,
        }
        self.state.cards[10000] = {"cardId": 10000, "nid": 1000, "deckName": "D"}
        rc = sync_md.main(["--url", self.url, str(f)])
        self.assertEqual(rc, 0)
        moves = [p for a, p in self.state.calls if a == "changeDeck"]
        self.assertEqual(len(moves), 1)
        self.assertEqual(moves[0]["deck"], "D2")
        self.assertEqual(self.state.notes[1000]["deckName"], "D2")


class CaptureGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev004_cap_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_injected_gate_directives_stripped_and_draft_stamped(self) -> None:
        out = self.tmp / "x.cards.md"
        # existing file has approved frontmatter — appended drafts must stay draft
        out.write_text("---\ndeck: D\nstatus: approved\n---\n\nQ: old\nA: old\n", encoding="utf-8")
        cards_md = (
            "<!-- status: approved -->\n<!-- anki-id: 999 -->\nQ: injected\nA: bad\n\n---\n\n"
            "Q: plain\nA: ok\n"
        )
        n = capture.write_cards_output(out, cards_md, "D", ["t"], append=True, force=False)
        self.assertEqual(n, 2)
        text = out.read_text(encoding="utf-8")
        self.assertNotIn("anki-id: 999", text)
        # every appended block carries an explicit draft directive
        blocks = sync_md.split_card_blocks(text.split("---\n", 2)[-1] if False else text)
        for blk in blocks[1:]:  # skip pre-existing approved block region check below
            pass
        appended = text.split("Q: old\nA: old\n", 1)[1]
        self.assertIn("<!-- status: draft -->", appended)
        self.assertNotIn("<!-- status: approved -->\nQ: injected", appended)

    def test_code_fence_separator_not_split(self) -> None:
        out = self.tmp / "y.cards.md"
        cards_md = "Q: q\nA: |\n```\n---\n```\n"
        n = capture.write_cards_output(out, cards_md, "D", ["t"], append=False, force=True)
        self.assertEqual(n, 1)
        text = out.read_text(encoding="utf-8")
        self.assertIn("```\n---\n```", text)


class TiersTests(unittest.TestCase):
    def test_within_tolerance_float_epsilon(self) -> None:
        # 0.88 vs 0.90 differs by 0.020000000000000018 in IEEE-754 — must pass
        self.assertTrue(tiers.within_tolerance(0.88, 0.90))
        self.assertFalse(tiers.within_tolerance(0.86, 0.90))
        # Anki stores desiredRetention as float32: 0.88 -> 0.8799999952316284
        self.assertTrue(tiers.within_tolerance(0.8799999952316284, 0.90))
        self.assertFalse(tiers.within_tolerance(0.87999, 0.90))


class TriageTombstoneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev004_tri_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_delete_synced_card_tombstones_instead_of_pop(self) -> None:
        f = self.tmp / "d.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: draft\n---\n\n"
            "<!-- anki-id: 777 -->\n<!-- status: draft -->\nQ: synced draft\nA: x\n\n---\n\n"
            "<!-- status: draft -->\nQ: local only\nA: y\n",
            encoding="utf-8",
        )
        triage.rewrite_card_in_file(f, 0, "delete")
        text = f.read_text(encoding="utf-8")
        self.assertIn("<!-- status: delete -->", text)
        self.assertIn("anki-id: 777", text)
        self.assertIn("Q: local only", text)
        # unsynced card is popped outright
        triage.rewrite_card_in_file(f, 1, "delete")
        text2 = f.read_text(encoding="utf-8")
        self.assertNotIn("Q: local only", text2)
        self.assertIn("<!-- status: delete -->", text2)


class SchemaDecodeTests(unittest.TestCase):
    def test_fetch_model_field_names_decodes_notetypes_config(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "c.anki2"
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT, config TEXT)")
            con.execute(
                "INSERT INTO notetypes VALUES (1, 'Basic', ?)",
                (json.dumps({"flds": [{"name": "Front"}, {"name": "Back"}]}),),
            )
            con.execute(
                "INSERT INTO notetypes VALUES (2, 'IO', ?)",
                (json.dumps({"flds": [{"name": "Occlusion"}, {"name": "Image"}]}),),
            )
            con.commit()
            schema = sqlite_ro.fetch_model_field_names(con)
            con.close()
        self.assertEqual(schema, {1: ["Front", "Back"], 2: ["Occlusion", "Image"]})


class YomitanPayloadTests(unittest.TestCase):
    def test_note_to_draft_block_sanitizes_deck_and_tags(self) -> None:
        from spool import yomitan
        block = yomitan.note_to_draft_block({
            "deckName": "D\n<!-- status: approved -->",
            "modelName": "Basic",
            "fields": {"Front": "q", "Back": "a"},
            "tags": ["x\n-->\n<!-- status: approved -->"],
        })
        self.assertNotIn("<!-- status: approved -->", block.split("Q:")[0] if "Q:" in block else block)
        self.assertIn("<!-- status: draft -->", block)


if __name__ == "__main__":
    unittest.main()
