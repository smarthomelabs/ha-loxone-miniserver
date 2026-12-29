"""What WP-P.20 tells its readers stays true (P.20 review items 4 and 5).

* The CHANGELOG entry for the compat move must not promise unchanged
  behaviour while the takeover's logger names changed: every takeover module
  logs under its own ``__name__``, which now carries ``compat.takeover``,
  and the entry names that shape (review P.20 item 4).
* The package report carries repository-relative paths only: a gate
  transcript keeps its commit and tag, never a personal checkout path
  (review P.20 item 5).
"""

from __future__ import annotations

import importlib
import logging
import re
from pathlib import Path
from typing import Final

import pytest

REPO_ROOT: Final = Path(__file__).resolve().parents[2]
CHANGELOG: Final = REPO_ROOT / "CHANGELOG.md"
REPORT: Final = REPO_ROOT / "docs" / "rework" / "reports" / "WP-P.20.md"
TAKEOVER_PACKAGE: Final = "custom_components.loxone_miniserver.compat.takeover"
#: The takeover modules that log (each defines a module-level ``_LOGGER``).
LOGGING_MODULES: Final = ("adopt", "legacy", "repairs", "rollback", "shims")
#: A home directory on macOS or Linux, or a ``~/`` path: a personal checkout path.
PERSONAL_PATH: Final = re.compile(r"/Users/[^/\s]+|/home/[^/\s]+|~/")


#: The WP-P.20a compat-move entry, the marker that identifies its section.
COMPAT_MOVE_MARKER: Final = "moved to\n  `custom/overlay/compat/`"


def _compat_move_section() -> str:
    """The CHANGELOG section body that carries the WP-P.20a compat-move entry.

    The entry sits in ``## Unreleased`` until the 0.3.0 release renames that
    section, and the fresh ``## Unreleased`` above a release later collects
    unrelated entries: select the section by the entry's own marker, not by
    position, so an ordinary changelog update cannot steer this test.
    """
    text = CHANGELOG.read_text(encoding="utf-8")
    for section in text.split("\n## ")[1:]:
        _title, _, body = section.partition("\n")
        if COMPAT_MOVE_MARKER in body:
            return body
    return ""


@pytest.mark.parametrize("name", LOGGING_MODULES)
def test_takeover_loggers_follow_their_module(name: str) -> None:
    """Each takeover module logs under its own module path, below ``compat.takeover``."""
    module = importlib.import_module(f"{TAKEOVER_PACKAGE}.{name}")
    logger = module._LOGGER  # noqa: SLF001 - the module's own logger is what a user's filter names
    assert isinstance(logger, logging.Logger)
    assert logger.name == f"{TAKEOVER_PACKAGE}.{name}"


def test_changelog_names_the_changed_logger_names() -> None:
    """The compat-move entry qualifies "nothing changes": it names the new logger path and the filter that works."""
    section = _compat_move_section()
    move = section.split(COMPAT_MOVE_MARKER, 1)
    assert len(move) == 2, "the WP-P.20a compat-move entry is in ## Unreleased or the 0.3.0 section"
    entry = move[1].split("\n- ", 1)[0]
    assert "Nothing changes for users" not in entry
    assert "compat.takeover.<module>" in entry
    assert "`custom_components.loxone_miniserver`" in entry


def test_the_package_report_has_no_personal_paths() -> None:
    """WP-P.20's report uses repository-relative labels; commits and tags stay as evidence."""
    lines = [
        f"{number}: {line}"
        for number, line in enumerate(REPORT.read_text(encoding="utf-8").splitlines(), start=1)
        if PERSONAL_PATH.search(line)
    ]
    assert lines == []
