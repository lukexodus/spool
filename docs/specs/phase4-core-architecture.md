# Phase 4 Core Architecture — `spool.core` (`[D-04]`)

Long-view design for all Phase 4+ features (FUT-001…FUT-015). Goal: **modular,
scalable, reliable, robust** — every new feature plugs into a shared core instead
of re-implementing Anki access, paths, or output, so changes never regress
existing tools.

---

## 1. The problem this solves

As of Phase 3, four different pieces each re-implemented the same three concerns:

| Concern | Duplicated in |
| :--- | :--- |
| AnkiConnect HTTP (v6 legacy `action` API) | `sync_md.py`, `mcp_server.py`, `~/.local/bin/anki-due` (bash+python) |
| `/api/v1` JSON-RPC 2.0 + async `operations.get` polling | `profile_adapter.py` |
| Read-only SQLite fallback (`?mode=ro&immutable=1`, `crt`/due SQL) | `mcp_server.py`, `profile_adapter.py`, `anki-due` |
| Hardcoded paths (`~/.local/share/Anki2/lukexodus/…`, `~/Documents/Knowledge/…`) | every module |

Any future feature (review TUI, MCP write tools, sync-conflict UI, loom hooks)
would have copied a fifth variant. Instead, Phase 4 introduces **`src/spool/core/`**,
a single home for these concerns. Existing modules are **not** migrated in this
task (zero regression risk); they can migrate one at a time later by delegating
to the core — their public behavior and entrypoints stay identical.

---

## 2. Layer model

```
┌──────────────────────────────────────────────────────────────┐
│  CLI / TUI / MCP surfaces   stats.py, doctor.py, hub.py,     │
│  (future: review.py, pull.py, conflicts.py, loom hooks)     │
│  — argparse CLIs, --json always available, thin renderers   │
├──────────────────────────────────────────────────────────────┤
│  Feature logic (pure, testable)                              │
│  — stats computations, doctor checks, sync diffing           │
│  — input: dataclasses from core.models; output: reports      │
├──────────────────────────────────────────────────────────────┤
│  spool.core                                                  │
│  ├── paths.py         all filesystem locations + env vars    │
│  ├── anki_gateway.py  AnkiGateway: one facade over all       │
│  │                     Anki access channels                  │
│  ├── sqlite_ro.py     raw RO-SQLite queries (revlog, due…)   │
│  ├── anki_connect.py  v6 + /api/v1 HTTP clients              │
│  ├── models.py        dataclasses shared across features     │
│  ├── tiers.py         deck-prefix -> target retention map    │
│  ├── checks.py        health-check framework (doctor)        │
│  └── output.py        table rendering + JSON emission        │
└──────────────────────────────────────────────────────────────┘
        ▲ Anki desktop (AnkiConnect :8765)   ▲ collection.anki2 (SQLite)
```

### Invariants

1. **New feature code never touches HTTP or SQL directly.** It calls
   `AnkiGateway` methods (high-level, return `core.models` dataclasses) or
   `core.paths` for locations. Raw SQL lives only in `core/sqlite_ro.py`;
   raw HTTP only in `core/anki_connect.py`.
2. **Pure logic is separated from IO.** Computations (retention, forecasts,
   check evaluation) take plain dataclasses and return plain dataclasses, so
   they are unit-testable with fixture SQLite DBs and no network (see
   `tests/test_stats_doctor.py`).
3. **One fallback chain, defined once.** `AnkiGateway` tries live
   AnkiConnect first (short timeout), then read-only SQLite — the exact
   semantics `anki-due` and `anki-mcp` already established for the bar widget.
   Revlog only exists in SQLite, so revlog-backed features are explicitly
   SQLite-channel and say so in their `--json` `source` field.
4. **Every CLI speaks `--json`.** Human tables via `core.output.render_table`;
   machine output via `json.dumps(report.to_dict())`. The Omarchy widget, MCP
   server, and future TUIs all consume the JSON form.
5. **Paths are centralized with env overrides** (`core/paths.py`), preserving
   the existing env vars (`ANKI_COLLECTION_DB`, `ANKI_INBOX_MD`, …) so current
   integrations keep working.

---

## 3. Module contracts

### `core/paths.py`
`@dataclass Paths` — `anki_profile_dir`, `collection_db`, `addons_dir`,
`knowledge_root`, `flashcards_root`, `vaults_root`, `inbox_md`, `scan_roots`,
`config_dir` (repo `config/`), `hypr_binds`, `omarchy_widget`, `gemini_mcp_config`,
`claude_config`. `default_paths()` reads env overrides. Future features import
paths; nothing hardcodes `Path.home() / ...` again.

### `core/models.py`
Dataclasses: `DeckRow`, `CardRow`, `NoteRow`, `RevlogRow`, `DueSummary`,
`DeckRetention`, `RetentionOverview`, `Forecast`, `LeechHotspot`, `StatsReport`,
`CheckResult`, `HealthReport`, `Severity` (`PASS/WARN/FAIL/INFO/SKIP`).
Every report dataclass implements `to_dict()` for `--json`.

### `core/anki_connect.py`
`AnkiConnectV6Client` (legacy `action` API, same semantics as `sync_md`'s
client but standalone) and `AnkiConnectV1Client` (JSON-RPC 2.0 `/api/v1` with
async `operations.get` polling — logic generalized from `profile_adapter.py`).
Both raise `AnkiAccessError` on unreachable/error; callers decide fallback.

### `core/sqlite_ro.py`
`connect_ro(path) -> sqlite3.Connection` (`?mode=ro&immutable=1`) plus query
functions returning model dataclasses: `fetch_col_info`, `fetch_decks`,
`fetch_due_counts`, `fetch_cards`, `fetch_notes`, `fetch_revlog`,
`fetch_config_flag`. All SQL in the repo for read-only collection access lives
here (future migration target for `mcp_server.py` / `profile_adapter.py`).

### `core/anki_gateway.py`
`AnkiGateway(paths, base_url)`:
- `live_available() -> bool`, `channel -> "ankiconnect" | "sqlite-ro" | "none"`
- `invoke(action, **params)` — live v6 call (raises if down)
- `due_summary() -> DueSummary` — live `findCards is:due` first, SQLite fallback
- `revlog(days) -> list[RevlogRow]`, `cards()`, `decks()`, `notes_like(q)` — SQLite channel
- `version() -> int | None` — live only
Gateway is the **only** object feature code constructs for Anki access.

### `core/tiers.py`
Single source of truth for the 4-tier FSRS hierarchy (DECK-001):
`TIER_TARGETS = {"Languages": 0.90, "Tech": 0.88, "Scriptures": 0.92, "CVG": 0.82}`
+ `tier_for_deck(name)`, `target_retention(name) -> float | None`.
Shared by `stats` (expected-vs-actual retention) and `doctor` (preset drift check),
and later by `spool-deck-merge` (FUT-012).

### `core/checks.py`
Health-check framework for `spool-doctor`:
```python
class Check(Protocol):
    id: str; title: str; default_severity: Severity
    def run(self, ctx: CheckContext) -> CheckResult
@dataclass CheckContext: paths, gateway, cli args (db/url overrides)
def run_checks(registry, ctx, only=None) -> HealthReport
def health_exit_code(report) -> int   # 0 = no FAIL, 1 = FAIL present, 2 = nothing ran
```
Adding a future health check = one small class + one registry line. Checks are
individually unit-testable with a fixture context.

### `core/output.py`
`render_table(headers, rows, aligns=None) -> str` (pure string, testable),
`print_json(obj)`, `status_glyph(status)` for PASS/FAIL/WARN/INFO/SKIP.

---

## 4. How each planned Phase 4 feature plugs in

| Feature | Uses | New code |
| :--- | :--- | :--- |
| FUT-006 `spool-stats` (this task) | gateway.revlog/cards + core.tiers + output | `stats.py` |
| FUT-009 `spool-doctor` (this task) | core.checks + gateway + paths + profiles compiler | `doctor.py` |
| FUT-007 `spool-pull` (Anki→md) | gateway.cards/notes + sync_md writers (existing) | `pull.py` |
| FUT-015 sync-conflict UI | core models + sync_md hash logic | `conflicts.py` |
| FUT-011 `spool-review` TUI | gateway.due + revlog forecast + output tables | `review.py` |
| FUT-010 bar nudges | `stats` forecast/lapse prediction via `--json` | widget consumes `spool-stats --json` |
| FUT-014 MCP write tools | core gateway + capture writers | extend `mcp_server.py` tools |
| FUT-001 loom hooks | paths + loom_batch | event watcher script |
| FUT-012 deck merge | core.tiers + profile_adapter assign | `deck_merge.py` |
| FUT-002 image occlusion | capture media pipeline + IO note type | `image_occlusion.py` |
| FUT-008 card linter | check framework + constitution rules | linter checks in triage/sync |

---

## 5. Reliability & regression-safety rules

- **No existing module is modified to depend on core in the same change that
  adds core.** Migration is one module per future task, verified by the full
  `python3 -m unittest discover -s tests -v` suite (mock AnkiConnect server +
  fixture SQLite DBs, no live Anki needed).
- **Read-only by default.** Gateway read paths never write to Anki or the DB
  (`?mode=ro&immutable=1`). Write operations (future MCP write tools, deck
  merge) live in dedicated modules with explicit `--apply` flags.
- **Graceful degradation.** If AnkiConnect is down, every read feature falls
  back to SQLite-RO and reports `"source": "sqlite-ro"`; if the DB is missing,
  they emit `"source": "none"` with empty data and exit 0 for stats / exit 2
  for doctor — never a traceback on the desktop widget path.
- **Tests are hermetic.** New tests build a fixture `collection.anki2` in a
  temp dir and a mock AnkiConnect HTTP server; they never touch the real
  `~/.local/share/Anki2` profile.
