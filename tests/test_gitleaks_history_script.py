"""``scripts/gitleaks_history.sh`` refuses a scan that read no commits (WP-G.3, J-12).

The ``gitleaks-history`` hook (``F.2-secrets-history.patch``) was the bare
``gitleaks git`` command and CI passed on its exit code alone, so a scan over
a shallow or empty checkout that logged "0 commits scanned." was green. The
script must fail unless the log proves at least one commit was scanned *and*
the repository really has commits, and pass gitleaks' own exit code
otherwise.

Every test drives the script against a scratch git repository under
``tmp_path`` with a fake ``gitleaks`` shim first on ``PATH``. The scratch
environment scrubs ``GIT_*`` from the host so an ambient ``GIT_DIR`` or hook
context cannot leak in. Non-vacuity (deleting the count check makes the
zero-commit case pass) is recorded in the commit body and
``docs/rework/reports/WP-G.3.md``.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "gitleaks_history.sh"
# Absolute paths so the subprocess calls name their program explicitly; PATH
# is still what decides which gitleaks the script under test finds (the shim).
_GIT = shutil.which("git") or "git"
_BASH = shutil.which("bash") or "bash"

# Deterministic scratch identity; never inherited from the developer's config.
_IDENTITY = {
    "GIT_AUTHOR_NAME": "WP-G.3 Test",
    "GIT_AUTHOR_EMAIL": "wp-g3@example.invalid",
    "GIT_COMMITTER_NAME": "WP-G.3 Test",
    "GIT_COMMITTER_EMAIL": "wp-g3@example.invalid",
}


def _scrubbed_env(**extra: str) -> dict[str, str]:
    """The host environment minus any ``GIT_*`` (a test must not inherit a repo context)."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    # Isolate from the developer's git config too, then layer the extras.
    env |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull, **_IDENTITY, **extra}
    return env


def _git(repo: Path, *args: str) -> None:
    subprocess.run([_GIT, *args], cwd=repo, check=True, capture_output=True, text=True, env=_scrubbed_env())


def _make_repo(path: Path, commits: int) -> Path:
    """A scratch repository with ``commits`` commits (0 is a valid, telling state)."""
    path.mkdir()
    _git(path, "init", "-q", "--initial-branch=main")
    for index in range(commits):
        (path / f"file-{index}.txt").write_text(f"commit {index}\n", encoding="utf-8")
        _git(path, "add", "-A")
        _git(path, "commit", "-q", "-m", f"commit {index}")
    return path


def _gitleaks_shim(tmp_path: Path, log_line: str, exit_code: int, record_args: Path | None = None) -> Path:
    """A fake ``gitleaks`` that logs ``log_line`` (gitleaks logs to stderr) and exits ``exit_code``."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    record = f'printf "%s\\n" "$@" > {shlex.quote(str(record_args))}\n' if record_args is not None else ""
    shim = bin_dir / "gitleaks"
    shim.write_text(
        f"#!/bin/sh\n{record}printf '%s\\n' {shlex.quote(log_line)} >&2\nexit {exit_code}\n", encoding="utf-8"
    )
    shim.chmod(0o755)
    return bin_dir


def _run_script(repo: Path, shim_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = _scrubbed_env(PATH=f"{shim_dir}{os.pathsep}{os.environ['PATH']}")
    return subprocess.run([_BASH, str(SCRIPT), *args], cwd=repo, capture_output=True, text=True, check=False, env=env)


def test_zero_commits_scanned_fails_even_with_exit_zero(tmp_path: Path) -> None:
    """The J-12 defect: gitleaks exits 0 but scanned nothing - the hook must not be green.

    Non-vacuity: deleting the count check from the script makes this fail
    (returncode 0), recorded in the WP-G.3 report.
    """
    repo = _make_repo(tmp_path / "repo", commits=1)
    result = _run_script(repo, _gitleaks_shim(tmp_path, "0 commits scanned.", 0))
    assert result.returncode != 0
    assert "commits scanned" in result.stderr


def test_commits_scanned_with_exit_zero_passes(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path / "repo", commits=3)
    result = _run_script(repo, _gitleaks_shim(tmp_path, "3 commits scanned.", 0))
    assert result.returncode == 0, result.stderr
    assert "3 commits scanned." in result.stdout, "the gitleaks log must stay visible"


def test_gitleaks_exit_code_passes_through(tmp_path: Path) -> None:
    """A real finding stays red: the script only adds the empty-scan guard."""
    repo = _make_repo(tmp_path / "repo", commits=2)
    result = _run_script(repo, _gitleaks_shim(tmp_path, "2 commits scanned.", 1))
    assert result.returncode == 1


def test_exit_two_passes_through_when_scan_had_work(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path / "repo", commits=1)
    result = _run_script(repo, _gitleaks_shim(tmp_path, "2 commits scanned. 1 error occurred", 2))
    assert result.returncode == 2


def test_repository_without_commits_fails(tmp_path: Path) -> None:
    """A shim cannot talk its way past the second floor: rev-list must see a commit."""
    repo = _make_repo(tmp_path / "repo", commits=0)
    result = _run_script(repo, _gitleaks_shim(tmp_path, "3 commits scanned.", 0))
    assert result.returncode != 0
    assert "rev-list" in result.stderr


def test_gitleaks_contract_and_pass_through_args(tmp_path: Path) -> None:
    """The hook keeps the config, redaction and banner flags; callers can add more."""
    repo = _make_repo(tmp_path / "repo", commits=1)
    seen = tmp_path / "args.txt"
    result = _run_script(repo, _gitleaks_shim(tmp_path, "1 commits scanned.", 0, record_args=seen), "--log-opts=--all")
    assert result.returncode == 0, result.stderr
    argv = seen.read_text(encoding="utf-8").split()
    assert argv[:5] == ["git", "--config", ".gitleaks.toml", "--redact", "--no-banner"]
    assert "--log-opts=--all" in argv
