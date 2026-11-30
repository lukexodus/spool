#!/usr/bin/env python3
"""
anki_hub.py - Single fzf command palette for the entire ~/scripts/anki/ toolkit.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from typing import List, Tuple


ACTIONS: List[Tuple[str, List[str]]] = [
    ("1. Triage Drafts (approve / edit / delete)", ["anki-triage"]),
    ("2. Approve ALL Drafts (non-interactive)", ["anki-triage", "--approve-all", "--yes"]),
    ("3. Sync Approved Cards (Flashcards + Vaults)", ["anki-sync-md"]),
    ("4. Sync + Delete Superseded Notes", ["anki-sync-md", "--delete-superseded"]),
    ("5. Pick Specific .cards.md Files to Sync", ["anki-sync-md", "--pick"]),
    ("6. Capture Vault Note via fzf -> Draft Cards", ["anki-capture", "--pick", "--edit"]),
    ("7. Capture Loom Weave Topic -> Batch Cards", ["anki-loom-batch"]),
    ("8. Capture Clipboard Selection -> Inbox Draft", ["anki-capture", "--edit"]),
    ("9. Capture OCR Screen Region -> Inbox Draft", ["anki-capture", "--ocr", "--edit"]),
    ("10. Leech Doctor (diagnose struggling cards)", ["anki-leech-doctor"]),
    ("11. Polymath Bridge Cards (cross-domain)", ["anki-bridge"]),
    ("12. Check Due Count", ["anki-due"]),
    ("13. Scrape Summrize.com Books -> Cards", ["anki-summrize"]),
    ("14. Study Profiles: Plan / Drift Check", ["anki-profile", "plan"]),
    ("15. Study Profiles: Assign Profile (fzf)", ["anki-profile", "assign"]),
    ("16. FSRS Stats: Retention / Forecast / Leeches", ["anki-stats"]),
    ("17. Health Check (spool-doctor)", ["anki-doctor"]),
    ("18. Pull Anki Edits -> .cards.md (check)", ["anki-pull"]),
    ("19. Pull Anki Edits -> .cards.md (APPLY)", ["anki-pull", "--apply", "--on-conflict", "skip"]),
    ("20. Deck Merge Plan (4 FSRS tiers, dry-run)", ["anki-deck-merge"]),
    ("21. Card Quality Lint (LEARNING-CONSTITUTION rules)", ["anki-lint"]),
    ("22. Leech Doctor + Vault Context (FUT-005)", ["anki-leech-doctor", "--vault-context"]),
    ("23. Leech Sweep Report (deck-filtered hotspots)", ["anki-leech-sweep"]),
    ("24. Bar Nudge JSON (due + leeches + retention alerts)", ["anki-nudge", "--json"]),
    ("25. Review Due Cards in Terminal (FUT-011)", ["anki-review"]),
    ("26. List Due Cards (JSON)", ["anki-review", "--list", "--json"]),
    ("27. Hook loom weave topic -> cards (FUT-001)", ["anki-loom-hook"]),
    ("28. Image -> Image Occlusion draft (FUT-002)", ["anki-image-occlusion"]),
    ("29. Due Count (spool-due, core-based)", ["spool-due"]),
    ("30. Web Dashboard (localhost:8090)", ["spool-dashboard"]),
    ("31. Terminal Dashboard (curses)", ["spool-tui"]),
]


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="anki-hub", description="fzf palette for spool/anki commands.")
    ap.parse_args(argv)  # REV-006: real --help (previously passed only by accident)
    if not shutil.which("fzf"):
        print("Error: 'fzf' is required for anki-hub.", file=sys.stderr)
        return 1

    menu = "\n".join(label for label, _ in ACTIONS)
    proc = subprocess.run(
        ["fzf", "--header=Anki Agentic Hub — pick an action", "--height=50%", "--reverse"],
        input=menu,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return 0

    chosen = proc.stdout.strip()
    for label, cmd in ACTIONS:
        if label == chosen:
            return subprocess.run(cmd).returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
