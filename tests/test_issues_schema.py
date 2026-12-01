"""The two hassfest issues rules this integration hit, pinned without hassfest (WP-CI.3).

``script.hassfest`` is not part of the ``homeassistant`` wheel (``import
script.hassfest`` is ``ModuleNotFoundError``), so the schema it validates the
``issues`` category against cannot be imported here. The rules it enforces are
(WP-CI.3 report, read out of ``script/hassfest/translations.py`` of the
hassfest image): every issue is ``title`` plus **exactly one** of
``description``/``fix_flow`` (a ``vol.Exclusive`` pair in group ``fixable``),
and nothing else - no free-form keys beside them. Texts the integration needs
at runtime to build a description live in another category the translation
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


@pytest.mark.parametrize("path", _generated_files(), ids=lambda p: p.name)
def test_every_issue_has_exactly_one_of_description_and_fix_flow(path: Path) -> None:
    """``description`` and ``fix_flow`` are exclusive (hassfest group ``fixable``), rule 2.

    An issue with both is what makes hassfest say "two or more values in the
    same group of exclusion 'fixable'"; an issue with neither shows the owner
    a dialog with no text at all.
    """
    both, neither, untitled = [], [], []
    for key, body in _issues(path).items():
        has_description = "description" in body
        has_fix_flow = "fix_flow" in body
        if has_description and has_fix_flow:
            both.append(key)
        if not has_description and not has_fix_flow:
            neither.append(key)
        if "title" not in body:
            untitled.append(key)
    assert untitled == [], f"{path.name}: issues without a title: {untitled}"
    assert both == [], f"{path.name}: issues with both description and fix_flow: {both}"
    assert neither == [], f"{path.name}: issues with neither description nor fix_flow: {neither}"
