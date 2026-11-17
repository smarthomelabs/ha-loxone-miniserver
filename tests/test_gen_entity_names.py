"""Unit tests for scripts/gen_entity_names.py (WP-B.17 review, finding 3).

The script is not an importable package; load it by path like
``tests/test_build_strings.py`` does. Only the rule conditions of the select
rows are under test here: a misspelt state name must not silently drop a
frozen record (the WP-B.12 finding-7 rule), and "has a scene list" is decided
the way the integration decides it — through the library's parse, not raw
truthiness.
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from aioloxone.controls.lighting import lightscene_scene_lookup
from aioloxone.controls.shading import AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_generator() -> ModuleType:
    path = REPO_ROOT / "scripts" / "gen_entity_names.py"
    spec = importlib.util.spec_from_file_location("gen_entity_names", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # the script defines dataclasses, which look the module up in sys.modules during exec
    sys.modules["gen_entity_names"] = module
    spec.loader.exec_module(module)
    return module


generator = _load_generator()

SUN_AUTO_RULE = next(rule for rule in generator.RULES if rule.uid.endswith("/sun-auto"))
SCENE_RULE = next(rule for rule in generator.RULES if rule.uid.endswith("/scene"))


def _jalousie(states: dict[str, str]) -> dict[str, Any]:
    return {"type": "Jalousie", "uuidAction": "u1", "name": "Blind", "details": {}, "states": states}


def _lightscene(details: object) -> dict[str, Any]:
    return {"type": "LightsceneRGB", "uuidAction": "u2", "name": "Scene Light", "details": details, "states": {}}


def test_the_rules_use_the_library_marker_spellings() -> None:
    """The sun-automation rule names exactly the two spellings the library resolves."""
    assert set(SUN_AUTO_RULE.any_of_states) == {AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK}


def test_a_jalousie_with_either_marker_advertises_the_sun_automation() -> None:
    """``autoActive`` or the field-delivery ``autoState`` builds the record (``select.md`` §3, ``LC-A.10-1``)."""
    for state in (AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK):
        assert generator._advertises(SUN_AUTO_RULE, _jalousie({state: "s1"}))  # noqa: SLF001 - the script's own check
    assert not generator._advertises(SUN_AUTO_RULE, _jalousie({"position": "s2"}))  # noqa: SLF001


def test_a_scene_rule_needs_a_scene_list_the_library_accepts() -> None:
    """Only a list the library's parse turns into labels builds a record (``select.md`` §1)."""
    assert generator._advertises(SCENE_RULE, _lightscene({"sceneList": ["Evening"]}))  # noqa: SLF001
    # garbage the raw truthiness accepted but no scene can come of (the library drops every entry):
    lists: list[Mapping[str, object]] = [{"sceneList": []}, {"sceneList": [1, 2]}, {"sceneList": {"a": "x"}}]
    for details in lists:
        assert not lightscene_scene_lookup(details)[1]  # the library itself says: no labels
        assert not generator._advertises(SCENE_RULE, _lightscene(details))  # noqa: SLF001


def test_a_misspelt_marker_spelling_raises_instead_of_dropping_records() -> None:
    """The rule table cannot hide a typo: an unknown spelling refuses to load."""
    typo = replace(SUN_AUTO_RULE, any_of_states=(AUTO_ACTIVE_STATE, "autoStat"))

    with pytest.raises(ValueError, match="autoStat"):
        generator._require_known_conditions([typo])  # noqa: SLF001

    generator._require_known_conditions(list(generator.RULES))  # noqa: SLF001 - the table as committed passes
