"""scripts/sync_from_core.py: core is the source of merged files (WP-P.21, core plan 1.1)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests.core_export_helpers import DOMAIN, default_map, load_script, make_core, make_repo

sync_script = load_script("sync_from_core")
exporter = load_script("export_core")


def _merged_repo(tmp_path: Path) -> tuple[Path, Path]:
    export_map = default_map()
    export_map["prs"][1]["merged"] = True
    root = make_repo(tmp_path / "repo", export_map=export_map)
    core = make_core(tmp_path / "core")
    export = exporter.build_export(root, 1)
    exporter.write_export(export, core, DOMAIN)
    return root, core


def _run(root: Path, core: Path, *args: str) -> int:
    return int(sync_script.main(["--core", str(core), "--repo-root", str(root), *args]))


def _core_file(core: Path, name: str) -> Path:
    return core / "homeassistant" / "components" / DOMAIN / name


def _repo_file(root: Path, name: str) -> Path:
    return root / "integration" / DOMAIN / name


def test_nothing_merged_nothing_to_do(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """No row is merged: the script says so and touches nothing."""
    root = make_repo(tmp_path / "repo")
    core = make_core(tmp_path / "core")
    assert _run(root, core) == 0
    assert "no row of the export map is merged" in capsys.readouterr().out
    assert not (root / sync_script.STATE_FILE).exists()


def test_refuses_a_directory_that_is_not_core(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Usage error, exit 2."""
    root = make_repo(tmp_path / "repo")
    (tmp_path / "x").mkdir()
    assert _run(root, tmp_path / "x") == 2
    assert "not a Home Assistant core checkout" in capsys.readouterr().err


def test_in_sync_after_export(tmp_path: Path) -> None:
    """Right after an export every merged file and every generated file is in sync."""
    root, core = _merged_repo(tmp_path)
    outcomes = {o.key: o.action for o in sync_script.sync(root, core, map_path=exporter.DEFAULT_MAP)}
    assert outcomes == {
        f"integration/{DOMAIN}/__init__.py": "in sync",
        f"integration/{DOMAIN}/const.py": "in sync",
        f"integration/{DOMAIN}/config_flow.py": "in sync",
        f"integration/{DOMAIN}/switch.py": "in sync",
        f"tests_core/{DOMAIN}/__init__.py": "in sync",
        f"tests_core/{DOMAIN}/test_init.py": "in sync",
        "generated manifest.json": "in sync",
        "generated strings.json": "in sync",
        "generated icons.json": "in sync",
        "generated quality_scale.yaml": "in sync",
    }


def test_no_base_refuses_until_init_base(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A core change without a recorded base is refused; --init-base records today's files."""
    root, core = _merged_repo(tmp_path)
    _core_file(core, "const.py").write_text('"""Constants, edited in review."""\n', encoding="utf-8")
    before = _repo_file(root, "const.py").read_text(encoding="utf-8")
    assert _run(root, core, "--apply") == 1
    assert f"refused: no base recorded (run --init-base once the PR merges): integration/{DOMAIN}/const.py" in (
        capsys.readouterr().out
    )
    assert _repo_file(root, "const.py").read_text(encoding="utf-8") == before
    assert _run(root, core, "--init-base") == 0
    state = json.loads((root / sync_script.STATE_FILE).read_text(encoding="utf-8"))["files"]
    assert set(state) >= {f"integration/{DOMAIN}/const.py", f"tests_core/{DOMAIN}/test_init.py"}


def test_core_change_is_a_dry_run_until_apply(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Core moved on and the repository did not: shown first, written with --apply, base follows."""
    root, core = _merged_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    capsys.readouterr()
    new = '"""Constants, edited in core."""\n\nDOMAIN = "loxone_miniserver"\nCONF_MODE = "mode"\n'
    _core_file(core, "const.py").write_text(new, encoding="utf-8")
    assert _run(root, core) == 0
    out = capsys.readouterr().out
    assert f"would update from core: integration/{DOMAIN}/const.py" in out
    assert '+"""Constants, edited in core."""' in out
    assert "dry run: nothing written" in out
    assert _repo_file(root, "const.py").read_text(encoding="utf-8") != new
    assert _run(root, core, "--apply") == 0
    assert "next: uv run --frozen python scripts/build_custom.py" in capsys.readouterr().out
    assert _repo_file(root, "const.py").read_text(encoding="utf-8") == new
    # the base moved: a second run sees nothing to do
    assert {o.action for o in sync_script.sync(root, core, map_path=exporter.DEFAULT_MAP)} == {"in sync"}


def test_local_edit_of_a_merged_file_is_never_overwritten(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Core plan 1.1: the script refuses to overwrite a merged file with a local edit, even with --apply."""
    root, core = _merged_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    local = '"""Switch, edited here after the merge."""\n'
    _repo_file(root, "switch.py").write_text(local, encoding="utf-8")
    _core_file(core, "switch.py").write_text('"""Switch, edited in core."""\n', encoding="utf-8")
    capsys.readouterr()
    assert _run(root, core, "--apply") == 1
    out = capsys.readouterr().out
    assert (
        f"refused: local edit of a merged file (send it to core first, or revert it): integration/{DOMAIN}/switch.py"
        in out
    )
    assert _repo_file(root, "switch.py").read_text(encoding="utf-8") == local


def test_missing_in_core_is_refused(tmp_path: Path) -> None:
    """A merged row whose file core lacks (renamed or removed upstream) needs a human."""
    root, core = _merged_repo(tmp_path)
    (core / "tests" / "components" / DOMAIN / "test_init.py").unlink()
    outcomes = {o.key: o.action for o in sync_script.sync(root, core, map_path=exporter.DEFAULT_MAP)}
    assert outcomes[f"tests_core/{DOMAIN}/test_init.py"].startswith("refused: missing in core")


def test_missing_in_repository_is_refused(tmp_path: Path) -> None:
    """A merged file deleted here is not silently recreated."""
    root, core = _merged_repo(tmp_path)
    (root / "tests_core" / DOMAIN / "test_init.py").unlink()
    outcomes = {o.key: o.action for o in sync_script.sync(root, core, map_path=exporter.DEFAULT_MAP)}
    assert outcomes[f"tests_core/{DOMAIN}/test_init.py"] == "refused: missing in this repository"


def test_generated_files_are_diffed_never_written(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A reviewer's change to strings.json in core is shown; the source must be reconciled by hand."""
    root, core = _merged_repo(tmp_path)
    strings_path = _core_file(core, "strings.json")
    strings = json.loads(strings_path.read_text(encoding="utf-8"))
    strings["config"]["step"]["user"]["title"] = "Add a Miniserver"
    strings_path.write_text(json.dumps(strings, indent=2) + "\n", encoding="utf-8")
    source_before = _repo_file(root, "strings.json").read_bytes()
    assert _run(root, core, "--apply") == 0
    out = capsys.readouterr().out
    assert "differs: reconcile the source by hand (never written): generated strings.json" in out
    assert '-        "title": "Add",' in out
    assert '+        "title": "Add a Miniserver",' in out
    assert _repo_file(root, "strings.json").read_bytes() == source_before


def test_generated_files_not_compared_when_the_export_fails(tmp_path: Path) -> None:
    """If today's tree cannot be exported for the merged PR, the script says so instead of guessing."""
    root, core = _merged_repo(tmp_path)
    _repo_file(root, "switch.py").write_text('"""Switch."""\n\nfrom .compat import x\n', encoding="utf-8")
    outcomes = {o.key: o.action for o in sync_script.sync(root, core, map_path=exporter.DEFAULT_MAP)}
    assert outcomes["generated files"].startswith("not compared: export of PR 1 fails (switch.py:3: custom-only")


def test_binary_diff_is_named_not_printed(tmp_path: Path) -> None:
    """A non-text merged file produces a one-line note instead of a garbled diff."""
    assert sync_script.unified_diff(b"\xff\x00", b"\xfe", "a/x", "b/x") == "binary files a/x and b/x differ\n"


def test_init_base_never_discards_a_recorded_local_edit(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Review item 3: re-initialising over a local edit is refused, says what would be lost, and keeps the edit."""
    root, core = _merged_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    state_before = (root / sync_script.STATE_FILE).read_text(encoding="utf-8")
    local = '"""Switch, edited here after the merge."""\n'
    _repo_file(root, "switch.py").write_text(local, encoding="utf-8")
    _core_file(core, "switch.py").write_text('"""Switch, edited in core."""\n', encoding="utf-8")
    capsys.readouterr()
    assert _run(root, core, "--init-base") == 1
    out = capsys.readouterr().out
    assert f"refused: base kept, integration/{DOMAIN}/switch.py has a local edit since its base" in out
    assert '+"""Switch, edited here after the merge."""' in out  # the edit a later --apply would discard
    assert (root / sync_script.STATE_FILE).read_text(encoding="utf-8") == state_before
    # the review's sequence: the next --apply still refuses, and the edit survives
    assert _run(root, core, "--apply") == 1
    assert _repo_file(root, "switch.py").read_text(encoding="utf-8") == local


def test_init_base_force_rebases_on_purpose(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """--force-base records the edited file as the new base, naming each file it re-based."""
    root, core = _merged_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    _repo_file(root, "switch.py").write_text('"""Switch, sent to core and merged there."""\n', encoding="utf-8")
    capsys.readouterr()
    assert _run(root, core, "--init-base", "--force-base") == 0
    assert f"base replaced (--force-base): integration/{DOMAIN}/switch.py" in capsys.readouterr().out
    assert _run(root, core, "--init-base") == 0
    assert "base kept (unchanged)" in capsys.readouterr().out


def test_force_base_needs_init_base(tmp_path: Path) -> None:
    """--force-base alone is a usage error."""
    root, core = _merged_repo(tmp_path)
    with pytest.raises(SystemExit) as err:
        _run(root, core, "--force-base")
    assert err.value.code == 2
