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

A row answers two questions (WP-B.5 follow-up F1):

* **Does it apply?** (:meth:`ControlSchema.matches`) — the structure alone
  decides: the type, the sub-control flag, the ``predicate`` on the control and
  the ``parent_predicate`` on the control and its parent. A control no row
  applies to is *unmatched*, B.26's "unsupported" input.
* **Is it wanted on this entry?** (:meth:`ControlSchema.wanted_by`) — the
  entry's options decide (``generate_lightcontroller_subcontrols``,
  ``generate_scenes``, …). A row that applies but is not wanted builds nothing,
  and its control is **not** unmatched: the type is supported, the owner
  switched it off.

A third, structural answer sits between the two: :meth:`ControlSchema.excludes`
(``exclude``) — a supported control the spec never builds through this row (a
lighting controller's master). It is not unmatched either, and, unlike an
option, it never sweeps a registry entry away.

The entry-level plan built from both answers is
:func:`.platform_setup.plan_entry`; every consumer reads that one plan.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping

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
        parent_predicate: A structural test that also sees the control's parent
            (``None`` for a top-level control, or when the structure has no
            such parent): ``(control, parent) -> bool``. A control it refuses
            is not matched, so it is unmatched unless another row applies.
        exclude: A structural exclusion of a control the row applies to,
            ``(control, parent) -> bool``: the spec names it supported but never
            built by this row (a lighting controller's master). It is not
            unmatched, gets no entity, and an existing registry entry for it is
            never removed by the option sweep.
        wanted: An entry-aware gate, ``(control, parent, options) -> bool``,
            read with the entry's ``options`` only; ``None`` is always wanted.
            A control it refuses still matches (it is supported, not
            unmatched) but gets no entity, and no device unless another row
            builds one; the reload after the option changed removes what it
            built before (:func:`.platform_setup.async_remove_unplanned`).
        refused: The control's own answer, ``(control) -> bool``: the row
            applies and the control streams the state, yet the control's named
            capability detail says ``false`` (the ventilation ``has*`` details,
            ``LC-I.F9-5``). Like ``wanted`` it builds nothing and can have an
            existing record removed — but by the control's answer, not the
            entry's option, so the removal waits while the entry's takeover
            review is open. ``None`` is never refused.
        live_checks: Open live-check ids (``LC-…``/``F#…``) the owning package
            declared for this row (WP-B.26: read by ``scripts/gen_supported.py``
            for the "open live checks" column; a small additive field on B.5's
            dataclass, per the WP-B.26 deliverable list).
        evidence: The evidence grade of this row's hardware claims for the
            generated page's "evidence (D/O/I)" column (same deliverable list:
            ``D`` documented, ``O`` observed on hardware, ``I`` inferred; the
            owning package fills it, ``-`` on the page until it does).
        notes: One line the generated page shows beside the row (same
            provenance).
    """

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
    live_checks: tuple[str, ...] = ()
    evidence: str = ""
    notes: str = ""

    def matches(self, control: Control, parent: Control | None = None) -> bool:
        """Whether this row applies to ``control`` (whose parent control is ``parent``).

        The structure alone decides; the entry's options do not
        (:meth:`wanted_by`). Pass the parent for a sub-control
        (:func:`parent_of`): a row with a ``parent_predicate`` sees ``None``
        otherwise.
        """
        if control.type not in self.control_types:
            return False
        if control.parent is not None and not self.sub_controls:
            return False
        if self.predicate is not None and not self.predicate(control):
            return False
        return self.parent_predicate is None or self.parent_predicate(control, parent)

    def wanted_by(self, control: Control, parent: Control | None, options: Mapping[str, Any]) -> bool:
        """Whether the entry's ``options`` want this row's entity for ``control`` (``None`` gate: yes)."""
        return self.wanted is None or self.wanted(control, parent, options)

    def excludes(self, control: Control, parent: Control | None) -> bool:
        """Whether the spec never builds this row's entity for ``control`` (``None``: never excluded)."""
        return self.exclude is not None and self.exclude(control, parent)

    def refused_by(self, control: Control) -> bool:
        """Whether the control itself refuses this row's feature (``None`` gate: never).

        The ventilation ``has*`` capability details (``LC-I.F9-5``): the row applies — the
        control streams the state — but its named detail answers ``false``. Such a row builds
        nothing and is unplanned as :attr:`~.platform_setup.Unplanned.NOT_ADVERTISED`, one of
        the two reasons :func:`.platform_setup.async_remove_unplanned` may remove an existing
        record for (never while the entry's takeover review is open).
        """
        return self.refused is not None and self.refused(control)


def is_unmatched(control: Control, applying: Iterable[ControlSchema]) -> bool:
    """Apply the one unmatched rule: a visualised control no row applies to.

    A control with an empty type is "do not visualise" [D Structure File v17
    p. 15] and is never unmatched. :func:`unmatched_controls` and the entry
    plan (:attr:`.platform_setup.EntryPlan.unmatched`) both use this.
    """
    return control.visualised and not any(True for _ in applying)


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
        if is_unmatched(control, schemas_for(control, rows, parent=parent_of(control, structure)))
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
