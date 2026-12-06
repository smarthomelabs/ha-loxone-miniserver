"""The media_player platform on the fake Miniserver (WP-B.21, ``docs/spec/entities/media_player.md``).

Real ``hass``, real ``media_player.*`` calls with ``blocking=True``, the library's
fake: the fixture house plus ``tests/fixtures/controls/B.21.json`` —

* "Study Speaker" (``volumeModes`` 3, absolute volume): the full documented state
  set — ``playState`` d602, ``power`` d603, ``volume`` d604, ``volumeStep`` d605,
  ``maxVolume`` d606, ``serverState`` d607, ``clientState`` d608, ``bluetooth``
  d609, ``isLocked`` d60a, ``jLocked`` d60b — the zone the state, command,
  volume and TTS tests drive;
* "Loft Speaker" (``volumeModes`` 4 = external pulses only): ``playState`` d612,
  ``volume`` d613, ``serverState`` d614, ``clientState`` d615, the zone absolute
  volume must be refused on;
* "Cellar Speaker" (``volumeModes`` 0, no mode bit seen): ``playState`` d622,
  ``serverState`` d623, ``clientState`` d624 — no volume state, no power.

The fake starts **without** any of the overlay's states, so every zone is
unavailable after setup — neither connection state has been seen (``media_player.md``
§2). Tests bring a zone online with ``_online`` (both connection words ``2``)
before asserting anything visible, because Home Assistant strips the attributes
of an unavailable entity. Values are pushed with ``harness.push`` and every
assertion after a push runs only behind a ``wait_until`` or a sentinel push on
the same socket — delivery order, never ``async_block_till_done`` alone. The
play-state words, the power claim and what a pulse zone does with an absolute
value are the open live checks ``LC-B.21-1..3``; these tests pin the contract
that holds whichever way they land.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import media_diagnostics
from custom_components.loxone_miniserver.const import ATTR_LOCKED, DOMAIN
from custom_components.loxone_miniserver.media_player import (
    ATTR_BLUETOOTH,
    ATTR_CLIENT_STATE,
    ATTR_IS_LOCKED,
    ATTR_MAX_VOLUME,
    ATTR_SERVER_STATE,
    ATTR_VALID_OUTPUTS,
    ATTR_VOLUME_STEP,
    LoxoneAudioZone,
    ha_volume,
    wire_volume,
)
from homeassistant.components.media_player import (
    ATTR_INPUT_SOURCE_LIST,
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_VOLUME_LEVEL,
    MediaPlayerDeviceClass,
    MediaPlayerEntityFeature,
    MediaPlayerService,
    MediaPlayerState,
    MediaType,
)
from homeassistant.components.media_player.const import ATTR_MEDIA_VOLUME_MUTED
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    EntityCategory,
    Platform,
)
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN
from homeassistant.exceptions import HomeAssistantError, ServiceNotSupported, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"

#: Study Speaker: the absolute-volume zone with the complete documented state set.
STUDY = P + "d601"
STUDY_PLAY, STUDY_POWER, STUDY_VOLUME = P + "d602", P + "d603", P + "d604"
STUDY_STEP, STUDY_MAX, STUDY_SERVER, STUDY_CLIENT = P + "d605", P + "d606", P + "d607", P + "d608"
STUDY_BT, STUDY_LOCKED, STUDY_JLOCKED = P + "d609", P + "d60a", P + "d60b"

#: Loft Speaker: volume driven by external pulses — no absolute volume (mode bit 4).
LOFT = P + "d611"
LOFT_PLAY, LOFT_VOLUME, LOFT_SERVER, LOFT_CLIENT = P + "d612", P + "d613", P + "d614", P + "d615"

#: Cellar Speaker: no volume mode bit seen, no volume state and no power at all.
CELLAR = P + "d621"
CELLAR_PLAY, CELLAR_SERVER, CELLAR_CLIENT = P + "d622", P + "d623", P + "d624"

#: Every state uuid of the overlay: the fake does not serve them, so all three
#: zones start unavailable (``media_player.md`` §2).
ZONE_STATE_UUIDS: Final = frozenset(
    {
        STUDY_PLAY,
        STUDY_POWER,
        STUDY_VOLUME,
        STUDY_STEP,
        STUDY_MAX,
        STUDY_SERVER,
        STUDY_CLIENT,
        STUDY_BT,
        STUDY_LOCKED,
        STUDY_JLOCKED,
        LOFT_PLAY,
        LOFT_VOLUME,
        LOFT_SERVER,
        LOFT_CLIENT,
        CELLAR_PLAY,
        CELLAR_SERVER,
        CELLAR_CLIENT,
    }
)

#: The transport features every zone gets (§3); ``VOLUME_SET`` is the only bit the
#: volume-mode mask adds (§4).
BASE_FEATURES: Final = (
    MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.PLAY_MEDIA
    | MediaPlayerEntityFeature.VOLUME_STEP
)


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.21 overlay, with none of its states served at start."""
    document = loxapp3_with("B.21")
    states = initial_states(document)
    for uuid in ZONE_STATE_UUIDS:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    *,
    platforms: list[Platform] | None = None,
) -> None:
    """Set the entry up with the media player (and where asked, the sensor platform too)."""
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=platforms or [Platform.MEDIA_PLAYER])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id(Platform.MEDIA_PLAYER, DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _zone_shows(hass: HomeAssistant, uid: str, zone: MediaPlayerState | str) -> Callable[[], bool]:
    """A ``wait_until`` predicate: the zone reports *zone*, so everything pushed before it landed."""
    return lambda: hass.states.get(_entity_id(hass, uid)) is not None and _state(hass, uid).state == zone


def _attribute_shows(hass: HomeAssistant, uid: str, name: str, value: object) -> Callable[[], bool]:
    """A ``wait_until`` predicate on an attribute, ordered on the same socket as the pushes."""
    return lambda: _state(hass, uid).attributes.get(name) == value


async def _online(hass: HomeAssistant, harness: MiniserverHarness, uid: str, server: str, client: str) -> None:
    """Report both connection states online, as a reachable zone does; returns once visible.

    The client word doubles as the delivery sentinel: the zone cannot be
    available before it landed, so everything pushed before this call has been
    applied when it returns (attributes of an unavailable entity are stripped,
    so its presence also proves attributes are being written again).
    """
    harness.push(server, 2.0)
    harness.push(client, 2.0)
    await wait_until(_attribute_shows(hass, uid, ATTR_CLIENT_STATE, "online"))


async def _call(
    hass: HomeAssistant,
    uid: str,
    service: MediaPlayerService | str,
    data: dict[str, object] | None = None,
) -> None:
    await hass.services.async_call(
        Platform.MEDIA_PLAYER,
        str(service),
        {ATTR_ENTITY_ID: _entity_id(hass, uid), **(data or {})},
        blocking=True,
    )


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every plain ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


def _sensor_shows(hass: HomeAssistant, entity_id: str, shown: str) -> Callable[[], bool]:
    """A ``wait_until`` predicate on a diagnostics sensor: always visible, even for a grey zone (§2)."""
    return lambda: (state := hass.states.get(entity_id)) is not None and state.state == shown


def _zone(hass: HomeAssistant, uid: str) -> LoxoneAudioZone:
    """The live entity object, for the methods core does not expose as services (TTS)."""
    entity = hass.data[str(Platform.MEDIA_PLAYER)].get_entity(_entity_id(hass, uid))
    assert isinstance(entity, LoxoneAudioZone)
    return entity


# ------------------------------------------------------------------- inventory


async def test_the_audio_zone_inventory(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``media_player.md`` §1: one main player per AudioZoneV2, unique id = ``uuidAction``."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    built = {
        entry.unique_id: entry for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)
    }

    assert set(built) == {STUDY, LOFT, CELLAR}
    for uid in (STUDY, LOFT, CELLAR):
        record = built[uid]
        assert (record.original_name, record.translation_key, record.entity_category) == (None, None, None)
        assert record.disabled_by is None
    # main entity, no own name: the id derives from the device name (§2 naming rules).
    assert (built[STUDY].entity_id, built[LOFT].entity_id, built[CELLAR].entity_id) == (
        "media_player.living_room_study_speaker",
        "media_player.living_room_loft_speaker",
        "media_player.living_room_cellar_speaker",
    )

    # attributes are only written while the zone is reachable, so bring all three online first.
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    await _online(hass, loxone_harness, LOFT, LOFT_SERVER, LOFT_CLIENT)
    await _online(hass, loxone_harness, CELLAR, CELLAR_SERVER, CELLAR_CLIENT)

    # the seven transport features everywhere; VOLUME_SET only where the mask allows it (§3-§4).
    assert _state(hass, STUDY).attributes[ATTR_SUPPORTED_FEATURES] == (
        BASE_FEATURES | MediaPlayerEntityFeature.VOLUME_SET
    )
    assert _state(hass, CELLAR).attributes[ATTR_SUPPORTED_FEATURES] == (
        BASE_FEATURES | MediaPlayerEntityFeature.VOLUME_SET
    )
    assert _state(hass, LOFT).attributes[ATTR_SUPPORTED_FEATURES] == BASE_FEATURES
    # volumeModes 4 is the pulses bit alone: the only zone of the three without the absolute bit (§4).

    # §1: device class is a speaker — an output-less zone (the Loft) keeps it.
    for uid in (STUDY, LOFT, CELLAR):
        assert _state(hass, uid).attributes[ATTR_DEVICE_CLASS] == MediaPlayerDeviceClass.SPEAKER


async def test_a_zone_is_unavailable_until_the_miniserver_reports(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """No connection state seen: unavailable, and never a defaulted off or idle (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, STUDY).state == STATE_UNAVAILABLE

    # both words online but no play state yet: the player is reachable and *unknown*.
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    state = _state(hass, STUDY)
    assert state.state == STATE_UNKNOWN
    assert "uuid" not in state.attributes  # compat entries only (D-4)
    assert ATTR_MEDIA_VOLUME_LEVEL not in state.attributes


async def test_a_compat_zone_carries_the_static_attributes(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A reachable zone carries its ``uuid`` and ``AudioZoneV2`` label on a compat entry.

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    state = _state(hass, STUDY)
    assert state.attributes["uuid"] == STUDY
    assert state.attributes["device_type"] == "AudioZoneV2"


# -------------------------------------------------------------- the state model


@pytest.mark.parametrize(
    ("play", "expected"),
    [
        pytest.param(2.0, MediaPlayerState.PLAYING, id="playing"),
        pytest.param(1.0, MediaPlayerState.PAUSED, id="paused"),
        pytest.param(0.0, MediaPlayerState.IDLE, id="stopped-is-idle"),
        pytest.param(-1.0, STATE_UNKNOWN, id="minus-one-is-unknown"),
        pytest.param(7.0, STATE_UNKNOWN, id="an-unmapped-code-is-unknown"),
        pytest.param("hello", STATE_UNKNOWN, id="text-is-unknown"),
    ],
)
async def test_the_play_state_word_decides_the_state(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    play: float | str,
    expected: str,
) -> None:
    """``2``/``1``/``0`` → playing/paused/idle; the documented ``-1`` and any junk → unknown (§2).

    0 is a streamed *stopped* fact (idle — Home Assistant has no stopped, and off
    there is a power claim the play state does not make); ``-1`` is the
    documented "not connected" and never becomes paused. The word values are the
    ``LC-B.21-1`` reading — the table itself is what a live check confirms.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)

    if expected == STATE_UNKNOWN:
        # establish a visible state first, so "back to unknown" is an observable
        # transition and not a predicate satisfied before the junk was delivered.
        loxone_harness.push(STUDY_PLAY, 2.0)
        await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.PLAYING))
        loxone_harness.push(STUDY_PLAY, play)
        await wait_until(_zone_shows(hass, STUDY, STATE_UNKNOWN))
    else:
        loxone_harness.push(STUDY_PLAY, play)
        await wait_until(_zone_shows(hass, STUDY, expected))


async def test_power_off_wins_over_the_play_state(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``power`` off is the zone's only power claim and outranks any play state (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_PLAY, 2.0)
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.PLAYING))

    loxone_harness.push(STUDY_POWER, 0.0)
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.OFF))

    # and back: power on lets the still-current play state show again.
    loxone_harness.push(STUDY_POWER, 1.0)
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.PLAYING))


async def test_a_zone_without_a_power_state_never_claims_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The Cellar zone reports no ``power`` at all: an unreported power is not a power claim (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, CELLAR, CELLAR_SERVER, CELLAR_CLIENT)
    loxone_harness.push(CELLAR_PLAY, 2.0)
    await wait_until(_zone_shows(hass, CELLAR, MediaPlayerState.PLAYING))


@pytest.mark.parametrize(
    "junk",
    [pytest.param("hello", id="text"), pytest.param("nan", id="not-a-finite-number")],
)
async def test_junk_on_the_power_stream_changes_nothing(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
    junk: str,
) -> None:
    """Unreadable ``power`` is no information: the last readable power stays, one debug line (§2).

    The sentinel rides ``volumeStep`` (an extra attribute): core strips the *media*
    attributes wholesale once the zone reads ``off``, so a volume echo could not
    prove delivery here.
    """
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_POWER, 0.0)
    loxone_harness.push(STUDY_PLAY, 2.0)
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.OFF))

    caplog.clear()  # count only the records the junk itself can produce
    loxone_harness.push(STUDY_POWER, junk)
    loxone_harness.push(STUDY_STEP, 5.0)  # sentinel: its landing proves the junk was delivered
    await wait_until(_attribute_shows(hass, STUDY, ATTR_VOLUME_STEP, 5))

    assert _state(hass, STUDY).state == MediaPlayerState.OFF  # the junk never flipped power to on
    ignored = [record for record in caplog.records if "unreadable power" in record.getMessage()]
    assert [record.levelno for record in ignored] == [logging.DEBUG]  # exactly one debug line


# ------------------------------------------------------------------- volume


@pytest.mark.parametrize(
    ("ha", "wire"),
    [
        pytest.param(0.0, 0, id="floor"),
        pytest.param(0.45, 45, id="typical"),
        pytest.param(0.995, 100, id="rounds_up_not_down"),
        pytest.param(1.0, 100, id="ceiling"),
        pytest.param(-0.5, 0, id="clamped_from_below"),
        pytest.param(1.5, 100, id="clamped_from_above"),
    ],
)
def test_the_wire_volume_is_rounded_and_clamped(ha: float, wire: int) -> None:
    """``wire = round(ha * 100)`` clamped: 0.995 is 100 and not 99 (§4)."""
    assert wire_volume(ha) == wire


@pytest.mark.parametrize(
    ("wire", "ha"),
    [
        pytest.param(0.0, 0.0, id="zero-is-zero"),
        pytest.param(45.0, 0.45, id="percent"),
        pytest.param(150.0, 1.0, id="clamped"),
        pytest.param(-1.0, None, id="negative-is-no-volume"),
    ],
)
def test_the_pushed_volume_reads_back_on_the_ha_scale(wire: float, ha: float | None) -> None:
    assert ha_volume(wire) == ha


async def test_the_pushed_volume_maps_to_the_ha_scale(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``ha = wire / 100``: 45 on the wire is 0.45 on the dial (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_VOLUME, 45.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_MEDIA_VOLUME_LEVEL, 0.45))


async def test_a_negative_volume_is_no_volume_not_zero(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A negative push is what an externally driven zone sends: no volume, not a lying 0 (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_VOLUME, 45.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_MEDIA_VOLUME_LEVEL, 0.45))

    loxone_harness.push(STUDY_VOLUME, -1.0)
    loxone_harness.push(STUDY_STEP, 5.0)  # sentinel on the same socket
    await wait_until(_attribute_shows(hass, STUDY, ATTR_VOLUME_STEP, 5))
    assert ATTR_MEDIA_VOLUME_LEVEL not in _state(hass, STUDY).attributes


# ------------------------------------------------------------------ commands


COMMAND_ROWS: Final = [
    pytest.param(MediaPlayerService.MEDIA_PLAY, "play", id="play"),
    pytest.param(MediaPlayerService.MEDIA_PAUSE, "pause", id="pause"),
    pytest.param(MediaPlayerService.MEDIA_STOP, "pause", id="stop-is-pause"),
    pytest.param(MediaPlayerService.MEDIA_NEXT_TRACK, "next", id="next"),
    pytest.param(MediaPlayerService.MEDIA_PREVIOUS_TRACK, "prev", id="prev"),
    pytest.param(MediaPlayerService.VOLUME_UP, "volUp", id="volume-up"),
    pytest.param(MediaPlayerService.VOLUME_DOWN, "volDown", id="volume-down"),
]


@pytest.mark.parametrize(("service", "action"), COMMAND_ROWS)
async def test_a_transport_call_sends_the_documented_word_once(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    service: MediaPlayerService,
    action: str,
) -> None:
    """Each call sends exactly the documented word to ``uuidAction`` and assumes nothing (§3).

    Home Assistant does not hand a service call to an unavailable entity, so the
    zone is online first; the assertion is about the *word* and the untouched state.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)

    await _call(hass, STUDY, service)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{STUDY}/{action}"]
    # Code 200 proves nothing: the zone keeps showing what it showed before (§2, §3).
    assert _state(hass, STUDY).state == STATE_UNKNOWN


async def test_volume_set_maps_the_level_onto_the_wire_scale(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """0.45 leaves as ``volume/45`` — rounding, not truncation — and paints nothing (§3-§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_VOLUME, 12.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_MEDIA_VOLUME_LEVEL, 0.12))

    await _call(hass, STUDY, MediaPlayerService.VOLUME_SET, {ATTR_MEDIA_VOLUME_LEVEL: 0.45})
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{STUDY}/volume/45"]
    assert _state(hass, STUDY).attributes[ATTR_MEDIA_VOLUME_LEVEL] == 0.12  # only the echo may paint

    loxone_harness.push(STUDY_VOLUME, 45.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_MEDIA_VOLUME_LEVEL, 0.45))


async def test_a_pulse_zone_refuses_absolute_volume_at_both_guards(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``volumeModes`` 4: no VOLUME_SET bit (core refuses the call) and the method itself refuses (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, LOFT, LOFT_SERVER, LOFT_CLIENT)

    with pytest.raises(ServiceNotSupported) as core_refusal:
        await _call(hass, LOFT, MediaPlayerService.VOLUME_SET, {ATTR_MEDIA_VOLUME_LEVEL: 0.5})
    assert core_refusal.value.translation_domain == HOMEASSISTANT_DOMAIN
    assert core_refusal.value.translation_key == "service_not_supported"

    # the second guard: called directly (a future core, or the method as an action),
    # the zone still refuses instead of putting a silently dead volume/{v} on the wire.
    with pytest.raises(ServiceValidationError) as own_refusal:
        await _zone(hass, LOFT).async_set_volume_level(0.5)
    assert own_refusal.value.translation_domain == DOMAIN
    assert own_refusal.value.translation_key == "volume_absolute_unsupported"
    assert _writes(loxone_harness) == []


async def test_a_pulse_zone_still_steps_its_volume(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``volUp``/``volDown`` are the documented fallback every zone accepts, pulses included (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, LOFT, LOFT_SERVER, LOFT_CLIENT)

    await _call(hass, LOFT, MediaPlayerService.VOLUME_UP)
    await _call(hass, LOFT, MediaPlayerService.VOLUME_DOWN)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{LOFT}/volUp", f"{LOFT}/volDown"]


async def test_stop_never_paints_stopped_or_idle(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """STOP sends ``pause``; the shown state stays what the zone reports — ``F#14`` open (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_PLAY, 2.0)
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.PLAYING))

    await _call(hass, STUDY, MediaPlayerService.MEDIA_STOP)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{STUDY}/pause"]
    assert _state(hass, STUDY).state == MediaPlayerState.PLAYING  # no optimistic pause, stop or idle

    loxone_harness.push(STUDY_PLAY, 1.0)  # the zone's own report is the only thing that may paint
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.PAUSED))


async def test_a_failing_reply_surfaces_as_a_translated_command_failure(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A non-success ``Code`` on play reaches the caller as translated ``command_failed`` (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{STUDY}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, STUDY, MediaPlayerService.MEDIA_PLAY)

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


async def test_a_locked_zone_refuses_the_command_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1``: translated refusal naming the holder, nothing on the wire (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_JLOCKED, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, STUDY).attributes[ATTR_LOCKED] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, STUDY, MediaPlayerService.MEDIA_PLAY)

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


# ---------------------------------------------------------------- play_media


async def test_playing_a_favourite_sends_its_number(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The only playable media: ``playZoneFav/<id>`` for a numeric favourite, id 0 included (§5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)

    await _call(
        hass,
        STUDY,
        MediaPlayerService.PLAY_MEDIA,
        {ATTR_MEDIA_CONTENT_TYPE: "favorite", ATTR_MEDIA_CONTENT_ID: "3"},
    )
    await _call(
        hass,
        STUDY,
        MediaPlayerService.PLAY_MEDIA,
        {ATTR_MEDIA_CONTENT_TYPE: "favorite", ATTR_MEDIA_CONTENT_ID: "0"},
    )
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{STUDY}/playZoneFav/3", f"{STUDY}/playZoneFav/0"]


@pytest.mark.parametrize(
    ("content_type", "content_id"),
    [
        pytest.param(MediaType.MUSIC, "3", id="a-media-type-is-not-a-favourite"),
        pytest.param("favorite", "Jazz playlist", id="a-name-is-no-id"),
        pytest.param("favorite", "3a", id="a-suffixed-number"),
        pytest.param("favorite", " 3", id="leading-blank"),
        pytest.param("favorite", "", id="empty"),
    ],
)
async def test_anything_but_a_favourite_number_is_refused_before_the_wire(  # noqa: PLR0913 - fixtures plus the row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    content_type: str,
    content_id: str,
) -> None:
    """No favourites list exists to resolve a name against: the refusal names what to pass (§5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(
            hass,
            STUDY,
            MediaPlayerService.PLAY_MEDIA,
            {ATTR_MEDIA_CONTENT_TYPE: content_type, ATTR_MEDIA_CONTENT_ID: content_id},
        )

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "favorite_unknown"
    assert _writes(loxone_harness) == []


# ------------------------------------------------------------------------ TTS


async def test_speak_sends_the_text_escaped_exactly_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The entity method behind WP-B.28's action: text raw to the library, one escape on the wire (§5).

    ``quote`` turns the space into ``%20`` and the ``/`` into ``%2F`` so the text
    stays one path segment; a second escape here would send ``%2520`` and speak
    "percent twenty". Whether the firmware takes exactly this encoding is the
    library's live question (``LC-A.12-4``).
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    await _zone(hass, STUDY).async_speak("Pause / play now")
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{STUDY}/tts/Pause%20%2F%20play%20now"]


async def test_speak_with_a_volume_sends_it_on_the_wire_scale(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The volume parameter is Home Assistant's 0-1 and rides as the documented 0-100 (§4-§5)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _zone(hass, STUDY).async_speak("Dinner", volume=0.6)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{STUDY}/tts/Dinner/60"]


# ------------------------------------------------------- fiction stays refused


async def test_the_zone_offers_no_power_mute_or_source(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """TURN_ON/OFF, VOLUME_MUTE and SELECT_SOURCE are fiction while ``F#5``-``F#7`` stay open (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    feature_bits = _state(hass, STUDY).attributes[ATTR_SUPPORTED_FEATURES]
    for fiction in (
        MediaPlayerEntityFeature.TURN_ON,
        MediaPlayerEntityFeature.TURN_OFF,
        MediaPlayerEntityFeature.VOLUME_MUTE,
        MediaPlayerEntityFeature.SELECT_SOURCE,
        MediaPlayerEntityFeature.BROWSE_MEDIA,
    ):
        assert not feature_bits & fiction

    with pytest.raises(ServiceNotSupported) as raised:
        await _call(hass, STUDY, MediaPlayerService.TURN_ON)
    assert raised.value.translation_domain == HOMEASSISTANT_DOMAIN
    assert raised.value.translation_key == "service_not_supported"
    with pytest.raises(ServiceNotSupported):
        await _call(hass, STUDY, MediaPlayerService.TURN_OFF)
    with pytest.raises(ServiceNotSupported):
        await _call(hass, STUDY, MediaPlayerService.VOLUME_MUTE, {ATTR_MEDIA_VOLUME_MUTED: True})
    with pytest.raises(ServiceNotSupported):
        await _call(hass, STUDY, MediaPlayerService.SELECT_SOURCE, {"source": "Radio"})

    # and none of the fiction words ever reaches the wire, whatever the call path.
    assert [w for w in _writes(loxone_harness) if "mute" in w or "source" in w or w.endswith(("/on", "/off"))] == []


# ---------------------------------------------------------------- attributes


async def test_the_extra_attributes_come_only_from_reported_states(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """§6: each extra appears when its source arrives; the installation details state from the start."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)

    attrs = _state(hass, STUDY).attributes
    assert attrs[ATTR_VALID_OUTPUTS] is True  # detail, not a state: known from the structure (§1)
    assert attrs["group_name"] == "Whole house"
    assert attrs[ATTR_SERVER_STATE] == "online"  # both words rode along with _online
    assert attrs[ATTR_CLIENT_STATE] == "online"
    # a client that is merely *updating* (word -4) makes the zone unreachable, so its word
    # belongs to the sensor that stays readable then — not to an attribute here (§2).

    loxone_harness.push(STUDY_STEP, 5.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_VOLUME_STEP, 5))
    loxone_harness.push(STUDY_MAX, 80.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_MAX_VOLUME, 80))
    loxone_harness.push(STUDY_BT, 1.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_BLUETOOTH, value=True))
    loxone_harness.push(STUDY_LOCKED, 1.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_IS_LOCKED, value=True))

    # no source list, no metadata: nothing may appear here (§5).
    assert ATTR_INPUT_SOURCE_LIST not in _state(hass, STUDY).attributes


async def test_the_now_playing_surface_stays_empty(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Track metadata never arrives on the Miniserver push stream: nothing is invented (§5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, CELLAR, CELLAR_SERVER, CELLAR_CLIENT)
    attrs = _state(hass, CELLAR).attributes
    for absent in ("media_title", "media_artist", "media_album_name", "media_series_title", "app_name"):
        assert absent not in attrs


# ------------------------------------------------------- reachability (§2)


async def test_both_connection_states_must_be_online(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Server online alone or client online alone is not reachable: the zone stays unavailable (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.MEDIA_PLAYER, Platform.SENSOR])
    server_sensor = "sensor.living_room_study_speaker_server_state"
    client_sensor = "sensor.living_room_study_speaker_client_state"

    loxone_harness.push(STUDY_SERVER, 2.0)
    # the player shows no attributes while grey, so its own §2 sensor is the delivery
    # witness: the socket is FIFO, so the word arriving there proves the push landed.
    await wait_until(_sensor_shows(hass, server_sensor, "online"))
    assert _state(hass, STUDY).state == STATE_UNAVAILABLE

    # the mirror row, spelled out: the client online alone, server back offline.
    loxone_harness.push(STUDY_SERVER, 0.0)
    await wait_until(_sensor_shows(hass, server_sensor, "offline"))
    loxone_harness.push(STUDY_CLIENT, 2.0)
    await wait_until(_sensor_shows(hass, client_sensor, "online"))
    assert _state(hass, STUDY).state == STATE_UNAVAILABLE

    loxone_harness.push(STUDY_PLAY, 2.0)
    loxone_harness.push(STUDY_SERVER, 2.0)
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.PLAYING))


async def test_a_reachability_flip_is_logged_once_per_zone(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Loss and recovery each log one info line per zone, with the words that explain them (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.MEDIA_PLAYER, Platform.SENSOR])
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    server_sensor = "sensor.living_room_study_speaker_server_state"

    with caplog.at_level(logging.INFO):
        loxone_harness.push(STUDY_SERVER, 0.0)  # the music server goes offline
        # the grey player shows nothing; its own sensor is the FIFO delivery witness.
        await wait_until(_sensor_shows(hass, server_sensor, "offline"))
    assert _state(hass, STUDY).state == STATE_UNAVAILABLE
    loss = [record for record in caplog.records if "went unreachable" in record.getMessage()]
    assert [record.levelno for record in loss] == [logging.INFO]
    assert "server offline" in loss[0].getMessage()

    client_sensor = "sensor.living_room_study_speaker_client_state"
    loxone_harness.push(STUDY_CLIENT, -2.0)  # still unreachable: no second line for another report
    await wait_until(_sensor_shows(hass, client_sensor, "not_reachable"))
    assert [r for r in caplog.records if "went unreachable" in r.getMessage()] == loss  # still exactly one

    caplog.clear()
    with caplog.at_level(logging.INFO):
        loxone_harness.push(STUDY_SERVER, 2.0)
        loxone_harness.push(STUDY_CLIENT, 2.0)
        await wait_until(_sensor_shows(hass, client_sensor, "online"))
    recovered = [record for record in caplog.records if "online again" in record.getMessage()]
    assert [record.levelno for record in recovered] == [logging.INFO]


# ----------------------------------------------------- the §2 diagnostics sensors


async def test_the_connection_states_are_diagnostic_sensors(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The reason a grey zone is grey rides on sensors, visible while the player is not (§2, E-84)."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.MEDIA_PLAYER, Platform.SENSOR])
    registry = er.async_get(hass)

    server = registry.async_get_entity_id(Platform.SENSOR, DOMAIN, f"{STUDY}-server_state")
    client = registry.async_get_entity_id(Platform.SENSOR, DOMAIN, f"{STUDY}-client_state")
    assert (server, client) == (
        "sensor.living_room_study_speaker_server_state",
        "sensor.living_room_study_speaker_client_state",
    )
    assert server is not None
    assert client is not None

    # Goal 1 and §2's table: both rows are diagnostic-category and enabled by default.
    server_entry = registry.async_get(server)
    client_entry = registry.async_get(client)
    assert server_entry is not None
    assert client_entry is not None
    assert server_entry.entity_category is EntityCategory.DIAGNOSTIC
    assert client_entry.entity_category is EntityCategory.DIAGNOSTIC
    assert server_entry.disabled_by is None
    assert client_entry.disabled_by is None

    loxone_harness.push(STUDY_SERVER, 0.0)  # offline: the player goes grey at the same moment
    await wait_until(lambda: (state := hass.states.get(server)) is not None and state.state == "offline")
    assert _state(hass, STUDY).state == STATE_UNAVAILABLE
    # and the sensor itself stays readable — that is the whole point of the row.
    shown_state = hass.states.get(server)
    assert shown_state is not None
    assert shown_state.state == "offline"

    loxone_harness.push(STUDY_CLIENT, -4.0)
    await wait_until(lambda: (state := hass.states.get(client)) is not None and state.state == "updating")


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        pytest.param(2.0, "online", id="server-online"),
        pytest.param(-5.0, "rebooting", id="rebooting"),
        pytest.param(-2.0, "not_reachable", id="not-reachable"),
        pytest.param(-1.0, STATE_UNKNOWN, id="minus-one-is-no-option"),
        pytest.param(7.0, STATE_UNKNOWN, id="an-unknown-code"),
        pytest.param("hello", STATE_UNKNOWN, id="text"),
    ],
)
async def test_the_server_state_sensor_offers_no_fallback_label(  # noqa: PLR0913 - fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    value: float | str,
    shown: str,
) -> None:
    """The option table is the documented code table exactly; anything else is Home Assistant unknown (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.MEDIA_PLAYER, Platform.SENSOR])
    server = "sensor.living_room_study_speaker_server_state"

    if shown == STATE_UNKNOWN:
        # first a visible row, so the fall back to unknown is an observed transition.
        loxone_harness.push(STUDY_SERVER, 2.0)
        await wait_until(lambda: (state := hass.states.get(server)) is not None and state.state == "online")
    loxone_harness.push(STUDY_SERVER, value)
    await wait_until(lambda: (state := hass.states.get(server)) is not None and state.state == shown)
    written = hass.states.get(server)
    assert written is not None
    # the option list is the documented table exactly - no sixth word for -1.
    assert set(written.attributes.get("options") or []) == {
        "rebooting",
        "not_reachable",
        "offline",
        "initialising",
        "online",
    }


async def test_a_fractional_connection_code_is_read_as_the_library_reads_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """One rule for sensor and player: a present value is read through the library (§2).

    Integrator ruling 2026-11-18: the sensor and the player must agree. The
    library truncates a whole-number table read fractionally — 2.5 is its row
    ``2``, online — so the sensor shows exactly the word the player's
    availability is built from, and the zone is not grey on a value the
    library can still place.
    """
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.MEDIA_PLAYER, Platform.SENSOR])
    server = "sensor.living_room_study_speaker_server_state"
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)

    loxone_harness.push(STUDY_SERVER, 2.5)
    loxone_harness.push(STUDY_PLAY, 1.0)  # sentinel on the same socket: its landing proves 2.5 landed
    await wait_until(_zone_shows(hass, STUDY, MediaPlayerState.PAUSED))

    shown = hass.states.get(server)
    assert shown is not None
    assert shown.state == "online"  # the library's reading of 2.5, not a second rule
    playing = _state(hass, STUDY)
    assert playing.state == MediaPlayerState.PAUSED  # availability agrees: no grey for 2.5
    assert playing.attributes[ATTR_SERVER_STATE] == shown.state  # one decoder feeds both


async def test_a_junk_client_value_is_read_as_the_library_reads_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """An unreadable clientState carries no number: the library reads its offline-most -2.

    So the sensor shows the word that code has and the player goes grey — one
    reading, one word, both entities (§2, ruling 2026-11-18).
    """
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.MEDIA_PLAYER, Platform.SENSOR])
    client = "sensor.living_room_study_speaker_client_state"
    loxone_harness.push(STUDY_CLIENT, 2.0)
    await wait_until(_sensor_shows(hass, client, "online"))

    loxone_harness.push(STUDY_CLIENT, "hello")
    await wait_until(_sensor_shows(hass, client, "not_reachable"))
    assert _state(hass, STUDY).state == STATE_UNAVAILABLE


async def test_a_never_reported_client_reads_unknown_not_its_offline_code(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A clientState that never arrived is no information: the sensor stays unknown.

    The library reads a missing value as its offline-most -2; the sensor must not
    show that word before the Miniserver has said anything (ruling 2026-11-18).
    """
    await _set_up(hass, mock_config_entry, setup_integration, platforms=[Platform.MEDIA_PLAYER, Platform.SENSOR])
    server = "sensor.living_room_study_speaker_server_state"
    client = "sensor.living_room_study_speaker_client_state"
    loxone_harness.push(STUDY_SERVER, 2.0)
    await wait_until(_sensor_shows(hass, server, "online"))  # the delivery witness

    client_state = hass.states.get(client)
    assert client_state is not None
    assert client_state.state == STATE_UNKNOWN
    assert _state(hass, STUDY).state == STATE_UNAVAILABLE


def test_the_deferred_schemas_attribute_rejects_other_names() -> None:
    """``__getattr__`` serves exactly the one deferred name (the PEP 562 pattern's contract)."""
    with pytest.raises(AttributeError, match="no attribute 'not_a_schema_row'"):
        getattr(media_diagnostics, "not_a_schema_row")  # noqa: B009 - the attribute miss is the point


# ------------------------------------------------------------------ snapshot


async def test_every_media_player_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every zone this house builds, with the Study zone live."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _online(hass, loxone_harness, STUDY, STUDY_SERVER, STUDY_CLIENT)
    loxone_harness.push(STUDY_POWER, 1.0)
    loxone_harness.push(STUDY_PLAY, 2.0)
    loxone_harness.push(STUDY_VOLUME, 45.0)
    await wait_until(_attribute_shows(hass, STUDY, ATTR_MEDIA_VOLUME_LEVEL, 0.45))

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)
