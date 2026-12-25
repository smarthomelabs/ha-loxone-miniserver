"""Stale-object cleanup and the manual device-removal gate (WP-B.25, ``foundation.md`` §1.3).

On setup and after a structure change, entities and devices whose unique id /
device identifier begins with a Loxone uuid that appears **nowhere** in the
current structure file are removed (``foundation.md`` §1.3). The structure
file is the complete list of the project's controls [D — structure-file
interface], so an object keyed on a uuid the whole file does not mention
cannot come back: automatic removal is safe.

Two safeguards wrap the sweep:

* ids are compared **case-insensitively**, and a uuid counts as present when
  it appears *anywhere* in the file — including as data, such as the contacts
  of a window monitor (``foundation.md`` §1.3);
* when **more than half** of the judged entries would go, nothing is removed
  and the suspicion is logged: a structure captured mid-upload lists almost
  nothing, and deleting half the house on that reading is worse than leaving
  stale rows for one more boot. The owner cannot fix a mid-upload structure
  from the Issues page, so this is a log line, not a repair issue
  (``services-and-events.md`` §4 lists it among the non-repairs).
  [I] the half threshold is a judgement call, not a Loxone fact —
  ``LC-R.5a-11`` covers confirming it does not fire on a rebuilt house.

**Held cleanup:** a build that wraps this integration can hold the sweep
back for an entry (:func:`cleanup_held`, :mod:`.extension`): the custom
distribution does so while a takeover review is open, so its adopted records
wait for the owner's review before anything is judged stale. Entities this
setup built from the current structure can never be judged stale by this
sweep, so skipping a held entry cannot delay any genuine cleanup. Core holds
nothing.
"""

import logging
import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from . import extension
from .const import DOMAIN
from .features import Feature

if TYPE_CHECKING:
    from aioloxone import Structure
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry

    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: Over this share of judged entries the sweep removes nothing and logs instead
#: (``foundation.md`` §1.3). [I] judgement call; ``LC-R.5a-11`` covers a rebuilt house.
STALE_REMOVAL_MAX_SHARE: Final = 0.5

#: A Loxone uuid as it appears in the structure file — Loxone's printable
#: 8-4-4-16 shape, the standard 8-4-4-4-12 accepted too (library ``structure.md``
#: prints both) — plus the sub-control spelling Loxone uses for file keys
#: (``<controller uuid>/AI<n>``), which a circuit's unique id and command
#: address carry verbatim (``foundation.md`` §1.1, ``storage-layout.md`` §3).
_UUID_TOKEN = re.compile(
    r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){2}(?:[0-9a-fA-F]{16}|[0-9a-fA-F]{4}-[0-9a-fA-F]{12})(?:/AI\d+)?"
)


def _collect_tokens(node: object, into: set[str]) -> None:
    """Add every uuid token in one structure value (keys included) to *into*, lower-cased."""
    if isinstance(node, Mapping):
        for key, value in node.items():
            if isinstance(key, str):
                into.update(match.group(0).lower() for match in _UUID_TOKEN.finditer(key))
            _collect_tokens(value, into)
    elif isinstance(node, (list, tuple)):
        for item in node:
            _collect_tokens(item, into)
    elif isinstance(node, str):
        into.update(match.group(0).lower() for match in _UUID_TOKEN.finditer(node))


def structure_uuids(structure: Structure) -> frozenset[str]:
    """Every Loxone uuid token anywhere in the structure file, lower-cased (``foundation.md`` §1.3).

    The scan runs over the whole document as delivered, not over the typed
    controls only: a uuid that appears *only* as data — a window monitor's
    contact list, a global state — counts as present, which is what keeps
    contact devices of a live monitor out of the sweep.
    """
    found: set[str] = set()
    _collect_tokens(structure.raw, found)
    return frozenset(found)


def leading_uuid(text: str) -> str | None:
    """Return the lower-cased uuid token *text* begins with, or ``None`` when it does not begin with one.

    Serial-bearing ids (``<serial>-loxone_traffic_inbound``, the hub device)
    begin with a serial, not a uuid, and are therefore never judged by the
    sweep (``storage-layout.md`` §3: those ids are hub diagnostics, removed
    with the hub device).
    """
    match = _UUID_TOKEN.match(text)
    return None if match is None else match.group(0).lower()


def cleanup_held(hass: HomeAssistant, entry: LoxoneConfigEntry) -> bool:
    """Whether every registry cleanup of *entry* waits: the stale, option and mood-scene sweeps.

    The answer comes from :mod:`.extension`: core never holds, a wrapping
    build may (the custom distribution while a takeover review is open).
    """
    return extension.current().cleanup_held(hass, entry)


def async_remove_stale(hass: HomeAssistant, entry: LoxoneConfigEntry, structure: Structure) -> bool:
    """Remove this entry's registry objects whose leading Loxone uuid is nowhere in ``structure``.

    Run at setup (from :func:`.dynamic.async_watch_structure`) and after a
    structure diff. An entity is judged when its unique id begins with a uuid
    token; a device when one of its ``loxone_miniserver`` identifier values
    does. Case is ignored and a token found anywhere in the file counts as
    present (``foundation.md`` §1.3). A device with only foreign identifiers
    and ids without a uuid prefix are not judged and never touched. A stale
    device goes only once it is bare after the stale entities went
    (:func:`_bare`): removing a device clears every child's link and deletes
    every registry entry on it, so a surviving child or a kept entry keeps it
    (review P.25 recheck major). A device the sweep can never remove — this
    entry's split of a shared device, a parent of another entry's device — is
    no candidate and does not count toward the share guard (:func:`_pinned`).

    Returns whether the structure was trusted: ``False`` while the cleanup is
    held or when the share guard refused it, so a later sweep at the same setup
    (:func:`async_remove_empty_devices`) removes nothing either.
    """
    if cleanup_held(hass, entry):
        return False
    present = structure_uuids(structure)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    judged_entities = _judged_entities(entities, entry.entry_id)
    judged_devices = _judged_devices(devices, entry.entry_id)
    stale_entities = [registered for registered in judged_entities if leading_uuid(registered.unique_id) not in present]
    stale_devices = [
        device
        for device, keys in judged_devices
        if all(key not in present for key in keys) and not _pinned(devices, device, entry.entry_id)
    ]
    judged = len(judged_entities) + len(judged_devices)
    if judged == 0:
        return True
    if (len(stale_entities) + len(stale_devices)) / judged > STALE_REMOVAL_MAX_SHARE:
        _LOGGER.warning(
            "The structure answers no uuid for %d of %d registry objects of entry %s;"
            " nothing was removed — the Miniserver may be serving a structure captured mid-upload",
            len(stale_entities) + len(stale_devices),
            judged,
            entry.entry_id,
        )
        return False
    for registered in stale_entities:
        entities.async_remove(registered.entity_id)
    remaining = stale_devices
    while removable := [device for device in remaining if _bare(hass, device.id)]:
        for device in removable:  # a stale child goes first, then its stale parent is bare
            devices.async_remove_device(device.id)
        remaining = [device for device in remaining if device not in removable]
    return True


def async_remove_empty_devices(hass: HomeAssistant, entry: LoxoneConfigEntry, planned: frozenset[str]) -> None:
    """Remove this entry's devices that carry nothing: no entity of any integration, no child device, no planned row.

    Run once at setup, after the platforms have added their entities (from
    :func:`.dynamic.async_watch_structure`). An earlier build could leave a device
    whose entities now ride another device — the owner's message-centre and
    tracker devices of 2026-12-25 (WP-P.25) — and the uuid sweep above keeps it
    because its control is still in the structure. ``planned`` holds the device
    identifiers of this setup's plan: such a device stays even while its only
    entity waits for a first value (a ventilation's indoor temperature, the weather
    entity on the hub). The hub is never judged, and neither is a device another
    device names as its parent, of any config entry, or this entry's split of a
    device other config entries share (review P.25 major 4). The caller runs it only when
    :func:`async_remove_stale` trusted the structure: a held cleanup or a tripped
    share guard means nothing at all goes at this setup.
    """
    devices = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(devices, entry.entry_id):
        if not any(value in planned for value in _loxone_values(device)) and _is_empty(hass, entry, device):
            devices.async_remove_device(device.id)


def _judged_entities(entities: er.EntityRegistry, entry_id: str) -> list[er.RegistryEntry]:
    """Return this entry's entities the sweep judges: ours, with a uuid token leading the unique id."""
    return [
        registered
        for registered in er.async_entries_for_config_entry(entities, entry_id)
        if registered.platform == DOMAIN and leading_uuid(registered.unique_id) is not None
    ]


def _judged_devices(devices: dr.DeviceRegistry, entry_id: str) -> list[tuple[dr.DeviceEntry, list[str]]]:
    """Return this entry's devices the sweep judges, each with its lower-cased leading uuid tokens."""
    judged = []
    for device in dr.async_entries_for_config_entry(devices, entry_id):
        keys = [key for value in _loxone_values(device) if (key := leading_uuid(value)) is not None]
        if keys:
            judged.append((device, keys))
    return judged


def async_remove_config_entry_device(hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry) -> bool:
    """Answer Home Assistant's manual device removal (``foundation.md`` §1.3).

    The checks run in this order, and the first that answers decides (review P.25 major 5):

    * refused while the entry is not loaded: there is no structure to judge against and no
      runtime to ask for the hub, so the answer is refusal, not an exception (review 5: the
      config flow calls this without checking the entry state);
    * refused while the entry's cleanup is held (:func:`cleanup_held`): a takeover review
      keeps every record until the owner has looked;
    * refused for the hub, for a device that carries any entity (a disabled one or another
      integration's included: removing a device takes them along, review R1) and for a device
      another device names as its parent, of any config entry;
    * refused for this entry's split of a device other config entries share, whether or not
      its uuid is still in the structure (review P.25 recheck major);
    * otherwise allowed. Whether the structure still names the device does not matter: an
      earlier build may have left a device for a control whose entities now ride another
      device (WP-P.25), and such a device is not the integration's to keep.
    """
    if entry.state is not ConfigEntryState.LOADED or cleanup_held(hass, entry):
        return False
    return _is_empty(hass, entry, device)


def _is_empty(hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry) -> bool:
    """Whether the empty-device sweep may remove ``device``: it carries nothing and is ours alone."""
    return _carries_nothing(hass, entry, device) and not _shared(dr.async_get(hass), device)


def _carries_nothing(hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry) -> bool:
    """Whether ``device`` is not ``entry``'s hub, carries no entity at all and is no device's parent.

    Any entity counts, disabled ones and another integration's included: removing a device
    takes every entity on it along (review R1). Any child counts too, of every config entry:
    removing a parent clears the ``via_device_id`` of every device that names it (review P.25
    major 4) and removes its child devices (review P.25c recheck blocker).
    """
    return device.id != entry.runtime_data.hub_device_id and _bare(hass, device.id)


def _bare(hass: HomeAssistant, device_id: str) -> bool:
    """Whether no registry entry rides the device (disabled and foreign ones count) and no device hangs off it.

    A device hangs off another in two ways: ``via_device_id`` (any config entry) and a child
    device's ``parent_device_id``. Removing the parent clears the first and removes the child,
    with every registry entry on it, along with the second (review P.25c recheck blocker).
    """
    if er.async_entries_for_device(er.async_get(hass), device_id, include_disabled_entities=True):
        return False
    devices = dr.async_get(hass)
    if dr.async_entries_for_parent_device(devices, device_id):
        return False
    return not any(other.via_device_id == device_id for other in devices.devices)


def _shared(devices: dr.DeviceRegistry, device: AnyDeviceEntry) -> bool:
    """Whether ``device`` is this entry's split of a device that other config entries share.

    Home Assistant 2026.11 split every device that belonged to several config entries into one
    device per entry, each keeping the shared device's id as ``composite_device_id``. That id
    still resolves to all the splits, so this entry's split is part of a device the user sees
    as one; the cleanup never deletes it (review P.25 major 4).
    """
    composite = getattr(device, "composite_device_id", None)
    if composite is None:
        return False
    return any(split.id != device.id for split in devices.async_get_devices_for_composite_device_id(composite))


def _pinned(devices: dr.DeviceRegistry, device: dr.DeviceEntry, entry_id: str) -> bool:
    """Whether the uuid sweep can never remove ``device``, so it is no removal candidate at all.

    That is this entry's split of a shared device, and a parent of another entry's device: the
    sweep removes nothing of another entry, so the link keeps the parent for good. Counted as
    a candidate it would only push unrelated leftovers past the share guard (review P.25c
    recheck major).
    """
    if _shared(devices, device):
        return True
    return any(other.via_device_id == device.id and other.config_entry_id != entry_id for other in devices.devices)


def _loxone_values(device: AnyDeviceEntry) -> list[str]:
    """Return the values of this integration's identifiers on one device (foreign domains are not ours)."""
    return [value for domain, value in device.identifiers if domain == DOMAIN]


#: Stale devices decide which device the user may delete (``features.py``).
FEATURE: Final = Feature(remove_device=async_remove_config_entry_device)
