#!/usr/bin/env python3
"""
summrize.py - Resumable, idempotent scraper & Anki importer for summrize.com.

Scrapes every book and category from summrize.com into organized `.cards.md` files
(`~/Documents/Knowledge/Flashcards/Summrize/<Primary Category>/<book-slug>.cards.md`),
tracks per-book & per-snippet progress in SQLite (`~/.local/state/spool/summrize/state.db`),
and supports live AnkiConnect sync (`--sync`) and standalone `.apkg` export (`--apkg`).
"""

from __future__ import annotations

import argparse
import dataclasses
import gzip
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)

from spool import apkg_export, capture, summrize_parser, sync_md


DEFAULT_OUT_DIR = Path.home() / "Documents" / "Knowledge" / "Flashcards" / "Summrize"
DEFAULT_STATE_DIR = Path.home() / ".local" / "state" / "spool" / "summrize"
DEFAULT_DECK_ROOT = "Summrize"
USER_AGENT = "spool/0.1 (+https://github.com/lukexodus/spool; personal study)"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class HttpClient:
    """Polite stdlib HTTP client with gzip, rate limiting, robots guard, and retries."""

    def __init__(
        self,
        delay: float = 0.35,
        timeout: float = 25.0,
        max_retries: int = 3,
    ) -> None:
        self.delay = max(0.0, delay)
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self._last_request_ts = 0.0

    def get_text(self, url: str) -> str:
        parsed = urllib.parse.urlparse(url)
        if parsed.path.startswith("/api/") or parsed.path.startswith("/studio/"):
            raise ValueError(f"Refusing to fetch disallowed robots.txt path: {parsed.path}")

        last_err: Optional[Exception] = None
        for attempt in range(1, self.max_retries + 1):
            elapsed = time.monotonic() - self._last_request_ts
            if self.delay > 0 and elapsed < self.delay:
                time.sleep(self.delay - elapsed)

            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Encoding": "gzip, deflate",
                },
            )
            self._last_request_ts = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    raw = resp.read()
                    if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                        raw = gzip.decompress(raw)
                    return raw.decode("utf-8", errors="replace")
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    time.sleep(min(8.0, 1.0 * (2 ** (attempt - 1))))
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                last_err = exc
                if attempt < self.max_retries:
                    time.sleep(min(8.0, 1.0 * (2 ** (attempt - 1))))
                    continue
                raise

        assert last_err is not None
        raise last_err


class StateStore:
    """SQLite WAL state & cache ledger for resumable, idempotent scraping."""

    def __init__(self, state_dir: Path) -> None:
        self.state_dir = state_dir
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.state_dir / "state.db"
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS books (
                summary_slug TEXT PRIMARY KEY,
                book_slug TEXT,
                title TEXT,
                author TEXT,
                subtitle TEXT,
                primary_category TEXT,
                categories_json TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                snippet_count INTEGER DEFAULT 0,
                raw_json TEXT,
                md_path TEXT,
                last_fetched TEXT,
                error TEXT,
                retries INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS snippets (
                snippet_id TEXT PRIMARY KEY,
                summary_slug TEXT NOT NULL,
                updated_at TEXT,
                content_hash TEXT,
                snippet_type TEXT,
                title TEXT
            );
            """
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def get_meta(self, key: str, default: Any = None) -> Any:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        if not row:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return row["value"]

    def set_meta(self, key: str, value: Any) -> None:
        encoded = json.dumps(value, ensure_ascii=False)
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, encoded),
        )
        self.conn.commit()

    def upsert_catalog_book(self, summary_slug: str, index_meta: Optional[Dict[str, Any]] = None) -> None:
        meta = index_meta or {}
        existing = self.conn.execute(
            "SELECT summary_slug FROM books WHERE summary_slug = ?", (summary_slug,)
        ).fetchone()
        if existing:
            return
        self.conn.execute(
            """
            INSERT INTO books(summary_slug, book_slug, title, author, subtitle, status)
            VALUES(?, ?, ?, ?, ?, 'pending')
            """,
            (
                summary_slug,
                meta.get("book_slug", summary_slug),
                meta.get("title", ""),
                meta.get("author", ""),
                meta.get("subtitle", ""),
            ),
        )
        self.conn.commit()

    def get_book_row(self, summary_slug: str) -> Optional[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM books WHERE summary_slug = ?", (summary_slug,)
        ).fetchone()

    def list_books(self) -> List[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM books ORDER BY summary_slug").fetchall()

    def mark_book_fetched(
        self,
        book: summrize_parser.BookData,
        md_path: Path,
        layout: str,
    ) -> None:
        raw_payload = json.dumps(dataclasses.asdict(book), ensure_ascii=False)
        self.conn.execute(
            """
            INSERT INTO books(
                summary_slug, book_slug, title, author, subtitle,
                primary_category, categories_json, status, snippet_count,
                raw_json, md_path, last_fetched, error, retries
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, 'fetched', ?, ?, ?, ?, NULL, 0)
            ON CONFLICT(summary_slug) DO UPDATE SET
                book_slug = excluded.book_slug,
                title = excluded.title,
                author = excluded.author,
                subtitle = excluded.subtitle,
                primary_category = excluded.primary_category,
                categories_json = excluded.categories_json,
                status = 'fetched',
                snippet_count = excluded.snippet_count,
                raw_json = excluded.raw_json,
                md_path = excluded.md_path,
                last_fetched = excluded.last_fetched,
                error = NULL
            """,
            (
                book.summary_slug,
                book.book_slug,
                book.title,
                book.author,
                book.subtitle,
                book.primary_category,
                json.dumps(book.categories, ensure_ascii=False),
                len(book.snippets),
                raw_payload,
                str(md_path),
                _utc_now_iso(),
            ),
        )
        for snip in book.snippets:
            chash = summrize_parser.snippet_content_hash(book, snip, layout=layout)
            self.conn.execute(
                """
                INSERT INTO snippets(snippet_id, summary_slug, updated_at, content_hash, snippet_type, title)
                VALUES(?, ?, ?, ?, ?, ?)
                ON CONFLICT(snippet_id) DO UPDATE SET
                    summary_slug = excluded.summary_slug,
                    updated_at = excluded.updated_at,
                    content_hash = excluded.content_hash,
                    snippet_type = excluded.snippet_type,
                    title = excluded.title
                """,
                (
                    snip.snippet_id,
                    book.summary_slug,
                    snip.updated_at,
                    chash,
                    snip.snippet_type,
                    snip.title,
                ),
            )
        self.conn.commit()

    def mark_book_failed(self, summary_slug: str, error_msg: str) -> None:
        self.conn.execute(
            """
            INSERT INTO books(summary_slug, status, error, retries, last_fetched)
            VALUES(?, 'failed', ?, 1, ?)
            ON CONFLICT(summary_slug) DO UPDATE SET
                status = 'failed',
                error = excluded.error,
                retries = books.retries + 1,
                last_fetched = excluded.last_fetched
            """,
            (summary_slug, error_msg[:500], _utc_now_iso()),
        )
        self.conn.commit()

    def load_cached_book(self, summary_slug: str) -> Optional[summrize_parser.BookData]:
        row = self.get_book_row(summary_slug)
        if not row or not row["raw_json"]:
            return None
        data = json.loads(row["raw_json"])
        snippets = [summrize_parser.SnippetData(**s) for s in data.get("snippets", [])]
        return summrize_parser.BookData(
            summary_slug=data["summary_slug"],
            book_slug=data["book_slug"],
            title=data["title"],
            author=data["author"],
            subtitle=data.get("subtitle", ""),
            primary_category=data["primary_category"],
            categories=list(data.get("categories", [])),
            snippets=snippets,
        )

    def get_summary_stats(self) -> Dict[str, Any]:
        counts = {"pending": 0, "fetched": 0, "failed": 0, "total_books": 0}
        for row in self.conn.execute("SELECT status, COUNT(*) AS cnt FROM books GROUP BY status"):
            counts[row["status"]] = row["cnt"]
            counts["total_books"] += row["cnt"]
        snip_row = self.conn.execute("SELECT COUNT(*) AS cnt FROM snippets").fetchone()
        cat_rows = self.conn.execute(
            "SELECT primary_category, COUNT(*) AS cnt FROM books WHERE status = 'fetched' "
            "GROUP BY primary_category ORDER BY cnt DESC, primary_category ASC"
        ).fetchall()
        return {
            **counts,
            "total_snippets": snip_row["cnt"] if snip_row else 0,
            "categories": [(r["primary_category"], r["cnt"]) for r in cat_rows],
            "last_catalog_sync": self.get_meta("last_catalog_sync"),
        }


def _rewrite_block_preserving_anki_state(existing_raw: str, new_raw: str) -> str:
    """
    Replace card text with `new_raw` while preserving `<!-- anki-id -->` and
    `<!-- status -->` from `existing_raw` (clearing stale `anki-hash` so
    `anki-sync-md` updates the note in Anki).
    """
    card_old = sync_md.parse_card_block(existing_raw, 0, {})
    if card_old.status in ("deleted", "delete"):
        return existing_raw

    out = new_raw
    if card_old.anki_id is not None:
        out = sync_md.upsert_directive(out, "anki-id", str(card_old.anki_id))
    # Preserve user's local status (e.g. suspend/approved/draft)
    for m in sync_md.DIRECTIVE_RE.finditer(existing_raw):
        if m.group(1).lower() == "status":
            out = sync_md.upsert_directive(out, "status", m.group(2).strip())
            break
    return out


def _generate_llm_cards_for_snippet(
    book: summrize_parser.BookData,
    snip: summrize_parser.SnippetData,
    status: str,
    llm_backend: str,
    headless: bool,
) -> List[Tuple[str, str]]:
    """
    Use `spool.capture` Loom Shuttle to distill a Summrize snippet into
    atomic Q/A or Cloze cards. Returns list of `(ext_id, formatted_block)`.
    """
    source_text = (
        f"Book: {book.title} by {book.author}\n"
        f"Category: {book.primary_category}\n"
        f"Section Type: {snip.snippet_type}\n"
        f"Heading: {snip.title}\n\n"
        f"{snip.body_md}"
    )
    generated_md, _used = capture.generate_cards_markdown(
        source_text=source_text,
        domain="cvg",
        backend=llm_backend,
        is_document=False,
        headless=headless,
    )
    # REV-006: Constitution §1 — LLM output is untrusted; strip any gate/sync
    # directives it may emit (parse is last-wins, so a raw `<!-- status: approved -->`
    # would bypass the human gate)
    # N2/N5: non-greedy value (matches DIRECTIVE_RE), and external-id included
    _gate = re.compile(
        r"<!--\s*(status|anki-id|anki-hash|anki-mod|replaces-nid|deck|tags|model|source|audio|occlusions|external-id)\s*:.*?-->",
        re.IGNORECASE | re.DOTALL,
    )
    # F6: loop to a fixed point (single-pass sub misses nested directives)
    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
        nxt = _gate.sub("", generated_md)
        if nxt == generated_md:
            break
        generated_md = nxt
    raw_blocks = sync_md.split_card_blocks(generated_md)
    tags = summrize_parser.build_snippet_tags(book, snip)
    tags_str = ", ".join(tags)
    results: List[Tuple[str, str]] = []
    for idx, blk in enumerate(raw_blocks):
        clean_blk = blk.strip()
        if not clean_blk:
            continue
        # F6 (round-8): scraped snippet_id is untrusted — sanitize before
        # interpolating into a directive (same treatment as format_snippet_card)
        ext_id = f"summrize:{summrize_parser.sanitize_directive_text(snip.snippet_id)}#{idx + 1}"
        formatted = (
            f"<!-- external-id: {ext_id} -->\n"
            f"<!-- tags: [{tags_str}] -->\n"
            f"<!-- status: {status} -->\n"
            f"{clean_blk}"
        )
        results.append((ext_id, formatted))
    return results


def book_md_path(
    out_dir: Path,
    book: summrize_parser.BookData,
) -> Path:
    cat_dir = summrize_parser.sanitize_fs_segment(book.primary_category)
    fname = f"{summrize_parser.sanitize_fs_segment(book.book_slug)}.cards.md"
    return out_dir / cat_dir / fname


def write_book_cards_md(
    book: summrize_parser.BookData,
    out_dir: Path,
    deck_root: str = DEFAULT_DECK_ROOT,
    status: str = "draft",  # REV-004: LEARNING-CONSTITUTION §1 — drafts until human-approved
    layout: str = "recall",
    allowed_types: Optional[Sequence[str]] = None,
    overwrite_existing: bool = False,
    use_llm: bool = False,
    llm_backend: str = "auto",
    headless: bool = False,
) -> Tuple[Path, Dict[str, int]]:
    """
    Write or non-destructively merge a book's `.cards.md` file.

    Returns `(md_path, {"new": int, "kept": int, "updated": int, "written": bool})`.
    """
    target_path = book_md_path(out_dir, book)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    type_filter = set(allowed_types) if allowed_types else set(summrize_parser.ALL_SNIPPET_TYPES)
    selected = [s for s in book.snippets if s.snippet_type in type_filter]

    desired_cards: List[Tuple[str, str]] = []
    for snip in selected:
        if use_llm:
            llm_cards = _generate_llm_cards_for_snippet(
                book, snip, status=status, llm_backend=llm_backend, headless=headless
            )
            if llm_cards:
                desired_cards.extend(llm_cards)
                continue
        ext_id = f"summrize:{snip.snippet_id}"
        desired_cards.append(
            (
                ext_id,
                summrize_parser.format_snippet_card(
                    book, snip, status=status, layout=layout
                ),
            )
        )

    merge_stats = {"new": 0, "kept": 0, "updated": 0, "written": 0}
    fm = summrize_parser.format_book_frontmatter(book, deck_root=deck_root, status=status)

    if not target_path.exists():
        if not desired_cards:
            return target_path, merge_stats
        body = "\n---\n\n".join(blk.strip() for _, blk in desired_cards)
        sync_md.atomic_write_text(target_path, f"{fm}\n{body}\n")
        merge_stats["new"] = len(desired_cards)
        merge_stats["written"] = 1
        return target_path, merge_stats

    existing_text = target_path.read_text(encoding="utf-8")
    existing_meta, existing_body = sync_md.parse_frontmatter(existing_text)
    existing_blocks = sync_md.split_card_blocks(existing_body)

    existing_by_ext: Dict[str, str] = {}
    untracked_blocks: List[str] = []
    for idx, raw_blk in enumerate(existing_blocks):
        parsed = sync_md.parse_card_block(raw_blk, idx, existing_meta)
        if parsed.external_id:
            existing_by_ext[parsed.external_id] = raw_blk.strip()
        else:
            untracked_blocks.append(raw_blk.strip())

    # If file already exists and we are not overwriting, check if anything new needs appending
    new_items = [(eid, blk) for eid, blk in desired_cards if eid not in existing_by_ext]
    if not overwrite_existing and not new_items:
        merge_stats["kept"] = len(existing_by_ext)
        return target_path, merge_stats

    final_blocks: List[str] = []
    desired_map = dict(desired_cards)
    seen_eids: set[str] = set()

    # Preserve existing order for tracked blocks
    for idx, raw_blk in enumerate(existing_blocks):
        parsed = sync_md.parse_card_block(raw_blk, idx, existing_meta)
        eid = parsed.external_id
        if not eid:
            final_blocks.append(raw_blk.strip())
            continue
        seen_eids.add(eid)
        if overwrite_existing and eid in desired_map:
            rewritten = _rewrite_block_preserving_anki_state(raw_blk.strip(), desired_map[eid])
            if rewritten.strip() != raw_blk.strip():
                merge_stats["updated"] += 1
            else:
                merge_stats["kept"] += 1
            final_blocks.append(rewritten.strip())
        else:
            merge_stats["kept"] += 1
            final_blocks.append(raw_blk.strip())

    # Append brand-new snippets in chapter/section order
    for eid, blk in desired_cards:
        if eid not in seen_eids:
            final_blocks.append(blk.strip())
            merge_stats["new"] += 1

    # Preserve original frontmatter if present
    fm_prefix = fm
    if existing_meta:
        lines = existing_text.splitlines(keepends=True)
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                fm_prefix = "".join(lines[: i + 1])
                break

    joined = "\n\n---\n\n".join(b for b in final_blocks if b)
    new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if joined else f"{fm_prefix.rstrip()}\n"
    if new_content != existing_text:
        sync_md.atomic_write_text(target_path, new_content)
        merge_stats["written"] = 1
    return target_path, merge_stats


def sync_catalog(
    http: HttpClient,
    store: StateStore,
    refresh: bool = False,
) -> Tuple[List[str], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, int]]:
    """
    Ensure book catalog, category counts, and category ID map are populated in `StateStore`.
    """
    cached_slugs = [r["summary_slug"] for r in store.list_books()]
    cached_cat_counts = store.get_meta("category_counts", {})
    cached_cat_id_map = store.get_meta("category_id_map", {})
    cached_book_index = store.get_meta("book_index_by_slug", {})

    if cached_slugs and not refresh:
        return cached_slugs, cached_book_index, cached_cat_id_map, cached_cat_counts

    sitemap_xml = http.get_text(f"{summrize_parser.SUMMRIZE_BASE_URL}/sitemap.xml")
    slugs = summrize_parser.parse_sitemap_book_slugs(sitemap_xml)

    cats_html = http.get_text(f"{summrize_parser.SUMMRIZE_BASE_URL}/categories")
    categories_info = summrize_parser.parse_categories_page(cats_html)
    cat_counts = {title: int(info.get("count") or 0) for title, info in categories_info.items()}

    books_html = http.get_text(f"{summrize_parser.SUMMRIZE_BASE_URL}/books")
    index_books, cat_id_map = summrize_parser.parse_books_index_page(books_html)
    book_index_by_slug = {b["summary_slug"]: b for b in index_books if b.get("summary_slug")}

    for slug in book_index_by_slug:
        if slug not in slugs:
            slugs.append(slug)

    for slug in slugs:
        store.upsert_catalog_book(slug, book_index_by_slug.get(slug))

    store.set_meta("categories_info", categories_info)
    store.set_meta("category_counts", cat_counts)
    store.set_meta("category_id_map", cat_id_map)
    store.set_meta("book_index_by_slug", book_index_by_slug)
    store.set_meta("last_catalog_sync", _utc_now_iso())

    return slugs, book_index_by_slug, cat_id_map, cat_counts


def print_status_report(store: StateStore) -> None:
    stats = store.get_summary_stats()
    print(f"Summrize State DB: {store.db_path}")
    print(f"Last catalog sync: {stats['last_catalog_sync'] or 'never'}")
    print(
        f"Books: total={stats['total_books']} fetched={stats['fetched']} "
        f"pending={stats['pending']} failed={stats['failed']}"
    )
    print(f"Total snippets tracked: {stats['total_snippets']}")
    if stats["categories"]:
        print("Categories:")
        for cat, cnt in stats["categories"]:
            print(f"  - {cat}: {cnt} book(s)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-summrize",
        description="Idempotent, resumable scraper for summrize.com -> .cards.md / AnkiConnect / .apkg.",
    )
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT_DIR),
        help=f"Output root directory for .cards.md files (default: {DEFAULT_OUT_DIR}).",
    )
    parser.add_argument(
        "--state-dir",
        default=str(DEFAULT_STATE_DIR),
        help=f"State & cache directory (default: {DEFAULT_STATE_DIR}).",
    )
    parser.add_argument(
        "--deck-root",
        default=DEFAULT_DECK_ROOT,
        help=f"Root Anki deck name (default: {DEFAULT_DECK_ROOT}).",
    )
    parser.add_argument(
        "--layout",
        choices=("recall", "reading"),
        default="recall",
        help="Card Front/Back layout (default: recall).",
    )
    parser.add_argument(
        "--status",
        choices=("approved", "suspend", "draft"),
        default="draft",  # REV-004: LEARNING-CONSTITUTION §1 — scraped summaries are drafts until human-approved
        help="Initial card status directive (default: draft — human gate per LEARNING-CONSTITUTION §1).",
    )
    parser.add_argument(
        "--types",
        default=",".join(summrize_parser.ALL_SNIPPET_TYPES),
        help="Comma-separated snippet types to include (default: all 5).",
    )
    parser.add_argument(
        "--category",
        action="append",
        default=[],
        help="Filter to books matching this category (repeatable, case-insensitive).",
    )
    parser.add_argument(
        "--book",
        action="append",
        default=[],
        help="Filter to specific book slug or title substring (repeatable).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Maximum number of books to process in this run (0 = all).",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-fetch catalog and already-fetched books from summrize.com.",
    )
    parser.add_argument(
        "--retry-failed",
        action="store_true",
        help="Only process books currently marked as failed.",
    )
    parser.add_argument(
        "--rebuild-only",
        action="store_true",
        help="Rebuild .cards.md / .apkg from cached SQLite data with zero network requests.",
    )
    parser.add_argument(
        "--overwrite-existing",
        action="store_true",
        help="Overwrite existing card text in .cards.md while preserving anki-id and deleted status.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.35,
        help="Minimum delay in seconds between HTTP requests (default: 0.35).",
    )
    parser.add_argument(
        "--llm",
        action="store_true",
        help="Distill cards into atomic Q/A or Cloze via Loom Shuttle.",
    )
    parser.add_argument(
        "--llm-backend",
        default="auto",
        choices=("auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"),
        help="Loom Shuttle / LLM backend when --llm is enabled (default: auto).",
    )
    parser.add_argument(
        "--headless",
        dest="headless",
        action="store_true",
        default=False,
        help="Run Loom Shuttle in headless mode (default: False).",
    )
    parser.add_argument(
        "--no-headless",
        dest="headless",
        action="store_false",
        help="Run Loom Shuttle visibly (default).",
    )
    parser.add_argument(
        "--sync",
        action="store_true",
        help="Sync generated .cards.md files into Anki via AnkiConnect.",
    )
    parser.add_argument(
        "--url",
        default=sync_md.DEFAULT_ANKICONNECT_URL,
        help=f"AnkiConnect endpoint for --sync (default: {sync_md.DEFAULT_ANKICONNECT_URL}).",
    )
    parser.add_argument(
        "--push-drafts-suspended",
        action="store_true",
        help="Forward --push-drafts-suspended to anki-sync-md when --sync is used.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Pass --dry-run to anki-sync-md when --sync is used.",
    )
    parser.add_argument(
        "--apkg",
        default="",
        help="Export generated .cards.md files to an offline .apkg file at this path.",
    )
    parser.add_argument(
        "--include-drafts", action="store_true",
        help="With --apkg: include status:draft cards (default: approved/suspended only — LEARNING-CONSTITUTION §1).",
    )
    parser.add_argument(
        "--status-report",
        action="store_true",
        help="Print progress summary from state.db and exit.",
    )
    parser.add_argument(
        "--list-categories",
        action="store_true",
        help="Fetch/show Summrize categories with card counts and exit.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir).expanduser().resolve()
    state_dir = Path(args.state_dir).expanduser().resolve()
    allowed_types = [t.strip() for t in args.types.split(",") if t.strip()]
    invalid_types = [t for t in allowed_types if t not in summrize_parser.ALL_SNIPPET_TYPES]
    if invalid_types:
        print(
            f"Error: invalid --types {invalid_types}. Valid: {summrize_parser.ALL_SNIPPET_TYPES}",
            file=sys.stderr,
        )
        return 2

    store = StateStore(state_dir)
    http = HttpClient(delay=args.delay)

    try:
        if args.status_report:
            print_status_report(store)
            return 0

        if args.list_categories:
            cats_info = store.get_meta("categories_info", {})
            if not cats_info or args.refresh:
                _, _, _, _ = sync_catalog(http, store, refresh=True)
                cats_info = store.get_meta("categories_info", {})
            for title, info in sorted(
                cats_info.items(), key=lambda kv: (-int(kv[1].get("count") or 0), kv[0])
            ):
                emoji = info.get("emoji") or ""
                cnt = info.get("count") or 0
                print(f"{cnt:4d}  {emoji} {title}".strip())
            return 0

        if args.rebuild_only:
            slugs = [r["summary_slug"] for r in store.list_books() if r["status"] == "fetched"]
            book_index_by_slug: Dict[str, Dict[str, Any]] = store.get_meta("book_index_by_slug", {})
            cat_id_map: Dict[str, Dict[str, Any]] = store.get_meta("category_id_map", {})
            cat_counts: Dict[str, int] = store.get_meta("category_counts", {})
        else:
            slugs, book_index_by_slug, cat_id_map, cat_counts = sync_catalog(
                http, store, refresh=args.refresh
            )

        # Apply --retry-failed, --book filters
        book_filters = [b.lower() for b in args.book]
        cat_filters = [c.lower() for c in args.category]

        target_slugs: List[str] = []
        for slug in slugs:
            row = store.get_book_row(slug)
            if args.retry_failed and (not row or row["status"] != "failed"):
                continue
            if book_filters:
                title_lower = (row["title"] if row and row["title"] else "").lower()
                if not any(f in slug.lower() or f in title_lower for f in book_filters):
                    continue
            target_slugs.append(slug)

        if args.limit and args.limit > 0 and not cat_filters:
            target_slugs = target_slugs[: args.limit]

        total = len(target_slugs)
        processed_md_files: List[Path] = []
        run_stats = {"fetched": 0, "skipped_cached": 0, "failed": 0, "cards_new": 0, "cards_updated": 0}

        for idx, slug in enumerate(target_slugs, start=1):
            row = store.get_book_row(slug)
            cached_book = store.load_cached_book(slug)

            need_fetch = (
                not args.rebuild_only
                and (args.refresh or not row or row["status"] != "fetched" or cached_book is None)
            )

            if need_fetch:
                url = f"{summrize_parser.SUMMRIZE_BASE_URL}/books/{slug}"
                try:
                    html_text = http.get_text(url)
                    book = summrize_parser.parse_book_page(
                        html_text,
                        summary_slug=slug,
                        category_id_map=cat_id_map,
                        category_counts=cat_counts,
                        index_book_meta=book_index_by_slug.get(slug),
                    )
                    run_stats["fetched"] += 1
                except Exception as exc:
                    store.mark_book_failed(slug, str(exc))
                    run_stats["failed"] += 1
                    print(f"[{idx:3d}/{total}] FAILED  {slug}: {exc}", file=sys.stderr)
                    continue
            else:
                assert cached_book is not None
                book = cached_book
                run_stats["skipped_cached"] += 1

            # Category filter (applied after knowing book categories)
            if cat_filters:
                book_cats_lower = {c.lower() for c in [book.primary_category, *book.categories]}
                if not any(cf in book_cats_lower for cf in cat_filters):
                    if need_fetch:
                        # Still cache fetched book in SQLite so we don't re-fetch next time
                        md_dest = book_md_path(out_dir, book)
                        store.mark_book_fetched(book, md_dest, layout=args.layout)
                    continue

            md_path, mstats = write_book_cards_md(
                book=book,
                out_dir=out_dir,
                deck_root=args.deck_root,
                status=args.status,
                layout=args.layout,
                allowed_types=allowed_types,
                overwrite_existing=args.overwrite_existing,
                use_llm=args.llm,
                llm_backend=args.llm_backend,
                headless=args.headless,
            )
            if need_fetch:
                store.mark_book_fetched(book, md_path, layout=args.layout)
            if md_path.is_file():
                processed_md_files.append(md_path)

            run_stats["cards_new"] += mstats["new"]
            run_stats["cards_updated"] += mstats["updated"]
            action_tag = "FETCHED" if need_fetch else "CACHED "
            print(
                f"[{idx:3d}/{total}] {action_tag} '{book.title}' -> "
                f"{summrize_parser.build_book_deck_name(book, args.deck_root)} "
                f"({len(book.snippets)} snippets; new={mstats['new']}, kept={mstats['kept']}, upd={mstats['updated']})"
            )

            if args.limit and args.limit > 0 and cat_filters and len(processed_md_files) >= args.limit:
                break

        print(
            f"\nSummrize summary: fetched={run_stats['fetched']} cached={run_stats['skipped_cached']} "
            f"failed={run_stats['failed']} new_cards={run_stats['cards_new']} updated_cards={run_stats['cards_updated']}"
        )

        if args.apkg:
            apkg_path = Path(args.apkg).expanduser().resolve()
            md_for_apkg = processed_md_files if (args.book or args.category or args.limit) else sorted(out_dir.rglob("*.cards.md"))
            apkg_stats = apkg_export.export_cards_md_to_apkg(
                md_for_apkg,
                apkg_path,
                # REV-006: drafts only enter an .apkg when explicitly requested
                include_drafts=bool(getattr(args, "include_drafts", False)),
            )
            print(
                f"APKG exported -> {apkg_path} "
                f"(notes={apkg_stats['notes']}, cards={apkg_stats['cards']}, decks={apkg_stats['decks']}, skipped={apkg_stats['skipped']})"
            )

        if args.sync:
            sync_targets = [str(p) for p in processed_md_files] if processed_md_files else [str(out_dir)]
            sync_argv = ["--url", args.url]
            if args.push_drafts_suspended:
                sync_argv.append("--push-drafts-suspended")
            if args.dry_run:
                sync_argv.append("--dry-run")
            sync_argv.extend(sync_targets)
            sync_rc = sync_md.main(sync_argv)
            if sync_rc != 0:
                return sync_rc

        return 1 if run_stats["failed"] > 0 else 0
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
