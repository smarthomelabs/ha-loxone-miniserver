"""scripts/sync_from_core.py: core is the source of merged files (WP-P.21, core plan 1.1)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from tests.core_export_helpers import DOMAIN, REPO_ROOT, default_map, load_script, make_core, make_repo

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
        f"integration/{DOMAIN}/config_flow.py": "in sync",
        f"integration/{DOMAIN}/switch.py": "in sync",
        f"tests_core/{DOMAIN}/__init__.py": "in sync",
        f"tests_core/{DOMAIN}/test_init.py": "in sync",
        # the exporter rewrites const.py for a partial file set, so it is compared like a generated file
        "cut const.py": "in sync",
        "generated manifest.json": "in sync",
        "generated strings.json": "in sync",
        "generated icons.json": "in sync",
        "generated quality_scale.yaml": "in sync",
    }


def test_no_base_refuses_until_init_base(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A core change without a recorded base is refused; --init-base records today's files."""
    root, core = _merged_repo(tmp_path)
    _core_file(core, "switch.py").write_text('"""Switch, edited in review."""\n', encoding="utf-8")
    before = _repo_file(root, "switch.py").read_text(encoding="utf-8")
    assert _run(root, core, "--apply") == 1
    assert f"refused: no base recorded (run --init-base once the PR merges): integration/{DOMAIN}/switch.py" in (
        capsys.readouterr().out
    )
    assert _repo_file(root, "switch.py").read_text(encoding="utf-8") == before
    assert _run(root, core, "--init-base") == 0
    state = json.loads((root / sync_script.STATE_FILE).read_text(encoding="utf-8"))["files"]
    assert set(state) >= {f"integration/{DOMAIN}/switch.py", f"tests_core/{DOMAIN}/test_init.py"}


def test_core_change_is_a_dry_run_until_apply(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Core moved on and the repository did not: shown first, written with --apply, base follows."""
    root, core = _merged_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    capsys.readouterr()
    new = '"""Init, edited in core."""\n'
    _core_file(core, "__init__.py").write_text(new, encoding="utf-8")
    assert _run(root, core) == 0
    out = capsys.readouterr().out
    assert f"would update from core: integration/{DOMAIN}/__init__.py" in out
    assert '+"""Init, edited in core."""' in out
    assert "dry run: nothing written" in out
    assert _repo_file(root, "__init__.py").read_text(encoding="utf-8") != new
    assert _run(root, core, "--apply") == 0
    assert "next: uv run --frozen python scripts/build_custom.py" in capsys.readouterr().out
    assert _repo_file(root, "__init__.py").read_text(encoding="utf-8") == new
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


# --- P.21c: the files the exporter cuts for a partial file set ---------------------------------------


def test_a_cut_file_is_diffed_never_written(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Part A1: a merged const.py is not verbatim here; core's version is shown and the source is edited by hand."""
    root, core = _merged_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    capsys.readouterr()
    edited = (
        _core_file(core, "const.py")
        .read_text(encoding="utf-8")
        .replace(
            "(ha_const.Platform.SWITCH,)",
            "(\n    ha_const.Platform.SWITCH,\n    ha_const.Platform.SENSOR,\n)",
        )
    )
    _core_file(core, "const.py").write_text(edited, encoding="utf-8")
    before = _repo_file(root, "const.py").read_bytes()
    assert _run(root, core, "--apply") == 0
    out = capsys.readouterr().out
    assert "differs: reconcile the source by hand (never written): cut const.py" in out
    assert "+    ha_const.Platform.SENSOR," in out
    assert _repo_file(root, "const.py").read_bytes() == before
    assert "refused" not in out  # a base is no business of a file core is not the source of


def test_a_marked_module_is_a_cut_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Part A2: a module with a `# feature:` marker is the exporter's file too, not core's."""
    export_map = default_map()
    export_map["prs"][1]["merged"] = True
    export_map["prs"][1]["files"].append("auto.py")
    export_map["prs"][2]["files"] = ["sensor.py", "late.py"]
    root = make_repo(
        tmp_path / "repo",
        export_map=export_map,
        files={
            "auto.py": '"""Auto."""\n\nfrom .late import Thing  # feature: late\n\n\nVALUE = 1\n',
            "late.py": '"""Late."""\n\nThing = int\n',
        },
    )
    assert "auto.py" in sync_script.export_core.scheduled_files(
        root, sync_script.export_core.load_map(root / exporter.DEFAULT_MAP)
    )
    core = make_core(tmp_path / "core")
    exporter.write_export(exporter.build_export(root, 1), core, DOMAIN)
    outcomes = {o.key: o.action for o in sync_script.sync(root, core, map_path=exporter.DEFAULT_MAP)}
    assert outcomes["cut auto.py"] == "in sync"
    assert f"integration/{DOMAIN}/auto.py" not in outcomes


# --- P.21e: the exporter's own files on the real tree, and the restyle every export carries ------------


def test_the_real_tree_reaches_every_marked_module() -> None:
    """Blocker 1: a `# feature:` marker makes a file the exporter's wherever it sits, not only on the last line."""
    names = sync_script.export_core.scheduled_files(
        REPO_ROOT, sync_script.export_core.load_map(REPO_ROOT / exporter.DEFAULT_MAP)
    )
    # runtime.py carries seven markers, none of them on the file's last line
    assert {"config_flow.py", "const.py", "runtime.py"} <= names


#: A merged switch.py the exporter restyles: this repository sorts ``homeassistant``
#: third-party (one import block), core sorts it first-party (a blank line before it).
_RESTYLED_SWITCH = '''"Switch."

from aioloxone.controls.inputs import Switch
from homeassistant.components.switch import SwitchEntity


class Pulse(SwitchEntity):
    """Entity."""

    _attr_translation_key = "pulse"
'''


def _tree(root: Path) -> dict[str, bytes]:
    """Every file under ``root``, by relative path."""
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def _restyled_repo(tmp_path: Path) -> tuple[Path, Path]:
    """A merged repository whose switch.py the exporter restyles for core's isort sections."""
    export_map = default_map()
    del export_map["computed_translation_keys"]  # the restyled switch.py declares no computed key
    export_map["prs"][1]["merged"] = True
    root = make_repo(tmp_path / "repo", export_map=export_map, files={"switch.py": _RESTYLED_SWITCH})
    core = make_core(tmp_path / "core")
    export = exporter.build_export(root, 1)
    assert export.component["switch.py"] != _RESTYLED_SWITCH.encode()
    exporter.write_export(export, core, DOMAIN)
    return root, core


def test_a_dry_run_after_the_export_finds_nothing_to_update(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Blocker 2: the exporter restyles every Python file, so the comparison needs the same bytes."""
    root, core = _restyled_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    capsys.readouterr()
    assert _run(root, core) == 0
    out = capsys.readouterr().out
    assert "would update" not in out
    assert f"in sync: integration/{DOMAIN}/switch.py" in out


def test_the_round_trip_leaves_the_integration_tree_byte_identical(tmp_path: Path) -> None:
    """Blocker 2: --apply writes only what the exporter passes through, so a round trip changes nothing."""
    root, core = _restyled_repo(tmp_path)
    assert _run(root, core, "--init-base") == 0
    before = _tree(root / "integration" / DOMAIN)
    assert _run(root, core, "--apply") == 0
    assert _tree(root / "integration" / DOMAIN) == before
    imports = subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--select",
            "I",
            "--no-cache",
            f"--config={REPO_ROOT / 'pyproject.toml'}",
            str(root / "integration"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert imports.returncode == 0, imports.stdout + imports.stderr
