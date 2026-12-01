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
# With --path, check a named checkout instead of resolving through the venv -
# what a PYTHONPATH floor run imports, where nothing is installed (J-4). The
# per-package layout (prompts README §4.1) makes ../aioloxone the right target:
#
#   scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. <floor venv> -q
#
# The checkout under test should be a detached worktree of that ref, never the
# shared checkout: docs/development.md "Setup". CI does not need this script -
# it checks the ref out itself (env.AIOLOXONE_REF in .github/workflows/ci.yaml).
#
# Exit codes: 0 at the tip, 1 behind or ahead (both SHAs printed), 2 nothing to
# compare (no expected checkout, no --path target, or the target is not a git
# checkout).
set -euo pipefail
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
EXPECTED_REF=${AIOLOXONE_EXPECTED_REF:-main}
EXPECTED_REPO=${AIOLOXONE_REPO_DIR:-$HOME/github/aioloxone}

TARGET=""
while [ $# -gt 0 ]; do
  case "$1" in
    --path)
      [ $# -ge 2 ] || { echo "usage: $0 [--path <checkout>]" >&2; exit 2; }
      TARGET=$2
      shift 2
      ;;
    *)
      echo "usage: $0 [--path <checkout>]" >&2
      exit 2
      ;;
  esac
done

[ -d "$EXPECTED_REPO/.git" ] || { echo "no aioloxone checkout to compare against: $EXPECTED_REPO" >&2; exit 2; }

if [ -n "$TARGET" ]; then
  LIBRARY=$(CDPATH= cd -- "$TARGET" 2>/dev/null && pwd) \
    || { echo "cannot locate the aioloxone checkout to check: $TARGET" >&2; exit 2; }
  git -C "$LIBRARY" rev-parse --git-dir >/dev/null 2>&1 \
    || { echo "not a git checkout: $LIBRARY" >&2; exit 2; }
else
  LIBRARY=$(cd "$ROOT" && uv run --no-sync python -c 'import aioloxone, pathlib; print(pathlib.Path(aioloxone.__file__).parents[2])')
fi
[ -d "$LIBRARY" ] || { echo "cannot locate the aioloxone checkout in use: $LIBRARY" >&2; exit 2; }

ACTUAL=$(git -C "$LIBRARY" rev-parse HEAD)
WANTED=$(git -C "$EXPECTED_REPO" rev-parse "$EXPECTED_REF^{commit}")  # ^{commit}: an annotated tag (v0.1.0) is a tag object

if [ "$ACTUAL" != "$WANTED" ]; then
  echo "FAIL: aioloxone in use is $LIBRARY at $ACTUAL, but $EXPECTED_REPO@$EXPECTED_REF is $WANTED." >&2
  echo "A work package that depends on merged library work must run against $EXPECTED_REF:" >&2
  echo "  git -C $EXPECTED_REPO worktree add --detach <parent>/aioloxone $EXPECTED_REF   # the per-package layout, then uv sync --frozen" >&2
  echo "  (docs/development.md 'Setup'; override the ref with AIOLOXONE_EXPECTED_REF)" >&2
  exit 1
fi
echo "OK: aioloxone resolves to $LIBRARY at $ACTUAL == $EXPECTED_REPO@$EXPECTED_REF"
