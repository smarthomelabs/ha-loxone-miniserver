"""Configure and authenticate a Loxone Miniserver."""

import logging
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from ipaddress import ip_address
from typing import TYPE_CHECKING, Any, Final, cast, override

import probatio
from aioloxone import (
    ErrorReason,
    LoxoneAuthError,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneInvalidCredentialsError,
    LoxoneUnsupportedError,
    LoxoneUserBlockedError,
    LoxoneUserDisabledError,
    MiniserverClient,
)
from aioloxone.structure import MINIMUM_SUPPORTED_FIRMWARE
from homeassistant.config_entries import (
    SOURCE_INTEGRATION_DISCOVERY,
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_SSL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow, Required, UnknownHandler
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

from . import features  # feature: features
from .const import (
    CONFIG_ENTRY_MINOR_VERSION,
    CONFIG_ENTRY_VERSION,
    DEFAULT_PORT,
    DEFAULT_SSL,
    DEFAULT_VERIFY_SSL,
    DOMAIN,
    TOKEN_DATA_KEYS,
)
from .devices import miniserver_url
from .entry import async_discard_token, probe, schedule_token_cleanup
from .runtime import auth_failure_ledger
from .serial import same_serial

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone import ApiKeyInfo, AuthFailureLedger
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: The port the DHCP step probes: a DHCP advertisement carries an address, not
#: a port, and the Miniserver's web server listens on plain HTTP 80 by default.
DHCP_PROBE_PORT: Final = 80

NO_SERIAL: Final = "no_serial"

#: These sources can set a unique ID while another flow for the same Miniserver is in progress.
_SOURCES_WINNING_OVER_PROGRESS: Final = (
    SOURCE_USER,
    SOURCE_INTEGRATION_DISCOVERY,  # feature: extension
)
_FIRMWARE_PLACEHOLDER: Final = {
    "minimum_firmware": ".".join(str(part) for part in MINIMUM_SUPPORTED_FIRMWARE),
}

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
    """Store the identity and connection details verified during login."""

    serial: str
    name: str | None
    token: Mapping[str, Any] = field(default_factory=dict)


class LoxoneConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up a Miniserver: connect, authenticate, claim its serial."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    def __init__(self) -> None:
        """Start with nothing discovered."""
        self._discovered_host = ""

    @staticmethod
    @callback
    @override
    def async_get_options_flow(config_entry: LoxoneConfigEntry) -> OptionsFlow:
        """Return the options flow a feature brings (``options_flow.py`` joins through ``features.py``)."""
        factory = features.options_flow()
        if factory is None:
            raise UnknownHandler
        return factory()

    @classmethod
    @callback
    @override
    def async_supports_options_flow(cls, config_entry: LoxoneConfigEntry) -> bool:
        """Offer options only while a feature brings the options flow (Home Assistant asks this first)."""
        return features.options_flow() is not None

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(cls, config_entry: LoxoneConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        """Collect the types the features offer (``subentry_flow.py`` adds ``value_link``, WP-B.27)."""
        return features.subentry_types(config_entry)

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the Miniserver's address and credentials."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**_connection_data(user_input), **_credentials(user_input)}
            validated, errors = await self._async_validate(data)
            if validated is not None:
                return self._create_entry(data, validated)
        schema = probatio.Schema({**_connection_schema(), **_credentials_schema()})
        suggested = {key: value for key, value in (user_input or {}).items() if key != CONF_PASSWORD}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, suggested),
            errors=errors,
            description_placeholders=_FIRMWARE_PLACEHOLDER.copy(),
        )

    @override
    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """Use a DHCP advertisement only as a hint, never as proof of identity."""
        ip = discovery_info.ip
        serial = discovery_info.macaddress
        known = self._entry_with_serial(serial)
        try:
            if known is None:
                serial = (await self._async_probe_address(ip, {})).serial
                known = self._entry_with_serial(serial)
            if known is not None and _host_updates(known, ip) is not None:
                # A discovery on the default port cannot validate a different transport.
                settings = known.data
                candidate = await self._async_probe_address(ip, settings)
                if settings is not known.data or not same_serial(serial, candidate.serial):
                    return self.async_abort(reason="not_loxone_miniserver")
        except LoxoneError:
            return self.async_abort(reason="not_loxone_miniserver")
        await self._async_claim_serial(serial, discovered_host=ip)
        self._discovered_host = ip
        self.context["title_placeholders"] = {"host": ip, "serial": serial}
        return await self.async_step_discovery_confirm()

    async def _async_probe_address(  # feature: async_step_dhcp
        self, ip: str, data: Mapping[str, Any]
    ) -> ApiKeyInfo:
        """Probe once with the configured transport, without credentials."""
        url = miniserver_url({CONF_PORT: DHCP_PROBE_PORT, **data, CONF_HOST: ip})
        http = async_get_clientsession(self.hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))
        return await probe(http, str(url), ssl=None if data.get(CONF_SSL, DEFAULT_SSL) else False, discovery=True)

    async def async_step_discovery_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask only for the credentials of the discovered Miniserver."""
        host = self._discovered_host
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_HOST: host, CONF_PORT: DHCP_PROBE_PORT, CONF_SSL: False, **_credentials(user_input)}
            validated, errors = await self._async_validate(data, expected_serial=self.unique_id)
            if validated is not None:
                return self._create_entry(data, validated)
        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(_credentials_schema()),
                {CONF_USERNAME: user_input[CONF_USERNAME]} if user_input is not None else None,
            ),
            errors=errors,
            description_placeholders=_FIRMWARE_PLACEHOLDER | {"host": host},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:  # noqa: ARG002 - read through _get_reauth_entry
        """Ask for the password again: the Miniserver refused the stored credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Verify the new password, update the credentials, and reload the entry."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**_without_token(entry.data), CONF_PASSWORD: user_input[CONF_PASSWORD]}
            validated, errors = await self._async_validate(data, ledger=auth_failure_ledger(self.hass, entry.entry_id))
            if validated is not None:
                return self._update_login(entry, {**data, **validated.token})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema({Required(CONF_PASSWORD): _PASSWORD}),
            errors=errors,
            description_placeholders=_FIRMWARE_PLACEHOLDER | {CONF_USERNAME: str(entry.data.get(CONF_USERNAME, ""))},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change host, port and TLS of an entry; another Miniserver answering aborts ``unique_id_mismatch``.

        Identity before login as always (:meth:`_async_claim_serial` runs on the
        probe's answer): the flow checks the serial **before** any login, so an
        abort issues no token (D-3, audit M1). A real hardware swap is not this
        flow's job: the entry then fails to load with the fixable
        ``miniserver_replaced`` repair (:mod:`.replaced`), which re-keys this
        entry to the new Miniserver and keeps the entity ids.
        """
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            kept = {key: value for key, value in _without_token(entry.data).items() if key != CONF_VERIFY_SSL}
            data = {**kept, **_connection_data(user_input)}
            validated, errors = await self._async_validate(data, ledger=auth_failure_ledger(self.hass, entry.entry_id))
            if validated is not None:
                return self._update_login(entry, {**data, **validated.token})
        schema = probatio.Schema(_connection_schema())
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or entry.data),
            errors=errors,
            description_placeholders=_FIRMWARE_PLACEHOLDER.copy(),
        )

    @callback
    def _update_login(self, entry: LoxoneConfigEntry, data: Mapping[str, Any]) -> ConfigFlowResult:
        """Commit the validated login before scheduling cleanup of the previous token."""
        previous = entry.data
        result = self.async_update_reload_and_abort(entry, data=data)
        schedule_token_cleanup(self.hass, entry, previous)
        return result

    def _entry_with_serial(self, serial: str) -> LoxoneConfigEntry | None:
        """Find the entry whose normalized unique ID matches the serial."""
        for entry in self._async_current_entries(include_ignore=True):
            if same_serial(entry.unique_id, serial):
                return entry
        return None

    async def _async_claim_serial(self, serial: str, *, discovered_host: str | None = None) -> None:
        """Claim the Miniserver serial or abort on a conflict."""
        if self.source == SOURCE_REAUTH:  # feature: async_step_reauth
            entry = self._get_reauth_entry()
            stored = entry.unique_id
            await self.async_set_unique_id(stored if same_serial(stored, serial) else serial, raise_on_progress=False)
            self._abort_if_unique_id_mismatch()
            return
        if self.source == SOURCE_RECONFIGURE:  # feature: async_step_reconfigure
            entry = self._get_reconfigure_entry()
            stored = entry.unique_id
            await self.async_set_unique_id(stored if same_serial(stored, serial) else serial, raise_on_progress=False)
            self._abort_if_unique_id_mismatch()
            return
        known = self._entry_with_serial(serial)
        unique_id = serial if known is None else known.unique_id
        if self.source not in _SOURCES_WINNING_OVER_PROGRESS:  # feature: _SOURCES_WINNING_OVER_PROGRESS
            await self.async_set_unique_id(unique_id)
            updates = _host_updates(known, discovered_host) if known is not None and discovered_host else None
            self._abort_if_unique_id_configured(updates=updates)
            return
        await self.async_set_unique_id(unique_id, raise_on_progress=False)
        self._abort_if_unique_id_configured()

    async def _async_validate(
        self,
        data: Mapping[str, Any],
        *,
        ledger: AuthFailureLedger | None = None,
        expected_serial: str | None = None,
        discard_token: bool = False,
    ) -> tuple[ValidatedMiniserver | None, dict[str, str]]:
        """Identify the Miniserver before authenticating and return the validated connection or error."""
        try:
            url = str(miniserver_url(data))
        except ValueError:
            return None, {"base": "invalid_host"}
        ssl = None if data.get(CONF_SSL, DEFAULT_SSL) else False
        http = async_get_clientsession(self.hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))
        async with AsyncExitStack() as cleanup:
            try:
                # With TLS enabled, use the URL scheme and the shared HTTP client's certificate settings.
                info = await probe(http, url, ssl=ssl)
                _require_identity(info.serial, expected_serial)
                await self._async_claim_serial(info.serial)
                session = MiniserverClient(
                    http,
                    url,
                    user=data[CONF_USERNAME],
                    password=data[CONF_PASSWORD],
                    ssl=ssl,
                    auth_failures=ledger,
                )
                cleanup.push_async_callback(session.close)
                await session.connect()
                # A successful connection sets the session's probe.
                logged_in = cast("ApiKeyInfo", session.probe)
                token = session.token
                if discard_token or not same_serial(logged_in.serial, info.serial):
                    cleanup.push_async_callback(async_discard_token, session)
                    token = None
                _require_identity(logged_in.serial, info.serial)
                name = session.structure.ms_info.ms_name
            except AbortFlow:
                raise
            except LoxoneError as err:
                if isinstance(err, LoxoneConnectionError) and err.reason == ErrorReason.PROBE_REPLY_UNPARSABLE:
                    raise AbortFlow(NO_SERIAL) from err
                return None, {"base": _library_error_key(err)}
            except Exception:
                _LOGGER.exception("Unexpected error while validating the Miniserver connection")
                return None, {"base": "unknown"}
        await self._async_claim_serial(logged_in.serial)
        mapping = token.to_mapping() if token is not None else {}
        return ValidatedMiniserver(serial=logged_in.serial, name=name, token=mapping), {}

    def _create_entry(self, data: Mapping[str, Any], validated: ValidatedMiniserver) -> ConfigFlowResult:
        """Create an entry with the Miniserver name and the token obtained during login."""
        return self.async_create_entry(title=validated.name or str(data[CONF_HOST]), data={**data, **validated.token})


def _require_identity(serial: str, expected: str | None) -> None:
    """Reject a changed responder before considering any duplicate or merge."""
    if expected is not None and not same_serial(serial, expected):
        reason = "unique_id_mismatch"
        raise AbortFlow(reason)


def _connection_schema() -> dict[Any, Any]:
    """Show certificate verification only when TLS is enabled."""
    return {
        Required(CONF_HOST): _TEXT,
        Required(CONF_PORT, default=DEFAULT_PORT): _PORT,
        Required(CONF_SSL, default=DEFAULT_SSL): BooleanSelector(),
        Required(
            CONF_VERIFY_SSL,
            default=DEFAULT_VERIFY_SSL,
            visible={"field": CONF_SSL, "value": True},
        ): BooleanSelector(),
    }


def _credentials_schema() -> dict[Any, Any]:
    """Ask for the case-sensitive username and the password."""
    return {
        Required(CONF_USERNAME): _USERNAME,
        Required(CONF_PASSWORD): _PASSWORD,
    }


def _connection_data(user_input: Mapping[str, Any]) -> dict[str, Any]:
    """Store certificate verification only when TLS is enabled."""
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
    return {CONF_USERNAME: user_input[CONF_USERNAME], CONF_PASSWORD: user_input[CONF_PASSWORD]}


def _without_token(data: Mapping[str, Any]) -> dict[str, Any]:
    """Return a copy of the entry data without the stored token fields."""
    return {key: value for key, value in data.items() if key not in TOKEN_DATA_KEYS}


def _flow_error(err: Exception) -> str:
    """Map validation exceptions to flow errors and log unexpected failures."""
    if not isinstance(err, LoxoneError):
        _LOGGER.exception("Unexpected error while validating the Miniserver connection")
        return "unknown"
    return _library_error_key(err)


def _library_error_key(err: LoxoneError) -> str:
    """Map library exceptions to form errors."""
    for kind, key in _AUTH_ERROR_KEYS:
        if isinstance(err, kind):
            return key
    if isinstance(err, LoxoneUnsupportedError) and err.reason == ErrorReason.FIRMWARE_BELOW_FLOOR:
        return "firmware_unsupported"
    return "cannot_connect"


def _host_updates(entry: LoxoneConfigEntry, ip: str) -> dict[str, Any] | None:
    """Return the host update a DHCP advertisement may write to *entry*, or ``None``.

    The advertised IP replaces a stored IP address. A named host, such as the
    dynamic DNS name used for a TLS certificate (aioloxone ``transport.md`` §2.4),
    keeps its configured name.
    """
    try:
        ip_address(str(entry.data.get(CONF_HOST)))
    except ValueError:
        return None
    return {CONF_HOST: ip}
