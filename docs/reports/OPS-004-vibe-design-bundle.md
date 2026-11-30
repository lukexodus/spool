# OPS-004 — `design-bundle.sh`: pack the DASH-002 graphics brief for the designer agent

- **Task ID:** OPS-004
- **Agent:** vibe
- **Commit:** `70076ae` (impl), `4eb7e92` (patch export)
- **Patch:** `patch/OPS-004-vibe-design-bundle.patch`
- **Artifact:** `bundles/design-bundle-20261130-1048.tar.gz` (gitignored, local)

## Summary

The operator needed a single uploadable archive for the Claude instance that
designs spool's dashboard graphics (task DASH-002). `scripts/apc-bundle.sh` only
packs spool's own repo, and the brief needs **loom**'s brand/theme files as style
reference — so this adds a dedicated, reusable packer:
`./scripts/design-bundle.sh` → `bundles/design-bundle-YYYYmmdd-HHMM.tar.gz`.

**Confirmed for the operator:** `docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md` is
the prompt for that Claude — the bundle ships it at
`prompt/DASH-002-WEB-ASSETS-PROMPT.md`.

## Bundle contents (34 files, ~29 KB)

| Path | Contents |
| :--- | :--- |
| `prompt/` | `DASH-002-WEB-ASSETS-PROMPT.md` — the graphics-only brief |
| `spool-web/` | live `index.html`, `app.js`, `styles.css` + `assets/brand/*.svg` placeholders to replace |
| `spool-code/` | `dashboard.py` (serving rules, `/favicon.ico` mapping), `tui.py` (the `◈` header / glyph usage) |
| `loom-reference/brand/` | 14 loom SVGs: mark/wordmark/app-icon dark+light + per-app icons |
| `loom-reference/dashboard-app.css` | loom dashboard theme tokens (dark + light + density) |
| `loom-reference/dashboard-index.html` | loom's favicon `prefers-color-scheme` pattern |
| `loom-reference/tui-theme.py`, `tui-overview.py` | loom TUI design language (status glyphs, `━`/`─` bars, sparklines) |
| `reference/brand-preview.html` | generated from the real brand dir: placeholders at true display sizes (logo 22 px, favicon 32 px, icon 96 px) and all 13 glyphs at 13 px on dark + light canvas |
| `README.md` | how to read the bundle + exactly what to deliver |
| `MANIFEST.txt` | sha256 + byte size per file, UTC timestamp, spool commit |

## Implementation details

- `--out DIR` (or `DESIGN_BUNDLE_DIR`), `LOOM_DIR` override for loom's path,
  `--allow-missing-loom` escape hatch; hard failure if the prompt or
  `src/spool/web/assets/brand/` is missing, or if loom reference files are
  absent without the flag.
- The preview page is generated at pack time by a small inline Python block that
  parses glyph ids out of `glyphs.svg` — so it stays correct after the designer
  replaces the sprite.
- Staging happens in `mktemp -d` with a trap cleanup; archive is created with
  `tar -czf` from the staging root and a manifest written before packing.

## Verification

```
$ ./scripts/design-bundle.sh
preview: 13 glyphs
Archive: .../bundles/design-bundle-20261130-1048.tar.gz
Size:    29066 bytes
Files:   34

$ tar -xzf bundles/design-bundle-*.tar.gz -C $TMP && (cd $TMP && awk '/^[0-9a-f]{64}/ {print $1 "  " $3}' MANIFEST.txt | sha256sum -c -)
33 checksums: all OK, 0 failures  (33 files + MANIFEST.txt = 34)
```

Bug found and fixed during verification: `loom-reference/dashboard-app.css` was
silently skipped because the `case` pattern `app.css` never matched the full
relative path — changed to `*/app.css`, re-packed, and confirmed the theme-token
file is present in the archive.

No Python code changed, so the 80-test suite is unaffected (last full run:
`Ran 80 tests ... OK` on master before this commit).

## Diff

```diff
diff --git a/docs/tasks/status.md b/docs/tasks/status.md
index cbed22a..ed7e468 100644
--- a/docs/tasks/status.md
+++ b/docs/tasks/status.md
@@ -70,6 +70,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | DASH-001 | `spool-dashboard` web UI (:8090) + `spool-tui` curses dashboard, shared `dash_data` payload | `done` | Zero-dep (stdlib http.server + curses), loom-style single-port dashboard: overview KPIs, retention vs tier targets, forecast, leeches, drafts, doctor, lint; `--print` headless TUI frame; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-001-vibe-dashboard-tui.md) |
 | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `open` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-vibe-asset-prompt.md) |
 | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
+| OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
 
 ### Phase 4 backlog (`open`) — full descriptions in `docs/tasks/high-level-tasks.md`
 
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

```

## Notes for APC AI

- DASH-002 remains `open` (graphics pending); this tooling just makes its handoff
  uploadable and repeatable: after the designer delivers, re-running the script
  picks up the new SVGs in the preview page and manifest.
- `bundles/` is gitignored — the archive is an operator artifact, not committed;
  the script itself is tracked.
