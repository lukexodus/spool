# DASH-002 — standalone prompt for the web-asset agent

- **Task ID:** DASH-002
- **Agent:** vibe
- **Commit:** `e4080fa` (impl), `a140876` (patch export)
- **Patch:** `patch/DASH-002-vibe-asset-prompt.patch`

## Summary

DASH-001 shipped the dashboard pair with an inline HTML page behind `/`, by design
(decision **[D-11]**: assets can be layered later without route changes). This unit
of work produces the handoff artifact for that "later": a self-contained,
standalone prompt at `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` that an external
asset agent (Claude) can execute with little or no repository access.

Its payload contract section was generated from a **live** `collect_dashboard()`
dump (Anki running, 19,401 cards, 17,750-byte payload), so every key, type, unit
and degradation path in the prompt is the real thing, not a guess.

## Implementation details

- Prompt contents: repo/constraint orientation; what exists at `e5b3f15`; hard
  constraints (no build step, no third-party runtime code, no new Python deps,
  read-only UI, loopback only, frozen payload); the full JSON contract with
  semantics (ratios 0–1, `target_retention` nullable, truncated
  `deck_retention` vs `deck_retention_total`, `reviews >= 20` delta guard,
  degraded-section `error` keys); target file layout `src/spool/web/` (index.html,
  app.js, styles.css, icons.svg); required `dashboard.py` changes (static serving
  from `WEB_DIR`, path-traversal guard via `Path.is_relative_to`, mime map,
  cache headers, small inline fallback when assets are absent); wheel packaging
  note; 7-tab parity table with the TUI; behaviour spec (hash routing, 10 s poll
  with jitter/backoff/`document.hidden` pause, stale badge, keyboard shortcuts,
  `?days=` passthrough); palette tokens copied from the shipped page so the
  result stays Omarchy-consistent; a11y, responsive, and <60 KB budget rules;
  six concrete tests to add; verification commands; AGENTS.md four deliverables
  with report name `docs/reports/DASH-002-claude-web-assets.md` and decision slot
  **D-12**; explicit non-goals.
- It also states plainly that loom's dashboard (Svelte + Vite + Tailwind over
  FastAPI/`web/dist`) must **not** be copied, because it violates spool's
  zero-dependency and no-build constraints — only its information density is
  worth borrowing.
- `docs/tasks/status.md`: new `DASH-002` row, status `open`, linking the prompt
  and this report.
- An "Inputs" table at the end tells the operator the minimum upload set
  (`dashboard.py` + the prompt) and the recommended extras (`dash_data.py`,
  `tui.py`, `tests/test_dashboard.py`, `AGENTS.md`).

## Verification

- Payload schema used in the prompt was produced by running the real collector,
  not by reading the code:

  ```
  PYTHONPATH=src python3 -c "from spool.dash_data import build_gateway, collect_dashboard; ..."
  → keys: generated_at, source, scheduler, tiers, nudge{source,generated_at,due,running,leeches[],retention_alerts[],window_days},
    stats{total_cards,due_now,new_now,avg_review_ms,deck_retention[],deck_retention_total,forecast[]},
    doctor{counts{pass,warn,fail,info,skip},results[]}, lint{counts{error,warn},files,cards,top[]},
    drafts{files,drafts,approved,unsynced_approved,top[]}   (17,750 bytes live)
  ```

  The prompt documents exactly these keys, including `nudge.running`,
  `nudge.window_days`, `doctor.results[].data`, and `lint.top[].evidence`, which
  the current inline page does not display — the asset agent is told to surface them.
- Files referenced by the prompt exist at their stated paths:
  `src/spool/dashboard.py`, `src/spool/dash_data.py`, `src/spool/tui.py`,
  `tests/test_dashboard.py`, `scripts/validate-report.py`,
  `docs/specs/phase4-core-architecture.md`.
- No code changed, so the 75-test suite is unaffected (last full run on this tree
  was `Ran 75 tests ... OK` at `e5b3f15`).
- Docs-only change: `spool-dashboard` and `spool-tui` behaviour untouched.

## Diff

```diff
diff --git a/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md b/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md
new file mode 100644
index 0000000..a034c94
--- /dev/null
+++ b/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md
@@ -0,0 +1,350 @@
+# Standalone prompt — DASH-002: real web assets for `spool-dashboard`
+
+> Hand this whole file to the agent (Claude). It is self-contained: the payload
+> contract, the file layout, and the verification steps are all specified below,
+> so no other repo files are strictly required. Optional uploads are listed at
+> the end under "Inputs".
+
+---
+
+## 0. Who you are and where you are
+
+You are working in the **spool** repository (`~/projects/spool`), a markdown-first,
+Loom-powered agentic spaced-repetition suite for Arch Linux / Omarchy. Python
+**3.11+**, and — this is the constraint that shapes everything — **zero
+third-party dependencies** (`dependencies = []` in `pyproject.toml`). Everything
+ships as stdlib Python plus plain files.
+
+Before touching files, read `AGENTS.md` (operational rules: worktree, report,
+patch, decision log) and `docs/context/complete-context.md` (what spool is).
+Do **not** read or modify `~/.local/share/Anki2` — use the mock/fixture pattern
+already in `tests/`.
+
+## 1. What already exists (verified at commit `e5b3f15`, task DASH-001)
+
+| File | Role |
+| :--- | :--- |
+| `src/spool/dash_data.py` | `collect_dashboard()` — aggregates nudge + stats + doctor + lint + drafts into **one** JSON dict. Never raises; each section degrades independently. |
+| `src/spool/dashboard.py` | `spool-dashboard` / `anki-dashboard`. Stdlib `ThreadingHTTPServer` on `127.0.0.1:8090`. Routes: `/` (one inline HTML string `INDEX_HTML`, ~90 lines with embedded CSS+JS), `/api/data?days=N`, `/api/health`. Flags: `--host`, `--port`, `--days`, `--once`. |
+| `src/spool/tui.py` | `spool-tui` — curses renderer over the same payload, views 1–7, `--print --screen NAME` headless. |
+| `tests/test_dashboard.py` | 75-test suite; hermetic fixture SQLite DB + ephemeral-port HTTP server. |
+
+Decision **[D-11]** (`docs/decisions/decision-log.md`) states the plan you are
+executing: *"the inline HTML can be replaced by a real `web/` asset directory
+behind the same routes without touching `dash_data.py` or the TUI."* Your task is
+exactly that substitution. `dash_data.py` and `tui.py` must not change.
+
+## 2. Your task
+
+Replace the inline `INDEX_HTML` with a **no-build static frontend** in
+`src/spool/web/`, served by `dashboard.py` from the package directory, and make
+it a genuinely better dashboard than the inline page — same data, same routes,
+better information design, keyboard-friendly, theme-aligned with Omarchy.
+
+Deliver a working dashboard for a power user who lives in a terminal: dense,
+fast, calm, no animation flourish, no marketing hero, no rounded pastel cards.
+Think "htop meets retrace/Anki stats screens", rendered as web.
+
+## 3. Hard constraints (violating any of these fails the task)
+
+1. **No build step.** No npm/pnpm/node/vite/svelte/tsc/tailwind at runtime *or*
+   in the shipped tree. Files in `src/spool/web/` are hand-written `.html`,
+   `.js` (ES modules), `.css`, `.svg`. They must work unmodified when copied to
+   a machine with only Python installed.
+2. **No third-party runtime code.** No CDN `<script src="https://…">`, no
+   `https://fonts.…`, no `unpkg`, no `//cdn.`, no base64-bundled libraries. The
+   machine may be offline; tests assert no remote URLs.
+3. **No new Python dependencies.** `pyproject.toml` stays `dependencies = []`.
+4. **Read-only UI.** No approve/sync/delete/suspend actions. Every mutating
+   action stays in the CLI (`spool-triage`, `spool-sync-md`, …). You may render
+   the exact command a user should run, and offer it as copyable text.
+5. **Loopback only, no auth, no cookies, no server-side state, no SPA
+   server-side routing.** All navigation is client-side (`location.hash`).
+   Refresh = one `GET /api/data`.
+6. **Payload contract frozen** (§4). Do not rename, add, or re-type fields; do
+   not "fix" `dash_data.py`. If you believe a field is missing, report it — do
+   not add it.
+7. **The existing suite must stay green**, and you add tests (§7).
+
+## 4. Payload contract — `GET /api/data?days=30`
+
+Exact shape (real dump; keys and types are authoritative):
+
+```jsonc
+{
+  "generated_at": 1764531961,          // int, unix seconds — render as local time
+  "source": "ankiconnect",             // "ankiconnect" | "sqlite_ro" — show as badge
+  "scheduler": "fsrs",                 // "fsrs" | "sm2" | "unknown"
+  "tiers": {"Languages": 0.85, "Tech": 0.82, "Scriptures": 0.80, "CVG": 0.82}, // tier -> target retention
+
+  "nudge": {
+    "source": "ankiconnect", "generated_at": 1764531961,
+    "due": 6262,                       // int
+    "running": true,                   // bool: Anki currently open
+    "window_days": 30,
+    "leeches": [                       // worst first
+      {"note_id": 1712345678901, "deck": "Languages::Japanese::Vocab",
+       "lapses": 9, "tags": "leech jlpt", "preview": "first 120 chars of note text"}
+    ],
+    "retention_alerts": [              // decks below their tier target
+      {"deck": "CVG::Books::General", "retention": 0.71,
+       "target": 0.82, "reviews": 140}
+    ]
+  },
+
+  "stats": {
+    "total_cards": 19401, "due_now": 6262, "new_now": 3082,
+    "avg_review_ms": 4123.5,
+    "deck_retention": [                // truncated to 30 by default
+      {"deck": "CVG::Books::General", "tier": "CVG",
+       "target_retention": 0.82,      // may be null
+       "reviews": 140, "retention": 0.78, "again_rate": 0.22,
+       "avg_time_ms": 5100.0, "cards": 320, "due_now": 297}
+    ],
+    "deck_retention_total": 87,        // total decks available, > deck_retention.length
+    "forecast": [                      // 7 entries, day_offset 0..6
+      {"day_offset": 0, "due_reviews": 512, "due_new": 40, "est_minutes": 41.2}
+    ]
+  },
+
+  "doctor": {
+    "source": "doctor", "generated_at": 1764531961,
+    "counts": {"pass": 9, "warn": 2, "fail": 0, "info": 0, "skip": 0},
+    "results": [
+      {"check_id": "fsrs_enabled", "title": "FSRS scheduler enabled",
+       "status": "pass",             // pass | warn | fail | info | skip
+       "detail": "human-readable one-liner", "data": {"version": 6, "url": "http://…"}}
+    ]
+  },
+
+  "lint": {
+    "counts": {"error": 694, "warn": 2291},
+    "files": 42, "cards": 218,
+    "top": [                         // truncated to 15
+      {"rule": "L3", "severity": "error",   // error | warn
+       "file": "/abs/path/to/note.cards.md", "index": 3,
+       "message": "card body too long (412 chars, max 400)",
+       "evidence": "…trimmed offending line…"}
+    ]
+  },
+
+  "drafts": {
+    "files": 12, "drafts": 0, "approved": 31, "unsynced_approved": 2,
+    "top": [                         // truncated to 20
+      {"file": "/abs/path/x.cards.md", "index": 0, "deck": "Tech::Rust",
+       "preview": "first 120 chars"}
+    ]
+  }
+}
+```
+
+**Semantics you must respect**
+
+- All `retention`, `again_rate`, `target_retention` values are **ratios 0–1** —
+  multiply by 100 for display. `target_retention` may be `null`; `tier` may be
+  `""`.
+- A section may arrive **degraded**: it can carry an extra `"error": "…"` string
+  and empty arrays. Render the section header with an error chip and the message;
+  never blank the whole page. A section's failure is not a page failure.
+- `stats.deck_retention` is **truncated**: when `deck_retention_total` >
+  `deck_retention.length`, say "showing 30 of 87" and offer a client-side filter
+  over the loaded rows only (do not request more).
+- Only show a retention delta vs target when `reviews >= 20` (sample-size guard,
+  matching the current page); mark below-target as `fail`, above as `ok`.
+- `due` may be large (thousands) — use thousand separators everywhere.
+- `est_minutes` is a float; round for display.
+- Empty/never-warned states (`retention_alerts: []`, `leeches: []`,
+  `drafts.top: []`) render as a positive muted line ("none — good"), not as a
+  blank box.
+- `/api/health` returns `{"ok": true}` — use it only for a connection dot.
+
+## 5. Files to create / change
+
+```
+src/spool/web/
+├── index.html        # shell: header, nav, <main>, <script type=module src="./app.js">
+├── app.js            # ES module: fetch + route + render (split into small pure functions)
+├── styles.css        # tokens + layout + tables + responsive; no imports except local
+└── icons.svg         # (optional) inline sprite, monochrome, currentColor
+```
+
+`src/spool/dashboard.py` changes:
+
+- Resolve `WEB_DIR = Path(__file__).resolve().parent / "web"`.
+- `GET /` → `web/index.html`; `GET /app.js`, `/styles.css`, `/icons.svg` → from
+  `WEB_DIR` (also accept `/assets/<name>` and any `<name>.<ext>` that resolves
+  inside `WEB_DIR`).
+- **Path traversal guard**: resolve the requested path and verify it is inside
+  `WEB_DIR` (`Path.is_relative_to`) → `404` otherwise. Reject `..`, absolute
+  paths, and symlink escapes.
+- Correct `Content-Type` for `.html`, `.js` (`text/javascript; charset=utf-8`),
+  `.css`, `.svg`, `.json`, `.woff2` (mime map inline, no `mimetypes` guessing
+  needed but you may use it as a base).
+- `Cache-Control: no-store` for `index.html`; `max-age=300` for the rest.
+- **Keep a fallback**: if `WEB_DIR` is missing (e.g. a wheel built without
+  assets), serve a tiny inline HTML page that still fetches `/api/data` and
+  prints the JSON, so the tool never becomes a blank 500. Keep it under ~15 lines.
+- Keep `--once`, `--days`, `--host`, `--port`, route names, and exit behaviour.
+- Delete the old inline `INDEX_HTML` (or reduce it to that small fallback) —
+  no dead duplication of the real UI.
+
+`pyproject.toml`: ensure assets are packaged in the wheel, e.g.
+
+```toml
+[tool.hatch.build.targets.wheel]
+packages = ["src/spool"]
+# hatchling includes non-Python files inside the package by default (git-aware);
+# add `include`/`force-include` only if you verify they are missing.
+```
+
+Verify packaging for real (see §7) rather than assuming.
+
+## 6. UI requirements
+
+**Structure** — a 7-tab layout mirroring `spool-tui` (parity matters: same names,
+same order), reachable by click and by number keys:
+
+| # | Tab | Must contain |
+| :-- | :--- | :--- |
+| 1 | Overview | KPI strip (due, new, cards, drafts, leeches, doctor fail, lint err/warn), retention-vs-target for top 12 decks, doctor summary, 7-day forecast, "what to do next" line derived from the data (e.g. "2 decks under target · 694 lint errors · 0 drafts ready") |
+| 2 | Decks | All loaded decks, **sortable** by retention / reviews / due / deck name, filter box, per-row bar + delta-vs-target, "showing N of M" |
+| 3 | Forecast | 7-day table + inline-SVG bar chart (reviews vs new, stacked or paired), total workload minutes, worst day highlighted |
+| 4 | Leeches | Leech table (deck, lapses, tags, preview, copyable `note_id`), retention alerts table, suggested command `spool leech-doctor` as copy text |
+| 5 | Drafts | Counts (drafts / approved / approved-unsynced / files), table of `drafts.top` with filename + `#index`, note that approval happens via `spool-triage` |
+| 6 | Doctor | PASS/WARN/FAIL/SKIP counters, full results table with status glyph **and** colour, `detail` verbatim, `data` collapsed as JSON |
+| 7 | Lint | Counts, filter by severity and by rule, search box, table (severity, rule, file basename w/ full path in `title`, `#index`, message, evidence in monospace) |
+
+**Behaviour**
+
+- Hash routing: `#/overview`, `#/decks`, … — deep-linkable, back/forward works,
+  unknown hash → overview.
+- Poll `/api/data` every **10 s**, with ±1 s jitter; pause while
+  `document.hidden`; on error, exponential backoff (10 → 20 → 40 → 60 s cap) and
+  a stale badge showing data age ("stale 42 s").
+- Manual refresh: `r`. Also a visible refresh button that shows the age of the
+  last successful fetch.
+- Keyboard: `1`–`7` tabs, `Tab`/`Shift-Tab` cycle tabs, `/` focuses the filter,
+  `?` toggles a shortcuts overlay, `Esc` closes overlays.
+- Sorting/filtering state lives in the URL hash query (`#/decks?sort=ret&dir=desc&q=cvg`)
+  so views are shareable; keep it terse.
+- Numbers: thousand separators; percentages 1 decimal; times as `4.1 s` /
+  `41 min`; absolute paths shown as basename with full path in `title`.
+- `?days=` in the page URL must be forwarded to `/api/data?days=` (the server
+  already reads it), defaulting to 30.
+
+**Look & feel** — dark-first, terminal-adjacent, tuned to the current spool
+palette (keep these exact tokens as CSS custom properties so it matches Omarchy
+and the TUI):
+
+```css
+--bg:#14110f; --panel:#1e1a17; --fg:#e8e2d9; --dim:#9a917f;
+--accent:#e0a458; --bad:#e06c5b; --ok:#7fb069; --warn:#d9b44a; --line:#332c26;
+```
+
+Rules: monospace for numbers and file paths, sans for prose; 1 px hairlines;
+small radii (≤6 px); no shadows-on-hover theatrics; no gradients; no icon fonts.
+Light mode via `@media (prefers-color-scheme: light)` with an AA-contrast
+palette. Respect `prefers-reduced-motion` (the only animation allowed is the
+connection dot). Never signal status by colour alone — pair with a glyph/word
+(`PASS`, `WARN`, `✕`, `⚠`).
+
+**Accessibility**: real `<table>` markup with `<thead>`/`<th scope>`; buttons not
+divs; visible focus ring; `aria-live="polite"` on the refresh/age indicator;
+contrast ≥ 4.5:1 for body text.
+
+**Responsive**: down to 480 px — tables become stacked definition lists, KPI
+strip becomes 2 columns. No horizontal page scroll.
+
+**Budget**: total `web/` payload under 60 KB uncompressed, one HTML + one JS +
+one CSS request, zero render-blocking external resources, first paint before the
+first poll returns (skeletons/spinners with fixed heights, no layout shift).
+
+## 7. Tests you must add or update (`tests/test_dashboard.py`)
+
+Keep all existing tests passing; add:
+
+1. `GET /` returns 200, `text/html`, and the body contains `app.js` (i.e. assets
+   are served from `web/`, not the inline fallback).
+2. `GET /app.js` and `GET /styles.css` return 200 with correct content types.
+3. Path traversal: `GET /../dash_data.py`, `GET /%2e%2e/dashboard.py`, and an
+   absolute path all return 404 and leak no file contents.
+4. Static scan of `src/spool/web/*`: no `http://`, `https://`, `//cdn`,
+   `<script src=` pointing off-package, no `eval(`. (Keep loopback/rfc2606 URLs
+   out of the assets entirely; doctor `data.url` may contain `http://127.0.0.1`
+   at runtime, which is fine — the scan only covers committed asset files.)
+5. Payload-contract guard: render helper functions in `app.js` are not
+   runnable from Python, so instead assert that every top-level payload key the
+   frontend needs appears in the asset text (`generated_at`, `deck_retention`,
+   `retention_alerts`, `unsynced_approved`, `again_rate`, `est_minutes`,
+   `evidence`, …) — a cheap drift alarm when `dash_data.py` changes.
+6. Wheel packaging: build/scan the wheel file list (or, if a build backend is
+   unavailable, assert `WEB_DIR` exists next to `dashboard.py` and contains
+   `index.html`) so a missing asset cannot ship silently.
+
+## 8. Verification you must actually run and paste output for
+
+```bash
+cd ~/projects/spool-<your worktree>
+python3 -m unittest discover -s tests -v 2>&1 | tail -20   # expect OK, ≥75 tests
+spool-tui --print --screen overview                        # TUI untouched, still renders
+spool-dashboard --port 8092 &
+curl -sI http://127.0.0.1:8092/ | head -3                  # 200 text/html
+curl -s  http://127.0.0.1:8092/api/data | head -c 200
+curl -sI http://127.0.0.1:8092/app.js | head -3
+curl -s "http://127.0.0.1:8092/../pyproject.toml"        # must 404/400, no file
+```
+
+Then open it in a browser and confirm every tab renders with **live** data and
+that killing Anki degrades gracefully (sections show error chips, page stays
+usable) — that is the D-11 degradation contract, visually verified.
+
+`spool` commands are symlinks from `./scripts/install-bin.sh`; re-run it after
+changing entry points (you should not need to).
+
+## 9. Report, per AGENTS.md
+
+This repo requires four deliverables for every unit of work — follow them
+exactly (see `AGENTS.md` "After finishing any task"):
+
+1. commit on branch `task/DASH-002` in worktree `../spool-DASH-002`, message
+   `feat(DASH-002): web asset bundle for spool-dashboard`, plus patch commit;
+2. `patch/DASH-002-claude-web-assets.patch` (`git diff HEAD~1`);
+3. `docs/reports/DASH-002-claude-web-assets.md` — Summary / Implementation /
+   Verification / **verbatim** `git diff` (include index lines; no retyping) /
+   Notes for APC AI; validate with
+   `python3 scripts/validate-report.py docs/reports/DASH-002-claude-web-assets.md --require-patch`;
+4. `docs/tasks/status.md` row `DASH-002` → `needs-review` linking the report,
+   and a decision entry under reserved ID **D-12** (self-assigned if unused;
+   note it is not APC-reserved).
+
+## 10. Explicit non-goals
+
+- No login, no remote access, no write endpoints, no WebSocket/SSE (polling is
+  the contract; if you think SSE is worth it, propose it — do not ship it).
+- No charts library, no framework, no TypeScript, no CSS preprocessor.
+- No changes to `dash_data.py`, `tui.py`, the `/api/*` shapes, the CLI names, or
+  the port default.
+- No "landing page", no onboarding tour, no theme switcher beyond light/dark
+  media query.
+- Do not add a `web/dist/` or generated artefacts; the committed files are the
+  shipped files.
+
+---
+
+## Inputs (what to attach if you are not reading the repo directly)
+
+| Priority | File | Why |
+| :--- | :--- | :--- |
+| Required | `src/spool/dashboard.py` | the file you modify; contains the current inline UI you are replacing |
+| Required | this prompt | payload contract + constraints |
+| Recommended | `src/spool/dash_data.py` | authoritative aggregation code (what can degrade, and how) |
+| Recommended | `src/spool/tui.py` | view parity reference (names, columns, ordering) |
+| Recommended | `tests/test_dashboard.py` | fixture DB + server test patterns you must extend |
+| Recommended | `AGENTS.md` | worktree/report/patch/decision rules |
+| Optional | a live `/api/data` dump: `curl -s http://127.0.0.1:8090/api/data > payload.json` | real magnitudes and edge cases (contains personal deck names — scrub or skip; §4 already gives you the full shape) |
+| Optional | `docs/guide/USER-GUIDE.md` | where docs rows must be updated |
+| Optional | `docs/specs/phase4-core-architecture.md` | module map / architectural invariants |
+
+You do **not** need `loom`'s dashboard for this: it is a Svelte + Vite + Tailwind
+build (FastAPI + `web/dist`), which violates spool's zero-dependency and
+no-build constraints. The only thing worth borrowing is its information density.
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index cc4bee6..c8597fb 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -68,6 +68,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
 | OPS-001 | Merge-readiness verification + `spool-due` core migration + packaging guards | `done` | `src/spool/due.py` (spool-due, NO anki-due alias — installer must not clobber legacy file), `tests/test_packaging.py` guards (entrypoints↔installer↔hub↔bundle), pull live-timeout fix (52s bulk fetch OK), bundle profile completed with all modules; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-001-vibe-merge-readiness-spool-due.md) |
 | DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
+| DASH-002 | Real web asset bundle for `spool-dashboard` (`src/spool/web/`, no build step) | `open` | Prompt ready for the asset agent: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — frozen payload contract, 7-tab parity with the TUI, static handler + traversal guard, asset tests; decision slot **D-12**; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-vibe-asset-prompt.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
```

## Notes for APC AI

- `DASH-002` is deliberately `open`, not `in-progress`: the code work belongs to
  the external asset agent. When it lands, the row becomes `needs-review` and this
  report stays as the record of the prompt that produced it.
- Decision ID **D-12** is referenced in the prompt but *not yet written* to
  `docs/decisions/decision-log.md` — the asset agent must record it when the bundle lands.
bundle actually lands (not APC-reserved; renumber at merge if needed).
- If the operator prefers the asset agent to work inside the repo (Claude Code
  style) rather than via chat uploads, only `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md`
  needs to be named in the kickoff — everything else it can read directly.
