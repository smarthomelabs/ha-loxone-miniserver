"""The parity scaffold's checks: the frozen identity list against a running entry (WP-B.5, WP-B.30).

``tests/snapshots/entity_names.json`` lists every record a takeover must
reproduce (``storage-layout.md`` §3/§4). Each record is in exactly one state:

* **not continued** - its unique id is a key of ``not_continued.yaml``: a
  removal, not an exception (``storage-layout.md`` §3a "Not continued"; the
  release-gate card, "those are removals, not exceptions" - owner decision
  Q2); the entity must not exist;
* **declared exception** - its unique id is a key of
  ``tests/parity/declared_exceptions/<file>.yaml``; the entity must not exist;
* **delivered** - otherwise: the entity must exist with the record's domain,
  entity id, ``has_entity_name``, original name and disabled-by-default state.

The state the scaffold shipped during the build - **pending**, listed per
platform in ``tests/parity/pending/`` - was retired at the release gate
(WP-B.30): every platform has delivered, declared or removed its records, so
a pending list that appears again is a problem, not a phase.

A declared-exception file may also carry **named exceptions**, dot-styled keys
naming their own file's domain (``sensor.storage_level_model``). Only the
three names the release-gate card allows exist (:data:`NAMED_EXCEPTIONS`);
they excuse an attribute claim of ``entity_contract.json``
(``tests/parity/test_entity_contract.py``) rather than an identity record.
"""

from __future__ import annotations

import json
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
#: The removals list (``storage-layout.md`` §3a "Not continued"): frozen records this
#: integration does not continue. C.7's takeover review list must cover exactly these ids.
NOT_CONTINUED: Final = ROOT / "not_continued.yaml"

#: The energy blocks whose records use the ``sensor_energy`` stem (``sensor.md`` §2, README §2, WP-B.12).
ENERGY_MODELS: Final = frozenset({"Meter", "EnergyManager", "EnergyManager2", "PowerUnit", "Wallbox", "Wallbox2"})
#: What every declared exception and every removal must state (WP-B.5 prompt).
DECLARED_FIELDS: Final = frozenset({"reason", "evidence", "owner", "decision"})
#: The only named exceptions the release-gate card allows (Goal 1: "the named entries
#: only"); any other dot-styled key is a finding, not an exception (review M3).
NAMED_EXCEPTIONS: Final = frozenset(
    {
        "binary_sensor.info_only_inference",
        "sensor.reset_counter_state_class",
        "sensor.storage_level_model",
    }
)


def records() -> list[dict[str, Any]]:
    """The frozen identity list."""
    loaded: list[dict[str, Any]] = json.loads(SNAPSHOT.read_text(encoding="utf-8"))["records"]
    return loaded


def list_file(record: dict[str, Any]) -> str:
    """The list stem a record belongs to (``sensor`` split into ``energy``).

    The energy split is the list name ``sensor.md`` §2.6 gives it. Since the
    release gate its never-pushed registers are removals in
    ``not_continued.yaml``, so no ``declared_exceptions/sensor_energy.yaml``
    exists (owner decision Q2).
    """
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


def not_continued() -> dict[str, dict[str, Any]]:
    """The removals list: unique id -> its entry; empty when the file is absent."""
    if not NOT_CONTINUED.is_file():
        return {}
    content = yaml.safe_load(NOT_CONTINUED.read_text(encoding="utf-8")) or {}
    loaded: dict[str, dict[str, Any]] = content
    return loaded


def _declared_file_problems(stem: str, entries: dict[str, dict[str, Any]], record_ids: set[str]) -> list[str]:
    """One exception file: allowed keys only (named ones must be the card's three), complete entries."""
    problems: list[str] = []
    for uid, entry in entries.items():
        if uid in NAMED_EXCEPTIONS:
            pass  # a named exception excuses an attribute claim, not a record of this file
        elif "." in uid:
            problems.append(
                f"declared_exceptions/{stem}.yaml {uid} is not one of the card's named exceptions "
                f"({', '.join(sorted(NAMED_EXCEPTIONS))})"
            )
        elif uid not in record_ids:
            problems.append(f"declared_exceptions/{stem}.yaml names {uid}, which is not a {stem} record")
        if missing := DECLARED_FIELDS - set(entry or {}):
            problems.append(f"declared_exceptions/{stem}.yaml {uid} lacks {sorted(missing)}")
    return problems


def _removal_problems(removals: dict[str, dict[str, Any]], all_ids: set[str]) -> list[str]:
    """not_continued.yaml: only frozen records may be removed, and each entry states its four fields."""
    problems: list[str] = []
    for uid, entry in removals.items():
        if "." in uid:
            problems.append(f"not_continued.yaml {uid}: a named exception belongs in declared_exceptions/")
        elif uid not in all_ids:
            problems.append(f"not_continued.yaml names {uid}, which is not a frozen record")
        if missing := DECLARED_FIELDS - set(entry or {}):
            problems.append(f"not_continued.yaml {uid} lacks {sorted(missing)}")
    return problems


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
    removals = not_continued()
    for stem, entries in declared().items():
        problems += _declared_file_problems(stem, entries, by_file.get(stem, set()))
        problems += [
            f"{uid} is declared in {stem}.yaml and not continued: a record is one of the two"
            for uid in entries
            if uid in removals
        ]
    problems += _removal_problems(removals, {record["unique_id"] for record in records()})
    return problems


def entity_problems(hass: HomeAssistant) -> list[str]:
    """Problems of a set-up entry against the list (see the module docstring)."""
    registry = er.async_get(hass)
    excused = declared()
    removals = not_continued()
    problems: list[str] = []
    for record in records():
        stem, uid, domain = list_file(record), record["unique_id"], record["domain"]
        entity_id = registry.async_get_entity_id(domain, DOMAIN, uid)
        if uid in removals:
            if entity_id is not None:
                problems.append(f"{domain} {uid} is not continued but is produced")
            continue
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
