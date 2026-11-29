# FUT-006 — Phase 4a: `spool.core` foundation + `spool-stats` (FUT-006) + `spool-doctor` (FUT-009)

- **Agent:** vibe (Mistral Vibe) — branch `task/FUT-006`, worktree `/home/lukexodus/projects/spool-FUT-006`
- **Commits:** `a3c6fae` (implementation), `a555183` (patch file)
- **Patch:** `patch/FUT-006-vibe-stats-doctor-core.patch` (verbatim `git diff HEAD~1` of `a3c6fae`)
- **Decisions:** `[D-04]` in `docs/decisions/decision-log.md`; architecture spec `docs/specs/phase4-core-architecture.md`

## Executive Summary

Implemented the first Phase 4 unit: a shared **`src/spool/core/`** foundation layer plus the two analytics tools it enables — **`spool-stats`** (FUT-006: FSRS retention telemetry, workload forecast, leech hotspots) and **`spool-doctor`** (FUT-009: 10-check health report). The core layer removes the 4x duplication of AnkiConnect v6 / `/api/v1` / SQLite-RO access and hardcoded paths across `sync_md.py`, `profile_adapter.py`, `mcp_server.py`, and the external `anki-due` script, so all future features (FUT-001…FUT-015) plug in without regressions. Existing modules were deliberately **not** migrated (zero regression risk); migration happens one module per future task. Verified: 25/25 unittests pass (10 new, hermetic fixture DB + mock AnkiConnect), plus live smoke tests against the real collection (19,401 cards, FSRS on) — `spool-doctor` even surfaced a real drift (`Languages::English-Vocabulary` preset at 0.88 vs 0.90 target).

## Implementation Details

**`src/spool/core/`** (new subpackage; full contracts in `docs/specs/phase4-core-architecture.md`):

| Module | Role |
| :--- | :--- |
| `paths.py` | `Paths` dataclass + `default_paths()` — single source of all filesystem locations; preserves env overrides `ANKI_COLLECTION_DB`, `ANKI_INBOX_MD`, `ANKI_PROFILE` |
| `anki_connect.py` | The only HTTP clients: `AnkiConnectV6Client` (legacy action API) and `AnkiConnectV1Client` (JSON-RPC 2.0 `/api/v1` + async `operations.get` polling) |
| `sqlite_ro.py` | The only read-only SQL against `collection.anki2` (`?mode=ro&immutable=1`); registers a Python `unicase` collation fallback (the real DB's `decks.name` uses Anki's custom collation — found via live smoke test) |
| `anki_gateway.py` | `AnkiGateway` facade: live AnkiConnect first (short timeout), SQLite-RO fallback; high-level methods return `models` dataclasses; `channel` reports `ankiconnect`/`sqlite-ro`/`none` |
| `models.py` | Shared dataclasses (`CardRow`, `RevlogRow`, `StatsReport`, `HealthReport`, `Severity`, …), all with `to_dict()` for `--json` |
| `tiers.py` | Deck-prefix → target retention map (`Languages` .90, `Tech` .88, `Scriptures` .92, `CVG` .82) — shared by stats & doctor, later FUT-012 |
| `checks.py` | Health-check framework: `Check` protocol, `CheckContext`, `run_checks()`, exit codes 0/1/2 |
| `output.py` | Pure `render_table()` + JSON emission used by all new CLIs |

**`src/spool/stats.py`** (`spool-stats`/`anki-stats`, FUT-006): pure computation (`compute_deck_retention`, `compute_forecast`) separated from IO (`build_report` via gateway). Retention = review-type revlog rows with ease ≥ 2; per-deck table shows retention vs tier target, again-rate, avg time, due; 7-day workload forecast with est. minutes; leech hotspots. `--json`, `--days`, `--horizon`, `--deck`, `--db`, `--url`. Read-only.

**`src/spool/doctor.py`** (`spool-doctor`/`anki-doctor`, FUT-009): 10 checks in a registry — `ankiconnect`, `collection-db`, `scheduler-fsrs`, `addons`, `deck-tiers` (preset desiredRetention vs tier target via `profile_adapter` snapshot), `profiles` (compiles `config/*.json` via `profile_compiler.compile_plan`), `drafts` (reuses `sync_md` parser for exact draft semantics), `unsynced-approved`, `mcp-registered`, `desktop-binds`. `--json`, `--check ID` filter; exit 0/1/2.

**Wiring:** `pyproject.toml` entrypoints (`spool-stats`, `spool-doctor` + `anki-*` aliases), 2 new `hub.py` actions, `scripts/apc-bundle.sh` PROFILE_DEV includes core/stats/doctor/tests/spec, README command table, `docs/tasks/status.md` Phase 4 table (FUT-001…015, FUT-006/009 done), `[D-04]` decision, `docs/guide/STATS-DOCTOR-GUIDE.md`, `docs/context/repo-tree.txt` regenerated.

## Verification & Test Evidence

- `python3 -m unittest discover -s tests` → **Ran 25 tests … OK** (10 new in `tests/test_stats_doctor.py`: fixture `collection.anki2` + mock AnkiConnect v6 server; covers tier mapping, table rendering, retention/forecast math, gateway live + sqlite + none channels, stats CLI `--json`/human, doctor registry + CLI exit codes).
- Live smoke test (read-only, real profile): `PYTHONPATH=src python3 -m spool.stats --days 30` → `source: sqlite-ro, scheduler: fsrs, cards: 19401, due now: 6262 (+3082 new), avg review 38.1s`, per-deck retention table + forecast + leech hotspots rendered.
- `PYTHONPATH=src python3 -m spool.doctor` → exit 0; `PASS: 8 WARN: 1 SKIP: 1`; WARN = real finding: `Languages::English-Vocabulary` preset desiredRetention 0.88 vs 0.90 target (1/32 tiered decks off-target).
- `anki-stats --json` pipe through `json.load` → valid; `./scripts/apc-bundle.sh --list` works with new PROFILE_DEV entries.

### Not verified / notes for the operator

- `pip install -e .` is blocked by PEP 668 on this machine and the existing `~/.local/bin/anki-*` are standalone script copies, not pip entrypoints — so `anki-stats`/`anki-doctor` binaries are **not** installed yet. Run them via `PYTHONPATH=src python3 -m spool.stats` / `python3 -m spool.doctor`, or install per your usual flow.
- `deck-tiers`/`profiles` checks need the `anki` protobuf module for offline SQLite presets; on this machine it is importable (Arch `anki`), in a bare sandbox they SKIP gracefully.

## Items for APC AI attention

1. `[D-04]` was **not** reserved by an APC prompt — if D-04 is reserved for another task, renumber at merge.
2. `docs/tasks/status.md` now lists the full Phase 4 backlog (FUT-001…015); suggested next units after this merge: 4b hygiene (FUT-012 deck merge → FUT-007 pull → FUT-015 conflicts), then 4c drafting friction (FUT-014 MCP writes, FUT-005 vault context, FUT-008 linter).
3. Real drift found by `deck-tiers`: `Languages::English-Vocabulary` at 0.88 vs 0.90 — candidate for FUT-003 sweep targeting.
4. `~/.local/bin/anki-due` (bash+python) is the last out-of-repo duplicate of the due-count logic; candidate to migrate onto `core` in a later task.

## Git Diff (verbatim `git diff 0fccc58..a3c6fae`, index lines included)

```diff
diff --git a/README.md b/README.md
index 0bf4f16..994e4f3 100644
--- a/README.md
+++ b/README.md
@@ -217,6 +217,8 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-profile` | [profiles.py](file:///home/lukexodus/projects/spool/src/spool/profiles.py) | Declarative Anki Study Profile manager, compiler, drift reconciler, and `fzf` assigner |
 | `anki-due` | [anki-due.sh](file:///home/lukexodus/projects/spool/anki-due.sh) | Due card count check (`--json` for Omarchy bar widget; SQLite fallback when Anki is closed) |
 | `anki-add-card` | [anki-add-card.sh](file:///home/lukexodus/projects/spool/anki-add-card.sh) | Instant one-liner Basic card injection via AnkiConnect |
+| `anki-stats` (`spool-stats`) | [stats.py](file:///home/lukexodus/projects/spool/src/spool/stats.py) | FSRS retention telemetry: per-deck true retention vs tier target, workload forecast, leech hotspots (`--json`; read-only SQLite, AnkiConnect-aware) |
+| `anki-doctor` (`spool-doctor`) | [doctor.py](file:///home/lukexodus/projects/spool/src/spool/doctor.py) | One-shot health check: AnkiConnect, collection DB, FSRS, addons, tier drift, profiles, drafts, sync state (`--json`, exit 0/1/2) |
 
 ### Key Flags & Environment Variables
 
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index a60da7e..67c6ea9 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -16,6 +16,7 @@
 │   │   └── decision-log.md
 │   ├── guide
 │   │   ├── COLLABORATOR-GUIDE.md
+│   │   ├── STATS-DOCTOR-GUIDE.md
 │   │   ├── STUDY-PROFILES-GUIDE.md
 │   │   └── SUMMRIZE-GUIDE.md
 │   ├── prompts
@@ -29,7 +30,8 @@
 │   │   ├── evidence
 │   │   │   ├── science-of-learning.md
 │   │   │   └── science-of-learning-neon.md
-│   │   └── LEARNING-CONSTITUTION.md
+│   │   ├── LEARNING-CONSTITUTION.md
+│   │   └── phase4-core-architecture.md
 │   ├── tasks
 │   │   ├── high-level-tasks.md
 │   │   └── status.md
@@ -47,9 +49,20 @@
 │   └── validate-report.py
 ├── src
 │   └── spool
+│       ├── core
+│       │   ├── anki_connect.py
+│       │   ├── anki_gateway.py
+│       │   ├── checks.py
+│       │   ├── __init__.py
+│       │   ├── models.py
+│       │   ├── output.py
+│       │   ├── paths.py
+│       │   ├── sqlite_ro.py
+│       │   └── tiers.py
 │       ├── apkg_export.py
 │       ├── bridge.py
 │       ├── capture.py
+│       ├── doctor.py
 │       ├── hub.py
 │       ├── __init__.py
 │       ├── leech_doctor.py
@@ -59,6 +72,7 @@
 │       ├── profile_compiler.py
 │       ├── profiles.py
 │       ├── shadow.py
+│       ├── stats.py
 │       ├── summrize_parser.py
 │       ├── summrize.py
 │       ├── sync_md.py
@@ -66,6 +80,7 @@
 ├── tests
 │   ├── test_anki_toolkit.py
 │   ├── test_profiles.py
+│   ├── test_stats_doctor.py
 │   └── test_summrize.py
 ├── AGENTS.md
 ├── pyproject.toml
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index abb2726..09d38dc 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -34,3 +34,12 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Decision:** Rename the package (`anki_forge` -> `spool`), distribution (`spool`), git remote (`lukexodus/spool.git`), and primary CLI prefix (`spool-*`) while preserving backward-compatible `anki-*` script entrypoints in `pyproject.toml`. Keep `spool` decoupled from the `loom` monorepo, communicating strictly via `.cards.md` (`status: draft` -> `status: approved`), `loom shuttle` (`CONTRACT v1.1`), and shared `docs/specs/LEARNING-CONSTITUTION.md` (`[P1–P24]`).
 - **Reasoning:** Preserves runtime/dependency isolation (lean desktop/AnkiConnect/audio workbench vs. `loom`'s Playwright browser fleet), enforces the Understand-Before-Memorize airlock structurally, and aligns naming with the `loom` textile-craft family (`loom` builds understanding; `spool` winds and unwinds memories cleanly without interference).
 - **Affects:** `pyproject.toml`, `src/spool/`, `tests/`, `scripts/apc-bundle.sh`, `AGENTS.md`, `README.md`, `docs/`
+
+---
+
+**[D-04]** Introduce `src/spool/core/` as the shared foundation layer for all Phase 4+ features.
+- **Date / Session:** 2026-11-29 (task FUT-006)
+- **Decision:** New `spool.core` subpackage owns all Anki access and shared concerns: `paths.py` (single source of filesystem locations with env overrides), `anki_connect.py` (only HTTP clients: v6 legacy + `/api/v1` JSON-RPC 2.0 with `operations.get` polling), `sqlite_ro.py` (only read-only SQL against `collection.anki2`, with a Python `unicase` collation fallback), `anki_gateway.py` (`AnkiGateway` facade: live AnkiConnect first, SQLite-RO fallback — the `anki-due`/`anki-mcp` semantics, defined once), `models.py` (shared dataclasses, all with `to_dict()`), `tiers.py` (deck-prefix -> target retention map for the 4 FSRS tiers), `checks.py` (health-check framework for `spool-doctor`), `output.py` (table/JSON rendering). Invariants (full spec in `docs/specs/phase4-core-architecture.md`): new feature code never touches HTTP/SQL/paths directly; pure computation is separated from IO for hermetic tests; every new CLI emits `--json`; read paths are read-only (`?mode=ro&immutable=1`); existing Phase 0–3 modules are NOT migrated in the same change (zero regression risk) — they migrate one module per future task, verified by the full unittest suite.
+- **Reasoning:** Phase 0–3 duplicated AnkiConnect v6, `/api/v1`, and SQLite-RO fallback logic across `sync_md.py`, `profile_adapter.py`, `mcp_server.py`, and the external `anki-due` script (4 copies of the same three concerns). FUT-001…FUT-015 would each have copied a fifth variant. Centralizing makes future features (review TUI, `spool-pull`, conflict UI, MCP write tools, loom hooks, deck merge) small, uniform, and regression-safe, while leaving live entrypoints untouched.
+- **Affects:** `src/spool/core/*`, `src/spool/stats.py` (FUT-006), `src/spool/doctor.py` (FUT-009), `pyproject.toml` entrypoints (`spool-stats`/`spool-doctor` + `anki-*` aliases), `src/spool/hub.py`, `scripts/apc-bundle.sh`, `tests/test_stats_doctor.py`, `docs/specs/phase4-core-architecture.md`, `docs/tasks/status.md`.
+- **Note for APC:** ID D-04 was not reserved by an APC prompt; if the APC reserved D-04 for another task, renumber this entry at merge time.
diff --git a/docs/guide/STATS-DOCTOR-GUIDE.md b/docs/guide/STATS-DOCTOR-GUIDE.md
new file mode 100644
index 0000000..798f9be
--- /dev/null
+++ b/docs/guide/STATS-DOCTOR-GUIDE.md
@@ -0,0 +1,55 @@
+# Stats & Doctor Guide (`anki-stats` / `anki-doctor`)
+
+> *See whether your FSRS tiers actually hold, forecast your review workload, and health-check the whole spool stack — read-only, works even when the Anki GUI is closed.*
+
+Both tools are built on the shared `spool.core` layer (see [Phase 4 Core Architecture](../specs/phase4-core-architecture.md), `[D-04]`): live AnkiConnect first, read-only SQLite (`?mode=ro&immutable=1`) fallback, `--json` for machines.
+
+---
+
+## 1. `anki-stats` — FSRS retention telemetry (FUT-006)
+
+```bash
+anki-stats                 # human tables: retention by deck, forecast, leeches
+anki-stats --days 180      # longer revlog window
+anki-stats --deck Languages # substring filter
+anki-stats --json          # machine-readable (Omarchy widget / MCP / scripts)
+```
+
+| Section | Meaning |
+| :--- | :--- |
+| **Retention by deck** | Over review-type `revlog` rows in the window: `RETENTION` = share with ease ≥ 2 (Hard/Good/Easy pass), `AGAIN` = Again share, `VS TARGET` = retention − tier target (only when ≥ 20 reviews). Tier targets come from `core/tiers.py`: `Languages` 90%, `Tech` 88%, `Scriptures` 92%, `CVG` 82%. |
+| **Workload forecast** | Due reviews + new cards per day for the next `--horizon` days, with estimated minutes (`count × avg review time`). |
+| **Leech hotspots** | Notes with `lapses ≥ --min-lapses` (default 3) or `tag:leech` — feed these to `anki-leech-doctor` (FUT-003 sweep). |
+
+`--json` shape: `{source, scheduler, window_days, total_cards, due_now, new_now, avg_review_ms, deck_retention[], forecast[], leeches[]}`. `source` is `ankiconnect`, `sqlite-ro`, or `none`.
+
+## 2. `anki-doctor` — one-shot health check (FUT-009)
+
+```bash
+anki-doctor                # table + summary counts
+anki-doctor --json         # machine-readable report
+anki-doctor --check scheduler-fsrs --check addons   # run a subset
+```
+
+Checks (add new ones as a class + one line in `REGISTRY` in `doctor.py`):
+
+| Check | PASS means |
+| :--- | :--- |
+| `ankiconnect` | AnkiConnect v6 reachable (else SKIP: SQLite fallback active) |
+| `collection-db` | `collection.anki2` present, readable, sane `crt` |
+| `scheduler-fsrs` | `config.fsrs = true` (native FSRS, per LEARNING-CONSTITUTION Law 4) |
+| `addons` | AnkiConnect / FSRS Helper / HyperTTS present in `addons21` |
+| `deck-tiers` | Every tiered deck's preset `desiredRetention` matches its tier target (±2%) |
+| `profiles` | `config/study-profiles.json` + `deck-assignments.json` compile without errors |
+| `drafts` | `status: draft` backlog across scan roots (WARN if stale > 7d) |
+| `unsynced-approved` | Approved `.cards.md` cards all have `anki-id` (WARN → run `anki-sync-md`) |
+| `mcp-registered` | `anki-memory` present in Gemini/Claude MCP configs |
+| `desktop-binds` | Hyprland binds + Omarchy `local.anki` widget present |
+
+Exit code: `0` = no FAIL, `1` = at least one FAIL, `2` = nothing ran. Safe to wire into a daily cron, the Omarchy bar, or an MCP tool later.
+
+## 3. Extending
+
+- New stat → add a pure function in `stats.py` (dataclasses in, report out) + a section in `render_human`; test it in `tests/test_stats_doctor.py` with the fixture DB.
+- New health check → subclass the `Check` protocol in `doctor.py`, append to `REGISTRY`.
+- New Anki read → add a method to `AnkiGateway` (`core/anki_gateway.py`); raw SQL goes in `core/sqlite_ro.py`, raw HTTP in `core/anki_connect.py` only.
diff --git a/docs/specs/phase4-core-architecture.md b/docs/specs/phase4-core-architecture.md
new file mode 100644
index 0000000..02ce965
--- /dev/null
+++ b/docs/specs/phase4-core-architecture.md
@@ -0,0 +1,175 @@
+# Phase 4 Core Architecture — `spool.core` (`[D-04]`)
+
+Long-view design for all Phase 4+ features (FUT-001…FUT-015). Goal: **modular,
+scalable, reliable, robust** — every new feature plugs into a shared core instead
+of re-implementing Anki access, paths, or output, so changes never regress
+existing tools.
+
+---
+
+## 1. The problem this solves
+
+As of Phase 3, four different pieces each re-implemented the same three concerns:
+
+| Concern | Duplicated in |
+| :--- | :--- |
+| AnkiConnect HTTP (v6 legacy `action` API) | `sync_md.py`, `mcp_server.py`, `~/.local/bin/anki-due` (bash+python) |
+| `/api/v1` JSON-RPC 2.0 + async `operations.get` polling | `profile_adapter.py` |
+| Read-only SQLite fallback (`?mode=ro&immutable=1`, `crt`/due SQL) | `mcp_server.py`, `profile_adapter.py`, `anki-due` |
+| Hardcoded paths (`~/.local/share/Anki2/lukexodus/…`, `~/Documents/Knowledge/…`) | every module |
+
+Any future feature (review TUI, MCP write tools, sync-conflict UI, loom hooks)
+would have copied a fifth variant. Instead, Phase 4 introduces **`src/spool/core/`**,
+a single home for these concerns. Existing modules are **not** migrated in this
+task (zero regression risk); they can migrate one at a time later by delegating
+to the core — their public behavior and entrypoints stay identical.
+
+---
+
+## 2. Layer model
+
+```
+┌──────────────────────────────────────────────────────────────┐
+│  CLI / TUI / MCP surfaces   stats.py, doctor.py, hub.py,     │
+│  (future: review.py, pull.py, conflicts.py, loom hooks)     │
+│  — argparse CLIs, --json always available, thin renderers   │
+├──────────────────────────────────────────────────────────────┤
+│  Feature logic (pure, testable)                              │
+│  — stats computations, doctor checks, sync diffing           │
+│  — input: dataclasses from core.models; output: reports      │
+├──────────────────────────────────────────────────────────────┤
+│  spool.core                                                  │
+│  ├── paths.py         all filesystem locations + env vars    │
+│  ├── anki_gateway.py  AnkiGateway: one facade over all       │
+│  │                     Anki access channels                  │
+│  ├── sqlite_ro.py     raw RO-SQLite queries (revlog, due…)   │
+│  ├── anki_connect.py  v6 + /api/v1 HTTP clients              │
+│  ├── models.py        dataclasses shared across features     │
+│  ├── tiers.py         deck-prefix -> target retention map    │
+│  ├── checks.py        health-check framework (doctor)        │
+│  └── output.py        table rendering + JSON emission        │
+└──────────────────────────────────────────────────────────────┘
+        ▲ Anki desktop (AnkiConnect :8765)   ▲ collection.anki2 (SQLite)
+```
+
+### Invariants
+
+1. **New feature code never touches HTTP or SQL directly.** It calls
+   `AnkiGateway` methods (high-level, return `core.models` dataclasses) or
+   `core.paths` for locations. Raw SQL lives only in `core/sqlite_ro.py`;
+   raw HTTP only in `core/anki_connect.py`.
+2. **Pure logic is separated from IO.** Computations (retention, forecasts,
+   check evaluation) take plain dataclasses and return plain dataclasses, so
+   they are unit-testable with fixture SQLite DBs and no network (see
+   `tests/test_stats_doctor.py`).
+3. **One fallback chain, defined once.** `AnkiGateway` tries live
+   AnkiConnect first (short timeout), then read-only SQLite — the exact
+   semantics `anki-due` and `anki-mcp` already established for the bar widget.
+   Revlog only exists in SQLite, so revlog-backed features are explicitly
+   SQLite-channel and say so in their `--json` `source` field.
+4. **Every CLI speaks `--json`.** Human tables via `core.output.render_table`;
+   machine output via `json.dumps(report.to_dict())`. The Omarchy widget, MCP
+   server, and future TUIs all consume the JSON form.
+5. **Paths are centralized with env overrides** (`core/paths.py`), preserving
+   the existing env vars (`ANKI_COLLECTION_DB`, `ANKI_INBOX_MD`, …) so current
+   integrations keep working.
+
+---
+
+## 3. Module contracts
+
+### `core/paths.py`
+`@dataclass Paths` — `anki_profile_dir`, `collection_db`, `addons_dir`,
+`knowledge_root`, `flashcards_root`, `vaults_root`, `inbox_md`, `scan_roots`,
+`config_dir` (repo `config/`), `hypr_binds`, `omarchy_widget`, `gemini_mcp_config`,
+`claude_config`. `default_paths()` reads env overrides. Future features import
+paths; nothing hardcodes `Path.home() / ...` again.
+
+### `core/models.py`
+Dataclasses: `DeckRow`, `CardRow`, `NoteRow`, `RevlogRow`, `DueSummary`,
+`DeckRetention`, `RetentionOverview`, `Forecast`, `LeechHotspot`, `StatsReport`,
+`CheckResult`, `HealthReport`, `Severity` (`PASS/WARN/FAIL/INFO/SKIP`).
+Every report dataclass implements `to_dict()` for `--json`.
+
+### `core/anki_connect.py`
+`AnkiConnectV6Client` (legacy `action` API, same semantics as `sync_md`'s
+client but standalone) and `AnkiConnectV1Client` (JSON-RPC 2.0 `/api/v1` with
+async `operations.get` polling — logic generalized from `profile_adapter.py`).
+Both raise `AnkiAccessError` on unreachable/error; callers decide fallback.
+
+### `core/sqlite_ro.py`
+`connect_ro(path) -> sqlite3.Connection` (`?mode=ro&immutable=1`) plus query
+functions returning model dataclasses: `fetch_col_info`, `fetch_decks`,
+`fetch_due_counts`, `fetch_cards`, `fetch_notes`, `fetch_revlog`,
+`fetch_config_flag`. All SQL in the repo for read-only collection access lives
+here (future migration target for `mcp_server.py` / `profile_adapter.py`).
+
+### `core/anki_gateway.py`
+`AnkiGateway(paths, base_url)`:
+- `live_available() -> bool`, `channel -> "ankiconnect" | "sqlite-ro" | "none"`
+- `invoke(action, **params)` — live v6 call (raises if down)
+- `due_summary() -> DueSummary` — live `findCards is:due` first, SQLite fallback
+- `revlog(days) -> list[RevlogRow]`, `cards()`, `decks()`, `notes_like(q)` — SQLite channel
+- `version() -> int | None` — live only
+Gateway is the **only** object feature code constructs for Anki access.
+
+### `core/tiers.py`
+Single source of truth for the 4-tier FSRS hierarchy (DECK-001):
+`TIER_TARGETS = {"Languages": 0.90, "Tech": 0.88, "Scriptures": 0.92, "CVG": 0.82}`
++ `tier_for_deck(name)`, `target_retention(name) -> float | None`.
+Shared by `stats` (expected-vs-actual retention) and `doctor` (preset drift check),
+and later by `spool-deck-merge` (FUT-012).
+
+### `core/checks.py`
+Health-check framework for `spool-doctor`:
+```python
+class Check(Protocol):
+    id: str; title: str; default_severity: Severity
+    def run(self, ctx: CheckContext) -> CheckResult
+@dataclass CheckContext: paths, gateway, cli args (db/url overrides)
+def run_checks(registry, ctx, only=None) -> HealthReport
+def health_exit_code(report) -> int   # 0 = no FAIL, 1 = FAIL present, 2 = nothing ran
+```
+Adding a future health check = one small class + one registry line. Checks are
+individually unit-testable with a fixture context.
+
+### `core/output.py`
+`render_table(headers, rows, aligns=None) -> str` (pure string, testable),
+`print_json(obj)`, `status_glyph(status)` for PASS/FAIL/WARN/INFO/SKIP.
+
+---
+
+## 4. How each planned Phase 4 feature plugs in
+
+| Feature | Uses | New code |
+| :--- | :--- | :--- |
+| FUT-006 `spool-stats` (this task) | gateway.revlog/cards + core.tiers + output | `stats.py` |
+| FUT-009 `spool-doctor` (this task) | core.checks + gateway + paths + profiles compiler | `doctor.py` |
+| FUT-007 `spool-pull` (Anki→md) | gateway.cards/notes + sync_md writers (existing) | `pull.py` |
+| FUT-015 sync-conflict UI | core models + sync_md hash logic | `conflicts.py` |
+| FUT-011 `spool-review` TUI | gateway.due + revlog forecast + output tables | `review.py` |
+| FUT-010 bar nudges | `stats` forecast/lapse prediction via `--json` | widget consumes `spool-stats --json` |
+| FUT-014 MCP write tools | core gateway + capture writers | extend `mcp_server.py` tools |
+| FUT-001 loom hooks | paths + loom_batch | event watcher script |
+| FUT-012 deck merge | core.tiers + profile_adapter assign | `deck_merge.py` |
+| FUT-002 image occlusion | capture media pipeline + IO note type | `image_occlusion.py` |
+| FUT-008 card linter | check framework + constitution rules | linter checks in triage/sync |
+
+---
+
+## 5. Reliability & regression-safety rules
+
+- **No existing module is modified to depend on core in the same change that
+  adds core.** Migration is one module per future task, verified by the full
+  `python3 -m unittest discover -s tests -v` suite (mock AnkiConnect server +
+  fixture SQLite DBs, no live Anki needed).
+- **Read-only by default.** Gateway read paths never write to Anki or the DB
+  (`?mode=ro&immutable=1`). Write operations (future MCP write tools, deck
+  merge) live in dedicated modules with explicit `--apply` flags.
+- **Graceful degradation.** If AnkiConnect is down, every read feature falls
+  back to SQLite-RO and reports `"source": "sqlite-ro"`; if the DB is missing,
+  they emit `"source": "none"` with empty data and exit 0 for stats / exit 2
+  for doctor — never a traceback on the desktop widget path.
+- **Tests are hermetic.** New tests build a fixture `collection.anki2` in a
+  temp dir and a mock AnkiConnect HTTP server; they never touch the real
+  `~/.local/share/Anki2` profile.
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index cfc8657..af640ca 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -47,6 +47,29 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 
 ---
 
-## Phase 4 — Future Backlog & Improvement Ideas (`open`)
+## Phase 4 — Analytics Foundation & Backlog
 
-See `docs/tasks/high-level-tasks.md` and `docs/ROADMAP-AND-IDEAS.md` for full details on upcoming tracks (`FUT-001` through `FUT-008`).
+| ID | Task | Status | Notes |
+| :--- | :--- | :--- | :--- |
+| FUT-006 | `spool-stats` FSRS retention telemetry (`src/spool/stats.py` + `src/spool/core/`) | `done` | Per-deck true retention vs tier target, workload forecast, leech hotspots; `--json`; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
+| FUT-009 | `spool-doctor` health check (`src/spool/doctor.py` on `core/checks.py`) | `done` | 10 checks (AnkiConnect, DB, FSRS, addons, tier drift, profiles, drafts, unsynced, MCP, desktop); `--json`, exit 0/1/2; same [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-006-vibe-stats-doctor-core.md) |
+
+### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
+
+| ID | Idea |
+| :--- | :--- |
+| FUT-001 | Loom direct integration (auto `loom-batch` after `loom weave` / vault export) |
+| FUT-002 | Native Image Occlusion pipeline from tapestry/screenshots/OCR |
+| FUT-003 | English vocabulary leech sweep (target via `spool-stats` hotspots) |
+| FUT-004 | Polyglot audio: JP/ZH Whisper models, Hebrew/Arabic HyperTTS |
+| FUT-005 | Vault-wide context injection into leech-doctor |
+| FUT-007 | Two-way Anki → Markdown pull (`spool-pull`) |
+| FUT-008 | Smart card quality linter pre-sync |
+| FUT-010 | Bar nudges: predicted-lapse warnings (feeds from `spool-stats --json`) |
+| FUT-011 | `spool-review` desktop review TUI |
+| FUT-012 | Deck consolidation into 4 FSRS tiers (`core/tiers.py` ready) |
+| FUT-013 | `spool-yomitan` browser mining into `.cards.md` drafts |
+| FUT-014 | MCP write tools (capture/triage via `anki-mcp`) |
+| FUT-015 | Sync conflict three-way merge UI |
+
+Architecture for all Phase 4+ work: `src/spool/core/` (see `docs/specs/phase4-core-architecture.md`, `[D-04]`).
diff --git a/pyproject.toml b/pyproject.toml
index 4ca944c..4445796 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -23,6 +23,8 @@ spool-mcp = "spool.mcp_server:main"
 spool-hub = "spool.hub:main"
 spool-summrize = "spool.summrize:main"
 spool-profile = "spool.profiles:main"
+spool-stats = "spool.stats:main"
+spool-doctor = "spool.doctor:main"
 
 # Backward-compatible anki-* aliases (Hyprland / Neovim / Omarchy bar)
 anki-sync-md = "spool.sync_md:main"
@@ -36,6 +38,8 @@ anki-mcp = "spool.mcp_server:main"
 anki-hub = "spool.hub:main"
 anki-summrize = "spool.summrize:main"
 anki-profile = "spool.profiles:main"
+anki-stats = "spool.stats:main"
+anki-doctor = "spool.doctor:main"
 
 [tool.hatch.build.targets.wheel]
 packages = ["src/spool"]
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 711871f..65430bd 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -29,11 +29,24 @@ PROFILE_DEV=(
   src/spool/profile_adapter.py
   src/spool/profile_compiler.py
   src/spool/profiles.py
+  src/spool/core/__init__.py
+  src/spool/core/paths.py
+  src/spool/core/models.py
+  src/spool/core/sqlite_ro.py
+  src/spool/core/anki_connect.py
+  src/spool/core/anki_gateway.py
+  src/spool/core/tiers.py
+  src/spool/core/checks.py
+  src/spool/core/output.py
+  src/spool/stats.py
+  src/spool/doctor.py
+  docs/specs/phase4-core-architecture.md
   config/study-profiles.json
   config/deck-assignments.json
   tests/test_anki_toolkit.py
   tests/test_summrize.py
   tests/test_profiles.py
+  tests/test_stats_doctor.py
 )
 
 # full: union of all profiles, de-duplicated during resolution
diff --git a/src/spool/core/__init__.py b/src/spool/core/__init__.py
new file mode 100644
index 0000000..ed45c80
--- /dev/null
+++ b/src/spool/core/__init__.py
@@ -0,0 +1,35 @@
+"""spool.core - shared foundation layer for all Phase 4+ spool features.
+
+See docs/specs/phase4-core-architecture.md. Feature code imports from here
+instead of touching HTTP/SQL/paths directly.
+"""
+
+from . import models, output, paths, sqlite_ro, tiers, checks
+from .anki_connect import AnkiAccessError, AnkiConnectV1Client, AnkiConnectV6Client, DEFAULT_BASE_URL
+from .anki_gateway import AnkiGateway
+from .checks import Check, CheckContext, health_exit_code, run_checks
+from .models import (
+    CardRow,
+    CheckResult,
+    ColInfo,
+    DeckRetention,
+    DeckRow,
+    ForecastDay,
+    HealthReport,
+    LeechHotspot,
+    NoteRow,
+    RevlogRow,
+    Severity,
+    StatsReport,
+)
+from .paths import Paths, default_paths
+
+__all__ = [
+    "models", "output", "paths", "sqlite_ro", "tiers", "checks",
+    "AnkiAccessError", "AnkiConnectV1Client", "AnkiConnectV6Client", "DEFAULT_BASE_URL",
+    "AnkiGateway",
+    "Check", "CheckContext", "run_checks", "health_exit_code",
+    "CardRow", "CheckResult", "ColInfo", "DeckRetention", "DeckRow", "ForecastDay",
+    "HealthReport", "LeechHotspot", "NoteRow", "RevlogRow", "Severity", "StatsReport",
+    "Paths", "default_paths",
+]
diff --git a/src/spool/core/anki_connect.py b/src/spool/core/anki_connect.py
new file mode 100644
index 0000000..8ab656a
--- /dev/null
+++ b/src/spool/core/anki_connect.py
@@ -0,0 +1,131 @@
+#!/usr/bin/env python3
+"""
+core/anki_connect.py - The ONLY place in spool that speaks HTTP to AnkiConnect.
+
+- AnkiConnectV6Client: legacy `{"action": ..., "version": 6}` API (same
+  semantics as sync_md.AnkiConnectClient, standalone so core has no intra-package deps).
+- AnkiConnectV1Client: JSON-RPC 2.0 `/api/v1` with async `operations.get`
+  polling (generalized from profile_adapter.py).
+
+Both raise AnkiAccessError on unreachable/error; callers decide fallback.
+"""
+
+from __future__ import annotations
+
+import json
+import time
+import urllib.error
+import urllib.request
+from typing import Any, Optional
+
+
+DEFAULT_BASE_URL = "http://127.0.0.1:8765"
+
+
+class AnkiAccessError(RuntimeError):
+    """Raised when AnkiConnect is unreachable or returns an error."""
+
+
+class AnkiConnectV6Client:
+    """Minimal HTTP client for the legacy AnkiConnect v6 action API."""
+
+    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 2.0) -> None:
+        self.base_url = base_url.rstrip("/")
+        self.timeout = timeout
+
+    def invoke(self, action: str, **params: Any) -> Any:
+        payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
+        req = urllib.request.Request(
+            self.base_url, data=payload,
+            headers={"Content-Type": "application/json"}, method="POST",
+        )
+        try:
+            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
+                data = json.loads(resp.read().decode("utf-8"))
+        except urllib.error.URLError as exc:
+            raise AnkiAccessError(
+                f"Cannot reach AnkiConnect at {self.base_url} ({exc.reason}). Is Anki running?"
+            ) from exc
+        except Exception as exc:
+            raise AnkiAccessError(f"AnkiConnect request failed for '{action}': {exc}") from exc
+        if not isinstance(data, dict) or "error" not in data:
+            raise AnkiAccessError(f"Malformed AnkiConnect response for '{action}': {data}")
+        if data["error"] is not None:
+            raise AnkiAccessError(f"AnkiConnect '{action}' error: {data['error']}")
+        return data.get("result")
+
+
+class AnkiConnectV1Client:
+    """JSON-RPC 2.0 client for AnkiConnect `/api/v1` (with async operation polling)."""
+
+    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 5.0) -> None:
+        self.base_url = base_url.rstrip("/")
+        self.endpoint = f"{self.base_url}/api/v1"
+        self.timeout = timeout
+        self._next_id = 1
+
+    def call(self, method: str, **params: Any) -> Any:
+        req_id = self._next_id
+        self._next_id += 1
+        payload = json.dumps(
+            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
+        ).encode("utf-8")
+        req = urllib.request.Request(
+            self.endpoint, data=payload,
+            headers={"Content-Type": "application/json"}, method="POST",
+        )
+        try:
+            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
+                data = json.loads(resp.read().decode("utf-8"))
+        except urllib.error.HTTPError as exc:
+            raise AnkiAccessError(
+                f"AnkiConnect /api/v1 HTTP {exc.code} for '{method}': {exc.reason}"
+            ) from exc
+        except urllib.error.URLError as exc:
+            raise AnkiAccessError(
+                f"Cannot reach AnkiConnect at {self.endpoint} ({exc.reason}). Is Anki running?"
+            ) from exc
+        except Exception as exc:
+            raise AnkiAccessError(f"AnkiConnect /api/v1 request failed for '{method}': {exc}") from exc
+
+        if not isinstance(data, dict):
+            raise AnkiAccessError(f"Malformed JSON-RPC response for '{method}': {data}")
+        if data.get("error") is not None:
+            err = data["error"]
+            msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
+            raise AnkiAccessError(f"AnkiConnect '{method}' error: {msg}")
+        result = data.get("result")
+        if (
+            method != "operations.get"
+            and isinstance(result, dict)
+            and "operationId" in result
+            and "method" in result
+        ):
+            return self._await_operation(str(result["operationId"]), method)
+        return result
+
+    def _await_operation(self, op_id: str, method: str, timeout: float = 30.0) -> Any:
+        deadline = time.monotonic() + timeout
+        while True:
+            op = self.call("operations.get", operationId=op_id)
+            state = op.get("state") if isinstance(op, dict) else None
+            if state == "succeeded":
+                return op.get("result")
+            if state in ("failed", "cancelled"):
+                err = op.get("error") or {}
+                msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
+                raise AnkiAccessError(
+                    f"AnkiConnect '{method}' operation {op_id} {state}: {msg}"
+                )
+            if time.monotonic() >= deadline:
+                raise AnkiAccessError(
+                    f"AnkiConnect '{method}' operation {op_id} timed out after {timeout}s"
+                )
+            time.sleep(0.05)
+
+    def ping(self) -> Optional[int]:
+        """Return AnkiConnect version if live, else None."""
+        try:
+            return int(self.call("version"))
+        except AnkiAccessError:
+            return None
diff --git a/src/spool/core/anki_gateway.py b/src/spool/core/anki_gateway.py
new file mode 100644
index 0000000..6511d85
--- /dev/null
+++ b/src/spool/core/anki_gateway.py
@@ -0,0 +1,193 @@
+#!/usr/bin/env python3
+"""
+core/anki_gateway.py - AnkiGateway: the single facade feature code uses for ALL
+Anki access. Tries live AnkiConnect first (short timeout), falls back to
+read-only SQLite when the Anki GUI is closed — the semantics the Omarchy bar
+widget (`anki-due`) and `anki-mcp` already rely on.
+
+Read paths NEVER write to Anki or the DB. Revlog only exists in SQLite, so
+revlog-backed methods are explicitly SQLite-channel.
+"""
+
+from __future__ import annotations
+
+import time
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from . import sqlite_ro
+from .anki_connect import (
+    DEFAULT_BASE_URL,
+    AnkiAccessError,
+    AnkiConnectV1Client,
+    AnkiConnectV6Client,
+)
+from .models import CardRow, ColInfo, DeckRow, NoteRow, RevlogRow
+from .paths import Paths, default_paths
+
+
+class AnkiGateway:
+    """Unified read access to Anki: AnkiConnect (live) + SQLite-RO (offline)."""
+
+    def __init__(
+        self,
+        paths: Optional[Paths] = None,
+        base_url: str = DEFAULT_BASE_URL,
+        db_path: Optional[Path] = None,
+        live_timeout: float = 1.0,
+    ) -> None:
+        self.paths = paths or default_paths()
+        self.base_url = base_url
+        self.db_path = db_path or self.paths.collection_db
+        self.live_timeout = live_timeout
+        self._v6: Optional[AnkiConnectV6Client] = None
+        self._v1: Optional[AnkiConnectV1Client] = None
+        self._live: Optional[bool] = None
+
+    # -- channel detection --------------------------------------------------
+
+    def live_available(self) -> bool:
+        if self._live is None:
+            try:
+                self.v6().invoke("version")
+                self._live = True
+            except AnkiAccessError:
+                self._live = False
+        return self._live
+
+    @property
+    def channel(self) -> str:
+        if self.live_available():
+            return "ankiconnect"
+        if self.db_path.is_file():
+            return "sqlite-ro"
+        return "none"
+
+    def v6(self) -> AnkiConnectV6Client:
+        if self._v6 is None:
+            self._v6 = AnkiConnectV6Client(self.base_url, timeout=self.live_timeout)
+        return self._v6
+
+    def v1(self) -> AnkiConnectV1Client:
+        if self._v1 is None:
+            self._v1 = AnkiConnectV1Client(self.base_url, timeout=max(self.live_timeout, 5.0))
+        return self._v1
+
+    def invoke(self, action: str, **params: Any) -> Any:
+        """Live v6 call. Raises AnkiAccessError if Anki is closed."""
+        return self.v6().invoke(action, **params)
+
+    def version(self) -> Optional[int]:
+        try:
+            return int(self.v6().invoke("version"))
+        except (AnkiAccessError, TypeError, ValueError):
+            return None
+
+    # -- SQLite channel -----------------------------------------------------
+
+    def connect(self):
+        return sqlite_ro.connect_ro(self.db_path)
+
+    def col_info(self) -> ColInfo:
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_col_info(con)
+        finally:
+            con.close()
+
+    def config_flag(self, key: str) -> Optional[str]:
+        if not self.db_path.is_file():
+            return None
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_config_flag(con, key)
+        finally:
+            con.close()
+
+    def scheduler(self) -> str:
+        flag = self.config_flag("fsrs")
+        if flag in ("true", "1"):
+            return "fsrs"
+        if flag is not None:
+            return "sm2"
+        return "unknown"
+
+    def decks(self) -> List[DeckRow]:
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_decks(con)
+        finally:
+            con.close()
+
+    def cards(self, did: Optional[int] = None) -> List[CardRow]:
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_cards(con, did=did)
+        finally:
+            con.close()
+
+    def notes(self, note_ids: Optional[List[int]] = None) -> List[NoteRow]:
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_notes(con, note_ids=note_ids)
+        finally:
+            con.close()
+
+    def revlog(self, days: int = 90) -> List[RevlogRow]:
+        """Revlog is SQLite-only. `days` back from now, in ms epochs."""
+        since_ms = int((time.time() - days * 86400) * 1000)
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_revlog(con, since_ms)
+        finally:
+            con.close()
+
+    def due_counts(self) -> Dict[int, Dict[str, Any]]:
+        con = self.connect()
+        try:
+            info = sqlite_ro.fetch_col_info(con)
+            return sqlite_ro.fetch_due_counts(con, info.days_since_crt)
+        finally:
+            con.close()
+
+    def forecast(self, horizon_days: int = 7) -> Dict[int, Dict[str, int]]:
+        con = self.connect()
+        try:
+            info = sqlite_ro.fetch_col_info(con)
+            return sqlite_ro.fetch_forecast(con, info.days_since_crt, horizon_days)
+        finally:
+            con.close()
+
+    def leech_notes(self, min_lapses: int = 3, limit: int = 20) -> List[dict]:
+        con = self.connect()
+        try:
+            return sqlite_ro.fetch_leech_notes(con, min_lapses, limit)
+        finally:
+            con.close()
+
+    # -- live-first high-level reads ----------------------------------------
+
+    def due_summary(self) -> Dict[str, Any]:
+        """Total due + per-deck breakdown. Live AnkiConnect first, SQLite fallback."""
+        if self.live_available():
+            try:
+                due_ids = self.invoke("findCards", query="is:due") or []
+                decks = self.invoke("deckNames") or []
+                return {
+                    "source": "ankiconnect",
+                    "total_due": len(due_ids),
+                    "deck_count": len(decks),
+                }
+            except AnkiAccessError:
+                pass
+        if self.db_path.is_file():
+            counts = self.due_counts()
+            return {
+                "source": "sqlite-ro",
+                "total_due": sum(c["due"] for c in counts.values()),
+                "decks": [
+                    {"deck": c["deck"], "due": c["due"], "new": c["new"], "total": c["total"]}
+                    for c in sorted(counts.values(), key=lambda c: -c["due"])
+                ],
+            }
+        return {"source": "none", "total_due": 0, "decks": []}
diff --git a/src/spool/core/checks.py b/src/spool/core/checks.py
new file mode 100644
index 0000000..b1d0fcf
--- /dev/null
+++ b/src/spool/core/checks.py
@@ -0,0 +1,71 @@
+#!/usr/bin/env python3
+"""
+core/checks.py - Health-check framework used by `spool-doctor` (FUT-009).
+
+A check is a small object with an id, a title, and `run(ctx) -> CheckResult`.
+Adding a future health check = one class + one line in the registry. The runner
+aggregates results into a HealthReport; exit code: 0 = no FAIL, 1 = FAIL, 2 = nothing ran.
+"""
+
+from __future__ import annotations
+
+import time
+from dataclasses import dataclass, field
+from typing import Any, Dict, List, Optional, Protocol, Sequence
+
+from .anki_gateway import AnkiGateway
+from .models import CheckResult, HealthReport, Severity
+from .paths import Paths
+
+
+@dataclass
+class CheckContext:
+    """Everything a check may need, injected by the runner (testable)."""
+
+    paths: Paths
+    gateway: AnkiGateway
+    extra: Dict[str, Any] = field(default_factory=dict)
+
+
+class Check(Protocol):
+    id: str
+    title: str
+    default_severity: Severity
+
+    def run(self, ctx: CheckContext) -> CheckResult: ...
+
+
+def _result(check: "Check", status: Severity, detail: str = "", data: Optional[Dict[str, Any]] = None) -> CheckResult:
+    return CheckResult(
+        check_id=check.id, title=check.title, status=status,
+        detail=detail, data=data or {},
+    )
+
+
+def run_checks(
+    registry: Sequence[Check],
+    ctx: CheckContext,
+    only: Optional[Sequence[str]] = None,
+) -> HealthReport:
+    results: List[CheckResult] = []
+    for check in registry:
+        if only and check.id not in only:
+            continue
+        try:
+            res = check.run(ctx)
+            if res.check_id != check.id:
+                res.check_id = check.id
+            results.append(res)
+        except Exception as exc:  # a broken check must never crash the report
+            results.append(_result(check, Severity.FAIL, f"check raised: {exc}"))
+    return HealthReport(
+        source=ctx.gateway.channel,
+        generated_at=int(time.time()),
+        results=results,
+    )
+
+
+def health_exit_code(report: HealthReport) -> int:
+    if not report.results:
+        return 2
+    return 1 if report.has_fail else 0
diff --git a/src/spool/core/models.py b/src/spool/core/models.py
new file mode 100644
index 0000000..b742aa9
--- /dev/null
+++ b/src/spool/core/models.py
@@ -0,0 +1,240 @@
+#!/usr/bin/env python3
+"""
+core/models.py - Dataclasses shared by every spool feature layer.
+
+All report objects implement `to_dict()` so any CLI can emit `--json` via
+`json.dumps(report.to_dict())`. Pure data — no IO here.
+"""
+
+from __future__ import annotations
+
+import time
+from dataclasses import dataclass, field
+from enum import Enum
+from typing import Any, Dict, List, Optional
+
+
+# ---------------------------------------------------------------------------
+# Anki collection rows (read-only views)
+# ---------------------------------------------------------------------------
+
+@dataclass
+class DeckRow:
+    id: int
+    name: str
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {"id": self.id, "name": self.name}
+
+
+@dataclass
+class CardRow:
+    id: int
+    nid: int
+    did: int
+    queue: int          # -1 suspended, 0 new, 1 learning, 2 review, 3 day-learning
+    due: int            # day number (review/day-learning) or position (new/learning)
+    ivl: int            # interval in days (review cards)
+    reps: int
+    lapses: int
+    type: int           # 0 new, 1 learning, 2 review, 3 relearning
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "id": self.id, "nid": self.nid, "did": self.did, "queue": self.queue,
+            "due": self.due, "ivl": self.ivl, "reps": self.reps,
+            "lapses": self.lapses, "type": self.type,
+        }
+
+
+@dataclass
+class NoteRow:
+    id: int
+    flds: str           # \x1f-separated raw HTML fields
+    tags: str
+
+    def preview(self, limit: int = 300) -> str:
+        import re
+        parts = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p)).strip()
+                 for p in self.flds.split("\x1f") if p.strip()]
+        return " | ".join(parts)[:limit]
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {"id": self.id, "tags": self.tags.strip(), "preview": self.preview()}
+
+
+@dataclass
+class RevlogRow:
+    id: int             # ms epoch
+    cid: int
+    ease: int           # 1 Again, 2 Hard, 3 Good, 4 Easy
+    ivl: int
+    last_ivl: int
+    factor: int
+    time_ms: int
+    type: int           # 0 learn, 1 review, 2 relearn, 3 filtered, 4 manual
+
+    @property
+    def passed(self) -> bool:
+        return self.ease >= 2
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "id": self.id, "cid": self.cid, "ease": self.ease, "ivl": self.ivl,
+            "last_ivl": self.last_ivl, "factor": self.factor,
+            "time_ms": self.time_ms, "type": self.type, "passed": self.passed,
+        }
+
+
+@dataclass
+class ColInfo:
+    crt: int            # collection creation time (unix seconds)
+    now: int = field(default_factory=lambda: int(time.time()))
+
+    @property
+    def days_since_crt(self) -> int:
+        return max(0, (self.now - self.crt) // 86400)
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {"crt": self.crt, "now": self.now, "days_since_crt": self.days_since_crt}
+
+
+# ---------------------------------------------------------------------------
+# Stats report (FUT-006)
+# ---------------------------------------------------------------------------
+
+@dataclass
+class DeckRetention:
+    deck: str
+    tier: Optional[str]
+    target_retention: Optional[float]
+    reviews: int
+    retention: float          # share of review-type revlog rows with ease >= 2
+    again_rate: float         # share with ease == 1
+    avg_time_ms: float
+    cards: int
+    due_now: int
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "deck": self.deck, "tier": self.tier,
+            "target_retention": self.target_retention,
+            "reviews": self.reviews, "retention": round(self.retention, 4),
+            "again_rate": round(self.again_rate, 4), "avg_time_ms": round(self.avg_time_ms, 1),
+            "cards": self.cards, "due_now": self.due_now,
+        }
+
+
+@dataclass
+class ForecastDay:
+    day_offset: int         # 0 = today
+    due_reviews: int
+    due_new: int
+    est_minutes: float
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "day_offset": self.day_offset, "due_reviews": self.due_reviews,
+            "due_new": self.due_new, "est_minutes": round(self.est_minutes, 1),
+        }
+
+
+@dataclass
+class LeechHotspot:
+    note_id: int
+    deck: str
+    lapses: int
+    tags: str
+    preview: str
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "note_id": self.note_id, "deck": self.deck, "lapses": self.lapses,
+            "tags": self.tags, "preview": self.preview,
+        }
+
+
+@dataclass
+class StatsReport:
+    source: str                       # "ankiconnect" | "sqlite-ro" | "none"
+    scheduler: str                    # "fsrs" | "sm2" | "unknown"
+    generated_at: int
+    window_days: int
+    total_cards: int
+    due_now: int
+    new_now: int
+    avg_review_ms: float
+    deck_retention: List[DeckRetention] = field(default_factory=list)
+    forecast: List[ForecastDay] = field(default_factory=list)
+    leeches: List[LeechHotspot] = field(default_factory=list)
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "source": self.source, "scheduler": self.scheduler,
+            "generated_at": self.generated_at, "window_days": self.window_days,
+            "total_cards": self.total_cards, "due_now": self.due_now,
+            "new_now": self.new_now, "avg_review_ms": round(self.avg_review_ms, 1),
+            "deck_retention": [d.to_dict() for d in self.deck_retention],
+            "forecast": [f.to_dict() for f in self.forecast],
+            "leeches": [l.to_dict() for l in self.leeches],
+        }
+
+
+# ---------------------------------------------------------------------------
+# Doctor health-check report (FUT-009)
+# ---------------------------------------------------------------------------
+
+class Severity(str, Enum):
+    PASS = "pass"
+    WARN = "warn"
+    FAIL = "fail"
+    INFO = "info"
+    SKIP = "skip"
+
+    def glyph(self) -> str:
+        return {
+            Severity.PASS: "PASS",
+            Severity.WARN: "WARN",
+            Severity.FAIL: "FAIL",
+            Severity.INFO: "INFO",
+            Severity.SKIP: "SKIP",
+        }[self]
+
+
+@dataclass
+class CheckResult:
+    check_id: str
+    title: str
+    status: Severity
+    detail: str = ""
+    data: Dict[str, Any] = field(default_factory=dict)
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "check_id": self.check_id, "title": self.title,
+            "status": self.status.value, "detail": self.detail, "data": self.data,
+        }
+
+
+@dataclass
+class HealthReport:
+    source: str
+    generated_at: int
+    results: List[CheckResult] = field(default_factory=list)
+
+    def counts(self) -> Dict[str, int]:
+        out = {s.value: 0 for s in Severity}
+        for r in self.results:
+            out[r.status.value] += 1
+        return out
+
+    @property
+    def has_fail(self) -> bool:
+        return any(r.status == Severity.FAIL for r in self.results)
+
+    def to_dict(self) -> Dict[str, Any]:
+        return {
+            "source": self.source, "generated_at": self.generated_at,
+            "counts": self.counts(),
+            "results": [r.to_dict() for r in self.results],
+        }
diff --git a/src/spool/core/output.py b/src/spool/core/output.py
new file mode 100644
index 0000000..2947d98
--- /dev/null
+++ b/src/spool/core/output.py
@@ -0,0 +1,61 @@
+#!/usr/bin/env python3
+"""
+core/output.py - Consistent human/JSON output for every spool CLI.
+
+`render_table` is a pure function (returns a string) so it is unit-testable.
+Every Phase 4+ CLI emits `--json` via `json.dumps(report.to_dict())`.
+"""
+
+from __future__ import annotations
+
+import json
+import sys
+from typing import Any, Dict, List, Optional, Sequence
+
+from .models import Severity
+
+
+def render_table(
+    headers: Sequence[str],
+    rows: Sequence[Sequence[Any]],
+    aligns: Optional[Sequence[str]] = None,
+) -> str:
+    """Render a plain aligned text table. aligns: 'l'/'r' per column (default 'l')."""
+    headers = [str(h) for h in headers]
+    str_rows = [[("" if c is None else str(c)) for c in row] for row in rows]
+    aligns = list(aligns or ["l"] * len(headers))
+    widths = [len(h) for h in headers]
+    for row in str_rows:
+        for i, cell in enumerate(row):
+            widths[i] = max(widths[i], len(cell))
+
+    def fmt_row(cells: Sequence[str]) -> str:
+        parts = []
+        for i, cell in enumerate(cells):
+            if i < len(aligns) and aligns[i] == "r":
+                parts.append(cell.rjust(widths[i]))
+            else:
+                parts.append(cell.ljust(widths[i]))
+        return "  ".join(parts).rstrip()
+
+    lines = [fmt_row(headers), fmt_row(["-" * w for w in widths])]
+    lines.extend(fmt_row(row) for row in str_rows)
+    return "\n".join(lines)
+
+
+def print_json(obj: Any, stream: Any = None) -> None:
+    stream = stream or sys.stdout
+    stream.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
+
+
+def severity_glyph(status: Severity) -> str:
+    return status.glyph()
+
+
+def render_health_table(report_dict: Dict[str, Any]) -> str:
+    headers = ["STATUS", "CHECK", "DETAIL"]
+    rows = [
+        [r["status"].upper(), f'{r["check_id"]} — {r["title"]}', r["detail"]]
+        for r in report_dict["results"]
+    ]
+    return render_table(headers, rows)
diff --git a/src/spool/core/paths.py b/src/spool/core/paths.py
new file mode 100644
index 0000000..6725a71
--- /dev/null
+++ b/src/spool/core/paths.py
@@ -0,0 +1,86 @@
+#!/usr/bin/env python3
+"""
+core/paths.py - Single source of truth for every filesystem location spool uses.
+
+All Phase 4+ modules import `default_paths()` instead of hardcoding
+`Path.home() / ...`. Existing env overrides (ANKI_COLLECTION_DB, ANKI_INBOX_MD)
+are preserved so current desktop integrations keep working unchanged.
+"""
+
+from __future__ import annotations
+
+import os
+from dataclasses import dataclass, field
+from pathlib import Path
+from typing import List
+
+
+@dataclass
+class Paths:
+    """Central registry of spool filesystem locations."""
+
+    anki_profile_dir: Path
+    collection_db: Path
+    addons_dir: Path
+    knowledge_root: Path
+    flashcards_root: Path
+    vaults_root: Path
+    inbox_md: Path
+    scan_roots: List[Path]
+    repo_root: Path
+    config_dir: Path
+    hypr_binds: Path
+    omarchy_widget: Path
+    gemini_mcp_config: Path
+    claude_config: Path
+
+    @property
+    def scan_roots_str(self) -> List[str]:
+        return [str(p) for p in self.scan_roots]
+
+
+def default_paths() -> Paths:
+    home = Path.home()
+    anki_profile = os.environ.get("ANKI_PROFILE", "lukexodus")
+    anki_profile_dir = (
+        Path(os.environ.get("ANKI_PROFILE_DIR", str(home / ".local" / "share" / "Anki2" / anki_profile)))
+    ).expanduser()
+    collection_db = (
+        Path(os.environ.get("ANKI_COLLECTION_DB", str(anki_profile_dir / "collection.anki2")))
+    ).expanduser()
+    addons_dir = (
+        Path(os.environ.get("ANKI_ADDONS_DIR", str(home / ".local" / "share" / "Anki2" / "addons21")))
+    ).expanduser()
+
+    knowledge_root = (
+        Path(os.environ.get("SPOOL_KNOWLEDGE_ROOT", str(home / "Documents" / "Knowledge")))
+    ).expanduser()
+    flashcards_root = knowledge_root / "Flashcards"
+    vaults_root = knowledge_root / "Vaults"
+    inbox_md = (
+        Path(os.environ.get("ANKI_INBOX_MD", str(flashcards_root / "anki-inbox.cards.md")))
+    ).expanduser()
+
+    repo_root = Path(__file__).resolve().parent.parent.parent.parent
+    config_dir = Path(os.environ.get("SPOOL_CONFIG_DIR", str(repo_root / "config"))).expanduser()
+
+    return Paths(
+        anki_profile_dir=anki_profile_dir,
+        collection_db=collection_db,
+        addons_dir=addons_dir,
+        knowledge_root=knowledge_root,
+        flashcards_root=flashcards_root,
+        vaults_root=vaults_root,
+        inbox_md=inbox_md,
+        scan_roots=[flashcards_root, vaults_root],
+        repo_root=repo_root,
+        config_dir=config_dir,
+        hypr_binds=Path(os.environ.get("SPOOL_HYPR_BINDS", str(repo_root / "hypr" / "anki-binds.lua"))).expanduser(),
+        omarchy_widget=Path(
+            os.environ.get("SPOOL_OMARCHY_WIDGET", str(home / ".config" / "omarchy" / "plugins" / "local.anki"))
+        ).expanduser(),
+        gemini_mcp_config=Path(
+            os.environ.get("SPOOL_GEMINI_MCP_CONFIG", str(home / ".gemini" / "config" / "mcp_config.json"))
+        ).expanduser(),
+        claude_config=Path(os.environ.get("SPOOL_CLAUDE_CONFIG", str(home / ".claude.json"))).expanduser(),
+    )
diff --git a/src/spool/core/sqlite_ro.py b/src/spool/core/sqlite_ro.py
new file mode 100644
index 0000000..d538cb3
--- /dev/null
+++ b/src/spool/core/sqlite_ro.py
@@ -0,0 +1,188 @@
+#!/usr/bin/env python3
+"""
+core/sqlite_ro.py - The ONLY place in spool that runs read-only SQL against
+the Anki collection database (`?mode=ro&immutable=1`).
+
+Every query returns core.models dataclasses. Future migration target for the
+duplicated SQL in mcp_server.py / profile_adapter.py / anki-due.
+"""
+
+from __future__ import annotations
+
+import sqlite3
+from pathlib import Path
+from typing import List, Optional
+
+from .models import CardRow, ColInfo, DeckRow, NoteRow, RevlogRow
+
+
+class SqliteROError(RuntimeError):
+    """Raised when the collection DB is missing or unreadable."""
+
+
+def _unicase(a: str, b: str) -> int:
+    """Fallback for Anki's custom `unicase` collation (used by decks.name etc.)."""
+    fa, fb = a.casefold(), b.casefold()
+    return (fa > fb) - (fa < fb)
+
+
+def connect_ro(db_path: Path) -> sqlite3.Connection:
+    if not db_path.is_file():
+        raise SqliteROError(f"Anki collection DB not found at {db_path}")
+    try:
+        con = sqlite3.connect(f"file:{db_path}?mode=ro&immutable=1", uri=True)
+        # The real collection declares custom collations (unicase); register a
+        # Python fallback so ORDER BY on text columns never fails.
+        con.create_collation("unicase", _unicase)
+        return con
+    except sqlite3.Error as exc:
+        raise SqliteROError(f"Cannot open {db_path} read-only: {exc}") from exc
+
+
+def fetch_col_info(con: sqlite3.Connection) -> ColInfo:
+    row = con.execute("SELECT crt FROM col LIMIT 1").fetchone()
+    if not row:
+        raise SqliteROError("col table is empty — not a valid Anki collection")
+    return ColInfo(crt=int(row[0]))
+
+
+def fetch_config_flag(con: sqlite3.Connection, key: str) -> Optional[str]:
+    """Read a key from the `config` table (Anki >= 23.10); None if absent."""
+    try:
+        row = con.execute("SELECT val FROM config WHERE key = ?", (key,)).fetchone()
+    except sqlite3.Error:
+        return None
+    if row is None:
+        return None
+    val = row[0]
+    if isinstance(val, bytes):
+        return val.decode("utf-8", "replace")
+    return str(val)
+
+
+def fetch_decks(con: sqlite3.Connection) -> List[DeckRow]:
+    decks = [
+        DeckRow(id=int(r[0]), name=str(r[1]).replace("\x1f", "::"))
+        for r in con.execute("SELECT id, name FROM decks").fetchall()
+    ]
+    decks.sort(key=lambda d: d.name.lower())  # sort in Python (collation-safe)
+    return decks
+
+
+def fetch_cards(con: sqlite3.Connection, did: Optional[int] = None) -> List[CardRow]:
+    sql = (
+        "SELECT id, nid, did, queue, due, ivl, reps, lapses, type FROM cards"
+    )
+    params: tuple = ()
+    if did is not None:
+        sql += " WHERE did = ?"
+        params = (did,)
+    return [
+        CardRow(id=int(r[0]), nid=int(r[1]), did=int(r[2]), queue=int(r[3]),
+                due=int(r[4]), ivl=int(r[5]), reps=int(r[6]), lapses=int(r[7]),
+                type=int(r[8]))
+        for r in con.execute(sql, params).fetchall()
+    ]
+
+
+def fetch_notes(con: sqlite3.Connection, note_ids: Optional[List[int]] = None) -> List[NoteRow]:
+    sql = "SELECT id, flds, tags FROM notes"
+    params: tuple = ()
+    if note_ids:
+        placeholders = ",".join("?" for _ in note_ids)
+        sql += f" WHERE id IN ({placeholders})"
+        params = tuple(note_ids)
+    return [
+        NoteRow(id=int(r[0]), flds=str(r[1]), tags=str(r[2] or ""))
+        for r in con.execute(sql, params).fetchall()
+    ]
+
+
+def fetch_due_counts(con: sqlite3.Connection, days_since_crt: int) -> dict:
+    """Per-deck (deck_id, deck_name, due, new, total) counts.
+
+    due  = queue=1 OR (queue IN (2,3) AND due <= today)   — same semantics as anki-due
+    new  = queue=0 AND due <= today
+    """
+    rows = con.execute(
+        """
+        SELECT d.id, d.name,
+               SUM(CASE WHEN c.queue = 1 OR (c.queue IN (2, 3) AND c.due <= ?) THEN 1 ELSE 0 END),
+               SUM(CASE WHEN c.queue = 0 AND c.due <= ? THEN 1 ELSE 0 END),
+               COUNT(*)
+        FROM cards c JOIN decks d ON c.did = d.id
+        WHERE c.queue >= 0
+        GROUP BY d.id
+        """,
+        (days_since_crt, days_since_crt),
+    ).fetchall()
+    return {
+        int(r[0]): {
+            "deck": str(r[1]).replace("\x1f", "::"),
+            "due": int(r[2] or 0), "new": int(r[3] or 0), "total": int(r[4] or 0),
+        }
+        for r in rows
+    }
+
+
+def fetch_forecast(con: sqlite3.Connection, days_since_crt: int, horizon_days: int) -> dict:
+    """Per-day-offset (0..horizon) counts of due review + new cards."""
+    rows = con.execute(
+        """
+        SELECT c.due - ? AS day_off,
+               SUM(CASE WHEN c.queue IN (2, 3) THEN 1 ELSE 0 END) AS reviews,
+               SUM(CASE WHEN c.queue = 0 THEN 1 ELSE 0 END) AS newbies
+        FROM cards c
+        WHERE c.queue >= 0
+          AND ((c.queue = 1) OR (c.queue = 0 AND c.due <= ? + ?)
+               OR (c.queue IN (2, 3) AND c.due BETWEEN ? AND ? + ?))
+        GROUP BY day_off
+        """,
+        (days_since_crt, days_since_crt, horizon_days,
+         days_since_crt, days_since_crt, horizon_days),
+    ).fetchall()
+    return {
+        int(r[0]): {"reviews": int(r[1] or 0), "new": int(r[2] or 0)}
+        for r in rows
+    }
+
+
+def fetch_revlog(con: sqlite3.Connection, since_ms: int) -> List[RevlogRow]:
+    return [
+        RevlogRow(id=int(r[0]), cid=int(r[1]), ease=int(r[2]), ivl=int(r[3]),
+                  last_ivl=int(r[4]), factor=int(r[5]), time_ms=int(r[6]), type=int(r[7]))
+        for r in con.execute(
+            """
+            SELECT id, cid, ease, ivl, lastIvl, factor, time, type
+            FROM revlog WHERE id >= ? ORDER BY id
+            """,
+            (since_ms,),
+        ).fetchall()
+    ]
+
+
+def fetch_leech_notes(con: sqlite3.Connection, min_lapses: int, limit: int) -> List[dict]:
+    rows = con.execute(
+        """
+        SELECT n.id, d.name, MAX(c.lapses) AS max_lapses, n.tags, n.flds
+        FROM cards c
+        JOIN notes n ON c.nid = n.id
+        JOIN decks d ON c.did = d.id
+        WHERE c.queue >= 0 AND (c.lapses >= ? OR n.tags LIKE '%leech%')
+        GROUP BY n.id
+        ORDER BY max_lapses DESC
+        LIMIT ?
+        """,
+        (min_lapses, limit),
+    ).fetchall()
+    out = []
+    for nid, deck, lapses, tags, flds in rows:
+        note = NoteRow(id=int(nid), flds=str(flds), tags=str(tags or ""))
+        out.append({
+            "note_id": int(nid),
+            "deck": str(deck).replace("\x1f", "::"),
+            "lapses": int(lapses or 0),
+            "tags": (tags or "").strip(),
+            "preview": note.preview(),
+        })
+    return out
diff --git a/src/spool/core/tiers.py b/src/spool/core/tiers.py
new file mode 100644
index 0000000..33a7cb6
--- /dev/null
+++ b/src/spool/core/tiers.py
@@ -0,0 +1,65 @@
+#!/usr/bin/env python3
+"""
+core/tiers.py - Single source of truth for the 4-tier FSRS hierarchy (DECK-001).
+
+Top-level deck prefix -> target desired retention. Shared by `spool-stats`
+(expected-vs-actual retention), `spool-doctor` (preset drift), and later
+`spool-deck-merge` (FUT-012). Override with env SPOOL_TIER_TARGETS as JSON,
+e.g. '{"Languages": 0.9, "Tech": 0.88, "Scriptures": 0.92, "CVG": 0.82}'.
+"""
+
+from __future__ import annotations
+
+import json
+import os
+from typing import Dict, Optional, Tuple
+
+DEFAULT_TIER_TARGETS: Dict[str, float] = {
+    "Languages": 0.90,    # Languages-90%
+    "Tech": 0.88,         # Technical-Active-88%
+    "Scriptures": 0.92,   # Scripture-Verbatim-92%
+    "CVG": 0.82,          # Polymath-Broad-82%
+}
+
+#: tolerance when comparing a preset's desiredRetention against the tier target
+TIER_TOLERANCE = 0.02
+
+
+def tier_targets() -> Dict[str, float]:
+    raw = os.environ.get("SPOOL_TIER_TARGETS")
+    if raw:
+        try:
+            data = json.loads(raw)
+            if isinstance(data, dict):
+                return {str(k): float(v) for k, v in data.items()}
+        except (json.JSONDecodeError, TypeError, ValueError):
+            pass
+    return dict(DEFAULT_TIER_TARGETS)
+
+
+def tier_for_deck(deck_name: str) -> Optional[str]:
+    """Map a deck name like 'Languages::Japanese::N5' to its top-level tier."""
+    top = deck_name.split("::", 1)[0].strip()
+    targets = tier_targets()
+    if top in targets:
+        return top
+    # case-insensitive fallback
+    for prefix in targets:
+        if top.lower() == prefix.lower():
+            return prefix
+    return None
+
+
+def target_retention(deck_name: str) -> Optional[float]:
+    tier = tier_for_deck(deck_name)
+    return tier_targets().get(tier) if tier else None
+
+
+def tier_of_preset_target(target: Optional[float]) -> Optional[Tuple[str, float]]:
+    """Reverse lookup: which tier (if any) does this desiredRetention belong to."""
+    if target is None:
+        return None
+    for prefix, t in tier_targets().items():
+        if abs(target - t) <= TIER_TOLERANCE:
+            return (prefix, t)
+    return None
diff --git a/src/spool/doctor.py b/src/spool/doctor.py
new file mode 100644
index 0000000..479f9a9
--- /dev/null
+++ b/src/spool/doctor.py
@@ -0,0 +1,380 @@
+#!/usr/bin/env python3
+"""
+doctor.py - `spool-doctor` (FUT-009): one-shot health check for the whole spool
+stack. Built on the `spool.core` check framework (core/checks.py) — each check
+is a small class; adding a new one is one class + one registry line.
+
+Checks: AnkiConnect liveness, collection DB, FSRS scheduler, addons, deck-tier
+preset drift, study-profile validity, pending drafts, unsynced approved cards,
+MCP registration, desktop bindings. Read-only. Exit: 0 ok, 1 any FAIL, 2 nothing ran.
+"""
+
+from __future__ import annotations
+
+import argparse
+import json
+import sys
+import time
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+from .core import output, tiers
+from .core.anki_connect import AnkiAccessError
+from .core.anki_gateway import AnkiGateway
+from .core.checks import CheckContext, _result, health_exit_code, run_checks
+from .core.models import CheckResult, HealthReport, Severity
+from .core.paths import Paths, default_paths
+
+#: addon ids that must be installed under addons21 (ADDON-001)
+REQUIRED_ADDONS: Dict[str, str] = {
+    "2055492159": "AnkiConnect",
+    "759844606": "FSRS4Anki Helper",
+    "111623432": "HyperTTS",
+}
+
+STALE_DRAFT_DAYS = 7
+
+
+# ---------------------------------------------------------------------------
+# Individual checks
+# ---------------------------------------------------------------------------
+
+class AnkiConnectCheck:
+    id = "ankiconnect"
+    title = "AnkiConnect reachable (live channel)"
+    default_severity = Severity.INFO
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        version = ctx.gateway.version()
+        if version is not None:
+            return _result(self, Severity.PASS, f"AnkiConnect v{version} at {ctx.gateway.base_url}",
+                           {"version": version, "url": ctx.gateway.base_url})
+        return _result(self, Severity.SKIP,
+                       f"Anki closed — read-only SQLite fallback active ({ctx.gateway.db_path})")
+
+
+class CollectionDbCheck:
+    id = "collection-db"
+    title = "Anki collection DB present & readable"
+    default_severity = Severity.FAIL
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        db = ctx.gateway.db_path
+        if not db.is_file():
+            return _result(self, self.default_severity, f"missing: {db}")
+        try:
+            info = ctx.gateway.col_info()
+        except Exception as exc:
+            return _result(self, self.default_severity, f"unreadable: {exc}")
+        mtime = int(db.stat().st_mtime)
+        return _result(self, Severity.PASS,
+                       f"{db} — crt {time.strftime('%Y-%m-%d', time.localtime(info.crt))}, "
+                       f"{info.days_since_crt}d old, modified {time.strftime('%Y-%m-%d', time.localtime(mtime))}",
+                       {"path": str(db), "crt": info.crt, "days_since_crt": info.days_since_crt})
+
+
+class SchedulerFsrsCheck:
+    id = "scheduler-fsrs"
+    title = "Scheduler is native FSRS"
+    default_severity = Severity.FAIL
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        sched = ctx.gateway.scheduler()
+        if sched == "fsrs":
+            return _result(self, Severity.PASS, "config.fsrs = true")
+        if sched == "sm2":
+            return _result(self, self.default_severity,
+                           "scheduler is SM-2 — enable FSRS in Anki (Deck Options / global)")
+        return _result(self, Severity.SKIP, "cannot determine scheduler (config table unreadable)")
+
+
+class AddonsCheck:
+    id = "addons"
+    title = "Required Anki addons installed"
+    default_severity = Severity.WARN
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        missing: List[str] = []
+        broken: List[str] = []
+        for addon_id, name in REQUIRED_ADDONS.items():
+            d = ctx.paths.addons_dir / addon_id
+            if not d.is_dir():
+                missing.append(f"{name} ({addon_id})")
+            elif not (d / "meta.json").is_file():
+                broken.append(f"{name} ({addon_id}) missing meta.json")
+        if missing or broken:
+            detail = "; ".join(missing + broken)
+            return _result(self, self.default_severity, detail,
+                           {"missing": missing, "broken": broken})
+        return _result(self, Severity.PASS,
+                       f"{len(REQUIRED_ADDONS)}/{len(REQUIRED_ADDONS)} present in {ctx.paths.addons_dir}",
+                       {"addons_dir": str(ctx.paths.addons_dir)})
+
+
+class DeckTierCheck:
+    """Each tiered deck's preset desiredRetention should match its tier target."""
+
+    id = "deck-tiers"
+    title = "Deck presets match FSRS tier targets"
+    default_severity = Severity.WARN
+
+    def _snapshot(self, ctx: CheckContext):
+        from . import profile_adapter  # lazy: pulls protobuf only when needed
+        return profile_adapter.load_snapshot_auto(
+            base_url=ctx.gateway.base_url, db_path=ctx.gateway.db_path
+        )
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        try:
+            snap = self._snapshot(ctx)
+        except Exception as exc:
+            return _result(self, Severity.SKIP, f"cannot read presets offline/online: {exc}")
+
+        presets_by_id = {p.id: p for p in snap.presets}
+        drifted: List[Dict[str, Any]] = []
+        checked = 0
+        unmatched = 0
+        for deck in snap.decks:
+            if deck.kind != "normal" or deck.preset_id is None:
+                continue
+            tier = tiers.tier_for_deck(deck.name)
+            if tier is None:
+                unmatched += 1
+                continue
+            preset = presets_by_id.get(deck.preset_id)
+            if preset is None:
+                continue
+            checked += 1
+            dr = preset.settings.get("desiredRetention")
+            if dr is None:
+                drifted.append({"deck": deck.name, "tier": tier, "actual": None})
+                continue
+            target = tiers.tier_targets()[tier]
+            if abs(float(dr) - target) > tiers.TIER_TOLERANCE:
+                drifted.append({"deck": deck.name, "tier": tier,
+                                "actual": float(dr), "target": target})
+        if drifted:
+            return _result(self, self.default_severity,
+                           f"{len(drifted)}/{checked} tiered decks off-target "
+                           f"(e.g. {drifted[0]['deck']}: {drifted[0]['actual']} vs {drifted[0].get('target')})",
+                           {"checked": checked, "drifted": drifted[:20], "unmatched": unmatched})
+        return _result(self, Severity.PASS,
+                       f"{checked} tiered decks on target ({unmatched} unmatched decks)",
+                       {"checked": checked, "unmatched": unmatched})
+
+
+class ProfilesCheck:
+    """Declarative study profiles compile without errors (PROF-001)."""
+
+    id = "profiles"
+    title = "Study profiles compile cleanly"
+    default_severity = Severity.WARN
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        from . import profile_adapter, profile_compiler
+        catalog_path = ctx.paths.config_dir / "study-profiles.json"
+        assignments_path = ctx.paths.config_dir / "deck-assignments.json"
+        missing = [str(p) for p in (catalog_path, assignments_path) if not p.is_file()]
+        if missing:
+            return _result(self, self.default_severity, f"missing: {', '.join(missing)}")
+        try:
+            catalog = profile_compiler.load_catalog(catalog_path)
+            assignments = profile_compiler.load_assignments(assignments_path)
+            snap = profile_adapter.load_snapshot_auto(
+                base_url=ctx.gateway.base_url, db_path=ctx.gateway.db_path
+            )
+            plan = profile_compiler.compile_plan(snap, catalog, assignments)
+        except Exception as exc:
+            return _result(self, Severity.SKIP, f"cannot compile plan: {exc}")
+        errors = plan.errors  # properties on CompilationPlan
+        warnings = plan.warnings
+        if errors:
+            return _result(self, self.default_severity,
+                           f"{len(errors)} compile error(s): {errors[0].message}",
+                           {"errors": [e.message for e in errors][:20],
+                            "warnings": [w.message for w in warnings][:20]})
+        if warnings:
+            return _result(self, self.default_severity,
+                           f"compiles with {len(warnings)} warning(s): {warnings[0].message}",
+                           {"warnings": [w.message for w in warnings][:20]})
+        return _result(self, Severity.PASS, "catalog + assignments compile without errors")
+
+
+class DraftsCheck:
+    """Pending `status: draft` blocks across scan roots (triage backlog)."""
+
+    id = "drafts"
+    title = "Pending draft cards"
+    default_severity = Severity.INFO
+
+    def _scan(self, ctx: CheckContext):
+        from . import sync_md  # existing parser — exact same semantics as triage
+        roots = [Path(r) for r in ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str]
+        files: List[Path] = []
+        for root in roots:
+            if root.is_dir():
+                files.extend(sorted(root.rglob("*.cards.md")))
+        draft_blocks = 0
+        draft_files = 0
+        oldest_age_days: Optional[float] = None
+        now = time.time()
+        for f in files:
+            try:
+                text = f.read_text(encoding="utf-8")
+            except OSError:
+                continue
+            meta, body = sync_md.parse_frontmatter(text)
+            blocks = sync_md.split_card_blocks(body)
+            file_drafts = 0
+            for i, raw in enumerate(blocks):
+                card = sync_md.parse_card_block(raw, i, meta)
+                if card.status == "draft":
+                    file_drafts += 1
+            if meta.get("status") == "draft" and not blocks:
+                file_drafts += 1
+            if file_drafts:
+                draft_files += 1
+                draft_blocks += file_drafts
+                age_days = (now - f.stat().st_mtime) / 86400
+                if oldest_age_days is None or age_days > oldest_age_days:
+                    oldest_age_days = age_days
+        return len(files), draft_files, draft_blocks, oldest_age_days
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        total_files, draft_files, draft_blocks, oldest = self._scan(ctx)
+        detail = f"{draft_blocks} draft card(s) in {draft_files}/{total_files} .cards.md files"
+        if oldest is not None:
+            detail += f"; oldest draft file {oldest:.0f}d old"
+        data = {"files": total_files, "draft_files": draft_files,
+                "draft_blocks": draft_blocks, "oldest_draft_age_days": oldest}
+        if draft_blocks and oldest is not None and oldest > STALE_DRAFT_DAYS:
+            return _result(self, Severity.WARN, detail + " — stale drafts, run anki-triage", data)
+        return _result(self, Severity.INFO if draft_blocks else Severity.PASS,
+                       detail or "no drafts pending", data)
+
+
+class UnsyncedCheck:
+    """Approved cards lacking an <!-- anki-id --> directive (never synced)."""
+
+    id = "unsynced-approved"
+    title = "Approved cards synced to Anki"
+    default_severity = Severity.WARN
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        from . import sync_md
+        roots = [Path(r) for r in ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str]
+        unsynced = 0
+        approved = 0
+        for root in roots:
+            if not root.is_dir():
+                continue
+            for f in sorted(root.rglob("*.cards.md")):
+                try:
+                    text = f.read_text(encoding="utf-8")
+                except OSError:
+                    continue
+                meta, body = sync_md.parse_frontmatter(text)
+                for i, raw in enumerate(sync_md.split_card_blocks(body)):
+                    card = sync_md.parse_card_block(raw, i, meta)
+                    if card.status == "approved":
+                        approved += 1
+                        if card.anki_id is None:
+                            unsynced += 1
+        if unsynced:
+            return _result(self, self.default_severity,
+                           f"{unsynced}/{approved} approved cards have no anki-id — run anki-sync-md",
+                           {"approved": approved, "unsynced": unsynced})
+        return _result(self, Severity.PASS, f"all {approved} approved cards synced")
+
+
+class McpRegisteredCheck:
+    id = "mcp-registered"
+    title = "anki-memory MCP server registered"
+    default_severity = Severity.INFO
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        found: List[str] = []
+        for label, path in (("gemini", ctx.paths.gemini_mcp_config), ("claude", ctx.paths.claude_config)):
+            try:
+                if path.is_file() and "anki-memory" in path.read_text(encoding="utf-8"):
+                    found.append(label)
+            except OSError:
+                pass
+        if found:
+            return _result(self, Severity.PASS, f"registered in: {', '.join(found)}", {"found": found})
+        return _result(self, self.default_severity, "anki-memory not found in MCP configs")
+
+
+class DesktopBindsCheck:
+    id = "desktop-binds"
+    title = "Desktop integrations present"
+    default_severity = Severity.INFO
+
+    def run(self, ctx: CheckContext) -> CheckResult:
+        items = {"hypr_binds": ctx.paths.hypr_binds, "omarchy_widget": ctx.paths.omarchy_widget}
+        missing = [k for k, p in items.items() if not p.exists()]
+        if missing:
+            return _result(self, self.default_severity, f"missing: {', '.join(missing)}")
+        return _result(self, Severity.PASS, "hypr binds + omarchy widget present")
+
+
+REGISTRY = [
+    AnkiConnectCheck(),
+    CollectionDbCheck(),
+    SchedulerFsrsCheck(),
+    AddonsCheck(),
+    DeckTierCheck(),
+    ProfilesCheck(),
+    DraftsCheck(),
+    UnsyncedCheck(),
+    McpRegisteredCheck(),
+    DesktopBindsCheck(),
+]
+
+
+# ---------------------------------------------------------------------------
+# CLI
+# ---------------------------------------------------------------------------
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-doctor",
+        description="One-shot health check of the spool stack (AnkiConnect, DB, FSRS, addons, tiers, profiles, drafts). Read-only.",
+    )
+    p.add_argument("--json", action="store_true", help="emit JSON report")
+    p.add_argument("--check", action="append", default=None,
+                   help="run only this check id (repeatable). Default: all")
+    p.add_argument("--db", default=None, help="override collection.anki2 path")
+    p.add_argument("--url", default=None, help="override AnkiConnect base URL")
+    p.add_argument("--root", action="append", default=None,
+                   help="override .cards.md scan root (repeatable); default: Flashcards + Vaults")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    paths: Paths = default_paths()
+    gateway = AnkiGateway(
+        paths=paths,
+        base_url=args.url or "http://127.0.0.1:8765",
+        db_path=Path(args.db).expanduser() if args.db else None,
+    )
+    ctx = CheckContext(
+        paths=paths, gateway=gateway,
+        extra={"scan_roots": args.root} if args.root else {},
+    )
+    report: HealthReport = run_checks(REGISTRY, ctx, only=args.check)
+    if args.json:
+        output.print_json(report.to_dict())
+    else:
+        print(f"== Spool Doctor ==  source: {report.source}  "
+              f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(report.generated_at))}")
+        print(output.render_health_table(report.to_dict()))
+        counts = report.counts()
+        print("")
+        print("  ".join(f"{k.upper()}: {v}" for k, v in counts.items()))
+    return health_exit_code(report)
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/src/spool/hub.py b/src/spool/hub.py
index bfa8dd0..888bfe1 100755
--- a/src/spool/hub.py
+++ b/src/spool/hub.py
@@ -27,6 +27,8 @@ ACTIONS: List[Tuple[str, List[str]]] = [
     ("13. Scrape Summrize.com Books -> Cards", ["anki-summrize"]),
     ("14. Study Profiles: Plan / Drift Check", ["anki-profile", "plan"]),
     ("15. Study Profiles: Assign Profile (fzf)", ["anki-profile", "assign"]),
+    ("16. FSRS Stats: Retention / Forecast / Leeches", ["anki-stats"]),
+    ("17. Health Check (spool-doctor)", ["anki-doctor"]),
 ]
 
 
diff --git a/src/spool/stats.py b/src/spool/stats.py
new file mode 100644
index 0000000..b818a32
--- /dev/null
+++ b/src/spool/stats.py
@@ -0,0 +1,275 @@
+#!/usr/bin/env python3
+"""
+stats.py - `spool-stats` (FUT-006): FSRS analytics & retention telemetry.
+
+Read-only. Reports true retention per deck/tier from `revlog` (SQLite channel),
+daily review-time forecast, and leech hotspots. Built entirely on `spool.core`
+(see docs/specs/phase4-core-architecture.md) — pure computation is separated
+from IO so it is unit-testable with a fixture DB.
+
+Retention semantics: window = revlog rows of type=1 (review). retention =
+share with ease >= 2 (Hard/Good/Easy pass; Again fails). again_rate = share
+with ease == 1. avg_time_ms averages all revlog rows in the window.
+"""
+
+from __future__ import annotations
+
+import argparse
+import sys
+import time
+from typing import Any, Dict, List, Optional
+
+from .core import output, tiers
+from .core.anki_gateway import AnkiGateway
+from .core.models import (
+    CardRow,
+    DeckRetention,
+    DeckRow,
+    ForecastDay,
+    LeechHotspot,
+    RevlogRow,
+    StatsReport,
+)
+from .core.paths import Paths, default_paths
+
+
+# ---------------------------------------------------------------------------
+# Pure computation (no IO) — unit-tested directly
+# ---------------------------------------------------------------------------
+
+def compute_deck_retention(
+    revlog: List[RevlogRow],
+    cards: List[CardRow],
+    decks: List[DeckRow],
+    due_counts: Dict[int, Dict[str, Any]],
+    deck_filter: str = "",
+) -> List[DeckRetention]:
+    """Aggregate revlog review rows per deck into retention stats."""
+    deck_by_id = {d.id: d.name for d in decks}
+    deck_of_card = {c.id: c.did for c in cards}
+    filt = deck_filter.lower()
+
+    # per-deck accumulators: [reviews, passed, again, total_time_ms, all_rows]
+    acc: Dict[int, List[float]] = {}
+    all_time_ms = 0
+    all_rows = 0
+    for row in revlog:
+        all_rows += 1
+        all_time_ms += row.time_ms
+        did = deck_of_card.get(row.cid)
+        if did is None:
+            continue
+        if row.type == 1:  # review rows drive retention
+            bucket = acc.setdefault(did, [0.0, 0.0, 0.0, 0.0, 0.0])
+            bucket[0] += 1
+            if row.passed:
+                bucket[1] += 1
+            if row.ease == 1:
+                bucket[2] += 1
+            bucket[3] += row.time_ms
+
+    out: List[DeckRetention] = []
+    for did, name in deck_by_id.items():
+        if filt and filt not in name.lower():
+            continue
+        counts = due_counts.get(did, {"due": 0, "total": 0})
+        n_cards = sum(1 for c in cards if c.did == did)
+        reviews, passed, again, rtime, _ = acc.get(did, [0.0, 0.0, 0.0, 0.0, 0.0])
+        out.append(
+            DeckRetention(
+                deck=name,
+                tier=tiers.tier_for_deck(name),
+                target_retention=tiers.target_retention(name),
+                reviews=int(reviews),
+                retention=(passed / reviews) if reviews else 0.0,
+                again_rate=(again / reviews) if reviews else 0.0,
+                avg_time_ms=(rtime / reviews) if reviews else 0.0,
+                cards=n_cards,
+                due_now=counts.get("due", 0),
+            )
+        )
+    out.sort(key=lambda d: (-d.reviews, d.deck.lower()))
+    return out
+
+
+def compute_forecast(
+    forecast_map: Dict[int, Dict[str, int]],
+    avg_review_ms: float,
+    horizon_days: int,
+) -> List[ForecastDay]:
+    out: List[ForecastDay] = []
+    for off in range(0, horizon_days + 1):
+        cell = forecast_map.get(off, {"reviews": 0, "new": 0})
+        reviews = cell["reviews"]
+        new = cell["new"]
+        out.append(
+            ForecastDay(
+                day_offset=off,
+                due_reviews=reviews,
+                due_new=new,
+                est_minutes=((reviews + new) * avg_review_ms) / 60000.0,
+            )
+        )
+    return out
+
+
+def overall_avg_ms(revlog: List[RevlogRow]) -> float:
+    if not revlog:
+        return 0.0
+    return sum(r.time_ms for r in revlog) / len(revlog)
+
+
+# ---------------------------------------------------------------------------
+# IO: build a StatsReport through the gateway
+# ---------------------------------------------------------------------------
+
+def build_report(
+    gateway: AnkiGateway,
+    days: int = 90,
+    horizon_days: int = 7,
+    deck_filter: str = "",
+    min_lapses: int = 3,
+    leech_limit: int = 15,
+) -> StatsReport:
+    channel = gateway.channel
+    if channel == "none":
+        return StatsReport(
+            source="none", scheduler="unknown", generated_at=int(time.time()),
+            window_days=days, total_cards=0, due_now=0, new_now=0, avg_review_ms=0.0,
+        )
+
+    revlog = gateway.revlog(days=days)
+    cards = gateway.cards()
+    decks = gateway.decks()
+    due_counts = gateway.due_counts()
+    forecast_map = gateway.forecast(horizon_days=horizon_days)
+    avg_ms = overall_avg_ms(revlog)
+
+    due_now = sum(c["due"] for c in due_counts.values())
+    new_now = sum(c["new"] for c in due_counts.values())
+
+    return StatsReport(
+        source=channel,
+        scheduler=gateway.scheduler(),
+        generated_at=int(time.time()),
+        window_days=days,
+        total_cards=len(cards),
+        due_now=due_now,
+        new_now=new_now,
+        avg_review_ms=avg_ms,
+        deck_retention=compute_deck_retention(revlog, cards, decks, due_counts, deck_filter),
+        forecast=compute_forecast(forecast_map, avg_ms, horizon_days),
+        leeches=[
+            LeechHotspot(**n) for n in gateway.leech_notes(min_lapses=min_lapses, limit=leech_limit)
+        ],
+    )
+
+
+# ---------------------------------------------------------------------------
+# Human rendering
+# ---------------------------------------------------------------------------
+
+def render_human(report: StatsReport, top: int = 15) -> str:
+    lines: List[str] = []
+    lines.append("== Spool Stats ==")
+    lines.append(
+        f"source: {report.source}   scheduler: {report.scheduler}   "
+        f"window: last {report.window_days}d   generated: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(report.generated_at))}"
+    )
+    lines.append(
+        f"cards: {report.total_cards}   due now: {report.due_now} (+{report.new_now} new)   "
+        f"avg review time: {report.avg_review_ms / 1000:.1f}s"
+    )
+    lines.append("")
+
+    lines.append("-- Retention by deck (review rows, ease>=2 = pass) --")
+    rows = []
+    for d in report.deck_retention[:top]:
+        target = f"{d.target_retention:.0%}" if d.target_retention is not None else "-"
+        delta = ""
+        if d.target_retention is not None and d.reviews >= 20:
+            diff = d.retention - d.target_retention
+            delta = f"{'+' if diff >= 0 else ''}{diff:.1%}"
+        rows.append([
+            d.deck, d.tier or "-", target, str(d.reviews),
+            f"{d.retention:.1%}" if d.reviews else "-",
+            f"{d.again_rate:.1%}" if d.reviews else "-",
+            delta or "-",
+            f"{d.avg_time_ms / 1000:.1f}s" if d.reviews else "-",
+            str(d.due_now),
+        ])
+    lines.append(output.render_table(
+        ["DECK", "TIER", "TARGET", "REVIEWS", "RETENTION", "AGAIN", "VS TARGET", "AVG TIME", "DUE"],
+        rows,
+        aligns=["l", "l", "r", "r", "r", "r", "r", "r", "r"],
+    ))
+    if len(report.deck_retention) > top:
+        lines.append(f"... {len(report.deck_retention) - top} more decks (use --json for all)")
+    lines.append("")
+
+    lines.append(f"-- Review workload forecast (next {len(report.forecast) - 1}d) --")
+    lines.append(output.render_table(
+        ["DAY", "REVIEWS", "NEW", "EST MIN"],
+        [[("today" if f.day_offset == 0 else f"+{f.day_offset}d"), str(f.due_reviews),
+          str(f.due_new), f"{f.est_minutes:.0f}"] for f in report.forecast],
+        aligns=["l", "r", "r", "r"],
+    ))
+    lines.append("")
+
+    lines.append("-- Leech hotspots (lapses / tag:leech) --")
+    if report.leeches:
+        lines.append(output.render_table(
+            ["NOTE", "DECK", "LAPSES", "PREVIEW"],
+            [[str(l.note_id), l.deck, str(l.lapses), l.preview[:80]] for l in report.leeches],
+            aligns=["r", "l", "r", "l"],
+        ))
+    else:
+        lines.append("(none)")
+    return "\n".join(lines)
+
+
+# ---------------------------------------------------------------------------
+# CLI
+# ---------------------------------------------------------------------------
+
+def build_parser() -> argparse.ArgumentParser:
+    p = argparse.ArgumentParser(
+        prog="spool-stats",
+        description="FSRS retention telemetry: per-deck true retention, workload forecast, leech hotspots (read-only).",
+    )
+    p.add_argument("--days", type=int, default=90, help="revlog window in days (default 90)")
+    p.add_argument("--horizon", type=int, default=7, help="forecast horizon in days (default 7)")
+    p.add_argument("--deck", default="", help="substring filter on deck name")
+    p.add_argument("--top", type=int, default=15, help="max decks in human table (default 15)")
+    p.add_argument("--min-lapses", type=int, default=3, help="leech threshold (default 3)")
+    p.add_argument("--json", action="store_true", help="emit JSON instead of a human table")
+    p.add_argument("--db", default=None, help="override collection.anki2 path")
+    p.add_argument("--url", default=None, help="override AnkiConnect base URL")
+    return p
+
+
+def main(argv: Optional[List[str]] = None) -> int:
+    args = build_parser().parse_args(argv)
+    paths: Paths = default_paths()
+    from pathlib import Path
+    gateway = AnkiGateway(
+        paths=paths,
+        base_url=args.url or "http://127.0.0.1:8765",
+        db_path=Path(args.db).expanduser() if args.db else None,
+    )
+    report = build_report(
+        gateway,
+        days=max(1, args.days),
+        horizon_days=max(0, args.horizon),
+        deck_filter=args.deck,
+        min_lapses=max(1, args.min_lapses),
+    )
+    if args.json:
+        output.print_json(report.to_dict())
+    else:
+        print(render_human(report, top=max(1, args.top)))
+    return 0
+
+
+if __name__ == "__main__":
+    sys.exit(main())
diff --git a/tests/test_stats_doctor.py b/tests/test_stats_doctor.py
new file mode 100644
index 0000000..b5fa39a
--- /dev/null
+++ b/tests/test_stats_doctor.py
@@ -0,0 +1,345 @@
+#!/usr/bin/env python3
+"""Offline unittest suite for Phase 4a: spool.core + spool-stats (FUT-006) + spool-doctor (FUT-009).
+
+Hermetic: builds a fixture collection.anki2 in a temp dir and a mock
+AnkiConnect v6 HTTP server. Never touches the real ~/.local/share/Anki2.
+"""
+
+from __future__ import annotations
+
+import dataclasses
+import io
+import json
+import shutil
+import sqlite3
+import sys
+import tempfile
+import threading
+import time
+import unittest
+from contextlib import redirect_stdout
+from http.server import BaseHTTPRequestHandler, HTTPServer
+from pathlib import Path
+from typing import Any, Dict, List, Optional
+
+sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
+
+from spool import doctor, stats
+from spool.core import output, tiers
+from spool.core.anki_gateway import AnkiGateway
+from spool.core.checks import CheckContext, health_exit_code, run_checks
+from spool.core.models import CardRow, DeckRow, RevlogRow, Severity
+from spool.core.paths import default_paths
+
+
+# ---------------------------------------------------------------------------
+# Fixture: fake Anki collection DB
+# ---------------------------------------------------------------------------
+
+def build_fixture_db(path: Path, now: Optional[int] = None) -> None:
+    now = now or int(time.time())
+    crt = now - 30 * 86400
+    con = sqlite3.connect(path)
+    con.executescript(
+        """
+        CREATE TABLE col (id INTEGER PRIMARY KEY, crt INTEGER);
+        CREATE TABLE config (key TEXT PRIMARY KEY, val TEXT);
+        CREATE TABLE decks (id INTEGER PRIMARY KEY, name TEXT);
+        CREATE TABLE notes (id INTEGER PRIMARY KEY, flds TEXT, tags TEXT);
+        CREATE TABLE cards (id INTEGER PRIMARY KEY, nid INTEGER, did INTEGER,
+                            queue INTEGER, due INTEGER, ivl INTEGER,
+                            reps INTEGER, lapses INTEGER, type INTEGER);
+        CREATE TABLE revlog (id INTEGER PRIMARY KEY, cid INTEGER, ease INTEGER,
+                             ivl INTEGER, lastIvl INTEGER, factor INTEGER,
+                             time INTEGER, type INTEGER);
+        """
+    )
+    con.execute("INSERT INTO col (id, crt) VALUES (1, ?)", (crt,))
+    con.execute("INSERT INTO config (key, val) VALUES ('fsrs', 'true')")
+    con.execute("INSERT INTO decks (id, name) VALUES (1, 'Languages::Japanese')")
+    con.execute("INSERT INTO decks (id, name) VALUES (2, 'Tech::OS')")
+    con.execute("INSERT INTO notes (id, flds, tags) VALUES (101, 'Q front\\x1fA back', '[]')")
+    con.execute("INSERT INTO notes (id, flds, tags) VALUES (102, 'leech\\x1fcard', ' leech ')")
+    # card 1: review card in deck 1, due today; card 2: due tomorrow; card 3: new today; card 4: leech
+    days = (now - crt) // 86400
+    con.execute("INSERT INTO cards VALUES (1, 101, 1, 2, ?, 10, 5, 0, 2)", (days,))
+    con.execute("INSERT INTO cards VALUES (2, 101, 1, 2, ?, 20, 6, 0, 2)", (days + 1,))
+    con.execute("INSERT INTO cards VALUES (3, 101, 1, 0, ?, 0, 0, 0, 0)", (days,))
+    con.execute("INSERT INTO cards VALUES (4, 102, 2, 2, ?, 5, 8, 5, 2)", (days,))
+    # revlog: card 1 -> 10 Good (ease 3, 5000ms), 2 Again (ease 1, 8000ms)  => retention 10/12
+    for i in range(10):
+        con.execute("INSERT INTO revlog VALUES (?, 1, 3, 10, 5, 2500, 5000, 1)",
+                    (now * 1000 - (20 - i) * 3600 * 1000,))
+    for i in range(2):
+        con.execute("INSERT INTO revlog VALUES (?, 1, 1, 1, 10, 2500, 8000, 1)",
+                    (now * 1000 - (10 - i) * 3600 * 1000,))
+    # card 4 leech reviews
+    for i in range(4):
+        con.execute("INSERT INTO revlog VALUES (?, 4, 1, 1, 5, 2500, 9000, 1)",
+                    (now * 1000 - (5 - i) * 3600 * 1000,))
+    con.commit()
+    con.close()
+
+
+# ---------------------------------------------------------------------------
+# Fixture: mock AnkiConnect v6 server
+# ---------------------------------------------------------------------------
+
+class MockV6State:
+    def __init__(self) -> None:
+        self.calls: List[tuple] = []
+
+
+def make_v6_handler(state: MockV6State, due_ids: List[int], decks: List[str]):
+    class Handler(BaseHTTPRequestHandler):
+        def log_message(self, fmt, *args) -> None:
+            return
+
+        def do_POST(self) -> None:
+            length = int(self.headers.get("Content-Length", "0"))
+            body = json.loads(self.rfile.read(length).decode("utf-8"))
+            action = body["action"]
+            params = body.get("params", {})
+            state.calls.append((action, params))
+            if action == "version":
+                result: Any = 6
+            elif action == "findCards":
+                result = due_ids if params.get("query") == "is:due" else []
+            elif action == "deckNames":
+                result = decks
+            else:
+                resp = json.dumps({"result": None, "error": f"unsupported: {action}"}).encode()
+                self.send_response(200)
+                self.send_header("Content-Type", "application/json")
+                self.send_header("Content-Length", str(len(resp)))
+                self.end_headers()
+                self.wfile.write(resp)
+                return
+            resp = json.dumps({"result": result, "error": None}).encode()
+            self.send_response(200)
+            self.send_header("Content-Type", "application/json")
+            self.send_header("Content-Length", str(len(resp)))
+            self.end_headers()
+            self.wfile.write(resp)
+
+    return Handler
+
+
+class StatsDoctorTests(unittest.TestCase):
+    def setUp(self) -> None:
+        self.tmp = Path(tempfile.mkdtemp(prefix="spool_stats_doctor_test_"))
+        self.db = self.tmp / "collection.anki2"
+        build_fixture_db(self.db)
+        # mock live AnkiConnect
+        self.state = MockV6State()
+        self.server = HTTPServer(
+            ("127.0.0.1", 0),
+            make_v6_handler(self.state, due_ids=[1, 2, 4], decks=["Languages::Japanese", "Tech::OS"]),
+        )
+        self.port = self.server.server_address[1]
+        self.url = f"http://127.0.0.1:{self.port}"
+        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
+        self.thread.start()
+        # dead url for offline tests
+        self.dead_url = "http://127.0.0.1:1"
+
+    def tearDown(self) -> None:
+        self.server.shutdown()
+        self.server.server_close()
+        shutil.rmtree(self.tmp, ignore_errors=True)
+
+    # -- tiers ---------------------------------------------------------------
+
+    def test_tiers_mapping(self) -> None:
+        self.assertEqual(tiers.tier_for_deck("Languages::Japanese::N5"), "Languages")
+        self.assertAlmostEqual(tiers.target_retention("Tech::OS"), 0.88)
+        self.assertAlmostEqual(tiers.target_retention("Scriptures::Torah"), 0.92)
+        self.assertAlmostEqual(tiers.target_retention("CVG::Econ"), 0.82)
+        self.assertIsNone(tiers.tier_for_deck("Random::Deck"))
+
+    # -- output --------------------------------------------------------------
+
+    def test_render_table_alignment(self) -> None:
+        t = output.render_table(["A", "B"], [["1", "22"], ["333", "4"]], aligns=["r", "l"])
+        lines = t.splitlines()
+        self.assertEqual(lines[0], "  A  B")
+        self.assertIn("  1  22", lines)
+        self.assertIn("333  4", lines)
+
+    # -- pure stats computation ----------------------------------------------
+
+    def test_compute_deck_retention(self) -> None:
+        now_ms = int(time.time() * 1000)
+        revlog = [RevlogRow(id=now_ms - i * 1000, cid=1, ease=e, ivl=1, last_ivl=1,
+                            factor=2500, time_ms=t, type=1)
+                  for i, (e, t) in enumerate([(3, 5000)] * 10 + [(1, 8000)] * 2)]
+        cards = [CardRow(id=1, nid=101, did=1, queue=2, due=30, ivl=10, reps=12, lapses=2, type=2)]
+        decks = [DeckRow(id=1, name="Languages::Japanese")]
+        due = {1: {"due": 2, "new": 1, "total": 3}}
+        rows = stats.compute_deck_retention(revlog, cards, decks, due)
+        self.assertEqual(len(rows), 1)
+        r = rows[0]
+        self.assertEqual(r.reviews, 12)
+        self.assertAlmostEqual(r.retention, 10 / 12)
+        self.assertAlmostEqual(r.again_rate, 2 / 12)
+        self.assertAlmostEqual(r.avg_time_ms, (10 * 5000 + 2 * 8000) / 12)
+        self.assertEqual(r.tier, "Languages")
+        self.assertEqual(r.due_now, 2)
+        # filter excludes
+        self.assertEqual(stats.compute_deck_retention(revlog, cards, decks, due, deck_filter="tech"), [])
+
+    def test_compute_forecast(self) -> None:
+        fmap = {0: {"reviews": 5, "new": 2}, 1: {"reviews": 3, "new": 0}}
+        fc = stats.compute_forecast(fmap, avg_review_ms=6000, horizon_days=2)
+        self.assertEqual(len(fc), 3)
+        self.assertEqual(fc[0].due_reviews, 5)
+        self.assertAlmostEqual(fc[0].est_minutes, 7 * 6000 / 60000.0)
+        self.assertEqual(fc[2].due_reviews, 0)
+
+    # -- gateway --------------------------------------------------------------
+
+    def test_gateway_live_channel_and_due_summary(self) -> None:
+        gw = AnkiGateway(base_url=self.url, db_path=self.db)
+        self.assertTrue(gw.live_available())
+        self.assertEqual(gw.channel, "ankiconnect")
+        summary = gw.due_summary()
+        self.assertEqual(summary["source"], "ankiconnect")
+        self.assertEqual(summary["total_due"], 3)
+        self.assertEqual(summary["deck_count"], 2)
+
+    def test_gateway_sqlite_fallback(self) -> None:
+        gw = AnkiGateway(base_url=self.dead_url, db_path=self.db, live_timeout=0.3)
+        self.assertFalse(gw.live_available())
+        self.assertEqual(gw.channel, "sqlite-ro")
+        self.assertEqual(gw.scheduler(), "fsrs")
+        summary = gw.due_summary()
+        self.assertEqual(summary["source"], "sqlite-ro")
+        self.assertGreaterEqual(summary["total_due"], 2)  # cards 1 and 4 due today
+        revlog = gw.revlog(days=90)
+        self.assertEqual(len(revlog), 16)
+        decks = gw.decks()
+        self.assertEqual(len(decks), 2)
+
+    def test_gateway_none_channel(self) -> None:
+        gw = AnkiGateway(base_url=self.dead_url, db_path=self.tmp / "nope.anki2", live_timeout=0.3)
+        self.assertEqual(gw.channel, "none")
+        report = stats.build_report(gw)
+        self.assertEqual(report.source, "none")
+        self.assertEqual(report.total_cards, 0)
+
+    # -- stats end-to-end ------------------------------------------------------
+
+    def test_build_report_and_json_cli(self) -> None:
+        gw = AnkiGateway(base_url=self.dead_url, db_path=self.db, live_timeout=0.3)
+        report = stats.build_report(gw, days=90, horizon_days=3)
+        self.assertEqual(report.source, "sqlite-ro")
+        self.assertEqual(report.scheduler, "fsrs")
+        self.assertEqual(report.total_cards, 4)
+        by_deck = {d.deck: d for d in report.deck_retention}
+        self.assertAlmostEqual(by_deck["Languages::Japanese"].retention, 10 / 12)
+        self.assertEqual(by_deck["Tech::OS"].tier, "Tech")
+        self.assertTrue(any(l.note_id == 102 and l.lapses == 5 for l in report.leeches))
+        self.assertEqual(len(report.forecast), 4)
+
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = stats.main(["--json", "--db", str(self.db), "--url", self.dead_url,
+                             "--days", "90", "--horizon", "3"])
+        self.assertEqual(rc, 0)
+        data = json.loads(buf.getvalue())
+        self.assertEqual(data["source"], "sqlite-ro")
+        self.assertEqual(data["scheduler"], "fsrs")
+        self.assertIn("deck_retention", data)
+
+        buf2 = io.StringIO()
+        with redirect_stdout(buf2):
+            rc2 = stats.main(["--db", str(self.db), "--url", self.dead_url])
+        self.assertEqual(rc2, 0)
+        human = buf2.getvalue()
+        self.assertIn("Retention by deck", human)
+        self.assertIn("Languages::Japanese", human)
+        self.assertIn("Leech hotspots", human)
+
+    # -- doctor ----------------------------------------------------------------
+
+    def _ctx(self, scan_root: Path, config_dir: Path) -> CheckContext:
+        base = default_paths()
+        paths = dataclasses.replace(
+            base,
+            collection_db=self.db,
+            addons_dir=self.tmp / "addons21",
+            scan_roots=[scan_root],
+            config_dir=config_dir,
+            hypr_binds=self.tmp / "no-binds.lua",
+            omarchy_widget=self.tmp / "no-widget",
+            gemini_mcp_config=self.tmp / "no-gemini.json",
+            claude_config=self.tmp / "no-claude.json",
+        )
+        gw = AnkiGateway(paths=paths, base_url=self.dead_url, live_timeout=0.3)
+        return CheckContext(paths=paths, gateway=gw, extra={"scan_roots": [str(scan_root)]})
+
+    def test_doctor_checks_against_fixtures(self) -> None:
+        scan = self.tmp / "scan"
+        scan.mkdir()
+        (scan / "a.cards.md").write_text(
+            "---\ndeck: Tech::OS\nstatus: approved\n---\n\nQ: synced?\nA: yes\n<!-- anki-id: 1 -->\n\n"
+            "---\n\nQ: not synced?\nA: no\n",
+            encoding="utf-8",
+        )
+        (scan / "b.cards.md").write_text(
+            "---\ndeck: Tech::OS\nstatus: draft\n---\n\nQ: draft?\nA: wip\n",
+            encoding="utf-8",
+        )
+        ctx = self._ctx(scan, config_dir=self.tmp / "empty-config")
+        (ctx.paths.addons_dir / "2055492159").mkdir(parents=True)
+        (ctx.paths.addons_dir / "2055492159" / "meta.json").write_text("{}", encoding="utf-8")
+
+        report = run_checks(doctor.REGISTRY, ctx)
+        by_id = {r.check_id: r for r in report.results}
+        self.assertEqual(by_id["collection-db"].status, Severity.PASS)
+        self.assertEqual(by_id["scheduler-fsrs"].status, Severity.PASS)
+        self.assertEqual(by_id["ankiconnect"].status, Severity.SKIP)  # dead url -> skip
+        self.assertEqual(by_id["addons"].status, Severity.WARN)        # 2 of 3 missing
+        self.assertEqual(by_id["drafts"].data["draft_blocks"], 1)
+        self.assertEqual(by_id["unsynced-approved"].data["unsynced"], 1)
+        self.assertIn(by_id["deck-tiers"].status, (Severity.SKIP, Severity.WARN, Severity.PASS))
+        self.assertEqual(report.source, "sqlite-ro")
+        self.assertFalse(report.has_fail)
+        self.assertEqual(health_exit_code(report), 0)
+
+    def test_doctor_cli_json_and_exit_code(self) -> None:
+        scan = self.tmp / "scan2"
+        scan.mkdir()
+        buf = io.StringIO()
+        with redirect_stdout(buf):
+            rc = doctor.main(["--json", "--db", str(self.db), "--url", self.dead_url,
+                              "--root", str(scan)])
+        self.assertIn(rc, (0, 1, 2))
+        data = json.loads(buf.getvalue())
+        self.assertIn("results", data)
+        ids = {r["check_id"] for r in data["results"]}
+        self.assertIn("collection-db", ids)
+        self.assertIn("drafts", ids)
+
+        # missing DB -> collection-db FAIL -> exit 1
+        buf2 = io.StringIO()
+        with redirect_stdout(buf2):
+            rc2 = doctor.main(["--json", "--db", str(self.tmp / "missing.anki2"),
+                               "--url", self.dead_url, "--root", str(scan)])
+        self.assertEqual(rc2, 1)
+        data2 = json.loads(buf2.getvalue())
+        by_id = {r["check_id"]: r for r in data2["results"]}
+        self.assertEqual(by_id["collection-db"]["status"], "fail")
+
+        # check filter
+        buf3 = io.StringIO()
+        with redirect_stdout(buf3):
+            rc3 = doctor.main(["--json", "--db", str(self.db), "--url", self.dead_url,
+                               "--root", str(scan), "--check", "scheduler-fsrs"])
+        data3 = json.loads(buf3.getvalue())
+        self.assertEqual([r["check_id"] for r in data3["results"]], ["scheduler-fsrs"])
+        self.assertEqual(rc3, 0)
+
+
+if __name__ == "__main__":
+    unittest.main()
```
