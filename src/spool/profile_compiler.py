#!/usr/bin/env python3
"""
profile_compiler.py - Declarative Anki Study Profile compiler, validator,
and drift-reconciliation planner.

Enforces LEARNING-CONSTITUTION.md guardrails (FSRS hygiene, sibling burying,
leech protection) and never overwrites Anki-optimized FSRS parameters.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import sys as _sys
from pathlib import Path as _Path
_SRC_ROOT = str(_Path(__file__).resolve().parent.parent)
if _SRC_ROOT not in _sys.path:
    _sys.path.insert(0, _SRC_ROOT)

from spool.profile_adapter import (
    PRESET_ENUM_FIELDS,
    CollectionSnapshot,
    DeckRecord,
    PresetRecord,
)


FSRS_PROTECTED_KEYS = (
    "fsrsParameters4",
    "fsrsParameters5",
    "fsrsParameters6",
    "historicalRetention",
    "ignoreReviewsBefore",
    "parameterSearch",
    "easyDaysPercentages",
)

MANAGED_SETTING_KEYS = (
    "desiredRetention",
    "newGatherOrder",
    "newSortOrder",
    "reviewOrder",
    "newMix",
    "dayLearningMix",
    "learnStepsMinutes",
    "relearnStepsMinutes",
    "newPerDay",
    "reviewsPerDay",
    "maximumIntervalDays",
    "buryNew",
    "buryReviews",
    "buryDayLearning",
    "leechAction",
    "leechThreshold",
)

def managed_name_re(managed_prefix: str = "AF:") -> "re.Pattern[str]":
    """REV-006: build the managed-preset matcher from the configured prefix, not a hardcoded 'AF:'."""
    return re.compile(r"^" + re.escape(managed_prefix) + r"\s*([a-z0-9][a-z0-9_-]*)\s*\[")


@dataclass
class ValidationIssue:
    severity: str  # "error" | "warning"
    scope: str
    message: str


@dataclass
class DesiredPresetSpec:
    bucket: str
    settings_hash: str
    target_name: str
    settings: Dict[str, Any]
    profile_ids: List[str] = field(default_factory=list)
    deck_ids: List[str] = field(default_factory=list)
    deck_names: List[str] = field(default_factory=list)


@dataclass
class PresetAction:
    action: str  # "reuse" | "update" | "create"
    spec: DesiredPresetSpec
    preset_id: Optional[str] = None
    existing_name: Optional[str] = None
    drift_diffs: Dict[str, Tuple[Any, Any]] = field(default_factory=dict)
    has_optimized_fsrs: bool = False


@dataclass
class DeckAssignmentAction:
    deck_id: str
    deck_name: str
    profile_id: str
    fsrs_bucket: str
    target_preset_name: str
    current_preset_id: Optional[str]
    current_preset_name: Optional[str]
    target_preset_id: Optional[str]
    needs_assign: bool


@dataclass
class CompilationPlan:
    snapshot_source: str
    scheduler: str
    managed_prefix: str
    preset_actions: List[PresetAction] = field(default_factory=list)
    deck_actions: List[DeckAssignmentAction] = field(default_factory=list)
    unmatched_decks: List[str] = field(default_factory=list)
    unused_managed_presets: List[PresetRecord] = field(default_factory=list)
    unused_legacy_presets: List[PresetRecord] = field(default_factory=list)
    issues: List[ValidationIssue] = field(default_factory=list)

    @property
    def errors(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def warnings(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.severity == "warning"]

    @property
    def has_changes(self) -> bool:
        if any(p.action in ("create", "update") for p in self.preset_actions):
            return True
        if any(d.needs_assign for d in self.deck_actions):
            return True
        return False


def _atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def load_catalog(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("profiles"), dict):
        raise ValueError(f"Invalid study profile catalog at {path}")
    return data


def load_assignments(path: Path) -> Dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise ValueError(f"Invalid deck assignments file at {path}")
    return data


def save_assignments(path: Path, data: Dict[str, Any]) -> None:
    _atomic_write_json(path, data)


def parse_step_minutes(raw: Any) -> float:
    """Convert step strings like '10m', '1h', '1d' or numbers into float minutes."""
    if isinstance(raw, (int, float)):
        return float(raw)
    if not isinstance(raw, str):
        raise ValueError(f"Unsupported learning step value: {raw!r}")
    s = raw.strip().lower()
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([smhd]?)", s)
    if not m:
        raise ValueError(f"Invalid learning step format: {raw!r}")
    val = float(m.group(1))
    unit = m.group(2) or "m"
    if unit == "s":
        return round(val / 60.0, 4)
    if unit == "m":
        return val
    if unit == "h":
        return val * 60.0
    if unit == "d":
        return val * 1440.0
    raise ValueError(f"Unsupported step unit in {raw!r}")


def slugify_bucket(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower().strip()).strip("-")
    return s or "default"


def resolve_fsrs_bucket(deck_name: str, rule_bucket: str) -> str:
    if rule_bucket != "auto_subdeck":
        return slugify_bucket(rule_bucket)
    parts = [p.strip() for p in deck_name.split("::") if p.strip()]
    if len(parts) >= 2:
        return f"{slugify_bucket(parts[0])}-{slugify_bucket(parts[1])}"
    return slugify_bucket(parts[0] if parts else "default")


def _rule_specificity(pattern: str) -> Tuple[int, int, int]:
    """Higher tuple = more specific rule (exact match > longer non-wildcard prefix)."""
    has_wild = any(ch in pattern for ch in ("*", "?", "["))
    prefix_len = len(re.split(r"[*?[]", pattern, maxsplit=1)[0])
    return (0 if has_wild else 1, prefix_len, len(pattern))


def resolve_deck_rule(deck_name: str, rules: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    matched: List[Tuple[Tuple[int, int, int], int, Dict[str, Any]]] = []
    for idx, rule in enumerate(rules):
        pat = str(rule.get("match") or "")
        if not pat:
            continue
        if pat == deck_name or fnmatch.fnmatchcase(deck_name, pat):
            matched.append((_rule_specificity(pat), -idx, rule))
    if not matched:
        return None
    matched.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return matched[0][2]


def resolve_profile_settings(
    profile: Dict[str, Any],
    overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Translate declarative profile + optional per-rule overrides into Anki /api/v1 settings."""
    ovr = overrides or {}
    fsrs = profile.get("fsrs") or {}
    new_cards = profile.get("new_cards") or {}
    reviews = profile.get("reviews") or {}
    learning = profile.get("learning") or {}
    limits = profile.get("limits") or {}
    burying = profile.get("burying") or {}
    leeches = profile.get("leeches") or {}

    desired_retention = float(ovr.get("desired_retention", fsrs.get("desired_retention", 0.90)))
    learn_steps = [parse_step_minutes(s) for s in ovr.get("steps", learning.get("steps", ["10m"]))]
    relearn_steps = [
        parse_step_minutes(s)
        for s in ovr.get("relearning_steps", learning.get("relearning_steps", ["10m"]))
    ]

    settings: Dict[str, Any] = {
        "desiredRetention": round(desired_retention, 4),
        "newGatherOrder": str(ovr.get("gather_order", new_cards.get("gather_order", "deck"))),
        "newSortOrder": str(ovr.get("sort_order", new_cards.get("sort_order", "template"))),
        "reviewOrder": str(ovr.get("review_order", reviews.get("sort_order", "retrievabilityAscending"))),
        "newMix": str(ovr.get("new_mix", reviews.get("new_mix", "afterReviews"))),
        "dayLearningMix": str(ovr.get("day_learning_mix", reviews.get("day_learning_mix", "mixed"))),
        "learnStepsMinutes": learn_steps,
        "relearnStepsMinutes": relearn_steps,
        "newPerDay": int(ovr.get("new_per_day", limits.get("new_per_day", 15))),
        "reviewsPerDay": int(ovr.get("reviews_per_day", limits.get("reviews_per_day", 9999))),
        "maximumIntervalDays": int(
            ovr.get("max_interval_days", limits.get("max_interval_days", 36500))
        ),
        "buryNew": bool(ovr.get("bury_new", burying.get("new", True))),
        "buryReviews": bool(ovr.get("bury_reviews", burying.get("reviews", True))),
        "buryDayLearning": bool(
            ovr.get("bury_interday_learning", burying.get("interday_learning", True))
        ),
        "leechAction": str(ovr.get("leech_action", leeches.get("action", "suspend"))),
        "leechThreshold": int(ovr.get("leech_threshold", leeches.get("threshold", 6))),
    }
    for protected in FSRS_PROTECTED_KEYS:
        assert protected not in settings
    return settings


def canonical_settings_hash(settings: Dict[str, Any]) -> str:
    normalized: Dict[str, Any] = {}
    for k in MANAGED_SETTING_KEYS:
        v = settings[k]
        if k == "desiredRetention":
            normalized[k] = round(float(v), 4)
        elif k in ("learnStepsMinutes", "relearnStepsMinutes"):
            normalized[k] = [round(float(x), 4) for x in v]
        else:
            normalized[k] = v
    raw = json.dumps(normalized, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:6]


def build_managed_preset_name(
    managed_prefix: str,
    bucket: str,
    desired_retention: float,
    settings_hash: str,
) -> str:
    pct = round(desired_retention * 100)
    return f"{managed_prefix} {bucket} [{pct}% · {settings_hash}]"


def _parse_managed_bucket(preset_name: str, managed_prefix: str = "AF:") -> Optional[str]:
    # F3: match against the CONFIGURED prefix, not the hardcoded module-global —
    # non-AF: managed prefixes must reuse their existing presets, not duplicate
    m = managed_name_re(managed_prefix).match(preset_name.strip())
    return m.group(1) if m else None


def settings_diff(
    actual: Dict[str, Any],
    desired: Dict[str, Any],
) -> Dict[str, Tuple[Any, Any]]:
    """Return `{key: (actual_val, desired_val)}` for every managed key that differs."""
    diffs: Dict[str, Tuple[Any, Any]] = {}
    for key in MANAGED_SETTING_KEYS:
        d_val = desired[key]
        a_val = actual.get(key)
        if key == "desiredRetention":
            if a_val is None or abs(float(a_val) - float(d_val)) > 1e-4:
                diffs[key] = (a_val, d_val)
        elif key in ("learnStepsMinutes", "relearnStepsMinutes"):
            a_list = [round(float(x), 4) for x in (a_val or [])]
            d_list = [round(float(x), 4) for x in d_val]
            if a_list != d_list:
                diffs[key] = (a_val, d_val)
        else:
            if a_val != d_val:
                diffs[key] = (a_val, d_val)
    return diffs


def validate_compiled_settings(
    scope_label: str,
    profile: Dict[str, Any],
    settings: Dict[str, Any],
    scheduler: str,
) -> List[ValidationIssue]:
    issues: List[ValidationIssue] = []

    fsrs_enabled = bool((profile.get("fsrs") or {}).get("enabled", True))
    if fsrs_enabled and scheduler != "fsrs":
        issues.append(
            ValidationIssue(
                severity="error",
                scope=scope_label,
                message=f"Profile requires FSRS, but Anki collection scheduler is '{scheduler}'. Enable FSRS in Anki Deck Options.",
            )
        )

    for enum_key, (_, valid_map) in PRESET_ENUM_FIELDS.items():
        val = settings.get(enum_key)
        if val not in valid_map:
            issues.append(
                ValidationIssue(
                    severity="error",
                    scope=scope_label,
                    message=f"Invalid {enum_key}={val!r}; valid options: {sorted(valid_map.keys())}",
                )
            )

    dr = float(settings["desiredRetention"])
    if not (0.70 <= dr <= 0.99):
        issues.append(
            ValidationIssue(
                severity="error",
                scope=scope_label,
                message=f"desiredRetention={dr} out of valid Anki FSRS range [0.70, 0.99].",
            )
        )

    for int_key, min_val in (
        ("newPerDay", 0),
        ("reviewsPerDay", 0),
        ("maximumIntervalDays", 1),
        ("leechThreshold", 1),
    ):
        if int(settings[int_key]) < min_val:
            issues.append(
                ValidationIssue(
                    severity="error",
                    scope=scope_label,
                    message=f"{int_key}={settings[int_key]} must be >= {min_val}.",
                )
            )

    for step_key in ("learnStepsMinutes", "relearnStepsMinutes"):
        for step_min in settings[step_key]:
            if step_min <= 0:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        scope=scope_label,
                        message=f"{step_key} contains non-positive step {step_min}m.",
                    )
                )
            elif step_min >= 1440.0:
                issues.append(
                    ValidationIssue(
                        severity="error",
                        scope=scope_label,
                        message=(
                            f"{step_key} step {step_min}m (>= 1 day) violates LEARNING-CONSTITUTION.md "
                            "Law 4 (multi-day steps hijack native FSRS scheduling)."
                        ),
                    )
                )

    # Constitutional warnings (overridable with --allow-warnings)
    if not (settings["buryNew"] and settings["buryReviews"] and settings["buryDayLearning"]):
        issues.append(
            ValidationIssue(
                severity="warning",
                scope=scope_label,
                message="Sibling burying is disabled; LEARNING-CONSTITUTION.md Law 4 requires burying new, review, and interday siblings.",
            )
        )

    if profile.get("domain_tier") == "broad" and dr > 0.90:
        issues.append(
            ValidationIssue(
                severity="warning",
                scope=scope_label,
                message=f"desiredRetention={dr:.2f} (> 0.90) on a broad polymath tier roughly doubles daily review workload.",
            )
        )

    if settings["leechAction"] != "suspend":
        issues.append(
            ValidationIssue(
                severity="warning",
                scope=scope_label,
                message="leechAction='tagOnly' leaves broken cards in active rotation; 'suspend' + anki-leech-doctor is recommended (Law 5).",
            )
        )

    return issues


def compile_plan(
    snapshot: CollectionSnapshot,
    catalog: Dict[str, Any],
    assignments: Dict[str, Any],
) -> CompilationPlan:
    """Compile declarative profiles + deck rules against the current Anki snapshot."""
    profiles = catalog.get("profiles") or {}
    rules = assignments.get("rules") or []
    managed_prefix = str(assignments.get("managed_prefix") or "AF:").strip()

    plan = CompilationPlan(
        snapshot_source=snapshot.source,
        scheduler=snapshot.scheduler,
        managed_prefix=managed_prefix,
    )

    presets_by_id: Dict[str, PresetRecord] = {p.id: p for p in snapshot.presets}
    specs_by_key: Dict[Tuple[str, str], DesiredPresetSpec] = {}
    deck_to_spec_key: Dict[str, Tuple[str, str]] = {}
    deck_to_rule_info: Dict[str, Tuple[str, str]] = {}
    validated_keys: set[Tuple[str, str]] = set()

    for deck in snapshot.decks:
        if deck.kind != "normal" or deck.name == "Default":
            continue
        rule = resolve_deck_rule(deck.name, rules)
        if rule is None:
            plan.unmatched_decks.append(deck.name)
            continue

        profile_id = str(rule.get("profile") or "")
        if profile_id not in profiles:
            plan.issues.append(
                ValidationIssue(
                    severity="error",
                    scope=deck.name,
                    message=f"Rule '{rule.get('match')}' references unknown profile '{profile_id}'.",
                )
            )
            continue

        profile = profiles[profile_id]
        bucket = resolve_fsrs_bucket(deck.name, str(rule.get("fsrs_bucket") or "default"))
        try:
            settings = resolve_profile_settings(profile, rule.get("overrides"))
        except ValueError as exc:
            plan.issues.append(ValidationIssue("error", deck.name, str(exc)))
            continue

        shash = canonical_settings_hash(settings)
        key = (bucket, shash)
        if key not in validated_keys:
            validated_keys.add(key)
            plan.issues.extend(
                validate_compiled_settings(
                    f"{bucket} ({profile_id})", profile, settings, snapshot.scheduler
                )
            )

        if key not in specs_by_key:
            target_name = build_managed_preset_name(
                managed_prefix, bucket, settings["desiredRetention"], shash
            )
            specs_by_key[key] = DesiredPresetSpec(
                bucket=bucket,
                settings_hash=shash,
                target_name=target_name,
                settings=settings,
                profile_ids=[profile_id],
                deck_ids=[deck.id],
                deck_names=[deck.name],
            )
        else:
            spec = specs_by_key[key]
            if profile_id not in spec.profile_ids:
                spec.profile_ids.append(profile_id)
            spec.deck_ids.append(deck.id)
            spec.deck_names.append(deck.name)

        deck_to_spec_key[deck.id] = key
        deck_to_rule_info[deck.id] = (profile_id, bucket)

    # Reconcile DesiredPresetSpecs against existing managed presets (reuse or update in-place)
    managed_presets = [
        p for p in snapshot.presets if p.name.startswith(managed_prefix)
    ]
    claimed_preset_ids: set[str] = set()
    spec_to_action: Dict[Tuple[str, str], PresetAction] = {}

    # Pass 1: exact match (same bucket & zero setting diff)
    for key, spec in sorted(specs_by_key.items()):
        for p in managed_presets:
            if p.id in claimed_preset_ids:
                continue
            p_bucket = _parse_managed_bucket(p.name, managed_prefix)
            if p_bucket == spec.bucket and not settings_diff(p.settings, spec.settings):
                claimed_preset_ids.add(p.id)
                needs_rename = p.name != spec.target_name
                act = PresetAction(
                    action="update" if needs_rename else "reuse",
                    spec=spec,
                    preset_id=p.id,
                    existing_name=p.name,
                    drift_diffs={"name": (p.name, spec.target_name)} if needs_rename else {},
                    has_optimized_fsrs=p.has_optimized_fsrs,
                )
                spec_to_action[key] = act
                break

    # Pass 2: drift match (same bucket, unclaimed managed preset -> update in-place, preserving FSRS params!)
    for key, spec in sorted(specs_by_key.items()):
        if key in spec_to_action:
            continue
        for p in managed_presets:
            if p.id in claimed_preset_ids:
                continue
            p_bucket = _parse_managed_bucket(p.name, managed_prefix)
            if p_bucket == spec.bucket:
                claimed_preset_ids.add(p.id)
                diffs = settings_diff(p.settings, spec.settings)
                act = PresetAction(
                    action="update",
                    spec=spec,
                    preset_id=p.id,
                    existing_name=p.name,
                    drift_diffs=diffs,
                    has_optimized_fsrs=p.has_optimized_fsrs,
                )
                spec_to_action[key] = act
                break

    # Pass 3: remaining specs require creating a new native preset
    for key, spec in sorted(specs_by_key.items()):
        if key not in spec_to_action:
            spec_to_action[key] = PresetAction(
                action="create",
                spec=spec,
                preset_id=None,
            )

    plan.preset_actions = [spec_to_action[k] for k in sorted(specs_by_key.keys())]

    # Deck assignment actions
    for deck in snapshot.decks:
        if deck.id not in deck_to_spec_key:
            continue
        key = deck_to_spec_key[deck.id]
        profile_id, bucket = deck_to_rule_info[deck.id]
        p_action = spec_to_action[key]
        cur_pid = deck.preset_id
        cur_pname = presets_by_id[cur_pid].name if cur_pid and cur_pid in presets_by_id else None
        needs_assign = cur_pid != p_action.preset_id
        plan.deck_actions.append(
            DeckAssignmentAction(
                deck_id=deck.id,
                deck_name=deck.name,
                profile_id=profile_id,
                fsrs_bucket=bucket,
                target_preset_name=p_action.spec.target_name,
                current_preset_id=cur_pid,
                current_preset_name=cur_pname,
                target_preset_id=p_action.preset_id,
                needs_assign=needs_assign,
            )
        )

    # Identify unused presets for `prune`
    used_pids = {d.preset_id for d in snapshot.decks if d.preset_id}
    for p in snapshot.presets:
        if p.id == "1":
            continue
        if p.id not in used_pids and p.id not in claimed_preset_ids:
            if p.name.startswith(managed_prefix):
                plan.unused_managed_presets.append(p)
            else:
                plan.unused_legacy_presets.append(p)

    return plan


def format_plan_summary(plan: CompilationPlan) -> str:
    lines: List[str] = [
        f"Source: {plan.snapshot_source} | Scheduler: {plan.scheduler.upper()}",
        "",
        "Compiled Presets:",
    ]
    for act in plan.preset_actions:
        s = act.spec
        opt_tag = " [FSRS-optimized]" if act.has_optimized_fsrs else ""
        lines.append(
            f"  [{act.action.upper():6s}] {s.target_name}{opt_tag} "
            f"(decks={len(s.deck_ids)}, profile={','.join(s.profile_ids)})"
        )
        if act.drift_diffs:
            for k, (old_v, new_v) in act.drift_diffs.items():
                lines.append(f"           drift {k}: {old_v!r} -> {new_v!r}")

    to_assign = [d for d in plan.deck_actions if d.needs_assign]
    lines.append("")
    lines.append(
        f"Deck Assignments: {len(plan.deck_actions)} managed total, {len(to_assign)} to reassign"
    )
    for d in to_assign[:20]:
        lines.append(
            f"  {d.deck_name}: '{d.current_preset_name}' -> '{d.target_preset_name}'"
        )
    if len(to_assign) > 20:
        lines.append(f"  ... and {len(to_assign) - 20} more deck(s)")

    if plan.unmatched_decks:
        lines.append("")
        lines.append(f"Unmatched Normal Decks ({len(plan.unmatched_decks)}): {', '.join(plan.unmatched_decks[:10])}")

    if plan.unused_managed_presets or plan.unused_legacy_presets:
        lines.append("")
        lines.append(
            f"Unused Presets: {len(plan.unused_managed_presets)} managed ({plan.managed_prefix}), "
            f"{len(plan.unused_legacy_presets)} legacy (run 'anki-profile prune')"
        )

    if plan.issues:
        lines.append("")
        lines.append("Validation Issues:")
        for iss in plan.issues:
            lines.append(f"  [{iss.severity.upper()}] {iss.scope}: {iss.message}")

    return "\n".join(lines)
