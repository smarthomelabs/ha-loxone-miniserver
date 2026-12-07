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


def test_action_exemption_follows_the_exported_actions(tmp_path: Path) -> None:
    """Review item 2: 'adds no actions' holds only while no action is exported."""
    export_map = default_map()
    export_map["prs"][1]["quality_scale"]["action-setup"] = {"status": "exempt", "comment": "No actions yet."}
    export_map["prs"][2]["files"] = ["sensor.py", "services.py", "services.yaml"]
    root = make_repo(tmp_path, export_map=export_map, files={"services.py": '"""Actions."""\n'})
    one = exporter.build_export(root, 1)
    assert yaml.safe_load(one.component["quality_scale.yaml"])["rules"]["action-setup"] == {
        "status": "exempt",
        "comment": "No actions yet.",
    }
    two = exporter.build_export(root, 2)
    assert yaml.safe_load(two.component["quality_scale.yaml"])["rules"]["action-setup"] == "todo"
    assert (
        "quality_scale: action-setup claimed exempt but the export registers actions (quick_shade); written as todo"
        in two.warnings
    )


def test_real_pr1_closure_claims_nothing_it_cannot_back() -> None:
    """The diagnostic closure carries actions and no tests: neither the test rule nor the action exemptions hold."""
    export = exporter.build_export(REPO_ROOT, 1, with_closure=True)
    rules = yaml.safe_load(export.component["quality_scale.yaml"])["rules"]
    assert rules["config-flow-test-coverage"] == "todo"
    assert rules["action-setup"] == "todo"
    assert rules["docs-actions"] == "todo"
    assert rules["config-flow"] == "todo"
    assert not export.ready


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
