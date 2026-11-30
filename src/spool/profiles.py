#!/usr/bin/env python3
"""
profiles.py - Declarative Anki Study Profile Manager (`anki-profile`).

Users pick high-level study profiles (`polyglot-grounded`, `polymath-broad`,
`technical-sequential`, etc.) and optional per-deck overrides; the compiler
translates them into deduplicated native Anki presets via AnkiConnect `/api/v1`
while preserving Anki-optimized FSRS parameters and enforcing LEARNING-CONSTITUTION.md.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_SRC_ROOT = str(Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in sys.path:
    sys.path.insert(0, _SRC_ROOT)

from spool import profile_adapter, profile_compiler


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CATALOG_PATH = REPO_ROOT / "config" / "study-profiles.json"
DEFAULT_ASSIGNMENTS_PATH = REPO_ROOT / "config" / "deck-assignments.json"


def _fzf_pick(items: List[str], header: str) -> Optional[str]:
    if not shutil.which("fzf"):
        raise RuntimeError("'fzf' is required for interactive selection (or pass --deck / --profile).")
    proc = subprocess.run(
        ["fzf", f"--header={header}", "--height=50%", "--reverse"],
        input="\n".join(items),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return proc.stdout.strip()


def cmd_catalog(catalog: Dict[str, Any], as_json: bool) -> int:
    profiles = catalog.get("profiles") or {}
    if as_json:
        print(json.dumps(profiles, indent=2, ensure_ascii=False))
        return 0
    print(f"Study Profile Catalog ({len(profiles)} profiles):\n")
    for pid, p in profiles.items():
        fsrs = p.get("fsrs") or {}
        nc = p.get("new_cards") or {}
        rv = p.get("reviews") or {}
        lim = p.get("limits") or {}
        dr = round(float(fsrs.get("desired_retention", 0.90)) * 100)
        print(
            f"  {pid:24s} | {dr:2d}% | gather={nc.get('gather_order', '?'):12s} | "
            f"rev={rv.get('sort_order', '?'):23s} | new={lim.get('new_per_day', '?'):3}/d | "
            f"{p.get('description', '')}"
        )
    return 0


def cmd_status(
    snapshot: profile_adapter.CollectionSnapshot,
    catalog: Dict[str, Any],
    assignments: Dict[str, Any],
    as_json: bool,
) -> int:
    plan = profile_compiler.compile_plan(snapshot, catalog, assignments)
    presets_by_id = {p.id: p for p in snapshot.presets}
    if as_json:
        payload = {
            "source": snapshot.source,
            "scheduler": snapshot.scheduler,
            "decks": [dataclasses.asdict(d) for d in plan.deck_actions],
            "unmatched_decks": plan.unmatched_decks,
            "issues": [dataclasses.asdict(i) for i in plan.issues],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(f"Source: {snapshot.source} | Scheduler: {snapshot.scheduler.upper()}")
    print(f"Managed Decks ({len(plan.deck_actions)}):")
    for d in plan.deck_actions:
        cur = presets_by_id.get(d.current_preset_id or "")
        opt = " [FSRS-opt]" if (cur and cur.has_optimized_fsrs) else ""
        drift_flag = " [NEEDS-SYNC]" if d.needs_assign else " [OK]"
        print(
            f"  {d.deck_name:48s} | profile={d.profile_id:22s} | "
            f"bucket={d.fsrs_bucket:22s} | preset={d.current_preset_name}{opt}{drift_flag}"
        )
    if plan.unmatched_decks:
        print(f"\nUnmatched Normal Decks ({len(plan.unmatched_decks)}): {', '.join(plan.unmatched_decks)}")
    return 0


def cmd_plan(
    snapshot: profile_adapter.CollectionSnapshot,
    catalog: Dict[str, Any],
    assignments: Dict[str, Any],
    as_json: bool,
    check_drift: bool = False,
) -> int:
    plan = profile_compiler.compile_plan(snapshot, catalog, assignments)
    if as_json:
        payload = {
            "source": plan.snapshot_source,
            "scheduler": plan.scheduler,
            "has_changes": plan.has_changes,
            "preset_actions": [dataclasses.asdict(a) for a in plan.preset_actions],
            "deck_actions": [dataclasses.asdict(d) for d in plan.deck_actions],
            "unmatched_decks": plan.unmatched_decks,
            "unused_managed_presets": [dataclasses.asdict(p) for p in plan.unused_managed_presets],
            "unused_legacy_presets": [dataclasses.asdict(p) for p in plan.unused_legacy_presets],
            "issues": [dataclasses.asdict(i) for i in plan.issues],
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(profile_compiler.format_plan_summary(plan))

    if plan.errors:
        return 2
    if check_drift and plan.has_changes:
        return 3
    return 0


def cmd_apply(
    base_url: str,
    catalog: Dict[str, Any],
    assignments: Dict[str, Any],
    dry_run: bool,
    allow_warnings: bool,
    reschedule_fsrs: bool,
    as_json: bool,
) -> int:
    client = profile_adapter.AnkiConnectV1Client(base_url=base_url)
    snapshot = client.snapshot()
    plan = profile_compiler.compile_plan(snapshot, catalog, assignments)

    if plan.errors:
        if not as_json:
            print(profile_compiler.format_plan_summary(plan), file=sys.stderr)
            print("\nABORTED: Fix validation errors before applying.", file=sys.stderr)
        else:
            print(json.dumps({"ok": False, "errors": [dataclasses.asdict(e) for e in plan.errors]}))
        return 2

    if plan.warnings and not allow_warnings:
        if not as_json:
            print(profile_compiler.format_plan_summary(plan), file=sys.stderr)
            print(
                "\nABORTED: Constitutional warnings present. Re-run with --allow-warnings to override.",
                file=sys.stderr,
            )
        else:
            print(json.dumps({"ok": False, "warnings": [dataclasses.asdict(w) for w in plan.warnings]}))
        return 2

    if dry_run:
        return cmd_plan(snapshot, catalog, assignments, as_json=as_json)

    created = 0
    updated = 0
    assigned = 0
    spec_to_preset_id: Dict[tuple[str, str], str] = {}

    for act in plan.preset_actions:
        key = (act.spec.bucket, act.spec.settings_hash)
        if act.action == "create":
            new_p = client.create_preset(act.spec.target_name, clone_from_id="1")
            client.update_preset(
                new_p.id,
                name=act.spec.target_name,
                settings=act.spec.settings,
                reschedule_fsrs=reschedule_fsrs,
            )
            spec_to_preset_id[key] = new_p.id
            created += 1
        elif act.action == "update":
            assert act.preset_id is not None
            client.update_preset(
                act.preset_id,
                name=act.spec.target_name,
                settings=act.spec.settings,
                reschedule_fsrs=reschedule_fsrs,
            )
            spec_to_preset_id[key] = act.preset_id
            updated += 1
        else:
            assert act.preset_id is not None
            spec_to_preset_id[key] = act.preset_id

    # Batch deck assignments by target preset ID
    decks_by_target_pid: Dict[str, List[str]] = {}
    for d in plan.deck_actions:
        # Find matching spec
        target_pid = d.target_preset_id
        if target_pid is None:
            for act in plan.preset_actions:
                if d.deck_id in act.spec.deck_ids:
                    target_pid = spec_to_preset_id[(act.spec.bucket, act.spec.settings_hash)]
                    break
        if target_pid and d.current_preset_id != target_pid:
            decks_by_target_pid.setdefault(target_pid, []).append(d.deck_id)

    for pid, dids in decks_by_target_pid.items():
        client.assign_decks(dids, pid, reschedule_fsrs=reschedule_fsrs)
        assigned += len(dids)

    # Post-apply drift check
    after_snapshot = client.snapshot()
    after_plan = profile_compiler.compile_plan(after_snapshot, catalog, assignments)
    if as_json:
        print(
            json.dumps(
                {
                    "ok": True,
                    "created_presets": created,
                    "updated_presets": updated,
                    "assigned_decks": assigned,
                    "remaining_changes": after_plan.has_changes,
                },
                indent=2,
            )
        )
    else:
        print(
            f"Apply complete: created_presets={created} updated_presets={updated} "
            f"assigned_decks={assigned} remaining_drift={after_plan.has_changes}"
        )
    return 0


def cmd_assign(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    assignments: Dict[str, Any],
    assignments_path: Path,
) -> int:
    profiles = catalog.get("profiles") or {}

    deck_pattern = args.deck
    if not deck_pattern:
        snap = profile_adapter.load_snapshot_auto(base_url=args.url, db_path=Path(args.db).expanduser())
        choices = sorted({d.name for d in snap.decks if d.kind == "normal" and d.name != "Default"})
        if not choices:
            print("No normal decks found in collection.", file=sys.stderr)
            return 1
        picked = _fzf_pick(choices, "Select a deck (or type exact deck name)")
        if not picked:
            return 0
        deck_pattern = picked

    profile_id = args.profile
    if not profile_id:
        p_lines = [
            f"{pid:24s} | {p.get('description', '')}" for pid, p in profiles.items()
        ]
        picked_p = _fzf_pick(p_lines, "Select a Study Profile")
        if not picked_p:
            return 0
        profile_id = picked_p.split("|", 1)[0].strip()

    if profile_id not in profiles:
        print(f"Error: unknown profile '{profile_id}'.", file=sys.stderr)
        return 2

    bucket = args.bucket
    if not bucket:
        bucket = profile_compiler.slugify_bucket(deck_pattern.replace("*", "").strip(":"))

    overrides: Dict[str, Any] = {}
    if args.retention is not None:
        overrides["desired_retention"] = float(args.retention)
    if args.new_per_day is not None:
        overrides["new_per_day"] = int(args.new_per_day)
    if args.reviews_per_day is not None:
        overrides["reviews_per_day"] = int(args.reviews_per_day)

    new_rule: Dict[str, Any] = {
        "match": deck_pattern,
        "profile": profile_id,
        "fsrs_bucket": bucket,
    }
    if overrides:
        new_rule["overrides"] = overrides

    rules = list(assignments.get("rules") or [])
    replaced = False
    for idx, r in enumerate(rules):
        if r.get("match") == deck_pattern:
            rules[idx] = new_rule
            replaced = True
            break
    if not replaced:
        rules.append(new_rule)
    assignments["rules"] = rules
    # REV-006: validate before writing anything to disk
    bad = [r for r in rules if not str(r.get("match", "")).strip() or not str(r.get("profile", "")).strip()]
    if bad:
        print(f"Error: invalid assignment rule(s) (empty match/profile): {bad}", file=sys.stderr)
        return 2
    profile_compiler.save_assignments(assignments_path, assignments)
    print(
        f"{'Updated' if replaced else 'Added'} assignment: match='{deck_pattern}' -> "
        f"profile='{profile_id}', bucket='{bucket}'"
        + (f", overrides={overrides}" if overrides else "")
    )

    if args.apply:
        return cmd_apply(
            base_url=args.url,
            catalog=catalog,
            assignments=assignments,
            dry_run=False,
            allow_warnings=args.allow_warnings,
            reschedule_fsrs=False,
            as_json=args.json,
        )
    return 0


def cmd_prune(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    assignments: Dict[str, Any],
) -> int:
    if args.apply:
        client = profile_adapter.AnkiConnectV1Client(base_url=args.url)
        try:
            snapshot = client.snapshot()
        except Exception as exc:  # dead server: JSON callers get a JSON error
            if args.json:
                print(json.dumps({"ok": False, "error": f"snapshot failed: {exc}"}))
                return 1
            raise
    else:
        snapshot = profile_adapter.load_snapshot_auto(
            base_url=args.url, db_path=Path(args.db).expanduser()
        )
        client = None

    plan = profile_compiler.compile_plan(snapshot, catalog, assignments)
    targets = list(plan.unused_managed_presets)
    if args.include_legacy:
        targets.extend(plan.unused_legacy_presets)

    if args.json and not args.apply:
        print(
            json.dumps(
                {
                    "apply": False,
                    "targets": [dataclasses.asdict(p) for p in targets],
                },
                indent=2,
            )
        )
        return 0

    # REV-007 (F7): under --json, stdout must be exactly one JSON object in
    # every path — no interleaved prose (including the empty-targets branch).
    deleted = 0
    if not args.json:
        if not targets:
            print("No unused presets to prune.")
            return 0
        mode = "PRUNING" if args.apply else "DRY-RUN PRUNE"
        print(f"{mode} ({len(targets)} unused preset(s)):")
        for p in targets:
            kind = "managed" if p.name.startswith(plan.managed_prefix) else "legacy"
            print(f"  [{kind:7s}] {p.name} (id={p.id})")
            if args.apply and client is not None:
                client.delete_preset(p.id, replacement_id="1")
                deleted += 1
        if not args.apply:
            print("\nRe-run with --apply (while Anki is open) to delete these presets.")
        else:
            print(f"\nDeleted {deleted} unused preset(s).")
        return 0

    for p in targets:  # --json --apply: delete silently, report once as JSON
        if client is not None:
            client.delete_preset(p.id, replacement_id="1")
            deleted += 1
    print(json.dumps({"targets": [p.name for p in targets], "deleted": deleted,
                      "applied": bool(args.apply)}))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-profile",
        description="Declarative Anki Study Profile manager, compiler, and drift reconciler.",
    )
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG_PATH), help="Path to study-profiles.json.")
    parser.add_argument("--assignments", default=str(DEFAULT_ASSIGNMENTS_PATH), help="Path to deck-assignments.json.")
    parser.add_argument("--url", default=profile_adapter.DEFAULT_ANKICONNECT_BASE_URL, help="AnkiConnect base URL.")
    parser.add_argument("--db", default=str(profile_adapter.DEFAULT_COLLECTION_DB), help="Fallback read-only collection.anki2 path.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")

    sub = parser.add_subparsers(dest="command")

    sub.add_parser("catalog", help="List available declarative study profiles.")
    sub.add_parser("status", help="Show deck profile mappings and drift status.")

    p_plan = sub.add_parser("plan", help="Compile profiles and show diff against Anki.")
    p_plan.add_argument("--check-drift", action="store_true", help="Exit 3 if any changes/drift are pending.")

    p_drift = sub.add_parser("drift", help="Alias for 'plan --check-drift'.")

    p_apply = sub.add_parser("apply", help="Compile and apply profiles to live AnkiConnect /api/v1.")
    p_apply.add_argument("--dry-run", action="store_true", help="Preview plan without mutating Anki.")
    p_apply.add_argument("--allow-warnings", action="store_true", help="Proceed despite constitutional warnings.")
    p_apply.add_argument("--reschedule-fsrs", action="store_true", help="Reschedule cards with FSRS on preset update.")

    p_assign = sub.add_parser("assign", help="Assign a deck/glob to a study profile (interactive fzf if omitted).")
    p_assign.add_argument("--deck", default="", help="Deck name or glob pattern (e.g. 'Languages::Spanish*').")
    p_assign.add_argument("--profile", default="", help="Study profile ID from catalog.")
    p_assign.add_argument("--bucket", default="", help="FSRS parameter bucket name (or 'auto_subdeck').")
    p_assign.add_argument("--retention", type=float, default=None, help="Override desired retention (e.g. 0.90).")
    p_assign.add_argument("--new-per-day", type=int, default=None, help="Override daily new cards.")
    p_assign.add_argument("--reviews-per-day", type=int, default=None, help="Override daily max reviews.")
    p_assign.add_argument("--apply", action="store_true", help="Immediately apply after updating assignments.")
    p_assign.add_argument("--allow-warnings", action="store_true", help="Allow warnings if --apply is set.")

    p_prune = sub.add_parser("prune", help="List or delete unused presets (dry-run by default).")
    p_prune.add_argument("--include-legacy", action="store_true", help="Also include unused non-AF legacy presets.")
    p_prune.add_argument("--apply", action="store_true", help="Actually delete unused presets via AnkiConnect.")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    cmd = args.command or "plan"

    catalog = profile_compiler.load_catalog(Path(args.catalog).expanduser())
    assignments = profile_compiler.load_assignments(Path(args.assignments).expanduser())

    try:
        if cmd == "catalog":
            return cmd_catalog(catalog, as_json=args.json)
        if cmd == "status":
            snap = profile_adapter.load_snapshot_auto(
                base_url=args.url, db_path=Path(args.db).expanduser()
            )
            return cmd_status(snap, catalog, assignments, as_json=args.json)
        if cmd in ("plan", "drift"):
            snap = profile_adapter.load_snapshot_auto(
                base_url=args.url, db_path=Path(args.db).expanduser()
            )
            check_drift = cmd == "drift" or bool(getattr(args, "check_drift", False))
            return cmd_plan(snap, catalog, assignments, as_json=args.json, check_drift=check_drift)
        if cmd == "apply":
            return cmd_apply(
                base_url=args.url,
                catalog=catalog,
                assignments=assignments,
                dry_run=args.dry_run,
                allow_warnings=args.allow_warnings,
                reschedule_fsrs=args.reschedule_fsrs,
                as_json=args.json,
            )
        if cmd == "assign":
            return cmd_assign(
                args, catalog, assignments, Path(args.assignments).expanduser()
            )
        if cmd == "prune":
            return cmd_prune(args, catalog, assignments)
    except (profile_adapter.AnkiProfileAdapterError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
