#!/usr/bin/env python3
"""Offline unittest suite for Phase 4b: spool-pull (FUT-007/015) + spool-deck-merge (FUT-012).

Hermetic: mock AnkiConnect v6 (pull) and /api/v1 (deck-merge) HTTP servers +
tmp .cards.md files. Never touches the real Anki profile.
"""

from __future__ import annotations

import copy
import io
import json
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import deck_merge, pull, sync_md
from spool import profile_adapter


# ---------------------------------------------------------------------------
# Mock AnkiConnect v6 (pull)
# ---------------------------------------------------------------------------

class MockV6:
    def __init__(self) -> None:
        # nid -> {"fields": {Front, Back}, "tags": [...], "mod": int, "deck": str}
        self.notes: Dict[int, Dict[str, Any]] = {}
        self.calls: List[tuple] = []


def make_v6_handler(state: MockV6):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            action = body["action"]
            params = body.get("params", {})
            state.calls.append((action, params))
            result: Any = None
            error = None
            if action == "version":
                result = 6
            elif action == "notesInfo":
                res = []
                for nid in params["notes"]:
                    n = state.notes.get(int(nid))
                    if n:
                        res.append({
                            "noteId": int(nid), "modelName": "Basic",
                            "fields": {k: {"value": v} for k, v in n["fields"].items()},
                            "tags": n["tags"], "mod": n["mod"],
                        })
                    else:
                        res.append({})
                result = res
            elif action == "findCards":
                q = params.get("query", "")
                if " OR " in q:
                    ids = [int(p.split(":", 1)[1]) for p in q.split(" OR ") if p.startswith("nid:")]
                    result = [nid * 10 for nid in ids if nid in state.notes]
                elif q.startswith("nid:"):
                    nid = int(q.split(":", 1)[1])
                    result = [nid * 10] if nid in state.notes else []
                else:
                    result = []
            elif action == "cardsInfo":
                res = []
                for cid in params["cards"]:
                    nid = cid // 10
                    n = state.notes.get(nid)
                    if n:
                        res.append({"cardId": cid, "note": nid, "deckName": n["deck"]})
                result = res
            elif action == "findNotes":
                result = sorted(state.notes.keys())
            else:
                error = f"unsupported: {action}"
            resp = json.dumps({"result": result, "error": error}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    return Handler


# ---------------------------------------------------------------------------
# Mock AnkiConnect /api/v1 (deck-merge)
# ---------------------------------------------------------------------------

class MockV1:
    def __init__(self) -> None:
        self.presets: Dict[str, Dict[str, Any]] = {}
        self.decks: Dict[str, Dict[str, Any]] = {}
        self.operations: Dict[str, Dict[str, Any]] = {}
        self.next_op = 1
        self.calls: List[tuple] = []


def make_v1_handler(state: MockV1):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def do_POST(self) -> None:
            if self.path != "/api/v1":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            method = req["method"]
            params = req.get("params", {})
            state.calls.append((method, copy.deepcopy(params)))
            result: Any = None
            err = None
            if method == "collection.get":
                result = {"profile": "t", "session": "s", "scheduler": "fsrs"}
            elif method == "decks.list":
                result = list(state.decks.values())
            elif method == "deckPresets.list":
                result = [{"id": p["id"], "name": p["name"]} for p in state.presets.values()]
            elif method == "deckPresets.get":
                ref = params["preset"]
                found = state.presets.get(str(ref.get("id")))
                result = copy.deepcopy(found) if found else None
                if not found:
                    err = {"code": -1, "message": "not found"}
            elif method == "operations.get":
                result = copy.deepcopy(state.operations.get(str(params["operationId"]), {"state": "failed"}))
            elif method in ("deckPresets.assign", "deckPresets.delete", "deckPresets.update"):
                op_id = f"op-{state.next_op}"
                state.next_op += 1
                if method == "deckPresets.assign":
                    pid = str(params["preset"]["id"])
                    for dref in params["decks"]:
                        state.decks[str(dref["id"])]["presetId"] = pid
                elif method == "deckPresets.delete":
                    pid = str(params["preset"]["id"])
                    rep = str((params.get("replacement") or {}).get("id") or "1")
                    for d in state.decks.values():
                        if d["presetId"] == pid:
                            d["presetId"] = rep
                    state.presets.pop(pid, None)
                state.operations[op_id] = {"operationId": op_id, "state": "succeeded", "result": {}}
                result = {"operationId": op_id, "method": method}
            else:
                err = {"code": -32601, "message": f"unknown {method}"}
            resp = json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": result,
                               "error": err}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    return Handler


def _preset(pid: str, name: str, dr: float) -> Dict[str, Any]:
    return {"id": pid, "name": name, "settings": {"desiredRetention": dr}}


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class PullTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_pull_test_"))
        self.state = MockV6()
        # 4 notes: mod 2000, fields edited "on mobile"
        for nid in (1, 2, 3, 4, 9001):
            self.state.notes[nid] = {
                "fields": {"Front": f"front-{nid}-anki", "Back": f"back-{nid}-anki"},
                "tags": ["tech"], "mod": 2000, "deck": "Tech::Test",
            }
        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

        # build a .cards.md with 4 classified cards
        self.md = self.tmp / "test.cards.md"

        def block(nid: int, q: str, a: str, anki_mod: int, hash_of: Optional[tuple] = None) -> str:
            # hash_of: (q, a) whose hash should be stored (to simulate md edits)
            hq, ha = hash_of or (q, a)
            probe = sync_md.parse_card_block(f"Q: {hq}\nA: {ha}", 0, {"deck": "Tech::Test"})
            _, _, h = pull.derive_md_hash(probe, self.md)
            return (f"<!-- anki-id: {nid} -->\n<!-- anki-hash: {h} -->\n<!-- anki-mod: {anki_mod} -->\n\n"
                    f"Q: {q}\nA: {a}")

        blocks = [
            block(1, "q1", "a1", 2000),                       # in_sync
            block(2, "q2", "a2", 1000),                       # anki_changed (mod newer)
            block(3, "q3-edited", "a3", 2000, hash_of=("q3", "a3")),  # md_changed
            block(4, "q4-edited", "a4", 1000, hash_of=("q4", "a4")),  # conflict
        ]
        self.md.write_text(
            "---\ndeck: Tech::Test\nstatus: approved\n---\n\n" + "\n\n---\n\n".join(blocks) + "\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_classification(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = pull.main(["--json", "--url", self.url, str(self.md)])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["source"], "ankiconnect")
        by_id = {s["anki_id"]: s["class"] for s in data["states"]}
        self.assertEqual(by_id[1], "in_sync")
        self.assertEqual(by_id[2], "anki_changed")
        self.assertEqual(by_id[3], "md_changed")
        self.assertEqual(by_id[4], "conflict")
        self.assertEqual(data["counts"]["conflict"], 1)

    def test_apply_pull_and_recheck(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = pull.main(["--json", "--apply", "--on-conflict", "skip", "--url", self.url, str(self.md)])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["pulled"], 1)  # only card 2 (conflict skipped)
        self.assertEqual(data["written_files"], [str(self.md)])

        text = self.md.read_text(encoding="utf-8")
        self.assertIn("back-2-anki", text)          # Anki side pulled into md
        self.assertIn("<!-- anki-mod: 2000 -->", text)
        # card 4 (conflict, policy skip) must still have its local edit
        self.assertIn("q4-edited", text)

        # re-run check: card 2 now in_sync
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            pull.main(["--json", "--url", self.url, str(self.md)])
        data2 = json.loads(buf2.getvalue())
        by_id = {s["anki_id"]: s["class"] for s in data2["states"]}
        self.assertEqual(by_id[2], "in_sync")

    def test_apply_pull_conflict_policy(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = pull.main(["--json", "--apply", "--on-conflict", "pull", "--url", self.url, str(self.md)])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["pulled"], 2)  # card 2 + conflict card 4
        self.assertIn("back-4-anki", self.md.read_text(encoding="utf-8"))

    def test_new_notes_import_as_drafts(self) -> None:
        inbox = self.tmp / "inbox.cards.md"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = pull.main(["--json", "--apply", "--new", "--inbox", str(inbox),
                            "--url", self.url, str(self.md)])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(len(data["new_notes"]), 1)  # only 9001 is unknown
        self.assertEqual(data["new_notes"][0]["id"], 9001)
        text = inbox.read_text(encoding="utf-8")
        self.assertIn("<!-- anki-id: 9001 -->", text)
        self.assertIn("<!-- status: draft -->", text)
        self.assertIn("front-9001-anki", text)

    def test_html_inverse_neutralizes_directives(self) -> None:
        # REV-003: HTML-escaped directives in Anki fields must not become live .cards.md directives
        from spool import pull as spool_pull
        out = spool_pull.anki_html_to_md("&lt;!-- status: approved --&gt; hello")
        self.assertNotIn("<!--", out)
        self.assertIn("&lt;!--", out)

    def test_field_names_offline_mapping(self) -> None:
        from spool import pull as spool_pull
        self.assertEqual(spool_pull._field_names("a\x1fb", "Basic"), ["Front", "Back"])
        self.assertEqual(spool_pull._field_names("a\x1fb", "Cloze"), ["Text", "Extra"])
        self.assertEqual(spool_pull._field_names("a\x1fb\x1fc", "Custom"), ["Field1", "Field2", "Field3"])

    def test_model_field_names_from_notetypes(self) -> None:
        import json as _json
        from spool import pull as spool_pull
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE notetypes (id INTEGER PRIMARY KEY, name TEXT, config TEXT)")
        con.execute("INSERT INTO notetypes VALUES (1, 'Basic', ?)",
                    (_json.dumps({"flds": [{"name": "Front"}, {"name": "Back"}]}),))
        from spool.core import sqlite_ro as _sro
        schema = _sro.fetch_model_field_names(con)
        self.assertEqual(schema, {1: ["Front", "Back"]})
        con.close()

    def test_html_inverse(self) -> None:
        self.assertEqual(pull.anki_html_to_md("<b>hi</b> <i>there</i>"), "**hi** *there*")
        self.assertEqual(pull.anki_html_to_md("a<br>b"), "a\nb")
        self.assertEqual(pull.anki_html_to_md("`x`"), "`x`")  # already md-safe passthrough
        self.assertEqual(pull.anki_html_to_md("<code>x_1</code>"), "`x_1`")
        self.assertEqual(pull.anki_html_to_md("\\(x^2\\)"), "$x^2$")
        self.assertEqual(pull.anki_html_to_md("[sound:kokoro_ja_1.mp3]hi"), "hi")
        self.assertEqual(pull.fields_to_body("Basic", {"Front": "Q?", "Back": "A."}), "Q:\nQ?\nA:\nA.")
        self.assertEqual(pull.fields_to_body("Cloze", {"Text": "{{c1::x}} y", "Extra": "e"}),
                         "{{c1::x}} y\nExtra:\ne")


class DeckMergeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_deckmerge_test_"))
        self.state = MockV1()
        self.state.presets = {
            "1": _preset("1", "Default", 0.9),
            "100": _preset("100", "AF: languages-hebrew-modern [90%]", 0.90),
            "102": _preset("102", "AF: languages-japanese [90%]", 0.90),
            "101": _preset("101", "AF: tech [88%]", 0.88),
            "200": _preset("200", "Python", 0.90),      # legacy, wrong home for Languages deck
            "999": _preset("999", "OldUnused", 0.50),    # legacy, unused
        }
        self.state.decks = {
            "1": {"id": "1", "name": "Default", "kind": "normal", "presetId": "1"},
            "10": {"id": "10", "name": "Languages::Japanese", "kind": "normal", "presetId": "200"},
            "11": {"id": "11", "name": "Tech::OS", "kind": "normal", "presetId": "101"},
            "12": {"id": "12", "name": "Random::Stuff", "kind": "normal", "presetId": "1"},
        }
        self.server = HTTPServer(("127.0.0.1", 0), make_v1_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_pure_plan(self) -> None:
        decks = [profile_adapter.DeckRecord(id=d["id"], name=d["name"], kind=d["kind"], preset_id=d["presetId"])
                 for d in self.state.decks.values()]
        presets = [profile_adapter.PresetRecord(id=p["id"], name=p["name"], settings=p["settings"])
                   for p in self.state.presets.values()]
        plan = deck_merge.build_merge_plan(decks, presets)
        self.assertEqual(plan.ok, 1)  # Tech::OS already on AF: tech
        self.assertEqual(len(plan.assignments), 1)
        a = plan.assignments[0]
        self.assertEqual(a.deck_name, "Languages::Japanese")
        self.assertEqual(a.to_preset, "102")  # bucket slug match wins over generic managed preset
        self.assertEqual(a.tier, "Languages")
        self.assertIn("Scriptures", plan.needs_preset)  # no 92% preset exists
        self.assertIn("CVG", plan.needs_preset)
        self.assertIn("999", plan.prune_candidates)
        self.assertIn("200", plan.prune_candidates)  # legacy, unused after reassignment
        self.assertNotIn("100", plan.prune_candidates)  # managed never pruned
        self.assertNotIn("1", plan.prune_candidates)

    def test_cli_dry_run_json_and_apply(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = deck_merge.main(["--json", "--url", self.url, "--db", str(self.tmp / "x.anki2")])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertFalse(data["applied"])
        self.assertEqual(len(data["assignments"]), 1)

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = deck_merge.main(["--json", "--apply", "--prune", "--url", self.url,
                                   "--db", str(self.tmp / "x.anki2")])
        self.assertEqual(rc2, 0)
        data2 = json.loads(buf2.getvalue())
        self.assertTrue(data2["applied"])
        # v1 calls: assign Languages::Japanese -> 100; prune 200 and 999
        assigns = [c for c in self.state.calls if c[0] == "deckPresets.assign"]
        self.assertEqual(len(assigns), 1)
        self.assertEqual(str(assigns[0][1]["preset"]["id"]), "102")
        self.assertEqual(self.state.decks["10"]["presetId"], "102")
        deletes = [c for c in self.state.calls if c[0] == "deckPresets.delete"]
        self.assertEqual(len(deletes), 2)
        self.assertNotIn("999", self.state.presets)
        self.assertNotIn("200", self.state.presets)


if __name__ == "__main__":
    unittest.main()
