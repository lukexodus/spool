"""vault.py — one scan of the `.cards.md` vault, shared by every consumer.

Before this module, four code paths walked and parsed the same files independently:
`doctor.DraftsCheck`, `doctor.UnsyncedCheck`, `doctor.CardQualityCheck` (via
`lint.lint_paths`) and `dash_data.collect_drafts`. Measured on a real vault:
`glob` 30 s of CPU, `sync_md.parse_card_block` 34 s across 10,746 calls, four
`collect_target_files` scans inside a single dashboard collection.

`VaultScan` caches, per scan roots:

* the sorted `*.cards.md` file list (`ttl`, default 30 s — new files appear within it)
* each file's text, keyed by `(path, st_mtime_ns, st_size)` so an edit is picked up
  immediately, no matter what the list TTL says
* each file's `(meta, body)` and parsed card blocks

It is explicit: callers receive a scan and pass it down. There is no global cache, so a
CLI (`spool-lint`, `spool-doctor`) that constructs its own scan with `ttl=0` always sees
the current vault, while one dashboard collection reuses a single scan across sections.
"""

from __future__ import annotations

import sys as _sys
import threading
import time
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from spool import sync_md


class VaultScan:
    """Cached view of the `.cards.md` files under a set of roots."""

    def __init__(self, roots: Sequence[str], ttl: float = 30.0) -> None:
        self.roots = [str(r) for r in roots]
        self.ttl = ttl
        self._lock = threading.RLock()
        self._files: Optional[List[Path]] = None
        self._files_at = 0.0
        self._text: Dict[Tuple[str, int, int], str] = {}
        self._parsed: Dict[Tuple[str, int, int], Tuple[Dict[str, Any], str]] = {}
        self._blocks: Dict[Tuple[str, int, int], List[str]] = {}
        self._cards: Dict[Tuple[str, int, int], List[Any]] = {}
        self.stats = {"globs": 0, "reads": 0, "parses": 0, "hits": 0}

    # -- files -----------------------------------------------------------
    def files(self, force: bool = False) -> List[Path]:
        with self._lock:
            fresh = self._files is not None and (time.monotonic() - self._files_at) < self.ttl
            if fresh and not force:
                self.stats["hits"] += 1
                return list(self._files or [])
            targets: List[Path] = []
            for p_str in self.roots:
                p = Path(p_str).expanduser().resolve()
                if p.is_file():
                    targets.append(p)
                elif p.is_dir():
                    targets.extend(sorted(p.rglob("*.cards.md")))
            self.stats["globs"] += 1
            self._files, self._files_at = targets, time.monotonic()
            return list(targets)

    # -- per-file content ------------------------------------------------
    def _key(self, path: Path) -> Optional[Tuple[str, int, int]]:
        try:
            st = path.stat()
        except OSError:
            return None
        return (str(path), st.st_mtime_ns, st.st_size)

    def text(self, path: Path) -> Optional[str]:
        key = self._key(path)
        if key is None:
            return None
        with self._lock:
            cached = self._text.get(key)
            if cached is not None:
                self.stats["hits"] += 1
                return cached
        try:
            raw = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        with self._lock:
            self._text[key] = raw
            self.stats["reads"] += 1
            # drop stale entries for this path (old mtime/size)
            for k in [k for k in self._text if k[0] == key[0] and k != key]:
                del self._text[k]
        return raw

    def parsed(self, path: Path) -> Optional[Tuple[Dict[str, Any], str]]:
        key = self._key(path)
        if key is None:
            return None
        with self._lock:
            cached = self._parsed.get(key)
            if cached is not None:
                self.stats["hits"] += 1
                return cached
        raw = self.text(path)
        if raw is None:
            return None
        meta, body = sync_md.parse_frontmatter(raw)
        with self._lock:
            self._parsed[key] = (meta, body)
        return meta, body

    def blocks(self, path: Path) -> List[str]:
        key = self._key(path)
        if key is None:
            return []
        with self._lock:
            cached = self._blocks.get(key)
            if cached is not None:
                self.stats["hits"] += 1
                return cached
        got = self.parsed(path)
        if got is None:
            return []
        blocks = sync_md.split_card_blocks(got[1])
        with self._lock:
            self._blocks[key] = blocks
        return blocks

    def cards(self, path: Path) -> List[Any]:
        key = self._key(path)
        if key is None:
            return []
        with self._lock:
            cached = self._cards.get(key)
            if cached is not None:
                self.stats["hits"] += 1
                return cached
        got = self.parsed(path)
        if got is None:
            return []
        meta, _ = got
        blocks = self.blocks(path)
        cards = []
        for i, raw in enumerate(blocks):
            cards.append(sync_md.parse_card_block(raw, i, meta))
            self.stats["parses"] += 1
        with self._lock:
            self._cards[key] = cards
        return cards

    # -- misc ------------------------------------------------------------
    def mtime(self, path: Path) -> Optional[float]:
        try:
            return path.stat().st_mtime
        except OSError:
            return None

    def invalidate(self) -> None:
        with self._lock:
            self._files = None
            self._text.clear()
            self._parsed.clear()
            self._blocks.clear()
            self._cards.clear()


def open_scan(roots: Sequence[str], ttl: float = 30.0) -> VaultScan:
    """Create a scan. CLI callers pass `ttl=0` to always re-glob."""
    return VaultScan(roots, ttl=ttl)
