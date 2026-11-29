#!/usr/bin/env python3
"""
core/checks.py - Health-check framework used by `spool-doctor` (FUT-009).

A check is a small object with an id, a title, and `run(ctx) -> CheckResult`.
Adding a future health check = one class + one line in the registry. The runner
aggregates results into a HealthReport; exit code: 0 = no FAIL, 1 = FAIL, 2 = nothing ran.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, Sequence

from .anki_gateway import AnkiGateway
from .models import CheckResult, HealthReport, Severity
from .paths import Paths


@dataclass
class CheckContext:
    """Everything a check may need, injected by the runner (testable)."""

    paths: Paths
    gateway: AnkiGateway
    extra: Dict[str, Any] = field(default_factory=dict)


class Check(Protocol):
    id: str
    title: str
    default_severity: Severity

    def run(self, ctx: CheckContext) -> CheckResult: ...


def _result(check: "Check", status: Severity, detail: str = "", data: Optional[Dict[str, Any]] = None) -> CheckResult:
    return CheckResult(
        check_id=check.id, title=check.title, status=status,
        detail=detail, data=data or {},
    )


def run_checks(
    registry: Sequence[Check],
    ctx: CheckContext,
    only: Optional[Sequence[str]] = None,
) -> HealthReport:
    results: List[CheckResult] = []
    for check in registry:
        if only and check.id not in only:
            continue
        try:
            res = check.run(ctx)
            if res.check_id != check.id:
                res.check_id = check.id
            results.append(res)
        except Exception as exc:  # a broken check must never crash the report
            results.append(_result(check, Severity.FAIL, f"check raised: {exc}"))
    return HealthReport(
        source=ctx.gateway.channel,
        generated_at=int(time.time()),
        results=results,
    )


def health_exit_code(report: HealthReport) -> int:
    if not report.results:
        return 2
    return 1 if report.has_fail else 0
