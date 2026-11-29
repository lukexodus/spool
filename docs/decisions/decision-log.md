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
