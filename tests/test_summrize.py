#!/usr/bin/env python3
"""Offline unittest suite for spool.summrize, summrize_parser, and apkg_export."""

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from spool import apkg_export, summrize, summrize_parser, sync_md


def _make_push_script(payload: str) -> str:
    return f"<script>self.__next_f.push([1,{json.dumps(payload)}])</script>"


def _sample_book_html(
    slug: str = "sample-book-summary",
    title: str = "Sample Book",
    author: str = "Jane Doe",
    cat_title: str = "Psychology",
    snippets: list[dict] | None = None,
) -> str:
    if snippets is None:
        snippets = [
            {
                "_type": "snippet",
                "_id": "snip-uuid-1",
                "_updatedAt": "2025-01-01T00:00:00Z",
                "snippetType": "framework",
                "title": "The Core Loop",
                "chapter": 1,
                "section": 1,
                "book": {
                    "_type": "book",
                    "title": title,
                    "author": author,
                    "subtitle": "A Subtitle",
                    "slug": {"current": slug.replace("-summary", "")},
                    "categories": [{"_ref": "cat-id-1", "_type": "reference"}],
                },
                "categories": [{"title": cat_title, "categorySize": 1}],
                "body": [
                    {
                        "_type": "block",
                        "style": "normal",
                        "markDefs": [{"_key": "lnk1", "_type": "link", "href": "https://example.com"}],
                        "children": [
                            {"_type": "span", "text": "Intro ", "marks": []},
                            {"_type": "span", "text": "bold", "marks": ["strong"]},
                            {"_type": "span", "text": " and ", "marks": []},
                            {"_type": "span", "text": "link", "marks": ["lnk1"]},
                            {"_type": "span", "text": ".", "marks": []},
                        ],
                    },
                    {
                        "_type": "block",
                        "style": "normal",
                        "listItem": "bullet",
                        "level": 1,
                        "markDefs": [],
                        "children": [{"_type": "span", "text": "Bullet one", "marks": []}],
                    },
                    {
                        "_type": "block",
                        "style": "normal",
                        "listItem": "number",
                        "level": 1,
                        "markDefs": [],
                        "children": [{"_type": "span", "text": "Number one", "marks": []}],
                    },
                ],
            },
            {
                "_type": "snippet",
                "_id": "snip-uuid-2",
                "_updatedAt": "2025-01-01T00:00:00Z",
                "snippetType": "quote",
                "title": "Memorable Quote",
                "chapter": 2,
                "section": 1,
                "book": {
                    "_type": "book",
                    "title": title,
                    "author": author,
                    "slug": {"current": slug.replace("-summary", "")},
                    "categories": [],
                },
                "categories": [{"title": cat_title, "categorySize": 1}],
                "body": [
                    {
                        "_type": "block",
                        "style": "blockquote",
                        "markDefs": [],
                        "children": [{"_type": "span", "text": "\"Simplicity wins.\"", "marks": ["em"]}],
                    },
                    {
                        "_type": "block",
                        "style": "normal",
                        "markDefs": [],
                        "children": [{"_type": "span", "text": "---", "marks": []}],
                    },
                    {
                        "_type": "block",
                        "style": "normal",
                        "markDefs": [],
                        "children": [{"_type": "span", "text": "Q: Tricky line inside body", "marks": []}],
                    },
                ],
            },
        ]

    # Build Flight stream with a length-prefixed T chunk (NO trailing newline) right before record 19!
    t_payload = '{"@context":"https://schema.org","name":"' + title + '"}'
    t_hex = format(len(t_payload.encode("utf-8")), "x")
    rec19 = json.dumps({"snippets": "$2a"})
    rec2a = json.dumps(snippets)
    flight = (
        f"15:T{t_hex},{t_payload}"
        f"19:{rec19}\n"
        f"2a:{rec2a}\n"
    )
    return f"<html><head><title>{title}</title></head><body>{_make_push_script(flight)}</body></html>"


class SummrizeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="summrize_test_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rsc_flight_t_chunk_no_newline_and_ref_resolution(self) -> None:
        html = _sample_book_html()
        cat_map = {"cat-id-1": {"title": "Psychology", "size": 1, "emoji": "🧠"}}
        book = summrize_parser.parse_book_page(
            html,
            summary_slug="sample-book-summary",
            category_id_map=cat_map,
            category_counts={"Psychology": 391},
        )
        self.assertEqual(book.title, "Sample Book")
        self.assertEqual(book.author, "Jane Doe")
        self.assertEqual(book.primary_category, "Psychology")
        self.assertEqual(len(book.snippets), 2)

        s0, s1 = book.snippets
        self.assertEqual(s0.snippet_id, "snip-uuid-1")
        self.assertIn("**bold**", s0.body_md)
        self.assertIn("[link](https://example.com)", s0.body_md)
        self.assertIn("- Bullet one", s0.body_md)
        self.assertIn("1. Number one", s0.body_md)

        # Standalone --- and Q: inside body must be escaped for sync_md safety
        self.assertNotIn("\n---\n", s1.body_md)
        self.assertIn("— — —", s1.body_md)
        self.assertIn("**Q:** Tricky line inside body", s1.body_md)
        self.assertIn('> *"Simplicity wins."*', s1.body_md)

    def test_sync_md_parses_external_id_and_blockquote(self) -> None:
        html = _sample_book_html()
        book = summrize_parser.parse_book_page(html, "sample-book-summary")
        md_path, mstats = summrize.write_book_cards_md(book, self.tmp)
        self.assertEqual(mstats["new"], 2)

        raw = md_path.read_text(encoding="utf-8")
        meta, body = sync_md.parse_frontmatter(raw)
        blocks = sync_md.split_card_blocks(body)
        self.assertEqual(len(blocks), 2)

        c1 = sync_md.parse_card_block(blocks[1], 1, meta)
        self.assertEqual(c1.external_id, "summrize:snip-uuid-2")
        model, fields = sync_md.extract_fields(c1, md_path.parent, None, dry_run=True)
        self.assertEqual(model, "Basic")
        self.assertNotIn("external-id", fields["Front"])
        self.assertNotIn("external-id", fields["Back"])
        self.assertIn("<blockquote>", fields["Back"])

    def test_idempotent_merge_preserves_anki_id_edits_and_deleted(self) -> None:
        html = _sample_book_html()
        book = summrize_parser.parse_book_page(html, "sample-book-summary")
        md_path, m1 = summrize.write_book_cards_md(book, self.tmp)
        self.assertEqual(m1["new"], 2)

        # Second write with same book -> no-op
        _, m2 = summrize.write_book_cards_md(book, self.tmp)
        self.assertEqual(m2["written"], 0)
        self.assertEqual(m2["new"], 0)
        self.assertEqual(m2["kept"], 2)

        # Simulate anki-sync-md adding anki-id & user editing card 1 + deleting card 2
        text = md_path.read_text(encoding="utf-8")
        text = text.replace(
            "<!-- external-id: summrize:snip-uuid-1 -->",
            "<!-- anki-id: 555 -->\n<!-- anki-hash: abcdef1234 -->\n<!-- external-id: summrize:snip-uuid-1 -->",
        )
        text = text.replace("**bold**", "**custom user edit**")
        text = text.replace(
            "<!-- external-id: summrize:snip-uuid-2 -->\n<!-- tags: [summrize, summrize::cat::psychology, summrize::type::quote, summrize::book::sample-book, summrize::author::jane-doe] -->\n<!-- status: draft -->",
            "<!-- external-id: summrize:snip-uuid-2 -->\n<!-- tags: [summrize, summrize::cat::psychology, summrize::type::quote, summrize::book::sample-book, summrize::author::jane-doe] -->\n<!-- status: deleted -->",
        )
        md_path.write_text(text, encoding="utf-8")

        # Add a 3rd snippet upstream and merge non-destructively (overwrite_existing=False)
        extra_snip = summrize_parser.SnippetData(
            snippet_id="snip-uuid-3",
            title="New Idea",
            snippet_type="actionable",
            body_md="Do X.",
            chapter=3,
            section=1,
            categories=["Psychology"],
        )
        book.snippets.append(extra_snip)
        _, m3 = summrize.write_book_cards_md(book, self.tmp, overwrite_existing=False)
        self.assertEqual(m3["new"], 1)
        self.assertEqual(m3["kept"], 2)
        merged = md_path.read_text(encoding="utf-8")
        self.assertIn("**custom user edit**", merged)
        self.assertIn("<!-- anki-id: 555 -->", merged)
        self.assertIn("<!-- status: deleted -->", merged)
        self.assertIn("summrize:snip-uuid-3", merged)

        # Now test overwrite_existing=True: updates card 1 text, keeps anki-id=555, keeps card 2 deleted
        _, m4 = summrize.write_book_cards_md(book, self.tmp, overwrite_existing=True)
        self.assertEqual(m4["updated"], 1)
        overwritten = md_path.read_text(encoding="utf-8")
        self.assertIn("**bold**", overwritten)
        self.assertIn("<!-- anki-id: 555 -->", overwritten)
        self.assertIn("<!-- status: deleted -->", overwritten)

    def test_apkg_export_deterministic_guids_and_suspended_queue(self) -> None:
        html = _sample_book_html()
        book = summrize_parser.parse_book_page(html, "sample-book-summary")
        md_path, _ = summrize.write_book_cards_md(book, self.tmp, status="suspend")

        apkg1 = self.tmp / "out1.apkg"
        apkg2 = self.tmp / "out2.apkg"
        st1 = apkg_export.export_cards_md_to_apkg([md_path], apkg1)
        st2 = apkg_export.export_cards_md_to_apkg([md_path], apkg2)
        self.assertEqual(st1["notes"], 2)
        self.assertEqual(st1["cards"], 2)
        self.assertEqual(st2["notes"], 2)

        def read_apkg(p: Path):
            with zipfile.ZipFile(p, "r") as zf:
                self.assertIn("collection.anki2", zf.namelist())
                self.assertIn("media", zf.namelist())
                db_out = self.tmp / f"{p.stem}.sqlite"
                db_out.write_bytes(zf.read("collection.anki2"))
            con = sqlite3.connect(str(db_out))
            guids = [r[0] for r in con.execute("SELECT guid FROM notes ORDER BY id").fetchall()]
            queues = [r[0] for r in con.execute("SELECT queue FROM cards ORDER BY due").fetchall()]
            dues = [r[0] for r in con.execute("SELECT due FROM cards ORDER BY due").fetchall()]
            decks = json.loads(con.execute("SELECT decks FROM col").fetchone()[0])
            con.close()
            return guids, queues, dues, decks

        g1, q1, d1, decks1 = read_apkg(apkg1)
        g2, _, _, _ = read_apkg(apkg2)
        self.assertEqual(g1, g2)
        self.assertEqual(q1, [-1, -1])
        self.assertEqual(d1, [1, 2])
        deck_names = {d["name"] for d in decks1.values()}
        self.assertIn("Summrize::Psychology::Sample Book", deck_names)
        self.assertIn("Summrize::Psychology", deck_names)
        self.assertIn("Summrize", deck_names)

    def test_resumable_cli_against_mock_http_and_rebuild_only(self) -> None:
        sitemap_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            "<url><loc>https://www.summrize.com/books/book-one-summary</loc></url>"
            "<url><loc>https://www.summrize.com/books/book-two-summary</loc></url>"
            "</urlset>"
        )
        cats_html = "<html><body>" + _make_push_script(
            '5:["$","a",null,{"href":"/categories/Psychology","children":["$", "p", "🧠", "$", "p", "Psychology", "$", "p", 391]}]\n'
        ) + "</body></html>"
        books_html = "<html><body>" + _make_push_script(
            '5:[{"_type":"category","_id":"cat-id-1","title":"Psychology","categorySize":1}]\n'
        ) + "</body></html>"

        fail_book_two = {"flag": True}
        hits: list[str] = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def do_GET(self):
                hits.append(self.path)
                if self.path == "/sitemap.xml":
                    body = sitemap_xml.encode("utf-8")
                elif self.path == "/categories":
                    body = cats_html.encode("utf-8")
                elif self.path == "/books":
                    body = books_html.encode("utf-8")
                elif self.path == "/books/book-one-summary":
                    body = _sample_book_html("book-one-summary", "Book One").encode("utf-8")
                elif self.path == "/books/book-two-summary":
                    if fail_book_two["flag"]:
                        self.send_response(500)
                        self.end_headers()
                        return
                    body = _sample_book_html("book-two-summary", "Book Two").encode("utf-8")
                else:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = HTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        out_dir = self.tmp / "out"
        state_dir = self.tmp / "state"
        try:
            with mock.patch.object(summrize_parser, "SUMMRIZE_BASE_URL", f"http://127.0.0.1:{port}"):
                # Run 1: book-one succeeds, book-two fails (500) -> exit code 1
                rc1 = summrize.main(["--out-dir", str(out_dir), "--state-dir", str(state_dir), "--delay", "0"])
                self.assertEqual(rc1, 1)
                self.assertTrue((out_dir / "Psychology" / "book-one.cards.md").is_file())

                # Run 2 (--retry-failed): book-one NOT re-fetched, book-two now succeeds
                hits.clear()
                fail_book_two["flag"] = False
                rc2 = summrize.main(
                    ["--out-dir", str(out_dir), "--state-dir", str(state_dir), "--delay", "0", "--retry-failed"]
                )
                self.assertEqual(rc2, 0)
                self.assertEqual(hits, ["/books/book-two-summary"])
                self.assertTrue((out_dir / "Psychology" / "book-two.cards.md").is_file())

                # Run 3 (--rebuild-only --apkg): zero HTTP hits
                hits.clear()
                # REV-007 (F10): default status is draft — --include-drafts is
                # required or the .apkg is silently 0-note. Assert notes exist.
                apkg_out = self.tmp / "all.apkg"
                rc3 = summrize.main(
                    [
                        "--out-dir",
                        str(out_dir),
                        "--state-dir",
                        str(state_dir),
                        "--rebuild-only",
                        "--apkg",
                        str(apkg_out),
                        "--include-drafts",
                    ]
                )
                self.assertEqual(rc3, 0)
                self.assertEqual(hits, [])
                self.assertTrue(apkg_out.is_file())
                with zipfile.ZipFile(apkg_out) as zf:
                    col = zf.read("collection.anki2")
                self.assertGreater(col.count(b"\x1f"), 0)  # non-empty field data
        finally:
            server.shutdown()
            server.server_close()

    def test_llm_mode_mocked(self) -> None:
        html = _sample_book_html()
        book = summrize_parser.parse_book_page(html, "sample-book-summary")
        book.snippets = book.snippets[:1]

        with mock.patch.object(
            summrize.capture,
            "generate_cards_markdown",
            return_value=("Q: Distilled Q?\nA: Distilled A.", "cl-shuttle"),
        ):
            md_path, stats = summrize.write_book_cards_md(
                book, self.tmp, use_llm=True, llm_backend="shuttle"
            )
        self.assertEqual(stats["new"], 1)
        content = md_path.read_text(encoding="utf-8")
        self.assertIn("<!-- external-id: summrize:snip-uuid-1#1 -->", content)
        self.assertIn("Q: Distilled Q?", content)


if __name__ == "__main__":
    unittest.main()
