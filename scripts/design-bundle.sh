#!/usr/bin/env bash
# design-bundle.sh — pack the DASH-002 graphics brief for an external designer agent.
#
# Bundles, into one archive:
#   prompt/            the graphics-only brief (docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md)
#   spool-web/         the live dashboard frontend being decorated (index/app.js/styles.css)
#                      and the brand directory with the placeholder SVGs to replace
#   spool-code/        dashboard.py (serving rules) + tui.py (◈ header, glyph usage)
#   loom-reference/    loom's brand SVGs, dashboard theme tokens, TUI theme + overview
#   reference/         brand-preview.html (placeholders at real display sizes, dark+light)
#
# Usage: ./scripts/design-bundle.sh [--allow-missing-loom] [--out DIR]
# Output: bundles/design-bundle-YYYYmmdd-HHMM.tar.gz (+ MANIFEST.txt inside)

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOOM_DIR="${LOOM_DIR:-$HOME/projects/loom}"
PROMPT="$REPO_ROOT/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md"
WEB="$REPO_ROOT/src/spool/web"
BRAND="$WEB/assets/brand"
OUT_DIR="${DESIGN_BUNDLE_DIR:-$REPO_ROOT/bundles}"
ALLOW_MISSING=0

while [[ $# -gt 0 ]]; do
  case "$1" in
  --allow-missing-loom) ALLOW_MISSING=1; shift ;;
  --out) OUT_DIR="$2"; shift 2 ;;
  -h | --help)
    sed -n '2,16p' "${BASH_SOURCE[0]}"
    exit 0
    ;;
  *)
    echo "ERROR: unknown option: $1" >&2
    exit 2
    ;;
  esac
done

[[ -f "$PROMPT" ]] || { echo "ERROR: missing prompt: $PROMPT" >&2; exit 1; }
[[ -d "$BRAND" ]] || { echo "ERROR: missing brand dir: $BRAND" >&2; exit 1; }

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT INT TERM
mkdir -p "$STAGE/prompt" "$STAGE/spool-web/assets/brand" "$STAGE/spool-code" \
  "$STAGE/loom-reference/brand" "$STAGE/reference"

# --- spool side -------------------------------------------------------------
cp "$PROMPT" "$STAGE/prompt/"
SPEC="$REPO_ROOT/docs/specs/brand-assets-roadmap.md"
[[ -f "$SPEC" ]] && cp "$SPEC" "$STAGE/prompt/FUTURE-ASSETS-SPEC.md"
cp "$WEB/index.html" "$WEB/app.js" "$WEB/styles.css" "$STAGE/spool-web/"
cp "$BRAND"/*.svg "$STAGE/spool-web/assets/brand/"
cp "$BRAND"/brand-notes.md "$STAGE/spool-web/assets/brand/" 2>/dev/null || true
# REV-001: future icon packs (assets/icons/, e.g. tools.svg) ship too, if present
if [[ -d "$WEB/assets/icons" ]]; then
  mkdir -p "$STAGE/spool-web/assets/icons"
  cp "$WEB"/assets/icons/* "$STAGE/spool-web/assets/icons/" 2>/dev/null || true
fi
cp "$REPO_ROOT/src/spool/dashboard.py" "$STAGE/spool-code/"
cp "$REPO_ROOT/src/spool/tui.py" "$STAGE/spool-code/"

# --- loom reference (design language only) ----------------------------------
loom_missing=0
if [[ -d "$LOOM_DIR/apps/dashboard/web/public/brand" ]]; then
  cp "$LOOM_DIR/apps/dashboard/web/public/brand"/*.svg "$STAGE/loom-reference/brand/"
else
  loom_missing=1
fi
for f in apps/dashboard/web/src/app.css apps/dashboard/web/index.html \
  apps/tui/src/loom_tui/theme.py apps/tui/src/loom_tui/views/overview.py; do
  src="$LOOM_DIR/$f"
  if [[ -f "$src" ]]; then
    case "$f" in
    *.py) cp "$src" "$STAGE/loom-reference/tui-$(basename "$f")" ;;
    */app.css) cp "$src" "$STAGE/loom-reference/dashboard-app.css" ;;
    *.html) cp "$src" "$STAGE/loom-reference/dashboard-index.html" ;;
    esac
  else
    loom_missing=1
  fi
done
if [[ $loom_missing -eq 1 ]]; then
  if [[ $ALLOW_MISSING -eq 1 ]]; then
    echo "WARN: loom reference incomplete (LOOM_DIR=$LOOM_DIR); continuing." >&2
  else
    echo "ERROR: loom reference files missing under $LOOM_DIR (use --allow-missing-loom to skip)." >&2
    exit 1
  fi
fi

# --- README for the designer ------------------------------------------------
cat >"$STAGE/README.md" <<'EOF'
# spool dashboard — design bundle (frozen brand + extensible icon packs)

Everything needed to design spool's dashboard brand assets.

| Path | What it is |
| :--- | :--- |
| `prompt/DASH-002-WEB-ASSETS-PROMPT.md` | **The task.** Read this first; it is the authoritative spec. |
| `prompt/FUTURE-ASSETS-SPEC.md` | Forward-looking inventory of icons/graphics for future features (Pack A–F) — use when the task is not the shipped brand |
| `spool-web/` | The live dashboard frontend. `assets/brand/` holds the shipped brand art (frozen contract); `assets/icons/` is where future packs (e.g. `tools.svg` `t-*` glyphs) go. |
| `spool-code/dashboard.py` | How the files are served (static from `src/spool/web/`, `/favicon.ico` → `favicon-dark.svg`). |
| `spool-code/tui.py` | spool's curses TUI — same `◈` header mark; glyphs must feel consistent with it. |
| `loom-reference/brand/` | loom's brand SVGs (mark / wordmark / app icon, dark+light). spool is loom's cousin: borrow the *structure*, not the hue. |
| `loom-reference/dashboard-app.css` | loom's dashboard theme tokens (dark + light, density scale). |
| `loom-reference/dashboard-index.html` | loom's favicon `media="(prefers-color-scheme: …)"` pattern. |
| `loom-reference/tui-theme.py`, `tui-overview.py` | loom's terminal design language (status glyphs, `━`/`─` bars, sparklines). |
| `reference/brand-preview.html` | Open in a browser: current placeholders at real display sizes on dark and light canvas. |
| `MANIFEST.txt` | sha256 + sizes + git commit of this snapshot. |

## What to deliver

Two asset areas, different rules:
- `spool-web/assets/brand/` — **frozen contract** (already shipped by DASH-002:
  `logo|favicon|icon` dark+light pairs, `glyphs.svg` with pinned `i-*` ids,
  `og-image.svg`, `brand-notes.md`). Do not modify — tests pin it.
- `spool-web/assets/icons/` — **extensible packs** per `prompt/FUTURE-ASSETS-SPEC.md`
  (Pack A `tools.svg` with `t-*` symbols, Pack D empty-state illustrations).
  DASH-004 packs are already delivered there; extend by adding ids/files only.
Do not modify `.py` / `.html` / `.css` / `.js`.

Return each as complete SVG source. The operator drops them in place and runs
`python3 -m unittest tests.test_dashboard -v` plus `spool-dashboard`.
EOF

# --- preview page (generated from the real brand dir) -----------------------
python3 - "$STAGE/spool-web/assets" "$STAGE/reference/brand-preview.html" <<'PY'
import re
import sys
from pathlib import Path

assets, out = Path(sys.argv[1]), Path(sys.argv[2])
sprites = sorted(assets.rglob("*.svg"))
# REV-001/002: any sprite (brand i-*, future icons t-*); parse real XML so attribute order can't hide ids
import xml.etree.ElementTree as ET
NS = "{http://www.w3.org/2000/svg}"
by_file = {}
for f in sprites:
    try:
        root = ET.fromstring(f.read_text(encoding="utf-8"))
    except ET.ParseError:
        continue
    ids = [s.get("id") for s in root.iter(NS + "symbol") if s.get("id")]
    if ids:
        by_file[f] = ids

def glyph_row() -> str:
    cells = "".join(
        f'<figure><svg class="gi"><use href="../spool-web/assets/{f.relative_to(assets)}#{g}"/></svg>'
        f"<figcaption>{g}</figcaption></figure>"
        for f, ids in by_file.items() for g in ids)
    return f'<div class="row">{cells}</div>'

# DASH-004: non-sprite SVGs under assets/icons/ are the Pack D illustrations
illus = []
for f in sprites:
    if f.parent.name != "icons":
        continue
    try:
        r = ET.fromstring(f.read_text(encoding="utf-8"))
    except ET.ParseError:
        continue
    if not any(s.get("id") for s in r.iter(NS + "symbol")):
        illus.append(f)

def illus_row(variant: str) -> str:
    cells = "".join(
        f'<figure><img class="il" src="../spool-web/assets/{f.relative_to(assets)}" alt="{f.stem}">'
        f"<figcaption>{f.name}</figcaption></figure>"
        for f in illus if f.name.endswith(f"-{variant}.svg"))
    return f'<div class="row">{cells}</div>'

html = f"""<!doctype html><meta charset="utf-8"><title>spool brand preview</title>
<style>
body{{margin:0;font:13px/1.5 ui-monospace,Menlo,monospace}}
.pane{{padding:24px}} .dark{{background:#14110f;color:#e8e2d9}}
.light{{background:#f3eee4;color:#14110f}}
h2{{font-size:13px;letter-spacing:.08em;text-transform:uppercase;opacity:.7;margin:0 0 14px}}
.row{{display:flex;gap:22px;align-items:flex-end;flex-wrap:wrap;margin-bottom:22px}}
figure{{margin:0;display:flex;flex-direction:column;align-items:center;gap:6px}}
figcaption{{font-size:10px;opacity:.6}}
img.logo{{height:22px}} img.fav{{width:32px;height:32px}} img.icon{{width:96px;height:96px}}
.gi{{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:1.8;
     stroke-linecap:round;stroke-linejoin:round}}
.il{{width:240px;height:160px}}
.accent{{color:#e0a458}} .ok{{color:#7fb069}} .bad{{color:#e06c5b}}
</style>
<section class="pane dark">
  <h2>dark canvas #14110f — header logo at 22px, favicon 32px, icon 96px</h2>
  <div class="row">
    <figure><img class="logo" src="../spool-web/assets/brand/logo-dark.svg" alt=""><figcaption>logo-dark · 22px</figcaption></figure>
    <figure><img class="fav" src="../spool-web/assets/brand/favicon-dark.svg" alt=""><figcaption>favicon-dark · 32px</figcaption></figure>
    <figure><img class="icon" src="../spool-web/assets/brand/icon-dark.svg" alt=""><figcaption>icon-dark · 96px</figcaption></figure>
  </div>
  <h2>glyph sprites at 13px (currentColor: default / accent / ok / bad)</h2>
  {glyph_row()}
  <div class="row accent">{glyph_row()}</div>
  <div class="row ok">{glyph_row()}</div>
  <div class="row bad">{glyph_row()}</div>
  <h2>empty-state illustrations · 240×160 (dark variants)</h2>
  {illus_row("dark")}
</section>
<section class="pane light">
  <h2>light canvas #f3eee4</h2>
  <div class="row">
    <figure><img class="logo" src="../spool-web/assets/brand/logo-light.svg" alt=""><figcaption>logo-light · 22px</figcaption></figure>
    <figure><img class="fav" src="../spool-web/assets/brand/favicon-light.svg" alt=""><figcaption>favicon-light · 32px</figcaption></figure>
    <figure><img class="icon" src="../spool-web/assets/brand/icon-light.svg" alt=""><figcaption>icon-light · 96px</figcaption></figure>
  </div>
  <h2>glyph sprites at 13px + illustrations (light variants)</h2>
  {glyph_row()}
  {illus_row("light")}
</section>
"""
out.write_text(html, encoding="utf-8")
print(f"preview: {sum(len(v) for v in by_file.values())} glyphs in {len(by_file)} sprites, {len(illus)} illustrations")
PY

# --- manifest ---------------------------------------------------------------
{
  echo "Design bundle: DASH-002 (spool dashboard brand graphics)"
  echo "Timestamp (UTC): $(date -u +'%Y-%m-%dT%H:%M:%SZ')"
  echo "Spool commit: $(git -C "$REPO_ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
  echo "Loom dir: $LOOM_DIR"
  echo ""
  echo "Files (SHA256, Size in bytes, Path):"
  (cd "$STAGE" && find . -type f ! -name MANIFEST.txt -printf '%P\n' | sort | while read -r f; do
    printf '%s  %s  %s\n' "$(sha256sum "$f" | awk '{print $1}')" "$(wc -c <"$f" | tr -d ' ')" "$f"
  done)
} >"$STAGE/MANIFEST.txt"

# --- archive ----------------------------------------------------------------
mkdir -p "$OUT_DIR"
OUT="$OUT_DIR/design-bundle-$(date +%Y%m%d-%H%M).tar.gz"
tar -czf "$OUT" -C "$STAGE" .
printf '%s\n' "==================================================" \
  "Design bundle created!" \
  "Archive: $OUT" \
  "Size:    $(wc -c <"$OUT" | tr -d ' ') bytes" \
  "Files:   $(cd "$STAGE" && find . -type f | wc -l | tr -d ' ')" \
  "Verify:  tar -xzf $OUT -C /tmp/design && (cd /tmp/design && awk '/^[0-9a-f]{64}/ {print \$1 \"  \" \$3}' MANIFEST.txt | sha256sum -c -)" \
  "=================================================="
