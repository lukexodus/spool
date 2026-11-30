#!/usr/bin/env python3
"""
anki_triage.py - Interactive fzf + bat approval TUI for draft .cards.md flashcards.

Scans ~/Documents/Knowledge/Vaults (or given paths) for `status: draft` cards and lets you
preview, approve, edit, delete, or sync them in seconds.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spool import sync_md as anki_sync_md


DEFAULT_SCAN_ROOTS = [
    str(Path.home() / "Documents" / "Knowledge" / "Flashcards"),
    str(Path.home() / "Documents" / "Knowledge" / "Vaults"),
]


def _read_text_safe(fpath: Path) -> Optional[str]:
    """REV-004: a bad-encoding file must not crash triage — skip it."""
    try:
        return fpath.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"[skip] {fpath}: {exc}", file=sys.stderr)
        return None


def collect_drafts(paths: List[str]) -> List[Tuple[Path, int, str, str, str]]:
    """Return list of (file_path, card_index, deck, preview_line, raw_block) for draft cards."""
    files = anki_sync_md.collect_target_files(paths)
    drafts: List[Tuple[Path, int, str, str, str]] = []
    for fpath in files:
        raw_content = _read_text_safe(fpath)
        if raw_content is None:
            continue
        meta, body = anki_sync_md.parse_frontmatter(raw_content)
        blocks = anki_sync_md.split_card_blocks(body)
        for idx, blk in enumerate(blocks):
            card = anki_sync_md.parse_card_block(blk, idx, meta)
            if card.status == "draft":
                first_line = next(
                    (ln.strip() for ln in card.body.splitlines() if ln.strip()),
                    "(empty card)",
                )
                drafts.append((fpath, idx, card.deck, first_line[:90], blk))
    return drafts


def rewrite_card_in_file(
    file_path: Path,
    card_index: int,
    action: str,
) -> None:
    """Approve or delete a specific card index inside a `.cards.md` file."""
    raw_content = _read_text_safe(file_path)
    if raw_content is None:
        return
    meta, body = anki_sync_md.parse_frontmatter(raw_content)

    fm_prefix = ""
    if meta:
        lines = raw_content.splitlines(keepends=True)
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                fm_prefix = "".join(lines[: idx + 1])
                break

    blocks = anki_sync_md.split_card_blocks(body)
    if card_index < 0 or card_index >= len(blocks):
        return

    if action == "approve":
        blocks[card_index] = anki_sync_md.upsert_directive(
            blocks[card_index], "status", "approved"
        )
    elif action == "delete":
        blk = blocks[card_index]
        if re.search(r"<!--\s*anki-id\s*:", blk, re.IGNORECASE):
            # REV-004: tombstone synced cards (status: delete) so the next
            # sync_md run deletes the Anki note instead of orphaning it
            blocks[card_index] = anki_sync_md.upsert_directive(blk, "status", "delete")
        else:
            blocks.pop(card_index)

    if blocks:
        joined = "\n---\n".join(b.strip("\n") for b in blocks)
        new_content = f"{fm_prefix.rstrip()}\n\n{joined}\n" if fm_prefix else f"{joined}\n"
    else:
        new_content = f"{fm_prefix.rstrip()}\n" if fm_prefix else ""

    anki_sync_md.atomic_write_text(file_path, new_content)


def approve_all(paths: List[str], yes: bool = False) -> int:
    """Approve every `status: draft` card across target paths. Returns count approved.

    REV-006: bulk approval is a Constitution §1 gate action — require an explicit
    `yes` (flag or typed confirmation) unless the caller passed --yes.
    """
    drafts = collect_drafts(paths)
    if not drafts:
        print("No draft cards found.")
        return 0
    if not yes:
        try:
            ans = input(f"Approve ALL {len(drafts)} draft card(s) across "
                        f"{len({d[0] for d in drafts})} file(s)? [y/N] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("aborted.")
            return 0
        if ans not in ("y", "yes"):
            print("aborted — nothing approved.")
            return 0
    # Group by file and approve in reverse index order so indices stay valid
    by_file: Dict[Path, List[int]] = {}
    for fpath, cidx, _, _, _ in drafts:
        by_file.setdefault(fpath, []).append(cidx)
    total = 0
    for fpath, indices in by_file.items():
        for cidx in sorted(indices, reverse=True):
            rewrite_card_in_file(fpath, cidx, "approve")
            total += 1
        print(f"[APPROVED ALL] {fpath} ({len(indices)} card(s))")
    print(f"Approved {total} draft card(s) across {len(by_file)} file(s).")
    return total


def run_interactive(paths: List[str], yes: bool = False) -> int:
    if not shutil.which("fzf"):
        print("Error: 'fzf' is required for interactive triage.", file=sys.stderr)
        return 1

    touched_files: set[Path] = set()
    preview_cmd = (
        "bat --color=always --style=plain --language=markdown {1} 2>/dev/null || cat {1}"
    )

    with tempfile.TemporaryDirectory(prefix="anki_triage_") as tmpdir:
        while True:
            drafts = collect_drafts(paths)
            if not drafts:
                print("All clear — zero draft cards remaining.")
                break

            entries: List[str] = []
            for i, (fpath, cidx, deck, preview_line, raw_blk) in enumerate(drafts):
                preview_file = Path(tmpdir) / f"card_{i}.md"
                preview_file.write_text(
                    f"<!-- File: {fpath} (#{cidx + 1}) | Deck: {deck} -->\n\n{raw_blk.strip()}\n",
                    encoding="utf-8",
                )
                label = f"{fpath.name} #{cidx + 1} | {deck} | {preview_line}"
                entries.append(f"{preview_file}\t{fpath}\t{cidx}\t{label}")

            proc = subprocess.run(
                [
                    "fzf",
                    "--delimiter=\t",
                    "--with-nth=4",
                    "--expect=enter,ctrl-a,ctrl-y,ctrl-e,ctrl-d,ctrl-s",
                    "--header=Enter/Ctrl-A: Approve | Ctrl-Y: Approve ALL | Ctrl-E: Edit | Ctrl-D: Delete | Ctrl-S: Sync | Esc: Quit",
                    "--preview",
                    preview_cmd,
                    "--preview-window=right:55%:wrap",
                ],
                input="\n".join(entries),
                capture_output=True,
                text=True,
            )
            if proc.returncode not in (0, 1):
                break
            lines = proc.stdout.splitlines()
            if not lines:
                break

            key = lines[0].strip()
            if key == "ctrl-y":
                # F1: `args` is not defined in run_interactive — take the flag as a
                # parameter; only mark files touched when the bulk approve did work
                approved = approve_all(paths, yes=yes)
                if approved > 0:
                    touched_files.update(f for f, _, _, _, _ in drafts)
                continue
            if key == "ctrl-s":
                targets = sorted(str(p) for p in touched_files) if touched_files else paths
                anki_sync_md.main(targets)
                continue

            if len(lines) < 2:
                break

            parts = lines[1].split("\t")
            if len(parts) < 3:
                break
            target_file = Path(parts[1])
            card_idx = int(parts[2])

            if key in ("", "enter", "ctrl-a"):
                rewrite_card_in_file(target_file, card_idx, "approve")
                touched_files.add(target_file)
                print(f"[APPROVED] {target_file.name} #{card_idx + 1}")
            elif key == "ctrl-d":
                rewrite_card_in_file(target_file, card_idx, "delete")
                touched_files.add(target_file)
                print(f"[DELETED DRAFT] {target_file.name} #{card_idx + 1}")
            elif key == "ctrl-e":
                editor = os.environ.get("EDITOR") or "nvim"
                # REV-004: $EDITOR may carry flags ("code --wait") — split it
                subprocess.run(shlex.split(editor) + [str(target_file)], check=False)
                touched_files.add(target_file)

    if touched_files:
        print(f"Touched {len(touched_files)} file(s). Run `anki-sync-md` to sync approved cards.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-triage",
        description="Interactive fzf + bat approval TUI for draft .cards.md flashcards.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        default=DEFAULT_SCAN_ROOTS,
        help="Files or directories to scan for drafts (default: Flashcards + Vaults).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print a non-interactive list of all draft cards and exit.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip the confirmation prompt for --approve-all / Ctrl-Y (bulk gate action, LEARNING-CONSTITUTION §1).",
    )
    parser.add_argument(
        "--approve-all",
        action="store_true",
        help="Approve all `status: draft` cards in the target paths and exit.",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.approve_all:
        approve_all(args.paths, yes=args.yes)
        return 0
    if args.list:
        drafts = collect_drafts(args.paths)
        if not drafts:
            print("No draft cards found.")
            return 0
        for fpath, cidx, deck, preview, _ in drafts:
            print(f"{fpath} | #{cidx + 1} | {deck} | {preview}")
        print(f"Total draft cards: {len(drafts)}")
        return 0
    return run_interactive(args.paths, yes=args.yes)


if __name__ == "__main__":
    sys.exit(main())
