#!/usr/bin/env python3
"""Stdlib-only mechanical hygiene & invariant auditor for `spool`."""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

_REMOTE_URL_RE = re.compile(r"https?://[^\s\"'<>)]+", re.I)
_LOOM_TERRACOTTA_RE = re.compile(r"#e2552d\b", re.I)
_SECRET_BASENAMES = frozenset({"profiles.yaml", "prompts.yaml"})


@dataclass(frozen=True, slots=True)
class Finding:
    """Single hygiene finding."""

    check: str
    path: str
    line: int
    message: str


def _ctx_name(ctx: ast.expr) -> str:
    if isinstance(ctx, ast.Call):
        func = ctx.func
        if isinstance(func, ast.Attribute):
            return func.attr
        if isinstance(func, ast.Name):
            return func.id
    return ""


def _stmt_has_call_or_await(stmt: ast.stmt) -> bool:
    return any(isinstance(sub, (ast.Call, ast.Await)) for sub in ast.walk(stmt))


def _has_skip_decorator(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    for dec in fn.decorator_list:
        if "skip" in ast.unparse(dec).lower():
            return True
    return False


def audit_pyproject(root: Path) -> list[Finding]:
    """Verify `spool` maintains `dependencies = []` (stdlib-only invariant)."""
    pp_path = root / "pyproject.toml"
    if not pp_path.is_file():
        return []
    data = tomllib.loads(pp_path.read_text(encoding="utf-8"))
    deps = data.get("project", {}).get("dependencies")
    if deps != []:
        return [
            Finding(
                check="stdlib_only",
                path="pyproject.toml",
                line=1,
                message=f"Spool must remain stdlib-only (`dependencies = []`), found {deps!r}",
            )
        ]
    return []


def audit_python_ast(py_files: Sequence[Path], root: Path) -> list[Finding]:
    """Check Python files for suppress-raise, stacked assertRaises, chained asserts, empty tests."""
    findings: list[Finding] = []
    for p in py_files:
        rel = str(p.relative_to(root))
        try:
            text = p.read_text(encoding="utf-8")
            lines = text.splitlines()
            tree = ast.parse(text, filename=str(p))
        except (OSError, SyntaxError) as exc:
            findings.append(
                Finding("ast", rel, getattr(exc, "lineno", 1) or 1, f"Parse error: {exc}")
            )
            continue

        is_test = rel.startswith("tests/") or "/tests/" in rel
        for node in ast.walk(tree):
            if isinstance(node, (ast.With, ast.AsyncWith)):
                names = [_ctx_name(item.context_expr) for item in node.items]
                with_line = lines[node.lineno - 1] if 0 < node.lineno <= len(lines) else ""
                if "suppress" in names and "# guard: allow-suppress-raise" not in with_line:
                    for sub in ast.walk(ast.Module(body=node.body, type_ignores=[])):
                        if isinstance(sub, ast.Raise):
                            sub_line = (
                                lines[sub.lineno - 1] if 0 < sub.lineno <= len(lines) else ""
                            )
                            if "# guard: allow-suppress-raise" not in sub_line:
                                findings.append(
                                    Finding(
                                        "ast_suppress_raise",
                                        rel,
                                        sub.lineno,
                                        "`raise` inside `with suppress(...)` hides raised errors",
                                    )
                                )
                if (
                    is_test
                    and any(n in ("raises", "assertRaises") for n in names)
                    and "# guard: allow-multi-raises" not in with_line
                ):
                    calls = [s for s in node.body if _stmt_has_call_or_await(s)]
                    if len(calls) >= 2:
                        findings.append(
                            Finding(
                                "ast_multi_raises",
                                rel,
                                node.lineno,
                                f"`assertRaises/raises` wraps {len(calls)} call statements",
                            )
                        )

            if is_test and isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And):
                for val in node.values:
                    if isinstance(val, ast.Call) and (
                        (isinstance(val.func, ast.Attribute) and val.func.attr.startswith("assert"))
                        or (isinstance(val.func, ast.Name) and val.func.id.startswith("assert"))
                    ):
                        findings.append(
                            Finding(
                                "ast_chained_assert",
                                rel,
                                node.lineno,
                                "Chained `assert*(...) and ...`; split assertions cleanly",
                            )
                        )
                        break

            if (
                is_test
                and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name.startswith("test_")
                and not _has_skip_decorator(node)
            ):
                body = [
                    s
                    for s in node.body
                    if not (
                        isinstance(s, ast.Expr)
                        and isinstance(s.value, ast.Constant)
                        and isinstance(s.value.value, str)
                    )
                ]
                if len(body) == 1 and (
                    isinstance(body[0], ast.Pass)
                    or (
                        isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant)
                        and body[0].value.value is Ellipsis
                    )
                ):
                    findings.append(
                        Finding(
                            "ast_empty_test",
                            rel,
                            node.lineno,
                            f"Empty test placeholder `{node.name}` without skip decorator",
                        )
                    )
    return findings


def audit_web_and_assets(root: Path) -> list[Finding]:
    """Verify zero remote URLs, zero `#e2552d`, and SVG byte budgets in `src/spool/web/`."""
    web_dir = root / "src/spool/web"
    if not web_dir.is_dir():
        return []
    findings: list[Finding] = []
    for p in sorted(web_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(root))
        if p.suffix.lower() in (".html", ".js", ".css", ".svg"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            for m in _REMOTE_URL_RE.finditer(text):
                url = m.group(0)
                if url.startswith("http://www.w3.org/"):
                    continue
                line = text[: m.start()].count("\n") + 1
                findings.append(
                    Finding("remote_url", rel, line, f"Disallowed remote URL in web asset: {url}")
                )
        if p.suffix.lower() == ".svg":
            text = p.read_text(encoding="utf-8", errors="ignore")
            for m in _LOOM_TERRACOTTA_RE.finditer(text):
                line = text[: m.start()].count("\n") + 1
                findings.append(
                    Finding(
                        "palette_violation",
                        rel,
                        line,
                        "Loom terracotta `#e2552d` is banned in Spool SVGs (use amber tokens)",
                    )
                )

    brand_dir = web_dir / "assets/brand"
    assets_dir = web_dir / "assets"
    if brand_dir.is_dir():
        brand_bytes = sum(f.stat().st_size for f in brand_dir.rglob("*.svg") if f.is_file())
        if brand_bytes > 40 * 1024:
            findings.append(
                Finding(
                    "asset_budget",
                    "src/spool/web/assets/brand",
                    1,
                    f"Brand SVG bytes {brand_bytes} exceed 40 KB budget",
                )
            )
    if assets_dir.is_dir():
        assets_bytes = sum(f.stat().st_size for f in assets_dir.rglob("*.svg") if f.is_file())
        if assets_bytes > 60 * 1024:
            findings.append(
                Finding(
                    "asset_budget",
                    "src/spool/web/assets",
                    1,
                    f"Total SVG asset bytes {assets_bytes} exceed 60 KB budget",
                )
            )
    return findings


def audit_git_secrets(root: Path) -> list[Finding]:
    """Ensure secrets/DBs/Obsidian files are never tracked by git."""
    if not (root / ".git").exists():
        return []
    proc = subprocess.run(
        ["git", "ls-files"],
        cwd=str(root),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return []
    findings: list[Finding] = []
    for tracked in proc.stdout.splitlines():
        norm = tracked.replace("\\", "/")
        base = Path(norm).name
        if (
            base in _SECRET_BASENAMES
            or base.endswith((".db", ".db-wal", ".db-shm"))
            or "/.obsidian/" in f"/{norm}"
        ):
            findings.append(
                Finding("git_secret", norm, 1, f"Sensitive file `{norm}` must not be tracked")
            )
    return findings


def run_audit(root: Path, targets: Sequence[Path] | None = None) -> list[Finding]:
    findings: list[Finding] = []
    if targets:
        py_files = [p for p in targets if p.suffix == ".py" and p.is_file()]
    else:
        py_files = sorted(
            p
            for sub in ("src", "tests")
            if (root / sub).is_dir()
            for p in (root / sub).rglob("*.py")
        )
        findings.extend(audit_pyproject(root))
        findings.extend(audit_git_secrets(root))
    findings.extend(audit_python_ast(py_files, root))
    findings.extend(audit_web_and_assets(root))
    return findings


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Spool mechanical hygiene & invariant auditor")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true")
    parser.add_argument("paths", nargs="*", type=Path)
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = args.root.resolve()
    resolved = [p if p.is_absolute() else (root / p) for p in args.paths]
    findings = run_audit(root, resolved or None)

    if args.json:
        print(json.dumps([asdict(f) for f in findings], indent=2))
    elif findings:
        for f in findings:
            print(f"[{f.check}] {f.path}:{f.line}: {f.message}", file=sys.stderr)
        print(f"Spool hygiene audit failed with {len(findings)} finding(s).", file=sys.stderr)
    else:
        print("Spool hygiene audit OK (0 violations).")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
