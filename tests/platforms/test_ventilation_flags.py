"""The optional ventilation entities are the block's own features (WP-LF.2, WP-I.3, ``LC-I.F9-5``).

Real ``hass``, the library's fake, the fixture house plus ``tests/fixtures/controls/LF.2.json``:
three ``Ventilation`` blocks with the same reading states and different capability details.
"Quiet Handler" carries every ``has*`` detail as ``false`` — the block the owner's
house reported on 2026-11-20, whose details `LC-I.F9-5` records as "the features absent:
``hasPresence``, ``hasIndoorHumidity`` and ``hasAirQuality`` are all ``false`` (likewise
``hasHumidityMax``, ``hasAbsenceMin/Max``, ``hasPresenceMin/Max`` and ``hasHeatExchanger``)"
— "Full Handler" names every documented feature except the two the observed block carries
as ``true`` (its air-quality sensors therefore survive on the *unnamed* arm), and
"Flagged Handler" carries the flags without the states.

The rule `LC-I.F9-5` asked for and WP-LF.2 applies (owner decision 2026-11-21): an optional
ventilation entity is hidden only when the block *names* its capability detail and answers
``false``; a detail the block does not name keeps the entity, the behaviour legacy and main
ship. The mapping is the library's, never an invented one — ``aioloxone/docs/spec/controls/ventilation.md``
§States: "``hasAirQuality`` and ``hasHeatExchanger`` — undocumented but delivered [O owner's
Gen 1, fw 17.3, 2026-11-26 …]: read like the documented flags: only an explicit ``false``
hides the matching reading (``airQualityIndoor``, ``airQualityMax``), an absent key keeps it"
— and the attribute is the library's parse
(:class:`aioloxone.controls.climate.VentilationDetails`: ``has_presence``,
``has_indoor_humidity``, ``has_humidity_max``, ``has_presence_min``, ``has_presence_max``,
``has_absence_min``, ``has_absence_max``, ``has_air_quality``). WP-I.3 gates the two
air-quality sensors on ``hasAirQuality`` like every other row, so the "Quiet Handler",
which answers ``hasAirQuality: false`` while its ``airQualityIndoor`` reads 0 ppm, gets
neither of them; ``hasHeatExchanger`` "is carried for consumers" and gates no reading yet
(same spec paragraph), so no row here reads it.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Final

import pytest
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.platform_setup import Unplanned
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNKNOWN, Platform
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity_platform import async_get_platforms
from tests.conftest import initial_states
from tests.dynamic.conftest import Deployer, settle
from tests.helpers import wait_until

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.testing import MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"

QUIET, FULL, FLAGGED = P + "e201", P + "e211", P + "e221"

#: The optional readings and the presence sensor, per block: the state uuid is the entity's unique id.
QUIET_HUMIDITY, QUIET_HUMIDITY_MAX = P + "e204", P + "e205"
QUIET_PRESENCE_MIN, QUIET_PRESENCE_MAX = P + "e208", P + "e209"
QUIET_ABSENCE_MIN, QUIET_ABSENCE_MAX = P + "e20a", P + "e20b"
QUIET_PRESENCE, QUIET_INDOOR = P + "e20e", P + "e202"
QUIET_OUTDOOR, QUIET_QUALITY, QUIET_QUALITY_MAX = P + "e203", P + "e206", P + "e207"
QUIET_MODE = P + "e20c"

FULL_HUMIDITY, FULL_HUMIDITY_MAX = P + "e214", P + "e215"
FULL_QUALITY, FULL_QUALITY_MAX = P + "e216", P + "e217"
FULL_PRESENCE_MIN, FULL_PRESENCE_MAX = P + "e218", P + "e219"
FULL_ABSENCE_MIN, FULL_ABSENCE_MAX = P + "e21a", P + "e21b"
FULL_PRESENCE, FULL_INDOOR = P + "e21e", P + "e212"

#: The flagged block's two optional states: it names every feature and reports two of the states.
FLAGGED_HUMIDITY, FLAGGED_PRESENCE = P + "e222", P + "e223"

#: The optional entities of a block that advertises every documented feature, as (domain, id).
FULL_OPTIONAL: Final = (
    (str(Platform.SENSOR), FULL_HUMIDITY),
    (str(Platform.SENSOR), FULL_HUMIDITY_MAX),
    (str(Platform.SENSOR), FULL_QUALITY),
    (str(Platform.SENSOR), FULL_QUALITY_MAX),
    (str(Platform.SENSOR), FULL_PRESENCE_MIN),
    (str(Platform.SENSOR), FULL_PRESENCE_MAX),
    (str(Platform.SENSOR), FULL_ABSENCE_MIN),
    (str(Platform.SENSOR), FULL_ABSENCE_MAX),
    (str(Platform.BINARY_SENSOR), FULL_PRESENCE),
)

#: The flagged block's two: a feature the block names *and* reports a state for.
FLAGGED_OPTIONAL: Final = (
    (str(Platform.SENSOR), FLAGGED_HUMIDITY),
    (str(Platform.BINARY_SENSOR), FLAGGED_PRESENCE),
)

#: Every optional id of the three blocks, so one scan shows what each block lacks.
_OPTIONAL_UIDS: Final = (
    QUIET_HUMIDITY,
    QUIET_HUMIDITY_MAX,
    QUIET_QUALITY,
    QUIET_QUALITY_MAX,
    QUIET_PRESENCE_MIN,
    QUIET_PRESENCE_MAX,
    QUIET_ABSENCE_MIN,
    QUIET_ABSENCE_MAX,
    QUIET_PRESENCE,
    FULL_HUMIDITY,
    FULL_HUMIDITY_MAX,
    FULL_QUALITY,
    FULL_QUALITY_MAX,
    FULL_PRESENCE_MIN,
    FULL_PRESENCE_MAX,
    FULL_ABSENCE_MIN,
    FULL_ABSENCE_MAX,
    FULL_PRESENCE,
    FLAGGED_HUMIDITY,
    FLAGGED_PRESENCE,
)

#: One case per documented detail that gates a reading: the wire spelling and the optional
#: entities that detail alone keeps (``hasAirQuality`` owns both air-quality sensors).
#: ``hasIndoorHumidity`` is the corrected spelling the spec tells the library to accept.
DETAIL_CASES: Final = (
    pytest.param("hasPresence", ((str(Platform.BINARY_SENSOR), FULL_PRESENCE),), id="hasPresence"),
    pytest.param("hasIndorHumidity", ((str(Platform.SENSOR), FULL_HUMIDITY),), id="hasIndorHumidity"),
    pytest.param("hasIndoorHumidity", ((str(Platform.SENSOR), FULL_HUMIDITY),), id="hasIndoorHumidity"),
    pytest.param("hasHumidityMax", ((str(Platform.SENSOR), FULL_HUMIDITY_MAX),), id="hasHumidityMax"),
    pytest.param("hasPresenceMin", ((str(Platform.SENSOR), FULL_PRESENCE_MIN),), id="hasPresenceMin"),
    pytest.param("hasPresenceMax", ((str(Platform.SENSOR), FULL_PRESENCE_MAX),), id="hasPresenceMax"),
    pytest.param("hasAbsenceMin", ((str(Platform.SENSOR), FULL_ABSENCE_MIN),), id="hasAbsenceMin"),
    pytest.param("hasAbsenceMax", ((str(Platform.SENSOR), FULL_ABSENCE_MAX),), id="hasAbsenceMax"),
    pytest.param(
        "hasAirQuality",
        ((str(Platform.SENSOR), FULL_QUALITY), (str(Platform.SENSOR), FULL_QUALITY_MAX)),
        id="hasAirQuality",
    ),
)

#: Every capability detail that gates a row, answered ``false`` (``hasIndorHumidity`` carrying
#: the documented misspelling); a case flips just its own detail to ``true``, so the other rows
#: meet the hiding arm of the rule and only the tested one meets the keeping arm.
#: ``hasHeatExchanger`` is deliberately absent: no row is gated on it.
_DETAILS_FALSE: Final = {
    "hasPresence": False,
    "hasIndorHumidity": False,
    "hasHumidityMax": False,
    "hasPresenceMin": False,
    "hasPresenceMax": False,
    "hasAbsenceMin": False,
    "hasAbsenceMax": False,
    "hasAirQuality": False,
}

_PLATFORMS: Final = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _document(
    loxapp3_with: Loxapp3With,
    *,
    details: Mapping[str, bool] | None = None,
    without: tuple[str, ...] = (),
) -> dict[str, Any]:
    """The fixture house with the three ventilation blocks.

    ``details`` replaces the full block's whole ``details`` object (``None``: leave the fixture's
    own, which names every documented feature); ``without`` drops the named blocks, so a case is
    answered by the block under test and by nothing else.
    """
    document = loxapp3_with("LF.2")
    if details is not None:
        document["controls"][FULL]["details"] = {"type": 0, **details}
    for control in without:
        document["controls"].pop(control)
    return document


def _entity_id(hass: HomeAssistant, platform: Platform, uid: str) -> str | None:
    """The registry's entity id for one unique id in one domain (``None``: never registered)."""
    return er.async_get(hass).async_get_entity_id(str(platform), DOMAIN, uid)


def _state(hass: HomeAssistant, platform: Platform, uid: str) -> State | None:
    """The state of one optional entity, or ``None`` when no such entity is registered."""
    entity_id = _entity_id(hass, platform, uid)
    return None if entity_id is None else hass.states.get(entity_id)


def _value(hass: HomeAssistant, platform: Platform, uid: str) -> str | None:
    """The state string of one optional entity, or ``None`` when it does not exist."""
    state = _state(hass, platform, uid)
    return None if state is None else state.state


def _built_optional(hass: HomeAssistant) -> list[tuple[str, str]]:
    """Every optional ventilation entity the registry holds, as (domain, unique id) pairs."""
    return [
        (str(platform), uid)
        for uid in _OPTIONAL_UIDS
        for platform in (Platform.SENSOR, Platform.BINARY_SENSOR)
        if _entity_id(hass, platform, uid) is not None
    ]


async def _set_up(  # noqa: PLR0913 - a fake and the entry that points at it
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    document: dict[str, Any],
    *,
    states: Mapping[str, float] | None = None,
) -> MiniserverHarness:
    """Run a fake serving ``document`` and load the entry on the two platforms that own these rows.

    ``states`` overrides single values of the fake's first state table.
    """
    config = loxone_fake_config_factory(document, states={**initial_states(document), **(states or {})})
    harness = await loxone_harness_factory(config)
    await setup_integration(hass, loxone_entry_factory(harness), platforms=_PLATFORMS)
    return harness


# ------------------------------------------------------- §2.8/§1 both ways, in one structure


async def test_a_block_that_advertises_no_feature_builds_none_of_them(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The observed block, next to its opposite: every ``has*`` that gates a row is ``false``, so
    none of its nine optional entities exists — the air-quality pair among them (WP-I.3) — while
    the sibling block that advertises them keeps all nine, and the readings no capability detail
    covers stay on both (§2.8, ``LC-I.F9-5``)."""
    harness = await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with),
    )

    assert _built_optional(hass) == [*FULL_OPTIONAL, *FLAGGED_OPTIONAL]
    # the block names hasAirQuality false: the pair that read 0 ppm forever is gone (WP-I.3)
    assert _entity_id(hass, Platform.SENSOR, QUIET_QUALITY) is None
    assert _entity_id(hass, Platform.SENSOR, QUIET_QUALITY_MAX) is None
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) is not None

    # the readings the observed block does stream, pushed: nothing appears late either
    harness.push(QUIET_HUMIDITY, 45.0)
    harness.push(QUIET_PRESENCE, 1.0)
    harness.push(FULL_HUMIDITY, 55.0)  # sentinel on the same socket: its landing proves both landed
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "55.0")

    assert _built_optional(hass) == [*FULL_OPTIONAL, *FLAGGED_OPTIONAL]


# ------------------------------------------------------------------ one detail, one entity


@pytest.mark.parametrize(("detail", "kept"), DETAIL_CASES)
async def test_one_detail_builds_only_its_own_entity(  # noqa: PLR0913 - a fake, its entry and the case
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
    detail: str,
    kept: tuple[tuple[str, str], ...],
) -> None:
    """A block answering every detail ``false`` except one keeps exactly those entities: each
    detail maps to its own rows, no other optional row reads it, and both spellings of the
    indoor-humidity detail count (§2.8, ``LC-I.F9-5``)."""
    await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, details={**_DETAILS_FALSE, detail: True}, without=(FLAGGED,)),
    )

    assert _built_optional(hass) == list(kept)


async def test_a_missing_detail_keeps_the_entity(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The owner's rule, the third arm of it: a feature is hidden only when the block *names* its
    detail and answers ``false``. A ``details`` object that names none — older firmware, blocks
    the library's parser has no flag for — keeps every entity, exactly the behaviour main ships:
    silence is not a refusal. The other two arms live beside it here: named ``false`` hides
    (:func:`test_a_block_that_advertises_no_feature_builds_none_of_them`), named ``true`` keeps
    (the "Full Handler" of the same test) (§2.8, ``LC-I.F9-5``, owner decision 2026-11-21)."""
    await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, details={}, without=(QUIET, FLAGGED)),
    )

    assert _built_optional(hass) == list(FULL_OPTIONAL), "a detail that is not there is no refusal"


@pytest.mark.parametrize(
    ("details", "absent"),
    [
        pytest.param(
            {"hasIndoorHumidity": False},
            (str(Platform.SENSOR), FULL_HUMIDITY),
            id="corrected-spelling-answer-false-hides",
        ),
        pytest.param(
            {"hasPresence": False},
            (str(Platform.BINARY_SENSOR), FULL_PRESENCE),
            id="spelling-absent-keeps-humidity",
        ),
    ],
)
async def test_the_corrected_humidity_spelling_counts_as_a_refusal_too(  # noqa: PLR0913 - a fake, its entry and the case
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
    details: Mapping[str, bool],
    absent: tuple[str, str],
) -> None:
    """The refused spelling is the corrected ``hasIndoorHumidity``, not only the misspelling the
    fixture house usually carries (``LIB ventilation`` §States: "accept the documented misspelling
    **and** a corrected spelling if one appears"): a block naming only that spelling ``false``
    loses the humidity sensor, and a block that does not name it at all — here, naming only
    ``hasPresence`` ``false`` — keeps it."""
    await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, details=details, without=(QUIET, FLAGGED)),
    )

    assert _built_optional(hass) == [item for item in FULL_OPTIONAL if item != absent]


# ------------------------------------------------------ a feature the block does not report


async def test_a_detail_without_its_state_builds_nothing(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The third block names every documented feature and reports two of these states, so it gets
    exactly those two and no invented id for the rest: the row needs its state *and* its detail
    ("Flagged Handler"; §2.8's state-uuid rule, ``storage-layout.md`` §3)."""
    await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, without=(QUIET, FULL)),
    )

    assert _built_optional(hass) == list(FLAGGED_OPTIONAL)


# ---------------------------------------------------------- no-indoor-sensor sentinel


async def test_minus_ninety_nine_on_the_indoor_temperature_is_no_reading(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The owner's decision on the live observation (``LC-I.F9-5``, 2026-11-20): a block with no
    indoor sensor streams ``-99`` on ``temperatureIndoor``, so that exact value publishes nothing
    — a block with a sensor streams real readings and keeps showing them, in both directions.
    "That exact value on that sensor" is pinned too: ``-99.5`` and ``-98`` keep their value on
    the indoor sensor, and ``-99`` on the outdoor sensor is a reading like any other."""
    harness = await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, without=(FLAGGED,)),
    )
    harness.push(QUIET_INDOOR, 21.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")

    harness.push(QUIET_INDOOR, -99.0)
    harness.push(FULL_HUMIDITY, 45.0)  # sentinel on the same socket: -99 has landed behind it
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "45.0")
    assert _value(hass, Platform.SENSOR, QUIET_INDOOR) == STATE_UNKNOWN, "-99 on this sensor is no sensor"

    harness.push(QUIET_INDOOR, 21.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")

    harness.push(QUIET_INDOOR, -99.5)
    harness.push(FULL_HUMIDITY, 45.5)  # sentinel on the same socket: -99.5 has landed behind it
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "45.5")
    assert _value(hass, Platform.SENSOR, QUIET_INDOOR) == "-99.5", "-99.5 is a reading, not the sentinel"

    harness.push(QUIET_INDOOR, -98.0)
    harness.push(FULL_HUMIDITY, 46.0)
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "46.0")
    assert _value(hass, Platform.SENSOR, QUIET_INDOOR) == "-98.0", "-98 is a reading too"

    harness.push(QUIET_OUTDOOR, -99.0)
    harness.push(FULL_HUMIDITY, 46.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "46.5")
    assert _value(hass, Platform.SENSOR, QUIET_OUTDOOR) == "-99.0", "-99 on the outdoor sensor is a reading"


async def test_a_block_that_streams_only_minus_ninety_nine_gets_no_indoor_sensor(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The owner's block of 2026-12-25 (WP-P.25): it has no indoor sensor, so ``-99`` is all it
    ever streams, and a card for it would be *unknown* for good. No entity exists until the
    first real reading, which adds it with that reading; the outdoor sensor of the same block is
    there from the start."""
    harness = await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, without=(FLAGGED,)),
        states={QUIET_INDOOR: -99.0},
    )
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) is None, "no value yet: no indoor sensor"
    assert _entity_id(hass, Platform.SENSOR, QUIET_OUTDOOR) is not None

    harness.push(QUIET_INDOOR, -99.0)
    harness.push(FULL_HUMIDITY, 45.0)  # sentinel on the same socket: -99 has landed behind it
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "45.0")
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) is None, "-99 is no sensor: still no entity"

    harness.push(QUIET_INDOOR, 21.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")


async def test_an_indoor_record_of_a_block_without_a_sensor_stays_unknown(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """Review P.25 recheck blocker: a ``-99`` never releases a recorded indoor sensor. An earlier
    build registered the indoor sensor of a block that streams ``-99``; setup adds it under its
    own entity id, the ``-99`` publishes *unknown*, and the record stays."""
    document = _document(loxapp3_with, without=(FLAGGED,))
    states = {**initial_states(document), QUIET_INDOOR: -99.0}  # the first state table already says -99
    harness = await loxone_harness_factory(loxone_fake_config_factory(document, states=states))
    entry = loxone_entry_factory(harness)
    _pre_register(hass, entry, Platform.SENSOR, QUIET_INDOOR)
    old_id = _entity_id(hass, Platform.SENSOR, QUIET_INDOOR)
    assert old_id is not None
    await setup_integration(hass, entry, platforms=_PLATFORMS)

    harness.push(QUIET_INDOOR, -99.0)
    harness.push(FULL_HUMIDITY, 45.0)
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "45.0")
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) == old_id, "the record stays"
    assert _value(hass, Platform.SENSOR, QUIET_INDOOR) == STATE_UNKNOWN

    harness.push(QUIET_INDOOR, 20.0)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "20.0")
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) == old_id


async def test_a_minus_ninety_nine_after_reload_keeps_the_indoor_entity_id(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """Review P.25 recheck blocker: a sensor that has had a real reading is registered, and a
    single ``-99`` after a reload does not release its entity id. Another entity that asks for
    that id meanwhile gets another one, and the next real reading still lands on the original
    entity id and registry record, so the recorder history stays joined."""
    harness = await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, without=(FLAGGED,)),
        states={QUIET_INDOOR: 21.5},
    )
    entities = er.async_get(hass)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")
    old_id = _entity_id(hass, Platform.SENSOR, QUIET_INDOOR)
    assert old_id is not None
    record = entities.async_get(old_id)
    assert record is not None
    (entry,) = hass.config_entries.async_entries(DOMAIN)
    harness.push(QUIET_INDOOR, -99.0)  # the block's latest value, so the next session starts on -99
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == STATE_UNKNOWN)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    harness.push(FULL_HUMIDITY, 47.0)  # the new session is live: its first table has landed
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "47.0")
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) == old_id, "one -99 releases nothing"
    rival = entities.async_get_or_create(
        str(Platform.SENSOR), "template", "rival", suggested_object_id=old_id.split(".", 1)[1]
    )
    assert rival.entity_id != old_id, "the record still reserves the entity id"

    harness.push(QUIET_INDOOR, 22.0)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "22.0")
    restored = entities.async_get(old_id)
    assert restored is not None
    assert (restored.unique_id, restored.id) == (QUIET_INDOOR, record.id), "same record, same entity id"


async def test_a_sensor_platform_set_up_mid_session_seeds_the_indoor_sensor(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """A platform set up again on a running session (the dynamic pass unloads and re-forwards
    platforms) never sees the first reading arrive again: the session's snapshot already holds
    it, so the indoor sensor is added from the snapshot instead of waiting for the next value."""
    harness = await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, without=(FLAGGED,)),
        states={QUIET_INDOOR: -99.0},
    )
    harness.push(QUIET_INDOOR, 21.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    assert await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR])
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR])
    await hass.async_block_till_done()

    assert _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5", "seeded from the snapshot, no new value needed"


async def test_an_indoor_record_keeps_its_entity_id_until_the_first_reading(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """Review P.25 blocker: an indoor record of an earlier setup is not released while the
    session has not said anything about the block. Another entity that asks for the same object
    id meanwhile gets another one, and the first reading brings the sensor back under the
    record's entity id and registry id, so the recorder history under that entity id stays
    joined."""
    document = _document(loxapp3_with, without=(FLAGGED,))
    states = initial_states(document)
    del states[QUIET_INDOOR]  # the first state table says nothing about the indoor temperature
    harness = await loxone_harness_factory(loxone_fake_config_factory(document, states=states))
    entry = loxone_entry_factory(harness)
    _pre_register(hass, entry, Platform.SENSOR, QUIET_INDOOR)
    entities = er.async_get(hass)
    old_id = _entity_id(hass, Platform.SENSOR, QUIET_INDOOR)
    assert old_id is not None
    record = entities.async_get(old_id)
    assert record is not None
    await setup_integration(hass, entry, platforms=_PLATFORMS)

    harness.push(FULL_HUMIDITY, 45.0)
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "45.0")
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) == old_id, "no value yet: the record is kept"
    rival = entities.async_get_or_create(
        str(Platform.SENSOR), "template", "rival", suggested_object_id=old_id.split(".", 1)[1]
    )
    assert rival.entity_id != old_id, "the kept record reserves the entity id"

    harness.push(QUIET_INDOOR, 21.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")
    restored = entities.async_get(old_id)
    assert restored is not None
    assert (restored.unique_id, restored.id) == (QUIET_INDOOR, record.id), "same record, same entity id"


async def test_a_pending_indoor_sensor_whose_block_left_the_structure_never_appears(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """Review P.25 major 2: the indoor sensor waits for its block's first reading. A structure
    update that removes the block ends that wait; a late value on the old state registers
    nothing, and the dynamic pass does not reload the entry for a removal."""
    document = _document(loxapp3_with, without=(FLAGGED,))
    states = initial_states(document)
    del states[QUIET_INDOOR]
    harness = await loxone_harness_factory(loxone_fake_config_factory(document, states=states))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry, platforms=_PLATFORMS)
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) is None
    assert _entity_id(hass, Platform.SENSOR, QUIET_OUTDOOR) is not None

    Deployer(harness).deploy(lambda doc: doc["controls"].pop(QUIET))
    await settle(hass, entry)
    await wait_until(lambda: _entity_id(hass, Platform.SENSOR, QUIET_OUTDOOR) is None)
    assert entry.state is ConfigEntryState.LOADED

    harness.push(QUIET_INDOOR, 21.5)  # a late value on the removed block's state
    harness.push(FULL_HUMIDITY, 46.0)  # same socket: the value above has landed before it
    await wait_until(lambda: _value(hass, Platform.SENSOR, FULL_HUMIDITY) == "46.0")
    await hass.async_block_till_done()
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) is None, "a removed row is not added again"


async def test_a_pending_indoor_block_removed_and_added_again_is_watched_once(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Review P.25 recheck major: a pending indoor row that leaves the plan ends its whole watch,
    the plan listener included. When the block comes back only the watch its new row arms is
    live, so the first reading adds the sensor once and Home Assistant logs no duplicate unique id."""
    document = _document(loxapp3_with, without=(FLAGGED,))
    states = initial_states(document)
    del states[QUIET_INDOOR]
    harness = await loxone_harness_factory(loxone_fake_config_factory(document, states=states))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry, platforms=_PLATFORMS)
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) is None
    deployer = Deployer(harness)
    block = deployer.document["controls"][QUIET]

    deployer.deploy(lambda doc: doc["controls"].pop(QUIET))
    await settle(hass, entry)
    await wait_until(lambda: _entity_id(hass, Platform.SENSOR, QUIET_OUTDOOR) is None)
    deployer.deploy(lambda doc: doc["controls"].__setitem__(QUIET, block))
    await settle(hass, entry)
    await wait_until(lambda: _entity_id(hass, Platform.SENSOR, QUIET_OUTDOOR) is not None)
    assert entry.state is ConfigEntryState.LOADED
    assert _entity_id(hass, Platform.SENSOR, QUIET_INDOOR) is None, "still waiting for a reading"
    caplog.clear()

    harness.push(QUIET_INDOOR, 21.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")
    await hass.async_block_till_done()

    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == [], "added once"


async def test_a_pending_indoor_watch_of_a_replaced_platform_adds_nothing(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Review P.25 major 2: a watch belongs to the platform setup that armed it. When the sensor
    platform is unloaded and set up again on the running session before the first reading, the
    first watch must not add through the platform that is gone (while another sensor platform of
    the entry is live): the reading adds the sensor once, through the new platform."""
    document = _document(loxapp3_with, without=(FLAGGED,))
    states = initial_states(document)
    del states[QUIET_INDOOR]
    harness = await loxone_harness_factory(loxone_fake_config_factory(document, states=states))
    entry = loxone_entry_factory(harness)
    await setup_integration(hass, entry, platforms=_PLATFORMS)
    assert await hass.config_entries.async_unload_platforms(entry, [Platform.SENSOR])
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SENSOR])
    await hass.async_block_till_done()
    caplog.clear()

    harness.push(QUIET_INDOOR, 21.5)
    await wait_until(lambda: _value(hass, Platform.SENSOR, QUIET_INDOOR) == "21.5")
    await hass.async_block_till_done()

    sensor_platforms = [p for p in async_get_platforms(hass, DOMAIN) if p.domain == Platform.SENSOR]
    assert len(sensor_platforms) == 1
    owners = [p for p in sensor_platforms if any(e.unique_id == QUIET_INDOOR for e in p.entities.values())]
    assert len(owners) == 1, "added once, by the live platform"
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == []


# ------------------------------------------------- an existing install's stale records


def _pre_register(hass: HomeAssistant, entry: MockConfigEntry, platform: Platform, uid: str) -> None:
    """One registry record of an install that shipped these entities before the gate existed.

    Built straight on the registry before the entry loads, the way an old ``.storage``
    restore presents them — the same shape the stale sweep of ``foundation.md`` §1.3
    judges at setup.
    """
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        str(platform), DOMAIN, uid, config_entry=entry, suggested_object_id=f"pre_{uid[-4:]}"
    )


async def _set_up_with_records(  # noqa: PLR0913 - a fake, its entry and the pre-registered ids
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    document: dict[str, Any],
    records: tuple[tuple[Platform, str], ...],
    *,
    takeover_review: bool = False,
) -> None:
    """Load the entry on the two platforms with ``records`` already on the registry."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(document))
    entry = loxone_entry_factory(harness)
    for platform, uid in records:
        _pre_register(hass, entry, platform, uid)
    if takeover_review:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"takeover_review_{entry.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="takeover_review",
            config_entry_id=entry.entry_id,
        )
    await setup_integration(hass, entry, platforms=_PLATFORMS)


async def test_a_detail_answered_false_removes_what_an_existing_install_recorded(  # noqa: PLR0913
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The sweep's turn (owner decision on ``LC-I.F9-5``): the gate alone would leave an existing
    install's records *unavailable* forever, so a row the block answers ``false`` also removes the
    registry record of this entry at setup — through the unplanned-row sweep (``NOT_WANTED``'s
    path), labelled with its own reason. The record of a block that names no detail stays, and so
    does every entity the plan still builds."""
    await _set_up_with_records(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, details={}, without=(FLAGGED,)),
        (
            (Platform.SENSOR, QUIET_HUMIDITY),
            (Platform.BINARY_SENSOR, QUIET_PRESENCE),
            (Platform.SENSOR, QUIET_QUALITY),
            (Platform.SENSOR, QUIET_QUALITY_MAX),
            (Platform.SENSOR, FULL_HUMIDITY),
        ),
    )

    assert _entity_id(hass, Platform.SENSOR, QUIET_HUMIDITY) is None, "named false: the record is gone"
    assert _entity_id(hass, Platform.BINARY_SENSOR, QUIET_PRESENCE) is None, "the same for the presence card"
    assert _entity_id(hass, Platform.SENSOR, QUIET_QUALITY) is None, "the same for the 0 ppm card (WP-I.3)"
    assert _entity_id(hass, Platform.SENSOR, QUIET_QUALITY_MAX) is None, "and for its limit"
    assert _entity_id(hass, Platform.SENSOR, FULL_HUMIDITY) is not None, "no detail named: the record stays"


async def test_a_refused_row_is_planned_as_not_advertised(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """The removal rides the existing unplanned-row path, under its own reason: the row applies
    (the block streams the state) but the block's named detail refuses it, and only
    ``NOT_WANTED`` and this reason are what the sweep may remove for."""
    await _set_up(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, without=(FLAGGED,)),
    )

    (entry,) = hass.config_entries.async_entries(DOMAIN)
    reasons = {(str(item.schema.platform), item.unique_id): item.reason for item in entry.runtime_data.plan.unplanned}
    assert reasons[(str(Platform.SENSOR), QUIET_HUMIDITY)] is Unplanned.NOT_ADVERTISED
    assert reasons[(str(Platform.BINARY_SENSOR), QUIET_PRESENCE)] is Unplanned.NOT_ADVERTISED
    assert reasons[(str(Platform.SENSOR), QUIET_QUALITY)] is Unplanned.NOT_ADVERTISED, "gated since WP-I.3"
    assert reasons[(str(Platform.SENSOR), QUIET_QUALITY_MAX)] is Unplanned.NOT_ADVERTISED
    assert (str(Platform.SENSOR), QUIET_MODE) not in reasons, "a row without a detail is never refused"


async def test_an_open_takeover_review_removes_nothing(  # noqa: PLR0913 - a fake and its entry
    hass: HomeAssistant,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    loxapp3_with: Loxapp3With,
) -> None:
    """K-17 also covers this sweep: while the entry's ``takeover_review`` issue is open a moved
    record may be exactly what the owner is comparing — nothing goes until the review is
    resolved."""
    await _set_up_with_records(
        hass,
        loxone_harness_factory,
        loxone_fake_config_factory,
        loxone_entry_factory,
        setup_integration,
        _document(loxapp3_with, without=(FLAGGED,)),
        (
            (Platform.SENSOR, QUIET_HUMIDITY),
            (Platform.BINARY_SENSOR, QUIET_PRESENCE),
        ),
        takeover_review=True,
    )

    assert _entity_id(hass, Platform.SENSOR, QUIET_HUMIDITY) is not None, "the review comes first"
    assert _entity_id(hass, Platform.BINARY_SENSOR, QUIET_PRESENCE) is not None
