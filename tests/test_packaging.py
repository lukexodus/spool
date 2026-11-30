#!/usr/bin/env python3
"""Packaging consistency guards: entrypoints, installer, hub, and bundle must agree.

Catches the classic drift: a new CLI added to pyproject but missing from
scripts/install-bin.sh (so it never lands on PATH), or a hub action pointing at
a command that doesn't exist.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # sibling test helpers (e.g. test_dashboard.build_db)

REPO = Path(__file__).resolve().parent.parent


def _pyproject_scripts() -> dict:
    text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
    section = text.split("[project.scripts]", 1)[1].split("[", 1)[0]
    out = {}
    for line in section.splitlines():
        m = re.match(r'^([A-Za-z0-9_-]+)\s*=\s*"([^"]+)"', line.strip())
        if m:
            out[m.group(1)] = m.group(2)
    return out


class PackagingTests(unittest.TestCase):
    def test_every_entrypoint_module_exists(self) -> None:
        scripts = _pyproject_scripts()
        self.assertGreater(len(scripts), 20)
        for name, target in scripts.items():
            mod = target.split(":")[0].replace(".", "/")
            path = REPO / "src" / f"{mod}.py"
            self.assertTrue(path.is_file(), f"entrypoint {name} -> {target} but {path} missing")

    def test_install_bin_covers_all_spool_entrypoints(self) -> None:
        scripts = _pyproject_scripts()
        installer = (REPO / "scripts" / "install-bin.sh").read_text(encoding="utf-8")
        missing = [name for name in scripts
                   if name.startswith("spool-")
                   and re.search(rf"[: \"]{re.escape(name)}(?:[ \"])", installer) is None]
        # anki-due is intentionally excluded (legacy real file at ~/.local/bin/anki-due)
        self.assertEqual(missing, [], f"spool-* entrypoints missing from install-bin.sh: {missing}")

    def test_no_anki_due_alias(self) -> None:
        # guard: never add an anki-due alias — install-bin would clobber the legacy real file
        scripts = _pyproject_scripts()
        self.assertNotIn("anki-due", scripts)

    def test_hub_actions_reference_existing_commands(self) -> None:
        from spool import hub
        installer = (REPO / "scripts" / "install-bin.sh").read_text(encoding="utf-8")
        for label, cmd in hub.ACTIONS:
            base = cmd[0]
            installed = re.search(rf"[: \"]{re.escape(base)}(?:[ \"]|$)", installer) is not None
            # anki-due = legacy real file at ~/.local/bin, intentionally not managed by install-bin
            self.assertTrue(
                installed or base in ("foot", "anki", "anki-due"),
                f"hub action '{label}' runs '{base}' which is not installed by install-bin.sh",
            )

    def test_bundle_dev_covers_all_src_modules(self) -> None:
        bundle = (REPO / "scripts" / "apc-bundle.sh").read_text(encoding="utf-8")
        for path in sorted((REPO / "src" / "spool").glob("*.py")):
            if path.name == "__init__.py":
                continue
            rel = f"src/spool/{path.name}"
            self.assertIn(rel, bundle, f"{rel} missing from apc-bundle.sh")


class UmbrellaCliTests(unittest.TestCase):
    """FUT-016: `spool <command>` umbrella CLI (loom-style) dispatching to the
    same module main() as the spool-<command> / anki-<command> entrypoints."""

    def test_umbrella_entrypoint_registered_installed_bundled(self) -> None:
        scripts = _pyproject_scripts()
        self.assertEqual(scripts.get("spool"), "spool.cli:main")
        installer = (REPO / "scripts" / "install-bin.sh").read_text(encoding="utf-8")
        self.assertRegex(installer, r'cli\.py:spool\b')
        bundle = (REPO / "scripts" / "apc-bundle.sh").read_text(encoding="utf-8")
        self.assertIn("src/spool/cli.py", bundle)

    def test_commands_match_spool_scripts(self) -> None:
        from spool import cli
        scripts = _pyproject_scripts()
        for name, (mod, _help) in cli.COMMANDS.items():
            self.assertIn(f"spool-{name}", scripts, f"`spool {name}` has no spool-{name} script")
            self.assertEqual(scripts[f"spool-{name}"].split(":")[0], mod,
                             f"`spool {name}` dispatches to {mod} but spool-{name} uses another module")

    def test_help_and_unknown_command(self) -> None:
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from spool import cli
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.main([])
        self.assertEqual(rc, 0)
        self.assertIn("spool <command>", buf.getvalue())
        for cmd in ("tui", "dashboard", "stats", "doctor", "sync-md"):
            self.assertIn(cmd, buf.getvalue())
        err = io.StringIO()
        with redirect_stderr(err):
            rc = cli.main(["bogus"])
        self.assertEqual(rc, 2)
        self.assertIn("unknown command", err.getvalue())

    def test_dispatch_tui_print_hermetic(self) -> None:
        # dispatch reaches the real module main(), forwarding injectable hooks
        import dataclasses
        import io
        import tempfile
        from contextlib import redirect_stdout
        from pathlib import Path
        from spool import cli
        from spool.core.anki_gateway import AnkiGateway
        from spool.core.paths import default_paths
        from test_dashboard import build_db
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "collection.anki2"
            build_db(db)
            scan = Path(td) / "scan"
            scan.mkdir()
            (scan / "a.cards.md").write_text(
                "---\ndeck: Tech::OS\nstatus: approved\n---\n\nQ: x?\nA: y\n", encoding="utf-8")
            paths = dataclasses.replace(default_paths(), scan_roots=[scan],
                                        flashcards_root=scan, collection_db=db)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["tui", "--print", "--screen", "overview"], paths=paths,
                              gateway_factory=lambda pp: AnkiGateway(
                                  paths=pp, base_url="http://127.0.0.1:1", live_timeout=0.2))
            self.assertEqual(rc, 0)
            self.assertIn("spool-tui", buf.getvalue())


class DueTests(unittest.TestCase):
    def test_due_json_dead_channel(self) -> None:
        import io
        import json
        import tempfile
        from contextlib import redirect_stdout
        from pathlib import Path
        from spool import due
        with tempfile.TemporaryDirectory() as td:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = due.main(["--json", "--db", str(Path(td) / "none.anki2"), "--url", "http://127.0.0.1:1"])
            self.assertEqual(rc, 0)
            d = json.loads(buf.getvalue())
            self.assertEqual(d["source"], "none")
            self.assertEqual(d["due"], 0)
            self.assertFalse(d["running"])

    def test_due_sqlite_ro_against_fixture_db(self) -> None:
        # REV-004: hermetic — fixture DB, never the real ~/.local/share/Anki2
        import io
        import json
        import tempfile
        from contextlib import redirect_stdout
        from spool import due
        from test_dashboard import build_db
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "collection.anki2"
            build_db(db)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = due.main(["--json", "--db", str(db), "--url", "http://127.0.0.1:1"])
            self.assertEqual(rc, 0)
            d = json.loads(buf.getvalue())
            self.assertEqual(d["source"], "sqlite-ro")
            self.assertGreater(d["due"], 0)

    def test_every_entrypoint_help_smoke(self) -> None:
        # REV-004: run each CLI module as a plain script (`python3 src/spool/x.py --help`),
        # exactly how the ~/.local/bin symlinks execute them — catches import bootstraps
        # that only work when imported as a package.
        import subprocess
        from concurrent.futures import ThreadPoolExecutor
        scripts = _pyproject_scripts()
        self.assertGreater(len(scripts), 20)
        entries = []
        for name, target in sorted(scripts.items()):
            mod = target.split(":")[0].replace(".", "/")
            entries.append((name, REPO / "src" / f"{mod}.py"))
        self.assertGreater(len(entries), 20)

        def smoke(path):
            # independent `--help` subprocesses — safe to run concurrently;
            # assertion order is preserved below (results kept in input order)
            return subprocess.run(
                [sys.executable, str(path), "--help"],
                capture_output=True, text=True, timeout=60,
            )

        # PERF: 50 spawns x ~0.2s interpreter+import boot dominated the suite
        # (9.7s serial); 8 workers cut it to ~1.5s without weakening anything.
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(smoke, [p for _, p in entries]))
        for (name, path), r in zip(entries, results):
            with self.subTest(entrypoint=name):
                self.assertEqual(r.returncode, 0,
                                 f"{name}: {path} --help failed: {r.stderr[-400:]}")


    def test_entrypoints_importing_spool_have_bootstrap(self) -> None:
        # REV-005: a module that does `from spool import ...` but lacks the
        # sys.path bootstrap crashes with ModuleNotFoundError when executed as a
        # symlinked script (~/.local/bin/*) — the --help smoke never reaches it
        # because the import is often function-local
        scripts = _pyproject_scripts()
        for name, target in sorted(scripts.items()):
            mod = target.split(":")[0].replace(".", "/")
            path = REPO / "src" / f"{mod}.py"
            src = path.read_text(encoding="utf-8")
            if re.search(r"^\s*(from spool[\s.]|import spool[\s.])", src, re.MULTILINE):
                with self.subTest(entrypoint=name):
                    self.assertIn("sys.path.insert", src,
                                  f"{name}: imports spool.* but has no sys.path bootstrap")


    def test_no_relative_imports_in_entrypoints(self) -> None:
        # REV-006: function-local `from . import ...` breaks when the module runs
        # as a symlinked script (__package__ == "") — the classic deck_merge bug
        import re as _re
        scripts = _pyproject_scripts()
        for name, target in sorted(scripts.items()):
            mod = target.split(":")[0].replace(".", "/")
            src = (REPO / "src" / f"{mod}.py").read_text(encoding="utf-8")
            with self.subTest(entrypoint=name):
                self.assertIsNone(
                    _re.search(r"^\s*from \.[\w]* import", src, _re.MULTILINE),
                    f"{name}: relative import breaks symlink execution",
                )


if __name__ == "__main__":
    unittest.main()
