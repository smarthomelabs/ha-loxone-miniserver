#!/bin/sh
# Point [tool.uv.sources] aioloxone at a checkout of the library - other layouts only.
#
# The per-package layout (prompts README §4.1) needs none of this: the worktree
# lives in a parent directory that also holds a detached worktree of aioloxone
# main, so ../aioloxone resolves correctly and plain `uv sync --frozen` works.
# Keep this script for layouts outside that recipe:
#
#   scripts/link-aioloxone.sh                # -> ~/github/aioloxone
#   scripts/link-aioloxone.sh /path/to/aioloxone
#
# Then verify with `uv sync --frozen` (the committed lockfile, never rewritten).
# Note what a retarget really does: uv sync --frozen does NOT reinstall the
# editable at the new path - import aioloxone keeps the checkout it was
# installed from. Moving the import needs `uv lock && uv sync`, and BOTH
# rewrites - this pyproject.toml and the protected uv.lock - must never be
# committed: the committed pyproject.toml always keeps ../aioloxone (a
# staged rewrite fails the uv-sources prek hook), and uv.lock refreshes are
# gated on the phcc switch-over (docs/provenance/owner-patches/README-F.3.md).
# git restore pyproject.toml uv.lock before committing.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TARGET=${1:-$HOME/github/aioloxone}
[ -f "$TARGET/pyproject.toml" ] || { echo "not an aioloxone checkout: $TARGET" >&2; exit 1; }
grep -q '^\[tool.uv.sources\]' "$ROOT/pyproject.toml" || { echo "no [tool.uv.sources] in pyproject.toml" >&2; exit 1; }
sed "s|^aioloxone = { path = .*|aioloxone = { path = \"$TARGET\", editable = true }|" \
    "$ROOT/pyproject.toml" >"$ROOT/pyproject.toml.tmp"
mv "$ROOT/pyproject.toml.tmp" "$ROOT/pyproject.toml"
cat >&2 <<MSG
aioloxone now points at $TARGET in pyproject.toml - a local rewrite only:
  never commit it (git restore pyproject.toml uv.lock before committing).
  verify:        uv sync --frozen
  move the import: uv lock && uv sync   # rewrites the protected uv.lock too
MSG
