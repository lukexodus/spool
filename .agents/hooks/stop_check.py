#!/usr/bin/env python3
"""Stop lifecycle hook for `spool`: run hygiene audit + run-tests.sh on code changes."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

_CODE_EXTS = (".py", ".js", ".css", ".html", ".toml", ".svg", ".sh")


def _changed_code_files(repo_root: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    out: list[str] = []
    for line in proc.stdout.splitlines():
        if len(line) < 4:
            continue
        p = line[3:].split(" -> ")[-1].strip()
        if p.startswith(("docs/", "patch/", "bundles/", "artifacts/")):
            continue
        if p.endswith(_CODE_EXTS):
            out.append(p)
    return out


def evaluate_stop(payload: dict[str, object], repo_root: Path) -> dict[str, object]:
    if str(payload.get("terminationReason") or "NO_TOOL_CALL") != "NO_TOOL_CALL":
        return {}
    conv_id = re.sub(r"[^a-zA-Z0-9_-]", "_", str(payload.get("conversationId") or "default"))
    counter_file = Path(f"/tmp/agy-spool-stop-{conv_id}.json")
    attempts = 0
    if bool(payload.get("continuationActive", False)) and counter_file.is_file():
        try:
            attempts = int(json.loads(counter_file.read_text(encoding="utf-8")).get("attempts", 0))
        except Exception:
            attempts = 0
    if attempts >= 2 or not _changed_code_files(repo_root):
        counter_file.unlink(missing_ok=True)
        return {}

    run_tests = repo_root / "scripts/run-tests.sh"
    if not run_tests.is_file():
        return {}
    proc = subprocess.run(
        ["bash", str(run_tests)],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        counter_file.write_text(json.dumps({"attempts": attempts + 1}), encoding="utf-8")
        tail = "\n".join((proc.stdout + "\n" + proc.stderr).strip().splitlines()[-40:])
        return {
            "decision": "continue",
            "reason": f"scripts/run-tests.sh failed (fix before finishing):\n{tail}",
        }
    counter_file.unlink(missing_ok=True)
    return {}


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        payload = {}
    repo_root = Path(__file__).resolve().parents[2]
    print(json.dumps(evaluate_stop(payload if isinstance(payload, dict) else {}, repo_root)))


if __name__ == "__main__":
    main()
