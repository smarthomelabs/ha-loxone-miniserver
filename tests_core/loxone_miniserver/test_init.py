"""Entry setup, error mapping, unload and migration, ported to the core layout (WP-P.22c).

Same outcomes as ``tests/test_entry.py``: every ``ConfigEntry*`` mapping of a
failed setup, the platform unload when a pass fails after the forward, the
isolation of two entries, the session close on unload and on Home Assistant's
stop, and the entry-version guards. The Miniserver is the library's in-memory
``FakeClient`` behind ``entry.MiniserverClient`` (see ``.conftest``),
never a socket. The fake issues no token on its own; the token-persistence
and kill-token tests below stand a synthetic token in through ``entry.data``
or a posted ``TokenChanged`` (WP P.23b). The 401-ledger test stays in the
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
from dataclasses import replace
from typing import Any

import homeassistant.components.loxone_miniserver as integration
import pytest
from aioloxone import (
    ConnectionState,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneUnsupportedError,
    StructureChanged,
    TokenChanged,
    TokenData,
)
from aioloxone.structure import parse_structure
from aioloxone.testing import SWITCH_ACTION_UUID, FakeClient, Fault, default_states, default_structure
from homeassistant.components.loxone_miniserver import switch, unique_ids
from homeassistant.components.loxone_miniserver.const import (
    CONF_PASSWORD,
    CONF_TOKEN,
    CONF_TOKEN_HASH_ALG,
    CONF_TOKEN_VALID_UNTIL,
    DOMAIN,
)
from homeassistant.components.loxone_miniserver.devices import device_control
from homeassistant.components.loxone_miniserver.entity import strip_device_prefix
from homeassistant.components.loxone_miniserver.platform_setup import PlannedEntity, plan_entities, plan_entry
from homeassistant.components.loxone_miniserver.registry import ControlSchema, is_unmatched
from homeassistant.components.loxone_miniserver.runtime import AUTH_FAILURES, LoxoneRuntime, signal_connection
from homeassistant.components.loxone_miniserver.serial import same_serial
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_RESTORED, EVENT_STATE_CHANGED, STATE_UNAVAILABLE, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from pytest_homeassistant.common import MockConfigEntry

from .conftest import (
    FIRMWARE_BELOW_FLOOR,
    MINISERVER_SERIAL,
    SessionSeam,
    reauth_flows,
    setup_entry,
    synthetic_entry,
    wait_until,
)

#: A synthetic token value (rule 2: invented); named, so no lint calls it a secret.
_SYNTHETIC_TOKEN = "synthetic-token"  # noqa: S105 - a synthetic value, not a secret
#: Loggers whose records count as ours: "the integration logged before raising"
#: (R7 test-before-setup) and the connection-loss INFO pair. Read off the
#: running package's own name, the same way the flow tests read theirs, so the
#: test says the core thing and still sees the records wherever it runs.
_OUR_LOGGERS = (integration.__name__, "aioloxone")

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
    entry = synthetic_entry()
    await setup_entry(hass, entry)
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
    entry = synthetic_entry()
    await setup_entry(hass, entry)

    registry = dr.async_get(hass)
    by_id = registry.async_get(entry.runtime_data.hub_device_id)
    hub = registry.async_get_device_by_identifier((DOMAIN, MINISERVER_SERIAL), entry.entry_id)

    assert by_id is not None
    assert hub is by_id
    assert hub.identifiers == {(DOMAIN, MINISERVER_SERIAL)}
    assert hub.connections == {(CONNECTION_NETWORK_MAC, "50:4f:94:00:00:01")}
    assert hub.manufacturer == "Loxone"
    assert hub.model == "Miniserver (Gen 1)"
    assert hub.name == "Synthetic Miniserver"
    assert hub.serial_number == MINISERVER_SERIAL
    assert hub.sw_version == "17.0.0.0"
    assert hub.configuration_url == "http://127.0.0.1"
    assert hub.via_device_id is None
    assert hub.area_id is None

    control = registry.async_get_device_by_identifier((DOMAIN, SWITCH_ACTION_UUID), entry.entry_id)
    assert control is not None
    assert control.area_id is not None
    room = ar.async_get(hass).async_get_area(control.area_id)
    assert room is not None
    assert room.name == "Synthetic Room"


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
    entry = synthetic_entry()
    await setup_entry(hass, entry)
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
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    name = f"{DOMAIN} session {entry.entry_id}"
    assert [t for t in asyncio.all_tasks() if t.get_name() == name and not t.done()]

    await hass.async_stop(force=True)

    assert [t for t in asyncio.all_tasks() if t.get_name() == name and not t.done()] == []


# --------------------------------------------------------- replaced card and floor


class _FirmwareBelowFloor(FakeClient):
    """A device the library's probe refuses before the pass opens.

    The in-memory fake runs no floor check in ``connect()``, so this subclass
    raises the same typed refusal the real probe raises for old firmware
    (``foundation.md`` §3; the seam's flow probe already does this for flows).
    """

    async def connect(self) -> None:
        """Refuse the pass with the library's firmware-floor reason."""
        feature = "miniserver firmware"
        message = "firmware 9.0.0.0 is below the supported floor"
        raise LoxoneUnsupportedError(feature, message, reason=FIRMWARE_BELOW_FLOOR)


async def test_a_replaced_miniserver_fails_setup_under_its_own_key(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Another serial answers at the stored address: the setup fails as ``miniserver_replaced``.

    The box answers happily — only the probe's serial differs — so the entry
    must not load onto another device's data (D-3); reauth would only abort,
    the replaced repair is the user's way out (``exceptions.py``).
    """
    fake_session.add(FakeClient(serial=SECOND_SERIAL))
    entry = synthetic_entry()  # the entry claims MINISERVER_SERIAL

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "miniserver_replaced"


async def test_firmware_below_the_floor_is_a_friendly_error(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Old firmware never retries: ``firmware_unsupported`` carries the library's floor.

    Non-vacuity: dropping the reason check in ``async_setup_entry`` degrades
    this to ``cannot_connect`` and the key assertion fails.
    """
    fake_session.add(_FirmwareBelowFloor())
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "firmware_unsupported"
    assert entry.error_reason_translation_placeholders == {"minimum_firmware": "10.2.0"}


# ------------------------------------------------------------------ entry removal


def _ledger(hass: HomeAssistant) -> dict[str, Any]:
    """The integration's 401 ledger store, as ``runtime.py`` keeps it."""
    ledgers: dict[str, Any] = hass.data.get(AUTH_FAILURES, {})
    return ledgers


async def test_removal_without_a_token_builds_no_session(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """No stored token means nothing to revoke: removal touches no device and drops the ledger.

    Non-vacuity: removing the early return in ``async_remove_entry`` builds a
    second session and the ``calls`` assertion fails.
    """
    entry = synthetic_entry()  # a finished user flow without a token in data
    await setup_entry(hass, entry)
    assert entry.entry_id in _ledger(hass)
    assert fake_session.calls == 1

    await hass.config_entries.async_remove(entry.entry_id)

    assert fake_session.calls == 1
    assert entry.entry_id not in _ledger(hass)


async def test_removal_revokes_the_stored_token(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """A stored token gets a short-lived session to revoke it (``killtoken``, once, on removal only)."""
    stored: dict[str, Any] = {  # synthetic values only (rule 2)
        CONF_TOKEN: _SYNTHETIC_TOKEN,
        CONF_TOKEN_VALID_UNTIL: 1,
        CONF_TOKEN_HASH_ALG: "SHA256",
    }
    entry = synthetic_entry(**stored)
    await setup_entry(hass, entry)
    fake_session.add(FakeClient(serial=MINISERVER_SERIAL))

    await hass.config_entries.async_remove(entry.entry_id)

    assert fake_session.calls == 2  # the kill-token session was built
    assert entry.entry_id not in _ledger(hass)


async def test_removal_proceeds_when_the_token_cannot_be_revoked(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A device that refuses the kill-token session never blocks the removal: debug, and done.

    The user's act (removal) outranks the revocation (``auth.md`` §4.8), so
    the failure is recorded quietly and the ledger still drops.
    """
    stored: dict[str, Any] = {
        CONF_TOKEN: _SYNTHETIC_TOKEN,
        CONF_TOKEN_VALID_UNTIL: 1,
        CONF_TOKEN_HASH_ALG: "SHA256",
    }
    entry = synthetic_entry(**stored)
    await setup_entry(hass, entry)
    unreachable = FakeClient(serial=MINISERVER_SERIAL)
    unreachable.inject(Fault.REFUSE_CONNECTIONS)
    fake_session.add(unreachable)
    caplog.set_level(logging.DEBUG)

    await hass.config_entries.async_remove(entry.entry_id)

    assert any("could not be revoked" in r.getMessage() for r in _ours(caplog, logging.DEBUG))
    assert entry.entry_id not in _ledger(hass)


# ------------------------------------------------------- token and structure events


class _Posting(FakeClient):
    """The fake with its event post made public (a subclass touching its own private method)."""

    def post(self, event: TokenChanged | StructureChanged) -> None:
        """Queue one session event for the entry's subscriber."""
        self._post_event(event)


async def test_an_unreadable_stored_token_falls_back_to_the_password(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A token store the library cannot read is not an error: the setup logs in with the password.

    The next ``TokenChanged`` overwrites the keys, so the unreadable row is a
    debug note, not a failure (``entry.py``).
    """
    unreadable: dict[str, Any] = {
        CONF_TOKEN: "stale",
        CONF_TOKEN_VALID_UNTIL: "not-a-number",
        CONF_TOKEN_HASH_ALG: "SHA256",
    }
    entry = synthetic_entry(**unreadable)
    caplog.set_level(logging.DEBUG)

    assert await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert any("unreadable" in r.getMessage() for r in _ours(caplog, logging.DEBUG))


async def test_a_new_token_is_written_to_the_entry_now(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """``TokenChanged`` lands in ``entry.data`` without a reload; the token never appears in a log."""
    poster = _Posting(serial=MINISERVER_SERIAL)
    fake_session.add(poster)
    entry = synthetic_entry()
    await setup_entry(hass, entry)

    renewed = TokenData(token=_SYNTHETIC_TOKEN, valid_until=123, hash_alg="SHA256")
    poster.post(TokenChanged(token=renewed))
    await wait_until(lambda: entry.data.get(CONF_TOKEN) == _SYNTHETIC_TOKEN)
    assert entry.data[CONF_TOKEN_VALID_UNTIL] == 123
    assert entry.data[CONF_TOKEN_HASH_ALG] == "SHA256"


async def test_a_changed_structure_is_adopted_without_a_reload(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """``StructureChanged`` moves the runtime's structure to the one the session applied."""
    poster = _Posting(serial=MINISERVER_SERIAL)
    fake_session.add(poster)
    entry = synthetic_entry()
    await setup_entry(hass, entry)
    stamp = "2026-02-02 00:00:00"

    poster.set_last_modified(stamp)  # re-parses, applies and posts StructureChanged

    await wait_until(lambda: entry.runtime_data.structure.last_modified == stamp)


# ---------------------------------------------------------------- session lifetime


class _Ends(FakeClient):
    """A device whose supervised ``run()`` ends with a final library error (close 4003-class)."""

    async def run(self) -> None:
        """End the session for good."""
        message = "ended"
        raise LoxoneError(message)


async def test_a_session_that_ends_is_logged_quietly(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """``run()`` ending in a ``LoxoneError``: the entry stays loaded, the end is a debug line.

    Its ``AuthRequired`` event (if any) owns reauth; the supervisor has
    nothing left to do (``entry.py``) — no traceback, no warning.
    """
    fake_session.add(_Ends(serial=MINISERVER_SERIAL))
    entry = synthetic_entry()
    caplog.set_level(logging.DEBUG)

    assert await setup_entry(hass, entry)

    await wait_until(lambda: any("session ended" in r.getMessage() for r in _ours(caplog, logging.DEBUG)))
    assert entry.state is ConfigEntryState.LOADED


# ------------------------------------------------------ plan and identity primitives


def _default_control() -> Any:
    """The plain switch control of the library fake's default structure."""
    structure = parse_structure(default_structure())
    return next(c for c in structure.all_controls.values() if c.uuid_action == SWITCH_ACTION_UUID)


def test_primary_refuses_an_empty_uuid_action() -> None:
    """No ``uuidAction`` means no unique id: the builder raises rather than minting a bad id (rule 8)."""
    control = replace(_default_control(), uuid_action="")
    with pytest.raises(ValueError, match="must not be empty"):
        unique_ids.primary(control)


def test_a_planned_entity_carries_its_frozen_identity() -> None:
    """A planned entity's unique id is the row's builder output and its registry key the platform pair."""
    control = _default_control()
    row = switch.SCHEMAS[0]
    planned = PlannedEntity(control=control, schema=row, device_control=control)
    assert planned.unique_id == control.uuid_action
    assert planned.registry_key == (str(Platform.SWITCH), control.uuid_action)


def test_plan_entities_answers_the_pure_plan_both_ways() -> None:
    """The pure planner plans the row with and without a platform filter, in structure order."""
    structure = parse_structure(default_structure())
    row = switch.SCHEMAS[0]
    assert [item.control.uuid_action for item in plan_entities(structure, schemas=(row,))]
    filtered = plan_entities(structure, platform=Platform.SWITCH, schemas=(row,))
    assert [item.control.uuid_action for item in filtered]


async def test_the_plan_hands_out_the_device_controls(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """The entry plan lists every device-owning control of its entities, each once, in plan order."""
    entry = synthetic_entry()
    await setup_entry(hass, entry)

    plan = plan_entry(hass, entry, entry.runtime_data.structure)

    assert plan.entities
    owners = plan.device_controls()
    assert owners
    assert len(owners) == len({owner.uuid for owner in owners})


def test_a_schema_gate_decides_by_its_own_callable() -> None:
    """Every optional gate of a row answers its callable; ``None`` gates answer their default."""
    control = _default_control()
    row = switch.SCHEMAS[0]
    silent = ControlSchema(
        control_types=row.control_types,
        platform=row.platform,
        description=row.description,
        entity_cls=row.entity_cls,
        predicate=lambda control_: False,
    )
    assert not silent.matches(control)
    assert row.wanted_by(control, None, {})
    assert not row.excludes(control, None)
    assert not row.refused_by(control)
    gated = ControlSchema(
        control_types=row.control_types,
        platform=row.platform,
        description=row.description,
        entity_cls=row.entity_cls,
        wanted=lambda *_: False,
        exclude=lambda *_: True,
        refused=lambda *_: True,
    )
    assert not gated.wanted_by(control, None, {})
    assert gated.excludes(control, None)
    assert gated.refused_by(control)


def test_is_unmatched_follows_the_applying_rows() -> None:
    """A visualised control is unmatched exactly when no row applies to it."""
    control = _default_control()
    assert is_unmatched(control, [])
    assert not is_unmatched(control, [switch.SCHEMAS[0]])


def test_a_row_refuses_a_sub_control_it_does_not_own_and_the_child_rides_its_parent() -> None:
    """A flat ``…/0`` sub-control: the plain row does not match it, and its device is the parent's."""
    document = json.loads(json.dumps(default_structure()))
    key = next(k for k, v in document["controls"].items() if v.get("uuidAction") == SWITCH_ACTION_UUID)
    document["controls"][f"{key}/0"] = {
        **document["controls"][key],
        "uuidAction": f"{SWITCH_ACTION_UUID}/0",
        "name": "Circuit 1",
    }
    structure = parse_structure(document)
    parent = next(c for c in structure.all_controls.values() if c.uuid_action == SWITCH_ACTION_UUID)
    child = next(c for c in structure.all_controls.values() if c.uuid_action == f"{SWITCH_ACTION_UUID}/0")

    assert child.parent == parent.uuid
    assert not switch.SCHEMAS[0].matches(child, parent)  # sub_controls=False
    assert device_control(child, structure) is parent
    assert device_control(parent, structure) is parent


def test_the_device_prefix_is_stripped_once() -> None:
    """ "Kitchen Downlight" on the "Kitchen" controller reads "Downlight"; whole and inner names stay."""
    assert strip_device_prefix("Kitchen Downlight", "Kitchen") == "Downlight"
    assert strip_device_prefix("Kitchen", "Kitchen") == "Kitchen"
    assert strip_device_prefix("Kitchen ", "Kitchen") == "Kitchen "
    assert strip_device_prefix("My Kitchen Light", "Kitchen") == "My Kitchen Light"


def test_same_serial_matches_nothing_when_a_side_is_absent() -> None:
    """An absent serial (no probe, no unique id) never matches; equality is by normalised form."""
    assert not same_serial("", None)
    assert not same_serial(MINISERVER_SERIAL, None)
    assert same_serial(MINISERVER_SERIAL, MINISERVER_SERIAL.lower())


def test_a_runtime_without_a_plan_reads_the_empty_plan() -> None:
    """A runtime built without a plan (a hub-only entry mid-setup) carries an empty entity plan."""
    runtime = LoxoneRuntime(session=None, structure=None, hub_device_id="x", serial="000000000000")
    assert runtime.plan.entities == ()
