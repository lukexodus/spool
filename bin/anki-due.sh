#!/usr/bin/env bash
# ==============================================================================
# anki-due.sh - Check due cards count (AnkiConnect first, read-only SQLite fallback)
# Supports `--json` for Omarchy Shell BarWidget.
# ==============================================================================
JSON_MODE=0
if [ "${1:-}" = "--json" ]; then
  JSON_MODE=1
fi

python3 - "$JSON_MODE" <<'PY'
import json
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

json_mode = sys.argv[1] == "1"
due = 0
running = False
source = "none"

try:
    req = urllib.request.Request(
        "http://localhost:8765",
        data=json.dumps({"action": "findCards", "version": 6, "params": {"query": "is:due"}}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=0.8) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        if data.get("error") is None and isinstance(data.get("result"), list):
            due = len(data["result"])
            running = True
            source = "ankiconnect"
except Exception:
    pass

if source == "none":
    db = Path.home() / ".local" / "share" / "Anki2" / "lukexodus" / "collection.anki2"
    if db.is_file():
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
            crt_row = con.execute("SELECT crt FROM col LIMIT 1").fetchone()
            crt = int(crt_row[0]) if crt_row else int(time.time())
            days = max(0, int((time.time() - crt) // 86400))
            row = con.execute(
                "SELECT COUNT(*) FROM cards WHERE queue = 1 OR (queue IN (2, 3) AND due <= ?)",
                (days,),
            ).fetchone()
            due = int(row[0]) if row else 0
            source = "sqlite"
            con.close()
        except Exception:
            pass

if json_mode:
    print(json.dumps({"due": due, "running": running, "source": source}))
else:
    state = "live" if running else "offline db"
    print(f"🧠 Anki Cards Due Today: {due} ({state})")
PY
