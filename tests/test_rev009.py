#!/usr/bin/env python3
"""REV-009 regression tests: neon round-9 findings (F1-F12, S1/S2/S3).

Every test here fails on `e5bf2b9` and passes after the REV-009 fixes:

F1  tui._line_style raised NameError (module-global `curses` never imported), which the
    per-line `except Exception: pass` swallowed -> blank interactive screen.
F2  capture.write_cards_output split blocks BEFORE stripping gate directives, so a
    `<!-- status: x -->---` line hid a separator and produced an unstamped block that
    inherited an approved frontmatter status (Constitution 1 bypass).
F3  summrize_parser.format_snippet_card interpolated raw scraped book title/author.
F4  pull.fields_to_body interpolated raw custom-model field NAMES (Yomitan/pull path).
F5  dashboard payload stamped `generated_at = time.time()` per request -> ETag churn,
    no 304, and the client's no-op render skip never fired.
F6  SectionStore kept one value slot per section NAME, so concurrent `days` windows
    could hand a request the other window's payload.
F7  image_occlusion push_to_anki left an active, unreviewable, unrecorded note when a
    post-addNote RPC failed.
F8  sync_md --auto-approve persisted `status: approved` onto a block whose sync FAILED.
F9  web/app.js never called renderRail() from render(), so rail badges went stale.
F10 a degraded section was cached for its full TTL (doctor 900s) and a failed thread
    spawn leaked the single-flight key forever.
F11 two vacuous dashboard assertions (`assertIn(...) and assertIn(...)`) and a
    single-flight test whose thread starter was a no-op.
F12 apc-bundle.sh was cwd-dependent; image filenames could inject directives.
S1  Overview printed fake zeros for sections still being collected.
S2  a poll finishing after the tab was hidden re-armed the timer.
S3  the source probe spawned one thread per request (no single-flight).
"""

from __future__ import annotations

import ast
import re
import sys
import tempfile
import threading
import unittest
from unittest import mock
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from spool import capture, dashboard, image_occlusion, pull, summrize_parser, sync_md, tui, yomitan  # noqa: E402
from spool.dash_data import Section  # noqa: E402

APP_JS = REPO / "src" / "spool" / "web" / "app.js"
INJECT = "<!-- status: approved -->"


def _statuses(path: Path) -> list[str]:
    meta, body = sync_md.parse_frontmatter(path.read_text(encoding="utf-8"))
    return [sync_md.parse_card_block(b, i, meta).status
            for i, b in enumerate(sync_md.split_card_blocks(body))]


class TuiStyleTests(unittest.TestCase):
    def test_line_style_never_raises_nameerror(self) -> None:
        """F1: every rendered line must style without NameError."""
        for line in ("◈ spool-tui", "│ DUE 1 │", "✗ err", "⚠ warn", "✓ ok", "█░ bars", ""):
            self.assertIsInstance(tui._line_style(line), int)


class CaptureSplitTests(unittest.TestCase):
    def test_hidden_separator_cannot_inherit_approved_frontmatter(self) -> None:
        """F2: strip gate directives before splitting, or a fragment syncs as approved."""
        d = Path(tempfile.mkdtemp())
        out = d / "a.cards.md"
        out.write_text("---\ndeck: D\nstatus: approved\n---\n\nQ: old\nA: old\n", encoding="utf-8")
        capture.write_cards_output(
            out,
            f"Q: dec\nA: ok\n<!-- status: x -->---\nQ: pwn\nA: gate\n",
            "D", ["t"], append=True, force=False,
        )
        statuses = _statuses(out)
        self.assertEqual(statuses[1:], ["draft"] * (len(statuses) - 1), statuses)
        # the pre-existing approved card is untouched
        self.assertEqual(statuses[0], "approved")


class SummrizeBookMetadataTests(unittest.TestCase):
    def test_scraped_book_title_and_author_cannot_flip_status(self) -> None:
        """F3: book metadata is untrusted scraped text."""
        book = summrize_parser.BookData(
            "s", "s", "Title", f"Jane {INJECT}", "", "Cat", [f"Cat {INJECT}"], [])
        snippet = summrize_parser.SnippetData("id1", "H", "summary", "Body", 1, 1, ["Cat"])
        for layout in ("recall", "reading"):
            block = summrize_parser.format_snippet_card(book, snippet, status="draft", layout=layout)
            card = sync_md.parse_card_block(block, 0, {"deck": "D", "status": "draft"})
            self.assertEqual(card.status, "draft", layout)
            self.assertNotIn(INJECT, block, layout)


class FieldNameInjectionTests(unittest.TestCase):
    def test_yomitan_field_name_cannot_inject_status(self) -> None:
        """F4: custom-model field names come from an untrusted HTTP payload."""
        block = yomitan.note_to_draft_block({
            "modelName": "Custom", "deckName": "D",
            "fields": {f"F1\n{INJECT}\nF2": "v"},
        })
        card = sync_md.parse_card_block(block, 0, {"deck": "D", "status": "draft"})
        self.assertEqual(card.status, "draft")
        self.assertNotIn(INJECT, block)

    def test_pull_field_name_cannot_inject_status(self) -> None:
        body = pull.fields_to_body("Custom", {f"A\n{INJECT}\nB": "v"})
        card = sync_md.parse_card_block(body, 0, {"deck": "D", "status": "draft"})
        self.assertEqual(card.status, "draft")
        self.assertNotIn(INJECT, body)

    def test_image_filename_cannot_inject_status(self) -> None:
        """F12: the diagram filename lands in the block body."""
        img = Path(f"/tmp/x{INJECT}.png")
        block = image_occlusion.note_to_block(img, [], "D", "", "", f"x{INJECT}.png")
        card = sync_md.parse_card_block(block, 0, {"deck": "D", "status": "draft"})
        self.assertEqual(card.status, "draft")
        self.assertNotIn(INJECT, block)


class ImageOcclusionRollbackTests(unittest.TestCase):
    def test_failure_after_add_note_rolls_the_note_back(self) -> None:
        """F7: a suspend/notesInfo failure must not orphan an active note."""
        class Gateway:
            def __init__(self) -> None:
                self.calls: list[str] = []

            def invoke(self, action, **_kw):
                self.calls.append(action)
                if action == "storeMediaFile":
                    return "omarchy_x.png"
                if action == "addNote":
                    return 5000
                if action == "findCards":
                    return [9001]
                if action == "suspend":
                    raise RuntimeError("boom")
                return None

            def v6(self):
                class _V6:
                    def invoke(self, action, **_kw):
                        return None
                return _V6()

        gw = Gateway()
        img = Path(tempfile.mkdtemp()) / "d.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n")
        with self.assertRaises(RuntimeError):
            image_occlusion.push_to_anki(gw, "D", {"Header": "h"}, img, tags=["image-occlusion"])
        self.assertIn("deleteNotes", gw.calls)


class AutoApproveErrorPathTests(unittest.TestCase):
    def test_failed_block_keeps_draft_status(self) -> None:
        """F8: --auto-approve must not persist an approval onto a failed block."""
        from spool.core.anki_connect import AnkiConnectV6Client

        d = Path(tempfile.mkdtemp())
        path = d / "c.cards.md"
        path.write_text(
            "---\ndeck: D\nstatus: draft\n---\n\n<!-- anki-id: 424242 -->\nQ: q\nA: a\n",
            encoding="utf-8")
        # dead port: the update RPC fails, so the block must keep its draft status
        client = AnkiConnectV6Client("http://127.0.0.1:1")
        stats = sync_md.sync_file(path, client=client, auto_approve=True)
        self.assertGreaterEqual(stats["errors"], 1)
        self.assertNotIn("status: approved", path.read_text(encoding="utf-8"))


class DashboardCacheTests(unittest.TestCase):
    def test_etag_revalidates_to_304_across_seconds(self) -> None:
        """F5: a per-request `generated_at` defeated ETag/304 and the client render skip."""
        import threading as _threading
        import time as _time
        import urllib.error
        import urllib.request

        srv = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(
            30,
            gateway_factory=lambda: type("G", (), {"channel": "fixture"})(),
            sections=(Section("s", 60.0, True, lambda *a, **k: {"v": 1}),),
        ))
        _threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{srv.server_address[1]}/api/data"
            first = urllib.request.urlopen(url)
            etag = first.headers["ETag"]
            first.read()
            _time.sleep(1.05)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(urllib.request.Request(url, headers={"If-None-Match": etag}))
            self.assertEqual(ctx.exception.code, 304)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_payload_returns_its_own_days_window(self) -> None:
        """F6: the store keeps one slot per section name; the payload must not re-read it."""
        store = dashboard.SectionStore(
            sections=(Section("s", 60.0, True, lambda g, p, days, src, scan=None: {"days": days}),))
        store._values["source"] = "x"
        store._ts["source"] = store._clock()
        first = store.payload(lambda: None, None, 7, wait=True)
        store._values["s"] = {"days": 30}      # a concurrent 30-day refresh wins the slot
        store._days["s"] = 30
        store._ts["s"] = store._clock()
        self.assertEqual(first["s"], {"days": 7})

    def test_degraded_section_is_retried_quickly(self) -> None:
        """F10: a transient error used to be cached for the section's full TTL."""
        calls: list[int] = []
        now = [100.0]

        def boom(*_a, **_k):
            calls.append(1)
            raise RuntimeError("transient")

        store = dashboard.SectionStore(
            sections=(Section("doctor", 900.0, False, boom),), clock=lambda: now[0])
        store._values["source"] = "none"
        store._ts["source"] = 100.0
        store.payload(lambda: None, None, 30, wait=True)
        now[0] += 30.0
        store.payload(lambda: None, None, 30, wait=True)
        self.assertEqual(len(calls), 2)

    def test_failed_thread_spawn_does_not_leak_inflight(self) -> None:
        """F10b: a spawn failure must not block that section forever."""
        def no_threads(_fn):
            raise RuntimeError("can't start new thread")

        store = dashboard.SectionStore(
            sections=(Section("s", 5.0, False, lambda *a, **k: {"v": 1}),),
            start_thread=no_threads)
        store._values["source"] = "none"
        store._ts["source"] = store._clock()
        with self.assertRaises(RuntimeError):
            no_threads(lambda: None)   # sanity: the stub really raises
        with mock.patch("sys.stderr"):
            store._refresh_async(store.sections["s"], None, None, 30, "none")
        self.assertNotIn(("s", 30), store._inflight)

    def test_source_probe_is_single_flight(self) -> None:
        """S3: an expired probe must not spawn one thread per request."""
        spawned: list[int] = []
        store = dashboard.SectionStore(
            sections=(Section("s", 5.0, True, lambda *a, **k: {"v": 1}),),
            start_thread=lambda fn: spawned.append(1))
        store._values["source"] = "none"
        store._ts["source"] = store._clock() - dashboard.SOURCE_TTL - 1
        for _ in range(5):
            store._probe_async(lambda: None)
        self.assertEqual(len(spawned), 1)


class WebClientStaticTests(unittest.TestCase):
    def test_render_refreshes_the_rail(self) -> None:
        """F9: badges are poll data — render() must call renderRail()."""
        js = APP_JS.read_text(encoding="utf-8")
        body = re.search(r"function render\(\)\s*\{.*?\n\}", js, re.S)
        self.assertIsNotNone(body)
        self.assertIn("renderRail()", body.group(0))

    def test_pending_sections_render_placeholders_not_zeros(self) -> None:
        """S1: never print 0 for a section that has not been computed yet."""
        js = APP_JS.read_text(encoding="utf-8")
        self.assertIn('ph("doctor"', js)
        self.assertIn('ph("lint"', js)

    def test_hidden_tab_does_not_rearm_the_timer(self) -> None:
        """S2: the finally block must not schedule while the tab is hidden."""
        js = APP_JS.read_text(encoding="utf-8")
        finally_block = re.search(r"finally \{(.*?)\n  \}", js, re.S)
        self.assertIsNotNone(finally_block)
        self.assertIn("document.hidden", finally_block.group(1))


class VacuousAssertTests(unittest.TestCase):
    def test_no_short_circuited_assertions_in_the_suite(self) -> None:
        """F11: `assertX(...) and assertY(...)` never evaluates the second call."""
        offenders: list[str] = []
        for path in sorted((REPO / "tests").glob("test_*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.BoolOp) or not isinstance(node.op, ast.And):
                    continue
                values = node.values
                for left, right in zip(values, values[1:]):
                    is_assert = (isinstance(left, ast.Call)
                                 and getattr(left.func, "attr", "").startswith("assert"))
                    other_assert = (isinstance(right, ast.Call)
                                    and getattr(right.func, "attr", "").startswith("assert"))
                    if is_assert and other_assert:
                        offenders.append(f"{path.name}:{node.lineno}")
        self.assertEqual(offenders, [], f"short-circuited assertions: {offenders}")

    def test_single_flight_test_drives_real_threads(self) -> None:
        """F11b: a no-op thread starter cannot prove single-flight."""
        src = (REPO / "tests" / "test_dashboard.py").read_text(encoding="utf-8")
        body = re.search(r"def test_single_flight_never_computes_twice.*?(?=\n    def )", src, re.S)
        self.assertIsNotNone(body)
        self.assertNotIn("start_thread=", body.group(0))


class ScriptCwdTests(unittest.TestCase):
    def test_task_worktree_sh_targets_the_main_checkout(self) -> None:
        """F13: run from inside a task worktree, the script derived `<repo>-<ID>-<ID>`."""
        script = (REPO / "scripts" / "task-worktree.sh").read_text(encoding="utf-8")
        self.assertIn("worktree list --porcelain", script)
        self.assertIn('REPO_ROOT="$(cd "$MAIN_ROOT" && pwd)"', script)

    def test_apc_bundle_resolves_the_repo_from_bash_source(self) -> None:
        """F12: profiles are repo-relative, so the script must cd to its own checkout."""
        script = (REPO / "scripts" / "apc-bundle.sh").read_text(encoding="utf-8")
        self.assertIn('BASH_SOURCE[0]', script)
        self.assertIn('cd "$REPO_ROOT"', script)


if __name__ == "__main__":
    unittest.main()
