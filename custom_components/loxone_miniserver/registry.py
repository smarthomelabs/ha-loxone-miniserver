"""The control registry: which Loxone controls become which entities (WP-B.5).

The Z-Wave JS / Matter discovery-schema pattern (R2 §2.3): a declarative table of
:class:`ControlSchema` rows, each mapping a Loxone control type (plus an optional
predicate on the typed control) to one ``(platform, description, entity class)``.
Every platform module owns its rows in a module-level ``SCHEMAS`` tuple; this
module only collects them (:func:`all_schemas`) and answers which rows match a
control (:func:`schemas_for`). Adding a control type is adding rows, never a
branch here (``docs/development.md`` "Adding a control type").

Rows match the library's typed control classes (``aioloxone.controls``), never a
raw structure dict; ``control.type`` is the Loxone type string verbatim.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from aioloxone.structure import Control, Structure
    from homeassistant.const import Platform

    from .entity import LoxoneEntity, LoxoneEntityDescription


@dataclass(frozen=True, kw_only=True)
class ControlSchema:
    """One registry row: a control type (plus predicate) becomes one entity on one platform.

    Attributes:
        control_types: The Loxone type strings this row matches.
        platform: The Home Assistant platform the entity is built on.
        description: The entity's description.
        entity_cls: The platform's entity class (a :class:`LoxoneEntity`).
        predicate: An extra test on the typed control (its details or states);
            ``None`` matches every control of the listed types.
        sub_controls: Whether a sub-control (``control.parent`` set) of a
            listed type matches too; top-level controls always do.
    """

    control_types: frozenset[str]
    platform: Platform
    description: LoxoneEntityDescription
    entity_cls: type[LoxoneEntity]
    predicate: Callable[[Control], bool] | None = None
    sub_controls: bool = False

    def matches(self, control: Control) -> bool:
        """Whether this row builds an entity for ``control``."""
        if control.type not in self.control_types:
            return False
        if control.parent is not None and not self.sub_controls:
            return False
        return self.predicate is None or self.predicate(control)


def all_schemas() -> tuple[ControlSchema, ...]:
    """Every row of every platform module's ``SCHEMAS``, in platform order, each once.

    A shared module's rows (``health.SCHEMAS`` in both ``sensor`` and
    ``binary_sensor``) are reachable from two platform modules; the row object
    is collected once.
    """
    seen: set[int] = set()
    rows: list[ControlSchema] = []
    for module in _PLATFORM_MODULES:
        for schema in module.SCHEMAS:
            if id(schema) not in seen:
                seen.add(id(schema))
                rows.append(schema)
    return tuple(rows)


def schemas_for(control: Control, schemas: Iterable[ControlSchema] | None = None) -> list[ControlSchema]:
    """Return the rows that build an entity for ``control`` (all registered rows by default)."""
    return [schema for schema in (all_schemas() if schemas is None else schemas) if schema.matches(control)]


def unmatched_controls(structure: Structure, schemas: Iterable[ControlSchema] | None = None) -> list[Control]:
    """Every visualised control (sub-controls included) that no row matches — B.26's input.

    A control with an empty type is "do not visualise" [D Structure File v17
    p. 15] and is never listed.
    """
    rows = all_schemas() if schemas is None else tuple(schemas)
    return [
        control
        for control in structure.all_controls.values()
        if control.visualised and not any(schema.matches(control) for schema in rows)
    ]


# Every platform module, imported here once so :func:`all_schemas` never imports in
# the event loop (Home Assistant imports this package in its executor). The
# platform modules import :class:`ControlSchema` from this module, which is defined
# above, so the cycle resolves; ``SCHEMAS`` is only read at call time.
from . import (  # noqa: E402
    alarm_control_panel,
    binary_sensor,
    button,
    camera,
    climate,
    cover,
    event,
    fan,
    image,
    light,
    lock,
    media_player,
    number,
    scene,
    select,
    sensor,
    switch,
    text,
    valve,
    weather,
)

#: The platform modules in ``const.PLATFORMS`` order (a test pins the two equal).
_PLATFORM_MODULES = (
    alarm_control_panel,
    binary_sensor,
    button,
    camera,
    climate,
    cover,
    event,
    fan,
    image,
    light,
    lock,
    media_player,
    number,
    scene,
    select,
    sensor,
    switch,
    text,
    valve,
    weather,
)
