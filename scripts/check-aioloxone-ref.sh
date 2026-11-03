#!/usr/bin/env bash
# Fail when the aioloxone this project imports is not the tip of the expected ref.
#
# Finding I-5 (WP-F.3): pyproject resolves aioloxone from ../aioloxone, so a
# worktree tests whatever branch the resolved checkout happens to sit on - the
# shared library checkout was on a wip branch during the 2026-11-02 review
# while the package depended on work merged to main. Run this as step 0 of a
# work package that depends on library work; it compares the HEAD of the
# checkout `import aioloxone` actually resolves to against the expected ref in
# the library's main checkout, and names both SHAs when they differ.
#
#   scripts/check-aioloxone-ref.sh                          # expect main
#   AIOLOXONE_EXPECTED_REF=v0.1.0 scripts/check-aioloxone-ref.sh
#
# The checkout under test should be a detached worktree of that ref, never the
# shared checkout: docs/development.md "Setup". CI does not need this script -
# it checks the ref out itself (env.AIOLOXONE_REF in .github/workflows/ci.yaml).
set -euo pipefail
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
EXPECTED_REF=${AIOLOXONE_EXPECTED_REF:-main}
EXPECTED_REPO=${AIOLOXONE_REPO_DIR:-$HOME/github/aioloxone}

[ -d "$EXPECTED_REPO/.git" ] || { echo "no aioloxone checkout to compare against: $EXPECTED_REPO" >&2; exit 2; }

LIBRARY=$(cd "$ROOT" && uv run --no-sync python -c 'import aioloxone, pathlib; print(pathlib.Path(aioloxone.__file__).parents[2])')
[ -d "$LIBRARY" ] || { echo "cannot locate the aioloxone checkout in use: $LIBRARY" >&2; exit 2; }

ACTUAL=$(git -C "$LIBRARY" rev-parse HEAD)
WANTED=$(git -C "$EXPECTED_REPO" rev-parse "$EXPECTED_REF")

if [ "$ACTUAL" != "$WANTED" ]; then
  echo "FAIL: aioloxone in use is $LIBRARY at $ACTUAL, but $EXPECTED_REPO@$EXPECTED_REF is $WANTED." >&2
  echo "A work package that depends on merged library work must run against $EXPECTED_REF:" >&2
  echo "  git -C $EXPECTED_REPO worktree add --detach <path> $EXPECTED_REF   # then point ../aioloxone at it and uv sync" >&2
  echo "  (docs/development.md 'Setup'; override the ref with AIOLOXONE_EXPECTED_REF)" >&2
  exit 1
fi
echo "OK: aioloxone resolves to $LIBRARY at $ACTUAL == $EXPECTED_REPO@$EXPECTED_REF"
