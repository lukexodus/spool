#!/usr/bin/env python3
"""REV-008 regression tests: neon round-8 fixes (F1-F12, nits N1/N4).

Covers: leech_doctor delegation to the whole-tag query (F1), recreate-missing
orphan window (F2), run-tests.sh sentinel semantics (F3), pull --new extract_fields
guard (F4), auto-approve failed-block restoration (F5), snippet_id sanitize (F6),
shadow lang/model/seconds guards (F7), mcp --help (F8), _mcp_url scheme (F9),
hub fzf pickers (F10), gateway missing-db guards (F11), loom_hook retry/choices
(F12), unbounded fixed-point sanitizers (F13), apkg field-drop warning (N1),
mark_block_deleted frontmatter tombstone (N4).
"""

from __future__ import annotations

import contextlib
import inspect
import io
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests"))

from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402
from test_pull_deck_merge import MockV6, make_v6_handler  # noqa: E402

from spool import capture, hub, leech_doctor, loom_hook, pull, shadow, sync_md  # noqa: E402
from spool import mcp_server, summrize, yomitan, apkg_export, image_occlusion  # noqa: E402
from spool import summrize_parser  # noqa: E402
from spool.core import sqlite_ro  # noqa: E402
from spool.core.anki_gateway import AnkiGateway  # noqa: E402

NESTED_11 = "<!" * 11 + "-- status: approved --" + "->" * 11


class LeechDoctorTokenTests(unittest.TestCase):
    """F1: leech_doctor must not match `leech-fix` (whole-tag via sqlite_ro)."""

    def test_leech_fix_not_a_leech_via_doctor(self) -> None:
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
            con.execute("INSERT INTO cards VALUES (1, 1, 1, 2, 1, 1, 1, 0, 2)")
            con.execute("INSERT INTO cards VALUES (2, 2, 1, 2, 1, 1, 1, 0, 2)")
            con.commit()
            con.close()
            rows = leech_doctor.fetch_leeches_sqlite(db, min_lapses=3, limit=10)
        nids = {r["nid"] for r in rows}
        self.assertNotIn("1", nids)  # leech-fix must not match
        self.assertIn("2", nids)     # whole-token 'leech' must match


class SyncServerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev008_sync_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.state = MockAnkiState()
        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.server_close)


class RecreateMissingTests(SyncServerTestCase):
    """F2: a suspend failure after recreate's addNote must not orphan the note."""

    def test_recreate_missing_orphan_window_closed(self) -> None:
        f = self.tmp / "r.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: draft\n---\n\n"
            "<!-- anki-id: 4242 -->\n\nQ: q\nA: a\n",
            encoding="utf-8",
        )
        orig = sync_md.suspend_note_cards

        def boom(client, note_id):
            raise sync_md.AnkiConnectError("simulated suspend failure")

        sync_md.suspend_note_cards = boom
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = sync_md.main(["--url", self.url, "--push-drafts-suspended",
                                   "--recreate-missing", str(f)])
        finally:
            sync_md.suspend_note_cards = orig
        self.assertEqual(rc, 2)  # AnkiConnectError still re-raises -> [FATAL]
        text = f.read_text(encoding="utf-8")
        self.assertIn("anki-id:", text)          # recreated note's id IS on disk
        self.assertNotIn("anki-id: 4242", text)  # old id replaced by the new one
        # clean re-run updates the recreated note instead of duplicating it
        rc2 = sync_md.main(["--url", self.url, "--push-drafts-suspended", str(f)])
        self.assertEqual(rc2, 0)
        self.assertEqual(len(self.state.notes), 1)


class AutoApproveFailTests(SyncServerTestCase):
    """F5: a failed block must not be persisted as approved by --auto-approve."""

    def test_failed_block_stays_draft(self) -> None:
        f = self.tmp / "a.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: draft\n---\n\n"
            "Q: good\nA: fine\n\n---\n\nQ: bad\nA: x\n",
            encoding="utf-8",
        )
        orig = sync_md.extract_fields

        def boom(card, md_dir, client, dry_run):
            if "bad" in card.body:
                raise ValueError("simulated undecodable field")
            return orig(card, md_dir, client, dry_run)

        sync_md.extract_fields = boom
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = sync_md.main(["--url", self.url, "--auto-approve", str(f)])
        finally:
            sync_md.extract_fields = orig
        self.assertEqual(rc, 1)  # one error, file still processed
        text = f.read_text(encoding="utf-8")
        # the good block IS approved; the failed block is restored untouched
        # (its draft status comes from frontmatter — no per-block directive)
        self.assertEqual(text.count("<!-- status: approved -->"), 1)
        self.assertIn("Q: bad", text)
        self.assertNotIn("<!-- status: approved -->\nQ: bad", text)


class PullNewGuardTests(unittest.TestCase):
    """F4: --new must survive one undecodable note instead of aborting."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev008_pull_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))
        self.state = MockV6()
        self.state.notes[9001] = {
            "fields": {"Front": "front-9001", "Back": "back-9001"},
            "tags": ["tech"], "mod": 2000, "deck": "Tech::Test",
        }
        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.server_close)
        self.md = self.tmp / "m.cards.md"
        self.md.write_text("---\ndeck: Tech::Test\nstatus: approved\n---\n\nQ: q\nA: a\n",
                           encoding="utf-8")

    def test_new_survives_extract_fields_error(self) -> None:
        inbox = self.tmp / "inbox.cards.md"
        orig = sync_md.extract_fields

        def boom(card, md_dir, client, dry_run):
            if "front-9001" in card.body:
                raise ValueError("field name too long / non-ascii")
            return orig(card, md_dir, client, dry_run)

        sync_md.extract_fields = boom
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                rc = pull.main(["--json", "--apply", "--new", "--inbox", str(inbox),
                                "--url", self.url, str(self.md)])
        finally:
            sync_md.extract_fields = orig
        self.assertEqual(rc, 0)  # F4: guard keeps --new alive
        text = inbox.read_text(encoding="utf-8")
        self.assertIn("front-9001", text)      # the block is kept...
        self.assertNotIn("anki-hash", text)   # ...without a hash stamp


class RunTestsScriptTests(unittest.TestCase):
    """F3: sentinel semantics — missing .ok must read as FAIL, not silent ok."""

    def test_bash_syntax_and_sentinel_logic(self) -> None:
        script = REPO / "scripts" / "run-tests.sh"
        subprocess.run(["bash", "-n", str(script)], check=True)
        src = script.read_text(encoding="utf-8")
        self.assertIn(': >"${RESULT_DIR}/${mod}.ok"', src)       # ok sentinel only on success
        self.assertIn('[ ! -f "${RESULT_DIR}/${mod}.ok" ]', src)  # missing sentinel == FAIL
        self.assertIn("|| true", src)                              # xargs failure must not abort early
        self.assertNotIn("run_module \"{}\"", src)                 # no {} interpolation in shell code
        self.assertIn('bash -c \'run_module "$1"\' _ {}', src)
        self.assertIn("shopt -s nullglob", src)


class ShadowGuardTests(unittest.TestCase):
    """F7: jp->ja, seconds<=0 rejected, .en model refuses non-English."""

    def test_jp_maps_to_ja(self) -> None:
        self.assertEqual(shadow.whisper_lang_code("jp"), "ja")
        self.assertEqual(shadow.whisper_lang_code("cmn"), "zh")
        self.assertEqual(shadow.whisper_lang_code("iw"), "he")
        self.assertIsNone(shadow.whisper_lang_code("en-us"))

    def test_seconds_must_be_positive(self) -> None:
        self.assertEqual(shadow.main(["--text", "hi", "--seconds", "0"]), 2)

    def test_en_model_rejects_non_english(self) -> None:
        rc = shadow.main(["--text", "hi", "--lang", "ja", "--seconds", "2"])
        self.assertEqual(rc, 2)


class McpSurfaceTests(unittest.TestCase):
    """F8 + F9: real --help/argv surface; _mcp_url scheme guard."""

    def test_help_and_bad_args(self) -> None:
        with self.assertRaises(SystemExit) as cm:
            mcp_server.main(["--help"])
        self.assertEqual(cm.exception.code, 0)
        with self.assertRaises(SystemExit) as cm:
            mcp_server.main(["--bogus"])
        self.assertEqual(cm.exception.code, 2)

    def test_mcp_url_rejects_non_http_schemes(self) -> None:
        with self.assertRaises(ValueError):
            mcp_server._mcp_url({"url": "file://localhost/etc/passwd"})
        self.assertEqual(mcp_server._mcp_url({"url": "http://127.0.0.1:8765"}),
                         "http://127.0.0.1:8765")


class HubPickerTests(unittest.TestCase):
    """F10: actions 27/28 carry a picked argument instead of failing bare."""

    def test_actions_have_none_slots(self) -> None:
        by_label = dict(hub.ACTIONS)
        self.assertEqual(by_label["27. Hook loom weave topic -> cards (FUT-001)"], ["anki-loom-hook", None])
        self.assertEqual(by_label["28. Image -> Image Occlusion draft (FUT-002)"], ["anki-image-occlusion", None])

    def test_candidates_are_lists_of_str(self) -> None:
        topics = hub._loom_topic_dirs()
        images = hub._image_candidates()
        self.assertIsInstance(topics, list)
        self.assertIsInstance(images, list)
        for c in topics + images[:5]:
            self.assertIsInstance(c, str)

    def test_none_slot_resolution_in_main_source(self) -> None:
        src = (REPO / "src" / "spool" / "hub.py").read_text(encoding="utf-8")
        self.assertIn("if None in cmd:", src)
        self.assertIn('picked if slot is None else slot for slot in cmd', src)


class GatewayGuardTests(unittest.TestCase):
    """F11: missing DB while live is up -> explicit empty, no SqliteROError."""

    def test_revlog_and_leeches_empty_without_db(self) -> None:
        gw = AnkiGateway(db_path=self_tmp() / "missing.anki2", base_url="http://127.0.0.1:1")
        self.assertEqual(gw.revlog(days=7), [])
        self.assertEqual(gw.leech_notes(min_lapses=3), [])


def self_tmp() -> Path:
    return Path(tempfile.mkdtemp(prefix="rev008_gw_"))


class LoomHookTests(unittest.TestCase):
    """F12: backend choices validated; seen only on success + retry cap."""

    def test_backend_choices_match_loom_batch(self) -> None:
        src = (REPO / "src" / "spool" / "loom_hook.py").read_text(encoding="utf-8")
        self.assertIn('choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"]', src)
        with self.assertRaises(SystemExit) as cm:
            loom_hook.build_parser().parse_args(["--backend", "bogus", "/tmp"])
        self.assertEqual(cm.exception.code, 2)

    def test_seen_on_success_with_retry_cap(self) -> None:
        src = (REPO / "src" / "spool" / "loom_hook.py").read_text(encoding="utf-8")
        self.assertIn('if res.get("ok"):', src)               # seen only on success
        self.assertIn('fails[str(sub)] >= 3', src)            # capped retries


class SanitizerWhileTests(unittest.TestCase):
    """F13: the fixed-point loop is unbounded — 11-deep nesting cannot survive."""

    def test_all_sanitizers_survive_11_deep(self) -> None:
        for name, fn in [
            ("capture", capture._sanitize_directive_value),
            ("yomitan", yomitan._sanitize_directive_value),
            ("pull", pull._sanitize_pulled),
            ("summrize_parser", summrize_parser.sanitize_directive_text),
        ]:
            out = fn(NESTED_11)
            self.assertNotIn("<!--", out, name)
            self.assertNotIn("-->", out, name)

    def test_capture_write_cards_output_11_deep(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="rev008_cap_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
        out = tmp / "n.cards.md"
        capture.write_cards_output(out, f"Q: q\nA: a\n\n{NESTED_11}\n",
                                   deck="D", tags=[], append=False, force=True)
        text = out.read_text(encoding="utf-8")
        self.assertNotIn("<!-- status: approved", text)

    def test_image_occlusion_11_deep(self) -> None:
        blk = image_occlusion.note_to_block(
            Path("/tmp/x.png"), [{"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}],
            NESTED_11, NESTED_11, NESTED_11, "omarchy_x.png",
        )
        meta, body = sync_md.parse_frontmatter(blk)
        card = sync_md.parse_card_block(sync_md.split_card_blocks(body)[0], 0, meta)
        self.assertEqual(card.status, "draft")

    def test_sanitizer_loops_are_unbounded(self) -> None:
        # F13: no `range(10)` caps left in any sanitizer module
        for mod in (capture, yomitan, pull, summrize, summrize_parser, image_occlusion):
            src = Path(mod.__file__).read_text(encoding="utf-8")
            self.assertNotIn("range(10)", src, mod.__name__)


class MarkDeletedTests(unittest.TestCase):
    """N4: frontmatter-derived delete still stamps a per-block tombstone."""

    def test_frontmatter_delete_stamps_tombstone(self) -> None:
        out = sync_md.mark_block_deleted("Q: q\nA: a")
        self.assertEqual(out.count("<!-- status: deleted -->"), 1)

    def test_directive_delete_not_duplicated(self) -> None:
        out = sync_md.mark_block_deleted("<!-- status: delete -->\n<!-- anki-id: 5 -->\nQ: q\nA: a")
        self.assertEqual(out.count("status: deleted"), 1)
        self.assertNotIn("anki-id", out)


class ApkgWarnTests(unittest.TestCase):
    """N1: Front/Back + extra fields must warn (previously silent)."""

    def test_front_back_plus_extra_warns(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="rev008_apkg_"))
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
        f = tmp / "c.cards.md"
        f.write_text(
            "---\ndeck: ApkgTest\nstatus: approved\n---\n\n"
            "<!-- model: CustomTri -->\n\nFront: q\nBack: a\nExtra: n\n",
            encoding="utf-8",
        )
        out = tmp / "c.apkg"
        with contextlib.redirect_stderr(io.StringIO()):
            stats = apkg_export.export_cards_md_to_apkg([f], out)
        self.assertEqual(stats["notes"], 1)
        self.assertEqual(stats.get("field_drops", 0), 1)  # N1: warning fires now


class SnippetIdSanitizeTests(unittest.TestCase):
    """F6: scraped snippet_id is sanitized into the external-id directive."""

    def test_llm_generator_sanitizes_snippet_id(self) -> None:
        src = (REPO / "src" / "spool" / "summrize.py").read_text(encoding="utf-8")
        self.assertIn(
            "summrize_parser.sanitize_directive_text(snip.snippet_id)",
            src,
        )


if __name__ == "__main__":
    unittest.main()
