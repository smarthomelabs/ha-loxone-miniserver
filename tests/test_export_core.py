"""scripts/export_core.py: one core PR's subset into a core checkout (WP-P.21, core plan 2.1, 2.4, 2.7, 3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from tests.core_export_helpers import DOMAIN, REPO_ROOT, default_map, load_script, make_core, make_repo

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


def test_real_pr1_fails_loudly_on_modules_of_later_prs() -> None:
    """Today's tree: PR 1's row files import later rows (registry -> every platform); strict export refuses."""
    problems = _expect_error(REPO_ROOT)
    assert any(p.startswith("light.py: imported by registry.py:") for p in problems)
    assert any(p.startswith("services.py: imported by __init__.py:") for p in problems)
    assert any("(TYPE_CHECKING)" in p for p in problems)


def test_real_pr1_with_closure_is_core_shaped() -> None:
    """With the closure the real tree exports: core manifest, no brand/ or translations/, no custom-only import."""
    export = exporter.build_export(REPO_ROOT, 1, with_closure=True)
    manifest = json.loads(export.component["manifest.json"])
    assert "version" not in manifest
    assert "issue_tracker" not in manifest
    assert "dhcp" not in manifest
    assert manifest["documentation"] == "https://www.home-assistant.io/integrations/loxone_miniserver"
    assert manifest["loggers"] == ["aioloxone"]
    assert manifest["quality_scale"] == "bronze"
    assert not [name for name in export.component if name.startswith(("brand/", "translations/"))]
    assert "services.yaml" in export.closure_added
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
        files={"services.py": '"""Actions."""\n', "switch.py": '"""Switch."""\n\nfrom . import services\n'},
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
            "flow_title": "{name}",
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
        pytest.param('X = Desc(translation_key=f"zzz_{a}")\n', "key starts with 'zzz_'", id="prefix"),
        pytest.param(
            'async_create_issue(translation_key="gone")\n', "'gone' is not in strings.json issues", id="issue"
        ),
    ],
)
def test_unresolved_translation_key_fails(tmp_path: Path, switch: str, message: str) -> None:
    """Every literal translation_key of the exported files must resolve in the subset."""
    root = make_repo(tmp_path, files={"switch.py": '"""Switch."""\n' + switch})
    assert any(message in p for p in _expect_error(root)), _expect_error(root)


def test_runtime_translation_key_is_a_note_not_an_error(tmp_path: Path) -> None:
    """A key passed in as a parameter cannot be checked statically; the export says so."""
    root = make_repo(
        tmp_path, files={"switch.py": '"""Switch."""\n\ndef f(key):\n    return Desc(translation_key=key)\n'}
    )
    export = exporter.build_export(root, 1)
    assert export.notes == ["switch.py:4: entity translation_key computed at runtime, not checked"]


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
    assert "quality_scale: test-coverage claimed done but the export carries no core tests" in warnings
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
    assert "note: switch.py:6: entity translation_key computed at runtime" in out
    assert "written:" not in out
