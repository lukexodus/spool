#!/usr/bin/env python3
"""PreToolUse guardrail hook for `spool` (stdlib-only)."""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

SECRET_BASENAMES = ("profiles.yaml", "prompts.yaml")
_REMOTE_URL_RE = re.compile(r"https?://[^\s\"'<>)]+", re.I)
_LOOM_TERRACOTTA_RE = re.compile(r"#e2552d\b", re.I)

FORBIDDEN_GIT_PATTERNS = (
    (
        re.compile(r"\bgit\s+commit\b.*\s-(?:[a-zA-Z]*a[a-zA-Z]*|-all)\b"),
        "Blocked `git commit -a` / `--all`. Stage exact files explicitly.",
    ),
    (
        re.compile(r"\bgit\s+commit\b.*\s--no-verify\b"),
        "Blocked `git commit --no-verify`.",
    ),
    (
        re.compile(r"\bgit\s+add\s+(?:\.|-A|--all)(?:\s|$|;|&&)"),
        "Blocked `git add .` / `-A` / `--all`. Stage exact files explicitly.",
    ),
    (
        re.compile(r"\bgit\s+push\b.*\s(?:--force|-f)\b"),
        "Blocked force-push.",
    ),
    (re.compile(r"\bgit\s+reset\s+--hard\b"), "Blocked `git reset --hard`."),
    (re.compile(r"\bgit\s+clean\b.*\s-[a-zA-Z]*f"), "Blocked `git clean -f`."),
)


def _ctx_name(ctx: ast.expr) -> str:
    if isinstance(ctx, ast.Call):
        func = ctx.func
        if isinstance(func, ast.Attribute):
            return func.attr
        if isinstance(func, ast.Name):
            return func.id
    return ""


def _simulate_file_content(tool_name: str, raw_path: str, args: dict[str, object]) -> str | None:
    p = Path(raw_path)
    if tool_name == "write_file":
        content = args.get("Content")
        if content is None:
            content = args.get("content")
        if not isinstance(content, str):
            return None
        if args.get("Append") and p.is_file():
            return p.read_text(encoding="utf-8") + content
        return content
    if tool_name == "edit_file":
        if not p.is_file():
            return None
        text = p.read_text(encoding="utf-8")
        edits = args.get("Edits") or args.get("edits")
        if isinstance(edits, list):
            for item in edits:
                if not isinstance(item, dict):
                    continue
                tgt = item.get("Target") or item.get("target")
                rep = item.get("Replacement")
                if rep is None:
                    rep = item.get("replacement")
                if isinstance(tgt, str) and isinstance(rep, str) and tgt in text:
                    text = text.replace(tgt, rep)
            return text
        tgt = args.get("Target") or args.get("target")
        rep = args.get("Replacement")
        if rep is None:
            rep = args.get("replacement")
        if isinstance(tgt, str) and isinstance(rep, str) and tgt in text:
            return text.replace(tgt, rep)
    return None


def _check_python_content(raw_path: str, content: str) -> str | None:
    try:
        tree = ast.parse(content, filename=raw_path)
    except SyntaxError:
        return None
    lines = content.splitlines()
    norm = raw_path.replace("\\", "/")
    is_test = norm.startswith("tests/") or "/tests/" in norm
    for node in ast.walk(tree):
        if isinstance(node, (ast.With, ast.AsyncWith)):
            names = [_ctx_name(item.context_expr) for item in node.items]
            with_line = lines[node.lineno - 1] if 0 < node.lineno <= len(lines) else ""
            if "suppress" in names and "# guard: allow-suppress-raise" not in with_line:
                for sub in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                    if isinstance(sub, ast.Raise):
                        sub_line = lines[sub.lineno - 1] if 0 < sub.lineno <= len(lines) else ""
                        if "# guard: allow-suppress-raise" not in sub_line:
                            return (
                                f"Blocked `{raw_path}:{sub.lineno}`: "
                                "`raise` inside `with suppress(...)`."
                            )
            if (
                is_test
                and any(n in ("raises", "assertRaises") for n in names)
                and "# guard: allow-multi-raises" not in with_line
            ):
                calls = [
                    s
                    for s in node.body
                    if any(isinstance(sub, (ast.Call, ast.Await)) for sub in ast.walk(s))
                ]
                if len(calls) >= 2:
                    return (
                        f"Blocked `{raw_path}:{node.lineno}`: "
                        "`assertRaises/raises` wraps multiple call statements."
                    )
        if is_test and isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
            for val in node.values:
                if isinstance(val, ast.Call) and (
                    (isinstance(val.func, ast.Attribute) and val.func.attr.startswith("assert"))
                    or (isinstance(val.func, ast.Name) and val.func.id.startswith("assert"))
                ):
                    return (
                        f"Blocked `{raw_path}:{node.lineno}`: "
                        "chained `assert*(...) and ...`; split into separate statements."
                    )
    return None


def evaluate_tool_call(tool_name: str, args: dict[str, object]) -> dict[str, str]:
    if tool_name in ("edit_file", "write_file"):
        raw_path = str(args.get("Path") or args.get("path") or "")
        if not raw_path:
            return {"decision": "allow"}
        norm = raw_path.replace("\\", "/")
        if "/.obsidian/" in f"/{norm}":
            return {"decision": "deny", "reason": "Blocked edit inside `.obsidian/`."}
        sim = _simulate_file_content(tool_name, raw_path, args)
        if sim is not None:
            if norm.endswith(".py"):
                reason = _check_python_content(raw_path, sim)
                if reason:
                    return {"decision": "deny", "reason": reason}
            if "/src/spool/web/" in norm or norm.startswith("src/spool/web/"):
                for m in _REMOTE_URL_RE.finditer(sim):
                    if not m.group(0).startswith("http://www.w3.org/"):
                        return {
                            "decision": "deny",
                            "reason": f"Blocked remote URL in Spool web asset: {m.group(0)}",
                        }
                if norm.endswith(".svg") and _LOOM_TERRACOTTA_RE.search(sim):
                    return {
                        "decision": "deny",
                        "reason": "Blocked Loom terracotta `#e2552d` in Spool SVG.",
                    }
            if norm.endswith("pyproject.toml") and re.search(
                r"^\s*dependencies\s*=\s*\[[^\]]+\]", sim, re.M
            ):
                return {
                    "decision": "deny",
                    "reason": "Blocked non-empty `dependencies` in Spool pyproject.toml (stdlib-only).",
                }
        return {"decision": "allow"}

    if tool_name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        for pat, reason in FORBIDDEN_GIT_PATTERNS:
            if pat.search(cmd):
                return {"decision": "deny", "reason": reason}
        if re.search(r"\bgit\s+add\b", cmd):
            for secret in SECRET_BASENAMES:
                if re.search(rf"(^|[\s/'\"]){re.escape(secret)}([\s'\";&]|$)", cmd):
                    return {"decision": "deny", "reason": f"Blocked staging `{secret}`."}
            if re.search(r"(^|[\s/'\"*])[^\s'\";&]+\.db(?:-(?:wal|shm))?([\s'\";&]|$)", cmd):
                return {"decision": "deny", "reason": "Blocked staging SQLite DB files."}
            if ".obsidian" in cmd:
                return {"decision": "deny", "reason": "Blocked staging `.obsidian/`."}
    return {"decision": "allow"}


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return
    tool_call = payload.get("toolCall") or {}
    print(
        json.dumps(
            evaluate_tool_call(
                str(tool_call.get("name") or ""),
                tool_call.get("args") or {},
            )
        )
    )


if __name__ == "__main__":
    main()
