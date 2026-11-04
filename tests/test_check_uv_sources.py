"""``scripts/check_uv_sources.py`` guards the committed aioloxone source path (WP-G.2, J-4).

The old worktree recipe rewrote ``[tool.uv.sources] aioloxone`` to an
absolute path and relocked - leaving two uncommittable files, guarded by
nothing. The hook reads the *staged* pyproject.toml (``git show
:pyproject.toml``) and fails a commit whose staged content points aioloxone
somewhere other than ``../aioloxone``.

The rule itself is tested on synthetic TOML text; the git wiring is tested
against a scratch repository under ``tmp_path`` with ``GIT_*`` scrubbed.
Non-vacuity (the hook passes the absolute-path case when the path check is
removed) is recorded in the commit body and ``docs/rework/reports/WP-G.2.md``.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check_uv_sources.py"
_GIT = shutil.which("git") or "git"


_IDENTITY = {
    "GIT_AUTHOR_NAME": "WP-G.2 Test",
    "GIT_AUTHOR_EMAIL": "wp-g2@example.invalid",
    "GIT_COMMITTER_NAME": "WP-G.2 Test",
    "GIT_COMMITTER_EMAIL": "wp-G.2@example.invalid",
}


def _scrubbed_env() -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, **_IDENTITY}
    return env


def _git(repo: Path, *args: str) -> None:
    subprocess.run([_GIT, *args], cwd=repo, check=True, capture_output=True, text=True, env=_scrubbed_env())


# --- the rule, on synthetic TOML text -------------------------------------------------


def _load_checker() -> ModuleType:
    """The script is not an importable package; load it by path like tests/test_build_strings.py."""
    path = REPO_ROOT / "scripts" / "check_uv_sources.py"
    spec = importlib.util.spec_from_file_location("check_uv_sources", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_uv_sources = _load_checker()


def test_relative_expected_path_passes() -> None:
    assert (
        check_uv_sources.staged_problem(
            '[project]\nname = "x"\n\n[tool.uv.sources]\naioloxone = { path = "../aioloxone", editable = true }\n'
        )
        is None
    )


def test_absolute_path_fails_and_names_both_paths() -> None:
    problem = check_uv_sources.staged_problem('[tool.uv.sources]\naioloxone = { path = "/home/dev/aioloxone" }\n')
    assert problem is not None
    assert "/home/dev/aioloxone" in problem
    assert "../aioloxone" in problem


def test_other_relative_path_fails() -> None:
    """../wt/aioloxone-main is exactly the stale shared link J-4 found."""
    assert check_uv_sources.staged_problem('[tool.uv.sources]\naioloxone = { path = "../wt/aioloxone-main" }\n')


def test_no_aioloxone_source_passes() -> None:
    """A registry dependency (the post-PyPI future) is none of this hook's business."""
    assert check_uv_sources.staged_problem('[project]\nname = "x"\n') is None
    assert check_uv_sources.staged_problem('[tool.uv.sources]\nother = { path = "../other" }\n') is None


# --- the git wiring, on a scratch repository -------------------------------------------


def _stage_pyproject(repo: Path, source_path: str) -> None:
    (repo / "pyproject.toml").write_text(
        f'[project]\nname = "x"\n\n[tool.uv.sources]\naioloxone = {{ path = "{source_path}" }}\n',
        encoding="utf-8",
    )
    _git(repo, "add", "pyproject.toml")


def _run_hook(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)], cwd=repo, capture_output=True, text=True, check=False, env=_scrubbed_env()
    )


def test_staged_absolute_path_is_refused(tmp_path: Path) -> None:
    repo = tmp_path / "int"
    repo.mkdir()
    _git(repo, "init", "-q", "--initial-branch=main")
    _stage_pyproject(repo, "/home/dev/github/aioloxone")
    result = _run_hook(repo)
    assert result.returncode != 0
    assert "../aioloxone" in result.stderr
    assert "git restore" in result.stderr, "the refusal must say how to restore"


def test_staged_relative_path_passes(tmp_path: Path) -> None:
    repo = tmp_path / "int"
    repo.mkdir()
    _git(repo, "init", "-q", "--initial-branch=main")
    _stage_pyproject(repo, "../aioloxone")
    result = _run_hook(repo)
    assert result.returncode == 0, result.stderr


def test_pyproject_not_staged_passes(tmp_path: Path) -> None:
    """The hook fires from any commit; a commit without pyproject.toml is none of its business."""
    repo = tmp_path / "int"
    repo.mkdir()
    _git(repo, "init", "-q", "--initial-branch=main")
    (repo / "other.txt").write_text("hello\n", encoding="utf-8")
    _git(repo, "add", "other.txt")
    result = _run_hook(repo)
    assert result.returncode == 0, result.stderr
