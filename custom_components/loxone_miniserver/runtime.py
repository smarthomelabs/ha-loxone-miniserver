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
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.util.signal_type import SignalType

from .const import DOMAIN

if TYPE_CHECKING:
    from aioloxone.structure import Structure
    from aioloxone.transport import MiniserverClient
    from homeassistant.const import Platform
    from homeassistant.core import CALLBACK_TYPE
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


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
            platform's own ``async_setup_entry`` so dynamic devices (WP-B.25)
            can add entities later.
        unsubs: Unsubscribe handles the unload runs, in order.
    """

    session: MiniserverClient
    structure: Structure
    hub_device_id: str
    serial: str
    connected: bool = False
    add_entities: dict[Platform, AddConfigEntryEntitiesCallback] = field(default_factory=dict)
    unsubs: list[CALLBACK_TYPE] = field(default_factory=list)


type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]


def signal_connection(entry_id: str) -> SignalType[bool]:
    """Return the dispatcher signal that carries one entry's connection flips.

    Internal to this integration (``services-and-events.md`` §3: an internal
    signal is not an interface). The payload is the new
    :attr:`LoxoneRuntime.connected` value.
    """
    return SignalType(f"{DOMAIN}_connection_{entry_id}")
