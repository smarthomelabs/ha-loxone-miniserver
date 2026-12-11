"""The config flow: one step per way in, each validated before it writes (WP-B.4).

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
D7: permission 4, revoked only on removal, aioloxone ``auth.md`` §4.8).

Extension points: the custom build's own ``config_flow.py`` (custom overlay,
WP-P.20) subclasses :class:`LoxoneConfigFlow` with the takeover steps and turns
the user step into a menu; a different serial aborts (D-3; the replacement is
the :minmod:`.replaced` repair); options live in
:mod:`.options_flow`, subentries in :mod:`.subentry_flow`; both join through
:mod:`.features` (WP-P.21r), so this module imports neither. The user form
opens empty: a LoxLIVE broadcast prefill waits until the library's probe runs
on the event loop (``create_datagram_endpoint``) instead of a worker thread
(audit P.2 M-4, plan row P.12).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from ipaddress import ip_address
from typing import TYPE_CHECKING, Any, Final, override

import probatio
from aioloxone import (
    LoxoneAuthError,
    LoxoneConnectionError,
    LoxoneError,
    LoxoneInvalidCredentialsError,
    LoxoneUnsupportedError,
    LoxoneUserBlockedError,
    LoxoneUserDisabledError,
    MiniserverClient,
    probe,
)
from aioloxone.structure import MINIMUM_SUPPORTED_FIRMWARE
from aioloxone.transport import DialTarget, HttpApi
from homeassistant import data_entry_flow
from homeassistant.config_entries import (
    SOURCE_INTEGRATION_DISCOVERY,
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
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

from . import features  # feature: features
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
from .runtime import auth_failure_ledger
from .serial import same_serial

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone import AuthFailureLedger
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

    from .runtime import LoxoneConfigEntry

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

#: Sources that win over a pending card for the same Miniserver instead of
#: yielding ``already_in_progress``: a typed form, an open bridge takeover
#: card is the user's deliberate act, and creating the entry ends that card
#: (WP-C.4 review r2, finding N5). A second discovery card of the same kind
#: still de-duplicates on its own unique id
#: (``core:homeassistant/helpers/discovery_flow.py:38-82``).
_SOURCES_WINNING_OVER_PROGRESS: Final = (SOURCE_USER, SOURCE_INTEGRATION_DISCOVERY)

#: Abort of a replace pass that found its serial claimed by a *different*
#: configured entry (the conflict the first pass could not have seen).
ALREADY_CONFIGURED: Final = "already_configured"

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
            raise data_entry_flow.UnknownHandler
        return factory()

    @classmethod
    @callback
    @override
    def async_supports_options_flow(cls, config_entry: ConfigEntry) -> bool:
        """Offer options only while a feature brings the options flow (Home Assistant asks this first)."""
        return features.options_flow() is not None

    @classmethod
    @callback
    @override
    def async_get_supported_subentry_types(cls, config_entry: ConfigEntry) -> dict[str, type[ConfigSubentryFlow]]:
        """Collect the types the features offer (``subentry_flow.py`` adds ``value_link``, WP-B.27)."""
        return features.subentry_types(config_entry)

    # ---------------------------------------------------------------------------- user

    @override
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the Miniserver's address and credentials."""
        return await self._async_connection_form("user", user_input)

    async def _async_connection_form(self, step_id: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        """Show the connection form; on submit validate, claim the serial and create the entry."""
        errors: dict[str, str] = {}
        defaults: Mapping[str, Any]
        if user_input is not None:
            data = {**_connection_data(user_input), **_credentials(user_input)}
            validated, errors = await self._async_validate(data)
            if validated is not None:
                return self._create_entry(data, validated)
            defaults = user_input
        else:
            defaults = {}
        schema = probatio.Schema({**_connection_schema(defaults), **_credentials_schema(defaults)})
        return self.async_show_form(
            step_id=step_id, data_schema=schema, errors=errors, description_placeholders=_placeholders()
        )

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
        if self._entry_with_serial(discovery_info.macaddress) is not None:
            # Always aborts (already_configured), after the host update.
            await self._async_claim_serial(discovery_info.macaddress, discovered_host=ip)
        try:
            # One attempt, deliberately not the library's ``probe()``: that call
            # carries the §3.3 three-try budget, and an advertisement is cheap and
            # repeated, so a host that does not answer *now* is simply not the
            # Miniserver (P.8 review minor 3, accepted knowingly — a discovery
            # card that waits through two back-offs is worse than a second
            # advertisement). The result is the same ``ApiKeyInfo``.
            info, _ = await HttpApi(
                async_get_clientsession(self.hass),
                DialTarget(scheme="http", host=ip, port=DHCP_PROBE_PORT),
                ssl=False,
                sleep=asyncio.sleep,
                tries=1,
            ).probe_api_key()
        except LoxoneError:
            return self.async_abort(reason="not_loxone_miniserver")
        await self._async_claim_serial(info.serial, discovered_host=ip)
        self._discovered_host = ip
        # Host and serial only: the Miniserver's name needs an authenticated structure read.
        self.context["title_placeholders"] = {"host": ip, "serial": info.serial}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask only for the credentials of the discovered Miniserver."""
        host = self._discovered_host
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {CONF_HOST: host, CONF_PORT: DHCP_PROBE_PORT, CONF_SSL: False, **_credentials(user_input)}
            validated, errors = await self._async_validate(data)
            if validated is not None:
                return self._create_entry(data, validated)
        return self.async_show_form(
            step_id="discovery_confirm",
            data_schema=probatio.Schema(_credentials_schema(user_input or {})),
            errors=errors,
            description_placeholders=_placeholders(host=host),
        )

    # -------------------------------------------------------------------------- reauth

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:  # noqa: ARG002 - read through _get_reauth_entry
        """Ask for the password again: the Miniserver refused the stored credentials."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Password-only form; success replaces the password and the token, then reloads.

        The token keys are replaced **as a set**: the old token never survives
        in ``entry.data``.
        """
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**_without_token(entry.data), CONF_PASSWORD: str(user_input[CONF_PASSWORD])}
            validated, errors = await self._async_validate(data, ledger=auth_failure_ledger(self.hass, entry.entry_id))
            if validated is not None:
                return self.async_update_reload_and_abort(entry, data={**data, **validated.token})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema({probatio.Required(CONF_PASSWORD): _PASSWORD}),
            errors=errors,
            description_placeholders=_placeholders(**{CONF_USERNAME: str(entry.data.get(CONF_USERNAME, ""))}),
        )

    # --------------------------------------------------------------------- reconfigure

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
                return self.async_update_reload_and_abort(entry, data={**data, **validated.token})
        defaults = user_input if user_input is not None else entry.data
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=probatio.Schema(_connection_schema(defaults)),
            errors=errors,
            description_placeholders=_placeholders(),
        )

    # ------------------------------------------------------------------------- helpers

    def _entry_with_serial(self, serial: str) -> ConfigEntry | None:
        """Return this domain's entry whose unique id names *serial* in any spelling (:mod:`.serial`)."""
        for entry in self._async_current_entries(include_ignore=True):
            if same_serial(entry.unique_id, serial):
                return entry
        return None

    async def _async_claim_serial(self, serial: str, *, discovered_host: str | None = None) -> None:
        """Make *serial* the flow's unique id and abort on a conflict — the one place it is set.

        A stored unique id is never re-spelt: a serial that names a configured
        entry in another spelling (:mod:`.serial`) is claimed in the stored one,
        and a user or discovery flow then aborts ``already_configured`` for a
        known serial.
        """
        # A flow started from an existing entry aborts ``unique_id_mismatch``
        # when the serial is not its entry's own (D-3: the replacement is the
        # ``miniserver_replaced`` repair, not this flow). One branch per source
        # so each ships with the step that starts it.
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
        # A manual add or the bridge's takeover card wins over a pending
        # discovery card for the same Miniserver: creating the entry ends that
        # card, so the user's typed form or open takeover is not lost (R8 §2.6
        # raises the bridge card precisely while a discovery card may stand).
        await self.async_set_unique_id(
            serial if known is None else known.unique_id,
            raise_on_progress=self.source not in _SOURCES_WINNING_OVER_PROGRESS,
        )
        # The abort of a known Miniserver carries the address the probe found
        # into its entry where the stored host is an address.
        if known is not None and discovered_host:  # feature: async_step_dhcp
            self._abort_if_unique_id_configured(updates=_host_updates(known, discovered_host))
        self._abort_if_unique_id_configured()

    async def _async_validate(
        self, data: Mapping[str, Any], *, ledger: AuthFailureLedger | None = None
    ) -> tuple[ValidatedMiniserver | None, dict[str, str]]:
        """Identify the Miniserver, then connect and authenticate; return what was learned, or the error.

        **Identity before login.** A login earns a token valid for weeks
        (permission 4, D7) that only the entry's removal may revoke (aioloxone
        ``auth.md`` §4.8). So the API-key probe runs first (no credentials, and
        the §3.3 three-try budget the transport gives every bootstrap GET) and
        its serial is checked — ``already_configured``,
        ``unique_id_mismatch`` or the C.4 seam end the flow **before** any
        token exists. Only then does ``connect()`` log in; its own probe serial
        is checked again, against a different device answering in between.

        Library errors map specific class before parent (aioloxone
        ``docs/contract.md`` §Errors); only an unexpected exception is logged.
        A probe answer without a usable serial aborts ``no_serial``. *ledger* is
        the entry's 401 ledger for a flow on an existing entry (``runtime.py``),
        so a success there also clears the entry's window.
        """
        try:
            url = str(miniserver_url(data))
        except ValueError:
            return None, {"base": "invalid_host"}
        use_tls = bool(data.get(CONF_SSL, DEFAULT_SSL))
        http = async_get_clientsession(self.hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))
        session: MiniserverClient | None = None
        try:
            # One validation, one broad catch (minor m6): every failure of the
            # probe or the authenticated session is mapped (and the unexpected
            # logged) by _flow_error; a serial conflict is an abort, not an error.
            # The library's one-call probe parses the URL and dials it: no
            # ``parse_url``, no ``DialTarget``, no ``HttpApi`` here (aioloxone
            # 0.2.0). ``ssl`` is the entry's own choice: ``False`` for plain,
            # ``None`` for "the scheme decides", which is TLS for an ``https``
            # URL — the same target this step dialled before.
            info = await probe(http, url, ssl=False if not use_tls else None)
            # Identity before login; a flow on an existing entry whose stored
            # unique id is a different Miniserver aborts unique_id_mismatch right here (D-3).
            await self._async_claim_serial(info.serial)
            session = MiniserverClient(
                http,
                url,
                user=str(data[CONF_USERNAME]),
                password=str(data[CONF_PASSWORD]),
                ssl=None if use_tls else False,
                auth_failures=ledger,
            )
            await session.connect()
            logged_in = session.probe
            token = session.token
            # aioloxone 0.2.0 types ``structure`` as the structure layer's model,
            # so ``ms_info`` is on it: no cast, no protocol twin (P.8).
            name = session.structure.ms_info.ms_name
        except AbortFlow:
            raise
        except Exception as err:  # noqa: BLE001 - mapped (and the unexpected logged) by _flow_error
            return None, {"base": _flow_error(err)}
        finally:
            if session is not None:
                await session.close()
        if logged_in is None:  # pragma: no cover - connect() returned, so the pass's probe is set
            raise AbortFlow(NO_SERIAL)
        await self._async_claim_serial(logged_in.serial)
        mapping = token.to_mapping() if token is not None else {}
        return ValidatedMiniserver(serial=logged_in.serial, name=name, token=mapping), {}

    def _create_entry(self, data: Mapping[str, Any], validated: ValidatedMiniserver) -> ConfigFlowResult:
        """Create the entry: the Miniserver's own name as the title, the earned token with the data."""
        return self.async_create_entry(title=validated.name or str(data[CONF_HOST]), data={**data, **validated.token})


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


def _flow_error(err: Exception) -> str:
    """Return the flow error for an exception of a validation; log only the unexpected one.

    Raises:
        AbortFlow: ``no_serial`` — the probe answer carries no usable serial.
    """
    if not isinstance(err, LoxoneError):
        _LOGGER.exception("Unexpected error while validating the Miniserver connection")
        return "unknown"
    if isinstance(err, LoxoneConnectionError) and err.reason == PROBE_UNPARSABLE:
        raise AbortFlow(NO_SERIAL) from err
    return _library_error_key(err)


def _placeholders(**extra: str) -> dict[str, str]:
    """Return a form's description placeholders: the firmware floor (from the library) plus *extra*."""
    return {"minimum_firmware": ".".join(str(part) for part in MINIMUM_SUPPORTED_FIRMWARE), **extra}


def _library_error_key(err: LoxoneError) -> str:
    """Return the flow error for a library refusal, the specific class before its parent (contract §Errors).

    A firmware below the library's floor is an answer the user can act on, not
    a connection problem. (An unusable host never reaches the library: the
    address is built by :func:`~.devices.miniserver_url` first, whose refusal is
    ``invalid_host``.)
    """
    for kind, key in _AUTH_ERROR_KEYS:
        if isinstance(err, kind):
            return key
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
