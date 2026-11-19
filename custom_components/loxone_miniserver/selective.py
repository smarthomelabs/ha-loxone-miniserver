"""Selective import: which controls of a Miniserver become entities (WP-B.26).

Owner decision **D18** ("import everything; the preview offers exclusion",
``docs/rework/prompts/README.md`` §5) and ``storage-layout.md`` §1: options key
``excluded`` (``const.CONF_EXCLUDED``, declared by WP-B.4, never rendered by it),
default **nothing excluded**. The stored shape is

.. code-block:: json

   {"rooms": [<room uuid>, …], "types": [<Loxone type string>, …], "controls": [<control uuid>, …]}

Rooms are keyed by the **room uuid** so a room rename in Loxone cannot silently
re-include a room the owner excluded; types are the Loxone type strings verbatim;
controls by their file-key uuid (the identity ``storage-layout.md`` §4 gives a
control, stable across reloads for a given programme).

One control is excluded when its room, its type or its own uuid is in the set. A
sub-control has no room of its own (library ``structure.md``: sub-controls carry
neither room nor category and inherit nothing), so the room of an excluded
sub-control is judged on its **parent's** room — excluding a room excludes the
circuits hung in it. A malformed stored value (not a mapping, not a list, a
non-string member) is ignored part by part, never fatal: the plan must survive an
option hand-edited into junk.

The gate itself sits in :func:`.platform_setup._unplanned_reason`: an excluded row
plans as :class:`~.platform_setup.Unplanned.NOT_WANTED`, "the entry's options
switched it off", which is exactly what this option is — so the stale sweep of
:func:`.platform_setup.async_remove_unplanned` removes the entities and the now
empty devices on the reload the options flow triggers, and re-adds them when the
owner includes the room again. WP-B.25's ``dynamic.py`` is not merged yet; when it
is, its build path calls :func:`is_excluded` (WP-B.26 card, Inputs: "add one call
``selective.is_excluded(entry, control)`` where B.25 builds entities").
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal

from .const import CONF_EXCLUDED
from .devices import device_control

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aioloxone.structure import Control, Room, Structure
    from homeassistant.helpers.selector import SelectOptionDict

    from .platform_setup import PlannedEntity
    from .registry import ControlSchema
    from .runtime import LoxoneConfigEntry

#: The three parts of the stored option, in flow page order.
OPTION_PARTS: Final = ("rooms", "types", "controls")

PreviewKind = Literal["room", "type", "control"]


@dataclass(frozen=True, slots=True)
class PreviewRow:
    """One selectable line of the import step: what it is, what it holds, what it builds.

    Attributes:
        kind: Whether the row is a room, a control type or a single control.
        key: The value stored in ``excluded`` for this row (room uuid, type
            string, control uuid).
        label: The UI label — project text (room and control names) included:
            it is rendered to the owner in their own config flow and is never
            logged (``foundation.md`` §1.2).
        controls: How many visualised controls the row holds.
        entities: How many entities it would create with every option at the
            entry's current value except the exclusion itself (D18's preview).
        room: The room uuid a control row belongs to (the device owner's room,
            the parent's for a sub-control); ``None`` on the other kinds and
            when no room resolves.
        control_type: The Loxone type string of a control row; ``None`` on the
            other kinds.
    """

    kind: PreviewKind
    key: str
    label: str
    controls: int
    entities: int
    room: str | None = None
    control_type: str | None = None


def _string_set(value: object) -> frozenset[str]:
    """Return the usable members of one stored part; anything else is ignored."""
    if not isinstance(value, (list, tuple, set, frozenset)):
        return frozenset()
    return frozenset(item for item in value if isinstance(item, str) and item)


def _parts(options: Mapping[str, object]) -> Mapping[str, frozenset[str]]:
    """Parse the stored ``excluded`` option into its three usable sets."""
    stored = options.get(CONF_EXCLUDED)
    if not isinstance(stored, Mapping):
        stored = {}
    return {part: _string_set(stored.get(part)) for part in OPTION_PARTS}


def control_excluded(options: Mapping[str, object], control: Control, parent: Control | None) -> bool:
    """Whether ``options`` exclude ``control`` (``parent`` its parent control, if any).

    The planning-time form: :func:`.platform_setup._plan` has the options mapping
    and the parent in hand and must stay free of ``entry`` plumbing. The room of a
    control without one is its parent's room (module docstring).
    """
    parts = _parts(options)
    room: Room | None = control.room if control.room is not None else (parent.room if parent is not None else None)
    return bool(
        (room is not None and room.uuid in parts["rooms"])
        or (control.type and control.type in parts["types"])
        or (control.uuid in parts["controls"])
    )


def is_excluded(entry: LoxoneConfigEntry, control: Control) -> bool:
    """Whether the entry's options exclude ``control`` (the public gate).

    This is the one call WP-B.25 makes where it builds entities (card, Inputs);
    :func:`.platform_setup._unplanned_reason` uses the planning-time form below it.
    """
    structure = entry.runtime_data.structure
    parent = None if control.parent is None else structure.all_controls.get(control.parent)
    return control_excluded(entry.options, control, parent)


def _room_of(control: Control, structure: Structure) -> Room | None:
    """Return the room a control stands in: its own, else the device owner's, else none."""
    if control.room is not None:
        return control.room
    return device_control(control, structure).room


def preview(  # noqa: C901 - the import page's three row kinds, each counted from the same two passes
    structure: Structure,
    schemas: Iterable[ControlSchema] | None = None,
    options: Mapping[str, object] | None = None,
) -> list[PreviewRow]:
    """Return the import step's rows: every room, every type, every visualised control.

    ``entities`` counts what the row creates under ``options`` **with the exclusion
    ignored** — the preview shows what a row is worth before the owner decides, and
    D18's default (nothing excluded) is the state those counts promise. ``schemas``
    and ``options`` exist for tests and for the flow's own entry; the count then
    respects the entry's other options (scenes, sub-controls, …) so preview and
    entity registry agree, and counts the always-built unsupported sensor of a
    type-unsupported control just like a planned entity: excluding that row removes it
    too. Room, type and control rows count the same planned entities, each from
    its own angle; the flow renders them in one pass.
    """
    from .platform_setup import plan_entities  # noqa: PLC0415 - platform_setup imports this module for the gate
    from .registry import type_unsupported_controls  # noqa: PLC0415 - same circular-avoidance reason

    counted = plan_entities(
        structure,
        schemas=schemas,
        options={key: value for key, value in (options or {}).items() if key != CONF_EXCLUDED},
    )
    by_room: dict[str, int] = {}
    by_type: dict[str, int] = {}
    by_control: dict[str, int] = {}
    for item in counted:
        room = _room_of(item.control, structure)
        if room is not None:
            by_room[room.uuid] = by_room.get(room.uuid, 0) + 1
        if item.control.type:
            by_type[item.control.type] = by_type.get(item.control.type, 0) + 1
        by_control[item.control.uuid] = by_control.get(item.control.uuid, 0) + 1
    for control in type_unsupported_controls(structure, schemas):
        room = _room_of(control, structure)
        if room is not None:
            by_room[room.uuid] = by_room.get(room.uuid, 0) + 1
        if control.type:
            by_type[control.type] = by_type.get(control.type, 0) + 1
        by_control[control.uuid] = by_control.get(control.uuid, 0) + 1

    room_rows: dict[str, PreviewRow] = {}
    type_rows: dict[str, PreviewRow] = {}
    control_rows: list[PreviewRow] = []
    room_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    for control in structure.all_controls.values():
        if not control.visualised:
            continue
        room = _room_of(control, structure)
        if room is not None:
            room_counts[room.uuid] = room_counts.get(room.uuid, 0) + 1
            if room.uuid not in room_rows:
                room_rows[room.uuid] = PreviewRow("room", room.uuid, room.name or room.uuid, 0, 0)
        if control.type:
            type_counts[control.type] = type_counts.get(control.type, 0) + 1
            type_rows.setdefault(control.type, PreviewRow("type", control.type, control.type, 0, 0))
        label = control.name or control.uuid
        if room is not None and room.name:
            label = f"{label} ({room.name})"
        control_rows.append(
            PreviewRow(
                "control",
                control.uuid,
                label,
                1,
                by_control.get(control.uuid, 0),
                room.uuid if room is not None else None,
                control.type or None,
            )
        )
    rooms = [
        PreviewRow("room", key, row.label, room_counts[key], by_room.get(key, 0)) for key, row in room_rows.items()
    ]
    types = [
        PreviewRow("type", key, row.label, type_counts[key], by_type.get(key, 0)) for key, row in type_rows.items()
    ]
    return [*rooms, *types, *control_rows]


def excluded_count(structure: Structure, options: Mapping[str, object]) -> int:
    """How many visualised controls the stored (or pending) exclusion removes."""
    total = 0
    for control in structure.all_controls.values():
        if not control.visualised:
            continue
        parent = None if control.parent is None else structure.all_controls.get(control.parent)
        total += control_excluded(options, control, parent)
    return total


def select_options(rows: Iterable[PreviewRow], kind: PreviewKind) -> list[SelectOptionDict]:
    """Turn preview rows of one kind into ``SelectSelector`` options, counts in the label."""
    return [
        {
            "value": row.key,
            "label": f"{row.label} — {row.controls} control{'s' if row.controls != 1 else ''}, {row.entities} entities",
        }
        for row in rows
        if row.kind == kind
    ]


def control_options(rows: list[PreviewRow], pending: Mapping[str, Iterable[str]]) -> list[SelectOptionDict]:
    """Single-control options for the controls inside the *included* rooms and types.

    ``pending`` is the room/type selection of the flow's first page: page two offers
    only what page one leaves in (card: "a 'single controls' step for controls
    inside included rooms/types"). A control the owner already excluded *and* that
    page one now excludes by room or type is still offered when its room and type
    are included again — its stored uuid simply stays ticked.
    """
    rooms = frozenset(pending.get("rooms", ()))
    types = frozenset(pending.get("types", ()))
    return [
        {"value": row.key, "label": f"{row.label} — {row.entities} entities"}
        for row in rows
        if row.kind == "control" and row.room not in rooms and (row.control_type or "") not in types
    ]


def stored_parts(options: Mapping[str, object]) -> Mapping[str, list[str]]:
    """Return the stored exclusion as sorted lists — what the flow forms show as default."""
    return {part: sorted(values) for part, values in _parts(options).items()}


def planned_rows(structure: Structure, options: Mapping[str, object]) -> list[PlannedEntity]:
    """Return what the entry builds right now under its full options (preview's honest twin)."""
    from .platform_setup import plan_entities  # noqa: PLC0415 - as in preview()

    return plan_entities(structure, options=options)
