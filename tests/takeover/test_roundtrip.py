"""What core re-saves must be what the fixtures gave it (WP-C.1, review 2).

A takeover compares registries before and after a move (R8 §6 test 6: "after
which the registries equal the fixture"), so the fixtures must be byte-exact
against what Home Assistant 2026.11 itself writes: each variant boots through
core (see ``conftest.boot``), core's own save payload -
``ConfigEntries._data_to_save``, ``EntityRegistry._data_to_save``,
``DeviceRegistry._data_to_save``, the exact dicts ``Store`` serialises - is
compared to the committed file. The only differences allowed are the ones a
migration is documented to make, and they are spelled out below against the
migration code that makes them, so a fixture that drifted from core's format
fails here instead of mid-takeover in C.3 or C.4.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import json as json_helper
from tests.takeover.conftest import VARIANTS

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: What core's config-entry migration 1.1 -> 1.5 adds to a record that predates
#: storage 1.2 (core:homeassistant/config_entries.py, _async_migrate_func):
#: unique_id/disabled_by/pref_* get setdefault-ed, 1.3 adds created_at and
#: modified_at as the epoch, 1.4 adds discovery_keys, 1.5 adds subentries.
#: The upshot for the one record stored at 1.1 (upstream_v4_oldwrite):
_EPOCH = "1970-01-01T00:00:00+00:00"
CONFIG_ENTRY_1_1_TO_1_5: dict[str, Any] = {
    "created_at": _EPOCH,
    "modified_at": _EPOCH,
    "discovery_keys": {},
    "subentries": [],
    "unique_id": None,
}


def _device_1_12_to_3_4(record: dict[str, Any]) -> dict[str, Any]:
    """What core's version-3 migration does to a single-entry device (review 2).

    core:homeassistant/helpers/device_registry.py, ``_async_migrate_func``: a
    device whose ``config_entries_subentries`` holds one (entry, subentry) pair
    gets ``config_entry_id``/``config_subentry_id`` plus the four composite
    fields, and ``config_entries``/``config_entries_subentries`` are popped
    ("v3 stores only the singular config_entry_id / config_subentry_id").
    """
    migrated = {key: value for key, value in record.items() if not key.startswith("config_entries")}
    migrated |= {
        "config_entry_id": record["config_entries"][0],
        "config_subentry_id": None,
        "composite_device_id": None,
        "composite_primary_config_entry": None,
        "split_at": None,
        "has_composite_identifiers": False,
    }
    return migrated


def _deleted_device_1_12_to_3_4(record: dict[str, Any]) -> dict[str, Any]:
    """What the same migration does to a deleted device: singular keys, domain None."""
    migrated = {key: value for key, value in record.items() if not key.startswith("config_entries")}
    migrated |= {
        "config_entry_id": record["config_entries"][0],
        "config_subentry_id": None,
        "domain": None,
    }
    return migrated


def _expected_device_data(storage: dict[str, Any]) -> dict[str, Any]:
    """The committed device document plus only what core's migration adds."""
    document: dict[str, Any] = storage["core.device_registry"]
    data: dict[str, Any] = document["data"]
    if document["version"] >= 3:
        return data
    return {
        "devices": [_device_1_12_to_3_4(device) for device in data["devices"]],
        "deleted_devices": [_deleted_device_1_12_to_3_4(device) for device in data["deleted_devices"]],
        # version 3.4 adds child devices, introduced in 2026.9 (same migration)
        "child_devices": [],
    }


def _expected_config_entry_data(storage: dict[str, Any]) -> dict[str, Any]:
    """The committed entries document plus only what core's migration adds."""
    document: dict[str, Any] = storage["core.config_entries"]
    entries: list[dict[str, Any]] = document["data"]["entries"]
    if document["minor_version"] >= 5:
        return {"entries": entries}
    return {"entries": [{**entry, **CONFIG_ENTRY_1_1_TO_1_5} for entry in entries]}


def _record_order(record: dict[str, Any]) -> str:
    """Stable record order: registries may iterate differently than the file lists them."""
    return str(record.get("entity_id") or record.get("id") or record.get("entry_id") or "")


def _normalised(data: dict[str, Any]) -> str:
    """The save payload as stable JSON with the records ordered.

    ``json_bytes`` is what ``Store`` hands the file - it embeds the storage
    fragments, sets, enums and datetimes the way a real save does - so parsing
    it back compares exactly the bytes a save would write against the parsed
    dicts of the committed file.
    """
    parsed = json.loads(json_helper.json_bytes(data))
    ordered = {
        key: sorted(
            value, key=lambda record: record.get("entity_id") or record.get("id") or record.get("entry_id") or ""
        )
        if isinstance(value, list) and all(isinstance(record, dict) for record in value)
        else value
        for key, value in parsed.items()
    }
    return json.dumps(ordered, sort_keys=True)


@pytest.mark.parametrize("variant_case", VARIANTS, indirect=True)
async def test_core_saves_back_what_it_loaded(
    boot: Callable[[dict[str, Any]], Any],
    hass: HomeAssistant,
    variant_case: tuple[str, dict[str, Any], dict[str, Any]],
) -> None:
    """Boot, let core save, and compare all three stores with the committed files."""
    _variant, storage, _ = variant_case
    await boot(storage)
    cases = [
        ("core.config_entries", hass.config_entries._data_to_save(), _expected_config_entry_data(storage)),  # noqa: SLF001 - the exact payload Store writes
        ("core.entity_registry", er.async_get(hass)._data_to_save(), storage["core.entity_registry"]["data"]),  # noqa: SLF001
        ("core.device_registry", dr.async_get(hass)._data_to_save(), _expected_device_data(storage)),  # noqa: SLF001
    ]
    for key, saved, expected in cases:
        assert _normalised(saved) == _normalised(expected), key
