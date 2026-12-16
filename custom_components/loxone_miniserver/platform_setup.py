"""Plan and set up entities for a Miniserver config entry."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from aioloxone.structure import UNLOCKED, is_writable
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from . import extension, features
from .const import DOMAIN
from .devices import claim_unique_id, device_control
from .registry import ControlSchema, all_schemas, is_unmatched, parent_of

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from aioloxone.structure import Control, Structure
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from .entity import LoxoneEntity
    from .runtime import LoxoneConfigEntry


class Unplanned(StrEnum):
    """Describe why an applicable row did not produce an entity."""

    #: The row excludes this control.  # feature: _unplanned_reason
    EXCLUDED = "excluded"  # feature: _unplanned_reason
    #: The entry's options switched it off (``ControlSchema.wanted``).
    NOT_WANTED = "not_wanted"  # feature: option_disabled_keys
    #: The control's own named capability detail answers ``false`` (the ventilation ``has*``
    #: details, ``LC-I.F9-5``) — the second reason the sweep acts, gated on the takeover review.
    NOT_ADVERTISED = "not_advertised"  # feature: async_remove_unplanned
    READ_ONLY = "read_only"
    #: The duplicate-uuid hook refused the id.  # feature: claim_unique_id
    REFUSED = "refused"  # feature: claim_unique_id


@dataclass(frozen=True, slots=True)
class PlannedEntity:
    """Pair a control and its description with the control that owns the device."""

    control: Control
    schema: ControlSchema
    device_control: Control
    reason: Unplanned | None = None

    @property
    def unique_id(self) -> str:
        """Build the entity's unique ID from its description."""
        return self.schema.description.unique_id_fn(self.control)

    @property
    def registry_key(self) -> tuple[str, str]:
        """Return the entity registry key as the platform and unique ID pair."""
        return (str(self.schema.platform), self.unique_id)


@dataclass(frozen=True, slots=True)
class EntryPlan:
    """Store the entities and refusals found while planning an entry."""

    entities: tuple[PlannedEntity, ...] = ()
    unplanned: tuple[PlannedEntity, ...] = ()
    unmatched: tuple[Control, ...] = ()

    def for_platform(self, platform: Platform) -> list[PlannedEntity]:
        """Return the planned entities of one platform, in plan order."""
        return [item for item in self.entities if item.schema.platform == platform]

    def option_disabled_keys(self) -> set[tuple[str, str]]:
        """Return the (domain, unique id) keys an entry option switched off and no planned row builds.

        One set, two consumers (review 1): :func:`async_remove_unplanned`
        deletes exactly these, and the takeover's "not continued" report
        names the moved records among them instead of letting them be
        deleted while its review is open (``adopt.py``).
        """
        switched_off = {item.registry_key for item in self.unplanned if item.reason is Unplanned.NOT_WANTED}
        return switched_off - {item.registry_key for item in self.entities}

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
    """Yield entities permitted by the control, its schema, and the entry options."""
    return list(_plan(structure, schemas, options or {}, platform=platform).entities)


def plan_entry(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    structure: Structure,
    *,
    schemas: Iterable[ControlSchema] | None = None,
) -> EntryPlan:
    """Build the entity plan for the entry."""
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
        if is_unmatched(control, applying):  # feature: unmatched_controls
            unmatched.append(control)
        for row in applying:
            item = PlannedEntity(control, row, device_control(control, structure))
            if (reason := _unplanned_reason(item, parent, options)) is not None:  # feature: _unplanned_reason
                unplanned.append(PlannedEntity(item.control, row, item.device_control, reason))
                continue
            if row.description.writes and not is_writable(control, UNLOCKED):
                unplanned.append(PlannedEntity(control, row, item.device_control, Unplanned.READ_ONLY))
                continue
            if (  # feature: claim_unique_id
                hass is not None
                and entry_id is not None
                and not claim_unique_id(hass, row.platform, item.unique_id, entry_id)
            ):
                unplanned.append(PlannedEntity(control, row, item.device_control, Unplanned.REFUSED))
                continue
            planned.append(item)
    return EntryPlan(tuple(planned), tuple(unplanned), tuple(unmatched))


def _unplanned_reason(
    item: PlannedEntity,
    parent: Control | None,
    options: Mapping[str, Any],
) -> Unplanned | None:
    """Return exclusions from the row, the entry's options or the control's capabilities."""
    if item.schema.excludes(item.control, parent):
        return Unplanned.EXCLUDED
    if not item.schema.wanted_by(item.control, parent, options):
        return Unplanned.NOT_WANTED
    if features.control_excluded(options, item.control, parent):  # feature: features
        # An excluding entry option (the selective import, WP-B.26, D18, joins here
        # through features.py) switched it off, so the sweep below removes the
        # entities and emptied devices.
        return Unplanned.NOT_WANTED
    if item.schema.refused_by(item.control):
        # The control's own named capability detail answers false (the ventilation has*
        # details, LC-I.F9-5): the block refuses the feature on itself.
        return Unplanned.NOT_ADVERTISED
    return None


def device_controls(planned: Iterable[PlannedEntity]) -> list[Control]:
    """Return the device-owning controls of ``planned``, each once, in plan order."""
    owners: dict[str, Control] = {}
    for item in planned:
        owners.setdefault(item.device_control.uuid_action, item.device_control)
    return list(owners.values())


@callback
def async_remove_unplanned(hass: HomeAssistant, entry: LoxoneConfigEntry, plan: EntryPlan) -> None:
    """Remove the registry entries of rows not built on this entry, then their emptied devices.

    The stale-devices pattern for an entry option turned off (``foundation.md``
    §1.3 covers controls gone from the structure; WP-B.25 owns that sweep).
    Two reasons are judged: :attr:`Unplanned.NOT_WANTED` (the entry's options)
    and :attr:`Unplanned.NOT_ADVERTISED` (the control's own named detail answers
    ``false``, ``LC-I.F9-5``) — never an excluded row, a read-only control or a
    refused id: those are structural or another entry's, and a takeover may have
    moved such an entry here before its review (K-17, ``foundation.md`` §1.3).
    An entity goes when its (platform, unique id) is such a row's and no planned
    row's; a device goes when it is such a row's device control, no planned
    entity rides it, and it carries no entity at all, disabled ones included
    (``remove_config_entry_id``: the device belongs to this entry alone). An
    entity or device made by any other path is never touched.

    While the entry's cleanup is held (:func:`.stale.cleanup_held`: a wrapping
    build's takeover review is unresolved; core never holds) the sweep skips
    the entry entirely — the same shared gate as :func:`.stale.async_remove_stale`,
    because an *adopted* record of an option-disabled row is the owner's
    history, not an integration leftover: it reaches the review as
    ``option_disabled`` and only the closed review lets it be removed
    (review 1; the order is adopt → review → cleanup). The detail-refused rows
    wait for that same gate: a moved record may be exactly what the owner is
    comparing.
    """
    if extension.current().cleanup_held(hass, entry):  # feature: extension
        return
    switched_off = [item for item in plan.unplanned if item.reason is Unplanned.NOT_WANTED]
    refused = [item for item in plan.unplanned if item.reason is Unplanned.NOT_ADVERTISED]
    planned = {item.registry_key for item in plan.entities}
    # option_disabled_keys() stays NOT_WANTED-only: the takeover's report labels the records
    # among its keys ``option_disabled``, and a detail-refused row is no option's doing.
    drop = plan.option_disabled_keys() | ({item.registry_key for item in refused} - planned)
    removable = [*switched_off, *refused]
    entities = er.async_get(hass)
    for registered in er.async_entries_for_config_entry(entities, entry.entry_id):
        if registered.platform == DOMAIN and (registered.domain, registered.unique_id) in drop:
            entities.async_remove(registered.entity_id)
    kept = {control.uuid_action for control in plan.device_controls()}
    emptied = {item.device_control.uuid_action for item in removable} - kept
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
    """Add this platform's planned entities."""
    runtime = entry.runtime_data
    runtime.add_entities[platform] = async_add_entities
    entities: list[LoxoneEntity] = [
        item.schema.entity_cls(entry, item.control, item.schema.description, device_control=item.device_control)
        for item in runtime.plan.for_platform(platform)
    ]
    async_add_entities(entities)
