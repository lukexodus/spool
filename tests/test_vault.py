#!/usr/bin/env python3
"""FUT-020 gate: one vault scan, shared by every consumer.

Wall-clock numbers belong to `scripts/perf-dashboard.py`; these tests assert the *work*
(`VaultScan.stats`), which is deterministic on any machine:

  * a scan globs the roots once and re-parses each file once, no matter how many
    consumers ask (lint + drafts + two doctor checks used to do it four times)
  * an edited file is picked up immediately (content cache keyed by mtime + size)
  * `ttl=0` callers (CLI tools) always see a fresh file list
  * doctor checks produce identical results with and without the shared scan
"""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from spool.core import vault  # noqa: E402
from spool import doctor, lint, sync_md, dash_data  # noqa: E402


CARD = """---
deck: Tech::OS
status: draft
---

Q: what is {n}?
A: a card
"""


def write_vault(root: pathlib.Path, n: int = 3) -> pathlib.Path:
    for i in range(n):
        d = root / f"d{i}"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"c{i}.cards.md").write_text(CARD.format(n=i), encoding="utf-8")
    return root


class VaultScanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="spool_vault_"))
        write_vault(self.tmp, 3)

    def tearDown(self) -> None:
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_files_are_glbbed_once_within_ttl(self) -> None:
        scan = vault.open_scan([str(self.tmp)], ttl=30)
        a = scan.files()
        b = scan.files()
        self.assertEqual(len(a), 3)
        self.assertEqual(a, b)
        self.assertEqual(scan.stats["globs"], 1, "second call must come from the cache")

    def test_ttl_zero_always_rescans(self) -> None:
        scan = vault.open_scan([str(self.tmp)], ttl=0)
        scan.files()
        (self.tmp / "late.cards.md").write_text(CARD.format(n=9), encoding="utf-8")
        self.assertEqual(len(scan.files()), 4, "ttl=0 callers (CLI) must see new files")
        self.assertEqual(scan.stats["globs"], 2)

    def test_edit_is_seen_immediately_despite_list_ttl(self) -> None:
        scan = vault.open_scan([str(self.tmp)], ttl=30)
        f = scan.files()[0]
        self.assertIn("status: draft", scan.text(f))
        f.write_text(CARD.format(n=1).replace("status: draft", "status: approved"),
                     encoding="utf-8")
        self.assertIn("status: approved", scan.text(f), "mtime+size must invalidate")

    def test_each_card_is_parsed_once_across_consumers(self) -> None:
        # the dashboard uses a 30s list TTL, so the walk happens once per collection
        scan = vault.open_scan([str(self.tmp)], ttl=30)
        lint.lint_paths([str(self.tmp)], scan=scan)
        dash_data.collect_drafts(_Paths(self.tmp), scan=scan)
        roots = [str(self.tmp)]
        doctor.DraftsCheck()._scan(_ctx(roots, scan))
        doctor.UnsyncedCheck().run(_ctx(roots, scan))
        # 3 files x 1 block each: parsing the vault once means 3 parse_card_block calls,
        # not the 12 this same sequence performed before FUT-020.
        self.assertEqual(scan.stats["parses"], 3, scan.stats)
        self.assertEqual(scan.stats["globs"], 1, scan.stats)

    def test_doctor_results_are_identical_with_and_without_scan(self) -> None:
        roots = [str(self.tmp)]
        plain_drafts = doctor.DraftsCheck()._scan(_ctx(roots, None))
        scan = vault.open_scan(roots, ttl=0)
        shared_drafts = doctor.DraftsCheck()._scan(_ctx(roots, scan))
        # the age of the oldest draft file is "now - mtime" and moves between calls, so
        # compare the counted facts, not the clock
        self.assertEqual(plain_drafts[:3], shared_drafts[:3])

        plain = doctor.UnsyncedCheck().run(_ctx(roots, None))
        shared = doctor.UnsyncedCheck().run(_ctx(roots, vault.open_scan(roots, ttl=0)))
        self.assertEqual(plain.status, shared.status)
        self.assertEqual(plain.detail, shared.detail)

    def test_lint_results_match_with_and_without_scan(self) -> None:
        plain = lint.lint_paths([str(self.tmp)])
        scan = vault.open_scan([str(self.tmp)], ttl=0)
        shared = lint.lint_paths([str(self.tmp)], scan=scan)
        self.assertEqual(plain.cards_scanned, shared.cards_scanned)
        self.assertEqual(plain.counts(), shared.counts())


class _Paths:
    """Minimal stand-in for spool.core.paths.Paths in `collect_drafts`."""

    def __init__(self, root: pathlib.Path) -> None:
        self.scan_roots_str = [str(root)]


def _ctx(roots, scan):
    from spool.core.checks import CheckContext
    from spool.core.paths import default_paths
    extra = {"scan_roots": roots}
    if scan is not None:
        extra["vault"] = scan
    return CheckContext(paths=default_paths(), gateway=None, extra=extra)


if __name__ == "__main__":
    unittest.main()
