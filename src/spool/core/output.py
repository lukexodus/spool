#!/usr/bin/env python3
"""
core/output.py - Consistent human/JSON output for every spool CLI.

`render_table` is a pure function (returns a string) so it is unit-testable.
Every Phase 4+ CLI emits `--json` via `json.dumps(report.to_dict())`.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Optional, Sequence

from .models import Severity


def render_table(
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    aligns: Optional[Sequence[str]] = None,
) -> str:
    """Render a plain aligned text table. aligns: 'l'/'r' per column (default 'l')."""
    headers = [str(h) for h in headers]
    str_rows = [[("" if c is None else str(c)) for c in row] for row in rows]
    aligns = list(aligns or ["l"] * len(headers))
    widths = [len(h) for h in headers]
    for row in str_rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt_row(cells: Sequence[str]) -> str:
        parts = []
        for i, cell in enumerate(cells):
            if i < len(aligns) and aligns[i] == "r":
                parts.append(cell.rjust(widths[i]))
            else:
                parts.append(cell.ljust(widths[i]))
        return "  ".join(parts).rstrip()

    lines = [fmt_row(headers), fmt_row(["-" * w for w in widths])]
    lines.extend(fmt_row(row) for row in str_rows)
    return "\n".join(lines)


def print_json(obj: Any, stream: Any = None) -> None:
    stream = stream or sys.stdout
    stream.write(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def severity_glyph(status: Severity) -> str:
    return status.glyph()


def render_health_table(report_dict: Dict[str, Any]) -> str:
    headers = ["STATUS", "CHECK", "DETAIL"]
    rows = [
        [r["status"].upper(), f'{r["check_id"]} — {r["title"]}', r["detail"]]
        for r in report_dict["results"]
    ]
    return render_table(headers, rows)
