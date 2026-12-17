"""The preview's degenerate rows: no room, no room name, an unsupported type (WP-B.30).

``test_selective.py`` counts a whole house; the branches here are the
in-between states of the import page: a control that stands in no room at all
(a global helper — no room row may appear for it), a control whose room
carries no name (the uuid is the label), and the always-built sensor of a
type-unsupported control. Hand-built documents, the real parser, the real
preview — no Miniserver is contacted.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.structure import parse_structure
from custom_components.loxone_miniserver.selective import PreviewRow, preview

if TYPE_CHECKING:
    from tests.conftest import Loxapp3With

pytestmark = pytest.mark.usefixtures("loaded_platform_schemas")

ROOMLESS_UID = "00000000-0000-0000-000000000000d901"
HALL_LIGHT = "00000000-0000-0000-0000000000001001"
UNNAMED_ROOM = "00000000-0000-0000-0000000000000103"


def _rows(document: dict[str, Any]) -> dict[tuple[str, str], PreviewRow]:
    return {(row.kind, row.key): row for row in preview(parse_structure(json.dumps(document).encode()))}


def test_a_roomless_control_counts_in_the_type_and_control_rows_only(loxapp3_with: Loxapp3With) -> None:
    """A global helper builds its unsupported sensor, listed by type and control, never by room."""
    before = _rows(loxapp3_with())
    after = _rows(loxapp3_with("B.30"))

    assert ("type", "StatusOnly") not in before  # the frozen house holds no type-unsupported control
    assert after[("type", "StatusOnly")].entities == 1
    assert after[("control", ROOMLESS_UID)].label == "Roomless Helper"  # no room suffix to add
    assert {k for k in after if k not in before} == {("control", ROOMLESS_UID), ("type", "StatusOnly")}


def test_a_control_in_an_unnamed_room_gets_the_uuid_as_its_room_label(loxapp3_source: dict[str, Any]) -> None:
    """The room row falls back to the uuid when the room has no name; the label gets no suffix."""
    document: dict[str, Any] = json.loads(json.dumps(loxapp3_source))
    document["rooms"][UNNAMED_ROOM] = {"uuid": UNNAMED_ROOM, "name": "", "defaultRating": 0}
    document["controls"][HALL_LIGHT]["room"] = UNNAMED_ROOM

    rows = _rows(document)
    assert rows[("room", UNNAMED_ROOM)].label == UNNAMED_ROOM
    assert rows[("control", HALL_LIGHT)].label == "Hall Light"


def test_the_unsupported_sensor_is_counted_where_its_control_stands(loxapp3_with: Loxapp3With) -> None:
    """The type-unsupported pass counts rooms, types and controls from the same control."""
    rows = _rows(loxapp3_with("B.30"))

    assert rows[("control", ROOMLESS_UID)].entities == 1
    assert rows[("control", ROOMLESS_UID)].control_type == "StatusOnly"
    assert rows[("type", "StatusOnly")].controls == 1
