"""Dynamic devices on a structure change (WP-B.25, proposal §5.1 item 4).

A Loxone program is edited in Loxone Config and deployed to the Miniserver
while Home Assistant runs. The library notices (a text event moves the
``modifications`` global state, the version token differs, the file is
re-read and applied) and emits ``StructureChanged`` [D Structure File v17
§globalStates; library ``transport.md`` §7.7, contract §StructureChanged];
``entry.py`` adopts the applied structure into the runtime and hands the
event here. This module turns the library diff into registry work — new
controls get devices and entities, changed controls follow their new name
and room, gone controls lose their device and the entities that rode it —
and then runs the stale sweep of :mod:`.stale` over what is left.

Structure pushes arrive in bursts around a Config deploy, so one change is
not acted on immediately: a 5 s debounce lets the burst settle, and the pass
then diffs **once** against the structure the registry was last built from
(the watch's baseline), so the intermediate states of a burst never build or
remove anything. The timer is a plain loop timer owned by the entry and
cancelled on unload (``ha-testing`` rule 9: the suite advances it with the
frozen clock, never a sleep).

Entities re-point themselves at their changed control on the same library
event (:meth:`.entity.LoxoneEntity.async_structure_updated`); this pass owns
the registries and the plan. Removal keys on **controls**: no Loxone part has
a device of its own today (owner decision I-D1), so a circuit, register or
sub-sensor is never judged as an orphaned device, and a child device (the
shape reserved for a part that already has a legacy device) is removed *with*
its parent through Home Assistant, never as an independently removable object
and never re-registered as a main device — converting a child back needs
remove plus recreate and is unsupported here.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from aioloxone.structure import diff
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.util.hass_dict import HassKey

from . import stale
from .const import DOMAIN
from .devices import async_apply_room_areas, async_setup_control_devices, device_control
from .platform_setup import plan_entry

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from aioloxone.contract import StructureChanged
    from aioloxone.structure import Control, Structure
    from homeassistant.const import Platform
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant

    from .platform_setup import EntryPlan, PlannedEntity
    from .runtime import LoxoneConfigEntry, LoxoneRuntime

_LOGGER = logging.getLogger(__name__)

#: Quiet period after the last ``StructureChanged`` before the diff runs: a
#: Config deploy announces itself several times in quick succession, and one
#: settled pass is enough. [I] the duration is the package's choice; whether
#: a deploy announces itself at all within seconds is ``LC-B.25-2``.
DEBOUNCE_SECONDS: Final = 5.0

#: The per-load structure watch, one entry per config entry id. Transient
#: scheduling state, not a live Miniserver object — those all live in
#: ``entry.runtime_data`` (R7 ``runtime-data``); this typed key mirrors the
#: 401-ledger pattern of :mod:`.runtime` and is dropped on unload.
STRUCTURE_WATCH: HassKey[dict[str, _Watch]] = HassKey(f"{DOMAIN}_structure_watch")


@dataclass(slots=True)
class _Watch:
    """What one loaded entry remembers between structure passes.

    Attributes:
        baseline: The structure the current plan, devices and entities were
            built from — the left side of the next diff (``runtime.structure``
            is already the *new* one when the event arrives, contract
            §StructureChanged).
        timer: Cancel handle of the pending debounce, ``None`` when idle.
    """

    baseline: Structure
    timer: CALLBACK_TYPE | None = None


async def async_watch_structure(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Prepare the structure watch once the platforms are forwarded.

    Runs after ``async_forward_entry_setups`` and before
    ``session.start_updates()``, so every platform's add-entities callback is
    in ``runtime.add_entities`` when the first ``StructureChanged`` can
    arrive. Also runs the stale sweep against the freshly loaded structure
    (``foundation.md`` §1.3), now that devices, entities and the plan all
    exist.
    """
    runtime = entry.runtime_data
    watches = hass.data.setdefault(STRUCTURE_WATCH, {})
    watches[entry.entry_id] = _Watch(baseline=runtime.structure)
    entry.async_on_unload(_drop_watch(hass, entry.entry_id))
    stale.async_remove_stale(hass, entry, runtime.structure)


async def async_handle_structure_changed(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    _event: StructureChanged,
) -> None:
    """Re-arm the debounce for one ``StructureChanged`` (``entry.py`` calls this per event).

    The event carries only the new ``last_modified``; the structure the
    session applied is already in ``entry.runtime_data.structure`` (contract
    §StructureChanged), so each event of a burst simply restarts the quiet
    window and the settled pass diffs against the baseline, never against the
    previous burst member.
    """
    watch = hass.data.get(STRUCTURE_WATCH, {}).get(entry.entry_id)
    if watch is None:  # pragma: no cover - entry unloaded between event and dispatch
        return
    if watch.timer is not None:
        watch.timer()
    watch.timer = async_call_later(hass, DEBOUNCE_SECONDS, _fire(hass, entry))


@callback
def _fire(hass: HomeAssistant, entry: LoxoneConfigEntry) -> Callable[[datetime], None]:
    """Return the timer action: clear the handle and run one settled pass as an entry task."""

    @callback
    def fired(_now: datetime) -> None:
        watch = hass.data.get(STRUCTURE_WATCH, {}).get(entry.entry_id)
        if watch is None:  # pragma: no cover - unloaded while the timer was pending
            return
        watch.timer = None
        entry.async_create_task(
            hass, _async_apply_change(hass, entry), name=f"{DOMAIN} structure pass {entry.entry_id}"
        )

    return fired


async def _async_apply_change(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Diff the applied structure against the watch baseline and move the registries once.

    The control diff of library ``structure.md`` §8 drives entities and devices
    (``added``/``removed``/``changed``); the area pass and the stale sweep run
    over the whole settled structure regardless: the diff compares *resolved
    room uuids*, so a room renamed in place (the usual way a house is
    reorganised) is no diff member at all, yet ``foundation.md`` §1.4 says a
    machine-placed device follows its room's name. Both passes are idempotent —
    a settled pass that changed nothing costs one store read and one registry
    comparison per device, and removes nothing the sweep does not judge stale.
    """
    watch = hass.data.get(STRUCTURE_WATCH, {}).get(entry.entry_id)
    if watch is None:  # pragma: no cover - unloaded while the pass was pending
        return
    runtime = entry.runtime_data
    old, new = watch.baseline, runtime.structure
    if old is new:
        return
    changes = diff(old, new)
    watch.baseline = new
    new_plan = plan_entry(hass, entry, new)
    if changes.added or changes.removed or changes.changed:
        _LOGGER.info(
            "The structure of entry %s changed: %d control(s) added, %d removed, %d changed",
            entry.entry_id,
            len(changes.added),
            len(changes.removed),
            len(changes.changed),
        )
    await _async_add(hass, entry, runtime, new_plan, changes.added)
    _remove(hass, entry, runtime.plan, changes.removed)
    await _async_update_changed_names(hass, entry, new, changes.changed)
    runtime.plan = new_plan
    await async_apply_room_areas(hass, entry, new_plan.device_controls())
    stale.async_remove_stale(hass, entry, new)


async def _async_add(
    hass: HomeAssistant, entry: LoxoneConfigEntry, runtime: LoxoneRuntime, new_plan: EntryPlan, added: tuple[str, ...]
) -> None:
    """Devices first, then entities, for the controls that appeared (``foundation.md`` §1.2 order).

    Only planned rows of added controls build — an excluded or unwanted new
    control adds nothing (B.26's selective-import rule reads the same plan),
    and a new circuit of an existing controller rides the controller's device
    instead of getting one (I-D1).
    """
    added_keys = set(added)
    new_items: list[PlannedEntity] = [item for item in new_plan.entities if item.control.uuid_action in added_keys]
    registry = dr.async_get(hass)
    missing: list[Control] = []
    seen: set[str] = set()
    for item in new_items:
        owner = item.device_control
        if owner.uuid_action in seen:
            continue
        seen.add(owner.uuid_action)
        if registry.async_get_device_by_identifier((DOMAIN, owner.uuid_action), entry.entry_id) is None:
            missing.append(owner)
    if missing:
        await async_setup_control_devices(hass, entry, missing)
    by_platform: dict[Platform, list[PlannedEntity]] = {}
    for item in new_items:
        by_platform.setdefault(item.schema.platform, []).append(item)
    for platform, items in by_platform.items():
        add_entities = runtime.add_entities.get(platform)
        if add_entities is None:
            continue  # a platform this entry did not forward builds nothing
        add_entities(
            [
                item.schema.entity_cls(entry, item.control, item.schema.description, device_control=item.device_control)
                for item in items
            ]
        )


def _remove(hass: HomeAssistant, entry: LoxoneConfigEntry, old_plan: EntryPlan, removed: tuple[str, ...]) -> None:
    """Drop the entities and devices of controls that left the structure (``foundation.md`` §1.3).

    Entities first, so a device goes empty; a device is removed outright,
    which is Home Assistant's way of taking any child device and leftover
    entity with it. Judgement comes from the **old plan**: only rows this
    entry planned are candidates, and a part riding its parent disappears
    with the parent's device rather than as an object of its own.
    """
    removed_keys = set(removed)
    entities = er.async_get(hass)
    for item in old_plan.entities:
        if item.control.uuid_action not in removed_keys:
            continue
        entity_id = entities.async_get_entity_id(str(item.schema.platform), DOMAIN, item.unique_id)
        if entity_id is not None:
            entities.async_remove(entity_id)
    registry = dr.async_get(hass)
    for control in old_plan.device_controls():
        if control.uuid_action not in removed_keys:
            continue
        device = registry.async_get_device_by_identifier((DOMAIN, control.uuid_action), entry.entry_id)
        if device is not None and device.config_entry_id == entry.entry_id:
            registry.async_remove_device(device.id)


async def _async_update_changed_names(
    hass: HomeAssistant, entry: LoxoneConfigEntry, new: Structure, changed: tuple[str, ...]
) -> None:
    """Follow a renamed control's device name (``foundation.md`` §1.2).

    ``name_by_user`` outranks the structure name wherever Home Assistant shows
    a device, and a structure rename never writes it: the registry ``name`` is
    refreshed only while no user rename covers it. Areas move separately, in a
    pass over the whole plan (:func:`_async_apply_change`), because a renamed
    room is invisible to the control diff; a states-map change belongs to the
    entities themselves (:meth:`.entity.LoxoneEntity.async_structure_updated`).
    """
    registry = dr.async_get(hass)
    owners: dict[str, Control] = {}
    for key in changed:
        control = new.all_controls.get(key)
        if control is None:  # pragma: no cover - diff members exist in the new structure
            continue
        owner = device_control(control, new)
        if owner.uuid_action != control.uuid_action:
            continue  # a changed part rides its parent's device; the parent names it
        owners.setdefault(owner.uuid_action, owner)
    for owner in owners.values():
        device = registry.async_get_device_by_identifier((DOMAIN, owner.uuid_action), entry.entry_id)
        if device is None:
            continue
        if device.name_by_user is None and device.name != owner.name:
            registry.async_update_device(device.id, name=owner.name)


@callback
def _drop_watch(hass: HomeAssistant, entry_id: str) -> Callable[[], None]:
    """Return the unload hook: cancel a pending debounce and forget the watch."""

    @callback
    def dropped() -> None:
        watch = hass.data.get(STRUCTURE_WATCH, {}).pop(entry_id, None)
        if watch is not None and watch.timer is not None:
            watch.timer()

    return dropped
