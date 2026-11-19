"""The cover entity actions on the real ``hass`` (WP-B.28).

The three Jalousie actions keep the legacy names (``services-and-events.md``
§1: "the entity actions stay for existing automations and go through the same
command helper") and reach the entity methods WP-B.8 shipped — the same
command path as the select entity, which stays the primary control because it
has state. A cover that cannot do the action is refused **when the caller
named it** — a Gate or Window with Home Assistant's own *does not support this
action*, a Jalousie without the automatic with the cover platform's translated
refusal — and skipped silently when it was only reached through ``all``, an
area, a device or a label, exactly like ``required_features`` on a core cover
action (review F5).

``say`` is **not here**: the owner dropped it until the TTS check
``LC-R.5a-4`` passes on the real house (review F2); it returns in a later
package. ``async_speak`` (WP-B.21) stays on the entity, unexposed.

All uuids and words are the synthetic fixture house's (AGENTS.md rule 2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from homeassistant.const import ATTR_ENTITY_ID, ENTITY_MATCH_ALL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceNotSupported, ServiceValidationError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from tests.services.conftest import (
    BLIND,
    GATE,
    SHUTTER,
    WINDOW,
    entity_id,
    set_up,
    writes,
)

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration


@pytest.mark.parametrize(
    ("service", "word"),
    [
        pytest.param("enable_sun_automation", "auto", id="enable"),
        pytest.param("disable_sun_automation", "NoAuto", id="disable"),
        pytest.param("quick_shade", "shade", id="shade"),
    ],
)
async def test_the_jalousie_actions_send_the_documented_word(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: str,
    word: str,
) -> None:
    """``auto`` / ``NoAuto`` / ``shade`` to the control's command uuid, awaited [D p. 89, ``jalousie_auto_command``]."""
    await set_up(hass, mock_config_entry, setup_integration)

    await hass.services.async_call(
        "loxone_miniserver",
        service,
        {ATTR_ENTITY_ID: entity_id(hass, Platform.COVER, BLIND)},
        blocking=True,
    )

    assert writes(loxone_harness) == [f"{BLIND}/{word}"]


@pytest.mark.parametrize("service", ["enable_sun_automation", "disable_sun_automation", "quick_shade"])
@pytest.mark.parametrize(
    ("uid", "kind"),
    [pytest.param(GATE, "gate", id="gate"), pytest.param(WINDOW, "window", id="window")],
)
async def test_a_non_jalousie_cover_is_refused(  # noqa: PLR0913 - the fixtures plus two parameter rows
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: str,
    uid: str,
    kind: str,
) -> None:
    """A named gate or window: Home Assistant's own *not supported*, and nothing is sent."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceNotSupported):
        await hass.services.async_call(
            "loxone_miniserver",
            service,
            {ATTR_ENTITY_ID: entity_id(hass, Platform.COVER, uid)},
            blocking=True,
        )

    assert writes(loxone_harness) == []


@pytest.mark.parametrize(
    ("service", "key"),
    [
        pytest.param("enable_sun_automation", "sun_automation_unsupported", id="auto"),
        pytest.param("quick_shade", "quick_shade_unsupported", id="shade"),
    ],
)
async def test_the_jalousies_own_guards_answer(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: str,
    key: str,
) -> None:
    """Not a silent no-op: the shutter has no ``Automatic`` and no slats for a shade (``cover.md`` §4)."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await hass.services.async_call(
            "loxone_miniserver",
            service,
            {ATTR_ENTITY_ID: entity_id(hass, Platform.COVER, SHUTTER)},
            blocking=True,
        )

    assert raised.value.translation_key == key
    assert writes(loxone_harness) == []


async def _put_covers_in_an_area(hass: HomeAssistant, mock_config_entry: MockConfigEntry) -> str:
    """One area holding the automatic blind, the shutter without it, the gate and the window."""
    area = ar.async_get(hass).async_create("Terrace")
    registry = dr.async_get(hass)
    for uid in (BLIND, SHUTTER, GATE, WINDOW):
        device = registry.async_get_device_by_identifier(("loxone_miniserver", uid), mock_config_entry.entry_id)
        assert device is not None, uid
        registry.async_update_device(device.id, area_id=area.id)
    return area.id


@pytest.mark.parametrize(
    ("service", "word"),
    [
        pytest.param("enable_sun_automation", "auto", id="enable"),
        pytest.param("quick_shade", "shade", id="shade"),
    ],
)
async def test_an_implicit_target_skips_what_cannot_do_it(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: str,
    word: str,
) -> None:
    """``all`` and an area target move the blind and raise nothing (review F5, ``required_features`` semantics).

    The shutter has no sun automation, the gate and the window are no
    Jalousies — reached through an implicit target they are skipped, and only
    the automatic blind is sent to. A named one raises (tests above).
    """
    await set_up(hass, mock_config_entry, setup_integration)
    area_id = await _put_covers_in_an_area(hass, mock_config_entry)

    await hass.services.async_call("loxone_miniserver", service, {ATTR_ENTITY_ID: ENTITY_MATCH_ALL}, blocking=True)
    all_writes = writes(loxone_harness)
    await hass.services.async_call("loxone_miniserver", service, {"area_id": area_id}, blocking=True)

    assert all_writes == [f"{BLIND}/{word}"]
    assert writes(loxone_harness) == [f"{BLIND}/{word}", f"{BLIND}/{word}"]


@pytest.mark.parametrize(
    ("service", "other"),
    [
        pytest.param("enable_sun_automation", GATE, id="enable-with-a-gate"),
        pytest.param("quick_shade", SHUTTER, id="shade-with-a-shutter"),
    ],
)
async def test_a_named_list_with_an_unfit_cover_moves_nothing(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: str,
    other: str,
) -> None:
    """Home Assistant's ``required_features`` refuses a named entity before any entity runs (review r2 R3).

    Naming the automatic blind together with a cover that cannot do the action
    raises, and the blind is not moved first.
    """
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises((ServiceNotSupported, ServiceValidationError)):
        await hass.services.async_call(
            "loxone_miniserver",
            service,
            {ATTR_ENTITY_ID: [entity_id(hass, Platform.COVER, BLIND), entity_id(hass, Platform.COVER, other)]},
            blocking=True,
        )

    assert writes(loxone_harness) == []
