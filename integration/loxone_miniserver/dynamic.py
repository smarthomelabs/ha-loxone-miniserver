"""Dynamic devices on a structure change (WP-B.25, proposal §5.1 item 4).

A Loxone program is edited in Loxone Config and deployed to the Miniserver
while Home Assistant runs. The library notices (a text event moves the
``modifications`` global state, the version token differs, the file is
re-read and applied) and emits ``StructureChanged`` [D Structure File v17
§globalStates; library ``transport.md`` §7.7, contract §StructureChanged];
``entry.py`` adopts the applied structure into the runtime and hands the
event here. This module turns the library diff into registry work —
changed controls follow their new name and room; every removal, of diff
members and leftovers alike, goes through the one gated judgement of
:func:`.stale.async_remove_stale` (share guard, takeover-review gate, hub
never judged), so a structure caught mid-upload cannot empty the registry
on the live path either; supported controls that arrive grow their rows live
through the stored add-entities callbacks (audit M4), so a plain add costs no
reload and no existing entity blinks unavailable; and when a kept control's
planned rows move, a structure section the platform extras read moves, or a
control of an unknown type arrives, the pass ends in one debounced entry
reload (review 2) — the same build a restart performs, extras of the platform
packages included, at most once per settled burst.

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

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from aioloxone.controls.system import MessageCenter
from aioloxone.structure import diff
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later
from homeassistant.util.signal_type import SignalType

from . import selective, stale
from .const import DOMAIN
from .devices import async_apply_room_areas, async_setup_control_devices, device_control
from .features import Feature
from .platform_setup import device_controls, plan_entry
from .registry import async_get_schemas, type_unsupported_controls
from .unsupported import UNSUPPORTED_SCHEMA, UnsupportedControlSensor
from .window_contacts import monitored_contacts

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime

    from aioloxone import Structure, StructureChanged
    from aioloxone.structure import Control
    from homeassistant.core import CALLBACK_TYPE, HomeAssistant

    from .entity import LoxoneEntity
    from .platform_setup import EntryPlan
    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: Quiet period after the last ``StructureChanged`` before the diff runs: a
#: Config deploy announces itself several times in quick succession, and one
#: settled pass is enough. [I] the duration is the package's choice; whether
#: a deploy announces itself at all within seconds is ``LC-B.25-1``.
DEBOUNCE_SECONDS: Final = 5.0


@dataclass(slots=True)
class StructureWatch:
    """What one loaded entry remembers between structure passes.

    Held on ``entry.runtime_data.structure_watch`` (audit M5: no module-global
    store; the watch lives and dies with the runtime).

    Attributes:
        baseline: The structure the current plan, devices and entities were
            built from — the left side of the next diff (``runtime.structure``
            is already the *new* one when the event arrives, contract
            §StructureChanged).
        timer: Cancel handle of the pending debounce, ``None`` when idle.
    """

    baseline: Structure
    timer: CALLBACK_TYPE | None = None


def signal_plan_changed(entry_id: str) -> SignalType[()]:
    """Return the entry's dispatcher signal for a settled pass that replaced ``runtime.plan``.

    Sent once per pass, after the stale sweep: a watch that waits for a row's first value (the
    ventilation's indoor temperature, ``sensor.py``) looks its row up again, so a row that left
    the plan adds nothing later (review P.25 major 2).
    """
    return SignalType(f"{DOMAIN}_plan_changed_{entry_id}")


async def async_watch_structure(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    """Prepare the structure watch once the platforms are forwarded.

    Runs after ``async_forward_entry_setups`` and before
    ``session.start_updates()``, so the watch and its baseline exist before
    the first ``StructureChanged`` can arrive: a settled pass never adds
    rows live — arrivals, moved plan rows and moved extras sections end in
    one debounced entry reload (reviews 2 and r2-1), the live path itself
    only renames, follows moved states and removes through the gated
    sweep. Also runs the stale sweep against the freshly loaded structure
    (``foundation.md`` §1.3), now that devices, entities and the plan all
    exist.

    (audit M5: the watch lives on ``entry.runtime_data``, not in a typed
    ``hass.data`` key.)
    """
    runtime = entry.runtime_data
    runtime.structure_watch = StructureWatch(baseline=runtime.structure)
    entry.async_on_unload(_drop_watch(entry))
    if stale.async_remove_stale(hass, entry, runtime.structure):
        stale.async_remove_empty_devices(
            hass, entry, frozenset(control.uuid_action for control in device_controls(runtime.plan.entities))
        )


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
    watch = entry.runtime_data.structure_watch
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
        watch = entry.runtime_data.structure_watch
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
    watch = entry.runtime_data.structure_watch
    if watch is None:  # pragma: no cover - unloaded while the pass was pending
        return
    runtime = entry.runtime_data
    old, new = watch.baseline, runtime.structure
    if old is new:
        return
    changes = diff(old, new)
    watch.baseline = new
    new_plan = plan_entry(new, await async_get_schemas(hass), claim_hass=hass, config_entry=entry)
    kept_rows_moved = _kept_rows(runtime.plan, new) != _kept_rows(new_plan, old)
    extras_moved = _extras_signature(old) != _extras_signature(new)
    if changes.added or changes.removed or changes.changed:
        _LOGGER.info(
            "The structure of entry %s changed: %d control(s) added, %d removed, %d changed",
            entry.entry_id,
            len(changes.added),
            len(changes.removed),
            len(changes.changed),
        )
    await _async_update_changed_names(hass, entry, new, changes.changed)
    runtime.plan = new_plan
    await async_apply_room_areas(hass, entry, device_controls(new_plan.entities))
    # Removal — of diff members and of leftovers alike — goes through the one
    # gated judgement of :func:`.stale.async_remove_stale` (WP-B.25 review 1):
    # a structure caught mid-upload must not empty the registry on the live
    # path either, and while a takeover review is open nothing may go.
    stale.async_remove_stale(hass, entry, new)
    async_dispatcher_send(hass, signal_plan_changed(entry.entry_id))
    if kept_rows_moved or extras_moved:
        # A kept control whose planned rows moved (a type change) or a moved
        # structure section the platform extras read (``weatherServer``,
        # ``notifications``, MessageCenter, window contacts; review r2-1) is a
        # full rebuild: one debounced entry reload *is* the restart semantics,
        # run at most once per settled burst. The reload rebuilds the watch
        # with the applied structure as baseline, so it cannot schedule itself
        # again: no reload loop.
        hass.config_entries.async_schedule_reload(entry.entry_id)
    elif changes.added:
        # M4: controls arrived and nothing above moved — their rows, and the
        # ``Unsupported`` sensor of a control whose type no row lists, land
        # through the stored add-entities callbacks, devices first, in this
        # pass. Nothing is unloaded, so no entity on the entry blinks
        # unavailable on the way.
        await _async_add_arrived(hass, entry, new_plan, changes.added)


def _kept_rows(plan: EntryPlan, new: Structure) -> frozenset[tuple[str, str]]:
    """Return the rows of ``plan`` whose controls the new structure still has (removals must not trigger it)."""
    kept = new.all_controls
    return frozenset(
        (str(item.schema.platform), item.unique_id) for item in plan.entities if item.control.uuid_action in kept
    )


async def _async_add_arrived(
    hass: HomeAssistant, entry: LoxoneConfigEntry, new_plan: EntryPlan, added: tuple[str, ...]
) -> None:
    """Build the arrived controls' rows live and hand them to the platforms (audit M4).

    Supported controls come from the plan; a control of a type no registry row
    lists gets the ``Unsupported`` diagnostic sensor ``unsupported.py`` builds
    at setup, built here the same way (WP-B.26) so an unknown arrival needs no
    reload either. Devices first, then entities — the same order as setup
    (``foundation.md`` §1.2/§3), so every entity names a device that already
    exists. A row whose record already exists (a takeover moved it here) is
    not re-added, and a platform the entry did not forward has no stored
    callback and builds nothing, exactly as a reload would leave it.
    """
    arrived = set(added)
    runtime = entry.runtime_data
    registry = er.async_get(hass)
    # Platform callbacks first (audit P.2 minor 9): a row the entry cannot
    # build — its platform was never forwarded — must not leave a device behind
    # that carries nothing (``unsupported.py``'s promise; a reload builds
    # neither). A row whose record already exists keeps its owner in the set:
    # the device is get-or-create, and that record rides on it.
    rows = [
        item
        for item in new_plan.entities
        if item.control.uuid_action in arrived and item.schema.platform in runtime.add_entities
    ]
    unsupported = (
        [
            control
            for control in type_unsupported_controls(runtime.structure)
            if control.uuid_action in arrived and not selective.is_excluded(entry, control)
        ]
        if Platform.SENSOR in runtime.add_entities
        else []
    )
    owners = {item.device_control.uuid_action: item.device_control for item in rows}
    for control in unsupported:
        owner = device_control(control, runtime.structure)
        owners.setdefault(owner.uuid_action, owner)
    await async_setup_control_devices(hass, entry, owners.values())
    entities: dict[Platform, list[LoxoneEntity]] = {}
    for item in rows:
        if registry.async_get_entity_id(str(item.schema.platform), DOMAIN, item.unique_id) is not None:
            continue
        entities.setdefault(item.schema.platform, []).append(
            item.schema.entity_cls(entry, item.control, item.schema.description, device_control=item.device_control)
        )
    for control in unsupported:
        unique_id = UNSUPPORTED_SCHEMA.unique_id_fn(control)
        if registry.async_get_entity_id(str(Platform.SENSOR), DOMAIN, unique_id) is not None:
            continue
        entities.setdefault(Platform.SENSOR, []).append(
            UnsupportedControlSensor(
                entry, control, UNSUPPORTED_SCHEMA, device_control=device_control(control, runtime.structure)
            )
        )
    for platform, platform_entities in entities.items():
        runtime.add_entities[platform](platform_entities)


def _extras_signature(structure: Structure) -> tuple[bool, bool, frozenset[str], frozenset[str]]:
    """Return what the platform extras of ``structure`` depend on beyond controls and plan rows (review r2-1).

    The full list, from every platform's setup: ``weather`` arms its weather-entity
    watch from the ``weatherServer`` section (the entity itself waits for the first
    weather table — ``weather.md`` §1), so the section still decides what the
    platform can build;
    ``sensor.extra_entities`` and ``event.extra_entities`` build the hub
    notification sensor and event from the ``notifications`` global state,
    and the message-centre sensors from the ``MessageCenter`` blocks;
    ``binary_sensor.extra_entities`` and the contact devices of
    ``window_contacts`` build from the window-monitor contacts. Hub
    diagnostic sensors depend on the serial only, which never moves within
    a loaded entry. A settled pass reloads once when this signature differs.
    """
    return (
        structure.weather_server is not None,
        "notifications" in structure.global_states.states,
        frozenset(item.contact.uuid for item in monitored_contacts(structure)),
        frozenset(
            block.uuid_action
            for block in MessageCenter.all_from_structure(structure)
            if block.changed_state_uuid is not None and block.uuid_action
        ),
    )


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
def _drop_watch(entry: LoxoneConfigEntry) -> Callable[[], None]:
    """Return the unload hook: cancel a pending debounce and forget the watch."""

    @callback
    def dropped() -> None:
        runtime = entry.runtime_data
        watch = runtime.structure_watch
        runtime.structure_watch = None
        if watch is not None and watch.timer is not None:
            watch.timer()

    return dropped


#: The structure watch starts before the push stream and takes every ``StructureChanged`` (``features.py``).
FEATURE: Final = Feature(before_updates=async_watch_structure, structure_changed=async_handle_structure_changed)
