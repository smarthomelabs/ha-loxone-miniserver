"""The hassfest issues rules this integration hit, pinned without hassfest (WP-CI.3).

``script.hassfest`` is not part of the ``homeassistant`` wheel (``import
script.hassfest`` is ``ModuleNotFoundError``), so the schema it validates the
``issues`` category against cannot be imported here. One rule it enforces is
(WP-CI.3 report, read out of ``script/hassfest/translations.py`` of the
hassfest image): an issue entry is ``title`` plus one body and **nothing
else** - no free-form keys beside them. Texts the integration needs at
runtime to build a description live in another category the translation
helper reads (here: ``common``).

The generated files are what ships, so the check runs over ``strings.json``
and all four ``translations/<lang>.json``, the same files hassfest validates
in CI.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = REPO_ROOT / "custom_components" / "loxone_miniserver"

#: The only keys the hassfest issues schema allows under one issue key.
ALLOWED_ISSUE_KEYS = frozenset({"title", "short_title", "description", "fix_flow"})


def _generated_files() -> list[Path]:
    """Every generated translation file of the integration."""
    files = [INTEGRATION / "strings.json"]
    files.extend(sorted((INTEGRATION / "translations").glob("*.json")))
    assert files[1:] != [], "the four language files must ship"
    return files


def _issues(path: Path) -> dict[str, Any]:
    tree = json.loads(path.read_text(encoding="utf-8"))
    issues = tree.get("issues")
    assert isinstance(issues, dict), f"{path.name} has no issues category"
    return issues


@pytest.mark.parametrize("path", _generated_files(), ids=lambda p: p.name)
def test_no_issue_carries_a_key_the_hassfest_issues_schema_does_not_allow(path: Path) -> None:
    """An issue entry is ``title`` plus one body, never free-form runtime keys (hassfest rule 1)."""
    offenders = {f"{key}.{extra}" for key, body in _issues(path).items() for extra in set(body) - ALLOWED_ISSUE_KEYS}
    assert offenders == set(), f"{path.name}: keys outside the issues schema: {sorted(offenders)}"
