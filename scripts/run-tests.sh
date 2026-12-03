#!/usr/bin/env bash
# run-tests.sh — fast parallel unittest runner for the dev loop.
#
# Runs every tests/test_*.py module in its OWN `python3 -m unittest tests.<mod>`
# process, WORKERS at a time (default: nproc; override with SPOOL_TEST_WORKERS).
# Process isolation is the safety seam: modules monkeypatch module globals
# (sync_md.extract_fields etc.) and spin ephemeral-port mock servers, so
# test-level or in-process parallelism is NOT safe — module granularity is the
# floor. Each module's output is captured; failures print in full at the end.
#
# The canonical full-suite verification command stays:
#   python3 -m unittest discover -s tests -v
# Use this runner for iteration speed (~5-10x), and the canonical command for
# final handoff verification.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

python3 scripts/audit_hygiene.py

WORKERS="${SPOOL_TEST_WORKERS:-$(nproc)}"
RESULT_DIR="$(mktemp -d)"
trap 'rm -rf "$RESULT_DIR"' EXIT

export RESULT_DIR

run_module() {
  # REV-008 (round-8 F3): the .ok sentinel is written ONLY on a clean exit —
  # a killed/crashed worker leaves no sentinel and MUST count as FAIL, never
  # as a silent pass.
  local mod="$1" t0 t1 ms status
  t0=$(date +%s%N)
  if python3 -m unittest "tests.${mod}" >"${RESULT_DIR}/${mod}.out" 2>&1; then
    : >"${RESULT_DIR}/${mod}.ok"
    status=ok
  else
    status=FAIL
  fi
  t1=$(date +%s%N)
  ms=$(( (t1 - t0) / 1000000 ))
  printf '%s %s %s\n' "${mod}" "${ms}" "${status}" >"${RESULT_DIR}/${mod}.row"
}
export -f run_module

mods=()
for f in tests/test_*.py; do
  mods+=("$(basename "$f" .py)")
done

if [ "${#mods[@]}" -eq 0 ]; then
  echo "ERROR: no tests/test_*.py modules found under $REPO_ROOT" >&2
  exit 1
fi

T0=$(date +%s%N)
# REV-008 (round-8 F3): never interpolate {} into shell code; and do not let a
# non-zero xargs (e.g. a worker died) abort before failure output is printed.
printf '%s\n' "${mods[@]}" | xargs -P "${WORKERS}" -I{} bash -c 'run_module "$1"' _ {} || true
T1=$(date +%s%N)

failures=0
echo
shopt -s nullglob
{
  cat "${RESULT_DIR}"/*.row | sort -k2 -nr -k1,1
} | while read -r mod ms status; do
  printf '%-28s %8sms  %s\n' "${mod}" "${ms}" "${status}"
done

# print full output for every failing module (sorted for stable reports).
# MISSING .ok sentinel == failed (killed worker), same as a non-zero rc.
for mod in $(printf '%s\n' "${mods[@]}" | sort); do
  if [ ! -f "${RESULT_DIR}/${mod}.ok" ]; then
    failures=$((failures + 1))
    echo
    echo "================ tests.${mod} FAILED ================"
    cat "${RESULT_DIR}/${mod}.out"
  fi
done

wall_ms=$(( (T1 - T0) / 1000000 ))
total=$(printf '%s\n' "${mods[@]}" | wc -l)
echo
echo "modules: ${total}  workers: ${WORKERS}  wall: $((wall_ms / 1000)).$(( (wall_ms % 1000) / 100 ))s"
if [ "${failures}" -gt 0 ]; then
  echo "RESULT: ${failures} module(s) FAILED"
  exit 1
fi
echo "RESULT: all ${total} modules OK"
