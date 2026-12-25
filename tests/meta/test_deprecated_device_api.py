"""No call into the device registry passes ``remove_config_entry_id`` (WP-P.25).

Home Assistant deprecates the keyword on ``async_update_device`` for removal in
2027.8 and logs a warning for every call on 2026.12. A device of this
integration belongs to exactly one config entry, so dropping that entry is
removing the device: :meth:`DeviceRegistry.async_remove_device`, which both the
pinned 2026.11 and core dev offer. The scan reads the source trees, not the
generated copy, and looks at call keywords, so a comment naming the old keyword
does not trip it.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_TREES = (REPO_ROOT / "integration" / "loxone_miniserver", REPO_ROOT / "custom" / "overlay")
DEPRECATED_KEYWORD = "remove_config_entry_id"


def _calls_with_keyword(path: Path, keyword: str) -> list[int]:
    """Return the line numbers of calls in ``path`` that pass ``keyword``."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and any(item.arg == keyword for item in node.keywords)
    ]


def test_the_scan_finds_the_keyword_when_it_is_there(tmp_path: Path) -> None:
    """The scan itself is not vacuous: a call that passes the keyword is reported."""
    probe = tmp_path / "probe.py"
    probe.write_text("registry.async_update_device(device_id, remove_config_entry_id=entry_id)\n", encoding="utf-8")
    assert _calls_with_keyword(probe, DEPRECATED_KEYWORD) == [1]


@pytest.mark.parametrize("tree", SOURCE_TREES, ids=lambda tree: tree.relative_to(REPO_ROOT).as_posix())
def test_no_source_passes_remove_config_entry_id(tree: Path) -> None:
    """Every device removal goes through ``async_remove_device``, never the deprecated keyword."""
    assert tree.is_dir(), tree
    found = {
        path.relative_to(REPO_ROOT).as_posix(): lines
        for path in sorted(tree.rglob("*.py"))
        if (lines := _calls_with_keyword(path, DEPRECATED_KEYWORD))
    }
    assert found == {}, f"use DeviceRegistry.async_remove_device instead: {found}"
