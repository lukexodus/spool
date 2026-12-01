#!/usr/bin/env python3
"""
summrize_parser.py - Pure-stdlib Next.js RSC Flight parser, Sanity Portable Text
converter, and Anki Markdown formatter for summrize.com.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


SUMMRIZE_BASE_URL = "https://www.summrize.com"
ALL_SNIPPET_TYPES = ("summary", "framework", "actionable", "caseStudy", "quote")

SNIPPET_TYPE_LABELS: Dict[str, str] = {
    "summary": "Summary",
    "framework": "Framework",
    "actionable": "Actionable",
    "caseStudy": "Case Study",
    "quote": "Quote",
}

_SCRIPT_RE = re.compile(r"<script[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_FLIGHT_REC_HDR_RE = re.compile(rb"^([0-9a-fA-F]+):")
_FLIGHT_TEXT_HDR_RE = re.compile(rb"^T([0-9a-fA-F]+),")
_HEX_REF_RE = re.compile(r"^\$([0-9a-fA-F]+)$")


@dataclass
class SnippetData:
    snippet_id: str
    title: str
    snippet_type: str
    body_md: str
    chapter: Optional[int]
    section: Optional[int]
    categories: List[str]
    updated_at: str = ""
    original_index: int = 0


@dataclass
class BookData:
    summary_slug: str
    book_slug: str
    title: str
    author: str
    subtitle: str
    primary_category: str
    categories: List[str]
    snippets: List[SnippetData] = field(default_factory=list)


def extract_rsc_stream(html: str) -> str:
    """Extract and concatenate all Next.js App Router `self.__next_f.push([1, ...])` payloads."""
    decoder = json.JSONDecoder()
    chunks: List[str] = []
    marker = "self.__next_f.push("

    for m in _SCRIPT_RE.finditer(html):
        script_body = m.group(1)
        if marker not in script_body:
            continue
        pos = 0
        while True:
            idx = script_body.find(marker, pos)
            if idx == -1:
                break
            arg_start = idx + len(marker)
            while arg_start < len(script_body) and script_body[arg_start].isspace():
                arg_start += 1
            try:
                arr, end_pos = decoder.raw_decode(script_body, arg_start)
                pos = end_pos
            except json.JSONDecodeError:
                pos = arg_start + 1
                continue
            if (
                isinstance(arr, list)
                and len(arr) >= 2
                and arr[0] == 1
                and isinstance(arr[1], str)
            ):
                chunks.append(arr[1])

    return "".join(chunks)


def parse_rsc_flight(stream: str) -> Dict[str, Any]:
    """
    Parse a React Server Components Flight stream into `{record_id: decoded_value}`.

    Handles length-prefixed `T<hexlen>,<bytes>` text chunks that have NO trailing newline
    before the next record ID.
    """
    buf = stream.encode("utf-8")
    n = len(buf)
    pos = 0
    records: Dict[str, Any] = {}

    while pos < n:
        while pos < n and buf[pos : pos + 1] in (b"\n", b"\r"):
            pos += 1
        if pos >= n:
            break

        hdr = _FLIGHT_REC_HDR_RE.match(buf[pos : pos + 32])
        if not hdr:
            nl = buf.find(b"\n", pos)
            if nl == -1:
                break
            pos = nl + 1
            continue

        rec_id = hdr.group(1).decode("ascii")
        pos += hdr.end()

        t_hdr = _FLIGHT_TEXT_HDR_RE.match(buf[pos : pos + 32])
        if t_hdr:
            byte_len = int(t_hdr.group(1).decode("ascii"), 16)
            pos += t_hdr.end()
            raw_bytes = buf[pos : pos + byte_len]
            pos += byte_len
            records[rec_id] = raw_bytes.decode("utf-8", errors="replace")
            continue

        nl = buf.find(b"\n", pos)
        if nl == -1:
            line_bytes = buf[pos:]
            pos = n
        else:
            line_bytes = buf[pos:nl]
            pos = nl + 1

        line_str = line_bytes.decode("utf-8", errors="replace").strip()
        if not line_str:
            continue

        if line_str[0] in ('[', '{', '"', '-', '0', '1', '2', '3', '4', '5', '6', '7', '8', '9') or line_str in (
            "null",
            "true",
            "false",
        ):
            try:
                records[rec_id] = json.loads(line_str)
            except json.JSONDecodeError:
                records[rec_id] = line_str
        else:
            records[rec_id] = line_str

    return records


def resolve_rsc_refs(
    obj: Any,
    records: Dict[str, Any],
    max_depth: int = 25,
    visiting: Optional[set[str]] = None,
) -> Any:
    """Recursively resolve `$<hex_id>` RSC references with cycle protection."""
    if max_depth <= 0:
        return obj
    if visiting is None:
        visiting = set()

    if isinstance(obj, str):
        m = _HEX_REF_RE.match(obj)
        if m:
            ref = m.group(1)
            if ref in records and ref not in visiting:
                visiting.add(ref)
                try:
                    return resolve_rsc_refs(records[ref], records, max_depth - 1, visiting)
                finally:
                    visiting.remove(ref)
        return obj

    if isinstance(obj, list):
        return [resolve_rsc_refs(item, records, max_depth - 1, visiting) for item in obj]

    if isinstance(obj, dict):
        return {
            k: resolve_rsc_refs(v, records, max_depth - 1, visiting)
            for k, v in obj.items()
        }

    return obj


def parse_html_rsc_records(html: str) -> Dict[str, Any]:
    """Convenience helper: extract Flight stream from HTML and parse all records."""
    stream = extract_rsc_stream(html)
    if not stream:
        return {}
    return parse_rsc_flight(stream)


def parse_sitemap_book_slugs(xml_text: str) -> List[str]:
    """Extract sorted unique `/books/<slug>` slugs from Summrize `sitemap.xml`."""
    root = ET.fromstring(xml_text)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [el.text.strip() for el in root.findall(".//s:loc", ns) if el.text]
    if not locs:
        locs = [el.text.strip() for el in root.findall(".//loc") if el.text]

    seen: set[str] = set()
    slugs: List[str] = []
    for url in locs:
        parsed = urllib.parse.urlparse(url)
        if parsed.path.startswith("/books/") and len(parsed.path) > len("/books/"):
            slug = parsed.path[len("/books/") :].strip("/")
            if slug and slug not in seen:
                seen.add(slug)
                slugs.append(slug)
    return slugs


def parse_categories_page(html: str) -> Dict[str, Dict[str, Any]]:
    """Extract `{category_title: {title, emoji, count, url}}` from `/categories` HTML."""
    records = parse_html_rsc_records(html)
    categories: Dict[str, Dict[str, Any]] = {}

    def collect_texts(node: Any, out: List[Any]) -> None:
        if isinstance(node, (str, int)):
            out.append(node)
        elif isinstance(node, list):
            for x in node:
                collect_texts(x, out)
        elif isinstance(node, dict) and "children" in node:
            collect_texts(node["children"], out)

    def walk(node: Any) -> None:
        if isinstance(node, list):
            if (
                len(node) >= 4
                and isinstance(node[3], dict)
                and isinstance(node[3].get("href"), str)
                and node[3]["href"].startswith("/categories/")
            ):
                href = node[3]["href"]
                slug_title = urllib.parse.unquote(href[len("/categories/") :]).strip("/")
                texts: List[Any] = []
                collect_texts(node[3].get("children"), texts)
                emoji = ""
                count = 0
                title = slug_title
                for item in texts:
                    if isinstance(item, int):
                        count = item
                    elif isinstance(item, str) and item and item not in ("$", "p", "div", "span"):
                        if item == slug_title:
                            title = item
                        elif len(item) <= 4 and not item.isascii():
                            emoji = item
                if title:
                    categories[title] = {
                        "title": title,
                        "emoji": emoji,
                        "count": count,
                        "url": f"{SUMMRIZE_BASE_URL}{href}",
                    }
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)

    for val in records.values():
        if isinstance(val, (list, dict)):
            walk(resolve_rsc_refs(val, records))

    return categories


def parse_books_index_page(
    html: str,
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """
    Extract book entries and category `_id -> info` map from `/books` HTML.
    """
    records = parse_html_rsc_records(html)
    books_by_slug: Dict[str, Dict[str, Any]] = {}
    cat_id_map: Dict[str, Dict[str, Any]] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            ntype = node.get("_type")
            if ntype == "category" and node.get("_id") and node.get("title"):
                cat_id_map[str(node["_id"])] = {
                    "title": str(node["title"]).strip(),
                    "size": node.get("categorySize"),
                    "type": node.get("categoryType"),
                    "emoji": node.get("emoji") or "",
                }
            if isinstance(node.get("book"), dict) and isinstance(node.get("slug"), dict):
                summary_slug = str(node["slug"].get("current") or "").strip()
                book = node["book"]
                if summary_slug and summary_slug not in books_by_slug:
                    cat_refs = []
                    for c in book.get("categories") or []:
                        if isinstance(c, dict) and c.get("_ref"):
                            cat_refs.append(str(c["_ref"]))
                        elif isinstance(c, dict) and c.get("title"):
                            cat_refs.append(str(c["title"]))
                    books_by_slug[summary_slug] = {
                        "summary_slug": summary_slug,
                        "book_slug": str((book.get("slug") or {}).get("current") or summary_slug),
                        "title": str(book.get("title") or summary_slug).strip(),
                        "author": str(book.get("author") or "").strip(),
                        "subtitle": str(book.get("subtitle") or "").strip(),
                        "book_id": str(book.get("_id") or ""),
                        "category_refs": cat_refs,
                    }
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for val in records.values():
        if isinstance(val, (list, dict)):
            walk(resolve_rsc_refs(val, records))

    return list(books_by_slug.values()), cat_id_map


def _apply_span_marks(text: str, marks: List[str], mark_defs: Dict[str, Dict[str, Any]]) -> str:
    """Wrap Portable Text span with Markdown inline formatting while keeping outer spaces outside."""
    if not text:
        return ""

    # Handle link markDefs first
    link_href: Optional[str] = None
    for mk in marks:
        if mk in mark_defs and mark_defs[mk].get("_type") == "link":
            href = mark_defs[mk].get("href")
            if isinstance(href, str) and href.strip():
                link_href = href.strip()
                break

    leading = text[: len(text) - len(text.lstrip())]
    trailing = text[len(text.rstrip()) :]
    core = text.strip()
    if not core:
        return text

    if "code" in marks:
        core = f"`{core.replace('`', '')}`"
    if "strong" in marks:
        core = f"**{core}**"
    if "em" in marks:
        core = f"*{core}*"
    if "strike-through" in marks:
        core = f"~~{core}~~"
    if link_href:
        core = f"[{core}]({link_href})"

    return f"{leading}{core}{trailing}"


def portable_text_to_markdown(blocks: Any) -> str:
    """Convert Sanity Portable Text blocks into clean Markdown."""
    if isinstance(blocks, str):
        return blocks.strip()
    if not isinstance(blocks, list):
        return ""

    out_parts: List[str] = []
    ol_counter = 0
    prev_was_list = False

    for blk in blocks:
        if not isinstance(blk, dict):
            continue
        btype = blk.get("_type", "block")
        if btype != "block":
            # Gracefully handle embedded image or unknown block types without crashing
            if btype == "image":
                alt = str(blk.get("alt") or "Image").strip()
                asset_ref = str(((blk.get("asset") or {}).get("_ref")) or "")
                if asset_ref.startswith("image-"):
                    parts = asset_ref[len("image-") :].rsplit("-", 1)
                    if len(parts) == 2:
                        img_url = f"https://cdn.sanity.io/images/dzvn57js/production/{parts[0]}.{parts[1]}"
                        out_parts.append(f"![{alt}]({img_url})")
            continue

        mark_defs: Dict[str, Dict[str, Any]] = {}
        for md in blk.get("markDefs") or []:
            if isinstance(md, dict) and md.get("_key"):
                mark_defs[str(md["_key"])] = md

        spans: List[str] = []
        for ch in blk.get("children") or []:
            if isinstance(ch, dict):
                txt = str(ch.get("text") or "")
                marks = [str(m) for m in (ch.get("marks") or [])]
                spans.append(_apply_span_marks(txt, marks, mark_defs))
        line_text = "".join(spans).strip()
        if not line_text:
            continue

        list_item = blk.get("listItem")
        level = int(blk.get("level") or 1)
        indent = "  " * max(0, level - 1)
        style = str(blk.get("style") or "normal")

        if list_item == "bullet":
            if not prev_was_list and out_parts:
                out_parts.append("")
            ol_counter = 0
            out_parts.append(f"{indent}- {line_text}")
            prev_was_list = True
        elif list_item == "number":
            if not prev_was_list and out_parts:
                out_parts.append("")
            ol_counter += 1
            out_parts.append(f"{indent}{ol_counter}. {line_text}")
            prev_was_list = True
        else:
            if prev_was_list:
                out_parts.append("")
            ol_counter = 0
            prev_was_list = False
            if style == "blockquote":
                for qline in line_text.splitlines():
                    out_parts.append(f"> {qline}")
                out_parts.append("")
            elif style in ("h1", "h2", "h3", "h4"):
                out_parts.append(f"**{line_text}**")
                out_parts.append("")
            else:
                out_parts.append(line_text)
                out_parts.append("")

    rendered = "\n".join(out_parts).strip()
    rendered = re.sub(r"\n{3,}", "\n\n", rendered)
    return sanitize_card_body_for_sync_md(rendered)


def sanitize_card_body_for_sync_md(text: str) -> str:
    """
    Ensure card body never contains standalone `---` (card separator) or
    line-leading `Q:` / `A:` markers that would confuse `sync_md.py`.
    """
    safe_lines: List[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if "<!--" in line or "-->" in line:
            line = line.replace("<!--", "&lt;!--")  # REV-004: no directive injection from scraped text
        stripped = line.strip()
        if stripped == "---":
            safe_lines.append("— — —")
        elif re.match(r"^Q:\s*", line):
            safe_lines.append(re.sub(r"^Q:\s*", "**Q:** ", line))
        elif re.match(r"^A:\s*", line):
            safe_lines.append(re.sub(r"^A:\s*", "**A:** ", line))
        else:
            safe_lines.append(line)
    return "\n".join(safe_lines).strip()


def choose_primary_category(
    book_categories: List[Dict[str, Any]],
    snippet_categories: List[Dict[str, Any]],
    category_counts: Optional[Dict[str, int]] = None,
) -> str:
    """
    Pick ONE canonical primary category for a book to avoid duplicate cards across decks.

    Prefers book-level `categorySize == 1` categories with the highest global count,
    falling back to snippet category frequency if book-level categories are empty.
    """
    counts = category_counts or {}

    def score_cat(title: str, size: Optional[int], freq: int = 0) -> Tuple[int, int, int, str]:
        is_top = 1 if size == 1 else 0
        global_cnt = int(counts.get(title, 0))
        # Sort descending on is_top, freq, global_cnt; ascending on title
        return (-is_top, -freq, -global_cnt, title.lower())

    valid_book_cats = [c for c in book_categories if isinstance(c, dict) and c.get("title")]
    if valid_book_cats:
        best = min(
            valid_book_cats,
            key=lambda c: score_cat(str(c["title"]), c.get("size")),
        )
        return str(best["title"]).strip()

    if snippet_categories:
        freq_counter: Counter[str] = Counter()
        size_by_title: Dict[str, Optional[int]] = {}
        for c in snippet_categories:
            if isinstance(c, dict) and c.get("title"):
                t = str(c["title"]).strip()
                freq_counter[t] += 1
                if t not in size_by_title or size_by_title[t] is None:
                    size_by_title[t] = c.get("size")
        if freq_counter:
            best_title = min(
                freq_counter.keys(),
                key=lambda t: score_cat(t, size_by_title.get(t), freq_counter[t]),
            )
            return best_title

    return "Uncategorized"


def parse_book_page(
    html: str,
    summary_slug: str,
    category_id_map: Optional[Dict[str, Dict[str, Any]]] = None,
    category_counts: Optional[Dict[str, int]] = None,
    index_book_meta: Optional[Dict[str, Any]] = None,
) -> BookData:
    """Parse a Summrize `/books/<slug>` page into structured `BookData`."""
    records = parse_html_rsc_records(html)
    cat_map = category_id_map or {}

    snippets_by_id: Dict[str, Dict[str, Any]] = {}
    snippet_order: List[str] = []
    book_objs: List[Dict[str, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            ntype = node.get("_type")
            if ntype == "snippet" and node.get("_id") and "body" in node:
                sid = str(node["_id"])
                if sid not in snippets_by_id:
                    snippets_by_id[sid] = node
                    snippet_order.append(sid)
                return
            if ntype == "book" and node.get("title"):
                book_objs.append(node)
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for val in records.values():
        if isinstance(val, (list, dict)):
            walk(resolve_rsc_refs(val, records))

    # Gather book metadata from snippet.book, standalone book_objs, or index/HTML fallback
    book_meta: Dict[str, Any] = {}
    for sid in snippet_order:
        b = snippets_by_id[sid].get("book")
        if isinstance(b, dict) and b.get("title"):
            book_meta = b
            break
    if not book_meta and book_objs:
        book_meta = book_objs[0]

    title = str(
        book_meta.get("title")
        or (index_book_meta or {}).get("title")
        or ""
    ).strip()
    if not title:
        tm = _TITLE_RE.search(html)
        if tm:
            title = tm.group(1).split(" by ")[0].split(":")[0].strip()
    if not title:
        title = summary_slug

    author = str(
        book_meta.get("author")
        or (index_book_meta or {}).get("author")
        or "Unknown Author"
    ).strip()
    subtitle = str(
        book_meta.get("subtitle")
        or (index_book_meta or {}).get("subtitle")
        or ""
    ).strip()
    book_slug = str(
        (book_meta.get("slug") or {}).get("current")
        or (index_book_meta or {}).get("book_slug")
        or summary_slug
    ).strip()

    # Resolve book-level categories
    resolved_book_cats: List[Dict[str, Any]] = []
    for c in book_meta.get("categories") or []:
        if isinstance(c, dict):
            if c.get("title"):
                resolved_book_cats.append({"title": c["title"], "size": c.get("categorySize")})
            elif c.get("_ref") and str(c["_ref"]) in cat_map:
                info = cat_map[str(c["_ref"])]
                resolved_book_cats.append({"title": info["title"], "size": info.get("size")})

    if not resolved_book_cats and index_book_meta:
        for ref in index_book_meta.get("category_refs") or []:
            if ref in cat_map:
                info = cat_map[ref]
                resolved_book_cats.append({"title": info["title"], "size": info.get("size")})

    # Convert snippets
    parsed_snippets: List[SnippetData] = []
    all_snippet_cat_dicts: List[Dict[str, Any]] = []
    seen_all_cat_titles: set[str] = set()
    all_cat_titles: List[str] = []

    for c in resolved_book_cats:
        ct = str(c["title"]).strip()
        if ct and ct not in seen_all_cat_titles:
            seen_all_cat_titles.add(ct)
            all_cat_titles.append(ct)

    for idx, sid in enumerate(snippet_order):
        raw = snippets_by_id[sid]
        snip_cats: List[str] = []
        for c in raw.get("categories") or []:
            if isinstance(c, dict):
                ct = c.get("title")
                if not ct and c.get("_ref") and str(c["_ref"]) in cat_map:
                    ct = cat_map[str(c["_ref"])]["title"]
                if ct:
                    ct_s = str(ct).strip()
                    snip_cats.append(ct_s)
                    all_snippet_cat_dicts.append({"title": ct_s, "size": c.get("categorySize")})
                    if ct_s not in seen_all_cat_titles:
                        seen_all_cat_titles.add(ct_s)
                        all_cat_titles.append(ct_s)

        body_md = portable_text_to_markdown(raw.get("body"))
        snip_title = str(raw.get("title") or "").strip()
        if not snip_title:
            first_line = body_md.splitlines()[0] if body_md else "Key Idea"
            snip_title = first_line[:80].strip()

        parsed_snippets.append(
            SnippetData(
                snippet_id=sid,
                title=snip_title,
                snippet_type=str(raw.get("snippetType") or "summary").strip(),
                body_md=body_md,
                chapter=raw.get("chapter") if isinstance(raw.get("chapter"), int) else None,
                section=raw.get("section") if isinstance(raw.get("section"), int) else None,
                categories=snip_cats,
                updated_at=str(raw.get("_updatedAt") or ""),
                original_index=idx,
            )
        )

    parsed_snippets.sort(
        key=lambda s: (
            s.chapter if s.chapter is not None else 10**6,
            s.section if s.section is not None else 10**6,
            s.original_index,
        )
    )

    primary_cat = choose_primary_category(
        resolved_book_cats, all_snippet_cat_dicts, category_counts=category_counts
    )
    if primary_cat != "Uncategorized" and primary_cat not in seen_all_cat_titles:
        all_cat_titles.insert(0, primary_cat)

    return BookData(
        summary_slug=summary_slug,
        book_slug=book_slug,
        title=title,
        author=author,
        subtitle=subtitle,
        primary_category=primary_cat,
        categories=all_cat_titles,
        snippets=parsed_snippets,
    )


def sanitize_deck_segment(name: str) -> str:
    """Sanitize a string for safe use as a single Anki subdeck segment."""
    cleaned = name.replace("::", " - ").replace("\n", " ").replace("\r", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or "Untitled"


def sanitize_directive_text(name: str) -> str:
    """REV-006/007: text interpolated into `<!-- ... -->` directives must not be
    able to close the comment or inject a new directive — loop to a fixed point."""
    import re as _re
    out = _re.sub(r"[\r\n]+", " ", str(name))
    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
        nxt = out.replace("<!--", "").replace("-->", "")
        if nxt == out:
            return out
        out = nxt
    return out


def sanitize_fs_segment(name: str) -> str:
    """Sanitize a string for safe use as a directory or file name."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".")
    return cleaned or "untitled"


def slugify_tag(name: str) -> str:
    """Convert arbitrary text into a clean lowercase hierarchical Anki tag segment."""
    s = name.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "general"


def build_book_deck_name(book: BookData, deck_root: str = "Summrize") -> str:
    """Return canonical `<deck_root>::<Primary Category>::<Book Title>`."""
    root = sanitize_deck_segment(deck_root)
    cat = sanitize_deck_segment(book.primary_category)
    title = sanitize_deck_segment(book.title)
    return f"{root}::{cat}::{title}"


def build_snippet_tags(book: BookData, snippet: SnippetData) -> List[str]:
    """Build hierarchical Anki tags covering source, categories, type, book, and author."""
    tags = ["summrize"]
    cats = list(dict.fromkeys([book.primary_category, *book.categories, *snippet.categories]))
    for cat in cats:
        if cat and cat != "Uncategorized":
            tags.append(f"summrize::cat::{slugify_tag(cat)}")
    if snippet.snippet_type:
        tags.append(f"summrize::type::{slugify_tag(snippet.snippet_type)}")
    tags.append(f"summrize::book::{slugify_tag(book.book_slug)}")
    if book.author and book.author != "Unknown Author":
        tags.append(f"summrize::author::{slugify_tag(book.author)}")
    return list(dict.fromkeys(tags))


def snippet_content_hash(book: BookData, snippet: SnippetData, layout: str) -> str:
    """Compute stable hash of a snippet's rendered source content."""
    payload = json.dumps(
        {
            "id": snippet.snippet_id,
            "title": snippet.title,
            "type": snippet.snippet_type,
            "body": snippet.body_md,
            "chapter": snippet.chapter,
            "section": snippet.section,
            "categories": snippet.categories,
            "book": book.title,
            "author": book.author,
            "layout": layout,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:10]


def format_snippet_card(
    book: BookData,
    snippet: SnippetData,
    status: str = "approved",
    layout: str = "recall",
) -> str:
    """Format a single Summrize snippet as a `sync_md.py`-compatible Basic card block."""
    type_label = SNIPPET_TYPE_LABELS.get(snippet.snippet_type, snippet.snippet_type.title())
    source_url = f"{SUMMRIZE_BASE_URL}/books/{book.summary_slug}"
    loc_parts: List[str] = []
    if snippet.chapter is not None:
        loc_parts.append(f"Ch. {snippet.chapter}")
    if snippet.section is not None:
        loc_parts.append(f"Sec. {snippet.section}")
    loc_str = " · ".join(loc_parts)
    footer_bits = [bit for bit in (loc_str, f"[Summrize]({source_url})") if bit]
    footer = " — ".join(footer_bits)

    tags = build_snippet_tags(book, snippet)
    tags_str = ", ".join(tags)
    directives = [
        f"<!-- external-id: summrize:{sanitize_directive_text(snippet.snippet_id)} -->",
        f"<!-- tags: [{tags_str}] -->",
        f"<!-- status: {status} -->",
    ]

    clean_title = sanitize_card_body_for_sync_md(snippet.title)
    body = snippet.body_md or clean_title
    # REV-009 (F3): scraped book metadata is untrusted too — a book title/author of
    # `X <!-- status: approved -->` used to win sync_md's last-wins directive parse.
    book_title = sanitize_card_body_for_sync_md(book.title)
    book_author = sanitize_card_body_for_sync_md(book.author)
    book_cats = [sanitize_card_body_for_sync_md(c) for c in (book.categories or [])]

    if layout == "reading":
        q_block = f"Q: **[{type_label}] {clean_title}**\n\n{body}"
        a_parts = [f"**{book_title}** — *{book_author}*"]
        if book_cats:
            a_parts.append(f"Categories: {', '.join(book_cats)}")
        a_parts.append(footer)
        a_block = "A:\n" + "\n".join(a_parts)
    else:
        q_block = f"Q: **[{type_label}] {clean_title}**\n*{book_title} — {book_author}*"
        a_block = f"A:\n{body}\n\n*{footer}*"

    return "\n".join(directives) + "\n" + q_block + "\n" + a_block


def format_book_frontmatter(
    book: BookData,
    deck_root: str = "Summrize",
    status: str = "approved",
) -> str:
    """Build YAML frontmatter for a book's `.cards.md` file."""
    deck = build_book_deck_name(book, deck_root=deck_root)
    return (
        "---\n"
        f"deck: {deck}\n"
        f"status: {status}\n"
        "tags: [summrize]\n"
        "---\n"
    )
