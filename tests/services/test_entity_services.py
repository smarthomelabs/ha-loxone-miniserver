"""The cover and media_player entity actions on the real ``hass`` (WP-B.28).

The three Jalousie actions keep the legacy names (``services-and-events.md``
§1: "the entity actions stay for existing automations and go through the same
command helper") and reach the entity methods WP-B.8 shipped — the same
command path as the select entity, which stays the primary control because it
has state. Gates and Windows are not Jalousies and get Home Assistant's
*does not support this action*; a Jalousie without the automatic gets the
cover platform's own translated refusal. ``say`` is the TTS gate of the card:
WP-B.21 shipped :meth:`LoxoneAudioZone.async_speak` and the check gating the
action, ``LC-R.5a-4`` (title: "media_player: audio zone — power stream, the
`-1` sentinels, external volume, `tts`"), is **open** — its fail branch ("tts
unwanted or inaudible → drop the action") has not been reached, and
``LC-B.21-1`` steps 8-9 need exactly this action to be testable.

All uuids and words are the synthetic fixture house's (AGENTS.md rule 2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import probatio
import pytest
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceNotSupported, ServiceValidationError
from tests.helpers import wait_until
from tests.services.conftest import (
    BLIND,
    GATE,
    SHUTTER,
    STUDY,
    WINDOW,
    entity_id,
    set_up,
    writes,
)

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import SetupIntegration

#: The Study zone's connection states: the player is only reachable — and only
#: an entity service candidate — while server **and** client report online.
STUDY_SERVER, STUDY_CLIENT = "00000000-0000-0000-000000000000d607", "00000000-0000-0000-000000000000d608"


async def _online(hass: HomeAssistant, harness: MiniserverHarness) -> None:
    """Report both connection states online and wait until the zone shows it (WP-B.21's sentinel)."""
    harness.push(STUDY_SERVER, 2.0)
    harness.push(STUDY_CLIENT, 2.0)
    await wait_until(
        lambda: (
            (state := hass.states.get(entity_id(hass, Platform.MEDIA_PLAYER, STUDY))) is not None
            and state.attributes.get("client_state") == "online"
        )
    )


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
    """Gates and windows carry no sun automation: Home Assistant's own *not supported*, nothing sent."""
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


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        pytest.param({}, "tts/Pause%20%2F%20play%20now", id="bare"),
        pytest.param({"volume": 0.6}, "tts/Pause%20%2F%20play%20now/60", id="with-volume"),
    ],
)
async def test_speaking_rides_the_zone_method_and_the_library_escape_once(  # noqa: PLR0913 - fixtures plus parameters
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    extra: dict[str, Any],
    expected: str,
) -> None:
    """The action reaches ``async_speak``: text escaped exactly once, volume on the wire's 0-100 scale."""
    await set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness)

    await hass.services.async_call(
        "loxone_miniserver",
        "say",
        {
            ATTR_ENTITY_ID: entity_id(hass, Platform.MEDIA_PLAYER, STUDY),
            "message": "Pause / play now",
            **extra,
        },
        blocking=True,
    )

    assert writes(loxone_harness) == [f"{STUDY}/{expected}"]


async def test_a_volume_outside_the_scale_is_refused_before_the_wire(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Home Assistant's 0-1 scale is enforced by the schema; nothing reaches the zone."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(
            "loxone_miniserver",
            "say",
            {
                ATTR_ENTITY_ID: entity_id(hass, Platform.MEDIA_PLAYER, STUDY),
                "message": "x",
                "volume": 1.5,
            },
            blocking=True,
        )

    assert writes(loxone_harness) == []


async def test_speaking_needs_a_message(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A missing message is a schema error, not an empty announcement."""
    await set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(
            "loxone_miniserver",
            "say",
            {ATTR_ENTITY_ID: entity_id(hass, Platform.MEDIA_PLAYER, STUDY)},
            blocking=True,
        )

    assert writes(loxone_harness) == []
