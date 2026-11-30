#!/usr/bin/env python3
"""REV-007 regression tests: neon round-7 fixes (F1-F12).

Covers: triage ctrl-y yes plumbing (F1), shadow whisper lang + single timeout
wrapper (F2), profile_compiler custom managed_prefix (F3), sync_md per-block
isolation + AnkiConnectError re-raise (F4), pull empty-Back A: + draft ai-draft
hash (F5), fixed-point directive sanitizers across all write paths (F6),
profiles prune --json single-JSON output (F7), apkg drafts suspended + tagged
(F10), v1 ping dead-server safety (F11).
"""

from __future__ import annotations

import contextlib
import inspect
import io
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
import zipfile
from http.server import HTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_anki_toolkit import MockAnkiState, make_handler  # noqa: E402
from test_profiles import MockAnkiV1State, make_v1_handler  # noqa: E402

from spool import capture, profiles, pull, shadow, sync_md, triage, yomitan  # noqa: E402
from spool import apkg_export, image_occlusion, summrize_parser  # noqa: E402
from spool.core.anki_connect import AnkiConnectV1Client  # noqa: E402
from spool.profile_compiler import _parse_managed_bucket  # noqa: E402


# F6 payloads: nested tokens that re-form a live directive after a single
# removal pass.
NESTED_A = "<!<!-- status: x -->-- status: approved -->"
NESTED_B = "<!<!---- status: approved ---->>"
NESTED_DECK = "<!<!---- deck: Evil::Deck ---->>"


def live_directives(text: str):
    return [m.group(0) for m in sync_md.DIRECTIVE_RE.finditer(text)]


class TriageCtrlYTests(unittest.TestCase):
    """F1: ctrl-y must not NameError — `yes` is plumbed as a parameter."""

    def test_run_interactive_has_yes_param(self) -> None:
        sig = inspect.signature(triage.run_interactive)
        self.assertIn("yes", sig.parameters)
        self.assertFalse(sig.parameters["yes"].default)

    def test_ctrl_y_uses_param_not_args(self) -> None:
        src = (REPO / "src" / "spool" / "triage.py").read_text(encoding="utf-8")
        self.assertIn("approve_all(paths, yes=yes)", src)
        self.assertNotIn("approve_all(paths, yes=args.yes)", src)
        # touched_files only updated when approve_all actually approved
        self.assertRegex(src, r"if approved > 0:\s*\n\s*touched_files\.update")


class WhisperLangTests(unittest.TestCase):
    """F2: --lang mapping and single timeout wrapper for pw-record."""

    def test_lang_mapping(self) -> None:
        self.assertIsNone(shadow.whisper_lang_code("en"))
        self.assertIsNone(shadow.whisper_lang_code("en-us"))
        self.assertIsNone(shadow.whisper_lang_code("en_US"))
        self.assertIsNone(shadow.whisper_lang_code(""))
        self.assertEqual(shadow.whisper_lang_code("cmn"), "zh")
        self.assertEqual(shadow.whisper_lang_code("iw"), "he")
        self.assertEqual(shadow.whisper_lang_code("fr-fr"), "fr")
        self.assertEqual(shadow.whisper_lang_code("ja"), "ja")

    def test_pw_record_single_timeout_wrapper(self) -> None:
        src = (REPO / "src" / "spool" / "shadow.py").read_text(encoding="utf-8")
        # exactly ONE `timeout` token in the pw-record command (was double-wrapped)
        self.assertIn(
            'rec_cmd = ["timeout", "-s", "INT", str(args.seconds), recorder, str(raw_rec)]',
            src,
        )
        self.assertNotIn("timeout -s INT", src)  # no shell-string variant
        # rc 124 (timeout) / 130 (SIGINT) accepted when audio exists
        self.assertIn("rec_proc.returncode not in (0, 124, 130)", src)


class ManagedPrefixTests(unittest.TestCase):
    """F3: _parse_managed_bucket honors a custom managed_prefix."""

    def test_custom_prefix_matches(self) -> None:
        self.assertEqual(
            _parse_managed_bucket("XX: languages-a [88%]", managed_prefix="XX:"),
            "languages-a",
        )

    def test_default_prefix_still_works(self) -> None:
        self.assertEqual(_parse_managed_bucket("AF: tech-a [90%]"), "tech-a")
        self.assertIsNone(_parse_managed_bucket("XX: languages-a [88%]"))  # wrong prefix


class SyncIsolationTests(unittest.TestCase):
    """F4: per-block isolation — one bad block never aborts the rest."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="rev007_sync_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.state = MockAnkiState()
        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def _write_file(self) -> Path:
        f = self.tmp / "iso.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: approved\n---\n\n"
            "Q: one\nA: one\n\n---\n\n"
            "Q: bad\nA: x\n\n---\n\n"
            "Q: three\nA: three\n",
            encoding="utf-8",
        )
        return f

    def test_unexpected_exception_isolates_block(self) -> None:
        f = self._write_file()
        orig = sync_md.extract_fields

        def boom(card, md_dir, client, dry_run):
            if "bad" in card.body:
                raise RuntimeError("simulated per-block crash")
            return orig(card, md_dir, client, dry_run)

        sync_md.extract_fields = boom
        try:
            rc = sync_md.main(["--url", self.url, str(f)])
        finally:
            sync_md.extract_fields = orig
        text = f.read_text(encoding="utf-8")
        self.assertIn("anki-id:", text)  # block 1 created
        self.assertIn("Q: three", text)
        self.assertEqual(text.count("anki-id:"), 2)  # block 3 still processed
        self.assertIn("Q: bad", text)  # bad block kept raw
        self.assertIn(rc, (0, 1))

    def test_suspend_failure_does_not_orphan_created_note(self) -> None:
        # audit#1 (HIGH): suspend raising AFTER a successful addNote must not
        # orphan the note — the anki-id-stamped block is flushed even on re-raise.
        f = self.tmp / "orph.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: draft\n---\n\nQ: q\nA: a\n",
            encoding="utf-8",
        )
        orig = sync_md.suspend_note_cards

        def boom(client, note_id):
            raise sync_md.AnkiConnectError("simulated suspend failure")

        sync_md.suspend_note_cards = boom
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = sync_md.main(["--url", self.url, "--push-drafts-suspended", str(f)])
        finally:
            sync_md.suspend_note_cards = orig
        self.assertEqual(rc, 2)  # connectivity-style fatal still propagates
        text = f.read_text(encoding="utf-8")
        self.assertIn("anki-id:", text)  # created note is NOT orphaned on disk
        # re-running without the failure must UPDATE, not duplicate
        # re-running without the failure must UPDATE the flushed note, not duplicate
        rc2 = sync_md.main(["--url", self.url, "--push-drafts-suspended", str(f)])
        self.assertEqual(rc2, 0)  # clean re-sync: update, no errors
        self.assertEqual(len(self.state.notes), 1)  # no duplicate addNote
        self.assertEqual(f.read_text(encoding="utf-8").count("anki-id:"), 1)

    def test_auto_approve_persists_approval_to_disk(self) -> None:
        # audit#2 (MEDIUM): --auto-approve must write `status: approved` —
        # leaving `draft` on disk desyncs every later hash (sync_md AND pull
        # re-derive draft+ai-draft → false md_changed on a never-edited card).
        f = self.tmp / "auto.cards.md"
        f.write_text(
            "---\ndeck: D\nstatus: draft\n---\n\nQ: q\nA: a\n",
            encoding="utf-8",
        )
        with contextlib.redirect_stderr(io.StringIO()):
            rc = sync_md.main(["--url", self.url, "--auto-approve", str(f)])
        self.assertEqual(rc, 0)  # clean auto-approve run
        text = f.read_text(encoding="utf-8")
        self.assertIn("<!-- status: approved -->", text)  # persisted, not draft

    def test_anki_connect_error_flushes_and_raises_exit_2(self) -> None:
        f = self._write_file()
        orig = sync_md.extract_fields

        def boom(card, md_dir, client, dry_run):
            if "bad" in card.body:
                raise sync_md.AnkiConnectError("simulated connectivity failure")
            return orig(card, md_dir, client, dry_run)

        sync_md.extract_fields = boom
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = sync_md.main(["--url", self.url, str(f)])
        finally:
            sync_md.extract_fields = orig
        self.assertEqual(rc, 2)  # main's [FATAL] short-circuit still fires
        text = f.read_text(encoding="utf-8")
        self.assertIn("anki-id:", text)  # created ids were flushed first


class PullBodyTests(unittest.TestCase):
    """F5: empty-Back Basic keeps its A: line; drafts hash with ai-draft."""

    def test_basic_empty_back_has_a_line(self) -> None:
        body = pull.fields_to_body("Basic", {"Front": "q", "Back": ""})
        self.assertRegex(body, r"(?m)^A:\s*$")

    def test_basic_normal(self) -> None:
        body = pull.fields_to_body("Basic", {"Front": "q", "Back": "a"})
        self.assertIn("Q:\nq\nA:\na", body)

    def test_draft_hash_includes_ai_draft_tag(self) -> None:
        md = "---\ndeck: D\nstatus: draft\n---\n\nQ: q\nA: a\n"
        tmp_dir = Path(tempfile.mkdtemp(prefix="rev007_pull_"))
        self.addCleanup(shutil.rmtree, tmp_dir, ignore_errors=True)
        f = tmp_dir / "d.cards.md"
        f.write_text(md, encoding="utf-8")
        meta, body = sync_md.parse_frontmatter(f.read_text(encoding="utf-8"))
        raw_blocks = sync_md.split_card_blocks(body)
        card = sync_md.parse_card_block(raw_blocks[0], 0, meta)
        self.assertEqual(card.status, "draft")
        model, fields, eff_hash = pull.derive_md_hash(card, f)
        # mirror: sync_md hashes draft tags as card.tags + ["ai-draft"]
        mirrored = sync_md.compute_card_hash(
            card.deck, model, fields, card.tags + ["ai-draft"],
            card.audio, status="draft",
        )
        self.assertEqual(eff_hash, mirrored)


class SanitizerFixedPointTests(unittest.TestCase):
    """F6: nested tokens must not re-form live directives after sanitizing."""

    def test_capture_sanitize_directive_value(self) -> None:
        for payload in (NESTED_A, NESTED_B):
            out = capture._sanitize_directive_value(payload)
            self.assertNotIn("<!--", out)
            self.assertNotIn("-->", out)  # cannot terminate the wrapper comment

    def test_yomitan_sanitize_directive_value(self) -> None:
        for payload in (NESTED_A, NESTED_B):
            out = yomitan._sanitize_directive_value(payload)
            self.assertNotIn("<!--", out)
            self.assertNotIn("-->", out)

    def test_pull_sanitize_pulled(self) -> None:
        for payload in (NESTED_A, NESTED_B):
            out = pull._sanitize_pulled(payload)
            self.assertNotIn("<!--", out)
            self.assertNotIn("-->", out)

    def test_summrize_parser_sanitize_directive_text(self) -> None:
        for payload in (NESTED_A, NESTED_B):
            out = summrize_parser.sanitize_directive_text(payload)
            self.assertNotIn("<!--", out)
            self.assertNotIn("-->", out)

    def test_capture_write_cards_output_strips_nested_gate(self) -> None:
        tmp_dir = Path(tempfile.mkdtemp(prefix="rev007_cap_"))
        self.addCleanup(shutil.rmtree, tmp_dir, ignore_errors=True)
        out = tmp_dir / "n.cards.md"
        cards_md = f"Q: q\nA: a\n\n{NESTED_A}\n\n{NESTED_B}\n"
        capture.write_cards_output(out, cards_md, deck="D", tags=[], append=False, force=True)
        text = out.read_text(encoding="utf-8")
        # nested tokens must not yield a live `status: approved` directive
        self.assertNotIn("<!-- status: approved", text)
        self.assertIn("<!-- status: draft -->", text)

    def test_image_occlusion_note_to_block_strips_nested(self) -> None:
        blk = image_occlusion.note_to_block(
            Path("/tmp/x.png"), [{"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}],
            NESTED_DECK, NESTED_A, NESTED_B, "omarchy_x.png",
        )
        meta, body = sync_md.parse_frontmatter(blk)
        raw_blocks = sync_md.split_card_blocks(body)
        card = sync_md.parse_card_block(raw_blocks[0], 0, meta)
        self.assertEqual(card.status, "draft")  # never approved via injection
        self.assertNotEqual(card.deck, "Evil::Deck")  # no breakout to a live deck


class PruneJsonTests(unittest.TestCase):
    """F7: `prune --json` emits exactly one JSON object — no prose, ever."""

    def _run(self, argv: list) -> str:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            with contextlib.redirect_stderr(io.StringIO()):
                rc = profiles.main(argv)
        self.assertEqual(rc, 0)
        return buf.getvalue()

    def _server(self) -> str:
        state = MockAnkiV1State()
        server = HTTPServer(("127.0.0.1", 0), make_v1_handler(state))
        self._server_obj = server
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def test_prune_json_apply_single_object(self) -> None:
        url = self._server()
        out = self._run(["--json", "--url", url, "prune", "--include-legacy", "--apply"])
        data = json.loads(out)  # must parse as ONE JSON object (F7: no prose)
        self.assertIn("deleted", data)
        self.assertIn("applied", data)
        self.assertTrue(data["applied"])

    def test_prune_json_apply_empty_targets_single_object(self) -> None:
        url = self._server()
        out = self._run(["--json", "--url", url, "prune", "--apply"])  # no legacy
        data = json.loads(out)
        self.assertEqual(data["targets"], [])
        self.assertEqual(data["deleted"], 0)


class ApkgDraftSuspendTests(unittest.TestCase):
    """F10: drafts exported via --include-drafts land suspended + ai-draft tagged."""

    def test_draft_cards_suspended_and_tagged(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="rev007_apkg_"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        f = tmp / "d.cards.md"
        f.write_text(
            "---\ndeck: ApkgTest\nstatus: draft\n---\n\nQ: q\nA: a\n",
            encoding="utf-8",
        )
        out = tmp / "d.apkg"
        stats = apkg_export.export_cards_md_to_apkg([f], out, include_drafts=True)
        self.assertEqual(stats["notes"], 1)
        with zipfile.ZipFile(out) as zf:
            col_bytes = zf.read("collection.anki2")
            db_path = tmp / "col.sqlite"
            db_path.write_bytes(col_bytes)
        con = sqlite3.connect(db_path)
        try:
            rows = con.execute(
                "select c.queue, n.tags from cards c join notes n on c.nid = n.id"
            ).fetchall()
        finally:
            con.close()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], -1)  # suspended (was 0 = active)
        self.assertIn("ai-draft", rows[0][1])

    def test_drafts_skipped_by_default(self) -> None:
        tmp = Path(tempfile.mkdtemp(prefix="rev007_apkg2_"))
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        f = tmp / "d.cards.md"
        f.write_text(
            "---\ndeck: ApkgTest\nstatus: draft\n---\n\nQ: q\nA: a\n",
            encoding="utf-8",
        )
        out = tmp / "d.apkg"
        stats = apkg_export.export_cards_md_to_apkg([f], out, include_drafts=False)
        self.assertEqual(stats["notes"], 0)
        self.assertEqual(stats.get("skipped", 0), 1)


class PingSafetyTests(unittest.TestCase):
    """F11: v1 ping probes `collection.get`, never crashes on dead servers."""

    def test_ping_dead_server_returns_none(self) -> None:
        client = AnkiConnectV1Client(base_url="http://127.0.0.1:1", timeout=0.5)
        self.assertIsNone(client.ping())

    def test_ping_uses_v1_method(self) -> None:
        src = (REPO / "src" / "spool" / "core" / "anki_connect.py").read_text(encoding="utf-8")
        self.assertIn('self.call("collection.get")', src)
        self.assertNotIn('int(self.call("version"))', src)


if __name__ == "__main__":
    unittest.main()
