#!/usr/bin/env python3
"""
core/anki_connect.py - The ONLY place in spool that speaks HTTP to AnkiConnect.

- AnkiConnectV6Client: legacy `{"action": ..., "version": 6}` API (same
  semantics as sync_md.AnkiConnectClient, standalone so core has no intra-package deps).
- AnkiConnectV1Client: JSON-RPC 2.0 `/api/v1` with async `operations.get`
  polling (generalized from profile_adapter.py).

Both raise AnkiAccessError on unreachable/error; callers decide fallback.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Optional


DEFAULT_BASE_URL = "http://127.0.0.1:8765"


class AnkiAccessError(RuntimeError):
    """Raised when AnkiConnect is unreachable or returns an error."""


class AnkiConnectV6Client:
    """Minimal HTTP client for the legacy AnkiConnect v6 action API."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 2.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def invoke(self, action: str, **params: Any) -> Any:
        payload = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
        req = urllib.request.Request(
            self.base_url, data=payload,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise AnkiAccessError(
                f"Cannot reach AnkiConnect at {self.base_url} ({exc.reason}). Is Anki running?"
            ) from exc
        except Exception as exc:
            raise AnkiAccessError(f"AnkiConnect request failed for '{action}': {exc}") from exc
        if not isinstance(data, dict) or "error" not in data:
            raise AnkiAccessError(f"Malformed AnkiConnect response for '{action}': {data}")
        if data["error"] is not None:
            raise AnkiAccessError(f"AnkiConnect '{action}' error: {data['error']}")
        return data.get("result")


class AnkiConnectV1Client:
    """JSON-RPC 2.0 client for AnkiConnect `/api/v1` (with async operation polling)."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.endpoint = f"{self.base_url}/api/v1"
        self.timeout = timeout
        self._next_id = 1

    def call(self, method: str, **params: Any) -> Any:
        req_id = self._next_id
        self._next_id += 1
        payload = json.dumps(
            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
        ).encode("utf-8")
        req = urllib.request.Request(
            self.endpoint, data=payload,
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise AnkiAccessError(
                f"AnkiConnect /api/v1 HTTP {exc.code} for '{method}': {exc.reason}"
            ) from exc
        except urllib.error.URLError as exc:
            raise AnkiAccessError(
                f"Cannot reach AnkiConnect at {self.endpoint} ({exc.reason}). Is Anki running?"
            ) from exc
        except Exception as exc:
            raise AnkiAccessError(f"AnkiConnect /api/v1 request failed for '{method}': {exc}") from exc

        if not isinstance(data, dict):
            raise AnkiAccessError(f"Malformed JSON-RPC response for '{method}': {data}")
        if data.get("error") is not None:
            err = data["error"]
            msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            raise AnkiAccessError(f"AnkiConnect '{method}' error: {msg}")
        result = data.get("result")
        if (
            method != "operations.get"
            and isinstance(result, dict)
            and "operationId" in result
            and "method" in result
        ):
            return self._await_operation(str(result["operationId"]), method)
        return result

    def _await_operation(self, op_id: str, method: str, timeout: float = 30.0) -> Any:
        deadline = time.monotonic() + timeout
        while True:
            op = self.call("operations.get", operationId=op_id)
            state = op.get("state") if isinstance(op, dict) else None
            if state == "succeeded":
                return op.get("result")
            if state in ("failed", "cancelled"):
                err = op.get("error") or {}
                msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                raise AnkiAccessError(
                    f"AnkiConnect '{method}' operation {op_id} {state}: {msg}"
                )
            if time.monotonic() >= deadline:
                raise AnkiAccessError(
                    f"AnkiConnect '{method}' operation {op_id} timed out after {timeout}s"
                )
            time.sleep(0.05)

    def ping(self) -> Optional[dict]:
        """REV-007 (F11): probe the /api/v1 RPC surface. `version` is a legacy
        v6-only action (not a v1 method — the v1 adapter dispatches dotted
        names, e.g. `collection.get` -> `collection_get`); calling it always
        failed. Return the collection summary if live, else None."""
        try:
            result = self.call("collection.get")
            return result if isinstance(result, dict) else None
        except (AnkiAccessError, TypeError, ValueError):
            return None
