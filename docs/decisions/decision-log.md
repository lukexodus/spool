# Decision Log

**Append-only.** Never edit or delete a past entry — if a decision changes, add a new entry that supersedes it and say so explicitly ("supersedes entry [D-xx]").

This file exists so that across API-credit-limited handoffs between APC AI instances and zero-memory local agent sessions, a settled question is **never re-litigated from scratch** because nobody could find the earlier reasoning. When in doubt about whether something belongs here: if re-deriving it would cost more than one paragraph of reasoning, it belongs here.

**Format for each entry:**
- **[D-xx]** Decision title
- **Date / Session:** When it was locked
- **Decision:** What was locked or selected
- **Reasoning:** Why this choice was made over alternatives
- **Affects:** Components, interfaces, or tasks impacted

**Reserved Decision IDs:** Decision IDs are reserved per task by the APC AI in the task prompt, not invented on the fly by local agents. This prevents ID collisions during concurrent worktree tasks.

---

**[D-01]** Architecture baseline and repository governance locked.  
- **Date / Session:** Inception  
- **Decision:** Adopted APC (Analyzer, Planner, Controller) + Local Agent orchestration model with strict repository-as-source-of-truth governance.  
- **Reasoning:** Decouples high-level strategic reasoning and cross-session memory from filesystem-level implementation and execution, preventing hallucinated drifts and lost context across credit resets.  
- **Affects:** All documents, tasks, and development workflows.

**[D-02]** [Template Entry — Reserved for Core Architectural Decision]  
- **Date / Session:** [Date]  
- **Decision:** [e.g., Selected Framework / Database / Representation]  
- **Reasoning:** [Why this was selected over alternatives]  
- **Affects:** [Components impacted]

---

**[D-03]** Rename `anki-forge` -> `spool` (Cousin of `loom` for Spaced Retrieval & Consolidation)
- **Date / Session:** 2026-11-29
- **Decision:** Rename the package (`anki_forge` -> `spool`), distribution (`spool`), git remote (`lukexodus/spool.git`), and primary CLI prefix (`spool-*`) while preserving backward-compatible `anki-*` script entrypoints in `pyproject.toml`. Keep `spool` decoupled from the `loom` monorepo, communicating strictly via `.cards.md` (`status: draft` -> `status: approved`), `loom shuttle` (`CONTRACT v1.1`), and shared `docs/specs/LEARNING-CONSTITUTION.md` (`[P1–P24]`).
- **Reasoning:** Preserves runtime/dependency isolation (lean desktop/AnkiConnect/audio workbench vs. `loom`'s Playwright browser fleet), enforces the Understand-Before-Memorize airlock structurally, and aligns naming with the `loom` textile-craft family (`loom` builds understanding; `spool` winds and unwinds memories cleanly without interference).
- **Affects:** `pyproject.toml`, `src/spool/`, `tests/`, `scripts/apc-bundle.sh`, `AGENTS.md`, `README.md`, `docs/`

---

**[D-04]** Introduce `src/spool/core/` as the shared foundation layer for all Phase 4+ features.
- **Date / Session:** 2026-11-29 (task FUT-006)
- **Decision:** New `spool.core` subpackage owns all Anki access and shared concerns: `paths.py` (single source of filesystem locations with env overrides), `anki_connect.py` (only HTTP clients: v6 legacy + `/api/v1` JSON-RPC 2.0 with `operations.get` polling), `sqlite_ro.py` (only read-only SQL against `collection.anki2`, with a Python `unicase` collation fallback), `anki_gateway.py` (`AnkiGateway` facade: live AnkiConnect first, SQLite-RO fallback — the `anki-due`/`anki-mcp` semantics, defined once), `models.py` (shared dataclasses, all with `to_dict()`), `tiers.py` (deck-prefix -> target retention map for the 4 FSRS tiers), `checks.py` (health-check framework for `spool-doctor`), `output.py` (table/JSON rendering). Invariants (full spec in `docs/specs/phase4-core-architecture.md`): new feature code never touches HTTP/SQL/paths directly; pure computation is separated from IO for hermetic tests; every new CLI emits `--json`; read paths are read-only (`?mode=ro&immutable=1`); existing Phase 0–3 modules are NOT migrated in the same change (zero regression risk) — they migrate one module per future task, verified by the full unittest suite.
- **Reasoning:** Phase 0–3 duplicated AnkiConnect v6, `/api/v1`, and SQLite-RO fallback logic across `sync_md.py`, `profile_adapter.py`, `mcp_server.py`, and the external `anki-due` script (4 copies of the same three concerns). FUT-001…FUT-015 would each have copied a fifth variant. Centralizing makes future features (review TUI, `spool-pull`, conflict UI, MCP write tools, loom hooks, deck merge) small, uniform, and regression-safe, while leaving live entrypoints untouched.
- **Affects:** `src/spool/core/*`, `src/spool/stats.py` (FUT-006), `src/spool/doctor.py` (FUT-009), `pyproject.toml` entrypoints (`spool-stats`/`spool-doctor` + `anki-*` aliases), `src/spool/hub.py`, `scripts/apc-bundle.sh`, `tests/test_stats_doctor.py`, `docs/specs/phase4-core-architecture.md`, `docs/tasks/status.md`.
- **Note for APC:** ID D-04 was not reserved by an APC prompt; if the APC reserved D-04 for another task, renumber this entry at merge time.

---

**[D-05]** Two-way sync model: `anki-hash` + `anki-mod` dual-signal classification; pulled Anki-only notes are always `status: draft`.
- **Date / Session:** 2026-11-29 (task FUT-007)
- **Decision:** (1) `sync_md` now stamps each synced card block with `<!-- anki-mod: <note.mod> -->` alongside the existing `<!-- anki-hash -->` (hash of the Markdown-rendered fields). `spool-pull` classifies every synced card as `in_sync` / `anki_changed` (note.mod newer than stored anki-mod) / `md_changed` (stored hash ≠ current md hash) / `conflict` (both) / `missing_in_anki`, and only pulls when the Markdown side is provably unchanged since last sync — conflicts go through `--on-conflict skip|pull|push` or an `--interactive` fzf picker (FUT-015). (2) Notes that exist only in Anki (AnkiDroid/Yomitan captures, `--new`) are appended to the inbox as `status: draft` blocks with their `anki-id` — the LEARNING-CONSTITUTION human approval gate is never bypassed by pull. (3) Pull rewrites `.cards.md` atomically (`atomic_write_text`) and re-stamps `anki-hash`/`anki-mod` so the next `anki-sync-md` run skips the pulled cards. (4) `spool-deck-merge` picks target presets per deck preferring the managed `AF:` preset whose FSRS bucket slug matches the deck's sub-domain (per-language FSRS isolation), and only prunes *legacy* (non-`AF:`) presets, never Default (`id 1`); `--apply` requires live AnkiConnect.
- **Reasoning:** A single hash cannot distinguish "Anki changed" from "Markdown changed" — the note.mod timestamp provides the missing second signal, making pull safe and idempotent. Keeping pulled new notes as drafts preserves the Understand-Before-Memorize airlock. Bucket-aware preset selection avoids collapsing per-language FSRS parameter pools into one preset.
- **Affects:** `src/spool/sync_md.py` (anki-mod directive), `src/spool/pull.py` (FUT-007/015), `src/spool/deck_merge.py` (FUT-012), `src/spool/core/sqlite_ro.py` + `anki_gateway.py` (notes_full/models), `pyproject.toml`, `src/spool/hub.py`, `tests/test_pull_deck_merge.py`, `docs/tasks/status.md`.
- **Note for APC:** ID D-05 was not reserved by an APC prompt; renumber at merge time if the APC reserved it.

---

**[D-06]** Phase 4c drafting-friction tools: MCP write tools stay behind the draft gate; linter is advisory (warn/error, exit-coded) and never blocks sync.
- **Date / Session:** 2026-11-29 (task FUT-014)
- **Decision:** (1) `anki-mcp` gains 8 tools (FUT-014): `anki_list_drafts`, `anki_approve_draft`, `anki_approve_all_drafts`, `anki_delete_draft`, `anki_capture_text`, `anki_leech_report`, `anki_stats_summary`, `anki_doctor_report`. All card-creating tools write only `status: draft` blocks to the Markdown inbox — the LEARNING-CONSTITUTION human approval gate is structural: approval is a separate explicit MCP action (or `anki-triage`), and Anki is only touched by `anki-sync-md`. (2) `anki-leech-doctor --vault-context` (FUT-005) ripgreps `~/Documents/Knowledge/Vaults` for each leech's distinctive terms and injects matching snippets into the Loom Shuttle prompt as upstream-comprehension context (Law 5). (3) `spool-lint` (FUT-008) implements 8 constitution-grounded rules (L1 bloated answer [error only > 1000 chars / > 20 lines after calibration against the real 3,582-card corpus], L2 multi-fact, L3 vague cue, L4 missing anchor, L5 trivial cloze, L6 duplicate front, L7 polyglot modality, L8 verbatim quote); it is **advisory** — exit 1 on errors for CI, but `anki-sync-md`/`anki-triage` behavior is unchanged; it surfaces as the `card-quality` check in `spool-doctor`.
- **Reasoning:** Drafting friction was a named pain point; giving agents gated write access (draft-only) plus telemetry (stats/doctor/leech) removes manual steps without weakening the approval airlock. Linter-as-advisory avoids blocking existing workflows on legacy content (2,291 long-answer warns exist in the current corpus) while still flagging hard errors (694).
- **Affects:** `src/spool/mcp_server.py`, `src/spool/leech_doctor.py`, `src/spool/lint.py` (new), `src/spool/doctor.py` (card-quality check), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4c.py`, `docs/tasks/status.md`.
- **Note for APC:** ID D-06 was not APC-reserved; renumber at merge if needed.

---

**[D-07]** Phase 4d: bar widget consumes `spool-nudge --json`; leech sweep is report-first with explicit `--apply`.
- **Date / Session:** 2026-11-29 (task FUT-003)
- **Decision:** (1) FUT-010: new `spool-nudge` CLI emits compact widget JSON `{due, running, source, leeches[], retention_alerts[]}` (due via live/SQLite, leeches = lapses≥3 hotspots, retention alerts = decks with ≥50 reviews in the window running >5pts below their `core/tiers.py` target). The Omarchy `local.anki` widget now polls `spool-nudge --json` via a `sh -c` fallback chain (`spool-nudge` → `anki-due --json`) and renders a `⚠n` badge next to the due count when leeches/alerts exist. The widget source is version-controlled in-repo at `omarchy/local.anki/BarWidget.qml` (mirroring `hypr/anki-binds.lua`) and deployed to `~/.config/omarchy/plugins/local.anki/`. (2) FUT-003: `spool-leech-sweep` is report-first — default prints deck-filtered hotspots + unseen-new count; `--doctor` runs the leech-doctor redraft pipeline (optional `--vault-context`); `--suspend-new` only reports unless `--apply` is passed and Anki is live (suspension is reversible via Anki browse).
- **Reasoning:** The bar is a read-only surface, so it must never block or crash when Anki is closed — hence the fallback chain and `source` field. Suspension of ~4,400 unseen cards is a reversible but user-visible Anki mutation, so it stays behind an explicit `--apply` + live-Anki requirement.
- **Affects:** `src/spool/nudge.py`, `src/spool/leech_sweep.py` (new), `omarchy/local.anki/BarWidget.qml` (new repo copy) + live `~/.config/omarchy/plugins/local.anki/BarWidget.qml`, `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4d.py`, `docs/tasks/status.md`.
- **Note for APC:** ID D-07 was not APC-reserved; renumber at merge if needed. NOTE: this task modified a file OUTSIDE the repo (`~/.config/omarchy/plugins/local.anki/BarWidget.qml`) — the only out-of-repo change in the stack; flagged per AGENTS.md worktree rules.

---

**[D-08]** Phase 4e desktop capture/review: review TUI grades only via AnkiConnect `guiAnswerCard`; Yomitan shim drafts to Markdown instead of Anki; loom hook is filesystem-triggered.
- **Date / Session:** 2026-11-29 (task FUT-011)
- **Decision:** (1) FUT-011 `spool-review`: due-card list comes from live `findCards is:due` with SQLite-RO fallback; grading goes **only** through AnkiConnect `guiAnswerCard` (verified supported on the live addon) — with Anki closed it degrades to `--list` read-only mode, never fake-grades. (2) FUT-013 `spool-yomitan`: a local shim on `127.0.0.1:8766` — Yomitan's AnkiConnect URL should point here; `addNote`/`multi` payloads are converted (via `pull.fields_to_body`) into `status: draft` blocks in the Markdown inbox with `<!-- source: yomitan -->` and **no anki-id** (approval + sync-md create the real note later); all other actions get benign canned replies so Yomitan UI keeps working. (3) FUT-001 `spool-loom-hook`: filesystem-triggered (one-shot topic dir or `--watch` polling for `*/syllabus.md`), delegating to `loom_batch` — no merge with the loom repo, per [D-03].
- **Reasoning:** Reviews must hit Anki's real scheduler to keep FSRS honest (constitution Law 4) — no local re-implementation of scheduling. Browser mining must respect the human approval gate, so the shim never writes to Anki. Loom integration stays decoupled: filesystem hooks only.
- **Affects:** `src/spool/review.py`, `src/spool/yomitan.py`, `src/spool/loom_hook.py` (new), `src/spool/core/sqlite_ro.py` + `anki_gateway.py` (`due_card_ids`), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_phase4e.py`, `docs/tasks/status.md`.
- **Note for APC:** ID D-08 was not APC-reserved; renumber at merge if needed.

---

**[D-09]** FUT-002 Image Occlusion: OCR auto-masks at label level; the `occlusions` directive carries raw shape JSON through `.cards.md` without HTML escaping; `--to-anki` is gated (suspended + `ai-draft`).
- **Date / Session:** 2026-11-29 (task FUT-002)
- **Decision:** `spool-image-occlusion` turns a diagram image (screenshot / tapestry export / vault asset) into a native `Image Occlusion` note. Auto mode runs tesseract TSV (psm 11), keeps words with conf ≥ 60 and len ≥ 3, filters filler stopwords (constitution: occlude meaningful labels, never filler [P2,P8,P22]), and merges words on the same visual line into label-level boxes (spatial contiguity). Boxes become native-Anki relative-coordinate shapes (capped at 12). The `.cards.md` block uses `<!-- model: Image Occlusion -->` + a new generic `<!-- occlusions: <json> -->` directive; `sync_md.extract_fields` injects the directive value as the raw `Occlusion` field **bypassing HTML escaping** (JSON quotes would otherwise corrupt it) — additive change, all existing tests pass. Default output is a `status: draft` md block (human gate); `--to-anki` additionally uploads media and `addNote`s a **suspended, `ai-draft`-tagged** note and stamps anki-id/anki-hash/anki-mod. `--preview` writes an HTML overlay for eyeballing masks.
- **Reasoning:** Native IO (verified present in Anki 26.09: fields `Occlusion`/`Image`/`Header`/`Back Extra`/`Comments`) beats the legacy "Image Occlusion Enhanced" addon; label-level masks respect dual coding/coherence; keeping shapes in the md sidecar preserves markdown-first canonicality with a lossless round-trip.
- **Affects:** `src/spool/image_occlusion.py` (new), `src/spool/sync_md.py` (`occlusions` directive + raw `Occlusion` injection), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_image_occlusion.py`, `docs/tasks/status.md`.
- **Note for APC:** ID D-09 was not APC-reserved; renumber at merge if needed.

---

**[D-10]** Merge-readiness guards are now executable tests; `spool-due` ships without an `anki-due` alias on purpose.
- **Date / Session:** 2026-11-29 (task OPS-001)
- **Decision:** (1) `tests/test_packaging.py` enforces: every `pyproject.toml` entrypoint module exists, every `spool-*` entrypoint is covered by `scripts/install-bin.sh`, no `anki-due` alias ever exists (it would make the installer overwrite the legacy real file at `~/.local/bin/anki-due`), every `hub.py` action references an installed command, and every `src/spool/*.py` module is in `apc-bundle.sh` PROFILE_DEV (this caught 7 modules missing from the bundle — now fixed). (2) New `src/spool/due.py` (`spool-due`) is the core-based due count; the Omarchy widget already prefers `spool-nudge --json` (superset) with `anki-due --json` fallback, so migrating callers to `spool-due`/`spool-nudge` is safe and the legacy script can be retired manually later. (3) `spool-pull` live bulk fetch uses a 15s gateway timeout and 100-item batches (was 1s/200–500 → timed out on the real 3,579-note collection; now ~52s live, instant via SQLite-RO).
- **Reasoning:** Six stacked branches are only safe to merge if packaging can't drift silently; executable guards turn "did I wire it?" into a test. The `anki-due` alias ban prevents an installer foot-gun on a real (non-symlink) user file.
- **Affects:** `src/spool/due.py` (new), `src/spool/pull.py` (timeout/batching), `tests/test_packaging.py` (new), `scripts/apc-bundle.sh`, `scripts/install-bin.sh`, `pyproject.toml`, `src/spool/hub.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`.
- **Note for APC:** ID D-10 was not APC-reserved; renumber at merge if needed.

---

**[D-11]** Spool gets a loom-style dashboard pair, zero-dependency: one shared payload, two renderers.
- **Date / Session:** 2026-11-30 (task DASH-001)
- **Decision:** `src/spool/dash_data.py` aggregates ALL spool telemetry into one JSON payload (`collect_dashboard`: nudge due/leeches/retention-alerts + stats retention/forecast + doctor checks + lint + draft backlog, via `spool.core`, never raising — each section degrades independently). Two UIs render it: `spool-dashboard` (web, stdlib `http.server` on `127.0.0.1:8090`, inline single-file HTML/CSS/JS polling `/api/data` every 10s — structured so a `web/` asset dir can be layered on later without route changes) and `spool-tui` (stdlib `curses`, views 1–7, `r` refresh, `q` quit, `--print` headless frame; rendering split into pure `render_*` functions for headless tests). No new dependencies — spool stays `dependencies = []` (unlike loom's FastAPI/Svelte/Textual stack, which needs uv/npm builds).
- **Reasoning:** The user asked for a dashboard/TUI "like loom has" but appropriate to spool's circumstances: Arch/Omarchy terminal-centric workflow, stdlib-only constraint, and read-only telemetry over Anki. One payload guarantees the web and terminal views can never disagree.
- **Affects:** `src/spool/dash_data.py`, `src/spool/dashboard.py`, `src/spool/tui.py` (new), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_dashboard.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`.
- **Note for APC:** ID D-11 was not APC-reserved; renumber at merge if needed.

---

**[D-12]** The dashboard's web UI is externalized into `src/spool/web/`, served statically by `dashboard.py`; brand graphics live in `web/assets/brand/` with loom-style dark+light variant pairs, and are designed by an external agent under a test-pinned contract (DASH-002).
- **Date / Session:** 2026-11-30 (task DASH-003, re-scoping DASH-002 per operator)
- **Decision:** `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` from the package dir with a `Path.is_relative_to` traversal guard, a small MIME map, `no-store` for HTML / `max-age=300` for assets, `/favicon.ico` mapped to the dark favicon, and a tiny inline JSON fallback when `web/` is absent. Brand files follow loom's `public/brand` convention — `logo|favicon|icon` each as `-dark.svg`/`-light.svg` pairs selected via `prefers-color-scheme` — plus a single `glyphs.svg` sprite whose symbol ids (`i-overview`…`i-dot`) are referenced from `app.js` and pinned by `tests/test_dashboard.py`. A light theme block mirrors loom's light palette while keeping spool's amber accent (`#e0a458` dark / `#b45309` light). Hatchling packages the non-Python files automatically (verified by building the wheel: all 7 web files present). The actual artwork is delegated to the design agent via `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (graphics-only; code frozen) — placeholders ship now so the pipeline is testable before the art lands.
- **Reasoning:** The operator clarified that "assets" means graphics (icons/logos), not the frontend: the code is ours, the art is the designer's. Externalizing first means the designer only replaces files in one directory, and the traversal/no-remote-URL/glyph-contract tests make that safe. The loom-style dark/light pairs keep spool visually a cousin of loom without adopting loom's hue.
- **Affects:** `src/spool/dashboard.py`, `src/spool/web/**` (new), `src/spool/tui.py` (leech guidance line), `tests/test_dashboard.py`, `scripts/apc-bundle.sh`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md`, `docs/tasks/status.md`.
- **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.

- **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
- **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.

---

**[D-13]** Neon review (REV-001) fixes: hardened dashboard server, working `?days=`, rendered degradation, MCP bulk-approve gate.
- **Date / Session:** 2026-11-30 (task REV-001, in response to the independent neon review of master `ddeda9f`)
- **Decision:** (1) `dashboard.py` honors `/api/data?days=N` per request (clamped 1–3650, CLI `--days` is only the default), matches `/api/*` routes exactly, guards path resolution against null bytes/symlink escapes/IO races (404, never a stack trace), sends `Cache-Control: no-store` on API + `X-Content-Type-Options: nosniff` everywhere, falls back to the inline JSON page when `index.html` is missing, warns on non-loopback `--host`, and TTL-caches payloads 5 s so 10 s polls don't re-scan the vault. (2) Web UI now matches USER-GUIDE §4.5: `1`–`7`/`r` keyboard shortcuts, per-section error chips for degraded payloads, `?days=` passthrough, "showing N of M" on truncated decks, `esc()` covers quotes and all dynamic fields are escaped, `poll()` checks `r.ok`. (3) TUI: aligned deck header, width-adaptive columns, `-` instead of `0.0%` at zero reviews, section error lines, `j`/`k`/↑/↓ scrolling, guarded `curs_set`, `spool-*` copy, hermetic `paths=` injection. (4) **MCP `anki_approve_all_drafts` now requires `confirm=true`** — LEARNING-CONSTITUTION §1's human review gate is not bypassable by a bulk call; single-card `anki_approve_draft` and `spool-triage` remain the review paths. (5) `collect_drafts` skips undecodable files instead of failing the section. (6) Tests: hermetic `/api/data` via handler injection, XML-parsed glyph contract incl. `i-dot`, stronger remote-URL/script/event-handler scan, `%00`/symlink/fallback hardening tests; 81/81 OK.
- **Reasoning:** The review's majors were real (docs promised unimplemented behavior; the server had a null-byte 500 and no API cache-headers); code was treated as authoritative and the features were implemented rather than the docs trimmed. The MCP gate question is answered conservatively per the constitution.
- **Affects:** `src/spool/dashboard.py`, `src/spool/web/app.js`, `src/spool/tui.py`, `src/spool/dash_data.py`, `src/spool/mcp_server.py`, `tests/test_dashboard.py`, `tests/test_phase4c.py`, `scripts/design-bundle.sh`, `scripts/apc-bundle.sh`, `pyproject.toml`, brand SVGs (metadata stripped), `docs/guide/USER-GUIDE.md`, `docs/context/complete-context.md`, `README.md`, `docs/tasks/status.md`.
- **Note for APC:** ID D-13 was not APC-reserved; renumber at merge if needed.

---

**[D-14]** Neon round-2 fixes (REV-002): polling-timer leak closed, MCP write path restricted to in-root `.cards.md`, forecast overdue/learning-queue semantics corrected, remaining test/doc drift removed.
- **Date / Session:** 2026-11-30 (task REV-002, response to neon round-2 review of `d4c2251`)
- **Decision:** (1) `app.js` keeps a single `timer` (`clearTimeout` before rescheduling; `r` re-arms it) and the `keydown` handler ignores ctrl/meta/alt and form fields — no more leaked 10 s poll loops. (2) `mcp_server._resolve_md_file` now requires the target to be an existing `*.cards.md` **inside the effective scan roots** (rejects arbitrary paths), `confirm` must be JSON-`true` (`is True`, so `"false"` fails), and `approve_all_drafts` refuses when the draft list is truncated instead of silently capping. (3) `sqlite_ro.fetch_forecast` folds overdue review cards into `day_offset 0` and converts queue=1 epoch-second due values to day offsets (queue=0 ordinal-vs-today semantics kept — verified against live AnkiConnect: new=3082, due≈6262/6297). (4) `dashboard.make_handler` takes `web_dir` (tests no longer mutate the module global), defaults `gateway_factory` to the injected `paths`, clamps CLI `--days`, and sets `daemon_threads = True`. (5) `dash_data` guards `gateway.channel` (never-raises contract). (6) Tests: `?days=` asserts `window_days` values, TUI `--print` fully hermetic via `gateway_factory`, `PayloadCache` TTL/keying unit test, TUI error-line test, all brand SVGs XML-parsed, MCP path-confinement tests; 83/83 OK. (7) Tooling: `apc-bundle.sh --discover` searches `src/spool`, `design-bundle.sh` parses sprites with ElementTree and its README matches the Pack A spec; doc counts refreshed (11 doctor checks, 12 MCP tools, `spool-nudge --json` widget).
- **Reasoning:** Round 2's two majors were real regressions/risks (timer leak; arbitrary-file write via MCP approve/delete). The sqlite forecast fix was calibrated against the live collection before committing. Neon's queue=0 concern was checked and is NOT a bug: `due <= days_since_crt` for new cards reproduces Anki's daily-new count exactly (3082 live).
- **Affects:** `src/spool/web/app.js`, `src/spool/mcp_server.py`, `src/spool/dashboard.py`, `src/spool/dash_data.py`, `src/spool/tui.py`, `src/spool/core/sqlite_ro.py`, `tests/test_dashboard.py`, `tests/test_phase4c.py`, `scripts/apc-bundle.sh`, `scripts/design-bundle.sh`, `docs/guide/USER-GUIDE.md`, `docs/context/complete-context.md`, `docs/tasks/status.md`.
- **Note for APC:** ID D-14 was not APC-reserved; renumber at merge if needed.
