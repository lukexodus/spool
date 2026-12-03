#!/usr/bin/env python3
"""SessionStart hook: inject Spool workspace invariants."""

from __future__ import annotations

import contextlib
import json
import sys

CHEAT_SHEET = (
    "[Spool Workspace Invariants]\n"
    "1. Strictly stdlib-only (`dependencies = []` in pyproject.toml) and zero remote URLs.\n"
    "2. Constitution §1 Human Approval Gate: AI-generated cards/repair splits stay `status: draft`.\n"
    "3. Theme palette is warm amber (`#e0a458`/`#b45309`); NEVER use Loom `#e2552d` in SVGs.\n"
    "4. Web/TUI dashboards are strictly read-only telemetry surfaces; `--print` emits zero ANSI.\n"
    "5. Run `python3 scripts/audit_hygiene.py` and `bash scripts/run-tests.sh` before finishing."
)


def main() -> None:
    with contextlib.suppress(Exception):
        _ = sys.stdin.read()
    print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": CHEAT_SHEET}}]}))


if __name__ == "__main__":
    main()
