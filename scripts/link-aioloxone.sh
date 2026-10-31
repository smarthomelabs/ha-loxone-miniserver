#!/bin/sh
# Point [tool.uv.sources] aioloxone at a checkout of the library.
#
# pyproject.toml resolves aioloxone as ../aioloxone, which is correct for the
# main checkouts ~/github/ha-loxone-miniserver and ~/github/aioloxone
# (prompts README §4.1). A worktree elsewhere resolves the same relative path
# wrongly; run this from the worktree root to rewrite the path:
#
#   scripts/link-aioloxone.sh                # -> ~/github/aioloxone
#   scripts/link-aioloxone.sh /path/to/aioloxone
#
# Afterwards run `uv lock && uv sync`. Do not commit the rewrite: the
# committed pyproject.toml always keeps ../aioloxone.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TARGET=${1:-$HOME/github/aioloxone}
[ -f "$TARGET/pyproject.toml" ] || { echo "not an aioloxone checkout: $TARGET" >&2; exit 1; }
grep -q '^\[tool.uv.sources\]' "$ROOT/pyproject.toml" || { echo "no [tool.uv.sources] in pyproject.toml" >&2; exit 1; }
sed "s|^aioloxone = { path = .*|aioloxone = { path = \"$TARGET\", editable = true }|" \
    "$ROOT/pyproject.toml" >"$ROOT/pyproject.toml.tmp"
mv "$ROOT/pyproject.toml.tmp" "$ROOT/pyproject.toml"
echo "aioloxone now resolves from $TARGET — run: uv lock && uv sync"
