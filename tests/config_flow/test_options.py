"""The options flow (WP-B.4): every key of ``storage-layout.md`` §1, partial saves, reload on change."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from custom_components.loxone_miniserver import async_setup_entry, options_flow
from custom_components.loxone_miniserver._core import options_flow as core_options_flow
from custom_components.loxone_miniserver.compat.takeover import (
    CONF_LEGACY_COMPAT,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_PHASE,
)
from custom_components.loxone_miniserver.const import (
    CONF_ALARM_CODE_FORMAT,
    CONF_CLIMATE_AUTO_MODE,
    CONF_CREATE_AREAS,
    CONF_FAN_OVERRIDE_DURATION,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES,
    CONF_SHOW_NFC_USER_NAMES,
    DOMAIN,
)
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import marker, submit_options

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from tests.conftest import SetupIntegration

#: What a fresh entry's forms show (``storage-layout.md`` §1; D14 for the alarm code).
FRESH = {
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: False,
    CONF_GENERATE_SCENES: True,
    CONF_ALARM_CODE_FORMAT: "text",
    CONF_CLIMATE_AUTO_MODE: "0",
    CONF_FAN_OVERRIDE_DURATION: 3600,
    CONF_CREATE_AREAS: True,
    CONF_SHOW_NFC_USER_NAMES: False,
}

#: Every rendered key set away from its default, plus a key no B.4 step shows.
STORED: dict[str, Any] = {
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: True,
    CONF_GENERATE_SCENES: False,
    CONF_ALARM_CODE_FORMAT: "number",
    CONF_CLIMATE_AUTO_MODE: 2,
    CONF_FAN_OVERRIDE_DURATION: 600,
    CONF_CREATE_AREAS: False,
    CONF_SHOW_NFC_USER_NAMES: True,
    CONF_LEGACY_COMPAT: True,
}


def _entry(hass: HomeAssistant, options: dict[str, Any] | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id="504F94000001", data={}, options=options or {})
    entry.add_to_hass(hass)
    return entry


async def _open(hass: HomeAssistant, entry: MockConfigEntry, step: str) -> dict[str, Any]:
    """Open the options menu and pick *step*."""
    result = dict(await hass.config_entries.options.async_init(entry.entry_id))
    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "init"
    assert result["menu_options"] == ["entities", "areas", "import"]
    return await submit_options(hass, str(result["flow_id"]), {"next_step_id": step})


async def test_fresh_entry_shows_every_default(hass: HomeAssistant) -> None:
    """A fresh entry's forms show the default of every option key the package owns."""
    entry = _entry(hass)

    entities = await _open(hass, entry, "entities")
    areas = await _open(hass, entry, "areas")

    shown = {str(key): key.default() for form in (entities, areas) for key in form["data_schema"].schema}
    assert shown == FRESH
    assert (entities["step_id"], areas["step_id"]) == ("entities", "areas")


@pytest.mark.parametrize("step", ["entities", "areas"])
async def test_saving_a_step_keeps_every_stored_value(hass: HomeAssistant, step: str) -> None:
    """Saving a step unchanged keeps every stored option, also those the step does not show."""
    entry = _entry(hass, STORED)
    result = await _open(hass, entry, step)

    result = await submit_options(hass, result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert dict(entry.options) == STORED


async def test_entities_step_stores_typed_values(hass: HomeAssistant) -> None:
    """The select answers come back as the stored types: ``climate_auto_mode`` an int, the duration an int."""
    entry = _entry(hass)
    result = await _open(hass, entry, "entities")

    await submit_options(hass, result["flow_id"], {CONF_CLIMATE_AUTO_MODE: "1", CONF_FAN_OVERRIDE_DURATION: 900.0})

    assert entry.options[CONF_CLIMATE_AUTO_MODE] == 1
    assert entry.options[CONF_FAN_OVERRIDE_DURATION] == 900
    assert CONF_CREATE_AREAS not in entry.options  # the areas step was not shown


async def test_a_single_step_opens_without_a_menu(hass: HomeAssistant) -> None:
    """With one registered step, ``init`` opens it directly (the ``OPTION_STEPS`` extension point)."""
    entry = _entry(hass)
    with patch.object(core_options_flow, "OPTION_STEPS", ["areas"]):
        result = dict(await hass.config_entries.options.async_init(entry.entry_id))

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "areas"
    assert marker(result, CONF_CREATE_AREAS).default() is True


async def test_a_change_reloads_the_entry(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``OptionsFlowWithReload``: a change reloads the entry once; an unchanged save does not."""
    with patch("custom_components.loxone_miniserver.async_setup_entry", wraps=async_setup_entry) as setups:
        await setup_integration(hass, mock_config_entry)
        assert setups.await_count == 1

        result = await _open(hass, mock_config_entry, "entities")
        await submit_options(hass, result["flow_id"], {})
        await hass.async_block_till_done()
        assert setups.await_count == 2  # the first save writes the shown defaults: a change

        result = await _open(hass, mock_config_entry, "entities")
        await submit_options(hass, result["flow_id"], {})
        await hass.async_block_till_done()
        assert setups.await_count == 2  # nothing changed: no reload

        result = await _open(hass, mock_config_entry, "areas")
        await submit_options(hass, result["flow_id"], {CONF_CREATE_AREAS: False})
        await hass.async_block_till_done()
        assert setups.await_count == 3


# --------------------------------------------------------------- WP-C.6: the compat step


def _taken_over(hass: HomeAssistant, options: dict[str, Any] | None = None) -> MockConfigEntry:
    """An entry carrying a takeover record — the only entries the compat step exists for."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="504F94000001",
        data={TAKEOVER_DATA_KEY: {TAKEOVER_KEY_LEGACY_ENTRY_ID: "legacy01", TAKEOVER_KEY_PHASE: "done"}},
        options=options or {},
    )
    entry.add_to_hass(hass)
    return entry


async def _open_compat(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, Any]:
    result = dict(await hass.config_entries.options.async_init(entry.entry_id))
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["entities", "areas", "import", "compat"]
    return await submit_options(hass, str(result["flow_id"]), {"next_step_id": "compat"})


async def test_a_taken_over_entry_offers_compat_default_on(hass: HomeAssistant) -> None:
    """The menu grows the fourth step, and the switch defaults on (D11: taken over with it on)."""
    entry = _taken_over(hass)

    result = await _open_compat(hass, entry)

    assert result["step_id"] == "compat"
    assert marker(result, CONF_LEGACY_COMPAT).default() is True


async def test_compat_shows_the_stored_answer(hass: HomeAssistant) -> None:
    """An owner who turned it off sees off, not the fresh-takeover default."""
    entry = _taken_over(hass, {CONF_LEGACY_COMPAT: False})

    result = await _open_compat(hass, entry)

    assert marker(result, CONF_LEGACY_COMPAT).default() is False


async def test_saving_compat_keeps_every_other_option(hass: HomeAssistant) -> None:
    """The step saves one key; everything stored before it stays verbatim."""
    entry = _taken_over(hass, STORED)

    result = await _open_compat(hass, entry)
    result = await submit_options(hass, result["flow_id"], {CONF_LEGACY_COMPAT: False})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert dict(entry.options) == {**STORED, CONF_LEGACY_COMPAT: False}


async def test_a_fresh_entry_that_reaches_the_step_aborts(hass: HomeAssistant) -> None:
    """Fresh entries do not get a switch that does nothing: the step itself refuses (menu or not).

    The menu filter is ``_visible_steps`` comparing against ``OPTION_STEP_COMPAT``;
    renaming the constant simulates a future step list that offers ``compat``
    anyway — the abort is the guard behind the filter.
    """
    entry = _entry(hass)
    with patch.object(options_flow, "OPTION_STEP_COMPAT", "compatx"):
        result = dict(await hass.config_entries.options.async_init(entry.entry_id))
        menu = result["menu_options"]
        assert isinstance(menu, list)
        assert "compat" in menu
        result = await submit_options(hass, str(result["flow_id"]), {"next_step_id": "compat"})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_taken_over"
