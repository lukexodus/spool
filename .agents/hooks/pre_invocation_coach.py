#!/usr/bin/env python3
"""PreInvocation hook for `spool`: surface PostEdit findings & domain checklists."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

DOMAIN_CHECKLISTS: dict[str, str] = {
    "core": (
        "[Spool Core Checklist] See src/spool/AGENTS.md: stdlib-only (`dependencies = []`), "
        "Constitution §1 human draft gate (`status: draft`), Law 5 leech framing, SQLite-RO safety."
    ),
    "ui": (
        "[Spool UI Checklist] Dashboard/TUI remain read-only; no remote URLs; no `#e2552d`; "
        "per-span TUI colors (never red on FAIL=0); `render_header` = 3 lines; `--print` = 0 ANSI."
    ),
    "tests": (
        "[Spool Tests Checklist] See tests/AGENTS.md: offline only, temp dirs, 1 call per "
        "assertRaises, no chained asserts or empty pass stubs."
    ),
}


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return
    conv_id = re.sub(r"[^a-zA-Z0-9_-]", "_", str(payload.get("conversationId") or "default"))
    queue_file = Path(f"/tmp/agy-spool-guard-{conv_id}.json")
    seen_file = Path(f"/tmp/agy-spool-seen-{conv_id}.json")
    if not queue_file.is_file():
        print("{}")
        return
    try:
        queued = json.loads(queue_file.read_text(encoding="utf-8"))
        queue_file.unlink(missing_ok=True)
    except Exception:
        print("{}")
        return

    seen: set[str] = set()
    if seen_file.is_file():
        try:
            loaded = json.loads(seen_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                seen = {str(x) for x in loaded}
        except Exception:
            pass

    msgs: list[str] = []
    findings = queued.get("findings") or []
    if findings:
        msgs.append("[PostEdit Findings]\n" + "\n".join(f"- {f}" for f in findings))
    new_doms = [
        d for d in (queued.get("domains") or []) if isinstance(d, str) and d in DOMAIN_CHECKLISTS and d not in seen
    ]
    for d in new_doms:
        msgs.append(DOMAIN_CHECKLISTS[d])
        seen.add(d)
    if new_doms:
        seen_file.write_text(json.dumps(sorted(seen)), encoding="utf-8")

    if not msgs:
        print("{}")
        return
    print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": "\n\n".join(msgs)}}]}))


if __name__ == "__main__":
    main()
