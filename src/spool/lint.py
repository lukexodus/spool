#!/usr/bin/env python3
"""
lint.py - `spool-lint` (FUT-008): smart card quality linter.

Pre-sync validator enforcing LEARNING-CONSTITUTION.md card-engineering laws on
`.cards.md` files. Pure rules over parsed CardBlocks — no IO beyond reading the
md files — so it is hermetic-testable. Also exposed as the `card-quality` check
in `spool-doctor`.

Rules (severity: error = likely leech source, warn = quality smell):
  L1 bloated-answer    Back field > 600 chars or > 12 lines            [P2,P7,P14]
  L2 multi-fact        Q contains a 3+ item enumeration or 2+ "?"     [P2,P7]
  L3 vague-cue         Q stripped < 10 chars (orphaned/ambiguous)      [P16]
  L4 missing-anchor    no tags, no source, deck == Default             [P3,P16]
  L5 trivial-cloze     cloze deletion < 3 chars or a stopword          [P4,P11,P22]
  L6 duplicate         same normalized front twice in one file         [P13,P16]
  L7 polyglot-modality Languages::* card without <!-- audio -->        [P8,P24]
  L8 verbatim-quote    Q embeds a > 200-char quoted passage            [P4,P19,P20]
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from spool import sync_md

MAX_BACK_CHARS = 600       # warn above this
MAX_BACK_LINES = 12
HARD_BACK_CHARS = 1000     # error above this (clearly bloated)
HARD_BACK_LINES = 20
MIN_Q_CHARS = 10
MAX_QUOTE_CHARS = 200
CLOZE_MIN_CHARS = 3
STOPWORDS = {
    "the", "a", "an", "is", "are", "of", "to", "in", "on", "and", "or", "it",
    "that", "this", "be", "was", "for", "with", "as", "by", "at", "from",
}


@dataclass
class LintIssue:
    rule: str
    severity: str          # "error" | "warn"
    file: str
    index: int
    message: str
    evidence: str = ""

    def to_dict(self) -> Dict[str, object]:
        return {"rule": self.rule, "severity": self.severity, "file": self.file,
                "index": self.index, "message": self.message, "evidence": self.evidence}


@dataclass
class LintReport:
    files_scanned: int
    cards_scanned: int
    issues: List[LintIssue] = field(default_factory=list)

    def counts(self) -> Dict[str, int]:
        out: Dict[str, int] = {"error": 0, "warn": 0}
        for i in self.issues:
            out[i.severity] = out.get(i.severity, 0) + 1
        return out

    def to_dict(self) -> Dict[str, object]:
        return {
            "files_scanned": self.files_scanned,
            "cards_scanned": self.cards_scanned,
            "counts": self.counts(),
            "issues": [i.to_dict() for i in self.issues],
        }


def _norm_front(text: str) -> str:
    # Preserve Unicode word characters (Hebrew/Hanzi/Kana/Kanji) so non-Latin
    # language cards are not all collapsed into the same ASCII anchor string.
    return re.sub(r"[^\w]+", " ", text.lower(), flags=re.UNICODE).strip()


def lint_block(card: sync_md.CardBlock, file_path: Path, seen_fronts: Dict[str, int]) -> List[LintIssue]:
    out: List[LintIssue] = []
    f = str(file_path)

    def add(rule: str, severity: str, msg: str, evidence: str = "") -> None:
        out.append(LintIssue(rule=rule, severity=severity, file=f, index=card.index,
                             message=msg, evidence=evidence[:200]))

    body = card.body
    q_match = re.search(r"(?m)^Q:\s*(.*)$", body)
    q_text = q_match.group(1).strip() if q_match else ""
    a_match = re.search(r"(?m)^A:\s*", body)
    back = body[a_match.end():] if a_match else ""

    # L1 bloated answer (error only when clearly bloated; warn when merely long)
    if len(back) > HARD_BACK_CHARS or len(back.splitlines()) > HARD_BACK_LINES:
        add("L1", "error", f"bloated answer ({len(back)} chars, {len(back.splitlines())} lines) — split into atomic cards [P2,P7,P14]")
    elif len(back) > MAX_BACK_CHARS or len(back.splitlines()) > MAX_BACK_LINES:
        add("L1", "warn", f"long answer ({len(back)} chars, {len(back.splitlines())} lines) — consider splitting [P2,P7,P14]")
    # L2 multi-fact question
    enum_items = re.findall(r"\d+[.)]\s+[A-Za-z]", q_text + "\n" + (back or ""))
    if len(enum_items) >= 3 or q_text.count("?") >= 2:
        add("L2", "error", "multi-fact question (enumeration or multiple '?') — one retrieval target per card [P2,P7]")
    # L3 vague cue
    # Language-deck fronts are often bare target-script utterances (stripped of
    # anchors for TTS), so don't flag them as vague cues.
    if q_match and len(q_text) < MIN_Q_CHARS and not card.deck.startswith("Languages::"):
        add("L3", "warn", f"vague/orphaned cue ({len(q_text)} chars) — constrain the answer space [P16]", q_text)
    # L4 missing anchor
    if not card.tags and not card.source and card.deck == "Default":
        add("L4", "warn", "missing context anchor (no tags, no source, deck=Default) [P3,P16]")
    # L5 trivial cloze
    for m in re.finditer(r"\{\{c\d+::(.*?)(?:::[^}]*)?\}\}", body, flags=re.DOTALL):
        target = m.group(1).strip()
        if len(target) < CLOZE_MIN_CHARS or target.lower() in STOPWORDS:
            add("L5", "error", f"trivial cloze deletion ({target!r}) — occlude a meaningful unit [P4,P11,P22]", target)
    # L6 duplicate front within the same file
    if q_text:
        key = _norm_front(q_text)
        if key in seen_fronts:
            add("L6", "warn", f"duplicate of card #{seen_fronts[key] + 1} — merge or contrast explicitly [P13,P16]", q_text)
        else:
            seen_fronts[key] = card.index
    # L7 polyglot modality
    if card.deck.startswith("Languages::") and not card.audio and not card.model:
        add("L7", "warn", "text-only card in a language deck — add <!-- audio: ... --> for spoken targets [P8,P24]")
    # L8 verbatim quote in the prompt
    if len(q_text) > MAX_QUOTE_CHARS:
        add("L8", "warn", f"prompt embeds a {len(q_text)}-char passage — test meaning, not verbatim recall [P4,P19,P20]", q_text[:100])
    return out


def lint_file(file_path: Path, scan=None) -> Tuple[List[LintIssue], int]:
    if scan is not None:                       # FUT-020: reuse the shared parse
        got = scan.parsed(file_path)
        if got is None:
            return [], 0
        meta, body = got
        blocks = scan.blocks(file_path)
    else:
        try:
            raw = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return [], 0
        meta, body = sync_md.parse_frontmatter(raw)
        blocks = sync_md.split_card_blocks(body)
    seen: Dict[str, int] = {}
    issues: List[LintIssue] = []
    for i, raw_block in enumerate(blocks):
        card = sync_md.parse_card_block(raw_block, i, meta)
        if card.status in ("deleted", "delete"):  # REV-003: both tombstone spellings
            continue
        issues.extend(lint_block(card, file_path, seen))
    return issues, len(blocks)


def lint_paths(paths: List[str], scan=None) -> LintReport:
    files = sync_md.collect_target_files(paths, scan=scan)
    report = LintReport(files_scanned=len(files), cards_scanned=0)
    for f in files:
        issues, n = lint_file(f, scan=scan)
        report.cards_scanned += n
        report.issues.extend(issues)
    return report


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-lint",
        description="Card quality linter (FUT-008) — enforces LEARNING-CONSTITUTION card laws on .cards.md files. Read-only.",
    )
    p.add_argument("paths", nargs="*", default=None, help="Files/dirs (default: Flashcards + Vaults)")
    p.add_argument("--file", action="append", default=[], help="Specific .cards.md file(s) to lint (repeatable)")
    p.add_argument("--json", action="store_true", help="emit JSON report")
    p.add_argument("--errors-only", action="store_true", help="show only error-severity issues")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    from spool.core.paths import default_paths
    args = build_parser().parse_args(argv)
    explicit = [*(args.file or []), *(args.paths or [])]
    paths = explicit or default_paths().scan_roots_str
    report = lint_paths(paths)
    if args.json:
        from spool.core import output
        output.print_json(report.to_dict())
    else:
        from spool.core import output
        print(f"== Spool Lint ==  files: {report.files_scanned}  cards: {report.cards_scanned}  "
              f"errors: {report.counts()['error']}  warns: {report.counts()['warn']}")
        issues = report.issues
        if args.errors_only:
            issues = [i for i in issues if i.severity == "error"]
        if issues:
            print(output.render_table(
                ["SEV", "RULE", "FILE", "#", "MESSAGE"],
                [[i.severity.upper(), i.rule, Path(i.file).name, str(i.index + 1), i.message]
                 for i in issues[:100]],
            ))
    return 1 if report.counts()["error"] > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
