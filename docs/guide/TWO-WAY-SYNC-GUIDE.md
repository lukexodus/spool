# Two-Way Sync Guide (`anki-pull` / `anki-deck-merge`)

> *Markdown `.cards.md` is the canonical archive. Edits made in Anki itself — AnkiDroid on the phone, Yomitan in the browser — flow back into your files safely, with conflicts surfaced instead of silently overwritten.*

Built on `spool.core` (`[D-04]`); classification rules locked in `[D-05]`.

---

## 1. How change detection works

Every card block synced by `anki-sync-md` carries two directives:

- `<!-- anki-hash: … -->` — hash of the Markdown-rendered fields at last push
- `<!-- anki-mod: … -->` — the Anki note's `mod` timestamp at last push/pull

`spool-pull` compares both sides and classifies each synced card:

| Class | Meaning | Action |
| :--- | :--- | :--- |
| `in_sync` | neither side changed | none |
| `anki_changed` | only Anki changed (note.mod newer) | **pull** — Anki wins, safe |
| `md_changed` | only Markdown edited | push pending — run `anki-sync-md` |
| `conflict` | **both** changed | `--on-conflict` policy or `--interactive` |
| `missing_in_anki` | anki-id gone from Anki | investigate / `--recreate-missing` on sync |

## 2. `anki-pull`

```bash
anki-pull                          # check-only report over Flashcards + Vaults (default)
anki-pull --json                   # machine-readable report
anki-pull --apply                  # write pulled edits back into .cards.md (atomic)
anki-pull --apply --on-conflict pull   # policy for conflicts: skip (default) | pull | push
anki-pull --apply --interactive    # fzf picker per conflict
anki-pull --new --apply            # import Anki-only notes as status: draft in the inbox
anki-pull --new --new-limit 50     # cap imported notes per run
```

- Works with Anki open (AnkiConnect, live) **or closed** (read-only SQLite via `spool.core`).
- Pulled blocks keep their directives; `anki-hash`/`anki-mod` are re-stamped so the next `anki-sync-md` skips them.
- `--new` appends Anki-only notes (mobile/Yomitan) to `anki-inbox.cards.md` as **`status: draft`** — they still go through `anki-triage`. The human approval gate is never bypassed.

Typical daily loop: `anki-pull --apply --on-conflict skip` → `anki-triage` (approve pulled drafts) → `anki-sync-md` (push local edits).

## 3. `anki-deck-merge` (FUT-012)

```bash
anki-deck-merge                 # dry-run plan (works offline via SQLite)
anki-deck-merge --json          # machine-readable plan
anki-deck-merge --apply         # assign decks to tier presets (needs live Anki)
anki-deck-merge --apply --prune # also delete unused LEGACY presets (never AF:*, never Default)
```

Target preset per deck = the managed `AF:` preset matching the deck's FSRS tier
(retention target) **and** whose bucket slug matches the deck's sub-domain
(`Languages::Japanese` → `AF: languages-japanese …`), preserving per-language
FSRS parameter isolation. Tiers come from `core/tiers.py` (Languages 90%,
Tech 88%, Scriptures 92%, CVG 82%).

## 4. Extending

- New sync direction or field mapping → edit `pull.py` (`anki_html_to_md`, `fields_to_body`); keep the inverse of `sync_md.md_to_anki_html` idempotent and add a test.
- New merge rule → `deck_merge.build_merge_plan` (pure function, tested without Anki).
- Both CLIs are registered in `anki-hub` (actions 18–20).
