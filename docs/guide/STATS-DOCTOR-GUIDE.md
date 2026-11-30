# Stats & Doctor Guide (`anki-stats` / `anki-doctor`)

> *See whether your FSRS tiers actually hold, forecast your review workload, and health-check the whole spool stack — read-only, works even when the Anki GUI is closed.*

Both tools are built on the shared `spool.core` layer (see [Phase 4 Core Architecture](../specs/phase4-core-architecture.md), `[D-04]`): live AnkiConnect first, read-only SQLite (`?mode=ro&immutable=1`) fallback, `--json` for machines.

---

## 1. `anki-stats` — FSRS retention telemetry (FUT-006)

```bash
anki-stats                 # human tables: retention by deck, forecast, leeches
anki-stats --days 180      # longer revlog window
anki-stats --deck Languages # substring filter
anki-stats --json          # machine-readable (Omarchy widget / MCP / scripts)
```

| Section | Meaning |
| :--- | :--- |
| **Retention by deck** | Over review-type `revlog` rows in the window: `RETENTION` = share with ease ≥ 2 (Hard/Good/Easy pass), `AGAIN` = Again share, `VS TARGET` = retention − tier target (only when ≥ 20 reviews). Tier targets come from `core/tiers.py`: `Languages` 90%, `Tech` 88%, `Scriptures` 92%, `CVG` 82%. |
| **Workload forecast** | Due reviews + new cards per day for the next `--horizon` days, with estimated minutes (`count × avg review time`). |
| **Leech hotspots** | Notes with `lapses ≥ --min-lapses` (default 3) or `tag:leech` — feed these to `anki-leech-doctor` (FUT-003 sweep). |

`--json` shape: `{source, scheduler, window_days, total_cards, due_now, new_now, avg_review_ms, deck_retention[], forecast[], leeches[]}`. `source` is `ankiconnect`, `sqlite-ro`, or `none`.

## 2. `anki-doctor` — one-shot health check (FUT-009)

```bash
anki-doctor                # table + summary counts
anki-doctor --json         # machine-readable report
anki-doctor --check scheduler-fsrs --check addons   # run a subset
```

Checks (add new ones as a class + one line in `REGISTRY` in `doctor.py`):

| Check | PASS means |
| :--- | :--- |
| `ankiconnect` | AnkiConnect v6 reachable (else SKIP: SQLite fallback active) |
| `collection-db` | `collection.anki2` present, readable, sane `crt` |
| `scheduler-fsrs` | `config.fsrs = true` (native FSRS, per LEARNING-CONSTITUTION Law 4) |
| `addons` | AnkiConnect / FSRS Helper / HyperTTS present in `addons21` |
| `deck-tiers` | Every tiered deck's preset `desiredRetention` matches its tier target (±2%) |
| `profiles` | `config/study-profiles.json` + `deck-assignments.json` compile without errors |
| `drafts` | `status: draft` backlog across scan roots (WARN if stale > 7d) |
| `unsynced-approved` | Approved `.cards.md` cards all have `anki-id` (WARN → run `anki-sync-md`) |
| `card-quality` | LEARNING-CONSTITUTION lint over card bodies (WARN/ERROR counts → run `spool-lint`) |
| `mcp-registered` | `anki-memory` present in Gemini/Claude MCP configs |
| `desktop-binds` | Hyprland binds + Omarchy `local.anki` widget present |

Exit code: `0` = no FAIL, `1` = at least one FAIL, `2` = nothing ran. Safe to wire into a daily cron, the Omarchy bar, or an MCP tool later.

## 3. Extending

- New stat → add a pure function in `stats.py` (dataclasses in, report out) + a section in `render_human`; test it in `tests/test_stats_doctor.py` with the fixture DB.
- New health check → subclass the `Check` protocol in `doctor.py`, append to `REGISTRY`.
- New Anki read → add a method to `AnkiGateway` (`core/anki_gateway.py`); raw SQL goes in `core/sqlite_ro.py`, raw HTTP in `core/anki_connect.py` only.
