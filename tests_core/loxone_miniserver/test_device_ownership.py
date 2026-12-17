"""Test device ownership for controls that have a parent."""

import json

from aioloxone.structure import parse_structure
from aioloxone.testing import SWITCH_ACTION_UUID, default_structure
from homeassistant.components.loxone_miniserver.devices import device_control


def test_a_sub_control_uses_its_parent_device() -> None:
    """Resolve the device owner of a nested control."""
    document = json.loads(json.dumps(default_structure()))
    key = next(k for k, v in document["controls"].items() if v.get("uuidAction") == SWITCH_ACTION_UUID)
    document["controls"][f"{key}/0"] = {
        **document["controls"][key],
        "uuidAction": f"{SWITCH_ACTION_UUID}/0",
        "name": "Circuit 1",
    }
    structure = parse_structure(document)
    parent = next(c for c in structure.all_controls.values() if c.uuid_action == SWITCH_ACTION_UUID)
    child = next(c for c in structure.all_controls.values() if c.uuid_action == f"{SWITCH_ACTION_UUID}/0")

    assert child.parent == parent.uuid
    assert device_control(child, structure) is parent
    assert device_control(parent, structure) is parent
