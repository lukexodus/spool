# DASH-004 — Process designer Pack A/B/D asset delivery: installed (26/27 Pack-A ids; `t-wrench` gap tracked)

- **Task:** DASH-004 (process `artifacts/files.zip` per `docs/prompts/DASH-004-PROCESS-ASSETS.md`)
- **Agent:** vibe · **Date:** 2026-11-30 · **Branch/worktree:** `task/DASH-004` @ `../spool-DASH-004` (from master `34d626e`)
- **Status:** `needs-review` (only open item: designer appends `t-wrench`, then → `done`) — `docs/tasks/status.md` row DASH-004; decision addenda under **[D-12]**; patch `patch/DASH-004-vibe-asset-packs.patch`

## Executive Summary

Audited all 12 delivered SVGs in `artifacts/files.zip` (gitignored; `/mnt/user-data/outputs/` was not present on this machine, so the zip named by the process prompt was audited) against `docs/specs/brand-assets-roadmap.md` + the DASH-002 contract. One violation: `tools.svg` (Pack A) carries **26 of the 27 roadmap `t-*` ids — `t-wrench` is missing**. Per the process prompt the delivery was first held (commit `7e1b025`, audit report + `blocked` status); the operator then authorized **proceeding with the delivered 26 ids**. All 12 files were minified (comments + C2PA provenance stripped, whitespace collapsed, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/`. `assets/brand/` untouched; the zip stays in gitignored `artifacts/`. Tests extended and green (92/92), design bundle regenerated (preview lists 39 glyphs), dashboard smoke-tested.

## Audit findings

Method: each file XML-parsed (raw and minified) with ElementTree; symbol ids/attributes extracted; hex colors checked against the DASH-002 palette table; scans for `<script>`, `<text>`, `<image>`, event handlers, external/protocol-relative hrefs, remote URLs.

| File | Raw → min (bytes) | Result |
| :--- | :--- | :--- |
| `tools.svg` (Pack A) | 14369 → 6594 | **26/27 ids — `t-wrench` missing** (the one violation; operator approved proceeding). All 26 symbols conform: `viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"` round caps/joins; root `style="display:none"`; currentColor-only. ≤ 8 KB sprite budget OK |
| `empty-drafts` / `empty-leeches` / `offline` / `error` × dark/light (Pack D) | 8508–8859 → 733–1084 ea | OK: `viewBox="0 0 240 160"`, `role="img"` + `aria-label` + `<title>`, transparent bg, palette-only hexes; `error-*` uses `--bad` (`#e06c5b`/`#dc2626`) for the snapped thread |
| `icon.svg`, `icon-alert.svg`, `icon-offline.svg` (Pack B) | 8191/8292/8366 → 416/517/591 | OK: 24×24 (`width`/`height` + `viewBox`), `role="img"` + `<title>`, **no `<use>`, no `<g>`, no transforms, no `currentColor`** — flat palette hexes (Qt-safe), dark-only palette (bar is dark-only today); alert = `--bad` dot, offline = dimmed mark + × |

Hard rules across all 12 files: no `<script>`/`<text>`/`<image>`/event handlers/external hrefs; **every hex is in the DASH-002 palette table and loom's vermilion `#E2552D` appears nowhere**; C2PA `<metadata><c2pa:manifest>` provenance blocks stripped at minify (mandatory — `test_no_remote_urls_in_assets` rejects non-`w3.org` URLs). Budgets after minify: `tools.svg` 6.6 KB ≤ 8 KB; whole `assets/` tree ≈ 25 KB ≤ 60 KB.

Non-blocking inner-element deviations in `tools.svg` (symbol-level contract intact; reported, not patched): `t-occlusion` `<rect fill="currentColor">` mask, `t-hub` `<path stroke-width="3.4">` dots — deliberate 13 px legibility choices flagged by the designer.

## Implementation details (what changed)

- **Install:** 12 minified SVGs — 9 → `src/spool/web/assets/icons/` (`tools.svg`, `empty-drafts-{dark,light}`, `empty-leeches-{dark,light}`, `offline-{dark,light}`, `error-{dark,light}`), 3 → `omarchy/local.anki/` (`icon.svg`, `icon-alert.svg`, `icon-offline.svg`). No existing file overwritten; `assets/brand/` frozen.
- **`tests/test_dashboard.py`** — new `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/` (brand + icons); asserts the 26 delivered `t-*` ids exist with `viewBox="0 0 24 24"` + full glyph contract attrs and that no non-roadmap id appears (`t-wrench` documented as the known gap; the roadmap's extend-by-adding rule means the designer's later append needs no test change); asserts the 4 Pack D 240×160 dark/light pairs; asserts roadmap budgets (sprite ≤ 8 KB, `assets/` tree ≤ 60 KB); asserts the 3 widget icons exist, parse, are 24×24 and flat (no `<use>`/transform/`currentColor`). The existing remote-URL scan covers the new files automatically (rglobs `web/`).
- **`scripts/apc-bundle.sh`** — `PROFILE_DEV` lists the 12 new files (dev bundles stay representative); running it also auto-refreshed `docs/context/repo-tree.txt` (new `assets/icons/`, widget icons, this report/patch, plus pre-existing REV-003 drift).
- **Packaging:** no change needed — hatchling `packages = ["src/spool"]` ships all of `web/assets/` in the wheel; `test_packaging.py` green.
- **Docs:** `docs/tasks/status.md` DASH-004 → `needs-review`; two **[D-12]** addenda in `docs/decisions/decision-log.md` (blocked audit, then operator-authorized install).

## Verification & test evidence

- `python3 -m unittest discover -s tests` on `task/DASH-004`: **Ran 92 tests — OK** (was 91; +1 new test; includes remote-URL scan over the new SVGs).
- `./scripts/design-bundle.sh` → `bundles/design-bundle-20261130-1750.tar.gz` (48 files); generator printed `preview: 39 glyphs in 2 sprites` and `reference/brand-preview.html` lists all 26 `#t-*` ids + 13 `#i-*`.
- `./scripts/apc-bundle.sh dev` → dev bundle (91 files) contains all 12 new assets; `repo-tree.txt` refreshed.
- Live smoke: `PYTHONPATH=src python3 -m spool.dashboard --port 8090` → `/` 200 `text/html`, `/assets/icons/tools.svg` 200 `image/svg+xml`, `/assets/icons/empty-drafts-dark.svg` 200 svg, `/app.js` 200 js, `/assets/..%2f..%2fpyproject.toml` 404 (traversal guard intact).
- `python3 scripts/validate-report.py docs/reports/DASH-004-vibe-asset-packs.md --require-patch` → PASSED.
- No `app.js`/`index.html` changes — nothing references `t-*` yet (expected per prompt).

## Unblock path to `done`

Designer appends `<symbol id="t-wrench" …>` to `tools.svg`, redelivers; operator re-minifies/installs just that file, reruns the suite, flips status to `done`. No test change needed (roadmap ids are a superset check).

## Git diff (this install step; tracked modifications — verbatim `git diff` with index lines)

```diff
diff --git i/docs/decisions/decision-log.md w/docs/decisions/decision-log.md
index 903ae04..32ce61a 100644
--- i/docs/decisions/decision-log.md
+++ w/docs/decisions/decision-log.md
@@ -118,6 +118,7 @@ This file exists so that across API-credit-limited handoffs between APC AI insta
 
 - **D-12 addendum (DASH-002 delivery, 2026-11-30):** the external designer delivered the real artwork — spool-of-thread mark (flanges in fg, amber thread bands tucked under), outlined-stroke wordmark, bolder 3-band favicon cut, 13-glyph sprite with the pinned ids, plus optional `og-image.svg` and `brand-notes.md`. Files were minified (comments/C2PA provenance stripped, coordinates rounded to 3 decimals) from 74 KB to 12.1 KB total, inside the 40 KB brief budget; `index.html` now also references `og-image` (og:image) and `icon-dark.svg` (apple-touch-icon). The light icon tile uses canvas `#f3eee4` + 1 px `--line` edge as specified. Contract verified by `tests/test_dashboard.py` (80/80 OK).
 - **D-12 addendum (DASH-004 Pack A/B/D processing, 2026-11-30, BLOCKED):** the designer delivered 12 SVGs via `artifacts/files.zip` (gitignored). Audit against `docs/specs/brand-assets-roadmap.md` found `tools.svg` carrying 26 of the 27 Pack-A `t-*` ids — `t-wrench` is missing — so per `docs/prompts/DASH-004-PROCESS-ASSETS.md` ("if any file violates the contract, stop and report rather than patching the art") nothing was installed, no tests were changed, and `assets/brand/` was not touched. Pack B (3 widget icons, 24×24 flat, no `<use>`) and Pack D (8 empty-state illustrations, 240×160 dark+light pairs) conform: palette hexes only, no scripts/`<text>`/external hrefs, no loom vermilion; C2PA provenance blocks are stripped at minify time (minified `tools.svg` = 6.6 KB ≤ 8 KB sprite budget; whole `assets/` tree would be ~25 KB ≤ 60 KB). Unblock path: designer appends `t-wrench` (roadmap rule: extend by adding ids, never rename/remove), redelivers the zip, operator reruns the process prompt steps 3–7. Audit report: `docs/reports/DASH-004-vibe-asset-packs.md`.
+- **D-12 addendum (DASH-004 install, 2026-11-30):** the operator authorized proceeding with the delivered 26 Pack-A ids. All 12 SVGs were minified (comments + C2PA provenance stripped, coordinates rounded to 3 dp; 108 KB → 14.9 KB) and installed: `tools.svg` + 8 Pack D illustrations → `src/spool/web/assets/icons/`, 3 Pack B widget icons → `omarchy/local.anki/` (`assets/brand/` untouched). `tests/test_dashboard.py` gains `WebAssetTests.test_icon_pack_sprites_and_widget_icons`: XML-parses every SVG under `assets/`, pins the 26 delivered `t-*` ids with `viewBox="0 0 24 24"` + `fill="none" stroke="currentColor" stroke-width="1.8"` round caps, rejects non-roadmap ids, asserts the Pack D 240×160 dark/light pairs, the sprite ≤ 8 KB and whole-`assets/` ≤ 60 KB budgets, and the 3 widget icons (24×24, flat — no `<use>`/transform/`currentColor` for Qt). `scripts/apc-bundle.sh` PROFILE_DEV lists the 12 new files; wheel packaging needs no change (`packages = ["src/spool"]`). Verified: 92/92 tests OK; `design-bundle.sh` preview lists 39 glyphs (13 `i-*` + 26 `t-*`); `spool-dashboard` smoke `/` and `/assets/icons/tools.svg` → 200 `image/svg+xml`, traversal still 404. `t-wrench` stays a known gap for the designer to append; status `needs-review` until then. Report: `docs/reports/DASH-004-vibe-asset-packs.md`.
 - **Note for APC:** ID D-12 was not APC-reserved; renumber at merge if needed.
 
 ---
diff --git i/docs/tasks/status.md w/docs/tasks/status.md
index 33849d8..29a7361 100644
--- i/docs/tasks/status.md
+++ w/docs/tasks/status.md
@@ -71,7 +71,7 @@ Live tracker of what is **implemented, verified, and live** right now vs. what i
 | DASH-002 | Brand graphics for `spool-dashboard` (`src/spool/web/assets/brand/` SVGs: logo/favicon/icon dark+light pairs, glyph sprite) — design task for the external agent | `done` | Graphics-only prompt: [docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) — file/glyph contract pinned by tests, loom (`apps/dashboard/web/public/brand`, `app.css`, TUI theme) as cousin style reference, spool amber palette kept; decision slot **D-12**; art delivered by external designer (spool-of-thread mark, 13-glyph sprite, og-image, brand-notes; 12.1 KB total, minified); see [brief](file:///home/lukexodus/projects/spool/docs/prompts/DASH-002-WEB-ASSETS-PROMPT.md) + [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-002-claude-brand-graphics.md) |
 | DASH-003 | Web asset pipeline (code): externalize inline UI to `src/spool/web/` + static serving w/ traversal guard + brand placeholders + light theme | `done` | `dashboard.py` serves `web/{index.html,app.js,styles.css}` and `web/assets/brand/*` (dark+light variants), `/favicon.ico`, inline JSON fallback if assets missing; 80/80 tests incl. traversal/no-remote-URL/glyph-contract; wheel verified to contain all 7 web files; see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-003-vibe-web-asset-pipeline.md) |
 | OPS-004 | `scripts/design-bundle.sh` — pack the DASH-002 graphics brief (prompt + live web assets + loom style reference + preview page + sha256 manifest) for the external designer | `done` | `bundles/design-bundle-*.tar.gz` (34 files, ~29 KB, checksums verified); guards missing prompt/brand dir, `--allow-missing-loom`; see [report](file:///home/lukexodus/projects/spool/docs/reports/OPS-004-vibe-design-bundle.md) |
-| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `blocked` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Pack A/B/D delivered in `artifacts/files.zip`; processing audit **blocked** — `tools.svg` has 26 of 27 Pack-A ids (`t-wrench` missing), nothing installed per `docs/prompts/DASH-004-PROCESS-ASSETS.md` stop rule; see [audit report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
+| DASH-004 | Future asset packs (tool glyph sprite, bar-widget icons, per-app icons, empty-states, doc diagrams, notify icons) | `needs-review` | Spec ready for the design agent: [docs/specs/brand-assets-roadmap.md](file:///home/lukexodus/projects/spool/docs/specs/brand-assets-roadmap.md) (Packs A–F, priorities P1–P3 mapped to roadmap FUT ids); shipped inside `design-bundle.sh` output as `prompt/FUTURE-ASSETS-SPEC.md`; see [spec report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-future-assets-spec.md). Pack A/B/D delivered in `artifacts/files.zip` and installed (12 SVGs, minified 108 KB → 14.9 KB): `tools.svg` + 8 empty-state illustrations → `src/spool/web/assets/icons/`, 3 widget icons → `omarchy/local.anki/`; 92/92 tests OK incl. new `test_icon_pack_sprites_and_widget_icons`; design-bundle preview lists 39 glyphs (13 `i-*` + 26 `t-*`); dashboard smoke `/` + `/assets/icons/tools.svg` 200 svg. **needs-review** only for `t-wrench` (26/27 Pack-A ids delivered; designer to append it per extend-by-adding rule, then → `done`); see [report](file:///home/lukexodus/projects/spool/docs/reports/DASH-004-vibe-asset-packs.md) |
 | REV-001 | Apply neon independent-review fixes (hardened dashboard server, ?days= passthrough, rendered degradation chips, MCP bulk-approve confirm gate, hermetic tests, doc count refresh) | `done` | 81/81 tests OK incl. new %00/symlink/fallback/days-query tests; decision **D-13**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-001-vibe-neon-review-fixes.md) |
 | REV-002 | Apply neon round-2 review (timer leak, MCP file-write confinement, forecast overdue fix, test/doc drift) | `done` | 83/83 tests OK; forecast calibrated vs live Anki (due 6297/new 3082); decision **D-14**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-002-vibe-neon-round2-fixes.md) |
 | REV-003 | Apply neon round-3 review (offline pull data-loss blocker, MCP narrowing, directive injection, crash fixes, sweep foot-gun, SQL/tier fixes) | `done` | 91/91 tests OK; offline pull field mapping verified live (Basic/Cloze mapped, custom models refused); decision **D-15**; see [report](file:///home/lukexodus/projects/spool/docs/reports/REV-003-vibe-neon-round3-fixes.md) |
diff --git i/scripts/apc-bundle.sh w/scripts/apc-bundle.sh
index 1e6b116..7642b4e 100755
--- i/scripts/apc-bundle.sh
+++ w/scripts/apc-bundle.sh
@@ -59,6 +59,9 @@ PROFILE_DEV=(
   src/spool/loom_hook.py
   src/spool/image_occlusion.py
   omarchy/local.anki/BarWidget.qml
+  omarchy/local.anki/icon.svg
+  omarchy/local.anki/icon-alert.svg
+  omarchy/local.anki/icon-offline.svg
   src/spool/mcp_server.py
   src/spool/dash_data.py
   src/spool/dashboard.py
@@ -75,6 +78,15 @@ PROFILE_DEV=(
   src/spool/web/assets/brand/glyphs.svg
   src/spool/web/assets/brand/og-image.svg
   src/spool/web/assets/brand/brand-notes.md
+  src/spool/web/assets/icons/tools.svg
+  src/spool/web/assets/icons/empty-drafts-dark.svg
+  src/spool/web/assets/icons/empty-drafts-light.svg
+  src/spool/web/assets/icons/empty-leeches-dark.svg
+  src/spool/web/assets/icons/empty-leeches-light.svg
+  src/spool/web/assets/icons/offline-dark.svg
+  src/spool/web/assets/icons/offline-light.svg
+  src/spool/web/assets/icons/error-dark.svg
+  src/spool/web/assets/icons/error-light.svg
   docs/specs/phase4-core-architecture.md
   docs/specs/brand-assets-roadmap.md
   config/study-profiles.json
diff --git i/tests/test_dashboard.py w/tests/test_dashboard.py
index 161bf66..130760d 100644
--- i/tests/test_dashboard.py
+++ w/tests/test_dashboard.py
@@ -332,6 +332,66 @@ class WebAssetTests(unittest.TestCase):
         total = sum(f.stat().st_size for f in brand.rglob("*") if f.is_file())
         self.assertLessEqual(total, 40 * 1024, f"brand dir is {total} bytes")
 
+    def test_icon_pack_sprites_and_widget_icons(self) -> None:
+        """DASH-004: Pack A tools sprite + Pack D illustrations under assets/icons/,
+        Pack B widget icons in omarchy/local.anki/. Remote-URL scan above already
+        covers the new files (it rglobs all of web/)."""
+        import xml.etree.ElementTree as ET
+        NS = "{http://www.w3.org/2000/svg}"
+        assets = dashboard.WEB_DIR / "assets"
+        # every SVG under assets/ (brand + icons) must be valid XML
+        svgs = sorted(assets.rglob("*.svg"))
+        self.assertTrue(svgs)
+        for f in svgs:
+            root = ET.fromstring(f.read_text(encoding="utf-8"))
+            self.assertEqual(root.tag, NS + "svg", f.name)
+        # Pack A sprite — ids from docs/specs/brand-assets-roadmap.md. t-wrench is a
+        # known gap (designer delivered 26/27; operator approved proceeding, tracked in
+        # status.md + D-12 addendum); the sprite may only grow by adding roadmap ids.
+        ROADMAP_T = ["t-capture", "t-triage", "t-sync", "t-conflict", "t-merge",
+                     "t-loom", "t-yomitan", "t-shadow", "t-bridge", "t-occlusion",
+                     "t-mcp", "t-review", "t-audio", "t-globe", "t-book", "t-wrench",
+                     "t-code", "t-bell", "t-calendar", "t-search", "t-refresh",
+                     "t-external", "t-hub", "t-gear", "t-plus", "t-trash", "t-edit"]
+        DELIVERED_T = [i for i in ROADMAP_T if i != "t-wrench"]
+        tools = assets / "icons" / "tools.svg"
+        self.assertLessEqual(tools.stat().st_size, 8 * 1024, "roadmap rule 6: sprite <= 8 KB")
+        root = ET.fromstring(tools.read_text(encoding="utf-8"))
+        self.assertEqual(root.get("style"), "display:none", "sprite root hidden")
+        symbols = {s.get("id"): s for s in root.iter(NS + "symbol")}
+        for tid in DELIVERED_T:
+            self.assertIn(tid, symbols, tid)
+            s = symbols[tid]
+            self.assertEqual(s.get("viewBox"), "0 0 24 24", tid)
+            self.assertEqual(s.get("fill"), "none", tid)
+            self.assertEqual(s.get("stroke"), "currentColor", tid)
+            self.assertEqual(s.get("stroke-width"), "1.8", tid)
+            self.assertEqual(s.get("stroke-linecap"), "round", tid)
+            self.assertEqual(s.get("stroke-linejoin"), "round", tid)
+        for tid in symbols:  # never rename/remove; only roadmap ids allowed
+            self.assertIn(tid, ROADMAP_T, tid)
+        # Pack D illustrations: 240x160 dark+light pairs
+        for stem in ("empty-drafts", "empty-leeches", "offline", "error"):
+            for variant in ("dark", "light"):
+                f = assets / "icons" / f"{stem}-{variant}.svg"
+                self.assertTrue(f.is_file(), f.name)
+                r = ET.fromstring(f.read_text(encoding="utf-8"))
+                self.assertEqual(r.get("viewBox"), "0 0 240 160", f.name)
+        # roadmap rule 6: whole assets/ tree <= 60 KB
+        total = sum(f.stat().st_size for f in assets.rglob("*") if f.is_file())
+        self.assertLessEqual(total, 60 * 1024, f"assets tree is {total} bytes")
+        # Pack B widget icons: exist, 24x24, flat (no <use>/transform/currentColor) for Qt SVG
+        widget = Path(__file__).resolve().parent.parent / "omarchy" / "local.anki"
+        for name in ("icon.svg", "icon-alert.svg", "icon-offline.svg"):
+            f = widget / name
+            self.assertTrue(f.is_file(), name)
+            text = f.read_text(encoding="utf-8")
+            r = ET.fromstring(text)
+            self.assertEqual(r.get("viewBox"), "0 0 24 24", name)
+            self.assertNotIn(NS + "use", [e.tag for e in r.iter()], name)
+            self.assertFalse(any(e.get("transform") for e in r.iter()), name)
+            self.assertNotIn("currentColor", text, name)
+
 
 class HardeningTests(unittest.TestCase):
     """REV-002: PayloadCache behavior + whole-brand XML validity."""
```

New files added by the same commit (full contents in `patch/DASH-004-vibe-asset-packs.patch`): `src/spool/web/assets/icons/` — `tools.svg`, `empty-drafts-dark.svg`, `empty-drafts-light.svg`, `empty-leeches-dark.svg`, `empty-leeches-light.svg`, `offline-dark.svg`, `offline-light.svg`, `error-dark.svg`, `error-light.svg`; `omarchy/local.anki/` — `icon.svg`, `icon-alert.svg`, `icon-offline.svg`.

## Items flagged for APC AI attention

1. **`t-wrench` gap** — 26/27 Pack-A ids delivered; designer to append it. Status `needs-review` until then.
2. **Inner-element deviations** (`t-occlusion` filled rect, `t-hub` stroke-width 3.4) — decide whether the glyph contract should formally allow per-element overrides (cf. DASH-002's `i-dot` exception) or pull them back to 1.8/none.
3. The design bundle lacked `brand-notes.md`; palette audited against the DASH-002 prompt table (identical to `src/spool/web/assets/brand/brand-notes.md`). Bundle README "What to deliver" still describes round one — cosmetic, left alone.
4. `BarWidget.qml` does not reference `icon*.svg` yet (renders a nerd-font glyph + text); Pack B is installed-ready for the future widget state icons (FUT-010 follow-up).
