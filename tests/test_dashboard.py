#!/usr/bin/env python3
"""Offline tests for DASH-001: dash_data aggregation, dashboard HTTP server, tui renderers.
Hermetic: fixture SQLite DB + ephemeral HTTP server; curses itself is not driven
(the render functions are pure and tested directly)."""

from __future__ import annotations

import io
import json
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import dash_data, dashboard, tui
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths


def build_db(path: Path) -> None:
    now = int(time.time())
    crt = now - 40 * 86400
    days = (now - crt) // 86400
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
    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (crt,))
    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::Japanese')")
    con.execute("INSERT INTO decks (id, name) VALUES (2, 'Tech::OS')")
    con.execute("INSERT INTO models (id, name) VALUES (1, 'Basic')")
    con.execute("INSERT INTO notes VALUES (101, 1, ?, ' leech ', '猫\\x1fcat')", (now - 5,))
    con.execute("INSERT INTO notes VALUES (102, 1, ?, '', 'ASLR\\x1frandomizes')", (now - 4,))
    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 5, 8, 5, 2)", (days,))
    con.execute("INSERT INTO cards VALUES (2, 102, 2, 2, ?, 9, 4, 0, 2)", (days + 1,))
    con.execute("INSERT INTO cards VALUES (3, 102, 2, 0, ?, 0, 0, 0, 0)", (days,))
    for i in range(30):
        ease = 1 if i < 6 else 3  # 20% again rate
        con.execute("INSERT INTO revlog VALUES (?, 2, ?, 9, 1, 2500, 5000, 1)",
                    (now * 1000 - i * 3600 * 1000 - 500000, ease))
    con.commit()
    con.close()


class DashDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_dash_test_"))
        self.db = self.tmp / "collection.anki2"
        build_db(self.db)
        # scan roots with one draft + one approved-unsynced card
        self.scan = self.tmp / "scan"
        self.scan.mkdir()
        (self.scan / "a.cards.md").write_text(
            "---\ndeck: Tech::OS\nstatus: approved\n---\n\n<!-- status: draft -->\nQ: draft q?\nA: draft a\n\n---\n\nQ: unsynced?\nA: yes\n",
            encoding="utf-8",
        )
        import dataclasses
        self.paths = dataclasses.replace(default_paths(), scan_roots=[self.scan],
                                         flashcards_root=self.scan, collection_db=self.db)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _gw(self) -> AnkiGateway:
        return AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)

    def test_collect_dashboard_payload(self) -> None:
        d = dash_data.collect_dashboard(self._gw(), self.paths, days=30)
        self.assertEqual(d["source"], "sqlite-ro")
        self.assertEqual(d["scheduler"], "fsrs")
        self.assertIn("Languages", d["tiers"])
        self.assertEqual(d["nudge"]["due"], 1)
        self.assertTrue(any(l["note_id"] == 101 for l in d["nudge"]["leeches"]))
        self.assertEqual(d["stats"]["total_cards"], 3)
        rows = {r["deck"]: r for r in d["stats"]["deck_retention"]}
        self.assertAlmostEqual(rows["Tech::OS"]["retention"], 24 / 30)
        self.assertEqual(d["drafts"]["drafts"], 1)
        self.assertEqual(d["drafts"]["unsynced_approved"], 1)
        self.assertEqual(d["doctor"]["counts"].get("fail", 0), 0)  # fixture has fsrs+db
        self.assertGreaterEqual(d["lint"]["cards"], 2)
        # JSON-serializable
        json.dumps(d)

    def test_tui_renderers(self) -> None:
        d = dash_data.collect_dashboard(self._gw(), self.paths, days=30)
        for view in tui.VIEWS:
            lines = tui.render_view(view, d, 110)
            self.assertTrue(any("spool-tui" in l for l in lines[:1]), view)
            self.assertGreater(len(lines), 3, view)
        overview = "\n".join(tui.render_view("overview", d, 110))
        self.assertIn("DUE 1", overview)
        self.assertIn("Languages::Japanese", overview)
        decks = "\n".join(tui.render_view("decks", d, 110))
        self.assertIn("RET", decks)
        leeches = "\n".join(tui.render_view("leeches", d, 110))
        self.assertIn("101", leeches)
        # LEARNING-CONSTITUTION alignment: leech framed as design bug + triage path; drafts gated behind human approval
        self.assertIn("Law 5", leeches)
        self.assertIn("spool-leech-doctor", leeches)
        drafts = "\n".join(tui.render_view("drafts", d, 110))
        self.assertIn("spool-triage", drafts)
        # REV-002: degraded sections surface as error lines
        d2 = dict(d); d2["lint"] = {"error": "boom", "counts": {"error": 0, "warn": 0}, "top": []}
        self.assertIn("! lint: boom", "\n".join(tui.render_view("lint", d2, 110)))

    def test_tui_print_headless(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = tui.main(["--print", "--screen", "overview"], paths=self.paths,
                          gateway_factory=lambda pp: AnkiGateway(paths=pp, base_url="http://127.0.0.1:1", live_timeout=0.2))  # REV-002: fully hermetic
        self.assertEqual(rc, 0)
        self.assertIn("spool-tui", buf.getvalue())


class TuiVisualTests(unittest.TestCase):
    """FUT-017: loom-grade visual layer — box-drawing panels, unicode bars,
    sparklines, status glyphs, tab bar, footer. Pure renderers only (no curses
    needed); ANSI escapes must never appear in rendered lines."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_tui_visual_"))
        self.db = self.tmp / "collection.anki2"
        build_db(self.db)
        scan = self.tmp / "scan"
        scan.mkdir()
        (scan / "a.cards.md").write_text(
            "---\ndeck: Tech::OS\nstatus: approved\n---\n\n<!-- status: draft -->\nQ: draft q?\nA: draft a\n",
            encoding="utf-8",
        )
        import dataclasses
        self.paths = dataclasses.replace(default_paths(), scan_roots=[scan],
                                         flashcards_root=scan, collection_db=self.db)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _d(self) -> dict:
        gw = AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
        return dash_data.collect_dashboard(gw, self.paths, days=30)

    def test_non_blocking_frame_says_collecting(self) -> None:
        """FUT-021: a cold TUI frame renders from the cache and names what is still coming
        instead of blocking on the full collection (measured 91s for --print on live Anki)."""
        import io
        from contextlib import redirect_stdout
        gw = AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
        buf = io.StringIO()
        started = time.perf_counter()
        with redirect_stdout(buf):
            rc = tui.main(["--print", "--no-wait", "--screen", "leeches"],
                          paths=self.paths, gateway_factory=lambda paths: gw)
        first_frame_ms = (time.perf_counter() - started) * 1000
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        self.assertIn("collecting", out)
        self.assertIn("spool-tui", out.splitlines()[0])
        self.assertLess(first_frame_ms, 2000, f"first frame took {first_frame_ms:.0f}ms")

    def test_complete_print_frame_never_says_collecting(self) -> None:
        gw = AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1", live_timeout=0.2)
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = tui.main(["--print", "--screen", "overview"],
                          paths=self.paths, gateway_factory=lambda paths: gw)
        self.assertEqual(rc, 0)
        self.assertNotIn("collecting", buf.getvalue())

    def test_panels_bars_sparklines_tabs_footer(self) -> None:
        d = self._d()
        for view in tui.VIEWS:
            lines = tui.render_view(view, d, 110)
            text = "\n".join(lines)
            self.assertNotIn("\x1b", text, f"ANSI escapes leaked into {view}")  # color is shell-only
            self.assertIn("spool-tui", lines[0], view)
        overview = tui.render_view("overview", d, 110)
        text = "\n".join(overview)
        # REV-009 (F11): these were `assertIn(...) and assertIn(...)` — the `and`
        # short-circuited on the first call's None, so └ and ░ were never checked
        self.assertIn("┌", text)  # boxed panels
        self.assertIn("└", text)
        self.assertIn("█", text)  # unicode bars
        self.assertIn("░", text)
        self.assertIn("▁", text)                               # sparkline alphabet
        self.assertIn("[1 overview]", text)                    # active tab highlighted
        for v in tui.VIEWS:
            self.assertIn(v, overview[1])                       # tab bar lists every view
        self.assertIn("keys: 1-7 views", text)                 # footer keys bar

    def test_status_glyphs_and_degradation_lines(self) -> None:
        d = self._d()
        doctor = "\n".join(tui.render_view("doctor", d, 110))
        self.assertIn("✓", doctor)
        self.assertIn("⚠", doctor)   # summary row always carries the glyph
        decks = "\n".join(tui.render_view("decks", d, 110))
        self.assertIn("RETENTION VS TIER", decks)
        self.assertIn("█", decks)     # tier bars
        lint = "\n".join(tui.render_view("lint", d, 110))
        self.assertTrue("✗" in lint or "⚠" in lint)
        # REV-001 contract kept: degradation lines lead the body, before panels
        d2 = dict(d)
        d2["lint"] = {"error": "boom", "counts": {"error": 0, "warn": 0}, "top": []}
        lint2 = tui.render_view("lint", d2, 110)
        self.assertIn("! lint: boom", "\n".join(lint2))
        self.assertTrue(lint2[3].lstrip().startswith("!"), "degradation line must lead the body")

    def test_narrow_terminal_stacks_panels(self) -> None:
        d = self._d()
        lines = tui.render_view("overview", d, 70)   # below side-by-side threshold
        self.assertTrue(all(len(l.rstrip()) <= 70 for l in lines))  # nothing overflows width
        self.assertIn("┌─ NOW", "\n".join(lines))


class DashboardServerTests(unittest.TestCase):
    def setUp(self) -> None:
        import dataclasses
        self.tmp = Path(tempfile.mkdtemp(prefix="spool_dash_http_test_"))
        self.db = self.tmp / "collection.anki2"
        build_db(self.db)
        scan = self.tmp / "scan"
        scan.mkdir()
        (scan / "a.cards.md").write_text("---\ndeck: Tech::OS\nstatus: approved\n---\n\nQ: x?\nA: y\n", encoding="utf-8")
        self.paths = dataclasses.replace(default_paths(), scan_roots=[scan],
                                         flashcards_root=scan, collection_db=self.db)
        # REV-001: hermetic handler — fixture paths + dead-end gateway, no real Anki/vault reads
        self.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(
            30, paths=self.paths,
            gateway_factory=lambda: AnkiGateway(paths=self.paths, base_url="http://127.0.0.1:1",
                                                live_timeout=0.2)))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_index_and_api(self) -> None:
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as r:
            html = r.read().decode()
        self.assertIn("spool dashboard", html)
        self.assertIn("/app.js", html)  # assets are external files now, not inline
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/app.js", timeout=5) as r:
            js = r.read().decode()
        self.assertIn("/api/data", js)
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=5) as r:
            self.assertEqual(json.loads(r.read().decode())["ok"], True)
        # /api/data now served from the fixture (hermetic); assert structure + fixture values
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/data", timeout=10) as r:
            # FUT-019: the payload revalidates instead of being uncacheable; the complete
            # path (no fast=1) still returns every section.
            self.assertEqual(r.headers.get("Cache-Control"), "no-cache")
            self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertTrue(r.headers.get("ETag"), "ETag missing")
            self.assertIn("total;dur=", r.headers.get("Server-Timing") or "")
            self.assertEqual(r.headers.get("X-Cache"), "miss")   # first request computes
            d = json.loads(r.read().decode())
            self.assertEqual(d["pending"], [])                   # complete payload
        for key in ("source", "nudge", "stats", "doctor", "lint", "drafts", "tiers"):
            self.assertIn(key, d)
        self.assertEqual(d["source"], "sqlite-ro")
        self.assertEqual(d["stats"]["total_cards"], 3)
        # REV-001/002: ?days= query is honored / clamped / falls back — assert the value, not just 200
        for q, want in (("?days=1", 1), ("?days=99999", 3650), ("?days=abc", 30), ("", 30)):
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/data{q}", timeout=10) as r:
                self.assertEqual(r.status, 200, q)
                d2 = json.loads(r.read().decode())
                self.assertEqual(d2["nudge"]["window_days"], want, q)
        # REV-001: exact route matching — /api/datafoo is a static 404, not the API
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/datafoo", timeout=5)
            self.fail("expected 404")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 404)
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{self.port}/nope", timeout=5)
            self.fail("expected 404")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 404)


class WebAssetTests(unittest.TestCase):
    """DASH-003: static web/ serving, traversal guard, asset hygiene, packaging."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30))
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _get(self, path: str):
        return urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5)

    def test_static_assets_served(self) -> None:
        with self._get("/") as r:
            html = r.read().decode()
            self.assertEqual(r.status, 200)
            self.assertIn("text/html", r.headers["Content-Type"])
        self.assertIn("/styles.css", html)
        self.assertIn("/assets/brand/logo-dark.svg", html)
        self.assertIn("/assets/brand/favicon-light.svg", html)
        with self._get("/styles.css") as r:
            self.assertIn("text/css", r.headers["Content-Type"])
            self.assertIn("--accent", r.read().decode())
        with self._get("/app.js") as r:
            self.assertIn("text/javascript", r.headers["Content-Type"])
        with self._get("/assets/brand/logo-dark.svg") as r:
            self.assertIn("image/svg+xml", r.headers["Content-Type"])
        with self._get("/favicon.ico") as r:
            self.assertIn("image/svg+xml", r.headers["Content-Type"])
        with self._get("/assets/brand/glyphs.svg") as r:
            self.assertIn("i-overview", r.read().decode())
        # DASH-004 (neon round 7): Pack A sprite + Pack D illustrations are served too
        with self._get("/assets/icons/tools.svg") as r:
            body = r.read().decode()
            self.assertIn("image/svg+xml", r.headers["Content-Type"])
            self.assertIn('id="t-wrench"', body)
        with self._get("/assets/icons/empty-drafts-dark.svg") as r:
            self.assertIn("image/svg+xml", r.headers["Content-Type"])
        with self._get("/assets/brand/icon-light.svg") as r:
            self.assertIn("image/svg+xml", r.headers["Content-Type"])

    def test_path_traversal_blocked(self) -> None:
        import http.client
        for raw in ("/../pyproject.toml", "/%2e%2e/pyproject.toml",
                    "/assets/..%2f..%2fspool%2fdashboard.py", "/../../etc/passwd",
                    "/assets/brand/../../../pyproject.toml", "/index.html%00",
                    "/%00", "/assets/brand/%00logo.svg"):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            c.request("GET", raw)
            r = c.getresponse()
            body = r.read().decode(errors="replace")
            c.close()
            self.assertEqual(r.status, 404, raw)
            self.assertNotIn("build-system", body)
            self.assertNotIn("root:", body)

    def test_no_remote_urls_in_assets(self) -> None:
        web = dashboard.WEB_DIR
        self.assertTrue(web.is_dir(), "web/ assets must ship next to dashboard.py")
        repo = Path(__file__).resolve().parent.parent
        # DASH-004 (neon round 7): scan SVGs outside web/ too — the Pack B widget
        # icons in omarchy/local.anki/ are loaded by the bar widget, not the page
        svg_files = [f for f in web.rglob("*.svg") if f.is_file()]
        svg_files += sorted((repo / "omarchy" / "local.anki").glob("*.svg"))
        self.assertTrue(svg_files)
        for f in svg_files:
            text = f.read_text(encoding="utf-8", errors="replace")
            # xmlns namespace is required and local; strip it, then forbid ANY remote ref
            scan = text.replace('xmlns="http://www.w3.org/2000/svg"', "").replace("xmlns:xlink=\"http://www.w3.org/1999/xlink\"", "")
            self.assertNotRegex(scan, r'(?i)https?://', str(f))
            self.assertNotRegex(scan, r'(?i)(?:xlink:)?href\s*=\s*["\']?//', str(f))  # protocol-relative
            self.assertNotRegex(scan, r'(?i)<script', str(f))
            self.assertNotRegex(scan, r'(?i)\son\w+\s*=', str(f))       # inline event handlers
            self.assertNotRegex(scan, r'(?i)<image\b', str(f))
            self.assertNotRegex(scan, r'(?i)url\(\s*["\']?https?', str(f))
            # roadmap rule 1: no text/foreignObject/style in icons; rule 2: never loom's vermilion
            self.assertNotRegex(scan, r'(?i)<text\b', str(f))
            self.assertNotRegex(scan, r'(?i)<foreignobject\b', str(f))
            self.assertNotRegex(scan, r'(?i)<style\b', str(f))
            self.assertNotRegex(scan, r'(?i)(?:data|javascript)\s*:', str(f))
            self.assertNotRegex(scan, r'(?i)#e2552d', str(f))
        for f in web.rglob("*"):
            if not f.is_file() or f.suffix in (".md", ".svg"):
                continue  # prose docs (brand-notes.md) may mention http://; SVGs scanned above
            text = f.read_text(encoding="utf-8", errors="replace")
            self.assertNotRegex(text, r'(?i)https?://', str(f))
            self.assertNotRegex(text, r'["\']//', str(f))
            self.assertNotRegex(text, r'(?i)<script[^>]+src\s*=\s*["\']?https?', str(f))

    def test_glyph_contract_and_payload_keys(self) -> None:
        web = dashboard.WEB_DIR
        appjs = (web / "app.js").read_text(encoding="utf-8")
        glyphs = (web / "assets" / "brand" / "glyphs.svg").read_text(encoding="utf-8")
        import xml.etree.ElementTree as ET
        root = ET.fromstring(glyphs)  # REV-001: real XML parse, not substring matching
        symbols = {s.get("id"): s for s in root.iter("{http://www.w3.org/2000/svg}symbol")}
        for icon in ("i-overview", "i-decks", "i-forecast", "i-leeches",
                     "i-drafts", "i-doctor", "i-lint",
                     "i-pass", "i-warn", "i-fail", "i-info", "i-skip", "i-dot"):
            self.assertIn(icon, symbols, icon)
            self.assertEqual(symbols[icon].get("viewBox"), "0 0 24 24", icon)
            if icon.startswith("i-") and icon not in ("i-pass", "i-warn", "i-fail", "i-info", "i-skip", "i-dot"):
                self.assertIn(icon, appjs, icon)  # tab icons must be referenced; status/dot glyphs are contract-only
        # drift alarm: payload keys the frontend renders must stay referenced
        for key in ("deck_retention_total", "retention_alerts", "unsynced_approved",
                    "again_rate", "est_minutes", "note_id", "check_id", "severity"):
            self.assertIn(key, appjs, key)
        # LEARNING-CONSTITUTION alignment pinned in the UI copy (read-only, human-gated)
        self.assertIn("spool-leech-doctor", appjs)
        self.assertIn("Law 5", appjs)
        self.assertIn("spool-triage", appjs)

    def test_symlink_escape_and_fallback(self) -> None:
        """REV-001/002: symlink inside web/ must 404; missing index.html -> FALLBACK_HTML."""
        import http.client
        tmp = Path(tempfile.mkdtemp(prefix="spool_web_guard_"))
        (tmp / "index.html").write_text("<title>spool dashboard</title>ok", encoding="utf-8")
        try:
            (tmp / "evil.svg").symlink_to("/etc/hostname")
        except OSError:
            shutil.rmtree(tmp, ignore_errors=True)
            self.skipTest("symlinks unsupported")
        server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30, web_dir=tmp))  # REV-002: inject, don't mutate global
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("GET", "/evil.svg")
            r = c.getresponse(); r.read(); c.close()
            self.assertEqual(r.status, 404)  # symlink escape blocked
            (tmp / "index.html").unlink()    # fallback: missing index.html -> FALLBACK_HTML
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r2:
                body = r2.read().decode()
            self.assertIn("/api/data", body)
            self.assertIn("assets missing", body)
        finally:
            server.shutdown(); server.server_close()
            shutil.rmtree(tmp, ignore_errors=True)

    def test_loom_shell_structure(self) -> None:
        """FUT-018: loom-family shell — rail, top bar, page head, cards,
        segmented controls, theme persistence, deep-linked views."""
        web = dashboard.WEB_DIR
        html = (web / "index.html").read_text(encoding="utf-8")
        css = (web / "styles.css").read_text(encoding="utf-8")
        js = (web / "app.js").read_text(encoding="utf-8")
        for fid in ("topbar", "rail", "pagehead", "view", "err"):
            self.assertIn(f'id="{fid}"', html, fid)
        self.assertIn("read-only", html)          # constitution: no write affordances
        self.assertIn("prefers-color-scheme", css)
        for cls in ("#rail", ".seg", ".card", ".kpi", ".ladder", ".wafer", "--r-lg"):
            self.assertIn(cls, css, cls)
        self.assertIn("@media (max-width:900px)", css)   # rail collapses on narrow screens
        for fn in ("setTab", "renderRail", "tierLadder", "wafer", "sparkline"):
            self.assertIn(fn, js, fn)
        self.assertIn("location.hash", js)        # /#decks deep links
        self.assertIn("localStorage", js)         # theme choice persists
        # width discipline: the main grid track must be allowed to shrink below its
        # content (minmax(0,1fr)), long free-text columns must wrap, and the poll loop
        # must abort superseded requests instead of surfacing a raw TypeError.
        self.assertIn("grid-template-columns:72px minmax(0,1fr)", css)
        for cls in ("td.preview", "td.detail", "td.msg", "min-width:0"):
            self.assertIn(cls, css, cls)
        self.assertIn("AbortController", js)
        self.assertIn("connection lost", js)
        self.assertNotIn('"fetch failed: "', js)   # never surface a raw fetch TypeError
        # first paint must never be an empty page: a view-shaped skeleton renders
        # before /api/data answers, marked busy for AT, and its shimmer respects
        # reduced-motion preferences.
        self.assertIn("renderSkeleton", js)
        self.assertIn("aria-busy", js)
        # theme-aware lockup: the OS preference alone is not enough — the in-page
        # auto/dark/light toggle must swap the artwork too, or the light-ink logo
        # lands on the cream canvas and disappears (operator report, round 4).
        self.assertIn("logo-light.svg", html)
        self.assertIn("logo-dark.svg", html)
        self.assertIn('html[data-theme="light"] #topbar .logo-light', css)
        self.assertIn('html[data-theme="dark"] #topbar .logo-dark', css)
        self.assertNotIn("<picture><source", html)
        self.assertIn("@keyframes sk-shimmer", css)
        self.assertIn("prefers-reduced-motion", css)

    def test_brand_files_present(self) -> None:
        brand = dashboard.WEB_DIR / "assets" / "brand"
        for name in ("logo-dark.svg", "logo-light.svg", "favicon-dark.svg",
                     "favicon-light.svg", "icon-dark.svg", "icon-light.svg",
                     "glyphs.svg", "og-image.svg", "brand-notes.md"):
            self.assertTrue((brand / name).is_file(), name)
        for name in ("index.html", "app.js", "styles.css"):
            self.assertTrue((dashboard.WEB_DIR / name).is_file(), name)
        # size budget from the DASH-002 brief: brand dir must stay <= 40 KB
        total = sum(f.stat().st_size for f in brand.rglob("*") if f.is_file())
        self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")

    def test_icon_pack_sprites_and_widget_icons(self) -> None:
        """DASH-004: Pack A tools sprite + Pack D illustrations under assets/icons/,
        Pack B widget icons in omarchy/local.anki/. Remote-URL scan above already
        covers the new files (it rglobs all of web/)."""
        import xml.etree.ElementTree as ET
        NS = "{http://www.w3.org/2000/svg}"
        assets = dashboard.WEB_DIR / "assets"
        # every SVG under assets/ (brand + icons) must be valid XML
        svgs = sorted(assets.rglob("*.svg"))
        self.assertTrue(svgs)
        for f in svgs:
            root = ET.fromstring(f.read_text(encoding="utf-8"))
            self.assertEqual(root.tag, NS + "svg", f.name)
        # Pack A sprite — all 27 ids from docs/specs/brand-assets-roadmap.md must exist
        # (DASH-004: t-wrench was delivered in the round-2 zip; the sprite may only
        # grow by adding roadmap ids, never rename/remove).
        ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
                     "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
                     "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
                     "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
                     "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
        tools = assets / "icons" / "tools.svg"
        self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
        root = ET.fromstring(tools.read_text(encoding="utf-8"))
        self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
        sym_list = list(root.iter(NS + "symbol"))
        symbols = {s.get("id"): s for s in sym_list}
        self.assertEqual(len(sym_list), len(symbols), "duplicate <symbol> ids in tools.svg")
        self.assertEqual(len(symbols), len(ROADMAP_T), "sprite must define exactly the roadmap ids")
        for tid in ROADMAP_T:
            self.assertIn(tid, symbols, tid)
            s = symbols[tid]
            self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
            self.assertEqual(s.get("fill"), "none", tid)
            self.assertEqual(s.get("stroke"), "currentColor", tid)
            self.assertEqual(s.get("stroke-width"), "1.8", tid)
            self.assertEqual(s.get("stroke-linecap"), "round", tid)
            self.assertEqual(s.get("stroke-linejoin"), "round", tid)
        for tid in symbols:  # never rename/remove; only roadmap ids allowed
            self.assertIn(tid, ROADMAP_T, tid)
        # Pack D illustrations: 240x160 dark+light pairs
        for stem in ("empty-drafts", "empty-leeches", "offline", "error"):
            for variant in ("dark", "light"):
                f = assets / "icons" / f"{stem}-{variant}.svg"
                self.assertTrue(f.is_file(), f.name)
                r = ET.fromstring(f.read_text(encoding="utf-8"))
                self.assertEqual(r.get("viewBox"), "0 0 240 160", f.name)
        # roadmap rule 6: whole assets/ tree <= 60 KB
        total = sum(f.stat().st_size for f in assets.rglob("*") if f.is_file())
        self.assertLessEqual(total, 60 * 1024, f"assets tree is {total} bytes")
        # Pack B widget icons: exist, 24x24, flat (no <use>/transform/currentColor) for Qt SVG
        widget = Path(__file__).resolve().parent.parent / "omarchy" / "local.anki"
        for name in ("icon.svg", "icon-alert.svg", "icon-offline.svg"):
            f = widget / name
            self.assertTrue(f.is_file(), name)
            text = f.read_text(encoding="utf-8")
            r = ET.fromstring(text)
            self.assertEqual(r.get("viewBox"), "0 0 24 24", name)
            tags = [e.tag for e in r.iter()]
            self.assertNotIn(NS + "use", tags, name)
            self.assertNotIn(NS + "g", tags, name)  # flat: no groups either (Qt SVG)
            self.assertFalse(any(e.get("transform") for e in r.iter()), name)
            self.assertNotIn("currentColor", text, name)


class ServerErrorHandlingTests(unittest.TestCase):
    """Hotfix: client disconnects (BrokenPipeError/ConnectionResetError) must not
    spam the console with tracebacks; real errors must still be reported."""

    def test_handle_error_swallows_client_disconnects(self) -> None:
        import contextlib
        import io
        srv = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30))
        try:
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                for exc in (BrokenPipeError("client gone"), ConnectionResetError("reset")):
                    try:
                        raise exc
                    except Exception:
                        srv.handle_error(None, ("127.0.0.1", 1))
            self.assertEqual(buf.getvalue(), "")  # disconnects are silent
            with contextlib.redirect_stderr(buf):
                try:
                    raise RuntimeError("real bug")
                except Exception:
                    srv.handle_error(None, ("127.0.0.1", 1))
            self.assertIn("RuntimeError", buf.getvalue())  # real errors still print
            self.assertTrue(srv.daemon_threads)  # class-level Ctrl-C safety kept
        finally:
            srv.server_close()


class SectionStoreTests(unittest.TestCase):
    """FUT-019: SectionStore TTL / stale-while-revalidate / single-flight / fast path."""

    class Clock:
        def __init__(self) -> None:
            self.t = 1000.0

        def __call__(self) -> float:
            return self.t

    def _store(self, calls, *, ttl=5.0, cheap=False, sync_threads=True):
        """Store with one fake section; `sync_threads` runs background refreshes inline
        so the test needs no sleeps (deterministic)."""
        from spool.dash_data import Section
        clock = self.Clock()

        def fn(gateway, paths, days, source, scan=None):
            calls.append(days)
            return {"n": len(calls), "days": days}

        def run(fn_):
            fn_()          # execute the "background" refresh synchronously

        store = dashboard.SectionStore(
            sections=(Section("stats", ttl, cheap, fn),),
            clock=clock, start_thread=run if sync_threads else (lambda f: None))
        store._values["source"] = "ankiconnect"
        store._ts["source"] = clock()
        return store, clock

    def test_fresh_within_ttl_is_not_recomputed(self) -> None:
        calls = []
        store, clock = self._store(calls)
        p1 = store.payload(lambda: None, None, 30, wait=True)
        clock.t += 4
        p2 = store.payload(lambda: None, None, 30, wait=True)
        self.assertEqual(len(calls), 1)
        self.assertEqual(p1["stats"], p2["stats"])

    def test_expired_serves_stale_and_refreshes(self) -> None:
        calls = []
        store, clock = self._store(calls)
        first = store.payload(lambda: None, None, 30, wait=True)["stats"]
        clock.t += 6                                    # past TTL
        stale = store.payload(lambda: None, None, 30, wait=False)["stats"]
        self.assertEqual(stale, first, "fast path must serve the stale value, not block")
        self.assertEqual(len(calls), 2, "stale read schedules a refresh")
        self.assertNotEqual(store.payload(lambda: None, None, 30, wait=False)["stats"], first)

    def test_days_change_is_not_served_from_the_wrong_window(self) -> None:
        calls = []
        store, clock = self._store(calls)
        a = store.payload(lambda: None, None, 30, wait=True)["stats"]
        b = store.payload(lambda: None, None, 7, wait=True)["stats"]
        self.assertEqual(len(calls), 2, "a different ?days= must recompute")
        self.assertNotEqual(a["days"], b["days"])

    def test_cold_fast_path_marks_expensive_section_pending(self) -> None:
        calls = []
        store, _ = self._store(calls, cheap=False, sync_threads=False)
        p = store.payload(lambda: None, None, 30, wait=False)
        self.assertEqual(p["pending"], ["stats"])
        self.assertNotIn("stats", {k for k, v in p.items() if k != "pending"})

    def test_cold_fast_path_computes_cheap_section_inline(self) -> None:
        calls = []
        store, _ = self._store(calls, cheap=True, sync_threads=False)
        p = store.payload(lambda: None, None, 30, wait=False)
        self.assertEqual(p["pending"], [])
        self.assertEqual(p["stats"]["n"], 1)

    def test_complete_path_computes_everything_even_when_expensive(self) -> None:
        calls = []
        store, _ = self._store(calls, cheap=False, sync_threads=False)
        p = store.payload(lambda: None, None, 30, wait=True)
        self.assertEqual(p["pending"], [])
        self.assertEqual(len(calls), 1)

    def test_single_flight_never_computes_twice(self) -> None:
        """REV-009 (F11): drive REAL threads — the old test injected a no-op thread
        starter, so no worker ever ran and the assertion only proved that a no-op
        starter is a no-op."""
        import time as _time
        from spool.dash_data import Section
        calls = []
        gate = threading.Event()

        def compute(*_a, **_k):
            calls.append(1)
            gate.wait(2)
            return {"n": len(calls)}

        store = dashboard.SectionStore(
            sections=(Section("stats", 5.0, False, compute),))
        store._values["source"] = "none"
        store._ts["source"] = store._clock()
        for _ in range(5):   # five concurrent requests must spawn ONE worker
            store._refresh_async(store.sections["stats"], None, None, 30, "none")
        _time.sleep(0.05)
        gate.set()
        deadline = _time.time() + 5
        while ("stats", 30) in store._inflight and _time.time() < deadline:
            _time.sleep(0.01)
        self.assertEqual(len(calls), 1)
        self.assertEqual(store._values["stats"], {"n": 1})

    def test_all_brand_svgs_are_valid_xml(self) -> None:
        import xml.etree.ElementTree as ET
        brand = dashboard.WEB_DIR / "assets" / "brand"
        for f in sorted(brand.glob("*.svg")):
            root = ET.fromstring(f.read_text(encoding="utf-8"))  # must parse
            self.assertEqual(root.tag, "{http://www.w3.org/2000/svg}svg", f.name)

    def test_dash002_logos_spacing_and_soft_tokens(self) -> None:
        for name in ("logo-dark.svg", "logo-light.svg"):
            svg = (dashboard.WEB_DIR / "assets" / "brand" / name).read_text(encoding="utf-8")
            self.assertIn('viewBox="0 0 124.4 32"', svg, name)
            self.assertIn('transform="translate(4.4 0)"', svg, name)
            self.assertNotIn("#e2552d", svg.lower(), name)

        css = (dashboard.WEB_DIR / "styles.css").read_text(encoding="utf-8")
        dark_block = css.split('html[data-theme="dark"]{')[1].split("}")[0]
        light_block = css.split('html[data-theme="light"]{')[1].split("}")[0]
        self.assertIn("--bad-soft", dark_block)
        self.assertIn("--ok-soft", dark_block)
        self.assertIn("--bad-soft", light_block)
        self.assertIn("--ok-soft", light_block)
        self.assertIn(".ill-dark", css)
        self.assertIn(".ill-light", css)

    def test_dash002_web_ux_filters_icons_and_formatters(self) -> None:
        js = (dashboard.WEB_DIR / "app.js").read_text(encoding="utf-8")
        for token in (
            "fmtMinutes",
            "copy-btn",
            "selectionStart",
            "deck-q",
            "lint-q",
            "lint-sev",
            "lint-rule",
            "empty-drafts",
            "empty-leeches",
            "error",
            "offline",
            "today (incl. backlog)",
        ):
            self.assertIn(token, js, token)

    def test_dash002_data_unbounded_decks_and_errors_first_lint(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch
        from spool import dash_data

        fake_decks = [
            SimpleNamespace(to_dict=lambda i=i: {"deck": f"Deck::{i}", "reviews": i, "retention": 0.9})
            for i in range(45)
        ]
        fake_rep = SimpleNamespace(
            total_cards=100, due_now=5, new_now=2, avg_review_ms=100.0,
            deck_retention=fake_decks, forecast=[],
        )
        with patch.object(dash_data.stats, "build_report", return_value=fake_rep):
            res = dash_data._sec_stats(None, SimpleNamespace(), 30, "sqlite-ro")  # type: ignore[arg-type]
        self.assertEqual(len(res["deck_retention"]), 45)
        self.assertEqual(res["deck_retention_total"], 45)

        fake_issues = [
            SimpleNamespace(rule="L2", severity="warn", to_dict=lambda idx=i: {"rule": "L2", "severity": "warn", "file": f"w{idx}.md", "index": idx, "message": "w"})
            for i in range(210)
        ] + [
            SimpleNamespace(rule="L1", severity="error", to_dict=lambda idx=i: {"rule": "L1", "severity": "error", "file": f"e{idx}.md", "index": idx, "message": "e"})
            for i in range(3)
        ]
        fake_lr = SimpleNamespace(
            issues=fake_issues,
            counts=lambda: {"error": 3, "warn": 210},
            files_scanned=10,
            cards_scanned=50,
        )
        fake_paths = SimpleNamespace(scan_roots_str=[])
        with patch.object(dash_data.lint, "lint_paths", return_value=fake_lr):
            lint_res = dash_data._sec_lint(None, fake_paths, 30, "sqlite-ro")  # type: ignore[arg-type]
        self.assertEqual(lint_res["rule_counts"], {"L2": 210, "L1": 3})
        self.assertEqual(len(lint_res["top"]), 200)
        self.assertEqual([x["severity"] for x in lint_res["top"][:3]], ["error", "error", "error"])

    def test_dash002_tui_leech_typo_coloring_pinning_and_filters(self) -> None:
        from spool import tui

        d = {
            "source": "sqlite-ro",
            "scheduler": "fsrs",
            "generated_at": 1700000000,
            "stats": {
                "due_now": 12,
                "new_now": 5,
                "total_cards": 100,
                "deck_retention": [
                    {"deck": "Languages::Spanish", "tier": "Languages", "target_retention": 0.9, "retention": 0.92, "again_rate": 0.05, "reviews": 40, "due_now": 4},
                    {"deck": "Tech::Python", "tier": "Tech", "target_retention": 0.85, "retention": 0.75, "again_rate": 0.12, "reviews": 20, "due_now": 8},
                ] + [
                    {"deck": f"Tech::Extra{i}", "tier": "Tech", "target_retention": 0.85, "retention": 0.88, "again_rate": 0.04, "reviews": 10, "due_now": 1}
                    for i in range(15)
                ],
                "deck_retention_total": 17,
                "forecast": [{"day_offset": 0, "due_reviews": 10, "due_new": 2, "est_minutes": 15.0}],
            },
            "nudge": {
                "due": 12,
                "leeches": [{"note_id": 1234567890, "deck": "Languages::Spanish", "lapses": 5, "preview": "hablar"}],
                "retention_alerts": [],
            },
            "drafts": {"drafts": 0, "unsynced_approved": 0, "files": 1, "top": []},
            "doctor": {"counts": {"pass": 10, "warn": 0, "fail": 0, "skip": 0}, "results": []},
            "lint": {
                "counts": {"error": 1, "warn": 1},
                "cards": 50,
                "files": 3,
                "top": [
                    {"severity": "error", "rule": "L1", "file": "es.cards.md", "index": 0, "message": "Missing answer"},
                    {"severity": "warn", "rule": "L3", "file": "py.cards.md", "index": 1, "message": "Long cloze"},
                ],
            },
        }
        leeches_txt = "\n".join(tui.render_view("leeches", d, 100))
        self.assertIn("LAW 5 · LEECH REPAIR", leeches_txt)
        self.assertNotIn("LEACH REPAIR", leeches_txt)

        # FAIL=0 must NOT highlight as bad (4), and inner box row text must not dim (5)
        ok_row = "│ ✓ PASS=10  ⚠ WARN=0  ✗ FAIL=0   │"
        spans_ok = tui.style_line_spans(ok_row)
        self.assertFalse(any(st == tui.STYLE_BAD_BOLD for _, st in spans_ok), spans_ok)
        self.assertTrue(any(st == tui.STYLE_DIM and "│" in seg for seg, st in spans_ok))
        normal_row = "│ normal metric text              │"
        self.assertTrue(
            any(st == tui.STYLE_NORMAL and "normal metric text" in seg for seg, st in tui.style_line_spans(normal_row))
        )

        bad_row = "│ ✗ FAIL=2   ✗ errors=3           │"
        self.assertTrue(any(st == tui.STYLE_BAD_BOLD for _, st in tui.style_line_spans(bad_row)))

        # Pinned 3-line header and 2-line footer + narrow width=70 safety + filters & overlay
        st = tui.TuiState(filter_query="spanish", tier_filter="Languages")
        deck_lines = tui.render_view("decks", d, 70, state=st)
        for ln in deck_lines:
            self.assertLessEqual(len(ln.rstrip()), 70)
        hdr, body, ftr, clamped_off = tui.layout_frame(deck_lines, 12, 70, 99)
        self.assertEqual(len(hdr), 3)
        self.assertEqual(len(ftr), 2)
        self.assertGreaterEqual(len(body), 1)
        self.assertLessEqual(clamped_off, max(0, len(deck_lines) - 5))

        lint_st = tui.TuiState(lint_errors_only=True)
        lint_filt = tui.apply_view_filters("lint", d, lint_st)
        self.assertTrue(all(x["severity"] == "error" for x in lint_filt["lint"]["top"]))

        ov = tui.build_detail_overlay("Lint finding", "Line 1 details\nLine 2 details", 70)
        self.assertIn("DETAIL", ov[0])
        self.assertIn("Esc: close detail", "\n".join(ov))

    def test_dash006_web_polish_and_tui_dynamic_widths(self) -> None:
        from spool import tui

        web_dir = Path(__file__).resolve().parents[1] / "src/spool/web"
        html = (web_dir / "index.html").read_text(encoding="utf-8")
        css = (web_dir / "styles.css").read_text(encoding="utf-8")
        js = (web_dir / "app.js").read_text(encoding="utf-8")

        # 1. tools.svg wired & Unicode chrome chars removed
        self.assertIn("/assets/icons/tools.svg#t-refresh", html)
        self.assertIn("help-dlg", html)
        for ch in ("↻", "◐", "●", "○"):
            self.assertNotIn(ch, html)
            self.assertNotIn(ch, js)
        for tok in (
            "/assets/icons/tools.svg#",
            'aria-current", "page"',
            "Untiered",
            "Upcoming 7-day load",
            "deck-sort",
            "LINT_PAGE_SIZE = 25",
            "data-nav=",
        ):
            self.assertIn(tok, js)
        self.assertIn(":focus-visible", css)

        # 2. TUI Scriptures 10-char tier alignment & dynamic width columns
        long_msg = "M" * 95
        d = {
            "source": "sqlite-ro",
            "scheduler": "fsrs",
            "generated_at": 1700000000,
            "stats": {
                "due_now": 5,
                "new_now": 2,
                "total_cards": 100,
                "deck_retention": [
                    {
                        "deck": "Scriptures::Psalms",
                        "tier": "Scriptures",
                        "target_retention": 0.92,
                        "retention": 0.94,
                        "again_rate": 0.03,
                        "reviews": 80,
                        "due_now": 2,
                    }
                ],
                "forecast": [],
            },
            "nudge": {"due": 5, "leeches": [], "retention_alerts": []},
            "drafts": {"drafts": 0, "unsynced_approved": 0, "files": 0, "top": []},
            "doctor": {
                "counts": {"pass": 1, "warn": 0, "fail": 0, "skip": 0},
                "results": [{"check_id": "anki-db", "status": "pass", "detail": long_msg}],
            },
            "lint": {
                "counts": {"error": 0, "warn": 1},
                "cards": 10,
                "files": 1,
                "top": [
                    {
                        "severity": "warn",
                        "rule": "L3",
                        "file": "long-filename-check.cards.md",
                        "index": 0,
                        "message": long_msg,
                    }
                ],
            },
        }
        deck_wide = tui.render_view("decks", d, 100)
        box_widths = {len(ln.rstrip()) for ln in deck_wide if ln.startswith(("┌", "│", "└"))}
        self.assertEqual(len(box_widths), 1, deck_wide)

        doc_wide = "\n".join(tui.render_view("doctor", d, 140))
        self.assertIn("M" * 80, doc_wide)

        lint_wide = "\n".join(tui.render_view("lint", d, 140))
        self.assertIn("M" * 75, lint_wide)

        for view in ("decks", "doctor", "lint"):
            for ln in tui.render_view(view, d, 70):
                self.assertLessEqual(len(ln.rstrip()), 70)


if __name__ == "__main__":
    unittest.main()
