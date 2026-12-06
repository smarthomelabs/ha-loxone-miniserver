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

**Takeover skip (K-17):** while the entry carries an unresolved
``takeover_review`` issue, the sweep skips the entry entirely — the order is
adopt → review → cleanup (``foundation.md`` §1.3, ``storage-layout.md`` §4),
because the first setup after an adoption must not delete the entities of
controls the owner had already removed in Loxone Config before deciding what
to keep. Entities this setup built from the current structure can never be
judged stale by this sweep, so skipping the whole entry while its review is
open cannot delay any genuine cleanup.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .compat.takeover import GATE_CLOSED_PHASES, TAKEOVER_DATA_KEY, TAKEOVER_KEY_PHASE
from .const import DOMAIN

if TYPE_CHECKING:
    from aioloxone.structure import Structure
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import AnyDeviceEntry

    from .runtime import LoxoneConfigEntry

_LOGGER = logging.getLogger(__name__)

#: Over this share of judged entries the sweep removes nothing and logs instead
#: (``foundation.md`` §1.3). [I] judgement call; ``LC-R.5a-11`` covers a rebuilt house.
STALE_REMOVAL_MAX_SHARE: Final = 0.5

#: The takeover review issue this sweep waits for (``foundation.md`` §1.3).
#: C.3 raises it and C.5 fills and resolves it as ``takeover_review_<entry id>``
#: with ``config_entry_id=`` (``services-and-events.md`` §4: the entry id keeps
#: the id unique when several Miniservers are taken over).
TAKEOVER_REVIEW_ISSUE: Final = "takeover_review"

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


def takeover_review_open(hass: HomeAssistant, entry: LoxoneConfigEntry) -> bool:
    """Whether the entry's takeover review is unresolved (the K-17 gate).

    Unresolved has two shapes, and both must hold the gate because the review
    **issue** exists from the end of :func:`.adopt.async_adopt_if_needed` on
    (the adoption writes it together with the ``adopted`` phase; the finish
    pass and C.5 only fill it in):

    * the takeover has not reached a report-closing phase - after the confirm
      step the record's phase is ``pending``, after the move it is
      ``adopted``, and the finish pass of a takeover whose legacy entry was
      removed by hand reports at that point too (WP-C.3 review r2 finding 2).
      A record in ``pending`` or ``adopted`` has not been reported at all, so
      the sweep must treat adoption as an open review even before the issue
      exists (review 1: the option sweep of ``platform_setup`` runs exactly
      there, between the adoption and the forward);
    * the ``takeover_review`` issue itself is still there. "Resolved" is its
      absence: C.5 removes it when the review list is empty, and Home
      Assistant removes entry-scoped issues with the entry
      (``services-and-events.md`` §4).

    ``finished`` (WP-C.4's finish flow) closes the phase arm like ``done``:
    the takeover ran, its report exists, and the owner removed the legacy
    entry; the issue arm still applies to it. A fresh (never taken-over)
    entry carries no takeover record and is never gated.
    """
    record = entry.data.get(TAKEOVER_DATA_KEY)
    if isinstance(record, dict) and record.get(TAKEOVER_KEY_PHASE) not in GATE_CLOSED_PHASES:
        return True
    return ir.async_get(hass).async_get_issue(DOMAIN, f"{TAKEOVER_REVIEW_ISSUE}_{entry.entry_id}") is not None


def async_remove_stale(hass: HomeAssistant, entry: LoxoneConfigEntry, structure: Structure) -> None:
    """Remove this entry's registry objects whose leading Loxone uuid is nowhere in ``structure``.

    Run at setup (from :func:`.dynamic.async_watch_structure`) and after a
    structure diff. An entity is judged when its unique id begins with a uuid
    token; a device when one of its ``loxone_miniserver`` identifier values
    does. Case is ignored and a token found anywhere in the file counts as
    present (``foundation.md`` §1.3). A device with only foreign identifiers
    and ids without a uuid prefix are not judged and never touched; a child
    device (none exists today, owner decision I-D1) goes with its parent
    through Home Assistant, never as an independently judged object.
    """
    if takeover_review_open(hass, entry):
        return
    present = structure_uuids(structure)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    judged_entities = _judged_entities(entities, entry.entry_id)
    judged_devices = _judged_devices(devices, entry.entry_id)
    stale_entities = [registered for registered in judged_entities if leading_uuid(registered.unique_id) not in present]
    stale_devices = [device for device, keys in judged_devices if all(key not in present for key in keys)]
    judged = len(judged_entities) + len(judged_devices)
    if judged == 0:
        return
    if (len(stale_entities) + len(stale_devices)) / judged > STALE_REMOVAL_MAX_SHARE:
        _LOGGER.warning(
            "The structure answers no uuid for %d of %d registry objects of entry %s;"
            " nothing was removed — the Miniserver may be serving a structure captured mid-upload",
            len(stale_entities) + len(stale_devices),
            judged,
            entry.entry_id,
        )
        return
    for registered in stale_entities:
        entities.async_remove(registered.entity_id)
    for device in stale_devices:
        # Every judged device was listed through this entry, and on 2026.11 a
        # device belongs to exactly one config entry (review 7): no second
        # "other entry" check is possible or needed here.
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


def async_remove_config_entry_device(_hass: HomeAssistant, entry: LoxoneConfigEntry, device: AnyDeviceEntry) -> bool:
    """Answer Home Assistant's manual device removal (``foundation.md`` §1.3).

    True only when no ``loxone_miniserver`` identifier of the device names
    something in the current structure — a control that is still there is not
    the user's to delete while the Miniserver still reports it. The hub device
    is always refused: it is the integration's identity, not a control. While
    the entry is not loaded there is no structure to judge against and no
    runtime to ask for the hub, so the answer is refusal, not an exception
    (review 5: the config flow calls this without checking the entry state).
    """
    if entry.state is not ConfigEntryState.LOADED:
        return False
    runtime = entry.runtime_data
    if device.id == runtime.hub_device_id:
        return False
    present = structure_uuids(runtime.structure)
    return not any((key := leading_uuid(value)) is not None and key in present for value in _loxone_values(device))


def _loxone_values(device: AnyDeviceEntry) -> list[str]:
    """Return the values of this integration's identifiers on one device (foreign domains are not ours)."""
    return [value for domain, value in device.identifiers if domain == DOMAIN]
