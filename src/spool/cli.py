#!/usr/bin/env python3
"""
cli.py - `spool`: unified umbrella CLI (loom-style), stdlib-only.

    spool <command> [args...]      e.g. `spool tui`, `spool dashboard --port 8091`,
                                  `spool stats --json`, `spool sync-md --dry-run`

Each command dispatches to the SAME module main() as its `spool-<cmd>` /
`anki-<cmd>` entrypoint, so behavior, flags and exit codes are identical —
the per-command argparse parsers stay in their own modules and `spool <cmd>
--help` passes straight through. Bare `spool` prints the command list.

Installed as `spool` via pyproject [project.scripts] and scripts/install-bin.sh
(symlink to this file, like the other entry modules).
"""

from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path as _Path
from typing import Any, Callable, Dict, List, Optional, Tuple

_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)  # when executed via the ~/.local/bin/spool symlink

# command name -> (module, one-line help). Names mirror the `spool-<name>` scripts.
COMMANDS: Dict[str, Tuple[str, str]] = {
    "sync-md": ("spool.sync_md", "push approved .cards.md -> Anki (stamps anki-id/hash/mod, TTS, backlinks)"),
    "capture": ("spool.capture", "clipboard/stdin/OCR/vault note -> draft cards (Loom Shuttle)"),
    "triage": ("spool.triage", "fzf + bat approval TUI for status: draft cards"),
    "loom-batch": ("spool.loom_batch", "loom weave topic dir -> one deduplicated .cards.md"),
    "loom-hook": ("spool.loom_hook", "one-shot / --watch hook from loom into loom-batch"),
    "leech-doctor": ("spool.leech_doctor", "diagnose + redraft leech cards (--vault-context)"),
    "leech-sweep": ("spool.leech_sweep", "deck-filtered leech hotspot report; --suspend-new --apply"),
    "bridge": ("spool.bridge", "cross-domain synthesis cards from two decks"),
    "shadow": ("spool.shadow", "speaking drills (Kokoro TTS + pw-record + whisper-cli)"),
    "summrize": ("spool.summrize", "Summrize.com scraper -> .cards.md / --sync / --apkg"),
    "profile": ("spool.profiles", "declarative study profiles (AF: presets, FSRS buckets)"),
    "stats": ("spool.stats", "FSRS retention telemetry, forecast, leech hotspots (--json)"),
    "doctor": ("spool.doctor", "stack health report, exit 0/1/2 (--json)"),
    "pull": ("spool.pull", "two-way Anki -> Markdown sync with conflict policy"),
    "deck-merge": ("spool.deck_merge", "consolidate decks onto the 4 FSRS tier presets"),
    "lint": ("spool.lint", "card quality linter L1-L8 (--json, exit 1 on errors)"),
    "nudge": ("spool.nudge", "due + leech hotspots + retention alerts as JSON (bar widget)"),
    "review": ("spool.review", "terminal review TUI for due cards (--list --json read-only)"),
    "yomitan": ("spool.yomitan", "AnkiConnect shim on :8766 routing Yomitan captures to drafts"),
    "image-occlusion": ("spool.image_occlusion", "native Image Occlusion pipeline (tesseract masks / --manual)"),
    "due": ("spool.due", "due/new card counts (--json)"),
    "dashboard": ("spool.dashboard", "web dashboard on http://127.0.0.1:8090"),
    "tui": ("spool.tui", "curses dashboard (views 1-7; --print headless frame)"),
    "mcp": ("spool.mcp_server", "anki-memory MCP stdio server for coding agents"),
    "hub": ("spool.hub", "fzf command palette over all spool tools"),
}


def help_text() -> str:
    lines = [
        "spool - markdown-first, Loom-powered spaced-repetition suite",
        "",
        "usage: spool <command> [args...]        (each `spool-<command>` / `anki-<command>`",
        "       binary is the same tool; `spool <command> --help` shows its flags)",
        "",
        "commands:",
    ]
    width = max(len(c) for c in COMMANDS)
    for name in sorted(COMMANDS):
        lines.append(f"  {name:<{width}}  {COMMANDS[name][1]}")
    lines += [
        "",
        "read-only telemetry UIs: dashboard (web :8090), tui (curses); actions stay human-gated:",
        "triage (approve) -> sync-md (push to Anki). See README / docs/guide/USER-GUIDE.md.",
    ]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None, paths: Optional[Any] = None,
         gateway_factory: Optional[Callable] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(help_text())
        return 0
    cmd, rest = args[0], args[1:]
    if cmd not in COMMANDS:
        print(f"spool: unknown command '{cmd}'", file=sys.stderr)
        print(help_text(), file=sys.stderr)
        return 2
    module = importlib.import_module(COMMANDS[cmd][0])
    # forward injectable test hooks when the subcommand supports them (e.g. tui)
    kwargs: Dict[str, Any] = {}
    params = inspect.signature(module.main).parameters
    if paths is not None and "paths" in params:
        kwargs["paths"] = paths
    if gateway_factory is not None and "gateway_factory" in params:
        kwargs["gateway_factory"] = gateway_factory
    if "argv" in params:
        return module.main(rest, **kwargs)
    return module.main(**kwargs)  # hub / mcp take no argv


if __name__ == "__main__":
    sys.exit(main())
