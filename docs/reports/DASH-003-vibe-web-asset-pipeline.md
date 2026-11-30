# DASH-003 — web asset pipeline for `spool-dashboard` (code side; graphics delegated to DASH-002)

- **Task ID:** DASH-003
- **Agent:** vibe
- **Branch / worktree:** `task/DASH-003` @ `/home/lukexodus/projects/spool-DASH-003` (base master `1457a80`)
- **Commits:** `f4514b0` (implementation), `6e43b95` (patch export)
- **Patch:** `patch/DASH-003-vibe-web-asset-pipeline.patch`

## Summary

The operator clarified that "assets" = **graphics** (icons, logos), with the code
ours and the art delegated to the design agent. This task builds the code side:
the dashboard's inline HTML page is externalized into a real static bundle at
`src/spool/web/`, served by `dashboard.py` with a traversal guard, and a brand
directory `web/assets/brand/` ships with placeholder SVGs under a **test-pinned
contract** (file names + glyph ids), following loom's `public/brand` convention
(dark+light variant pairs). Decision **[D-12]**.

## Implementation details

- `src/spool/web/index.html`, `styles.css`, `app.js` — the former inline page,
  split with identical behavior; header logo via `<picture>` (dark/light),
  favicons via `media="(prefers-color-scheme: …)"` exactly like loom's
  `index.html`; nav tabs and doctor statuses now use the `glyphs.svg` sprite
  (`<use href="…#i-…">`). Added a light theme block mirroring loom's light
  palette (`app.css`) but keeping spool's amber accent.
- `src/spool/web/assets/brand/` — placeholders: `logo|favicon|icon` as
  `-dark.svg`/`-light.svg` pairs + `glyphs.svg` sprite with ids `i-overview`,
  `i-decks`, `i-forecast`, `i-leeches`, `i-drafts`, `i-doctor`, `i-lint`,
  `i-pass`, `i-warn`, `i-fail`, `i-info`, `i-skip`, `i-dot` (24×24,
  `stroke=currentColor`, 1.8 width — designed for 12–13 px rendering).
- `src/spool/dashboard.py` — serves `web/` statics: `Path.is_relative_to`
  traversal guard (after `unquote`), MIME map, `Cache-Control: no-store` for
  HTML / `max-age=300` for assets, `/favicon.ico` → dark favicon, and a tiny
  inline JSON fallback page when `web/` is absent. Routes `/`, `/api/data`,
  `/api/health`, `--once` unchanged.
- **Packaging verified for real:** `pip wheel .` → all 7 web files inside
  `spool/web/…` in the wheel (hatchling includes package data; no pyproject
  change needed).
- **LEARNING-CONSTITUTION audit (operator request):** the whole dashboard/TUI
  surface is read-only — no auto-sync, no auto-approval; `collect_drafts` only
  *counts* statuses. UI copy pins the human gate ("approve via spool-triage ·
  sync via spool-sync-md") and Law 5 leech framing ("leech = card-design/
  comprehension bug, not learner failure — diagnose & repair via
  spool-leech-doctor") in both web and TUI; tests assert these strings.
- `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` rewritten as a **graphics-only**
  design brief for the external agent, with loom as explicit style reference
  (`apps/dashboard/web/public/brand/*.svg`, `web/src/app.css`, TUI
  `theme.py`/`overview.py`) — borrow loom's structure (dark/light pairs, token
  system), keep spool's amber palette.

## Verification

- Full suite: `python3 -m unittest discover -s tests` → **Ran 80 tests … OK**
  (was 75; +5: static assets served, traversal blocked ×5 raw paths, no remote
  URLs in assets, glyph/payload-key contract incl. constitution strings, brand
  files present; `test_index_and_api` updated for externalized assets).
- Wheel: `pip wheel . --no-deps` → `spool-0.1.0-py3-none-any.whl` contains
  `spool/web/index.html`, `app.js`, `styles.css` + all 7 brand SVGs (51 entries total).
- Constitution grep audit over `dash_data.py`/`dashboard.py`/`tui.py`/`app.js`:
  only read-only status *classification*; no auto-sync/auto-approve paths.
- Live smoke after merge: `/` serves the external `index.html`; `/app.js`,
  `/styles.css`, `/assets/brand/logo-dark.svg`, `/favicon.ico` all 200.

## Diff

```diff
diff --git a/README.md b/README.md
index adadac3..654a601 100644
--- a/README.md
+++ b/README.md
@@ -231,7 +231,7 @@ All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on
 | `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
 | `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
 | `spool-due` | [due.py](file:///home/lukexodus/projects/spool/src/spool/due.py) | Core-based due count (`--json`); canonical replacement for the legacy `~/.local/bin/anki-due` bash script — deliberately **no** `anki-due` alias so the installer never clobbers the legacy file |
-| `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep loom-style): overview KPIs, per-deck retention vs tier targets, forecast, leeches, drafts, doctor, lint — all from one `/api/data` payload |
+| `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep loom-style): static frontend in [`src/spool/web/`](file:///home/lukexodus/projects/spool/src/spool/web/) (brand art in `web/assets/brand/`), JSON API `/api/data` — overview KPIs, per-deck retention vs tier targets, forecast, leeches, drafts, doctor, lint |
 | `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |
 
 ### Key Flags & Environment Variables
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 3282d2d..024ab5f 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -86,6 +86,19 @@
 │       │   ├── paths.py
 │       │   ├── sqlite_ro.py
 │       │   └── tiers.py
+│       ├── web
+│       │   ├── assets
+│       │   │   └── brand
+│       │   │       ├── favicon-dark.svg
+│       │   │       ├── favicon-light.svg
+│       │   │       ├── glyphs.svg
+│       │   │       ├── icon-dark.svg
+│       │   │       ├── icon-light.svg
+│       │   │       ├── logo-dark.svg
+│       │   │       └── logo-light.svg
+│       │   ├── app.js
+│       │   ├── index.html
+│       │   └── styles.css
 │       ├── apkg_export.py
 │       ├── bridge.py
 │       ├── capture.py
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index dc113aa..3ac483e 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -106,3 +106,13 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** The user asked for a dashboard/TUI "like loom has" but appropriate to spool's circumstances: Arch/Omarchy terminal-centric workflow, stdlib-only constraint, and read-only telemetry over Anki. One payload guarantees the web and terminal views can never disagree.
 - **Affects:** `src/spool/dash_data.py`, `src/spool/dashboard.py`, `src/spool/tui.py` (new), `pyproject.toml`, `src/spool/hub.py`, `scripts/install-bin.sh`, `scripts/apc-bundle.sh`, `tests/test_dashboard.py`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/tasks/status.md`.
 - **Note for APC:** ID D-11 was not APC-reserved; renumber at merge if needed.
+
+---
+
+**[D-12]** The dashboard's web UI is externalized into `src/spool/web/`, served statically by `dashboard.py`; brand graphics live in `web/assets/brand/` with loom-style dark+light variant pairs, and are designed by an external agent under a test-pinned contract (DASH-002).
+- **Date / Session:** 2026-11-30 (task DASH-003, re-scoping DASH-002 per operator)
+- **Decision:** `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` from the package dir with a `Path.is_relative_to` traversal guard, a small MIME map, `no-store` for HTML / `max-age=300` for assets, `/favicon.ico` mapped to the dark favicon, and a tiny inline JSON fallback when `web/` is absent. Brand files follow loom's `public/brand` convention — `logo|favicon|icon` each as `-dark.svg`/`-light.svg` pairs selected via `prefers-color-scheme` — plus a single `glyphs.svg` sprite whose symbol ids (`i-overview`…`i-dot`) are referenced from `app.js` and pinned by `tests/test_dashboard.py`. A light theme block mirrors loom's light palette while keeping spool's amber accent (`#e0a458` dark / `#b45309` light). Hatchling packages the non-Python files automatically (verified by building the wheel: all 7 web files present). The actual artwork is delegated to the design agent via `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (graphics-only; code frozen) — placeholders ship now so the pipeline is testable before the art lands.
+- **Reasoning:** The operator clarified that "assets" means graphics (icons/logos), not the frontend: the code is ours, the art is the designer's. Externalizing first means the designer only replaces files in one directory, and the traversal/no-remote-URL/glyph-contract tests make that safe. The loom-style dark/light pairs keep spool visually a cousin of loom without adopting loom's hue.
+- **Affects:** `src/spool/dashboard.py`, `src/spool/web/**` (new), `src/spool/tui.py` (leech guidance line), `tests/test_dashboard.py`, `scripts/apc-bundle.sh`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md`, `docs/tasks/status.md`.
+- **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.
+- **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/guide/USER-GUIDE.md b/docs/guide/USER-GUIDE.md
index f1b6cc6..70c07fb 100644
--- a/docs/guide/USER-GUIDE.md
+++ b/docs/guide/USER-GUIDE.md
@@ -83,7 +83,7 @@ Weekly/monthly: `anki-doctor` (stack health), `anki-profile plan` (preset drift)
 | `spool-loom-hook` | hook a `loom weave` topic dir (or `--watch` a root) into `spool-loom-batch` (FUT-001) | md (drafts) |
 | `spool-image-occlusion` | diagram image → Image Occlusion draft block (OCR auto-masks / `--manual`); `--to-anki` pushes gated, `--preview` HTML overlay (FUT-002) | md (drafts) / Anki with `--to-anki` |
 | `spool-due` | due count on `spool.core` (`--json`); canonical successor of legacy `anki-due` (widget now prefers `spool-nudge`) | read-only |
-| `spool-dashboard` | web dashboard at `http://127.0.0.1:8090` — KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint (auto-refresh, `/api/data`) | read-only |
+| `spool-dashboard` | web dashboard at `http://127.0.0.1:8090` — static UI from `src/spool/web/` (logo/favicon/glyphs in `web/assets/brand/`), data via `/api/data`: KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint, auto-refresh every 10 s | read-only |
 | `spool-tui` | the same dashboard as a curses TUI (1–7 views, `r` refresh, `q` quit; `--print` headless frame) | read-only |
 | `spool-bridge` | cross-domain synthesis cards | md (drafts) |
 | `spool-shadow` | speaking/shadowing drill (Kokoro + whisper) | audio files |
diff --git a/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md b/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md
index a034c94..40fb6c8 100644
--- a/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md
+++ b/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md
@@ -1,350 +1,108 @@
-# Standalone prompt — DASH-002: real web assets for `spool-dashboard`
+# Standalone prompt — DASH-002: brand graphics for the spool dashboard (design task)
 
-> Hand this whole file to the agent (Claude). It is self-contained: the payload
-> contract, the file layout, and the verification steps are all specified below,
-> so no other repo files are strictly required. Optional uploads are listed at
-> the end under "Inputs".
+> Hand this file to the designer agent (Claude). The **code is already done** —
+> your job is only the artwork under `src/spool/web/assets/brand/`. A graphics
+> pass cannot break the app: the test suite pins the file names and glyph IDs.
 
 ---
 
-## 0. Who you are and where you are
+## 1. Context
 
-You are working in the **spool** repository (`~/projects/spool`), a markdown-first,
-Loom-powered agentic spaced-repetition suite for Arch Linux / Omarchy. Python
-**3.11+**, and — this is the constraint that shapes everything — **zero
-third-party dependencies** (`dependencies = []` in `pyproject.toml`). Everything
-ships as stdlib Python plus plain files.
+**spool** (`~/projects/spool`) is a markdown-first, Loom-powered spaced-repetition
+suite — a *cousin* of **loom** (`~/projects/loom`). Its web dashboard
+(`spool-dashboard`, http://127.0.0.1:8090) is finished code-wise:
 
-Before touching files, read `AGENTS.md` (operational rules: worktree, report,
-patch, decision log) and `docs/context/complete-context.md` (what spool is).
-Do **not** read or modify `~/.local/share/Anki2` — use the mock/fixture pattern
-already in `tests/`.
+- `src/spool/dashboard.py` — stdlib server; serves static files from
+  `src/spool/web/` with a path-traversal guard, plus JSON API `/api/data`.
+- `src/spool/web/index.html`, `app.js`, `styles.css` — the working UI (7 tabs:
+  Overview, Decks, Forecast, Leeches, Drafts, Doctor, Lint; dark-first with a
+  light theme via `prefers-color-scheme`).
+- `src/spool/web/assets/brand/` — **placeholder SVGs you will replace**.
 
-## 1. What already exists (verified at commit `e5b3f15`, task DASH-001)
+Read `AGENTS.md` only if you also touch repo docs; for this task you touch
+**nothing but** `src/spool/web/assets/brand/` (+ optionally `brand-notes.md`
+there). Do not modify any `.py`, `.html`, `.css`, or `.js` file.
 
-| File | Role |
+## 2. Design reference — copy loom's *structure*, keep spool's *palette*
+
+spool is loom's cousin, so the brand should feel like a sibling, not a clone.
+Reference material (ask the operator to upload these, or read them if you have
+repo access):
+
+| Loom file | What to borrow |
 | :--- | :--- |
-| `src/spool/dash_data.py` | `collect_dashboard()` — aggregates nudge + stats + doctor + lint + drafts into **one** JSON dict. Never raises; each section degrades independently. |
-| `src/spool/dashboard.py` | `spool-dashboard` / `anki-dashboard`. Stdlib `ThreadingHTTPServer` on `127.0.0.1:8090`. Routes: `/` (one inline HTML string `INDEX_HTML`, ~90 lines with embedded CSS+JS), `/api/data?days=N`, `/api/health`. Flags: `--host`, `--port`, `--days`, `--once`. |
-| `src/spool/tui.py` | `spool-tui` — curses renderer over the same payload, views 1–7, `--print --screen NAME` headless. |
-| `tests/test_dashboard.py` | 75-test suite; hermetic fixture SQLite DB + ephemeral-port HTTP server. |
+| `loom/apps/dashboard/web/public/brand/loom-mark-dark.svg` / `-light.svg`, `loom-wordmark-dark.svg` / `-light.svg`, `loom-app-icon-dark.svg` / `-light.svg` | The **dark + light variant pairs** convention; mark vs wordmark separation; rounded-square app icon grid |
+| `loom/apps/dashboard/web/src/app.css` | Theme token structure: `--bg-canvas / --bg-surface / --bg-surface-hover / --border-default / --text-primary / --text-muted / --accent-primary`, plus a light theme and density scale |
+| `loom/apps/dashboard/web/index.html` | favicon pattern: `<link rel="icon" … media="(prefers-color-scheme: dark)">` with a light fallback |
+| `loom/apps/tui/src/loom_tui/theme.py`, `views/overview.py` | Terminal-side language: status glyph + `━`/`─` bars, sparklines, accent-colored section headers — spool's TUI (`src/spool/tui.py`) already uses the `◈` header, keep the glyphs consistent with it |
 
-Decision **[D-11]** (`docs/decisions/decision-log.md`) states the plan you are
-executing: *"the inline HTML can be replaced by a real `web/` asset directory
-behind the same routes without touching `dash_data.py` or the TUI."* Your task is
-exactly that substitution. `dash_data.py` and `tui.py` must not change.
+spool's palette (already in `styles.css`; **use these exact hex values**):
 
-## 2. Your task
+| token | dark | light |
+| :--- | :--- | :--- |
+| canvas (`--bg`) | `#14110f` | `#f3eee4` |
+| surface (`--panel`) | `#1e1a17` | `#fbf8f1` |
+| fg (`--fg`) | `#e8e2d9` | `#14110f` |
+| dim (`--dim`) | `#9a917f` | `#6b6258` |
+| accent (`--accent`) | `#e0a458` (amber) | `#b45309` |
+| bad / ok / warn | `#e06c5b` / `#7fb069` / `#d9b44a` | `#dc2626` / `#15803d` / `#b45309` |
+| line (`--line`) | `#332c26` | `#cfc6b6` |
 
-Replace the inline `INDEX_HTML` with a **no-build static frontend** in
-`src/spool/web/`, served by `dashboard.py` from the package directory, and make
-it a genuinely better dashboard than the inline page — same data, same routes,
-better information design, keyboard-friendly, theme-aligned with Omarchy.
+Do **not** adopt loom's vermilion `#E2552D` — spool keeps its amber. Borrow the
+*system*, not the hue.
 
-Deliver a working dashboard for a power user who lives in a terminal: dense,
-fast, calm, no animation flourish, no marketing hero, no rounded pastel cards.
-Think "htop meets retrace/Anki stats screens", rendered as web.
+## 3. Deliverables — exact file contract (the code references these paths)
 
-## 3. Hard constraints (violating any of these fails the task)
+All inside `src/spool/web/assets/brand/`:
 
-1. **No build step.** No npm/pnpm/node/vite/svelte/tsc/tailwind at runtime *or*
-   in the shipped tree. Files in `src/spool/web/` are hand-written `.html`,
-   `.js` (ES modules), `.css`, `.svg`. They must work unmodified when copied to
-   a machine with only Python installed.
-2. **No third-party runtime code.** No CDN `<script src="https://…">`, no
-   `https://fonts.…`, no `unpkg`, no `//cdn.`, no base64-bundled libraries. The
-   machine may be offline; tests assert no remote URLs.
-3. **No new Python dependencies.** `pyproject.toml` stays `dependencies = []`.
-4. **Read-only UI.** No approve/sync/delete/suspend actions. Every mutating
-   action stays in the CLI (`spool-triage`, `spool-sync-md`, …). You may render
-   the exact command a user should run, and offer it as copyable text.
-5. **Loopback only, no auth, no cookies, no server-side state, no SPA
-   server-side routing.** All navigation is client-side (`location.hash`).
-   Refresh = one `GET /api/data`.
-6. **Payload contract frozen** (§4). Do not rename, add, or re-type fields; do
-   not "fix" `dash_data.py`. If you believe a field is missing, report it — do
-   not add it.
-7. **The existing suite must stay green**, and you add tests (§7).
+| File | Contract |
+| :--- | :--- |
+| `logo-dark.svg`, `logo-light.svg` | Header wordmark, viewBox ≈ `0 0 120 32`, rendered at **22 px height** — must stay legible at 22 px. Prefer outlined `<path>`s over `<text>` (no font dependence). Used in `<picture>` with a light `<source>`. |
+| `favicon-dark.svg`, `favicon-light.svg` | 32×32 viewBox; dark one is also served at `/favicon.ico`. Rounded-square tile like loom's app icons. |
+| `icon-dark.svg`, `icon-light.svg` | 512×512 app icon (also apple-touch-icon), rounded-square background tile in canvas color, mark centered with clearspace. |
+| `glyphs.svg` | SVG sprite. Symbols with **exactly these ids** (referenced from `app.js`): `i-overview`, `i-decks`, `i-forecast`, `i-leeches`, `i-drafts`, `i-doctor`, `i-lint`, `i-pass`, `i-warn`, `i-fail`, `i-info`, `i-skip`, `i-dot`. Each `<symbol>` viewBox `0 0 24 24`, `fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"` — **except `i-dot`**, which is a filled circle (`fill="currentColor" stroke="none"`). Rendered at **12–13 px**, so avoid hairlines: effective stroke ≥ ~1.5 px at 24 px, no detail thinner than that. |
+| `og-image.svg` (optional) | 1200×630 link-preview card, dark canvas + wordmark + mark. |
+| `brand-notes.md` (optional) | Usage rules: clearspace, minimum sizes, which variant on which canvas, the palette table above. |
 
-## 4. Payload contract — `GET /api/data?days=30`
+Semantics of the glyphs (design them to read at 13 px): overview = 4-tile grid;
+decks = stacked layers; forecast = bar chart; leeches = droplet (leech = water
+creature) or flame — your call; drafts = document with pencil; doctor = cross
+in circle; lint = warning triangle; pass/warn/fail/info/skip = circle with
+check / triangle / × / i / minus; dot = filled dot.
 
-Exact shape (real dump; keys and types are authoritative):
+## 4. Motif
 
-```jsonc
-{
-  "generated_at": 1764531961,          // int, unix seconds — render as local time
-  "source": "ankiconnect",             // "ankiconnect" | "sqlite_ro" — show as badge
-  "scheduler": "fsrs",                 // "fsrs" | "sm2" | "unknown"
-  "tiers": {"Languages": 0.85, "Tech": 0.82, "Scriptures": 0.80, "CVG": 0.82}, // tier -> target retention
+spool = thread/yarn on a spool. The placeholder mark is a diamond `◈` (the same
+glyph the TUI header uses) — keep the diamond/knot idea or evolve it into a
+spool-of-thread glyph, but keep it **geometric, single-accent + fg color**,
+recognizable at 16 px. One strong idea, not a detailed illustration.
 
-  "nudge": {
-    "source": "ankiconnect", "generated_at": 1764531961,
-    "due": 6262,                       // int
-    "running": true,                   // bool: Anki currently open
-    "window_days": 30,
-    "leeches": [                       // worst first
-      {"note_id": 1712345678901, "deck": "Languages::Japanese::Vocab",
-       "lapses": 9, "tags": "leech jlpt", "preview": "first 120 chars of note text"}
-    ],
-    "retention_alerts": [              // decks below their tier target
-      {"deck": "CVG::Books::General", "retention": 0.71,
-       "target": 0.82, "reviews": 140}
-    ]
-  },
+## 5. Hard rules
 
-  "stats": {
-    "total_cards": 19401, "due_now": 6262, "new_now": 3082,
-    "avg_review_ms": 4123.5,
-    "deck_retention": [                // truncated to 30 by default
-      {"deck": "CVG::Books::General", "tier": "CVG",
-       "target_retention": 0.82,      // may be null
-       "reviews": 140, "retention": 0.78, "again_rate": 0.22,
-       "avg_time_ms": 5100.0, "cards": 320, "due_now": 297}
-    ],
-    "deck_retention_total": 87,        // total decks available, > deck_retention.length
-    "forecast": [                      // 7 entries, day_offset 0..6
-      {"day_offset": 0, "due_reviews": 512, "due_new": 40, "est_minutes": 41.2}
-    ]
-  },
+1. SVG 1.1 only. No `<script>`, no external `href`/`xlink:href`, no embedded
+   raster images, no webfonts, no CSS animations. `xmlns` required.
+2. Glyphs use `currentColor` so they inherit tab/status colors.
+3. `role="img"` + `<title>` (or `aria-label`) on standalone files.
+4. Total size of the brand directory ≤ 40 KB. Optimize paths (round coordinates).
+5. Dark variants must read on `#14110f`; light variants on `#f3eee4`.
+6. Do not rename files or glyph ids, do not add required files beyond the
+   contract — `tests/test_dashboard.py` (`WebAssetTests`) asserts all of them.
 
-  "doctor": {
-    "source": "doctor", "generated_at": 1764531961,
-    "counts": {"pass": 9, "warn": 2, "fail": 0, "info": 0, "skip": 0},
-    "results": [
-      {"check_id": "fsrs_enabled", "title": "FSRS scheduler enabled",
-       "status": "pass",             // pass | warn | fail | info | skip
-       "detail": "human-readable one-liner", "data": {"version": 6, "url": "http://…"}}
-    ]
-  },
-
-  "lint": {
-    "counts": {"error": 694, "warn": 2291},
-    "files": 42, "cards": 218,
-    "top": [                         // truncated to 15
-      {"rule": "L3", "severity": "error",   // error | warn
-       "file": "/abs/path/to/note.cards.md", "index": 3,
-       "message": "card body too long (412 chars, max 400)",
-       "evidence": "…trimmed offending line…"}
-    ]
-  },
-
-  "drafts": {
-    "files": 12, "drafts": 0, "approved": 31, "unsynced_approved": 2,
-    "top": [                         // truncated to 20
-      {"file": "/abs/path/x.cards.md", "index": 0, "deck": "Tech::Rust",
-       "preview": "first 120 chars"}
-    ]
-  }
-}
-```
-
-**Semantics you must respect**
-
-- All `retention`, `again_rate`, `target_retention` values are **ratios 0–1** —
-  multiply by 100 for display. `target_retention` may be `null`; `tier` may be
-  `""`.
-- A section may arrive **degraded**: it can carry an extra `"error": "…"` string
-  and empty arrays. Render the section header with an error chip and the message;
-  never blank the whole page. A section's failure is not a page failure.
-- `stats.deck_retention` is **truncated**: when `deck_retention_total` >
-  `deck_retention.length`, say "showing 30 of 87" and offer a client-side filter
-  over the loaded rows only (do not request more).
-- Only show a retention delta vs target when `reviews >= 20` (sample-size guard,
-  matching the current page); mark below-target as `fail`, above as `ok`.
-- `due` may be large (thousands) — use thousand separators everywhere.
-- `est_minutes` is a float; round for display.
-- Empty/never-warned states (`retention_alerts: []`, `leeches: []`,
-  `drafts.top: []`) render as a positive muted line ("none — good"), not as a
-  blank box.
-- `/api/health` returns `{"ok": true}` — use it only for a connection dot.
-
-## 5. Files to create / change
-
-```
-src/spool/web/
-├── index.html        # shell: header, nav, <main>, <script type=module src="./app.js">
-├── app.js            # ES module: fetch + route + render (split into small pure functions)
-├── styles.css        # tokens + layout + tables + responsive; no imports except local
-└── icons.svg         # (optional) inline sprite, monochrome, currentColor
-```
-
-`src/spool/dashboard.py` changes:
-
-- Resolve `WEB_DIR = Path(__file__).resolve().parent / "web"`.
-- `GET /` → `web/index.html`; `GET /app.js`, `/styles.css`, `/icons.svg` → from
-  `WEB_DIR` (also accept `/assets/<name>` and any `<name>.<ext>` that resolves
-  inside `WEB_DIR`).
-- **Path traversal guard**: resolve the requested path and verify it is inside
-  `WEB_DIR` (`Path.is_relative_to`) → `404` otherwise. Reject `..`, absolute
-  paths, and symlink escapes.
-- Correct `Content-Type` for `.html`, `.js` (`text/javascript; charset=utf-8`),
-  `.css`, `.svg`, `.json`, `.woff2` (mime map inline, no `mimetypes` guessing
-  needed but you may use it as a base).
-- `Cache-Control: no-store` for `index.html`; `max-age=300` for the rest.
-- **Keep a fallback**: if `WEB_DIR` is missing (e.g. a wheel built without
-  assets), serve a tiny inline HTML page that still fetches `/api/data` and
-  prints the JSON, so the tool never becomes a blank 500. Keep it under ~15 lines.
-- Keep `--once`, `--days`, `--host`, `--port`, route names, and exit behaviour.
-- Delete the old inline `INDEX_HTML` (or reduce it to that small fallback) —
-  no dead duplication of the real UI.
-
-`pyproject.toml`: ensure assets are packaged in the wheel, e.g.
-
-```toml
-[tool.hatch.build.targets.wheel]
-packages = ["src/spool"]
-# hatchling includes non-Python files inside the package by default (git-aware);
-# add `include`/`force-include` only if you verify they are missing.
-```
-
-Verify packaging for real (see §7) rather than assuming.
-
-## 6. UI requirements
-
-**Structure** — a 7-tab layout mirroring `spool-tui` (parity matters: same names,
-same order), reachable by click and by number keys:
-
-| # | Tab | Must contain |
-| :-- | :--- | :--- |
-| 1 | Overview | KPI strip (due, new, cards, drafts, leeches, doctor fail, lint err/warn), retention-vs-target for top 12 decks, doctor summary, 7-day forecast, "what to do next" line derived from the data (e.g. "2 decks under target · 694 lint errors · 0 drafts ready") |
-| 2 | Decks | All loaded decks, **sortable** by retention / reviews / due / deck name, filter box, per-row bar + delta-vs-target, "showing N of M" |
-| 3 | Forecast | 7-day table + inline-SVG bar chart (reviews vs new, stacked or paired), total workload minutes, worst day highlighted |
-| 4 | Leeches | Leech table (deck, lapses, tags, preview, copyable `note_id`), retention alerts table, suggested command `spool leech-doctor` as copy text |
-| 5 | Drafts | Counts (drafts / approved / approved-unsynced / files), table of `drafts.top` with filename + `#index`, note that approval happens via `spool-triage` |
-| 6 | Doctor | PASS/WARN/FAIL/SKIP counters, full results table with status glyph **and** colour, `detail` verbatim, `data` collapsed as JSON |
-| 7 | Lint | Counts, filter by severity and by rule, search box, table (severity, rule, file basename w/ full path in `title`, `#index`, message, evidence in monospace) |
-
-**Behaviour**
-
-- Hash routing: `#/overview`, `#/decks`, … — deep-linkable, back/forward works,
-  unknown hash → overview.
-- Poll `/api/data` every **10 s**, with ±1 s jitter; pause while
-  `document.hidden`; on error, exponential backoff (10 → 20 → 40 → 60 s cap) and
-  a stale badge showing data age ("stale 42 s").
-- Manual refresh: `r`. Also a visible refresh button that shows the age of the
-  last successful fetch.
-- Keyboard: `1`–`7` tabs, `Tab`/`Shift-Tab` cycle tabs, `/` focuses the filter,
-  `?` toggles a shortcuts overlay, `Esc` closes overlays.
-- Sorting/filtering state lives in the URL hash query (`#/decks?sort=ret&dir=desc&q=cvg`)
-  so views are shareable; keep it terse.
-- Numbers: thousand separators; percentages 1 decimal; times as `4.1 s` /
-  `41 min`; absolute paths shown as basename with full path in `title`.
-- `?days=` in the page URL must be forwarded to `/api/data?days=` (the server
-  already reads it), defaulting to 30.
-
-**Look & feel** — dark-first, terminal-adjacent, tuned to the current spool
-palette (keep these exact tokens as CSS custom properties so it matches Omarchy
-and the TUI):
-
-```css
---bg:#14110f; --panel:#1e1a17; --fg:#e8e2d9; --dim:#9a917f;
---accent:#e0a458; --bad:#e06c5b; --ok:#7fb069; --warn:#d9b44a; --line:#332c26;
-```
-
-Rules: monospace for numbers and file paths, sans for prose; 1 px hairlines;
-small radii (≤6 px); no shadows-on-hover theatrics; no gradients; no icon fonts.
-Light mode via `@media (prefers-color-scheme: light)` with an AA-contrast
-palette. Respect `prefers-reduced-motion` (the only animation allowed is the
-connection dot). Never signal status by colour alone — pair with a glyph/word
-(`PASS`, `WARN`, `✕`, `⚠`).
-
-**Accessibility**: real `<table>` markup with `<thead>`/`<th scope>`; buttons not
-divs; visible focus ring; `aria-live="polite"` on the refresh/age indicator;
-contrast ≥ 4.5:1 for body text.
-
-**Responsive**: down to 480 px — tables become stacked definition lists, KPI
-strip becomes 2 columns. No horizontal page scroll.
-
-**Budget**: total `web/` payload under 60 KB uncompressed, one HTML + one JS +
-one CSS request, zero render-blocking external resources, first paint before the
-first poll returns (skeletons/spinners with fixed heights, no layout shift).
-
-## 7. Tests you must add or update (`tests/test_dashboard.py`)
-
-Keep all existing tests passing; add:
-
-1. `GET /` returns 200, `text/html`, and the body contains `app.js` (i.e. assets
-   are served from `web/`, not the inline fallback).
-2. `GET /app.js` and `GET /styles.css` return 200 with correct content types.
-3. Path traversal: `GET /../dash_data.py`, `GET /%2e%2e/dashboard.py`, and an
-   absolute path all return 404 and leak no file contents.
-4. Static scan of `src/spool/web/*`: no `http://`, `https://`, `//cdn`,
-   `<script src=` pointing off-package, no `eval(`. (Keep loopback/rfc2606 URLs
-   out of the assets entirely; doctor `data.url` may contain `http://127.0.0.1`
-   at runtime, which is fine — the scan only covers committed asset files.)
-5. Payload-contract guard: render helper functions in `app.js` are not
-   runnable from Python, so instead assert that every top-level payload key the
-   frontend needs appears in the asset text (`generated_at`, `deck_retention`,
-   `retention_alerts`, `unsynced_approved`, `again_rate`, `est_minutes`,
-   `evidence`, …) — a cheap drift alarm when `dash_data.py` changes.
-6. Wheel packaging: build/scan the wheel file list (or, if a build backend is
-   unavailable, assert `WEB_DIR` exists next to `dashboard.py` and contains
-   `index.html`) so a missing asset cannot ship silently.
-
-## 8. Verification you must actually run and paste output for
+## 6. Verification (operator runs after you deliver)
 
 ```bash
-cd ~/projects/spool-<your worktree>
-python3 -m unittest discover -s tests -v 2>&1 | tail -20   # expect OK, ≥75 tests
-spool-tui --print --screen overview                        # TUI untouched, still renders
-spool-dashboard --port 8092 &
-curl -sI http://127.0.0.1:8092/ | head -3                  # 200 text/html
-curl -s  http://127.0.0.1:8092/api/data | head -c 200
-curl -sI http://127.0.0.1:8092/app.js | head -3
-curl -s "http://127.0.0.1:8092/../pyproject.toml"        # must 404/400, no file
+cd ~/projects/spool
+python3 -m unittest tests.test_dashboard -v     # glyph/brand contract tests must pass
+spool-dashboard                                 # open http://127.0.0.1:8090
+# check header logo + nav glyphs at 100% zoom, tab favicon,
+# then toggle OS dark/light (prefers-color-scheme) and re-check
 ```
 
-Then open it in a browser and confirm every tab renders with **live** data and
-that killing Anki degrades gracefully (sections show error chips, page stays
-usable) — that is the D-11 degradation contract, visually verified.
+## 7. How to deliver
 
-`spool` commands are symlinks from `./scripts/install-bin.sh`; re-run it after
-changing entry points (you should not need to).
-
-## 9. Report, per AGENTS.md
-
-This repo requires four deliverables for every unit of work — follow them
-exactly (see `AGENTS.md` "After finishing any task"):
-
-1. commit on branch `task/DASH-002` in worktree `../spool-DASH-002`, message
-   `feat(DASH-002): web asset bundle for spool-dashboard`, plus patch commit;
-2. `patch/DASH-002-claude-web-assets.patch` (`git diff HEAD~1`);
-3. `docs/reports/DASH-002-claude-web-assets.md` — Summary / Implementation /
-   Verification / **verbatim** `git diff` (include index lines; no retyping) /
-   Notes for APC AI; validate with
-   `python3 scripts/validate-report.py docs/reports/DASH-002-claude-web-assets.md --require-patch`;
-4. `docs/tasks/status.md` row `DASH-002` → `needs-review` linking the report,
-   and a decision entry under reserved ID **D-12** (self-assigned if unused;
-   note it is not APC-reserved).
-
-## 10. Explicit non-goals
-
-- No login, no remote access, no write endpoints, no WebSocket/SSE (polling is
-  the contract; if you think SSE is worth it, propose it — do not ship it).
-- No charts library, no framework, no TypeScript, no CSS preprocessor.
-- No changes to `dash_data.py`, `tui.py`, the `/api/*` shapes, the CLI names, or
-  the port default.
-- No "landing page", no onboarding tour, no theme switcher beyond light/dark
-  media query.
-- Do not add a `web/dist/` or generated artefacts; the committed files are the
-  shipped files.
-
----
-
-## Inputs (what to attach if you are not reading the repo directly)
-
-| Priority | File | Why |
-| :--- | :--- | :--- |
-| Required | `src/spool/dashboard.py` | the file you modify; contains the current inline UI you are replacing |
-| Required | this prompt | payload contract + constraints |
-| Recommended | `src/spool/dash_data.py` | authoritative aggregation code (what can degrade, and how) |
-| Recommended | `src/spool/tui.py` | view parity reference (names, columns, ordering) |
-| Recommended | `tests/test_dashboard.py` | fixture DB + server test patterns you must extend |
-| Recommended | `AGENTS.md` | worktree/report/patch/decision rules |
-| Optional | a live `/api/data` dump: `curl -s http://127.0.0.1:8090/api/data > payload.json` | real magnitudes and edge cases (contains personal deck names — scrub or skip; §4 already gives you the full shape) |
-| Optional | `docs/guide/USER-GUIDE.md` | where docs rows must be updated |
-| Optional | `docs/specs/phase4-core-architecture.md` | module map / architectural invariants |
-
-You do **not** need `loom`'s dashboard for this: it is a Svelte + Vite + Tailwind
-build (FastAPI + `web/dist`), which violates spool's zero-dependency and
-no-build constraints. The only thing worth borrowing is its information density.
+Return each file as **complete SVG source** (not a diff — the placeholders are
+throwaway). The operator drops them into `src/spool/web/assets/brand/`, runs the
+verification above, and commits. If you have repo access, work on branch
+`task/DASH-002` in worktree `../spool-DASH-002` and follow the AGENTS.md four
+deliverables (report `docs/reports/DASH-002-claude-brand-graphics.md`, decision
+**D-12** in `docs/decisions/decision-log.md`).
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index c8597fb..cbed22a 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -68,7 +68,8 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
 | OPS-001 | Merge-readiness verification + `spool-due` core migration + packaging guards | `done` | `src/spool/due.py` (spool-due, NO anki-due alias — installer must not clobber legacy file), `tests/test_packaging.py` guards (entrypoints↔installer↔hub↔bundle), pull live-timeout fix (52s bulk fetch OK), bundle profile completed with all modules; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-001-vibe-merge-readiness-spool-due.md) |
 | DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
-| DASH-002 | Real web asset bundle for `spool-dashboard` (`src/spool/web/`, no build step) | `open` | Prompt ready for the asset agent: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — frozen payload contract, 7-tab parity with the TUI, static handler + traversal guard, asset tests; decision slot **D-12**; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-vibe-asset-prompt.md) |
+| DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `open` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-vibe-asset-prompt.md) |
+| DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 28f8e52..2892541 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -63,6 +63,16 @@ PROFILE_DEV=(
   src/spool/dash_data.py
   src/spool/dashboard.py
   src/spool/tui.py
+  src/spool/web/index.html
+  src/spool/web/app.js
+  src/spool/web/styles.css
+  src/spool/web/assets/brand/logo-dark.svg
+  src/spool/web/assets/brand/logo-light.svg
+  src/spool/web/assets/brand/favicon-dark.svg
+  src/spool/web/assets/brand/favicon-light.svg
+  src/spool/web/assets/brand/icon-dark.svg
+  src/spool/web/assets/brand/icon-light.svg
+  src/spool/web/assets/brand/glyphs.svg
   docs/specs/phase4-core-architecture.md
   config/study-profiles.json
   config/deck-assignments.json
diff --git a/src/spool/dashboard.py b/src/spool/dashboard.py
index 5cdf886..24ed730 100755
--- a/src/spool/dashboard.py
+++ b/src/spool/dashboard.py
@@ -2,11 +2,12 @@
 """
 dashboard.py - `spool-dashboard`: single-port web dashboard for spool.
 
-Zero-dependency (stdlib http.server) counterpart of loom's web dashboard:
-serves one inline-HTML page on 127.0.0.1:8090 plus a JSON API (`/api/data`)
-backed by dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
-The page polls /api/data every 10s; all assets are inline so the server is a
-single file — a web/ asset dir can be layered on later without changing routes.
+Zero-dependency (stdlib http.server) counterpart of loom's web dashboard.
+Serves the static frontend from `web/` next to this file (index.html, app.js,
+styles.css, assets/brand/*) plus a JSON API (`/api/data`) backed by
+dash_data.collect_dashboard (nudge + stats + doctor + lint + drafts).
+The page polls /api/data every 10s. If `web/` is missing (e.g. a wheel built
+without assets) a tiny inline fallback still exposes the JSON API.
 """
 
 from __future__ import annotations
@@ -21,76 +22,36 @@ if _SRC_ROOT not in _sys.path:
 import argparse
 import json
 import sys
-import threading
 from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
 from typing import Any, Dict, Optional
+from urllib.parse import unquote, urlsplit
 
 from spool.core.paths import default_paths
 from spool.dash_data import build_gateway, collect_dashboard
 
 DEFAULT_PORT = 8090
 
-INDEX_HTML = """<!doctype html>
-<html lang="en"><head><meta charset="utf-8">
-<meta name="viewport" content="width=device-width,initial-scale=1">
-<title>spool dashboard</title>
-<style>
-:root{--bg:#14110f;--panel:#1e1a17;--fg:#e8e2d9;--dim:#9a917f;--accent:#e0a458;--bad:#e06c5b;--ok:#7fb069;--warn:#d9b44a;--line:#332c26}
-*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 ui-monospace,Menlo,monospace}
-header{display:flex;gap:16px;align-items:baseline;padding:10px 16px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg)}
-header b{color:var(--accent)}header .src{color:var(--dim);font-size:12px}
-nav{display:flex;gap:4px;padding:8px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
-nav button{background:var(--panel);color:var(--dim);border:1px solid var(--line);padding:4px 12px;cursor:pointer;font:inherit;border-radius:4px}
-nav button.on{color:var(--fg);border-color:var(--accent)}
-main{padding:16px;max-width:1200px}
-.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:16px}
-.kpi{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px}
-.kpi .v{font-size:24px;color:var(--accent)}.kpi .k{color:var(--dim);font-size:12px}
-table{border-collapse:collapse;width:100%;margin-bottom:16px}
-th,td{text-align:left;padding:4px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
-th{color:var(--dim);font-weight:normal;font-size:12px}
-td.num,th.num{text-align:right}
-.pill{display:inline-block;padding:0 8px;border-radius:10px;font-size:12px}
-.pass,.ok{color:var(--ok)}.warn{color:var(--warn)}.fail,.error{color:var(--bad)}.skip,.info{color:var(--dim)}
-.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;min-width:80px}
-.bar>i{display:block;height:100%;background:var(--accent)}
-.muted{color:var(--dim)}h2{font-size:15px;color:var(--accent);margin:18px 0 8px}
-#err{color:var(--bad);padding:8px 16px;display:none}
-</style></head><body>
-<header><b>◈ spool</b><span id="src" class="src"></span><span id="ts" class="src"></span></header>
-<nav id="tabs"></nav><main id="view"></main><div id="err"></div>
-<script>
-const TABS=[["overview","Overview"],["decks","Decks"],["forecast","Forecast"],["leeches","Leeches"],["drafts","Drafts"],["doctor","Doctor"],["lint","Lint"]];
-let data=null,tab="overview";
-const $=id=>document.getElementById(id);
-function esc(s){return String(s??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
-function pct(x){return x==null?"-":(x*100).toFixed(1)+"%"}
-function renderTabs(){const n=$("tabs");n.innerHTML="";for(const[id,label]of TABS){const b=document.createElement("button");b.textContent=label;b.className=id===tab?"on":"";b.onclick=()=>{tab=id;renderTabs();render()};n.appendChild(b)}}
-function kpi(k,v){return `<div class="kpi"><div class="v">${v}</div><div class="k">${k}</div></div>`}
-function render(){
- if(!data)return;const v=$("view");const d=data;
- $("src").textContent=`source: ${d.source} · scheduler: ${d.scheduler}`;
- $("ts").textContent=new Date(d.generated_at*1000).toLocaleTimeString();
- if(tab==="overview"){
-  const n=d.nudge||{},s=d.stats||{},dr=d.drafts||{},dc=(d.doctor&&d.doctor.counts)||{},li=(d.lint&&d.lint.counts)||{};
-  v.innerHTML=`<div class="kpis">`+kpi("due now",n.due??"-")+kpi("new",s.new_now??"-")+kpi("cards",s.total_cards??"-")+kpi("drafts",dr.drafts??0)+kpi("leeches",(n.leeches||[]).length)+kpi("doctor fail",dc.fail??0)+kpi("lint err/warn",(li.error??0)+"/"+(li.warn??0))+`</div>`
-   +`<h2>retention vs tier target (top decks by reviews)</h2>`+deckTable((s.deck_retention||[]).slice(0,12))
-   +`<h2>doctor</h2>`+doctorTable(d.doctor)
-   +`<h2>forecast</h2>`+forecastTable(s.forecast||[]);
- }else if(tab==="decks"){v.innerHTML=`<h2>all decks (${d.stats.deck_retention_total??"?"})</h2>`+deckTable(d.stats.deck_retention||[])}
- else if(tab==="forecast"){v.innerHTML=`<h2>workload forecast</h2>`+forecastTable(d.stats.forecast||[])}
- else if(tab==="leeches"){const l=(d.nudge&&d.nudge.leeches)||[];v.innerHTML=`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><h2>retention alerts</h2>`+alertsTable(d.nudge.retention_alerts||[])}
- else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(x.file.split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via anki-triage · sync via anki-sync-md</p>`}
- else if(tab==="doctor"){v.innerHTML=`<h2>health checks</h2>`+doctorTable(d.doctor)}
- else if(tab==="lint"){const li=d.lint||{};v.innerHTML=`<h2>lint: ${li.counts.error??0} errors · ${li.counts.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${x.severity}">${x.severity.toUpperCase()}</td><td>${x.rule}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
+WEB_DIR = _Path(__file__).resolve().parent / "web"
+
+MIME = {
+    ".html": "text/html; charset=utf-8",
+    ".js": "text/javascript; charset=utf-8",
+    ".css": "text/css; charset=utf-8",
+    ".svg": "image/svg+xml",
+    ".png": "image/png",
+    ".ico": "image/x-icon",
+    ".json": "application/json; charset=utf-8",
+    ".woff2": "font/woff2",
+    ".txt": "text/plain; charset=utf-8",
 }
-function deckTable(rows){return `<table><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th></th><th class="num">again</th><th class="num">due</th></tr>`+rows.map(r=>{const diff=r.target_retention!=null&&r.reviews>=20?r.retention-r.target_retention:null;const cls=diff==null?"":diff<-0.05?"fail":diff>0.02?"ok":"";return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(r.tier??"")}</td><td class="num">${r.target_retention!=null?pct(r.target_retention):"-"}</td><td class="num">${r.reviews}</td><td class="num ${cls}">${r.reviews?pct(r.retention):"-"}</td><td><div class="bar"><i style="width:${r.reviews?Math.round(r.retention*100):0}%"></i></div></td><td class="num">${r.reviews?pct(r.again_rate):"-"}</td><td class="num">${r.due_now}</td></tr>`}).join("")+`</table>`}
-function forecastTable(fc){return `<table><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th></th></tr>`+fc.map(f=>{const mx=Math.max(...fc.map(x=>x.due_reviews+x.due_new),1);return `<tr><td>${f.day_offset===0?"today":"+"+f.day_offset+"d"}</td><td class="num">${f.due_reviews}</td><td class="num">${f.due_new}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round((f.due_reviews+f.due_new)/mx*100)}%"></i></div></td></tr>`}).join("")+`</table>`}
-function alertsTable(al){if(!al.length)return `<p class="muted">none</p>`;return `<table><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr>`+al.map(a=>`<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${a.reviews}</td></tr>`).join("")+`</table>`}
-function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${r.status}">${r.status.toUpperCase()}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
-async function poll(){try{const r=await fetch("/api/data?days="+(new URLSearchParams(location.search).get("days")||30));data=await r.json();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}setTimeout(poll,10000)}
-renderTabs();poll();
-</script></body></html>"""
+
+# Last-resort page when web/ assets are absent: still functional (raw JSON).
+FALLBACK_HTML = """<!doctype html><meta charset="utf-8"><title>spool dashboard</title>
+<body style="background:#14110f;color:#e8e2d9;font:14px monospace">
+<p>spool dashboard — web/ assets missing, showing raw <code>/api/data</code>:</p>
+<pre id="o">loading…</pre>
+<script>fetch("/api/data").then(r=>r.json()).then(d=>{document.getElementById("o").textContent=JSON.stringify(d,null,1)}).catch(e=>{document.getElementById("o").textContent=String(e)})</script>
+</body>"""
 
 
 def make_handler(days: int):
@@ -106,21 +67,40 @@ def make_handler(days: int):
             self.end_headers()
             self.wfile.write(body)
 
+        def _file(self, body: bytes, ctype: str, no_store: bool) -> None:
+            self.send_response(200)
+            self.send_header("Content-Type", ctype)
+            self.send_header("Content-Length", str(len(body)))
+            self.send_header("Cache-Control", "no-store" if no_store else "max-age=300")
+            self.end_headers()
+            self.wfile.write(body)
+
+        def _serve_web(self, rel: str) -> None:
+            """Serve a file from WEB_DIR with path-traversal guard; 404 otherwise."""
+            rel = unquote(rel).lstrip("/")
+            if rel == "index.html" and not WEB_DIR.is_dir():
+                self._file(FALLBACK_HTML.encode("utf-8"), MIME[".html"], no_store=True)
+                return
+            candidate = (WEB_DIR / rel).resolve()
+            if not candidate.is_relative_to(WEB_DIR.resolve()) or not candidate.is_file():
+                self._json({"error": "not found"}, 404)
+                return
+            ctype = MIME.get(candidate.suffix.lower(), "application/octet-stream")
+            self._file(candidate.read_bytes(), ctype, no_store=candidate.suffix.lower() == ".html")
+
         def do_GET(self) -> None:
-            if self.path == "/" or self.path.startswith("/index"):
-                body = INDEX_HTML.encode("utf-8")
-                self.send_response(200)
-                self.send_header("Content-Type", "text/html; charset=utf-8")
-                self.send_header("Content-Length", str(len(body)))
-                self.end_headers()
-                self.wfile.write(body)
-            elif self.path.startswith("/api/health"):
+            path = urlsplit(self.path).path
+            if path in ("/", "/index.html"):
+                self._serve_web("index.html")
+            elif path == "/favicon.ico":
+                self._serve_web("assets/brand/favicon-dark.svg")
+            elif path.startswith("/api/health"):
                 self._json({"ok": True})
-            elif self.path.startswith("/api/data"):
+            elif path.startswith("/api/data"):
                 gw = build_gateway()
                 self._json(collect_dashboard(gw, default_paths(), days=days))
             else:
-                self._json({"error": "not found"}, 404)
+                self._serve_web(path)
 
     return Handler
 
@@ -133,7 +113,7 @@ def build_parser() -> argparse.ArgumentParser:
     p.add_argument("--host", default="127.0.0.1")
     p.add_argument("--port", type=int, default=DEFAULT_PORT)
     p.add_argument("--days", type=int, default=30, help="revlog window for stats (default 30)")
-    p.add_argument("--once", action="store_true", help="serve one /api/data request then exit (testing)")
+    p.add_argument("--once", action="store_true", help="serve one request then exit (testing)")
     return p
 
 
diff --git a/src/spool/tui.py b/src/spool/tui.py
index 1e76424..277e074 100755
--- a/src/spool/tui.py
+++ b/src/spool/tui.py
@@ -99,6 +99,8 @@ def render_leech_rows(leeches: List[Dict[str, Any]], alerts: List[Dict[str, Any]
     out += ["", "retention alerts:"]
     for a in alerts:
         out.append(f"  {str(a.get('deck', ''))[:44]:<44} ret={_pct(a.get('retention'))} target={_pct(a.get('target'))} ({a.get('reviews')} reviews)")
+    out += ["", "  leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5)",
+            "  diagnose & repair — split / re-cue / contrast card / dual-coding / delete: spool-leech-doctor"]
     return out
 
 
diff --git a/src/spool/web/app.js b/src/spool/web/app.js
new file mode 100644
index 0000000..4571052
--- /dev/null
+++ b/src/spool/web/app.js
@@ -0,0 +1,31 @@
+const TABS=[["overview","Overview","i-overview"],["decks","Decks","i-decks"],["forecast","Forecast","i-forecast"],["leeches","Leeches","i-leeches"],["drafts","Drafts","i-drafts"],["doctor","Doctor","i-doctor"],["lint","Lint","i-lint"]];
+let data=null,tab="overview";
+const $=id=>document.getElementById(id);
+function esc(s){return String(s??"").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]))}
+function pct(x){return x==null?"-":(x*100).toFixed(1)+"%"}
+function glyph(id){return `<svg class="gi" aria-hidden="true"><use href="/assets/brand/glyphs.svg#${id}"/></svg>`}
+function renderTabs(){const n=$("tabs");n.innerHTML="";for(const[id,label,icon]of TABS){const b=document.createElement("button");b.innerHTML=glyph(icon)+esc(label);b.className=id===tab?"on":"";b.onclick=()=>{tab=id;renderTabs();render()};n.appendChild(b)}}
+function kpi(k,v){return `<div class="kpi"><div class="v">${v}</div><div class="k">${k}</div></div>`}
+function render(){
+ if(!data)return;const v=$("view");const d=data;
+ $("src").textContent=`source: ${d.source} · scheduler: ${d.scheduler}`;
+ $("ts").textContent=new Date(d.generated_at*1000).toLocaleTimeString();
+ if(tab==="overview"){
+  const n=d.nudge||{},s=d.stats||{},dr=d.drafts||{},dc=(d.doctor&&d.doctor.counts)||{},li=(d.lint&&d.lint.counts)||{};
+  v.innerHTML=`<div class="kpis">`+kpi("due now",n.due??"-")+kpi("new",s.new_now??"-")+kpi("cards",s.total_cards??"-")+kpi("drafts",dr.drafts??0)+kpi("leeches",(n.leeches||[]).length)+kpi("doctor fail",dc.fail??0)+kpi("lint err/warn",(li.error??0)+"/"+(li.warn??0))+`</div>`
+   +`<h2>retention vs tier target (top decks by reviews)</h2>`+deckTable((s.deck_retention||[]).slice(0,12))
+   +`<h2>doctor</h2>`+doctorTable(d.doctor)
+   +`<h2>forecast</h2>`+forecastTable(s.forecast||[]);
+ }else if(tab==="decks"){v.innerHTML=`<h2>all decks (${d.stats.deck_retention_total??"?"})</h2>`+deckTable(d.stats.deck_retention||[])}
+ else if(tab==="forecast"){v.innerHTML=`<h2>workload forecast</h2>`+forecastTable(d.stats.forecast||[])}
+ else if(tab==="leeches"){const l=(d.nudge&&d.nudge.leeches)||[];v.innerHTML=`<h2>leech hotspots (${l.length})</h2><table><tr><th>note</th><th>deck</th><th class="num">lapses</th><th>preview</th></tr>`+l.map(x=>`<tr><td class="num">${x.note_id}</td><td>${esc(x.deck)}</td><td class="num">${x.lapses}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">leech = card-design/comprehension bug, not learner failure (LEARNING-CONSTITUTION Law 5) — diagnose &amp; repair (split · re-cue · contrast card · dual-coding · delete) via spool-leech-doctor</p><h2>retention alerts</h2>`+alertsTable(d.nudge.retention_alerts||[])}
+ else if(tab==="drafts"){const dr=d.drafts||{};v.innerHTML=`<h2>draft backlog: ${dr.drafts??0} drafts · ${dr.unsynced_approved??0} approved-unsynced · ${dr.files??0} files</h2><table><tr><th>file</th><th>#</th><th>deck</th><th>preview</th></tr>`+(dr.top||[]).map(x=>`<tr><td>${esc(x.file.split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.deck)}</td><td>${esc(x.preview)}</td></tr>`).join("")+`</table><p class="muted">approve via spool-triage · sync via spool-sync-md</p>`}
+ else if(tab==="doctor"){v.innerHTML=`<h2>health checks</h2>`+doctorTable(d.doctor)}
+ else if(tab==="lint"){const li=d.lint||{};v.innerHTML=`<h2>lint: ${li.counts.error??0} errors · ${li.counts.warn??0} warns over ${li.cards??0} cards</h2><table><tr><th>sev</th><th>rule</th><th>file</th><th>#</th><th>message</th></tr>`+(li.top||[]).map(x=>`<tr><td class="${x.severity}">${x.severity.toUpperCase()}</td><td>${x.rule}</td><td>${esc((x.file||"").split("/").pop())}</td><td>${x.index+1}</td><td>${esc(x.message)}</td></tr>`).join("")+`</table>`}
+}
+function deckTable(rows){return `<table><tr><th>deck</th><th>tier</th><th class="num">target</th><th class="num">reviews</th><th class="num">retention</th><th></th><th class="num">again</th><th class="num">due</th></tr>`+rows.map(r=>{const diff=r.target_retention!=null&&r.reviews>=20?r.retention-r.target_retention:null;const cls=diff==null?"":diff<-0.05?"fail":diff>0.02?"ok":"";return `<tr><td>${esc(r.deck)}</td><td class="muted">${esc(r.tier??"")}</td><td class="num">${r.target_retention!=null?pct(r.target_retention):"-"}</td><td class="num">${r.reviews}</td><td class="num ${cls}">${r.reviews?pct(r.retention):"-"}</td><td><div class="bar"><i style="width:${r.reviews?Math.round(r.retention*100):0}%"></i></div></td><td class="num">${r.reviews?pct(r.again_rate):"-"}</td><td class="num">${r.due_now}</td></tr>`}).join("")+`</table>`}
+function forecastTable(fc){return `<table><tr><th>day</th><th class="num">reviews</th><th class="num">new</th><th class="num">est min</th><th></th></tr>`+fc.map(f=>{const mx=Math.max(...fc.map(x=>x.due_reviews+x.due_new),1);return `<tr><td>${f.day_offset===0?"today":"+"+f.day_offset+"d"}</td><td class="num">${f.due_reviews}</td><td class="num">${f.due_new}</td><td class="num">${Math.round(f.est_minutes)}</td><td><div class="bar"><i style="width:${Math.round((f.due_reviews+f.due_new)/mx*100)}%"></i></div></td></tr>`}).join("")+`</table>`}
+function alertsTable(al){if(!al.length)return `<p class="muted">none — good</p>`;return `<table><tr><th>deck</th><th class="num">retention</th><th class="num">target</th><th class="num">reviews</th></tr>`+al.map(a=>`<tr><td>${esc(a.deck)}</td><td class="num fail">${pct(a.retention)}</td><td class="num">${pct(a.target)}</td><td class="num">${a.reviews}</td></tr>`).join("")+`</table>`}
+function doctorTable(doc){if(!doc||!doc.results)return `<p class="muted">unavailable</p>`;const c=doc.counts||{};return `<p class="muted">PASS ${c.pass??0} · WARN ${c.warn??0} · FAIL ${c.fail??0} · SKIP ${c.skip??0}</p><table><tr><th>status</th><th>check</th><th>detail</th></tr>`+doc.results.map(r=>`<tr><td class="${r.status}">${glyph("i-"+r.status)}${r.status.toUpperCase()}</td><td>${esc(r.check_id)}</td><td>${esc(r.detail)}</td></tr>`).join("")+`</table>`}
+async function poll(){try{const r=await fetch("/api/data?days="+(new URLSearchParams(location.search).get("days")||30));data=await r.json();$("err").style.display="none";render()}catch(e){$("err").style.display="block";$("err").textContent="fetch failed: "+e}setTimeout(poll,10000)}
+renderTabs();poll();
diff --git a/src/spool/web/assets/brand/favicon-dark.svg b/src/spool/web/assets/brand/favicon-dark.svg
new file mode 100644
index 0000000..2d32890
--- /dev/null
+++ b/src/spool/web/assets/brand/favicon-dark.svg
@@ -0,0 +1,6 @@
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool">
+  <!-- PLACEHOLDER — replace with final favicon art -->
+  <rect width="32" height="32" rx="7" fill="#14110f"/>
+  <path d="M16 6 L26 16 L16 26 L6 16 Z" fill="none" stroke="#e0a458" stroke-width="2.4"/>
+  <circle cx="16" cy="16" r="3" fill="#e8e2d9"/>
+</svg>
diff --git a/src/spool/web/assets/brand/favicon-light.svg b/src/spool/web/assets/brand/favicon-light.svg
new file mode 100644
index 0000000..31ac3a0
--- /dev/null
+++ b/src/spool/web/assets/brand/favicon-light.svg
@@ -0,0 +1,6 @@
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool">
+  <!-- PLACEHOLDER (light variant) — replace with final favicon art -->
+  <rect width="32" height="32" rx="7" fill="#fbf8f1"/>
+  <path d="M16 6 L26 16 L16 26 L6 16 Z" fill="none" stroke="#b45309" stroke-width="2.4"/>
+  <circle cx="16" cy="16" r="3" fill="#14110f"/>
+</svg>
diff --git a/src/spool/web/assets/brand/glyphs.svg b/src/spool/web/assets/brand/glyphs.svg
new file mode 100644
index 0000000..9d3cfcc
--- /dev/null
+++ b/src/spool/web/assets/brand/glyphs.svg
@@ -0,0 +1,18 @@
+<svg xmlns="http://www.w3.org/2000/svg" style="display:none">
+  <!-- PLACEHOLDER glyph sprite. Contract: 24x24 viewBox, stroke=currentColor, fill=none,
+       stroke-width 1.8, round caps. IDs below are referenced from app.js — keep them.
+       Replace artwork per docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md -->
+  <symbol id="i-overview" viewBox="0 0 24 24"><rect x="3.5" y="3.5" width="7" height="7" rx="1"/><rect x="13.5" y="3.5" width="7" height="7" rx="1"/><rect x="3.5" y="13.5" width="7" height="7" rx="1"/><rect x="13.5" y="13.5" width="7" height="7" rx="1"/></symbol>
+  <symbol id="i-decks" viewBox="0 0 24 24"><path d="M12 3 L21 8 L12 13 L3 8 Z"/><path d="M3 12.5 L12 17.5 L21 12.5"/><path d="M3 17 L12 22 L21 17"/></symbol>
+  <symbol id="i-forecast" viewBox="0 0 24 24"><path d="M4 20 H20"/><path d="M7 20 V13"/><path d="M12 20 V7"/><path d="M17 20 V15"/></symbol>
+  <symbol id="i-leeches" viewBox="0 0 24 24"><path d="M12 3 C12 3 5 10.5 5 15 a7 7 0 0 0 14 0 C19 10.5 12 3 12 3 Z"/></symbol>
+  <symbol id="i-drafts" viewBox="0 0 24 24"><path d="M6 3 H14 L18 7 V21 H6 Z"/><path d="M14 3 V7 H18"/><path d="M9 12 H15"/><path d="M9 16 H15"/></symbol>
+  <symbol id="i-doctor" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 8 V16"/><path d="M8 12 H16"/></symbol>
+  <symbol id="i-lint" viewBox="0 0 24 24"><path d="M12 4 L21 19.5 H3 Z"/><path d="M12 10 V14"/><path d="M12 16.8 v0.01"/></symbol>
+  <symbol id="i-pass" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M8 12.5 L11 15.5 L16 9"/></symbol>
+  <symbol id="i-warn" viewBox="0 0 24 24"><path d="M12 4 L21 19.5 H3 Z"/><path d="M12 9.5 V13.5"/><path d="M12 16.8 v0.01"/></symbol>
+  <symbol id="i-fail" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M9 9 L15 15"/><path d="M15 9 L9 15"/></symbol>
+  <symbol id="i-info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 11 V16"/><path d="M12 7.8 v0.01"/></symbol>
+  <symbol id="i-skip" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M8 12 H16"/></symbol>
+  <symbol id="i-dot" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4" fill="currentColor" stroke="none"/></symbol>
+</svg>
diff --git a/src/spool/web/assets/brand/icon-dark.svg b/src/spool/web/assets/brand/icon-dark.svg
new file mode 100644
index 0000000..424c1e1
--- /dev/null
+++ b/src/spool/web/assets/brand/icon-dark.svg
@@ -0,0 +1,6 @@
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool">
+  <!-- PLACEHOLDER — replace with final app icon (512x512, also used as apple-touch-icon) -->
+  <rect width="512" height="512" rx="112" fill="#14110f"/>
+  <path d="M256 96 L416 256 L256 416 L96 256 Z" fill="none" stroke="#e0a458" stroke-width="40"/>
+  <circle cx="256" cy="256" r="48" fill="#e8e2d9"/>
+</svg>
diff --git a/src/spool/web/assets/brand/icon-light.svg b/src/spool/web/assets/brand/icon-light.svg
new file mode 100644
index 0000000..0ae0442
--- /dev/null
+++ b/src/spool/web/assets/brand/icon-light.svg
@@ -0,0 +1,6 @@
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool">
+  <!-- PLACEHOLDER (light variant) — replace with final app icon -->
+  <rect width="512" height="512" rx="112" fill="#fbf8f1"/>
+  <path d="M256 96 L416 256 L256 416 L96 256 Z" fill="none" stroke="#b45309" stroke-width="40"/>
+  <circle cx="256" cy="256" r="48" fill="#14110f"/>
+</svg>
diff --git a/src/spool/web/assets/brand/logo-dark.svg b/src/spool/web/assets/brand/logo-dark.svg
new file mode 100644
index 0000000..1bed3d6
--- /dev/null
+++ b/src/spool/web/assets/brand/logo-dark.svg
@@ -0,0 +1,6 @@
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool">
+  <!-- PLACEHOLDER mark — replace with final brand artwork (see docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) -->
+  <path d="M16 5 L27 16 L16 27 L5 16 Z" fill="none" stroke="#e0a458" stroke-width="2.6"/>
+  <circle cx="16" cy="16" r="3.2" fill="#e8e2d9"/>
+  <text x="36" y="22" font-family="ui-monospace,Menlo,monospace" font-size="18" letter-spacing="1" fill="#e8e2d9">spool</text>
+</svg>
diff --git a/src/spool/web/assets/brand/logo-light.svg b/src/spool/web/assets/brand/logo-light.svg
new file mode 100644
index 0000000..38b4f17
--- /dev/null
+++ b/src/spool/web/assets/brand/logo-light.svg
@@ -0,0 +1,6 @@
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool">
+  <!-- PLACEHOLDER mark (light variant) — replace with final brand artwork (see docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) -->
+  <path d="M16 5 L27 16 L16 27 L5 16 Z" fill="none" stroke="#b45309" stroke-width="2.6"/>
+  <circle cx="16" cy="16" r="3.2" fill="#14110f"/>
+  <text x="36" y="22" font-family="ui-monospace,Menlo,monospace" font-size="18" letter-spacing="1" fill="#14110f">spool</text>
+</svg>
diff --git a/src/spool/web/index.html b/src/spool/web/index.html
new file mode 100644
index 0000000..5d61518
--- /dev/null
+++ b/src/spool/web/index.html
@@ -0,0 +1,13 @@
+<!doctype html>
+<html lang="en"><head><meta charset="utf-8">
+<meta name="viewport" content="width=device-width,initial-scale=1">
+<title>spool dashboard</title>
+<link rel="icon" type="image/svg+xml" href="/assets/brand/favicon-dark.svg" media="(prefers-color-scheme: dark)">
+<link rel="icon" type="image/svg+xml" href="/assets/brand/favicon-light.svg" media="(prefers-color-scheme: light)">
+<link rel="icon" type="image/svg+xml" href="/assets/brand/favicon-dark.svg">
+<link rel="stylesheet" href="/styles.css">
+</head><body>
+<header><picture><source srcset="/assets/brand/logo-light.svg" media="(prefers-color-scheme: light)"><img class="logo" src="/assets/brand/logo-dark.svg" alt="spool"></picture><span id="src" class="src"></span><span id="ts" class="src"></span></header>
+<nav id="tabs"></nav><main id="view"></main><div id="err"></div>
+<script type="module" src="/app.js"></script>
+</body></html>
diff --git a/src/spool/web/styles.css b/src/spool/web/styles.css
new file mode 100644
index 0000000..9c2bbfc
--- /dev/null
+++ b/src/spool/web/styles.css
@@ -0,0 +1,32 @@
+:root{--bg:#14110f;--panel:#1e1a17;--fg:#e8e2d9;--dim:#9a917f;--accent:#e0a458;--bad:#e06c5b;--ok:#7fb069;--warn:#d9b44a;--line:#332c26}
+*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 ui-monospace,Menlo,monospace}
+header{display:flex;gap:16px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg)}
+header img.logo{height:22px;width:auto;display:block}
+header .src{color:var(--dim);font-size:12px}
+nav{display:flex;gap:4px;padding:8px 16px;border-bottom:1px solid var(--line);flex-wrap:wrap}
+nav button{background:var(--panel);color:var(--dim);border:1px solid var(--line);padding:4px 12px;cursor:pointer;font:inherit;border-radius:4px;display:inline-flex;align-items:center;gap:6px}
+nav button.on{color:var(--fg);border-color:var(--accent)}
+.gi{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none}
+main{padding:16px;max-width:1200px}
+.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:16px}
+.kpi{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:10px 12px}
+.kpi .v{font-size:24px;color:var(--accent)}.kpi .k{color:var(--dim);font-size:12px}
+table{border-collapse:collapse;width:100%;margin-bottom:16px}
+th,td{text-align:left;padding:4px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
+th{color:var(--dim);font-weight:normal;font-size:12px}
+td.num,th.num{text-align:right}
+.pill{display:inline-block;padding:0 8px;border-radius:10px;font-size:12px}
+.pass,.ok{color:var(--ok)}.warn{color:var(--warn)}.fail,.error{color:var(--bad)}.skip,.info{color:var(--dim)}
+td .gi{width:12px;height:12px;vertical-align:-2px;margin-right:5px}
+.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;min-width:80px}
+.bar>i{display:block;height:100%;background:var(--accent)}
+.muted{color:var(--dim)}h2{font-size:15px;color:var(--accent);margin:18px 0 8px}
+#err{color:var(--bad);padding:8px 16px;display:none}
+@media (max-width:640px){
+  th,td{white-space:normal}
+  .kpis{grid-template-columns:repeat(2,1fr)}
+}
+/* light theme — mirrors loom's dashboard light palette (apps/dashboard/web/src/app.css) */
+@media (prefers-color-scheme: light){
+  :root{--bg:#f3eee4;--panel:#fbf8f1;--fg:#14110f;--dim:#6b6258;--accent:#b45309;--bad:#dc2626;--ok:#15803d;--warn:#b45309;--line:#cfc6b6}
+}
diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
index 91f57d1..938ce72 100644
--- a/tests/test_dashboard.py
+++ b/tests/test_dashboard.py
@@ -113,6 +113,11 @@ class DashDataTests(unittest.TestCase):
         self.assertIn("RET", decks)
         leeches = "\n".join(tui.render_view("leeches", d, 110))
         self.assertIn("101", leeches)
+        # LEARNING-CONSTITUTION alignment: leech framed as design bug + triage path; drafts gated behind human approval
+        self.assertIn("Law 5", leeches)
+        self.assertIn("spool-leech-doctor", leeches)
+        drafts = "\n".join(tui.render_view("drafts", d, 110))
+        self.assertIn("anki-triage", drafts)
 
     def test_tui_print_headless(self) -> None:
         buf = io.StringIO()
@@ -141,7 +146,10 @@ class DashboardServerTests(unittest.TestCase):
         with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=5) as r:
             html = r.read().decode()
         self.assertIn("spool dashboard", html)
-        self.assertIn("/api/data", html)
+        self.assertIn("/app.js", html)  # assets are external files now, not inline
+        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/app.js", timeout=5) as r:
+            js = r.read().decode()
+        self.assertIn("/api/data", js)
         with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=5) as r:
             self.assertEqual(json.loads(r.read().decode())["ok"], True)
         # /api/data uses default paths (real machine) — assert structure only
@@ -156,5 +164,102 @@ class DashboardServerTests(unittest.TestCase):
             self.assertEqual(e.code, 404)
 
 
+class WebAssetTests(unittest.TestCase):
+    """DASH-003: static web/ serving, traversal guard, asset hygiene, packaging."""
+
+    @classmethod
+    def setUpClass(cls) -> None:
+        cls.server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), dashboard.make_handler(30))
+        cls.port = cls.server.server_address[1]
+        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
+
+    @classmethod
+    def tearDownClass(cls) -> None:
+        cls.server.shutdown()
+        cls.server.server_close()
+
+    def _get(self, path: str):
+        return urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5)
+
+    def test_static_assets_served(self) -> None:
+        with self._get("/") as r:
+            html = r.read().decode()
+            self.assertEqual(r.status, 200)
+            self.assertIn("text/html", r.headers["Content-Type"])
+        self.assertIn("/styles.css", html)
+        self.assertIn("/assets/brand/logo-dark.svg", html)
+        self.assertIn("/assets/brand/favicon-light.svg", html)
+        with self._get("/styles.css") as r:
+            self.assertIn("text/css", r.headers["Content-Type"])
+            self.assertIn("--accent", r.read().decode())
+        with self._get("/app.js") as r:
+            self.assertIn("text/javascript", r.headers["Content-Type"])
+        with self._get("/assets/brand/logo-dark.svg") as r:
+            self.assertIn("image/svg+xml", r.headers["Content-Type"])
+        with self._get("/favicon.ico") as r:
+            self.assertIn("image/svg+xml", r.headers["Content-Type"])
+        with self._get("/assets/brand/glyphs.svg") as r:
+            self.assertIn("i-overview", r.read().decode())
+        with self._get("/assets/brand/icon-light.svg") as r:
+            self.assertIn("image/svg+xml", r.headers["Content-Type"])
+
+    def test_path_traversal_blocked(self) -> None:
+        import http.client
+        for raw in ("/../pyproject.toml", "/%2e%2e/pyproject.toml",
+                    "/assets/..%2f..%2fspool%2fdashboard.py", "/../../etc/passwd",
+                    "/assets/brand/../../../pyproject.toml"):
+            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
+            c.request("GET", raw)
+            r = c.getresponse()
+            body = r.read().decode(errors="replace")
+            c.close()
+            self.assertEqual(r.status, 404, raw)
+            self.assertNotIn("build-system", body)
+            self.assertNotIn("root:", body)
+
+    def test_no_remote_urls_in_assets(self) -> None:
+        web = dashboard.WEB_DIR
+        self.assertTrue(web.is_dir(), "web/ assets must ship next to dashboard.py")
+        for f in web.rglob("*"):
+            if not f.is_file():
+                continue
+            text = f.read_text(encoding="utf-8", errors="replace")
+            if f.suffix == ".svg":
+                # xmlns namespace is required and local; no external references allowed
+                self.assertNotRegex(text, r'(?:xlink:)?href\s*=\s*"https?://', str(f))
+                self.assertNotIn("<script", text, str(f))
+            else:
+                self.assertNotRegex(text, r'https?://', str(f))
+                self.assertNotIn("//cdn", text, str(f))
+                self.assertNotRegex(text, r'<script[^>]+src\s*=\s*"https?://', str(f))
+
+    def test_glyph_contract_and_payload_keys(self) -> None:
+        web = dashboard.WEB_DIR
+        appjs = (web / "app.js").read_text(encoding="utf-8")
+        glyphs = (web / "assets" / "brand" / "glyphs.svg").read_text(encoding="utf-8")
+        for icon in ("i-overview", "i-decks", "i-forecast", "i-leeches",
+                     "i-drafts", "i-doctor", "i-lint",
+                     "i-pass", "i-warn", "i-fail", "i-info", "i-skip"):
+            self.assertIn(f'id="{icon}"', glyphs, icon)
+            if icon.startswith("i-") and icon not in ("i-pass", "i-warn", "i-fail", "i-info", "i-skip"):
+                self.assertIn(icon, appjs, icon)
+        # drift alarm: payload keys the frontend renders must stay referenced
+        for key in ("deck_retention_total", "retention_alerts", "unsynced_approved",
+                    "again_rate", "est_minutes", "note_id", "check_id", "severity"):
+            self.assertIn(key, appjs, key)
+        # LEARNING-CONSTITUTION alignment pinned in the UI copy (read-only, human-gated)
+        self.assertIn("spool-leech-doctor", appjs)
+        self.assertIn("Law 5", appjs)
+        self.assertIn("spool-triage", appjs)
+
+    def test_brand_files_present(self) -> None:
+        brand = dashboard.WEB_DIR / "assets" / "brand"
+        for name in ("logo-dark.svg", "logo-light.svg", "favicon-dark.svg",
+                     "favicon-light.svg", "icon-dark.svg", "icon-light.svg", "glyphs.svg"):
+            self.assertTrue((brand / name).is_file(), name)
+        for name in ("index.html", "app.js", "styles.css"):
+            self.assertTrue((dashboard.WEB_DIR / name).is_file(), name)
+
+
 if __name__ == "__main__":
     unittest.main()

```

## Notes for APC AI

- DASH-002 remains `open` by design — it is now purely the **graphics** task for
  the design agent; the prompt lists the exact loom files to upload as style
  reference and the exact brand file/glyph contract pinned by tests.
- Decision **D-12** recorded (not APC-reserved; renumber at merge if needed).
- The placeholder brand SVGs are intentionally marked PLACEHOLDER inside the
  files; the designer replaces them without touching any code.
