#!/usr/bin/env python3
"""PostToolUse hook for `spool` (stdlib-only; never alters tool output)."""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path


def _domain_for_path(norm: str) -> str | None:
    if "/src/spool/web/" in norm or "/src/spool/tui.py" in norm or "/src/spool/dashboard" in norm:
        return "ui"
    if "/tests/" in norm:
        return "tests"
    if "/src/spool/" in norm:
        return "core"
    return None


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return
    args = (payload.get("toolCall") or {}).get("args") or {}
    raw_path = str(args.get("Path") or args.get("path") or "")
    conv_id = re.sub(r"[^a-zA-Z0-9_-]", "_", str(payload.get("conversationId") or "default"))
    if not raw_path:
        print("{}")
        return

    p = Path(raw_path)
    norm = raw_path.replace("\\", "/")
    domain = _domain_for_path(norm)
    findings: list[str] = []
    if p.is_file() and p.suffix == ".py":
        try:
            ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        except SyntaxError as exc:
            findings.append(f"{p.name}:{exc.lineno}: syntax error: {exc.msg}")

    if domain or findings:
        state_file = Path(f"/tmp/agy-spool-guard-{conv_id}.json")
        state: dict[str, object] = {"domains": [], "findings": []}
        if state_file.is_file():
            try:
                loaded = json.loads(state_file.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    state = loaded
            except Exception:
                pass
        doms = list(state.get("domains") or []) if isinstance(state.get("domains"), list) else []
        if domain and domain not in doms:
            doms.append(domain)
        f_list = (
            list(state.get("findings") or []) if isinstance(state.get("findings"), list) else []
        )
        f_list.extend(findings)
        state_file.write_text(json.dumps({"domains": doms, "findings": f_list}), encoding="utf-8")

    print("{}")


if __name__ == "__main__":
    main()
