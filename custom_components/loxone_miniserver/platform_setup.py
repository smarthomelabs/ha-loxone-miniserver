"""Generic platform setup: build every platform's entities from the registry (WP-B.5).

Each platform module's ``async_setup_entry`` is one call to
:func:`async_setup_platform`. It stores the platform's add-entities callback in
``runtime.add_entities`` (B.25 adds entities later through it), plans the
entities of that platform from the registry, and adds them. The rules applied
here, once for every platform:

* a description that ``writes`` is never built for a control the structure marks
  read-only (``restrictions`` bit 1/5 [D] R4 §2.9) — the library's
  ``is_writable`` answers, with the side unknown (fail closed);
* every unique id passes the duplicate-uuid hook (:func:`.devices.claim_unique_id`,
  C.4 fills it);
* the entity rides the device of :func:`.devices.device_control` (I-D1).

No broad exception is caught: a defect in a schema fails the platform setup
loudly instead of disappearing one entity at a time.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from aioloxone.structure import UNLOCKED, is_writable

from .devices import claim_unique_id, device_control
from .registry import ControlSchema, all_schemas

if TYPE_CHECKING:
    from collections.abc import Iterable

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


def plan_entities(
    structure: Structure, *, platform: Platform | None = None, schemas: Iterable[ControlSchema] | None = None
) -> list[PlannedEntity]:
    """Every (control, row) pair that builds an entity, optionally for one platform.

    Applies the read-only rule; the order is the structure's control order, then
    the row order, so a reload plans the same list.
    """
    rows = tuple(all_schemas() if schemas is None else schemas)
    if platform is not None:
        rows = tuple(row for row in rows if row.platform == platform)
    planned: list[PlannedEntity] = []
    for control in structure.all_controls.values():
        for row in rows:
            if not row.matches(control):
                continue
            if row.description.writes and not is_writable(control, UNLOCKED):
                continue
            planned.append(PlannedEntity(control, row, device_control(control, structure)))
    return planned


def device_controls(planned: Iterable[PlannedEntity]) -> list[Control]:
    """Return the device-owning controls of ``planned``, each once, in plan order."""
    owners: dict[str, Control] = {}
    for item in planned:
        owners.setdefault(item.device_control.uuid_action, item.device_control)
    return list(owners.values())


async def async_setup_platform(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    platform: Platform,
) -> None:
    """Set one platform up: remember its callback, build its entities, add them."""
    runtime = entry.runtime_data
    runtime.add_entities[platform] = async_add_entities
    entities: list[LoxoneEntity] = []
    for item in plan_entities(runtime.structure, platform=platform):
        entity = item.schema.entity_cls(
            entry, item.control, item.schema.description, device_control=item.device_control
        )
        if entity.unique_id is not None and not claim_unique_id(hass, platform, entity.unique_id, entry.entry_id):
            continue
        entities.append(entity)
    async_add_entities(entities)
