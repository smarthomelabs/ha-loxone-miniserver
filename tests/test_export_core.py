"""scripts/export_core.py: one core PR's subset into a core checkout (WP-P.21, core plan 2.1, 2.4, 2.7, 3)."""

from __future__ import annotations

import ast
import copy
import json
import subprocess
import sys
import tomllib
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
import yaml
from tests.core_export_helpers import (
    BASE_STRINGS,
    CONFIG_FLOW,
    CONST,
    DOMAIN,
    REPO_ROOT,
    SWITCH,
    default_map,
    load_script,
    make_core,
    make_repo,
)

exporter = load_script("export_core")


def _strings(export: Any) -> dict[str, Any]:
    strings: dict[str, Any] = json.loads(export.component["strings.json"])
    return strings


def _expect_error(root: Path, pr: int = 1, **kwargs: Any) -> list[str]:
    with pytest.raises(exporter.ExportError) as err:
        exporter.build_export(root, pr, **kwargs)
    return list(err.value.problems)


# --- the committed map and the real tree ------------------------------------------------


def test_map_assigns_every_core_bound_file_to_exactly_one_pr() -> None:
    """Every file of integration/loxone_miniserver/ is a row file or generated; no row names a ghost."""
    export_map = exporter.load_map(REPO_ROOT / exporter.DEFAULT_MAP)
    on_disk = {p.name for p in (REPO_ROOT / "integration" / DOMAIN).iterdir() if p.is_file()}
    listed = export_map.files(max(export_map.prs))
    assert len(listed) == len(set(listed))
    assert set(listed) | set(exporter.GENERATED) == on_disk
    assert sorted(export_map.prs) == list(range(1, 30))
    assert export_map.tier(1) == "bronze"


def test_real_pr1_exports_strictly() -> None:
    """PR 1's row files import no module of a later row: the strict export needs no closure (P.23a seams cut)."""
    export_map = exporter.load_map(REPO_ROOT / exporter.DEFAULT_MAP)
    assert export_map.guard_through >= 1
    export = exporter.build_export(REPO_ROOT, 1)
    assert export.closure_added == []
    modules = {name for name in export.component if name.endswith(".py")}
    assert modules == set(export_map.files(1))
    # Review P.23 B1: the seam modules leave PR 1; nothing core imports them.
    assert "features.py" not in modules
    assert "extension.py" not in modules
    # Review P.23 B1: the hooks nothing in PR 1 registers behind leave too —
    # the domain hook with its schema, the device hook, the options/subentry
    # classmethods — and their `__all__` names with them.
    init = export.component["__init__.py"].decode()
    flow = export.component["config_flow.py"].decode()
    for gone in ("CONFIG_SCHEMA", "async_setup(", "async_remove_config_entry_device"):
        assert gone not in init, gone
    for gone in (
        "async_get_options_flow",
        "async_supports_options_flow",
        "async_get_supported_subentry_types",
    ):
        assert gone not in flow, gone


def test_export_guard_checks_written_component_and_test_files(tmp_path: Path) -> None:
    """Reject internal references in guarded rows and leave later rows available for porting."""
    export_map = default_map()
    export_map["guard_through"] = 1
    export_map["documentation"] = "https://example.invalid/internal/readiness.md"
    export_map["prs"][1]["quality_scale"]["docs-triggers"] = {
        "status": "exempt",
        "comment": "Reviewed in P.42.",
    }
    root = make_repo(tmp_path, export_map=export_map)
    component = root / "integration" / DOMAIN / "__init__.py"
    component.write_text(component.read_text() + "\n# See WP-A for context.\n", encoding="utf-8")
    test = root / "tests_core" / DOMAIN / "test_init.py"
    test.write_text(test.read_text() + "\n# Ported from PyLoxone.\n", encoding="utf-8")

    problems = _expect_error(root)
    assert {problem.split(":", 1)[0] for problem in problems} == {
        "component/__init__.py",
        "component/manifest.json",
        "component/quality_scale.yaml",
        "tests/test_init.py",
    }

    later = exporter.build_export(root, 2)
    assert b"# See WP-A for context." in later.component["__init__.py"]
    assert b"# Ported from PyLoxone." in later.tests["test_init.py"]


def test_export_guard_rejects_short_internal_ids(tmp_path: Path) -> None:
    """Report both internal ID shapes and keep other spellings out of the report."""
    export_map = default_map()
    export_map["guard_through"] = 1
    source = '"""Init."""\n\n# See I.7.\n# See J-2.\n# Strings i.7 and j-2.\n'
    root = make_repo(tmp_path, export_map=export_map, files={"__init__.py": source})

    assert _expect_error(root) == [
        "component/__init__.py:3: internal export reference 'I.7'",
        "component/__init__.py:4: internal export reference 'J-2'",
    ]


def test_export_guard_allows_only_the_exact_line_in_its_original_file(tmp_path: Path) -> None:
    """Allow the schema key on its own line and file only."""
    export_map = default_map()
    export_map["guard_through"] = 1
    export_map["prs"][1]["files"].append("climate.py")
    allowed = 'key="legacy_room_controller",'
    source = f'"""Describe a controller."""\n\nSCHEMA = dict(\n    {allowed}\n    enabled=True,\n)\n'
    root = make_repo(tmp_path, export_map=export_map, files={"climate.py": source})
    export = exporter.build_export(root, 1)
    assert allowed.encode() in export.component["climate.py"]

    climate = root / "integration" / DOMAIN / "climate.py"
    climate.write_text(source.replace(allowed, f"{allowed}  # Added context."), encoding="utf-8")
    test = root / "tests_core" / DOMAIN / "test_init.py"
    test.write_text(source, encoding="utf-8")
    assert _expect_error(root) == [
        "component/climate.py:4: internal export reference 'legacy'",
        "tests/test_init.py:4: internal export reference 'legacy'",
    ]


def test_export_guard_reports_references_alongside_other_export_errors(tmp_path: Path) -> None:
    """Include a quality-scale error and a reference in the same failure."""
    export_map = default_map()
    export_map["guard_through"] = 1
    export_map["prs"][1]["quality_scale"]["no-such-rule"] = "done"
    source = '"""Init."""\n\n# See WP-A for context.\n'
    root = make_repo(tmp_path, export_map=export_map, files={"__init__.py": source})

    assert _expect_error(root) == [
        "quality_scale: PR claim for unknown rule 'no-such-rule'",
        "component/__init__.py:3: internal export reference 'WP-'",
    ]


def test_real_pr1_fails_when_a_seam_module_is_scheduled_later(tmp_path: Path) -> None:
    """The loud path still exists on the real tree: a module core imports, scheduled later, stops the export by name."""
    root = _real_copy(tmp_path)
    path = root / exporter.DEFAULT_MAP
    export_map = yaml.safe_load(path.read_text(encoding="utf-8"))
    export_map["prs"][1]["files"].remove("platform_setup.py")
    export_map["prs"][26]["files"].append("platform_setup.py")
    path.write_text(yaml.safe_dump(export_map, sort_keys=False), encoding="utf-8")
    problems = _expect_error(root)
    assert any(p.startswith("platform_setup.py: imported by __init__.py:") for p in problems), problems
    assert any(" (move the code, add the file to a row, or export with --with-closure)" in p for p in problems)


def test_real_pr1_is_core_shaped() -> None:
    """Core plan 2.1: core manifest, no brand/ or translations/, no custom-only import, unbranded strings."""
    export = exporter.build_export(REPO_ROOT, 1)
    manifest = json.loads(export.component["manifest.json"])
    assert "version" not in manifest
    assert "issue_tracker" not in manifest
    assert "dhcp" not in manifest
    assert manifest["documentation"] == "https://www.home-assistant.io/integrations/loxone_miniserver"
    assert manifest["loggers"] == ["aioloxone"]
    assert manifest["quality_scale"] == "bronze"
    assert not [name for name in export.component if name.startswith(("brand/", "translations/"))]
    quality = yaml.safe_load(export.component["quality_scale.yaml"])["rules"]
    assert quality["brands"] == "todo"
    assert quality["diagnostics"] == "todo"


# --- map validation -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("row", "message"),
    [
        pytest.param({"files": ["strings.json"]}, "generated for every PR", id="generated-file-listed"),
        pytest.param({"files": ["brand/icon.png"]}, "custom-only", id="brand"),
        pytest.param({"files": ["translations/en.json"]}, "custom-only", id="translations"),
        pytest.param({"files": ["const.py"]}, "already a file of PR 1", id="duplicate"),
        pytest.param({"tier": "diamond"}, "unknown tier", id="tier"),
        pytest.param({"quality_scale": {"brands": "maybe"}}, "unknown status", id="status"),
        pytest.param({"quality_scale": {"brands": {"status": "exempt"}}}, "without a comment", id="exempt"),
        pytest.param({"quality_scale": {"brands": ["done"]}}, "must be a status", id="shape"),
    ],
)
def test_map_rejects_bad_rows(tmp_path: Path, row: dict[str, Any], message: str) -> None:
    """A bad row stops the export before anything is read from the tree."""
    export_map = default_map()
    export_map["prs"][2].update(row)
    root = make_repo(tmp_path, export_map=export_map)
    assert any(message in p for p in _expect_error(root, 2))


def test_unknown_pr_and_missing_file(tmp_path: Path) -> None:
    """A PR outside the map, and a row file missing from the tree, are errors."""
    export_map = default_map()
    export_map["prs"][2]["files"] = ["ghost.py"]
    root = make_repo(tmp_path, export_map=export_map)
    assert "PR 7 is not in the export map" in _expect_error(root, 7)[0]
    assert any("ghost.py: listed for a PR <= 2" in p for p in _expect_error(root, 2))


def test_map_without_prs_is_rejected(tmp_path: Path) -> None:
    """An empty map is an error, not an empty export."""
    path = tmp_path / "map.yaml"
    path.write_text("domain: x\nprs: {}\n", encoding="utf-8")
    with pytest.raises(exporter.ExportError, match="non-empty 'prs'"):
        exporter.load_map(path)


# --- file subset and closure ----------------------------------------------------------------


def test_export_is_cumulative_and_exact(tmp_path: Path) -> None:
    """PR 1 carries its row only; PR 2 adds its own row on top."""
    root = make_repo(tmp_path)
    one = exporter.build_export(root, 1)
    two = exporter.build_export(root, 2)
    rows = {"__init__.py", "const.py", "config_flow.py", "switch.py"}
    assert set(one.component) == rows | set(exporter.GENERATED)
    assert set(two.component) == rows | {"sensor.py"} | set(exporter.GENERATED)
    assert one.component["switch.py"] == (root / "integration" / DOMAIN / "switch.py").read_bytes()
    assert set(one.tests) == {"__init__.py", "test_init.py"}
    assert one.closure_added == []


def test_export_strips_local_noqa_codes(tmp_path: Path) -> None:
    """Keep core suppressions and literal text in both kinds of exported Python file."""
    root = make_repo(tmp_path)
    component = root / "integration" / DOMAIN / "__init__.py"
    local_noqa = "# noqa: ARG001, ARG002, ASYNC110, FBT001, PLR0911, PLR0913, S101, S105"
    source = component.read_text(encoding="utf-8") + f'\nVALUE = 1  {local_noqa}\nTEXT = "# noqa: S105"\n'
    component.write_text(source, encoding="utf-8")
    test = root / "tests_core" / DOMAIN / "test_init.py"
    test.write_text('"""Test module."""\n\nVALUE = 1  # noqa: S105, RUF012 - Core reason.\n', encoding="utf-8")

    export = exporter.build_export(root, 1)

    assert b"\nVALUE = 1\n" in export.component["__init__.py"]
    assert b'TEXT = "# noqa: S105"' in export.component["__init__.py"]
    assert b"VALUE = 1  # noqa: RUF012 - Core reason." in export.tests["test_init.py"]
    assert component.read_text(encoding="utf-8") == source


def test_import_of_a_later_row_fails_and_closure_adds_it(tmp_path: Path) -> None:
    """A row file importing a later row's module fails; --with-closure adds it and says so."""
    switch = (
        '"""Switch."""\n\nfrom typing import TYPE_CHECKING\n\nfrom . import sensor\n\n'
        "if TYPE_CHECKING:\n    from .sensor import Temp\n"
    )
    root = make_repo(tmp_path, files={"switch.py": switch})
    problems = _expect_error(root)
    assert problems == [
        "sensor.py: imported by switch.py:5, switch.py:8 (TYPE_CHECKING) but not in PRs 1..1"
        " (move the code, add the file to a row, or export with --with-closure)"
    ]
    export = exporter.build_export(root, 1, with_closure=True)
    assert export.closure_added == ["sensor.py"]
    assert "sensor.py" in export.component
    assert "temp" in _strings(export)["entity"]["sensor"]


def test_closure_brings_services_yaml_with_services_py(tmp_path: Path) -> None:
    """services.py never travels without services.yaml; the action's strings and icons follow."""
    root = make_repo(
        tmp_path,
        files={"services.py": _SERVICES, "switch.py": '"""Switch."""\n\nfrom . import services\n'},
    )
    export = exporter.build_export(root, 1, with_closure=True)
    assert export.closure_added == ["services.py", "services.yaml"]
    assert _strings(export)["services"] == {"quick_shade": {"name": "Shade"}}
    assert json.loads(export.component["icons.json"])["services"] == {"quick_shade": {"service": "mdi:shade"}}


# --- custom-only code -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "message"),
    [
        pytest.param("from .compat import hooks\n", "custom-only import from .compat", id="compat"),
        pytest.param("from .compat.takeover import adopt\n", "custom-only import", id="compat-takeover"),
        pytest.param("from .takeover.adopt import run\n", "custom-only import from .takeover", id="takeover"),
        pytest.param("from . import compat\n", "custom-only import", id="from-dot-import"),
        pytest.param("from .overlay_only import X\n", "custom-only import", id="overlay-only-module"),
        pytest.param("from .const import CONF_LEGACY_COMPAT\n", "custom-only name", id="legacy-compat-name"),
        pytest.param("from .legacy_compat import x\n", "custom-only import", id="legacy-compat-module"),
        pytest.param("from custom_components.loxone_miniserver import const\n", "absolute import", id="custom"),
        pytest.param("from homeassistant.components.loxone_miniserver.const import X\n", "absolute", id="core-abs"),
        pytest.param("from homeassistant.components import loxone_miniserver\n", "absolute", id="core-container"),
        pytest.param("import loxone_miniserver.const\n", "absolute import", id="bare"),
        pytest.param("from ..other import x\n", "above the integration package", id="level-2"),
    ],
)
def test_custom_only_import_fails_and_writes_nothing(tmp_path: Path, source: str, message: str) -> None:
    """Any custom-only import fails the export loudly, and the core checkout is left untouched."""
    root = make_repo(tmp_path / "repo", files={"switch.py": '"""Switch."""\n\n' + source})
    core = make_core(tmp_path / "core")
    sentinel = core / "homeassistant" / "components" / DOMAIN / "keep.txt"
    sentinel.parent.mkdir()
    sentinel.write_text("old export", encoding="utf-8")
    problems = _expect_error(root)
    assert any(p.startswith("switch.py:3:") and message in p for p in problems), problems
    assert exporter.main(["--pr", "1", "--dest", str(core), "--repo-root", str(root)]) == 1
    assert sentinel.read_text(encoding="utf-8") == "old export"


def test_relative_imports_of_core_modules_and_homeassistant_pass(tmp_path: Path) -> None:
    """The positive side of the import check: core-bound relative imports and HA imports are fine."""
    root = make_repo(tmp_path)
    info = exporter.analyse_module("config_flow", (root / "integration" / DOMAIN / "config_flow.py").read_text())
    assert exporter.custom_only_problems(info, DOMAIN, {"overlay_only"}) == []


# --- manifest -----------------------------------------------------------------------------------------


def test_core_manifest_variant(tmp_path: Path) -> None:
    """Plan 2.1: custom keys gone, core URL, aioloxone logger, tier, DHCP only from PR 2, hassfest order."""
    root = make_repo(tmp_path)
    one = json.loads(exporter.build_export(root, 1).component["manifest.json"])
    assert list(one) == [
        "domain",
        "name",
        "codeowners",
        "config_flow",
        "documentation",
        "iot_class",
        "loggers",
        "quality_scale",
        "requirements",
    ]
    assert one["documentation"] == f"https://www.home-assistant.io/integrations/{DOMAIN}"
    assert one["loggers"] == ["aioloxone"]
    assert one["quality_scale"] == "bronze"
    two = json.loads(exporter.build_export(root, 2).component["manifest.json"])
    assert two["dhcp"] == [{"macaddress": "504F94*"}]
    assert two["quality_scale"] == "bronze"


def test_manifest_without_tier_has_no_quality_scale_key(tmp_path: Path) -> None:
    """No row declares a tier: the key is not invented."""
    export_map = default_map()
    del export_map["prs"][1]["tier"]
    root = make_repo(tmp_path, export_map=export_map)
    manifest = json.loads(exporter.build_export(root, 1).component["manifest.json"])
    assert "quality_scale" not in manifest
    assert not any("tier" in w for w in exporter.build_export(root, 1).warnings)


# --- strings and icons --------------------------------------------------------------------------------


def test_strings_subset_keeps_exactly_what_pr1_uses(tmp_path: Path) -> None:
    """Plan 2.4: used flow keys, used entity keys of exported platforms, referenced constants, placeholders."""
    root = make_repo(tmp_path)
    assert _strings(exporter.build_export(root, 1)) == {
        "config": {
            # flow_title is pruned: no exported step sets context["title_placeholders"]
            "step": {"user": {"title": "Add", "data": {"host": "Host"}}},
            "error": {"cannot_connect": "No"},
            # implied by _abort_if_unique_id_configured, never spelled in the code
            "abort": {"already_configured": "[%key:common::config_flow::abort::already_configured_device%]"},
        },
        # cause_a through the f"cause_{kind}" prefix; sensor not exported in PR 1
        "entity": {"switch": {"pulse": {"name": "Pulse"}, "cause_a": {"name": "A"}}},
        # command_failed pulled in by not_connected's [%key:component::…%] placeholder
        "exceptions": {
            "not_connected": {"message": "[%key:component::loxone_miniserver::exceptions::command_failed::message%]"},
            "command_failed": {"message": "Failed"},
        },
        # CONF_MODE is imported by config_flow; CONF_OTHER is defined in const.py but unused
        "selector": {"mode": {"options": {"a": "A"}}},
    }


def test_pr2_adds_its_platform_strings(tmp_path: Path) -> None:
    """The sensor row brings its entity key and its exception key."""
    root = make_repo(tmp_path)
    strings = _strings(exporter.build_export(root, 2))
    assert strings["entity"]["sensor"] == {"temp": {"name": "Temperature"}}
    assert "sensor_only" in strings["exceptions"]


def test_strings_override_rewrites_the_text_for_its_pr_range(tmp_path: Path) -> None:
    """A `strings_overrides` row rewrites one text for every PR up to `until`; the source text returns after."""
    export_map = default_map()
    export_map["strings_overrides"] = [
        {"key": ["exceptions", "command_failed", "message"], "until": 1, "text": "Failed later"},
    ]
    root = make_repo(tmp_path, export_map=export_map)
    one = _strings(exporter.build_export(root, 1))
    assert one["exceptions"]["command_failed"] == {"message": "Failed later"}
    two = _strings(exporter.build_export(root, 2))
    assert two["exceptions"]["command_failed"] == {"message": "Failed"}


def test_first_strings_override_wins_for_a_key(tmp_path: Path) -> None:
    """Two ranges for one key: the first whose `until` covers the PR is the text (an earlier row narrows)."""
    export_map = default_map()
    export_map["strings_overrides"] = [
        {"key": ["exceptions", "command_failed", "message"], "until": 1, "text": "One"},
        {"key": ["exceptions", "command_failed", "message"], "until": 2, "text": "Two"},
    ]
    root = make_repo(tmp_path, export_map=export_map)
    assert _strings(exporter.build_export(root, 1))["exceptions"]["command_failed"]["message"] == "One"
    assert _strings(exporter.build_export(root, 2))["exceptions"]["command_failed"]["message"] == "Two"


@pytest.mark.parametrize(
    "override",
    [
        pytest.param({"key": "dotted.string", "until": 1, "text": "x"}, id="key-not-a-list"),
        pytest.param({"key": [], "until": 1, "text": "x"}, id="key-empty"),
        pytest.param({"key": ["exceptions", "command_failed", "message"], "until": 9, "text": "x"}, id="until-no-row"),
        pytest.param({"key": ["exceptions", "command_failed", "message"], "until": 1}, id="no-text"),
    ],
)
def test_strings_override_validation(tmp_path: Path, override: dict[str, Any]) -> None:
    """A malformed override fails the map, not the export: key list, known row, text."""
    export_map = default_map()
    export_map["strings_overrides"] = [override]
    root = make_repo(tmp_path, export_map=export_map)
    with pytest.raises(exporter.ExportError):
        exporter.load_map(root / "docs" / "core" / "export-map.yaml")


def test_icons_follow_the_strings_subset(tmp_path: Path) -> None:
    """icons.json drops entity keys and actions the subset does not keep."""
    root = make_repo(tmp_path)
    assert json.loads(exporter.build_export(root, 1).component["icons.json"]) == {
        "entity": {"switch": {"pulse": {"default": "mdi:pulse"}}}
    }


@pytest.mark.parametrize(
    ("switch", "message"),
    [
        pytest.param('_attr_translation_key = "missing"\n', "translation_key 'missing' is not in", id="entity"),
        pytest.param(
            'raise HomeAssistantError(translation_domain="d", translation_key="nope")\n',
            "'nope' is not in strings.json exceptions",
            id="exception",
        ),
        pytest.param('X = Desc(translation_key=f"zzz_{a}")\n', "cannot be resolved statically", id="prefix"),
        pytest.param(
            'async_create_issue(translation_key="gone")\n', "'gone' is not in strings.json issues", id="issue"
        ),
    ],
)
def test_unresolved_translation_key_fails(tmp_path: Path, switch: str, message: str) -> None:
    """Every literal translation_key of the exported files must resolve in the subset."""
    root = make_repo(tmp_path, files={"switch.py": '"""Switch."""\n' + switch})
    assert any(message in p for p in _expect_error(root)), _expect_error(root)


def test_dangling_placeholder_fails(tmp_path: Path) -> None:
    """A [%key:component::…%] reference to a key that does not exist is an error."""
    strings = json.loads(json.dumps(__import__("tests.core_export_helpers").core_export_helpers.BASE_STRINGS))
    strings["exceptions"]["not_connected"]["message"] = (
        "[%key:component::loxone_miniserver::exceptions::gone::message%]"
    )
    root = make_repo(tmp_path, strings=strings)
    assert any("names no key" in p for p in _expect_error(root))


# --- quality_scale.yaml ----------------------------------------------------------------------------------


def test_quality_scale_claims_only_what_the_row_says(tmp_path: Path) -> None:
    """Plan 2.7: claimed rules keep their status, the rest are todo, brands stays todo, tiers grouped."""
    root = make_repo(tmp_path)
    export = exporter.build_export(root, 1)
    text = export.component["quality_scale.yaml"].decode()
    assert yaml.safe_load(text)["rules"] == {
        "action-setup": "done",
        "brands": "todo",
        "config-flow": "done",
        "docs-triggers": {"status": "exempt", "comment": "No triggers."},
        "test-before-setup": "todo",
        "test-coverage": "todo",
    }
    assert "  # Bronze" in text
    assert "  # Silver" in text
    assert export.warnings == [
        "quality_scale: tier bronze declared but these rules are todo (hassfest rejects that):"
        " brands, test-before-setup"
    ]


def test_brands_done_once_the_brands_pr_merged(tmp_path: Path) -> None:
    """brands_merged lets a claim through; the comment comes from the row."""
    export_map = default_map()
    export_map["brands_merged"] = True
    export_map["prs"][1]["quality_scale"]["brands"] = {"status": "done", "comment": "In the brands repository."}
    root = make_repo(tmp_path, export_map=export_map)
    rules = yaml.safe_load(exporter.build_export(root, 1).component["quality_scale.yaml"])["rules"]
    assert rules["brands"] == {"status": "done", "comment": "In the brands repository."}


@pytest.mark.parametrize(
    ("claims", "message"),
    [
        pytest.param(
            {"test-before-setup": "done"},
            "claims test-before-setup done but the repository has it todo",
            id="false-done",
        ),
        pytest.param({"no-such-rule": "done"}, "unknown rule 'no-such-rule'", id="unknown"),
        pytest.param({"config-flow": "exempt"}, "config-flow exempt without a comment", id="exempt-no-comment"),
    ],
)
def test_false_quality_claims_fail(tmp_path: Path, claims: dict[str, Any], message: str) -> None:
    """A done claim needs done in the repository; an exemption needs a reason somewhere."""
    export_map = default_map()
    export_map["prs"][1]["quality_scale"].update(claims)
    root = make_repo(tmp_path, export_map=export_map)
    assert any(message in p for p in _expect_error(root)), _expect_error(root)


def test_test_rule_claim_without_core_tests_warns(tmp_path: Path) -> None:
    """test-coverage claimed while the export carries no tests is flagged, and the missing tests too."""
    export_map = default_map()
    export_map["prs"][1]["tests"] = []
    export_map["prs"][1]["quality_scale"]["test-coverage"] = "done"
    root = make_repo(tmp_path, export_map=export_map)
    warnings = exporter.build_export(root, 1).warnings
    assert "quality_scale: test-coverage claimed done but the export carries no core tests; written as todo" in warnings
    assert f"no core tests for PRs 1..1 under tests_core/{DOMAIN} (P.22 ports them)" in warnings


def test_missing_test_file_fails(tmp_path: Path) -> None:
    """A row test that does not exist is an error."""
    export_map = default_map()
    export_map["prs"][1]["tests"] = ["test_ghost.py"]
    root = make_repo(tmp_path, export_map=export_map)
    assert any("test test_ghost.py: missing" in p for p in _expect_error(root))


# --- writing ------------------------------------------------------------------------------------------------


def test_write_replaces_both_directories(tmp_path: Path) -> None:
    """The checkout ends with exactly the subset: stale files from an earlier export are gone."""
    root = make_repo(tmp_path / "repo")
    core = make_core(tmp_path / "core")
    component = core / "homeassistant" / "components" / DOMAIN
    tests = core / "tests" / "components" / DOMAIN
    for stale in (component / "sensor.py", component / "translations" / "en.json", tests / "test_old.py"):
        stale.parent.mkdir(parents=True, exist_ok=True)
        stale.write_text("stale", encoding="utf-8")
    assert exporter.main(["--pr", "1", "--dest", str(core), "--repo-root", str(root)]) == 0
    assert sorted(p.name for p in component.iterdir()) == sorted(
        ["__init__.py", "const.py", "config_flow.py", "switch.py", *exporter.GENERATED]
    )
    assert sorted(p.name for p in tests.iterdir()) == ["__init__.py", "test_init.py"]


def test_write_without_tests_removes_the_test_directory(tmp_path: Path) -> None:
    """A PR without tests leaves no stale core tests behind."""
    export_map = default_map()
    export_map["prs"][1]["tests"] = []
    root = make_repo(tmp_path / "repo", export_map=export_map)
    core = make_core(tmp_path / "core")
    (core / "tests" / "components" / DOMAIN).mkdir()
    assert exporter.main(["--pr", "1", "--dest", str(core), "--repo-root", str(root)]) == 0
    assert not (core / "tests" / "components" / DOMAIN).exists()


def test_refuses_a_destination_that_is_not_core(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The exporter never writes into an arbitrary directory."""
    root = make_repo(tmp_path / "repo")
    (tmp_path / "elsewhere").mkdir()
    assert exporter.main(["--pr", "1", "--dest", str(tmp_path / "elsewhere"), "--repo-root", str(root)]) == 1
    assert "not a Home Assistant core checkout" in capsys.readouterr().err
    assert list((tmp_path / "elsewhere").iterdir()) == []


def test_listing_without_dest(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Without --dest the CLI lists the export and its warnings and writes nothing."""
    switch = '"""Switch."""\n\nfrom . import sensor\n\ndef f(key):\n    return Desc(translation_key=key)\n'
    root = make_repo(tmp_path, files={"switch.py": switch})
    assert exporter.main(["--pr", "1", "--repo-root", str(root), "--with-closure"]) == 0
    out = capsys.readouterr().out
    assert "PR 1: 9 component files, 2 test files" in out
    assert f"homeassistant/components/{DOMAIN}/sensor.py (closure)" in out
    assert f"homeassistant/components/{DOMAIN}/manifest.json (generated)" in out
    assert f"tests/components/{DOMAIN}/test_init.py" in out
    assert "warning: quality_scale: tier bronze declared" in out
    assert "submission: NOT READY - 2 rules of the declared tier are not met" in out
    assert "written:" not in out


# --- P.21b: quality-scale claims need the code and the tests in the export ----------------------------


def test_test_rule_without_exported_tests_is_written_todo(tmp_path: Path) -> None:
    """Review item 2: a test rule claimed done while the export has no tests is written todo, not done."""
    export_map = default_map()
    export_map["prs"][1]["tests"] = []
    export_map["prs"][1]["quality_scale"]["test-coverage"] = "done"
    root = make_repo(tmp_path, export_map=export_map)
    export = exporter.build_export(root, 1)
    assert yaml.safe_load(export.component["quality_scale.yaml"])["rules"]["test-coverage"] == "todo"
    assert (
        "quality_scale: test-coverage claimed done but the export carries no core tests; written as todo"
        in export.warnings
    )


@pytest.mark.parametrize(
    ("tests", "status"),
    [
        pytest.param(["__init__.py", "test_init.py"], "todo", id="evidence-missing"),
        pytest.param(["__init__.py", "test_init.py", "test_config_flow.py"], "done", id="evidence-present"),
    ],
)
def test_done_claim_needs_its_evidence_in_the_export(tmp_path: Path, tests: list[str], status: str) -> None:
    """A claim naming its code and tests is done only when both are exported."""
    export_map = default_map()
    export_map["prs"][1]["tests"] = tests
    export_map["prs"][1]["quality_scale"]["config-flow"] = {
        "status": "done",
        "files": ["config_flow.py"],
        "tests": ["test_config_flow.py"],
    }
    root = make_repo(tmp_path, export_map=export_map)
    (root / "tests_core" / DOMAIN / "test_config_flow.py").write_text("def test_f() -> None:\n    pass\n", "utf-8")
    export = exporter.build_export(root, 1)
    assert yaml.safe_load(export.component["quality_scale.yaml"])["rules"]["config-flow"] == status
    missing = "quality_scale: config-flow claimed done but test_config_flow.py is not in the export; written as todo"
    assert (missing in export.warnings) is (status == "todo")


def test_evidence_file_of_a_later_row_downgrades(tmp_path: Path) -> None:
    """Evidence code outside the export (a later row's module) keeps the rule todo."""
    export_map = default_map()
    export_map["prs"][1]["quality_scale"]["config-flow"] = {"status": "done", "files": ["sensor.py"]}
    root = make_repo(tmp_path, export_map=export_map)
    assert yaml.safe_load(exporter.build_export(root, 1).component["quality_scale.yaml"])["rules"]["config-flow"] == (
        "todo"
    )
    assert yaml.safe_load(exporter.build_export(root, 2).component["quality_scale.yaml"])["rules"]["config-flow"] == (
        "done"
    )


def test_real_pr1_claims_only_what_it_can_back() -> None:
    """Check the verified PR 1 claims and the pending brands rule."""
    export = exporter.build_export(REPO_ROOT, 1)
    rules = yaml.safe_load(export.component["quality_scale.yaml"])["rules"]
    assert rules["config-flow-test-coverage"] == "done"
    assert rules["config-flow"] == "done"
    assert rules["docs-installation-parameters"] == "done"
    assert rules["devices"] == "done"
    assert rules["dependency-transparency"]["status"] == "done"
    assert rules["appropriate-polling"]["status"] == "exempt"
    assert rules["inject-websession"] == "done"
    assert rules["async-dependency"] == "done"
    assert rules["log-when-unavailable"] == "done"
    assert rules["test-coverage"] == "done"
    assert rules["action-setup"]["status"] == "exempt"
    assert rules["docs-actions"]["status"] == "exempt"
    assert rules["docs-triggers"] == {"status": "exempt", "comment": "The integration provides no triggers."}
    assert rules["icon-translations"] == "todo"
    assert not export.ready


def test_icon_translation_claim_follows_sensor_icons() -> None:
    """The sensor row is the first export with icons to translate."""
    for pr in (2, 3):
        export = exporter.build_export(REPO_ROOT, pr)
        assert "icons.json" not in export.component
        assert yaml.safe_load(export.component["quality_scale.yaml"])["rules"]["icon-translations"] == "todo"
    sensor_export = exporter.build_export(REPO_ROOT, 5, with_closure=True)
    assert json.loads(sensor_export.component["icons.json"])["entity"]["sensor"]
    assert yaml.safe_load(sensor_export.component["quality_scale.yaml"])["rules"]["icon-translations"] == "done"


@pytest.mark.parametrize(("pr", "includes_builder_refusal"), [(1, False), (6, False), (7, True)])
def test_builder_refusal_support_starts_with_light(pr: int, *, includes_builder_refusal: bool) -> None:
    """Keep the decorator, its switch uses and the refusal test on the same row."""
    export = exporter.build_export(REPO_ROOT, pr, with_closure=True)
    assert (b"def loxone_command" in export.component["commands.py"]) is includes_builder_refusal
    switch = export.component["switch.py"]
    assert (b"@loxone_command" in switch) is includes_builder_refusal
    assert b"async def async_turn_on" in switch
    assert b"async def async_turn_off" in switch
    assert b"test_a_builder_refusal_is_a_validation_error" not in export.tests["test_switch.py"]
    assert ("test_builder_refusal.py" in export.tests) is includes_builder_refusal


def test_coverage_claim_is_overridden_until_the_flow_tests_arrive() -> None:
    """Keep both coverage claims with the tested PR 1 flow until the later tests arrive."""
    pr1 = yaml.safe_load(exporter.build_export(REPO_ROOT, 1).component["quality_scale.yaml"])["rules"]
    assert pr1["config-flow-test-coverage"] == "done"
    assert pr1["test-coverage"] == "done"
    for pr, kwargs in ((2, {}), (3, {}), (10, {"with_closure": True})):
        rules = yaml.safe_load(exporter.build_export(REPO_ROOT, pr, **kwargs).component["quality_scale.yaml"])["rules"]
        for rule in ("config-flow-test-coverage", "test-coverage"):
            claim = rules[rule]
            status = claim["status"] if isinstance(claim, dict) else claim
            assert status == "todo", f"PR {pr}: {rule}"


def test_map_code_claims_name_their_tests() -> None:
    """Every done claim of a rule that core checks in code names the tests that prove it."""
    export_map = exporter.load_map(REPO_ROOT / exporter.DEFAULT_MAP)
    unproven = [
        f"PR {row.number}: {rule}"
        for row in export_map.prs.values()
        for rule, claim in row.quality_scale.items()
        if claim.status == "done"
        and rule not in exporter.NO_TEST_RULES
        and not rule.startswith("docs-")
        and not claim.tests
    ]
    assert unproven == []


# --- P.21b: tier schedule (plan 2.7) and strict typing ---------------------------------------------------------


def test_real_map_tier_schedule() -> None:
    """Review item 6: Bronze from PR 1, Silver after PR 20, Gold after PR 25, Platinum with PR 29."""
    export_map = exporter.load_map(REPO_ROOT / exporter.DEFAULT_MAP)
    assert [export_map.tier(n) for n in (1, 19, 20, 24, 25, 28, 29)] == [
        "bronze",
        "bronze",
        "silver",
        "silver",
        "gold",
        "gold",
        "platinum",
    ]
    assert "strict-typing" not in export_map.claims(28)
    assert export_map.claims(29)["strict-typing"].status == "done"


def test_real_pr29_exports_platinum_with_strict_typing(tmp_path: Path) -> None:
    """The last row: every file, tier platinum, strict-typing done and core's .strict-typing carries the domain."""
    export = exporter.build_export(REPO_ROOT, 29)
    assert export.closure_added == []
    assert json.loads(export.component["manifest.json"])["quality_scale"] == "platinum"
    assert yaml.safe_load(export.component["quality_scale.yaml"])["rules"]["strict-typing"] == "done"
    assert export.strict_typing
    core = make_core(tmp_path / "core")
    (core / ".strict-typing").write_text(
        "# header\nhomeassistant.components.lovelace.*\nhomeassistant.components.luftdaten.*\n", "utf-8"
    )
    exporter.write_export(export, core, DOMAIN)
    assert (core / ".strict-typing").read_text("utf-8").splitlines() == [
        "# header",
        "homeassistant.components.lovelace.*",
        f"homeassistant.components.{DOMAIN}.*",
        "homeassistant.components.luftdaten.*",
    ]
    earlier = exporter.build_export(REPO_ROOT, 1, with_closure=True)
    assert not earlier.strict_typing
    exporter.write_export(earlier, core, DOMAIN)
    assert f"homeassistant.components.{DOMAIN}.*" not in (core / ".strict-typing").read_text("utf-8")


# --- P.21b: every translation key the exported code uses ---------------------------------------------------------


def _real_copy(tmp_path: Path) -> Path:
    """A copy of the parts of this repository the exporter reads."""
    import shutil

    root = tmp_path / "repo"
    shutil.copytree(REPO_ROOT / "integration", root / "integration")
    shutil.copytree(REPO_ROOT / "custom" / "overlay", root / "custom" / "overlay")
    shutil.copytree(REPO_ROOT / "tests_core", root / "tests_core", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "docs" / "core").mkdir(parents=True)
    shutil.copy2(REPO_ROOT / exporter.DEFAULT_MAP, root / exporter.DEFAULT_MAP)
    return root


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(("entity", "sensor", "firmware_version"), id="literal"),
        pytest.param(("entity", "sensor", "outdoor_temperature"), id="helper-call-site"),
        pytest.param(("entity", "binary_sensor", "cause_water"), id="declared-enum-set"),
        pytest.param(("exceptions", "command_timeout"), id="literal-type-alias"),
        pytest.param(("issues", "firmware_unsupported"), id="issue-helper"),
        pytest.param(("entity", "sensor", "sd_errors"), id="health-attribute"),
    ],
)
def test_real_tree_missing_key_fails_the_export(tmp_path: Path, path: tuple[str, ...]) -> None:
    """Review item 4: deleting any key the exported code uses fails the export."""
    root = _real_copy(tmp_path)
    strings_path = root / "integration" / DOMAIN / "strings.json"
    strings = json.loads(strings_path.read_text("utf-8"))
    node = strings
    for part in path[:-1]:
        node = node[part]
    del node[path[-1]]
    strings_path.write_text(json.dumps(strings, indent=2) + "\n", "utf-8")
    problems = _expect_error(root, 29)
    assert any(f"{path[-1]!r}" in p and "strings.json" in p for p in problems), problems


def test_real_tree_resolves_every_key() -> None:
    """The unmodified tree resolves every translation key: no note, no problem."""
    export = exporter.build_export(REPO_ROOT, 29)
    assert not [n for n in export.notes if "cannot" in n]


_K_ALIAS = (
    "from typing import Literal\n\ntype K = Literal['not_connected', 'gone_key']\n\n"
    "def _err(key: K):\n    return HomeAssistantError(translation_domain=D, translation_key=key)\n"
)


@pytest.mark.parametrize(
    ("switch", "message"),
    [
        pytest.param(_K_ALIAS, "translation_key 'gone_key' is not in strings.json exceptions", id="literal-alias"),
        pytest.param(
            "def _row(key):\n    return Desc(translation_key=key)\n\nROWS = [_row('pulse'), _row('absent')]\n",
            "translation_key 'absent' is not in strings.json entity.switch",
            id="call-site",
        ),
        pytest.param(
            "def f(x):\n    key = 'pulse' if x else 'nope2'\n    return Desc(translation_key=key)\n",
            "translation_key 'nope2' is not in strings.json entity.switch",
            id="local-ifexp",
        ),
        pytest.param(
            "def _row(key):\n    return Desc(translation_key=key)\n\ndef g(v):\n    return _row(v.name)\n",
            "cannot be resolved statically",
            id="unresolvable-caller",
        ),
        pytest.param(
            "def f(c):\n    return Desc(translation_key=f'zz_{c.value}')\n",
            "cannot be resolved statically",
            id="undeclared-fstring",
        ),
        pytest.param(
            "X = {'key': 'k', 'translation_key': 'dict_key'}\n",
            "translation_key 'dict_key' is not in strings.json entity.switch",
            id="dict-entry",
        ),
        pytest.param(
            "TEMP = Desc(translation_key='temp')\n",
            "translation_key 'temp' is not in strings.json entity.switch",
            id="wrong-platform",
        ),
    ],
)
def test_translation_key_resolution(tmp_path: Path, switch: str, message: str) -> None:
    """Literal aliases, call sites, local variables and dict entries resolve; anything else is an error."""
    root = make_repo(tmp_path, files={"switch.py": '"""Switch."""\n' + switch})
    problems = _expect_error(root, 2)
    assert any(message in p for p in problems), problems


def test_declared_computed_keys_are_required(tmp_path: Path) -> None:
    """A computed key set declared in the map: every member must exist, and a stale declaration is an error."""
    export_map = default_map()
    export_map["computed_translation_keys"] = [
        {
            "module": "switch.py",
            "expression": "f'cause_{c.value}'",
            "section": "entity.switch",
            "keys": ["cause_a", "cause_b"],
        }
    ]
    switch = '"""Switch."""\ndef f(c):\n    return Desc(translation_key=f\'cause_{c.value}\')\n'
    root = make_repo(tmp_path, export_map=export_map, files={"switch.py": switch})
    assert any("translation_key 'cause_b' is not in strings.json entity.switch" in p for p in _expect_error(root))
    (root / "integration" / DOMAIN / "switch.py").write_text('"""Switch."""\n', "utf-8")
    assert any("stale computed_translation_keys entry" in p for p in _expect_error(root))


def test_unused_helper_parameter_needs_no_keys(tmp_path: Path) -> None:
    """A helper nobody calls names no key; nothing to check and no note."""
    root = make_repo(
        tmp_path, files={"switch.py": '"""Switch."""\n\ndef f(key):\n    return Desc(translation_key=key)\n'}
    )
    assert exporter.build_export(root, 1).notes == []


# --- P.21b: the custom-only guard covers exported tests ---------------------------------------------------------


@pytest.mark.parametrize(
    "source",
    [
        pytest.param("from custom_components.loxone_miniserver import const\n", id="custom-components"),
        pytest.param("from homeassistant.components.loxone_miniserver.compat import hooks\n", id="core-compat"),
        pytest.param("from homeassistant.components.loxone_miniserver import takeover\n", id="core-takeover"),
        pytest.param("import pytest_homeassistant_custom_component\n", id="phcc"),
        pytest.param("from homeassistant.components.loxone_miniserver.const import LEGACY_COMPAT\n", id="name"),
        pytest.param("from homeassistant.components.loxone_miniserver.overlay_only import X\n", id="overlay"),
    ],
)
def test_custom_only_import_in_an_exported_test_fails(tmp_path: Path, source: str) -> None:
    """Review item 5: a row test importing custom-only code stops the export."""
    root = make_repo(tmp_path)
    (root / "tests_core" / DOMAIN / "test_init.py").write_text(source, "utf-8")
    assert any(p.startswith("test test_init.py:1:") for p in _expect_error(root)), _expect_error(root)


def test_exported_test_may_import_the_core_integration(tmp_path: Path) -> None:
    """The supported spelling in core tests passes the guard."""
    root = make_repo(tmp_path)
    (root / "tests_core" / DOMAIN / "test_init.py").write_text(
        "from homeassistant.components.loxone_miniserver.const import DOMAIN\nfrom . import setup_integration\n",
        "utf-8",
    )
    assert "test_init.py" in exporter.build_export(root, 1).tests


def test_declared_key_sets_match_the_code() -> None:
    """The map's computed key sets are the code's own sets, so a declaration cannot drift from the code."""
    from aioloxone.controls.security import SmokeCause
    from custom_components.loxone_miniserver import energy, health, services

    declared = {
        (entry.module, entry.expression): set(entry.keys)
        for entry in exporter.load_map(REPO_ROOT / exporter.DEFAULT_MAP).computed_keys
    }
    # The private tables are the code's own source of these keys; that is what the declaration must equal.
    renames = services._LEGACY_FIELD_RENAMES  # noqa: SLF001
    periods = energy._PERIODS  # noqa: SLF001
    assert declared == {
        ("binary_sensor.py", "f'cause_{cause.value}'"): {f"cause_{cause.value}" for cause in SmokeCause},
        ("health.py", "key.key"): {key.key for key in health.HEALTH_KEYS},
        ("services.py", "f'legacy_field_{field}'"): {f"legacy_field_{field}" for field in renames},
        ("energy.py", "f'total_{period.lower()}'"): {f"total_{period.lower()}" for period in periods},
        ("energy.py", "f'total_neg_{period.lower()}'"): {f"total_neg_{period.lower()}" for period in periods},
        # energy.py builds them over range(1, 8): the wallbox's seven charge-power readings
        ("energy.py", "f'charge_power_{index}'"): {f"charge_power_{index}" for index in range(1, 8)},
    }


# --- P.21c: the cuts an export of a partial file set needs -------------------------------------------


def _registrations(text: str) -> dict[str, list[str]]:
    """The two registration tuples of an exported ``const.py``, as the module names it lists."""
    import ast

    tree = ast.parse(text)
    found: dict[str, list[str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign | ast.AnnAssign) or not isinstance(node.value, ast.Tuple | ast.List):
            continue
        for name in exporter._string_targets(node):  # noqa: SLF001 - the exporter's own helper
            if name in {"PLATFORMS", "FEATURES"}:
                found[name] = [exporter._module_of(item, "const.py") for item in node.value.elts]  # noqa: SLF001
    return found


def test_const_keeps_one_line_per_exported_module() -> None:
    """Part A1: PR 1 registers the switch and no feature; the last row registers all 17 and 12, uncut."""
    one = exporter.build_export(REPO_ROOT, 1)
    const = one.component["const.py"].decode()
    # FEATURES ships with row 8, its first reader (review P.23a M2): gone wholesale, not emptied.
    assert _registrations(const) == {"PLATFORMS": ["switch"]}
    assert "FEATURES" not in const
    assert "\n\n\n" not in const
    assert "ha_const.CONF_" not in const
    eight = exporter.build_export(REPO_ROOT, 8, with_closure=True)
    assert _registrations(eight.component["const.py"].decode())["FEATURES"] == [
        "selective",
        "value_links",
        "unsupported",
        "services",
    ]
    assert "alarm_control_panel" in one.cuts["const.py"]
    last = exporter.build_export(REPO_ROOT, 29)
    assert _registrations(last.component["const.py"].decode()) == {
        "PLATFORMS": [
            "alarm_control_panel",
            "binary_sensor",
            "button",
            "camera",
            "climate",
            "cover",
            "event",
            "fan",
            "light",
            "media_player",
            "number",
            "scene",
            "select",
            "sensor",
            "switch",
            "text",
            "weather",
        ],
        "FEATURES": [
            "structure_cache",
            "issues",
            "duplicate_ids",
            "selective",
            "dynamic",
            "value_links",
            "unsupported",
            "coordinator",
            "services",
            "stale",
            "options_flow",
            "subentry_flow",
        ],
    }
    assert "const.py" not in last.cuts
    source = (REPO_ROOT / "integration" / DOMAIN / "const.py").read_text(encoding="utf-8")
    assert ast.dump(ast.parse(last.component["const.py"])) == ast.dump(ast.parse(source))


@pytest.mark.parametrize(
    ("const", "message"),
    [
        pytest.param(
            CONST.replace("    ha_const.Platform.SENSOR,\n", "").replace(
                'FEATURES: Final[tuple[str, ...]] = (\n    "sensor",\n    "switch",\n)\n', ""
            ),
            "the map declares the registration tuple FEATURES",
            id="missing-tuple",
        ),
        pytest.param(
            CONST.replace("    ha_const.Platform.SENSOR,\n", "    SENSOR_PLATFORM,\n"),
            "cannot tell which module SENSOR_PLATFORM registers",
            id="unmappable-line",
        ),
        pytest.param(
            CONST.replace('    "sensor",\n', '    "ghost",\n'),
            "FEATURES registers ghost, which no module of the package is",
            id="unknown-module",
        ),
    ],
)
def test_a_registration_the_exporter_cannot_cut_fails(tmp_path: Path, const: str, message: str) -> None:
    """A tuple the file lacks, a line it cannot map, and a line naming no module all stop the export."""
    root = make_repo(tmp_path, files={"const.py": const})
    assert any(message in p for p in _expect_error(root)), _expect_error(root)


def test_a_registration_tuple_a_member_cut_carried_out_is_not_missing(tmp_path: Path) -> None:
    """Review P.23a M2: FEATURES scheduled out of PR 1 is absent on purpose — the export proceeds.

    Proven non-vacuous: without the already-cut tolerance in cut_registrations,
    this export raises "the map declares the registration tuple FEATURES".
    """
    export_map = default_map()
    export_map["members_from"] = {"const.py": {"FEATURES": 2}}
    root = make_repo(tmp_path, export_map=export_map)
    text = exporter.build_export(root, 1).component["const.py"].decode()
    assert "FEATURES" not in text
    # the tolerance names the tuple, so a second declaration it cannot account for still fails
    assert "PLATFORMS" in text


def test_the_already_cut_tolerance_does_not_overmatch(tmp_path: Path) -> None:
    """A cut labelled FEATURES accounts for FEATURES, not for a tuple it merely starts.

    Proven non-vacuous: matching on ``label.startswith(tuple_name)`` without the
    space lets this export through.
    """
    export_map = default_map()
    export_map["registrations"]["tuples"] = ["PLATFORMS", "FEATURE"]
    export_map["members_from"] = {"const.py": {"FEATURES": 2}}
    root = make_repo(tmp_path, export_map=export_map)
    assert any("registration tuple FEATURE," in p for p in _expect_error(root)), _expect_error(root)


def test_scheduled_member_goes_whole_and_its_imports_with_it(tmp_path: Path) -> None:
    """Part A3: a member of a later row leaves with its decorator, section divider and unused imports."""
    flow = '''"""Flow."""

import asyncio
from typing import TYPE_CHECKING, override

from .const import DOMAIN

if TYPE_CHECKING:
    from .late import Late


class Flow:
    """Flow."""

    async def async_step_user(self, user_input=None):
        """User step."""
        return self.async_show_form(step_id="user")

    # ------------------------------------------------------------------------------ dhcp

    @override
    async def async_step_dhcp(self, discovery_info):
        """Discovery step of a later row."""
        await asyncio.sleep(1)
        return None
'''
    export_map = default_map()
    export_map["members_from"] = {"config_flow.py": {"async_step_dhcp": 2}}
    root = make_repo(tmp_path, export_map=export_map, files={"config_flow.py": flow})
    text = exporter.build_export(root, 1).component["config_flow.py"].decode()
    assert "async_step_dhcp" not in text
    assert "late" not in text  # the TYPE_CHECKING block it emptied went with it
    assert "# ----" not in text  # the divider labelled only that member
    assert "import asyncio" not in text
    assert "async def async_step_user" in text
    assert text.endswith('return self.async_show_form(step_id="user")\n')


def test_a_marker_names_a_module_or_a_scheduled_member(tmp_path: Path) -> None:
    """Part A2: `# feature:` drops a line with what brings it, and an owner it cannot resolve fails."""
    switch = '''"""Switch."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sensor import Temp  # feature: sensor


class Pulse:
    """Entity."""

    _attr_translation_key = "pulse"
    temp: Temp | None = None  # feature: sensor
'''
    root = make_repo(tmp_path, files={"switch.py": switch})
    text = exporter.build_export(root, 1).component["switch.py"].decode()
    assert "from .sensor import Temp" not in text
    assert "temp: Temp" not in text
    assert "if TYPE_CHECKING" not in text
    assert '_attr_translation_key = "pulse"' in text
    (root / "integration" / DOMAIN / "switch.py").write_text(
        switch.replace("# feature: sensor", "# feature: ghost"), "utf-8"
    )
    assert any(
        "`# feature: ghost` names neither a scheduled member of switch nor a module" in p for p in _expect_error(root)
    ), _expect_error(root)


@pytest.fixture
def misplaced_fallback(tmp_path: Path) -> Path:
    """Place an inverse marker on a live assignment."""
    switch = """

def get_value() -> int:
    value = 0
    value = 1  # feature: !switch
    result = value + 1
    return result
"""
    return make_repo(tmp_path, files={"switch.py": SWITCH + switch}, export_map=default_map())


def test_export_rejects_misplaced_fallback(misplaced_fallback: Path) -> None:
    """Raise an export error before cutting a live statement."""
    with pytest.raises(exporter.ExportError, match=r"switch\.py:\d+: .*must follow a return"):
        exporter.build_export(misplaced_fallback, 1)


def test_custom_build_rejects_misplaced_fallback(misplaced_fallback: Path) -> None:
    """Raise a layout error before cutting a live statement."""
    builder = load_script("build_custom")
    with pytest.raises(builder.LayoutError, match=r"switch\.py:\d+: .*must follow a return"):
        builder.build_tree(misplaced_fallback)


def test_fallback_before_plain_return(tmp_path: Path) -> None:
    """Keep a fallback before the feature ships and always retain the plain return."""
    switch = """

def get_info(room: str | None) -> Info:
    info = Info()
    if room:  # feature: !sensor
        info.area = room
    return info
"""
    root = make_repo(tmp_path, files={"switch.py": SWITCH + switch}, export_map=default_map())
    builder = load_script("build_custom")
    early = exporter.build_export(root, 1).component["switch.py"]
    later = exporter.build_export(root, 2).component["switch.py"]
    custom = builder.build_tree(root)["switch.py"]

    assert b"    if room:\n        info.area = room\n    return info\n" in early
    assert b"    info = Info()\n    return info\n" in later
    assert b"    info = Info()\n    return info\n" in custom


@pytest.mark.parametrize(
    "fallback",
    [
        # live control flow before the final return (the hub_model shape)
        "    if value == 0:  # feature: !sensor\n        return 1\n",
        # a plain statement before the final return
        "    log(value)  # feature: !sensor\n",
        # an if that assigns a local name, not an attribute of the returned name
        "    if value == 0:  # feature: !sensor\n        value = 1\n",
        # an if with an else branch
        "    if value:  # feature: !sensor\n        info.a = 1\n    else:\n        info.a = 2\n",
        # a call in the condition or in the assigned value
        "    if connect(value):  # feature: !sensor\n        value.a = 1\n",
        "    if value:  # feature: !sensor\n        value.a = make()\n",
    ],
)
def test_live_statement_before_plain_return_is_rejected(tmp_path: Path, fallback: str) -> None:
    """Refuse a marker that would cut live code just before a function's final return."""
    switch = "\n\ndef get_value(value: int, info: Info) -> int:\n" + fallback + "    return value\n"
    root = make_repo(tmp_path, files={"switch.py": SWITCH + switch}, export_map=default_map())
    builder = load_script("build_custom")
    with pytest.raises(exporter.ExportError, match="feature: !sensor"):
        exporter.build_export(root, 2)
    with pytest.raises(builder.LayoutError, match="feature: !sensor"):
        builder.build_tree(root)


def test_export_strips_retained_feature_markers(tmp_path: Path) -> None:
    """Keep marked text with its feature while removing the scheduling syntax."""
    switch = '''"""Switch.

The sensor supplies the second reading.  # feature: sensor
"""

VALUE = 1  # feature: sensor


def send(code):
    """Send."""
    return call(
        "first",
        code=code,  # feature: sensor
    )
'''
    root = make_repo(tmp_path, files={"switch.py": switch})

    before = exporter.build_export(root, 1).component["switch.py"].decode()
    after = exporter.build_export(root, 2).component["switch.py"].decode()

    assert "# feature:" not in after
    assert ast.get_docstring(ast.parse(after)) == "Switch.\n\nThe sensor supplies the second reading."
    assert "VALUE = 1" in after
    assert "code=code" in after
    assert "The sensor supplies the second reading." not in before
    assert "VALUE = 1" not in before
    assert 'return call("first")' in before


def test_a_marker_on_one_line_of_a_statement_drops_just_that_line(tmp_path: Path) -> None:
    """P.23b2 M2: a marker may sit on one element of a multi-line statement; only that line leaves.

    Non-vacuity: without the line-level fallback the two marked lines start no statement and the
    cut is silently skipped, so the secured keyword and the ``Literal`` member ride into PR 1.
    """
    switch = '''"""Switch."""

from typing import Literal


def send(code):
    """Send."""
    return call(
        "jdev/sps/io",
        code=code,  # feature: late_feature
        extra=1,
    )


Key = Literal[
    "plain",
    "secured",  # feature: late_feature
]
'''
    text = _export_switch(tmp_path, switch, "late_feature")
    assert "code=code" not in text
    assert "extra=1," in text
    assert '"secured"' not in text
    assert '"plain"' in text


def test_a_line_cut_that_would_break_the_file_names_the_guidance(tmp_path: Path) -> None:
    """A marker on a continuation line the rest of the statement needs is the exporter's error, not a SyntaxError.

    Non-vacuity: without the parse check the export writes ``total = (1 +`` and the child import test
    (or core) is what breaks.
    """
    switch = '''"""Switch."""


def send(code):
    """Send."""
    total = 1 + code + (
        2
    )  # feature: late_feature
    return total
'''
    problems = _expect_error(_switch_root(tmp_path, switch, "late_feature"))
    assert any("leaves text that is not Python" in p and "starts a statement" in p for p in problems), problems


def _switch_root(tmp_path: Path, switch: str, cut: str) -> Path:
    """The repository ``_export_switch`` would build, for the tests that expect it to fail."""
    export_map = default_map()
    del export_map["computed_translation_keys"]
    export_map["members_from"] = {"switch.py": {cut: 2}}
    return make_repo(tmp_path, export_map=export_map, files={"switch.py": switch})


def test_a_partial_single_line_import_loses_the_unused_name(tmp_path: Path) -> None:
    """One line, two names: the cut name leaves the statement, the kept name stays (the P.23a entity import).

    Non-vacuity: with `_prune_imports`' early return back (only `removed`, not
    `replacements`), `late` stays on the line and the first assert fails.
    """
    switch = '''"""Switch."""

from . import keeper, late


def uses() -> str:
    """Only the keeper."""
    return keeper.NAME


def also() -> str:
    """Of a later row."""
    return late.NAME
'''
    export_map = default_map()
    del export_map["computed_translation_keys"]
    export_map["members_from"] = {"switch.py": {"also": 2}}
    root = make_repo(tmp_path, export_map=export_map, files={"switch.py": switch})
    text = exporter.build_export(root, 1).component["switch.py"].decode()
    assert "from . import keeper\n" in text
    assert "late" not in text


def _export_switch(tmp_path: Path, switch: str, cut: str, *, label: str = "") -> str:
    """PR 1's export of ``switch`` with ``cut`` scheduled to row 2."""
    export_map = default_map()
    del export_map["computed_translation_keys"]
    export_map["members_from"] = {"switch.py": {cut: 2}}
    root = make_repo(tmp_path / (label or cut), export_map=export_map, files={"switch.py": switch})
    text: str = exporter.build_export(root, 1).component["switch.py"].decode()
    return text


def test_entity_keys_follow_translation_sites_not_colliding_literals(tmp_path: Path) -> None:
    """A strings key only rides an exported platform while a resolved ``translation_key`` site can set it.

    Non-vacuity (review P.23b M1 #1): keying ``entity`` on the literal pool instead keeps
    ``unused``, whose string appears in the file only as an unrelated dictionary key.
    """
    switch = '''"""Switch."""

from .const import DOMAIN

MODES = {"unused": 1}


class Pulse:
    """Entity."""

    _attr_translation_key = "pulse"

    def cause(self, kind):
        """Built at runtime."""
        return Desc(translation_key=f"cause_{kind}")
'''
    strings = copy.deepcopy(BASE_STRINGS)
    del strings["exceptions"]["sensor_only"]
    export_map = default_map()
    root = make_repo(tmp_path, export_map=export_map, files={"switch.py": switch}, strings=strings)
    entity = _strings(exporter.build_export(root, 1))["entity"]["switch"]
    assert sorted(entity) == ["cause_a", "pulse"]


def test_a_computed_all_entry_stays_alone(tmp_path: Path) -> None:
    """_prune_exports: a computed element means the author's __all__ is not touched.

    Non-vacuity: dropping the computed-entry guard rewrites this __all__ and
    loses the expression.
    """
    switch = '''"""Switch."""

__all__ = ["keeper", f"dyn_{1 + 1}", "also"]


def keeper() -> str:
    """Here."""
    return "k"


def also() -> str:
    """Of a later row."""
    return "a"
'''
    text = _export_switch(tmp_path, switch, "also")
    assert '__all__ = ["keeper", f"dyn_{1 + 1}", "also"]' in text


def test_a_non_list_all_stays_alone(tmp_path: Path) -> None:
    """_prune_exports: an __all__ that is not a list literal is not a name list to prune.

    Non-vacuity: without the non-list guard the tuple's names get rewritten.
    """
    switch = '''"""Switch."""

__all__ = ("keeper", "also")


def keeper() -> str:
    """Here."""
    return "k"


def also() -> str:
    """Of a later row."""
    return "a"
'''
    text = _export_switch(tmp_path, switch, "also")
    assert '__all__ = ("keeper", "also")' in text


def test_an_all_left_without_names_goes_whole(tmp_path: Path) -> None:
    """_prune_exports: the last name cut takes the empty __all__ with it.

    Non-vacuity: keeping the empty assignment exports an __all__ naming
    nothing; the assert below fails on either an empty list or a stranded
    ``__all__ = []``.
    """
    switch = '''"""Switch."""

__all__ = ["also"]


def also() -> str:
    """Of a later row."""
    return "a"
'''
    text = _export_switch(tmp_path, switch, "also")
    assert "__all__" not in text
    # the kept-name branch too: the remaining name stays, the cut name goes
    both = _export_switch(
        tmp_path,
        switch.replace('["also"]', '["also", "keeper"]') + '\ndef keeper() -> str:\n    """Here."""\n    return "k"\n',
        "also",
        label="both",
    )
    assert '__all__ = [\n    "keeper",\n]\n' in both


def test_real_pr1_runtime_drops_the_marked_fields_and_imports() -> None:
    """Keep the live session and required plan while the later runtime fields are cut."""
    export = exporter.build_export(REPO_ROOT, 1)
    text = export.component["runtime.py"].decode()
    for gone in (
        "    health: LoxoneHealthCoordinator",
        "    structure_watch: StructureWatch",
        "    message_center_sensors: dict[str, MessageCenterSensorView]",
        "    covers: dict[str, LoxoneCover]",
        "LoxoneCover",
        "StructureWatch",
        "Structure",
        "    serial: str",
        "_no_plan",
    ):
        assert gone not in text, gone
    for kept in (
        "    session: MiniserverClient",
        "    plan: EntryPlan\n",
        "type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]",
    ):
        assert kept in text, kept
    assert "if TYPE_CHECKING:" in text  # the rest of the block stays
    assert b"StructureChanged" not in export.component["entry.py"]


def test_real_pr1_config_flow_drops_the_later_steps_and_still_imports(tmp_path: Path) -> None:
    """PR 1 exposes the user and reauth steps without importing the switch platform."""
    export = exporter.build_export(REPO_ROOT, 1)
    text = export.component["config_flow.py"].decode()
    for gone in (
        "async def async_step_dhcp",
        "async_step_discovery_confirm",
        "async_step_reconfigure",
        "def _host_updates",
        "DHCP_PROBE_PORT",
        "DhcpServiceInfo",
    ):
        assert gone not in text, gone
    assert "async def async_step_user" in text
    assert "async def _async_validate" in text
    result = _import_exported(export, tmp_path)
    assert result["steps"] == ["async_step_user", "async_step_reauth", "async_step_reauth_confirm"]
    assert result["platforms"] == ["switch"]
    assert result["features"] == []
    assert set(result["modules"]) <= {
        f"pr1_export_probe.{name.removesuffix('.py')}"
        for name in export.component
        if name.endswith(".py") and name not in {"__init__.py", "switch.py"}
    }


def test_real_token_helper_rides_the_reauth_pull_request() -> None:
    """WP P.22e, retargeted by WP P.23b B3: the token-stripping helper ships with reauth in PR 1."""
    one = exporter.build_export(REPO_ROOT, 1).component["config_flow.py"].decode()
    assert "_without_token" in one
    assert "TOKEN_DATA_KEYS" in one
    three = exporter.build_export(REPO_ROOT, 3).component["config_flow.py"].decode()
    assert "_without_token" in three
    assert "TOKEN_DATA_KEYS" in three


_PROBE = """\
import importlib, importlib.util, json, sys
from pathlib import Path

root = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location(
    "pr1_export_probe", root / "__init__.py", submodule_search_locations=[str(root)]
)
module = importlib.util.module_from_spec(spec)
sys.modules["pr1_export_probe"] = module
spec.loader.exec_module(module)
config_flow = importlib.import_module("pr1_export_probe.config_flow")
const = importlib.import_module("pr1_export_probe.const")
print(json.dumps({
    "steps": [name for name in vars(config_flow.LoxoneConfigFlow) if name.startswith("async_step_")],
    "platforms": [platform.value for platform in const.PLATFORMS],
    "features": list(getattr(const, "FEATURES", ())),
    "modules": sorted(name for name in sys.modules if name.startswith("pr1_export_probe.")),
}))
"""


def _import_exported(export: Any, tmp_path: Path) -> dict[str, Any]:
    """Import the exported files as one package, in a child process, and report what loaded.

    A child process on purpose: ``ConfigFlow``'s metaclass registers the flow class
    for the domain at import, so an in-process import of the export would take the
    integration's flow handler away from every later test in the session.
    """
    import os
    import subprocess
    import sys

    root = tmp_path / "pr1_export_probe"
    root.mkdir()
    for name, data in export.component.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    env = {key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "COV_CORE_SOURCE"}}
    result = subprocess.run(
        [sys.executable, "-c", _PROBE, str(root)], env=env, capture_output=True, text=True, check=False, timeout=120
    )
    assert result.returncode == 0, result.stderr[-3000:]
    loaded: dict[str, Any] = json.loads(result.stdout)
    return loaded


# --- P.21c: a constant or an alias binds in the module that defines it (review item 3) ---------------


def _drop_key(root: Path, path: tuple[str, ...]) -> None:
    """Delete one key from a copy of the real ``strings.json``."""
    strings_path = root / "integration" / DOMAIN / "strings.json"
    strings = json.loads(strings_path.read_text(encoding="utf-8"))
    node = strings
    for part in path[:-1]:
        node = node[part]
    del node[path[-1]]
    strings_path.write_text(json.dumps(strings, indent=2) + "\n", "utf-8")


def test_an_unrelated_type_alias_does_not_shadow_a_missing_key(tmp_path: Path) -> None:
    """Review item 3: a ``Literal`` alias of the same name in another module is not the code's binding."""
    root = _real_copy(tmp_path)
    _drop_key(root, ("exceptions", "secured_code_wrong"))
    assert any("'secured_code_wrong'" in p for p in _expect_error(root, 29)), "the key itself must fail"
    weather = root / "integration" / DOMAIN / "weather.py"
    weather.write_text(
        weather.read_text(encoding="utf-8") + '\n\ntype CommandErrorKey = Literal["not_connected"]\n', "utf-8"
    )
    problems = _expect_error(root, 29)
    assert any("'secured_code_wrong'" in p for p in problems), problems


def test_an_unrelated_constant_does_not_shadow_a_missing_issue_key(tmp_path: Path) -> None:
    """Review item 3: a constant of the same name in another module is not the code's binding either."""
    root = _real_copy(tmp_path)
    _drop_key(root, ("issues", "miniserver_replaced"))
    assert any("'miniserver_replaced'" in p for p in _expect_error(root, 29)), "the key itself must fail"
    subentry = root / "integration" / DOMAIN / "subentry_flow.py"
    subentry.write_text(
        subentry.read_text(encoding="utf-8") + '\n\nISSUE_KEY_REPLACED = "firmware_unsupported"\n', "utf-8"
    )
    problems = _expect_error(root, 29)
    assert any("'miniserver_replaced'" in p for p in problems), problems


def test_a_constant_binds_through_an_explicit_import(tmp_path: Path) -> None:
    """The other side: `from .issues import ISSUE_KEY_REPLACED` resolves to the constant its module defines."""
    root = _real_copy(tmp_path)
    replaced = (root / "integration" / DOMAIN / "replaced.py").read_text(encoding="utf-8")
    assert "from .issues import ISSUE_DATA_ENTRY_ID, ISSUE_KEY_REPLACED" in replaced
    exporter.build_export(root, 29)  # the real tree resolves it, or the export would already have failed
    _drop_key(root, ("issues", "miniserver_replaced"))
    problems = _expect_error(root, 29)
    assert any("issues.py:" in p and "'miniserver_replaced'" in p for p in problems), problems


def test_a_name_it_cannot_bind_is_reported(tmp_path: Path) -> None:
    """Review item 3: a name no module binds is an unresolved binding, not a guess."""
    switch = '"""Switch."""\n\nfrom .const import NOT_DEFINED\n\nX = Desc(translation_key=NOT_DEFINED)\n'
    root = make_repo(tmp_path, files={"switch.py": switch})
    assert any("translation_key NOT_DEFINED cannot be resolved statically" in p for p in _expect_error(root))


def test_a_constant_binds_through_a_module_alias(tmp_path: Path) -> None:
    """Review item 3: `from . import const` then `const.CONF_MODE` resolves to that module's constant."""
    switch = '"""Switch."""\n\nfrom . import const\n\nX = Desc(translation_key=const.CONF_MODE)\n'
    root = make_repo(tmp_path, files={"switch.py": switch})
    assert any("translation_key 'mode' is not in strings.json entity.switch" in p for p in _expect_error(root))


# --- P.21c: evidence for the quality-scale claims (review items 1 and 2) ------------------------------

_SERVICES = '''"""Actions."""


@callback
def async_setup_services(hass):
    """Register the domain's actions."""
    async_register_admin_service(hass, "loxone_miniserver", "quick_shade", _handle, schema=None)
'''


def test_an_initializer_only_test_package_is_no_evidence(tmp_path: Path) -> None:
    """Review item 1: a package initializer or a fixture module holds no test case, so the rule stays todo."""
    export_map = default_map()
    export_map["prs"][1]["tests"] = ["__init__.py", "conftest.py"]
    export_map["prs"][1]["quality_scale"]["test-coverage"] = "done"
    root = make_repo(tmp_path, export_map=export_map)
    (root / "tests_core" / DOMAIN / "conftest.py").write_text('"""Fixtures."""\n\nimport pytest\n', "utf-8")
    export = exporter.build_export(root, 1)
    assert yaml.safe_load(export.component["quality_scale.yaml"])["rules"]["test-coverage"] == "todo"
    assert (
        "quality_scale: test-coverage claimed done but the export carries no core tests; written as todo"
        in export.warnings
    )


def test_a_test_file_with_a_test_case_is_evidence(tmp_path: Path) -> None:
    """The positive side: one exported file with a test case backs the claim, an initializer alone does not."""
    export_map = default_map()
    export_map["prs"][1]["tests"] = ["__init__.py", "test_init.py"]
    export_map["prs"][1]["quality_scale"]["test-coverage"] = "done"
    root = make_repo(tmp_path, export_map=export_map)
    rules = yaml.safe_load(exporter.build_export(root, 1).component["quality_scale.yaml"])["rules"]
    assert rules["test-coverage"] == "done"


def test_action_exemption_follows_the_exported_registrations(tmp_path: Path) -> None:
    """Review item 2: 'adds no actions' holds only while no exported module registers one."""
    export_map = default_map()
    export_map["prs"][1]["quality_scale"]["action-setup"] = {"status": "exempt", "comment": "No actions yet."}
    export_map["prs"][2]["files"] = ["sensor.py", "services.py", "services.yaml"]
    root = make_repo(tmp_path, export_map=export_map, files={"services.py": _SERVICES})
    assert yaml.safe_load(exporter.build_export(root, 1).component["quality_scale.yaml"])["rules"]["action-setup"] == {
        "status": "exempt",
        "comment": "No actions yet.",
    }
    two = exporter.build_export(root, 2)
    assert yaml.safe_load(two.component["quality_scale.yaml"])["rules"]["action-setup"] == "todo"
    assert (
        "quality_scale: action-setup claimed exempt but the export registers actions (quick_shade); written as todo"
        in two.warnings
    )


@pytest.mark.parametrize(
    ("services_py", "services_yaml", "message"),
    [
        pytest.param(
            _SERVICES,
            "{}\n",
            "quick_shade: registered in the exported code but not described in services.yaml",
            id="registered-not-described",
        ),
        pytest.param(
            '"""Actions."""\n',
            "quick_shade:\n  fields: {}\n",
            "quick_shade: described in services.yaml but no exported module registers it",
            id="described-not-registered",
        ),
        pytest.param(
            _SERVICES,
            None,
            "services.py registers quick_shade but the export carries no services.yaml",
            id="no-yaml",
        ),
    ],
)
def test_registered_and_described_actions_must_agree(
    tmp_path: Path, services_py: str, services_yaml: str | None, message: str
) -> None:
    """Review item 2: replacing only the descriptor file no longer hides the registrations."""
    export_map = default_map()
    export_map["prs"][2]["files"] = ["sensor.py", "services.py"] + (["services.yaml"] if services_yaml else [])
    root = make_repo(tmp_path, export_map=export_map, files={"services.py": services_py})
    if services_yaml is not None:
        (root / "integration" / DOMAIN / "services.yaml").write_text(services_yaml, "utf-8")
    assert any(message in p for p in _expect_error(root, 2)), _expect_error(root, 2)


def test_a_registration_it_cannot_read_fails(tmp_path: Path) -> None:
    """A registration whose action name is computed stops the export instead of guessing."""
    services_py = (
        '"""Actions."""\n\nHANDLERS = {"quick_shade": _handle}\n\n\n'
        "async_register_admin_service(hass, D, next(iter(HANDLERS)), _handle)\n"
    )
    export_map = default_map()
    export_map["prs"][2]["files"] = ["sensor.py", "services.py", "services.yaml"]
    root = make_repo(tmp_path, export_map=export_map, files={"services.py": services_py})
    assert any("cannot tell which action" in p for p in _expect_error(root, 2)), _expect_error(root, 2)


# --- P.21d: core's own ruff, the comment block, the parameter, a marker that empties a block --------------

#: Core's own ``[tool.ruff]``, no line length: ruff's default of 88 applies. It
#: sorts ``homeassistant`` into the first-party isort section, this repository's
#: pyproject sorts it third-party.
_CORE_PYPROJECT = """\
[tool.ruff]

[tool.ruff.lint.isort]
force-sort-within-sections = true
known-first-party = ["homeassistant"]
known-third-party = ["hassfest"]
combine-as-imports = true
split-on-trailing-comma = false
"""


def _flat(table: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """A nested TOML table as the dotted keys the exporter passes to ruff."""
    flat: dict[str, Any] = {}
    for key, value in table.items():
        if isinstance(value, dict):
            flat |= _flat(value, f"{prefix}{key}.")
        else:
            flat[f"{prefix}{key}"] = value
    return flat


def test_the_export_uses_cores_real_ruff_settings() -> None:
    """Major: core sets no line length, so ruff's default of 88 applies; the exporter must not invent 120."""
    assert _flat(tomllib.loads(_CORE_PYPROJECT)["tool"]["ruff"]) == exporter.CORE_RUFF_CONFIG


def _ruff(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run ruff on ``root`` with the configuration file that root carries."""
    return subprocess.run(
        [sys.executable, "-m", "ruff", *args, "--no-cache"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_strict_pr1_export_is_clean_under_cores_ruff(tmp_path: Path) -> None:
    """Minor 1: the exported tree passes core's isort sections and formatter, not this repository's."""
    export = exporter.build_export(REPO_ROOT, 1)
    core = make_core(tmp_path / "core")
    component_dir, _ = exporter.write_export(export, core, DOMAIN)
    (core / "pyproject.toml").write_text(_CORE_PYPROJECT, encoding="utf-8")
    imports = _ruff(core, "check", "--select", "I")
    assert imports.returncode == 0, imports.stdout + imports.stderr
    formatter = _ruff(core, "format", "--check")
    assert formatter.returncode == 0, formatter.stdout + formatter.stderr
    const = (component_dir / "const.py").read_text(encoding="utf-8")
    assert "PLATFORMS: Final[tuple[Platform, ...]] = (Platform.SWITCH,)" in const
    assert "plan=plan_entry(structure, schemas)," in (component_dir / "__init__.py").read_text(encoding="utf-8")
    runtime = (component_dir / "runtime.py").read_text(encoding="utf-8")
    assert "    from .platform_setup import EntryPlan\n" in runtime
    assert "AddConfigEntryEntitiesCallback" not in runtime


def test_a_cut_statement_takes_its_comment_block(tmp_path: Path) -> None:
    """Minor 2: the `#:` block above a cut statement is that statement's, so it goes with it."""
    flow = '''"""Flow."""

#: The port the DHCP step probes: a DHCP advertisement carries an address.
DHCP_PROBE_PORT = 80

#: The abort a probe answer without a serial lands on.
NO_SERIAL = "no_serial"

# ------------------------------------------------------------------------- helpers


def _helper() -> int:
    """Keep."""
    return 1
'''
    export_map = default_map()
    export_map["members_from"] = {"config_flow.py": {"DHCP_PROBE_PORT": 2}}
    root = make_repo(tmp_path, export_map=export_map, files={"config_flow.py": flow})
    text = exporter.build_export(root, 1).component["config_flow.py"].decode()
    assert "DHCP_PROBE_PORT" not in text
    assert "The port the DHCP step probes" not in text
    assert '#: The abort a probe answer without a serial lands on.\nNO_SERIAL = "no_serial"\n' in text
    assert "def _helper" in text
    assert "\n\n# ------------------------------------------------------------------------- helpers\n" in text


def test_a_scheduled_parameter_leaves_the_signature(tmp_path: Path) -> None:
    """Minor 2: a parameter of a later row leaves the signature, and the keyword-only `*` goes with it."""
    flow = '''"""Flow."""


async def claim(self, serial: str, *, discovered_host: str | None = None) -> None:
    """Claim."""
    print(serial)


async def keep_separators(
    a: int = 1, /, b: str = "x", *args: int, host: str | None = None, **kw: object
) -> None:
    """Keep every separator that still has a parameter."""
    print(a, b, args, kw)
'''
    export_map = default_map()
    export_map["members_from"] = {"config_flow.py": {"discovered_host": 2, "host": 2}}
    root = make_repo(tmp_path, export_map=export_map, files={"config_flow.py": flow})
    text = exporter.build_export(root, 1).component["config_flow.py"].decode()
    assert "async def claim(self, serial: str) -> None:" in text, text
    assert "discovered_host" not in text
    assert 'async def keep_separators(\n    a: int = 1, /, b: str = "x", *args: int, **kw: object\n) -> None:' in text


def test_a_cut_parameter_the_rest_still_names_fails_the_export(tmp_path: Path) -> None:
    """A cut parameter the exported text still names is an error: the docstring that describes it has to go too."""
    flow = '''"""Flow."""


async def claim(self, serial: str, *, discovered_host: str | None = None) -> None:
    """Claim, writing the discovered_host to the entry."""
    print(serial, discovered_host)
'''
    export_map = default_map()
    export_map["members_from"] = {"config_flow.py": {"discovered_host": 2}}
    root = make_repo(tmp_path, export_map=export_map, files={"config_flow.py": flow})
    problems = _expect_error(root)
    assert any(
        "discovered_host is scheduled for a later row but the rest of the module still names it" in p for p in problems
    ), problems


def test_a_marker_that_would_empty_a_block_fails_the_export(tmp_path: Path) -> None:
    """Nit: a marker on a block's only statement is the exporter's own error, not a raw IndentationError."""
    flow = '''"""Flow."""


def _helper() -> None:
    _late()  # feature: sensor
'''
    root = make_repo(tmp_path, files={"config_flow.py": flow})
    problems = _expect_error(root)
    assert problems == [
        "config_flow.py:5: `# feature: sensor` would leave the block started on line 4 empty"
        " (an indented block needs a statement)"
    ]


def test_real_pr1_config_flow_carries_no_cut_step() -> None:
    """Preserve the module docstring while cutting the DHCP step's details."""
    text = exporter.build_export(REPO_ROOT, 1).component["config_flow.py"].decode()
    full = (REPO_ROOT / "integration" / DOMAIN / "config_flow.py").read_text(encoding="utf-8")
    docstring = ast.get_docstring(ast.parse(full))
    assert docstring
    assert ast.get_docstring(ast.parse(text)) == docstring
    assert "DHCP_PROBE_PORT" not in text
    assert "The port the DHCP step probes" not in text
    assert "async def _async_claim_serial(self, serial: str) -> None:" in text
    assert "discovered_host: str | None" not in text
    assert "async def _async_claim_serial(self, serial: str, *, discovered_host: str | None = None) -> None:" in full


def test_real_pr1_config_flow_mentions_only_the_steps_it_carries() -> None:
    """Minor 1 on the real tree: PR 1's flow names no step a later row brings and keeps no state for one.

    Reauth is not in the list: PR 1 ships it (owner decision, review P.23 B3).
    """
    text = exporter.build_export(REPO_ROOT, 1).component["config_flow.py"].decode()
    for word in (
        "reconfigure",
        "dhcp",
        "DHCP",
        "discovered",
        "updates",
        "_SOURCES_WINNING_OVER_PROGRESS",
        "_async_connection_form",
        "_flow_error",
    ):
        assert word not in text, word
    assert "async def async_step_reauth" in text
    assert "self._abort_if_unique_id_configured()" in text
    assert 'return None, {"base": "unknown"}' in text
    full = (REPO_ROOT / "integration" / DOMAIN / "config_flow.py").read_text(encoding="utf-8")
    assert "self._discovered_host" in full
    assert "_abort_if_unique_id_configured(updates=" in full


def _deprecated_undefined_uses(source: bytes) -> list[tuple[int, str]]:
    """Find deprecated sentinel names imported directly or read through an imported module."""
    typing_module = "homeassistant.helpers.typing"
    deprecated_names = {"UNDEFINED", "UndefinedType"}
    module_names = {typing_module}
    found: list[tuple[int, str]] = []
    nodes = list(ast.walk(ast.parse(source)))
    for node in nodes:
        if not isinstance(node, ast.Import | ast.ImportFrom):
            continue
        if isinstance(node, ast.ImportFrom) and node.level:
            continue
        for alias in node.names:
            path = f"{node.module}.{alias.name}" if isinstance(node, ast.ImportFrom) else alias.name
            module, _, name = path.rpartition(".")
            if module == typing_module and name in deprecated_names:
                found.append((node.lineno, name))
            if path == typing_module or typing_module.startswith(f"{path}."):
                bound_name = alias.asname or alias.name
                module_names.add(bound_name + typing_module[len(path) :])
    found.extend(
        (node.lineno, node.attr)
        for node in nodes
        if isinstance(node, ast.Attribute) and node.attr in deprecated_names and ast.unparse(node.value) in module_names
    )
    return found


def _assert_no_deprecated_undefined(*file_sets: dict[str, bytes]) -> None:
    """Check every Python source in the supplied build output."""
    deprecated_uses = [
        (name, line, symbol)
        for files in file_sets
        for name, content in files.items()
        if name.endswith(".py")
        for line, symbol in _deprecated_undefined_uses(content)
    ]
    assert not deprecated_uses


@pytest.mark.parametrize("pr", [1, 24, 29])
def test_real_core_exports_avoid_deprecated_undefined_imports(pr: int) -> None:
    """The Core component and tests use neither deprecated Home Assistant sentinel alias."""
    export = exporter.build_export(REPO_ROOT, pr, with_closure=True)
    _assert_no_deprecated_undefined(export.component, export.tests)


def test_custom_build_avoids_deprecated_undefined_imports() -> None:
    """The custom build, including the takeover overlay, uses neither deprecated alias."""
    builder = load_script("build_custom")
    _assert_no_deprecated_undefined(builder.build_tree(REPO_ROOT))


def _redundant_return_paths(files: dict[str, bytes]) -> list[tuple[str, int]]:
    """Find statements after returns and conditionals that return the same name as the next return."""
    found: list[tuple[str, int]] = []
    for name, source in files.items():
        if not name.endswith(".py"):
            continue
        for node in ast.walk(ast.parse(source)):
            for _, suite in ast.iter_fields(node):
                if not isinstance(suite, list):
                    continue
                for statement, following in pairwise(suite):
                    match statement, following:
                        case ast.Return(), ast.stmt():
                            found.append((name, following.lineno))
                        case (
                            ast.If(body=[ast.Return(value=ast.Name(id=early))], orelse=[]),
                            ast.Return(value=ast.Name(id=late)),
                        ) if early == late:
                            found.append((name, statement.lineno))
    return found


# Row 4 already fails to export because its health sensor translations are missing.
@pytest.mark.parametrize("pr", [1, 2, 3, *range(5, 30)])
def test_real_core_exports_have_no_redundant_return_paths(pr: int) -> None:
    """Discard early-row fallbacks once their feature is present."""
    export = exporter.build_export(REPO_ROOT, pr, with_closure=True)
    assert not _redundant_return_paths(export.component)


def test_custom_build_has_no_redundant_return_paths() -> None:
    """The custom build carries the features and omits the Core-only fallbacks."""
    builder = load_script("build_custom")
    assert not _redundant_return_paths(builder.build_tree(REPO_ROOT))


@pytest.mark.parametrize("pr", [1, 29])
def test_real_core_forms_use_one_required_marker(pr: int) -> None:
    """Use Home Assistant's schema markers and keep conditional certificate verification."""
    export = exporter.build_export(REPO_ROOT, pr, with_closure=True)
    flow = export.component["config_flow.py"].decode()
    assert "from homeassistant.data_entry_flow import AbortFlow, Required" in flow
    assert "probatio.Required(" not in flow
    assert "probatio.Optional(" not in flow
    assert 'visible={"field": CONF_SSL, "value": True}' in flow


def test_real_pr1_devices_suggests_the_room_area() -> None:
    """M3 on the real tree: without the §1.4 pass, PR 1 suggests the room and ships none of its parts."""
    export = exporter.build_export(REPO_ROOT, 1)
    devices = export.component["devices.py"].decode()
    init = export.component["__init__.py"].decode()
    const = export.component["const.py"].decode()
    assert "if (room := control.room) is not None and room.name:" in devices
    assert "info.suggested_area = room.name" in devices
    assert (
        "# The Miniserver's serial is its MAC address.\n        connections={(CONNECTION_NETWORK_MAC, probe.serial)},"
    ) in devices
    assert "track address changes" not in devices
    # the pass, its parameter, its store and its option are all later rows;
    # P.23b2 Major 2: setup ends with the device loop and returns None
    for gone in (
        "USE_ROOM_AREA",
        "_async_apply_area_pass",
        "async_apply_room_areas",
        "async_seed_room_areas",
        "AREA_STORE_VERSION",
        "area_store_key",
        "create_areas",
        "helpers.storage import Store",
        "devices_moved",
        "pairs",
    ):
        assert gone not in devices, gone
    assert "CONF_CREATE_AREAS" not in const
    for gone in ("_async_remove_area_store", "area_store_key", "helpers.storage import Store"):
        assert gone not in init, gone


def test_real_areas_row_ships_the_pass_again() -> None:
    """M3's other half: the row that ships dynamic devices brings the §1.4 pass back whole."""
    export = exporter.build_export(REPO_ROOT, 24, with_closure=True)
    devices = export.component["devices.py"].decode()
    init = export.component["__init__.py"].decode()
    const = export.component["const.py"].decode()
    compact = "".join(devices.split())
    assert "suggested_area" not in devices
    assert "awaitasync_apply_room_areas(hass,entry,controls,create_areas=create_areas)" in compact
    assert "_async_apply_area_pass" in devices
    assert "create_areas: bool | None = None" in devices
    assert "AREA_STORE_VERSION" in devices
    assert "CONF_CREATE_AREAS" in const
    assert "await _async_remove_area_store(hass, entry)" in init


def test_real_pr1_switch_ships_only_the_plain_rows() -> None:
    """M2 #4 + M5 + M4 on the real tree: PR 1's switch.py is the two plain rows alone."""
    export = exporter.build_export(REPO_ROOT, 1)
    switch = export.component["switch.py"].decode()
    assert 'key="switch",' in switch
    assert 'key="timed_switch",' in switch
    # the four late rows: builder functions, their `SCHEMAS +=` lines and their parts
    for gone in (
        "_mute_schemas",
        "_comfort_override_schemas",
        "_lcv2_presence_schemas",
        "_zone_presence_schemas",
        "mute_is_on",
        "comfort_override",
        "lcv2_presence",
        "zone_presence",
        "presence_command",
        "COMFORT_OVERRIDE_REASON",
        "_PRESENCE",
        "IntercomV2",
        "IRoomControllerV2",
        "LightControllerV2",
        "AudioZoneV2",
        "EntityCategory",
        "unique_ids",
        "ATTR_DEACTIVATION_DELAY",
        "timed_switch_attributes",
    ):
        assert gone not in switch, gone
    # P.23b2 Major 2: the timed row's parts are markers, not floors — the
    # countdown constants, its recorder exclusion, the total subscription and
    # the attribute function all leave with their row
    for gone in (
        "attrs_fn=timed_switch_attributes,",
        "_unrecorded_attributes",
        "_COUNTDOWN",
        "_DELAY_TOTAL",
        "deactivationDelayTotal",
    ):
        assert gone not in switch, gone
    # M5: the kind guess is explained where it happens
    assert "switches a comfort block off" in switch
    # the four rows' strings are not exported either
    strings = _strings(export)
    assert set(strings.get("entity", {}).get("switch", {})) == set()


def test_real_pr1_entity_ships_no_lock_attributes() -> None:
    """The entity base carries no extension callbacks, attributes or recorder exclusions."""
    export = exporter.build_export(REPO_ROOT, 1)
    entity = export.component["entity.py"].decode()
    const = export.component["const.py"].decode()
    assert "SHARED_ATTRIBUTES" not in entity
    assert "_unrecorded_attributes" not in entity
    assert "LOCK_ATTRIBUTES" not in entity
    assert "extra_state_attributes" not in entity
    assert "attrs_fn" not in entity
    assert "available_fn" not in entity
    assert "_subscribe(self, name: str, uuid: str) -> None:" in entity
    assert "_shared_state_attributes" not in entity
    assert "ATTR_LOCKED" not in entity
    assert 'LOCK_STATE_NAME: Final = "jLocked"' in const
    assert "STATE_LOCKED" not in const
    for gone in ("ATTR_LOCKED", "ATTR_LOCKED_BY", "ATTR_LOCK_REASON"):
        assert gone not in const, gone


def test_real_later_rows_bring_back_their_switch_row() -> None:
    """Each platform row brings exactly its own switch row; later rows' rows stay out."""
    schedule = {
        "_mute_schemas": 23,
        "_comfort_override_schemas": 10,
        "_lcv2_presence_schemas": 7,
        "_zone_presence_schemas": 19,
    }
    for pr in (7, 9, 10, 19, 23):
        export = exporter.build_export(REPO_ROOT, pr, with_closure=True)
        switch = export.component["switch.py"].decode()
        for member, first in schedule.items():
            if first <= pr:
                assert f"SCHEMAS += {member}()" in switch, (pr, member)
            else:
                assert member not in switch, (pr, member)
        switch_strings = _strings(export).get("entity", {}).get("switch", {})
        assert ("comfort_override" in switch_strings) == (pr >= 10), pr


def test_real_diagnostics_row_restores_the_attributes() -> None:
    """Row 21 brings the lock attributes and the countdown pair back whole."""
    export = exporter.build_export(REPO_ROOT, 21, with_closure=True)
    entity = export.component["entity.py"].decode()
    switch = export.component["switch.py"].decode()
    assert "SHARED_ATTRIBUTES = LOCK_ATTRIBUTES | STATIC_ATTRIBUTES" in entity
    assert (
        "dict(self.entity_description.attrs_fn(self.control, self._values)) | self._shared_state_attributes()"
        in ast.unparse(ast.parse(entity))
    )
    assert "ATTR_LOCKED: lock.is_locked" in entity
    assert "_COUNTDOWN: frozenset[str] = frozenset(" in switch
    assert "attrs_fn=timed_switch_attributes," in switch
    assert "_unrecorded_attributes = SHARED_ATTRIBUTES | _COUNTDOWN" in ast.unparse(ast.parse(switch))
    strings = _strings(export)
    # the three rows scheduled up to 21 ship their keys; the mute row (23) does not
    assert set(strings.get("entity", {}).get("switch", {})) == {
        "comfort_override",
        "presence_detection",
        "presence_simulation",
    }


# --- M2 #5-12 (WP P.23b): the planner/guard/id/structure/secured cuts -------------


def test_real_pr1_ships_only_the_setup_machinery() -> None:
    """PR 1 carries no planner reasons, guard, extra ids, secured path or migration hook."""
    export = exporter.build_export(REPO_ROOT, 1)
    init = export.component["__init__.py"].decode()
    platform_setup = export.component["platform_setup.py"].decode()
    commands = export.component["commands.py"].decode()
    devices = export.component["devices.py"].decode()
    unique_ids = export.component["unique_ids.py"].decode()
    registry = export.component["registry.py"].decode()
    config_flow = export.component["config_flow.py"].decode()
    const = export.component["const.py"].decode()
    entity = export.component["entity.py"].decode()
    entry = export.component["entry.py"].decode()
    runtime = export.component["runtime.py"].decode()
    assert "async_migrate_entry" not in init
    assert b"class UnknownEntryVersionError" not in export.component["exceptions.py"]
    assert "class UnregisteredIdError" not in unique_ids
    assert "def entry(" not in entity
    assert "def described_value(" not in entity
    assert "def async_entity_id_changed(" not in entity
    assert "add_entities:" not in runtime
    assert "runtime.add_entities" not in platform_setup
    assert "verify:" not in commands
    assert "entry_helpers" not in init
    assert "PLATFORMS" not in entry
    assert "repair_hass" not in init
    assert "def async_remove_unplanned" not in platform_setup
    assert "def _unplanned_reason" not in platform_setup
    assert "NOT_WANTED =" not in platform_setup
    assert "NOT_ADVERTISED =" not in platform_setup
    assert "EXCLUDED =" not in platform_setup
    for member in (
        "class Unplanned",
        "unplanned:",
        "unmatched:",
        "def plan_entities",
        "def registry_key",
        "def unique_id",
    ):
        assert member not in platform_setup
    assert "def plan_entry(structure: Structure, schemas: Iterable[ControlSchema])" in platform_setup
    assert "REFUSED" not in platform_setup
    assert "duplicate-uuid" not in platform_setup
    assert "async_remove_unplanned" not in platform_setup
    assert "SOURCE_INTEGRATION_DISCOVERY" not in config_flow
    assert "raise_on_progress=False" in config_flow
    assert "def claim_unique_id" not in devices
    assert "class NamedPart" not in devices
    # (docstrings still name the gone helpers: assert the definitions are gone)
    for name in ("def new_id", "def mood", "def state", "def suffixed", "def sub_control", "NEW_SUFFIXES:"):
        assert name not in unique_ids, name
    # PR 1's registry has no later-row sweeps and no energy/climate exclude
    for name in (
        "def nothing_built",
        "def schemas_for",
        "def is_unmatched",
        "def unmatched_controls",
        "def type_unsupported_controls",
        "wanted:",
        "exclude:",
        "refused:",
        "def wanted_by",
        "def excludes",
        "def refused_by",
        "predicate:",
        "def parent_of",
        "id(schema)",
    ):
        assert name not in registry, name
    # the secured path and the unverified signal (P.23b2 Major 2: the whole
    # branch, its parameter, its error keys and the docstring rows are markers,
    # so PR 1's commands.py carries neither the words nor the dead stores)
    for gone in (
        "secured_command",
        "secured_code",
        "wrong_code_key",
        "invalid_code",
        "secured_code_required",
        "secured_code_wrong",
        "on_unverified",
        "signal_unverified",
        "LoxoneSecuredCodeError",
        "LoxoneUnsupportedError",
        "_send_secured",
    ):
        assert gone not in commands, gone
    # the structure store: PR 1 builds the session without one, and the type
    # that named it is gone from both callers
    assert "structure_store" not in entry
    for module in (init, entry):
        assert "StructureStore" not in module
    assert "features.structure_store" not in init
    # the structure subscription
    assert "subscribe_structure_changed" not in entity
    # the option keys
    for name in (
        "CONF_ALARM_CODE_FORMAT",
        "CONF_CLIMATE_AUTO_MODE",
        "CONF_EXCLUDED",
        "CONF_FAN_OVERRIDE_DURATION",
        "CONF_GENERATE_SCENES",
        "ATTR_DEVICE_TYPE_SUB",
    ):
        assert name not in const, name
    # the migration/guard strings leave with their rows
    strings = json.dumps(_strings(export))
    assert "unknown_entry_version" not in strings
    assert "duplicate_uuid_across_miniservers" not in strings


def test_real_pr1_floors_keep_the_behaviour_it_can_still_show() -> None:
    """PR 1's floors: plain sends, model = control type, read-only rows still refused."""
    export = exporter.build_export(REPO_ROOT, 1)
    commands = export.component["commands.py"].decode()
    init = export.component["__init__.py"].decode()
    devices = export.component["devices.py"].decode()
    platform_setup = export.component["platform_setup.py"].decode()
    entry = export.component["entry.py"].decode()
    compact = "".join(commands.split())
    assert "result=awaitsession.command(command)" in compact
    assert "_send_plain" not in commands
    assert "session = build_session(hass, entry)" in init
    assert "const.PLATFORMS" not in init
    assert "pragma: no cover" not in entry
    assert "_LOGGER" not in commands
    assert "_LOGGER" not in devices
    assert "raise translate_error(entity, err) from err" in commands
    assert "model=_model_of(control)" in devices
    assert "returncontrol.type" in "".join(devices.split())
    # the write-on-read-only guard survives as the loop's floor
    assert "if row.description.writes and not is_writable(control, UNLOCKED):" in platform_setup


def test_real_pr1_plans_matching_schemas_directly() -> None:
    """Plan matching rows directly and use the module's device-owner function."""
    export = exporter.build_export(REPO_ROOT, 1)
    planner = ast.unparse(ast.parse(export.component["platform_setup.py"]))
    assert "applying" not in planner
    assert "planned.append(PlannedEntity(" in planner
    assert "def device_controls(self)" not in planner


def test_real_structure_changes_join_the_later_event_dispatch() -> None:
    """Keep the structure change handler in the dispatch chain once its row ships."""
    export = exporter.build_export(REPO_ROOT, 5, with_closure=True)
    entry = ast.unparse(ast.parse(export.component["entry.py"]))
    assert "elif isinstance(event, StructureChanged)" in entry


@pytest.mark.parametrize(
    ("pr", "member", "file"),
    [
        (2, "_SOURCES_WINNING_OVER_PROGRESS: Final = (SOURCE_USER,)", "config_flow.py"),
        (2, "# DHCP uses this connection to track address changes.", "devices.py"),
        # row 4 itself does not export yet (health.py's sensor keys are a known
        # pre-existing gap), so everything scheduled at 4 is asserted from the
        # next exportable row
        (5, "class NamedPart", "devices.py"),
        (5, "def contact_device_info", "devices.py"),
        (5, "def new_id", "unique_ids.py"),
        (5, "ATTR_DEVICE_TYPE_SUB", "const.py"),
        (5, "def meter_model", "devices.py"),
        (5, "def refused_by", "registry.py"),
        (5, "predicate: Callable[[Control], bool]", "registry.py"),
        (5, "{id(schema): schema for module in modules for schema in module.SCHEMAS}", "registry.py"),
        (5, "def _unplanned_reason", "platform_setup.py"),
        (5, "    structure: Structure", "runtime.py"),
        (5, "    serial: str", "runtime.py"),
        (5, "runtime.structure = runtime.session.structure", "entry.py"),
        (5, "available_fn: Callable", "entity.py"),
        (5, "attrs_fn: Callable", "entity.py"),
        (6, 'EXCLUDED = "excluded"', "platform_setup.py"),
        (6, "def excludes", "registry.py"),
        (6, "def parent_of", "registry.py"),
        (7, "def sub_control", "unique_ids.py"),
        (7, "def wanted_by", "registry.py"),
        (7, "parent_predicate: Callable", "registry.py"),
        (7, "NOT_WANTED", "platform_setup.py"),
        (12, "session.secured_command(command, secured_code)", "commands.py"),
        (12, "CONF_ALARM_CODE_FORMAT", "const.py"),
        (18, "def mood", "unique_ids.py"),
        (18, "SOURCE_INTEGRATION_DISCOVERY", "config_flow.py"),
        (20, "def plan_entities", "platform_setup.py"),
        (20, "def registry_key", "platform_setup.py"),
        (20, "def unique_id", "platform_setup.py"),
        (20, "unplanned: tuple[PlannedEntity, ...]", "platform_setup.py"),
        (20, "CONF_EXCLUDED", "const.py"),
        (24, "async def async_migrate_entry", "__init__.py"),
        (24, "subscribe_structure_changed", "entity.py"),
        (25, "def claim_unique_id", "devices.py"),
        (25, "def _flow_error", "config_flow.py"),
        (25, "_LOGGER = logging.getLogger(__name__)", "devices.py"),
        (25, 'REFUSED = "refused"', "platform_setup.py"),
        (25, "row.description.unique_id_fn(control),", "platform_setup.py"),
        (26, "def is_unmatched", "registry.py"),
        (26, "unmatched: tuple[Control, ...]", "platform_setup.py"),
        (26, "def unmatched_controls", "registry.py"),
        (26, "on_unverified(entity, command, result)", "commands.py"),
        (26, "_LOGGER = logging.getLogger(__name__)", "commands.py"),
    ],
)
def test_real_later_rows_bring_back_their_machinery(pr: int, member: str, file: str) -> None:
    """Each cut returns with exactly the row that owns it."""
    source = exporter.build_export(REPO_ROOT, pr, with_closure=True).component[file].decode()
    assert member in source


def test_real_guard_and_migration_strings_ride_their_rows() -> None:
    """The clash repair arrives at 25 and the migration reason at 24 — not before."""
    export24 = exporter.build_export(REPO_ROOT, 24, with_closure=True)
    strings24 = json.dumps(_strings(export24))
    assert "duplicate_uuid_across_miniservers" not in strings24
    assert "unknown_entry_version" in strings24
    strings25 = json.dumps(_strings(exporter.build_export(REPO_ROOT, 25, with_closure=True)))
    assert "duplicate_uuid_across_miniservers" in strings25


def test_real_pr1_uses_home_assistants_config_labels_and_errors() -> None:
    """Keep shared references in the export and render their English text in the custom build."""
    config = _strings(exporter.build_export(REPO_ROOT, 1))["config"]
    custom_path = REPO_ROOT / "custom_components" / DOMAIN / "translations" / "en.json"
    custom = json.loads(custom_path.read_text(encoding="utf-8"))["config"]
    builder = load_script("build_strings")
    for section, keys, exported, rendered in (
        (
            "data",
            ("host", "password", "port", "username"),
            config["step"]["user"]["data"],
            custom["step"]["user"]["data"],
        ),
        ("data", ("password",), config["step"]["reauth_confirm"]["data"], custom["step"]["reauth_confirm"]["data"]),
        ("error", ("cannot_connect", "invalid_auth", "unknown"), config["error"], custom["error"]),
    ):
        references = {key: f"[%key:common::config_flow::{section}::{key}%]" for key in keys}
        assert {key: exported[key] for key in keys} == references
        assert {key: rendered[key] for key in keys} == builder.resolve_common_references(references)


def test_real_pr1_drops_the_strings_no_exported_step_reaches() -> None:
    """PR 1 shows no discovered-flow title and reaches no repair: those keys must not ride along."""
    export = exporter.build_export(REPO_ROOT, 1)
    strings = _strings(export)
    assert "icons.json" not in export.component
    assert "flow_title" not in strings["config"]
    # The issues section is keyed on what an exported ``async_create_issue`` can raise; PR 1
    # exports no create site (the replaced repair and the duplicate-uuid hook arrive at row 25),
    # and no leaf of PR 1 may promise a repair that does not exist yet.
    assert "issues" not in strings
    assert "repair" not in json.dumps(strings).lower()
    assert not strings["exceptions"].keys() & {"invalid_code", "secured_code_required", "secured_code_wrong"}
    # Home Assistant provides the default reauth success text.
    assert "reauth_successful" not in strings["config"]["abort"]
    assert strings["config"]["abort"]["already_configured"] == (
        "[%key:common::config_flow::abort::already_configured_device%]"
    )
    assert "reconfigure_successful" not in strings["config"]["abort"]
    two = _strings(exporter.build_export(REPO_ROOT, 2))
    for subset in (strings, two):
        mismatch = subset["config"]["abort"]["unique_id_mismatch"]
        assert "Remove this entry and add the Miniserver again." in mismatch
        assert "Fix the address" not in mismatch
    three = _strings(exporter.build_export(REPO_ROOT, 3))
    assert "reconfigure_successful" in three["config"]["abort"]
    assert "Fix the address" in three["config"]["abort"]["unique_id_mismatch"]
    # the firmware exception text is filled from the library floor, not hard-coded
    assert "{minimum_firmware}" in strings["exceptions"]["firmware_unsupported"]["message"]


def test_flow_title_returns_with_the_discovery_row() -> None:
    """The dhcp step sets context["title_placeholders"], and flow_title rides row 2 with it."""
    two = _strings(exporter.build_export(REPO_ROOT, 2))
    assert two["config"]["flow_title"] == "Miniserver {serial} ({host})"


def test_repair_fix_flow_strings_return_with_the_repairs_row() -> None:
    """Row 25's repairs.py aborts entry_not_found: the nested key comes back with it."""
    strings = _strings(exporter.build_export(REPO_ROOT, 25, with_closure=True))
    fix = strings["issues"]["miniserver_replaced"]["fix_flow"]
    assert "entry_not_found" in fix["abort"]
    assert "confirm" in fix["step"]


def test_title_placeholders_imply_flow_title(tmp_path: Path) -> None:
    """A step that sets context["title_placeholders"] is what keeps config.flow_title; without it, pruned."""
    flow = (
        CONFIG_FLOW
        + '''
    async def async_step_dhcp(self, discovery_info):
        """Discovered Miniserver."""
        self.context["title_placeholders"] = {"name": discovery_info.hostname}
        return await self.async_step_dhcp_confirm()

    async def async_step_dhcp_confirm(self, user_input=None):
        """Confirm step."""
        return self.async_create_entry(title="x", data={})
'''
    )
    export_map = default_map()
    export_map["members_from"] = {}
    root = make_repo(tmp_path, files={"config_flow.py": flow})
    assert _strings(exporter.build_export(root, 1))["config"]["flow_title"] == "{name}"
    plain = make_repo(tmp_path / "b", files={"config_flow.py": CONFIG_FLOW})
    assert "flow_title" not in _strings(exporter.build_export(plain, 1))["config"]


def test_fix_flow_children_prune_to_the_names_the_flow_spells(tmp_path: Path) -> None:
    """A repair flow's abort, error and step children are keyed; unused ones drop, the title stays."""
    strings = {
        **BASE_STRINGS,
        "issues": {
            "weak_password": {
                "title": "Weak",
                "fix_flow": {
                    "step": {"confirm": {"title": "Fix"}},
                    "abort": {"done": "Done", "never": "Never"},
                    "error": {"cannot_connect": "No", "never": "Never"},
                },
            }
        },
    }
    flow = SWITCH.replace(
        """    def cause(self, kind):
        \"\"\"Built at runtime.\"\"\"
        return Desc(translation_key=f"cause_{kind}")

""",
        "",
    ).replace(
        "class Pulse:",
        '''class Pulse:
    """Entity."""

    async def fix(self):
        """Repair flow."""
        ir.async_create_issue(hass, "loxone_miniserver", ISSUE_KEY, translation_key=ISSUE_KEY)
        self.async_abort(reason="done")
        return self.async_show_form(step_id="confirm", errors={"base": "cannot_connect"})
''',
    )
    flow += '\nISSUE_KEY = "weak_password"\n'
    flow = "from homeassistant import issue as ir\n" + flow
    root = make_repo(tmp_path, files={"switch.py": flow}, strings=strings)
    issues = _strings(exporter.build_export(root, 1))["issues"]["weak_password"]
    assert issues["title"] == "Weak"
    assert sorted(issues["fix_flow"]) == ["abort", "error", "step"]
    assert sorted(issues["fix_flow"]["abort"]) == ["done"]
    assert sorted(issues["fix_flow"]["error"]) == ["cannot_connect"]
    assert sorted(issues["fix_flow"]["step"]) == ["confirm"]


def test_reload_and_abort_reasons_follow_the_steps_the_flow_spells(tmp_path: Path) -> None:
    """Keep the integration's reconfigure text with the reconfigure step.

    Home Assistant provides the reauth text, and a form's step ID alone
    cannot imply a reload-and-abort reason.
    """
    strings = copy.deepcopy(BASE_STRINGS)
    strings["config"]["abort"]["reconfigure_successful"] = "Resized"
    reauth = (
        CONFIG_FLOW
        + """
    async def async_step_reauth_confirm(self, data=None):
        return self._finish()

    def _finish(self):
        return self.async_update_reload_and_abort(self._reauth_entry)

    async def async_step_other(self, data=None):
        return self.async_show_form(step_id="reconfigure")
"""
    )
    shared = (
        reauth
        + """
    async def async_step_reconfigure(self, data=None):
        return self._finish()
"""
    )
    only_reauth = make_repo(tmp_path / "a", files={"config_flow.py": reauth}, strings=strings)
    aborts = _strings(exporter.build_export(only_reauth, 1))["config"].get("abort", {})
    assert "reauth_successful" not in aborts
    assert "reconfigure_successful" not in aborts
    both = make_repo(tmp_path / "b", files={"config_flow.py": shared}, strings=strings)
    aborts = _strings(exporter.build_export(both, 1))["config"]["abort"]
    assert "reauth_successful" not in aborts
    assert "reconfigure_successful" in aborts
