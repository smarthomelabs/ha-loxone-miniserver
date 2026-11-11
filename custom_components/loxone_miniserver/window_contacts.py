"""Window-monitor contacts: which monitor reports which contact, and the contact devices (WP-B.11).

``binary_sensor.md`` §4: a ``WindowMonitor`` reports all its contacts in one
``windowStates`` text, position by position against ``details.windows``, and
every contact entity is keyed on the **contact's** uuid — several monitors (a
central monitor beside the room monitors) re-report the same contact, so the
first monitor in structure order that lists a contact reports it and the others
are skipped. A contact whose uuid belongs to a motorised ``Jalousie``, ``Gate``
or ``Window`` control is skipped too: that control is already a cover.

Both the position sensor here (``sensor.md`` §4) and B.13's contact and lock
binary sensors use :func:`monitored_contacts` and
:func:`async_create_contact_devices`, so the two platforms agree on the same
contact set and the same one-device-per-contact model (``foundation.md`` §1.2).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from aioloxone.controls.shading import WindowContact, WindowMonitor
from homeassistant.helpers import device_registry as dr

from .devices import contact_device_info

if TYPE_CHECKING:
    from aioloxone.structure import Structure
    from homeassistant.core import HomeAssistant

    from .runtime import LoxoneConfigEntry

#: Control types that are covers of their own (``binary_sensor.md`` §4, ``cover.md``).
MOTORISED: Final = frozenset({"Jalousie", "Gate", "Window"})


@dataclass(frozen=True, slots=True)
class MonitoredContact:
    """One contact and the monitor that reports it (its ``index`` into ``windowStates``)."""

    monitor: WindowMonitor
    contact: WindowContact


def monitored_contacts(structure: Structure) -> list[MonitoredContact]:
    """Every contact of every window monitor, each once, in structure order (``binary_sensor.md`` §4)."""
    motorised = {
        uuid
        for control in structure.all_controls.values()
        if control.type in MOTORISED
        for uuid in (control.uuid, control.uuid_action)
    }
    seen: set[str] = set()
    found: list[MonitoredContact] = []
    for control in structure.all_controls.values():
        if not isinstance(control, WindowMonitor):
            continue
        for contact in control.contacts:
            if contact.uuid in seen or contact.uuid in motorised:
                continue
            seen.add(contact.uuid)
            found.append(MonitoredContact(control, contact))
    return found


def async_create_contact_devices(
    hass: HomeAssistant, entry: LoxoneConfigEntry, contacts: list[MonitoredContact]
) -> None:
    """Create one device per contact before its entities are added (``devices.contact_device_info``).

    A contact device gets no area: the contact's ``room`` is a uuid in the
    monitor's details, not a placed control (``foundation.md`` §1.4 runs over
    controls). Idempotent, so the binary-sensor platform may call it for the
    same contacts.
    """
    registry = dr.async_get(hass)
    runtime = entry.runtime_data
    for item in contacts:
        registry.async_get_or_create_from_info(
            config_entry_id=entry.entry_id,
            device_info=contact_device_info(item.contact, runtime, monitor=item.monitor),
        )
