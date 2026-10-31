#!/usr/bin/env bash
# Prove a regression test is non-vacuous: it must FAIL with the defect re-introduced
# and PASS again once the defect is removed.
#
# Usage: prove_nonvacuous.sh <defect.patch> <pytest node id>
#   defect.patch  a patch (git diff format) that re-introduces the bug in production code
#   node id       e.g. tests/test_cover.py::test_stop_sends_stop
#
# The files the patch touches must be committed (clean) so the revert is exact.
# Set ALLOW_DIRTY=1 to run on uncommitted files; their content is still hash-checked
# after the revert. Exit 0 only when the test failed with the defect and passed without it.
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "usage: $0 <defect.patch> <pytest node id>" >&2
  exit 64
fi

patch_file=$1
node=$2
[[ -f "$patch_file" ]] || { echo "error: patch not found: $patch_file" >&2; exit 64; }

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"
patch_file=$(cd "$(dirname "$patch_file")" && pwd)/$(basename "$patch_file")

touched=()
while IFS= read -r line; do touched+=("$line"); done < <(git apply --numstat "$patch_file" | awk '{print $3}')  # bash 3.2-safe
[[ ${#touched[@]} -gt 0 ]] || { echo "error: patch touches no files" >&2; exit 64; }

for f in "${touched[@]}"; do
  case "$f" in
    tests/*) echo "error: the defect patch must change production code, not $f" >&2; exit 64 ;;
  esac
  if [[ "${ALLOW_DIRTY:-0}" != "1" ]] && ! git diff --quiet HEAD -- "$f"; then
    echo "error: $f has uncommitted changes; commit the fix first or set ALLOW_DIRTY=1" >&2
    exit 65
  fi
done

hash_files() { for f in "${touched[@]}"; do git hash-object "$f"; done; }
before=$(hash_files)

git apply --check "$patch_file"

pytest_cmd=(uv run pytest "$node" -x -q -p no:cacheprovider --no-cov)

applied=0
revert() {
  if [[ $applied -eq 1 ]]; then
    git apply -R "$patch_file"
    applied=0
  fi
}
trap revert EXIT INT TERM

git apply "$patch_file"
applied=1

set +e
"${pytest_cmd[@]}" >/tmp/prove_nonvacuous.$$.with 2>&1
with_defect=$?
set -e

revert

after=$(hash_files)
if [[ "$before" != "$after" ]]; then
  echo "error: files differ after revert; inspect: ${touched[*]}" >&2
  exit 70
fi

set +e
"${pytest_cmd[@]}" >/tmp/prove_nonvacuous.$$.without 2>&1
without_defect=$?
set -e

summary_with=$(tail -n 1 /tmp/prove_nonvacuous.$$.with)
summary_without=$(tail -n 1 /tmp/prove_nonvacuous.$$.without)
rm -f /tmp/prove_nonvacuous.$$.with /tmp/prove_nonvacuous.$$.without

if [[ $with_defect -eq 0 ]]; then
  echo "VACUOUS: $node passes with $(basename "$patch_file") applied ($summary_with). The test does not catch the defect." >&2
  exit 1
fi
if [[ $with_defect -ne 1 ]]; then
  echo "INCONCLUSIVE: pytest exited $with_defect with the defect (collection or usage error, not a test failure): $summary_with" >&2
  exit 2
fi
if [[ $without_defect -ne 0 ]]; then
  echo "BROKEN: $node fails without the defect ($summary_without)." >&2
  exit 3
fi

echo "Non-vacuous: $node fails with $(basename "$patch_file") applied ($summary_with), passes without it ($summary_without)."
