# Spool Source Micro-Rules (`src/spool/`)

1. **Strictly Stdlib-Only:** Never add third-party dependencies to `pyproject.toml` (`dependencies = []`) or import third-party packages in `src/spool/` (`textual`, `httpx`, `yaml`, `pytest` are banned).
2. **Constitution §1 Human Approval Gate:** All AI-generated or repaired flashcards (`capture`, `leech_doctor`, `bridge`, `yomitan`, `image_occlusion`) must be written as `status: draft`. Never auto-approve or auto-sync to Anki without explicit operator confirmation.
3. **Law 5 Framing:** Leeches are card-design / comprehension bugs, never learner failure. Keep `<!-- replaces-nid: ... -->` / preservation rules intact.
4. **Spool Palette Integrity:** Brand & icon SVGs use warm amber (`#e0a458` dark / `#b45309` light). NEVER use Loom terracotta `#e2552d` or remote URLs.
5. **Read-Only Telemetry UIs:** `src/spool/web/` and `src/spool/tui.py` must never write to Anki or markdown files. `--print` emits zero ANSI (`\x1b`); TUI narrow `width=70` clamping must hold.
6. **Exception Hygiene:** Never `raise` inside `with contextlib.suppress(...)`.
