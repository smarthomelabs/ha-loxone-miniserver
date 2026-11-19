"""The cover entity actions on the real ``hass`` (WP-B.28).

The three Jalousie actions keep the legacy names (``services-and-events.md``
§1: "the entity actions stay for existing automations and go through the same
command helper") and reach the entity methods WP-B.8 shipped — the same
command path as the select entity, which stays the primary control because it
has state. Gates and Windows are not Jalousies and get Home Assistant's
*does not support this action*; a Jalousie without the automatic gets the
cover platform's own translated refusal.

``say`` is **not here**: the owner dropped it until the TTS check
``LC-R.5a-4`` passes on the real house (review F2); it returns in a later
package. ``async_speak`` (WP-B.21) stays on the entity, unexposed.

All uuids and words are the synthetic fixture house's (AGENTS.md rule 2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceNotSupported, ServiceValidationError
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
