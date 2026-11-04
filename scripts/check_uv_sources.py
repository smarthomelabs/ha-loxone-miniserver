#!/usr/bin/env python3
r"""Refuse a staged pyproject.toml whose aioloxone source is not ``../aioloxone``.

Finding J-4 (WP-G.2): the old worktree recipe rewrote
``[tool.uv.sources] aioloxone = { path = ... }`` to an absolute path and the
relock that follows rewrote ``uv.lock`` - two uncommittable files in every
worktree, guarded by nothing. ``uv.lock`` refreshes are gated on the phcc
switch-over (``F.3-uv-lock.patch``) and neither file may drift in a commit.
The per-package layout (prompts README §4.1) removes the reason to rewrite;
this hook catches the rewrite if a stale habit reappears.

The committed pyproject.toml always keeps the relative path. A local run
against another checkout uses the layout, or scripts/link-aioloxone.sh with
the rewrite kept uncommitted (and never staged, which is what this checks).

Wire-up: the ``uv-sources`` prek hook (owner patch
``docs/provenance/owner-patches/G.2-prek-uv-sources.patch``, ``files:
^pyproject\.toml$``, ``language: system``). It reads the *staged* file with
``git show :pyproject.toml`` - the content a commit would record, not the
worktree copy. Exit 0 when nothing is staged, when there is no aioloxone
path source (a registry dependency is none of its business), or when the
path is ``../aioloxone``; exit 1 otherwise.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tomllib

EXPECTED_PATH = "../aioloxone"
_STAGED = "pyproject.toml"
_GIT = shutil.which("git") or "git"

_RESTORE = f"""\
The staged pyproject.toml points [tool.uv.sources] aioloxone somewhere other \
than "{EXPECTED_PATH}". The committed file always keeps the relative path:

  git restore --staged --worktree pyproject.toml

For a local run against another checkout, cut the library worktree next to
this worktree (prompts README §4.1) and keep the rewrite uncommitted
with scripts/link-aioloxone.sh - or run it only in a throwaway copy."""


def staged_problem(text: str) -> str | None:
    """Return a description when this pyproject.toml text breaks the rule, else ``None``.

    Takes text (not a path) so tests feed synthetic TOML; ``main`` reads the
    staged content from git.
    """
    data = tomllib.loads(text)
    sources = data.get("tool", {}).get("uv", {}).get("sources", {})
    aioloxone = sources.get("aioloxone") if isinstance(sources, dict) else None
    if not isinstance(aioloxone, dict) or "path" not in aioloxone:
        return None
    path = aioloxone["path"]
    if path == EXPECTED_PATH:
        return None
    return f'aioloxone = {{ path = "{path}" }} - expected path = "{EXPECTED_PATH}"'


def main(argv: list[str]) -> int:
    """Prek hook entry: check the staged pyproject.toml of the current repository."""
    del argv  # pre-commit passes matched filenames; the staged blob is the real input
    repo = subprocess.run(  # noqa: S603 - fixed argv, absolute interpreter and git from PATH
        [_GIT, "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=False
    )
    if repo.returncode != 0:
        return 0  # not a git repository (hook run from outside one): nothing staged, nothing to check
    staged = subprocess.run(  # noqa: S603 - fixed argv, absolute git
        [_GIT, "show", f":{_STAGED}"],
        cwd=repo.stdout.strip(),
        capture_output=True,
        text=True,
        check=False,
    )
    if staged.returncode != 0:
        return 0  # pyproject.toml is not in the index: this commit does not touch it
    problem = staged_problem(staged.stdout)
    if problem is None:
        return 0
    print(f"uv-sources: {problem}", file=sys.stderr)
    print(_RESTORE, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
