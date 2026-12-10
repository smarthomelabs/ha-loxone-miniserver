"""The user config-flow tests, ported to the core layout (WP-P.22a).

Same outcomes as ``tests/config_flow/test_user.py``: the success path, every
error key on the form, the aborts, the conditional ``verify_ssl`` field and
the TLS dial. The Miniserver is the in-memory ``FakeClient`` behind the
flow's own seams (see ``.conftest``); it issues no token, so the success
path answers its token with a synthetic ``TokenData`` and the two
issued-token guards of the source suite become login-attempt counts. The
DHCP race moved to ``test_dhcp.py`` with the pull request that adds the
DHCP step (P.22a review blocker 1).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import PropertyMock, patch

import probatio
import pytest
from aioloxone import ApiKeyInfo, LoxoneConnectionError, TokenData
from aioloxone.testing import FakeClient, Fault
from aioloxone.testing.device import FAKE_DEVICE_NAME, FAKE_FIRMWARE_VERSION, FAKE_PASSWORD, FAKE_USER
from homeassistant import config_entries
from homeassistant.components.loxone_miniserver.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_TOKEN,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from homeassistant.config_entries import (
    ConfigEntryState,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, UnknownHandler
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from pytest_homeassistant.common import MockConfigEntry

from .conftest import (
    MINISERVER_SERIAL,
    FakeDevice,
    _probe_answer,
    address,
    flow_module,
    marker,
    start_user,
    submit,
    user_input,
)

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

#: The token the success path answers with (rule 2: invented; the library's
#: fake issues none, so the flow reads exactly this back into the entry).
SYNTHETIC_TOKEN = "synthetic-token"  # noqa: S105 - an invented value, not a secret

#: The library's refusal reason for an unreadable probe answer (aioloxone
#: transport §2.7). The literal on purpose: the flow maps its own constant,
#: and a drift between the two must fail here, not abort real devices wrongly
#: (P.22a review minor 4).
PROBE_UNPARSABLE_REASON = "probe-reply-unparsable"


async def test_user_step_creates_the_entry_after_a_login(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """Success: the entry carries the connection and the credentials the login verified."""
    result = await start_user(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    # The library fake issues no token, so the token the login earned is
    # answered here (the source suite asserted the wire fake's real one).
    issued = TokenData(token=SYNTHETIC_TOKEN, valid_until=1, hash_alg="SHA256")
    with patch.object(FakeClient, "token", new_callable=PropertyMock, return_value=issued):
        result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    where = address(miniserver)
    assert entry.unique_id == miniserver.serial
    assert entry.title == FAKE_DEVICE_NAME
    assert {key: entry.data[key] for key in (CONF_HOST, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_PASSWORD)} == {
        CONF_HOST: where.host,
        CONF_PORT: where.port,
        CONF_SSL: False,
        CONF_USERNAME: FAKE_USER,
        CONF_PASSWORD: FAKE_PASSWORD,
    }
    assert entry.data[CONF_TOKEN] == SYNTHETIC_TOKEN  # setup must not log in a second time
    assert set(entry.data) - {CONF_HOST, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_PASSWORD} <= TOKEN_DATA_KEYS


@dataclass(frozen=True, slots=True)
class Breaker:
    """One way to make the first submission fail."""

    error: str
    overrides: dict[str, Any]
    arm: Callable[[FakeDevice], AbstractContextManager[Any]]
    logged: bool = False


def _inject(fault: Fault, **params: Any) -> Callable[[FakeDevice], AbstractContextManager[Any]]:
    def arm(device: FakeDevice) -> AbstractContextManager[Any]:
        device.inject(fault, **params)
        return nullcontext()

    return arm


def _old_firmware(device: FakeDevice) -> AbstractContextManager[Any]:
    device.version = "10.1.0.0"
    return nullcontext()


def _unexpected(device: FakeDevice) -> AbstractContextManager[Any]:
    return patch.object(FakeClient, "connect", side_effect=RuntimeError("synthetic"))


def _nothing(device: FakeDevice) -> AbstractContextManager[Any]:
    return nullcontext()


@pytest.mark.parametrize(
    "breaker",
    [
        pytest.param(Breaker("invalid_auth", {CONF_PASSWORD: "wrong"}, _nothing), id="invalid_auth"),
        pytest.param(Breaker("user_blocked", {}, _inject(Fault.CLOSE_4003)), id="user_blocked"),
        pytest.param(Breaker("user_disabled", {}, _inject(Fault.CLOSE_4006)), id="user_disabled"),
        # In the source the HTTP 500 was answered by the flow's identity probe
        # before any login; the fake here always answers the probe, so this
        # fault is answered by ``connect()`` after the serial was claimed.
        # Same error key, later stage (P.22a review minor 3).
        pytest.param(
            Breaker("cannot_connect", {}, _inject(Fault.HTTP_STATUS, code=500, path="/jdev/cfg/apiKey")),
            id="cannot_connect",
        ),
        pytest.param(Breaker("invalid_host", {CONF_HOST: "bad host"}, _nothing), id="invalid_host"),
        pytest.param(Breaker("firmware_unsupported", {}, _old_firmware), id="firmware_unsupported"),
        pytest.param(Breaker("unknown", {}, _unexpected, logged=True), id="unknown"),
    ],
)
async def test_each_error_shows_and_then_recovers(
    hass: HomeAssistant,
    miniserver: FakeDevice,
    caplog: pytest.LogCaptureFixture,
    breaker: Breaker,
) -> None:
    """Every error key is shown on the form, only ``unknown`` logs, and the next try creates the entry."""
    result = await start_user(hass)
    flow = flow_module()
    caplog.set_level(logging.DEBUG, logger=flow.__name__)
    with breaker.arm(miniserver):
        result = await submit(hass, result["flow_id"], user_input(miniserver, **breaker.overrides))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": breaker.error}
    ours = [r for r in caplog.records if r.name.startswith(flow.__name__.rsplit(".", 1)[0])]
    assert any(r.levelno >= logging.ERROR for r in ours) is breaker.logged

    miniserver.clear_faults()
    miniserver.version = FAKE_FIRMWARE_VERSION
    result = await submit(hass, result["flow_id"], user_input(miniserver))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == miniserver.serial


async def test_the_probe_answer_identifies_the_box_before_the_login(
    hass: HomeAssistant, miniserver: FakeDevice
) -> None:
    """The identity probe runs first, so a refused login leaves no entry.

    This is the user-step site of the P.8 review's Major 1: the serial is read
    and claimed before ``connect()`` spends a token (D7). The wire fake counted
    issued tokens; the in-memory one records the login attempts the seam saw.
    """
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver, **{CONF_PASSWORD: "wrong"}))

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "invalid_auth"}
    assert hass.config_entries.async_entries(DOMAIN) == []
    assert miniserver.logins == [(FAKE_USER, "wrong")]


@pytest.mark.parametrize(
    "stored",
    [pytest.param(MINISERVER_SERIAL, id="verbatim"), pytest.param("50:4f:94:00:00:01", id="other-spelling")],
)
async def test_a_configured_serial_aborts(hass: HomeAssistant, miniserver: FakeDevice, stored: str) -> None:
    """The same Miniserver twice aborts ``already_configured``, in any serial spelling (one normaliser)."""
    MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    result = await start_user(hass)

    result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert miniserver.logins == []  # identified before any login: no orphan token


async def test_a_device_without_serial_aborts(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """A probe answer with no ``snr`` aborts ``no_serial``: the flow decides identity up front."""

    # The library's own refusal for an unreadable probe answer, built from
    # its literal reason (P.22a review minor 4).
    async def no_serial_probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        message = "the API-key probe answer cannot be read"
        raise LoxoneConnectionError(message, reason=PROBE_UNPARSABLE_REASON)

    with patch.object(flow_module(), "probe", side_effect=no_serial_probe):
        result = await start_user(hass)
        result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "no_serial"
    assert hass.config_entries.async_entries(DOMAIN) == []


async def test_the_user_form_opens_empty(hass: HomeAssistant) -> None:
    """No prefill (audit P.2 M-4: the LoxLIVE seam is gone): host unset, port 80."""
    result = await start_user(hass)

    assert isinstance(marker(result, CONF_HOST).default, probatio.Undefined)
    assert marker(result, CONF_PORT).default() == 80


def test_the_package_runs_no_threaded_udp_discovery() -> None:
    """Audit P.2 M-4 / plan row P.12: nothing imports the library's LoxLIVE probe.

    ``aioloxone.discovery.discover`` runs blocking sockets in a worker thread,
    which ``async-dependency`` does not allow; the prefill comes back only once
    the library probes on the event loop (``create_datagram_endpoint``).
    """
    flow_file = flow_module().__file__
    assert flow_file is not None  # an imported module here always has a source file
    package = Path(flow_file).parent
    offenders = [
        str(path.relative_to(package))
        for path in package.rglob("*.py")
        if "aioloxone.discovery" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


async def test_verify_ssl_is_a_conditional_field(hass: HomeAssistant) -> None:
    """The rendered schema shows ``verify_ssl`` only while ``ssl`` is on (2026.11 ``visible=``)."""
    result = await start_user(hass)

    assert marker(result, CONF_VERIFY_SSL).visible == {"field": CONF_SSL, "value": True}
    assert getattr(marker(result, CONF_HOST), "visible", None) is None


async def test_plain_entry_stores_no_tls_only_key(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """TLS off: the schema validates without ``verify_ssl`` and the entry never stores one, even if sent."""
    result = await start_user(hass)
    submitted = user_input(miniserver)
    assert CONF_VERIFY_SSL not in submitted

    result = await submit(hass, result["flow_id"], {**submitted, CONF_VERIFY_SSL: False})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert CONF_VERIFY_SSL not in result["result"].data


async def test_tls_entry_stores_verify_ssl_and_dials_https(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """TLS on: ``verify_ssl`` is shown and saved; the session dials ``https`` on the matching websession.

    The fake has no TLS listener, so the library callables are wrapped where
    the flow uses them (the identity probe and the session): their arguments
    are recorded, then the fake answers in their place. The wrapper is not
    called ``probe`` — a local of that name shadows the imported ``probe()``
    for the whole function body (P.8 review Major 1).
    """
    seen: list[tuple[Any, str, Any]] = []
    probed: list[tuple[str, Any]] = []

    def build(http: Any, url: str, **kwargs: Any) -> FakeClient:
        seen.append((http, url, kwargs["ssl"]))
        return miniserver.client

    async def one_probe(http: Any, host: str, **kwargs: Any) -> ApiKeyInfo:
        probed.append((host, kwargs["ssl"]))
        return _probe_answer(miniserver)

    result = await start_user(hass)
    flow = flow_module()
    with (
        patch.object(flow, "MiniserverClient", side_effect=build),
        patch.object(flow, "probe", side_effect=one_probe),
    ):
        result = await submit(
            hass, result["flow_id"], user_input(miniserver, **{CONF_SSL: True, CONF_VERIFY_SSL: False})
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_SSL] is True
    assert result["result"].data[CONF_VERIFY_SSL] is False
    http, url, ssl = seen[0]
    assert url.startswith("https://")
    assert ssl is None
    assert http is async_get_clientsession(hass, verify_ssl=False)
    # The identity probe dials the https URL and leaves the context to the scheme.
    assert len(probed) == 1
    assert probed[0][0].startswith("https://")
    assert probed[0][1] is None


async def test_host_is_stored_without_surrounding_spaces(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """A host pasted with spaces around it is stored (and dialled) trimmed."""
    result = await start_user(hass)
    host = address(miniserver).host

    result = await submit(hass, result["flow_id"], user_input(miniserver, **{CONF_HOST: f"  {host} "}))

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].data[CONF_HOST] == host


async def test_a_different_serial_at_login_is_checked_again(hass: HomeAssistant, miniserver: FakeDevice) -> None:
    """The login's own probe serial is checked too: another, configured device answering in between aborts."""
    stored = "504F94000002"
    MockConfigEntry(domain=DOMAIN, unique_id=stored, data={CONF_HOST: "192.0.2.10"}).add_to_hass(hass)
    # The flow probes once, before the login (P.22a review minor 2: the
    # second probe answer the source suite's port carried was dead). The
    # identity probe answers with the configured-under serial; the login's
    # own session then answers with the other device's.
    identity = ApiKeyInfo(
        serial=MINISERVER_SERIAL,
        version=FAKE_FIRMWARE_VERSION,
        https_status=None,
        local=None,
        is_in_trust=None,
    )

    async def identity_probe(http: Any, url: str, **kwargs: Any) -> ApiKeyInfo:
        return identity

    miniserver.serial = stored  # the login's session answers with this serial
    with patch.object(flow_module(), "probe", side_effect=identity_probe):
        result = await start_user(hass)
        result = await submit(hass, result["flow_id"], user_input(miniserver))

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


# --------------------------------------------------------------------- feature hooks


class SyntheticSubentryFlow(ConfigSubentryFlow):
    """A subentry flow type standing in for a feature's (rule 2: invented)."""


@dataclass
class FeatureHooks:
    """The two ``features.py`` accessors the flow hooks read, steered per test.

    The hooks ask ``features`` — never ``const.FEATURES`` — so a test steers
    them by patching the accessor on the features module the flow module
    actually reads (the I.7 lesson, as with ``flow_module()`` above). PR 1's
    core export cuts the optional feature modules, so there ``options_flow()``
    answers None and ``subentry_types()`` {} on its own; in this custom
    checkout the options and subentry features are registered, so the None/{}
    cases are produced through this seam, and the registered-side tests patch
    the same seam to look the same in both layouts.
    """

    options_flow: Any = None
    subentry_types: dict[str, Any] | None = None

    def __call__(self, name: str) -> AbstractContextManager[Any]:
        return patch.object(
            flow_module().features,
            name,
            return_value=self.options_flow if name == "options_flow" else self.subentry_types or {},
        )


def entry_for_hass(hass: HomeAssistant, *, loaded: bool) -> MockConfigEntry:
    """Return an added entry for the domain in *loaded* state.

    Entry setup is patched away suite-wide, so nothing is dialled either way.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=MINISERVER_SERIAL,
        data={CONF_HOST: "192.0.2.10", CONF_USERNAME: FAKE_USER, CONF_PASSWORD: FAKE_PASSWORD},
        state=ConfigEntryState.LOADED if loaded else ConfigEntryState.NOT_LOADED,
    )
    entry.add_to_hass(hass)
    return entry


def ensure_handler_registered() -> None:
    """Make Home Assistant's public entry properties consult our flow class.

    ``entry.supports_options`` and ``entry.supported_subentry_types`` read
    ``config_entries.HANDLERS``, which the class definition fills at import.
    Importing the flow module here guarantees that happened, so the assertions
    cannot pass vacuously on an empty handler registry. The custom build
    registers the takeover subclass of the same flow; core registers the flow
    itself — either inherits the hooks under test unchanged.
    """
    base = flow_module().LoxoneConfigFlow
    handler = config_entries.HANDLERS.get(DOMAIN)
    assert handler is not None
    assert issubclass(handler, base)


async def test_no_options_flow_means_the_entry_offers_no_options(hass: HomeAssistant) -> None:
    """No feature brings an options flow: Home Assistant's public answer is "no options"."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=None)("options_flow"):
        assert entry.supports_options is False


async def test_an_options_flow_from_a_feature_is_offered(hass: HomeAssistant) -> None:
    """A feature registers a factory: the entry reports options support."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=SyntheticSubentryFlow)("options_flow"):
        assert entry.supports_options is True


async def test_no_options_flow_factory_raises_unknown_handler(hass: HomeAssistant) -> None:
    """Options requested with no factory behind them: the flow is refused, not half-built.

    ``async_get_options_flow`` itself has no public route; the options
    manager's ``async_init`` is the public call that reaches it. The
    supports-options test above already proves the UI would not ask.
    """
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=None)("options_flow"), pytest.raises(UnknownHandler):
        await hass.config_entries.options.async_init(entry.entry_id)


class SyntheticOptionsFlow(OptionsFlow):
    """An options flow standing in for a feature's (rule 2: invented)."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_abort(reason="synthetic")


async def test_an_options_flow_factory_builds_the_flow(hass: HomeAssistant) -> None:
    """A feature's factory is called through the options manager: the flow runs.

    Covers ``async_get_options_flow`` returning the built flow, the other
    side of the ``UnknownHandler`` refusal above, through the same public call.
    """
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(options_flow=SyntheticOptionsFlow)("options_flow"):
        result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "synthetic"


async def test_an_unloaded_entry_offers_no_subentry_types(hass: HomeAssistant) -> None:
    """A not-loaded entry offers nothing, both in this checkout and in PR 1's export."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=False)
    assert entry.supported_subentry_types == {}


async def test_a_subentry_type_from_a_feature_is_offered(hass: HomeAssistant) -> None:
    """A feature's subentry type shows up as Home Assistant reports it (reconfigure-aware)."""
    ensure_handler_registered()
    entry = entry_for_hass(hass, loaded=True)
    with FeatureHooks(subentry_types={"synthetic": SyntheticSubentryFlow})("subentry_types"):
        assert entry.supported_subentry_types == {"synthetic": {"supports_reconfigure": False}}
