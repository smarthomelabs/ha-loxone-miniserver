"""The one generic entity every platform builds on (WP-B.5, ``foundation.md`` §2, §3, §5, §8).

A platform is "data plus a thin entity class": it declares a
:class:`LoxoneEntityDescription` (which Loxone states the entity reads, how its
unique id is built, how its value is derived) and subclasses
:class:`LoxoneEntity` together with Home Assistant's platform base class. This
module owns everything the platforms share:

* **Subscriptions** (``foundation.md`` §3): on attach the entity seeds itself from
  the session ``snapshot()`` when one exists, then subscribes to exactly the
  state uuids its description names plus the control's ``jLocked`` through the
  library's per-uuid callbacks; every handle goes through ``async_on_remove``, so
  add and remove are symmetric and a reload cannot leak a listener.
* **Changed-only writes**: a value equal to the one already held writes nothing.
* **Unknown until reported** (proposal §3 rule 3): :attr:`LoxoneEntity.values`
  holds only what the Miniserver has sent; a command never writes it.
* **Availability**: the entry's one connection signal (``runtime.connected``) and
  the control's presence in the structure the session applied.
* **Locks** (``foundation.md`` §5): the library decodes ``jLocked``
  (``parse_lock``) and answers the write gate (``is_writable``); the entity only
  holds the decoded :class:`~aioloxone.structure.LockState`.
* **The eight shared attributes** of ``foundation.md`` §8, kept out of the recorder.

Lifecycle hooks (Home Assistant 2026.10/2026.11): only ``async_added_to_hass``
is used; no ``foundation.md`` rule needs work before the add, so
``async_prepare_to_add_to_hass`` is not implemented. ``async_entity_id_changed``
is implemented because this class implements ``async_added_to_hass`` — that is
the opt-in to the in-place ``entity_id`` change [D — HA
contributors.home-assistant.io/blog/2026/10/12/new-entity-lifecycle-hooks/].
Nothing here is keyed on the ``entity_id`` (subscriptions are per state uuid,
the connection signal per entry), so there is nothing to re-key.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from aioloxone.structure import UNLOCKED, LockState, parse_lock
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity, EntityDescription

from . import extension, unique_ids
from .const import (
    ATTR_CATEGORY,
    ATTR_DEVICE_TYPE,
    ATTR_LOCK_REASON,
    ATTR_LOCKED,
    ATTR_LOCKED_BY,
    ATTR_ROOM,
    ATTR_STATE_UUID,
    ATTR_UUID,
    DOMAIN,
    STATE_LOCKED,
)
from .runtime import signal_connection

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aioloxone import Snapshot, StateValue, Structure, StructureChanged
    from aioloxone.structure import Control
    from homeassistant.core import CALLBACK_TYPE

    from .runtime import LoxoneConfigEntry, LoxoneRuntime

#: A value as the Miniserver delivered it (``StateValue.value``).
type RawValue = float | str

#: The legacy ``device_type`` labels a takeover still sees, per control type
#: (``foundation.md`` §9, frozen). Only the rows that name a whole control type
#: are here; the sub-entity labels (meter registers ``analog``, the
#: ``presence``/``smoke`` refinements in ``device_type_sub``, the window-monitor
#: parts) belong to the platform that builds those entities, through
#: :attr:`LoxoneEntityDescription.device_type`.
LEGACY_DEVICE_TYPES: Mapping[str, str] = {
    "InfoOnlyAnalog": "Sensor analog",
    "InfoOnlyDigital": "digital_sensor",
    "PresenceDetector": "digital_sensor",
    "SmokeAlarm": "digital_sensor",
    "TimedSwitch": "TimeSwitch",
    "IRoomController": "RoomController",
}

#: The five ``foundation.md`` §8 attributes that never change at runtime. Owner
#: decision D-4 (audit M3): they are diagnostics data, not state data — core
#: rejects static data in ``extra_state_attributes``. They stay on the state
#: only for taken-over entries that keep ``legacy_compat`` on, where existing
#: automations may still read them (see :func:`_legacy_state_attributes_wanted`).
STATIC_ATTRIBUTES = frozenset({ATTR_UUID, ATTR_DEVICE_TYPE, ATTR_STATE_UUID, ATTR_ROOM, ATTR_CATEGORY})

#: The three lock attributes: decided by the control's live ``jLocked`` state, so
#: they belong on the state (audit M3 keeps exactly these).
LOCK_ATTRIBUTES = frozenset({ATTR_LOCKED, ATTR_LOCKED_BY, ATTR_LOCK_REASON})

#: Everything the entity classes keep out of the recorder, whatever ends up on
#: the state. The static half rides ``STATIC_ATTRIBUTES`` (row 21 of the core
#: export map, review P.23a M2): an export without it keeps only the locks.
#: PR 1 keeps the locks out too (M4, WP P.23b): the base set is empty and each
#: marked line brings its half back with its row.
SHARED_ATTRIBUTES: frozenset[str] = frozenset()
SHARED_ATTRIBUTES = LOCK_ATTRIBUTES  # feature: LOCK_ATTRIBUTES
SHARED_ATTRIBUTES |= STATIC_ATTRIBUTES  # feature: STATIC_ATTRIBUTES


def _always_available(_entity: LoxoneEntity) -> bool:
    """Default ``available_fn``: the shared availability rule alone decides."""
    return True


def _no_value(_control: Control, _values: Mapping[str, RawValue]) -> None:
    """Default ``value_fn``: no value of its own (a platform class derives one)."""


def _no_attributes(_control: Control, _values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Default ``attrs_fn``: no attributes beyond the shared eight."""
    return {}


@dataclass(frozen=True, kw_only=True)
class LoxoneEntityDescription(EntityDescription):
    """What a platform declares for one entity of one control.

    Attributes:
        state_keys: The Loxone **state names** (``control.states`` keys) this
            entity reads; ``jLocked`` is always added (``foundation.md`` §5).
            The first one is the ``state_uuid`` attribute (§8).
        unique_id_fn: Builds the unique id from the control, through
            :mod:`.unique_ids` only (frozen shapes, ``storage-layout.md`` §3).
        value_fn: Derives the entity's value from the control and the values
            the Miniserver has reported so far (only reported names are present;
            return ``None`` while what you need is missing — unknown is a state).
        available_fn: An extra availability condition on top of the shared one.
        attrs_fn: The platform's extra attributes (never one of the shared eight).
        writes: The entity sends commands; it is never created for a control the
            structure marks read-only (``restrictions`` bit 1/5, the library's
            ``is_writable``).
        primary: The control's main entity: no name of its own, it takes the
            device name (``foundation.md`` §2) — or, on a device it rides, the
            control's own name with the device-name prefix stripped.
        device_type: The frozen legacy ``device_type`` label when it is not the
            control type (``foundation.md`` §9); ``None`` derives it.
    """

    state_keys: tuple[str, ...] = ()
    unique_id_fn: Callable[[Control], str] = unique_ids.primary
    value_fn: Callable[[Control, Mapping[str, RawValue]], Any] = _no_value
    available_fn: Callable[[LoxoneEntity], bool] = _always_available
    attrs_fn: Callable[[Control, Mapping[str, RawValue]], Mapping[str, Any]] = _no_attributes
    writes: bool = False
    primary: bool = False
    device_type: str | None = None


def strip_device_prefix(name: str, device_name: str) -> str:
    """Return ``name`` without a leading ``device_name`` (``foundation.md`` §2) [O].

    Installers name circuits after their controller ("Kitchen Downlight" on the
    "Kitchen" controller), and Home Assistant 2026.11 prepends the device name
    for the user, so the prefix would show twice. Only a whole leading word
    sequence is stripped: the device name must be followed by whitespace. A name
    equal to the whole device name is kept as it is, and a name that merely
    contains the device name elsewhere is unchanged.
    """
    if not device_name or not name.startswith(device_name):
        return name
    rest = name[len(device_name) :]
    if not rest[:1].isspace():
        return name
    return rest.strip() or name


def device_type_of(control: Control, description: LoxoneEntityDescription) -> str:
    """Return the ``device_type`` attribute: the description's label, the frozen §9 label, or the type."""
    if description.device_type is not None:
        return description.device_type
    return LEGACY_DEVICE_TYPES.get(control.type, control.type)


def state_uuid_of(control: Control, state_keys: tuple[str, ...]) -> str | None:
    """Return the stream the entity reads when it is not the control address (§8)."""
    for key in state_keys:
        uuid = control.states.get(key)
        if uuid is not None and uuid != control.uuid_action:
            return uuid
    return None


def placement_of(control: Control, structure: Structure) -> tuple[str | None, str | None]:
    """Room and category names; a sub-control carries neither and falls back to its parent."""
    room, category = control.room, control.category
    if (room is None or category is None) and control.parent is not None:
        parent = structure.all_controls.get(control.parent)
        if parent is not None:
            room = room if room is not None else parent.room
            category = category if category is not None else parent.category
    return (room.name if room is not None else None, category.name if category is not None else None)


def static_attributes_of(
    control: Control, description: LoxoneEntityDescription, structure: Structure
) -> dict[str, Any]:
    """Return the five static §8 attributes of one planned entity, from the structure alone.

    Built for diagnostics (:mod:`diagnostics`) and for the taken-over compat
    path; the live entity shares the same helpers, so the two never drift.
    """
    attributes: dict[str, Any] = {
        ATTR_UUID: control.uuid_action,
        ATTR_DEVICE_TYPE: device_type_of(control, description),
    }
    if (state_uuid := state_uuid_of(control, description.state_keys)) is not None:
        attributes[ATTR_STATE_UUID] = state_uuid
    room, category = placement_of(control, structure)
    if room is not None:
        attributes[ATTR_ROOM] = room
    if category is not None:
        attributes[ATTR_CATEGORY] = category
    return attributes


def _legacy_state_attributes_wanted(entry: LoxoneConfigEntry) -> bool:
    """Whether this entry keeps the five static attributes on the state (the one compat seam here).

    Core answers no (:mod:`.extension`); the custom build answers for its
    taken-over entries (owner decision D-4, audit M3): automations written against the legacy integration may read them,
    so an entry carrying takeover data with ``legacy_compat`` on keeps the
    frozen §8 set on its states. A plain entry carries only the lock
    attributes; ``uuid``, ``device_type`` and ``state_uuid`` travel in device
    diagnostics, ``room`` and ``category`` (project text) nowhere else.
    """
    return extension.current().legacy_state_attributes(entry)


class LoxoneEntity(Entity):
    """One Home Assistant entity for one Loxone control (``foundation.md`` §2-§5, §8).

    Platform classes subclass this together with their Home Assistant base
    class (``class LoxoneSwitch(LoxoneEntity, SwitchEntity)``) and read
    :attr:`values`, :attr:`lock_state` and :attr:`control`; they never parse a
    raw structure dict and never subscribe on their own.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _unrecorded_attributes = SHARED_ATTRIBUTES
    entity_description: LoxoneEntityDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the entity to its control, description and the device it sits on.

        Args:
            entry: The loaded config entry (its ``runtime_data`` is the session).
            control: The control this entity is built for.
            description: The platform's description.
            device_control: The control whose device the entity rides — the
                control itself, or its parent for a sub-control without a device
                of its own (owner decision I-D1, ``foundation.md`` §1.2).
        """
        self.entity_description = description
        self.control = control
        self._entry = entry
        self._runtime: LoxoneRuntime = entry.runtime_data
        self._device_control = device_control
        self._values: dict[str, RawValue] = {}
        self._lock_state: LockState = UNLOCKED
        self._present = True
        self._stream_uuids: dict[str, str] = {}
        self._stream_unsubs: dict[str, CALLBACK_TYPE] = {}
        # Decided once at construction: the entry never gains takeover data
        # without a reload, so this cannot change under a live entity.
        self._legacy_static_attributes = _legacy_state_attributes_wanted(entry)  # feature: LEGACY_DEVICE_TYPES
        self._attr_unique_id = description.unique_id_fn(control)
        # The device is created by the platform setup before the entity is added
        # (``foundation.md`` §1.2 / §3 order); the entity only names it, so it can
        # never rename or re-model the device it rides.
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_control.uuid_action)})
        if description.primary:
            self._attr_name = self._primary_name(control)

    def _primary_name(self, control: Control) -> str | None:
        """Return the primary entity's name: none for the device's own, prefix-stripped for a riding one (§2)."""
        if self._device_control is control or self._device_control.uuid_action == control.uuid_action:
            return None
        return strip_device_prefix(control.name, self._device_control.name)

    # ----------------------------------------------------------------- reading

    @property
    def values(self) -> Mapping[str, RawValue]:
        """The reported values by state name; a name is absent until the Miniserver sent it."""
        return self._values

    @property
    def lock_state(self) -> LockState:
        """The control's decoded lock (``foundation.md`` §5); unlocked until a value says otherwise."""
        return self._lock_state

    @property
    def entry(self) -> LoxoneConfigEntry:
        """The config entry this entity belongs to."""
        return self._entry

    @property
    def runtime(self) -> LoxoneRuntime:
        """The entry's runtime: the session, the structure, the connection flag."""
        return self._runtime

    @property
    def described_value(self) -> Any:
        """The description's ``value_fn`` over the reported values (``None`` = unknown)."""
        return self.entity_description.value_fn(self.control, self._values)

    @property
    def available(self) -> bool:
        """Connected, the control still in the structure, and the description's own condition."""
        return (
            super().available
            and self._runtime.connected
            and self._present
            and self.entity_description.available_fn(self)
        )

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """The platform's own attributes; the static five and the locks only on later rows.

        Owner decision D-4 (audit M3): ``uuid``, ``device_type``, ``state_uuid``,
        ``room`` and ``category`` never change at runtime and travel in device
        diagnostics instead of the state; they appear here only while the entry
        carries takeover data with ``legacy_compat`` on
        (:func:`_legacy_state_attributes_wanted`). The lock attributes
        (``locked``, ``locked_by``, ``lock_reason``) arrive with the
        diagnostics row (M4, WP P.23b).
        """
        attributes: dict[str, Any] = {}
        lock = self._lock_state  # feature: LOCK_ATTRIBUTES
        attributes[ATTR_LOCKED] = lock.is_locked  # feature: LOCK_ATTRIBUTES
        if lock.is_locked:  # feature: LOCK_ATTRIBUTES
            attributes[ATTR_LOCKED_BY] = lock.locked.value
            attributes[ATTR_LOCK_REASON] = lock.reason
        if self._legacy_static_attributes:  # feature: _legacy_state_attributes_wanted
            attributes |= static_attributes_of(self.control, self.entity_description, self._structure())
        extra = self.entity_description.attrs_fn(self.control, self._values)
        return {**extra, **attributes}

    def _structure(self) -> Structure:
        """Return the structure the session has applied (contract §StructureChanged)."""
        return self._runtime.session.structure

    # -------------------------------------------------------------- lifecycle

    async def async_added_to_hass(self) -> None:
        """Seed from the snapshot, then subscribe; every handle is released by ``async_on_remove``."""
        await super().async_added_to_hass()
        snapshot = self._runtime.session.snapshot()
        for name, uuid in self._streams().items():
            self._subscribe(name, uuid, snapshot)
        self.async_on_remove(self._unsubscribe_streams)
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_connection(self._entry.entry_id), self._on_connection)
        )
        self.async_on_remove(  # feature: async_structure_updated
            self._runtime.session.subscribe_structure_changed(self._on_structure_changed)
        )
        self._present = self._in_structure()

    def _subscribe(self, name: str, uuid: str, snapshot: Snapshot | None) -> bool:
        """Subscribe one state name to one stream, seeded from the snapshot (§3); say whether a seed changed."""
        session = self._runtime.session
        self._stream_unsubs[name] = session.subscribe(uuid, functools.partial(self._on_value, name))
        self._stream_uuids[name] = uuid
        if snapshot is not None and (seeded := snapshot.states.get(uuid)) is not None:
            return self._apply(name, seeded.value)
        return False

    @callback
    def _unsubscribe_streams(self) -> None:
        """Release every stream subscription; add and remove stay symmetric (§3), reload cannot leak."""
        for unsub in self._stream_unsubs.values():
            unsub()
        self._stream_unsubs.clear()
        self._stream_uuids.clear()

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Opt in to the in-place ``entity_id`` change: nothing here is keyed on the ``entity_id``."""
        super().async_entity_id_changed(old_entity_id)

    def _streams(self) -> dict[str, str]:
        """State name -> uuid for every stream this entity reads, ``jLocked`` included (§5)."""
        states = self.control.states
        names = (*self.entity_description.state_keys, STATE_LOCKED)
        return {name: states[name] for name in names if name in states}

    # -------------------------------------------------------------- callbacks

    @callback
    def _on_value(self, name: str, value: StateValue) -> None:
        """One value for one state, in arrival order; write only when it changed."""
        if self._apply(name, value.value):
            self.async_write_ha_state()

    def _apply(self, name: str, value: RawValue) -> bool:
        """Store a reported value; return whether anything the entity shows changed."""
        if name == STATE_LOCKED:
            lock = parse_lock(value)
            if lock == self._lock_state:
                return False
            self._lock_state = lock
            return True
        if name in self._values and self._values[name] == value:
            return False
        self._values[name] = value
        return True

    @callback
    def _on_connection(self, _connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Write the new availability: the entry's connection flipped (logged once by ``entry.py``)."""
        self.async_write_ha_state()

    @callback
    def _on_structure_changed(self, _event: StructureChanged) -> None:
        """Follow the structure the session applied: re-point at the new control, re-check presence.

        Every entity of the entry sees the same event; only those whose control
        actually changed do any work (:meth:`async_structure_updated` returns
        for the identical control). A control that left the structure becomes
        unavailable here and is removed by WP-B.25's diff pass.
        """
        control = self._structure().all_controls.get(self.control.uuid_action)
        if control is not None:
            self.async_structure_updated(control)
        present = self._in_structure()
        if present != self._present:
            self._present = present
            self.async_write_ha_state()

    @callback
    def async_structure_updated(self, control: Control) -> None:
        """Re-point this entity at the updated version of its control and follow its streams (WP-B.25).

        Default implementation, enough for every platform built on this class:
        a control whose states map moved (a state uuid replaced) is
        re-subscribed — stale stream out, new stream in, seeded from the
        snapshot like a first subscribe (``foundation.md`` §3) — a riding
        entity re-derives its stripped name (``foundation.md`` §2), and values
        of streams the control no longer has are forgotten rather than kept
        lying about (§3: state comes from the Miniserver).

        The early return compares **values**, not identity: the session re-parses
        the whole file, so every control is a new object after any change, yet
        only entities whose control or naming device actually moved may do work.
        """
        owner = self._structure().all_controls.get(self._device_control.uuid_action)
        if control == self.control and (owner is None or owner == self._device_control):
            return
        self.control = control
        if owner is not None:
            self._device_control = owner
        streams = self._streams()
        changed = False
        for name in [name for name, uuid in self._stream_uuids.items() if streams.get(name) != uuid]:
            self._stream_unsubs.pop(name)()
            self._stream_uuids.pop(name)
            self._values.pop(name, None)
            changed = True
        snapshot = self._runtime.session.snapshot()
        for name, uuid in streams.items():
            if name not in self._stream_unsubs:
                changed |= self._subscribe(name, uuid, snapshot)
        if self.entity_description.primary:
            primary = self._primary_name(control)
            if primary != self._attr_name:
                self._attr_name = primary
                changed = True
        self._present = True
        if changed:
            self.async_write_ha_state()

    def _in_structure(self) -> bool:
        """Whether the control is still in the structure the session applied."""
        return self.control.uuid in self._structure().all_controls
