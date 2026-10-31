"""Tests for scripts/check_coverage.py on synthetic coverage.json files (WP-B.2).

Every threshold case the package names: 94.96 % fails and 95.01 % passes
(not rounded, R7 §5.1 "a rounded 95 % can be 94.7 %"), exactly 95.00 % fails
(at or below), and ``config_flow.py`` at 99 % fails once its rule is done.
The gate's own gating (todo rule -> print and exit 0) is the other half.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from scripts.check_coverage import main

PACKAGE = "custom_components/loxone_miniserver/"
ALL_DONE = ["test-coverage", "config-flow-test-coverage", "diagnostics"]


def _coverage(tmp_path: Path, per_file: dict[str, float]) -> Path:
    files: dict[str, Any] = {
        f"{PACKAGE}{name}": {
            "summary": {
                "percent_covered": percent,
                "num_statements": 100,
                "covered_lines": round(percent),
                "missing_lines": 100 - round(percent),
            }
        }
        for name, percent in per_file.items()
    }
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps({"files": files}), encoding="utf-8")
    return path


def _rules(tmp_path: Path, statuses: dict[str, str]) -> Path:
    path = tmp_path / "quality_scale.yaml"
    path.write_text(yaml.safe_dump({"rules": statuses}), encoding="utf-8")
    return path


def _run(tmp_path: Path, per_file: dict[str, float], statuses: dict[str, str]) -> int:
    return main([str(_coverage(tmp_path, per_file)), "--rules", str(_rules(tmp_path, statuses))])


def test_per_module_gate_is_gated_off_until_done(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = _run(tmp_path, {"sensor.py": 94.96}, {"test-coverage": "todo"})
    assert code == 0
    assert "gated off" in capsys.readouterr().out


def test_per_module_fails_at_94_96_and_passes_at_95_01(tmp_path: Path) -> None:
    assert _run(tmp_path, {"sensor.py": 94.96}, dict.fromkeys(ALL_DONE, "done")) == 1
    assert _run(tmp_path, {"sensor.py": 95.01}, dict.fromkeys(ALL_DONE, "done")) == 0


def test_per_module_fails_at_exactly_95(tmp_path: Path) -> None:
    # "at or below 95.0 %" - the threshold is exclusive, not rounded.
    assert _run(tmp_path, {"sensor.py": 95.0}, dict.fromkeys(ALL_DONE, "done")) == 1


def test_flow_file_at_99_fails_once_its_rule_is_done(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(tmp_path, {"config_flow.py": 99.0}, {"test-coverage": "todo"}) == 0
    assert "config_flow.py: todo" in capsys.readouterr().out
    capsys.readouterr()
    assert _run(tmp_path, {"config_flow.py": 99.0}, dict.fromkeys(ALL_DONE, "done")) == 1
    assert "needs 100 %" in capsys.readouterr().out


def test_missing_100_percent_file_is_not_enforced(tmp_path: Path) -> None:
    # takeover/flow.py only exists with WP-C.2; a done rule cannot demand it earlier.
    assert _run(tmp_path, {"config_flow.py": 100.0}, dict.fromkeys(ALL_DONE, "done")) == 0


def test_diagnostics_has_its_own_rule_gate(tmp_path: Path) -> None:
    flows_done_no_diag = {"test-coverage": "done", "config-flow-test-coverage": "done"}
    assert _run(tmp_path, {"diagnostics.py": 99.5}, flows_done_no_diag) == 0
    assert _run(tmp_path, {"diagnostics.py": 99.5}, dict.fromkeys(ALL_DONE, "done")) == 1


def test_empty_report_fails(tmp_path: Path) -> None:
    assert main([str(_coverage(tmp_path, {})), "--rules", str(_rules(tmp_path, {}))]) == 1


def test_files_without_statements_are_skipped(tmp_path: Path) -> None:
    path = _coverage(tmp_path, {"__init__.py": 0.0})
    data: dict[str, Any] = json.loads(path.read_text())
    data["files"][f"{PACKAGE}__init__.py"]["summary"]["num_statements"] = 0
    path.write_text(json.dumps(data))
    assert main([str(path), "--rules", str(_rules(tmp_path, dict.fromkeys(ALL_DONE, "done")))]) == 0


def test_report_never_fails(tmp_path: Path) -> None:
    code = main(
        [
            str(_coverage(tmp_path, {"sensor.py": 12.0})),
            "--rules",
            str(_rules(tmp_path, dict.fromkeys(ALL_DONE, "done"))),
            "--report",
        ]
    )
    assert code == 0


def test_missing_file_exits_one(tmp_path: Path) -> None:
    assert main([str(tmp_path / "nope.json"), "--rules", str(_rules(tmp_path, {}))]) == 1
