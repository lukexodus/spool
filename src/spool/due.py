#!/usr/bin/env python3
"""
due.py - `spool-due`: canonical due-count command on spool.core.

Replaces the legacy `~/.local/bin/anki-due` bash+python script (which duplicated
the AnkiConnect/SQLite fallback logic). Deliberately shipped WITHOUT an
`anki-due` alias: `scripts/install-bin.sh` must never overwrite the existing
real file at ~/.local/bin/anki-due. Migrate the Omarchy widget / callers to
`spool-due` (or `spool-nudge`, which is a superset) explicitly.

Output: `--json` -> {"due", "running", "source", "decks"?}; human -> "󰘸 N".
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from spool.core import output
from spool.core.anki_gateway import AnkiGateway
from spool.core.paths import default_paths


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-due",
        description="Due card count via spool.core (AnkiConnect live, SQLite-RO fallback). --json for machines.",
    )
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--db", default=None, help="override collection.anki2 path")
    p.add_argument("--url", default=None, help="override AnkiConnect base URL")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths = default_paths()
    gateway = AnkiGateway(
        paths=paths,
        base_url=args.url or "http://127.0.0.1:8765",
        db_path=Path(args.db).expanduser() if args.db else None,
    )
    summary = gateway.due_summary()
    payload = {
        "due": summary.get("total_due", 0),
        "running": gateway.channel == "ankiconnect",
        "source": summary.get("source", gateway.channel),
    }
    if "decks" in summary:
        payload["decks"] = summary["decks"][:30]
    if args.json or not sys.stdout.isatty():
        output.print_json(payload)
    else:
        print(f"󰘸 {payload['due']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
