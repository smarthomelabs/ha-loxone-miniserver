r"""The 1:1 mapping: every frozen identity record, taken over once, exactly one entity (R8 §6 test 7).

The legacy storage below is **built from the frozen oracle** rather than read
from a fixture directory: one entity-registry record per record of
``tests/snapshots/entity_names.json`` (all 143, the C.1 list), on devices built
from the parity house ``tests/parity/house.py`` generates, against the fake
serving that very house. Two records the oracle cannot hold ride along, because
a taken-over house holds what a fresh install never built (``storage-layout.md``
§3a "Not continued"): a ``/mute`` record of the V1 intercom the plan never
serves, and the legacy ``TextInput`` **sensor** duplicate. Together they are the
card's full population: every id continues, or is reported — and the report is
the frozen removal list of ``tests/parity/not_continued.yaml``, nothing else.

For every seeded record the test then demands the contract's claim: the unit,
device class, state class and enabled-by-default state of
``tests/parity/entity_contract.json`` must read back from the moved record
(``_read`` and the ``D``/``O``-reject, ``I``-warn split are the B.30 contract
test's own). The five contract rows the oracle does not hold (the fresh buttons,
the intercom camera) belong to no legacy record; they are asserted to appear as
fresh entities, which is exactly what the mapping must do with them.

Deviation from the card's words: the card counted "110 records" — the oracle
holds 143 since B.5/B.12/B.13 grew it; and the ``entity_category`` column is not
re-read here after enabling the ships-disabled entities (``test_entity_contract``
does exactly that on the fresh install; a takeover that renamed nothing would
read the same live entities). The 35 ``disabled_by_default`` records are seeded
as core stores them after an integration disable (``disabled_by: integration``);
the move hands them back disabled, and the test asserts the registry claim for
all of them and the loaded state only for the enabled ones.
"""

from __future__ import annotations

import copy
import json
import logging
from typing import TYPE_CHECKING, Any

import pytest
from aioloxone.testing import FakeMiniserverConfig
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_KEY_COLLISIONS,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_NOT_MOVED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_DONE,
)
from custom_components.loxone_miniserver.const import DOMAIN
from custom_components.loxone_miniserver.health import health_state
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from tests.conftest import FakeConfigFactory
from tests.helpers import wait_until
from tests.parity import checks
from tests.parity.house import PARITY_OPTIONS, parity_house, parity_states
from tests.parity.test_entity_contract import _read, _rows
from tests.takeover.test_adopt import _confirm_takeover, _load
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness

_LOGGER = logging.getLogger(__name__)

pytestmark = pytest.mark.parametrize("load_registries", [False])

LEGACY_ENTRY_ID = "legacy-parity"
HUB_ID = "hub-504F94000001"
SERIAL = "504F94000001"
HUB_PREFIX = f"{SERIAL}-loxone_"

#: The two records the oracle cannot hold because a fresh install never built
#: them (§3a "Not continued"): they must arrive in the review, not silently.
FABRICATED_MUTE_UID = "00000000-0000-0000-000000000000b501/mute"
FABRICATED_MUTE_ENTITY = "switch.hallway_old_intercom_mute"
FABRICATED_TEXT_SENSOR_UID = "00000000-0000-0000-000000000000b201"
FABRICATED_TEXT_SENSOR_ENTITY = "sensor.hallway_display_text_legacy_copy"

#: The rows a fresh install builds that the legacy storage never carried: the
#: four device buttons, the intercom camera, and the two frozen-key health
#: sensors the first ``/jdev/sys/info`` pass reports (audit M6: the pass is a
#: coordinator now and answers during setup, so its sensors are deterministic
#: fresh rows on the entry).
FRESH_ONLY_ROWS = {
    ("button", "00000000-0000-0000-000000000000aa01/confirm"),
    ("button", "00000000-0000-0000-000000000000aa01/mute"),
    ("button", "00000000-0000-0000-000000000000ab01/ack-filter-change"),
    ("button", "00000000-0000-0000-000000000000ad01/quit"),
    ("camera", "00000000-0000-0000-000000000000b501-camera"),
    ("sensor", "504F94000001-health_watchdog_warnings"),
    ("sensor", "504F94000001-health_auth_errors"),
}

#: The mood scenes the scene platform builds once the states have arrived.
MOOD_SCENES = ("scene.living_room_kitchen_off", "scene.living_room_kitchen_bright")

_STAMP = "2026-11-19T12:00:00+00:00"


def _oracle_records() -> list[dict[str, Any]]:
    document: dict[str, Any] = json.loads(
        (checks.ROOT.parent / "snapshots" / "entity_names.json").read_text(encoding="utf-8")
    )
    records: list[dict[str, Any]] = document["records"]
    return records


def _fixture_document(name: str) -> dict[str, Any]:
    path = checks.ROOT.parent / "fixtures" / "takeover" / "legacy_v5" / f"{name}.json"
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return document


def _device_owner(house: dict[str, Any]) -> dict[str, str]:
    """Every state-bearing uuid of the parity house mapped to the device that holds it.

    Controls own their uuid, their sub-controls, their states (the nested
    ``details.windows`` contact uuids included); global states and the message
    centre live on the hub.
    """
    owner: dict[str, str] = {}
    for control in house["controls"].values():
        device_id = f"dev-{control['uuidAction']}"
        owner[control["uuidAction"]] = device_id
        groups: list[dict[str, Any]] = [control, *control.get("subControls", {}).values()]
        for group in groups:
            if isinstance(group.get("uuidAction"), str):
                owner[group["uuidAction"]] = device_id
            owner.update(dict.fromkeys(group.get("states", {}).values(), device_id))
            details: dict[str, Any] = group.get("details") or {}
            for window in details.get("windows", []) if isinstance(details.get("windows"), list) else []:
                if isinstance(window, dict) and isinstance(window.get("uuid"), str):
                    owner[window["uuid"]] = device_id
    owner.update(dict.fromkeys(house["globalStates"].values(), HUB_ID))
    for center in house.get("messageCenter", {}).values():
        owner[center["uuid"]] = HUB_ID
        owner.update(dict.fromkeys(center.get("states", {}).values(), HUB_ID))
    return owner


def _legacy_storage(house: dict[str, Any]) -> dict[str, Any]:
    """The three storage documents: the oracle's 143 records plus the two §3a fabrications."""
    entity_template = _fixture_document("core.entity_registry")["data"]["entities"][0]
    hub_template, control_template = _fixture_document("core.device_registry")["data"]["devices"][:2]
    entry_template = _fixture_document("core.config_entries")["data"]["entries"][0]

    owner = _device_owner(house)
    models: dict[str, str] = {}
    names: dict[str, str] = {}
    for control in house["controls"].values():
        device_id = f"dev-{control['uuidAction']}"
        models[device_id] = str(control["type"])
        names[device_id] = str(control.get("name") or control["type"])

    entities: list[dict[str, Any]] = []
    devices: dict[str, dict[str, Any]] = {}
    seen: set[tuple[str, str]] = set()

    def seed(domain: str, uid: str, entity_id: str, original_name: str | None, *, disabled: bool) -> None:
        key = (domain, uid)
        assert key not in seen, f"duplicate identity record {key}"
        seen.add(key)
        prefix = uid[:35] if len(uid) > 35 and uid[35] in "-/_" else uid
        device_id = HUB_ID if uid.startswith(HUB_PREFIX) else owner[prefix]
        devices.setdefault(
            device_id,
            {
                **copy.deepcopy(control_template),
                "id": device_id,
                "config_entry_id": LEGACY_ENTRY_ID,
                "primary_config_entry": LEGACY_ENTRY_ID,
                "identifiers": [["loxone", device_id.removeprefix("dev-")]],
                "model": models.get(device_id, "Miniserver"),
                "name": names.get(device_id, "PyLoxone hub"),
                "via_device_id": None if device_id == HUB_ID else HUB_ID,
            },
        )
        entities.append(
            {
                **copy.deepcopy(entity_template),
                "id": f"e{len(entities):04d}",
                "config_entry_id": LEGACY_ENTRY_ID,
                "device_id": device_id,
                "disabled_by": "integration" if disabled else None,
                "entity_id": entity_id,
                "unique_id": uid,
                "original_name": original_name,
            }
        )

    for record in _oracle_records():
        seed(
            str(record["domain"]),
            str(record["unique_id"]),
            str(record["entity_id"]),
            record["original_name"],
            disabled=bool(record["disabled_by_default"]),
        )
    seed("switch", FABRICATED_MUTE_UID, FABRICATED_MUTE_ENTITY, "Mute", disabled=False)
    seed("sensor", FABRICATED_TEXT_SENSOR_UID, FABRICATED_TEXT_SENSOR_ENTITY, "Display Text", disabled=False)

    devices[HUB_ID] = {
        **copy.deepcopy(hub_template),
        "id": HUB_ID,
        "config_entry_id": LEGACY_ENTRY_ID,
        "primary_config_entry": LEGACY_ENTRY_ID,
    }
    assert {e["device_id"] for e in entities} <= set(devices)

    return {
        "core.config_entries": {
            **_fixture_document("core.config_entries"),
            "data": {
                "entries": [
                    {
                        **copy.deepcopy(entry_template),
                        "entry_id": LEGACY_ENTRY_ID,
                        "title": "PyLoxone (miniserver-parity.invalid)",
                        "options": dict(PARITY_OPTIONS, alarm_code_format="text"),
                    }
                ]
            },
        },
        "core.entity_registry": {
            **_fixture_document("core.entity_registry"),
            "data": {**_fixture_document("core.entity_registry")["data"], "entities": entities},
        },
        "core.device_registry": {
            **_fixture_document("core.device_registry"),
            "data": {**_fixture_document("core.device_registry")["data"], "devices": list(devices.values())},
        },
    }


@pytest.fixture
def loxone_fake_config(loxone_fake_config_factory: FakeConfigFactory) -> FakeMiniserverConfig:
    """The parity house itself, with the parity states (the B.30 house, served over the wire)."""
    house = parity_house()
    return loxone_fake_config_factory(house, states=parity_states(house))


async def test_every_frozen_record_continues_exactly_once(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
) -> None:
    """R8 §6 test 7: 143 oracle records + 2 fabrications in; one entity each out; the report is the frozen list."""
    house = parity_house()
    storage = _legacy_storage(house)
    await boot(storage)
    registry = er.async_get(hass)
    seeded = {
        (
            str(item["entity_id"]),
            str(item["entity_id"]).split(".", 1)[0],
            str(item["unique_id"]),
            item["disabled_by"],
            str(item["id"]),
        )
        for item in storage["core.entity_registry"]["data"]["entities"]
    }
    assert len(seeded) == 145

    entry = await _confirm_takeover(hass, loxone_harness, LEGACY_ENTRY_ID)
    await _load(hass, entry)
    # the health pass is kicked at the end of setup; wait for its first reply so
    # the two health sensors it adds are settled registry facts before the frozen
    # fresh-set below is taken (audit M6: the pass answers in milliseconds now;
    # the final cleanup flush at the end of the test drains what the adds arm)
    await wait_until(lambda: (state := health_state(entry)) is not None and state.sys_info is not None)
    await hass.async_block_till_done()

    record = entry.data["takeover"]
    assert record[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    assert record[TAKEOVER_KEY_NOT_MOVED] == []
    assert record[TAKEOVER_KEY_COLLISIONS] == []

    # every seeded record is one entity of the new entry, same entity_id and same
    # registry id: the record was MOVED, never deleted and recreated by the platform
    for entity_id, domain, uid, disabled, seeded_id in seeded:
        moved = registry.async_get(entity_id)
        assert moved is not None, f"unique id {uid} ({entity_id}) has no registry record after the takeover"
        assert moved.id == seeded_id, f"{entity_id} was recreated, not moved (registry id {moved.id} != {seeded_id})"
        assert moved.domain == domain, entity_id
        assert moved.unique_id == uid, entity_id
        assert moved.platform == DOMAIN, entity_id
        assert moved.config_entry_id == entry.entry_id, entity_id
        if disabled == "integration":
            assert moved.disabled_by is er.RegistryEntryDisabler.INTEGRATION, entity_id
        else:
            assert moved.disabled_by is None, entity_id
    taken_over = {item[0] for item in seeded}
    built = er.async_entries_for_config_entry(registry, entry.entry_id)
    assert {item.entity_id for item in built} >= taken_over  # nothing was dropped
    # the seven fresh-only rows are the only ids that were not seeded: no seeded id
    # was renamed, suffixed or lost along the way (the ``_2`` ids the oracle itself
    # carries are ids a fresh install already collided, not takeover damage)
    fresh_ids = {registry.async_get_entity_id(domain, DOMAIN, uid) for domain, uid in FRESH_ONLY_ROWS}
    assert {item.entity_id for item in built} - taken_over == fresh_ids
    assert None not in fresh_ids

    # the report is exactly the frozen removals plus the two fabrications — and no more
    entity_ids = {str(r["unique_id"]): str(r["entity_id"]) for r in _oracle_records()}
    expected = {f"{entity_ids[uid]}: no_plan_row" for uid in checks.not_continued()}
    expected |= {
        f"{FABRICATED_MUTE_ENTITY}: no_plan_row",
        f"{FABRICATED_TEXT_SENSOR_ENTITY}: text_sensor_duplicate",
    }
    assert set(record[TAKEOVER_KEY_NOT_CONTINUED]) == expected
    # every not-continued id is still a registry record that was not deleted, just never served
    for claim in expected:
        assert registry.async_get(claim.split(": ", 1)[0]) is not None

    # the notifications global state was adopted under its frozen id, not a fresh one
    notifications = registry.async_get_entity_id("sensor", DOMAIN, "00000000-0000-0000-0000000000000304")
    assert notifications is not None
    assert not notifications.endswith("_2")

    await _assert_states_answer_and_scenes(hass, seeded, {claim.split(": ", 1)[0] for claim in expected})
    _assert_contract_claims(hass, registry)

    # the devices moved with their owners too: every legacy device is on the new entry
    dev_reg = dr.async_get(hass)
    legacy_devices = list(storage["core.device_registry"]["data"]["devices"])
    for stored in legacy_devices:
        moved_device = dev_reg.async_get(str(stored["id"]))
        assert moved_device is not None, stored["id"]
        assert moved_device.config_entry_id == entry.entry_id, stored["id"]
    await flush_registry_cleanup(hass)  # drain the cleanup debouncer the move armed


def _assert_states_answer(
    hass: HomeAssistant, seeded: set[tuple[str, str, str, Any, str]], not_continued: set[str]
) -> None:
    """Every enabled seeded record answers with a state (scenes wait for their mood states below).

    A record the plan continues must answer from a LOADED entity: a `restored`
    placeholder — core's stand-in when the platform never added the entity back —
    is a failure, not a state.
    """
    for entity_id, _domain, _uid, disabled, _seeded_id in seeded:
        if disabled is None and entity_id.split(".")[0] != "scene":
            state = hass.states.get(entity_id)
            assert state is not None, entity_id
            if entity_id not in not_continued:
                assert not state.attributes.get("restored"), f"{entity_id} is a restored placeholder, no entity loaded"


async def _assert_states_answer_and_scenes(
    hass: HomeAssistant, seeded: set[tuple[str, str, str, Any, str]], not_continued: set[str]
) -> None:
    _assert_states_answer(hass, seeded, not_continued)
    # scenes answer once the mood states have arrived (the platform's own timing)
    await wait_until(lambda: all(hass.states.get(scene) is not None for scene in MOOD_SCENES))


def _assert_contract_claims(hass: HomeAssistant, registry: er.EntityRegistry) -> None:
    """The contract's claims read back from the moved records (the B.30 split: D/O reject, I warn)."""
    problems: list[str] = []
    warnings: list[str] = []
    for row in _rows():
        uid, domain = str(row["unique_id"]), str(row["domain"])
        if (domain, uid) in FRESH_ONLY_ROWS:
            continue  # no legacy record for these: asserted as fresh entities above
        moved_id = registry.async_get_entity_id(domain, DOMAIN, uid)
        assert moved_id is not None, f"{domain} {uid}"
        moved = registry.async_get(moved_id)
        assert moved is not None
        for field, claimed in row["claims"].items():
            if field == "entity_category":  # see the module docstring: read on the fresh install
                continue
            actual = _read(hass, moved, field)
            if actual == claimed:
                continue
            message = f"{domain} {uid}: {field} is {actual!r}, the contract claims {claimed!r} ({row['source']})"
            (problems if row["tags"][field] in {"D", "O"} else warnings).append(message)
    for warning in warnings:  # [I] rows warn, never reject, until their live check lands
        _LOGGER.warning("takeover mapping (inferred claim): %s", warning)
    assert problems == []
