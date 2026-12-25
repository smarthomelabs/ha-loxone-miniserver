"""Map Loxone controls to Home Assistant entities."""

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.loader import async_get_integration

from .const import DOMAIN, PLATFORMS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping
    from types import ModuleType

    from aioloxone.structure import Control, Structure
    from homeassistant.const import Platform
    from homeassistant.core import HomeAssistant

    from .entity import LoxoneEntity, LoxoneEntityDescription


@dataclass(frozen=True, kw_only=True)
class ControlSchema:
    """Describe how a control type maps to an entity."""

    control_types: frozenset[str]
    platform: Platform
    description: LoxoneEntityDescription
    entity_cls: type[LoxoneEntity]
    predicate: Callable[[Control], bool] | None = None
    sub_controls: bool = False
    parent_predicate: Callable[[Control, Control | None], bool] | None = None
    wanted: Callable[[Control, Control | None, Mapping[str, Any]], bool] | None = None
    exclude: Callable[[Control, Control | None], bool] | None = None
    refused: Callable[[Control], bool] | None = None

    def matches(self, control: Control, control_parent: Control | None = None) -> bool:
        """Return whether the row applies to the control."""
        parent_predicate = self.parent_predicate  # feature: parent_predicate
        return (
            control.type in self.control_types
            and (control.parent is None or self.sub_controls)
            and (self.predicate is None or self.predicate(control))  # feature: predicate
            and (parent_predicate is None or parent_predicate(control, control_parent))  # feature: parent_predicate
        )

    def wanted_by(self, control: Control, parent: Control | None, options: Mapping[str, Any]) -> bool:
        """Return whether the entry options allow this entity."""
        return self.wanted is None or self.wanted(control, parent, options)

    def excludes(self, control: Control, parent: Control | None) -> bool:
        """Return whether the row excludes this control."""
        return self.exclude is not None and self.exclude(control, parent)

    def refused_by(self, control: Control) -> bool:
        """Return whether a capability reported by the control rules out the entity."""
        return self.refused is not None and self.refused(control)


def is_unmatched(control: Control, *, matched: bool) -> bool:
    """Return whether a visible control matches no row."""
    return control.visualised and not matched


def parent_of(control: Control, structure: Structure) -> Control | None:
    """Return ``control``'s parent control, or ``None`` (top level, or a parent the structure lacks)."""
    return None if control.parent is None else structure.all_controls.get(control.parent)


def nothing_built(_control: Control | None, _parent: Control | None) -> bool:
    """Tell a supported block from an unknown one: the one ``exclude`` that never builds.

    Rows for such types apply and exclude (the third answer of the module
    docstring): ``EnergyManager`` and ``EnergyFlowMonitor`` in ``energy.py``
    (``sensor.md`` §2), the daytimer family in ``climate.py`` (``climate.md``
    intro: "Daytimer sub-controls create no entity … A standalone daytimer block
    contributes no entity in 1.0 either"). The type stays **known**: no
    ``-unsupported`` sensor and no Unsupported row on the generated page. That
    page recognises *this function* (by identity) to render such a row
    "(none in 1.0)" and count its type separately (``scripts/gen_supported.py``).
    """
    return True


async def async_get_schemas(hass: HomeAssistant) -> tuple[ControlSchema, ...]:
    """Load platform descriptions through Home Assistant before planning."""
    integration = await async_get_integration(hass, DOMAIN)
    modules = await integration.async_get_platforms(PLATFORMS)
    return _collect_schemas(modules[platform] for platform in PLATFORMS)


def _collect_schemas(modules: Iterable[ModuleType]) -> tuple[ControlSchema, ...]:
    """Collect descriptions in platform order."""
    unique = {id(schema): schema for module in modules for schema in module.SCHEMAS}  # feature: deduplicate_schemas
    return tuple(unique.values())  # feature: deduplicate_schemas
    return tuple(schema for module in modules for schema in module.SCHEMAS)  # feature: !deduplicate_schemas


def all_schemas() -> tuple[ControlSchema, ...]:
    """Collect descriptions after Home Assistant has loaded the platforms."""
    return _collect_schemas(sys.modules[f"{__package__}.{platform}"] for platform in PLATFORMS)


def schemas_for(
    control: Control, schemas: Iterable[ControlSchema] | None = None, *, parent: Control | None = None
) -> list[ControlSchema]:
    """Return the rows that apply to ``control`` (all registered rows by default; options not read)."""
    return [schema for schema in (all_schemas() if schemas is None else schemas) if schema.matches(control, parent)]


def type_unsupported_controls(structure: Structure, schemas: Iterable[ControlSchema] | None = None) -> list[Control]:
    """Every visualised control whose **type** no registry row lists at all — WP-B.26's sensor input.

    The type-level reading of "whose type has no schema" (WP-B.26 goal 1), and the
    same split the generated page makes (``scripts/gen_supported.py``: a type with
    rows is supported). It differs from :func:`unmatched_controls`, which is
    per-instance: a control of a *known* type whose own instance builds no entity
    — a ``Radio`` with an empty option list, a ``WindowMonitor`` whose entity is
    its contact list, a control whose row a ``predicate`` declines — is a
    supported control, not an unsupported one. Building an "Unsupported" sensor
    for those would name a type this integration does know and re-run a row's
    ``predicate`` (with its own skip line) a second time. A control with an empty
    type is "do not visualise" [D Structure File v17 p. 15] and is never listed.
    """
    rows = all_schemas() if schemas is None else tuple(schemas)
    known = {control_type for row in rows for control_type in row.control_types}
    return [
        control
        for control in structure.all_controls.values()
        if control.visualised and control.type and control.type not in known
    ]


def unmatched_controls(structure: Structure, schemas: Iterable[ControlSchema] | None = None) -> list[Control]:
    """Every visualised control (sub-controls included) that no row applies to — B.26's input.

    A control with an empty type is "do not visualise" [D Structure File v17
    p. 15] and is never listed. The entry's options play no part: a control
    whose row an option switched off is supported, not unmatched. An entry's
    own list is :attr:`.platform_setup.EntryPlan.unmatched`, built by the same
    rule in the same pass as its entities.
    """
    rows = all_schemas() if schemas is None else tuple(schemas)
    return [
        control
        for control in structure.all_controls.values()
        if is_unmatched(control, matched=bool(schemas_for(control, rows, parent=parent_of(control, structure))))
    ]
