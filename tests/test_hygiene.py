"""Offline tests for `scripts/audit_hygiene.py` and `.agents/hooks/`."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class HygieneAuditTests(unittest.TestCase):
    def test_real_repo_passes_audit(self) -> None:
        audit = _load_module("spool_audit_hygiene", REPO_ROOT / "scripts/audit_hygiene.py")
        self.assertEqual(audit.main(["--root", str(REPO_ROOT)]), 0)

    def test_audit_catches_synthetic_violations(self) -> None:
        audit = _load_module("spool_audit_hygiene", REPO_ROOT / "scripts/audit_hygiene.py")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "spool"\ndependencies = ["requests"]\n',
                encoding="utf-8",
            )
            bad_test = root / "tests/test_bad.py"
            bad_test.parent.mkdir(parents=True, exist_ok=True)
            bad_test.write_text(
                "import contextlib, unittest\n"
                "class Bad(unittest.TestCase):\n"
                "    def test_multi(self):\n"
                "        with self.assertRaises(ValueError):\n"
                "            int('1')\n"
                "            int('x')\n"
                "    def test_sup(self):\n"
                "        with contextlib.suppress(Exception):\n"
                "            raise RuntimeError('x')\n"
                "    def test_empty(self):\n"
                "        pass\n"
                "    def test_chain(self):\n"
                "        return self.assertEqual(1, 1) and self.assertEqual(2, 2)\n",
                encoding="utf-8",
            )
            svg = root / "src/spool/web/assets/icons/bad.svg"
            svg.parent.mkdir(parents=True, exist_ok=True)
            svg.write_text(
                '<svg><circle fill="#e2552d"/><a href="https://cdn.example/x"/></svg>\n',
                encoding="utf-8",
            )

            findings = audit.run_audit(root)
            checks = {f.check for f in findings}
            self.assertIn("stdlib_only", checks)
            self.assertIn("ast_multi_raises", checks)
            self.assertIn("ast_suppress_raise", checks)
            self.assertIn("ast_empty_test", checks)
            self.assertIn("ast_chained_assert", checks)
            self.assertIn("palette_violation", checks)
            self.assertIn("remote_url", checks)

    def test_pre_tool_guard_and_stop_hook(self) -> None:
        guard = _load_module("spool_guard", REPO_ROOT / ".agents/hooks/pre_tool_guard.py")
        stop = _load_module("spool_stop", REPO_ROOT / ".agents/hooks/stop_check.py")

        self.assertEqual(
            guard.evaluate_tool_call("run_command", {"CommandLine": "git add ."})["decision"],
            "deny",
        )
        self.assertEqual(
            guard.evaluate_tool_call(
                "write_file",
                {"Path": "/tmp/src/spool/web/x.svg", "Content": '<svg fill="#e2552d"/>'},
            )["decision"],
            "deny",
        )
        self.assertEqual(
            guard.evaluate_tool_call(
                "write_file",
                {"Path": "/tmp/pyproject.toml", "Content": 'dependencies = ["httpx"]'},
            )["decision"],
            "deny",
        )

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            subprocess.run(["git", "init"], cwd=str(root), check=True, capture_output=True)
            (root / "scripts").mkdir()
            (root / "scripts/run-tests.sh").write_text(
                "#!/usr/bin/env bash\necho 'unit fail' >&2\nexit 1\n",
                encoding="utf-8",
            )
            (root / "src.py").write_text("x = 1\n", encoding="utf-8")

            conv_id = f"spool-stop-{root.name}"
            cf = Path(f"/tmp/agy-spool-stop-{conv_id}.json")
            cf.unlink(missing_ok=True)

            r1 = stop.evaluate_stop(
                {"conversationId": conv_id, "terminationReason": "NO_TOOL_CALL"},
                root,
            )
            self.assertEqual(r1.get("decision"), "continue")
            r2 = stop.evaluate_stop(
                {
                    "conversationId": conv_id,
                    "terminationReason": "NO_TOOL_CALL",
                    "continuationActive": True,
                },
                root,
            )
            self.assertEqual(r2.get("decision"), "continue")
            r3 = stop.evaluate_stop(
                {
                    "conversationId": conv_id,
                    "terminationReason": "NO_TOOL_CALL",
                    "continuationActive": True,
                },
                root,
            )
            self.assertEqual(r3, {})


if __name__ == "__main__":
    unittest.main()
