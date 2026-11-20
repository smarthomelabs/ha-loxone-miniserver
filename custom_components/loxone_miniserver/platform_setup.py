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
* the selective-import option (:mod:`.selective`, WP-B.26) plans an excluded
  control's rows as :attr:`Unplanned.NOT_WANTED` too — it is an entry option
  like any ``wanted`` gate, so the sweep treats it alike;
* a description that ``writes`` is never built for a control the structure marks
  read-only (``restrictions`` bit 1/5 [D] R4 §2.9) — the library's
  ``is_writable`` answers, with the side unknown (fail closed);
* every unique id passes the duplicate-uuid hook;
* the entity rides the device of :func:`.devices.device_control` (I-D1).

Each platform module's ``async_setup_entry`` is one call to
:func:`async_setup_platform`. It stores the platform's add-entities callback in
``runtime.add_entities`` and adds the entry plan's entities of that platform.
The callback has no reader today: the live structure pass (B.25) adds nothing
through it and ends in one debounced entry reload instead, so dropping or
keeping the field is an open follow-up.

No broad exception is caught: a defect in a schema fails the setup loudly
instead of disappearing one entity at a time.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from aioloxone.structure import UNLOCKED, is_writable
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import UNDEFINED, UndefinedType

from . import selective
from .const import DOMAIN
from .devices import claim_unique_id, device_control
from .registry import ControlSchema, all_schemas, is_unmatched, parent_of

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aioloxone.structure import Control, Structure
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity import Entity
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import LoxoneEntity
    from .runtime import LoxoneConfigEntry


class Unplanned(StrEnum):
    """Why a row that applies to a control builds nothing on this entry."""

    #: The spec never builds it through this row (``ControlSchema.exclude``, a controller's master).
    EXCLUDED = "excluded"
    #: The entry's options switched it off (``ControlSchema.wanted``) — the only reason the sweep acts on.
    NOT_WANTED = "not_wanted"
    #: A writing row on a control the structure marks read-only.
    READ_ONLY = "read_only"
    #: The duplicate-uuid hook refused the id (C.4).
    REFUSED = "refused"


@dataclass(frozen=True, slots=True)
class PlannedEntity:
    """One entity the registry plans: the control, its row and the control whose device it rides.

    ``reason`` is ``None`` for a planned entity and says why for an
    :attr:`EntryPlan.unplanned` one.
    """

    control: Control
    schema: ControlSchema
    device_control: Control
    reason: Unplanned | None = None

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
            entry, each with its :class:`Unplanned` reason. The sweep
            (:func:`async_remove_unplanned`) acts only on
            :attr:`Unplanned.NOT_WANTED`.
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
        if is_unmatched(control, applying):
            unmatched.append(control)
        for row in applying:
            item = PlannedEntity(control, row, device_control(control, structure))
            reason = _unplanned_reason(item, parent, options, hass, entry_id)
            if reason is None:
                planned.append(item)
            else:
                unplanned.append(PlannedEntity(item.control, row, item.device_control, reason))
    return EntryPlan(tuple(planned), tuple(unplanned), tuple(unmatched))


def _unplanned_reason(
    item: PlannedEntity,
    parent: Control | None,
    options: Mapping[str, Any],
    hass: HomeAssistant | None,
    entry_id: str | None,
) -> Unplanned | None:
    """Why one applying row builds nothing (``None``: it builds): excluded, not wanted, read-only, refused."""
    if item.schema.excludes(item.control, parent):
        return Unplanned.EXCLUDED
    if not item.schema.wanted_by(item.control, parent, options):
        return Unplanned.NOT_WANTED
    if selective.control_excluded(options, item.control, parent):
        # The selective-import option (WP-B.26, D18): an entry option switched it
        # off, so the sweep below removes the entities and emptied devices.
        return Unplanned.NOT_WANTED
    if item.schema.description.writes and not is_writable(item.control, UNLOCKED):
        return Unplanned.READ_ONLY
    refused = (
        hass is not None
        and entry_id is not None
        and not claim_unique_id(hass, item.schema.platform, item.unique_id, entry_id)
    )
    if refused:
        return Unplanned.REFUSED
    return None


def device_controls(planned: Iterable[PlannedEntity]) -> list[Control]:
    """Return the device-owning controls of ``planned``, each once, in plan order."""
    owners: dict[str, Control] = {}
    for item in planned:
        owners.setdefault(item.device_control.uuid_action, item.device_control)
    return list(owners.values())


@callback
def async_remove_unplanned(hass: HomeAssistant, entry: LoxoneConfigEntry, plan: EntryPlan) -> None:
    """Remove the registry entries of rows an entry option switched off, then their emptied devices.

    The stale-devices pattern for an entry option turned off (``foundation.md``
    §1.3 covers controls gone from the structure; WP-B.25 owns that sweep).
    Only :attr:`Unplanned.NOT_WANTED` rows are judged — never an excluded row,
    a read-only control or a refused id: those are structural or another
    entry's, and a takeover may have moved such an entry here before its
    review (K-17, ``foundation.md`` §1.3). An entity goes when its (platform,
    unique id) is such a row's and no planned row's; a device goes when it is
    such a row's device control, no planned entity rides it, and it carries no
    entity at all, disabled ones included (``remove_config_entry_id``: the
    device belongs to this entry alone). An entity or device made by any other
    path is never touched.
    """
    switched_off = [item for item in plan.unplanned if item.reason is Unplanned.NOT_WANTED]
    planned = {item.registry_key for item in plan.entities}
    stale = {item.registry_key for item in switched_off} - planned
    entities = er.async_get(hass)
    for registered in er.async_entries_for_config_entry(entities, entry.entry_id):
        if registered.platform == DOMAIN and (registered.domain, registered.unique_id) in stale:
            entities.async_remove(registered.entity_id)
    kept = {control.uuid_action for control in plan.device_controls()}
    emptied = {item.device_control.uuid_action for item in switched_off} - kept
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
    """Set one platform up: remember its callback, build the entry plan's entities of it, add them.

    The stored callback records every entity it adds in
    :attr:`LoxoneRuntime.built_registry_keys` (domain, unique id), so the
    dynamic paths that add through :attr:`LoxoneRuntime.add_entities` -
    window-contact locks, late arrivals - are counted as built exactly like
    the plan's rows; the takeover's not-continued report (WP-C.3 step 7)
    reads that ledger.
    """
    runtime = entry.runtime_data

    def _add_and_record(
        new_entities: Iterable[Entity],
        update_before_add: bool = False,  # noqa: FBT001,FBT002 - mirrors the core callback's signature
        config_subentry_id: str | None | UndefinedType = UNDEFINED,
    ) -> None:
        entities = list(new_entities)  # a generator must not be drained by the recording loop
        for entity in entities:
            if entity.unique_id is not None:
                runtime.built_registry_keys.add((platform.value, entity.unique_id))
        if config_subentry_id is UNDEFINED:
            async_add_entities(entities, update_before_add=update_before_add)
        else:
            async_add_entities(entities, update_before_add=update_before_add, config_subentry_id=config_subentry_id)

    runtime.add_entities[platform] = _add_and_record
    entities: list[LoxoneEntity] = [
        item.schema.entity_cls(entry, item.control, item.schema.description, device_control=item.device_control)
        for item in runtime.plan.for_platform(platform)
    ]
    _add_and_record(entities)
