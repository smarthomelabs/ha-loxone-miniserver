"""The typed runtime data of a config entry, and its one connection signal.

``entry.runtime_data`` is a :class:`LoxoneRuntime` and nothing else holds a
Miniserver's live objects: nothing goes into ``hass.data[DOMAIN]`` and nothing
is stamped onto the ``ConfigEntry`` (R7 ``runtime-data``). Every signature
that takes this integration's entry uses the :data:`LoxoneConfigEntry` alias.

**Availability is one signal per entry** (``foundation.md`` §3). The choice
between a dispatcher signal and a listener list on the runtime falls on the
dispatcher: :func:`signal_connection` names it, ``entry.py`` sends
``connected: bool`` on it whenever :attr:`LoxoneRuntime.connected` flips, and
an entity (WP-B.5) connects in ``async_added_to_hass`` with
``self.async_on_remove(async_dispatcher_connect(hass, signal_connection(entry_id), …))``.
The dispatcher already gives that symmetric add/remove and per-entry
isolation (the signal name carries the entry id), so the runtime needs no
listener bookkeeping of its own. There is no coordinator: state is pushed per
state uuid through ``runtime.session.subscribe``.

**One thing outlives ``runtime_data``: the 401 ledger.** The library's
transient-401 window (aioloxone ``transport.md`` §7.5, owner ruling
2026-11-11, WP-A.7b) counts credentials rejections across setup attempts, and
Home Assistant builds a new session for every retry while ``runtime_data``
exists only after a successful setup. So each entry keeps one
:class:`~aioloxone.transport.AuthFailureLedger` for its whole lifetime under
the typed key :data:`AUTH_FAILURES` (never ``hass.data[DOMAIN]``), handed to
every session built for the entry and dropped when the entry is removed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from aioloxone.transport import AuthFailureLedger
from homeassistant.config_entries import ConfigEntry
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.signal_type import SignalType

from .const import DOMAIN

if TYPE_CHECKING:
    from aioloxone.structure import Structure
    from aioloxone.transport import MiniserverClient
    from homeassistant.const import Platform
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .compat.takeover.shims import LegacyEventBridge
    from .coordinator import LoxoneHealthCoordinator, MessageCenterSensorView
    from .cover import LoxoneCover
    from .dynamic import StructureWatch
    from .platform_setup import EntryPlan


def _no_plan() -> EntryPlan:
    """Return an empty plan until the setup has planned the entry (the planner imports this module)."""
    from .platform_setup import EntryPlan  # noqa: PLC0415 - import cycle: platform_setup -> entity -> runtime

    return EntryPlan()


@dataclass(slots=True, kw_only=True)
class LoxoneRuntime:
    """What one loaded entry holds while it runs.

    Attributes:
        session: The library session (``aioloxone.transport.MiniserverClient``,
            the contract's ``MiniserverSession``), connected and pushing.
        structure: The structure the session has applied; refreshed on every
            ``StructureChanged`` (the contract guarantees the session applied it
            before the event, ``docs/contract.md`` §StructureChanged).
        hub_device_id: The device-registry id of the Miniserver's hub device;
            control devices link to it with ``via_device_id`` (WP-B.5).
        serial: The probe's ``snr``, verbatim — the hub identifier and the
            entry's unique id (``foundation.md`` §1.2). Personal data: never
            logged.
        connected: Whether the session is ``CONNECTED`` right now; the one
            availability source of every entity of the entry.
        add_entities: Each platform's add-entities callback, stored by the
            platform's own ``async_setup_entry``. Readers: the live structure
            pass (``dynamic._async_add_arrived``, audit M4) adds the rows of
            arrived controls through it, and so do the added-row builders of
            ``health``, ``unsupported`` and ``value_links``.
        unsubs: Unsubscribe handles the unload runs, in order.
        plan: The entry's one entity plan (:func:`.platform_setup.plan_entry`):
            the devices, the platforms, the unmatched list and the stale sweep
            all read it. Set once per setup; WP-B.25 replaces it when the
            structure changes.
        health: the entry's health pass, the integration's one coordinator
            (``coordinator.py``), set when the platforms are set up. Audit
            M5/M6: the health state lives on the entry's runtime, not in a
            module-global store; it goes when the runtime goes.
        structure_watch: the entry's structure-change watcher (``dynamic.py``),
            set after the platforms and cleared on unload (audit M5). ``None``
            outside the watch.
        legacy_bridge: the legacy ``loxone_event`` bridge of a taken-over entry
            (``takeover/shims.py``), only while the compat window is open
            (audit M5). ``None`` otherwise.
        message_center_sensors: the entry's added Message Center sensors by
            block ``uuidAction`` (``sensor.py`` registers on add, removes on
            remove); the health pass mirrors their last reply from here
            (audit M6: no ``entity_component.DATA_INSTANCES`` read).
        covers: the entry's added cover entities by entity id
            (``cover.py`` registers on add, removes on remove); the Jalousie
            actions check the whole named target set through it (audit M6:
            no ``entity_component`` read in ``services.py``).
    """

    session: MiniserverClient
    structure: Structure
    hub_device_id: str
    serial: str
    connected: bool = False
    add_entities: dict[Platform, AddConfigEntryEntitiesCallback] = field(default_factory=dict)
    unsubs: list[CALLBACK_TYPE] = field(default_factory=list)
    plan: EntryPlan = field(default_factory=_no_plan)
    health: LoxoneHealthCoordinator | None = None
    structure_watch: StructureWatch | None = None
    legacy_bridge: LegacyEventBridge | None = None
    message_center_sensors: dict[str, MessageCenterSensorView] = field(default_factory=dict)
    covers: dict[str, LoxoneCover] = field(default_factory=dict)


type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]


def signal_connection(entry_id: str) -> SignalType[bool]:
    """Return the dispatcher signal that carries one entry's connection flips.

    Internal to this integration (``services-and-events.md`` §3: an internal
    signal is not an interface). The payload is the new
    :attr:`LoxoneRuntime.connected` value.
    """
    return SignalType(f"{DOMAIN}_connection_{entry_id}")


#: Each entry's transient-401 ledger, keyed by entry id; it survives setup
#: retries and reloads and is dropped on removal (module docstring).
AUTH_FAILURES: HassKey[dict[str, AuthFailureLedger]] = HassKey(f"{DOMAIN}_auth_failures")


def auth_failure_ledger(hass: HomeAssistant, entry_id: str) -> AuthFailureLedger:
    """Return the entry's ledger, creating it on first use (one per entry, never per setup)."""
    return hass.data.setdefault(AUTH_FAILURES, {}).setdefault(entry_id, AuthFailureLedger())


def drop_auth_failure_ledger(hass: HomeAssistant, entry_id: str) -> None:
    """Forget the entry's ledger: the entry was removed."""
    hass.data.get(AUTH_FAILURES, {}).pop(entry_id, None)
