#!/usr/bin/env python3
"""
core/paths.py - Single source of truth for every filesystem location spool uses.

All Phase 4+ modules import `default_paths()` instead of hardcoding
`Path.home() / ...`. Existing env overrides (ANKI_COLLECTION_DB, ANKI_INBOX_MD)
are preserved so current desktop integrations keep working unchanged.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


@dataclass
class Paths:
    """Central registry of spool filesystem locations."""

    anki_profile_dir: Path
    collection_db: Path
    addons_dir: Path
    knowledge_root: Path
    flashcards_root: Path
    vaults_root: Path
    inbox_md: Path
    scan_roots: List[Path]
    repo_root: Path
    config_dir: Path
    hypr_binds: Path
    omarchy_widget: Path
    gemini_mcp_config: Path
    claude_config: Path

    @property
    def scan_roots_str(self) -> List[str]:
        return [str(p) for p in self.scan_roots]


def default_paths() -> Paths:
    home = Path.home()
    anki_profile = os.environ.get("ANKI_PROFILE", "lukexodus")
    anki_profile_dir = (
        Path(os.environ.get("ANKI_PROFILE_DIR", str(home / ".local" / "share" / "Anki2" / anki_profile)))
    ).expanduser()
    collection_db = (
        Path(os.environ.get("ANKI_COLLECTION_DB", str(anki_profile_dir / "collection.anki2")))
    ).expanduser()
    addons_dir = (
        Path(os.environ.get("ANKI_ADDONS_DIR", str(home / ".local" / "share" / "Anki2" / "addons21")))
    ).expanduser()

    knowledge_root = (
        Path(os.environ.get("SPOOL_KNOWLEDGE_ROOT", str(home / "Documents" / "Knowledge")))
    ).expanduser()
    flashcards_root = knowledge_root / "Flashcards"
    vaults_root = knowledge_root / "Vaults"
    inbox_md = (
        Path(os.environ.get("ANKI_INBOX_MD", str(flashcards_root / "anki-inbox.cards.md")))
    ).expanduser()

    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    config_dir = Path(os.environ.get("SPOOL_CONFIG_DIR", str(repo_root / "config"))).expanduser()

    return Paths(
        anki_profile_dir=anki_profile_dir,
        collection_db=collection_db,
        addons_dir=addons_dir,
        knowledge_root=knowledge_root,
        flashcards_root=flashcards_root,
        vaults_root=vaults_root,
        inbox_md=inbox_md,
        scan_roots=[flashcards_root, vaults_root],
        repo_root=repo_root,
        config_dir=config_dir,
        hypr_binds=Path(os.environ.get("SPOOL_HYPR_BINDS", str(repo_root / "hypr" / "anki-binds.lua"))).expanduser(),
        omarchy_widget=Path(
            os.environ.get("SPOOL_OMARCHY_WIDGET", str(home / ".config" / "omarchy" / "plugins" / "local.anki"))
        ).expanduser(),
        gemini_mcp_config=Path(
            os.environ.get("SPOOL_GEMINI_MCP_CONFIG", str(home / ".gemini" / "config" / "mcp_config.json"))
        ).expanduser(),
        claude_config=Path(os.environ.get("SPOOL_CLAUDE_CONFIG", str(home / ".claude.json"))).expanduser(),
    )
