---
name: anti-regression-audit
description: >-
  Mechanical pre-commit verification protocol for Spool ensuring stdlib-only
  discipline, constitution §1/Law 5 gates, SVG/palette hygiene, and test honesty.
---

# Anti-Regression Audit (`spool`)

Run every step before committing or writing an APC report:

1. **Hygiene Auditor:** `python3 scripts/audit_hygiene.py`
2. **Parallel Test Suite:** `bash scripts/run-tests.sh`
3. **Canonical Discovery Suite:** `python3 -m unittest discover -s tests -v`
4. **Packaging & Diff Review:** Confirm `git status --short` has no DBs/secrets/`bundles/`, exact-file `git add`, update `docs/tasks/status.md` & `docs/decisions/decision-log.md`, generate `patch/`, write report, and run `./scripts/validate-report.py <report>`.
