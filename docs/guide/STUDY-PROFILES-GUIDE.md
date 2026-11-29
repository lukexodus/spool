# Study Profiles Guide (`anki-profile`)

> *Pick how you want to study a domain (`polyglot-grounded`, `technical-sequential`, `polymath-broad`, etc.). Let `anki-profile` compile, deduplicate, validate, and reconcile Anki's native Options Groups automatically.*

---

## 1. Mental Model: Profiles vs. Anki Options Groups

Instead of manually maintaining dozens of raw Anki Options Groups (`Python`, `Rust`, `Chinese`, `Books`, etc.), `anki-profile` separates **what you want** from **how Anki stores it**:

1. **Study Profile (Behavior)**: Desired retention, new-card gathering & sorting, review ordering, learning steps, daily limits, sibling burying, and leech handling.
2. **FSRS Bucket (Parameter Pool)**: Which decks share one set of Anki-optimized FSRS weights (`fsrsParameters*`).
   - Every language (`Languages::Japanese`, `Languages::Mandarin-TW`, `Languages::Hebrew-Modern`, `Languages::English-Vocabulary`, plus future languages via `auto_subdeck`) gets its **own** FSRS bucket from day 1.
   - Each major domain (`tech`, `cvg`, `summrize`, `scriptures`) gets its **own** FSRS bucket, and all subdecks within it (e.g. all 148 `Summrize::*` decks) collapse into **one** native preset.
3. **Managed Preset (`AF: <bucket> [<ret>% · <hash6>]`)**: A deduplicated Anki Options Group owned by `anki-profile`. The profile name is **never** the preset's identity — changing a deck's retention or limits updates or resolves the right bucket preset without creating duplicate clutter.

---

## 2. Three-Layer Architecture

| Layer | Files | Role |
| :--- | :--- | :--- |
| **A — Declarative Catalog** | [study-profiles.json](file:///home/lukexodus/projects/anki-forge/config/study-profiles.json), [deck-assignments.json](file:///home/lukexodus/projects/anki-forge/config/deck-assignments.json) | Version-controlled profiles and prefix/glob deck rules (most specific rule wins). |
| **B — Configuration Compiler** | [profile_compiler.py](file:///home/lukexodus/projects/anki-forge/src/anki_forge/profile_compiler.py) | Compiles profiles + overrides, deduplicates by `(fsrs_bucket, hash6)`, validates against [LEARNING-CONSTITUTION.md](file:///home/lukexodus/projects/anki-forge/docs/specs/LEARNING-CONSTITUTION.md), detects drift, and preserves Anki-optimized `fsrsParameters*`. |
| **C — Dual-Channel Adapter & CLI** | [profile_adapter.py](file:///home/lukexodus/projects/anki-forge/src/anki_forge/profile_adapter.py), [profiles.py](file:///home/lukexodus/projects/anki-forge/src/anki_forge/profiles.py) | Writes live via AnkiConnect (`2055492159`) JSON-RPC 2.0 `/api/v1` (polling async `operations.get`). Falls back to read-only SQLite (`?mode=ro&immutable=1`) for `status`, `plan`, `drift`, and dry-run `prune` when Anki is closed. |

---

## 3. Curated Profile Catalog

| Profile ID | Retention | Gather / Sort | Review Order | New/Day | Leech | Intended Use |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `polyglot-grounded` | `90%` | `deck` / `template` | `retrievabilityAscending` | `15` | `suspend` (6) | `i+1` immersion decks (`Japanese`, `Mandarin-TW`, `Hebrew-Modern`) — avoids interference on ungrounded vocab (Law 4). |
| `polyglot-vocab-random` | `88%` | `randomNotes` / `templateThenRandom` | `retrievabilityAscending` | `10` | `suspend` (6) | Broad vocabulary decks (`Languages::English-Vocabulary`). |
| `technical-sequential` | `88%` | `deck` / `template` | `retrievabilityAscending` | `10` | `suspend` (5) | `Tech::*` (`Lukes-Dev`, `CA-CTF`) — builds prerequisite mental models in order. |
| `polymath-broad` | `82%` | `deck` / `none` | `retrievabilityAscending` | `10` (`5` for `Summrize`) | `suspend` (5) | `CVG::*` & `Summrize::*` — keeps broad reading review debt low. |
| `scripture-verbatim` | `92%` | `deck` / `none` | `retrievabilityAscending` | `5` | `suspend` (6) | `Scriptures::*` — strict verse-order preservation. |
| `balanced-learning` | `90%` | `randomNotes` / `templateThenRandom` | `retrievabilityAscending` | `20` | `suspend` (6) | General-purpose randomized intake. |
| `high-retention` | `95%` | `deck` / `template` | `retrievabilityAscending` | `10` | `suspend` (5) | Temporary sprint for exams / TOPCIT / certifications. |
| `backlog-recovery` | `85%` | `deck` / `none` | `retrievabilityAscending` | `0` | `suspend` (6) | Pause new cards to clear overdue review backlogs. |
| `light-workload` | `85%` | `deck` / `none` | `retrievabilityAscending` | `5` | `suspend` (6) | Low-bandwidth maintenance mode. |

All profiles enforce `learnStepsMinutes: [10.0]`, `relearnStepsMinutes: [10.0]`, `newMix: "afterReviews"`, `maximumIntervalDays: 36500`, and sibling burying ON (`buryNew`, `buryReviews`, `buryDayLearning`).

---

## 4. Constitutional Hygiene Guardrails

Before `apply` touches Anki, `profile_compiler.py` checks every compiled preset against [LEARNING-CONSTITUTION.md](file:///home/lukexodus/projects/anki-forge/docs/specs/LEARNING-CONSTITUTION.md):

- **Hard Errors** (always block `apply`):
  - Learning or relearning steps `>= 1440m` (`1d`) — hijacks native FSRS interday scheduling (Law 4).
  - Invalid Anki enum values or out-of-range limits (`desiredRetention` outside `[0.70, 0.99]`).
  - Global FSRS disabled (`scheduler != "fsrs"`).
- **Constitutional Warnings** (block `apply` unless `--allow-warnings` is passed):
  - Any sibling burying flag set to `false` (Law 4).
  - `desiredRetention > 0.90` on a `domain_tier: "broad"` profile (doubles review workload).
  - `leechAction == "tagOnly"` instead of `"suspend"` (Law 5; `anki-leech-doctor` still finds suspended leeches).

---

## 5. Day-to-Day Operations

### Inspect Catalog, Status & Plan (Works Even When Anki Is Closed)
```bash
anki-profile catalog             # List all declarative profiles
anki-profile status              # Show every deck -> profile, FSRS bucket & live preset
anki-profile plan                # Preview creates, updates, drift & reassignments
anki-profile drift               # Same as 'plan --check-drift' (exits 3 if drift exists)
```

### Apply Profiles to Live Anki (Anki Desktop Open)
```bash
anki-profile apply --dry-run     # Preview against live AnkiConnect /api/v1
anki-profile apply               # Create/update AF: presets & assign all managed decks
```
> **Sync Rule (Desktop ↔ Mobile):** After running `anki-profile apply` or `prune --apply`, click **Sync** in Anki Desktop so AnkiWeb / AnkiMobile receive the updated `AF:` presets. (Syncing from mobile *before* pushing desktop changes will revert local preset assignments.)

### Assign or Override a Deck (Interactive `fzf` or CLI)
```bash
# Interactive fzf picker (select deck -> select profile -> saves deck-assignments.json)
anki-profile assign

# Non-interactive rule (e.g. adding Spanish or switching a deck to backlog-recovery)
anki-profile assign --deck "Languages::Spanish*" --profile polyglot-grounded --bucket auto_subdeck --apply
anki-profile assign --deck "Tech::CA-CTF" --profile high-retention --bucket tech-ctf --retention 0.94 --apply
```

### Optimizing FSRS Parameters Safely
When a deck accumulates enough reviews (typically 400–1,000+ reviews), open **Deck Options → FSRS → Optimize** in Anki Desktop on that bucket's `AF:` preset.
- `anki-profile` **never** overwrites `fsrsParameters4/5/6`, `historicalRetention`, `ignoreReviewsBefore`, `parameterSearch`, or `easyDaysPercentages`.
- If a bucket's settings drift later, `anki-profile apply` updates the managed preset **in-place**, preserving its optimized FSRS weights.

### Clean Up Unused Presets
```bash
anki-profile prune                          # Dry-run: list unused AF: presets
anki-profile prune --include-legacy         # Dry-run: also list unused legacy presets
anki-profile prune --include-legacy --apply # Delete unused presets (reassigns any fallback to Default)
```
