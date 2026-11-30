#!/usr/bin/env python3
"""
loom_hook.py - `spool-loom-hook` (FUT-001): trigger card drafting from loom output.

Two modes:
  spool-loom-hook <topic-dir>            one-shot: if <topic-dir>/syllabus.md exists,
                                         run the loom-batch pipeline (same as anki-loom-batch)
  spool-loom-hook --watch <dir> [...]    poll every --interval seconds for a new
                                         <name>/syllabus.md under <dir> and hook it

Designed to be called from loom's export step or a systemd/inotify watcher —
spool stays decoupled from the loom repo; communication is via the filesystem.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool import loom_batch
from spool.core.paths import default_paths


def hook_dir(topic_dir: Path, backend: str = "auto", dry_run: bool = False) -> Dict[str, Any]:
    """Run the loom-batch pipeline on a topic dir. Returns a result dict."""
    topic_dir = Path(topic_dir).expanduser().resolve()
    if not topic_dir.is_dir():
        return {"ok": False, "error": f"not a directory: {topic_dir}"}
    syllabus = topic_dir / "syllabus.md"
    if not syllabus.is_file():
        return {"ok": False, "error": f"no syllabus.md in {topic_dir} — not a loom weave topic?"}
    if dry_run:
        return {"ok": True, "dry_run": True, "topic": topic_dir.name}
    out = topic_dir / f"{topic_dir.name}.cards.md"
    if out.is_file():
        return {"ok": True, "skipped": True, "reason": "cards.md already exists", "topic": topic_dir.name}
    try:
        rc = loom_batch.main([str(topic_dir), "--backend", backend])
    except Exception as exc:  # REV-003: one bad topic must not kill --watch
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}", "topic": topic_dir.name}
    return {"ok": rc == 0, "rc": rc, "topic": topic_dir.name, "cards_md": str(out) if out.is_file() else None}


def watch(root: Path, interval: float, backend: str, seen: Optional[set] = None) -> None:
    """Poll `root` for new */syllabus.md topic dirs and hook each once."""
    root = Path(root).expanduser().resolve()
    seen = seen if seen is not None else set()
    fails: dict[str, int] = {}  # F12: per-topic failure count for the retry cap
    print(f"watching {root} every {interval}s for new loom topics (Ctrl-C to stop)", flush=True)
    try:
        while True:
            if root.is_dir():
                for sub in sorted(root.iterdir()):
                    if sub.is_dir() and (sub / "syllabus.md").is_file() and str(sub) not in seen:
                        # REV-003/004: wait for the weave to settle before hooking —
                        # quiet = newest mtime across ALL *.md in the topic is 2s old
                        # (syllabus.md alone can appear while chapters/*.md still stream)
                        try:
                            newest = max((f.stat().st_mtime for f in sub.rglob("*.md")),
                                         default=0.0)
                        except OSError:
                            continue
                        if time.time() - newest < 2.0:
                            continue
                        print(f"[hook] new topic: {sub.name}", flush=True)
                        res = hook_dir(sub, backend=backend)
                        print(f"[hook] {sub.name}: {'OK' if res.get('ok') else res.get('error')}", flush=True)
                        # F12 (round-8): mark seen only on success — a transient
                        # shuttle timeout used to permanently suppress the topic.
                        # Cap failures at 3 so a permanently-broken topic cannot
                        # retry-storm every poll.
                        if res.get("ok"):
                            seen.add(str(sub))
                        else:
                            fails[str(sub)] = fails.get(str(sub), 0) + 1
                            if fails[str(sub)] >= 3:
                                seen.add(str(sub))
                                print(f"[hook] {sub.name}: giving up after 3 failures", flush=True)
            time.sleep(interval)
    except KeyboardInterrupt:
        print("watch stopped")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-loom-hook",
        description="FUT-001: hook loom weave topics -> .cards.md drafting (one-shot or --watch).",
    )
    p.add_argument("paths", nargs="*", help="topic dir(s) to hook now")
    p.add_argument("--watch", metavar="ROOT", default=None, help="watch ROOT for new <topic>/syllabus.md dirs")
    p.add_argument("--interval", type=float, default=30.0, help="watch poll interval seconds")
    p.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "shuttle", "cl-shuttle", "cg-shuttle", "ds-shuttle", "ollama", "claude", "none"],
        help="LLM backend (default auto -> Loom Shuttle)",
    )  # F12: same choices as loom_batch — an invalid value must fail here, not kill --watch
    p.add_argument("--dry-run", action="store_true", help="validate dirs without drafting")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    rc = 0
    for p in args.paths:
        res = hook_dir(Path(p), backend=args.backend, dry_run=args.dry_run)
        print(f"[hook] {p}: {res}")
        if not res.get("ok"):
            rc = 1
    if args.watch:
        watch(Path(args.watch), args.interval, args.backend)
    return rc


if __name__ == "__main__":
    sys.exit(main())
