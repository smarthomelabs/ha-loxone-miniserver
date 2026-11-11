"""Entry setup, error mapping, token handling, unload, removal and migration (WP-B.3).

Real ``hass``, the library's fake Miniserver (``loxone_harness``), no patched
Home Assistant API. Every failure is produced by the fake on the wire — a
stopped device, a wrong password, an injected close code or LL code, an old
firmware string — never by patching the library.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import patch

import pytest
from aioloxone import ConnectionState, TokenChanged, TokenData
from aioloxone.testing import Fault, LlCode401, MiniserverHarness
from aioloxone.transport import AuthFailureLedger, MiniserverClient
from custom_components.loxone_miniserver import entry as entry_module
from custom_components.loxone_miniserver.const import (
    CONF_CLIENT_UUID,
    CONF_PASSWORD,
    CONF_SSL,
    CONF_TOKEN,
    CONF_TOKEN_RIGHTS,
    CONF_TOKEN_VALID_UNTIL,
    CONF_VERIFY_SSL,
    DOMAIN,
)
from custom_components.loxone_miniserver.exceptions import UnknownEntryVersionError
from custom_components.loxone_miniserver.runtime import AUTH_FAILURES, signal_connection
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant.common import MockConfigEntry
from tests.helpers import install_probe_platform, wait_for_connection, wait_until

if TYPE_CHECKING:
    from tests.conftest import EntryFactory, FakeConfigFactory, HarnessFactory, Loxapp3With, SetupIntegration

TEMPERATURE_VALUE_UUID = "00000000-0000-0000-0000000000003002"
MODIFICATIONS_UUID = "00000000-0000-0000-0000000000000303"

#: Loggers whose warnings would mean "the integration logged before raising" (R7 test-before-setup).
_OUR_LOGGERS = ("custom_components.loxone_miniserver", "aioloxone")


def _ours(caplog: pytest.LogCaptureFixture, level: int) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name.startswith(_OUR_LOGGERS) and r.levelno >= level]


def _reauth_flows(hass: HomeAssistant, entry: MockConfigEntry) -> list[Any]:
    return [
        flow
        for flow in hass.config_entries.flow.async_progress()
        if flow["context"]["source"] == SOURCE_REAUTH and flow["context"].get("entry_id") == entry.entry_id
    ]


#: Token and password login commands (the ones the fake's ``ll_code_401`` knob refuses).
_LOGIN_COMMANDS = ("authwithtoken", "jdev/sys/getjwt", "jdev/sys/gettoken")


def _has_command(harness: MiniserverHarness, word: str) -> bool:
    return any(word in sent.command for sent in harness.sent)


async def _set_up(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set an entry up the way Home Assistant does, without asserting the outcome."""
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# ---------------------------------------------------------------------- setup errors


async def test_unreachable_miniserver_retries_quietly(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """No answer -> ``SETUP_RETRY`` with ``cannot_connect``; nothing logged at warning or above first.

    Non-vacuity: a ``_LOGGER.warning`` before the raise fails this test (commit body).
    """
    await loxone_harness.fake.stop()  # the port stays in the entry; nothing listens on it now
    caplog.set_level(logging.DEBUG)

    await _set_up(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
    assert mock_config_entry.error_reason_translation_key == "cannot_connect"
    assert _ours(caplog, logging.WARNING) == []
    assert _reauth_flows(hass, mock_config_entry) == []
    await hass.config_entries.async_unload(mock_config_entry.entry_id)


async def test_wrong_password_fails_setup_and_starts_reauth(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """A refused password -> ``SETUP_ERROR`` (``invalid_auth``) and a reauth flow in progress."""
    entry = loxone_entry_factory(loxone_harness, **{CONF_PASSWORD: "not-the-password"})

    await _set_up(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "invalid_auth"
    assert len(_reauth_flows(hass, entry)) == 1
    assert loxone_harness.fake.connections == 0  # the failed pass left nothing open


@pytest.mark.parametrize(
    ("fault", "key"),
    [
        pytest.param(Fault.CLOSE_4003, "user_blocked", id="close-4003"),
        pytest.param(Fault.CLOSE_4006, "user_disabled", id="close-4006"),
    ],
)
async def test_fatal_auth_answers_at_setup_start_reauth(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    fault: Fault,
    key: str,
) -> None:
    """A blocked or disabled user during setup -> ``SETUP_ERROR`` with its own key, and reauth."""
    loxone_harness.inject(fault)

    await _set_up(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    assert mock_config_entry.error_reason_translation_key == key
    assert len(_reauth_flows(hass, mock_config_entry)) == 1


@pytest.mark.parametrize("firmware", [pytest.param("10.1.12.5", id="10.1"), pytest.param("9.3.2.20", id="9.3")])
async def test_firmware_below_the_floor_is_an_error_not_a_reauth(
    hass: HomeAssistant,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    firmware: str,
) -> None:
    """Firmware below 10.2 lands on ``firmware_unsupported`` (``SETUP_ERROR``), never in a reauth loop.

    The floor is the library's (``MINIMUM_SUPPORTED_FIRMWARE``, checked on the
    probe before the socket opens - CG-F12-6 landed), so no websocket is opened.
    """
    harness = await loxone_harness_factory(loxone_fake_config_factory(firmware_version=firmware))
    entry = loxone_entry_factory(harness)

    await _set_up(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "firmware_unsupported"
    assert _reauth_flows(hass, entry) == []
    assert harness.fake.connections_opened == 0


async def test_firmware_at_the_floor_loads(
    hass: HomeAssistant,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """10.2 itself is supported, and the hub reports the probe's version."""
    harness = await loxone_harness_factory(loxone_fake_config_factory(firmware_version="10.2.3.26"))
    entry = loxone_entry_factory(harness)

    await setup_integration(hass, entry)

    assert entry.state is ConfigEntryState.LOADED


async def test_start_updates_failure_unloads_the_platforms_and_retries(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A pass that fails after the platforms were forwarded retries cleanly: the platforms unload first.

    Non-vacuity: skipping the platform unload on that failure makes Home
    Assistant refuse the second forward ("has already been setup"), so the
    probe platform is set up once only and an error is logged (review B.3
    finding 2).
    """
    record = await install_probe_platform(hass, loxone_harness, TEMPERATURE_VALUE_UUID)
    loxone_harness.inject(Fault.LL_CODE_503, route="jdev/sps/enablebinstatusupdate")

    with patch.object(entry_module, "PLATFORMS", [Platform.SENSOR]):
        await _set_up(hass, mock_config_entry)
        assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
        assert mock_config_entry.error_reason_translation_key == "cannot_connect"
        assert record.setups == 1

        loxone_harness.clear_faults()
        caplog.clear()
        # The retry forwards the same platform again; that only works because it was unloaded.
        assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
        await hass.async_block_till_done()
        # mypy keeps the SETUP_RETRY narrowing across the reload; the state did change.
        assert mock_config_entry.state is ConfigEntryState.LOADED  # type: ignore[comparison-overlap]
        assert record.setups == 2
        assert [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR] == []
        assert await hass.config_entries.async_unload(mock_config_entry.entry_id)


# --------------------------------------------------------------------- runtime auth


async def test_user_blocked_at_runtime_starts_reauth_without_a_reconnect_storm(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Close 4003 after setup: reauth from the callback, the entry stays loaded, unavailable, no retry.

    The callback starts the flow (``entry.async_start_reauth``); a setup
    exception raised there would do nothing (``services-and-events.md`` §4).
    """
    await setup_integration(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    flips: list[bool] = []
    unsubscribe = async_dispatcher_connect(hass, signal_connection(mock_config_entry.entry_id), flips.append)

    loxone_harness.inject(Fault.CLOSE_4003)
    await wait_for_connection(runtime.session, ConnectionState.AUTH_REQUIRED)
    await hass.async_block_till_done()
    unsubscribe()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert runtime.connected is False
    assert flips == [False]
    assert len(_reauth_flows(hass, mock_config_entry)) == 1
    name = f"{DOMAIN} session {mock_config_entry.entry_id}"
    # run() returns: the supervisor stopped on the fatal row instead of reconnecting.
    await wait_until(lambda: not [task for task in asyncio.all_tasks() if task.get_name() == name])
    await asyncio.sleep(1.5)  # longer than the first back-off step: a retry would have dialled by now
    assert loxone_harness.fake.connections_opened == 1


# --------------------------------------------------------------------------- tokens


async def test_token_is_persisted_without_a_reload(  # noqa: PLR0913 - pytest fixtures
    hass: HomeAssistant,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Every ``TokenChanged`` lands in ``entry.data`` at once; the entry is not reloaded; no token is logged.

    The fake issues 3-second tokens, so the library refreshes within the test.
    Non-vacuity: reloading the entry on a token change fails this test (commit body).
    """
    caplog.set_level(logging.DEBUG)
    harness = await loxone_harness_factory(loxone_fake_config_factory(token_ttl=timedelta(seconds=3)))
    entry = loxone_entry_factory(harness)
    setup_calls: list[str] = []
    real_setup = entry_module.async_setup_entry

    async def counting_setup(hass: HomeAssistant, entry: Any) -> None:
        setup_calls.append(entry.entry_id)
        await real_setup(hass, entry)

    with patch("custom_components.loxone_miniserver.async_setup_entry", counting_setup):
        await setup_integration(hass, entry)
        runtime = entry.runtime_data
        first = entry.data[CONF_TOKEN]
        assert first == harness.fake.issued_tokens[0]
        assert runtime.session.token is not None
        assert entry.data[CONF_TOKEN_VALID_UNTIL] == runtime.session.token.valid_until

        await wait_until(lambda: len(harness.fake.issued_tokens) >= 2, within=10)
        await wait_until(lambda: entry.data[CONF_TOKEN] != first)
        await hass.async_block_till_done()

    assert entry.data[CONF_TOKEN] == harness.fake.issued_tokens[-1]
    assert runtime.session.token is not None
    assert runtime.session.token.to_mapping().items() <= entry.data.items()
    assert entry.runtime_data is runtime  # same runtime: no reload happened
    assert setup_calls == [entry.entry_id]
    assert harness.fake.connections_opened == 1
    for token in harness.fake.issued_tokens:
        assert token not in caplog.text


async def test_reload_reuses_the_stored_token(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A reload authenticates with the persisted token (``authwithtoken``), not with a new password login."""
    await setup_integration(hass, mock_config_entry)
    issued = len(loxone_harness.fake.issued_tokens)
    before = len(loxone_harness.sent)

    assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED
    second_pass = loxone_harness.sent[before:]
    assert any("authwithtoken" in sent.command for sent in second_pass)
    assert not any("getjwt" in sent.command for sent in second_pass)
    assert len(loxone_harness.fake.issued_tokens) == issued


async def test_unreadable_stored_token_falls_back_to_the_password(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A malformed token store is ignored (password login), and the fresh token replaces it."""
    entry = loxone_entry_factory(loxone_harness, **{CONF_TOKEN: "stale", CONF_TOKEN_VALID_UNTIL: "not-a-number"})

    await setup_integration(hass, entry)

    assert _has_command(loxone_harness, "getjwt")
    assert entry.data[CONF_TOKEN] == loxone_harness.fake.issued_tokens[-1]
    assert isinstance(entry.data[CONF_TOKEN_VALID_UNTIL], int)


# --------------------------------------------------------------- unload and removal


async def test_unload_closes_the_session_and_keeps_the_token(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Unload -> ``NOT_LOADED``, socket closed, no ``killtoken``, no task left; nothing logged as a loss."""
    await setup_integration(hass, mock_config_entry)
    session = mock_config_entry.runtime_data.session
    token = mock_config_entry.data[CONF_TOKEN]
    caplog.set_level(logging.INFO, logger="custom_components.loxone_miniserver")

    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.NOT_LOADED
    assert session.state is ConnectionState.CLOSED
    await wait_until(lambda: loxone_harness.fake.connections == 0)
    assert not _has_command(loxone_harness, "killtoken")
    assert token not in loxone_harness.fake.revoked_tokens
    assert mock_config_entry.data[CONF_TOKEN] == token
    leftover = [
        task.get_name()
        for task in asyncio.all_tasks()
        if task.get_name().startswith(("aioloxone-", f"{DOMAIN} session")) and not task.done()
    ]
    assert leftover == []
    assert _ours(caplog, logging.INFO) == []


async def test_removing_the_entry_revokes_the_token(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Removal - and only removal - sends ``killtoken`` for the stored token (auth §4.8, D7)."""
    await setup_integration(hass, mock_config_entry)
    token = mock_config_entry.data[CONF_TOKEN]

    await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(mock_config_entry.entry_id) is None
    assert _has_command(loxone_harness, "killtoken")
    assert token in loxone_harness.fake.revoked_tokens
    await wait_until(lambda: loxone_harness.fake.connections == 0)


async def test_removal_proceeds_when_the_miniserver_is_gone(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The kill is best-effort: an unreachable Miniserver does not block the removal."""
    await setup_integration(hass, mock_config_entry)
    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    await loxone_harness.fake.stop()

    await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(mock_config_entry.entry_id) is None


async def test_removing_an_entry_without_a_token_contacts_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
) -> None:
    """No stored token, nothing to revoke: the removal opens no connection."""
    mock_config_entry.add_to_hass(hass)

    await hass.config_entries.async_remove(mock_config_entry.entry_id)

    assert loxone_harness.sent == ()


# ------------------------------------------------------------------- two Miniservers


async def test_two_entries_are_isolated(  # noqa: PLR0913 - pytest fixtures
    hass: HomeAssistant,
    loxapp3_with: Loxapp3With,
    loxone_fake_config_factory: FakeConfigFactory,
    loxone_harness_factory: HarnessFactory,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Two Miniservers with disjoint structures: unloading one leaves the other connected."""
    first = await loxone_harness_factory(loxone_fake_config_factory(loxapp3_with()))
    second_house = loxapp3_with(uuid_shift=1)
    second_house["msInfo"]["msName"] = "Second Miniserver"
    second = await loxone_harness_factory(loxone_fake_config_factory(second_house, serial="504F94000002"))
    entry_one = loxone_entry_factory(first)
    entry_two = loxone_entry_factory(second)
    await setup_integration(hass, entry_one)
    await setup_integration(hass, entry_two)
    assert entry_one.runtime_data.hub_device_id != entry_two.runtime_data.hub_device_id
    assert set(entry_one.runtime_data.structure.controls).isdisjoint(entry_two.runtime_data.structure.controls)

    assert await hass.config_entries.async_unload(entry_one.entry_id)
    await hass.async_block_till_done()

    assert entry_one.state is ConfigEntryState.NOT_LOADED
    assert entry_two.state is ConfigEntryState.LOADED
    assert entry_two.runtime_data.connected is True
    assert entry_two.runtime_data.session.state is ConnectionState.CONNECTED
    assert second.fake.connections == 1


# --------------------------------------------------------------------- structure


async def test_structure_change_refreshes_the_runtime_structure(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """``StructureChanged``: ``runtime.structure`` is the structure the session applied (WP-B.25 hook runs)."""
    await setup_integration(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    old = runtime.structure

    loxone_harness.inject(Fault.CHANGE_LAST_MODIFIED, last_modified="2026-02-02 00:00:00")
    loxone_harness.push(MODIFICATIONS_UUID, 1.0)  # the live signal (library transport.md §7.7)
    await wait_until(lambda: runtime.structure is not old)
    await hass.async_block_till_done()

    assert runtime.structure.last_modified == "2026-02-02 00:00:00"
    assert runtime.structure is runtime.session.structure


# --------------------------------------------------------------------- migration


async def test_newer_major_version_is_a_migration_error(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """An entry from a newer major version never sets up; nothing is dialled."""
    entry = loxone_entry_factory(loxone_harness)
    entry = MockConfigEntry(domain=DOMAIN, data=dict(entry.data), unique_id=entry.unique_id, version=2, minor_version=1)

    await _set_up(hass, entry)

    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert loxone_harness.fake.connections_opened == 0


async def test_migrate_refuses_an_unknown_version_with_a_translated_reason(hass: HomeAssistant) -> None:
    """``async_migrate_entry`` raises the translated ``unknown_entry_version`` for a newer major version.

    Home Assistant 2026.11 refuses such an entry before it calls the hook
    (test above), so the hook is called directly here: the rule stays true for
    any caller, and its text exists.
    """
    entry = MockConfigEntry(domain=DOMAIN, data={}, version=2, minor_version=1)

    with pytest.raises(UnknownEntryVersionError) as raised:
        await entry_module.async_migrate_entry(hass, entry)

    assert raised.value.translation_key == "unknown_entry_version"
    assert raised.value.translation_placeholders == {"version": "2"}
    translations = await async_get_translations(hass, "en", "exceptions", [DOMAIN])
    assert "{version}" in translations[f"component.{DOMAIN}.exceptions.unknown_entry_version.message"]


async def test_older_minor_version_is_migrated_and_loads(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """VERSION 1 has only minor steps: a 1.0 entry is lifted to the current minor and set up."""
    entry = loxone_entry_factory(loxone_harness)
    entry = MockConfigEntry(domain=DOMAIN, data=dict(entry.data), unique_id=entry.unique_id, version=1, minor_version=0)

    await setup_integration(hass, entry)

    assert (entry.version, entry.minor_version) == (1, 1)


# --------------------------------------------------------------- reauth placeholder


async def test_reauth_placeholder_aborts_on_submit(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
) -> None:
    """The WP-B.3 placeholder reauth step shows its form and aborts on submit (WP-B.4 replaces it)."""
    entry = loxone_entry_factory(loxone_harness)
    entry.add_to_hass(hass)

    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_implemented"


# ------------------------------------------------------------- TLS and the websession


@pytest.mark.parametrize(
    ("tls", "verify", "scheme", "ssl"),
    [
        pytest.param(False, None, "http", False, id="plain"),
        pytest.param(True, False, "https", None, id="tls-no-verify"),
        pytest.param(True, True, "https", None, id="tls-verify"),
    ],
)
async def test_session_is_built_on_the_shared_websession_with_the_entry_tls_choice(  # noqa: PLR0913 - fixtures and parameters
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    tls: bool,  # noqa: FBT001 - a pytest parameter
    verify: bool | None,  # noqa: FBT001 - a pytest parameter
    scheme: str,
    ssl: bool | None,  # noqa: FBT001 - a pytest parameter
) -> None:
    """``inject-websession``: Home Assistant's shared session for the entry's ``verify_ssl``, ``ssl`` from TLS.

    The fake has no TLS listener, so a TLS entry stops at ``cannot_connect``;
    the constructor arguments are recorded on the way (the library class is
    wrapped, no Home Assistant API is). Non-vacuity: ``ssl=False`` for every
    entry, or ``async_get_clientsession(hass)`` without ``verify_ssl``, fails
    this test (review B.3 finding 4).
    """
    data: dict[str, Any] = {CONF_SSL: tls}
    if verify is not None:
        data[CONF_VERIFY_SSL] = verify
    entry = loxone_entry_factory(loxone_harness, **data)
    built: list[tuple[Any, str, dict[str, Any]]] = []
    real_client = MiniserverClient

    def recording_client(http: Any, url: str, **kwargs: Any) -> Any:
        built.append((http, url, kwargs))
        return real_client(http, url, **kwargs)

    with patch.object(entry_module, "MiniserverClient", recording_client):
        await _set_up(hass, entry)

    expected_state = ConfigEntryState.SETUP_RETRY if tls else ConfigEntryState.LOADED
    assert entry.state is expected_state
    http, url, kwargs = built[0]
    assert http is async_get_clientsession(hass, verify_ssl=verify is not False)
    assert url.startswith(f"{scheme}://")
    assert kwargs["ssl"] is ssl
    if entry.state is ConfigEntryState.LOADED:
        assert await hass.config_entries.async_unload(entry.entry_id)


# ------------------------------------------------------------------- lifecycle paths


async def test_home_assistant_stop_ends_the_session(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """Home Assistant stopping cancels the entry-owned task; ``run()`` closes the session on the way out.

    Non-vacuity: not creating the entry background task leaves the session
    connected after the stop (review B.3 finding 5).
    """
    await setup_integration(hass, mock_config_entry)
    session = mock_config_entry.runtime_data.session

    await hass.async_stop(force=True)

    assert session.state is ConnectionState.CLOSED
    await wait_until(lambda: loxone_harness.fake.connections == 0)
    leftover = [t.get_name() for t in asyncio.all_tasks() if t.get_name().startswith("aioloxone-") and not t.done()]
    assert leftover == []


async def test_token_revoke_on_removal_is_bounded_by_its_timeout(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A stalled Miniserver cannot hold the removal: the revoke gives up at ``KILL_TOKEN_TIMEOUT``.

    Non-vacuity: catching only ``LoxoneError`` lets the ``TimeoutError`` escape
    into Home Assistant's removal, which logs it as an error (review B.3 finding 5).
    """
    await setup_integration(hass, mock_config_entry)
    await hass.config_entries.async_unload(mock_config_entry.entry_id)
    loxone_harness.inject(Fault.STALL)
    caplog.clear()

    with patch.object(entry_module, "KILL_TOKEN_TIMEOUT", 0.3):
        async with asyncio.timeout(10):
            await hass.config_entries.async_remove(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(mock_config_entry.entry_id) is None
    assert [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING] == []
    loxone_harness.clear_faults()


async def test_brief_runtime_401_reconnects_quietly_without_reauth(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A rebooting Miniserver answers 401 for a moment: the library's grace window absorbs it, no reauth.

    Semantics row 3 of the WP-B.3 prompt (library ``transport.md`` §7.5): the
    integration reacts to ``AuthRequired`` only. Non-vacuity: starting reauth on
    an auth-flavoured ``ConnectionChanged`` reason fails this test.
    """
    await setup_integration(hass, mock_config_entry)
    runtime = mock_config_entry.runtime_data
    states: list[ConnectionState] = []
    runtime.session.subscribe_connection(lambda event: states.append(event.state))
    loxone_harness.fake.config.ll_code_401 = LlCode401(count=2)
    before = len(loxone_harness.sent)

    loxone_harness.inject(Fault.DROP_TCP)
    await wait_for_connection(runtime.session, ConnectionState.RECONNECTING)
    await wait_for_connection(runtime.session, ConnectionState.CONNECTED, within=30)
    await hass.async_block_till_done()

    assert runtime.connected is True
    assert _reauth_flows(hass, mock_config_entry) == []
    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert ConnectionState.AUTH_REQUIRED not in states
    logins = [c.command for c in loxone_harness.sent[before:] if c.command.startswith(_LOGIN_COMMANDS)]
    assert len(logins) >= 3  # two refused with 401, then one accepted: the 401s did happen


# ------------------------------------------- setup-time 401 (owner ruling 2026-11-11)


def _ledger(hass: HomeAssistant, entry: MockConfigEntry) -> AuthFailureLedger:
    return hass.data[AUTH_FAILURES][entry.entry_id]


async def _stored_token_entry(
    hass: HomeAssistant, entry: MockConfigEntry, harness: MiniserverHarness, setup_integration: SetupIntegration
) -> None:
    """Load once so the entry holds a token, unload, and let the booting fake refuse every login."""
    await setup_integration(hass, entry)
    assert CONF_TOKEN in entry.data
    assert await hass.config_entries.async_unload(entry.entry_id)
    harness.fake.config.ll_code_401 = LlCode401(count=10_000)


async def _retry(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Run the next setup attempt now (what Home Assistant's retry timer does later)."""
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def test_setup_time_transient_401_with_a_stored_token_does_not_start_reauth(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """HA and the Miniserver restart together: a 401 at setup is a retry, not reauth (review finding 1).

    The entry holds a token from an earlier setup; the booting Miniserver
    refuses one whole setup pass with 401 (the token login, its retry and the
    password fallback: three commands). Below the library's §7.5 line
    ``connect()`` raises ``LoxoneConnectionError(code=401)``, which is
    ``ConfigEntryNotReady`` (owner ruling 2026-11-11, WP-A.7b).
    """
    await setup_integration(hass, mock_config_entry)
    assert CONF_TOKEN in mock_config_entry.data
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    loxone_harness.fake.config.ll_code_401 = LlCode401(count=3)

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
    assert mock_config_entry.error_reason_translation_key == "cannot_connect"
    assert _reauth_flows(hass, mock_config_entry) == []
    assert _ledger(hass, mock_config_entry).failures == 1


async def test_setup_401s_cross_the_line_across_retries_and_reauth_once(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """The window counts across setup retries: past ≥5 failures over ≥300 s the entry asks for reauth, once.

    Every retry builds a new session; only the entry's one ledger carries the
    count from attempt to attempt. The 300 s are simulated by moving the first
    failure's reading back (the ledger's readings are the event loop's
    monotonic clock, which the test cannot advance). Non-vacuity: not passing
    the ledger to the session, or creating a fresh ledger per setup, keeps every
    attempt at one failure, and reauth never starts.
    """
    await _stored_token_entry(hass, mock_config_entry, loxone_harness, setup_integration)

    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    for _ in range(3):
        assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY
        await _retry(hass, mock_config_entry)
    ledger = _ledger(hass, mock_config_entry)
    assert ledger.failures == 4
    assert _reauth_flows(hass, mock_config_entry) == []
    assert ledger.first_failure is not None
    ledger.first_failure -= 301  # the outage has lasted past the 300 s bound

    await _retry(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.SETUP_ERROR
    assert mock_config_entry.error_reason_translation_key == "invalid_auth"
    assert len(_reauth_flows(hass, mock_config_entry)) == 1
    assert ledger.failures == 0  # the escalation is reported once, then the count starts over


async def test_successful_setup_after_401s_resets_the_window(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    setup_integration: SetupIntegration,
) -> None:
    """A setup that gets through empties the entry's ledger; the next outage starts its own window.

    Non-vacuity: not passing the entry's ledger to the session leaves it at
    zero failures before the success, which this test asserts against.
    """
    await _stored_token_entry(hass, mock_config_entry, loxone_harness, setup_integration)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    await _retry(hass, mock_config_entry)
    ledger = _ledger(hass, mock_config_entry)
    assert ledger.failures == 2

    loxone_harness.fake.config.ll_code_401 = LlCode401()  # the Miniserver has finished booting
    await _retry(hass, mock_config_entry)

    assert mock_config_entry.state is ConfigEntryState.LOADED
    assert _ledger(hass, mock_config_entry) is ledger  # one ledger for the entry's lifetime
    assert ledger.failures == 0
    assert ledger.first_failure is None
    assert _reauth_flows(hass, mock_config_entry) == []
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)


async def test_removing_the_entry_drops_its_401_ledger(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The ledger lives as long as the entry: kept across unload, dropped on removal."""
    await setup_integration(hass, mock_config_entry)
    ledger = _ledger(hass, mock_config_entry)
    assert await hass.config_entries.async_unload(mock_config_entry.entry_id)
    assert _ledger(hass, mock_config_entry) is ledger

    await hass.config_entries.async_remove(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.entry_id not in hass.data[AUTH_FAILURES]


async def test_token_change_drops_optional_keys_the_new_token_omits(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The token keys are rewritten as a set: no stale ``token_rights`` from an earlier token (review finding 10).

    The fake always states token rights, so the event is delivered through the
    entry's own session-event handler with a token that omits them.
    Non-vacuity: merging the new mapping over ``entry.data`` keeps the old key.
    """
    await setup_integration(hass, mock_config_entry)
    assert CONF_TOKEN_RIGHTS in mock_config_entry.data
    handler = entry_module._SessionEvents(hass, mock_config_entry)  # noqa: SLF001 - the entry's own handler
    token = TokenData(token="synthetic-token", valid_until=1, hash_alg="SHA256")  # noqa: S106 - synthetic

    handler.handle(TokenChanged(token=token))

    assert CONF_TOKEN_RIGHTS not in mock_config_entry.data
    assert CONF_CLIENT_UUID not in mock_config_entry.data
    assert {key: mock_config_entry.data[key] for key in token.to_mapping()} == token.to_mapping()
    assert mock_config_entry.data[CONF_PASSWORD] == "test"  # non-token keys untouched
