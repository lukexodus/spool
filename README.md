# Polymath & Polyglot Agentic Anki Blueprint (Arch Linux + Omarchy Quattro)

> **Start here for day-to-day usage:** [docs/guide/USER-GUIDE.md](file:///home/lukexodus/projects/spool/docs/guide/USER-GUIDE.md) — the daily loop (capture → triage → sync → pull → stats), all 25 commands, and how it works under the hood.

> *Understand first in Markdown, PDF, or EPUB. Let Loom Shuttle synthesize draft `.cards.md` files at zero API cost. Approve only what you want to remember, then sync bidirectionally into Anki.*

---

## Table of Contents
1. [System & Addon Audit (Current Machine State)](#1-system--addon-audit-current-machine-state)
2. [Modern Anki Features (What Changed Since Windows)](#2-modern-anki-features-what-changed-since-windows)
3. [Curated 2026 Addon Stack (Install vs. Skip)](#3-curated-2026-addon-stack-install-vs-skip)
4. [Polymath & Polyglot Deck + 4-Tier FSRS Architecture](#4-polymath--polyglot-deck--4-tier-fsrs-architecture)
5. [Polyglot Playbooks (JP, Modern Hebrew, TW Mandarin, Future ES/AR)](#5-polyglot-playbooks)
6. [Markdown-First Source of Truth (`.cards.md` Spec)](#6-markdown-first-source-of-truth-cardsmd-spec)
7. [Loom Shuttle (`weave` / `shuttle`) & Vault Integration](#7-loom-shuttle-weave--shuttle--vault-integration)
8. [Omarchy Quattro & Hyprland Ergonomics (Collision-Free)](#8-omarchy-quattro--hyprland-ergonomics-collision-free)
9. [CLI Toolkit Reference](#9-cli-toolkit-reference)
10. [Testing & Verification](#10-testing--verification)
11. [Troubleshooting](#11-troubleshooting)
12. [Roadmap, Integrations & Future Ideas](file:///home/lukexodus/projects/spool/docs/ROADMAP-AND-IDEAS.md)

---

## 1. System & Addon Audit (Current Machine State)

* **Package Installation**: Migrated to official Arch Linux `extra/anki` (`26.09.3-1`) at `/usr/bin/anki`.
  * Updating is automatic with `omarchy update`, `yay`, or `sudo pacman -Syu`.
* **Addons Directory (`~/.local/share/Anki2/addons21`)**: Currently **empty (0 addons)** on this Arch machine — clean slate with no broken/deprecated addon code on disk.
* **Legacy Collection Cleanup (`collection.anki2`)**: Your synced profile (`lukexodus`) carries ~85 legacy note types from older Windows decks/addons (e.g., `Image Occlusion Enhanced*`, `anki-image-occlusion`, `Enhanced Cloze 2.1 v2`, `KaTeX and Markdown*`, `LPCG 1.0`, `Anki X Markdown X MindMap`, `Basic+`..`Basic+++++`) and 30+ fragmented per-topic deck presets (`Python`, `Rust`, `Go`, `Linux`, `Git`, `Docker`, etc.).
  * **Safe cleanup**: Do **not** delete note types still used by existing cards. Over time, consolidate new cards onto just **Basic**, **Cloze**, **Image Occlusion**, and one clean **Polyglot** note type, and merge the 30+ deck option groups into **4 FSRS presets** (Section 4).

---

## 2. Modern Anki Features (What Changed Since Windows)

If you have not used Anki heavily in recent releases, several features that previously required fragile third-party addons are now **built natively into Anki**:

| Feature | Old Addon (Now Obsolete) | Modern Native Anki Equivalent |
| :--- | :--- | :--- |
| **FSRS Scheduler** | *FSRS4Anki Helper* (for scheduling) | **Built-in FSRS** in *Deck Options -> FSRS* (replaces SM-2, cuts reviews by ~20–30% for the same retention). |
| **Image Occlusion** | *Image Occlusion Enhanced* | **Built-in Image Occlusion** note type & rectangle/ellipse mask editor (works natively on Desktop & AnkiDroid). |
| **MathJax / LaTeX** | *KaTeX and Markdown* / TeX setup | **Built-in MathJax 3** (`\(...\)` inline, `\[...\]` display) — fast, offline, works on mobile without `texlive`. |
| **Text-to-Speech** | Basic TTS addons | **Built-in `{{tts ...}}` template tag** (e.g. `{{tts zh_TW:Front}}`, `{{tts ja_JP:Front}}`). |
| **Analytics & Graphs** | *True Retention*, *Progress Graphs* | **Built-in Stats screen** (True Retention, FSRS workload simulator, Future Due, Calendar Heatmap). |

---

## 3. Curated 2026 Addon Stack (Install vs. Skip)

Install via **Tools -> Add-ons -> Get Add-ons...** using the numeric codes below:

| Addon | Code | Purpose | Verdict |
| :--- | :--- | :--- | :--- |
| **AnkiConnect** | `2055492159` | Exposes `http://localhost:8765` JSON-RPC API for `anki-sync-md`, `anki-due`, `anki-add-card`, and Yomitan. | **Required** |
| **FSRS Helper** | `759844606` | Not for scheduling (native now), but adds *Advance/Postpone*, *Load Balance*, and *Easy Days* for travel/busy weeks. | **Recommended** |
| **Review Heatmap** | `1771074083` | Pins your daily streak & review heatmap directly onto the main Deck Browser screen. | **Optional** |
| **HyperTTS** | `111623432` | Batch-generates high-quality neural audio (`zh-TW`, `ja-JP`, `he-IL`) into media files so audio works offline on AnkiDroid. | **Recommended (Polyglot)** |
| **Yomitan** (Browser) | Browser ext | Instant popup dictionary in Firefox/Chromium that sends `i+1` Japanese/Mandarin cards straight to Anki via AnkiConnect. | **Recommended (Polyglot)** |
| **mpvacious** / **asbplayer** | mpv / ext | Mine audio + screenshots + subtitles directly from anime/podcasts/videos into Anki. | **Optional (Immersion)** |

**Skip**: *Image Occlusion Enhanced* (use native), *AwesomeTTS* (superseded by HyperTTS), *Load Balancer* (incompatible/unnecessary with FSRS).

---

## 4. Polymath & Polyglot Deck + 4-Tier FSRS Architecture

Designed for **Arch Desktop + Mobile (AnkiDroid/AnkiMobile) via AnkiWeb Sync** within a **20–45 min/day budget**.

Instead of 30+ fragmented deck presets, use **4 FSRS Presets** tuned by desired retention:

1. **`Languages-90%`** (Desired Retention: `0.90`, Max Interval: `36500`, Leech threshold: `6`)
   * `Languages::Japanese`
   * `Languages::Mandarin-TW`
   * `Languages::Hebrew-Modern`
   * *(Future: `Languages::Spanish`, `Languages::Arabic`)*
2. **`Technical-Active-88%`** (Desired Retention: `0.88`, Leech threshold: `5`)
   * `Tech::Lukes-Dev` (CS, Systems, Distributed Architecture, Languages)
   * `Tech::CA-CTF` (Vulnerability classes, exploit primitives, TOPCIT drills)
3. **`Polymath-Broad-82%`** (Desired Retention: `0.82` — keeps review debt low across wide domains!)
   * `CVG::Business-Econ-Finance`
   * `CVG::Law-Governance-Risk`
   * `CVG::Engineering-Infrastructure`
   * `CVG::Sciences-Books`
4. **`Scripture-Verbatim-92%`** (Desired Retention: `0.92`)
   * `Scriptures::Reading-Anchors`
   * `Scriptures::Memory-Verses`

> **Rule of Thumb**: Never set retention above `0.90` on broad `CVG` decks — going from `0.82` to `0.92` roughly doubles daily review workload.
>
> **Declarative Management**: Instead of editing Anki's raw Options Groups by hand, use `anki-profile` to compile, validate, and reconcile these tiers automatically (with per-language FSRS parameter isolation). See [Study Profiles Guide](file:///home/lukexodus/projects/spool/docs/guide/STUDY-PROFILES-GUIDE.md).

---

## 5. Polyglot Playbooks

You already have **Goldendict-ng** (`SUPER + SHIFT + V`) and **Tagaini Jisho** (`SUPER + SHIFT + ALT + V`) wired in Hyprland.

* **Japanese (`--domain jp`)**
  * **Workflow**: Yomitan + `mpvacious`/YouTube (`asbplayer`) for `i+1` sentence mining + Core/Refold base.
  * **Card layout**: Front = Japanese sentence/word in context (no furigana). Back = Furigana, pitch accent (`[0]`, `[1]`), natural English, audio.
* **Modern Hebrew First (`--domain he`)**
  * **Strategy**: Master Modern Hebrew first before transitioning to Biblical Hebrew.
  * **Card layout**: Front = Unvoweled Modern Hebrew (*ktiv male* / everyday print). Back = Full *Niqqud* (vowel points), *Shoresh* (3-letter root), *Binyan* (verb template), transliteration, English, audio.
* **Traditional Mandarin — Taiwan (`--domain zh`)**
  * **Strategy**: **Pinyin only (no Bopomofo/Zhuyin)**, Traditional characters, Taiwan lexical norms (e.g., 捷運, 軟體, 腳踏車) + `zh-TW` neural audio via HyperTTS.
* **Future Spanish & Arabic**: Same `Languages-90%` preset + `anki-capture --domain auto`.
* **Local Speech Models Already on Disk**: You have **Kokoro v1.0** (`~/Software/TTS/kokoro/kokoro-v1.0.onnx` + `voices-v1.0.bin`) for offline neural TTS (Japanese, Mandarin, English, Spanish) and **Whisper** (`~/Software/TTS/whisper-models/`) for future spoken-recall / shadowing workflows (see [Roadmap](file:///home/lukexodus/projects/spool/docs/ROADMAP-AND-IDEAS.md)).

---

## 6. Markdown-First Source of Truth (`.cards.md` Spec)

**Core Loop:**
1. Read & understand first (Obsidian Markdown, PDF, or EPUB from `~/Documents/Knowledge/Vaults/`).
2. Draft `.cards.md` via Loom Shuttle (`anki-capture`) — cards start as `status: draft`.
3. Inspect, prune, and refine in Neovim / Obsidian. Flip `status: approved` (or keep `draft` on cards you aren't ready to learn).
4. Run `anki-sync-md` — creates/updates cards via AnkiConnect and writes `<!-- anki-id: ... -->` back into the Markdown file.

### `.cards.md` Syntax

```markdown
---
deck: Tech::CA-CTF
tags: [ctf, pwn]
status: approved
---

Q: Under ASLR + NX, what primitive does a format-string `%n` write give you, and what must you leak first?
A: Arbitrary write-what-where. You must first leak a stack/libc/PIE address (via `%p` / `%s`) to defeat ASLR before overwriting GOT or `__free_hook`/return addresses.

---

<!-- deck: Languages::Hebrew-Modern -->
<!-- tags: [hebrew, verbs] -->
<!-- status: draft -->
Q: להבין
A:
* **Niqqud:** לְהָבִין (*lehavin*)
* **Shoresh / Binyan:** ב-י-ן (Hif'il)
* **Meaning:** to understand

---

{{c1::eBPF}} programs run in a sandboxed kernel VM verified for {{c2::bounded loops and memory safety}} before JIT compilation.
Extra: Leaves kernel source untouched; powers Cilium, bpftrace, and Falco.
```

### Supported Directives & Features
* **Frontmatter**: `deck:`, `tags: [a, b]`, `status: draft | approved`, optional `model: Basic | Cloze`.
* **Card separator**: `---` on its own line (`---` inside fenced code blocks is ignored).
* **Per-card overrides**: `<!-- anki-id: 123 -->`, `<!-- deck: ... -->`, `<!-- tags: ... -->`, `<!-- status: draft|approved|suspend -->`, `<!-- model: Basic|Cloze -->`.
* **MathJax & Code**: `$x_1 + y_2$` -> `\(x_1 + y_2\)`, `$$\sum_{i=1}^n x_i$$` -> `\[\sum_{i=1}^n x_i\]`, fenced code blocks -> `<pre><code>`.
* **Images**: Both `![alt](diagram.png)` and Obsidian `![[diagram.png]]` are automatically uploaded via `storeMediaFile` and rewritten to `<img src="...">`.
* **Quality Gate**: `draft` cards are skipped by default. Pass `--push-drafts-suspended` if you want them pushed to Anki tagged `ai-draft` and suspended.

---

## 7. Loom Shuttle (`weave` / `shuttle`) & Vault Integration

`anki-capture` defaults to **Loom Shuttle** (`cl-shuttle` -> `cg-shuttle` -> `ds-shuttle` from `~/projects/loom`), using your existing 42-profile Chromium web-interface pool at **zero API cost**. If one provider hits rate limits/timeouts/session expiry (exit codes `10`, `11`, `12`, `15`), it fails over automatically to the next shuttle provider, then a raw offline draft. Local `ollama` is never in the auto chain — request it explicitly with `--backend ollama`.

### Draft Cards from a Loom `weave` Chapter or Vault Note
```bash
# 1. Draft a sidecar .cards.md beside a CVG or Luke's Dev note
anki-capture --file ~/Documents/Knowledge/Vaults/cvg/Economics/some-chapter.md \
  --domain cvg --deck "CVG::Business-Econ-Finance"

# 2. Draft CTF/SWE mental-model cards from @CA
anki-capture --file ~/Documents/Knowledge/Vaults/@CA/CTF/notes.md \
  --domain ctf --deck "Tech::CA-CTF"

# 3. Review & approve in Neovim, then sync to Anki
nvim ~/Documents/Knowledge/Vaults/@CA/CTF/notes.cards.md
anki-sync-md ~/Documents/Knowledge/Vaults/@CA/CTF/notes.cards.md
```

### Sync All Approved `.cards.md` Files Across a Vault
```bash
anki-sync-md ~/Documents/Knowledge/Vaults/ --dry-run
anki-sync-md ~/Documents/Knowledge/Vaults/
```

---

## 8. Omarchy Quattro, Hyprland & Neovim Ergonomics (LIVE)

Your `~/.customizations/.config/hypr/bindings.lua` loads [anki-binds.lua](file:///home/lukexodus/projects/spool/anki-binds.lua) with collision-free bindings:
* `SUPER + SHIFT + A` -> Launch Anki
* `SUPER + CTRL + ALT + K` -> `anki-capture --edit` (Wayland selection $\rightarrow$ Loom Shuttle $\rightarrow$ `anki-inbox.cards.md`)
* `SUPER + CTRL + SHIFT + K` -> `anki-capture --ocr --edit` (`grim` + `slurp` + `tesseract` $\rightarrow$ Loom Shuttle)
* `SUPER + SHIFT + ALT + K` -> `foot -e anki-triage` (`fzf` + `bat` approval TUI)

**Neovim (`~/.config/nvim/lua/config/keymaps.lua`)**:
* `<leader>ak` (Visual mode) -> Drafts an Anki card from your visual selection via `anki-capture --domain tech`
* `<leader>aK` (Normal mode) -> Drafts a sidecar `.cards.md` from the current buffer via `anki-capture --file`

**Omarchy Bar Widget & MCP Server**:
* `local.anki` (`~/.config/omarchy/plugins/local.anki/`) displays today's due count in your Omarchy bar (using `spool-nudge --json`, `anki-due --json` fallback) and launches Anki on click.
* `anki-memory` (`anki-mcp`) is registered in `~/.gemini/config/mcp_config.json` and `~/.claude.json` so your coding/research agents can query due counts, weakest/lapsed concepts, and draft cards directly to your inbox.

---

## 9. CLI Toolkit Reference

All tools live in `~/projects/spool/` and are symlinked into `~/.local/bin/` (on `$PATH`).
There is also a loom-style umbrella CLI: **`spool <command> [args...]`** (e.g.
`spool tui`, `spool dashboard --port 8091`, `spool stats --json`) — it dispatches to
the exact same tools as the `spool-*`/`anki-*` binaries below, so flags and exit
codes are identical (`spool <command> --help` shows a tool's flags; bare `spool`
lists all commands). See [cli.py](file:///home/lukexodus/projects/spool/src/spool/cli.py).

| Command | Script | Purpose |
| :--- | :--- | :--- |
| `anki-capture` | [capture.py](file:///home/lukexodus/projects/spool/src/spool/capture.py) | Capture clipboard/selection, `--ocr` (`--ocr-lang`), stdin, or `--file <note.md>` -> draft `.cards.md` via Loom Shuttle |
| `anki-sync-md` | [sync_md.py](file:///home/lukexodus/projects/spool/src/spool/sync_md.py) | Bidirectional sync with hash-skip, `<!-- status: delete -->`, Obsidian backlinks, Kokoro TTS (`<!-- audio: ... -->`), custom models |
| `anki-triage` | [triage.py](file:///home/lukexodus/projects/spool/src/spool/triage.py) | Interactive `fzf` + `bat` approval TUI for `status: draft` cards across vaults |
| `anki-loom-batch` | [loom_batch.py](file:///home/lukexodus/projects/spool/src/spool/loom_batch.py) | Syllabus-aware Loom `weave` topic folder $\rightarrow$ single deduplicated `<topic>.cards.md` |
| `anki-leech-doctor` | [leech_doctor.py](file:///home/lukexodus/projects/spool/src/spool/leech_doctor.py) | Diagnoses `tag:leech` / high-lapse cards and drafts atomic replacements |
| `anki-bridge` | [bridge.py](file:///home/lukexodus/projects/spool/src/spool/bridge.py) | Cross-domain Polymath "Bridge Cards" from two distinct decks |
| `anki-shadow` | [shadow.py](file:///home/lukexodus/projects/spool/src/spool/shadow.py) | Active speaking & shadowing drill (Kokoro TTS + `pw-record` + `whisper-cli` + Loom Shuttle) |
| `anki-mcp` | [mcp_server.py](file:///home/lukexodus/projects/spool/src/spool/mcp_server.py) | MCP JSON-RPC 2.0 stdio server (`anki-memory`) for Antigravity / Claude Code |
| `anki-summrize` | [summrize.py](file:///home/lukexodus/projects/spool/src/spool/summrize.py) | Resumable, idempotent Summrize.com scraper -> organized `.cards.md` / AnkiConnect / `.apkg` |
| `anki-profile` | [profiles.py](file:///home/lukexodus/projects/spool/src/spool/profiles.py) | Declarative Anki Study Profile manager, compiler, drift reconciler, and `fzf` assigner |
| `anki-due` | `~/.local/bin/anki-due` (bash+python; migrate onto `spool.core` later) | Due card count check (`--json` for Omarchy bar widget; SQLite fallback when Anki is closed) |
| `anki-add-card` | `~/.local/bin/anki-add-card` (bash+python) | Instant one-liner Basic card injection via AnkiConnect |
| `anki-stats` (`spool-stats`) | [stats.py](file:///home/lukexodus/projects/spool/src/spool/stats.py) | FSRS retention telemetry: per-deck true retention vs tier target, workload forecast, leech hotspots (`--json`; read-only SQLite, AnkiConnect-aware) |
| `anki-doctor` (`spool-doctor`) | [doctor.py](file:///home/lukexodus/projects/spool/src/spool/doctor.py) | One-shot health check: AnkiConnect, collection DB, FSRS, addons, tier drift, profiles, drafts, sync state (`--json`, exit 0/1/2) |
| `anki-pull` (`spool-pull`) | [pull.py](file:///home/lukexodus/projects/spool/src/spool/pull.py) | Two-way sync: pull Anki-side edits (AnkiDroid/Yomitan) back into `.cards.md`; classifies in_sync / anki_changed / md_changed / conflict; `--new` imports Anki-only notes as drafts; check-only by default, `--apply` writes |
| `anki-deck-merge` (`spool-deck-merge`) | [deck_merge.py](file:///home/lukexodus/projects/spool/src/spool/deck_merge.py) | Consolidate decks onto the 4 FSRS tier presets (bucket-aware), prune legacy presets; dry-run plan by default, `--apply` needs live Anki |
| `anki-lint` (`spool-lint`) | [lint.py](file:///home/lukexodus/projects/spool/src/spool/lint.py) | Card quality linter (8 LEARNING-CONSTITUTION rules); `--json`, exit 1 on errors; also the `card-quality` check in `anki-doctor` |
| `anki-nudge` (`spool-nudge`) | [nudge.py](file:///home/lukexodus/projects/spool/src/spool/nudge.py) | Compact due + leech hotspots + retention-alert JSON for the Omarchy bar widget (FUT-010); repo copy of the widget: `omarchy/local.anki/BarWidget.qml` |
| `anki-leech-sweep` (`spool-leech-sweep`) | [leech_sweep.py](file:///home/lukexodus/projects/spool/src/spool/leech_sweep.py) | FUT-003: deck-filtered leech hotspot report, `--doctor` redraft (with `--vault-context`), `--suspend-new --apply` for unseen cards |
| `anki-review` (`spool-review`) | [review.py](file:///home/lukexodus/projects/spool/src/spool/review.py) | FUT-011: terminal review TUI for due cards (grades via AnkiConnect `answerCards`); `--list --json` read-only |
| `anki-yomitan` (`spool-yomitan`) | [yomitan.py](file:///home/lukexodus/projects/spool/src/spool/yomitan.py) | FUT-013: AnkiConnect shim on :8766 — Yomitan `addNote` becomes `.cards.md` drafts (point Yomitan here instead of :8765) |
| `anki-loom-hook` (`spool-loom-hook`) | [loom_hook.py](file:///home/lukexodus/projects/spool/src/spool/loom_hook.py) | FUT-001: hook a `loom weave` topic dir (or `--watch`) into `anki-loom-batch` drafting |
| `anki-image-occlusion` (`spool-image-occlusion`) | [image_occlusion.py](file:///home/lukexodus/projects/spool/src/spool/image_occlusion.py) | FUT-002: diagram image → native Image Occlusion draft (tesseract auto-masks or `--manual` boxes); `--to-anki` pushes gated (suspended), `--preview` renders an HTML overlay |
| `spool-due` | [due.py](file:///home/lukexodus/projects/spool/src/spool/due.py) | Core-based due count (`--json`); canonical replacement for the legacy `~/.local/bin/anki-due` bash script — deliberately **no** `anki-due` alias so the installer never clobbers the legacy file |
| `spool-dashboard` (`anki-dashboard`) | [dashboard.py](file:///home/lukexodus/projects/spool/src/spool/dashboard.py) | Single-port web dashboard on `127.0.0.1:8090` (stdlib http.server, zero-dep): **loom-family shell** (FUT-018) — icon rail with live badges, top bar with source pill / 7-30-90 day window / theme toggle, serif page heads, cards, tier ladder + deck-map wafer, segmented filters, deep-linked views (`/#decks`); static frontend in [`src/spool/web/`](file:///home/lukexodus/projects/spool/src/spool/web/), JSON API `/api/data` (cached per section, `Server-Timing` + `ETag`/`304`, `?fast=1` first paint never blocks on a slow source), view-shaped skeleton while sections are collected; read-only |
| `spool-tui` (`anki-tui`) | [tui.py](file:///home/lukexodus/projects/spool/src/spool/tui.py) | Same dashboard as a stdlib curses TUI with loom-grade visuals (FUT-017), opening instantly from the shared section cache (FUT-021): `◐ collecting …` while sections land, `--no-wait` for a fast frame: boxed panels, `█░` tier bars, `▁▂▃▄▅▆▇` sparklines, `✓/⚠/✗` glyphs, 256-color amber theme with graceful fallback (keys 1–7 views, `r` refresh, `q` quit; `--print` for a headless frame) |

### Dashboards: web & terminal (live telemetry, read-only)

```bash
spool-dashboard    # http://127.0.0.1:8090 — Overview/Decks/Forecast/Leeches/Drafts/Doctor/Lint, auto-refresh 10s
spool-tui          # same data as a curses TUI (keys 1–7, Tab, r, q);  spool-tui --print --screen overview  for headless
```

Both UIs render one shared JSON payload (`GET /api/data`, built by `src/spool/dash_data.py`), served from static files in `src/spool/web/` with the brand art in `web/assets/brand/`. Full usage (flags, API shape, degradation behavior, branding workflow): [USER-GUIDE §4.5](file:///home/lukexodus/projects/spool/docs/guide/USER-GUIDE.md). To regenerate the design bundle for new artwork: `./scripts/design-bundle.sh`.

### Key Flags & Environment Variables

* **`anki-capture`**:
  * `--domain auto|tech|ctf|cvg|jp|he|zh|scripture` — chooses the prompt specialization preset (auto-inferred from `~/Documents/Knowledge/Vaults/` paths).
  * `--backend auto|shuttle|cl-shuttle|cg-shuttle|ds-shuttle|ollama|claude|none` — `auto` uses the Loom Shuttle chain (`cl-shuttle` $\rightarrow$ `cg-shuttle` $\rightarrow$ `ds-shuttle`) at zero API cost and falls back directly to `none` (raw draft).
  * `--headless` / `--no-headless` — defaults to `--no-headless` (`False`) so Loom Shuttle runs visibly and avoids Cloudflare challenges.
  * `--profile`, `--model`, `--effort`, `--thinking` — forwarded to Loom Shuttle CONTRACT v1.1 payload.
  * `--validate-shuttle` — runs `cl-shuttle --validate-only` offline without launching Chromium.
  * `--ocr` (`--ocr-lang eng|jpn|chi_tra|heb|ara|...`) / `--file <path.md>` / `--out <path.cards.md>` / `--append` / `--force` / `--edit` / `--no-notify`.
  * Env vars: `ANKI_LLM_BACKEND`, `ANKI_INBOX_MD` (default `~/Documents/Knowledge/Flashcards/anki-inbox.cards.md`).
* **`anki-triage`**:
  * `anki-triage [paths...]` — interactive `fzf` + `bat` approval TUI (`Enter`/`Ctrl-A` approve one, `Ctrl-Y` approve ALL, `Ctrl-E` edit in `nvim`, `Ctrl-D` delete, `Ctrl-S` sync).
  * `--list` — print all `status: draft` cards non-interactively.
  * `--approve-all` — flip all `status: draft` cards in target paths to `status: approved`.
* **`anki-sync-md`**:
  * `--dry-run` — preview creates, updates, deletions, and skipped drafts without Anki running or mutating files.
  * `--delete-superseded` — delete old Anki notes referenced by `<!-- replaces-nid: ... -->` or `source-nid-<id>` tags once approved replacements sync.
  * `--push-drafts-suspended` — push `status: draft` cards too, tagged `ai-draft`, and immediately suspend them.
  * `--recreate-missing` — re-add notes whose `<!-- anki-id: ... -->` no longer exists in Anki and update the ID in place.
  * `--force-update` / `--no-audio` / `--no-backlinks` / `--url <http://localhost:8765>`.
* **`anki-profile`** ([Study Profiles Guide](file:///home/lukexodus/projects/spool/docs/guide/STUDY-PROFILES-GUIDE.md)):
  * `catalog` / `status` / `plan` / `drift` — inspect declarative profiles and diff against Anki (works live via AnkiConnect `/api/v1` or offline via read-only SQLite).
  * `apply` (`--dry-run`, `--allow-warnings`, `--reschedule-fsrs`) — compile `config/study-profiles.json` + `config/deck-assignments.json` into deduplicated `AF:` presets and assign decks while preserving Anki-optimized FSRS weights.
  * `assign` (`--deck`, `--profile`, `--bucket`, `--retention`, `--apply`, or interactive `fzf`) — map decks/globs to study profiles.
  * `prune` (`--include-legacy`, `--apply`) — dry-run by default; removes unused `AF:` (or legacy) presets.
* **`anki-summrize`** ([Summrize Scraper Guide](file:///home/lukexodus/projects/spool/docs/guide/SUMMRIZE-GUIDE.md)):
  * `--status-report` / `--list-categories` — inspect SQLite progress (`~/.local/state/spool/summrize/state.db`) or site categories.
  * `--category <name>` / `--book <slug>` / `--types <list>` / `--layout recall|reading` / `--status approved|suspend|draft` — filter and format scraped cards into `~/Documents/Knowledge/Flashcards/Summrize/`.
  * `--refresh` / `--retry-failed` / `--rebuild-only` / `--overwrite-existing` — resumable, non-destructive merging and offline rebuilds.
  * `--apkg <path>` / `--sync` / `--llm` — export standalone `.apkg`, push via AnkiConnect, or distill via Loom Shuttle.

### How It Works Under the Hood & Maintenance

* **Two-Channel Data Access**:
  * **Writes (`anki-sync-md`, `anki-add-card`, `anki-profile apply/prune`)** strictly go through **AnkiConnect** (`http://127.0.0.1:8765`, including `/api/v1` for presets) while Anki is open — never writing to `collection.anki2` directly, so AnkiWeb sync state stays safe.
  * **Reads when Anki is closed (`anki-due`, `anki-mcp`, `anki-leech-doctor`, `anki-bridge`, `anki-profile plan/status`)** try AnkiConnect first (1–1.5s timeout) and transparently fall back to read-only SQLite (`?mode=ro&immutable=1`).
* **Idempotent Sync (`anki-id` + `anki-hash`)**: Creating a card writes `<!-- anki-id: ... -->` and `<!-- anki-hash: ... -->` atomically back into `.cards.md`. Re-runs skip unchanged cards unless edited or `--force-update` is passed.
* **Addon Maintenance Notes (Arch Python 3.14)**:
  * Manually installed addons (`2055492159` AnkiConnect, `759844606` FSRS Helper) must have `"config": {}` (never `null`) in `meta.json`.
  * HyperTTS (`111623432`) has a small guard in `external/sentry_sdk/utils.py` (`if "eventlet" not in sys.modules:`) to avoid an Arch Python 3.14 `eventlet`/`trio` import crash; if HyperTTS updates overwrite it, re-apply that 2-line guard.

---

## 10. Testing & Verification

Run the offline `unittest` suite (uses a local mock AnkiConnect HTTP server and mock Loom shuttle failover — safe to run anytime without touching your live Anki profile):

```bash
python3 -m unittest discover -s tests -v
```

Verify Loom Shuttle CONTRACT v1.1 integration offline (no Chromium launched):

```bash
echo "Test concept" | anki-capture --validate-shuttle --no-notify
```

---

## 11. Troubleshooting

* **AnkiConnect unreachable (`Cannot reach AnkiConnect at http://localhost:8765`)**:
  * Ensure Anki is open and addon `2055492159` (AnkiConnect) is installed, then restart Anki after first install.
* **Loom Shuttle failover (`exit 10 / 11 / 12 / 15`)**:
  * `cl-shuttle` $\rightarrow$ `cg-shuttle` $\rightarrow$ `ds-shuttle` fail over automatically on `rate_limit` (`10`), `login_required` (`11`), `timeout` (`12`), or `profile_in_use` (`15`). If all web sessions expired, refresh cookies in Loom or use `--backend ollama` / `--backend none`.
* **Clipboard empty on Hyprland**:
  * `anki-capture` checks Wayland primary selection (`wl-paste --primary`) first, then standard clipboard (`wl-paste`). Highlight text or `Ctrl+C` before triggering.
* **Deleted note in Anki (`Note ID ... does not exist`)**:
  * Re-run with `anki-sync-md --recreate-missing <file.cards.md>` to re-create the note and update `<!-- anki-id: ... -->`.
* **Duplicate card rejected by AnkiConnect**:
  * `addNote` sets `allowDuplicate: false`. Either edit the existing card (make sure it has `<!-- anki-id: ... -->`) or rephrase the Front/Text to be distinct.

---

## 12. Roadmap, Integrations & Future Ideas

See [docs/ROADMAP-AND-IDEAS.md](file:///home/lukexodus/projects/spool/docs/ROADMAP-AND-IDEAS.md) for the phased roadmap, Kokoro/Whisper audio-shadowing pipelines, Leech Doctor agent, Anki MCP server, and Loom batch-weave integration ideas.
