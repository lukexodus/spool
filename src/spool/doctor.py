#!/usr/bin/env python3
"""
doctor.py - `spool-doctor` (FUT-009): one-shot health check for the whole spool
stack. Built on the `spool.core` check framework (core/checks.py) — each check
is a small class; adding a new one is one class + one registry line.

Checks: AnkiConnect liveness, collection DB, FSRS scheduler, addons, deck-tier
preset drift, study-profile validity, pending drafts, unsynced approved cards,
MCP registration, desktop bindings. Read-only. Exit: 0 ok, 1 any FAIL, 2 nothing ran.
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from spool.core import output, tiers
from spool.core.anki_connect import AnkiAccessError
from spool.core.anki_gateway import AnkiGateway
from spool.core.checks import CheckContext, _result, health_exit_code, run_checks
from spool.core.models import CheckResult, HealthReport, Severity
from spool.core.paths import Paths, default_paths

#: addon ids that must be installed under addons21 (ADDON-001)
REQUIRED_ADDONS: Dict[str, str] = {
    "2055492159": "AnkiConnect",
    "759844606": "FSRS4Anki Helper",
    "111623432": "HyperTTS",
}

STALE_DRAFT_DAYS = 7


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

class AnkiConnectCheck:
    id = "ankiconnect"
    title = "AnkiConnect reachable (live channel)"
    default_severity = Severity.INFO

    def run(self, ctx: CheckContext) -> CheckResult:
        version = ctx.gateway.version()
        if version is not None:
            return _result(self, Severity.PASS, f"AnkiConnect v{version} at {ctx.gateway.base_url}",
                           {"version": version, "url": ctx.gateway.base_url})
        return _result(self, Severity.SKIP,
                       f"Anki closed — read-only SQLite fallback active ({ctx.gateway.db_path})")


class CollectionDbCheck:
    id = "collection-db"
    title = "Anki collection DB present & readable"
    default_severity = Severity.FAIL

    def run(self, ctx: CheckContext) -> CheckResult:
        db = ctx.gateway.db_path
        if not db.is_file():
            return _result(self, self.default_severity, f"missing: {db}")
        try:
            info = ctx.gateway.col_info()
        except Exception as exc:
            return _result(self, self.default_severity, f"unreadable: {exc}")
        mtime = int(db.stat().st_mtime)
        return _result(self, Severity.PASS,
                       f"{db} — crt {time.strftime('%Y-%m-%d', time.localtime(info.crt))}, "
                       f"{info.days_since_crt}d old, modified {time.strftime('%Y-%m-%d', time.localtime(mtime))}",
                       {"path": str(db), "crt": info.crt, "days_since_crt": info.days_since_crt})


class SchedulerFsrsCheck:
    id = "scheduler-fsrs"
    title = "Scheduler is native FSRS"
    default_severity = Severity.FAIL

    def run(self, ctx: CheckContext) -> CheckResult:
        sched = ctx.gateway.scheduler()
        if sched == "fsrs":
            return _result(self, Severity.PASS, "config.fsrs = true")
        if sched == "sm2":
            return _result(self, self.default_severity,
                           "scheduler is SM-2 — enable FSRS in Anki (Deck Options / global)")
        return _result(self, Severity.SKIP, "cannot determine scheduler (config table unreadable)")


class AddonsCheck:
    id = "addons"
    title = "Required Anki addons installed"
    default_severity = Severity.WARN

    def run(self, ctx: CheckContext) -> CheckResult:
        missing: List[str] = []
        broken: List[str] = []
        for addon_id, name in REQUIRED_ADDONS.items():
            d = ctx.paths.addons_dir / addon_id
            if not d.is_dir():
                missing.append(f"{name} ({addon_id})")
            elif not (d / "meta.json").is_file():
                broken.append(f"{name} ({addon_id}) missing meta.json")
        if missing or broken:
            detail = "; ".join(missing + broken)
            return _result(self, self.default_severity, detail,
                           {"missing": missing, "broken": broken})
        return _result(self, Severity.PASS,
                       f"{len(REQUIRED_ADDONS)}/{len(REQUIRED_ADDONS)} present in {ctx.paths.addons_dir}",
                       {"addons_dir": str(ctx.paths.addons_dir)})


class DeckTierCheck:
    """Each tiered deck's preset desiredRetention should match its tier target."""

    id = "deck-tiers"
    title = "Deck presets match FSRS tier targets"
    default_severity = Severity.WARN

    def _snapshot(self, ctx: CheckContext):
        from spool import profile_adapter  # lazy: pulls protobuf only when needed
        return profile_adapter.load_snapshot_auto(
            base_url=ctx.gateway.base_url, db_path=ctx.gateway.db_path
        )

    def run(self, ctx: CheckContext) -> CheckResult:
        try:
            snap = self._snapshot(ctx)
        except Exception as exc:
            return _result(self, Severity.SKIP, f"cannot read presets offline/online: {exc}")

        presets_by_id = {p.id: p for p in snap.presets}
        drifted: List[Dict[str, Any]] = []
        checked = 0
        unmatched = 0
        for deck in snap.decks:
            if deck.kind != "normal" or deck.preset_id is None:
                continue
            tier = tiers.tier_for_deck(deck.name)
            if tier is None:
                unmatched += 1
                continue
            preset = presets_by_id.get(deck.preset_id)
            if preset is None:
                continue
            checked += 1
            dr = preset.settings.get("desiredRetention")
            if dr is None:
                drifted.append({"deck": deck.name, "tier": tier, "actual": None})
                continue
            target = tiers.tier_targets()[tier]
            if not tiers.within_tolerance(float(dr), target):  # REV-004: epsilon-aware
                drifted.append({"deck": deck.name, "tier": tier,
                                "actual": float(dr), "target": target})
        if drifted:
            return _result(self, self.default_severity,
                           f"{len(drifted)}/{checked} tiered decks off-target "
                           f"(e.g. {drifted[0]['deck']}: {drifted[0]['actual']} vs {drifted[0].get('target')})",
                           {"checked": checked, "drifted": drifted[:20], "unmatched": unmatched})
        return _result(self, Severity.PASS,
                       f"{checked} tiered decks on target ({unmatched} unmatched decks)",
                       {"checked": checked, "unmatched": unmatched})


class ProfilesCheck:
    """Declarative study profiles compile without errors (PROF-001)."""

    id = "profiles"
    title = "Study profiles compile cleanly"
    default_severity = Severity.WARN

    def run(self, ctx: CheckContext) -> CheckResult:
        from spool import profile_adapter, profile_compiler
        catalog_path = ctx.paths.config_dir / "study-profiles.json"
        assignments_path = ctx.paths.config_dir / "deck-assignments.json"
        missing = [str(p) for p in (catalog_path, assignments_path) if not p.is_file()]
        if missing:
            return _result(self, self.default_severity, f"missing: {', '.join(missing)}")
        try:
            catalog = profile_compiler.load_catalog(catalog_path)
            assignments = profile_compiler.load_assignments(assignments_path)
            snap = profile_adapter.load_snapshot_auto(
                base_url=ctx.gateway.base_url, db_path=ctx.gateway.db_path
            )
            plan = profile_compiler.compile_plan(snap, catalog, assignments)
        except Exception as exc:
            return _result(self, Severity.SKIP, f"cannot compile plan: {exc}")
        errors = plan.errors  # properties on CompilationPlan
        warnings = plan.warnings
        if errors:
            return _result(self, self.default_severity,
                           f"{len(errors)} compile error(s): {errors[0].message}",
                           {"errors": [e.message for e in errors][:20],
                            "warnings": [w.message for w in warnings][:20]})
        if warnings:
            return _result(self, self.default_severity,
                           f"compiles with {len(warnings)} warning(s): {warnings[0].message}",
                           {"warnings": [w.message for w in warnings][:20]})
        return _result(self, Severity.PASS, "catalog + assignments compile without errors")


class DraftsCheck:
    """Pending `status: draft` blocks across scan roots (triage backlog)."""

    id = "drafts"
    title = "Pending draft cards"
    default_severity = Severity.INFO

    def _scan(self, ctx: CheckContext):
        from spool import sync_md  # existing parser — exact same semantics as triage
        roots = ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str
        scan = ctx.extra.get("vault")            # FUT-020: one walk for every doctor check
        files: List[Path] = sync_md.collect_target_files(list(roots), scan=scan)
        draft_blocks = 0
        draft_files = 0
        oldest_age_days: Optional[float] = None
        now = time.time()
        for f in files:
            if scan is not None:
                got = scan.parsed(f)
                if got is None:
                    continue
                meta = got[0]
                blocks = scan.blocks(f)
                cards = scan.cards(f)
                file_drafts = sum(1 for c in cards if c.status == "draft")
            else:
                try:
                    raw = f.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                meta, body = sync_md.parse_frontmatter(raw)
                blocks = sync_md.split_card_blocks(body)
                file_drafts = 0
                for i, raw_block in enumerate(blocks):
                    card = sync_md.parse_card_block(raw_block, i, meta)
                    if card.status == "draft":
                        file_drafts += 1
            if meta.get("status") == "draft" and not blocks:
                file_drafts += 1
            if file_drafts:
                draft_files += 1
                draft_blocks += file_drafts
                mtime = scan.mtime(f) if scan is not None else f.stat().st_mtime
                age_days = (now - (mtime or now)) / 86400
                if oldest_age_days is None or age_days > oldest_age_days:
                    oldest_age_days = age_days
        return len(files), draft_files, draft_blocks, oldest_age_days

    def run(self, ctx: CheckContext) -> CheckResult:
        total_files, draft_files, draft_blocks, oldest = self._scan(ctx)
        detail = f"{draft_blocks} draft card(s) in {draft_files}/{total_files} .cards.md files"
        if oldest is not None:
            detail += f"; oldest draft file {oldest:.0f}d old"
        data = {"files": total_files, "draft_files": draft_files,
                "draft_blocks": draft_blocks, "oldest_draft_age_days": oldest}
        if draft_blocks and oldest is not None and oldest > STALE_DRAFT_DAYS:
            return _result(self, Severity.WARN, detail + " — stale drafts, run anki-triage", data)
        return _result(self, Severity.INFO if draft_blocks else Severity.PASS,
                       detail or "no drafts pending", data)


class UnsyncedCheck:
    """Approved cards lacking an <!-- anki-id --> directive (never synced)."""

    id = "unsynced-approved"
    title = "Approved cards synced to Anki"
    default_severity = Severity.WARN

    def run(self, ctx: CheckContext) -> CheckResult:
        from spool import sync_md
        roots = ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str
        scan = ctx.extra.get("vault")            # FUT-020: shared walk + shared parse
        unsynced = 0
        approved = 0
        for f in sync_md.collect_target_files(list(roots), scan=scan):
            if scan is not None:
                cards = scan.cards(f)
            else:
                try:
                    text = f.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                meta, body = sync_md.parse_frontmatter(text)
                cards = [sync_md.parse_card_block(raw, i, meta)
                         for i, raw in enumerate(sync_md.split_card_blocks(body))]
            for card in cards:
                if card.status == "approved":
                    approved += 1
                    if card.anki_id is None:
                        unsynced += 1
        if unsynced:
            return _result(self, self.default_severity,
                           f"{unsynced}/{approved} approved cards have no anki-id — run anki-sync-md",
                           {"approved": approved, "unsynced": unsynced})
        return _result(self, Severity.PASS, f"all {approved} approved cards synced")


class McpRegisteredCheck:
    id = "mcp-registered"
    title = "anki-memory MCP server registered"
    default_severity = Severity.INFO

    def run(self, ctx: CheckContext) -> CheckResult:
        found: List[str] = []
        for label, path in (("gemini", ctx.paths.gemini_mcp_config), ("claude", ctx.paths.claude_config)):
            try:
                if path.is_file() and "anki-memory" in path.read_text(encoding="utf-8"):
                    found.append(label)
            except (OSError, UnicodeDecodeError):
                pass
        if found:
            return _result(self, Severity.PASS, f"registered in: {', '.join(found)}", {"found": found})
        return _result(self, self.default_severity, "anki-memory not found in MCP configs")


class DesktopBindsCheck:
    id = "desktop-binds"
    title = "Desktop integrations present"
    default_severity = Severity.INFO

    def run(self, ctx: CheckContext) -> CheckResult:
        items = {"hypr_binds": ctx.paths.hypr_binds, "omarchy_widget": ctx.paths.omarchy_widget}
        missing = [k for k, p in items.items() if not p.exists()]
        if missing:
            return _result(self, self.default_severity, f"missing: {', '.join(missing)}")
        return _result(self, Severity.PASS, "hypr binds + omarchy widget present")


class CardQualityCheck:
    """FUT-008: run the card quality linter over scan roots."""

    id = "card-quality"
    title = "Card quality lint (LEARNING-CONSTITUTION rules)"
    default_severity = Severity.WARN

    def run(self, ctx: CheckContext) -> CheckResult:
        from spool import lint
        roots = ctx.extra.get("scan_roots") or ctx.paths.scan_roots_str
        report = lint.lint_paths(list(roots), scan=ctx.extra.get("vault"))  # FUT-020
        counts = report.counts()
        data = {"files": report.files_scanned, "cards": report.cards_scanned,
                "errors": counts["error"], "warns": counts["warn"],
                "top": [i.to_dict() for i in report.issues[:10]]}
        if counts["error"]:
            return _result(self, self.default_severity,
                           f"{counts['error']} error(s), {counts['warn']} warn(s) — run spool-lint", data)
        if counts["warn"]:
            return _result(self, Severity.INFO,
                           f"no errors; {counts['warn']} warn(s) across {report.cards_scanned} cards", data)
        return _result(self, Severity.PASS,
                       f"clean: {report.cards_scanned} cards in {report.files_scanned} files", data)


REGISTRY = [
    AnkiConnectCheck(),
    CollectionDbCheck(),
    SchedulerFsrsCheck(),
    AddonsCheck(),
    DeckTierCheck(),
    ProfilesCheck(),
    DraftsCheck(),
    UnsyncedCheck(),
    CardQualityCheck(),
    McpRegisteredCheck(),
    DesktopBindsCheck(),
]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="spool-doctor",
        description="One-shot health check of the spool stack (AnkiConnect, DB, FSRS, addons, tiers, profiles, drafts). Read-only.",
    )
    p.add_argument("--json", action="store_true", help="emit JSON report")
    p.add_argument("--check", action="append", default=None,
                   help="run only this check id (repeatable). Default: all")
    p.add_argument("--db", default=None, help="override collection.anki2 path")
    p.add_argument("--url", default=None, help="override AnkiConnect base URL")
    p.add_argument("--root", action="append", default=None,
                   help="override .cards.md scan root (repeatable); default: Flashcards + Vaults")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths: Paths = default_paths()
    gateway = AnkiGateway(
        paths=paths,
        base_url=args.url or "http://127.0.0.1:8765",
        db_path=Path(args.db).expanduser() if args.db else None,
    )
    ctx = CheckContext(
        paths=paths, gateway=gateway,
        extra={"scan_roots": args.root} if args.root else {},
    )
    report: HealthReport = run_checks(REGISTRY, ctx, only=args.check)
    if args.json:
        output.print_json(report.to_dict())
    else:
        print(f"== Spool Doctor ==  source: {report.source}  "
              f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(report.generated_at))}")
        print(output.render_health_table(report.to_dict()))
        counts = report.counts()
        print("")
        print("  ".join(f"{k.upper()}: {v}" for k, v in counts.items()))
    return health_exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
