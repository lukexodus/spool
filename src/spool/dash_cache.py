"""dash_cache.py — the section cache both dashboards share.

Extracted from `dashboard.py` (FUT-021) so the curses TUI can reuse it without importing
the HTTP server. The behaviour and tests are unchanged: TTL per section, stale-while-
revalidate, single-flight per key, a spawn guard, and a non-blocking `wait=False` payload
that reports not-yet-computed sections as `pending`.
"""

from __future__ import annotations

import sys as _sys
import threading
import time
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)


from typing import Any, Callable, Dict, Optional

from spool.dash_data import SECTIONS, Section, section_fallback

SOURCE_TTL = 60.0  # gateway.channel() is a probe: cache it
ERROR_TTL = 5.0    # REV-009 (F10): a degraded section is retried quickly, never pinned


class SectionStore:
    """Per-section payload cache: TTL freshness, stale-while-revalidate,
    single-flight background refresh, and per-section timings.

    Two assembly modes, both from the same cache:

    * `wait=True` (plain `GET /api/data`) — every section is returned; a stale or
      missing one is computed inline, so the payload is always complete. This is the
      contract the TUI, curl and the existing tests rely on.
    * `wait=False` (`GET /api/data?fast=1`) — never blocks: cached values are served at
      any age, missing cheap sections are computed inline, missing expensive ones are
      reported in `pending` and filled by daemon threads.

    Single-flight is keyed by (section, days): concurrent requests can never run the
    same expensive collection twice, and a background refresh never duplicates work.
    """

    def __init__(self, sections=SECTIONS, clock: Callable[[], float] = time.monotonic,
                 start_thread: Optional[Callable[[Callable[[], None]], None]] = None) -> None:
        self.sections = {s.name: s for s in sections}
        self._clock = clock
        self._start_thread = start_thread or self._thread_start
        self._lock = threading.Lock()
        self._values: Dict[str, Any] = {}
        self._ts: Dict[str, float] = {}
        self._days: Dict[str, int] = {}
        self._ttl: Dict[str, float] = {}   # REV-009 (F10): effective TTL (short for degraded)
        self._locks: Dict[tuple, threading.Lock] = {}
        self._scan: Any = None
        self._scan_paths: Optional[str] = None
        self._inflight: set = set()   # keys with a worker running or queued

    # -- internals -------------------------------------------------------
    @staticmethod
    def _thread_start(fn: Callable[[], None]) -> None:
        t = threading.Thread(target=fn, daemon=True)
        t.start()

    def _age(self, name: str) -> Optional[float]:
        ts = self._ts.get(name)
        return None if ts is None else self._clock() - ts

    def _fresh(self, sec: Section, days: int) -> bool:
        age = self._age(sec.name)
        # REV-009 (F10): a degraded payload carries a short TTL — a transient doctor/lint
        # error used to be cached for the section's full TTL (up to 900s).
        ttl = self._ttl.get(sec.name, sec.ttl)
        return age is not None and age < ttl and self._days.get(sec.name) == days

    def _vault(self, paths: Any) -> Any:
        """One VaultScan per store: every section reuses its file list and parses.

        The scan's list TTL (30s) is shorter than the longest section TTL, so a dashboard
        collection never walks the vault more than once per half minute, while an edited
        file is still re-read immediately (content cache is keyed by mtime+size).
        """
        from spool.core import vault
        key = "|".join(str(r) for r in getattr(paths, "scan_roots_str", []) or [])
        with self._lock:
            if self._scan is None or self._scan_paths != key:
                self._scan = vault.open_scan(getattr(paths, "scan_roots_str", []) or [], ttl=30.0)
                self._scan_paths = key
            return self._scan

    def _compute(self, sec: Section, gateway: Any, paths: Any, days: int, source: str) -> Any:
        try:
            return sec.compute(gateway, paths, days, source, scan=self._vault(paths))
        except Exception as exc:  # never raises: sections degrade independently
            return section_fallback(sec.name, exc, source)

    def _key_lock(self, key: tuple) -> threading.Lock:
        with self._lock:
            lock = self._locks.get(key)
            if lock is None:
                lock = self._locks[key] = threading.Lock()
            return lock

    def _refresh(self, sec: Section, gateway: Any, paths: Any, days: int,
                 source: Optional[str], force: bool = False) -> None:
        """Compute one section under its single-flight key lock.

        `force=False` (the complete path) re-checks freshness after acquiring the lock, so
        a concurrent request that just computed the value is not recomputed. A waiter
        blocks until the in-flight compute finishes — that is what keeps the complete
        payload complete even when a fast path started the same section first.
        """
        key = (sec.name, days)
        with self._key_lock(key):
            if not force and self._fresh(sec, days):
                with self._lock:
                    return self._values.get(sec.name)
            value = self._compute(sec, gateway, paths, days, source or "none")
            degraded = isinstance(value, dict) and bool(value.get("error"))
            with self._lock:
                self._values[sec.name] = value
                self._ts[sec.name] = self._clock()
                self._days[sec.name] = days
                self._ttl[sec.name] = min(sec.ttl, ERROR_TTL) if degraded else sec.ttl
            # REV-009 (F6): hand back OUR value. The store keeps one slot per section
            # name, so re-reading `_values` after the lock could return another
            # `days` window that refreshed concurrently.
            return value

    def _refresh_async(self, sec: Section, gateway: Any, paths: Any, days: int,
                       source: Optional[str]) -> None:
        """Queue a background refresh unless one is already running for this key.

        The `_inflight` set is the *spawn* guard (40 polls must not mean 40 threads); the
        per-key lock inside `_refresh` is the *work* guard. `force=False` means a worker
        that waited on the lock skips the compute when the value just became fresh.
        """
        key = (sec.name, days)
        with self._lock:
            if key in self._inflight:
                return
            self._inflight.add(key)

        def run() -> None:
            try:
                self._refresh(sec, gateway, paths, days, source)
            finally:
                with self._lock:
                    self._inflight.discard(key)

        try:
            self._start_thread(run)
        except Exception as exc:  # e.g. "can't start new thread" under memory pressure
            # REV-009 (F10): without this the key stayed in _inflight forever, so that
            # section could never be refreshed again.
            with self._lock:
                self._inflight.discard(key)
            print(f"[dashboard] background refresh skipped: {exc}", file=_sys.stderr)

    def _probe_async(self, gateway_factory: Callable[[], Any]) -> None:
        """Single-flight background refresh of the cached source probe (REV-009 S3)."""
        key = ("source", 0)
        with self._lock:
            if key in self._inflight:
                return
            self._inflight.add(key)

        def run() -> None:
            try:
                self.source(gateway_factory, wait=True)
            finally:
                with self._lock:
                    self._inflight.discard(key)

        try:
            self._start_thread(run)
        except Exception as exc:
            with self._lock:
                self._inflight.discard(key)
            print(f"[dashboard] source probe skipped: {exc}", file=_sys.stderr)

    def source(self, gateway_factory: Callable[[], Any], wait: bool = True) -> Optional[str]:
        """Cached gateway.channel() probe.

        The probe talks to AnkiConnect (~50-330ms observed), so a stale-but-known value is
        served as-is on the fast path and refreshed in the background; only a completely
        unknown source blocks.
        """
        age = self._age("source")
        if age is not None and (age < SOURCE_TTL or not wait):
            if age >= SOURCE_TTL:
                self._probe_async(gateway_factory)
            return self._values["source"]
        if not wait:
            # unknown source on the fast path: answer now, probe in the background
            self._probe_async(gateway_factory)
            return None
        try:
            value = gateway_factory().channel
        except Exception:
            value = "none"
        with self._lock:
            self._values["source"] = value
            self._ts["source"] = self._clock()
        return value

    # -- assembly --------------------------------------------------------
    def payload(self, gateway_factory: Callable[[], Any], paths: Any, days: int,
                wait: bool = True) -> Any:
        t0 = time.perf_counter()
        out: Dict[str, Any] = {}
        timings: Dict[str, float] = {}
        pending = []
        computed: list = []
        source = self.source(gateway_factory, wait=wait)
        if source:
            out["source"] = source
        gateway = None

        def gw() -> Any:
            nonlocal gateway
            if gateway is None:
                gateway = gateway_factory()
            return gateway

        for sec in self.sections.values():
            hit = self._values.get(sec.name) if self._days.get(sec.name) == days else None
            fresh = self._fresh(sec, days)
            if fresh or (hit is not None and not wait):
                out[sec.name] = hit
                timings[sec.name] = 0.0
                if not fresh:
                    self._refresh_async(sec, gw(), paths, days, source)  # SWR
                continue
            if not wait and not sec.cheap:
                pending.append(sec.name)          # never block the fast path
                self._refresh_async(sec, gw(), paths, days, source)
                continue
            sec_t0 = time.perf_counter()
            value = self._refresh(sec, gw(), paths, days, source)
            timings[sec.name] = round((time.perf_counter() - sec_t0) * 1000, 1)
            computed.append(sec.name)
            out[sec.name] = value   # REV-009 (F6): never re-read the shared slot

        out["pending"] = pending
        # REV-009 (F5): stamp the moment the DATA was computed, not the moment this
        # request arrived. A per-second timestamp made every poll a new ETag (no 304)
        # and defeated the client's no-op render skip.
        with self._lock:
            stamps = [ts for ts in self._ts.values() if ts is not None]
        out["generated_at"] = int(max(stamps)) if stamps else int(time.time())
        timings["total"] = round((time.perf_counter() - t0) * 1000, 1)
        out["_timings"] = timings    # both stripped before serialisation
        out["_computed"] = computed
        return out

    def warm(self, gateway_factory: Callable[[], Any], paths: Any, days: int) -> None:
        """Fire one background refresh per stale/missing section, in parallel.

        Sequential warming let the slowest section (doctor, measured >100s under
        AnkiConnect contention) delay lint and drafts behind it; one thread per section
        means every section lands as soon as its own source answers.
        """
        gateway = gateway_factory()
        source = self.source(gateway_factory)
        for sec in self.sections.values():
            if not self._fresh(sec, days):
                self._refresh_async(sec, gateway, paths, days, source)

    def ages(self) -> Dict[str, Any]:
        with self._lock:
            return {name: (None if ts is None else round(self._clock() - ts, 1))
                    for name, ts in self._ts.items()}
