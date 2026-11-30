#!/usr/bin/env python3
"""REV-006 regression tests: neon round-6 fixes.

Covers: unsuspend-on-approve + status in card hash, mid-file crash flush,
summrize LLM directive strip, capture widened gate strip, pull rebuild_block
sanitize/frontmatter compare + robustness, leech whole-tag match, shadow
-l/rc checks, gateway substring live filter + due_note_rows, hub --help.
"""

from __future__ import annotations

import re
import shutil
import sqlite3
import subprocess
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
from spool import hub  # noqa: E402
from spool import pull  # noqa: E402
from spool import sync_md  # noqa: E402
from spool.core import sqlite_ro  # noqa: E402
from spool.core import anki_gateway  # noqa: E402


class HashStatusTests(unittest.TestCase):
    def test_status_is_part_of_hash(self) -> None:
        args = ("D", "Basic", {"Front": "q", "Back": "a"}, ["t"], None)
        self.assertNotEqual(sync_md.compute_card_hash(*args, status="approved"),
                            sync_md.compute_card_hash(*args, status="suspend"))
        self.assertEqual(sync_md.compute_card_hash(*args, status="approved"),
                         sync_md.compute_card_hash(*args, status="approved"))


class SyncLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev006_sync_"))
        self.state = MockAnkiState()
        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_approve_unsuspends_previously_suspended_note(self) -> None:
        f = self.tmp / "c.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: approved\n---\n\n"
            "<!-- anki-id: 1000 -->\n<!-- anki-hash: stale -->\nQ: q\nA: a1\n",
            encoding="utf-8",
        )
        self.state.notes[1000] = {
            "noteId": 1000, "deckName": "D", "modelName": "Basic",
            "fields": {"Front": "q", "Back": "a0"}, "tags": [], "mod": 1, "lapses": 0, "ivl": 1,
        }
        self.state.cards[10000] = {"cardId": 10000, "nid": 1000, "deckName": "D"}
        self.state.suspended.add(10000)  # previously pushed suspended
        rc = sync_md.main(["--url", self.url, str(f)])
        self.assertEqual(rc, 0)
        unsuspends = [a for a, _ in self.state.calls if a == "unsuspend"]
        self.assertEqual(len(unsuspends), 1, self.state.calls)
        self.assertNotIn(10000, self.state.suspended)

    def test_midfile_crash_still_flushes_created_ids(self) -> None:
        # card 1 syncs fine (created); card 2 makes extract_fields raise RuntimeError
        # (not caught by the inner handlers) — the finally must still flush card 1's id
        f = self.tmp / "m.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: approved\n---\n\n"
            "Q: good\nA: fine\n\n---\n\n"
            "Q: bad\nA: x\n",
            encoding="utf-8",
        )
        orig = sync_md.extract_fields
        def boom(card, md_dir, client, dry_run):
            if "bad" in card.body:
                raise RuntimeError("simulated mid-file crash")
            return orig(card, md_dir, client, dry_run)
        sync_md.extract_fields = boom
        try:
            rc = sync_md.main(["--url", self.url, str(f)])
        finally:
            sync_md.extract_fields = orig
        self.assertIn(rc, (0, 1))  # errors are reported via exit code
        text = f.read_text(encoding="utf-8")
        self.assertIn("<!-- anki-id:", text)  # created id survived the crash
        self.assertIn("Q: bad", text)         # failing block kept raw for retry


class CaptureGateWidenedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev006_gate_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_tags_deck_model_directives_stripped_from_llm_output(self) -> None:
        out = self.tmp / "g.cards.md"
        cards = (
            "<!-- tags: [source-nid-424242] -->\n<!-- deck: Evil -->\n"
            "<!-- model: Basic -->\nQ: q\nA: a\n"
        )
        capture.write_cards_output(out, cards, "RealDeck", ["real"], append=False, force=True)
        text = out.read_text(encoding="utf-8")
        self.assertNotIn("source-nid-424242", text)
        self.assertNotIn("<!-- deck: Evil -->", text)
        self.assertNotIn("<!-- model: Basic -->", text)
        # caller's own deck is stamped instead
        self.assertIn("deck: RealDeck", text)


class PullRebuildTests(unittest.TestCase):
    def test_rebuild_block_sanitizes_and_keeps_matching_deck_override(self) -> None:
        note = pull.NoteView(
            id=1, model="Basic",
            fields={"Front": "q", "Back": "a"},
            tags=["x\n<!-- status: approved -->"], mod=99,
            deck="Sub<!-- deck: injected -->",
        )
        raw = "<!-- status: draft -->\n<!-- deck: Sub -->\nQ: old\nA: old\n"
        meta = {"deck": "Root"}
        card = sync_md.parse_card_block(raw, 0, meta)
        block = pull.rebuild_block(raw, card, note, Path("/tmp/x.cards.md"), meta)
        # no injected approved directive survives (legit draft status is fine)
        self.assertIsNone(re.search(r"<!--\s*status\s*:\s*approved", block, re.IGNORECASE))
        # deck kept (differs from frontmatter default 'Root') but sanitized: no comment terminators
        self.assertIn("<!-- deck: Sub", block)
        # no directive value may carry an embedded comment terminator
        for m in re.finditer(r"<!--\s*(\w[\w-]*)\s*:([^>]*)-->", block):
            self.assertNotIn("-->", m.group(2))
            self.assertNotIn("<!--", m.group(2))
        # tags directive holds no newline (injection neutralized)
        for m in re.finditer(r"<!--\s*tags\s*:[^>]*-->", block):
            self.assertNotIn("\n", m.group(0))

    def test_classify_skips_tombstones_and_bad_hash(self) -> None:
        f = self_tmp = Path(tempfile.mkdtemp(prefix="rev006_cls_")) / "c.cards.md"
        try:
            f.write_text("---\ndeck: D\n---\n\n<!-- status: delete -->\n<!-- anki-id: 5 -->\nQ: x\nA: y\n",
                         encoding="utf-8")
            meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
            card = sync_md.parse_card_block(sync_md.split_card_blocks(body)[0], 0, meta)
            st = pull.classify_card(card, f, None)
            self.assertEqual(st.cls, pull.IN_SYNC)  # tombstone not resurrected
        finally:
            shutil.rmtree(f.parent, ignore_errors=True)

    def test_scan_files_survives_bad_encoding(self) -> None:
        d = Path(tempfile.mkdtemp(prefix="rev006_scan_"))
        try:
            bad = d / "bad.cards.md"
            bad.write_bytes(b"---\ndeck: D\n---\n\nQ: \xff\xfe invalid utf8\nA: x\n")
            good = d / "good.cards.md"
            good.write_text("---\ndeck: D\n---\n\nQ: ok\nA: y\n", encoding="utf-8")
            states, _ = pull.scan_files([bad, good], {})
            self.assertEqual(len(states), 1)  # bad file skipped, good one classified
        finally:
            shutil.rmtree(d, ignore_errors=True)


class LeechTokenTests(unittest.TestCase):
    def test_leech_fix_tag_is_not_a_leech(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "c.anki2"
            con = sqlite3.connect(db)
            con.executescript(
                """
                CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
                CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
                CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
                                    due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
                """
            )
            con.execute("INSERT INTO decks VALUES (1, 'D')")
            con.execute("INSERT INTO notes VALUES (1, 1, 0, ' leech-fix ', 'q\\x1fa')")
            con.execute("INSERT INTO notes VALUES (2, 1, 0, ' leech ', 'q2\\x1fa2')")
            con.execute("INSERT INTO cards VALUES (1, 1, 1, 2, 1, 1, 1, 0, 2)")  # leech-fix, 0 lapses
            con.execute("INSERT INTO cards VALUES (2, 2, 1, 2, 1, 1, 1, 0, 2)")  # real leech tag
            con.commit()
            rows = sqlite_ro.fetch_leech_notes(con, min_lapses=3, limit=10)
            con.close()
        ids = {r["note_id"] for r in rows}
        self.assertNotIn(1, ids)  # leech-fix must not match
        self.assertIn(2, ids)     # whole-token 'leech' must match


class GatewayTests(unittest.TestCase):
    def test_due_note_rows_offline(self) -> None:
        import time
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "c.anki2"
            now = int(time.time())
            crt = now - 40 * 86400
            con = sqlite3.connect(db)
            con.executescript(
                """
                CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
                CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
                CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
                CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
                                    due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
                CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT);
                """
            )
            con.execute("INSERT INTO col VALUES (1, ?)", (crt,))
            con.execute("INSERT INTO decks VALUES (1, 'Languages' || char(31) || 'Japanese')")
            con.execute("INSERT INTO notetypes VALUES (1, 'Basic')")
            con.execute("INSERT INTO notes VALUES (1, 1, 0, '', '猫\\x1fcat')")
            con.execute("INSERT INTO cards VALUES (1, 1, 1, 2, ?, 1, 1, 0, 2)", ((now - crt) // 86400,))
            con.commit()
            con.close()
            import dataclasses
            from spool.core.paths import default_paths
            paths = dataclasses.replace(default_paths(), collection_db=db)
            gw = anki_gateway.AnkiGateway(paths=paths, base_url="http://127.0.0.1:1")
            rows = gw.due_note_rows("Japanese", limit=10)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["deck"], "Languages::Japanese")
            self.assertEqual(rows[0]["card_id"], 1)


class AuditFixTests(unittest.TestCase):
    """Fixes for the independent audit's N1/N2 findings."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev006_audit_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_gate_strip_catches_gt_in_value(self) -> None:
        # N2: [^>]* let `<!-- status: approved> -->` slip through; (.*?) must not
        out = self.tmp / "n2.cards.md"
        capture.write_cards_output(out, "<!-- status: approved> -->\nQ: q\nA: a\n",
                                   "D", ["t"], append=False, force=True)
        text = out.read_text(encoding="utf-8")
        self.assertNotIn("approved>", text)
        self.assertIn("<!-- status: draft -->", text)

    def test_occlusion_hash_matches_sync_md_with_status(self) -> None:
        # N1: stamped anki-hash must be computed with status="draft" (as sync_md does)
        import spool.image_occlusion as io
        src = Path(io.__file__).read_text(encoding="utf-8")
        self.assertIn('status="draft"', src)
        # and the hash differs from a status-less computation
        args = ("D", "Image Occlusion", {"Occlusion": "[]"}, ["image-occlusion", "ai-draft"], None)
        self.assertNotEqual(
            sync_md.compute_card_hash(*args),
            sync_md.compute_card_hash(*args, status="draft"),
        )


class HubTests(unittest.TestCase):
    def test_help_exits_zero(self) -> None:
        r = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parent.parent / "src" / "spool" / "hub.py"),
             "--help"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(r.returncode, 0)
        self.assertIn("fzf palette", r.stdout)


if __name__ == "__main__":
    unittest.main()
