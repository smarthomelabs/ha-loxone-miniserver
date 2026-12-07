"""scripts/core_test.sh: core's checks on an exported tree (WP-P.21).

The script runs against a real core checkout in the package report; here it runs
against a fake checkout, with a fake ``uv`` on PATH that records its arguments,
so the tests pin argument handling, the version guard, the offline venv recipe
and the exit codes without touching the network or a real core tree.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from tests.core_export_helpers import DOMAIN, REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "core_test.sh"
BASH = shutil.which("bash") or "/bin/bash"
REPO_PIN = re.search(r'"pytest-homeassistant==([^"]+)"', (REPO_ROOT / "pyproject.toml").read_text()).group(1)  # type: ignore[union-attr]

FAKE_UV = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_UV_LOG"
if [[ "$1" == "venv" && -n "${FAKE_UV_FAIL_VENV:-}" ]]; then
    echo "error: no interpreter for 3.14" >&2
    exit 1
fi
if [[ "$1 $2" == "pip install" && -n "${FAKE_UV_FAIL:-}" ]]; then
    echo "${FAKE_UV_MESSAGE:-Because pylint==4.1.3 needs to be downloaded from a registry}" >&2
    exit 1
fi
exit 0
"""


def _core(tmp_path: Path, version: str = REPO_PIN, *, component: bool = True) -> Path:
    core = tmp_path / "core"
    major, minor, patch = version.split(".")
    (core / "homeassistant" / "components").mkdir(parents=True)
    (core / "script" / "hassfest").mkdir(parents=True)
    (core / "homeassistant" / "__init__.py").write_text('"""Fake core."""\n', encoding="utf-8")
    (core / "homeassistant" / "components" / "__init__.py").write_text("", encoding="utf-8")
    (core / "homeassistant" / "const.py").write_text(
        f'MAJOR_VERSION: Final = {major}\nMINOR_VERSION: Final = {minor}\nPATCH_VERSION: Final = "{patch}"\n',
        encoding="utf-8",
    )
    (core / "requirements_test.txt").write_text(
        "tqdm==4.70.1\npylint==4.1.3\nastroid==4.3.4\npylint-per-file-ignores==4.0.0\n"
        "pytest-cov==7.1.0\npytest-unordered==0.8.0\npytest-timeout==2.4.0\n",
        encoding="utf-8",
    )
    (core / "requirements_test_pre_commit.txt").write_text("ruff==0.17.3\n", encoding="utf-8")
    (core / "homeassistant" / "package_constraints.txt").write_text(
        "PyTurboJPEG==1.8.3\nnumpy==2.3.2\n", encoding="utf-8"
    )
    if component:
        package = core / "homeassistant" / "components" / DOMAIN
        package.mkdir()
        (package / "manifest.json").write_text(json.dumps({"requirements": ["aioloxone==0.2.0"]}), encoding="utf-8")
        (package / "__init__.py").write_text('"""Exported."""\n', encoding="utf-8")
        (package / "const.py").write_text('DOMAIN = "loxone_miniserver"\n', encoding="utf-8")
    return core


def _venv(core: Path) -> None:
    bin_dir = core / ".venv-loxone" / "bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "python").symlink_to(sys.executable)


def _run(
    tmp_path: Path, *args: str, fail_uv: bool = False, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir(exist_ok=True)
    uv = fake_bin / "uv"
    uv.write_text(FAKE_UV, encoding="utf-8")
    uv.chmod(0o755)
    env = {**os.environ, "PATH": f"{fake_bin}:{os.environ['PATH']}", "FAKE_UV_LOG": str(tmp_path / "uv.log")}
    env.pop("FAKE_UV_FAIL", None)
    if fail_uv:
        env["FAKE_UV_FAIL"] = "1"
    env.update(extra_env or {})
    return subprocess.run([BASH, str(SCRIPT), *args], capture_output=True, text=True, env=env, check=False)


def _uv_calls(tmp_path: Path) -> list[str]:
    return (tmp_path / "uv.log").read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        pytest.param([], "no step given", id="no-step"),
        pytest.param(["frobnicate"], "unknown argument: frobnicate", id="unknown"),
        pytest.param(["venv", "pytest"], "one step at a time", id="two-steps"),
    ],
)
def test_usage_errors_exit_2(tmp_path: Path, args: list[str], message: str) -> None:
    """Bad arguments are a usage error, never a silent default."""
    result = _run(tmp_path, "--core", str(_core(tmp_path)), *args)
    assert result.returncode == 2
    assert message in result.stderr


def test_help_prints_the_venv_recipe(tmp_path: Path) -> None:
    """--help documents how the venv is built."""
    result = _run(tmp_path, "--help")
    assert result.returncode == 0
    assert "pytest-homeassistant[bluetooth]==<core version>" in result.stdout


def test_not_a_core_checkout(tmp_path: Path) -> None:
    """The script refuses a directory that is not core."""
    result = _run(tmp_path, "--core", str(tmp_path), "import")
    assert result.returncode == 2
    assert "is not a Home Assistant core checkout" in result.stderr


def test_core_version_must_match_the_repository_pin(tmp_path: Path) -> None:
    """A checkout of another release fails unless --any-ha says otherwise."""
    core = _core(tmp_path, "2026.10.4")
    result = _run(tmp_path, "--core", str(core), "venv")
    assert result.returncode == 2
    assert f"core checkout is 2026.10.4 but this repository pins pytest-homeassistant=={REPO_PIN}" in result.stderr
    assert _run(tmp_path, "--core", str(core), "--any-ha", "venv").returncode == 0


def test_venv_recipe_is_offline_and_pinned_by_core(tmp_path: Path) -> None:
    """The venv step: offline, core's pins, the plugin at the core version, the manifest requirement."""
    core = _core(tmp_path)
    result = _run(tmp_path, "--core", str(core), "venv")
    assert result.returncode == 0, result.stderr
    venv_call, install_call = _uv_calls(tmp_path)
    assert venv_call == f"venv --offline --allow-existing --python 3.14 {core.resolve()}/.venv-loxone"
    assert install_call == (
        f"pip install --offline --python {core.resolve()}/.venv-loxone/bin/python "
        f"pytest-homeassistant[bluetooth]=={REPO_PIN} tqdm==4.70.1 ruff==0.17.3 pylint==4.1.3 astroid==4.3.4 "
        "pylint-per-file-ignores==4.0.0 pytest-cov==7.1.0 pytest-unordered==0.8.0 pytest-timeout==2.4.0 "
        "numpy==2.3.2 PyTurboJPEG==1.8.3 aioloxone==0.2.0"
    )


def test_venv_online_and_sibling_library(tmp_path: Path) -> None:
    """--online drops --offline; --aioloxone with a directory installs it editable."""
    core = _core(tmp_path)
    library = tmp_path / "aioloxone"
    library.mkdir()
    assert _run(tmp_path, "--core", str(core), "--online", "--aioloxone", str(library), "venv").returncode == 0
    install_call = _uv_calls(tmp_path)[1]
    assert "--offline" not in install_call
    assert install_call.endswith(f"PyTurboJPEG==1.8.3 -e {library}")


def test_venv_names_what_is_missing_offline(tmp_path: Path) -> None:
    """A package outside the uv cache: exit 3 and uv's own message naming it."""
    result = _run(tmp_path, "--core", str(_core(tmp_path)), "venv", fail_uv=True)
    assert result.returncode == 3
    assert "pylint==4.1.3 needs to be downloaded" in result.stderr
    assert "not in the uv cache" in result.stderr


def test_venv_needs_an_export_or_a_library(tmp_path: Path) -> None:
    """Without an exported manifest the requirement is unknown."""
    result = _run(tmp_path, "--core", str(_core(tmp_path, component=False)), "venv")
    assert result.returncode == 2
    assert "run export_core.py first" in result.stderr


def test_steps_need_the_venv(tmp_path: Path) -> None:
    """Every check step says to build the venv first."""
    result = _run(tmp_path, "--core", str(_core(tmp_path)), "hassfest")
    assert result.returncode == 2
    assert "run the venv step first" in result.stderr


def test_import_step_imports_from_the_checkout(tmp_path: Path) -> None:
    """The import step loads every exported module as homeassistant.components.<domain>.*."""
    core = _core(tmp_path)
    _venv(core)
    result = _run(tmp_path, "--core", str(core), "import")
    assert result.returncode == 0, result.stderr
    assert f"imported 2 modules of homeassistant.components.{DOMAIN}" in result.stdout


def test_import_step_fails_on_a_broken_module(tmp_path: Path) -> None:
    """A module that cannot import fails the step with exit 1."""
    core = _core(tmp_path)
    _venv(core)
    (core / "homeassistant" / "components" / DOMAIN / "switch.py").write_text("from .sensor import X\n", "utf-8")
    result = _run(tmp_path, "--core", str(core), "import")
    assert result.returncode == 1
    assert "ModuleNotFoundError" in result.stderr


def test_pytest_step_without_exported_tests_exits_4(tmp_path: Path) -> None:
    """No core tests exported: a distinct exit code, not a green run."""
    core = _core(tmp_path)
    _venv(core)
    result = _run(tmp_path, "--core", str(core), "pytest")
    assert result.returncode == 4
    assert f"no core tests at tests/components/{DOMAIN}" in result.stderr


# --- P.21b: setup failures exit with the right code class (review item 7) ----------------------------------


def test_invalid_manifest_is_a_setup_error_before_any_install(tmp_path: Path) -> None:
    """A manifest that does not parse exits 2 and never reaches uv pip install."""
    core = _core(tmp_path)
    (core / "homeassistant" / "components" / DOMAIN / "manifest.json").write_text("{not json", encoding="utf-8")
    result = _run(tmp_path, "--core", str(core), "venv")
    assert result.returncode == 2, result.stderr
    assert "cannot read the requirements" in result.stderr
    calls = _uv_calls(tmp_path) if (tmp_path / "uv.log").exists() else []
    assert not [call for call in calls if call.startswith("pip install")]


@pytest.mark.parametrize("option", ["--core", "--venv", "--aioloxone"])
def test_option_without_operand_is_a_usage_error(tmp_path: Path, option: str) -> None:
    """A trailing option that needs a value exits 2 with a usage message, not 1 from set -u."""
    result = _run(tmp_path, "venv", option)
    assert result.returncode == 2
    assert f"{option} needs a value" in result.stderr


def test_online_install_failure_is_a_setup_error_not_a_cache_miss(tmp_path: Path) -> None:
    """Exit 3 means 'not available offline'; an online failure is a setup error (2) and says so."""
    result = _run(tmp_path, "--core", str(_core(tmp_path)), "--online", "venv", fail_uv=True)
    assert result.returncode == 2
    assert "uv cache" not in result.stderr
    assert "the venv cannot be built" in result.stderr


def test_offline_failure_without_a_download_is_a_setup_error(tmp_path: Path) -> None:
    """Offline, only uv's 'needs to be downloaded' is a cache miss; a resolver conflict is exit 2."""
    result = _run(
        tmp_path,
        "--core",
        str(_core(tmp_path)),
        "venv",
        fail_uv=True,
        extra_env={"FAKE_UV_MESSAGE": "Because foo==1 depends on bar<1 and bar==2 is required, no solution"},
    )
    assert result.returncode == 2
    assert "uv cache" not in result.stderr


def test_venv_creation_failure_is_a_setup_error(tmp_path: Path) -> None:
    """uv venv failing is a setup error (2), not set -e's raw status."""
    result = _run(tmp_path, "--core", str(_core(tmp_path)), "venv", extra_env={"FAKE_UV_FAIL_VENV": "1"})
    assert result.returncode == 2
    assert "cannot create the venv" in result.stderr
