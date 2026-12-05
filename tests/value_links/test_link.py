"""The link's runtime half: what goes out, when, and how it ends (WP-B.27).

Sources are driven through their own services and the Miniserver is steered with
the library's kit (``ha-testing`` rules 2 and 3); the assertions read the wire,
``harness.sent``, because on this side of the feature a send only exists there.
The numbers are the fixture's own — "Hall Slider" is 0-40 step 0.5, so a 21.37
helper is a 21.5 send — and that rounding and clamping are what the block does
with an outside value is the assumption ``LC-B.27-1`` keeps open.

Timing tests use ``freezer`` (``tick=True``, the reasoning is in
``tests/platforms/test_alarm_control_panel.py``) and stay under the library's
90 s read watchdog. The interval tests pass ``min_interval=0`` unless the
interval is the point, because the stored default of 5 s would throttle the
second change of a test that only wants to see one send.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone import ConnectionState
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import value_links
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.value_links import (
    CONF_MIN_INTERVAL,
    CONF_OFFSET,
    CONF_SCALE,
    CONF_SOURCE_ENTITY,
    CONF_TARGET_UUID,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN, Platform
from tests.helpers import wait_for_connection, wait_until
from tests.value_links.conftest import (
    BOOLEAN_SOURCE,
    IO_ROUTE,
    LOCKED_REPORT,
    LOCKED_SLIDER,
    LOCKED_SLIDER_LOCK,
    PUSHBUTTON,
    ROCKER,
    ROCKER_VALUE,
    SLIDER,
    SLIDER_VALUE,
    SOURCE,
    SWITCH,
    SWITCH_ACTIVE,
    TEXT,
    TEXT_SOURCE,
    TEXT_STATE,
    add_boolean_helper,
    add_helper,
    add_number_helper,
    add_text_helper,
    create_link,
    fire_time,
    load_link,
    set_boolean,
    set_value,
    wait_for_lock,
    write_actions,
    writes,
)

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from freezegun.api import FrozenDateTimeFactory
    from homeassistant.config_entries import ConfigEntries
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers import entity_registry as er
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import EntryFactory, SetupIntegration

#: A uuid no control of the fixture house has: the target of a link whose structure changed.
GONE = "00000000-0000-0000-0000000000009999"

#: The module whose debug and warning lines these tests read.
MODULE_LOGGER = value_links.__name__


def logged(caplog: pytest.LogCaptureFixture, needle: str) -> list[str]:
    """The messages this module logged containing ``needle``."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == MODULE_LOGGER and needle in record.getMessage()
    ]


async def test_the_current_value_goes_out_when_the_link_is_set_up(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A link starts from what its source holds now — a Miniserver reboot must not leave a virtual input on a value
    nobody holds any more.
    """

    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)

    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])


async def test_a_change_goes_out_and_a_value_the_target_already_has_does_not(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Send-on-change: the second answer is sent, a third that rounds onto the value already sent is not (docs: "a
    value that has not changed is not sent again").
    """

    loxone_harness.echo(
        SLIDER, None, SLIDER_VALUE, None
    )  # a fast read-back: without one, each send holds the link 10 s
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])

    await set_value(hass, SOURCE, 10)
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "10"])
    await set_value(hass, SOURCE, 10.24)  # rounds onto the 10 the control already holds

    # An absence can only be shown with a window: on this socket a send that is
    # going out lands within milliseconds, so nothing within half a second means nothing.
    with pytest.raises(TimeoutError):
        await wait_until(lambda: len(write_actions(loxone_harness, SLIDER)) == 3, within=0.5)
    assert write_actions(loxone_harness, SLIDER) == ["21.5", "10"]


async def test_a_value_outside_the_targets_range_goes_out_clamped(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """What reaches the wire is the block's own answer, not the source's: 99 onto a 0-40 slider is a 40 — the
    assumption ``LC-B.27-1`` keeps open.
    """

    await add_number_helper(hass)
    await set_value(hass, SOURCE, 99)

    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["40"])


async def test_unknown_and_unavailable_never_go_out(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Goal 4: neither of the two "no value" states is sent, and there is no fallback value sent instead of it; the
    next real number goes out.
    """

    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)  # fast read-backs (see ``test_a_change...``)
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])

    for nothing in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        hass.states.async_set(SOURCE, nothing)
        await hass.async_block_till_done()
    assert write_actions(loxone_harness, SLIDER) == ["21.5"]

    hass.states.async_set(SOURCE, "12")
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "12"])


async def test_unknown_and_unavailable_never_open_a_text_send(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The state rule seen where raw text is the command: a text target turns a source state straight into the action
    segment, so a "no value" state must be stopped by the rule and not by a transform that cannot read it.
    """
    loxone_harness.echo(TEXT, "hello", TEXT_STATE, "hello")  # fast read-backs for the two real words
    await add_text_helper(hass)
    await load_link(hass, mock_config_entry, setup_integration, source=TEXT_SOURCE, target=TEXT, min_interval=0)

    await set_value(hass, TEXT_SOURCE, "hello")
    await wait_until(lambda: write_actions(loxone_harness, TEXT) == ["hello"])
    for nothing in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        hass.states.async_set(TEXT_SOURCE, nothing)
        await hass.async_block_till_done()
    assert write_actions(loxone_harness, TEXT) == ["hello"]

    await set_value(hass, TEXT_SOURCE, "again")

    await wait_until(lambda: write_actions(loxone_harness, TEXT) == ["hello", "again"])


async def test_a_link_to_a_control_the_logic_locks_refuses_the_next_send(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``foundation.md`` §5: the link's write handle follows the control's own
    ``jLocked``, so a value for a control the logic took over does not go out any
    more — refused at the gate, not silently swallowed.

    A link whose control gets locked after it was stored is exactly the
    reconfigure-later situation the picker refuses in advance: the subentry stays,
    the sends stop.
    """
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 3)
    await load_link(hass, mock_config_entry, setup_integration, target=LOCKED_SLIDER, min_interval=0)
    await wait_until(lambda: write_actions(loxone_harness, LOCKED_SLIDER) == ["3"])

    loxone_harness.push(LOCKED_SLIDER_LOCK, LOCKED_REPORT)
    await wait_for_lock(mock_config_entry, LOCKED_SLIDER_LOCK, LOCKED_REPORT)
    await set_value(hass, SOURCE, 5)
    with pytest.raises(TimeoutError):  # the lock gate refuses before the socket: nothing goes out
        await wait_until(lambda: len(write_actions(loxone_harness, LOCKED_SLIDER)) == 2, within=0.5)


async def test_a_link_waits_for_a_source_that_does_not_exist_yet(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A link set up before its helper exists sends nothing until the helper appears; the helper's own first value is
    then the first send.
    """
    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    await hass.async_block_till_done()
    assert write_actions(loxone_harness, SLIDER) == []

    await add_helper(hass, "input_number", {"min": -100, "max": 100, "step": 0.01})  # starts at -100, which clamps to 0

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["0"])


async def test_an_attribute_of_the_source_is_what_goes_out(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The weather case of the docs: the state is ignored and the named attribute is the value — read as the number it
    spells.
    """

    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)  # fast read-backs (see ``test_a_change...``)
    await add_number_helper(hass)
    await load_link(hass, mock_config_entry, setup_integration, attribute="temperature", min_interval=0)

    hass.states.async_set(
        SOURCE, "3", {"temperature": 21.37}
    )  # the weather shape: the state is ignored, the attribute is the value

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])


async def test_a_burst_goes_out_as_its_newest_value_once_the_interval_is_spent(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Within the interval a change is only wanted, never sent, and the newest wanted value is the one that survives
    the wait.
    """

    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)  # fast read-backs (see ``test_a_change...``)
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    await load_link(hass, mock_config_entry, setup_integration, min_interval=10)
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])

    await set_value(hass, SOURCE, 10)
    await set_value(hass, SOURCE, 12)
    await hass.async_block_till_done()
    assert write_actions(loxone_harness, SLIDER) == ["21.5"]  # inside the 10 s: nothing went out

    freezer.tick(11)
    fire_time(hass, 0)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "12"])


async def test_a_switch_link_sends_on_and_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """[D §Switch] The boolean transform's words are the block's own, and the helper starts off, so that is the first
    send.
    """

    loxone_harness.echo(SWITCH, "on", SWITCH_ACTIVE, 1.0)
    loxone_harness.echo(SWITCH, "off", SWITCH_ACTIVE, 0.0)  # fast read-backs of both words
    await add_boolean_helper(hass)
    await load_link(hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=SWITCH, min_interval=0)
    await wait_until(lambda: write_actions(loxone_harness, SWITCH) == ["off"])

    await set_boolean(hass, BOOLEAN_SOURCE, on=True)
    await wait_until(lambda: write_actions(loxone_harness, SWITCH) == ["off", "on"])
    await set_boolean(hass, BOOLEAN_SOURCE, on=False)

    await wait_until(lambda: write_actions(loxone_harness, SWITCH) == ["off", "on", "off"])


async def test_a_pushbutton_link_sends_one_impulse_per_rising_edge(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The impulse has no *off*, and it is an edge and not a level: a second press sends a second impulse although the
    sent text is the same.
    """

    await add_boolean_helper(hass)
    await load_link(
        hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=PUSHBUTTON, min_interval=0
    )
    await hass.async_block_till_done()
    assert write_actions(loxone_harness, PUSHBUTTON) == []  # off: nothing to send

    await set_boolean(hass, BOOLEAN_SOURCE, on=True)
    await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"])
    await set_boolean(hass, BOOLEAN_SOURCE, on=False)
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)

    await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse", "pulse"])


async def test_a_reconfigured_link_stops_the_old_target_and_serves_the_new(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The card's promise for a reconfigure: the old target gets nothing more and the new one the value — true only
    because the watcher reloads on stored *data* changes, not on added or removed ids alone.

    The delivery proofs come first on both sides of the switch: the rocker
    takes the current value at the restart, then a source change reaches it;
    only after those is the slider's silence asked for, windowed.
    """
    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)
    loxone_harness.echo(ROCKER, None, ROCKER_VALUE, None)  # fast read-backs on both targets
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    link = await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])

    step = await mock_config_entry.start_subentry_reconfigure_flow(hass, link.subentry_id)
    step = await hass.config_entries.subentries.async_configure(step["flow_id"], {CONF_SOURCE_ENTITY: SOURCE})
    step = await hass.config_entries.subentries.async_configure(step["flow_id"], {CONF_TARGET_UUID: ROCKER})
    result = await hass.config_entries.subentries.async_configure(
        step["flow_id"], {CONF_SCALE: 1.0, CONF_OFFSET: 0.0, CONF_MIN_INTERVAL: 0.0}
    )
    assert result["reason"] == "reconfigure_successful"

    # restarted on the new target: the source's 21.37 clamps to the rocker's own max,
    await wait_until(lambda: write_actions(loxone_harness, ROCKER) == ["10"])  # its -10..10 range
    await set_value(hass, SOURCE, 3)
    await wait_until(lambda: write_actions(loxone_harness, ROCKER) == ["10", "3"])

    with pytest.raises(TimeoutError):  # the old target's listener is gone, not just renamed
        await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "3"], within=0.5)


async def test_a_pushbutton_link_sends_nothing_when_the_source_is_already_on(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A level is not an edge: a link set up while the source is on must not press the button — the entry reloads on
    every restart and on every other link's change, so a level send here would be an impulse nobody asked for.

    The delivery proof closes the test: the next real *off → on* pulses, so the
    silence above was the rule working and not a link that never sends.
    """
    await add_boolean_helper(hass)
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)

    await load_link(
        hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=PUSHBUTTON, min_interval=0
    )

    with pytest.raises(TimeoutError):  # the setup send is a level: no impulse at all
        await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"], within=0.5)

    await set_boolean(hass, BOOLEAN_SOURCE, on=False)
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)

    await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"])


async def test_a_pushbutton_link_sends_nothing_on_a_reload(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The reload's setup send is the same level send as the first setup's: an on source across a reload sends no
    second impulse.
    """
    await add_boolean_helper(hass)
    await load_link(
        hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=PUSHBUTTON, min_interval=0
    )
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)
    await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"])

    await hass.config_entries.async_reload(mock_config_entry.entry_id)

    with pytest.raises(TimeoutError):
        await wait_until(lambda: len(write_actions(loxone_harness, PUSHBUTTON)) == 2, within=0.5)

    await set_boolean(hass, BOOLEAN_SOURCE, on=False)
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)

    await wait_until(lambda: len(write_actions(loxone_harness, PUSHBUTTON)) == 2)


async def test_a_pushbutton_link_sends_nothing_on_a_reconnect(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The reconnect resend repeats a level the block may have lost; an impulse has no level to lose, so replaying an
    on source would press the button on every socket drop.
    """
    await add_boolean_helper(hass)
    await load_link(
        hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=PUSHBUTTON, min_interval=0
    )
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)
    await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"])

    loxone_harness.inject(Fault.DROP_TCP)
    runtime = mock_config_entry.runtime_data
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)

    with pytest.raises(TimeoutError):
        await wait_until(lambda: len(write_actions(loxone_harness, PUSHBUTTON)) == 2, within=0.5)

    await set_boolean(hass, BOOLEAN_SOURCE, on=False)
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)

    await wait_until(lambda: len(write_actions(loxone_harness, PUSHBUTTON)) == 2)


async def test_a_pushbutton_link_ignores_an_attribute_only_update(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The source listener fires on attribute changes too, and a source tracker's RSSI update while on is not a new
    press: the pair of transformed states, not the new one alone, decides.

    Every press of a push button that toggles a light acts on the house, so this
    is the case where a false edge is loudest.
    """
    await add_boolean_helper(hass)
    await load_link(
        hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=PUSHBUTTON, min_interval=0
    )
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)
    await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"])

    hass.states.async_set(BOOLEAN_SOURCE, STATE_ON, {"rssi": -50})  # same state, new attributes
    await hass.async_block_till_done()

    with pytest.raises(TimeoutError):
        await wait_until(lambda: len(write_actions(loxone_harness, PUSHBUTTON)) == 2, within=0.5)

    await set_boolean(hass, BOOLEAN_SOURCE, on=False)
    await set_boolean(hass, BOOLEAN_SOURCE, on=True)

    await wait_until(lambda: len(write_actions(loxone_harness, PUSHBUTTON)) == 2)


@pytest.mark.parametrize("gap", [STATE_UNAVAILABLE, STATE_UNKNOWN, None], ids=["unavailable", "unknown", "absent"])
async def test_a_pushbutton_link_sends_nothing_when_the_source_comes_back_on(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    gap: str | None,
) -> None:
    """A source that comes back on after carrying nothing (its integration loaded late or reloaded) is no rising edge:
    nobody pressed anything. Only a real *off → on* afterwards pulses — the delivery proof that closes the window.
    """
    await add_boolean_helper(hass)
    await load_link(
        hass, mock_config_entry, setup_integration, source=BOOLEAN_SOURCE, target=PUSHBUTTON, min_interval=0
    )
    await hass.async_block_till_done()
    if gap is None:
        hass.states.async_remove(BOOLEAN_SOURCE)
    else:
        hass.states.async_set(BOOLEAN_SOURCE, gap)
    await hass.async_block_till_done()
    hass.states.async_set(BOOLEAN_SOURCE, STATE_ON)
    await hass.async_block_till_done()

    with pytest.raises(TimeoutError):
        await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"], within=0.5)

    hass.states.async_set(BOOLEAN_SOURCE, STATE_OFF)
    hass.states.async_set(BOOLEAN_SOURCE, STATE_ON)

    await wait_until(lambda: write_actions(loxone_harness, PUSHBUTTON) == ["pulse"])


async def test_a_text_link_sends_the_text_cut_to_the_blocks_limit(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``text.md`` §2: "Hall Text" carries ``maxLength`` 12; and the helper starts empty, which is no command at all."""
    await add_text_helper(hass)
    await load_link(hass, mock_config_entry, setup_integration, source=TEXT_SOURCE, target=TEXT, min_interval=0)
    await hass.async_block_till_done()
    assert write_actions(loxone_harness, TEXT) == []

    await set_value(hass, TEXT_SOURCE, "abcdefghijklmn")

    await wait_until(lambda: write_actions(loxone_harness, TEXT) == ["abcdefghijkl"])


async def test_a_disconnected_link_sends_nothing_and_says_nothing_about_it(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The connected guard in ``_pump``: a source change while the socket is down neither reaches the wire nor is
    attempted and lost — the first case a plain send-on-change already hides, the second visible as a ``failed`` record
    and a "did not go through" debug line the guard makes impossible.

    ``REFUSE_CONNECTIONS`` aborts the first reconnect attempt, so the absence window of a change made right after the
    drop cannot be raced by a session that came back: the earliest pass after it is a full second later. The reconnect
    then resends the wanted value exactly once.
    """
    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)  # fast read-backs (see ``test_a_change...``)
    caplog.set_level(logging.DEBUG, logger=MODULE_LOGGER)
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])  # the sentinel: the link does send

    loxone_harness.inject(Fault.REFUSE_CONNECTIONS)
    loxone_harness.inject(Fault.DROP_TCP)
    runtime = mock_config_entry.runtime_data
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)

    await set_value(hass, SOURCE, 22)

    with pytest.raises(TimeoutError):  # nothing went out while the entry was disconnected
        await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "22"], within=0.5)
    assert logged(caplog, "did not go through") == []  # and nothing was attempted and lost either

    loxone_harness.clear_faults()  # the refused first pass spent the fault or it dies here; the next pass is through
    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "22"])  # the reconnect's one resend


async def test_the_current_value_goes_out_again_after_a_reconnect(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The one case that repeats a value on purpose: the socket came back, so the block may have lost the value (docs:
    "cannot leave a virtual input holding a value Home Assistant no longer has").
    """

    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, None)  # fast read-backs (see ``test_a_change...``)
    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])

    loxone_harness.inject(Fault.DROP_TCP)
    runtime = mock_config_entry.runtime_data
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await wait_for_connection(runtime.session, ConnectionState.CONNECTED)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "21.5"])


async def test_three_accepted_sends_without_a_read_back_warn_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The echo here answers a different value than the link sent: after three accepted sends in a row the log says so
    — once, not every send after it.
    """

    await add_number_helper(hass)
    loxone_harness.echo(SLIDER, None, SLIDER_VALUE, 0.0)  # every write is answered with 0.0, never what was sent
    caplog.set_level(logging.WARNING, logger=MODULE_LOGGER)
    await set_value(hass, SOURCE, 1)
    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)
    await wait_until(lambda: len(write_actions(loxone_harness, SLIDER)) == 1)

    for value in (2, 3):
        await set_value(hass, SOURCE, value)
        await wait_until(lambda: len(write_actions(loxone_harness, SLIDER)) == value)  # noqa: B023 - the row's own count
    await wait_until(lambda: len(logged(caplog, "in a row")) == 1)

    await set_value(hass, SOURCE, 4)  # a fourth send: warned already, so the log stays quiet
    await wait_until(lambda: len(write_actions(loxone_harness, SLIDER)) == 4)
    await hass.async_block_till_done()

    assert len(logged(caplog, "in a row")) == 1
    assert SLIDER in logged(caplog, "in a row")[0]


async def test_a_refused_send_is_not_counted_as_unconfirmed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A refusal has its own story: the value stays unsent so a later send still reaches the control, and the
    unconfirmed reading is not touched.
    """

    await add_number_helper(hass)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"{IO_ROUTE}/{SLIDER}")
    caplog.set_level(logging.DEBUG, logger=MODULE_LOGGER)
    await set_value(hass, SOURCE, 21.37)
    await load_link(hass, mock_config_entry, setup_integration, min_interval=0)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])  # on the wire
    await wait_until(lambda: bool(logged(caplog, "did not go through")))  # the refusal lands with the reply
    assert not logged(caplog, "in a row")

    loxone_harness.clear_faults()
    await set_value(hass, SOURCE, 22)  # a later change still reaches the control

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5", "22"])


async def test_a_link_whose_target_left_the_structure_sends_nothing(  # noqa: PLR0913 - fixtures only
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """One dead link does not sink the entry: the subentry stays visible for a reconfigure, the link sends nothing, and
    there is no sensor to show a reading for.
    """

    await add_number_helper(hass)
    caplog.set_level(logging.DEBUG, logger=MODULE_LOGGER)
    await set_value(hass, SOURCE, 21.37)

    entry = loxone_entry_factory(loxone_harness)
    link = await load_link(hass, entry, setup_integration, target=GONE, min_interval=0)

    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert writes(loxone_harness, GONE) == []
    assert logged(caplog, "sends nothing")
    assert entity_registry.async_get_entity_id(Platform.SENSOR, DOMAIN, f"{GONE}-link_{link.subentry_id}") is None


async def test_a_link_runs_without_its_sensor_platform(  # noqa: PLR0913 - fixtures only
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    entity_registry: er.EntityRegistry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Sending never depended on the diagnostic reading: an entry loaded without the sensor platform runs its links and
    says once why there is no sensor.
    """

    await add_number_helper(hass)
    caplog.set_level(logging.DEBUG, logger=MODULE_LOGGER)
    await set_value(hass, SOURCE, 21.37)

    link = await load_link(hass, mock_config_entry, setup_integration, platforms=[Platform.SWITCH], min_interval=0)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])
    assert logged(caplog, "without its diagnostic sensor")
    assert entity_registry.async_get_entity_id(Platform.SENSOR, DOMAIN, f"{SLIDER}-link_{link.subentry_id}") is None


async def test_a_link_added_to_a_loaded_entry_starts_without_a_manual_reload(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The watcher is for correctness, not comfort: the owner adds the link on the integration page and it starts
    sending without touching anything else.
    """

    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    await setup_integration(hass, mock_config_entry)
    assert write_actions(loxone_harness, SLIDER) == []

    await create_link(hass, mock_config_entry.entry_id, min_interval=0)

    await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])


async def test_adding_one_link_reloads_the_entry_exactly_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """One link change is one reload: the watcher never schedules a second one.

    Core dispatches this entry's own ``UPDATED`` while it is being torn down
    (teardown writes its state), and the watcher used to treat that as a link
    change — the listener of a dying generation scheduled a second reload behind
    the running one, whose fresh link start then wrote the level into the house
    again while the previous session was still open. The reload of an entry that
    is unloading or stopping is not a change the watcher reacts to.
    """

    await add_number_helper(hass)
    await set_value(hass, SOURCE, 21.37)
    await setup_integration(hass, mock_config_entry)

    teardown = False
    reloads = 0
    entries = hass.config_entries
    original = type(entries).async_reload

    async def counted(self: ConfigEntries, entry_id: str) -> bool:
        nonlocal reloads
        if not teardown:
            reloads += 1
            if reloads > 1:
                msg = "the entry reloaded twice before Home Assistant stopped"
                raise AssertionError(msg)
        return await original(self, entry_id)

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(type(entries), "async_reload", counted)
    original_stop = hass.async_stop

    async def stop(*args: Any, **kwargs: Any) -> None:
        nonlocal teardown
        teardown = True
        await original_stop(*args, **kwargs)

    monkeypatch.setattr(hass, "async_stop", stop)
    try:
        await create_link(hass, mock_config_entry.entry_id, min_interval=0)
        await wait_until(lambda: write_actions(loxone_harness, SLIDER) == ["21.5"])
        assert reloads == 1  # exactly the reload that starts the new link
    finally:
        teardown = True
        monkeypatch.undo()
