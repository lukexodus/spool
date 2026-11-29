# Summrize Scraper Guide (`anki-summrize`)

> *Resumable, idempotent scraper that turns every book and category on `summrize.com` into organized `.cards.md` files, live AnkiConnect syncs, or standalone `.apkg` packages.*

---

## 1. How It Works & Where Files Live

- **Source extraction** ([summrize_parser.py](file:///home/lukexodus/projects/anki-forge/src/anki_forge/summrize_parser.py)): Fetches public SSR pages (`/sitemap.xml`, `/categories`, `/books`, `/books/<slug>`), decodes Next.js React Server Components (RSC) Flight streams (including byte-length `T<hexlen>,` chunks), and converts Sanity Portable Text into clean Markdown.
- **Canonical deck organization**: Each book lives in **one** canonical deck (`Summrize::<Primary Category>::<Book Title>`) to prevent duplicate reviews across overlapping categories, while carrying all categories, snippet types (`summary`, `framework`, `actionable`, `caseStudy`, `quote`), book slug, and author as hierarchical Anki tags (`summrize::cat::*`, `summrize::type::*`).
- **Output directory**: `~/Documents/Knowledge/Flashcards/Summrize/<Primary Category>/<book-slug>.cards.md` (automatically picked up by `anki-sync-md`).
- **Progress & cache ledger**: `~/.local/state/anki-forge/summrize/state.db` (SQLite WAL, committed atomically after every book).

---

## 2. Idempotency & Non-Destructive Merging

Every card carries `<!-- external-id: summrize:<uuid> -->`:
- **Default re-run (`anki-summrize`)**: Skips already-fetched books (0 network requests for cached books) and leaves existing `.cards.md` files untouched.
- **Interrupt & resume**: Press `Ctrl-C` anytime; re-running resumes from the first unfetched book, or use `--retry-failed` for transient HTTP errors.
- **`--refresh`**: Re-fetches from `summrize.com` and merges non-destructively — preserves `<!-- anki-id -->`, `<!-- anki-hash -->`, `<!-- status -->` (including `deleted`/`suspend`), and local edits while appending only new snippet UUIDs.
- **`--overwrite-existing`**: Updates card text from upstream when combined with `--refresh` or `--rebuild-only`, while still preserving `<!-- anki-id -->` and `<!-- status: deleted -->`.
- **`--rebuild-only`**: Regenerates `.cards.md` and/or `.apkg` offline from `state.db` with zero network requests.

---

## 3. Common CLI Recipes

```bash
# Check scrape progress & category counts (offline)
anki-summrize --status-report

# Full scrape (resumable) + standalone .apkg export
anki-summrize --apkg ~/Documents/Knowledge/Flashcards/Summrize/summrize-all.apkg

# Preview or push .cards.md files into running Anki via AnkiConnect
anki-sync-md --dry-run ~/Documents/Knowledge/Flashcards/Summrize/
anki-sync-md ~/Documents/Knowledge/Flashcards/Summrize/

# Scrape or rebuild specific categories/books/types
anki-summrize --category Psychology --limit 5
anki-summrize --book power-of-habit --types summary,framework,actionable --rebuild-only

# Switch layout (recall = title on Front, body on Back; reading = full card on Front)
anki-summrize --layout reading --rebuild-only --overwrite-existing

# Optional: distill cards into atomic Q/A or Cloze via Loom Shuttle
anki-summrize --book algorithms-to-live-by --llm --status draft
```
