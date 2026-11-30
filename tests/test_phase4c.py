#!/usr/bin/env python3
"""Offline unittest suite for Phase 4c: spool-lint (FUT-008), leech-doctor vault
context (FUT-005), MCP write/read tools (FUT-014). Hermetic: tmp files +
fixture SQLite DB; never touches the real Anki profile or vaults."""

from __future__ import annotations

import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import leech_doctor, lint, mcp_server, sync_md


def build_min_db(path: Path) -> None:
    now = int(time.time())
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
    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (now - 30 * 86400,))
    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::English-Vocabulary')")
    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
    con.execute("INSERT INTO notes VALUES (101, 1, ?, ' leech ', 'Specious\\x1fSuperficially plausible but wrong')", (now - 100,))
    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 9, 6, 2)", ((now - (now - 30 * 86400)) // 86400,))
    con.execute("INSERT INTO revlog VALUES (?, 1, 1, 1, 5, 2500, 9000, 1)", (now * 1000 - 3600000,))
    con.commit()
    con.close()


class LintTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_lint_test_"))
        blocks = [
            # L1 bloated (hard error) + L2 multi-fact enumeration
            "Q: List the causes?\nA: 1. demand shifts 2. supply shocks 3. policy " + "x" * 1200,
            # L5 trivial cloze
            "{{c1::the}} capital of France is Paris.",
            # L6 duplicate of next
            "Q: What is ASLR?\nA: Address space layout randomization.",
            "Q: What is ASLR?\nA: Memory randomization technique.",
        ]
        self.md = self.tmp / "a.cards.md"
        self.md.write_text(
            "---\ndeck: Tech::OS\ntags: [os]\nstatus: approved\n---\n\n"
            + "\n\n---\n\n".join(blocks) + "\n",
            encoding="utf-8",
        )
        # L7 polyglot modality (no audio, no model)
        self.lang = self.tmp / "b.cards.md"
        self.lang.write_text(
            "---\ndeck: Languages::Japanese\nstatus: approved\n---\n\nQ: 捷運?\nA: MRT\n",
            encoding="utf-8",
        )
        # L3 vague cue + L4 missing anchor
        self.vague = self.tmp / "c.cards.md"
        self.vague.write_text("Q: ??\nA: something\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rules_fire(self) -> None:
        report = lint.lint_paths([str(self.tmp)])
        rules = {(i.rule, i.file) for i in report.issues}
        self.assertIn(("L1", str(self.md)), rules)
        self.assertIn(("L2", str(self.md)), rules)
        self.assertIn(("L5", str(self.md)), rules)
        self.assertIn(("L6", str(self.md)), rules)
        self.assertIn(("L7", str(self.lang)), rules)
        self.assertIn(("L3", str(self.vague)), rules)
        self.assertIn(("L4", str(self.vague)), rules)
        self.assertGreaterEqual(report.counts()["error"], 3)

    def test_cli_json_and_exit_code(self) -> None:
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = lint.main(["--json", str(self.tmp)])
        self.assertEqual(rc, 1)  # errors present
        data = json.loads(buf.getvalue())
        self.assertGreater(data["counts"]["error"], 0)
        self.assertEqual(data["files_scanned"], 3)

    def test_clean_file_passes(self) -> None:
        clean = self.tmp / "clean.cards.md"
        clean.write_text(
            "---\ndeck: Tech::OS\ntags: [os]\nstatus: approved\n---\n\n"
            "Q: What does copy-on-write do on fork?\nA: Shares pages lazily; duplicates on first write.\n",
            encoding="utf-8",
        )
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = lint.main(["--json", str(clean)])
        self.assertEqual(rc, 0)


class LeechVaultContextTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_leech_test_"))
        self.db = self.tmp / "collection.anki2"
        build_min_db(self.db)
        self.vault = self.tmp / "vaults"
        (self.vault / "notes").mkdir(parents=True)
        (self.vault / "notes" / "vocab.md").write_text(
            "# Vocab\nSpecious means superficially plausible but wrong — see etymology.\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_extract_keywords(self) -> None:
        terms = leech_doctor.extract_keywords("Specious | superficially plausible, but actually wrong")
        self.assertIn("Specious", terms)
        self.assertNotIn("what", [t.lower() for t in terms])

    def test_search_vaults_finds_snippet(self) -> None:
        import shutil as sh
        if sh.which("rg") is None:
            self.skipTest("rg not installed")
        snippets = leech_doctor.search_vaults(["Specious"], self.vault)
        self.assertTrue(any("Specious" in s for s in snippets), snippets)

    def test_build_prompt_includes_vault_context(self) -> None:
        leeches = [{"nid": "101", "deck": "Languages::English-Vocabulary", "lapses": "6",
                    "content": "Specious | superficially plausible"}]
        p = leech_doctor.build_prompt(leeches, "sqlite-ro",
                                      vault_context={"101": ["vaults/notes/vocab.md:2: Specious means..."]})
        self.assertIn("vault-context: vaults/notes/vocab.md", p)
        self.assertIn("upstream comprehension repair", p)
        p2 = leech_doctor.build_prompt(leeches, "sqlite-ro")
        self.assertNotIn("vault-context: vaults/notes/vocab.md", p2)  # no snippet lines injected

    def test_main_with_vault_context_backend_none(self) -> None:
        out = self.tmp / "fixes.cards.md"
        rc = leech_doctor.main([
            "--db", str(self.db), "--url", "http://127.0.0.1:1",
            "--backend", "none", "--limit", "5",
            "--vault-context", "--vaults-root", str(self.vault),
            "--out", str(out),
        ])
        self.assertEqual(rc, 0)
        self.assertTrue(out.is_file())
        self.assertIn("Specious", out.read_text(encoding="utf-8"))


class McpToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_mcp4c_test_"))
        # REV-003: MCP scan_roots may only narrow default roots -> anchor defaults at tmp
        self._old_kr = os.environ.get("SPOOL_KNOWLEDGE_ROOT")
        os.environ["SPOOL_KNOWLEDGE_ROOT"] = str(self.tmp)
        self.addCleanup(self._restore_kr)
        self.scan = self.tmp / "Flashcards" / "scan"
        self.scan.mkdir(parents=True)
        self.md = self.scan / "drafts.cards.md"
        self.md.write_text(
            "---\ndeck: Tech::OS\nstatus: draft\n---\n\n"
            "Q: Draft one?\nA: yes\n\n---\n\nQ: Draft two?\nA: no\n",
            encoding="utf-8",
        )
        self.db = self.tmp / "collection.anki2"
        build_min_db(self.db)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _call(self, name: str, arguments: dict | None = None, rid: int = 1):
        return mcp_server.handle_request({
            "jsonrpc": "2.0", "id": rid, "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        })

    def _restore_kr(self) -> None:
        if self._old_kr is None:
            os.environ.pop("SPOOL_KNOWLEDGE_ROOT", None)
        else:
            os.environ["SPOOL_KNOWLEDGE_ROOT"] = self._old_kr

    def test_scan_roots_widening_rejected(self) -> None:
        # REV-003: MCP callers cannot point scan_roots outside the default roots
        resp = self._call("anki_list_drafts", {"scan_roots": ["/"]})
        self.assertTrue(resp["result"].get("isError", False), resp)
        self.assertIn("outside default scan roots", str(resp))

    def _result(self, resp) -> dict:
        # REV-004: the old `[:0] or "x"` made this assertion vacuous — check the real text
        text = resp["result"]["content"][0]["text"]
        self.assertNotIn('"error"', text[:200])
        self.assertNotIn("error:", text[:200])
        self.assertFalse(resp["result"].get("isError", False), text)
        return json.loads(text)

    def test_tools_list_has_new_tools(self) -> None:
        resp = mcp_server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = [t["name"] for t in resp["result"]["tools"]]
        for n in ("anki_list_drafts", "anki_approve_draft", "anki_approve_all_drafts",
                  "anki_delete_draft", "anki_capture_text", "anki_leech_report",
                  "anki_stats_summary", "anki_doctor_report"):
            self.assertIn(n, names)
        # old tools still present
        for n in ("anki_due_summary", "anki_weakest_concepts", "anki_search_notes", "anki_draft_card"):
            self.assertIn(n, names)

    def test_list_approve_delete_draft_flow(self) -> None:
        out = self._result(self._call("anki_list_drafts", {"scan_roots": [str(self.scan)], "limit": 10}))
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["drafts"][0]["index"], 0)

        r = self._result(self._call("anki_approve_draft", {"file": str(self.md), "index": 0, "scan_roots": [str(self.scan)]}))
        self.assertEqual(r["status"], "approved")
        meta, body = sync_md.parse_frontmatter(self.md.read_text(encoding="utf-8"))
        blocks = sync_md.split_card_blocks(body)
        c0 = sync_md.parse_card_block(blocks[0], 0, meta)
        c1 = sync_md.parse_card_block(blocks[1], 1, meta)
        self.assertEqual(c0.status, "approved")
        self.assertEqual(c1.status, "draft")  # block 1 untouched

        r2 = self._result(self._call("anki_delete_draft", {"file": str(self.md), "index": 1, "scan_roots": [str(self.scan)]}))
        self.assertEqual(r2["status"], "delete")
        meta, body = sync_md.parse_frontmatter(self.md.read_text(encoding="utf-8"))
        c1b = sync_md.parse_card_block(sync_md.split_card_blocks(body)[1], 1, meta)
        self.assertEqual(c1b.status, "delete")

        # approve-all on the remaining draft: recreate file state first
        self.md.write_text(
            "---\ndeck: Tech::OS\nstatus: draft\n---\n\nQ: Only draft?\nA: y\n", encoding="utf-8"
        )
        # REV-001 / D-13: bulk approve is refused without explicit confirm (constitution §1 gate)
        r3 = self._result(self._call("anki_approve_all_drafts", {"scan_roots": [str(self.scan)]}))
        self.assertEqual(r3["approved"], 0)
        self.assertTrue(r3["refused"])
        r3b = self._result(self._call("anki_approve_all_drafts",
                                      {"scan_roots": [str(self.scan)], "confirm": True}))
        self.assertEqual(r3b["approved"], 1)
        # REV-002: confirm must be JSON-true, not a truthy string
        self.md.write_text("---\ndeck: Tech::OS\nstatus: draft\n---\n\nQ: s?\nA: y\n", encoding="utf-8")
        r3c = self._result(self._call("anki_approve_all_drafts",
                                      {"scan_roots": [str(self.scan)], "confirm": "false"}))
        self.assertEqual(r3c["approved"], 0)
        self.assertTrue(r3c["refused"])
        # REV-002: _resolve_md_file refuses non-.cards.md and out-of-root paths
        secret = self.tmp / "secret.md"
        secret.write_text("do not touch", encoding="utf-8")
        with self.assertRaises(Exception):
            mcp_server.approve_draft(str(secret), 0, scan_roots=[str(self.scan)])
        outside = self.tmp / "outside.cards.md"
        outside.write_text("---\ndeck: X\nstatus: draft\n---\n\nQ: o?\nA: y\n", encoding="utf-8")
        with self.assertRaises(Exception):
            mcp_server.approve_draft(str(outside), 0, scan_roots=[str(self.scan)])

    def test_leech_report_and_stats_and_doctor_tools(self) -> None:
        out = mcp_server.leech_report(min_lapses=4, limit=5, url="http://127.0.0.1:1", db_path=self.db)
        self.assertEqual(out["source"], "sqlite-ro")
        self.assertEqual(out["items"][0]["nid"], "101")

        # REV-005: MCP dispatch confines db_path to the Anki2 dir — use the internal
        # functions for fixture assertions, and assert the MCP boundary rejects tmp paths
        data = mcp_server.stats_summary(days=30, horizon=3, db_path=self.db,
                                        url="http://127.0.0.1:1")
        self.assertEqual(data["source"], "sqlite-ro")
        self.assertEqual(data["scheduler"], "fsrs")
        resp = self._call("anki_stats_summary", {"days": 30, "db_path": str(self.db)})
        self.assertTrue(resp["result"].get("isError", False), resp)  # tmp path rejected

        resp2 = self._call("anki_doctor_report", {"only": ["scheduler-fsrs", "collection-db"],
                                                   "db_path": str(self.db),
                                                   "url": "http://127.0.0.1:1"})
        self.assertTrue(resp2["result"].get("isError", False), resp2)  # tmp path rejected
        data2 = mcp_server.doctor_report(only=["scheduler-fsrs", "collection-db"],
                                         db_path=self.db, url="http://127.0.0.1:1")
        ids = [r["check_id"] for r in data2["results"]]
        self.assertEqual(ids, ["collection-db", "scheduler-fsrs"])
        self.assertTrue(all(r["status"] == "pass" for r in data2["results"]))

    def test_capture_text_drafts_to_inbox(self) -> None:
        inbox = self.tmp / "inbox.cards.md"
        with mock.patch.dict("os.environ", {"ANKI_INBOX_MD": str(inbox)}):
            out = mcp_server.capture_text("CAP theorem: consistency availability partition tolerance",
                                          backend="none")
        self.assertEqual(out["status"], "draft")
        self.assertGreaterEqual(out["drafted"], 1)
        self.assertIn("CAP", inbox.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
