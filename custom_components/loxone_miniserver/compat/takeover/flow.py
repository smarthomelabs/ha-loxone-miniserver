"""The takeover steps of the config flow (WP-C.2).

``LoxoneConfigFlow`` inherits :class:`TakeoverFlowMixin`. While
:meth:`TakeoverFlowMixin._takeover_available` answers ``False`` the user step
is the plain connection form; once it answers ``True`` (a legacy ``loxone``
entry exists, R8 §2.3) the user step is a menu with ``setup`` and
``takeover_select``, and the takeover steps live here, never in
``config_flow.py``.

The contract (R8 §2.1, §2.3, §7.1 step 3, ``storage-layout.md`` §1):

* the credentials are **copied, not typed**: v5 stored them in ``data``, v4
  and older in ``options`` — :func:`~.legacy.read_legacy_entries` resolved
  which;
* the flow **validates before it changes anything**: B.4's validation helper
  connects and logs in first, and its identity check runs before the login,
  so a conflict is seen with no token issued;
* **the token is never copied** — the new entry holds no ``token`` keys at
  all; its own setup logs in and earns its own;
* the legacy entry is **disabled, not removed**
  (``core:homeassistant/config_entries.py:2696-2731``), which also unloads it
  and re-derives ``disabled_by`` on its devices and entities, so the entities
  leave ``entity_sources`` before WP-C.3's adoption may move them
  (R8 §2.1 precondition 1);
* anything failing **after** the disable re-enables the legacy entry — a
  failed takeover must never strand the user with a dead integration;
* ``data["takeover"] = {legacy_entry_id, variant, phase: pending}`` is what
  C.3's adoption reads at setup (R8 §2.3);
* ``integration_discovery`` (the bridge's card, R8 §2.6) de-duplicates on
  ``takeover_<legacy_entry_id>`` — ``import`` is the wrong source, it is meant
  for YAML import (R8 §2.1, ``core:homeassistant/config_entries.py:199-213,
  1671``, ``core:homeassistant/helpers/discovery_flow.py:38-82``).

Every form, menu and abort carries an explicit ``step_id`` (R2 §2.5;
mandatory in HA 2027.5), and each step re-reads the stored legacy entry, so a
legacy entry removed while a form is open aborts instead of acting on stale
data.
"""

from __future__ import annotations

from contextlib import suppress
from typing import TYPE_CHECKING, Any, Final

import probatio
from custom_components.loxone_miniserver.const import (
    ALARM_CODE_FORMATS,
    CONF_ALARM_CODE_FORMAT,
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    CONF_GENERATE_SCENES,
    DEFAULT_ALARM_CODE_FORMAT,
    DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
    DEFAULT_GENERATE_SCENES,
)
from custom_components.loxone_miniserver.serial import same_serial
from homeassistant.config_entries import (
    SOURCE_INTEGRATION_DISCOVERY,
    ConfigEntryDisabler,
    UnknownEntry,
)
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_LEGACY_DISABLED_BY,
    TAKEOVER_KEY_LEGACY_ENTRY_ID,
    TAKEOVER_KEY_MERGED_ENTRY,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_KEY_VARIANT,
    TAKEOVER_PHASE_PENDING,
)
from .legacy import LEGACY_DOMAIN, Variant, read_legacy_entries, refusal_reason
from .scanner import async_count_findings

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aioloxone import AuthFailureLedger
    from custom_components.loxone_miniserver.config_flow import ValidatedMiniserver
    from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
    from homeassistant.helpers.selector import SelectOptionDict
    from homeassistant.helpers.typing import DiscoveryInfoType

    from .legacy import LegacyEntry

#: Type-checking base: the mixin is always mixed into ``LoxoneConfigFlow``;
#: typing it over ``ConfigFlow`` gives it the flow-manager methods with their
#: real signatures while the runtime base stays ``object`` (B.4's stub shape).
if TYPE_CHECKING:
    _TakeoverFlowBase = ConfigFlow
else:
    _TakeoverFlowBase = object

#: The field of the select form naming the legacy entry to take over.
_LEGACY_ENTRY: Final = "legacy_entry"

#: Human-readable variant labels for the select and confirm forms (R8 §2.3:
#: the pick lists title, host and variant label). ``SelectSelectorConfig``
#: does carry a ``translation_key``, but it translates per option *value*,
#: and the values here are dynamic legacy entry ids — so the labels stay
#: literal here; selector labels may be literal in 2026.11, and Home
#: Assistant falls back to English for untranslated text anyway.
_VARIANT_LABELS: Final[dict[Variant, str]] = {
    Variant.UPSTREAM_V1_V3: "PyLoxone upstream (entry version 1 to 3)",
    Variant.UPSTREAM_V4: "PyLoxone upstream (entry version 4)",
    Variant.LEGACY_V5: "PyLoxone fork (entry version 5)",
    Variant.SMARTMACHEREI: "smartmacherei distribution",
    Variant.UNKNOWN: "unrecognised distribution",
}

#: Suffix on a select option whose legacy entry another entry already took over.
_TAKEN_OVER_SUFFIX: Final = " (already taken over)"

_USERNAME_SELECTOR = TextSelector(TextSelectorConfig(autocomplete="username"))
_PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="off"))
_TEXT_SELECTOR = TextSelector()
_PORT_SELECTOR = NumberSelector(NumberSelectorConfig(min=1, max=65535, step=1, mode=NumberSelectorMode.BOX))

#: Validation errors that mean the Miniserver was **not reached** rather than
#: that it refused the credentials: on those the credentials form also offers
#: host and port, so a stale address is not a dead end (review 6).
#: ``different_miniserver`` belongs here too: the address answered, but with
#: the wrong device, so correcting it is exactly what the form must allow.
_ADDRESS_ERRORS: Final = frozenset({"cannot_connect", "invalid_host", "different_miniserver"})

#: Error key of the password field when the user left it empty after moving
#: the address — the stored secret never goes to a host they typed (review r2-2).
_SECRET_REQUIRED: Final = "password_required"  # noqa: S105 - an error key, not a secret


def _stored_bool(value: object, *, default: bool) -> bool:
    """Return a stored option as its boolean; anything that is not a bool reads as *default*.

    The default is what the carried-over table of ``storage-layout.md`` §1
    says a missing key means, so a junk value reads like the documented
    default instead of being coerced into the other meaning.
    """
    return value if isinstance(value, bool) else default


def _carried_options(stored: ConfigEntry) -> dict[str, Any]:
    """Return the options a takeover copies (``storage-layout.md`` §1, carried-over table).

    Exactly the three carried keys, defaults filled in where the legacy entry
    has no key; the dropped keys (``generate_groups``,
    ``generate_scenes_delay``, ``verify_ssl``-as-option, ``hvac_auto_mode``)
    are not copied. A stored value that is not of its documented type also
    reads as the default (G.10 closed the table; the keys keep the spelling
    B.3/B.4's ``const.py`` defines).
    """
    options = stored.options
    alarm_code_format = options.get(CONF_ALARM_CODE_FORMAT)
    return {
        CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: _stored_bool(
            options.get(CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS),
            default=DEFAULT_GENERATE_LIGHTCONTROLLER_SUBCONTROLS,
        ),
        CONF_GENERATE_SCENES: _stored_bool(options.get(CONF_GENERATE_SCENES), default=DEFAULT_GENERATE_SCENES),
        CONF_ALARM_CODE_FORMAT: alarm_code_format
        if alarm_code_format in ALARM_CODE_FORMATS
        else DEFAULT_ALARM_CODE_FORMAT,
    }


def _takeover_record(
    legacy: LegacyEntry, *, merged: bool = False, previous_disabler: str | None = None
) -> dict[str, str]:
    """Return the ``data.takeover`` record: what C.3's adoption reads at setup (R8 §2.3).

    The two WP-C.4 keys tell the **rollback** what the pre-takeover shape was
    (review r2, Q4/L6): ``merged_entry`` marks a record written onto the
    owner's own pre-existing entry (the merge path — the rollback keeps that
    entry), and ``legacy_disabled_by`` carries a legacy entry the owner had
    disabled themselves (the rollback restores that state instead of
    enabling). Both are absent on a plain takeover, which keeps C.4's
    documented behaviour unchanged.
    """
    record = {
        TAKEOVER_KEY_LEGACY_ENTRY_ID: legacy.entry_id,
        TAKEOVER_KEY_VARIANT: legacy.variant.value,
        TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_PENDING,
    }
    if merged:
        record[TAKEOVER_KEY_MERGED_ENTRY] = "true"
    if previous_disabler is not None:
        record[TAKEOVER_KEY_LEGACY_DISABLED_BY] = str(previous_disabler)
    return record


class TakeoverFlowMixin(_TakeoverFlowBase):
    """The takeover half of the config flow: menu, select, confirm, merge, credentials, discovery.

    State lives on the flow instance: the selected legacy entry **id** (the
    entry itself is re-read at every step, so a removed entry is noticed),
    the credentials the user corrected, the serial and name the validation
    reported, and the merge target while that offer stands.
    """

    #: Flow state: defaults read before any step wrote them.
    _takeover_legacy_id: str | None = None
    _takeover_credentials: tuple[str, str] | None = None
    #: Whether the password currently in this flow was **typed** by the user
    #: here (as opposed to kept from the legacy entry); only a typed one may
    #: be sent to an address the user typed (review r2-2).
    _takeover_password_typed: bool = False
    #: Host and port corrected on the credentials form when the stored ones
    #: could not be reached; ``None`` keeps what the legacy entry stored.
    _takeover_address: tuple[str, int] | None = None
    _takeover_serial: str = ""
    _takeover_title: str = ""
    _takeover_merge_id: str | None = None
    _takeover_merge_serial: str | None = None

    if TYPE_CHECKING:
        #: The validation errors the confirm step handed the credentials form.
        _takeover_errors: dict[str, str]

        #: Provided by ``LoxoneConfigFlow`` (WP-B.4); declared for the
        #: stand-alone type check of this mixin.
        async def _async_validate(
            self,
            data: Mapping[str, Any],
            *,
            ledger: AuthFailureLedger | None = None,
            expected_serial: str | None = None,
            discard_token: bool = False,
        ) -> tuple[ValidatedMiniserver | None, dict[str, str]]: ...

        def _entry_with_serial(self, serial: str) -> ConfigEntry | None: ...

    # ------------------------------------------------------------------ user menu

    def _takeover_available(self) -> bool:
        """Return whether the user step offers the takeover: while a legacy entry is stored (R8 §2.3)."""
        return bool(read_legacy_entries(self.hass))

    # --------------------------------------------------------------------- select

    async def async_step_takeover_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the legacy entry to take over: title, address and variant (R8 §2.3)."""
        entries = read_legacy_entries(self.hass)
        if not entries:
            return self.async_abort(reason="legacy_entry_missing")
        if user_input is not None:
            self._takeover_legacy_id = str(user_input[_LEGACY_ENTRY])
            return await self.async_step_takeover_confirm()
        schema = probatio.Schema(
            {
                probatio.Required(_LEGACY_ENTRY): SelectSelector(
                    SelectSelectorConfig(
                        options=[self._async_legacy_option(entry) for entry in entries],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            }
        )
        return self.async_show_form(step_id="takeover_select", data_schema=schema)

    def _async_legacy_option(self, entry: LegacyEntry) -> SelectOptionDict:
        """Return the select option for *entry*; one already taken over says so in its label.

        HA 2026.11's select options carry only a label and a value
        (``core:homeassistant/helpers/selector.py``, ``SelectOptionDict``):
        with no way to grey an option out, the unavailable one is **named**
        unavailable, and selecting it anyway lands on the flow's conflict
        check (``already_configured`` or the takeover record guard), never on
        a second takeover.
        """
        taken_over = self._async_takeover_entry_for(entry.entry_id) is not None
        label = f"{entry.title} ({entry.host}:{entry.port}) - {_VARIANT_LABELS[entry.variant]}"
        return {
            "value": entry.entry_id,
            "label": label + _TAKEN_OVER_SUFFIX if taken_over else label,
        }

    # -------------------------------------------------------------------- confirm

    async def async_step_takeover_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Validate the copied credentials, then show what the takeover will do; on submit, perform it.

        smartmacherei is refused here with its translated abort (R8 §2.3,
        R8 §7.2 R6). Refused credentials land on the pre-filled
        ``takeover_credentials`` form; a Miniserver another entry already
        claims takes the merge path or aborts ``already_configured``.
        Submitting hands over to ``_async_submit_takeover``, which re-reads
        everything itself — that is the step's only re-check on that path.
        """
        if user_input is not None:
            return await self._async_submit_takeover()
        legacy = self._async_takeover_legacy()
        if legacy is None:
            return self.async_abort(reason="legacy_entry_missing")
        if (reason := refusal_reason(legacy.variant)) is not None:
            return self.async_abort(reason=reason)
        validated, errors, early = await self._async_takeover_validate(legacy)
        if early is not None:
            return early
        if validated is None:
            self._takeover_errors = errors
            return await self.async_step_takeover_credentials()
        return await self._async_takeover_choice(legacy, validated)

    async def async_step_takeover_credentials(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Correct the copied settings on a form (R8 §2.3): the user name is pre-filled, the password never.

        The password field carries no default — a stored secret never leaves
        the server as a form value — and is *optional*, because the 2026.11
        frontend will not submit a required empty field. Leaving it empty
        keeps the password in use so far (owner decision, review 5) — but
        only while the address is still the one the legacy entry stored:
        after the user typed another address a password must be typed for it
        (``password_required``), the stored one never travels to a typed host
        (review r2-2). On a connection error or a ``different_miniserver``
        answer the form also offers host and port, so a stale address is
        correctable right there (review 6); ``_async_takeover_data`` and the
        placeholders then use the corrected address for every later
        validation and form of this flow.
        """
        legacy = self._async_takeover_legacy()
        if legacy is None:
            return self.async_abort(reason="legacy_entry_missing")
        errors: dict[str, str] = {}
        if user_input is not None:
            if CONF_HOST in user_input:
                self._takeover_address = (str(user_input[CONF_HOST]), int(user_input[CONF_PORT]))
            _, kept = self._takeover_credentials or (legacy.username, legacy.password)
            # an untouched optional field arrives *absent* (what the real frontend
            # submits), an edited-then-cleared one as the empty string
            typed = str(user_input.get(CONF_PASSWORD) or "")
            if typed or self._takeover_password_typed or self._async_address_is_stored(legacy):
                self._takeover_credentials = (str(user_input[CONF_USERNAME]), typed or kept)
                self._takeover_password_typed = self._takeover_password_typed or bool(typed)
                validated, errors, early = await self._async_takeover_validate(legacy)
                if early is not None:
                    return early
                if validated is not None:
                    return await self._async_takeover_choice(legacy, validated)
            else:
                # the address is one the user typed and no password was given for
                # it in this flow: the stored secret never goes to a typed host
                # (review r2-2)
                errors = {CONF_PASSWORD: _SECRET_REQUIRED}
        else:
            errors = self._takeover_errors
        username, _ = self._takeover_credentials or (legacy.username, legacy.password)
        host, port = self._async_takeover_address(legacy)
        fields: dict[Any, Any] = {}
        # the specific error text renders above these fields; the address stays
        # editable while a password_required error says it is the reason
        if errors.get("base") in _ADDRESS_ERRORS or _SECRET_REQUIRED in errors.values():
            fields[probatio.Required(CONF_HOST, default=host)] = _TEXT_SELECTOR
            fields[probatio.Required(CONF_PORT, default=port)] = _PORT_SELECTOR
        fields[probatio.Required(CONF_USERNAME, default=username)] = _USERNAME_SELECTOR
        # Optional and without a default: the stored password never leaves the
        # server as a form value, and the 2026.11 frontend refuses to submit a
        # *required* field that is empty — only an optional one can be left
        # untouched to keep the password in use so far (review r2-1).
        fields[probatio.Optional(CONF_PASSWORD)] = _PASSWORD_SELECTOR
        return self.async_show_form(
            step_id="takeover_credentials",
            data_schema=probatio.Schema(fields),
            errors=errors,
            description_placeholders=self._async_takeover_placeholders(legacy),
        )

    async def async_step_takeover_merge(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Record the takeover on the entry that already owns this Miniserver (R8 §2.3 conflict rule).

        The form states that no second entry is created; submitting writes
        ``data.takeover`` into the existing entry, disables the legacy entry
        exactly as the confirm submit does, and reloads the existing entry,
        which is where C.3's adoption runs. The submit hands over to
        ``_async_submit_takeover``, which re-reads the legacy entry itself.
        """
        if user_input is not None:
            return await self._async_submit_takeover()
        legacy = self._async_takeover_legacy()
        if legacy is None:
            return self.async_abort(reason="legacy_entry_missing")
        target = self._async_takeover_merge_entry()
        return await self._async_takeover_form("takeover_merge", legacy, target)

    # ----------------------------------------------------------------- discovery

    async def async_step_integration_discovery(
        self, discovery_info: DiscoveryInfoType | None = None
    ) -> ConfigFlowResult:
        """Handle the bridge's "Discovered" card (R8 §2.1, §2.6): continue at ``takeover_confirm``.

        The unique id is ``takeover_<legacy_entry_id>`` for as long as the
        card is open — that is what de-duplicates a second card for the same
        legacy entry (``core:homeassistant/helpers/discovery_flow.py:38-82``);
        the entry takes the serial the connection test reports when the user
        confirms. A card without a usable legacy id (Home Assistant can hand
        the step a bare ``None``) aborts like any other junk card.
        """
        info: DiscoveryInfoType = discovery_info or {}
        legacy_id = str(info.get(TAKEOVER_KEY_LEGACY_ENTRY_ID) or "")
        stored = self.hass.config_entries.async_get_entry(legacy_id) if legacy_id else None
        if stored is None or stored.domain != LEGACY_DOMAIN:
            return self.async_abort(reason="legacy_entry_missing")
        await self.async_set_unique_id(f"takeover_{legacy_id}")
        # Ignoring the card creates an ignored entry on this synthetic id, so
        # the check is a guard, not a formality; no loaded entry carries it.
        self._abort_if_unique_id_configured()
        # The card renders through the integration's ``flow_title``
        # ("Miniserver {serial} ({host})", shipped by B.4's DHCP step), so it
        # must carry every placeholder that sentence names — a missing key
        # renders as a broken card. Nothing is probed yet at this point: the
        # serial is the stamped unique id, else the stored address stands in,
        # and never a credential. (The card takes the tested serial from the
        # confirm step's data description, not from this title.)
        host = str(stored.data.get(CONF_HOST, ""))
        port = stored.data.get(CONF_PORT)
        self.context["title_placeholders"] = {
            "title": stored.title or legacy_id,
            "serial": stored.unique_id or host or legacy_id,
            "host": f"{host}:{port}" if host else legacy_id,
        }
        self._takeover_legacy_id = legacy_id
        return await self.async_step_takeover_confirm()

    # ------------------------------------------------------------------- helpers

    def _async_takeover_legacy(self) -> LegacyEntry | None:
        """Return the selected legacy entry as it is stored *now*, or ``None`` once it is gone."""
        return next(
            (entry for entry in read_legacy_entries(self.hass) if entry.entry_id == self._takeover_legacy_id),
            None,
        )

    def _async_takeover_entry_for(self, legacy_entry_id: str) -> ConfigEntry | None:
        """Return the entry of this domain whose ``takeover`` record names *legacy_entry_id*."""
        for entry in self._async_current_entries(include_ignore=True):
            takeover = entry.data.get(TAKEOVER_DATA_KEY)
            if isinstance(takeover, dict) and takeover.get(TAKEOVER_KEY_LEGACY_ENTRY_ID) == legacy_entry_id:
                return entry
        return None

    def _async_takeover_merge_entry(self) -> ConfigEntry | None:
        """Return the still-existing merge target of an open merge offer."""
        return (
            None
            if self._takeover_merge_id is None
            else self.hass.config_entries.async_get_entry(self._takeover_merge_id)
        )

    def _async_takeover_existing(self, legacy: LegacyEntry, serial: str) -> ConfigEntry | None:
        """Return the entry that already claims this Miniserver.

        Matching is on the serial in any spelling (:mod:`..serial`); an entry
        whose legacy side recorded no serial matches on host and port instead
        (``storage-layout.md`` §1: "Matching falls back to host and port"),
        which is also what covers a device swapped behind the same address.
        """
        entries = self._async_current_entries(include_ignore=True)
        by_serial = next((entry for entry in entries if same_serial(entry.unique_id, serial)), None)
        if by_serial is not None or legacy.serial is not None:
            return by_serial
        return next(
            (
                entry
                for entry in entries
                if entry.data.get(CONF_HOST) == legacy.host and entry.data.get(CONF_PORT) == legacy.port
            ),
            None,
        )

    def _async_takeover_address(self, legacy: LegacyEntry) -> tuple[str, int]:
        """Return the address to try: the user's correction on the form, else what the legacy entry stored."""
        return self._takeover_address or (legacy.host, legacy.port)

    def _async_address_is_stored(self, legacy: LegacyEntry) -> bool:
        """Return whether the address in use is still the one the legacy entry stored.

        The password kept "empty means keep it" may only ever be the stored
        one while that is true. Once the user typed another address, the
        secret the old integration stored must not be sent there — the owner
        decision behind the empty field protects the stored pair (address +
        password), not the password alone (review r2-2).
        """
        return self._async_takeover_address(legacy) == (legacy.host, legacy.port)

    def _async_takeover_data(self, legacy: LegacyEntry) -> dict[str, Any]:
        """Return the connection data to validate and store: the copied credentials.

        The user's corrections, once they made any, replace the stored ones —
        address included, since the credentials form offers host and port on a
        connection error. No ``ssl`` key (the legacy domain stored no TLS
        choice, so the new entry gets the integration's default, plain HTTP,
        like a v5 entry's ``storage-layout.md`` §1 shape), and never a token
        key — the login's own token is deliberately not stored (R8 §7.2 R5).
        """
        username, password = self._takeover_credentials or (legacy.username, legacy.password)
        host, port = self._async_takeover_address(legacy)
        return {
            CONF_HOST: host,
            CONF_PORT: port,
            CONF_USERNAME: username,
            CONF_PASSWORD: password,
            CONF_VERIFY_SSL: legacy.verify_ssl,
        }

    def _async_takeover_placeholders(self, legacy: LegacyEntry) -> dict[str, str]:
        """Return the shared description placeholders: identity of the legacy entry."""
        host, port = self._async_takeover_address(legacy)
        return {
            "title": legacy.title,
            "host": f"{host}:{port}",
            "variant": _VARIANT_LABELS[legacy.variant],
        }

    async def _async_takeover_form(
        self, step_id: str, legacy: LegacyEntry, merge_entry: ConfigEntry | None
    ) -> ConfigFlowResult:
        """Show a takeover confirmation form: what will move, and what the scanner dry run found.

        The entity and device counts come from the registries (what the
        adoption will move); the scanner stub answers ``None`` until WP-C.5
        lands, and ``None`` renders as "unknown" rather than a number.
        """
        findings = await async_count_findings(self.hass)
        entities = er.async_entries_for_config_entry(er.async_get(self.hass), legacy.entry_id)
        placeholders = {
            **self._async_takeover_placeholders(legacy),
            "entities": str(sum(1 for entity in entities if entity.platform == LEGACY_DOMAIN)),
            "devices": str(len(dr.async_entries_for_config_entry(dr.async_get(self.hass), legacy.entry_id))),
            "findings": "unknown" if findings is None else str(findings),
        }
        if merge_entry is not None:
            placeholders["entry_title"] = merge_entry.title or str(merge_entry.data.get(CONF_HOST, ""))
        return self.async_show_form(step_id=step_id, description_placeholders=placeholders)

    # ------------------------------------------------------- validate and decide

    async def _async_takeover_validate(
        self, legacy: LegacyEntry
    ) -> tuple[ValidatedMiniserver | None, dict[str, str], ConfigFlowResult | None]:
        """Validate the copied credentials through B.4's helper and return ``(validated, errors, result)``.

        A non-``None`` *result* ends the step: it is the merge offer or the
        ``already_configured`` abort a claimed serial produced. B.4 checks
        identity **before** the login, so that decision runs with no token
        issued. A discovery card's unique id is restored afterwards so the
        card keeps de-duplicating while its confirm form is open; the entry
        claims the serial only when the user confirms.
        """
        card_id = self.unique_id if self.source == SOURCE_INTEGRATION_DISCOVERY else None
        self._takeover_merge_id = None
        try:
            validated, errors = await self._async_validate(
                self._async_takeover_data(legacy), expected_serial=legacy.serial, discard_token=True
            )
        except AbortFlow as err:
            if err.reason == "unique_id_mismatch":
                if card_id is not None:
                    await self._async_takeover_restore_card_id(card_id)
                return None, {"base": "different_miniserver"}, None
            if err.reason != "already_configured" or (
                (existing := self._async_takeover_existing(legacy, str(self.unique_id or ""))) is None
            ):
                raise
            if card_id is not None:
                await self._async_takeover_restore_card_id(card_id)
            return None, {}, await self._async_takeover_decide(legacy, existing)
        if card_id is not None:
            await self._async_takeover_restore_card_id(card_id)
        if validated is not None:
            self._takeover_serial = validated.serial
            self._takeover_title = validated.name or legacy.title
        return validated, errors, None

    async def _async_takeover_decide(self, legacy: LegacyEntry, existing: ConfigEntry) -> ConfigFlowResult:
        """Decide a conflict with *existing* (R8 §2.3).

        An entry that already carries takeover data aborts
        ``already_configured``; one without it gets the merge offer. An entry
        carrying *another* legacy entry's takeover also aborts: silently
        attaching a second takeover to it would be the double-takeover the
        guard exists to prevent.
        """
        self._takeover_merge_id = existing.entry_id
        self._takeover_merge_serial = existing.unique_id
        if existing.data.get(TAKEOVER_DATA_KEY) is not None:
            return self.async_abort(reason="already_configured")
        return await self._async_takeover_form("takeover_merge", legacy, existing)

    async def _async_takeover_choice(self, legacy: LegacyEntry, validated: ValidatedMiniserver) -> ConfigFlowResult:
        """Show ``takeover_confirm``, or the merge offer / abort when an entry claims the validated serial.

        Validation already checked the legacy identity before claiming the serial.
        """
        existing = self._async_takeover_existing(legacy, validated.serial)
        if existing is None:
            return await self._async_takeover_form("takeover_confirm", legacy, None)
        return await self._async_takeover_decide(legacy, existing)

    async def _async_takeover_restore_card_id(self, card_id: str) -> None:
        """Give a discovery flow back the unique id its card de-duplicates on."""
        await self.async_set_unique_id(card_id, raise_on_progress=False)
        self._abort_if_unique_id_configured()

    async def _async_takeover_claim(self) -> None:
        """Claim the serial the connection test reported for the new entry (``storage-layout.md`` §1).

        A discovery flow switches from its ``takeover_<id>`` card id here; a
        user flow already holds the serial, so this only re-checks it.
        """
        await self.async_set_unique_id(self._takeover_serial, raise_on_progress=False)
        self._abort_if_unique_id_configured()

    # -------------------------------------------------------------------- submit

    def _submit_conflict(self, legacy: LegacyEntry, target: ConfigEntry | None) -> str | None:
        """Recheck both identities and ownership before mutating either entry."""
        if self._async_takeover_entry_for(legacy.entry_id) is not None:
            return "legacy_entry_loaded_elsewhere"
        serial = self._takeover_serial if target is None else target.unique_id
        if legacy.serial is not None and not same_serial(serial, legacy.serial):
            return "already_configured"
        if target is not None and (
            target.data.get(TAKEOVER_DATA_KEY) is not None or not same_serial(serial, self._takeover_merge_serial)
        ):
            return "already_configured"
        return None

    async def _async_submit_takeover(self) -> ConfigFlowResult:  # noqa: PLR0911 - one return per re-check outcome
        """Perform the takeover in the abort-safe order (R8 §2.1 "Disabling vs removing").

        Re-check (still stored, still allowed, not taken over elsewhere, no
        new conflict) → ``async_set_disabled_by(old_id, USER)`` → create (or
        merge). All re-checks read the stored entry fresh — the forms may have
        stood open for a while — and run **before** the disable, so they abort
        or offer the merge with nothing done. Anything raising after the
        disable re-enables the legacy entry before the error leaves, wrapped so
        an ``AbortFlow`` re-enables too — a failed takeover must never strand
        the user with a dead integration.
        """
        legacy = self._async_takeover_legacy()
        stored = self.hass.config_entries.async_get_entry(legacy.entry_id) if legacy is not None else None
        if legacy is None or stored is None:
            return self.async_abort(reason="legacy_entry_missing")
        if (reason := refusal_reason(legacy.variant)) is not None:
            return self.async_abort(reason=reason)
        merge_entry = self._async_takeover_merge_entry()
        if self._takeover_merge_id is not None and merge_entry is None:
            # The merge target disappeared while its form was open: re-run the
            # whole validation and decision rather than act on stale state.
            return await self.async_step_takeover_confirm()
        if reason := self._submit_conflict(legacy, merge_entry):
            return self.async_abort(reason=reason)
        if (
            merge_entry is None
            and (existing := self._async_takeover_existing(legacy, self._takeover_serial)) is not None
        ):
            # An entry claiming the serial appeared while the form was open —
            # typically this Miniserver's own DHCP card confirmed first. The
            # merge decision applies, exactly as when the conflict was seen
            # before the confirm form: an entry without takeover data gets the
            # merge offer, one with it still aborts ``already_configured``
            # (review r2-4).
            return await self._async_takeover_decide(legacy, existing)
        #: What the legacy entry's ``disabled_by`` was before this flow touches
        #: it — a user-disabled legacy entry stays disabled when the takeover
        #: fails, instead of being switched back on against the user's choice;
        #: and the rollback of a *succeeded* takeover restores it too (Q4/L6),
        #: which is why the record carries it.
        previous_disabler = stored.disabled_by
        if merge_entry is not None:
            # The merge path's order (R8 §2.3): record, disable, reload. There
            # is no update listener, so the update alone reloads nothing and
            # the adoption sees the legacy entry already disabled. The data and
            # options as they stand now are kept so the except path can undo
            # the record — a failed merge must leave no pending takeover on the
            # existing entry, or a retry would abort ``already_configured`` and
            # C.3's adoption would find a record over an enabled legacy entry.
            merge_previous: tuple[Mapping[str, Any], Mapping[str, Any]] | None = (
                dict(merge_entry.data),
                dict(merge_entry.options),
            )
            self.hass.config_entries.async_update_entry(
                merge_entry,
                data={
                    **merge_entry.data,
                    TAKEOVER_DATA_KEY: _takeover_record(legacy, merged=True, previous_disabler=previous_disabler),
                },
            )
        else:
            merge_previous = None
        try:
            await self.hass.config_entries.async_set_disabled_by(legacy.entry_id, ConfigEntryDisabler.USER)
            if merge_entry is None:
                await self._async_takeover_claim()
                return self.async_create_entry(
                    title=self._takeover_title or legacy.title,
                    data={
                        **self._async_takeover_data(legacy),
                        TAKEOVER_DATA_KEY: _takeover_record(legacy, previous_disabler=previous_disabler),
                    },
                    options=_carried_options(stored),
                )
            # A successful merge says so itself: "already configured" would read
            # like a failure at the end of work that succeeded (review 8). A
            # reload that returns False (the entry went to NotReady) does not
            # undo the record either: Home Assistant retries NotReady entries
            # by itself and C.3's adoption runs at the next successful setup,
            # so undoing here would race with the retry — the text therefore
            # says Home Assistant was **asked** to reload, not that it did
            # (review r2-6).
            await self.hass.config_entries.async_reload(merge_entry.entry_id)
            return self.async_abort(reason="takeover_merged")
        except Exception:
            if merge_previous is not None and merge_entry is not None:
                with suppress(UnknownEntry):
                    data, options = merge_previous
                    self.hass.config_entries.async_update_entry(merge_entry, data=data, options=options)
            with suppress(UnknownEntry):
                await self.hass.config_entries.async_set_disabled_by(legacy.entry_id, previous_disabler)
            raise
