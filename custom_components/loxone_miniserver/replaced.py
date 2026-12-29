"""The "Miniserver replaced" repair: re-key an entry onto the device that took its place (D-3).

Reconfigure never adopts another serial — ``unique_id_mismatch`` is its last
word (audit M1: core's pattern is the abort and nothing more). What stays
user-fixable is the **repair**: when a *different* serial answers at the
entry's stored address, setup raises :class:`~.exceptions.MiniserverReplacedError`
and this module's card stands on the entry
(:func:`.issues.async_raise_miniserver_replaced`).

**Fix flow** (:class:`MiniserverReplacedFixFlow`, registered under the
``miniserver_replaced`` issue prefix like B.29's other fix flows): a password
form that requires fresh confirmation if the candidate changes. The API-key probe
runs first and its serial decides:

* a serial **another entry already owns**: abort ``already_configured``, no
  login, no token, nothing changed;
* the **entry's own** serial answering again (the box went back, or the address
  was fixed after all): the flow simply re-authenticates — the migration below
  matches nothing and the card goes away;
* a **new** serial: log in, then :func:`async_adopt_serial` moves this entry's
  identity to it.

**Re-key, not recreate** (owner decision D-3, replacing WP-C.4's nested-flow
replacement): the entry keeps existing, so every entity id, its history, the
areas and the owner's value links stay. What carries the old serial moves
in place to the new one:

* the hub device: identifier ``(loxone_miniserver, <serial>)``, its
  ``serial_number`` and the MAC connection the serial stands for (D-2);
* every entity record whose unique id is ``<serial>-…`` — the four
  ``miniserver_diag`` rows, the health, weather and notification ids; the
  serial is the first ``-``-separated field and never contains a ``-`` itself,
  so control-uuid ids can never be caught;
* the entry's ``unique_id``, and its data: the password just proven and the
  token it earned, replacing the old token pair.

Then the entry reloads against the new Miniserver; the control entities are
rebuilt from the **new** box's structure — same project: same uuids, same
entity ids, history continues; different project: what it does not report
simply does not come back. No repair issue is deleted by hand: the repairs
flow removes the card when the fix flow finishes
(``services-and-events.md`` §4).
"""

import logging
from typing import TYPE_CHECKING, Any, cast

import probatio
from aioloxone import MiniserverClient
from homeassistant.components.repairs import RepairsFlow
from homeassistant.const import CONF_PASSWORD, CONF_SSL, CONF_USERNAME, CONF_VERIFY_SSL
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, format_mac
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .config_flow import _FIRMWARE_PLACEHOLDER, _flow_error, _without_token
from .const import DEFAULT_SSL, DEFAULT_VERIFY_SSL, DOMAIN
from .devices import miniserver_url
from .entry import async_discard_token, probe, schedule_token_cleanup
from .issues import ISSUE_DATA_ENTRY_ID, ISSUE_KEY_REPLACED, async_replaced_serial
from .repairs import IssueData, register_fix_flow
from .runtime import auth_failure_ledger
from .serial import same_serial

if TYPE_CHECKING:
    from homeassistant.components.repairs.models import RepairsFlowResult
    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: The fix flow's password field: the same selector the config flow uses.
_PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password"))


async def async_adopt_serial(hass: HomeAssistant, entry: LoxoneConfigEntry, new_serial: str) -> None:
    """Move *entry*'s registered identity from its stored serial to *new_serial* (D-3).

    Registry records are re-keyed in place — :meth:`er.EntityRegistry.async_update_entity`
    with ``new_unique_id``, :meth:`dr.DeviceRegistry.async_update_device` with
    ``new_identifiers`` — so device links, entity ids, history and statistics
    survive; only the unique ids change spelling. Idempotent: run again with the
    same *new_serial* and nothing matches the old serial any more.
    """
    old_serial = entry.unique_id
    dev_reg = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
        hub = next((value for kind, value in device.identifiers if kind == DOMAIN), None)
        if hub is None or not same_serial(hub, old_serial):
            continue  # control devices carry uuids, never the serial
        dev_reg.async_update_device(
            device.id,
            new_identifiers={(DOMAIN, new_serial)},
            serial_number=new_serial,
            # the serial is the MAC (D-2): the connection follows the new box too
            new_connections={(CONNECTION_NETWORK_MAC, format_mac(new_serial))},
        )
    ent_reg = er.async_get(hass)
    for record in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        prefix, sep, rest = record.unique_id.partition("-")
        if sep and same_serial(prefix, old_serial):
            ent_reg.async_update_entity(record.entity_id, new_unique_id=f"{new_serial}-{rest}")
    hass.config_entries.async_update_entry(entry, unique_id=new_serial)


def _entry_with_serial(hass: HomeAssistant, serial: str) -> LoxoneConfigEntry | None:
    """Return the domain's entry whose unique id names *serial* (the config flow's rule)."""
    for candidate in hass.config_entries.async_entries(DOMAIN):
        if same_serial(candidate.unique_id, serial):
            return candidate
    return None


class MiniserverReplacedFixFlow(RepairsFlow):
    """Re-key the entry onto the Miniserver that answered in its place."""

    _candidate: str = ""

    def _entry(self) -> LoxoneConfigEntry | None:
        """Return the entry the card is bound to, or ``None`` when it is gone."""
        entry_id = (self.data or {}).get(ISSUE_DATA_ENTRY_ID)
        if not isinstance(entry_id, str):
            return None
        entry = self.hass.config_entries.async_get_entry(entry_id)
        return cast("LoxoneConfigEntry | None", entry)

    def _placeholders(self, entry: LoxoneConfigEntry) -> dict[str, str]:
        """Return the description placeholders of the password form (never a credential).

        The firmware floor rides along for the ``firmware_unsupported`` error
        text, the one error of :func:`._flow_error` that names a value.
        """
        return _FIRMWARE_PLACEHOLDER | {
            "username": str(entry.data.get(CONF_USERNAME, "")),
            "old_serial": str(entry.unique_id or ""),
            "new_serial": self._candidate,
        }

    async def async_step_init(self, user_input: None = None) -> RepairsFlowResult:  # noqa: ARG002 - the flow step signature
        """Ask for the new Miniserver's password."""
        entry = self._entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        self._candidate = async_replaced_serial(self.hass, entry)
        return self._confirm_form(entry)

    def _confirm_form(self, entry: LoxoneConfigEntry, error: str | None = None) -> RepairsFlowResult:
        """Show the candidate the next submit will be allowed to adopt."""
        # The form is ``confirm``: core re-invokes the *shown* step on submit,
        # and the takeover's fix flows use the same init-shows-confirm shape.
        return self.async_show_form(
            step_id="confirm",
            data_schema=probatio.Schema({probatio.Required(CONF_PASSWORD): _PASSWORD}),
            errors={"base": error} if error else {},
            description_placeholders=self._placeholders(entry),
        )

    async def async_step_confirm(self, user_input: dict[str, Any]) -> RepairsFlowResult:
        """Probe, decide, log in, re-key, reload: the whole fix in one submit.

        One validation, one broad catch mapped by :func:`._flow_error` (the
        config flow's m6 rule); a refusal shows the form again with the error
        and has changed nothing. A probe that cannot provide a serial shows
        ``cannot_connect`` so the user can retry the same repair.
        """
        entry = self._entry()
        if entry is None:
            return self.async_abort(reason="entry_not_found")
        password = str(user_input[CONF_PASSWORD])
        data = {**_without_token(entry.data), CONF_PASSWORD: password}
        session: MiniserverClient | None = None
        serial = ""
        try:
            use_tls = bool(data.get(CONF_SSL, DEFAULT_SSL))
            http = async_get_clientsession(self.hass, verify_ssl=bool(data.get(CONF_VERIFY_SSL, DEFAULT_VERIFY_SSL)))
            url = str(miniserver_url(data))
            info = await probe(http, url, ssl=False if not use_tls else None)
            serial = info.serial
            if not same_serial(serial, entry.unique_id) and _entry_with_serial(self.hass, serial) is not None:
                # A box configured elsewhere already: no login, no token (the flow's rule).
                return self.async_abort(reason="already_configured", description_placeholders={"new_serial": serial})
            if not same_serial(serial, entry.unique_id) and not same_serial(serial, self._candidate):
                self._candidate = serial
                return self._confirm_form(entry)
            session = MiniserverClient(
                http,
                url,
                user=str(data[CONF_USERNAME]),
                password=password,
                ssl=None if use_tls else False,
                auth_failures=auth_failure_ledger(self.hass, entry.entry_id),
            )
            await session.connect()
            if session.probe is None or not same_serial(serial, session.probe.serial):
                await async_discard_token(session)
                return self._confirm_form(entry, "cannot_connect")
        except Exception as err:  # noqa: BLE001 - mapped (and the unexpected logged) by _flow_error
            return self._confirm_form(entry, _flow_error(err))
        else:
            result = await self._async_finish(entry, serial, data, session)
        finally:
            if session is not None:
                await session.close()
        if result["type"] is FlowResultType.CREATE_ENTRY:
            await self.hass.config_entries.async_reload(entry.entry_id)
        return result

    async def _async_finish(
        self, entry: LoxoneConfigEntry, serial: str, data: dict[str, Any], session: MiniserverClient
    ) -> RepairsFlowResult:
        """Recheck ownership after login, before changing any registry."""
        token = session.token
        mapping = token.to_mapping() if token is not None else {}
        if self._entry() is not entry:
            await async_discard_token(session)
            return self.async_abort(reason="entry_not_found")
        previous = entry.data if same_serial(serial, entry.unique_id) else None
        if previous is None:
            if _entry_with_serial(self.hass, serial) is not None:
                await async_discard_token(session)
                return self.async_abort(reason="already_configured", description_placeholders={"new_serial": serial})
            await async_adopt_serial(self.hass, entry, serial)
        self.hass.config_entries.async_update_entry(entry, data={**data, **mapping})
        if previous is not None:
            schedule_token_cleanup(self.hass, entry, previous)
        return self.async_create_entry(title="", data={})


def _replaced_flow(hass: HomeAssistant, issue_id: str, data: IssueData) -> RepairsFlow:  # noqa: ARG001 - the registry's factory shape
    """Return the replaced fix flow; the manager supplies ``hass``, context and data."""
    return MiniserverReplacedFixFlow()


register_fix_flow(ISSUE_KEY_REPLACED, _replaced_flow)
