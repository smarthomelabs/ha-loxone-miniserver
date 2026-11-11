"""The config flow: user, DHCP discovery, reauth and reconfigure (WP-B.4).

Every path that writes an entry first **connects and authenticates** through
``aioloxone`` (R7 ``test-before-configure``) in
:meth:`LoxoneConfigFlow._async_validate`, reads the serial from the API-key
probe and claims it as the unique id in :meth:`LoxoneConfigFlow._async_claim_serial`
(``foundation.md`` §1.2: the probe's ``snr``, stored verbatim; R7
``unique-config-entry``). Comparisons of serial spellings go through the one
normaliser in :mod:`.serial`.

The validation login earns a token; the flow stores it with the entry
(``storage-layout.md`` §1's integration-owned keys, the library's
``TokenData.to_mapping()``), so the entry's first setup re-uses it instead of
leaving a second, untracked token on the Miniserver for weeks (owner decision
D7: permission 4, revoked only on removal, aioloxone ``auth.md`` §4.8). Reauth
and reconfigure replace the token keys **as a set**: the old token never
survives in ``entry.data``.

Extension points: :class:`~.takeover.flow.TakeoverFlowMixin` (WP-C.2) turns
the user step into a menu; :meth:`LoxoneConfigFlow._async_reconfigure_serial_changed`
is the "Miniserver replaced" seam (WP-C.4); options live in
:mod:`.options_flow`, subentries in :mod:`.subentry_flow`; the LoxLIVE prefill
goes through :mod:`.loxlive`.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from ipaddress import ip_address
from typing import TYPE_CHECKING, Any, Final, cast, override

import probatio
from aioloxone import (
    LoxoneAuthError,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneInvalidCredentialsError,
    LoxoneUnsupportedError,
    LoxoneUserBlockedError,
    LoxoneUserDisabledError,
)
from aioloxone.transport import DialTarget, HttpApi, MiniserverClient
from homeassistant import data_entry_flow
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import loxlive, subentry_flow
from .const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_USERNAME,
    CONF_VERIFY_SSL,
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DEFAULT_PORT,
    DEFAULT_SSL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from .devices import miniserver_url
from .entry import FIRMWARE_BELOW_FLOOR
from .options_flow import LoxoneOptionsFlow
from .runtime import auth_failure_ledger
from .serial import same_serial
from .takeover.flow import TakeoverFlowMixin

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.structure import Structure
    from aioloxone.transport import AuthFailureLedger
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

_LOGGER = logging.getLogger(__name__)

#: The port the DHCP step probes: a DHCP advertisement carries an address, not
#: a port, and the Miniserver's web server listens on plain HTTP 80 by default.
DHCP_PROBE_PORT: Final = 80

#: The library's reason word for an API-key probe answer it cannot use
#: (aioloxone ``transport.md`` §2.7): a missing or empty ``snr`` lands here, and
#: so does a missing ``version``. The flow cannot tell the two apart and decides
#: identity up front, so either is the ``no_serial`` abort.
PROBE_UNPARSABLE: Final = "probe-reply-unparsable"

#: The abort for a Miniserver whose probe answer carries no usable serial.
NO_SERIAL: Final = "no_serial"

#: Authentication refusals, the specific classes before their parent.
_AUTH_ERROR_KEYS: Final[tuple[tuple[type[LoxoneError], str], ...]] = (
    (LoxoneInvalidCredentialsError, "invalid_auth"),
    (LoxoneUserBlockedError, "user_blocked"),
    (LoxoneUserDisabledError, "user_disabled"),
    (LoxoneAuthError, "invalid_auth"),
)

_PORT = NumberSelector(NumberSelectorConfig(min=1, max=65535, step=1, mode=NumberSelectorMode.BOX))
_TEXT = TextSelector()
_USERNAME = TextSelector(TextSelectorConfig(autocomplete="username"))
_PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password"))


@dataclass(frozen=True, slots=True, kw_only=True)
class ValidatedMiniserver:
    """What a successful validation login learned.

    Attributes:
        serial: The probe's ``snr``, verbatim (personal data: never logged).
        name: ``msInfo.msName``, the entry title, when the structure has one.
        token: The token the login earned, as ``TokenData.to_mapping()``.
    """

    serial: str
    name: str | None
    token: Mapping[str, Any] = field(default_factory=dict)


class LoxoneConfigFlow(TakeoverFlowMixin, ConfigFlow, domain=DOMAIN):
    """Set up a Miniserver: connect, authenticate, claim its serial."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    def __init__(self) -> None:
        """Start with nothing discovered."""
        self._discovered_host = ""

    @staticmethod
    @callback
    @override
    def async_get_options_flow(config_entry: ConfigEntry) -> LoxoneOptionsFlow:
        """Return the options flow (``options_flow.py``)."""
        return LoxoneOptionsFlow()

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        """Delegate to ``subentry_flow.py`` (WP-B.27 adds ``value_link`` there)."""
        return subentry_flow.async_get_supported_subentry_types(config_entry)

    # ---------------------------------------------------------------------------- user

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the Miniserver, or offer the takeover first while WP-C.2 says there is one."""
        if user_input is None and self._takeover_available():
            return self.async_show_menu(step_id="user", menu_options=["setup", "takeover_select"])
        return await self._async_connection_form("user", user_input)

    async def async_step_setup(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the connection form, reached from the user menu while a takeover is offered."""
        return await self._async_connection_form("setup", user_input)

    async def _async_connection_form(self, step_id: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        """Show the connection form; on submit validate, claim the serial and create the entry."""
        errors: dict[str, str] = {}
        defaults: Mapping[str, Any]
        if user_input is not None:
            data = {**_connection_data(user_input), **_credentials(user_input)}
            validated, errors = await self._async_validate(data)
            if validated is not None:
                await self._async_claim_serial(validated.serial)
                return self._create_entry(data, validated)
            defaults = user_input
        else:
            defaults = await _async_loxlive_defaults()
        schema = probatio.Schema({**_connection_schema(defaults), **_credentials_schema(defaults)})
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)

    # ---------------------------------------------------------------------------- dhcp

    @override
    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """Handle a device with the Loxone OUI ``50:4F:94`` taking an address (matcher ``504F94*``).

        A configured Miniserver is recognised by its MAC, which is its serial in
        another spelling [O R4 §2.2], and only gets its address updated. Anything
        else is probed with ``GET /jdev/cfg/apiKey`` first: other Loxone devices
        share the OUI (Intercom, Audioserver) [I R2 §2.5, ``LC-I.B4-1``] and do
        not answer it the way a Miniserver does.
        """
        ip = discovery_info.ip
        if (known := self._entry_with_serial(discovery_info.macaddress)) is not None:
            # Always aborts: the serial is configured (already_configured).
            await self._async_claim_serial(str(known.unique_id), updates=_host_updates(known, ip))
        try:
            probe, _ = await HttpApi(
                async_get_clientsession(self.hass),
                DialTarget(scheme="http", host=ip, port=DHCP_PROBE_PORT),
                ssl=False,
                sleep=asyncio.sleep,
                tries=1,
            ).probe_api_key()
        except LoxoneError:
            return self.async_abort(reason="not_loxone_miniserver")
        known = self._entry_with_serial(probe.serial)
        await self._async_claim_serial(
            probe.serial if known is None else str(known.unique_id),
            updates=None if known is None else _host_updates(known, ip),
        )
        self._discovered_host = ip
        # Host and serial only: the Miniserver's name needs an authenticated structure read.
        self.context["title_placeholders"] = {"host": ip, "serial": probe.serial}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask only for the credentials of the discovered Miniserver."""
        host = self._discovered_host
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_HOST: host, CONF_PORT: DHCP_PROBE_PORT, CONF_SSL: False, **_credentials(user_input)}
            validated, errors = await self._async_validate(data)
            if validated is not None:
                await self._async_claim_serial(validated.serial)
                return self._create_entry(data, validated)
        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=probatio.Schema(_credentials_schema(user_input or {})),
            errors=errors,
            description_placeholders={"host": host},
        )

    # -------------------------------------------------------------------------- reauth

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:  # noqa: ARG002 - read through _get_reauth_entry
        """Ask for the password again: the Miniserver refused the stored credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Password-only form; success replaces the password and the token, then reloads."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**_without_token(entry.data), CONF_PASSWORD: str(user_input[CONF_PASSWORD])}
            validated, errors = await self._async_validate(data, ledger=auth_failure_ledger(self.hass, entry.entry_id))
            if validated is not None:
                await self._async_claim_serial(validated.serial)
                return self.async_update_reload_and_abort(entry, data={**data, **validated.token})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema({probatio.Required(CONF_PASSWORD): _PASSWORD}),
            errors=errors,
            description_placeholders={CONF_USERNAME: str(entry.data.get(CONF_USERNAME, ""))},
        )

    # --------------------------------------------------------------------- reconfigure

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change host, port and TLS of an entry; the Miniserver behind them must be the same."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            kept = {key: value for key, value in _without_token(entry.data).items() if key != CONF_VERIFY_SSL}
            data = {**kept, **_connection_data(user_input)}
            validated, errors = await self._async_validate(data, ledger=auth_failure_ledger(self.hass, entry.entry_id))
            if validated is not None:
                if not same_serial(validated.serial, entry.unique_id) and (
                    replaced := await self._async_reconfigure_serial_changed(entry, validated)
                ):
                    return replaced
                await self._async_claim_serial(validated.serial)
                return self.async_update_reload_and_abort(entry, data={**data, **validated.token})
        defaults = user_input if user_input is not None else entry.data
        return self.async_show_form(
            step_id="reconfigure", data_schema=probatio.Schema(_connection_schema(defaults)), errors=errors
        )

    async def _async_reconfigure_serial_changed(
        self,
        entry: ConfigEntry,  # noqa: ARG002 - WP-C.4 reads it
        validated: ValidatedMiniserver,  # noqa: ARG002 - WP-C.4 reads it
    ) -> ConfigFlowResult | None:
        """Handle another serial answering at the new address: the "Miniserver replaced" seam (WP-C.4).

        ``None`` (today) lets the standard ``unique_id_mismatch`` abort run.
        WP-C.4 returns its own step here — ``storage-layout.md`` §4: replace the
        entry, never re-key an id.
        """
        return None

    # ------------------------------------------------------------------------- helpers

    def _entry_with_serial(self, serial: str) -> ConfigEntry | None:
        """Return this domain's entry whose unique id names *serial* in any spelling (:mod:`.serial`)."""
        for entry in self._async_current_entries(include_ignore=True):
            if same_serial(entry.unique_id, serial):
                return entry
        return None

    async def _async_claim_serial(self, serial: str, *, updates: dict[str, Any] | None = None) -> None:
        """Make *serial* the flow's unique id and abort on a conflict — the one place it is set.

        A user or discovery flow aborts ``already_configured`` for a known
        serial (with *updates* written to that entry first); a reauth or
        reconfigure flow aborts ``unique_id_mismatch`` when the serial is not
        the entry's own. A stored unique id is never re-spelt: a serial that
        names the flow's entry in another spelling is claimed in the stored one.
        """
        if self.source in (SOURCE_REAUTH, SOURCE_RECONFIGURE):
            entry = self._get_reauth_entry() if self.source == SOURCE_REAUTH else self._get_reconfigure_entry()
            stored = entry.unique_id
            await self.async_set_unique_id(stored if same_serial(stored, serial) else serial, raise_on_progress=False)
            self._abort_if_unique_id_mismatch()
            return
        await self.async_set_unique_id(serial)
        self._abort_if_unique_id_configured(updates=updates)

    async def _async_validate(
        self, data: Mapping[str, Any], *, ledger: AuthFailureLedger | None = None
    ) -> tuple[ValidatedMiniserver | None, dict[str, str]]:
        """Connect and authenticate with *data*; return what was learned, or the flow's error.

        Library errors map specific class before parent (aioloxone
        ``docs/contract.md`` §Errors); only an unexpected exception is logged.
        An API-key probe answer without a usable serial aborts ``no_serial``.
        *ledger* is the entry's 401 ledger for a flow on an existing entry
        (``runtime.py``), so a success there also clears the entry's window.
        """
        try:
            url = str(miniserver_url(data))
        except ValueError:
            return None, {"base": "invalid_host"}
        session = MiniserverClient(
            async_get_clientsession(self.hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL))),
            url,
            user=str(data[CONF_USERNAME]),
            password=str(data[CONF_PASSWORD]),
            ssl=None if data.get(CONF_SSL, DEFAULT_SSL) else False,
            auth_failures=ledger,
        )
        try:
            await session.connect()
            probe = session.probe
            token = session.token
            name = cast("Structure", session.structure).ms_info.ms_name
        except LoxoneError as err:
            if isinstance(err, LoxoneConnectionError) and err.reason == PROBE_UNPARSABLE:
                raise AbortFlow(NO_SERIAL) from err
            return None, {"base": _library_error_key(err)}
        except Exception:
            _LOGGER.exception("Unexpected error while validating the Miniserver connection")
            return None, {"base": "unknown"}
        finally:
            await session.close()
        if probe is None:  # pragma: no cover - connect() returned, so the pass's probe is set
            raise AbortFlow(NO_SERIAL)
        mapping = token.to_mapping() if token is not None else {}
        return ValidatedMiniserver(serial=probe.serial, name=name, token=mapping), {}

    def _create_entry(self, data: Mapping[str, Any], validated: ValidatedMiniserver) -> ConfigFlowResult:
        """Create the entry: the Miniserver's own name as the title, the earned token with the data."""
        return self.async_create_entry(title=validated.name or str(data[CONF_HOST]), data={**data, **validated.token})


async def _async_loxlive_defaults() -> dict[str, Any]:
    """Prefill host and port from a LoxLIVE answer, when one arrives (the :mod:`.loxlive` seam)."""
    found = await loxlive.async_discover(loxlive.DISCOVERY_TIMEOUT)
    if found is None:
        return {}
    return {CONF_HOST: found.ip, CONF_PORT: found.port}


def _connection_schema(defaults: Mapping[str, Any]) -> dict[Any, Any]:
    """Host, port and the TLS choice; ``verify_ssl`` is shown only while TLS is on.

    "While it is hidden, it is not required and its value is not saved" [D — HA
    contributors.home-assistant.io/blog/2026/10/21/form-fields-visible/]. Never
    infer TLS from the port: 443 may serve plain HTTP [O R4 §2.1].
    """
    return {
        probatio.Required(CONF_HOST, default=defaults.get(CONF_HOST, probatio.UNDEFINED)): _TEXT,
        probatio.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): _PORT,
        probatio.Required(CONF_SSL, default=defaults.get(CONF_SSL, DEFAULT_SSL)): BooleanSelector(),
        data_entry_flow.Required(
            CONF_VERIFY_SSL,
            default=defaults.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL),
            visible={"field": CONF_SSL, "value": True},
        ): BooleanSelector(),
    }


def _credentials_schema(defaults: Mapping[str, Any]) -> dict[Any, Any]:
    """Username and password; the username is case-sensitive [O R4 §2.1]."""
    return {
        probatio.Required(CONF_USERNAME, default=defaults.get(CONF_USERNAME, probatio.UNDEFINED)): _USERNAME,
        probatio.Required(CONF_PASSWORD): _PASSWORD,
    }


def _connection_data(user_input: Mapping[str, Any]) -> dict[str, Any]:
    """Return the connection keys to store: ``verify_ssl`` only while TLS is on (a hidden field is not saved)."""
    data: dict[str, Any] = {
        CONF_HOST: str(user_input[CONF_HOST]).strip(),
        CONF_PORT: int(user_input[CONF_PORT]),
        CONF_SSL: bool(user_input[CONF_SSL]),
    }
    if data[CONF_SSL]:
        data[CONF_VERIFY_SSL] = bool(user_input[CONF_VERIFY_SSL])
    return data


def _credentials(user_input: Mapping[str, Any]) -> dict[str, Any]:
    """Return the credential keys of a submitted form, the username verbatim (case-sensitive)."""
    return {CONF_USERNAME: str(user_input[CONF_USERNAME]), CONF_PASSWORD: str(user_input[CONF_PASSWORD])}


def _without_token(data: Mapping[str, Any]) -> dict[str, Any]:
    """Return *data* without the integration-owned token keys (``storage-layout.md`` §1)."""
    return {key: value for key, value in data.items() if key not in TOKEN_DATA_KEYS}


def _library_error_key(err: LoxoneError) -> str:
    """Return the flow error for a library refusal, the specific class before its parent (contract §Errors).

    An unusable address is the configuration-class refusal ``url-*``
    (aioloxone ``transport.md`` §2.1); a firmware below the library's floor is
    an answer the user can act on, not a connection problem.
    """
    for kind, key in _AUTH_ERROR_KEYS:
        if isinstance(err, kind):
            return key
    if isinstance(err, LoxoneConnectionError) and (err.reason or "").startswith("url-"):
        return "invalid_host"
    if isinstance(err, LoxoneUnsupportedError) and err.reason == FIRMWARE_BELOW_FLOOR:
        return "firmware_unsupported"
    return "cannot_connect"


def _host_updates(entry: ConfigEntry, ip: str) -> dict[str, Any] | None:
    """Return the host update a DHCP advertisement may write to *entry*, or ``None``.

    The advertised IP replaces a stored host only when that host is itself an
    IP. A host name — the dynamic-DNS name a TLS entry needs for its
    certificate (aioloxone ``transport.md`` §2.4), or any name the owner chose —
    is never overwritten with an address.
    """
    try:
        ip_address(str(entry.data.get(CONF_HOST)))
    except ValueError:
        return None
    return {CONF_HOST: ip}
