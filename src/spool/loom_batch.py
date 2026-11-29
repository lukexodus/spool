#!/usr/bin/env python3
"""
anki_loom_batch.py - Syllabus-aware Loom `weave` topic -> single deduplicated .cards.md.

Reads `syllabus.md` + sorted `chapters/*.md` from a Loom weave output directory
or exported Obsidian vault topic folder, synthesizes non-redundant flashcards via
Loom Shuttle, and drops `<topic>.cards.md` (`status: draft`) in the topic folder.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spool import capture as anki_capture


def collect_topic_content(topic_dir: Path, max_chapters: int, max_chars: int) -> str:
    """Gather syllabus + chapters into a bounded synthesis input."""
    parts: List[str] = []
    syllabus = topic_dir / "syllabus.md"
    if syllabus.is_file():
        parts.append("=== SYLLABUS ===\n" + syllabus.read_text(encoding="utf-8").strip())

    chapters_dir = topic_dir / "chapters"
    chapter_files = (
        sorted(chapters_dir.glob("*.md"))
        if chapters_dir.is_dir()
        else sorted(
            p for p in topic_dir.glob("*.md")
            if p.name != "syllabus.md" and not p.name.endswith(".cards.md")
        )
    )
    if max_chapters > 0:
        chapter_files = chapter_files[:max_chapters]

    for ch in chapter_files:
        text = ch.read_text(encoding="utf-8").strip()
        if text:
            parts.append(f"=== CHAPTER: {ch.name} ===\n{text}")

    combined = "\n\n".join(parts)
    if len(combined) > max_chars:
        combined = combined[:max_chars] + "\n\n[TRUNCATED TO MAX_CHARS]"
    return combined


def pick_topic_dir_fzf() -> Optional[Path]:
    """Interactively pick a Loom weave or vault topic folder containing syllabus.md."""
    if not shutil.which("fzf"):
        raise RuntimeError("'fzf' is required when topic_dir is omitted.")
    roots = [
        Path.home() / "projects" / "loom" / "apps" / "weave" / "outputs",
        Path.home() / "Documents" / "Knowledge" / "Vaults" / "cvg",
        Path.home() / "Documents" / "Knowledge" / "Vaults" / "Luke's Dev",
    ]
    candidates: List[Path] = []
    for r in roots:
        if r.is_dir():
            for syl in sorted(r.rglob("syllabus.md")):
                if syl.parent.name != "debug_topic":
                    candidates.append(syl.parent)
    if not candidates:
        raise RuntimeError("No Loom topic folders (with syllabus.md) found.")
    proc = subprocess.run(
        [
            "fzf",
            "--header=Pick a Loom weave / vault topic folder",
            "--preview",
            "bat --color=always --style=plain {}/syllabus.md 2>/dev/null || head -n 50 {}/syllabus.md",
            "--preview-window=right:55%:wrap",
        ],
        input="\n".join(str(c) for c in candidates),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip())


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-loom-batch",
        description="Generate one deduplicated .cards.md from a Loom weave topic folder.",
    )
    parser.add_argument(
        "topic_dir",
        nargs="?",
        type=Path,
        default=None,
        help="Path to Loom topic or vault topic folder (omit to pick via fzf).",
    )
    parser.add_argument("--deck", default=None, help="Target Anki deck override.")
    parser.add_argument(
        "--domain",
        default="auto",
        choices=list(anki_capture.DOMAIN_GUIDANCE.keys()),
        help="Domain preset override (default: auto-inferred from path).",
    )
    parser.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"],
        help="LLM backend (default: auto -> Loom Shuttle chain).",
    )
    parser.add_argument("--max-chapters", type=int, default=0, help="Limit number of chapters (0 = all).")
    parser.add_argument("--max-chars", type=int, default=24000, help="Max input characters (default: 24000).")
    parser.add_argument("--out", type=Path, default=None, help="Output .cards.md path override.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing output .cards.md.")
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Write `status: approved` instead of `status: draft`.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Inspect discovered files without calling LLM.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.topic_dir is None:
        try:
            picked = pick_topic_dir_fzf()
        except RuntimeError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 1
        if not picked:
            return 0
        args.topic_dir = picked
    topic_dir = args.topic_dir.expanduser().resolve()
    if not topic_dir.is_dir():
        print(f"[ERROR] Topic directory not found: {topic_dir}", file=sys.stderr)
        return 1

    combined = collect_topic_content(topic_dir, args.max_chapters, args.max_chars)
    if not combined.strip():
        print(f"[ERROR] No syllabus or chapter Markdown files found in {topic_dir}", file=sys.stderr)
        return 1

    inferred_deck, inferred_domain, inferred_source = anki_capture.infer_vault_metadata(
        topic_dir / "syllabus.md"
    )
    deck = args.deck or inferred_deck or "CVG::Sciences-Books"
    domain = inferred_domain if (args.domain == "auto" and inferred_domain) else args.domain
    out_path = args.out.expanduser() if args.out else (topic_dir / f"{topic_dir.name}.cards.md")

    if args.dry_run:
        print(
            f"[DRY-RUN] topic='{topic_dir.name}' chars={len(combined)} "
            f"deck='{deck}' domain='{domain}' out='{out_path}'"
        )
        return 0

    custom_prompt = (
        "You are an expert spaced-repetition flashcard synthesizer.\n"
        f"{anki_capture.DOMAIN_GUIDANCE.get(domain, anki_capture.DOMAIN_GUIDANCE['auto'])}\n\n"
        "Synthesize 6 to 12 NON-REDUNDANT, high-signal flashcards across the whole topic syllabus "
        "and chapters below. Focus on core mental models, trade-offs, and key mechanisms; avoid "
        "overlapping cards across chapters.\n"
        "Output ONLY valid card blocks (`Q:`/`A:` or `{{c1::...}}` separated by `---`, NO YAML "
        "frontmatter, NO intro/outro chatter).\n\n"
        f"{combined}\n"
    )

    cards_md, used_backend = anki_capture.generate_cards_markdown(
        source_text=combined[:1200],
        domain=domain,
        backend=args.backend,
        is_document=True,
        custom_prompt=custom_prompt,
    )

    count = anki_capture.write_cards_output(
        out_path=out_path,
        cards_md=cards_md,
        deck=deck,
        tags=["loom-weave", topic_dir.name],
        append=False,
        force=args.force,
        source=inferred_source,
        status="approved" if args.auto_approve else "draft",
    )
    print(f"Synthesized {count} deduplicated card(s) via {used_backend} -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
