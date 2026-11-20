"""The takeover snapshot: the pre-takeover registry state, written once (WP-C.3).

R8 §2.3 step 2 and ``storage-layout.md`` §4: before a single registry record is
rewritten, the whole state the legacy entry owns is stored under
``loxone_miniserver.takeover.<legacy entry id>`` — and **never overwritten**.
A re-run after a partial adoption must still find the *original* pre-takeover
records, or a rollback (WP-C.4) would restore the state of the half-finished
run instead of the state the owner had.

The records are the registries' own ``as_storage_fragment`` dicts — exactly
the fields Home Assistant writes to ``.storage``, so a rollback restores the
shape verbatim. For each device that is the **full identifier set** (every
domain on the device, not just the legacy one), plus the area, ``name_by_user``
and labels. Two things are deliberately absent (``storage-layout.md`` §4, §5):
no config-entry ``data`` (the stored password and the legacy token live there,
and a snapshot holds no secrets), and no legacy repair-issue ids (R8 §2.3 step
2 still lists them; the card retired them, and an issue id of another
integration has nothing to restore).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Final, cast

from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.json import json_bytes
from homeassistant.helpers.storage import Store
from homeassistant.util.json import json_loads_object

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

#: The snapshot document's storage version (``storage-layout.md`` §4: version 1).
SNAPSHOT_VERSION: Final = 1

#: The snapshot document's keys; the record lists are the registries' storage
#: fragments. WP-C.4's rollback reads these names.
SNAPSHOT_KEY_ENTITIES: Final = "entities"
SNAPSHOT_KEY_DEVICES: Final = "devices"

#: The snapshot document: the registries' storage fragments (``Mapping`` reads
#: what a loaded JSON document and a live ``as_storage_fragment`` both give).
Snapshot = dict[str, list[Mapping[str, object]]]


def snapshot_key(legacy_entry_id: str) -> str:
    """Return the storage key of one legacy entry's snapshot (``storage-layout.md`` §4)."""
    return f"{DOMAIN}.takeover.{legacy_entry_id}"


def collect_records(ent_reg: er.EntityRegistry, dev_reg: dr.DeviceRegistry, legacy_entry_id: str) -> Snapshot:
    """Return the pre-takeover snapshot records of every entity and device of *legacy_entry_id*.

    A registry record is included when its own ``config_entry_id`` is the legacy
    entry's — which excludes the YAML ``platform: loxone`` sensors (no config
    entry, R8 §2.4) and includes every device identifier of the device, foreign
    ones verbatim (``storage-layout.md`` §2). Disabled entities are in the
    result (``async_entries_for_config_entry`` filters nothing): the owner
    disabled them, and the snapshot holds their record for a rollback like any
    other - the adoption moves them likewise.
    """
    return {
        SNAPSHOT_KEY_ENTITIES: [
            _registry_fragment(entity, er.RegistryEntryDisabler.CONFIG_ENTRY)
            for entity in er.async_entries_for_config_entry(ent_reg, legacy_entry_id)
        ],
        SNAPSHOT_KEY_DEVICES: [
            _registry_fragment(device, dr.DeviceEntryDisabler.CONFIG_ENTRY)
            for device in dr.async_entries_for_config_entry(dev_reg, legacy_entry_id)
        ],
    }


def _registry_fragment(record: er.RegistryEntry | dr.DeviceEntry, derived: object) -> Mapping[str, object]:
    """One registry record, with the entry-derived disability undone again.

    ``as_storage_fragment`` materialises the **derived** value: the flow has
    just disabled the legacy entry, so every not-explicitly-disabled record
    under it now reads ``disabled_by="config_entry"`` [D core,
    ``entity_registry._derived_disabled_by`` and ``device_registry`` ]. That is
    a property of the live entry, not of the record - a rollback that replayed
    it would disable records the owner never disabled - so the snapshot stores
    ``None`` where the value came from the entry, and the owner's own
    ``user``/``integration``/``device`` disables verbatim.
    """
    fragment = dict(_fragment(record))
    if record.disabled_by is derived:
        fragment["disabled_by"] = None
    return fragment


def _fragment(record: er.RegistryEntry | dr.DeviceEntry) -> Mapping[str, object]:
    """Return one registry record as the plain dict Home Assistant writes to ``.storage``.

    ``as_storage_fragment`` is the registries' own serialiser (its output *is*
    the stored shape, so a rollback restores it verbatim); it is an
    ``orjson.Fragment``, not parseable on its own, so it goes through
    ``json_bytes`` nested one level - the same embedding the registry's own
    save uses (``entity_registry.py:2650``) - and the record comes back out.
    """
    fragment = json_loads_object(json_bytes({"record": record.as_storage_fragment}))
    return cast("Mapping[str, object]", fragment["record"])  # the envelope is ours: the record is a mapping


async def async_write_snapshot_once(hass: HomeAssistant, legacy_entry_id: str, records: Snapshot) -> bool:
    """Store *records* for *legacy_entry_id*; return whether this run wrote them.

    Never overwrites an existing snapshot (R8 §2.3 step 2): the first run's
    pre-takeover state is the one a rollback restores.
    """
    store: Store[Snapshot] = Store(hass, SNAPSHOT_VERSION, snapshot_key(legacy_entry_id))
    if await store.async_load() is not None:
        return False
    await store.async_save(records)
    return True


async def async_load_snapshot(hass: HomeAssistant, legacy_entry_id: str) -> Snapshot | None:
    """Return the stored snapshot of *legacy_entry_id*, or ``None`` when none was ever written."""
    store: Store[Snapshot] = Store(hass, SNAPSHOT_VERSION, snapshot_key(legacy_entry_id))
    return await store.async_load()
