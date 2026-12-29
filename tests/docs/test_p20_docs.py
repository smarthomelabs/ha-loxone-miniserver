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


def _unreleased() -> str:
    """The most recent CHANGELOG section that carries entries.

    While ``## Unreleased`` holds entries it is that section; once a release
    renames it and leaves a fresh empty ``## Unreleased`` above, the newest
    release section is (the WP-P.20a compat-move entry now sits in 0.3.0).
    """
    text = CHANGELOG.read_text(encoding="utf-8")
    for section in text.split("\n## ")[1:]:
        _title, _, body = section.partition("\n")
        if body.strip():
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
    unreleased = _unreleased()
    move = unreleased.split("moved to\n  `custom/overlay/compat/`", 1)
    assert len(move) == 2, "the WP-P.20a compat-move entry is in ## Unreleased"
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
