"""Generic platform setup: one entity plan per entry, built once, read by everyone (WP-B.5, F1).

:func:`plan_entry` decides, once per setup, which (control, row) pairs of the
entry build an entity. Every consumer reads that one :class:`EntryPlan`, so
they cannot disagree:

* the control devices (``entry.py``: :meth:`EntryPlan.device_controls`) — a
  control none of whose entities is planned gets no device;
* the duplicate-uuid hook (:func:`.devices.claim_unique_id`, C.4 fills it) —
  asked here, during planning, so a refused id creates no device either;
* the unmatched list (:attr:`EntryPlan.unmatched`, B.26's input);
* every platform build (:func:`async_setup_platform`);
* the stale sweep of rows the plan no longer builds
  (:func:`async_remove_unplanned`) — an option turned off.

The rules applied in planning, once for every platform:

* a row applies by the structure alone (:meth:`.registry.ControlSchema.matches`,
  parent-aware) and is built only when the entry wants it
  (:meth:`.registry.ControlSchema.wanted_by`, the entry's ``options``);
* a description that ``writes`` is never built for a control the structure marks
  read-only (``restrictions`` bit 1/5 [D] R4 §2.9) — the library's
  ``is_writable`` answers, with the side unknown (fail closed);
* every unique id passes the duplicate-uuid hook;
* the entity rides the device of :func:`.devices.device_control` (I-D1).

Each platform module's ``async_setup_entry`` is one call to
:func:`async_setup_platform`. It stores the platform's add-entities callback in
``runtime.add_entities`` (B.25 adds entities later through it) and adds the
entry plan's entities of that platform.

No broad exception is caught: a defect in a schema fails the setup loudly
instead of disappearing one entity at a time.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from aioloxone.structure import UNLOCKED, is_writable
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .devices import claim_unique_id, device_control
from .registry import ControlSchema, all_schemas, parent_of

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aioloxone.structure import Control, Structure
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import LoxoneEntity
    from .runtime import LoxoneConfigEntry


@dataclass(frozen=True, slots=True)
class PlannedEntity:
    """One entity the registry plans: the control, its row and the control whose device it rides."""

    control: Control
    schema: ControlSchema
    device_control: Control

    @property
    def unique_id(self) -> str:
        """The entity's unique id, from its description's builder (``storage-layout.md`` §3)."""
        return self.schema.description.unique_id_fn(self.control)

    @property
    def registry_key(self) -> tuple[str, str]:
        """The entity registry's key for this entity within the domain: (platform domain, unique id)."""
        return (str(self.schema.platform), self.unique_id)


@dataclass(frozen=True, slots=True)
class EntryPlan:
    """What one entry builds, decided once per setup (:func:`plan_entry`).

    Attributes:
        entities: The entities to build, in structure order then row order.
        unplanned: The rows that apply to a control but build nothing on this
            entry — an option turned them off, the control is read-only for a
            writing row, or the duplicate-uuid hook refused the id. The stale
            sweep (:func:`async_remove_unplanned`) removes their registry
            entries.
        unmatched: Every visualised control no row applies to (B.26's input;
            :func:`.registry.unmatched_controls`, same rule).
    """

    entities: tuple[PlannedEntity, ...] = ()
    unplanned: tuple[PlannedEntity, ...] = ()
    unmatched: tuple[Control, ...] = ()

    def for_platform(self, platform: Platform) -> list[PlannedEntity]:
        """Return the planned entities of one platform, in plan order."""
        return [item for item in self.entities if item.schema.platform == platform]

    def device_controls(self) -> list[Control]:
        """Return the device-owning controls of the planned entities, each once, in plan order."""
        return device_controls(self.entities)


def plan_entities(
    structure: Structure,
    *,
    platform: Platform | None = None,
    schemas: Iterable[ControlSchema] | None = None,
    options: Mapping[str, Any] | None = None,
) -> list[PlannedEntity]:
    """Every (control, row) pair that builds an entity under ``options``, optionally for one platform.

    The pure part of :func:`plan_entry`: no duplicate-uuid hook, no registry.
    ``options`` are an entry's options; ``None`` reads as no options at all, so
    every ``wanted`` gate answers its own default. The order is the
    structure's control order, then the row order, so a reload plans the same
    list.
    """
    return list(_plan(structure, schemas, options or {}, platform=platform).entities)


def plan_entry(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    structure: Structure,
    *,
    schemas: Iterable[ControlSchema] | None = None,
) -> EntryPlan:
    """Return the entry's one plan: :func:`plan_entities` under its options, past the duplicate-uuid hook."""
    return _plan(structure, schemas, entry.options, hass=hass, entry_id=entry.entry_id)


def _plan(  # noqa: PLR0913 - the planner's inputs, keyword-only beyond the first three
    structure: Structure,
    schemas: Iterable[ControlSchema] | None,
    options: Mapping[str, Any],
    *,
    platform: Platform | None = None,
    hass: HomeAssistant | None = None,
    entry_id: str | None = None,
) -> EntryPlan:
    rows = tuple(all_schemas() if schemas is None else schemas)
    if platform is not None:
        rows = tuple(row for row in rows if row.platform == platform)
    planned: list[PlannedEntity] = []
    unplanned: list[PlannedEntity] = []
    unmatched: list[Control] = []
    for control in structure.all_controls.values():
        parent = parent_of(control, structure)
        applying = [row for row in rows if row.matches(control, parent)]
        if not applying and control.visualised:
            unmatched.append(control)
        for row in applying:
            item = PlannedEntity(control, row, device_control(control, structure))
            if _builds(item, parent, options, hass, entry_id):
                planned.append(item)
            else:
                unplanned.append(item)
    return EntryPlan(tuple(planned), tuple(unplanned), tuple(unmatched))


def _builds(
    item: PlannedEntity,
    parent: Control | None,
    options: Mapping[str, Any],
    hass: HomeAssistant | None,
    entry_id: str | None,
) -> bool:
    """Whether one applying row builds its entity: wanted, writable if it writes, and claimed."""
    if not item.schema.wanted_by(item.control, parent, options):
        return False
    if item.schema.description.writes and not is_writable(item.control, UNLOCKED):
        return False
    if hass is None or entry_id is None:
        return True
    return claim_unique_id(hass, item.schema.platform, item.unique_id, entry_id)


def device_controls(planned: Iterable[PlannedEntity]) -> list[Control]:
    """Return the device-owning controls of ``planned``, each once, in plan order."""
    owners: dict[str, Control] = {}
    for item in planned:
        owners.setdefault(item.device_control.uuid_action, item.device_control)
    return list(owners.values())


@callback
def async_remove_unplanned(hass: HomeAssistant, entry: LoxoneConfigEntry, plan: EntryPlan) -> None:
    """Remove the registry entries of rows the plan no longer builds, then their emptied devices.

    The stale-devices pattern for an entry option turned off (``foundation.md``
    §1.3 covers controls gone from the structure; WP-B.25 owns that sweep).
    Only what the registry itself could build is judged — an entity whose
    (platform, unique id) is an :attr:`EntryPlan.unplanned` row and not a
    planned one, and a device of such a row's device control that no planned
    entity rides — so an entity or device made by any other path is never
    touched. A device is removed only once it carries no entity at all, with
    ``remove_config_entry_id`` (the device belongs to this entry alone).
    """
    planned = {item.registry_key for item in plan.entities}
    stale = {item.registry_key for item in plan.unplanned} - planned
    entities = er.async_get(hass)
    for registered in er.async_entries_for_config_entry(entities, entry.entry_id):
        if registered.platform == DOMAIN and (registered.domain, registered.unique_id) in stale:
            entities.async_remove(registered.entity_id)
    kept = {control.uuid_action for control in plan.device_controls()}
    emptied = {item.device_control.uuid_action for item in plan.unplanned} - kept
    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if not any(domain == DOMAIN and value in emptied for domain, value in device.identifiers):
            continue
        if er.async_entries_for_device(entities, device.id, include_disabled_entities=True):
            continue
        devices.async_update_device(device.id, remove_config_entry_id=entry.entry_id)


async def async_setup_platform(
    hass: HomeAssistant,  # noqa: ARG001 - Home Assistant's platform setup shape
    entry: LoxoneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    platform: Platform,
) -> None:
    """Set one platform up: remember its callback, build the entry plan's entities of it, add them."""
    runtime = entry.runtime_data
    runtime.add_entities[platform] = async_add_entities
    entities: list[LoxoneEntity] = [
        item.schema.entity_cls(entry, item.control, item.schema.description, device_control=item.device_control)
        for item in runtime.plan.for_platform(platform)
    ]
    async_add_entities(entities)
