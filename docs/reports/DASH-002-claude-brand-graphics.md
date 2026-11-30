# DASH-002 — brand graphics delivered by external designer, installed and verified

- **Task ID:** DASH-002
- **Agent:** claude (artwork, delivered via `artifacts/files.zip`) + vibe (install/verify)
- **Branch / worktree:** `task/DASH-002` @ `/home/lukexodus/projects/spool-DASH-002` (base master `648bb41`)
- **Commits:** `930a9a3` (implementation), `961c501` (patch export)
- **Patch:** `patch/DASH-002-claude-brand-graphics.patch`
- **Brief:** `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` (shipped to the designer inside `bundles/design-bundle-*.tar.gz`)

## Summary

The external designer (Claude) read the brief + bundle, studied loom's brand SVGs
and theme files, rendered candidates in headless Chromium at true sizes, and
delivered **9 files**: the 7 contract files (`logo|favicon|icon` dark+light pairs +
`glyphs.svg`) plus the optional `og-image.svg` and `brand-notes.md`. This commit
installs them into `src/spool/web/assets/brand/`, wires the two optional assets
into `index.html`, minifies the SVGs, and verifies the whole contract with the
test suite.

The mark is a **spool of thread**: two fg-colour flanges over a barrel wound with
slanted amber bands tucked under the flanges — loom's grammar (rounded bars, one
accent element) in spool's amber, with the outlined-stroke wordmark (no `<text>`,
no font dependence). Favicon uses a bolder 3-band cut for 16 px legibility.

## Implementation details (what vibe changed on top of the raw delivery)

- **Minification** (74,358 → 12,116 bytes total, inside the 40 KB brief budget):
  stripped XML comments and the `xmlns:c2pa` provenance namespace, collapsed
  whitespace, rounded geometry/path coordinates to 3 decimals (visually identical
  at 22 px display). All 13 glyph ids and every `viewBox` verified intact after
  minification.
- Contract audit of the delivered files: no `<script>`, no `<text>`, no `<image>`,
  no external `href`/`xlink:href` (only the mandatory SVG `xmlns`), glyph sprite
  has exactly the 13 pinned ids (`i-overview`…`i-dot`), `i-dot` filled, all symbols
  `viewBox 0 0 24 24`; icon tiles carry canvas colour + 1 px `--line` edge
  (`#332c26` dark / `#cfc6b6` light) and the light tile uses canvas `#f3eee4`
  (the one-hex fix the designer flagged).
- `index.html`: added `<meta property="og:image" content="/assets/brand/og-image.svg">`
  and `<link rel="apple-touch-icon" href="/assets/brand/icon-dark.svg">`.
- `tests/test_dashboard.py`: remote-URL scan now skips `.md` prose (brand-notes.md
  legitimately mentions `http://` in its preview note) while staying strict for
  `.html/.css/.js/.svg`; brand-file test now expects all 9 files **and asserts the
  ≤ 40 KB size budget**; glyph/payload-key contract tests unchanged and passing.
- `.gitignore`: added `artifacts/` (the relayed `files.zip` drop zone — never committed).
- Docs: `docs/tasks/status.md` DASH-002 → `done`; `scripts/apc-bundle.sh` dev
  profile now includes `og-image.svg` + `brand-notes.md`; **D-12 addendum** in the
  decision log records the delivery (the designer had no repo access, so vibe
  recorded it, as the brief anticipated).

## Verification

- `python3 -m unittest discover -s tests` → **Ran 80 tests … OK** (glyph ids,
  no-remote-URLs, brand files present, ≤40 KB budget, traversal guard, payload
  keys, constitution strings all green).
- Post-merge live smoke (master): `/`, `/app.js`, `/styles.css`, all 9 brand
  files, `/favicon.ico`, `/api/health` → 200 with correct content types;
  `/../pyproject.toml` → 404.
- The designer's own end-to-end check (reported in its handoff): real frontend +
  mock `/api/data` in headless Chromium, dark and light — no console errors, no
  4xx, `<picture>` picked the right logo variant, tab and status glyphs rendered.

## Diff

```diff
diff --git a/.gitignore b/.gitignore
index e1c7487..a04f46e 100644
--- a/.gitignore
+++ b/.gitignore
@@ -14,3 +14,4 @@ out/
 logs/
 data/raw/
 .env
+artifacts/
diff --git a/docs/context/repo-tree.txt b/docs/context/repo-tree.txt
index 9cebe02..54ae09d 100644
--- a/docs/context/repo-tree.txt
+++ b/docs/context/repo-tree.txt
@@ -37,6 +37,7 @@
 │   │   ├── FUT-011-vibe-phase4e-review-yomitan-hook.md
 │   │   ├── FUT-014-vibe-phase4c-drafting-friction.md
 │   │   ├── OPS-001-vibe-merge-readiness-spool-due.md
+│   │   ├── OPS-004-vibe-design-bundle.md
 │   │   ├── PROF-001-gemini-study-profiles.md
 │   │   ├── SCRAPE-001-gemini-summrize-scraper.md
 │   │   └── TASK-TEMPLATE.md
@@ -67,10 +68,12 @@
 │   ├── FUT-011-vibe-phase4e-review-yomitan-hook.patch
 │   ├── FUT-014-vibe-phase4c-drafting-friction.patch
 │   ├── OPS-001-vibe-merge-readiness-spool-due.patch
+│   ├── OPS-004-vibe-design-bundle.patch
 │   ├── PROF-001-gemini-study-profiles.patch
 │   └── SCRAPE-001-gemini-summrize-scraper.patch
 ├── scripts
 │   ├── apc-bundle.sh
+│   ├── design-bundle.sh
 │   ├── install-bin.sh
 │   ├── manage-decisions.py
 │   ├── README.md
@@ -91,13 +94,15 @@
 │       ├── web
 │       │   ├── assets
 │       │   │   └── brand
+│       │   │       ├── brand-notes.md
 │       │   │       ├── favicon-dark.svg
 │       │   │       ├── favicon-light.svg
 │       │   │       ├── glyphs.svg
 │       │   │       ├── icon-dark.svg
 │       │   │       ├── icon-light.svg
 │       │   │       ├── logo-dark.svg
-│       │   │       └── logo-light.svg
+│       │   │       ├── logo-light.svg
+│       │   │       └── og-image.svg
 │       │   ├── app.js
 │       │   ├── index.html
 │       │   └── styles.css
diff --git a/docs/decisions/decision-log.md b/docs/decisions/decision-log.md
index 3ac483e..4586ea9 100644
--- a/docs/decisions/decision-log.md
+++ b/docs/decisions/decision-log.md
@@ -115,4 +115,6 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 - **Reasoning:** The operator clarified that "assets" means graphics (icons/logos), not the frontend: the code is ours, the art is the designer's. Externalizing first means the designer only replaces files in one directory, and the traversal/no-remote-URL/glyph-contract tests make that safe. The loom-style dark/light pairs keep spool visually a cousin of loom without adopting loom's hue.
 - **Affects:** `src/spool/dashboard.py`, `src/spool/web/**` (new), `src/spool/tui.py` (leech guidance line), `tests/test_dashboard.py`, `scripts/apc-bundle.sh`, `README.md`, `docs/guide/USER-GUIDE.md`, `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md`, `docs/tasks/status.md`.
 - **LEARNING-CONSTITUTION alignment:** both UIs are strictly read-only — no auto-sync, no auto-approval; drafts render as "approve via spool-triage · sync via spool-sync-md" (human gate, §1), and the leeches views now carry the Law 5 framing ("leech = card-design/comprehension bug, not learner failure — diagnose & repair via spool-leech-doctor"); tests pin both strings so the alignment cannot regress silently.
+
+- **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
 - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
diff --git a/docs/reports/OPS-004-vibe-design-bundle.md b/docs/reports/OPS-004-vibe-design-bundle.md
new file mode 100644
index 0000000..5fb53d6
--- /dev/null
+++ b/docs/reports/OPS-004-vibe-design-bundle.md
@@ -0,0 +1,290 @@
+# OPS-004 — `design-bundle.sh`: pack the DASH-002 graphics brief for the designer agent
+
+- **Task ID:** OPS-004
+- **Agent:** vibe
+- **Commit:** `70076ae` (impl), `4eb7e92` (patch export)
+- **Patch:** `patch/OPS-004-vibe-design-bundle.patch`
+- **Artifact:** `bundles/design-bundle-20261130-1048.tar.gz` (gitignored, local)
+
+## Summary
+
+The operator needed a single uploadable archive for the Claude instance that
+designs spool's dashboard graphics (task DASH-002). `scripts/apc-bundle.sh` only
+packs spool's own repo, and the brief needs **loom**'s brand/theme files as style
+reference — so this adds a dedicated, reusable packer:
+`./scripts/design-bundle.sh` → `bundles/design-bundle-YYYYmmdd-HHMM.tar.gz`.
+
+**Confirmed for the operator:** `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` is
+the prompt for that Claude — the bundle ships it at
+`prompt/DASH-002-WEB-ASSETS-PROMPT.md`.
+
+## Bundle contents (34 files, ~29 KB)
+
+| Path | Contents |
+| :--- | :--- |
+| `prompt/` | `DASH-002-WEB-ASSETS-PROMPT.md` — the graphics-only brief |
+| `spool-web/` | live `index.html`, `app.js`, `styles.css` + `assets/brand/*.svg` placeholders to replace |
+| `spool-code/` | `dashboard.py` (serving rules, `/favicon.ico` mapping), `tui.py` (the `◈` header / glyph usage) |
+| `loom-reference/brand/` | 14 loom SVGs: mark/wordmark/app-icon dark+light + per-app icons |
+| `loom-reference/dashboard-app.css` | loom dashboard theme tokens (dark + light + density) |
+| `loom-reference/dashboard-index.html` | loom's favicon `prefers-color-scheme` pattern |
+| `loom-reference/tui-theme.py`, `tui-overview.py` | loom TUI design language (status glyphs, `━`/`─` bars, sparklines) |
+| `reference/brand-preview.html` | generated from the real brand dir: placeholders at true display sizes (logo 22 px, favicon 32 px, icon 96 px) and all 13 glyphs at 13 px on dark + light canvas |
+| `README.md` | how to read the bundle + exactly what to deliver |
+| `MANIFEST.txt` | sha256 + byte size per file, UTC timestamp, spool commit |
+
+## Implementation details
+
+- `--out DIR` (or `DESIGN_BUNDLE_DIR`), `LOOM_DIR` override for loom's path,
+  `--allow-missing-loom` escape hatch; hard failure if the prompt or
+  `src/spool/web/assets/brand/` is missing, or if loom reference files are
+  absent without the flag.
+- The preview page is generated at pack time by a small inline Python block that
+  parses glyph ids out of `glyphs.svg` — so it stays correct after the designer
+  replaces the sprite.
+- Staging happens in `mktemp -d` with a trap cleanup; archive is created with
+  `tar -czf` from the staging root and a manifest written before packing.
+
+## Verification
+
+```
+$ ./scripts/design-bundle.sh
+preview: 13 glyphs
+Archive: .../bundles/design-bundle-20261130-1048.tar.gz
+Size:    29066 bytes
+Files:   34
+
+$ tar -xzf bundles/design-bundle-*.tar.gz -C $TMP && (cd $TMP && awk '/^[0-9a-f]{64}/ {print $1 "  " $3}' MANIFEST.txt | sha256sum -c -)
+33 checksums: all OK, 0 failures  (33 files + MANIFEST.txt = 34)
+```
+
+Bug found and fixed during verification: `loom-reference/dashboard-app.css` was
+silently skipped because the `case` pattern `app.css` never matched the full
+relative path — changed to `*/app.css`, re-packed, and confirmed the theme-token
+file is present in the archive.
+
+No Python code changed, so the 80-test suite is unaffected (last full run:
+`Ran 80 tests ... OK` on master before this commit).
+
+## Diff
+
+```diff
+diff --git a/docs/tasks/status.md b/docs/tasks/status.md
+index cbed22a..ed7e468 100644
+--- a/docs/tasks/status.md
++++ b/docs/tasks/status.md
+@@ -70,6 +70,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
+ | DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
+ | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `open` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-vibe-asset-prompt.md) |
+ | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
++| OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
+ 
+ ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
+ 
+diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
+new file mode 100755
+index 0000000..2f7a133
+--- /dev/null
++++ b/scripts/design-bundle.sh
+@@ -0,0 +1,191 @@
++#!/usr/bin/env bash
++# design-bundle.sh — pack the DASH-002 graphics brief for an external designer agent.
++#
++# Bundles, into one archive:
++#   prompt/            the graphics-only brief (docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md)
++#   spool-web/         the live dashboard frontend being decorated (index/app.js/styles.css)
++#                      and the brand directory with the placeholder SVGs to replace
++#   spool-code/        dashboard.py (serving rules) + tui.py (◈ header, glyph usage)
++#   loom-reference/    loom's brand SVGs, dashboard theme tokens, TUI theme + overview
++#   reference/         brand-preview.html (placeholders at real display sizes, dark+light)
++#
++# Usage: ./scripts/design-bundle.sh [--allow-missing-loom] [--out DIR]
++# Output: bundles/design-bundle-YYYYmmdd-HHMM.tar.gz (+ MANIFEST.txt inside)
++
++set -euo pipefail
++
++REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
++LOOM_DIR="${LOOM_DIR:-$HOME/projects/loom}"
++PROMPT="$REPO_ROOT/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md"
++WEB="$REPO_ROOT/src/spool/web"
++BRAND="$WEB/assets/brand"
++OUT_DIR="${DESIGN_BUNDLE_DIR:-$REPO_ROOT/bundles}"
++ALLOW_MISSING=0
++
++while [[ $# -gt 0 ]]; do
++  case "$1" in
++  --allow-missing-loom) ALLOW_MISSING=1; shift ;;
++  --out) OUT_DIR="$2"; shift 2 ;;
++  -h | --help)
++    sed -n '2,16p' "${BASH_SOURCE[0]}"
++    exit 0
++    ;;
++  *)
++    echo "ERROR: unknown option: $1" >&2
++    exit 2
++    ;;
++  esac
++done
++
++[[ -f "$PROMPT" ]] || { echo "ERROR: missing prompt: $PROMPT" >&2; exit 1; }
++[[ -d "$BRAND" ]] || { echo "ERROR: missing brand dir: $BRAND" >&2; exit 1; }
++
++STAGE="$(mktemp -d)"
++trap 'rm -rf "$STAGE"' EXIT INT TERM
++mkdir -p "$STAGE/prompt" "$STAGE/spool-web/assets/brand" "$STAGE/spool-code" \
++  "$STAGE/loom-reference/brand" "$STAGE/reference"
++
++# --- spool side -------------------------------------------------------------
++cp "$PROMPT" "$STAGE/prompt/"
++cp "$WEB/index.html" "$WEB/app.js" "$WEB/styles.css" "$STAGE/spool-web/"
++cp "$BRAND"/*.svg "$STAGE/spool-web/assets/brand/"
++cp "$REPO_ROOT/src/spool/dashboard.py" "$STAGE/spool-code/"
++cp "$REPO_ROOT/src/spool/tui.py" "$STAGE/spool-code/"
++
++# --- loom reference (design language only) ----------------------------------
++loom_missing=0
++if [[ -d "$LOOM_DIR/apps/dashboard/web/public/brand" ]]; then
++  cp "$LOOM_DIR/apps/dashboard/web/public/brand"/*.svg "$STAGE/loom-reference/brand/"
++else
++  loom_missing=1
++fi
++for f in apps/dashboard/web/src/app.css apps/dashboard/web/index.html \
++  apps/tui/src/loom_tui/theme.py apps/tui/src/loom_tui/views/overview.py; do
++  src="$LOOM_DIR/$f"
++  if [[ -f "$src" ]]; then
++    case "$f" in
++    *.py) cp "$src" "$STAGE/loom-reference/tui-$(basename "$f")" ;;
++    */app.css) cp "$src" "$STAGE/loom-reference/dashboard-app.css" ;;
++    *.html) cp "$src" "$STAGE/loom-reference/dashboard-index.html" ;;
++    esac
++  else
++    loom_missing=1
++  fi
++done
++if [[ $loom_missing -eq 1 ]]; then
++  if [[ $ALLOW_MISSING -eq 1 ]]; then
++    echo "WARN: loom reference incomplete (LOOM_DIR=$LOOM_DIR); continuing." >&2
++  else
++    echo "ERROR: loom reference files missing under $LOOM_DIR (use --allow-missing-loom to skip)." >&2
++    exit 1
++  fi
++fi
++
++# --- README for the designer ------------------------------------------------
++cat >"$STAGE/README.md" <<'EOF'
++# spool dashboard — brand graphics brief (DASH-002)
++
++Everything needed to design spool's dashboard brand assets.
++
++| Path | What it is |
++| :--- | :--- |
++| `prompt/DASH-002-WEB-ASSETS-PROMPT.md` | **The task.** Read this first; it is the authoritative spec. |
++| `spool-web/` | The live dashboard frontend. `assets/brand/*.svg` are **placeholders you replace** — same file names, same glyph ids. |
++| `spool-code/dashboard.py` | How the files are served (static from `src/spool/web/`, `/favicon.ico` → `favicon-dark.svg`). |
++| `spool-code/tui.py` | spool's curses TUI — same `◈` header mark; glyphs must feel consistent with it. |
++| `loom-reference/brand/` | loom's brand SVGs (mark / wordmark / app icon, dark+light). spool is loom's cousin: borrow the *structure*, not the hue. |
++| `loom-reference/dashboard-app.css` | loom's dashboard theme tokens (dark + light, density scale). |
++| `loom-reference/dashboard-index.html` | loom's favicon `media="(prefers-color-scheme: …)"` pattern. |
++| `loom-reference/tui-theme.py`, `tui-overview.py` | loom's terminal design language (status glyphs, `━`/`─` bars, sparklines). |
++| `reference/brand-preview.html` | Open in a browser: current placeholders at real display sizes on dark and light canvas. |
++| `MANIFEST.txt` | sha256 + sizes + git commit of this snapshot. |
++
++## What to deliver
++
++Only files in `spool-web/assets/brand/`, replacing the placeholders:
++`logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
++`icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
++`brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
++
++Return each as complete SVG source. The operator drops them in place and runs
++`python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
++EOF
++
++# --- preview page (generated from the real brand dir) -----------------------
++python3 - "$BRAND" "$STAGE/reference/brand-preview.html" <<'PY'
++import re
++import sys
++from pathlib import Path
++
++brand, out = Path(sys.argv[1]), Path(sys.argv[2])
++glyphs = (brand / "glyphs.svg").read_text(encoding="utf-8")
++ids = re.findall(r'<symbol id="(i-[a-z]+)"', glyphs)
++
++def glyph_row() -> str:
++    cells = "".join(
++        f'<figure><svg class="gi"><use href="../spool-web/assets/brand/glyphs.svg#{g}"/></svg>'
++        f"<figcaption>{g}</figcaption></figure>" for g in ids)
++    return f'<div class="row">{cells}</div>'
++
++html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
++<style>
++body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
++.pane{{padding:24px}} .dark{{background:#14110f;color:#e8e2d9}}
++.light{{background:#f3eee4;color:#14110f}}
++h2{{font-size:13px;letter-spacing:.08em;text-transform:uppercase;opacity:.7;margin:0 0 14px}}
++.row{{display:flex;gap:22px;align-items:flex-end;flex-wrap:wrap;margin-bottom:22px}}
++figure{{margin:0;display:flex;flex-direction:column;align-items:center;gap:6px}}
++figcaption{{font-size:10px;opacity:.6}}
++img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
++.gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
++     stroke-linecap:round;stroke-linejoin:round}}
++.accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
++</style>
++<section class="pane dark">
++  <h2>dark canvas #14110f — header logo at 22px, favicon 32px, icon 96px</h2>
++  <div class="row">
++    <figure><img class="logo" src="../spool-web/assets/brand/logo-dark.svg" alt=""><figcaption>logo-dark · 22px</figcaption></figure>
++    <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
++    <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
++  </div>
++  <h2>glyph sprite at 13px (currentColor: default / accent / ok / bad)</h2>
++  {glyph_row()}
++  <div class="row accent">{glyph_row()}</div>
++</section>
++<section class="pane light">
++  <h2>light canvas #f3eee4</h2>
++  <div class="row">
++    <figure><img class="logo" src="../spool-web/assets/brand/logo-light.svg" alt=""><figcaption>logo-light · 22px</figcaption></figure>
++    <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
++    <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
++  </div>
++</section>
++"""
++out.write_text(html, encoding="utf-8")
++print(f"preview: {len(ids)} glyphs")
++PY
++
++# --- manifest ---------------------------------------------------------------
++{
++  echo "Design bundle: DASH-002 (spool dashboard brand graphics)"
++  echo "Timestamp (UTC): $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
++  echo "Spool commit: $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
++  echo "Loom dir: $LOOM_DIR"
++  echo ""
++  echo "Files (SHA256, Size in bytes, Path):"
++  (cd "$STAGE" && find . -type f ! -name MANIFEST.txt -printf '%P\n' | sort | while read -r f; do
++    printf '%s  %s  %s\n' "$(sha256sum "$f" | awk '{print $1}')" "$(wc -c <"$f" | tr -d ' ')" "$f"
++  done)
++} >"$STAGE/MANIFEST.txt"
++
++# --- archive ----------------------------------------------------------------
++mkdir -p "$OUT_DIR"
++OUT="$OUT_DIR/design-bundle-$(date +%Y%m%d-%H%M).tar.gz"
++tar -czf "$OUT" -C "$STAGE" .
++printf '%s\n' "==================================================" \
++  "Design bundle created!" \
++  "Archive: $OUT" \
++  "Size:    $(wc -c <"$OUT" | tr -d ' ') bytes" \
++  "Files:   $(cd "$STAGE" && find . -type f | wc -l | tr -d ' ')" \
++  "Verify:  tar -xzf $OUT -C /tmp/design && (cd /tmp/design && awk '/^[0-9a-f]{64}/ {print \$1 \"  \" \$3}' MANIFEST.txt | sha256sum -c -)" \
++  "=================================================="
+
+```
+
+## Notes for APC AI
+
+- DASH-002 remains `open` (graphics pending); this tooling just makes its handoff
+  uploadable and repeatable: after the designer delivers, re-running the script
+  picks up the new SVGs in the preview page and manifest.
+- `bundles/` is gitignored — the archive is an operator artifact, not committed;
+  the script itself is tracked.
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index cbed22a..b4e116e 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -68,8 +68,9 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | FUT-002 | `spool-image-occlusion` native Image Occlusion pipeline (`src/spool/image_occlusion.py` + `occlusions` directive in `sync_md.py`) | `done` | tesseract TSV auto-masks (label-level merge, stopword filter) or `--manual` boxes; draft `.cards.md` block with raw `Occlusion` JSON; `--to-anki` gated push (suspended, ai-draft); `--preview` HTML overlay; see [report](file:///home/lukexodus/projects/spool/docs/reports/FUT-002-vibe-image-occlusion.md) |
 | OPS-001 | Merge-readiness verification + `spool-due` core migration + packaging guards | `done` | `src/spool/due.py` (spool-due, NO anki-due alias — installer must not clobber legacy file), `tests/test_packaging.py` guards (entrypoints↔installer↔hub↔bundle), pull live-timeout fix (52s bulk fetch OK), bundle profile completed with all modules; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-001-vibe-merge-readiness-spool-due.md) |
 | DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
-| DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `open` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-vibe-asset-prompt.md) |
+| DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
 | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
+| OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
diff --git a/patch/OPS-004-vibe-design-bundle.patch b/patch/OPS-004-vibe-design-bundle.patch
new file mode 100644
index 0000000..92cd7ed
--- /dev/null
+++ b/patch/OPS-004-vibe-design-bundle.patch
@@ -0,0 +1,209 @@
+diff --git c/docs/tasks/status.md w/docs/tasks/status.md
+index cbed22a..ed7e468 100644
+--- c/docs/tasks/status.md
++++ w/docs/tasks/status.md
+@@ -70,6 +70,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
+ | DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
+ | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `open` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-vibe-asset-prompt.md) |
+ | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
++| OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
+ 
+ ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
+ 
+diff --git c/scripts/design-bundle.sh w/scripts/design-bundle.sh
+new file mode 100755
+index 0000000..2f7a133
+--- /dev/null
++++ w/scripts/design-bundle.sh
+@@ -0,0 +1,191 @@
++#!/usr/bin/env bash
++# design-bundle.sh — pack the DASH-002 graphics brief for an external designer agent.
++#
++# Bundles, into one archive:
++#   prompt/            the graphics-only brief (docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md)
++#   spool-web/         the live dashboard frontend being decorated (index/app.js/styles.css)
++#                      and the brand directory with the placeholder SVGs to replace
++#   spool-code/        dashboard.py (serving rules) + tui.py (◈ header, glyph usage)
++#   loom-reference/    loom's brand SVGs, dashboard theme tokens, TUI theme + overview
++#   reference/         brand-preview.html (placeholders at real display sizes, dark+light)
++#
++# Usage: ./scripts/design-bundle.sh [--allow-missing-loom] [--out DIR]
++# Output: bundles/design-bundle-YYYYmmdd-HHMM.tar.gz (+ MANIFEST.txt inside)
++
++set -euo pipefail
++
++REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
++LOOM_DIR="${LOOM_DIR:-$HOME/projects/loom}"
++PROMPT="$REPO_ROOT/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md"
++WEB="$REPO_ROOT/src/spool/web"
++BRAND="$WEB/assets/brand"
++OUT_DIR="${DESIGN_BUNDLE_DIR:-$REPO_ROOT/bundles}"
++ALLOW_MISSING=0
++
++while [[ $# -gt 0 ]]; do
++  case "$1" in
++  --allow-missing-loom) ALLOW_MISSING=1; shift ;;
++  --out) OUT_DIR="$2"; shift 2 ;;
++  -h | --help)
++    sed -n '2,16p' "${BASH_SOURCE[0]}"
++    exit 0
++    ;;
++  *)
++    echo "ERROR: unknown option: $1" >&2
++    exit 2
++    ;;
++  esac
++done
++
++[[ -f "$PROMPT" ]] || { echo "ERROR: missing prompt: $PROMPT" >&2; exit 1; }
++[[ -d "$BRAND" ]] || { echo "ERROR: missing brand dir: $BRAND" >&2; exit 1; }
++
++STAGE="$(mktemp -d)"
++trap 'rm -rf "$STAGE"' EXIT INT TERM
++mkdir -p "$STAGE/prompt" "$STAGE/spool-web/assets/brand" "$STAGE/spool-code" \
++  "$STAGE/loom-reference/brand" "$STAGE/reference"
++
++# --- spool side -------------------------------------------------------------
++cp "$PROMPT" "$STAGE/prompt/"
++cp "$WEB/index.html" "$WEB/app.js" "$WEB/styles.css" "$STAGE/spool-web/"
++cp "$BRAND"/*.svg "$STAGE/spool-web/assets/brand/"
++cp "$REPO_ROOT/src/spool/dashboard.py" "$STAGE/spool-code/"
++cp "$REPO_ROOT/src/spool/tui.py" "$STAGE/spool-code/"
++
++# --- loom reference (design language only) ----------------------------------
++loom_missing=0
++if [[ -d "$LOOM_DIR/apps/dashboard/web/public/brand" ]]; then
++  cp "$LOOM_DIR/apps/dashboard/web/public/brand"/*.svg "$STAGE/loom-reference/brand/"
++else
++  loom_missing=1
++fi
++for f in apps/dashboard/web/src/app.css apps/dashboard/web/index.html \
++  apps/tui/src/loom_tui/theme.py apps/tui/src/loom_tui/views/overview.py; do
++  src="$LOOM_DIR/$f"
++  if [[ -f "$src" ]]; then
++    case "$f" in
++    *.py) cp "$src" "$STAGE/loom-reference/tui-$(basename "$f")" ;;
++    */app.css) cp "$src" "$STAGE/loom-reference/dashboard-app.css" ;;
++    *.html) cp "$src" "$STAGE/loom-reference/dashboard-index.html" ;;
++    esac
++  else
++    loom_missing=1
++  fi
++done
++if [[ $loom_missing -eq 1 ]]; then
++  if [[ $ALLOW_MISSING -eq 1 ]]; then
++    echo "WARN: loom reference incomplete (LOOM_DIR=$LOOM_DIR); continuing." >&2
++  else
++    echo "ERROR: loom reference files missing under $LOOM_DIR (use --allow-missing-loom to skip)." >&2
++    exit 1
++  fi
++fi
++
++# --- README for the designer ------------------------------------------------
++cat >"$STAGE/README.md" <<'EOF'
++# spool dashboard — brand graphics brief (DASH-002)
++
++Everything needed to design spool's dashboard brand assets.
++
++| Path | What it is |
++| :--- | :--- |
++| `prompt/DASH-002-WEB-ASSETS-PROMPT.md` | **The task.** Read this first; it is the authoritative spec. |
++| `spool-web/` | The live dashboard frontend. `assets/brand/*.svg` are **placeholders you replace** — same file names, same glyph ids. |
++| `spool-code/dashboard.py` | How the files are served (static from `src/spool/web/`, `/favicon.ico` → `favicon-dark.svg`). |
++| `spool-code/tui.py` | spool's curses TUI — same `◈` header mark; glyphs must feel consistent with it. |
++| `loom-reference/brand/` | loom's brand SVGs (mark / wordmark / app icon, dark+light). spool is loom's cousin: borrow the *structure*, not the hue. |
++| `loom-reference/dashboard-app.css` | loom's dashboard theme tokens (dark + light, density scale). |
++| `loom-reference/dashboard-index.html` | loom's favicon `media="(prefers-color-scheme: …)"` pattern. |
++| `loom-reference/tui-theme.py`, `tui-overview.py` | loom's terminal design language (status glyphs, `━`/`─` bars, sparklines). |
++| `reference/brand-preview.html` | Open in a browser: current placeholders at real display sizes on dark and light canvas. |
++| `MANIFEST.txt` | sha256 + sizes + git commit of this snapshot. |
++
++## What to deliver
++
++Only files in `spool-web/assets/brand/`, replacing the placeholders:
++`logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
++`icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
++`brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
++
++Return each as complete SVG source. The operator drops them in place and runs
++`python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
++EOF
++
++# --- preview page (generated from the real brand dir) -----------------------
++python3 - "$BRAND" "$STAGE/reference/brand-preview.html" <<'PY'
++import re
++import sys
++from pathlib import Path
++
++brand, out = Path(sys.argv[1]), Path(sys.argv[2])
++glyphs = (brand / "glyphs.svg").read_text(encoding="utf-8")
++ids = re.findall(r'<symbol id="(i-[a-z]+)"', glyphs)
++
++def glyph_row() -> str:
++    cells = "".join(
++        f'<figure><svg class="gi"><use href="../spool-web/assets/brand/glyphs.svg#{g}"/></svg>'
++        f"<figcaption>{g}</figcaption></figure>" for g in ids)
++    return f'<div class="row">{cells}</div>'
++
++html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
++<style>
++body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
++.pane{{padding:24px}} .dark{{background:#14110f;color:#e8e2d9}}
++.light{{background:#f3eee4;color:#14110f}}
++h2{{font-size:13px;letter-spacing:.08em;text-transform:uppercase;opacity:.7;margin:0 0 14px}}
++.row{{display:flex;gap:22px;align-items:flex-end;flex-wrap:wrap;margin-bottom:22px}}
++figure{{margin:0;display:flex;flex-direction:column;align-items:center;gap:6px}}
++figcaption{{font-size:10px;opacity:.6}}
++img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
++.gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
++     stroke-linecap:round;stroke-linejoin:round}}
++.accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
++</style>
++<section class="pane dark">
++  <h2>dark canvas #14110f — header logo at 22px, favicon 32px, icon 96px</h2>
++  <div class="row">
++    <figure><img class="logo" src="../spool-web/assets/brand/logo-dark.svg" alt=""><figcaption>logo-dark · 22px</figcaption></figure>
++    <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
++    <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
++  </div>
++  <h2>glyph sprite at 13px (currentColor: default / accent / ok / bad)</h2>
++  {glyph_row()}
++  <div class="row accent">{glyph_row()}</div>
++</section>
++<section class="pane light">
++  <h2>light canvas #f3eee4</h2>
++  <div class="row">
++    <figure><img class="logo" src="../spool-web/assets/brand/logo-light.svg" alt=""><figcaption>logo-light · 22px</figcaption></figure>
++    <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
++    <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
++  </div>
++</section>
++"""
++out.write_text(html, encoding="utf-8")
++print(f"preview: {len(ids)} glyphs")
++PY
++
++# --- manifest ---------------------------------------------------------------
++{
++  echo "Design bundle: DASH-002 (spool dashboard brand graphics)"
++  echo "Timestamp (UTC): $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
++  echo "Spool commit: $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
++  echo "Loom dir: $LOOM_DIR"
++  echo ""
++  echo "Files (SHA256, Size in bytes, Path):"
++  (cd "$STAGE" && find . -type f ! -name MANIFEST.txt -printf '%P\n' | sort | while read -r f; do
++    printf '%s  %s  %s\n' "$(sha256sum "$f" | awk '{print $1}')" "$(wc -c <"$f" | tr -d ' ')" "$f"
++  done)
++} >"$STAGE/MANIFEST.txt"
++
++# --- archive ----------------------------------------------------------------
++mkdir -p "$OUT_DIR"
++OUT="$OUT_DIR/design-bundle-$(date +%Y%m%d-%H%M).tar.gz"
++tar -czf "$OUT" -C "$STAGE" .
++printf '%s\n' "==================================================" \
++  "Design bundle created!" \
++  "Archive: $OUT" \
++  "Size:    $(wc -c <"$OUT" | tr -d ' ') bytes" \
++  "Files:   $(cd "$STAGE" && find . -type f | wc -l | tr -d ' ')" \
++  "Verify:  tar -xzf $OUT -C /tmp/design && (cd /tmp/design && awk '/^[0-9a-f]{64}/ {print \$1 \"  \" \$3}' MANIFEST.txt | sha256sum -c -)" \
++  "=================================================="
diff --git a/scripts/apc-bundle.sh b/scripts/apc-bundle.sh
index 2892541..4a4d381 100755
--- a/scripts/apc-bundle.sh
+++ b/scripts/apc-bundle.sh
@@ -73,6 +73,8 @@ PROFILE_DEV=(
   src/spool/web/assets/brand/icon-dark.svg
   src/spool/web/assets/brand/icon-light.svg
   src/spool/web/assets/brand/glyphs.svg
+  src/spool/web/assets/brand/og-image.svg
+  src/spool/web/assets/brand/brand-notes.md
   docs/specs/phase4-core-architecture.md
   config/study-profiles.json
   config/deck-assignments.json
diff --git a/scripts/design-bundle.sh b/scripts/design-bundle.sh
new file mode 100755
index 0000000..2f7a133
--- /dev/null
+++ b/scripts/design-bundle.sh
@@ -0,0 +1,191 @@
+#!/usr/bin/env bash
+# design-bundle.sh — pack the DASH-002 graphics brief for an external designer agent.
+#
+# Bundles, into one archive:
+#   prompt/            the graphics-only brief (docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md)
+#   spool-web/         the live dashboard frontend being decorated (index/app.js/styles.css)
+#                      and the brand directory with the placeholder SVGs to replace
+#   spool-code/        dashboard.py (serving rules) + tui.py (◈ header, glyph usage)
+#   loom-reference/    loom's brand SVGs, dashboard theme tokens, TUI theme + overview
+#   reference/         brand-preview.html (placeholders at real display sizes, dark+light)
+#
+# Usage: ./scripts/design-bundle.sh [--allow-missing-loom] [--out DIR]
+# Output: bundles/design-bundle-YYYYmmdd-HHMM.tar.gz (+ MANIFEST.txt inside)
+
+set -euo pipefail
+
+REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
+LOOM_DIR="${LOOM_DIR:-$HOME/projects/loom}"
+PROMPT="$REPO_ROOT/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md"
+WEB="$REPO_ROOT/src/spool/web"
+BRAND="$WEB/assets/brand"
+OUT_DIR="${DESIGN_BUNDLE_DIR:-$REPO_ROOT/bundles}"
+ALLOW_MISSING=0
+
+while [[ $# -gt 0 ]]; do
+  case "$1" in
+  --allow-missing-loom) ALLOW_MISSING=1; shift ;;
+  --out) OUT_DIR="$2"; shift 2 ;;
+  -h | --help)
+    sed -n '2,16p' "${BASH_SOURCE[0]}"
+    exit 0
+    ;;
+  *)
+    echo "ERROR: unknown option: $1" >&2
+    exit 2
+    ;;
+  esac
+done
+
+[[ -f "$PROMPT" ]] || { echo "ERROR: missing prompt: $PROMPT" >&2; exit 1; }
+[[ -d "$BRAND" ]] || { echo "ERROR: missing brand dir: $BRAND" >&2; exit 1; }
+
+STAGE="$(mktemp -d)"
+trap 'rm -rf "$STAGE"' EXIT INT TERM
+mkdir -p "$STAGE/prompt" "$STAGE/spool-web/assets/brand" "$STAGE/spool-code" \
+  "$STAGE/loom-reference/brand" "$STAGE/reference"
+
+# --- spool side -------------------------------------------------------------
+cp "$PROMPT" "$STAGE/prompt/"
+cp "$WEB/index.html" "$WEB/app.js" "$WEB/styles.css" "$STAGE/spool-web/"
+cp "$BRAND"/*.svg "$STAGE/spool-web/assets/brand/"
+cp "$REPO_ROOT/src/spool/dashboard.py" "$STAGE/spool-code/"
+cp "$REPO_ROOT/src/spool/tui.py" "$STAGE/spool-code/"
+
+# --- loom reference (design language only) ----------------------------------
+loom_missing=0
+if [[ -d "$LOOM_DIR/apps/dashboard/web/public/brand" ]]; then
+  cp "$LOOM_DIR/apps/dashboard/web/public/brand"/*.svg "$STAGE/loom-reference/brand/"
+else
+  loom_missing=1
+fi
+for f in apps/dashboard/web/src/app.css apps/dashboard/web/index.html \
+  apps/tui/src/loom_tui/theme.py apps/tui/src/loom_tui/views/overview.py; do
+  src="$LOOM_DIR/$f"
+  if [[ -f "$src" ]]; then
+    case "$f" in
+    *.py) cp "$src" "$STAGE/loom-reference/tui-$(basename "$f")" ;;
+    */app.css) cp "$src" "$STAGE/loom-reference/dashboard-app.css" ;;
+    *.html) cp "$src" "$STAGE/loom-reference/dashboard-index.html" ;;
+    esac
+  else
+    loom_missing=1
+  fi
+done
+if [[ $loom_missing -eq 1 ]]; then
+  if [[ $ALLOW_MISSING -eq 1 ]]; then
+    echo "WARN: loom reference incomplete (LOOM_DIR=$LOOM_DIR); continuing." >&2
+  else
+    echo "ERROR: loom reference files missing under $LOOM_DIR (use --allow-missing-loom to skip)." >&2
+    exit 1
+  fi
+fi
+
+# --- README for the designer ------------------------------------------------
+cat >"$STAGE/README.md" <<'EOF'
+# spool dashboard — brand graphics brief (DASH-002)
+
+Everything needed to design spool's dashboard brand assets.
+
+| Path | What it is |
+| :--- | :--- |
+| `prompt/DASH-002-WEB-ASSETS-PROMPT.md` | **The task.** Read this first; it is the authoritative spec. |
+| `spool-web/` | The live dashboard frontend. `assets/brand/*.svg` are **placeholders you replace** — same file names, same glyph ids. |
+| `spool-code/dashboard.py` | How the files are served (static from `src/spool/web/`, `/favicon.ico` → `favicon-dark.svg`). |
+| `spool-code/tui.py` | spool's curses TUI — same `◈` header mark; glyphs must feel consistent with it. |
+| `loom-reference/brand/` | loom's brand SVGs (mark / wordmark / app icon, dark+light). spool is loom's cousin: borrow the *structure*, not the hue. |
+| `loom-reference/dashboard-app.css` | loom's dashboard theme tokens (dark + light, density scale). |
+| `loom-reference/dashboard-index.html` | loom's favicon `media="(prefers-color-scheme: …)"` pattern. |
+| `loom-reference/tui-theme.py`, `tui-overview.py` | loom's terminal design language (status glyphs, `━`/`─` bars, sparklines). |
+| `reference/brand-preview.html` | Open in a browser: current placeholders at real display sizes on dark and light canvas. |
+| `MANIFEST.txt` | sha256 + sizes + git commit of this snapshot. |
+
+## What to deliver
+
+Only files in `spool-web/assets/brand/`, replacing the placeholders:
+`logo-dark.svg`, `logo-light.svg`, `favicon-dark.svg`, `favicon-light.svg`,
+`icon-dark.svg`, `icon-light.svg`, `glyphs.svg` (optional: `og-image.svg`,
+`brand-notes.md`). Do not modify `.py` / `.html` / `.css` / `.js`.
+
+Return each as complete SVG source. The operator drops them in place and runs
+`python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
+EOF
+
+# --- preview page (generated from the real brand dir) -----------------------
+python3 - "$BRAND" "$STAGE/reference/brand-preview.html" <<'PY'
+import re
+import sys
+from pathlib import Path
+
+brand, out = Path(sys.argv[1]), Path(sys.argv[2])
+glyphs = (brand / "glyphs.svg").read_text(encoding="utf-8")
+ids = re.findall(r'<symbol id="(i-[a-z]+)"', glyphs)
+
+def glyph_row() -> str:
+    cells = "".join(
+        f'<figure><svg class="gi"><use href="../spool-web/assets/brand/glyphs.svg#{g}"/></svg>'
+        f"<figcaption>{g}</figcaption></figure>" for g in ids)
+    return f'<div class="row">{cells}</div>'
+
+html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
+<style>
+body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
+.pane{{padding:24px}} .dark{{background:#14110f;color:#e8e2d9}}
+.light{{background:#f3eee4;color:#14110f}}
+h2{{font-size:13px;letter-spacing:.08em;text-transform:uppercase;opacity:.7;margin:0 0 14px}}
+.row{{display:flex;gap:22px;align-items:flex-end;flex-wrap:wrap;margin-bottom:22px}}
+figure{{margin:0;display:flex;flex-direction:column;align-items:center;gap:6px}}
+figcaption{{font-size:10px;opacity:.6}}
+img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
+.gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
+     stroke-linecap:round;stroke-linejoin:round}}
+.accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
+</style>
+<section class="pane dark">
+  <h2>dark canvas #14110f — header logo at 22px, favicon 32px, icon 96px</h2>
+  <div class="row">
+    <figure><img class="logo" src="../spool-web/assets/brand/logo-dark.svg" alt=""><figcaption>logo-dark · 22px</figcaption></figure>
+    <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
+    <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
+  </div>
+  <h2>glyph sprite at 13px (currentColor: default / accent / ok / bad)</h2>
+  {glyph_row()}
+  <div class="row accent">{glyph_row()}</div>
+</section>
+<section class="pane light">
+  <h2>light canvas #f3eee4</h2>
+  <div class="row">
+    <figure><img class="logo" src="../spool-web/assets/brand/logo-light.svg" alt=""><figcaption>logo-light · 22px</figcaption></figure>
+    <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
+    <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
+  </div>
+</section>
+"""
+out.write_text(html, encoding="utf-8")
+print(f"preview: {len(ids)} glyphs")
+PY
+
+# --- manifest ---------------------------------------------------------------
+{
+  echo "Design bundle: DASH-002 (spool dashboard brand graphics)"
+  echo "Timestamp (UTC): $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
+  echo "Spool commit: $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
+  echo "Loom dir: $LOOM_DIR"
+  echo ""
+  echo "Files (SHA256, Size in bytes, Path):"
+  (cd "$STAGE" && find . -type f ! -name MANIFEST.txt -printf '%P\n' | sort | while read -r f; do
+    printf '%s  %s  %s\n' "$(sha256sum "$f" | awk '{print $1}')" "$(wc -c <"$f" | tr -d ' ')" "$f"
+  done)
+} >"$STAGE/MANIFEST.txt"
+
+# --- archive ----------------------------------------------------------------
+mkdir -p "$OUT_DIR"
+OUT="$OUT_DIR/design-bundle-$(date +%Y%m%d-%H%M).tar.gz"
+tar -czf "$OUT" -C "$STAGE" .
+printf '%s\n' "==================================================" \
+  "Design bundle created!" \
+  "Archive: $OUT" \
+  "Size:    $(wc -c <"$OUT" | tr -d ' ') bytes" \
+  "Files:   $(cd "$STAGE" && find . -type f | wc -l | tr -d ' ')" \
+  "Verify:  tar -xzf $OUT -C /tmp/design && (cd /tmp/design && awk '/^[0-9a-f]{64}/ {print \$1 \"  \" \$3}' MANIFEST.txt | sha256sum -c -)" \
+  "=================================================="
diff --git a/src/spool/web/assets/brand/brand-notes.md b/src/spool/web/assets/brand/brand-notes.md
new file mode 100644
index 0000000..c3cd720
--- /dev/null
+++ b/src/spool/web/assets/brand/brand-notes.md
@@ -0,0 +1,51 @@
+# spool brand assets (DASH-002)
+
+**Mark** — a spool of thread: two fg-colour flanges, a barrel wound with slanted
+accent-colour thread. Same grammar as loom (rounded bars, one accent element),
+spool's amber instead of vermilion. The thread bands descend left→right and tuck
+*under* the flanges. `favicon-*` uses a bolder 3-band cut so it survives at 16 px.
+
+## Files
+
+| File | Use |
+| :--- | :--- |
+| `logo-dark.svg` / `logo-light.svg` | Header lockup (mark + outlined "spool"), viewBox `0 0 120 32`, shown at 22 px tall. Both are transparent-background. |
+| `favicon-dark.svg` / `favicon-light.svg` | 32×32 tile. Dark also served at `/favicon.ico`. |
+| `icon-dark.svg` / `icon-light.svg` | 512×512 app icon / apple-touch-icon. |
+| `glyphs.svg` | 13-symbol sprite (ids are a test contract — do not rename). |
+| `og-image.svg` | 1200×630 link-preview card (dark only). |
+
+## Which variant where
+
+- **dark** variants on `#14110f` (and `#1e1a17` panels). **light** variants on `#f3eee4` (and `#fbf8f1` panels).
+- Never put a dark logo on a light canvas or vice-versa; there is no mono/inverted version.
+- Tile icons carry their own canvas-colour tile plus a 1 px `--line` edge, so they stay visible on a same-colour page.
+
+## Palette (exact values, from `styles.css`)
+
+| token | dark | light |
+| :--- | :--- | :--- |
+| canvas `--bg` | `#14110f` | `#f3eee4` |
+| surface `--panel` | `#1e1a17` | `#fbf8f1` |
+| fg `--fg` | `#e8e2d9` | `#14110f` |
+| dim `--dim` | `#9a917f` | `#6b6258` |
+| accent `--accent` | `#e0a458` | `#b45309` |
+| bad / ok / warn | `#e06c5b` / `#7fb069` / `#d9b44a` | `#dc2626` / `#15803d` / `#b45309` |
+| line `--line` | `#332c26` | `#cfc6b6` |
+
+The artwork uses only canvas, fg, accent and line from this table. Do not introduce loom's vermilion `#E2552D`.
+
+## Clearspace and minimum sizes
+
+- Unit **u** = thickness of one spool flange (8 units on the 64-unit design grid; ≈ 3 px in the 22 px header logo).
+- Keep **1 u** clear around the mark and **2 u** around the full lockup.
+- Lockup: min **18 px** tall. Mark alone: min **16 px** (use the favicon cut below 24 px). Below 16 px use the favicon art as-is.
+- Wordmark is outlined strokes (3.6 / 32 of height); do not retype it in a font.
+
+## Glyphs
+
+- Sprite symbols are `viewBox 0 0 24 24`, `stroke-width 1.8`, round caps/joins, `currentColor`. `i-dot` is a filled disc.
+- At 12–13 px the 1.8 stroke renders ≈ 1 px. Detail inside circles (check, ×, i) is sized to stay legible there; do not add finer detail.
+- `i-lint` and `i-warn` intentionally share one triangle drawing (one is a tab, the other a status; they never sit side by side).
+- Glyph colour comes from CSS (`--fg`, `--dim`, `--ok`, `--warn`, `--bad`, `--accent`) — never hard-code colour in the sprite.
+- Preview note: browsers block external `<use href="…glyphs.svg#id">` from `file://` pages; view `reference/brand-preview.html` over `http://` (e.g. `python3 -m http.server`) or through `spool-dashboard`.
diff --git a/src/spool/web/assets/brand/favicon-dark.svg b/src/spool/web/assets/brand/favicon-dark.svg
index 2d32890..6da1687 100644
--- a/src/spool/web/assets/brand/favicon-dark.svg
+++ b/src/spool/web/assets/brand/favicon-dark.svg
@@ -1,6 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool">
-  <!-- PLACEHOLDER — replace with final favicon art -->
-  <rect width="32" height="32" rx="7" fill="#14110f"/>
-  <path d="M16 6 L26 16 L16 26 L6 16 Z" fill="none" stroke="#e0a458" stroke-width="2.4"/>
-  <circle cx="16" cy="16" r="3" fill="#e8e2d9"/>
-</svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool"><title>spool</title><rect width="32" height="32" rx="7" fill="#14110f"/><rect x=".5" y=".5" width="31" height="31" rx="6.5" fill="none" stroke="#332c26"/><g transform="translate(16 16) scale(0.58) translate(-32 -32)"><path d="M20 14L44 20v7.6L20 21.6zM20 25L44 31v7.6L20 32.6zM20 36L44 42v7.6L20 43.6z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><metadata></metadata></svg>
diff --git a/src/spool/web/assets/brand/favicon-light.svg b/src/spool/web/assets/brand/favicon-light.svg
index 31ac3a0..48f2436 100644
--- a/src/spool/web/assets/brand/favicon-light.svg
+++ b/src/spool/web/assets/brand/favicon-light.svg
@@ -1,6 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool">
-  <!-- PLACEHOLDER (light variant) — replace with final favicon art -->
-  <rect width="32" height="32" rx="7" fill="#fbf8f1"/>
-  <path d="M16 6 L26 16 L16 26 L6 16 Z" fill="none" stroke="#b45309" stroke-width="2.4"/>
-  <circle cx="16" cy="16" r="3" fill="#14110f"/>
-</svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img" aria-label="spool"><title>spool</title><rect width="32" height="32" rx="7" fill="#f3eee4"/><rect x=".5" y=".5" width="31" height="31" rx="6.5" fill="none" stroke="#cfc6b6"/><g transform="translate(16 16) scale(0.58) translate(-32 -32)"><path d="M20 14L44 20v7.6L20 21.6zM20 25L44 31v7.6L20 32.6zM20 36L44 42v7.6L20 43.6z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><metadata></metadata></svg>
diff --git a/src/spool/web/assets/brand/glyphs.svg b/src/spool/web/assets/brand/glyphs.svg
index 9d3cfcc..ce1c9a2 100644
--- a/src/spool/web/assets/brand/glyphs.svg
+++ b/src/spool/web/assets/brand/glyphs.svg
@@ -1,18 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" style="display:none">
-  <!-- PLACEHOLDER glyph sprite. Contract: 24x24 viewBox, stroke=currentColor, fill=none,
-       stroke-width 1.8, round caps. IDs below are referenced from app.js — keep them.
-       Replace artwork per docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md -->
-  <symbol id="i-overview" viewBox="0 0 24 24"><rect x="3.5" y="3.5" width="7" height="7" rx="1"/><rect x="13.5" y="3.5" width="7" height="7" rx="1"/><rect x="3.5" y="13.5" width="7" height="7" rx="1"/><rect x="13.5" y="13.5" width="7" height="7" rx="1"/></symbol>
-  <symbol id="i-decks" viewBox="0 0 24 24"><path d="M12 3 L21 8 L12 13 L3 8 Z"/><path d="M3 12.5 L12 17.5 L21 12.5"/><path d="M3 17 L12 22 L21 17"/></symbol>
-  <symbol id="i-forecast" viewBox="0 0 24 24"><path d="M4 20 H20"/><path d="M7 20 V13"/><path d="M12 20 V7"/><path d="M17 20 V15"/></symbol>
-  <symbol id="i-leeches" viewBox="0 0 24 24"><path d="M12 3 C12 3 5 10.5 5 15 a7 7 0 0 0 14 0 C19 10.5 12 3 12 3 Z"/></symbol>
-  <symbol id="i-drafts" viewBox="0 0 24 24"><path d="M6 3 H14 L18 7 V21 H6 Z"/><path d="M14 3 V7 H18"/><path d="M9 12 H15"/><path d="M9 16 H15"/></symbol>
-  <symbol id="i-doctor" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 8 V16"/><path d="M8 12 H16"/></symbol>
-  <symbol id="i-lint" viewBox="0 0 24 24"><path d="M12 4 L21 19.5 H3 Z"/><path d="M12 10 V14"/><path d="M12 16.8 v0.01"/></symbol>
-  <symbol id="i-pass" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M8 12.5 L11 15.5 L16 9"/></symbol>
-  <symbol id="i-warn" viewBox="0 0 24 24"><path d="M12 4 L21 19.5 H3 Z"/><path d="M12 9.5 V13.5"/><path d="M12 16.8 v0.01"/></symbol>
-  <symbol id="i-fail" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M9 9 L15 15"/><path d="M15 9 L9 15"/></symbol>
-  <symbol id="i-info" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 11 V16"/><path d="M12 7.8 v0.01"/></symbol>
-  <symbol id="i-skip" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M8 12 H16"/></symbol>
-  <symbol id="i-dot" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4" fill="currentColor" stroke="none"/></symbol>
-</svg>
+<svg xmlns="http://www.w3.org/2000/svg" style="display:none"><symbol id="i-overview" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/></symbol><symbol id="i-decks" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.5 20.5 8 12 12.5 3.5 8Z"/><path d="M3.5 12.2 12 16.7l8.5-4.5"/><path d="M3.5 16.4 12 20.9l8.5-4.5"/></symbol><symbol id="i-forecast" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3.6" y="11.5" width="4.6" height="9" rx="1.2"/><rect x="9.7" y="3.5" width="4.6" height="17" rx="1.2"/><rect x="15.8" y="8" width="4.6" height="12.5" rx="1.2"/></symbol><symbol id="i-leeches" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.2C12 3.2 5.2 10.2 5.2 14.8a6.8 6.8 0 0 0 13.6 0C18.8 10.2 12 3.2 12 3.2Z"/></symbol><symbol id="i-drafts" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h4"/><path d="M13.5 3.5 18 8v1.5"/><path d="M13.5 3.5V8H18"/><path d="M20.1 12.3a1.5 1.5 0 0 1 0 2.1l-6.4 6.4-3.1.7.7-3.1 6.4-6.4a1.5 1.5 0 0 1 2.4.3Z"/></symbol><symbol id="i-doctor" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.6v8.8M7.6 12h8.8"/></symbol><symbol id="i-lint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8 21.2 19.8H2.8Z"/><path d="M12 9.6v3.6"/><circle cx="12" cy="16.5" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-pass" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M7.9 12.4 10.8 15.3 16.2 9.3"/></symbol><symbol id="i-warn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.8 21.2 19.8H2.8Z"/><path d="M12 9.6v3.6"/><circle cx="12" cy="16.5" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-fail" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8.8 8.8 15.2 15.2M15.2 8.8 8.8 15.2"/></symbol><symbol id="i-info" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="7.9" r="1.2" fill="currentColor" stroke="none"/></symbol><symbol id="i-skip" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8 12h8"/></symbol><symbol id="i-dot" viewBox="0 0 24 24" fill="currentColor" stroke="none"><circle cx="12" cy="12" r="4.5" fill="currentColor" stroke="none"/></symbol><metadata></metadata></svg>
diff --git a/src/spool/web/assets/brand/icon-dark.svg b/src/spool/web/assets/brand/icon-dark.svg
index 424c1e1..f8fb28a 100644
--- a/src/spool/web/assets/brand/icon-dark.svg
+++ b/src/spool/web/assets/brand/icon-dark.svg
@@ -1,6 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool">
-  <!-- PLACEHOLDER — replace with final app icon (512x512, also used as apple-touch-icon) -->
-  <rect width="512" height="512" rx="112" fill="#14110f"/>
-  <path d="M256 96 L416 256 L256 416 L96 256 Z" fill="none" stroke="#e0a458" stroke-width="40"/>
-  <circle cx="256" cy="256" r="48" fill="#e8e2d9"/>
-</svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool"><title>spool</title><rect width="512" height="512" rx="112" fill="#14110f"/><rect x="2" y="2" width="508" height="508" rx="110" fill="none" stroke="#332c26" stroke-width="4"/><g transform="translate(256 256) scale(7) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><metadata></metadata></svg>
diff --git a/src/spool/web/assets/brand/icon-light.svg b/src/spool/web/assets/brand/icon-light.svg
index 0ae0442..5e393b6 100644
--- a/src/spool/web/assets/brand/icon-light.svg
+++ b/src/spool/web/assets/brand/icon-light.svg
@@ -1,6 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool">
-  <!-- PLACEHOLDER (light variant) — replace with final app icon -->
-  <rect width="512" height="512" rx="112" fill="#fbf8f1"/>
-  <path d="M256 96 L416 256 L256 416 L96 256 Z" fill="none" stroke="#b45309" stroke-width="40"/>
-  <circle cx="256" cy="256" r="48" fill="#14110f"/>
-</svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="spool"><title>spool</title><rect width="512" height="512" rx="112" fill="#f3eee4"/><rect x="2" y="2" width="508" height="508" rx="110" fill="none" stroke="#cfc6b6" stroke-width="4"/><g transform="translate(256 256) scale(7) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><metadata></metadata></svg>
diff --git a/src/spool/web/assets/brand/logo-dark.svg b/src/spool/web/assets/brand/logo-dark.svg
index 1bed3d6..920b951 100644
--- a/src/spool/web/assets/brand/logo-dark.svg
+++ b/src/spool/web/assets/brand/logo-dark.svg
@@ -1,6 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool">
-  <!-- PLACEHOLDER mark — replace with final brand artwork (see docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) -->
-  <path d="M16 5 L27 16 L16 27 L5 16 Z" fill="none" stroke="#e0a458" stroke-width="2.6"/>
-  <circle cx="16" cy="16" r="3.2" fill="#e8e2d9"/>
-  <text x="36" y="22" font-family="ui-monospace,Menlo,monospace" font-size="18" letter-spacing="1" fill="#e8e2d9">spool</text>
-</svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool"><title>spool</title><g transform="translate(13.6 16) scale(0.56) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><path d="M38.25 11.32 C37.47 9.63 35.91 8.85 34.09 8.85 C31.75 8.85 30.06 10.02 30.06 12.1 C30.06 14.31 32.01 15.09 34.09 15.87 C36.3 16.65 38.12 17.56 38.12 19.9 C38.12 21.98 36.43 23.15 34.09 23.15 C32.14 23.15 30.45 22.37 29.8 20.68 M46.05 8.85V29 M112.35 3V23.15 M46.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M68.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M90.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#e8e2d9" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/><metadata></metadata></svg>
diff --git a/src/spool/web/assets/brand/logo-light.svg b/src/spool/web/assets/brand/logo-light.svg
index 38b4f17..a8a711f 100644
--- a/src/spool/web/assets/brand/logo-light.svg
+++ b/src/spool/web/assets/brand/logo-light.svg
@@ -1,6 +1 @@
-<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool">
-  <!-- PLACEHOLDER mark (light variant) — replace with final brand artwork (see docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) -->
-  <path d="M16 5 L27 16 L16 27 L5 16 Z" fill="none" stroke="#b45309" stroke-width="2.6"/>
-  <circle cx="16" cy="16" r="3.2" fill="#14110f"/>
-  <text x="36" y="22" font-family="ui-monospace,Menlo,monospace" font-size="18" letter-spacing="1" fill="#14110f">spool</text>
-</svg>
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 32" role="img" aria-label="spool"><title>spool</title><g transform="translate(13.6 16) scale(0.56) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#b45309"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#14110f"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#14110f"/></g><path d="M38.25 11.32 C37.47 9.63 35.91 8.85 34.09 8.85 C31.75 8.85 30.06 10.02 30.06 12.1 C30.06 14.31 32.01 15.09 34.09 15.87 C36.3 16.65 38.12 17.56 38.12 19.9 C38.12 21.98 36.43 23.15 34.09 23.15 C32.14 23.15 30.45 22.37 29.8 20.68 M46.05 8.85V29 M112.35 3V23.15 M46.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M68.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M90.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#14110f" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/><metadata></metadata></svg>
diff --git a/src/spool/web/assets/brand/og-image.svg b/src/spool/web/assets/brand/og-image.svg
new file mode 100644
index 0000000..9af2e93
--- /dev/null
+++ b/src/spool/web/assets/brand/og-image.svg
@@ -0,0 +1 @@
+<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" role="img" aria-label="spool"><title>spool</title><rect width="1200" height="630" fill="#14110f"/><g transform="translate(350 315) scale(8) translate(-32 -32)"><path d="M20 15.5L44 21.5v5.4L20 20.9zM20 23.5L44 29.5v5.4L20 28.9zM20 31.5L44 37.5v5.4L20 36.9zM20 39.5L44 45.5v5.4L20 44.9z" fill="#e0a458"/><rect x="13" y="10" width="38" height="8" rx="4" fill="#e8e2d9"/><rect x="13" y="46" width="38" height="8" rx="4" fill="#e8e2d9"/></g><g transform="translate(520 225.4) scale(5.6)"><path d="M10.25 11.32 C9.47 9.63 7.91 8.85 6.09 8.85 C3.75 8.85 2.06 10.02 2.06 12.1 C2.06 14.31 4.01 15.09 6.09 15.87 C8.3 16.65 10.12 17.56 10.12 19.9 C10.12 21.98 8.43 23.15 6.09 23.15 C4.14 23.15 2.45 22.37 1.8 20.68 M18.05 8.85V29 M84.35 3V23.15 M18.05 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M40.15 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0 M62.25 16a7.15 7.15 0 1 0 14.3 0a7.15 7.15 0 1 0 -14.3 0" fill="none" stroke="#e8e2d9" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></g><path d="M372 491C500 575 650 590 870 562S1130 525 1230 565" fill="none" stroke="#e0a458" stroke-width="5" stroke-linecap="round"/><metadata></metadata></svg>
diff --git a/src/spool/web/index.html b/src/spool/web/index.html
index 5d61518..48e05f6 100644
--- a/src/spool/web/index.html
+++ b/src/spool/web/index.html
@@ -5,6 +5,8 @@
 <link rel="icon" type="image/svg+xml" href="/assets/brand/favicon-dark.svg" media="(prefers-color-scheme: dark)">
 <link rel="icon" type="image/svg+xml" href="/assets/brand/favicon-light.svg" media="(prefers-color-scheme: light)">
 <link rel="icon" type="image/svg+xml" href="/assets/brand/favicon-dark.svg">
+<link rel="apple-touch-icon" href="/assets/brand/icon-dark.svg">
+<meta property="og:image" content="/assets/brand/og-image.svg">
 <link rel="stylesheet" href="/styles.css">
 </head><body>
 <header><picture><source srcset="/assets/brand/logo-light.svg" media="(prefers-color-scheme: light)"><img class="logo" src="/assets/brand/logo-dark.svg" alt="spool"></picture><span id="src" class="src"></span><span id="ts" class="src"></span></header>
diff --git a/tests/test_dashboard.py b/tests/test_dashboard.py
index 938ce72..4163068 100644
--- a/tests/test_dashboard.py
+++ b/tests/test_dashboard.py
@@ -223,6 +223,8 @@ class WebAssetTests(unittest.TestCase):
         for f in web.rglob("*"):
             if not f.is_file():
                 continue
+            if f.suffix == ".md":
+                continue  # prose docs (brand-notes.md) may mention http://; not loaded by the page
             text = f.read_text(encoding="utf-8", errors="replace")
             if f.suffix == ".svg":
                 # xmlns namespace is required and local; no external references allowed
@@ -255,10 +257,14 @@ class WebAssetTests(unittest.TestCase):
     def test_brand_files_present(self) -> None:
         brand = dashboard.WEB_DIR / "assets" / "brand"
         for name in ("logo-dark.svg", "logo-light.svg", "favicon-dark.svg",
-                     "favicon-light.svg", "icon-dark.svg", "icon-light.svg", "glyphs.svg"):
+                     "favicon-light.svg", "icon-dark.svg", "icon-light.svg",
+                     "glyphs.svg", "og-image.svg", "brand-notes.md"):
             self.assertTrue((brand / name).is_file(), name)
         for name in ("index.html", "app.js", "styles.css"):
             self.assertTrue((dashboard.WEB_DIR / name).is_file(), name)
+        # size budget from the DASH-002 brief: brand dir must stay <= 40 KB
+        total = sum(f.stat().st_size for f in brand.rglob("*") if f.is_file())
+        self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")
 
 
 if __name__ == "__main__":

```

## Notes for APC AI

- DASH-002 is now `done`. The placeholder→real-art swap was safe precisely
  because the file-name/glyph-id contract was test-pinned before the art landed.
- Designer's operational notes worth keeping: external `<use>` sprite refs don't
  render from `file://` (serve over HTTP — `spool-dashboard` does); at 13 px the
  1.8 stroke renders ≈1 px (legible, but raise sprite `stroke-width` if heavier
  tab icons are wanted); `i-lint`/`i-warn` intentionally share one triangle.
- `scripts/design-bundle.sh` re-run after this merge will pack the *real* art
  into the preview page and manifest for any future design iteration.
