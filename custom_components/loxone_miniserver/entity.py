"""Share Miniserver entity state and subscription handling across platforms."""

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

#: Exclude shared metadata and lock details from the recorder.
SHARED_ATTRIBUTES = LOCK_ATTRIBUTES | STATIC_ATTRIBUTES


def _always_available(_entity: LoxoneEntity) -> bool:
    """Use the shared availability condition alone."""
    return True


def _no_value(_control: Control, _values: Mapping[str, RawValue]) -> None:
    """Leave the value to the platform entity."""


def _no_attributes(_control: Control, _values: Mapping[str, RawValue]) -> Mapping[str, Any]:
    """Provide no additional attributes."""
    return {}


@dataclass(frozen=True, kw_only=True)
class LoxoneEntityDescription(EntityDescription):
    """Describe the identity, state, and capabilities of a control entity."""

    state_keys: tuple[str, ...] = ()
    unique_id_fn: Callable[[Control], str] = unique_ids.primary
    value_fn: Callable[[Control, Mapping[str, RawValue]], Any] = _no_value
    available_fn: Callable[[LoxoneEntity], bool] = _always_available
    attrs_fn: Callable[[Control, Mapping[str, RawValue]], Mapping[str, Any]] = _no_attributes
    writes: bool = False
    primary: bool = False
    device_type: str | None = None


def strip_device_prefix(name: str, device_name: str) -> str:
    """Strip a leading device name when a distinct entity name remains."""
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
    """Track reported state and availability for a Loxone control entity."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _unrecorded_attributes = SHARED_ATTRIBUTES  # feature: SHARED_ATTRIBUTES
    entity_description: LoxoneEntityDescription

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        control: Control,
        description: LoxoneEntityDescription,
        *,
        device_control: Control,
    ) -> None:
        """Bind the entity to its control, description, and device."""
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
        # Refer to the device already registered by platform setup without changing its metadata.
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, device_control.uuid_action)})
        if description.primary:
            self._attr_name = self._primary_name(control)

    def _primary_name(self, control: Control) -> str | None:
        """Return a separate name only when the entity shares another control's device."""
        if self._device_control is control or self._device_control.uuid_action == control.uuid_action:
            return None
        return strip_device_prefix(control.name, self._device_control.name)

    @property
    def values(self) -> Mapping[str, RawValue]:
        """Return the states reported by the Miniserver."""
        return self._values

    @property
    def lock_state(self) -> LockState:
        """Return the reported lock or assume it is unlocked until reported."""
        return self._lock_state

    @property
    def entry(self) -> LoxoneConfigEntry:
        """Return the entity's config entry."""
        return self._entry

    @property
    def runtime(self) -> LoxoneRuntime:
        """Return the entry's runtime data."""
        return self._runtime

    @property
    def described_value(self) -> Any:
        """Derive the entity value from its description and the reported states."""
        return self.entity_description.value_fn(self.control, self._values)

    @property
    def available(self) -> bool:
        """Require a connection, a present control, and the description's availability condition."""
        return (
            super().available
            and self._runtime.connected
            and self._present
            and self.entity_description.available_fn(self)
        )

    @property
    def extra_state_attributes(self) -> Mapping[str, Any]:
        """Return the entity's state attributes."""
        return {
            **self.entity_description.attrs_fn(self.control, self._values),
            **self._shared_state_attributes(),  # feature: _shared_state_attributes
        }

    def _shared_state_attributes(self) -> dict[str, Any]:
        """Return the attributes shared across platforms."""
        lock = self._lock_state
        attributes: dict[str, Any] = {ATTR_LOCKED: lock.is_locked}
        if lock.is_locked:
            attributes |= {ATTR_LOCKED_BY: lock.locked.value, ATTR_LOCK_REASON: lock.reason}
        if self._legacy_static_attributes:
            attributes |= static_attributes_of(self.control, self.entity_description, self._structure())
        return attributes

    def _structure(self) -> Structure:
        """Return the current structure applied by the session."""
        return self._runtime.session.structure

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
        """Subscribe to a state stream and report whether its initial value changed."""
        session = self._runtime.session
        self._stream_unsubs[name] = session.subscribe(uuid, functools.partial(self._on_value, name))
        self._stream_uuids[name] = uuid
        if snapshot is not None and (seeded := snapshot.states.get(uuid)) is not None:
            return self._apply(name, seeded.value)
        return False

    @callback
    def _unsubscribe_streams(self) -> None:
        """Release all state stream subscriptions."""
        for unsub in self._stream_unsubs.values():
            unsub()
        self._stream_unsubs.clear()
        self._stream_uuids.clear()

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Accept in-place entity ID changes without rebuilding subscriptions."""
        super().async_entity_id_changed(old_entity_id)

    def _streams(self) -> dict[str, str]:
        """Map each subscribed state name to its stream UUID."""
        states = self.control.states
        names = (*self.entity_description.state_keys, STATE_LOCKED)
        return {name: states[name] for name in names if name in states}

    @callback
    def _on_value(self, name: str, value: StateValue) -> None:
        """Apply a pushed value and write state only when it changes."""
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
        """Write state when the connection changes."""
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
        """Return whether the control is still in the current structure."""
        return self.control.uuid in self._structure().all_controls
