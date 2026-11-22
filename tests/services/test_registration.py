"""Domain-level registration of the actions (WP-B.28, R7 ``action-setup``).

The actions belong to the domain, not to a config entry: they are registered
once in ``async_setup``, never in ``async_setup_entry``, and never removed
(``services-and-events.md`` §1: an automation must not wake up to a vanished
service because one Miniserver is unloading). The new domain also ships **no**
``reload``, ``sync_areas`` or ``refresh_token`` action (K-23: those names are
C.6's alias-only rows, named by :data:`.services.LEGACY_SERVICE_MAP` and
nothing else).

The handler guard exists because of the predecessor's defect 4 (skill
``ha-testing``): a **synchronous** service handler runs in the executor, and a
command scheduled from there can be lost silently. Every handler this
integration registers must be a coroutine.
"""

from __future__ import annotations

import functools
import inspect
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import probatio
import pytest
import yaml
from custom_components.loxone_miniserver import __file__ as _package_init
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.services import LEGACY_SERVICE_MAP
from homeassistant.core import HassJob, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import validate_selector
from tests.services.conftest import set_up

if TYPE_CHECKING:
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

#: The five actions this domain ships (Goal list; ``say`` waits for the owner's
#: ``LC-R.5a-4`` live check — review F2, owner decision).
ACTIONS = frozenset(
    {
        "send_command",
        "send_secured_command",
        "enable_sun_automation",
        "disable_sun_automation",
        "quick_shade",
    }
)

#: Names the new domain must NOT ship: C.6's alias-only rows and the built-in
#: reload it deliberately does not duplicate (``services-and-events.md`` §1, K-23).
NOT_ACTIONS = frozenset({"reload", "sync_areas", "refresh_token", "play_favorite"})

_SERVICES_MODULE = "custom_components.loxone_miniserver.services"

_INTEGRATION = Path(_package_init).parent
_SERVICES_YAML = _INTEGRATION / "services.yaml"
_STRINGS = json.loads((_INTEGRATION / "strings.json").read_text(encoding="utf-8"))
_ICONS = json.loads((_INTEGRATION / "icons.json").read_text(encoding="utf-8"))


def _integration_handlers(target: Any) -> list[Any]:
    """Every registered callable this package owns, unwrapped from HA's partials and jobs."""

    def walk(node: Any) -> list[Any]:
        if isinstance(node, functools.partial):
            return [found for arg in (node.func, *node.args) for found in walk(arg)]
        if isinstance(node, HassJob):
            return walk(node.target)
        if callable(node) and getattr(node, "__module__", "") == _SERVICES_MODULE:
            return [node]
        return []

    return walk(target)


def test_the_legacy_service_map_is_c6_whole_table() -> None:
    """C.6 builds every alias from this table — rows, targets and field renames included (§1)."""
    assert LEGACY_SERVICE_MAP == {
        # device -> entity_id: the legacy field held an entity id (owner decision, review M2/Q1);
        # the rename is the one _LEGACY_FIELD_RENAMES table, referenced here, not restated.
        "event_websocket_command": ("loxone_miniserver", "send_command", {"device": "entity_id"}),
        "event_secured_websocket_command": ("loxone_miniserver", "send_secured_command", {"device": "entity_id"}),
        "enable_sun_automation": ("loxone_miniserver", "enable_sun_automation", {}),
        "disable_sun_automation": ("loxone_miniserver", "disable_sun_automation", {}),
        "quick_shade": ("loxone_miniserver", "quick_shade", {}),
        # HA's own entry reload; the id naming follows §2 (legacy id while legacy_compat is on).
        "reload": ("homeassistant", "reload_config_entry", {"entry_id": "entry_id"}),
        # Not a service: the alias runs the foundation §1.4 area pass once, honouring its own
        # create_areas (devices.async_setup_control_devices); the alias owns no logic (§1).
        "sync_areas": ("loxone_miniserver", None, {"create_areas": "create_areas"}),
        # The no-op alias (owner decision O5 default): nothing to refresh in the new session.
        "refresh_token": (None, None, {}),
    }


async def test_the_actions_are_registered_once_and_survive_the_last_unload(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Registered by ``async_setup``, not by the entry; unloading the entry keeps them (R7 ``action-setup``)."""
    await set_up(hass, mock_config_entry, setup_integration)
    registered = hass.services.async_services()[DOMAIN]
    assert set(registered) >= ACTIONS
    assert not NOT_ACTIONS & set(registered)  # no reload/sync_areas/refresh_token/play_favorite action

    await hass.config_entries.async_unload(mock_config_entry.entry_id)

    assert set(hass.services.async_services()[DOMAIN]) >= ACTIONS
    # And they answer, not vanish: the call now fails as a translated entry_not_loaded.
    with pytest.raises(HomeAssistantError) as raised:
        await hass.services.async_call(
            DOMAIN,
            "send_command",
            {"uuid": "00000000-0000-0000-000000000000d801", "value": "stop"},
            blocking=True,
        )
    assert raised.value.translation_key == "entry_not_loaded"


async def test_every_registered_handler_is_a_coroutine(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Iterate the registered handlers: a synchronous one must fail here (the predecessor's defect 4)."""
    await set_up(hass, mock_config_entry, setup_integration)

    registered = hass.services.async_services()[DOMAIN]

    assert set(registered) == ACTIONS
    for name, service in registered.items():
        handlers = _integration_handlers(service.job.target)
        assert handlers, f"{name} registers no handler of this package"
        assert all(inspect.iscoroutinefunction(handler) for handler in handlers), name


@pytest.mark.parametrize("service", sorted(ACTIONS))
def test_every_action_ships_fields_name_and_icon(service: str) -> None:
    """``services.yaml``, the translated name/description and an icon exist for every action (hassfest's bar)."""
    entry = yaml.safe_load(_SERVICES_YAML.read_text(encoding="utf-8"))[service]
    assert isinstance(entry, dict), service
    assert _STRINGS["services"][service]["name"]
    assert _STRINGS["services"][service]["description"]
    assert _ICONS["services"][service]["service"].startswith("mdi:")


def test_every_selector_of_the_actions_metadata_is_a_real_selector() -> None:
    """Every field and target selector of ``services.yaml`` passes Home Assistant's own check.

    hassfest runs exactly this check in CI and cannot run on this machine
    (review F1): an invented selector type — a ``password:`` or ``float:``
    that has no class — must fail the suite here instead.
    """
    document = yaml.safe_load(_SERVICES_YAML.read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    selectors: dict[str, Any] = {
        f"{service}.{field}": spec["selector"]
        for service, entry in document.items()
        for field, spec in entry.get("fields", {}).items()
        if "selector" in spec
    }
    selectors |= {
        f"{service}.target": {"target": entry["target"]} for service, entry in document.items() if "target" in entry
    }
    for name, config in sorted(selectors.items()):
        try:
            validate_selector(config)
        except probatio.Invalid as err:
            pytest.fail(f"{name}: {err}")
