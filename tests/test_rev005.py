#!/usr/bin/env python3
"""REV-005 regression tests: neon round-5 fixes.

Covers: capture bootstrap + append deck/tags/source stamping + replaces-nid
allowlist, pull fields_to_body `---` escaping in Basic/Cloze, leech query
including suspended cards + \\x1f deck names, deck_merge AF-name tier routing,
tiers closest-tier lookup, MCP url/db_path boundary guards, leech_sweep
substring deck query.
"""

from __future__ import annotations

import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from spool import capture  # noqa: E402
from spool import pull  # noqa: E402
from spool import leech_sweep  # noqa: E402
from spool import mcp_server  # noqa: E402
from spool import deck_merge  # noqa: E402
from spool.core import sqlite_ro  # noqa: E402
from spool.core import tiers  # noqa: E402
from spool import sync_md  # noqa: E402
from spool import profile_adapter  # noqa: E402


class CaptureAppendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev005_cap_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_append_stamps_deck_tags_source_per_block(self) -> None:
        out = self.tmp / "inbox.cards.md"
        out.write_text("---\ndeck: Old\nstatus: approved\n---\n\nQ: old\nA: old\n",
                       encoding="utf-8")
        n = capture.write_cards_output(
            out, "Q: new\nA: fresh\n", "NewDeck", ["x", "y"], append=True, force=False,
            source="vault/note.md",
        )
        self.assertEqual(n, 1)
        text = out.read_text(encoding="utf-8")
        appended = text.split("Q: old\nA: old\n", 1)[1]
        self.assertIn("<!-- deck: NewDeck -->", appended)
        self.assertIn("<!-- tags: [x, y] -->", appended)
        self.assertIn("<!-- source: vault/note.md -->", appended)
        self.assertIn("<!-- status: draft -->", appended)
        # original frontmatter untouched
        self.assertTrue(text.startswith("---\ndeck: Old\nstatus: approved\n---"))

    def test_replaces_nid_allowlist(self) -> None:
        out = self.tmp / "leech.cards.md"
        cards = ("<!-- replaces-nid: 111 -->\nQ: fix\nA: a\n\n---\n\n"
                 "<!-- replaces-nid: 999 -->\nQ: evil\nA: b\n")
        n = capture.write_cards_output(
            out, cards, "Inbox", ["leech-fix"], append=False, force=True,
            allowed_replaces_nids={"111"},
        )
        self.assertEqual(n, 2)
        text = out.read_text(encoding="utf-8")
        self.assertIn("replaces-nid: 111", text)
        self.assertNotIn("replaces-nid: 999", text)
        # default: strip all
        out2 = self.tmp / "plain.cards.md"
        capture.write_cards_output(out2, cards, "Inbox", [], append=False, force=True)
        self.assertNotIn("replaces-nid", out2.read_text(encoding="utf-8"))

    def test_directive_value_sanitized(self) -> None:
        out = self.tmp / "inj.cards.md"
        capture.write_cards_output(
            out, "Q: q\nA: a\n", 'D\n<!-- status: approved -->', ["t"],
            append=False, force=True,
        )
        text = out.read_text(encoding="utf-8")
        self.assertNotIn("<!-- status: approved -->\n", text.split("---\n", 2)[2])


class PullEscapeTests(unittest.TestCase):
    def test_basic_and_cloze_bodies_escape_bare_separator(self) -> None:
        body = pull.fields_to_body("Basic", {"Front": "q\n---\n", "Back": "a\n---\nx"})
        self.assertNotRegex(body, r"(?m)^---\s*$")
        self.assertIn("―――", body)
        body = pull.fields_to_body("Cloze", {"Text": "c1 {{c1::x}}\n---\n", "Extra": ""})
        self.assertNotRegex(body, r"(?m)^---\s*$")
        # custom model branch still escapes
        body = pull.fields_to_body("Custom", {"F1": "a\n---\n"})
        self.assertNotRegex(body, r"(?m)^---\s*$")


class LeechQueryTests(unittest.TestCase):
    def _db(self, path: Path) -> None:
        con = sqlite3.connect(path)
        con.executescript(
            """
            CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE notes (id INTEGER PRIMARY KEY, mid INTEGER, mod INTEGER, tags TEXT, flds TEXT);
            CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER, queue INTEGER,
                                due INTEGER, ivl INTEGER, reps INTEGER, lapses INTEGER, type INTEGER);
            """
        )
        con.execute("INSERT INTO decks VALUES (1, 'Languages' || char(31) || 'Japanese')")
        # suspended leech (queue=-1, lapses high) + active leech
        con.execute("INSERT INTO notes VALUES (1, 1, 0, '', 'q1\\x1fa1')")
        con.execute("INSERT INTO notes VALUES (2, 1, 0, ' leech ', 'q2\\x1fa2')")
        con.execute("INSERT INTO cards VALUES (1, 1, 1, -1, 1, 1, 1, 8, 2)")  # suspended
        con.execute("INSERT INTO cards VALUES (2, 2, 1, 2, 1, 1, 1, 6, 2)")    # active
        con.commit()
        con.close()

    def test_fetch_leech_notes_includes_suspended_and_decodes_deck(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "c.anki2"
            self._db(db)
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            rows = sqlite_ro.fetch_leech_notes(con, min_lapses=3, limit=10)
            con.close()
        ids = {r["note_id"] for r in rows}
        self.assertIn(1, ids)  # suspended leech must be discoverable
        self.assertIn(2, ids)
        deck = next(r["deck"] for r in rows if r["note_id"] == 1)
        self.assertEqual(deck, "Languages::Japanese")
        self.assertNotIn("\x1f", deck)

    def test_leech_sweep_deck_query_is_substring(self) -> None:
        q = leech_sweep._deck_query("English-Vocabulary")
        self.assertEqual(q, 'deck:"*English-Vocabulary*"')
        q = leech_sweep._deck_query('we"ird')
        self.assertIn('\\"', q)


class TierRoutingTests(unittest.TestCase):
    def test_tier_of_preset_target_prefers_closest(self) -> None:
        self.assertEqual(tiers.tier_of_preset_target(0.88), ("Tech", 0.88))
        self.assertEqual(tiers.tier_of_preset_target(0.90), ("Languages", 0.90))
        self.assertIsNone(tiers.tier_of_preset_target(0.50))

    def test_deck_merge_af_name_prefix_wins(self) -> None:
        # 0.88 preset named AF: languages-* must route to Languages (name prefix),
        # not Tech (argmin distance) — preserves per-language FSRS buckets
        presets = [
            profile_adapter.PresetRecord(id="1", name="AF: languages-english-vocab",
                                         settings={"desiredRetention": 0.88}),
            profile_adapter.PresetRecord(id="2", name="AF: tech-active",
                                         settings={"desiredRetention": 0.88}),
            profile_adapter.PresetRecord(id="3", name="AF: languages-90",
                                         settings={"desiredRetention": 0.90}),
        ]
        decks = [profile_adapter.DeckRecord(id="10", name="Languages::English-Vocabulary",
                                            kind="normal", preset_id="")]
        plan = deck_merge.build_merge_plan(decks, presets)
        # Scriptures/CVG have no preset in this fixture — expected; what matters is routing
        self.assertNotIn("Languages", plan.needs_preset)
        self.assertNotIn("Tech", plan.needs_preset)
        self.assertEqual(len(plan.assignments), 1)
        a = plan.assignments[0]
        self.assertEqual(a.tier, "Languages")
        self.assertEqual(a.to_preset_name, "AF: languages-english-vocab")


class McpBoundaryTests(unittest.TestCase):
    def test_url_must_be_loopback(self) -> None:
        self.assertEqual(mcp_server._mcp_url({}), "http://127.0.0.1:8765")
        self.assertEqual(mcp_server._mcp_url({"url": "http://localhost:8765"}), "http://localhost:8765")
        with self.assertRaises(ValueError):
            mcp_server._mcp_url({"url": "http://169.254.169.254:8080"})
        with self.assertRaises(ValueError):
            mcp_server._mcp_url({"url": "http://evil.example.com:8765"})

    def test_db_path_confined_to_anki2_dir(self) -> None:
        self.assertIsNone(mcp_server._mcp_db_path({}))
        from spool.core.paths import default_paths
        ok = default_paths().collection_db
        self.assertEqual(mcp_server._mcp_db_path({"db_path": str(ok)}), ok.resolve())
        with self.assertRaises(ValueError):
            mcp_server._mcp_db_path({"db_path": "/etc/passwd"})

    def test_stats_summary_rejects_remote_url_via_dispatch(self) -> None:
        resp = mcp_server.handle_request({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "anki_stats_summary", "arguments": {"url": "http://10.0.0.5:1"}},
        })
        self.assertTrue(resp["result"].get("isError", False), resp)


class BootstrapTests(unittest.TestCase):
    def test_capture_has_syspath_bootstrap(self) -> None:
        src = (Path(__file__).resolve().parent.parent / "src" / "spool" / "capture.py").read_text()
        self.assertIn("sys.path.insert", src)
        self.assertRegex(src, r"from spool import sync_md")


if __name__ == "__main__":
    unittest.main()
