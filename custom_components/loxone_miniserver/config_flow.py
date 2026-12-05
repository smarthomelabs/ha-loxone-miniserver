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
from typing import TYPE_CHECKING, Any, Final, TypedDict, cast, override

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
from aioloxone.structure import MINIMUM_SUPPORTED_FIRMWARE
from aioloxone.transport import DialTarget, HttpApi, MiniserverClient, parse_url
from homeassistant import data_entry_flow
from homeassistant.config_entries import (
    SOURCE_INTEGRATION_DISCOVERY,
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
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
from homeassistant.helpers.storage import Store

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
from .devices import AREA_STORE_VERSION, area_store_key, miniserver_url
from .entry import FIRMWARE_BELOW_FLOOR
from .options_flow import LoxoneOptionsFlow
from .runtime import auth_failure_ledger
from .serial import same_serial
from .takeover import TAKEOVER_DATA_KEY
from .takeover.flow import TakeoverFlowMixin

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone.structure import Structure
    from aioloxone.transport import AuthFailureLedger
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

#: Source of the nested flow a confirmed "Miniserver replaced" step runs to
#: create the new entry: core forbids ``async_create_entry`` in a reconfigure
#: flow [D core, ``config_entries.py``, 2026.11.0 ``:3656-3660``], and a flow
#: cannot adopt its successor's source later.
SOURCE_REPLACE: Final = "replace"

#: Abort reason of the reconfigure flow whose replacement finished: the old
#: entry is gone, this flow has nothing left to update.
REPLACED: Final = "replaced"

#: Sources that win over a pending card for the same Miniserver instead of
#: yielding ``already_in_progress``: a typed form, an open bridge takeover
#: card or a confirmed "Miniserver replaced" is the user's deliberate act,
#: and creating the entry ends that card. A confirmed replacement must win
#: over the new box's own discovery card in particular, or the replace
#: aborts after having logged in and leaves that token on the new box
#: (WP-C.4 review r2, finding N5). A second discovery card of the same kind
#: still de-duplicates on its own unique id
#: (``core:homeassistant/helpers/discovery_flow.py:38-82``).
_SOURCES_WINNING_OVER_PROGRESS: Final = (SOURCE_USER, SOURCE_INTEGRATION_DISCOVERY, SOURCE_REPLACE)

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


class _ReplacePlan(TypedDict):
    """The confirmed replacement the reconfigure step hands to the nested replace flow.

    Attributes:
        replaced_entry_id: The entry of the Miniserver that is gone; removed
            in :meth:`LoxoneConfigFlow.async_on_create_entry` once the new one
            exists.
        title: The title the owner knows the entry by; carried verbatim.
        options: The owner's options; carried verbatim.
        serial: The serial validated moments earlier; the new entry's unique id.
        data: Connection and credentials without the token keys and without
            the takeover record — a new Miniserver is a fresh start.
        subentries: The owner's config subentries (value links) verbatim, the
            ``subentry_id`` included: core keeps a passed id [D core,
            ``config_entries.py``, ``ConfigEntry.__init__``, 2026.11.0
            ``:527-531``], so a link's sensor identity
            ``<uuidAction>-link_<subentry-id>`` continues on the new entry
            (WP-C.4b review round 2, owner decision on N4).
        token: The token that validation just earned; the only one issued.
    """

    replaced_entry_id: str
    title: str
    options: dict[str, Any]
    serial: str
    data: dict[str, Any]
    subentries: list[ConfigSubentryData]
    token: dict[str, Any]


class LoxoneConfigFlow(TakeoverFlowMixin, ConfigFlow, domain=DOMAIN):
    """Set up a Miniserver: connect, authenticate, claim its serial."""

    VERSION = CONFIG_ENTRY_VERSION
    MINOR_VERSION = CONFIG_ENTRY_MINOR_VERSION

    def __init__(self) -> None:
        """Start with nothing discovered and no replacement in flight."""
        self._discovered_host = ""
        self._reconfigure_candidate: dict[str, Any] | None = None
        self._replace_confirmed = False
        self._replaced_entry_id: str | None = None
        self._replacement_serial = ""
        #: The removed entry's area record, carried to the new entry id
        #: (WP-C.4 review r2, finding N3); ``None`` on every other path.
        self._carried_areas: dict[str, Any] | None = None

    @staticmethod
    @callback
    @override
    def async_get_options_flow(config_entry: LoxoneConfigEntry) -> LoxoneOptionsFlow:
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
                return self._create_entry(data, validated)
            defaults = user_input
        else:
            defaults = await _async_loxlive_defaults()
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
            probe, _ = await HttpApi(
                async_get_clientsession(self.hass),
                DialTarget(scheme="http", host=ip, port=DHCP_PROBE_PORT),
                ssl=False,
                sleep=asyncio.sleep,
                tries=1,
            ).probe_api_key()
        except LoxoneError:
            return self.async_abort(reason="not_loxone_miniserver")
        await self._async_claim_serial(probe.serial, discovered_host=ip)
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
        """Password-only form; success replaces the password and the token, then reloads."""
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
        """Change host, port and TLS of an entry; another Miniserver answering opens the replace path."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            kept = {key: value for key, value in _without_token(entry.data).items() if key != CONF_VERIFY_SSL}
            data = {**kept, **_connection_data(user_input)}
            self._reconfigure_candidate = data  # replaced_confirm re-validates exactly these settings
            try:
                validated, errors = await self._async_validate(
                    data, ledger=auth_failure_ledger(self.hass, entry.entry_id)
                )
            except _StepTaken as taken:
                return taken.result
            if validated is not None:
                return self.async_update_reload_and_abort(entry, data={**data, **validated.token})
        defaults = user_input if user_input is not None else entry.data
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=probatio.Schema(_connection_schema(defaults)),
            errors=errors,
            description_placeholders=_placeholders(),
        )

    async def _async_reconfigure_serial_changed(
        self,
        entry: ConfigEntry,
        serial: str,
    ) -> ConfigFlowResult | None:
        """Offer "Miniserver replaced" when another serial answers at the new address (WP-C.4).

        Called with the probe's *serial* **before** any login, so taking this
        path leaves no token behind — and a replacement earns exactly one
        fresh token later, in :meth:`async_step_replaced_confirm`.

        **Replace, never re-key** (``storage-layout.md`` §4): an entry's unique
        id is its Miniserver's serial, and every entity unique id, device
        identifier and history line hangs off that identity. What sits at the
        new address is a *different* Miniserver with a *different* project, so
        the old entry's registries are not this device's to keep: the flow
        creates a fresh entry keyed by the new serial (title, options and the
        owner's subentries carried, no takeover record) and removes the old one
        **before** the new one sets up (:meth:`async_step_replace`, with
        :meth:`async_on_create_entry` as a safety net), so the controls of a
        copied project come back under the same entity ids, which is exactly
        what a manual remove-and-add would do, in one deliberate step.
        Reauth never comes here — a reauth answers at the *stored* address, so
        a serial change there stays the ``unique_id_mismatch`` abort.

        Returns the step to show, the ``already_configured`` abort for a
        serial another entry owns, or ``None`` (never on this path today) to
        let the standard ``unique_id_mismatch`` abort run.
        """
        # A *different* configured entry already owns that serial: abort here,
        # before the confirm screen, so a box the owner does not adopt never
        # earns a token (WP-C.4 review r2, finding N5b, probe P16b).
        if self._entry_with_serial(serial) is not None:
            return self.async_abort(reason=ALREADY_CONFIGURED)
        self._replaced_entry_id = entry.entry_id
        self._replacement_serial = serial
        return self.async_show_form(
            step_id="replaced_confirm",
            data_schema=probatio.Schema({}),
            description_placeholders={
                "title": entry.title,
                "old_serial": str(entry.unique_id or ""),
                "new_serial": serial,
            },
        )

    async def async_step_replaced_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:  # noqa: ARG002 - the submit carries no fields
        """Confirm the replacement: earn a token from the new Miniserver and re-key nothing.

        Re-validates the settings captured on the reconfigure step — identity
        before login as always (:meth:`_async_validate`), so a refusal costs
        no token — and then runs the create as a nested flow of its own
        (:meth:`async_step_replace`), because core forbids creating an entry
        inside a reconfigure flow [D core, ``config_entries.py``, 2026.11.0
        ``:3656-3660``]. This step ends in an abort: the replacement either
        finished (``replaced``) or the new serial turned out to be claimed
        while the page stood - re-checked before the login, so an aborted
        confirm issues no token; a validation refusal shows this form again.
        """
        data = self._reconfigure_candidate
        if data is None:  # pragma: no cover - the step is only shown with a candidate set
            raise AbortFlow(ALREADY_CONFIGURED)  # nothing to replace: end the flow without touching anything
        entry = self._get_reconfigure_entry()
        self._replace_confirmed = True
        # The page can sit open while the new box gets claimed by a flow of
        # its own (discovery card, user add). Re-check the probed serial
        # **before** spending a login on it (WP-C.4b review r1, finding L5):
        # a claimed serial aborts here, no token issued at all, so the
        # create's claim backstop never runs either.
        if self._entry_with_serial(self._replacement_serial) is not None:
            return self.async_abort(reason=ALREADY_CONFIGURED)
        errors: dict[str, str] = {}
        validated, errors = await self._async_validate(data, ledger=auth_failure_ledger(self.hass, entry.entry_id))
        if validated is None:
            return self.async_show_form(
                step_id="replaced_confirm",
                data_schema=probatio.Schema({}),
                errors=errors,
                description_placeholders={
                    "title": entry.title,
                    "old_serial": str(entry.unique_id or ""),
                    "new_serial": self._replacement_serial,
                },
            )
        plan: _ReplacePlan = {
            "replaced_entry_id": entry.entry_id,
            "title": entry.title,
            "options": dict(entry.options),
            "serial": validated.serial,
            # a new Miniserver is a fresh start: no takeover record rides over
            "data": {key: value for key, value in data.items() if key != TAKEOVER_DATA_KEY},
            # the owner's value links ride over with their ids (owner
            # decision on WP-C.4b review finding N4): a link whose target the
            # new box does not report sends nothing and stays visible for its
            # reconfigure - see ``value_links.async_setup_value_links``.
            "subentries": [
                cast(
                    "ConfigSubentryData",
                    {
                        "data": dict(subentry.data),
                        "subentry_type": subentry.subentry_type,
                        "title": subentry.title,
                        "unique_id": subentry.unique_id,
                        "subentry_id": subentry.subentry_id,
                    },
                )
                for subentry in entry.subentries.values()
            ],
            "token": dict(validated.token),
        }
        init: ConfigFlowResult = await self.hass.config_entries.flow.async_init(
            DOMAIN, context={"source": SOURCE_REPLACE}, data=dict(plan)
        )
        if init["type"] is data_entry_flow.FlowResultType.CREATE_ENTRY:
            await self.hass.async_block_till_done()  # the old entry left in the create hook
            return self.async_abort(reason=REPLACED)
        return self.async_abort(reason=str(init.get("reason", ALREADY_CONFIGURED)))

    async def async_step_replace(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Create the entry for a confirmed replacement (WP-C.4) — never shown, run by the confirm step.

        The *user_input* is the :class:`_ReplacePlan` the confirm step
        assembled after a fresh validation: this flow logs in nowhere, it
        claims the already-earned identity (conflict: ``already_configured``)
        and creates the entry with the carried title, options, area
        bookkeeping and subentries (the owner's value links, ids included —
        owner decision on WP-C.4b review finding N4) and no takeover record.
        **Before** the create it removes the entry
        of the Miniserver that is gone (owner decision Q5): core schedules a
        created entry's setup immediately [D core, ``config_entries.py``
        ``async_add`` → ``_async_schedule_setup``, 2026.11.0], so a remove
        that ran after the create would let the new setup plan its entities
        while the old entry still held every uuid of the same project - each
        control hitting the duplicate guard, being skipped and posting a card
        that names an entry about to be gone (WP-C.4 review r2, finding M1,
        probe P7). Removed first, the same project's controls come back under
        the same entity ids and their history continues.
        """
        plan = user_input or {}
        serial = plan.get("serial")
        title = plan.get("title")
        data = plan.get("data")
        if not isinstance(serial, str) or not isinstance(title, str) or not isinstance(data, dict):
            raise AbortFlow(ALREADY_CONFIGURED)  # pragma: no cover - only the confirm step starts this flow
        self._replaced_entry_id = plan.get("replaced_entry_id")
        await self._async_claim_serial(serial)  # a taken serial aborts: the old entry stays
        # Read the area bookkeeping while the old entry's store still exists
        # (removal deletes it, ``entry.async_remove_entry``); the copy lands
        # under the new entry id in :meth:`async_on_create_entry` (N3).
        self._carried_areas = await Store[dict[str, Any]](
            self.hass, AREA_STORE_VERSION, area_store_key(str(self._replaced_entry_id or ""))
        ).async_load()
        await self._async_remove_replaced_entry()
        return self.async_create_entry(
            title=title,
            data={**data, **plan.get("token", {})},
            options=dict(plan.get("options", {})),
            subentries=list(plan.get("subentries", [])),
        )

    @override
    async def async_on_create_entry(self, result: ConfigFlowResult) -> ConfigFlowResult:
        """Safety net for the removal: :meth:`async_step_replace` normally ran it before the create.

        [D core, ``config_entries.py`` ``async_finish_flow``: the entry is
        constructed, ``async_add`` runs, and ``flow.async_on_create_entry`` is
        called with the finished result — 2026.11.0 ``:1943-1972``.] Only the
        replace path sets :attr:`_replaced_entry_id`; removing the old entry
        unloads it, clears its devices/entities and its repairs, which is the
        whole point: its Miniserver is gone.
        """
        await self._async_remove_replaced_entry()
        await self._async_store_carried_areas(result)
        return result

    async def _async_store_carried_areas(self, result: ConfigFlowResult) -> None:
        """Write the replaced entry's area record under the new entry id (WP-C.4 review r2, N3).

        The §1.4 bookkeeping is keyed by device id, and the devices of the
        same project come back with the ids core's orphan grace preserved, so
        the record stays valid; without the copy the new entry starts empty
        and every restored area reads as owner-placed - the devices keep
        their area but stop following Loxone room changes (probe P15). Runs
        after the create, so the new entry's id exists. No ordering against
        the new setup's own area pass is claimed or needed: core schedules
        the created entry's setup without awaiting it before this hook, but
        that pass persists its record only when it moved a device, and with
        every device back carrying an area an empty record reads as
        owner-placed everywhere - nothing moves, nothing is saved (WP-C.4b
        review r1, finding L2, probe P19). A room change that waited through
        the replacement therefore applies from the next structure-change or
        reload pass, as
        ``test_reconfigure_replacement_applies_a_pending_room_change_on_the_next_reload``
        pins. No-op on every other create path.
        """
        if self._carried_areas is None:
            return
        await Store[dict[str, Any]](
            self.hass, AREA_STORE_VERSION, area_store_key(result["result"].entry_id)
        ).async_save(self._carried_areas)

    async def _async_remove_replaced_entry(self) -> None:
        """Remove the gone Miniserver's entry if it is still there; run from both ends of the create.

        :meth:`async_step_replace` runs it before the create (Q5) and
        :meth:`async_on_create_entry` again after it: idempotency comes from
        asking the registry, not from bookkeeping - the second pass finds the
        entry gone and does nothing.
        """
        if self._replaced_entry_id is None:
            return
        if self.hass.config_entries.async_get_entry(self._replaced_entry_id) is not None:
            await self.hass.config_entries.async_remove(self._replaced_entry_id)

    # ------------------------------------------------------------------------- helpers

    def _entry_with_serial(self, serial: str) -> ConfigEntry | None:
        """Return this domain's entry whose unique id names *serial* in any spelling (:mod:`.serial`)."""
        for entry in self._async_current_entries(include_ignore=True):
            if same_serial(entry.unique_id, serial):
                return entry
        return None

    async def _async_accept_serial(self, serial: str) -> None:
        """Check the identity a validation found: the replace path for reconfigure, then the claim.

        Raises:
            _StepTaken: the "Miniserver replaced" step took over (reconfigure only).
            AbortFlow: the serial is configured already, or is not the entry's own.
        """
        if self.source == SOURCE_RECONFIGURE:
            if self._replace_confirmed:
                # Confirmed replace pass (async_step_replaced_confirm): this
                # flow only re-validates and never keys an entry — the nested
                # replace flow claims the new serial, and its own conflict
                # check is the one that ends the replacement. Nothing here
                # may run the unique_id_mismatch claim for the old entry.
                return
            entry = self._get_reconfigure_entry()
            if not same_serial(serial, entry.unique_id) and (
                replaced := await self._async_reconfigure_serial_changed(entry, serial)
            ):
                raise _StepTaken(replaced)
        await self._async_claim_serial(serial)

    async def _async_claim_serial(self, serial: str, *, discovered_host: str | None = None) -> None:
        """Make *serial* the flow's unique id and abort on a conflict — the one place it is set.

        A stored unique id is never re-spelt: a serial that names a configured
        entry in another spelling (:mod:`.serial`) is claimed in the stored one.
        A user or discovery flow then aborts ``already_configured`` for a known
        serial — after writing *discovered_host* to that entry where
        :func:`_host_updates` allows it; a reauth or reconfigure flow aborts
        ``unique_id_mismatch`` when the serial is not its entry's own.
        """
        if self.source in (SOURCE_REAUTH, SOURCE_RECONFIGURE):
            entry = self._get_reauth_entry() if self.source == SOURCE_REAUTH else self._get_reconfigure_entry()
            stored = entry.unique_id
            await self.async_set_unique_id(stored if same_serial(stored, serial) else serial, raise_on_progress=False)
            self._abort_if_unique_id_mismatch()
            return
        known = self._entry_with_serial(serial)
        updates = _host_updates(known, discovered_host) if known is not None and discovered_host else None
        # A manual add or the bridge's takeover card wins over a pending
        # discovery card for the same Miniserver: creating the entry ends that
        # card, so the user's typed form or open takeover is not lost (R8 §2.6
        # raises the bridge card precisely while a DHCP card may stand).
        await self.async_set_unique_id(
            serial if known is None else known.unique_id,
            raise_on_progress=self.source not in _SOURCES_WINNING_OVER_PROGRESS,
        )
        self._abort_if_unique_id_configured(updates=updates)

    async def _async_validate(
        self, data: Mapping[str, Any], *, ledger: AuthFailureLedger | None = None
    ) -> tuple[ValidatedMiniserver | None, dict[str, str]]:
        """Identify the Miniserver, then connect and authenticate; return what was learned, or the error.

        **Identity before login.** A login earns a token valid for weeks
        (permission 4, D7) that only the entry's removal may revoke (aioloxone
        ``auth.md`` §4.8). So the API-key probe runs first (one try, no
        credentials) and its serial is checked — ``already_configured``,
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
            address = parse_url(url)
            probe, _ = await HttpApi(
                http,
                DialTarget(scheme=address.scheme, host=address.host, port=address.port),
                ssl=use_tls,
                sleep=asyncio.sleep,
                tries=1,
            ).probe_api_key()
            await self._async_accept_serial(probe.serial)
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
            # The cast is needed: the session types ``structure`` as the contract's
            # protocol, which does not declare ``ms_info`` (mypy strict).
            name = cast("Structure", session.structure).ms_info.ms_name
        except AbortFlow, _StepTaken:
            raise
        except Exception as err:  # noqa: BLE001 - mapped (and the unexpected logged) by _flow_error
            return None, {"base": _flow_error(err)}
        finally:
            if session is not None:
                await session.close()
        if logged_in is None:  # pragma: no cover - connect() returned, so the pass's probe is set
            raise AbortFlow(NO_SERIAL)
        await self._async_accept_serial(logged_in.serial)
        mapping = token.to_mapping() if token is not None else {}
        return ValidatedMiniserver(serial=logged_in.serial, name=name, token=mapping), {}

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


class _StepTaken(Exception):  # noqa: N818 - a control-flow carrier, not an error
    """Carry the result of the C.4 seam out of a validation."""

    def __init__(self, result: ConfigFlowResult) -> None:
        """Hold the step result the seam returned."""
        super().__init__()
        self.result = result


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
