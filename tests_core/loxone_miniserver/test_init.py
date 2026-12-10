"""Entry setup, error mapping, unload and migration, ported to the core layout (WP-P.22c).

Same outcomes as ``tests/test_entry.py``: every ``ConfigEntry*`` mapping of a
failed setup, the platform unload when a pass fails after the forward, the
isolation of two entries, the session close on unload and on Home Assistant's
stop, and the entry-version guards. The Miniserver is the library's in-memory
``FakeClient`` behind the integration's ``_build_session`` (see ``.conftest``),
never a socket. The fake issues no token and runs no login commands, so the
source suite's token-persistence, kill-token and 401-ledger tests stay in the
custom suite (WP-P.22c report lists each and why); nothing ported here reads
integration internals. Two source assertions have no counterpart in this
file: the reauth flow a failed auth setup starts (asserted by
``test_setup_auth_failure_starts_reauth`` in ``test_reauth.py``, listed on
PR 3, because PR 1's export cuts ``async_step_reauth`` out of
``config_flow.py``) and the wire fake's closed socket on Home Assistant's
stop (the in-memory ``run()`` waits for the unload).
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import homeassistant.components.loxone_miniserver as integration
import pytest
from aioloxone import ConnectionState, LoxoneConnectionError
from aioloxone.testing import SWITCH_ACTION_UUID, FakeClient, Fault, default_states, default_structure
from homeassistant.components.loxone_miniserver.const import CONF_PASSWORD, DOMAIN, MANUFACTURER
from homeassistant.components.loxone_miniserver.exceptions import UnknownEntryVersionError
from homeassistant.components.loxone_miniserver.runtime import signal_connection
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_RESTORED, EVENT_STATE_CHANGED, STATE_UNAVAILABLE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MINISERVER_SERIAL, SessionSeam, reauth_flows, setup_entry, synthetic_entry, wait_until

#: Loggers whose warnings would mean "the integration logged before raising" (R7 test-before-setup).
#: The custom-build spelling rides along: the local alias run executes those modules.
_OUR_LOGGERS = (
    "homeassistant.components.loxone_miniserver",
    "custom_components.loxone_miniserver",
    "aioloxone",
)

#: The second synthetic serial of the isolation test (rule 2: invented).
SECOND_SERIAL = "504F94000002"

#: The uuid family prefix of the library fake's default house; the second
#: house carries another one, so the two entries share no control uuid.
_UUID_FAMILY = "0f1e5a17"


def _ours(caplog: pytest.LogCaptureFixture, level: int) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name.startswith(_OUR_LOGGERS) and r.levelno >= level]


def _shifted(document: dict[str, Any]) -> dict[str, Any]:
    """Return *document* with every family uuid moved to another prefix."""
    shifted: dict[str, Any] = json.loads(json.dumps(document).replace(_UUID_FAMILY, "0f1e5b17"))
    return shifted


class _RefusesStreamArming(FakeClient):
    """A device that refuses the stream-arming step of a pass.

    The source injects ``LL_CODE_503`` on ``jdev/sps/enablebinstatusupdate``;
    the in-memory fake answers the arming itself and routes no fault there, so
    this subclass raises the connection error the refused arming produces.
    """

    async def start_updates(self) -> None:
        """Fail the pass after the platforms were forwarded, like a refused arming command."""
        message = "the fake refused to arm the push stream"
        raise LoxoneConnectionError(message, reason="network")


# ---------------------------------------------------------------------- setup errors


async def test_unreachable_miniserver_retries_quietly(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No answer -> ``SETUP_RETRY`` with ``cannot_connect``; nothing logged at warning or above first.

    Non-vacuity: a ``_LOGGER.warning`` before the raise fails this test (R7).
    """
    refused = FakeClient(serial=MINISERVER_SERIAL)
    refused.inject(Fault.REFUSE_CONNECTIONS)  # every connection attempt is refused
    fake_session.add(refused)
    entry = synthetic_entry()
    caplog.set_level(logging.DEBUG)

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_connect"
    assert _ours(caplog, logging.WARNING) == []
    assert reauth_flows(hass, entry) == []
    await hass.config_entries.async_unload(entry.entry_id)


async def test_wrong_password_fails_setup(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """A refused password -> ``SETUP_ERROR`` (``invalid_auth``).

    The source also asserted the reauth flow the failure starts; PR 1's
    ``config_flow.py`` is exported without ``async_step_reauth``, so no flow
    can exist against this export and the assertion lives in
    ``test_reauth.py::test_setup_auth_failure_starts_reauth`` (the
    ``http-401`` case), which ``docs/core/export-map.yaml`` lists on PR 3.
    """
    refusing = FakeClient(serial=MINISERVER_SERIAL)
    # The wire source stored a wrong password; the in-memory fake answers the
    # login attempt with the same 401 the device sends for one.
    refusing.inject(Fault.HTTP_STATUS, code=401)
    fake_session.add(refusing)
    overrides: dict[str, Any] = {CONF_PASSWORD: "not-the-password"}
    entry = synthetic_entry(**overrides)

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "invalid_auth"
    # (the reauth-flow assertion of the source lives in test_reauth.py)
    assert refusing.state is not ConnectionState.CONNECTED  # the failed pass left nothing open


@pytest.mark.parametrize(
    ("fault", "key"),
    [
        pytest.param(Fault.CLOSE_4003, "user_blocked", id="close-4003"),
        pytest.param(Fault.CLOSE_4006, "user_disabled", id="close-4006"),
    ],
)
async def test_fatal_auth_answers_at_setup(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    fault: Fault,
    key: str,
) -> None:
    """A blocked or disabled user during setup -> ``SETUP_ERROR`` with its own key.

    The reauth flow the source asserted here lives in
    ``test_reauth.py::test_setup_auth_failure_starts_reauth`` (the
    ``close-4003`` and ``close-4006`` cases), which PR 3 ships.
    """
    fatal = FakeClient(serial=MINISERVER_SERIAL)
    fatal.inject(fault)
    fake_session.add(fatal)
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == key
    # (the reauth-flow assertion of the source lives in test_reauth.py)


async def test_start_updates_failure_unloads_the_platforms_and_retries(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A pass that fails after the platforms were forwarded retries cleanly: the platforms unload first.

    Non-vacuity: skipping the platform unload on that failure makes Home
    Assistant refuse the second forward ("has already been setup"), so the
    reload below fails and an error is logged (review B.3 finding 2).
    """
    fake_session.add(_RefusesStreamArming(serial=MINISERVER_SERIAL), FakeClient(serial=MINISERVER_SERIAL))
    entry = synthetic_entry()

    await setup_entry(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_connect"
    orphaned = hass.states.get(_switch_entity(hass, entry))
    # The platforms really unloaded: what is left is Home Assistant's restored
    # orphan state, not a live entity (the source read the probe platform's
    # setup counter, which has no public counterpart here).
    assert orphaned is not None
    assert orphaned.state == STATE_UNAVAILABLE
    assert orphaned.attributes.get(ATTR_RESTORED)

    caplog.clear()
    # The retry forwards the same platform again; that only works because it
    # was unloaded, and it now reaches a device that arms its stream.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    # mypy keeps the SETUP_RETRY narrowing across the reload; the state did change.
    assert entry.state is ConfigEntryState.LOADED  # type: ignore[comparison-overlap]
    assert hass.states.get(_switch_entity(hass, entry)).state == "off"
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == []
    assert await hass.config_entries.async_unload(entry.entry_id)


def _switch_entity(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    """Return the entity id of the fake's switch for *entry*."""
    return next(
        entity.entity_id
        for entity in er.async_get(hass).entities.values()
        if entity.config_entry_id == entry.entry_id and entity.unique_id == SWITCH_ACTION_UUID
    )


# --------------------------------------------------------------- unload and removal


async def test_unload_closes_the_session_and_keeps_the_token(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Unload -> ``NOT_LOADED``, session closed, no ``killtoken``, no task left; nothing logged as a loss.

    The in-memory fake issues no token, so the source's stored-token
    comparison reads ``entry.data`` as a whole: an unload keeps every key.
    """
    await setup_entry(hass, synthetic_entry())
    entry = fake_session.entries[-1]
    session = entry.runtime_data.session
    data_before = dict(entry.data)
    caplog.set_level(logging.INFO)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    assert session.state is ConnectionState.CLOSED
    orphaned = hass.states.get(_switch_entity(hass, entry))
    # The unload really released the platform (WP-P.22c addition to the
    # source's oracle for the config-entry-unloading rule: the entity may
    # survive only as Home Assistant's restored orphan, never as a live one).
    assert orphaned is not None
    assert orphaned.attributes.get(ATTR_RESTORED)
    assert not any("killtoken" in sent.command for sent in session.sent)
    assert dict(entry.data) == data_before
    leftover = [
        task.get_name()
        for task in asyncio.all_tasks()
        if task.get_name().startswith(("aioloxone-", f"{DOMAIN} session")) and not task.done()
    ]
    assert leftover == []
    assert _ours(caplog, logging.INFO) == []


# ------------------------------------------------------------------ two Miniservers


async def test_two_entries_are_isolated(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Two Miniservers with disjoint structures: unloading one leaves the other connected."""
    first = FakeClient(serial=MINISERVER_SERIAL)
    second = FakeClient(
        serial=SECOND_SERIAL,
        structure=_shifted(default_structure()),
        states=_shifted(dict(default_states())),
    )
    fake_session.add(first, second)
    entry_one = synthetic_entry()
    entry_two = synthetic_entry(serial=SECOND_SERIAL)
    await setup_entry(hass, entry_one)
    await setup_entry(hass, entry_two)
    assert entry_one.runtime_data.hub_device_id != entry_two.runtime_data.hub_device_id
    assert entry_one.runtime_data.session is first
    assert entry_two.runtime_data.session is second
    assert set(entry_one.runtime_data.structure.controls).isdisjoint(entry_two.runtime_data.structure.controls)

    assert await hass.config_entries.async_unload(entry_one.entry_id)
    await hass.async_block_till_done()

    assert entry_one.state is ConfigEntryState.NOT_LOADED
    assert entry_two.state is ConfigEntryState.LOADED
    assert entry_two.runtime_data.connected is True
    assert entry_two.runtime_data.session.state is ConnectionState.CONNECTED


# ------------------------------------------------------------------- hub device


async def test_the_hub_device_is_registered_in_full(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """The hub lands in the device registry with the full, verbatim DeviceInfo.

    Quality scale `devices`: identifier ``(loxone_miniserver, <serial>)`` with
    the probe serial verbatim, the serial as network MAC connection [O R4 §2.2,
    owner decision D-2], model from the structure's generation code, name from
    ``msInfo.msName``, firmware from the probe, configuration url from the entry.

    Non-vacuity (P5): dropping the identifiers line fails the by-identifier
    lookup; (P5c): dropping ``sw_version`` fails its assertion.
    """
    await setup_entry(hass, synthetic_entry())
    entry = fake_session.entries[-1]

    registry = dr.async_get(hass)
    by_id = registry.async_get(entry.runtime_data.hub_device_id)
    hub = registry.async_get_device_by_identifier((DOMAIN, MINISERVER_SERIAL), entry.entry_id)

    assert by_id is not None
    assert hub is by_id
    assert hub.identifiers == {(DOMAIN, MINISERVER_SERIAL)}
    assert hub.connections == {(CONNECTION_NETWORK_MAC, "50:4f:94:00:00:01")}
    assert hub.manufacturer == MANUFACTURER
    assert hub.model == "Miniserver (Gen 1)"
    assert hub.name == "Synthetic Miniserver"
    assert hub.serial_number == MINISERVER_SERIAL
    assert hub.sw_version == "17.0.0.0"
    assert hub.configuration_url == "http://127.0.0.1"
    assert hub.via_device_id is None


async def test_two_hubs_keep_distinct_devices(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Two Miniservers register two devices with disjoint identifiers, never one shared.

    Non-vacuity (P5b): fixing the identifier to one shared literal fails the
    disjointness and the by-identifier lookups below.
    """
    first = FakeClient(serial=MINISERVER_SERIAL)
    second = FakeClient(
        serial=SECOND_SERIAL,
        structure=_shifted(default_structure()),
        states=_shifted(dict(default_states())),
    )
    fake_session.add(first, second)
    entry_one = synthetic_entry()
    entry_two = synthetic_entry(serial=SECOND_SERIAL)
    await setup_entry(hass, entry_one)
    await setup_entry(hass, entry_two)

    registry = dr.async_get(hass)
    hub_one = registry.async_get_device_by_identifier((DOMAIN, MINISERVER_SERIAL), entry_one.entry_id)
    hub_two = registry.async_get_device_by_identifier((DOMAIN, SECOND_SERIAL), entry_two.entry_id)

    assert hub_one is not None
    assert hub_two is not None
    assert hub_one.id == entry_one.runtime_data.hub_device_id
    assert hub_two.id == entry_two.runtime_data.hub_device_id
    assert hub_two.identifiers == {(DOMAIN, SECOND_SERIAL)}
    assert hub_one.identifiers.isdisjoint(hub_two.identifiers)


# ------------------------------------------------------------- availability logging


async def test_connection_loss_and_recovery_log_once_each_at_info(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The loss and the recovery of a pass are each logged once, at info; entities ride the flip.

    Quality scale `log-when-unavailable` (ported from ``test_runtime.py``'s
    availability test). What this proves, exactly: across two separate down
    periods, each flip logs one loss line and one recovery line at info and
    nothing else. The in-memory fake ends the pass and comes back in one tick
    (§4.2, no back-off), so ``unavailable`` is read off the event bus inside
    the tick; it cannot hold the link down across a second failed attempt, so
    "no repeat while down" is not covered here (export-map comment, P.22f
    review major 2). Caplog is pinned to INFO so a line demoted below info is
    not captured.

    Non-vacuity (P4): ``_LOGGER.info`` -> ``_LOGGER.debug`` on both lines in
    ``entry.py`` leaves no INFO records and fails the level and text
    assertions below.
    """
    await setup_entry(hass, synthetic_entry())
    entry = fake_session.entries[-1]
    session = entry.runtime_data.session
    flips: list[bool] = []
    written: list[str] = []
    entity_id = _switch_entity(hass, entry)

    @callback
    def record(event: Event[Any]) -> None:
        if event.data["entity_id"] == entity_id:
            written.append("-" if event.data["new_state"] is None else event.data["new_state"].state)

    unsubscribe = async_dispatcher_connect(hass, signal_connection(entry.entry_id), flips.append)
    hass.bus.async_listen(EVENT_STATE_CHANGED, record)
    caplog.set_level(logging.INFO)
    caplog.clear()

    session.inject(Fault.DROP_TCP)
    await wait_until(lambda: session.stats.reconnects == 1)
    await hass.async_block_till_done()

    assert entry.runtime_data.connected is True  # the fake is back within the tick
    assert session.state is ConnectionState.CONNECTED

    session.inject(Fault.DROP_TCP)
    await wait_until(lambda: session.stats.reconnects == 2)
    await hass.async_block_till_done()

    unsubscribe()
    assert flips == [False, True, False, True]
    assert written == [STATE_UNAVAILABLE, "off"] * 2
    ours = _ours(caplog, logging.INFO)
    assert [r.levelno for r in ours] == [logging.INFO] * 4
    assert [r.getMessage().split(";")[0] for r in ours] == [
        f"Lost the connection to the Miniserver (entry {entry.entry_id})",
        f"The connection to the Miniserver (entry {entry.entry_id}) is back",
    ] * 2


# --------------------------------------------------------------------- migration


async def test_newer_major_version_is_a_migration_error(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """An entry from a newer major version never sets up; nothing is built or dialled."""
    entry = synthetic_entry(version=2, minor_version=1)

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert fake_session.calls == 0


async def test_migrate_refuses_an_unknown_version_with_a_translated_reason(hass: HomeAssistant) -> None:
    """``async_migrate_entry`` raises the translated ``unknown_entry_version`` for a newer major version.

    Home Assistant 2026.11 refuses such an entry before it calls the hook
    (test above), so the hook is called directly here: the rule stays true for
    any caller, and its text exists.
    """
    entry = MockConfigEntry(domain=DOMAIN, data={}, version=2, minor_version=1)

    with pytest.raises(UnknownEntryVersionError) as raised:
        await integration.async_migrate_entry(hass, entry)

    assert raised.value.translation_key == "unknown_entry_version"
    assert raised.value.translation_placeholders == {"version": "2"}
    translations = await async_get_translations(hass, "en", "exceptions", [DOMAIN])
    assert "{version}" in translations[f"component.{DOMAIN}.exceptions.unknown_entry_version.message"]


async def test_older_minor_version_is_migrated_and_loads(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """VERSION 1 has only minor steps: a 1.0 entry is lifted to the current minor and set up."""
    fake_session.add(FakeClient(serial=MINISERVER_SERIAL))
    entry = synthetic_entry(version=1, minor_version=0)

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert (entry.version, entry.minor_version) == (1, 1)


# ----------------------------------------------------------------- runtime and stop


async def test_home_assistant_stop_ends_the_session(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Home Assistant stopping ends the entry-owned session task.

    Non-vacuity: not creating the entry background task fails the pre-stop
    check, and a task the stop does not cancel fails the post-stop one
    (review B.3 finding 5). The source also read the socket closed behind
    it; the in-memory fake keeps ``run()`` open after a cancel until the
    entry unloads, so the closed socket has no counterpart here (WP-P.22c).
    """
    await setup_entry(hass, synthetic_entry())
    entry = fake_session.entries[-1]
    name = f"{DOMAIN} session {entry.entry_id}"
    assert [t for t in asyncio.all_tasks() if t.get_name() == name and not t.done()]

    await hass.async_stop(force=True)

    assert [t for t in asyncio.all_tasks() if t.get_name() == name and not t.done()] == []
