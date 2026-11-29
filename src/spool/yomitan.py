#!/usr/bin/env python3
"""
yomitan.py - `spool-yomitan` (FUT-013): local AnkiConnect shim for Yomitan/asbplayer.

Point Yomitan's "AnkiConnect URL" at `http://127.0.0.1:8766` (this shim) instead
of `:8765`. Instead of writing straight into Anki, `addNote` payloads are
converted into `status: draft` blocks in the Markdown inbox (via
pull.fields_to_body) — the human approval gate stays intact, and `anki-pull
--new` remains the path for cards actually created in Anki. All other
AnkiConnect actions get benign canned responses.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import hashlib
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool import pull as spool_pull
from spool import sync_md
from spool.core.paths import default_paths

DEFAULT_PORT = 8766

CANNED: Dict[str, Any] = {
    "version": 6,
    "deckNames": [],
    "modelNames": [],
    "findCards": [],
    "findNotes": [],
    "cardsInfo": [],
    "notesInfo": [],
    "canAddNote": True,
}


def note_to_draft_block(note: Dict[str, Any]) -> str:
    """Convert a Yomitan addNote payload into a .cards.md draft block (no anki-id)."""
    fields = {k: v for k, v in (note.get("fields") or {}).items()}
    model = str(note.get("modelName") or "Basic")
    deck = str(note.get("deckName") or "Inbox")
    tags = [str(t) for t in (note.get("tags") or [])]
    body = spool_pull.fields_to_body(model, fields)
    lines = [
        f"<!-- deck: {deck} -->",
        "<!-- status: draft -->",
        "<!-- source: yomitan -->",
    ]
    if tags:
        lines.append(f"<!-- tags: [{', '.join(tags)}] -->")
    return "\n".join(lines) + "\n\n" + body


def append_draft(inbox: Path, block: str) -> None:
    if inbox.exists():
        content = inbox.read_text(encoding="utf-8").rstrip("\n") + "\n\n---\n\n" + block + "\n"
    else:
        inbox.parent.mkdir(parents=True, exist_ok=True)
        content = "---\ndeck: Inbox\nstatus: draft\n---\n\n" + block + "\n"
    sync_md.atomic_write_text(inbox, content)


class ShimState:
    def __init__(self, inbox: Path) -> None:
        self.inbox = inbox
        self.drafted = 0
        self.lock = threading.Lock()
        self.requests: List[Dict[str, Any]] = []


def make_handler(state: ShimState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args) -> None:
            return

        def _reply(self, result: Any, error: Any = None) -> None:
            resp = json.dumps({"result": result, "error": error}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)

        def do_GET(self) -> None:
            self._reply("spool-yomitan shim OK")

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except json.JSONDecodeError:
                self._reply(None, "bad json")
                return
            state.requests.append(body)
            action = body.get("action")
            params = body.get("params") or {}

            if action == "addNote":
                note = params.get("note") or {}
                block = note_to_draft_block(note)
                with state.lock:
                    append_draft(state.inbox, block)
                    state.drafted += 1
                # stable fake id so Yomitan's duplicate handling doesn't loop
                fake_id = int(hashlib.sha1(json.dumps(note, sort_keys=True).encode()).hexdigest()[:8], 16)
                self._reply(fake_id)
            elif action == "multi":
                results = []
                for sub in params.get("actions") or []:
                    if sub.get("action") == "addNote":
                        note = (sub.get("params") or {}).get("note") or {}
                        with state.lock:
                            append_draft(state.inbox, note_to_draft_block(note))
                            state.drafted += 1
                        results.append(int(hashlib.sha1(json.dumps(note, sort_keys=True).encode()).hexdigest()[:8], 16))
                    else:
                        results.append(CANNED.get(sub.get("action"), None))
                self._reply(results)
            elif action in CANNED:
                self._reply(CANNED[action])
            else:
                self._reply(None)  # benign no-op for anything else

    return Handler


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-yomitan",
        description="FUT-013: local AnkiConnect shim on :8766 — Yomitan addNote payloads become .cards.md drafts, not direct Anki writes.",
    )
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--inbox", default=None, help="draft inbox path (default: Flashcards/anki-inbox.cards.md)")
    p.add_argument("--once", action="store_true", help="handle a single request then exit (testing)")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    inbox = Path(args.inbox).expanduser() if args.inbox else default_paths().inbox_md
    state = ShimState(inbox)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(state))
    print(f"spool-yomitan shim on http://{args.host}:{args.port} -> drafts to {inbox} "
          f"(point Yomitan's AnkiConnect URL here)", flush=True)
    try:
        if args.once:
            server.handle_request()
        else:
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    print(f"drafted {state.drafted} card(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
