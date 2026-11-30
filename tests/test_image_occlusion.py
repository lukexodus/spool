#!/usr/bin/env python3
"""Offline unittest suite for FUT-002: spool-image-occlusion. Hermetic: fake PNG
bytes, mocked tesseract runner, mock AnkiConnect v6 for --to-anki."""

from __future__ import annotations

import io
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import image_occlusion as io_mod
from spool import sync_md


def make_png(path: Path, w: int = 400, h: int = 200) -> None:
    # minimal PNG header with IHDR (content irrelevant — we never decode it)
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    ihdr = struct.pack(">I", 13) + b"IHDR" + ihdr_data
    import zlib
    ihdr += struct.pack(">I", zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF)
    path.write_bytes(sig + ihdr + b"\x00" * 32)


SAMPLE_TSV = """level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext
5\t1\t1\t1\t1\t1\t10\t20\t60\t18\t95.0\tRaft
5\t1\t1\t1\t1\t2\t75\t22\t50\t16\t92.0\tLeader
5\t1\t1\t1\t2\t1\t10\t50\t30\t14\t88.0\tthe
5\t1\t1\t1\t3\t1\t10\t80\t40\t16\t90.0\tElection
5\t1\t1\t1\t3\t2\t55\t82\t30\t14\t70.0\tof
5\t1\t1\t1\t3\t3\t90\t80\t60\t16\t97.0\tTimeout
5\t1\t2\t1\t1\t1\t200\t100\t20\t10\t30.0\tab
"""


class MockV6:
    def __init__(self) -> None:
        self.notes: Dict[int, Dict[str, Any]] = {}
        self.media: Dict[str, str] = {}
        self.suspended: List[int] = []
        self.next_id = 5000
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
            elif action == "storeMediaFile":
                state.media[params["filename"]] = params["data"]
                result = params["filename"]
            elif action == "createDeck":
                result = 1
            elif action == "addNote":
                nid = state.next_id
                state.next_id += 1
                state.notes[nid] = params["note"]
                result = nid
            elif action == "findCards":
                nid = int(params["query"].split(":", 1)[1])
                result = [nid * 10] if nid in state.notes else []
            elif action == "suspend":
                state.suspended.extend(int(c) for c in params["cards"])
                result = True
            elif action == "notesInfo":
                res = []
                for nid in params["notes"]:
                    if nid in state.notes:
                        res.append({"noteId": nid, "mod": 1700000000, "tags": state.notes[nid]["tags"]})
                    else:
                        res.append({})
                result = res
            else:
                error = f"unsupported: {action}"
            resp = json.dumps({"result": result, "error": error}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

    return Handler


class ImageOcclusionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_io_test_"))
        self.img = self.tmp / "diagram.png"
        make_png(self.img, 400, 200)
        self.state = MockV6()
        self.server = HTTPServer(("127.0.0.1", 0), make_v6_handler(self.state))
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _fake_runner(self, tsv: str):
        def runner(cmd, **kwargs):
            return subprocess.CompletedProcess(cmd, 0, stdout=tsv, stderr="")
        return runner

    def test_image_size_png(self) -> None:
        self.assertEqual(io_mod.image_size(self.img), (400, 200))

    def test_tsv_parse_and_merge(self) -> None:
        words = [(b, t) for b, t, c in io_mod.parse_tesseract_tsv(SAMPLE_TSV)]
        # "of" (len 2) and "ab" (conf 30) are dropped at parse
        self.assertEqual(len(words), 5)
        meaningful = [(b, t) for b, t in words if io_mod.is_meaningful(t)]
        texts = [t for _, t in meaningful]
        self.assertEqual(sorted(texts), ["Election", "Leader", "Raft", "Timeout"])
        self.assertNotIn("the", texts)   # stopword filtered
        boxes = io_mod.merge_line_boxes(meaningful)
        # "Raft Leader" and "Election Timeout" each merge into one label box
        self.assertEqual(len(boxes), 2)
        self.assertTrue(any(b[2] > 100 for b in boxes), boxes)

    def test_build_shapes_relative_and_capped(self) -> None:
        boxes = [(10, 20, 110, 20), (10, 80, 140, 18), (0, 0, 4000, 4000)]
        shapes = io_mod.build_shapes(boxes, 400, 200, max_masks=2)
        self.assertEqual(len(shapes), 2)  # capped
        xs = {(s["x"], s["w"]) for s in shapes}
        # reading order: y=0 box first; the y=20 box is in the set
        self.assertIn((10 / 400, 110 / 400), xs)
        # reading order: y=0 box first, y=20 box second (y=80 dropped by the cap)
        self.assertAlmostEqual(shapes[0]["y"], 0.0)
        self.assertAlmostEqual(shapes[1]["y"], 20 / 200)

    def test_cli_dry_run_json_with_fake_ocr(self) -> None:
        import unittest.mock as mock
        with mock.patch.object(io_mod, "run_tesseract_tsv", return_value=SAMPLE_TSV):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = io_mod.main([str(self.img), "--dry-run", "--json", "--deck", "Tech::OS"])
        self.assertEqual(rc, 0)
        d = json.loads(buf.getvalue())
        self.assertEqual(d["mask_source"], "ocr:eng")
        self.assertEqual(d["masks"], 2)
        self.assertFalse(d["dry_run"] is False)
        self.assertNotIn("written", d)

    def test_cli_writes_md_block_and_to_anki(self) -> None:
        import unittest.mock as mock
        out = self.tmp / "diagram.cards.md"
        with mock.patch.object(io_mod, "run_tesseract_tsv", return_value=SAMPLE_TSV):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = io_mod.main([str(self.img), "--out", str(out), "--to-anki",
                                  "--deck", "Tech::OS", "--url", self.url, "--json"])
        self.assertEqual(rc, 0)
        d = json.loads(buf.getvalue())
        self.assertEqual(d["written"], str(out))
        self.assertEqual(d["anki"]["note_id"], 5000)
        text = out.read_text(encoding="utf-8")
        self.assertIn("<!-- model: Image Occlusion -->", text)
        self.assertIn("<!-- occlusions: [", text)
        self.assertIn("<!-- anki-id: 5000 -->", text)
        self.assertIn("Image: ![diagram](diagram.png)", text)
        # Anki side: raw JSON in Occlusion field, suspended + tagged
        note = self.state.notes[5000]
        self.assertEqual(note["modelName"], "Image Occlusion")
        occl = json.loads(note["fields"]["Occlusion"])  # must parse as raw JSON
        self.assertEqual(len(occl), 2)
        self.assertNotIn("&quot;", note["fields"]["Occlusion"])
        self.assertIn('src="omarchy_', note["fields"]["Image"])  # REV-006: unified media prefix
        self.assertIn("ai-draft", note["tags"])
        self.assertEqual(self.state.suspended, [50000])

    def test_sync_md_passes_occlusions_raw(self) -> None:
        shapes = [{"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.1}]
        raw_block = (
            "<!-- model: Image Occlusion -->\n"
            f"<!-- occlusions: {json.dumps(shapes, separators=(',', ':'))} -->\n\n"
            "Image: ![d](d.png)\nHeader: h\n"
        )
        card = sync_md.parse_card_block(raw_block, 0, {"deck": "Tech::OS"})
        self.assertIsNotNone(card.occlusions)
        model, fields = sync_md.extract_fields(card, self.tmp, None, dry_run=True)
        self.assertEqual(model, "Image Occlusion")
        self.assertEqual(fields["Occlusion"], json.dumps(shapes, separators=(",", ":")))
        self.assertNotIn("&quot;", fields["Occlusion"])
        self.assertIn("<img", fields["Image"])

    def test_manual_boxes(self) -> None:
        spec = self.tmp / "boxes.txt"
        spec.write_text("10 20 100 20\n# comment\n50 60 80 15\n", encoding="utf-8")
        boxes = io_mod.parse_manual_boxes(spec.read_text(encoding="utf-8"))
        self.assertEqual(boxes, [(10, 20, 100, 20), (50, 60, 80, 15)])
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = io_mod.main([str(self.img), "--manual", str(spec), "--dry-run", "--json"])
        self.assertEqual(rc, 0)
        d = json.loads(buf.getvalue())
        self.assertEqual(d["mask_source"], "manual")
        self.assertEqual(d["masks"], 2)


if __name__ == "__main__":
    unittest.main()
