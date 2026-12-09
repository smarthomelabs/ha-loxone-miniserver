"""Entry setup, error mapping, unload and migration, ported to the core layout (WP-P.22c).

Same outcomes as ``tests/test_entry.py``: every ``ConfigEntry*`` mapping of a
failed setup, the platform unload when a pass fails after the forward, the
isolation of two entries, the session close on unload and on Home Assistant's
stop, and the entry-version guards. The Miniserver is the library's in-memory
``FakeClient`` behind the integration's ``_build_session`` (see ``.conftest``),
never a socket. The fake issues no token and runs no login commands, so the
source suite's token-persistence, kill-token and 401-ledger tests stay in the
custom suite (WP-P.22c report lists each and why); nothing ported here reads
integration internals.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

import homeassistant.components.loxone_miniserver as integration
import pytest
from aioloxone import ConnectionState, LoxoneConnectionError
from aioloxone.testing import SWITCH_ACTION_UUID, FakeClient, Fault, default_states, default_structure
from homeassistant.components.loxone_miniserver.const import CONF_PASSWORD, DOMAIN
from homeassistant.components.loxone_miniserver.exceptions import UnknownEntryVersionError
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import ATTR_RESTORED, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry

from .conftest import MINISERVER_SERIAL, SessionSeam, setup_entry, synthetic_entry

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


def _reauth_flows(hass: HomeAssistant, entry: MockConfigEntry) -> list[Any]:
    return [
        flow
        for flow in hass.config_entries.flow.async_progress()
        if flow["context"]["source"] == SOURCE_REAUTH and flow["context"].get("entry_id") == entry.entry_id
    ]


async def _wait_until(predicate: Callable[[], bool], *, within: float = 5.0) -> None:
    """Wait for *predicate*, the way the source suite's ``wait_until`` does."""
    async with asyncio.timeout(within):
        while not predicate():  # noqa: ASYNC110 - the value arrives from the fake's dispatcher, not an event we own
            await asyncio.sleep(0.01)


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
    assert _reauth_flows(hass, entry) == []
    await hass.config_entries.async_unload(entry.entry_id)


async def test_wrong_password_fails_setup_and_starts_reauth(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """A refused password -> ``SETUP_ERROR`` (``invalid_auth``) and a reauth flow in progress."""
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
    assert len(_reauth_flows(hass, entry)) == 1
    assert refusing.state is not ConnectionState.CONNECTED  # the failed pass left nothing open


@pytest.mark.parametrize(
    ("fault", "key"),
    [
        pytest.param(Fault.CLOSE_4003, "user_blocked", id="close-4003"),
        pytest.param(Fault.CLOSE_4006, "user_disabled", id="close-4006"),
    ],
)
async def test_fatal_auth_answers_at_setup_start_reauth(
    hass: HomeAssistant,
    fake_session: SessionSeam,
    fault: Fault,
    key: str,
) -> None:
    """A blocked or disabled user during setup -> ``SETUP_ERROR`` with its own key, and reauth."""
    fatal = FakeClient(serial=MINISERVER_SERIAL)
    fatal.inject(fault)
    fake_session.add(fatal)
    entry = synthetic_entry()

    await setup_entry(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == key
    assert len(_reauth_flows(hass, entry)) == 1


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


async def test_user_blocked_at_runtime_starts_reauth_without_a_reconnect_storm(
    hass: HomeAssistant,
    fake_session: SessionSeam,
) -> None:
    """Close 4003 after setup: reauth from the callback, the entry stays loaded, unavailable, no retry.

    The callback starts the flow (``entry.async_start_reauth``); a setup
    exception raised there would do nothing (``services-and-events.md`` §4).
    The source additionally watched the dispatcher signal and the task ending;
    the in-memory fake keeps ``run()`` alive after a fatal row until the entry
    unloads, so the storm is read off the fake's own reconnect counter here.
    """
    await setup_entry(hass, synthetic_entry())
    entry = fake_session.entries[-1]
    runtime = entry.runtime_data
    fake_session.fake.inject(Fault.CLOSE_4003)
    await _wait_until(lambda: runtime.session.state is ConnectionState.AUTH_REQUIRED)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert runtime.connected is False
    assert len(_reauth_flows(hass, entry)) == 1
    assert runtime.session.stats.reconnects == 0  # stopped on the fatal row, no second pass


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
