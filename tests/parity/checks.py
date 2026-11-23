"""The parity scaffold's checks: the frozen identity list against a running entry (WP-B.5, WP-B.30).

``tests/snapshots/entity_names.json`` lists every record a takeover must
reproduce (``storage-layout.md`` §3/§4). Each record is in exactly one state:

* **declared exception** - its unique id is a key of
  ``tests/parity/declared_exceptions/<file>.yaml``; the entity must not exist;
* **delivered** - otherwise: the entity must exist with the record's domain,
  entity id, ``has_entity_name``, original name and disabled-by-default state.

The third state the scaffold shipped during the build - **pending**, listed per
platform in ``tests/parity/pending/`` - was retired at the release gate
(WP-B.30): every platform has delivered or declared its records, so a pending
list that appears again is a problem, not a phase.

A declared-exception file may also carry **named exceptions**, dot-styled keys
naming their own file's domain (``sensor.storage_level_model``): those excuse
an attribute claim of ``entity_contract.json`` (``tests/test_entity_contract.py``)
rather than an identity record, and are checked for shape here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import yaml
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.helpers import entity_registry as er

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

ROOT: Final = Path(__file__).resolve().parent
SNAPSHOT: Final = ROOT.parent / "snapshots" / "entity_names.json"
PENDING: Final = ROOT / "pending"
DECLARED: Final = ROOT / "declared_exceptions"

#: The energy blocks whose records use the ``sensor_energy`` stem (``sensor.md`` §2, README §2, WP-B.12).
ENERGY_MODELS: Final = frozenset({"Meter", "EnergyManager", "EnergyManager2", "PowerUnit", "Wallbox", "Wallbox2"})
#: What every declared exception must state (WP-B.5 prompt).
DECLARED_FIELDS: Final = frozenset({"reason", "evidence", "owner", "decision"})
#: A named exception excuses an attribute claim, not a record: ``<domain>.<name>``.
NAMED_EXCEPTION: Final = re.compile(r"^[a-z][a-z0-9_]*\.[a-z0-9_]+$")


def records() -> list[dict[str, Any]]:
    """The frozen identity list."""
    loaded: list[dict[str, Any]] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["records"]
    return loaded


def list_file(record: dict[str, Any]) -> str:
    """The exception file stem a record belongs to (``sensor`` split into ``energy``)."""
    if record["domain"] == "sensor" and record["device_model"] in ENERGY_MODELS:
        return "sensor_energy"  # the name `sensor.md` §2.6 gives this list
    return str(record["domain"])


def declared() -> dict[str, dict[str, dict[str, Any]]]:
    """Declared exceptions per file stem: unique id or named exception -> its entry."""
    loaded: dict[str, dict[str, dict[str, Any]]] = {}
    for path in sorted(DECLARED.glob("*.yaml")):
        content = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        loaded[path.stem] = content
    return loaded


def file_problems() -> list[str]:
    """Problems of the lists themselves: unknown ids, incomplete entries, a revived pending phase."""
    problems: list[str] = []
    if PENDING.is_dir():
        problems += [
            f"pending/{path.name} exists: the pending phase was retired at the release gate, delete it"
            for path in sorted(PENDING.glob("*.txt"))
        ] or [f"{PENDING} exists: the pending phase was retired at the release gate, delete it"]
    by_file: dict[str, set[str]] = {}
    for record in records():
        by_file.setdefault(list_file(record), set()).add(record["unique_id"])
    for stem, entries in declared().items():
        for uid, entry in entries.items():
            if NAMED_EXCEPTION.fullmatch(uid):
                if uid.partition(".")[0] != stem:
                    problems.append(f"declared_exceptions/{stem}.yaml {uid} names another domain")
            elif uid not in by_file.get(stem, set()):
                problems.append(f"declared_exceptions/{stem}.yaml names {uid}, which is not a {stem} record")
            if missing := DECLARED_FIELDS - set(entry or {}):
                problems.append(f"declared_exceptions/{stem}.yaml {uid} lacks {sorted(missing)}")
    return problems


def entity_problems(hass: HomeAssistant) -> list[str]:
    """Problems of a set-up entry against the list (see the module docstring)."""
    registry = er.async_get(hass)
    excused = declared()
    problems: list[str] = []
    for record in records():
        stem, uid, domain = list_file(record), record["unique_id"], record["domain"]
        entity_id = registry.async_get_entity_id(domain, DOMAIN, uid)
        if uid in excused.get(stem, {}):
            if entity_id is not None:
                problems.append(f"{domain} {uid} is a declared exception but is produced")
            continue
        if entity_id is None:
            problems.append(f"{domain} {uid} is neither excused nor produced")
            continue
        entry = registry.async_get(entity_id)
        assert entry is not None
        actual = {
            "entity_id": entry.entity_id,
            "has_entity_name": entry.has_entity_name,
            "original_name": entry.original_name,
            "disabled_by_default": entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION,
        }
        problems += [
            f"{domain} {uid}: {field} is {actual[field]!r}, the frozen list says {record[field]!r}"
            for field in actual
            if actual[field] != record[field]
        ]
    return problems
