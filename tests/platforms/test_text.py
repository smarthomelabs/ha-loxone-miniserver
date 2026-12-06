"""The text platform on the fake Miniserver (WP-B.19, ``docs/spec/entities/text.md``).

Real ``hass``, real ``text.set_value`` calls with ``blocking=True``, the library's
fake: the fixture house plus the frozen parity control (the ``TextInput``
"Display Text" without a length detail) and ``tests/fixtures/controls/B.19.json``:

* "Config Text": a ``TextInput`` whose ``max_length`` detail says 20 - the
  primary spelling, and the control the write, cut and lock tests use; its
  address is lockable (``jLocked``);
* "Alias Limit Text": the same limit spelled ``maxLength`` (30) - the alias is
  accepted (``text.md`` §2);
* "Zero Limit Text": a ``max_length`` of 0 - no limit, the platform maximum;
* "Stateless Text": a ``TextInput`` that publishes no ``text`` state - reads
  its control address and logs once (``text.md`` §2);
* "Huge Limit Text": a ``maxLength`` of 300 - capped at 255.

Every value is synthetic. The fake starts **without** any of the texts' read
states, so each entity begins unknown; no echo is taught: a command never moves
a state here, only the next ``text`` push does (``text.md`` §3). Escaping is the
library's (``LC-A.9-5``): every write here is asserted against the library's own
builder, never against a locally escaped copy.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Final, cast

import pytest
from aioloxone.controls.inputs import text_input_command
from custom_components.loxone_miniserver import text
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.entry import PLATFORMS
from homeassistant.components.text import ATTR_VALUE
from homeassistant.components.text import DOMAIN as TEXT_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNKNOWN, Platform
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant, State
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
CONFIG, CONFIG_TEXT, CONFIG_LOCK = P + "ea01", P + "ea02", P + "ea03"  # max_length 20; the lockable address
ALIAS, ALIAS_TEXT = P + "ea11", P + "ea12"  # maxLength 30: the accepted alias
ZERO, ZERO_TEXT = P + "ea21", P + "ea22"  # max_length 0: no limit
STATELESS = P + "ea31"  # publishes no text state: reads the control address (text.md §2)
HUGE, HUGE_TEXT = P + "ea41", P + "ea42"  # maxLength 300: capped at the platform maximum
DISPLAY, DISPLAY_TEXT = P + "b201", P + "b202"  # parity: the frozen TextInput record

#: The text inputs of the fixture house: every one of these uuids, control or
#: state, may only ever key the one text entity of ``text.md`` §1.
TEXT_INPUT_UUIDS: Final = frozenset({CONFIG, ALIAS, ZERO, STATELESS, HUGE, DISPLAY})
TEXT_STREAM_UUIDS: Final = TEXT_INPUT_UUIDS | {CONFIG_TEXT, ALIAS_TEXT, ZERO_TEXT, HUGE_TEXT, DISPLAY_TEXT}

#: The read streams of every text: the fake does not serve them, so each starts unknown.
READ_STATES: Final = frozenset({CONFIG_TEXT, ALIAS_TEXT, ZERO_TEXT, HUGE_TEXT, DISPLAY_TEXT})


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus parity and the WP-B.19 overlay, the texts' read states not served."""
    document = loxapp3_with("parity", "B.19")
    states = initial_states(document)
    for uuid in READ_STATES:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    platforms: list[Platform] | None = None,
) -> None:
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=platforms or [Platform.TEXT])


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("text", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _state(hass: HomeAssistant, uid: str) -> State:
    state = hass.states.get(_entity_id(hass, uid))
    assert state is not None, uid
    return state


def _state_shows(hass: HomeAssistant, uid: str, shown: str) -> Callable[[], bool]:
    """A ``wait_until`` predicate: the text shows *shown*, so everything pushed before it was delivered."""
    return lambda: _state(hass, uid).state == shown


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


async def _call(hass: HomeAssistant, uid: str, value: str) -> None:
    await hass.services.async_call(
        TEXT_DOMAIN, "set_value", {ATTR_ENTITY_ID: _entity_id(hass, uid), ATTR_VALUE: value}, blocking=True
    )


async def _push(hass: HomeAssistant, harness: MiniserverHarness, uid: str, uuid: str, value: str) -> State:
    """Push one value and wait until the entity has written a state that differs from the one before."""
    before = _state(hass, uid)
    harness.push(uuid, value)
    await wait_until(lambda: _state(hass, uid) != before)
    return _state(hass, uid)


# ------------------------------------------------------------------ inventory


async def test_the_text_inventory(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """``text.md`` §1: one main text per TextInput, each on its own device, none disabled."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)

    built = {
        entry.unique_id: entry for entry in er.async_entries_for_config_entry(entities, mock_config_entry.entry_id)
    }

    assert set(built) == TEXT_INPUT_UUIDS
    for uid, record in built.items():
        assert (record.original_name, record.translation_key, record.entity_category) == (None, None, None)
        assert record.disabled_by is None  # every text is enabled by default (text.md §1)
        device = devices.async_get_device_by_identifier((DOMAIN, uid), mock_config_entry.entry_id)
        assert device is not None  # one device per control, the text rides it (I-D1)
        assert record.device_id == device.id


async def test_a_text_input_builds_exactly_one_entity_and_no_sensor(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """The text entity is the TextInput's only entity - no sensor, no second text, on any platform (§1).

    Every platform is set up, and every entity on a TextInput's device or keyed on
    any of its uuids (with or without a suffix) is collected: only the text itself
    may be there.
    """
    await _set_up(hass, mock_config_entry, setup_integration, platforms=list(PLATFORMS))
    devices = dr.async_get(hass)
    text_devices = set()
    for uid in TEXT_INPUT_UUIDS:
        device = devices.async_get_device_by_identifier((DOMAIN, uid), mock_config_entry.entry_id)
        assert device is not None, uid
        text_devices.add(device.id)

    keyed = [
        (entry.domain, entry.unique_id)
        for entry in er.async_entries_for_config_entry(er.async_get(hass), mock_config_entry.entry_id)
        if entry.device_id in text_devices or entry.unique_id.startswith(tuple(TEXT_STREAM_UUIDS))
    ]
    assert sorted(keyed) == sorted([("text", uid) for uid in TEXT_INPUT_UUIDS])


# ------------------------------------------------------------- the text stream


async def test_a_text_is_unknown_until_the_text_state_arrives(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Unknown after setup; the value arrives on the ``text`` state's own uuid, not the address (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    state = _state(hass, DISPLAY)
    assert state.state == STATE_UNKNOWN
    assert "uuid" not in state.attributes  # compat entries only (D-4)
    assert state.attributes["mode"] == "text"  # a configuration value, never a password (text.md §4)
    assert state.attributes["max"] == 255  # no length detail: the platform maximum (§2)

    assert (await _push(hass, loxone_harness, DISPLAY, DISPLAY_TEXT, "Küche 21°C")).state == "Küche 21°C"


async def test_a_value_pushed_at_the_control_address_leaves_the_text_alone(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The control address is the write target, not the value stream: nothing on it moves the entity (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.push(CONFIG, "NOT THE VALUE")
    loxone_harness.push(DISPLAY_TEXT, "sentinel")  # same socket, in order: its landing proves delivery

    await wait_until(_state_shows(hass, DISPLAY, "sentinel"))
    assert _state(hass, CONFIG).state == STATE_UNKNOWN


async def test_a_control_without_a_text_state_reads_the_control_address_and_logs_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A block that publishes no ``text`` state is unexpected: fall back to the address, report it once (§2)."""
    caplog.set_level(logging.INFO)
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, STATELESS).state == STATE_UNKNOWN
    assert "state_uuid" not in _state(hass, STATELESS).attributes  # the entity reads the address itself (§8)
    assert (await _push(hass, loxone_harness, STATELESS, STATELESS, "late config text")).state == "late config text"
    assert (await _push(hass, loxone_harness, STATELESS, STATELESS, "second")).state == "second"
    # once per entity, not once per value: counted after two values have landed
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING and STATELESS in r.getMessage()]
    assert len(warnings) == 1


async def test_a_non_text_value_is_ignored_with_a_debug_line(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A number on the ``text`` stream is no information: the last text survives, never a spelled-out 0 (§2)."""
    caplog.set_level(logging.DEBUG)
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, CONFIG, CONFIG_TEXT, "reported")

    def debug_seen() -> bool:
        """Whether the ignore was logged: it happens when the value arrives, not when the fake sends it."""
        return any(CONFIG in record.getMessage() and "not text" in record.getMessage() for record in caplog.records)

    loxone_harness.push(CONFIG_TEXT, 42.0)
    await wait_until(debug_seen)

    assert _state(hass, CONFIG).state == "reported"
    assert debug_seen()


async def test_an_empty_text_is_a_value_not_the_absence_of_one(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A cleared input reports the empty text: it shows as an empty value, not as unknown (``foundation.md`` §7)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert (await _push(hass, loxone_harness, CONFIG, CONFIG_TEXT, "")).state == ""


# ---------------------------------------------------------------- the writes


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("SET(Ap;Fav;4)", id="punctuation-that-survives-raw"),
        pytest.param("a/b%c", id="characters-the-library-escapes"),
        pytest.param("Küche 21°C", id="non-ascii-text"),
    ],
)
async def test_setting_a_text_sends_what_the_library_builder_builds(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    value: str,
) -> None:
    """The entity passes the text raw; the wire carries ``text_input_command``'s output and nothing else (§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await _call(hass, CONFIG, value)
    await hass.async_block_till_done()

    assert _writes(loxone_harness) == [f"{CONFIG}/{text_input_command(value)}"]
    assert _state(hass, CONFIG).state == STATE_UNKNOWN  # the reply proves nothing: no optimistic text (§3)
    assert (await _push(hass, loxone_harness, CONFIG, CONFIG_TEXT, value)).state == value


async def test_a_write_longer_than_the_limit_is_refused_and_nothing_is_sent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Home Assistant's own text validation refuses a 21-character write to a limit-20 entity; nothing leaves (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, CONFIG, "x" * 21)

    assert raised.value.translation_domain == TEXT_DOMAIN
    assert raised.value.translation_key == "value_too_long"
    assert _writes(loxone_harness) == []


async def test_a_locked_text_input_refuses_the_write_and_sends_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``jLocked.locked = 1``: the translated refusal names the holder, nothing is sent (``foundation.md`` §5)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, CONFIG, CONFIG_TEXT, "reported")
    loxone_harness.push(CONFIG_LOCK, '{"locked":1,"reason":"x"}')
    await wait_until(lambda: _state(hass, CONFIG).attributes["locked"] is True)

    with pytest.raises(ServiceValidationError) as raised:
        await _call(hass, CONFIG, "new text")

    assert raised.value.translation_key == "control_locked_by_visualisation"
    assert _writes(loxone_harness) == []


# ---------------------------------------------------------------- the limit


@pytest.mark.parametrize(
    ("uid", "limit"),
    [
        pytest.param(CONFIG, 20, id="the-max_length-detail"),
        pytest.param(ALIAS, 30, id="the-maxLength-alias"),
        pytest.param(ZERO, 255, id="a-zero-detail-is-no-limit"),
        pytest.param(HUGE, 255, id="a-detail-above-255-is-capped"),
        pytest.param(DISPLAY, 255, id="no-detail-is-the-platform-maximum"),
    ],
)
async def test_the_limit_follows_the_details(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    uid: str,
    limit: int,
) -> None:
    """The limit is the block's detail - either spelling - capped at 255; anything else is no limit (§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)

    assert _state(hass, uid).attributes["max"] == limit


async def test_a_longer_push_is_shown_cut_to_the_entity_limit(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A 40-character push to a limit-20 entity shows its first 20 characters and logs no error (§2)."""
    caplog.set_level(logging.WARNING)
    await _set_up(hass, mock_config_entry, setup_integration)
    forty = "0123456789" * 4

    state = await _push(hass, loxone_harness, CONFIG, CONFIG_TEXT, forty)

    assert state.state == forty[:20]
    assert [record.getMessage() for record in caplog.records if CONFIG in record.getMessage()] == []


# --------------------------------------------------------------- snapshot


async def test_every_text_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every text, a few of them reported."""
    await _set_up(hass, mock_config_entry, setup_integration)
    await _push(hass, loxone_harness, CONFIG, CONFIG_TEXT, "SET(Ap;Fav;4)")
    await _push(hass, loxone_harness, DISPLAY, DISPLAY_TEXT, "Küche 21°C")
    await _push(hass, loxone_harness, STATELESS, STATELESS, "late config text")

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# ------------------------------------------------------------------- helpers


@pytest.mark.parametrize(
    ("details", "limit"),
    [
        pytest.param({"max_length": 20}, 20, id="the-primary-spelling"),
        pytest.param({"maxLength": 30}, 30, id="the-alias-spelling"),
        pytest.param({"max_length": 5, "maxLength": 9}, 5, id="the-primary-spelling-wins"),
        pytest.param({"max_length": 20.0}, 20, id="a-json-whole-number-is-a-whole-number"),
        pytest.param({"maxLength": 300}, 255, id="capped-at-the-platform-maximum"),
        pytest.param({"max_length": 0}, 255, id="zero-is-no-limit"),
        pytest.param({"max_length": -3}, 255, id="a-negative-is-no-limit"),
        pytest.param({"max_length": 20.5}, 255, id="a-fraction-is-no-limit"),
        pytest.param({"max_length": "20"}, 255, id="a-string-is-no-limit"),
        pytest.param({"max_length": True}, 255, id="a-boolean-is-no-limit"),
        pytest.param({}, 255, id="a-missing-detail-is-the-platform-maximum"),
    ],
)
def test_the_length_detail_is_a_positive_whole_number_or_nothing(details: Mapping[str, object], limit: int) -> None:
    """Only a positive whole number is a limit; everything else falls back to 255 (``text.md`` §2)."""
    assert text.max_length_detail(details) == limit


def test_the_row_writes_and_names_its_mode() -> None:
    """The one text row sends commands and shows plain text, not a password box (``text.md`` §4)."""
    modes = {
        row.description.key: (row.description.writes, cast("text.LoxoneTextDescription", row.description).mode)
        for row in text.SCHEMAS
    }
    assert modes == {"text_input": (True, "text")}


async def test_a_compat_text_carries_the_static_attributes(
    hass: HomeAssistant,
    legacy_compat_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The text input's ``uuid``, ``state_uuid`` and ``TextInput`` label on a compat entry.

    Audit P.2 7c: the static attributes are only on the states of a taken-over
    entry with *Legacy compatibility* on (owner decision D-4), so this one
    assertion runs there while the behaviour test above runs on a plain entry.
    """
    await _set_up(hass, legacy_compat_entry, setup_integration)
    state = _state(hass, DISPLAY)
    assert state.attributes["uuid"] == DISPLAY
    assert state.attributes["state_uuid"] == DISPLAY_TEXT
    assert state.attributes["device_type"] == "TextInput"
