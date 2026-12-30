"""Compatibility shims for taken-over entries: service aliases and legacy events (WP-C.6).

Taken-over users' automations keep working for one Home Assistant minor
release after their takeover (owner decision D11, K-49 in
``services-and-events.md`` §2 — that lifetime is **one minor release**, set by
the Home Assistant version, never by a day count), while the takeover review
issue tells them what to change. Everything here is removable cleanly: the
aliases by :func:`async_remove_legacy_aliases` (the rollback's first step, R8
§2.5), the events and inbound listeners by
:func:`async_remove_legacy_event_bridge` or by switching the entry's
``legacy_compat`` option off (the options flow reloads the entry).

Three surfaces, three gates:

* **Service aliases** (``services-and-events.md`` §1): ``loxone.<name>``
  forwarding to the new actions, registered only while a taken-over entry
  with its ``legacy_compat`` option on exists, and **never while a
  ``loxone`` entry could claim its own namespace** — none loaded, none
  enabled-and-about-to-load (the startup race, review H1); per name the
  name must be **free** (``hass.services.has_service``) and the reclaim
  removes only names whose handler is still ours. The alias table is
  :data:`LEGACY_SERVICE_MAP` below (B.28's table, moved here from the
  core-bound ``services.py`` in WP-P.20) and its field renames; the module
  registers from it and owns no second copy. The forwarder calls the
  target with ``blocking=True`` and the caller's ``context`` (R8 §4.1).
* **Legacy events** (``services-and-events.md`` §2, E-25): the same event
  *types* ``loxone_event`` and ``loxone_nfc_auth`` — users' ``recorder:
  exclude: event_types:`` lines keep working (R8 §4.2) — fired only for a
  taken-over entry whose ``legacy_compat`` option is on (default on, D11;
  fresh entries never see the option or the events), and silent while a
  ``loxone`` entry is loaded (the legacy integration owns the bus then,
  review M4). The payload is the
  frozen table of §2: exactly one uuid key per event, and ``entry_id``
  carrying the **legacy** entry's id (K-14) — automations filtered on the id
  they saw, not on ours. NFC credential states are dropped **before any
  payload is built**: the subscription set excludes the uuids the library's
  one SR-7.1 index (:attr:`StructureIndex.credential_state_uuids`) classifies
  as credential-bearing — the five names of ``foundation.md`` §10 — so this
  module never reimplements the filter.
* **Inbound events** (``loxone_send`` / ``loxone_send_secured``, §2
  "Inbound events"): listened to only while the option is on; a uuid must
  resolve to this entry alone — an ambiguity is logged and refused, never
  sent to both — and the command rides the same validation and awaited-reply
  grade as B.28's raw-command actions, including
  :meth:`MiniserverSession.secured_command` for the secured variant (library
  CG-F12-2); the visualisation password rides nothing else.

The deprecation issue: the takeover record's Home Assistant release
(:data:`TAKEOVER_KEY_HA_VERSION`) is compared to the running **minor
release** (K-49 — never a day count); once the running release is further
than the takeover's, ``takeover_shims_deprecated`` appears and the
migration guide is linked. The issue **is** the window's end (owner
decision, review M3): nothing here switches the shims off and no Home
Assistant version is named as a break — removal comes later, in an
integration release — and switching ``legacy_compat`` off deletes the
issue. The adoption records the running release itself
(:data:`TAKEOVER_KEY_HA_VERSION`, review L4) and the compat boot backfills
it for records adopted by a build that did not; a record still without a
version gets **no** issue — the shim
outlives its window rather than the owner getting a premature removal
warning (deviation and proposed C.3 write-side patch: WP-C.6 report).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, cast

import probatio
from aioloxone import Command, LoxoneArgumentError, LoxoneError, validate_command_path
from aioloxone.controls.security import NfcCodeTouch, nfc_timestamp
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.devices import async_apply_room_areas
from custom_components.loxone_miniserver.platform_setup import device_controls
from custom_components.loxone_miniserver.runtime import show_nfc_user_names, signal_connection
from custom_components.loxone_miniserver.services import (
    _LEGACY_FIELD_RENAMES,
    FIELD_CODE,
    FIELD_UUID,
    FIELD_VALUE,
    _control_by_uuid,
    _translate_service_error,
)
from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.const import __version__ as ha_version
from homeassistant.core import (
    CALLBACK_TYPE,
    Context,
    Event,
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import service as service_helpers
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util.hass_dict import HassKey

from . import TAKEOVER_DATA_KEY, TAKEOVER_KEY_HA_VERSION, TAKEOVER_KEY_LEGACY_ENTRY_ID
from .legacy import LEGACY_DOMAIN, legacy_compat_enabled

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone import MiniserverSession, Snapshot, StateValue
    from aioloxone.structure import Control, Structure
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

# ------------------------------------------------------------ the frozen interface strings

#: The legacy bus event re-published per pushed value (§2). The *type* is
#: reused so an install's ``recorder: exclude: event_types: [loxone_event]``
#: keeps excluding it (R8 §4.2).
LEGACY_EVENT_STATE: Final = "loxone_event"

#: The legacy per-authentication event (§2), superseded by the NFC access
#: event entity (``event.md`` §3) but kept for the window.
LEGACY_EVENT_NFC_AUTH: Final = "loxone_nfc_auth"

#: Events owners fire (YAML, automations) that the legacy integration listened
#: to (§2 "Inbound events"); part of the interface, unlike §3's signals.
LEGACY_EVENT_SEND: Final = "loxone_send"
LEGACY_EVENT_SEND_SECURED: Final = "loxone_send_secured"

#: The payload key carrying the config entry id — the **legacy** entry's id
#: while compat is on (K-14; ``services-and-events.md`` §2, E-25).
ATTR_ENTRY_ID_KEY: Final = "entry_id"

#: The ``loxone_nfc_auth`` payload keys (§2's frozen table, verbatim).
ATTR_UUID: Final = "uuid"
ATTR_NAME: Final = "name"
ATTR_USER: Final = "user"
ATTR_CODE_DATE: Final = "code_date"

#: The migration guide the deprecation issue links to (the manifest's
#: ``documentation`` URL plus the section anchor this package adds).
MIGRATION_URL: Final = (
    "https://github.com/smarthomelabs/ha-loxone-miniserver/blob/main/docs/integration.md#legacy-compatibility"
)

#: The ``historyDate`` state of a reader: the authentication marker. F#21's
#: WP-B.16 half settled the trigger ("a ``codeDate`` change (codes edited)
#: fires nothing"); the compat event rides the same stream as the new NFC
#: access event entity.
_NFC_HISTORY_DATE_STATE: Final = "historyDate"

# ------------------------------------------------------------------- the alias table


#: What each legacy ``loxone`` service becomes (C.6 builds its alias
#: registrations from this table and puts no logic of its own in it; the field
#: aliases themselves live on the new actions, Goal 5). Written by WP-B.28 in
#: ``services.py``; moved here in WP-P.20 (review P.20 item 3): core has no
#: ``loxone`` aliases, so the core-bound tree keeps no table of them. The
#: rename column still references the core actions' one field-rename table,
#: ``services._LEGACY_FIELD_RENAMES`` (review M2/Q1: one table, never two).
#: Each row is ``(target domain, target service, field renames)``:
#:
#: * ``target domain`` ``None`` — a **no-op alias** that returns success:
#:   ``loxone.refresh_token`` (C.6's no-op target, owner decision O5 default:
#:   the new session's supervisor refreshes its own token, there is nothing
#:   left to call).
#: * ``target service`` ``None`` (``sync_areas``) — not a service: the alias
#:   runs the ``foundation.md`` §1.4 area pass once
#:   (``.devices.async_apply_room_areas``), honouring the call's own
#:   ``create_areas`` for that run; the alias owns no logic beyond invoking it
#:   and reports what it applied (``services-and-events.md`` §1).
#: * ``reload`` — Home Assistant's own entry reload; while ``legacy_compat``
#:   is on, the id names the **legacy** entry (C.6 resolves it, K-14; absent
#:   means every entry of the domain). The new domain ships no action of
#:   either name (K-23).
#:
#: The three cover entity services keep name and target; their field set is
#: the entity target itself. There is no ``play_favorite`` row: favourites
#: play through ``media_player.play_media`` (``media_player.md`` §5).
LEGACY_SERVICE_MAP: Final[Mapping[str, tuple[str | None, str | None, Mapping[str, str]]]] = {
    # The rename column is the one _LEGACY_FIELD_RENAMES table (owner decision,
    # review M2/Q1): the legacy ``device`` field held an entity id, so both the
    # repair and the forwarded call say ``entity_id`` — two tables stating the
    # same rename drifted apart (this row said device_id), so there is one now.
    "event_websocket_command": (DOMAIN, "send_command", _LEGACY_FIELD_RENAMES),
    "event_secured_websocket_command": (DOMAIN, "send_secured_command", _LEGACY_FIELD_RENAMES),
    "enable_sun_automation": (DOMAIN, "enable_sun_automation", {}),
    "disable_sun_automation": (DOMAIN, "disable_sun_automation", {}),
    "quick_shade": (DOMAIN, "quick_shade", {}),
    "reload": ("homeassistant", "reload_config_entry", {"entry_id": "entry_id"}),
    "sync_areas": (DOMAIN, None, {"create_areas": "create_areas"}),
    "refresh_token": (None, None, {}),
}


# ----------------------------------------------------------------------- tracked state

#: The aliases this module registered, name to the very handler it registered,
#: so :func:`async_remove_legacy_aliases` removes only what it still owns —
#: a name a legacy integration took back survives (review H1).
LEGACY_ALIASES: HassKey[dict[str, Callable[[ServiceCall], Any]]] = HassKey(f"{DOMAIN}_legacy_aliases")
#: The running legacy event bridge per loaded entry id (WP-P.20: the core-bound
#: ``LoxoneRuntime`` carries no takeover field). Not a module global (audit M5):
#: it lives in ``hass.data`` under a typed key, an entry's bridge is added as the
#: last setup step and removed by that entry's own unload callback, so it never
#: outlives the entry's load.
LEGACY_BRIDGE_DATA: HassKey[dict[str, LegacyEventBridge]] = HassKey(f"{DOMAIN}_legacy_bridges")


def legacy_event_bridge(hass: HomeAssistant, entry_id: str) -> LegacyEventBridge | None:
    """Return the running legacy event bridge of the loaded entry *entry_id*, if it has one."""
    return hass.data.get(LEGACY_BRIDGE_DATA, {}).get(entry_id)


def _takeover_record(entry: LoxoneConfigEntry) -> dict[str, Any] | None:
    """Return the entry's takeover record, or ``None`` when the entry was never taken over."""
    record = entry.data.get(TAKEOVER_DATA_KEY)
    return cast("dict[str, Any] | None", record) if isinstance(record, dict) else None


def _legacy_compat_enabled(entry: LoxoneConfigEntry) -> bool:
    """Whether this entry keeps the legacy compat: the one predicate in :mod:`legacy` (D11)."""
    return legacy_compat_enabled(entry)


# ------------------------------------------------------------------------ service aliases

#: One description per alias, in the shape ``async_set_service_schema`` stores
#: (what a ``services.yaml`` entry would hold). These live here, not in
#: ``strings.json``: they describe services of the *legacy* domain, a
#: namespace this integration's translations do not reach, and they are
#: English source text in the same way ``services.yaml`` is (report §deviations).
_ALIAS_DESCRIPTIONS: Final[dict[str, dict[str, Any]]] = {
    "event_websocket_command": {
        "name": "Send a raw websocket command (deprecated)",
        "description": (
            "Deprecated compatibility alias for loxone_miniserver.send_command. It forwards the call "
            "unchanged and stays while the entry's legacy compatibility option is on; "
            "rename the call to loxone_miniserver.send_command."
        ),
        "fields": {
            "uuid": {"description": "The control's uuid."},
            "device": {"description": "An entity of the old Loxone integration."},
            "value": {"description": "The command path to send."},
        },
    },
    "event_secured_websocket_command": {
        "name": "Send a secured raw websocket command (deprecated)",
        "description": (
            "Deprecated compatibility alias for loxone_miniserver.send_secured_command. It forwards "
            "the call unchanged and stays while the entry's legacy compatibility option is on; "
            "rename the call to loxone_miniserver.send_secured_command."
        ),
        "fields": {
            "uuid": {"description": "The control's uuid."},
            "device": {"description": "An entity of the old Loxone integration."},
            "value": {"description": "The command path to send."},
            "code": {"description": "The visualisation password."},
        },
    },
    "enable_sun_automation": {
        "name": "Enable the sun automation (deprecated)",
        "description": (
            "Deprecated compatibility alias for loxone_miniserver.enable_sun_automation, forwarded "
            "unchanged. The sun-automation select entity is the primary control; the alias stays "
            "while the entry's legacy compatibility option is on."
        ),
        "target": {"entity": {"domain": "cover", "integration": DOMAIN}},
    },
    "disable_sun_automation": {
        "name": "Disable the sun automation (deprecated)",
        "description": (
            "Deprecated compatibility alias for loxone_miniserver.disable_sun_automation, forwarded "
            "unchanged. The sun-automation select entity is the primary control; the alias stays "
            "while the entry's legacy compatibility option is on."
        ),
        "target": {"entity": {"domain": "cover", "integration": DOMAIN}},
    },
    "quick_shade": {
        "name": "Quick shade (deprecated)",
        "description": (
            "Deprecated compatibility alias for loxone_miniserver.quick_shade, forwarded unchanged. "
            "It stays while the entry's legacy compatibility option is on."
        ),
        "target": {"entity": {"domain": "cover", "integration": DOMAIN}},
    },
    "reload": {
        "name": "Reload the Loxone integration (deprecated)",
        "description": (
            "Deprecated compatibility alias for Home Assistant's own entry reload. While the legacy "
            "compatibility option is on, entry_id may name the old Loxone config entry; it resolves "
            "to the entry that took it over. Omit it to reload every Loxone Miniserver entry. The "
            "alias stays while the entry's legacy compatibility option is on."
        ),
        "fields": {"entry_id": {"description": "The old or the new config entry id; omit for all."}},
    },
    "sync_areas": {
        "name": "Copy Loxone rooms to areas (deprecated)",
        "description": (
            "Deprecated compatibility alias for the areas option: it runs the room-to-area pass once, "
            "now, honouring create_areas for this run only. Areas follow the Loxone rooms on every "
            "setup and reload anyway; the alias stays while the entry's legacy compatibility option is on."
        ),
        "fields": {"create_areas": {"description": "Create areas for rooms that have none (this run only)."}},
    },
    "refresh_token": {
        "name": "Renew the session token (no replacement)",
        "description": (
            "Kept for one Home Assistant minor release after the takeover as a no-op that succeeds: "
            "the new integration's session refreshes its own token, so there is nothing left to "
            "call. Remove the call."
        ),
    },
}


def _forward_data(service: str, data: Mapping[str, Any]) -> dict[str, Any]:
    """Return the call data with the row's field renames applied (``LEGACY_SERVICE_MAP``)."""
    _domain, _target, renames = LEGACY_SERVICE_MAP[service]
    forwarded = dict(data)
    for old, new in renames.items():
        if old in forwarded:
            forwarded[new] = forwarded.pop(old)
    return forwarded


def _resolve_reload_entry_id(hass: HomeAssistant, passed: str) -> str:
    """Map a legacy entry id to its taken-over entry while that entry's compat is on (§2, K-14)."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        typed = cast("LoxoneConfigEntry", entry)
        record = _takeover_record(typed)
        if record is not None and record.get(TAKEOVER_KEY_LEGACY_ENTRY_ID) == passed and _legacy_compat_enabled(typed):
            return entry.entry_id
    return passed


async def _forward_reload(hass: HomeAssistant, data: Mapping[str, Any], context: Context | None) -> None:
    """``loxone.reload``: Home Assistant's own entry reload, legacy ids resolved (K-23/K-14).

    A passed ``entry_id`` may name the **legacy** entry while that entry's
    compat is on; absent means every loaded entry of this domain, which is
    what the legacy service reloaded when told no id (§1). The caller's
    context rides every forwarded call.
    """
    if ATTR_ENTRY_ID_KEY in data:
        await hass.services.async_call(
            "homeassistant",
            "reload_config_entry",
            {ATTR_ENTRY_ID_KEY: _resolve_reload_entry_id(hass, str(data[ATTR_ENTRY_ID_KEY]))},
            blocking=True,
            context=context,
        )
        return
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            await hass.services.async_call(
                "homeassistant",
                "reload_config_entry",
                {ATTR_ENTRY_ID_KEY: entry.entry_id},
                blocking=True,
                context=context,
            )


async def _run_sync_areas(hass: HomeAssistant, *, create_areas: bool) -> ServiceResponse:
    """``loxone.sync_areas``: run the ``foundation.md`` §1.4 area pass once per loaded entry.

    The alias owns no logic beyond invoking the pass (§1): the call's own
    ``create_areas`` governs **this run** only — the entry's ``areas`` option
    keeps governing the automatic pass — and the response reports what the
    run applied.
    """
    moved = 0
    created = 0
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is not ConfigEntryState.LOADED:
            continue
        typed = cast("LoxoneConfigEntry", entry)
        applied = await async_apply_room_areas(
            hass, typed, device_controls(typed.runtime_data.plan.entities), create_areas=create_areas
        )
        moved += applied["devices_moved"]
        created += applied["areas_created"]
    return {"devices_moved": moved, "areas_created": created}


async def _forward_alias(hass: HomeAssistant, service: str, call: ServiceCall) -> ServiceResponse:
    """One alias call: rename the fields per B.28's table, then hand the call to its target."""
    target_domain, target_service, _renames = LEGACY_SERVICE_MAP[service]
    if target_domain is None:  # refresh_token: the no-op that returns success (O5 default)
        return None
    data = _forward_data(service, call.data)
    if target_service is None:  # sync_areas: not a service — one run of the area pass
        return await _run_sync_areas(hass, create_areas=bool(data.get("create_areas", False)))
    if target_domain == "homeassistant":  # reload: the legacy-id resolution lives here
        await _forward_reload(hass, data, call.context)
        return None
    await hass.services.async_call(target_domain, target_service, data, blocking=True, context=call.context)
    return None


def _build_forwarder(service: str) -> Any:
    """Build the forwarder of one legacy service name (``service`` is bound per handler)."""

    async def forward(call: ServiceCall) -> ServiceResponse:
        """Rename and forward; ``context`` preserved, ``blocking=True`` (R8 §4.1)."""
        return await _forward_alias(call.hass, service, call)

    return forward


@callback
def async_reassess_legacy_aliases(hass: HomeAssistant, *, unloading_entry_id: str | None = None) -> None:
    """Register or remove the ``loxone.*`` aliases (owner decision, review round 1).

    Registered only while at least one **taken-over** entry keeps its
    ``legacy_compat`` option on (owner decision, review H2/Q3 — the CHANGELOG
    and ``docs/integration.md`` already said the aliases answer "while it is
    on"; the code now does), and never while a ``loxone`` entry could claim
    its own namespace: **loaded now, or enabled and about to load**. The
    second half is the startup race (review H1): a merely-not-yet-loaded
    enabled entry's integration registers its names moments later, and a
    forwarder of ours parked there would take over its interface — so the
    "a legacy entry exists" branch of round 1 (from a quote of §1 this
    package invented, decision doc §2) is gone, and every state that
    does not qualify now *removes* what we registered (the re-checks at
    ``homeassistant_started`` and our entry setups run this same function,
    so an alias set from an earlier, emptier moment does not linger; the
    options flow reloads the entry, so switching the option off lands here,
    and an unload lands here too — removal unloads before it finishes, and
    during the unload hook the entry still stands LOADED in the list, so
    `unloading_entry_id` names it and the last taken-over entry leaving the
    install takes the aliases with it (review L5).
    Idempotent both directions: adds what became free, never doubles, never
    touches a foreign registration.
    """
    legacy_owns_namespace = any(
        entry.state is ConfigEntryState.LOADED or entry.disabled_by is None
        for entry in hass.config_entries.async_entries(LEGACY_DOMAIN)
    )
    compat_wanted = any(
        candidate.entry_id != unloading_entry_id
        and candidate.state is not ConfigEntryState.NOT_LOADED
        and _legacy_compat_enabled(cast("LoxoneConfigEntry", candidate))
        for candidate in hass.config_entries.async_entries(DOMAIN)
    )
    if legacy_owns_namespace or not compat_wanted:
        async_remove_legacy_aliases(hass)
        return
    tracked: dict[str, Callable[[ServiceCall], Any]] = hass.data.setdefault(LEGACY_ALIASES, {})
    for service in LEGACY_SERVICE_MAP:
        if service in tracked or hass.services.has_service(LEGACY_DOMAIN, service):
            continue
        handler = _build_forwarder(service)
        if service == "sync_areas":
            service_helpers.async_register_admin_service(
                hass,
                LEGACY_DOMAIN,
                service,
                handler,
                schema=probatio.Schema({probatio.Optional("create_areas"): cv.boolean}),
                supports_response=SupportsResponse.OPTIONAL,
            )
            # Track the wrapper Home Assistant installed so removal still checks ownership.
            handler = hass.services.async_services_for_domain(LEGACY_DOMAIN)[service].job.target
        else:
            hass.services.async_register(LEGACY_DOMAIN, service, handler)
        service_helpers.async_set_service_schema(hass, LEGACY_DOMAIN, service, _ALIAS_DESCRIPTIONS[service])
        tracked[service] = handler


@callback
def async_remove_legacy_aliases(hass: HomeAssistant) -> None:
    """Remove exactly the aliases this module registered; anything else stays (R8 §2.5 step 1).

    A name is removed only while the registered handler is still the one this
    module handed over: if the legacy integration took its name back, that
    service is *its* interface and this reclaim must leave it running
    (review H1 — the old tracked-name set deleted whatever answer stood
    there, including the legacy integration's own).
    """
    tracked: dict[str, Callable[[ServiceCall], Any]] = hass.data.setdefault(LEGACY_ALIASES, {})
    registered = hass.services.async_services_for_domain(LEGACY_DOMAIN)
    for service, handler in list(tracked.items()):
        current = registered.get(service)
        if current is not None and current.job.target is handler:
            hass.services.async_remove(LEGACY_DOMAIN, service)
        tracked.pop(service, None)


# ---------------------------------------------------------------- the one alias home (audit M2, P.18)


def async_setup_legacy_shims(hass: HomeAssistant) -> None:
    """Set up the single home of the ``loxone.*`` aliases: they are decided here and nowhere else.

    Called once from the domain's ``async_setup``, like the actions
    (``action-setup``). From here the reassessment runs on every signal the
    config-entry system emits — start, and any entry of any domain added,
    removed or updated (:data:`SIGNAL_CONFIG_ENTRY_CHANGED`, which covers a
    foreign ``loxone`` entry appearing, being disabled or having its options
    changed, and our own takeover record or compat option being written) —
    plus the one moment the config-entry system emits no signal for: an
    entry's load state, forwarded by the integration through
    :func:`async_note_legacy_entry`. Registration and removal live in
    :func:`async_reassess_legacy_aliases` alone; the whole section is the seam
    P.20 hands to the custom overlay, and the core build never carries it.
    Listeners run for the life of the process: the integration is never
    unloaded and the aliases are domain-scoped, like the actions.
    """
    async_reassess_legacy_aliases(hass)
    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _started_recheck(hass))
    async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _entry_changed_recheck(hass))


@callback
def _started_recheck(hass: HomeAssistant) -> Callable[[Event], None]:
    """Return the started-listener that re-runs the alias re-check (``hass`` bound by the closure)."""

    @callback
    def recheck(_event: Event) -> None:
        """Re-evaluate on start: register what is free, remove what a now-loaded legacy entry owns."""
        async_reassess_legacy_aliases(hass)

    return recheck


@callback
def _entry_changed_recheck(hass: HomeAssistant) -> Callable[[ConfigEntryChange, ConfigEntry], None]:
    """Return the dispatcher listener that re-runs the alias re-check on any config-entry change."""

    @callback
    def recheck(_change: ConfigEntryChange, _entry: ConfigEntry) -> None:
        async_reassess_legacy_aliases(hass)

    return recheck


@callback
def async_note_legacy_entry(hass: HomeAssistant, entry_id: str, *, unloading: bool = False) -> None:
    """Forward the one moment core emits no signal for: this entry's load state changed.

    The integration's entry setup and unload call this (the two moments the
    compat window can open or close without any ``ConfigEntryChange``); it
    only ever reaches :func:`async_reassess_legacy_aliases`, which still owns
    the whole decision. ``unloading`` names the entry that is leaving: during
    the unload hook it still stands LOADED in the list, and the last
    taken-over entry leaving the install takes the aliases with it (review L5).
    """
    async_reassess_legacy_aliases(hass, unloading_entry_id=entry_id if unloading else None)


# ------------------------------------------------------------------- the legacy event bridge


@dataclass(kw_only=True)
class _ReaderState:
    """One reader's auth-event state: a ``historyDate`` baseline and the latest ``lastuser``."""

    control: NfcCodeTouch
    history_uuid: str
    last_user_uuid: str | None
    baseline: Any = None
    armed: bool = False
    last_user: str | None = None


class LegacyEventBridge:
    """The legacy ``loxone_event`` / ``loxone_nfc_auth`` feed, opt-in for one taken-over entry.

    Per-value payloads (``services-and-events.md`` §2, E-25): the library
    delivers one value per uuid, so a push that carried *n* values arrives as
    *n* events, each naming exactly its own uuid. NFC credential states are
    dropped **before any payload is built** — the subscription set excludes
    the uuids the library's SR-7.1 index classifies as credential-bearing —
    and whole-table pushes (weather, daytimer) arrive on the session's event
    stream, not as per-uuid values, so they have no single value to key a
    payload after and fire nothing (both are exactly the §2 rules).
    """

    def __init__(self, hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
        """Bind to one taken-over entry; nothing is subscribed until :meth:`async_setup`."""
        self._hass = hass
        self._entry = entry
        self._unsubs: list[CALLBACK_TYPE] = []
        self._readers: list[_ReaderState] = []
        record = _takeover_record(entry)
        self._legacy_entry_id = str((record or {}).get(TAKEOVER_KEY_LEGACY_ENTRY_ID, ""))

    def async_setup(self) -> None:
        """Subscribe every non-credential value stream and the two inbound bus events."""
        runtime = self._entry.runtime_data
        session = runtime.session
        snapshot = session.snapshot()
        for uuid in _value_streams(runtime.structure, include_names=show_nfc_user_names(self._entry)):
            self._unsubs.append(session.subscribe(uuid, self._state_handler(uuid)))
        for control in runtime.structure.all_controls.values():
            if isinstance(control, NfcCodeTouch) and _NFC_HISTORY_DATE_STATE in control.states:
                self._setup_reader(session, control, snapshot)
        self._unsubs.append(
            async_dispatcher_connect(self._hass, signal_connection(self._entry.entry_id), self._on_connection)
        )
        self._unsubs.append(self._hass.bus.async_listen(LEGACY_EVENT_SEND, self._async_on_send))
        self._unsubs.append(self._hass.bus.async_listen(LEGACY_EVENT_SEND_SECURED, self._async_on_send))

    def async_teardown(self) -> None:
        """Release every subscription; run by the unload and by the removal API."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self._readers.clear()
        ir.async_delete_issue(self._hass, DOMAIN, self._secured_issue_id)

    @property
    def _secured_issue_id(self) -> str:
        """One warning for the entry that received a secured event."""
        return f"legacy_send_secured_{self._entry.entry_id}"

    # ------------------------------------------------------------------ loxone_event

    def _legacy_is_loaded(self) -> bool:
        """Whether a ``loxone`` entry is loaded — then the compat events stay silent (review M4).

        ``docs/integration.md`` states it as promised behaviour: while the old
        integration is installed **and loaded** it keeps its own name space,
        and it fires ``loxone_event`` itself — ours beside it would trigger
        every legacy-id-filtered automation twice. Checked per value, not at
        setup: the silence ends the moment the legacy integration stops.
        """
        return bool(self._hass.config_entries.async_loaded_entries(LEGACY_DOMAIN))

    def _state_handler(self, uuid: str) -> Any:
        """Build the subscriber of one uuid: fire §2's payload — exactly one uuid key plus ``entry_id``."""

        @callback
        def fire(value: StateValue) -> None:
            if self._legacy_is_loaded():
                return
            self._hass.bus.async_fire(LEGACY_EVENT_STATE, {uuid: value.value, ATTR_ENTRY_ID_KEY: self._legacy_entry_id})

        return fire

    @callback
    def _on_connection(self, connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Unarm every reader on a loss: the first value after a reconnect is a baseline, not an auth (§2)."""
        if not connected:
            for reader in self._readers:
                reader.armed = False
                reader.baseline = None

    # ------------------------------------------------------------------ loxone_nfc_auth

    def _setup_reader(self, session: MiniserverSession, control: NfcCodeTouch, snapshot: Snapshot | None) -> None:
        """Subscribe one reader; the seeded ``historyDate`` is its baseline, so nothing fires at connect."""
        history_uuid = control.states[_NFC_HISTORY_DATE_STATE]
        last_user_uuid = control.last_user_state_uuid if show_nfc_user_names(self._entry) else None
        reader = _ReaderState(control=control, history_uuid=history_uuid, last_user_uuid=last_user_uuid)
        if snapshot is not None and (seeded := snapshot.states.get(history_uuid)) is not None:
            reader.baseline = seeded.value
            reader.armed = True
        if snapshot is not None and last_user_uuid is not None and (user := snapshot.states.get(last_user_uuid)):
            reader.last_user = user.value if isinstance(user.value, str) else None
        self._readers.append(reader)
        self._unsubs.append(session.subscribe(history_uuid, self._history_handler(reader)))
        if last_user_uuid is not None:
            self._unsubs.append(session.subscribe(last_user_uuid, self._last_user_handler(reader)))

    def _history_handler(self, reader: _ReaderState) -> Any:
        """One ``historyDate`` value: baseline or edge — a change *is* the authentication (§2).

        The auth-event trigger settled by F#21 (WP-B.16 half): ``historyDate``
        marks the access; a ``codeDate`` change marks edited codes and fires
        nothing. ``code_date`` carries the stamp as ISO-8601 UTC, falling back
        to the raw string when unparseable (epoch question open on the
        library's ``LC-A.10-4``); ``user`` is the latest ``lastuser`` text,
        ``null`` when names are hidden or none was received yet.
        """

        @callback
        def on_history(value: StateValue) -> None:
            if self._legacy_is_loaded():
                # The silence rule of _on_connection: values heard while the legacy
                # integration owns the bus are no auth material — the first value
                # after it stops rebaselines instead of firing (review M4).
                reader.armed = False
                reader.baseline = None
                return
            if not reader.armed:
                reader.baseline = value.value
                reader.armed = True
                return
            if value.value == reader.baseline:
                return
            reader.baseline = value.value
            stamp = nfc_timestamp(value.value)
            code_date = stamp.isoformat() if stamp is not None else str(value.value)
            self._hass.bus.async_fire(
                LEGACY_EVENT_NFC_AUTH,
                {
                    ATTR_UUID: reader.control.uuid_action,
                    ATTR_NAME: reader.control.name,
                    ATTR_USER: reader.last_user,
                    ATTR_CODE_DATE: code_date,
                    ATTR_ENTRY_ID_KEY: self._legacy_entry_id,
                },
            )

        return on_history

    def _last_user_handler(self, reader: _ReaderState) -> Any:
        """Track the latest ``lastuser`` text; anything that is not text is no user yet (§2)."""

        @callback
        def on_user(value: StateValue) -> None:
            reader.last_user = value.value if isinstance(value.value, str) else None

        return on_user

    # ------------------------------------------------------------------ inbound loxone_send

    async def _async_on_send(self, event: Event) -> None:
        """Honour one user-fired ``loxone_send``/``loxone_send_secured`` (§2's K-13 gate set).

        Refused, in order: while a ``loxone`` entry is loaded (that
        integration listens to these itself), when the payload does not carry
        the strings the event names, when the uuid is not sent **here**
        (:meth:`_resolve_target`: unknown, routed to another entry's bridge,
        or ambiguous across two), and when the value fails B.28's
        validation. A command
        the Miniserver refuses is awaited (the legacy fire-and-forget is not
        reproduced) and lands as a translated warning naming the uuid — a
        fired event has no caller to raise to, and an unretrieved task
        exception is the one outcome Home Assistant must never show (report
        §deviations on spec §2's "raises into the firing automation's
        context, logged"). The visualisation password is in no log line.
        """
        if self._legacy_is_loaded():
            _LOGGER.debug("Ignoring a %s event: a legacy loxone entry is loaded", event.event_type)
            return
        data: Mapping[str, Any] = event.data or {}
        uuid = data.get(FIELD_UUID)
        value = data.get(FIELD_VALUE)
        if not isinstance(uuid, str) or not isinstance(value, str):
            _LOGGER.info("A %s event carried no usable uuid/value and was ignored", event.event_type)
            return
        secured = event.event_type == LEGACY_EVENT_SEND_SECURED
        code: str | None = None
        if secured:
            raw_code = data.get(FIELD_CODE)
            if not isinstance(raw_code, str):
                # The code itself is never logged, echoed or stored (§1).
                _LOGGER.info("A loxone_send_secured event carried no string code and was ignored")
                return
            code = raw_code
        control = self._resolve_target(uuid)
        if control is None:
            return
        if secured:
            ir.async_create_issue(
                self._hass,
                DOMAIN,
                self._secured_issue_id,
                config_entry_id=self._entry.entry_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="legacy_send_secured",
            )
        try:
            command = Command(uuid=control.uuid_action, action=validate_command_path(value))
        except (HomeAssistantError, LoxoneArgumentError) as err:
            # §2: the value is "validated exactly as §1's raw-command actions are" — the
            # library's validate_command_path refuses it before the wire (LoxoneArgumentError,
            # its fixed reason; the value is never in the message) (review M1, aioloxone 0.2.0).
            # A fired event has no caller to raise to, so it lands as the refusal warning.
            _LOGGER.info("A %s command for uuid %s was refused: %s", event.event_type, uuid, str(err))
            return
        try:
            if code is not None:
                await self._entry.runtime_data.session.secured_command(command, code)
            else:
                await self._entry.runtime_data.session.command(command)
        except LoxoneError as err:
            _LOGGER.info(
                "A %s command for uuid %s failed: %s",
                event.event_type,
                uuid,
                str(_translate_service_error(err)),  # translated; the code is never in it
            )

    def _resolve_target(self, uuid: str) -> Control | None:
        """Return the control of *this* entry to send to, after §2's routing refusals (logged there).

        Refused with a log line: a uuid no loaded entry of this domain owns
        (warning — the caller named something unknown), a uuid that lives in
        **another** loaded entry only (debug: routed to that entry's bridge,
        review L3 — every bridge hears every event, and a routed send is not
        a refusal), and a uuid two entries own (warning, K-13: sent to
        neither).
        """
        control = _control_by_uuid(self._entry, uuid)
        if control is None:
            if self._another_entry_owns(uuid):
                _LOGGER.debug("Uuid %s belongs to another Miniserver entry; not this bridge's to send", uuid)
            else:
                _LOGGER.info("A loxone_send event named uuid %s, which this Miniserver does not have", uuid)
            return None
        if self._another_entry_owns(uuid):
            _LOGGER.warning("Uuid %s lives in more than one Miniserver; the command was sent to neither", uuid)
            return None
        return control

    def _another_entry_owns(self, uuid: str) -> bool:
        """Whether another loaded entry of this domain has this uuid (K-13 and the L3 routing rule).

        With this entry owning it too the uuid is ambiguous — refuse, never
        double; with this entry *not* owning it the uuid is simply routed to
        that other entry's bridge, which is not a warning from here.
        """
        return any(
            other.entry_id != self._entry.entry_id
            and other.state is ConfigEntryState.LOADED
            and _control_by_uuid(cast("LoxoneConfigEntry", other), uuid) is not None
            for other in self._hass.config_entries.async_entries(DOMAIN)
        )


def _value_streams(structure: Structure, *, include_names: bool = False) -> list[str]:
    """Exclude credentials and, by default, NFC user names before subscribing (§2).

    The one credential list is the library's SR-7.1 index — this filter
    consults it and carries no names of its own (``foundation.md`` §10: one
    list, and the shim may not lean on a shorter one). The index is
    lower-cased, a structure file may not be, so the comparison is made
    case-insensitive exactly as ``sensor.py`` does (review L2, probe P9):
    the guarantee is that a credential state is never subscribed **in any
    spelling**.
    """
    uuids: set[str] = set(structure.global_states.states.values())
    excluded = set(structure.index.credential_state_uuids)
    for control in structure.all_controls.values():
        uuids.update(control.states.values())
        if not include_names and isinstance(control, NfcCodeTouch) and (uuid := control.last_user_state_uuid):
            excluded.add(uuid.lower())
    return sorted(uuid for uuid in uuids if uuid.lower() not in excluded)


async def async_setup_legacy_event_bridge(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Start (or restart) one entry's legacy compat: version record, deprecation issue, bridge.

    Called from the entry setup after the runtime exists. Does nothing for a
    fresh entry or an entry whose option is off — and *closes* a stale
    deprecation issue in that case, because the owner who switches compat off
    has ended the window and must not keep being told about it (review M3,
    probe P4). A stale bridge of a previous setup is torn down first, so a
    reload never doubles the events.
    """
    record = _takeover_record(entry)
    if record is None or not _legacy_compat_enabled(entry):
        ir.async_delete_issue(hass, DOMAIN, _deprecation_issue_id(entry))
        return
    async_remove_legacy_event_bridge(hass, entry)
    if not str(record.get(TAKEOVER_KEY_HA_VERSION, "")):
        updated = {**record, TAKEOVER_KEY_HA_VERSION: ha_version}
        hass.config_entries.async_update_entry(entry, data={**entry.data, TAKEOVER_DATA_KEY: updated})
        record = updated
    _async_raise_shims_deprecated(hass, entry, record)
    bridge = LegacyEventBridge(hass, entry)
    bridge.async_setup()
    hass.data.setdefault(LEGACY_BRIDGE_DATA, {})[entry.entry_id] = bridge  # audit M5: no module global
    entry.async_on_unload(lambda: async_remove_legacy_event_bridge(hass, entry))


@callback
def async_remove_legacy_event_bridge(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Remove one entry's legacy events and inbound listeners (R8 §2.5 step 1).

    The rollback (``takeover/rollback.py``) may call this for an entry that is
    not loaded, which has no bridge: then nothing happens.
    """
    bridge = hass.data.get(LEGACY_BRIDGE_DATA, {}).pop(entry.entry_id, None)
    if bridge is not None:
        bridge.async_teardown()


# ------------------------------------------------------------------------- deprecation


def _minor(version: str) -> tuple[int, int] | None:
    """``(year, minor)`` of a Home Assistant version string, or ``None`` when it is not one.

    K-49 counts **minor releases**, not days: ``2026.11.0`` and a ``2026.11b0``
    floor both read as ``(2026, 11)``; anything else is not a release a
    deprecation may be timed on. The tuple ordering follows Home Assistant's
    calendar (``2027.1`` is past ``2026.12``), which is what the comparison
    below needs — there is nothing to compute about the *next* release,
    because removal is not tied to a Home Assistant version (owner decision).
    """
    parts = version.split(".")
    if len(parts) < 2:  # noqa: PLR2004 - a release is <year>.<minor>[.<patch>]
        return None
    try:
        return int(parts[0]), int(parts[1].split("b", maxsplit=1)[0].split("dev", maxsplit=1)[0])
    except ValueError:
        return None


def _deprecation_issue_id(entry: LoxoneConfigEntry) -> str:
    """One issue per entry: several Miniservers can be taken over on different releases."""
    return f"takeover_shims_deprecated_{entry.entry_id}"


@callback
def _async_raise_shims_deprecated(hass: HomeAssistant, entry: LoxoneConfigEntry, record: dict[str, Any]) -> None:
    """Raise ``takeover_shims_deprecated`` once the running release is past the takeover's.

    The takeover's release is read from the record, never inferred from a day
    count (K-49; ``services-and-events.md`` §2: "no day-count variant of this
    rule anywhere"). Missing or unreadable → no issue: the shim may outlive
    its window, the owner must not be told it ends before it does.

    The issue **is** the window's end (owner decision, review M3): this
    integration never switches the shims off by itself and never removes
    them on a Home Assistant version, so the issue names no
    ``breaks_in_ha_version`` and its text promises removal "in a future
    release of this integration" only — round 1 claimed a break in the
    release after the takeover even while running two releases past it
    (probe P4: ``breaks_in 2026.12`` shown on 2027.2). Home Assistant
    deletes the issue with the entry; the compat switch deletes it when
    the owner closes the window themselves.
    """
    recorded = _minor(str(record.get(TAKEOVER_KEY_HA_VERSION, "")))
    running = _minor(ha_version)
    if recorded is None or running is None or running <= recorded:
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        _deprecation_issue_id(entry),
        config_entry_id=entry.entry_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="takeover_shims_deprecated",
        translation_placeholders={"migration_url": MIGRATION_URL},
    )
