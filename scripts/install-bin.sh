#!/usr/bin/env bash
# install-bin.sh — Symlink every spool CLI entrypoint into ~/.local/bin.
# Run from the repository root AFTER merging (tools must exist in this checkout).
# Idempotent: re-running refreshes symlinks. Never copies files — the symlinks
# always track the repo (same convention as the existing anki-* commands).

set -euo pipefail

BIN_DIR="${HOME}/.local/bin"
mkdir -p "$BIN_DIR"

# module file -> list of command names (spool-* primary, anki-* compatibility)
ENTRIES=(
  "cli.py:spool"  # umbrella CLI `spool <command>` (no anki- alias); symlink only, never clobbers a real file
  "sync_md.py:anki-sync-md spool-sync-md"
  "capture.py:anki-capture spool-capture"
  "triage.py:anki-triage spool-triage"
  "loom_batch.py:anki-loom-batch spool-loom-batch"
  "leech_doctor.py:anki-leech-doctor spool-leech-doctor"
  "bridge.py:anki-bridge spool-bridge"
  "shadow.py:anki-shadow spool-shadow"
  "mcp_server.py:anki-mcp spool-mcp"
  "hub.py:anki-hub spool-hub"
  "summrize.py:anki-summrize spool-summrize"
  "profiles.py:anki-profile spool-profile"
  "stats.py:anki-stats spool-stats"
  "doctor.py:anki-doctor spool-doctor"
  "pull.py:anki-pull spool-pull"
  "deck_merge.py:anki-deck-merge spool-deck-merge"
  "lint.py:anki-lint spool-lint"
  "nudge.py:anki-nudge spool-nudge"
  "leech_sweep.py:anki-leech-sweep spool-leech-sweep"
  "review.py:anki-review spool-review"
  "yomitan.py:anki-yomitan spool-yomitan"
  "loom_hook.py:anki-loom-hook spool-loom-hook"
  "image_occlusion.py:anki-image-occlusion spool-image-occlusion"
  "due.py:spool-due"  # spool-due only; never anki-due (legacy real file)
  "dashboard.py:anki-dashboard spool-dashboard"
  "tui.py:anki-tui spool-tui"
)

# Resolve the repo root from this script's own location (REV-004), so the
# script works from any cwd, not just the repo root.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="${REPO_ROOT}/src/spool"
if [[ ! -d "$SRC_DIR" ]]; then
  echo "ERROR: src/spool not found under ${REPO_ROOT} (is this the spool repo?)." >&2
  exit 1
fi

# entry modules are executed directly via symlinks — ensure the exec bit
chmod +x "$SRC_DIR"/*.py "$SRC_DIR"/core/*.py 2>/dev/null || true

for entry in "${ENTRIES[@]}"; do
  module="${entry%%:*}"
  cmds="${entry#*:}"
  for cmd in $cmds; do
    target="${BIN_DIR}/${cmd}"
    # REV-004: never clobber a real (non-symlink) file — e.g. a legacy anki-due
    # binary that must not be overwritten by a symlink.
    if [[ -e "$target" && ! -L "$target" ]]; then
      echo "SKIP ${target}: exists and is not a symlink (refusing to overwrite)" >&2
      continue
    fi
    ln -sfn "${SRC_DIR}/${module}" "$target"
    echo "linked ${target} -> src/spool/${module}"
  done
done

echo ""
echo "Done. Ensure ~/.local/bin is on PATH."
