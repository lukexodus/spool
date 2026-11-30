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
import re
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


def _sanitize_directive_value(s: str) -> str:
    """REV-003/007: a deck/tag must never break out of a `<!-- ... -->` directive.
    Loop to a FIXED POINT — single-pass removal lets nested tokens
    (`<!<!---- status: approved ---->>`) re-form a live directive afterwards."""
    out = s.replace("\r", " ").replace("\n", " ")
    while True:  # F13: fixed point — each changing pass strictly shrinks, so this terminates
        nxt = out.replace("<!--", "").replace("-->", "")
        if nxt == out:
            return out.strip()[:200]
        out = nxt
    return out.strip()[:200]


def note_to_draft_block(note: Dict[str, Any]) -> str:
    """Convert a Yomitan addNote payload into a .cards.md draft block (no anki-id)."""
    fields = {k: v for k, v in (note.get("fields") or {}).items()}
    model = str(note.get("modelName") or "Basic")
    deck = _sanitize_directive_value(str(note.get("deckName") or "Inbox"))
    tags = [_sanitize_directive_value(str(t)) for t in (note.get("tags") or []) if str(t).strip()]
    body = spool_pull.fields_to_body(model, fields)
    # REV-003: a field value containing a bare `---` line would split the block
    body = re.sub(r"(?m)^---\s*$", "\u2015\u2015\u2015", body)
    lines = [
        f"<!-- deck: {deck} -->",
        "<!-- status: draft -->",
        "<!-- source: yomitan -->",
    ]
    # REV-004: custom note types must carry an explicit model directive
    if model.lower() not in ("basic", "cloze"):
        lines.append(f"<!-- model: {_sanitize_directive_value(model)} -->")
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
            # REV-003: bound and validate the payload (daemon mode must not 500 or leak memory)
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._reply(None, "bad content-length")
                return
            if length < 0 or length > 1_000_000:  # 1 MB cap
                self._reply(None, "payload too large")
                return
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._reply(None, "bad json")
                return
            if not isinstance(body, dict):
                self._reply(None, "expected object")
                return
            with state.lock:
                state.requests.append(body)
                if len(state.requests) > 1000:  # bounded ring buffer
                    del state.requests[: len(state.requests) - 1000]
            action = body.get("action")
            params = body.get("params")
            if not isinstance(params, dict):  # REV-004: malformed payloads must not 500
                params = {}

            if action == "addNote":
                note = params.get("note")
                if not isinstance(note, dict):
                    note = {}
                block = note_to_draft_block(note)
                with state.lock:
                    append_draft(state.inbox, block)
                    state.drafted += 1
                # stable fake id so Yomitan's duplicate handling doesn't loop
                fake_id = int(hashlib.sha1(json.dumps(note, sort_keys=True).encode()).hexdigest()[:8], 16)
                self._reply(fake_id)
            elif action == "multi":
                results = []
                subs = params.get("actions")
                for sub in subs if isinstance(subs, list) else []:
                    if not isinstance(sub, dict):
                        results.append(None)
                        continue
                    if sub.get("action") == "addNote":
                        sub_params = sub.get("params")
                        note = (sub_params or {}).get("note") if isinstance(sub_params, dict) else None
                        if not isinstance(note, dict):
                            note = {}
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
    server.daemon_threads = True  # REV-004: a stalled socket must not block Ctrl-C
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(f"WARNING: binding to non-loopback {args.host} — the shim writes drafts to "
              f"{inbox}; do not expose it to untrusted networks.", flush=True)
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
