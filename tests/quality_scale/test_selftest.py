"""Prove every quality-scale check on small synthetic trees (WP-B.2).

Each check in ``checks.py`` is run twice: once on a tree carrying the defect
it guards (the assertion names the problem) and once on the clean tree (no
problem). This is the non-vacuity proof of the whole suite *before* any rule
is done — when a WP flips a rule, the check is already known to bite; the two
end-to-end proofs on the real tree (parallel-updates, deleted rule row) are
recorded in the commit bodies of WP-B.2.
"""

from __future__ import annotations

import os
import re
import struct
from pathlib import Path
from typing import Any

import probatio
import pytest
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import mock_config_flow, mock_platform
from tests.quality_scale import checks
from tests.quality_scale.ast_helpers import Tree, parse_sources
from tests.quality_scale.rulefile import MDI_FILE, RuleEntry, load_mdi_names, mdi_version
from tests.test_quality_scale import _flow_form_fields

DOMAIN = "loxone_miniserver"


def _tree(**files: str) -> Tree:
    """A parsed synthetic tree; keyword names are module file names without ``.py``
    (``init`` stands for ``__init__.py``)."""
    return parse_sources({("__init__.py" if name == "init" else f"{name}.py"): code for name, code in files.items()})


def _statuses(**rules: str) -> dict[str, RuleEntry]:
    return {rule: RuleEntry(rule, status, "comment") for rule, status in rules.items()}


# ----------------------------------------------------------------- rule file


def test_rule_file_detects_missing_unknown_bad_status_and_comment() -> None:
    tiers = {"action-setup": "bronze", "docs-triggers": "bronze"}
    entries = {
        "action-setup": RuleEntry("action-setup", "done", ""),
        "docs-triggers": RuleEntry("docs-triggers", "exempt", ""),
        "made-up-rule": RuleEntry("made-up-rule", "wip", ""),
    }
    problems = checks.check_rule_file(entries, tiers)
    assert not any("action-setup" in p for p in problems)
    assert any("made-up-rule" in p and "not a rule" in p for p in problems)
    assert any("made-up-rule" in p and "status" in p for p in problems)
    assert any("docs-triggers" in p and "without a comment" in p for p in problems)


# --------------------------------------------------------------------- manifest


def test_manifest_checks() -> None:
    assert checks.check_manifest_flow({"config_flow": False}) != []
    assert checks.check_manifest_flow({"config_flow": True, "dhcp": [{"macaddress": "504F94*"}]}) == []
    assert checks.check_dependency_pins({"requirements": ["aioloxone>=0.1"]}) != []
    assert checks.check_dependency_pins({"requirements": ["aioloxone==0.1.0"]}) == []
    assert checks.check_integration_owner({}) != []
    assert (
        checks.check_integration_owner(
            {
                "codeowners": ["@someone"],
                "integration_type": "hub",
                "iot_class": "local_push",
                "categories": ["hubs_protocols"],
                "loggers": ["aioloxone"],
            }
        )
        == []
    )


def test_integration_owner_requires_aioloxone_logger() -> None:
    manifest = {
        "codeowners": ["@someone"],
        "integration_type": "hub",
        "iot_class": "local_push",
        "categories": ["hubs_protocols"],
        "loggers": ["custom_components.x"],
    }
    assert any("loggers" in p for p in checks.check_integration_owner(manifest))


# ---------------------------------------------------------------------- flows


_FLOW_HEAD = """
class LoxoneConfigFlow(ConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id("serial")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title="MS", data={})

    async def async_step_dhcp(self, discovery_info=None):
        return await self.async_step_user()

    async def async_step_reauth(self, entry_data=None):
        return await self.async_step_user()

    async def async_step_reconfigure(self, user_input=None):
        return await self.async_step_user()
"""


def test_flow_steps_detects_missing_steps_and_unpaired_unique_id() -> None:
    missing_dhcp = _FLOW_HEAD.replace("async_step_dhcp", "async_step_zeroconf")
    assert any("async_step_dhcp" in p for p in checks.check_flow_steps(_tree(config_flow=missing_dhcp)))
    unpaired = _FLOW_HEAD.replace("        self._abort_if_unique_id_configured()\n", "")
    assert any("_abort_if_unique_id_configured" in p for p in checks.check_flow_steps(_tree(config_flow=unpaired)))
    assert checks.check_flow_steps(_tree(config_flow=_FLOW_HEAD)) == []


_OVERLAY_FLOW = """
class LoxoneConfigFlow(TakeoverFlowMixin, CoreLoxoneConfigFlow, domain=DOMAIN):
    async def async_step_user(self, user_input=None):
        return await super().async_step_user(user_input)
"""


def test_flow_steps_read_the_core_copy_when_the_overlay_replaces_the_flow() -> None:
    """WP-P.20: the custom build ships the core flow as ``_core/config_flow.py``; the rule reads that one.

    The overlay ``config_flow.py`` defines only what the takeover adds, so
    reading it would report every core step missing; a core copy that lacks
    a step must still be reported.
    """
    core = parse_sources({"config_flow.py": _OVERLAY_FLOW, "_core/config_flow.py": _FLOW_HEAD})
    assert checks.check_flow_steps(core) == []
    missing_dhcp = _FLOW_HEAD.replace("async_step_dhcp", "async_step_zeroconf")
    broken = parse_sources({"config_flow.py": _OVERLAY_FLOW, "_core/config_flow.py": missing_dhcp})
    assert any("async_step_dhcp" in p for p in checks.check_flow_steps(broken))


_OVERLAY_INIT = """
from ._core import async_setup_entry as _core_async_setup_entry
from ._core import async_unload_entry as _core_async_unload_entry

async def async_setup_entry(hass, entry):
    await adopt(hass, entry)
    # WP P.23a2: the takeover's steps ride the extension seam; the core hook
    # takes no step arguments and the overlay awaits nothing after it.
    await _core_async_setup_entry(hass, entry)

async def async_unload_entry(hass, entry):
    await _core_async_unload_entry(hass, entry)
    note(hass, entry)
"""

_CORE_INIT = """
async def async_setup_entry(hass, entry):
    entry.runtime_data = 1
    raise ConfigEntryNotReady

async def async_unload_entry(hass, entry):
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
"""


def test_entry_hooks_read_the_core_copy_when_the_overlay_wraps_init() -> None:
    """WP-P.20 fix round: the overlay ``__init__.py`` wraps ``_core/__init__.py``; the entry rules read the core one.

    The overlay hooks neither assign ``runtime_data`` nor raise nor unload the
    platforms themselves, so reading them reports all three rules broken; a
    core copy that breaks a rule must still be reported.
    """
    tree = parse_sources({"__init__.py": _OVERLAY_INIT, "_core/__init__.py": _CORE_INIT})
    platforms = frozenset({"light"})
    assert checks.check_runtime_data_assigned(tree, platforms) == []
    assert checks.check_test_before_setup_raises(tree, platforms) == []
    assert checks.check_config_entry_unloading(tree, platforms) == []
    broken = parse_sources(
        {"__init__.py": _OVERLAY_INIT, "_core/__init__.py": _CORE_INIT.replace("entry.runtime_data = 1", "pass")}
    )
    assert checks.check_runtime_data_assigned(broken, platforms) != []


def test_flow_fields_detect_missing_data_description() -> None:
    steps = {"config": {"user": ["host", "password"]}}
    en = {
        "config": {
            "step": {
                "user": {
                    "data": {"host": "Host", "password": "Password"},
                    "data_description": {"host": "The address of the Miniserver"},
                }
            }
        }
    }
    problems = checks.check_flow_fields_translated(steps, en)
    assert problems == ["config.step.user.data_description is missing the field 'password'"]
    en["config"]["step"]["user"]["data_description"]["password"] = "The user secret"  # noqa: S105
    assert checks.check_flow_fields_translated(steps, en) == []


# ----------------------------------------------------------------- runtime data


#: Platforms the synthetic entry-setup trees treat as platform modules.
_PLATFORMS = frozenset({"light", "sensor", "switch"})

#: A real entry setup: assigns runtime_data (plain) and raises a ConfigEntry* error.
_ENTRY_IMPL = (
    "async def async_setup_entry(hass, entry):\n    entry.runtime_data = object()\n    raise ConfigEntryNotReady\n"
)


def test_runtime_data_detection() -> None:
    missing = _tree(init="async def async_setup_entry(hass, entry):\n    return None\n")
    assert any("runtime_data" in p for p in checks.check_runtime_data_assigned(missing, _PLATFORMS))
    ok = _tree(init="async def async_setup_entry(hass, entry):\n    entry.runtime_data = object()\n")
    assert checks.check_runtime_data_assigned(ok, _PLATFORMS) == []


# --------------------------------------------------------- entry setup resolution


def test_entry_setup_wrapper_delegates_to_module_and_is_clean() -> None:
    """The B.3 shape: __init__.py only awaits entry.async_setup_entry — no false report."""
    wrapper = (
        "from . import entry as _e\n"
        "\n"
        "async def async_setup_entry(hass, entry):\n"
        '    """Set up; the real code lives in entry.py."""\n'
        "    await _e.async_setup_entry(hass, entry)\n"
        "    return None\n"
    )
    tree = _tree(init=wrapper, entry=_ENTRY_IMPL)
    setups, problems = checks.entry_setup_functions(tree, _PLATFORMS)
    assert [f.module for f in setups] == ["entry.py"], problems
    assert problems == []
    assert checks.check_runtime_data_assigned(tree, _PLATFORMS) == []
    assert checks.check_test_before_setup_raises(tree, _PLATFORMS) == []


def test_entry_setup_reexport_is_clean() -> None:
    """__init__.py re-exports the setup (`from .entry import async_setup_entry`)."""
    tree = _tree(init="from .entry import async_setup_entry\n", entry=_ENTRY_IMPL)
    setups, problems = checks.entry_setup_functions(tree, _PLATFORMS)
    assert [f.module for f in setups] == ["entry.py"], problems
    assert checks.check_runtime_data_assigned(tree, _PLATFORMS) == []
    assert checks.check_test_before_setup_raises(tree, _PLATFORMS) == []


def test_entry_setup_alias_wrapper_is_clean() -> None:
    """`from .entry import async_setup_entry as _setup` + a wrapper calling the alias."""
    wrapper = (
        "from .entry import async_setup_entry as _setup\n"
        "\n"
        "async def async_setup_entry(hass, entry):\n"
        "    return await _setup(hass, entry)\n"
    )
    tree = _tree(init=wrapper, entry=_ENTRY_IMPL)
    assert checks.check_runtime_data_assigned(tree, _PLATFORMS) == []
    assert checks.check_test_before_setup_raises(tree, _PLATFORMS) == []


def test_entry_setup_platform_setups_are_ignored() -> None:
    """A platform async_setup_entry (three parameters, light.py) belongs to no entry rule."""
    tree = _tree(
        init=_ENTRY_IMPL,
        light="async def async_setup_entry(hass, entry, async_add_entities):\n    return None\n",
        sensor="async def async_setup_entry(hass, entry, async_add_entities):\n    return None\n",
    )
    assert checks.check_runtime_data_assigned(tree, _PLATFORMS) == []
    assert checks.check_test_before_setup_raises(tree, _PLATFORMS) == []


def test_entry_setup_missing_is_reported_not_vacuous() -> None:
    """No resolvable entry setup at all: both entry checks say so — never silently green."""
    tree = _tree(light="async def async_setup_entry(hass, entry, async_add_entities):\n    return None\n")
    for problems in (
        checks.check_runtime_data_assigned(tree, _PLATFORMS),
        checks.check_test_before_setup_raises(tree, _PLATFORMS),
    ):
        assert problems, problems
        assert "entry setup" in problems[0]
    missing_init = _tree(entry=_ENTRY_IMPL)
    assert any("__init__.py is missing" in p for p in checks.check_runtime_data_assigned(missing_init, _PLATFORMS))


def test_entry_setup_delegation_to_missing_module_is_reported() -> None:
    """A wrapper delegating to a module outside the tree is a broken delegation, not a setup."""
    wrapper = (
        "from . import entry as _e\n"
        "\n"
        "async def async_setup_entry(hass, entry):\n"
        "    await _e.async_setup_entry(hass, entry)\n"
    )
    tree = _tree(init=wrapper)
    problems = checks.check_runtime_data_assigned(tree, _PLATFORMS)
    assert problems, problems
    assert "entry" in problems[0], problems
    assert "not in the tree" in problems[0], problems


def test_entry_setup_delegation_cycle_is_reported() -> None:
    """__init__ delegates to entry.py which delegates back — a problem, not a pass."""
    wrapper = (
        "from . import entry as _e\n"
        "\n"
        "async def async_setup_entry(hass, entry):\n"
        "    await _e.async_setup_entry(hass, entry)\n"
    )
    back = (
        "from . import __init__ as _i\n"
        "\n"
        "async def async_setup_entry(hass, entry):\n"
        "    await _i.async_setup_entry(hass, entry)\n"
    )
    problems = checks.check_runtime_data_assigned(_tree(init=wrapper, entry=back), _PLATFORMS)
    assert problems, problems
    assert "cycle" in problems[0], problems


def test_entry_setup_annotated_assignment_counts() -> None:
    """`entry.runtime_data: LoxoneRuntime = runtime` (AnnAssign) is an assignment (I-6)."""
    tree = _tree(
        init=(
            "async def async_setup_entry(hass, entry):\n"
            "    runtime = build_runtime()\n"
            "    entry.runtime_data: LoxoneRuntime = runtime\n"
            "    raise ConfigEntryNotReady\n"
        )
    )
    assert checks.check_runtime_data_assigned(tree, _PLATFORMS) == []
    annotation_only = _tree(init="async def async_setup_entry(hass, entry):\n    entry.runtime_data: LoxoneRuntime\n")
    assert any("runtime_data" in p for p in checks.check_runtime_data_assigned(annotation_only, _PLATFORMS))


def test_entry_annotations() -> None:
    bad = _tree(
        init="async def async_setup_entry(hass, entry: ConfigEntryType) -> None:\n    return None\n",
        light="async def async_setup_entry(hass, entry, async_add_entities) -> None:\n    return None\n",
    )
    problems = checks.check_entry_annotations(bad)
    assert any("__init__.py" in p for p in problems)
    assert any("light.py" in p for p in problems)
    ok = _tree(
        init="async def async_setup_entry(hass, entry: LoxoneConfigEntry) -> None:\n    return None\n",
        light="async def async_setup_entry(hass, entry: LoxoneConfigEntry, add_entities) -> None:\n    return None\n",
    )
    assert checks.check_entry_annotations(ok) == []


def test_hass_data_domain_detection() -> None:
    bad = _tree(
        init=(
            "async def async_setup_entry(hass, entry):\n"
            "    hass.data[DOMAIN] = {}\n"
            "    hass.data.setdefault(DOMAIN, {})\n"
            "    return hass.data['other']\n"
        )
    )
    problems = checks.check_no_hass_data_domain(bad, DOMAIN)
    assert len(problems) == 2, problems
    assert checks.check_no_hass_data_domain(_tree(init="x = 1\n"), DOMAIN) == []


# --------------------------------------------------------------------- setup


_SETUP_HEAD = """
class NotImplementedYet(ConfigEntryNotReady):
    pass
"""


def test_test_before_setup_raises_detection() -> None:
    wrong = _tree(init=_SETUP_HEAD + "async def async_setup_entry(hass, entry):\n    raise HomeAssistantError('no')\n")
    assert any("never raises" in p for p in checks.check_test_before_setup_raises(wrong, _PLATFORMS))
    via_class = _tree(init=_SETUP_HEAD + "async def async_setup_entry(hass, entry):\n    raise NotImplementedYet\n")
    assert checks.check_test_before_setup_raises(via_class, _PLATFORMS) == []
    direct = _tree(
        init="async def async_setup_entry(hass, entry):\n    raise ConfigEntryNotReady(translation_key='x')\n"
    )
    assert checks.check_test_before_setup_raises(direct, _PLATFORMS) == []


def test_log_and_raise_detection() -> None:
    bad = _tree(
        init=(
            "async def async_setup_entry(hass, entry):\n"
            "    try:\n"
            "        await connect()\n"
            "    except OSError:\n"
            "        _LOGGER.exception('failed')\n"
            "        raise ConfigEntryNotReady from None\n"
        )
    )
    assert any("raises after a _LOGGER call" in p for p in checks.check_no_log_and_raise(bad))
    good = _tree(
        init=(
            "async def async_setup_entry(hass, entry):\n"
            "    try:\n"
            "        await connect()\n"
            "    except OSError:\n"
            "        raise ConfigEntryNotReady from None\n"
        )
    )
    assert checks.check_no_log_and_raise(good) == []


# ------------------------------------------------------------------ platforms


def test_parallel_updates_detection() -> None:
    platforms = frozenset({"light", "sensor"})
    bad = _tree(light="PARALLEL_UPDATES_MISSING = 1\n", sensor="PARALLEL_UPDATES = 1\n", helpers="x = 1\n")
    problems = checks.check_parallel_updates(bad, platforms)
    assert len(problems) == 1, problems
    assert "light.py" in problems[0]
    ok = _tree(light="PARALLEL_UPDATES = 0\n", sensor="PARALLEL_UPDATES = 1\n", helpers="x = 1\n")
    assert checks.check_parallel_updates(ok, platforms) == []


# ------------------------------------------------------------------- entities


_ENTITY_BASE = """
from homeassistant.helpers.entity import Entity


class LoxoneEntity(Entity):
    def __init__(self, coordinator, description):
        self.entity_description = description
        self._attr_has_entity_name = True
        self._attr_unique_id = description.key
"""


def test_has_entity_name_detection() -> None:
    bad = _tree(entity=_ENTITY_BASE + "\nclass Orphan(LightEntity):\n    pass\n")
    assert any("Orphan" in p for p in checks.check_has_entity_name(bad))
    ok = _tree(entity=_ENTITY_BASE + "\nclass LoxoneLight(LoxoneEntity):\n    pass\n")
    assert checks.check_has_entity_name(ok) == []
    class_level = _tree(entity="class Base(Entity):\n    _attr_has_entity_name = True\n\nclass Lamp(Base):\n    pass\n")
    assert checks.check_has_entity_name(class_level) == []
    class_level_false = _tree(entity="class Base(Entity):\n    _attr_has_entity_name = False\n")
    assert any("Base" in p for p in checks.check_has_entity_name(class_level_false))


def test_unique_id_detection() -> None:
    bad = _tree(entity=_ENTITY_BASE + "\nclass NoId(LightEntity):\n    pass\n")
    assert any("NoId" in p for p in checks.check_unique_id_set(bad))
    ok = _tree(entity=_ENTITY_BASE + "\nclass WithId(LoxoneEntity):\n    pass\n")
    assert checks.check_unique_id_set(ok) == []
    via_property = _tree(
        entity="""
class WithProperty(Entity):
    @property
    def unique_id(self):
        return "x"
"""
    )
    assert checks.check_unique_id_set(via_property) == []


# --------------------------------------------------------------- exceptions


def _en(**exceptions: str) -> dict[str, Any]:
    return {"exceptions": {key: {"message": message} for key, message in exceptions.items()}}


def test_exceptions_translated_defects() -> None:
    bad = _tree(button="raise HomeAssistantError('the device said no')\n")
    problems = checks.check_exceptions_translated(bad, _en(), DOMAIN)
    assert any("positional message" in p for p in problems)
    assert any("translation_domain" in p for p in problems)
    assert any("translation_key" in p for p in problems)


def test_exceptions_translated_placeholder_mismatch_and_missing_key() -> None:
    tree = _tree(
        button=(
            "raise HomeAssistantError(\n"
            "    translation_domain=DOMAIN,\n"
            "    translation_key='cannot_connect',\n"
            "    translation_placeholders={'port': port},\n"
            ")\n"
            "raise ServiceValidationError(translation_domain=DOMAIN, translation_key='gone')\n"
        )
    )
    en = _en(cannot_connect="No route to {host}.")
    problems = checks.check_exceptions_translated(tree, en, DOMAIN)
    assert any("cannot_connect" in p and "placeholders" in p for p in problems)
    assert any("exceptions.gone.message is missing" in p for p in problems)


def test_exceptions_translated_clean_including_init_pattern() -> None:
    tree = _tree(
        exceptions=(
            "class Locked(HomeAssistantError):\n"
            "    def __init__(self):\n"
            "        super().__init__(translation_domain=DOMAIN, translation_key='locked')\n"
        ),
        button=(
            "raise Locked\n"
            "raise HomeAssistantError(\n"
            "    translation_domain=DOMAIN,\n"
            "    translation_key='cannot_connect',\n"
            "    translation_placeholders={'host': host},\n"
            ")\n"
        ),
    )
    en = _en(locked="The control is locked.", cannot_connect="No route to {host}.")
    assert checks.check_exceptions_translated(tree, en, DOMAIN) == []


def test_bare_raise_of_untranslated_class_is_a_problem() -> None:
    tree = _tree(
        exceptions="class Raw(HomeAssistantError):\n    pass\n",
        button="raise Raw\n",
    )
    assert any("without translation arguments" in p for p in checks.check_exceptions_translated(tree, _en(), DOMAIN))


# ------------------------------------------------------------ entity strings


def test_entity_translations_detection() -> None:
    tree = _tree(
        light=(
            "class Description(LightEntityDescription):\n"
            "    pass\n"
            "def build():\n"
            "    return Description(key='night', translation_key='night')\n"
        ),
        sensor="class Sensor(SensorEntity):\n    def __init__(self):\n        self._attr_translation_key = 'meter'\n",
        switch="class Switch(SwitchEntity):\n    def __init__(self):\n        self._attr_name = 'Night mode'\n",
    )
    en: dict[str, Any] = {"entity": {"sensor": {"meter": {"name": "Energy meter"}}}}
    platforms = frozenset({"light", "sensor", "switch"})
    problems = checks.check_entity_translations(tree, en, platforms)
    assert any("entity.light.night.name" in p for p in problems)
    assert not any("sensor" in p for p in problems)
    assert any("_attr_name" in p for p in problems)
    assert not any("meter" in p for p in problems)


# -------------------------------------------------------------------- icons


def test_icons_detection() -> None:
    tree = _tree(
        sensor=(
            "class Sensor(SensorEntity):\n"
            "    def __init__(self):\n"
            "        self._attr_icon = 'mdi:dashboard'\n"
            "def build():\n"
            "    return SensorEntityDescription(key='k', icon='mdi:bell')\n"
        )
    )
    icons = {"entity": {"sensor": {"states": {"off": "mdi:notifications", "on": "mdi:bell"}}}}
    problems = checks.check_icons(tree, icons, load_mdi_names())
    assert any("_attr_icon" in p for p in problems)
    assert any("icon=" in p for p in problems)
    assert any("mdi:notifications" in p for p in problems)
    assert not any("mdi:bell" in p and "icons.json" in p for p in problems)
    clean = _tree(sensor="x = 1\n")
    assert checks.check_icons(clean, {}, load_mdi_names()) == []


def test_vendored_mdi_list_is_complete_and_versioned() -> None:
    """The loader reaches every declared name — I-13: the old len>3 filter lost 77."""
    assert mdi_version().startswith("@mdi/svg ")
    header = MDI_FILE.read_text(encoding="utf-8").splitlines()[0]
    declared_match = re.search(r"(\d+) names", header)
    assert declared_match is not None, "the header comment must declare the number of names"
    declared = int(declared_match[1])
    names = load_mdi_names()
    assert len(names) == declared, f"{len(names)} loaded, {declared} declared in the header comment"
    for short in ("fan", "key", "lan", "hub"):
        assert short in names  # three-letter names the old `len(line) > 3` filter dropped
    assert "bell" in names
    assert "notifications" not in names  # the fork's non-existent icon (R7 §8.2)
    assert "dashboard" not in names  # ditto; the real name is gauge/dashboard variants


def test_mdi_loader_accepts_short_names_and_rejects_corruption(tmp_path: Path) -> None:
    good = tmp_path / "good.txt"
    good.write_text("# comment\n@mdi/svg 7.4.47\nfan\ntv\nab-testing\n", encoding="utf-8")
    assert load_mdi_names(good) == frozenset({"fan", "tv", "ab-testing"})
    bad = tmp_path / "bad.txt"
    bad.write_text("# comment\n@mdi/svg 7.4.47\nfan\nBad_Name\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Bad_Name"):
        load_mdi_names(bad)


# ------------------------------------------------------------------ services


_SERVICES_BAD = """
async def async_setup(hass, config):
    return True

async def async_setup_entry(hass, entry):
    services.async_setup_services(hass)
    return True

async def async_unload_entry(hass, entry):
    hass.services.async_remove(DOMAIN, 'x')
    return True

async def async_remove_entry(hass, entry):
    # removing a config entry or a Store is not removing a service (WP-C.4:
    # finish and rollback remove entries; the rule is about services only)
    await hass.config_entries.async_remove('other')
    await Store(hass=hass, version=1, key='k').async_remove()
    return True
"""


def test_action_setup_detection() -> None:
    problems = checks.check_action_setup(_tree(init=_SERVICES_BAD))
    assert any("async_setup does not call" in p for p in problems)
    assert any("in async_setup_entry" in p for p in problems)
    assert any("never be removed" in p for p in problems)
    assert not any("async_remove_entry" in p for p in problems)  # entry/store removal is fine
    ok = _tree(
        init=(
            "async def async_setup(hass, config):\n"
            "    services.async_setup_services(hass)\n"
            "    return True\n"
            "\n"
            "async def async_setup_entry(hass, entry):\n"
            "    return True\n"
        )
    )
    assert checks.check_action_setup(ok) == []


_FEATURE_SERVICES = (
    "@callback\ndef async_setup_services(hass):\n    hass.services.async_register(DOMAIN, 'x', f)\n\n"
    "FEATURE: Final = Feature(setup_domain=async_setup_services)\n"
)
_FEATURE_CONST = 'FEATURES: Final[tuple[str, ...]] = (\n    "services",\n)\n'


def test_action_setup_through_the_feature_seam() -> None:
    """WP-P.21r: the feature route counts only while the declaring module is listed in ``const.FEATURES``."""
    via_features = "async def async_setup(hass, config):\n    features.setup_domain(hass)\n    return True\n"
    registered = _tree(init=via_features, services=_FEATURE_SERVICES, const=_FEATURE_CONST)
    assert checks.check_action_setup(registered) == []
    # the same call without the declaration reaches no action
    unlisted = _tree(
        init=via_features, services="def async_setup_services(hass): ...\n", const="FEATURES: Final = ()\n"
    )
    assert checks.check_action_setup(unlisted) == ["async_setup does not call services.async_setup_services"]
    # review P.21r item 3: a declaration whose module is not listed in ``const.FEATURES``
    # never loads (``features.load()`` imports exactly the listed names), so the feature
    # route registers no actions: removing ``"services"`` from FEATURES must fail the check
    not_registered = _tree(init=via_features, services=_FEATURE_SERVICES, const='FEATURES: Final = ("issues",)\n')
    problems = checks.check_action_setup(not_registered)
    assert any("const.FEATURES" in p for p in problems)
    assert any("never loads" in p for p in problems)
    assert any("async_setup does not call" in p for p in problems)
    # the feature route from async_setup_entry is still the wrong place
    from_entry = (
        "async def async_setup(hass, config):\n    return True\n\n"
        "async def async_setup_entry(hass, entry):\n    features.setup_domain(hass)\n"
    )
    problems = checks.check_action_setup(_tree(init=from_entry, services=_FEATURE_SERVICES, const=_FEATURE_CONST))
    assert any("in async_setup_entry" in p for p in problems)
    assert any("async_setup does not call" in p for p in problems)


def test_action_setup_feature_seam_rejects_a_namesake_module() -> None:
    """Review P.21r2 item 1: ``features.load()`` resolves a listed name to the exact package-root module.

    The reviewer's scratch kept ``"services"`` listed, replaced the root
    ``services.py`` registration with a bare ``FEATURE = Feature()`` and moved
    the hook into ``_core/services.py``: the domain then registered zero
    actions at runtime, yet a check that matches the file *stem* counts the
    namesake as the listed module and passes. The check must resolve each
    declaration to its exact package-relative module and report the namesake.
    """
    namesake = parse_sources(
        {
            "__init__.py": "async def async_setup(hass, config):\n    features.setup_domain(hass)\n    return True\n",
            "services.py": "FEATURE: Final = Feature()\n",
            "_core/services.py": _FEATURE_SERVICES,
            "const.py": _FEATURE_CONST,
        }
    )
    problems = checks.check_action_setup(namesake)
    assert any("_core/services.py" in p and "const.FEATURES" in p for p in problems)
    assert any("never loads" in p for p in problems)
    # the only declaration never loads, so the feature route registers nothing and
    # ``async_setup`` must reach the actions the direct way
    assert any("async_setup does not call" in p for p in problems)


def test_setup_services_callback_detection() -> None:
    bad = _tree(
        services="async def async_setup_services(hass):\n    hass.services.async_register(DOMAIN, 'x', f)\n",
        init="async def async_setup(hass, config):\n    await services.async_setup_services(hass)\n    return True\n",
    )
    problems = checks.check_setup_services_callback(bad)
    assert any("is async" in p for p in problems)
    assert any("lacks @callback" in p for p in problems)
    assert any("awaits async_setup_services" in p for p in problems)
    assert checks.check_setup_services_callback(_tree()) == ["no module-level async_setup_services found"]
    ok = _tree(
        services="@callback\ndef async_setup_services(hass):\n    hass.services.async_register(DOMAIN, 'x', f)\n",
        init="async def async_setup(hass, config):\n    services.async_setup_services(hass)\n    return True\n",
    )
    assert checks.check_setup_services_callback(ok) == []


# --------------------------------------------------------------------- brand


def _png(width: int, height: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", width, height) + b"\x08\x06\x00\x00\x00"


def _brand(tmp_path: Path) -> Path:
    brand = tmp_path / "brand"
    brand.mkdir()
    (brand / "icon.png").write_bytes(_png(256, 256))
    (brand / "icon@2x.png").write_bytes(_png(512, 512))
    (brand / "logo.png").write_bytes(_png(320, 160))
    (brand / "logo@2x.png").write_bytes(_png(640, 320))
    return brand


def test_brand_art_sizes(tmp_path: Path) -> None:
    brand = _brand(tmp_path)
    assert checks.check_brand_art(brand) == []
    (brand / "icon.png").write_bytes(_png(255, 255))
    assert any("icon.png" in p for p in checks.check_brand_art(brand))
    (brand / "icon.png").write_bytes(_png(256, 256))
    (brand / "logo.png").write_bytes(_png(200, 100))
    assert any("logo.png" in p for p in checks.check_brand_art(brand))


def test_brand_art_rejects_symlinks_and_missing(tmp_path: Path) -> None:
    brand = _brand(tmp_path)
    (brand / "logo.png").unlink()
    os.symlink(brand / "icon.png", brand / "logo.png")
    problems = checks.check_brand_art(brand)
    assert any("symlink" in p for p in problems)
    assert checks.check_brand_art(tmp_path / "nowhere") != []


# ---------------------------------------------------------------------- docs


def _md_in_order(titles: list[str], **sections: str) -> str:
    parts = ["# Loxone Miniserver", "Intro text."]
    for title in titles:
        parts.extend([f"## {title}", sections.get(title, "Description.")])
    return "\n".join(parts) + "\n"


def _md(**sections: str) -> str:
    return _md_in_order([t for t in checks.DOCS_ORDER if t != "(intro)"], **sections)


def test_docs_sections_order_and_todo() -> None:
    ok = _md()
    assert checks.check_docs_sections(ok, _statuses(**{"docs-examples": "done"})) == []
    missing = ok.replace("## Data updates", "## Something else")
    assert any("'Data updates'" in p for p in checks.check_docs_sections(missing, {}))
    titles = [t for t in checks.DOCS_ORDER if t != "(intro)"]
    index = titles.index("Examples")
    titles[index], titles[index + 1] = titles[index + 1], titles[index]
    swapped = _md_in_order(titles)
    assert any("out of template order" in p for p in checks.check_docs_sections(swapped, {}))
    todo_mark = _md(**{"Known limitations": "TODO (WP-C.9): limits."})
    problems = checks.check_docs_sections(todo_mark, _statuses(**{"docs-known-limitations": "done"}))
    assert any("TODO" in p for p in problems)


# --------------------------------------------------------- modules and polling


def test_common_modules_detection() -> None:
    empty = _tree(init="x = 1\n")
    problems = checks.check_common_modules(empty, _statuses(**{"action-setup": "done"}))
    assert any("entity.py is missing" in p for p in problems)
    assert any("services.py is missing" in p for p in problems)
    no_base = _tree(entity="class Thing:\n    pass\n")
    assert any("does not hold the base entity" in p for p in checks.check_common_modules(no_base, {}))
    ok = _tree(
        entity=_ENTITY_BASE,
        init="x = 1\n",
        services="x = 1\n",
        diagnostics="x = 1\n",
        repairs="x = 1\n",
    )
    assert checks.check_common_modules(ok, _statuses(**{"action-setup": "done", "diagnostics": "done"})) == []


#: A real entry unload: it calls the guarded helper and nothing else.
_UNLOAD_IMPL = (
    "async def async_unload_entry(hass, entry):\n    return await async_unload_platforms_or_raise(hass, entry)\n"
)


def test_config_entry_unloading_detection() -> None:
    bad = _tree(init="async def async_unload_entry(hass, entry):\n    return True\n")
    assert any("async_unload_platforms_or_raise" in p for p in checks.check_config_entry_unloading(bad, _PLATFORMS))
    ok = _tree(
        init=(
            "async def async_unload_entry(hass, entry):\n"
            "    return await async_unload_platforms_or_raise(hass, entry)\n"
        )
    )
    assert checks.check_config_entry_unloading(ok, _PLATFORMS) == []


def test_entry_unload_wrapper_delegates_to_module_and_is_clean() -> None:
    """The B.3 shape (J-6): __init__.py only awaits entry.async_unload_entry."""
    wrapper = (
        "from . import entry as _e\n"
        "\n"
        "async def async_unload_entry(hass, entry):\n"
        '    """Unload; the real code lives in entry.py."""\n'
        "    await _e.async_unload_entry(hass, entry)\n"
        "    return None\n"
    )
    tree = _tree(init=wrapper, entry=_UNLOAD_IMPL)
    unloads, problems = checks.entry_unload_functions(tree, _PLATFORMS)
    assert [f.module for f in unloads] == ["entry.py"], problems
    assert problems == []
    assert checks.check_config_entry_unloading(tree, _PLATFORMS) == []


def test_entry_unload_reexport_is_clean() -> None:
    """__init__.py re-exports the unload (`from .entry import async_unload_entry`)."""
    tree = _tree(init="from .entry import async_unload_entry\n", entry=_UNLOAD_IMPL)
    unloads, problems = checks.entry_unload_functions(tree, _PLATFORMS)
    assert [f.module for f in unloads] == ["entry.py"], problems
    assert checks.check_config_entry_unloading(tree, _PLATFORMS) == []


def test_entry_unload_alias_wrapper_is_clean() -> None:
    """`from .entry import async_unload_entry as _down` + a wrapper calling the alias."""
    wrapper = (
        "from .entry import async_unload_entry as _down\n"
        "\n"
        "async def async_unload_entry(hass, entry):\n"
        "    return await _down(hass, entry)\n"
    )
    tree = _tree(init=wrapper, entry=_UNLOAD_IMPL)
    assert checks.check_config_entry_unloading(tree, _PLATFORMS) == []


def test_entry_unload_wrapper_to_module_without_or_raise_is_a_problem() -> None:
    """Resolution finds the real unload in entry.py — and reports *it*, not the wrapper."""
    wrapper = (
        "from . import entry as _e\n"
        "\n"
        "async def async_unload_entry(hass, entry):\n"
        "    await _e.async_unload_entry(hass, entry)\n"
    )
    lazy = "async def async_unload_entry(hass, entry):\n    return True\n"
    problems = checks.check_config_entry_unloading(_tree(init=wrapper, entry=lazy), _PLATFORMS)
    assert problems, problems
    assert problems[0].startswith("entry.py: async_unload_entry does not call"), problems


def test_entry_unload_missing_is_reported_not_vacuous() -> None:
    """No resolvable entry unload: the rule says so — never silently green."""
    tree = _tree(
        init="async def async_setup_entry(hass, entry):\n    return None\n",
        light="async def async_unload_entry(hass, entry):\n    return True\n",
    )
    problems = checks.check_config_entry_unloading(tree, _PLATFORMS)
    assert problems, problems
    assert "entry unload" in problems[0], problems
    missing_init = _tree(entry=_UNLOAD_IMPL)
    assert any("__init__.py is missing" in p for p in checks.check_config_entry_unloading(missing_init, _PLATFORMS))


def test_entry_unload_platform_unloads_are_ignored() -> None:
    """A platform async_unload_entry (light.py) belongs to no entry rule (J-6)."""
    tree = _tree(
        init=_UNLOAD_IMPL,
        light="async def async_unload_entry(hass, entry):\n    return True\n",
        sensor="async def async_unload_entry(hass, entry):\n    return True\n",
    )
    unloads, problems = checks.entry_unload_functions(tree, _PLATFORMS)
    assert [f.module for f in unloads] == ["__init__.py"], problems
    assert checks.check_config_entry_unloading(tree, _PLATFORMS) == []


def test_entry_unload_delegation_to_missing_module_is_reported() -> None:
    """A wrapper delegating to an `entry.py` outside the tree is a broken delegation."""
    wrapper = (
        "from . import entry as _e\n"
        "\n"
        "async def async_unload_entry(hass, entry):\n"
        "    await _e.async_unload_entry(hass, entry)\n"
    )
    problems = checks.check_config_entry_unloading(_tree(init=wrapper), _PLATFORMS)
    assert problems, problems
    assert "entry" in problems[0], problems
    assert "not in the tree" in problems[0], problems


def test_entry_unload_delegation_cycle_is_reported() -> None:
    """__init__ delegates the unload to entry.py which delegates back — a problem."""
    wrapper = (
        "from . import entry as _e\n"
        "\n"
        "async def async_unload_entry(hass, entry):\n"
        "    await _e.async_unload_entry(hass, entry)\n"
    )
    back = (
        "from . import __init__ as _i\n"
        "\n"
        "async def async_unload_entry(hass, entry):\n"
        "    await _i.async_unload_entry(hass, entry)\n"
    )
    problems = checks.check_config_entry_unloading(_tree(init=wrapper, entry=back), _PLATFORMS)
    assert problems, problems
    assert "cycle" in problems[0], problems


def test_polling_detection() -> None:
    bad = _tree(
        sensor="SCAN_INTERVAL = timedelta(minutes=15)\n",
        coordinator="DataUpdateCoordinator(hass, logger=None, update_interval=delta)\n",
    )
    problems = checks.check_polling(bad, "health.py polls every 15 minutes")
    assert len(problems) == 2, problems
    allowed = checks.check_polling(bad, "sensor.py polls /jdev/sys/info every 15 minutes (D20)")
    assert len(allowed) == 1
    assert "coordinator.py" in allowed[0]
    assert checks.check_polling(_tree(sensor="x = 1\n"), "") == []


# ----------------------------------------------------------- library promises


def test_local_session_detection() -> None:
    bad = _tree(runtime="import aiohttp\n\nasync def connect(hass):\n    return aiohttp.ClientSession()\n")
    assert any("ClientSession" in p for p in checks.check_local_session(bad))
    ok = _tree(runtime="async def connect(hass):\n    return async_get_clientsession(hass)\n")
    assert checks.check_local_session(ok) == []


# ------------------------------------------------------------ flow extraction (real hass)


_PROBE_DOMAIN = "quality_scale_probe"


class _PasswordReauthFlow(ConfigFlow):
    """Test-domain flow whose reauth_confirm form asks for a password."""

    VERSION = 1

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm", data_schema=probatio.Schema({"password": str}))
        return self.async_abort(reason="reauth_successful")


class _BrokenReauthFlow(ConfigFlow):
    """Test-domain flow that defines a reauth step which cannot even be started."""

    VERSION = 1

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        msg = "simulated startup crash of the reauth step"
        raise RuntimeError(msg)


def _reauth_en(*, with_description: bool) -> dict[str, Any]:
    step: dict[str, Any] = {"data": {"password": "Password"}}
    if with_description:
        step["data_description"] = {"password": "The account password"}
    return {"config": {"step": {"reauth_confirm": step}}}


async def test_flow_extractor_reports_reauth_field_without_description(hass: HomeAssistant) -> None:
    """I-11: the extractor reaches the reauth form (started from a MockConfigEntry) and the
    translation check then reports the field missing its data_description."""
    mock_platform(hass, f"{_PROBE_DOMAIN}.config_flow")
    with mock_config_flow(_PROBE_DOMAIN, _PasswordReauthFlow):
        steps, skipped, start_problems = await _flow_form_fields(hass, _PROBE_DOMAIN)
    assert not start_problems, start_problems
    assert "reauth_confirm" in steps, f"the extractor never reached the reauth form; steps={steps} skipped={skipped}"
    assert steps["reauth_confirm"] == ["password"]
    problems = checks.check_flow_fields_translated({"config": steps}, _reauth_en(with_description=False))
    assert problems == ["config.step.reauth_confirm.data_description is missing the field 'password'"]
    assert checks.check_flow_fields_translated({"config": steps}, _reauth_en(with_description=True)) == []
    # user/dhcp/integration_discovery come from the ConfigFlow base and abort without a
    # form; only reconfigure is undefined here (reauth/reconfigure have no base step).
    assert skipped == ["reconfigure"], skipped


async def test_flow_extractor_reports_unstartable_source_as_problem(hass: HomeAssistant) -> None:
    """I-11: a defined step that cannot be started is a problem, not a silent continue;
    sources the handler does not define stay skips."""
    mock_platform(hass, f"{_PROBE_DOMAIN}.config_flow")
    with mock_config_flow(_PROBE_DOMAIN, _BrokenReauthFlow):
        _, skipped, start_problems = await _flow_form_fields(hass, _PROBE_DOMAIN)
    assert any("'reauth'" in p and "cannot be started" in p for p in start_problems), start_problems
    assert skipped == ["reconfigure"], skipped
