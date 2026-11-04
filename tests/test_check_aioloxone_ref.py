"""``scripts/check-aioloxone-ref.sh --path`` checks a named checkout (WP-G.2, J-4).

A ``PYTHONPATH`` floor run imports a checkout nothing installed points at, so
the ref check cannot resolve it through the venv: ``--path`` names the
checkout and the script compares its HEAD against the expected ref in the
library's main checkout, like the venv path already does. Finding J-4: the
floor runners pointed at ``~/github/aioloxone/src`` (a WIP checkout) and
``~/github/wt/aioloxone-main/src`` (196 commits behind) with nothing ever
ref-checking either.

Every test drives the script against scratch git repositories under
``tmp_path`` - never the real checkouts - with a scratch ``AIOLOXONE_REPO_DIR``
so the real library checkout never enters the comparison, and with ``GIT_*``
scrubbed from the environment. Non-vacuity (the pre-``--path`` script ignores
the flag, resolves the developer's own venv and fails every case) is recorded
in the commit body and ``docs/rework/reports/WP-G.2.md``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "check-aioloxone-ref.sh"
_GIT = shutil.which("git") or "git"
_BASH = shutil.which("bash") or "bash"

_IDENTITY = {
    "GIT_AUTHOR_NAME": "WP-G.2 Test",
    "GIT_AUTHOR_EMAIL": "wp-g2@example.invalid",
    "GIT_COMMITTER_NAME": "WP-G.2 Test",
    "GIT_COMMITTER_EMAIL": "wp-G.2@example.invalid",
}


def _scrubbed_env(**extra: str) -> dict[str, str]:
    """The host environment minus any ``GIT_*`` (a test must not inherit a repo context)."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, **_IDENTITY, **extra}
    return env


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run([_GIT, *args], cwd=repo, check=True, capture_output=True, text=True, env=_scrubbed_env())
    return result.stdout.strip()


def _make_library(tmp_path: Path, commits: int) -> Path:
    """The stand-in for ``~/github/aioloxone``: a scratch repository with ``commits`` commits."""
    repo = tmp_path / "aioloxone-expected"
    repo.mkdir()
    _git(repo, "init", "-q", "--initial-branch=main")
    for index in range(commits):
        (repo / f"file-{index}.txt").write_text(f"commit {index}\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", f"commit {index}")
    return repo


def _clone(repo: Path, dest: Path) -> Path:
    _git(repo.parent, "clone", "-q", str(repo), str(dest))
    return dest


def _run(
    tmp_path: Path, expected_repo: Path, *args: str, expected_ref: str | None = None
) -> subprocess.CompletedProcess[str]:
    env = _scrubbed_env(AIOLOXONE_REPO_DIR=str(expected_repo))
    if expected_ref is not None:
        env["AIOLOXONE_EXPECTED_REF"] = expected_ref
    return subprocess.run(
        [_BASH, str(SCRIPT), *args], cwd=tmp_path, capture_output=True, text=True, check=False, env=env
    )


def test_path_at_the_tip_exits_zero(tmp_path: Path) -> None:
    expected = _make_library(tmp_path, commits=2)
    checkout = _clone(expected, tmp_path / "wt" / "aioloxone")
    result = _run(tmp_path, expected, "--path", str(checkout))
    assert result.returncode == 0, result.stderr
    assert "OK:" in result.stdout


def test_path_one_commit_behind_exits_one_and_names_both_shas(tmp_path: Path) -> None:
    expected = _make_library(tmp_path, commits=2)
    checkout = _clone(expected, tmp_path / "wt" / "aioloxone")
    wanted = _git(expected, "rev-parse", "HEAD")
    _git(checkout, "reset", "--hard", "-q", "HEAD~1")
    actual = _git(checkout, "rev-parse", "HEAD")
    result = _run(tmp_path, expected, "--path", str(checkout))
    assert result.returncode == 1
    assert actual in result.stderr
    assert wanted in result.stderr


def test_path_missing_checkout_exits_two(tmp_path: Path) -> None:
    expected = _make_library(tmp_path, commits=1)
    result = _run(tmp_path, expected, "--path", str(tmp_path / "does-not-exist" / "aioloxone"))
    assert result.returncode == 2
    assert "cannot locate" in result.stderr


def test_path_plain_directory_exits_two(tmp_path: Path) -> None:
    """A stale tarball extract is not a pin: a checkout-less directory is a usage error, not a mismatch."""
    expected = _make_library(tmp_path, commits=1)
    plain = tmp_path / "stale-export" / "aioloxone"
    plain.mkdir(parents=True)
    result = _run(tmp_path, expected, "--path", str(plain))
    assert result.returncode == 2
    assert "not a git checkout" in result.stderr


def test_path_honours_expected_ref_override(tmp_path: Path) -> None:
    """A release-tag pin: behind main but at the ref means green."""
    expected = _make_library(tmp_path, commits=2)
    _git(expected, "tag", "v0.1.0", "HEAD~1")
    checkout = _clone(expected, tmp_path / "wt" / "aioloxone")
    _git(checkout, "reset", "--hard", "-q", "HEAD~1")
    behind_main = _run(tmp_path, expected, "--path", str(checkout))
    assert behind_main.returncode == 1
    at_tag = _run(tmp_path, expected, "--path", str(checkout), expected_ref="v0.1.0")
    assert at_tag.returncode == 0, at_tag.stderr
