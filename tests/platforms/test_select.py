"""The select platform on the fake Miniserver (WP-B.17, ``docs/spec/entities/select.md``).

Real ``hass``, real ``select`` service calls with ``blocking=True``, the library's
fake: the fixture house plus ``tests/fixtures/controls/B.17.json``:

* "Kitchen Radio B17": a ``Radio`` with ``allOff`` "Alle aus" and the outputs
  1 News, 2 Music, 5 Stand, 8 Stand (gaps included, one name used twice) and a
  lockable address; "Bedroom Radio": ``allOff`` empty; "Cellar Radio": no
  details; "Studio Radio": outputs whose names collide with the suffix rule
  itself (``Stand (2)``, ``Stand``, ``Stand``);
* "Garden Blind A" / "Garden Blind B": a Jalousie with ``autoActive`` / with the
  field-delivery ``autoState`` (``LC-A.10-1``); "Terrace Blind": one advertising
  both names; "Attic Blind": no automation marker;
* "Patio Scene Light": a ``LightsceneRGB`` whose scene list is Evening, Party,
  Evening; "Garage Scene Light": no scene list.

Every value is synthetic. The fake starts **without** any of the read states, so
each dropdown begins unknown, and no echo is taught: a command never moves a
state here, the option shown is what the Miniserver reports (``select.md`` §2/§3).
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.controls.shading import AUTO_ACTIVE_STATE, AUTO_STATE_FALLBACK
from aioloxone.structure import parse_structure
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import select
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.const import ATTR_OPTION, STATE_UNKNOWN, EntityCategory, Platform
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
KITCHEN, KITCHEN_OUTPUT, KITCHEN_LOCK = P + "e701", P + "e702", P + "e703"
BEDROOM, BEDROOM_OUTPUT = P + "e711", P + "e712"
CELLAR: Final = P + "e721"
STUDIO, STUDIO_OUTPUT = P + "e781", P + "e782"
GARDEN_A, GARDEN_A_MARKER = P + "e731", P + "e735"
GARDEN_B, GARDEN_B_MARKER = P + "e741", P + "e745"
TERRACE, TERRACE_ACTIVE, TERRACE_FALLBACK = P + "e791", P + "e795", P + "e796"
ATTIC: Final = P + "e751"
PATIO, PATIO_SCENE_STATE = P + "e761", P + "e762"
GARAGE: Final = P + "e771"
SUN_A: Final = GARDEN_A + "/sun-auto"
SUN_B: Final = GARDEN_B + "/sun-auto"
SUN_C: Final = TERRACE + "/sun-auto"
SCENE: Final = PATIO + "/scene"

#: The read streams of every dropdown: the fake does not serve them, so each one starts unknown.
READ_STATES: Final = frozenset(
    {
        KITCHEN_OUTPUT,
        BEDROOM_OUTPUT,
        P + "e722",
        STUDIO_OUTPUT,
        GARDEN_A_MARKER,
        GARDEN_B_MARKER,
        TERRACE_ACTIVE,
        TERRACE_FALLBACK,
        PATIO_SCENE_STATE,
        P + "e772",
    }
)


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.17 overlay, the dropdowns' read states not served."""
    document = loxapp3_with("B.17")
    states = initial_states(document)
    for uuid in READ_STATES:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.SELECT])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("select", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _options(hass: HomeAssistant, uid: str) -> list[str]:
    return list(_state(hass, uid).attributes["options"])


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _call(hass: HomeAssistant, uid: str, option: str) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": _entity_id(hass, uid), ATTR_OPTION: option}, blocking=True
    )


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: float | str) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid) != before)
    return _state(hass, uid)


# ------------------------------------------------------------------ inventory


async def test_the_select_inventory(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``select.md`` §1: the frozen ids and names; the blocks with no list, marker or scene list are absent."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)

    built = {
        entry.unique_id: entry for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)
    }

    assert set(built) == {KITCHEN, BEDROOM, STUDIO, SUN_A, SUN_B, SUN_C, SCENE}
    # CELLAR: nothing to select; ATTIC: no automation marker; GARAGE: no scene list.
    assert {CELLAR, ATTIC, f"{GARAGE}/scene"}.isdisjoint(built)
    for uid in (KITCHEN, BEDROOM, STUDIO):
        assert built[uid].original_name is None  # the dropdown is the control's main entity
        assert built[uid].translation_key is None
        assert built[uid].entity_category is None
    expected = {
        SUN_A: ("sun_automation", "Sun automation", GARDEN_A),
        SUN_B: ("sun_automation", "Sun automation", GARDEN_B),
        SUN_C: ("sun_automation", "Sun automation", TERRACE),
        SCENE: ("scene", "Scene", PATIO),
    }
    for uid, (key, name, owner) in expected.items():
        entry = built[uid]
        assert (entry.translation_key, entry.original_name, entry.entity_category) == (
            key,
            name,
            EntityCategory.CONFIG,
        )
        assert entry.disabled_by is None
        device = devices.async_get_device_by_identifier((DOMAIN, owner), mock_config_entry.entry_id)
        assert device is not None
        assert entry.device_id == device.id  # rides its control's own device, no device of its own (I-D1)


# -------------------------------------------------------------------- the radio


@pytest.mark.parametrize(
    ("uid", "options"),
    [
        pytest.param(KITCHEN, ["Alle aus", "News", "Music", "Stand", "Stand (2)"], id="all-off-and-duplicate"),
        pytest.param(BEDROOM, ["Jazz", "Classical"], id="empty-all-off"),
        # the suffix rule's own text is a real output name here; the second "Stand" must not reuse it
        pytest.param(STUDIO, ["Stand (2)", "Stand", "Stand (3)"], id="suffix-collides-with-a-name"),
    ],
)
async def test_a_radio_offers_the_block_own_names(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uid: str,
    options: list[str],
) -> None:
    """``select.md`` §2: "all off" first only when named, outputs by id ascending, a used name suffixed."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _options(hass, uid) == options


@pytest.mark.parametrize(
    ("uid", "option", "wire"),
    [
        pytest.param(KITCHEN, "Music", f"{KITCHEN}/2", id="named-output"),
        pytest.param(KITCHEN, "Stand (2)", f"{KITCHEN}/8", id="the-second-of-two-same-names"),
        pytest.param(KITCHEN, "Alle aus", f"{KITCHEN}/reset", id="all-off-is-reset"),
        pytest.param(STUDIO, "Stand (3)", f"{STUDIO}/5", id="suffix-increments-past-a-used-name"),
    ],
)
async def test_a_radio_sends_the_documented_command(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    uid: str,
    option: str,
    wire: str,
) -> None:
    """A named output sends its bare id, "all off" sends ``reset`` - never ``0`` (``select.md`` §2) [D p. 112-113]."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, uid, option)

    assert _writes(loxone_harness) == [wire]


async def test_a_radio_refuses_an_option_it_does_not_offer(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A label the block does not list is refused, nothing sent; the row's own builder repeats the refusal."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError):
        await _call(hass, KITCHEN, "Radio Sunshine")

    assert _writes(loxone_harness) == []


async def test_a_radio_shows_only_what_the_miniserver_reports(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Unknown until reported; ``activeOutput`` decides; a command moves nothing (``select.md`` §2, §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, KITCHEN).state == STATE_UNKNOWN

    assert (await _push(hass, loxone_harness, KITCHEN, KITCHEN_OUTPUT, 2.0)).state == "Music"
    await _call(hass, KITCHEN, "News")
    await hass.async_block_till_done()
    assert _writes(loxone_harness) == [f"{KITCHEN}/1"]
    assert _state(hass, KITCHEN).state == "Music"  # the reply proves nothing; the block did not report

    assert (await _push(hass, loxone_harness, KITCHEN, KITCHEN_OUTPUT, 0.0)).state == "Alle aus"
    assert (await _push(hass, loxone_harness, KITCHEN, KITCHEN_OUTPUT, 5.0)).state == "Stand"


async def test_a_radio_without_the_all_off_choice_reads_unknown(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``0`` on a block that cannot select nothing is unknown - never "the first option" (``select.md`` §2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    # both legs wait for a written change: a value that never arrived would read
    # unknown too, and that would prove nothing about the invented label
    assert (await _push(hass, loxone_harness, BEDROOM, BEDROOM_OUTPUT, 7.0)).state == "Classical"
    assert _state(hass, BEDROOM).attributes["options"] == ["Jazz", "Classical"]
    assert (await _push(hass, loxone_harness, BEDROOM, BEDROOM_OUTPUT, 0.0)).state == STATE_UNKNOWN


async def test_a_radio_with_nothing_to_select_gets_no_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An empty option list is skipped with one debug line, never an empty dropdown (``select.md`` §2)."""
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)

    assert er.async_get(hass).async_get_entity_id("select", DOMAIN, CELLAR) is None
    assert [record.getMessage() for record in caplog.records if CELLAR in record.getMessage()].__len__() == 1


# ----------------------------------------------------------- sun automation


@pytest.mark.parametrize(
    ("option", "wire"),
    [
        pytest.param("off", f"{GARDEN_A}/NoAuto", id="off"),
        pytest.param("auto", f"{GARDEN_A}/auto", id="auto"),
        pytest.param("shade", f"{GARDEN_A}/shade", id="shade"),
    ],
)
async def test_the_sun_automation_sends_the_library_word(  # noqa: PLR0913 - the fixtures plus the parameter row
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    option: str,
    wire: str,
) -> None:
    """``NoAuto`` / ``auto`` / ``shade`` through ``jalousie_auto_command``, the option keys the translated ones (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _options(hass, SUN_A) == ["off", "auto", "shade"]

    await _call(hass, SUN_A, option)

    assert _writes(loxone_harness) == [wire]


async def test_the_sun_automation_shows_only_what_the_blind_reports(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Unknown until reported, off/auto from ``autoActive``, and the one-shot shade is never shown (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, SUN_A).state == STATE_UNKNOWN

    assert (await _push(hass, loxone_harness, SUN_A, GARDEN_A_MARKER, 1.0)).state == "auto"
    await _call(hass, SUN_A, "shade")
    await hass.async_block_till_done()
    assert _writes(loxone_harness) == [f"{GARDEN_A}/shade"]
    assert _state(hass, SUN_A).state == "auto"  # no optimistic option: a shade move is not a state

    assert (await _push(hass, loxone_harness, SUN_A, GARDEN_A_MARKER, 0.0)).state == "off"


async def test_the_sun_automation_reads_the_field_delivery_marker(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A blind that advertises ``autoState`` instead reads that one (``Jalousie.auto_state_uuid``, ``LC-A.10-1``)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, SUN_B).state == STATE_UNKNOWN

    assert (await _push(hass, loxone_harness, SUN_B, GARDEN_B_MARKER, 1.0)).state == "auto"
    assert (await _push(hass, loxone_harness, SUN_B, GARDEN_B_MARKER, 0.0)).state == "off"


async def test_the_blind_with_both_marker_names_follows_the_documented_one(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Advertising both names, the entity follows the one ``Jalousie.auto_state_uuid`` resolves: ``autoActive`` (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, SUN_C).state == STATE_UNKNOWN

    assert (await _push(hass, loxone_harness, SUN_C, TERRACE_ACTIVE, 1.0)).state == "auto"
    # the unchosen name carries no state for this entity: a value on it changes nothing
    loxone_harness.push(TERRACE_FALLBACK, 0.0)
    await hass.async_block_till_done()
    assert _state(hass, SUN_C).state == "auto"
    assert (await _push(hass, loxone_harness, SUN_C, TERRACE_ACTIVE, 0.0)).state == "off"


# ------------------------------------------------------------- the scene list


async def test_the_scene_list_is_read_only(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Options shown, a choice refused with a translated error, nothing sent - until ``LC-R.5a-6`` / ``F#22`` (§4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _options(hass, SCENE) == ["Evening", "Party", "Evening (2)"]

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, SCENE, "Party")

    assert raised.value.translation_domain == DOMAIN
    assert raised.value.translation_key == "scene_selection_read_only"
    assert raised.value.translation_placeholders == {"control": "Patio Scene Light"}
    assert _writes(loxone_harness) == []


async def test_the_scene_select_shows_the_reported_scene(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``activeScene`` names an entry of the list; a number the list does not carry is unknown (``select.md`` §4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    assert _state(hass, SCENE).state == STATE_UNKNOWN

    assert (await _push(hass, loxone_harness, SCENE, PATIO_SCENE_STATE, 2.0)).state == "Party"
    assert (await _push(hass, loxone_harness, SCENE, PATIO_SCENE_STATE, 1.0)).state == "Evening"
    # scene 3 is the list's *second* "Evening": the entry is shown at its position,
    # never re-found by name, which would always land on the first one (``select.md`` §4)
    assert (await _push(hass, loxone_harness, SCENE, PATIO_SCENE_STATE, 3.0)).state == "Evening (2)"
    assert (await _push(hass, loxone_harness, SCENE, PATIO_SCENE_STATE, 9.0)).state == STATE_UNKNOWN


# ------------------------------------------------------------ refusals, errors


async def test_a_locked_radio_refuses_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1`` → the translated ``ServiceValidationError``, nothing sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(KITCHEN_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, KITCHEN).attributes["locked"] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, KITCHEN, "Music")

    assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


async def test_a_rejected_command_raises_command_failed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A write the Miniserver refuses reaches the caller as the translated ``HomeAssistantError``."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{KITCHEN}")

    with pytest.raises(HomeAssistantError) as raised:
        await _call(hass, KITCHEN, "Music")

    assert type(raised.value) is HomeAssistantError
    assert raised.value.translation_key == "command_failed"


# ------------------------------------------------------------------ snapshot


async def test_every_select_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every dropdown, a few of them reported."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, KITCHEN, KITCHEN_OUTPUT, 8.0)
    await _push(hass, loxone_harness, SUN_A, GARDEN_A_MARKER, 1.0)
    await _push(hass, loxone_harness, SCENE, PATIO_SCENE_STATE, 2.0)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- helpers


def test_a_repeated_option_label_keeps_the_first_text() -> None:
    """Home Assistant needs unique labels, Loxone does not: ``Stand``, then ``Stand (2)`` (``select.md`` §2).

    A block that already *has* an output named ``Stand (2)`` must not get two of
    those labels: one of the outputs would then be unselectable, so the counter
    keeps climbing until the label is unused.
    """
    assert select.dedupe_labels(()) == ()
    assert select.dedupe_labels(("Stand", "News", "Stand")) == ("Stand", "News", "Stand (2)")
    assert select.dedupe_labels(("Stand", "Stand", "Stand")) == ("Stand", "Stand (2)", "Stand (3)")
    assert select.dedupe_labels(("Stand (2)", "Stand", "Stand")) == ("Stand (2)", "Stand", "Stand (3)")
    # a suffix never takes the text a later entry owns: that entry keeps it
    assert select.dedupe_labels(("A", "A", "A (2)")) == ("A", "A (3)", "A (2)")


def test_the_command_of_a_label_the_block_lacks_is_refused(loxapp3_with: Loxapp3With) -> None:
    """The row's own builder refuses an option it does not offer, before anything is sent (``select.md`` §2)."""
    structure = parse_structure(json.dumps(loxapp3_with("B.17")).encode())

    with pytest.raises(ServiceValidationError) as refused:
        select.radio_select_command(structure.all_controls[KITCHEN], "Radio Sunshine")

    assert refused.value.translation_domain == DOMAIN
    assert refused.value.translation_key == "option_not_available"
    assert refused.value.translation_placeholders == {"option": "Radio Sunshine"}


def test_the_marker_name_is_resolved_through_the_library(loxapp3_with: Loxapp3With) -> None:
    """The platform names the state ``Jalousie.auto_state_uuid`` resolved, and no other (``LC-A.10-1``).

    Choosing by state *name* here would re-derive the library's precedence;
    matching the resolved uuid keeps one owner. A control advertising no marker
    names no state either — the name it did not advertise is not a fallback.
    """
    structure = parse_structure(json.dumps(loxapp3_with("B.17")).encode())

    assert select.sun_automation_marker(structure.all_controls[GARDEN_A]) == AUTO_ACTIVE_STATE
    assert select.sun_automation_marker(structure.all_controls[GARDEN_B]) == AUTO_STATE_FALLBACK
    assert select.sun_automation_marker(structure.all_controls[TERRACE]) == AUTO_ACTIVE_STATE
    assert select.sun_automation_marker(structure.all_controls[ATTIC]) is None
    assert select.sun_automation_current(structure.all_controls[ATTIC], {}) is None


def test_the_description_defaults_are_never_a_silent_dropdown() -> None:
    """A row without a list offers nothing, one without a read is unknown, one without a command is read-only."""
    description = select.LoxoneSelectDescription(key="bare")

    assert description.writes is False  # the base default: a row goes silent unless it says it writes
    assert description.options_fn(None) == ()  # type: ignore[arg-type]
    assert description.current_fn(None, {}) is None  # type: ignore[arg-type]
    assert description.select_cmd is None  # the entity refuses the choice instead of sending nothing
    # the rows that send commands say so; the read-only scene select does not
    assert {row.description.key: row.description.writes for row in select.SCHEMAS} == {
        "radio": True,
        "sun_automation": True,
        "scene": False,
    }
