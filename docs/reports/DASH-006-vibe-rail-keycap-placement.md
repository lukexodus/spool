# DASH-006 — Rail keycap placement fix (sidebar digit clipping the pill outline)

**Agent:** `vibe` (Mistral Vibe CLI)
**Commit:** `bae48b9` — `fix(DASH-006): keep rail shortcut digits inside the pill outline`
**Patch:** [`patch/DASH-006-vibe-rail-keycap-placement.patch`](../../patch/DASH-006-vibe-rail-keycap-placement.patch)
**Follows:** `DASH-006` (`ecbab95`), which introduced the `1–7` keycaps on the icon rail.

---

## Executive Summary

Operator report (with screenshot): on the web dashboard's left icon rail the
`1`–`7` shortcut digits touch / overlap the rounded outline of the rail button,
most visibly on the active item, where the digit also sat on top of the 2px
inset accent stripe.

Root cause: `#rail .kc` was absolutely pinned at `bottom:2px;left:4px` inside a
`46×44` pill with `border-radius:12px`. The digit's ink box landed **exactly on
the bottom-left corner arc** — geometrically 0.00px clear of the outline, i.e.
grazing it — and horizontally it started 4px from the left edge, 2px from the
active item's accent stripe.

Fix: the pill now reserves a dedicated band for the hint (`46×52` with
`padding-bottom:10px`, glyph centred in the remaining `42px`) and the digit is
centred under the glyph at `bottom:6px`. Result: **6px clearance** to the pill
outline, 7px gap under the glyph, 12px above it.

Scope: one file (`src/spool/web/styles.css`), rail only. No markup, no JS, no
behaviour, no palette change.

---

## Implementation Details

`src/spool/web/styles.css`, rail block (~line 52):

| Property | Before | After |
| :--- | :--- | :--- |
| `#rail button` size | `46px × 44px` | `46px × 52px` |
| `#rail button` padding | — | `padding-bottom:10px` (glyph centres in the upper 42px) |
| `#rail .kc` position | `bottom:2px;left:4px` | `bottom:6px;left:0;right:0` |
| `#rail .kc` alignment | left | `text-align:center` (centred under the glyph) |
| `#rail .kc` opacity | `.78` | `.72` (sits quieter as a band under the icon) |
| `@media (max-width:900px)` `#rail button` | `42px × 38px` | `42px × 38px; padding-bottom:0` |

Notes:

- The rail column is `72px` wide with `10px` side padding (`52px` content), so a
  `46px`-wide pill still has 3px of gutter on each side — the horizontal metrics
  the operator already approved are untouched; only the vertical rhythm changed.
- Narrow screens keep hiding the hint entirely (`.kc{display:none}`), so the
  media query resets `padding-bottom:0` to keep the glyph optically centred in the
  `38px` strip button.
- Rail height grows `372px → 428px` (7 × 52 + 6 × 6 gap + 28 padding): still fits
  any viewport ≥ ~484px tall, well under the `height:calc(100vh - 56px)` sticky
  rail. No scroll container was added.
- The badge (`.bdg`, `top:4px;right:3px`) is unchanged; the glyph moved up 1px
  (`13px → 12px` from the top), so badge/glyph overlap is marginally *less* than
  before, never more.
- A short CSS comment above `#rail button` records why the pill is taller than the
  glyph, so a future agent does not "tighten" the rail and reintroduce the clip.

Decision log: **no new decision is required.** This is a pixel-level correction
inside the DASH-002 token system and the `[D-22]`/`[D-30]` rail design — no
architectural or implementation choice was made that the log does not already
cover. No reserved decision ID was supplied with this request, and none was
invented (per `AGENTS.md` § *Parallel work and worktrees* item 4).

---

## Verification & Test Evidence

### 1. Geometry check (the actual defect, before vs after)

Rounded-rect clearance of a 9px monospace digit's ink box (≈5.5×7px) to the pill
outline, radius 12px, computed over a densely sampled boundary:

```text
before pill 46x44  digit ink x[4.0,9.5] y[35.0,42.0]  ->  0.00px to the pill outline
after  pill 46x52  digit ink x[20.2,25.8] y[39.0,46.0]  -> +6.00px to the pill outline
after  icon y[12,30], digit y[39,46] -> 7px gap icon->digit, 6px bottom, 12px top
```

`0.00px` is the reported bug stated numerically: the digit's top-left corner sat
on the corner arc, and with the corner arc tangent the glyph edge is inside the
accent-tinted pill while its antialiased edge straddles the outline. After the
change the ink is 6px inside on the nearest edge and ~20px from the left accent
stripe.

### 2. Stylesheet integrity

```text
braces balanced: True 167 167
  'padding-bottom:10px': 1
  'bottom:6px': 1
  'left:0;right:0;text-align:center': 1
  'padding-bottom:0': 1
```

### 3. Canonical suites (clean tree at `bae48b9`)

```text
$ python3 scripts/audit_hygiene.py
Spool hygiene audit OK (0 violations).

$ bash scripts/run-tests.sh
modules: 20  workers: 8  wall: 34.5s
RESULT: all 20 modules OK

$ python3 -m unittest discover -s tests
Ran 235 tests in 65.575s
OK
```

`test_loom_shell_structure` (which pins `#rail` and the `@media (max-width:900px)`
collapse) and `test_dash006_web_polish_and_tui_dynamic_widths` both pass, so the
`1–7` keycap contract and the narrow-screen collapse are intact.

### 4. Visual verification — **not performed, blocked**

`chromium --headless --screenshot` (used for the earlier `FUT-018`/`DASH-006`
screenshot rounds) was refused by the sandbox policy in this session — three
attempts, all `tool_denied`, including a purely local `file://` harness built
from the live `styles.css` + `glyphs.svg`. No other browser/screenshot tool is
exposed. **This change is verified analytically and by test suite, not by
rendered pixels.** The geometry is deterministic CSS (absolute positioning inside
a fixed-size border-box), so the arithmetic is exact, but the operator should
still eyeball the rail once — light *and* dark, active and hover states.

---

## Git Diff

```diff
diff --git c/src/spool/web/styles.css w/src/spool/web/styles.css
index a52a242..1285842 100644
--- c/src/spool/web/styles.css
+++ w/src/spool/web/styles.css
@@ -52,11 +52,15 @@ html[data-theme="light"] #topbar .logo-light{display:block}
 /* ---------- left rail (loom's icon rail: glyph + live badge) ---------- */
 #rail{grid-area:rail;display:flex;flex-direction:column;gap:6px;padding:14px 10px;
   border-right:1px solid var(--line);align-items:center;position:sticky;top:56px;height:calc(100vh - 56px)}
-#rail button{position:relative;width:46px;height:44px;border:0;border-radius:12px;background:transparent;
-  color:var(--dim);cursor:pointer;display:grid;place-items:center}
+/* the pill is taller than the glyph so the shortcut digit gets its own band below the
+   icon: the hint used to sit at bottom-left, inside the 12px corner arc and on top of
+   the active item's 2px inset accent stripe, so it read as clipping the pill outline. */
+#rail button{position:relative;width:46px;height:52px;padding-bottom:10px;border:0;border-radius:12px;
+  background:transparent;color:var(--dim);cursor:pointer;display:grid;place-items:center}
 #rail button:hover{background:var(--panel);color:var(--fg)}
 #rail button.on{background:var(--accent-soft);color:var(--accent);box-shadow:inset 2px 0 0 var(--accent)}
-#rail .kc{position:absolute;bottom:2px;left:4px;font:600 9px/1 var(--mono);color:var(--dim);opacity:.78;pointer-events:none}
+#rail .kc{position:absolute;bottom:6px;left:0;right:0;text-align:center;
+  font:600 9px/1 var(--mono);color:var(--dim);opacity:.72;pointer-events:none}
 #rail .gi{width:18px;height:18px}
 #rail .bdg{position:absolute;top:4px;right:3px;min-width:16px;height:16px;padding:0 4px;border-radius:999px;
   background:var(--bad);color:#fff;font:600 10px/16px var(--mono);text-align:center}
@@ -183,7 +187,7 @@ td .gi{width:12px;height:12px;vertical-align:-2px;margin-right:5px}
   #topbar{flex-wrap:wrap;padding:8px 12px;gap:8px;min-height:56px}
   #rail{flex-direction:row;height:auto;position:static;border-right:0;border-bottom:1px solid var(--line);
     padding:8px 12px;overflow-x:auto}
-  #rail button{width:42px;height:38px}
+  #rail button{width:42px;height:38px;padding-bottom:0}
   #rail .kc{display:none}
   .ov-split{grid-template-columns:1fr}
   main{padding:16px}
```

Patch file: `patch/DASH-006-vibe-rail-keycap-placement.patch` (32 lines, same
content, exported with `git diff HEAD~1`).

---

## Items Flagged for APC AI Attention

1. **Screenshot verification unavailable this session.** The sandbox refused
   headless Chromium (three attempts, incl. an offline `file://` harness), so this
   fix is verified by geometry + tests only. If the operator wants the
   before/after pixel proof that `FUT-018` and `DASH-006` carry, it needs a
   session where browser launches are permitted.
2. **Badge/glyph crowding — not fixed, deliberately.** In the operator's
   screenshot the count badges (`5`, `99+`) overlap the top-right corner of their
   glyphs (the `99+` pill visibly sits on the Lint triangle). `.bdg` is
   `top:4px;right:3px` inside a 46px-wide pill with an 18px glyph, so a 26px-wide
   `99+` pill cannot clear the icon. Options: shrink the badge, move the rail's
   badge outside the pill into the 3px gutter (needs a wider rail), or drop the
   `99+` clamp to `+`. Not changed here because it is a distinct design call and
   the operator's report was specifically about the `1`–`7` digits.
3. **Rail height budget.** The rail is now `428px` tall (was `372px`). Fine at
   normal window sizes; on a <~484px-tall window the sticky rail would clip the
   last item. If spool ever targets small windows, add `overflow-y:auto` to `#rail`.
4. **No new decision ID used.** No architectural choice was made; `[D-22]` and
   `[D-30]` already cover the rail. Flagging so the log is not expected to have a
   matching entry for this commit.
