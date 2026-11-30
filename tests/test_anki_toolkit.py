#!/usr/bin/env python3
"""Offline unittest suite for the complete ~/scripts/anki/ toolkit."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import bridge as anki_bridge
from spool import capture as anki_capture
from spool import leech_doctor as anki_leech_doctor
from spool import loom_batch as anki_loom_batch
from spool import mcp_server as anki_mcp
from spool import shadow as anki_shadow
from spool import sync_md as anki_sync_md
from spool import triage as anki_triage


class MockAnkiState:
    def __init__(self) -> None:
        self.next_id = 1000
        self.clock = 1_700_000_000  # REV-004: bumped on every note mutation, like Anki's note.mod
        self.decks: set[str] = {"Default"}
        self.notes: dict[int, dict] = {}
        self.cards: dict[int, dict] = {}
        self.media: dict[str, str] = {}
        self.suspended: set[int] = set()
        self.deleted: list[int] = []
        self.calls: list[tuple[str, dict]] = []


def make_handler(state: MockAnkiState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            action = body["action"]
            params = body.get("params", {})
            state.calls.append((action, params))

            result = None
            error = None

            if action == "createDeck":
                state.decks.add(params["deck"])
                result = 1
            elif action == "deckNames":
                result = sorted(state.decks)
            elif action == "storeMediaFile":
                state.media[params["filename"]] = params["data"]
                result = params["filename"]
            elif action == "addNote":
                note = params["note"]
                nid = state.next_id
                state.next_id += 1
                state.clock += 1
                state.notes[nid] = {
                    "noteId": nid,
                    "deckName": note["deckName"],
                    "modelName": note["modelName"],
                    "fields": note["fields"],
                    "tags": list(note.get("tags", [])),
                    "mod": state.clock,
                    "lapses": 0,
                    "ivl": 30,
                }
                cid = nid * 10
                state.cards[cid] = {"cardId": cid, "nid": nid, "deckName": note["deckName"]}
                result = nid
            elif action == "notesInfo":
                res = []
                for nid in params["notes"]:
                    if nid in state.notes:
                        n = state.notes[nid]
                        res.append({"noteId": nid, "tags": n["tags"], "fields": n["fields"],
                                    "mod": n.get("mod")})
                        res[-1]["cards"] = [cid for cid, c in state.cards.items() if c["nid"] == nid]
                    else:
                        res.append({})
                result = res
            elif action == "updateNoteFields":
                nid = params["note"]["id"]
                if nid not in state.notes:
                    error = "Note was not found"
                else:
                    state.notes[nid]["fields"] = params["note"]["fields"]
                    state.clock += 1  # REV-004: Anki bumps note.mod on every update
                    state.notes[nid]["mod"] = state.clock
                    result = None
            elif action == "updateNoteTags":
                nid = params["note"]
                if nid not in state.notes:
                    error = "Note was not found"
                else:
                    state.notes[nid]["tags"] = list(params["tags"])
                    state.clock += 1
                    state.notes[nid]["mod"] = state.clock
                    result = None
            elif action == "changeDeck":
                state.decks.add(params["deck"])
                for cid in params["cards"]:
                    if cid in state.cards:
                        state.cards[cid]["deckName"] = params["deck"]
                        nid = state.cards[cid]["nid"]
                        if nid in state.notes:
                            state.notes[nid]["deckName"] = params["deck"]
                result = None
            elif action == "deleteNotes":
                for nid in params["notes"]:
                    state.notes.pop(nid, None)
                    state.deleted.append(nid)
                result = None
            elif action == "findCards":
                query = params["query"]
                if query.startswith("nid:"):
                    nid = int(query.split(":", 1)[1])
                    result = [cid for cid, c in state.cards.items() if c["nid"] == nid]
                else:
                    result = list(state.cards.keys())
            elif action == "cardsInfo":
                res = []
                for cid in params["cards"]:
                    if cid in state.cards:
                        nid = state.cards[cid]["nid"]
                        n = state.notes.get(nid, {})
                        res.append({
                            "cardId": cid,
                            "note": nid,
                            "deckName": n.get("deckName", "Default"),
                            "lapses": n.get("lapses", 0),
                            "fields": {k: {"value": v} for k, v in n.get("fields", {}).items()},
                        })
                result = res
            elif action == "suspend":
                for cid in params["cards"]:
                    state.suspended.add(cid)
                result = True
            elif action == "unsuspend":
                for cid in params["cards"]:
                    state.suspended.discard(cid)
                result = True
            else:
                error = f"Unsupported mock action: {action}"

            resp = json.dumps({"result": result, "error": error}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    return Handler


class AnkiToolkitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="anki_toolkit_test_"))
        self.state = MockAnkiState()
        self.server = HTTPServer(("127.0.0.1", 0), make_handler(self.state))
        self.port = self.server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_parsing_fence_mathjax_and_custom_model(self) -> None:
        md = (
            "---\n"
            "deck: CS::Systems\n"
            "tags: [cs, systems]\n"
            "status: approved\n"
            "---\n\n"
            "Q: What is `foo_bar` and $x_1 + y_2$?\n"
            "```yaml\n"
            "---\n"
            "inside_fence: true\n"
            "---\n"
            "```\n"
            "A: Sum is $$\\sum_{i=1}^n x_i$$ and *italic*.\n\n"
            "---\n\n"
            "{{c1::eBPF}} runs sandboxed bytecode in the Linux kernel.\n"
            "Extra: Verified by the in-kernel verifier.\n\n"
            "---\n\n"
            "<!-- model: Polyglot -->\n"
            "Expression: 捷運\n"
            "Reading: jiéyùn\n"
            "Meaning: MRT / metro (Taiwan)\n"
        )
        meta, body = anki_sync_md.parse_frontmatter(md)
        self.assertEqual(meta["deck"], "CS::Systems")
        blocks = anki_sync_md.split_card_blocks(body)
        self.assertEqual(len(blocks), 3)

        c0 = anki_sync_md.parse_card_block(blocks[0], 0, meta)
        m0, f0 = anki_sync_md.extract_fields(c0, self.tmp, None, dry_run=True)
        self.assertEqual(m0, "Basic")
        self.assertIn(r"\(x_1 + y_2\)", f0["Front"])
        self.assertIn("<code>foo_bar</code>", f0["Front"])
        self.assertIn(r"\[\sum_{i=1}^n x_i\]", f0["Back"])
        self.assertIn("<i>italic</i>", f0["Back"])

        c1 = anki_sync_md.parse_card_block(blocks[1], 1, meta)
        m1, f1 = anki_sync_md.extract_fields(c1, self.tmp, None, dry_run=True)
        self.assertEqual(m1, "Cloze")
        self.assertIn("{{c1::eBPF}}", f1["Text"])

        c2 = anki_sync_md.parse_card_block(blocks[2], 2, meta)
        m2, f2 = anki_sync_md.extract_fields(c2, self.tmp, None, dry_run=True)
        self.assertEqual(m2, "Polyglot")
        self.assertEqual(f2["Expression"], "捷運")
        self.assertEqual(f2["Reading"], "jiéyùn")

    def test_hash_skip_backlink_delete_and_kokoro_audio(self) -> None:
        img = self.tmp / "diagram.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\nfake")

        cards_file = self.tmp / "test.cards.md"
        cards_file.write_text(
            "---\n"
            "deck: CVG::Econ\n"
            "tags: [cvg]\n"
            "source: cvg/Economics/supply.md\n"
            "status: approved\n"
            "---\n\n"
            "Q: First card\n"
            "A: Answer 1 ![diagram](diagram.png)\n\n"
            "---\n\n"
            "<!-- status: draft -->\n"
            "Q: Draft card\n"
            "A: Not ready yet\n",
            encoding="utf-8",
        )

        # Run 1: approved created, draft skipped, obsidian backlink appended
        rc = anki_sync_md.main(["--url", self.url, str(cards_file)])
        self.assertEqual(rc, 0)
        self.assertEqual(len(self.state.notes), 1)
        self.assertIn("obsidian://open?vault=cvg", self.state.notes[1000]["fields"]["Back"])
        updated_md = cards_file.read_text(encoding="utf-8")
        self.assertIn("<!-- anki-id: 1000 -->", updated_md)
        self.assertIn("<!-- anki-hash:", updated_md)

        # Run 2 (unchanged): hash skip avoids updateNoteFields
        upd_before = sum(1 for a, _ in self.state.calls if a == "updateNoteFields")
        rc2 = anki_sync_md.main(["--url", self.url, str(cards_file)])
        self.assertEqual(rc2, 0)
        upd_after = sum(1 for a, _ in self.state.calls if a == "updateNoteFields")
        self.assertEqual(upd_before, upd_after)

        # Run 3 (edited): triggers updateNoteFields
        cards_file.write_text(updated_md.replace("First card", "First card edited"), encoding="utf-8")
        rc3 = anki_sync_md.main(["--url", self.url, str(cards_file)])
        self.assertEqual(rc3, 0)
        self.assertIn("First card edited", self.state.notes[1000]["fields"]["Front"])

        # Run 4: --push-drafts-suspended
        rc4 = anki_sync_md.main(["--url", self.url, "--push-drafts-suspended", str(cards_file)])
        self.assertEqual(rc4, 0)
        self.assertEqual(len(self.state.notes), 2)
        self.assertIn("ai-draft", self.state.notes[1001]["tags"])
        self.assertIn(10010, self.state.suspended)

        # Run 5: <!-- status: delete --> removes note 1000
        cur_md = cards_file.read_text(encoding="utf-8")
        cur_md = cur_md.replace("<!-- anki-id: 1000 -->", "<!-- anki-id: 1000 -->\n<!-- status: delete -->")
        cards_file.write_text(cur_md, encoding="utf-8")
        rc5 = anki_sync_md.main(["--url", self.url, str(cards_file)])
        self.assertEqual(rc5, 0)
        self.assertIn(1000, self.state.deleted)
        self.assertIn("<!-- status: deleted -->", cards_file.read_text(encoding="utf-8"))

        # Run 6: Kokoro audio directive mocked
        fake_kokoro = self.tmp / "fake_kokoro.sh"
        fake_kokoro.write_text("#!/bin/sh\necho FAKE_MP3 > \"$2\"\n", encoding="utf-8")
        fake_kokoro.chmod(0o755)
        fields = {"Front": "こんにちは", "Back": "Hello"}
        client = anki_sync_md.AnkiConnectClient(url=self.url)
        anki_sync_md.maybe_generate_kokoro_audio(
            "front ja jf_alpha", "Basic", fields, client, dry_run=False, kokoro_bin=fake_kokoro
        )
        self.assertIn("[sound:kokoro_ja_", fields["Front"])

        # Explicit speech payload: only the payload is synthesized, not the field
        fields2 = {"Front": "[ja / u1] Q", "Back": "こんにちは (konnichiwa) — Hello, English gloss"}
        anki_sync_md.maybe_generate_kokoro_audio(
            "back ja | こんにちは", "Basic", fields2, client, dry_run=True
        )
        self.assertIn("[sound:kokoro_ja_", fields2["Back"])
        # digest must derive from the payload, not the full Back field
        import hashlib as _hl
        digest = _hl.sha1("ja:jf_alpha:こんにちは".encode()).hexdigest()[:10]
        self.assertIn(f"kokoro_ja_{digest}.mp3", fields2["Back"])

        # Non-Kokoro language (Hebrew): offline TTS fallback, never in-field {{tts}}
        fake_espeak = self.tmp / "fake_espeak-ng"
        fake_espeak.write_text('#!/bin/sh\n# args: -v he -w OUT text\nout=""; while [ $# -gt 0 ]; do [ "$1" = "-w" ] && { out="$2"; shift 2; continue; }; shift; done\necho FAKE_WAV > "$out"\n', encoding="utf-8")
        fake_espeak.chmod(0o755)
        import spool.sync_md as _sm
        orig_which = _sm.shutil.which
        _sm.shutil.which = lambda name: str(fake_espeak) if name == "espeak-ng" else orig_which(name)
        orig_find = _sm._find_piper_model
        _sm._find_piper_model = lambda base: None  # force espeak path
        try:
            fields3 = {"Front": "[he / u1] שלום", "Back": "Shalom — English gloss"}
            _sm.maybe_generate_kokoro_audio(
                "back he-IL | שלום", "Basic", fields3, client, dry_run=False
            )
        finally:
            _sm.shutil.which = orig_which
            _sm._find_piper_model = orig_find
        self.assertIn("[sound:tts_he_", fields3["Back"])
        self.assertNotIn("{{tts", fields3["Back"])
        digest_he = _hl.sha1("he:שלום".encode()).hexdigest()[:10]
        self.assertIn(f"tts_he_{digest_he}.wav", fields3["Back"])
        # dry-run attaches sound tag without any binary
        fields4 = {"Front": "x", "Back": "y"}
        _sm.maybe_generate_kokoro_audio("front he-IL | שלום", "Basic", fields4, None, dry_run=True)
        self.assertIn("[sound:tts_he_", fields4["Front"])

    def test_capture_vault_inference_and_shuttle_failover(self) -> None:
        # Vault auto-inference
        sample_vault_note = Path.home() / "Documents/Knowledge/Vaults/cvg/Economics/test_infer.md"
        deck, domain, src = anki_capture.infer_vault_metadata(sample_vault_note)
        self.assertEqual(deck, "CVG::Business-Econ-Finance")
        self.assertEqual(domain, "cvg")
        self.assertEqual(src, "cvg/Economics/test_infer.md")

        # Stdin capture
        inbox = self.tmp / "inbox.cards.md"
        with mock.patch("sys.stdin", spec=True) as fake_stdin:
            fake_stdin.isatty.return_value = False
            fake_stdin.read.return_value = "Copy-on-write forks pages lazily on write."
            rc = anki_capture.main(
                ["--backend", "none", "--no-notify", "--out", str(inbox), "--deck", "CS::OS"]
            )
        self.assertEqual(rc, 0)
        self.assertIn("Copy-on-write", inbox.read_text(encoding="utf-8"))

        # Mock shuttle failover (exit 10 -> cg-shuttle)
        def fake_which(name: str):
            return f"/usr/bin/{name}" if name in ("cl-shuttle", "cg-shuttle") else None

        def fake_run(cmd, input=None, capture_output=True, text=True, timeout=None):
            if cmd[0] == "cl-shuttle":
                return subprocess.CompletedProcess(cmd, 10, stdout="", stderr="rate limited")
            if cmd[0] == "cg-shuttle":
                payload = json.dumps({"ok": True, "text": "Q: What is ASLR?\nA: Randomizing memory layout."})
                return subprocess.CompletedProcess(cmd, 0, stdout=payload, stderr="")
            raise AssertionError(f"Unexpected cmd: {cmd}")

        with mock.patch("shutil.which", side_effect=fake_which), mock.patch(
            "subprocess.run", side_effect=fake_run
        ):
            out_md, backend_used = anki_capture.generate_cards_markdown(
                source_text="ASLR info", domain="ctf", backend="shuttle", is_document=False
            )
        self.assertEqual(backend_used, "cg-shuttle")
        self.assertIn("ASLR", out_md)

    def test_phase2_and_phase3_tools_and_mcp(self) -> None:
        # anki-triage --list
        draft_file = self.tmp / "drafts.cards.md"
        draft_file.write_text("---\ndeck: Tech::Lukes-Dev\nstatus: draft\n---\n\nQ: Q1\nA: A1\n", encoding="utf-8")
        self.assertEqual(anki_triage.main(["--list", str(self.tmp)]), 0)

        # anki-loom-batch --backend none
        topic_dir = self.tmp / "sample_topic"
        (topic_dir / "chapters").mkdir(parents=True)
        (topic_dir / "syllabus.md").write_text("# Syllabus\n1. Intro\n", encoding="utf-8")
        (topic_dir / "chapters/01.md").write_text("# Chapter 1\nCore mechanism.\n", encoding="utf-8")
        self.assertEqual(anki_loom_batch.main([str(topic_dir), "--backend", "none"]), 0)
        self.assertTrue((topic_dir / "sample_topic.cards.md").is_file())

        # anki-leech-doctor --backend none (against mock AnkiConnect with 0 leeches -> clean exit 0)
        self.assertEqual(anki_leech_doctor.main(["--url", self.url, "--backend", "none"]), 0)

        # anki-bridge --backend none
        self.assertEqual(anki_bridge.main(["--url", self.url, "--backend", "none"]), 0)

        # anki-shadow --dry-run (REV-008: pass a multilingual whisper model name —
        # the default .en model now refuses non-English instead of garbling)
        self.assertEqual(
            anki_shadow.main(["--text", "おはようございます", "--lang", "ja", "--dry-run",
                              "--whisper-model", "~/Software/TTS/whisper-models/ggml-base.bin"]),
            0,
        )

        # anki-mcp JSON-RPC 2.0 handshake + tools/list + tools/call
        init_resp = anki_mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "anki-memory")
        list_resp = anki_mcp.handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tool_names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertIn("anki_due_summary", tool_names)
        self.assertIn("anki_draft_card", tool_names)

        inbox_mcp = self.tmp / "mcp_inbox.cards.md"
        with mock.patch.dict("os.environ", {"ANKI_INBOX_MD": str(inbox_mcp)}):
            call_resp = anki_mcp.handle_request({
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "anki_draft_card",
                    "arguments": {"front": "What is CAP?", "back": "Consistency, Availability, Partition tolerance"},
                },
            })
        self.assertFalse(call_resp["result"].get("isError", False))
        self.assertIn("What is CAP?", inbox_mcp.read_text(encoding="utf-8"))

        # sync_md --auto-approve treats status: draft as active approved
        draft_md = self.tmp / "auto_approve.cards.md"
        draft_md.write_text(
            "---\ndeck: Test\nstatus: draft\n---\n\nQ: Auto Q?\nA: Auto A.\n",
            encoding="utf-8",
        )
        res_skipped = anki_sync_md.sync_file(draft_md, client=None, dry_run=True, auto_approve=False)
        self.assertEqual(res_skipped["skipped_draft"], 1)
        self.assertEqual(res_skipped["created"], 0)
        res_auto = anki_sync_md.sync_file(draft_md, client=None, dry_run=True, auto_approve=True)
        self.assertEqual(res_auto["skipped_draft"], 0)
        self.assertEqual(res_auto["created"], 1)


if __name__ == "__main__":
    unittest.main()
