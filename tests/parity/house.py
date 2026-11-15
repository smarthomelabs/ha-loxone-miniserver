"""The parity house: the fixture house plus one control per frozen identity shape (WP-B.5).

``tests/snapshots/entity_names.json`` is generated from this house by
``scripts/gen_entity_names.py`` and ``tests/parity/test_parity.py`` sets the
integration up against the very same document, so the two can never drift.
Everything here is synthetic (``storage-layout.md`` §5: the ``00000000-``
uuid family, the fixture serial, made-up names).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Final

from custom_components.loxone_miniserver.const import CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS, CONF_GENERATE_SCENES

FIXTURES: Final = Path(__file__).resolve().parents[1] / "fixtures"

#: ``globalStates.notifications``: the legacy notifications sensor's id is this
#: state uuid (``storage-layout.md`` §3 note, ``sensor.md`` §8).
NOTIFICATIONS_UUID: Final = "00000000-0000-0000-0000000000000304"

#: The message centre (``sensor.md`` §7): one block, its ``changed`` counter.
MESSAGE_CENTER_UUID: Final = "00000000-0000-0000-000000000000bb01"
MESSAGE_CENTER_CHANGED_UUID: Final = "00000000-0000-0000-000000000000bb02"

#: The parity lighting controller and its mood list (``scene.md`` §1-§2): mood
#: ``0`` is a real scene with a frozen id, ``777`` the all-on mood.
CONTROLLER_UUID: Final = "00000000-0000-0000-000000000000ac01"
MOOD_LIST_UUID: Final = "00000000-0000-0000-000000000000ac03"
MOOD_LIST: Final = '[{"id":0,"name":"Off"},{"id":777,"name":"Bright"}]'

#: The scene-light's scene list: a select exists only for a non-empty list (``select.md`` §1).
SCENE_LIST_UUID: Final = "00000000-0000-0000-000000000000a203"
SCENE_LIST: Final = '["Evening","Party"]'

#: The parity entry's options: the takeover population that sees every frozen
#: shape - circuit lights on (an entry migrated from version 1) and scenes on
#: (``storage-layout.md`` §1 carried keys).
PARITY_OPTIONS: Final[dict[str, Any]] = {
    CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS: True,
    CONF_GENERATE_SCENES: True,
}

#: Text states the fake serves on the text table; every other state is a number.
_TEXT_STATES: Final = {MOOD_LIST_UUID: MOOD_LIST, SCENE_LIST_UUID: SCENE_LIST}
#: The contact bitmask a parity window monitor reports: bit 16, "unlocked" [D SF17 p. 142].
#: The lock binary sensor of a contact appears only once the contact has reported a
#: lock bit (`binary_sensor.md` §4), so the frozen `-lock` record needs one in the
#: house the fake serves (WP-B.13).
_LOCK_REPORT: Final = "16"


def parity_house() -> dict[str, Any]:
    """Return the parity house document: ``LoxAPP3.json`` plus ``controls/parity.json``."""
    document: dict[str, Any] = json.loads((FIXTURES / "LoxAPP3.json").read_text(encoding="utf-8"))
    overlay: dict[str, Any] = json.loads((FIXTURES / "controls" / "parity.json").read_text(encoding="utf-8"))
    document["controls"].update(copy.deepcopy(overlay))
    document["globalStates"]["notifications"] = NOTIFICATIONS_UUID
    document["messageCenter"] = {
        MESSAGE_CENTER_UUID: {
            "uuid": MESSAGE_CENTER_UUID,
            "name": "System Status",
            "uuidAction": MESSAGE_CENTER_UUID,
            "states": {"changed": MESSAGE_CENTER_CHANGED_UUID},
        }
    }
    return document


def parity_states(document: dict[str, Any]) -> dict[str, float | str]:
    """Return the fake's state store: a neutral value for every state, the mood and scene lists as text."""
    states: dict[str, float | str] = dict.fromkeys(document["globalStates"].values(), 0.0)
    for control in document["controls"].values():
        for nested in (control, *control.get("subControls", {}).values()):
            for name, uuid in nested.get("states", {}).items():
                states[uuid] = "" if name in {"textAndIcon", "text"} else 0.0
    states.update(_TEXT_STATES)
    for control in document["controls"].values():
        if control.get("type") == "WindowMonitor" and "windowStates" in control.get("states", {}):
            states[control["states"]["windowStates"]] = _LOCK_REPORT
    return states
