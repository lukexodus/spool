# SCRAPE-001: Summrize.com Resumable, Idempotent Scraper & Anki Importer

## Executive Summary

Built `anki-summrize` (`src/anki_forge/summrize.py`, `src/anki_forge/summrize_parser.py`, `src/anki_forge/apkg_export.py`), a pure-Python-3-stdlib scraper and Anki importer for `summrize.com`. It discovers all books and categories from `summrize.com`, extracts every book's structured cards ("snippets") directly from Next.js React Server Components (RSC) Flight payloads, organizes them into canonical per-category/per-book `.cards.md` files (`~/Documents/Knowledge/Flashcards/Summrize/<Primary Category>/<book-slug>.cards.md`), tracks per-book and per-snippet progress in SQLite (`~/.local/state/anki-forge/summrize/state.db`), and supports both live AnkiConnect sync (`--sync`) and standalone `.apkg` export (`--apkg`).

Live execution against `summrize.com` scraped **131/131 books** (0 failures) producing **3,541 cards** across **16 primary categories** (with all overlapping categories, snippet types, books, and authors preserved as hierarchical Anki tags), exported `summrize-all.apkg` (1,476,678 bytes, 149 decks), passed `anki-sync-md --dry-run` with **0 errors**, and verified **100% idempotency** on a second run (`fetched=0 cached=131 new_cards=0 updated_cards=0`).

## Implementation Details

### 1. `src/anki_forge/summrize_parser.py`
- **Next.js RSC Flight Decoder**: Extracts `self.__next_f.push([1, ...])` payloads via `json.JSONDecoder().raw_decode` and parses byte-accurate `T<hexlen>,<bytes>` length-prefixed chunks (which have no trailing newline before the next record) alongside JSON records, then resolves `$<hex>` references with cycle protection.
- **Catalog & Book Extraction**: Parses `/sitemap.xml`, `/categories`, `/books`, and `/books/<slug>` without hardcoding record IDs.
- **Primary Category & Deduplication**: Maps each book to one canonical primary category (`categorySize == 1` + highest global count, falling back to snippet category frequency) so books never create duplicate reviews across decks, while attaching all categories as `summrize::cat::<slug>` tags.
- **Portable Text -> Markdown**: Converts Sanity Portable Text (`strong`, `em`, `code`, `strike-through`, `markDefs` links, `bullet`/`number` lists, `blockquote`, headings) and escapes standalone `---` and line-leading `Q:`/`A:` inside bodies so `anki-sync-md` never mis-splits cards.

### 2. `src/anki_forge/apkg_export.py`
- Pure-stdlib SQLite (`collection.anki2`) + ZIP `.apkg` generator reusing `sync_md` Markdown-to-HTML rendering.
- Generates deterministic note `guid`s from `<!-- external-id: summrize:<uuid> -->` and deterministic hierarchical deck IDs (`Summrize::<Primary Category>::<Book Title>`), sets `queue = -1` for suspended cards, and orders `due` sequentially by chapter/section.

### 3. `src/anki_forge/summrize.py` (`anki-summrize`)
- **Progress & Resume (`StateStore`)**: SQLite WAL database at `~/.local/state/anki-forge/summrize/state.db` committing atomically after each book (`pending`, `fetched`, `failed`, `raw_json` cache, per-snippet `updated_at` and `content_hash`).
- **Idempotent Non-Destructive Merging**: Default runs skip already-fetched books; `--refresh` preserves `<!-- anki-id -->`, `<!-- anki-hash -->`, `<!-- status -->`, and local edits while appending only new snippet UUIDs; `--overwrite-existing` updates card text while preserving `anki-id` and `status: deleted`; `--rebuild-only` regenerates `.cards.md`/`.apkg` offline from `state.db`.
- **Optional `--llm` Mode**: Integrates with `anki_forge.capture.generate_cards_markdown` (Loom Shuttle `cl-shuttle -> cg-shuttle -> ds-shuttle`, `headless=False` default).

### 4. `src/anki_forge/sync_md.py` & Packaging
- Added `external-id` to `DIRECTIVE_RE` and `CardBlock` so `<!-- external-id: ... -->` is stripped from rendered card HTML.
- Added `<blockquote>` rendering for `&gt; ` lines in `md_to_anki_html`.
- Registered `anki-summrize` in `pyproject.toml`, `src/anki_forge/hub.py`, `~/.local/bin/anki-summrize`, and `scripts/apc-bundle.sh` (`PROFILE_DEV`).

## Verification & Test Evidence

### Offline Unit Tests (`python3 -m unittest discover -s tests -v`)
- **Result**: `Ran 10 tests in 5.843s` — **OK** (4 existing `test_anki_toolkit.py` tests + 6 new `test_summrize.py` tests covering RSC `T`-chunk parsing, `sync_md` `external-id` + `blockquote`, non-destructive & overwrite merge idempotency, `.apkg` deterministic GUIDs & suspended queues, resumable mock HTTP retry + `--rebuild-only`, and mocked `--llm` mode).

### Live 131-Book Run & Audit
- **Full Scrape + APKG**: `anki-summrize --apkg ~/Documents/Knowledge/Flashcards/Summrize/summrize-all.apkg`
  - `Summrize summary: fetched=131 cached=0 failed=0 new_cards=3541 updated_cards=0`
  - `APKG exported -> /home/lukexodus/Documents/Knowledge/Flashcards/Summrize/summrize-all.apkg (notes=3541, cards=3541, decks=149, skipped=0)`
- **Dry-Run Sync Verification**: `anki-sync-md --dry-run ~/Documents/Knowledge/Flashcards/Summrize/`
  - `Sync complete: created=3541 updated=0 unchanged=0 deleted=0 skipped_draft=0 errors=0` (0 errors, 0 warnings).
- **Idempotency Re-Run**: `anki-summrize`
  - `Summrize summary: fetched=0 cached=131 failed=0 new_cards=0 updated_cards=0`

## Git Diff

Full patch including all 4 new files (`src/anki_forge/summrize_parser.py`, `src/anki_forge/apkg_export.py`, `src/anki_forge/summrize.py`, `tests/test_summrize.py`) is exported at `patch/SCRAPE-001-gemini-summrize-scraper.patch` (commit `099dd00`). Verbatim diff of modified tracked files:

```diff
diff --git c/README.md w/README.md
index 1c06b9c..ed48e6b 100644
--- c/README.md
+++ w/README.md
@@ -211,6 +211,7 @@ All tools live in `~/projects/anki-forge/` and are symlinked into `~/.local/bin/
 | `anki-bridge` | [anki_bridge.py](file:///home/lukexodus/projects/anki-forge/anki_bridge.py) | Cross-domain Polymath "Bridge Cards" from two distinct decks |
 | `anki-shadow` | [anki_shadow.py](file:///home/lukexodus/projects/anki-forge/anki_shadow.py) | Active speaking & shadowing drill (Kokoro TTS + `pw-record` + `whisper-cli` + Loom Shuttle) |
 | `anki-mcp` | [anki_mcp.py](file:///home/lukexodus/projects/anki-forge/anki_mcp.py) | MCP JSON-RPC 2.0 stdio server (`anki-memory`) for Antigravity / Claude Code |
+| `anki-summrize` | [summrize.py](file:///home/lukexodus/projects/anki-forge/src/anki_forge/summrize.py) | Resumable, idempotent Summrize.com scraper -> organized `.cards.md` / AnkiConnect / `.apkg` |
 | `anki-due` | [anki-due.sh](file:///home/lukexodus/projects/anki-forge/anki-due.sh) | Due card count check (`--json` for Omarchy bar widget; SQLite fallback when Anki is closed) |
 | `anki-add-card` | [anki-add-card.sh](file:///home/lukexodus/projects/anki-forge/anki-add-card.sh) | Instant one-liner Basic card injection via AnkiConnect |
 
diff --git c/docs/tasks/status.md w/docs/tasks/status.md
index 162a0a7..c23b694 100644
--- c/docs/tasks/status.md
+++ w/docs/tasks/status.md
@@ -42,6 +42,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | AGT-003 | `anki-shadow` (`src/anki_forge/shadow.py`) | `done` | Kokoro TTS + `pw-record` + `ffmpeg` + `whisper-cli` + Loom Shuttle feedback |
 | MCP-001 | `anki-mcp` (`src/anki_forge/mcp_server.py`) | `done` | Registered as `anki-memory` in `~/.gemini/config/mcp_config.json` & `~/.claude.json` |
 | SPLIT-001 | Split 8 bloated `Books`/`Proverbs` notes into 41 atomic cards | `done` | Synced from `~/Documents/Knowledge/Flashcards/anki-bloated-splits.cards.md` |
+| SCRAPE-001 | `anki-summrize` (`src/anki_forge/summrize.py`, `summrize_parser.py`, `apkg_export.py`) | `done` | Resumable, idempotent Summrize.com scraper (131 books, 3,541 cards) + `.cards.md` / `--sync` / `--apkg`; see [report](file:///home/lukexodus/projects/anki-forge/docs/reports/SCRAPE-001-gemini-summrize-scraper.md) |
 
 ---
 
diff --git c/pyproject.toml w/pyproject.toml
index c785a19..fe22a20 100644
--- c/pyproject.toml
+++ w/pyproject.toml
@@ -20,6 +20,7 @@ anki-bridge = "anki_forge.bridge:main"
 anki-shadow = "anki_forge.shadow:main"
 anki-mcp = "anki_forge.mcp_server:main"
 anki-hub = "anki_forge.hub:main"
+anki-summrize = "anki_forge.summrize:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/anki_forge"]
diff --git c/scripts/apc-bundle.sh w/scripts/apc-bundle.sh
index 4263236..1b8cb4d 100755
--- c/scripts/apc-bundle.sh
+++ w/scripts/apc-bundle.sh
@@ -22,9 +22,12 @@ PROFILE_CORE=(
 
 PROFILE_DEV=(
   "${PROFILE_CORE[@]}"
-  # Add key domain models, specs, and interfaces:
-  # src/anki_forge/core.py
-  # tests/test_core.py
+  src/anki_forge/sync_md.py
+  src/anki_forge/summrize_parser.py
+  src/anki_forge/apkg_export.py
+  src/anki_forge/summrize.py
+  tests/test_anki_toolkit.py
+  tests/test_summrize.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git c/src/anki_forge/hub.py w/src/anki_forge/hub.py
index 8c00f76..14cbba9 100755
--- c/src/anki_forge/hub.py
+++ w/src/anki_forge/hub.py
@@ -24,6 +24,7 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("10. Leech Doctor (diagnose struggling cards)", ["anki-leech-doctor"]),
     ("11. Polymath Bridge Cards (cross-domain)", ["anki-bridge"]),
     ("12. Check Due Count", ["anki-due"]),
+    ("13. Scrape Summrize.com Books -> Cards", ["anki-summrize"]),
 ]
 
 
diff --git c/src/anki_forge/sync_md.py w/src/anki_forge/sync_md.py
index 0e66c7b..c922547 100755
--- c/src/anki_forge/sync_md.py
+++ w/src/anki_forge/sync_md.py
@@ -62,7 +62,7 @@ KOKORO_LANG_DEFAULTS: Dict[str, Tuple[str, str]] = {
 }
 
 DIRECTIVE_RE = re.compile(
-    r"<!--\s*(anki-id|anki-hash|deck|tags|status|model|audio|source|replaces-nid)\s*:\s*(.*?)\s*-->",
+    r"<!--\s*(anki-id|anki-hash|deck|tags|status|model|audio|source|replaces-nid|external-id)\s*:\s*(.*?)\s*-->",
     re.IGNORECASE,
 )
 CLOZE_RE = re.compile(r"\{\{c\d+::")
@@ -81,6 +81,7 @@ class CardBlock:
     model: Optional[str] = None
     audio: Optional[str] = None
     source: Optional[str] = None
+    external_id: Optional[str] = None
     body: str = ""
 
 
@@ -227,6 +228,7 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
     model: Optional[str] = defaults.get("model")
     audio: Optional[str] = defaults.get("audio")
     source: Optional[str] = defaults.get("source")
+    external_id: Optional[str] = None
     anki_id: Optional[int] = None
     anki_hash: Optional[str] = None
 
@@ -254,6 +256,8 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
             audio = val
         elif key == "source" and val:
             source = val
+        elif key == "external-id" and val:
+            external_id = val
 
     body_clean = DIRECTIVE_RE.sub("", raw_block).strip()
     return CardBlock(
@@ -267,6 +271,7 @@ def parse_card_block(raw_block: str, index: int, defaults: Dict[str, Any]) -> Ca
         model=model,
         audio=audio,
         source=source,
+        external_id=external_id,
         body=body_clean,
     )
 
@@ -382,6 +387,7 @@ def md_to_anki_html(
 
     out_lines: List[str] = []
     list_mode: Optional[str] = None
+    in_blockquote = False
 
     def close_list() -> None:
         nonlocal list_mode
@@ -389,29 +395,48 @@ def md_to_anki_html(
             out_lines.append(f"</{list_mode}>")
             list_mode = None
 
+    def close_blockquote() -> None:
+        nonlocal in_blockquote
+        if in_blockquote:
+            out_lines.append("</blockquote>")
+            in_blockquote = False
+
     for raw_line in work.splitlines():
         ul_match = re.match(r"^\s*[-*]\s+(.*)$", raw_line)
         ol_match = re.match(r"^\s*\d+\.\s+(.*)$", raw_line)
+        bq_match = re.match(r"^\s*&gt;\s?(.*)$", raw_line)
         if ul_match:
+            close_blockquote()
             if list_mode != "ul":
                 close_list()
                 out_lines.append("<ul>")
                 list_mode = "ul"
             out_lines.append(f"<li>{ul_match.group(1)}</li>")
         elif ol_match:
+            close_blockquote()
             if list_mode != "ol":
                 close_list()
                 out_lines.append("<ol>")
                 list_mode = "ol"
             out_lines.append(f"<li>{ol_match.group(1)}</li>")
+        elif bq_match:
+            close_list()
+            if not in_blockquote:
+                out_lines.append("<blockquote>")
+                in_blockquote = True
+            bq_text = bq_match.group(1)
+            if bq_text.strip():
+                out_lines.append(bq_text + "<br>")
         else:
             close_list()
+            close_blockquote()
             if raw_line.strip() == "":
                 out_lines.append("<br>")
             else:
                 out_lines.append(raw_line + "<br>")
 
     close_list()
+    close_blockquote()
     rendered = "\n".join(out_lines)
     rendered = re.sub(r"(<br>\s*)+$", "", rendered).strip()
```

## Patch File Reference
- [SCRAPE-001-gemini-summrize-scraper.patch](file:///home/lukexodus/projects/anki-forge/patch/SCRAPE-001-gemini-summrize-scraper.patch)
