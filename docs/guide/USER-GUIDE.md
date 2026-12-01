# Spool User Guide — Daily Workflow & How It Works

> *Everything you need to run spool day-to-day: the draft → triage → sync → review loop, all 25 commands, the machine interfaces (bar widget, MCP), and an explanation of the machinery underneath.*

Companion docs: [Two-Way Sync Guide](TWO-WAY-SYNC-GUIDE.md) · [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md) · [Study Profiles Guide](STUDY-PROFILES-GUIDE.md) · [Summrize Guide](SUMMRIZE-GUIDE.md) · [Core Architecture](../specs/phase4-core-architecture.md) (`[D-04]`) · [Learning Constitution](../specs/LEARNING-CONSTITUTION.md)

---

## 1. Install & verify

Spool is a Python package in `~/projects/spool/` (`src/spool/`, stdlib-only — no
dependencies to install). Commands are symlinked into `~/.local/bin/`:

```bash
cd ~/projects/spool
./scripts/install-bin.sh        # creates anki-* and spool-* symlinks (idempotent)
spool-doctor                    # one-shot health check of the whole stack
```

Every tool exists as **`spool-<name>`** (primary) and **`anki-<name>`** (compatibility alias for existing bindings). Most tools work **even when the Anki GUI is closed** — they fall back to read-only SQLite (`collection.anki2`, `?mode=ro&immutable=1`); only writes (`anki-sync-md`, `anki-profile apply/assign`, `spool-deck-merge --apply`) need Anki open.

## 2. The daily loop

```text
read/understand (vault, PDF, loom weave)
        │
        ▼
  anki-capture / anki-loom-batch      draft .cards.md (status: draft)  ← zero-API Loom Shuttle
        │
        ▼
  anki-triage (fzf + bat)             review, prune, approve            ← HUMAN GATE (constitution)
        │
        ▼
  anki-sync-md                        push approved → AnkiConnect
        │                             (stamps anki-id / anki-hash / anki-mod)
        ▼
  Anki + AnkiDroid + Yomitan          FSRS reviews happen anywhere
        │
        ▼
  anki-pull --apply                   mobile edits flow BACK into .cards.md
        │
        ▼
  anki-stats / anki-doctor            verify retention & stack health
```

Quick start in one command: **`anki-hub`** — a single fzf palette listing all 31 actions (drafting, triage, sync, pull, stats, doctor, profiles, scraping).

Every tool also answers to the loom-style umbrella CLI: **`spool <command> [args...]`**
(e.g. `spool triage`, `spool sync-md --dry-run`, `spool dashboard`, `spool tui --print`) —
same tools, same flags, same exit codes as the `spool-*`/`anki-*` binaries; bare `spool`
lists all commands.

### Step by step

| Step | Command | What happens |
| :--- | :--- | :--- |
| 1. Capture | `anki-capture --pick` / `--ocr` / `--edit` | Pick a vault note (or OCR screen region / stdin / clipboard) → Loom Shuttle drafts a sidecar `*.cards.md` with `status: draft` |
| 1b. Batch | `anki-loom-batch <topic-dir>` | Whole `loom weave` topic (syllabus + chapters) → one `<topic>.cards.md` |
| 2. Triage | `anki-triage` | `fzf` + `bat` TUI: `Enter`/`Ctrl-A` approve, `Ctrl-Y` approve ALL, `Ctrl-E` edit, `Ctrl-D` delete, `Ctrl-S` sync |
| 3. Sync | `anki-sync-md` | Push approved cards; hash-skip unchanged; Obsidian backlinks; Kokoro TTS audio; `--dry-run` to preview |
| 4. Pull | `anki-pull --apply --on-conflict skip` | Bring mobile/Anki edits back into `.cards.md`; `--new` imports AnkiDroid/Yomitan captures as drafts (see [Two-Way Sync Guide](TWO-WAY-SYNC-GUIDE.md)) |
| 5. Review | `anki-review` | Terminal TUI: Enter reveals the back, 1–4 grades via AnkiConnect (FUT-011); `--list --json` to just see due cards |
| 5b. Check | `anki-stats` | Per-deck true retention vs tier target, 7-day workload forecast, leech hotspots (see [Stats & Doctor Guide](STATS-DOCTOR-GUIDE.md)) |
| 6. Repair | `anki-leech-doctor --vault-context` / `anki-leech-sweep --deck … --doctor` | Diagnoses leeches (design bug, not learner bug) with your vault notes as context, and drafts replacements |

Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift), `anki-deck-merge` (tier consolidation plan), `anki-bridge` (cross-domain synthesis cards), `anki-shadow` (speaking drills).

## 3. Command reference (all 25 + umbrella)

| Command | One-liner | Writes? |
| :--- | :--- | :--- |
| `spool` | umbrella CLI — `spool <command> [args...]` runs any row below (loom-style); bare `spool` lists commands | via subcommands |
| `spool-hub` | fzf palette of everything | via subcommands |
| `spool-capture` | clipboard/stdin/OCR/vault-note → draft `.cards.md` | md (drafts) |
| `spool-loom-batch` | loom topic dir → deduplicated `.cards.md` | md (drafts) |
| `spool-triage` | fzf approval TUI for drafts | md (status changes) |
| `spool-sync-md` | push approved `.cards.md` → Anki (bidirectional metadata) | Anki + md metadata |
| `spool-pull` | pull Anki-side edits → `.cards.md`; classify; conflicts | md (only with `--apply`) |
| `spool-stats` | retention telemetry, forecast, leech hotspots | read-only |
| `spool-doctor` | 11-check stack health report | read-only |
| `spool-profile` | declarative study profiles (plan/apply/assign/prune) | Anki presets (--apply) |
| `spool-deck-merge` | consolidate decks onto 4 FSRS tier presets | Anki (--apply) |
| `spool-leech-doctor` | diagnose + redraft leeches (`--vault-context` injects your vault notes into the diagnosis prompt, FUT-005) | md (drafts) |
| `spool-lint` | card quality linter — 8 LEARNING-CONSTITUTION rules (L1–L8) over `.cards.md`; `--json`, exit 1 on errors (FUT-008) | read-only |
| `spool-nudge` | compact `due + leeches + retention_alerts` JSON consumed by the Omarchy bar widget (FUT-010) | read-only |
| `spool-leech-sweep` | deck-filtered leech hotspot report; `--doctor` redrafts; `--suspend-new --apply` suspends unseen cards (FUT-003) | Anki only with `--apply` |
| `spool-review` | terminal review TUI for due cards — grades via AnkiConnect `answerCards`; `--list --json` read-only (FUT-011) | Anki (grading only) |
| `spool-yomitan` | AnkiConnect shim on `127.0.0.1:8766`: point Yomitan here; `addNote` becomes md drafts (FUT-013) | md (drafts) |
| `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
| `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
| `spool-due` | due count on `spool.core` (`--json`); canonical successor of legacy `anki-due` (widget now prefers `spool-nudge`) | read-only |
| `spool-dashboard` | web dashboard at `http://127.0.0.1:8090` — see [§4.5](#45-dashboards--web-spool-dashboard--terminal-spool-tui): 7 tabs, `/api/data` auto-refresh every 10 s, static UI from `src/spool/web/` | read-only |
| `spool-tui` | same payload as a curses TUI (1–7 views, `Tab`, `r`, `q`; loom-style boxed panels, unicode bars/sparklines, 256-color amber theme; `--print --screen` headless) — [§4.5](#45-dashboards--web-spool-dashboard--terminal-spool-tui) | read-only |
| `spool-bridge` | cross-domain synthesis cards | md (drafts) |
| `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
| `spool-summrize` | scrape Summrize.com books → cards | md / `.apkg` |
| `spool-mcp` | `anki-memory` MCP server for coding agents | drafts (inbox) |

Machine-readable: every Phase 4 tool speaks `--json`. The Omarchy bar widget consumes `spool-nudge --json` (falls back to `anki-due --json`); agents consume `spool-stats --json` / `spool-doctor --json` / `spool-pull --json`.

### Agent-facing: the `anki-memory` MCP server (FUT-014)

Registered in `~/.gemini/config/mcp_config.json` and `~/.claude.json`. 12 tools:

| Tool | Kind | Notes |
| :--- | :--- | :--- |
| `anki_due_summary`, `anki_weakest_concepts`, `anki_search_notes` | read | original telemetry |
| `anki_stats_summary`, `anki_doctor_report`, `anki_leech_report` | read | Phase 4 telemetry (same as `spool-stats/doctor --json`) |
| `anki_draft_card`, `anki_capture_text` | **draft-only writes** | append `status: draft` to the inbox; never touch Anki |
| `anki_list_drafts`, `anki_approve_draft`, `anki_approve_all_drafts`, `anki_delete_draft` | gated writes on md | approval is the explicit human-gate action (`anki_approve_all_drafts` additionally requires `confirm: true` and refuses truncated lists — D-13/D-14); Anki sync still happens only via `spool-sync-md` |

## 4. How it works

### 4.1 Layered architecture

```text
CLI layer      spool-stats, spool-doctor, spool-pull, ...  (argparse, --json always)
                 │
feature layer  pure computations: retention math, merge plans, HTML⇄MD inverse
                 │
core layer     src/spool/core/  — THE only place that touches Anki or paths
                 ├ anki_connect.py  HTTP: v6 legacy + /api/v1 JSON-RPC (async ops)
                 ├ sqlite_ro.py     SQL: read-only collection.anki2 (unicase fallback)
                 ├ anki_gateway.py  AnkiGateway: live-first, SQLite-RO fallback
                 ├ paths.py         every filesystem location (env-overridable)
                 ├ tiers.py         Languages 90 / Tech 88 / Scriptures 92 / CVG 82
                 ├ checks.py        health-check framework
                 └ output.py        tables + JSON
```

Rules: feature code never touches HTTP/SQL/paths directly; pure logic is tested hermetically (fixture DBs + mock AnkiConnect servers — see `tests/`); read paths are strictly read-only; every fallback is explicit (`source: ankiconnect | sqlite-ro | none`). Details: [phase4-core-architecture.md](../specs/phase4-core-architecture.md).

### 4.2 The `.cards.md` contract

Frontmatter (file-level defaults): `deck`, `tags`, `status` (`draft|approved|suspend`), `model`, `audio`, `source`. Blocks separated by `---`:

```markdown
---
deck: Tech::OS
status: approved
---

<!-- anki-id: 1759123456789 -->
<!-- anki-hash: 3f2a1b9c8d -->
<!-- anki-mod: 1764400000 -->
Q: What does copy-on-write do on fork?
A: Pages are shared lazily and duplicated on first write.
```

Directives: `anki-id` (note id), `anki-hash` (hash of rendered fields — skip signal), `anki-mod` (note mod time — pull signal), `status: delete` (tombstone). Models: `Basic` (`Q:`/`A:`), `Cloze` (`{{c1::…}}`, `Extra:`), or any custom model via `FieldName:` headers. Full spec: [README §6](../../README.md#6-markdown-first-source-of-truth-cardsmd-spec).

### 4.3 Sync state machine (`[D-05]`)

```text
                stored anki-hash == hash(md now)?
                        md side: UNCHANGED ─┬─ CHANGED
note.mod <= stored anki-mod?               │
  Anki side: UNCHANGED │ CHANGED           │
           ▼            ▼                  ▼
        in_sync    anki_changed ──pull──▶ rewritten, re-stamped
                        │                  (next sync-md skips it)
                     both changed = conflict
                        ▼
        --on-conflict skip|pull|push  or  --interactive fzf
```

### 4.4 Fallback chain

Every read goes: AnkiConnect live (1s timeout) → SQLite-RO → `source: none`. The Omarchy bar widget, `spool-stats`, `spool-doctor`, and `spool-pull` all behave identically with Anki closed.

### 4.5 Dashboards — web (`spool-dashboard`) & terminal (`spool-tui`)

Both render **one shared payload** (`src/spool/dash_data.py::collect_dashboard` → `GET /api/data`), so they can never disagree. Both are strictly **read-only**.

```bash
spool-dashboard                          # http://127.0.0.1:8090   (alias: anki-dashboard)
spool-dashboard --port 8091 --days 60    # different port / revlog window
spool-dashboard --once                   # serve a single request, then exit (smoke test)
spool-tui                                # curses dashboard        (alias: anki-tui)
spool-tui --no-wait                      # first frame from cache, no blocking (FUT-021)
spool-tui --print --screen leeches       # headless frame, for scripts/logs
```

**Web UI** — loom-family shell (FUT-018), read-only: a left **icon rail** with the seven views and live badges (drafts, leeches, doctor FAIL, lint errors), a **top bar** with the spool mark, a source pill (`● ankiconnect` green / `● sqlite-ro` amber when Anki is closed), a 7/30/90-day window (drives `?days=`), refresh (`r`) and a theme toggle (auto → dark → light, persisted). Views: **Overview** (KPI row, tier ladder with target ticks, deck-map wafer, workload sparkline, top decks, doctor), **Decks** (tier filter segmented control, retention bars with target ticks, `⚠` below / `✓` on target), **Forecast**, **Leeches** (Law-5 repair note), **Drafts** (human-gate note), **Doctor** (all / issues-only filter), **Lint**. Views are deep-linkable (`/#decks`, `/#doctor`) and keyboard-switchable (`1`–`7`). First paint is a **view-shaped skeleton** (KPI blocks, ladder rows, dashed deck-map dots, table rows) rather than an empty page, and the source pill / freshness chip read `connecting…` until the first payload lands. The server caches each payload section on its own TTL (`SectionStore`) and answers the page's `?fast=1` request from that cache, so a slow source never blocks the page: sections still being computed are named in a `◐ collecting …` chip in the page head and appear on the next 2 s poll (10 s once nothing is pending). Every `/api/data` response carries `Server-Timing` per section, `X-Cache: hit|miss|cold`, and an `ETag` that revalidates to `304` when nothing changed. Budgets and the harness: `src/spool/perf_budget.py`, `scripts/perf-dashboard.py`. The page then polls `/api/data` every 10 s with an `updated Ns ago` chip; a manual refresh (`r`) or a day-window change keeps the last numbers on screen and dims them while the request is in flight (`updating…` chip). Each section degrades independently with an error chip, plus a `degraded` banner when any section fails. Routes: `/` (static UI from `src/spool/web/`), `/api/data`, `/api/health`, `/favicon.ico`. Serving is path-traversal-guarded; if `web/` is missing the server falls back to a tiny inline page that still serves the JSON API.

**TUI** — keys `1`–`7` switch views, `Tab` cycles, `r` refresh, `j`/`k` or ↑/↓ scroll, `q` quit; `--print [--screen VIEW]` renders one frame without a TTY (used by tests and scripts). Views mirror the web tabs, rendered loom-style (FUT-017): unicode boxed panels with accent titles, view-tab top bar, `█░` retention bars with ✓/⚠ tier markers, `▁▂▃▄▅▆▇` forecast sparklines, `✓/⚠/✗` status glyphs on doctor/lint rows, and a 256-color amber theme that degrades gracefully to 16-color or monochrome (ANSI color is applied by the curses shell only — `--print` output stays plain text).

**Constitution pointers in the UI** (pinned by tests): drafts render as *“approve via spool-triage · sync via spool-sync-md”* (human approval gate, LEARNING-CONSTITUTION §1), and the leeches views carry the Law 5 framing — *leech = card-design/comprehension bug, not learner failure — diagnose & repair via `spool-leech-doctor`*.

**API** — `GET /api/data?days=30` returns one JSON document: `{generated_at, source, scheduler, tiers, nudge{due, running, leeches[], retention_alerts[], window_days}, stats{total_cards, due_now, new_now, deck_retention[], deck_retention_total, forecast[]}, doctor{counts, results[]}, lint{counts, files, cards, top[]}, drafts{files, drafts, approved, unsynced_approved, top[]}}`. Retention values are ratios 0–1; `deck_retention` is truncated (`deck_retention_total` is the real count). Never raises — a failing section arrives with an `error` key.

**Branding / custom assets** — replace files in `src/spool/web/assets/brand/` (contract: exact file names `logo|favicon|icon`-`{dark,light}.svg` + `glyphs.svg` with pinned symbol ids — enforced by `tests/test_dashboard.py`; rules + palette in `brand-notes.md` there). The design brief is `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md`; future icon packs are specced in `docs/specs/brand-assets-roadmap.md`; pack a fresh designer bundle with `./scripts/design-bundle.sh` → `bundles/design-bundle-*.tar.gz`.

**Troubleshooting** — port busy → `--port`; Anki closed → page/TUI still load, sections show error chips and `source: sqlite-ro`/`none`; TUI over SSH without a TTY → use `--print`.

## 5. Troubleshooting

| Symptom | First move |
| :--- | :--- |
| Something feels broken | `spool-doctor` — check the FAIL/WARN rows |
| Retention off-target | `spool-stats` (VS TARGET column) → `anki-leech-doctor` on the hotspots |
| Anki says a card is missing | `spool-pull` → `missing_in_anki` rows; resync with `anki-sync-md --recreate-missing` |
| Mobile edits not in Markdown | `anki-pull --new --apply` (drafts into inbox) then triage |
| Too many decks on wrong preset | `anki-deck-merge` plan → `--apply` with Anki open |
| New tools not on PATH | `./scripts/install-bin.sh` |

## 6. Testing

```bash
python3 -m unittest discover -s tests -v    # 207 tests, hermetic (mock servers + fixture DBs)
```
