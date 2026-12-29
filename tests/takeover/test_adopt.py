"""End-to-end adoption: the confirm step through a finished takeover (WP-C.3).

Each test boots Home Assistant with the frozen legacy records of
``tests/fixtures/takeover/<variant>``, runs the real config flow to the end
(``test_steps`` helpers, fake Miniserver), then sets the created entry up
against a fake serving ``tests/fixtures/controls/C.3.json`` - whose uuids are
exactly the ones the frozen records carry - and checks the result against
those records.  Nothing here reads the legacy project: the fixtures are the
contract (R8 section 6, card WP-C.3).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import patch

import pytest
from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
from custom_components.loxone_miniserver.compat.takeover import (
    CONF_LEGACY_COMPAT,
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_ADOPTED_AT,
    TAKEOVER_KEY_COLLISIONS,
    TAKEOVER_KEY_HA_VERSION,
    TAKEOVER_KEY_NOT_CONTINUED,
    TAKEOVER_KEY_NOT_MOVED,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_ADOPTED,
    TAKEOVER_PHASE_DONE,
    TAKEOVER_PHASE_PENDING,
)
from custom_components.loxone_miniserver.compat.takeover import issues as takeover_issues
from custom_components.loxone_miniserver.compat.takeover.adopt import (
    _replace_review_issue,
    async_finish_after_platforms,
)
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.compat.takeover.store import (
    SNAPSHOT_VERSION,
    Snapshot,
    async_load_snapshot,
    snapshot_key,
)
from custom_components.loxone_miniserver.const import CONF_CREATE_AREAS, DOMAIN
from custom_components.loxone_miniserver.devices import area_store_key
from custom_components.loxone_miniserver.health import HEALTH_KEYS, health_state, health_unique_id
from custom_components.loxone_miniserver.issues import ISSUE_DATA_ENTRY_ID
from homeassistant import const as ha_const
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryDisabler,
    ConfigEntryState,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.json import json_bytes
from homeassistant.helpers.storage import Store
from pytest_homeassistant.common import MockConfigEntry
from tests.conftest import FakeConfigFactory, Loxapp3With
from tests.helpers import wait_until
from tests.takeover.customise import (
    DEVICE_AREA_ID,
    DEVICE_NAME_BY_USER,
    ENTITY_ALIASES,
    ENTITY_AREA_ID,
    ENTITY_LABELS,
    HIDDEN_ENTITY_ID,
    OVERRIDDEN_ENTITY_ID,
    RENAMED_ENTITY_ID,
    RENAMED_ENTITY_NAME,
    UNIT_OVERRIDE,
    UUID_CONTACT,
    UUID_DIMMER1,
    UUID_DIMMER2,
    UUID_TEMP,
    YAML_ENTITY_ID,
)
from tests.takeover.test_steps import configure, flush_registry_cleanup, retarget, to_select

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: The fixture identities the fake house (``C.3.json``) replays.
SERIAL = "504F94000001"
NOTIFICATIONS_UID = "00000000-0000-0000-0000000000000304"
TEXT_INPUT_UID = "00000000-0000-0000-000000000000b201"
KEEP_ALIVE_ENTITY = "sensor.miniserver_last_state_message"
INTERCOM_MUTE_ENTITY = "switch.intercom_mute"
INTERCOM_OUTPUT_ENTITY = "switch.intercom"
LOCK_ENTITY = "binary_sensor.office_window_lock"
DROPPED_V4_OPTIONS = "generate_groups, generate_scenes_delay, hvac_auto_mode, verify_ssl"

#: What a finished ``legacy_v5`` adoption reports (``storage-layout.md``
#: section 3a "Not continued"), given the fake's Intercom **V1**: its ``/mute``
#: row builds nothing, so that moved record is never served by a platform.
#: Every other record is claimed - the window lock rides a plan row the contact
#: setup builds, the hub diagnostics are polling sensors the platforms add.
V5_NOT_CONTINUED = {f"{INTERCOM_MUTE_ENTITY}: no_plan_row"}


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fake serving the takeover house: the ``C.3`` overlay plus the notifications state.

    The frozen fixtures' text sensor rides the Loxone "notifications" global
    state; the plain fixture house defines none, so it is added here.
    """
    document = loxapp3_with("C.3")
    document.setdefault("globalStates", {})["notifications"] = NOTIFICATIONS_UID
    return loxone_fake_config_factory(document)


async def _confirm_takeover(hass: HomeAssistant, harness: MiniserverHarness, legacy_entry_id: str) -> ConfigEntry:
    """Run the real flow (menu -> select -> confirm) and return the created, not yet set-up entry.

    Only the setup scheduled by ``CREATE_ENTRY`` is no-opped; every test drives
    the real setup itself, so it can prepare the registries first - a fresh
    duplicate, a YAML file, a child device - exactly as a stop between two
    boots would.
    """
    legacy = hass.config_entries.async_get_entry(legacy_entry_id)
    assert legacy is not None
    retarget(hass, legacy, harness)
    result = await to_select(hass, legacy_entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "takeover_confirm"
    with (
        patch(
            "custom_components.loxone_miniserver.async_setup_entry",
            side_effect=ConfigEntryError("deferred: the test drives the first real setup"),
        ),
        patch("custom_components.loxone_miniserver.async_unload_entry", return_value=None),
    ):
        result = await configure(hass, result["flow_id"], {})
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
    entry = result["result"]
    # the deferred attempt left the entry in SETUP_ERROR - the same state a
    # failed boot leaves - and the test's own setup call is the next boot.
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert legacy.disabled_by is ConfigEntryDisabler.USER
    return cast("ConfigEntry[Any]", entry)


async def _load(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Set *entry* up for the first time: the adoption runs inside this call."""
    await entry.async_setup_locked(hass)  # what a setup retry does: the entry sets up under its lock
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


def _fragment(model: Any) -> dict[str, Any]:
    """The registry record exactly as ``Store`` would write it (the registry's own save shape)."""
    fragment: object = model.as_storage_fragment
    return cast("dict[str, Any]", json.loads(json_bytes({"record": fragment}))["record"])


def _entity_fragments(hass: HomeAssistant) -> dict[str, dict[str, Any]]:
    return {item.entity_id: _fragment(item) for item in er.async_get(hass).entities.values()}


def _device_fragments(hass: HomeAssistant, entry_id: str) -> dict[str, dict[str, Any]]:
    dev_reg = dr.async_get(hass)
    return {item.id: _fragment(item) for item in dr.async_entries_for_config_entry(dev_reg, entry_id)}


def _assert_moved_records_match_snapshot(hass: HomeAssistant, entry_id: str, snapshot: Snapshot) -> None:
    """Every moved record equals its snapshot fragment, field for field.

    The exclusions are the fields the move itself rewrites (platform, config
    entry, modified_at, entry-derived disability) plus what the serving
    platform legitimately syncs into a record when its entity is added -
    each named with its reason in ``MOVED_ENTITY_FIELDS`` /
    ``MOVED_DEVICE_FIELDS``. Everything else is the owner's and must be
    byte for byte the pre-takeover record.
    """
    registry = er.async_get(hass)
    for stored in snapshot["entities"]:
        entity_id = str(stored["entity_id"])
        moved = registry.async_get(entity_id)
        if moved is None or moved.platform != DOMAIN:
            continue  # never moved (the YAML record): checked as untouched elsewhere
        current_fields = _without(_fragment(moved), *MOVED_ENTITY_FIELDS)
        stored_fields = _without(dict(stored), *MOVED_ENTITY_FIELDS)
        current_fields["options"] = _owner_options(current_fields.get("options"))
        stored_fields["options"] = _owner_options(stored_fields.get("options"))
        assert current_fields == stored_fields, f"entity {entity_id}: {set(current_fields) ^ set(stored_fields)}"
    moved_ids = set(_device_fragments(hass, entry_id))
    dev_reg = dr.async_get(hass)
    for stored in snapshot["devices"]:
        device_id = str(stored["id"])
        if device_id not in moved_ids:
            continue  # a refused device stays behind with its own record
        moved_device = dev_reg.async_get(device_id)
        assert moved_device is not None
        current_fields = _without(_fragment(moved_device), *MOVED_DEVICE_FIELDS)
        stored_fields = _without(dict(stored), *MOVED_DEVICE_FIELDS)
        if stored_fields.get("area_id") is None:
            # the room seeding pass places the device in its Miniserver room
            # (storage-layout.md §4); an owner-placed area is compared as-is.
            current_fields["area_id"] = None
        assert current_fields == stored_fields, f"device {device_id}"


def _without(mapping: dict[str, Any], *keys: str) -> dict[str, Any]:
    return {key: value for key, value in mapping.items() if key not in keys}


def _owner_options(options: Any) -> dict[str, Any]:
    """The options namespace minus what a serving platform proposes into it.

    ``Entity.async_add_internal_hass`` merges ``suggested_*`` entries under the
    platform domain (e.g. a ``suggested_display_precision``); every other key
    in this namespace - the unit override, the conversation exposure - is the
    owner's and must survive the move byte for byte.
    """
    normalised = {
        namespace: {key: value for key, value in (value or {}).items() if not str(key).startswith("suggested_")}
        for namespace, value in dict(options or {}).items()
    }
    return {namespace: value for namespace, value in normalised.items() if value}


def _entry_of(hass: HomeAssistant, entry_id: str) -> ConfigEntry[Any]:
    got = hass.config_entries.async_get_entry(entry_id)
    assert got is not None
    return got


def _entity(registry: er.EntityRegistry, entity_id: str) -> er.RegistryEntry:
    got = registry.async_get(entity_id)
    assert got is not None
    return got


def _device(hass: HomeAssistant, device_id: str) -> Any:
    got = dr.async_get(hass).async_get(device_id)
    assert got is not None
    return got


#: Fields of a moved entity that legitimately differ from its snapshot:
#: the five of the move (platform, config entry, modified_at, and the
#: entry-derived disabled_by) plus what the serving platform syncs into the
#: record when the entity is added (``Entity.async_add_internal_hass`` writes
#: definition fields: capabilities, supported features, original name/icon,
#: translation key, the entity's own category, device link) and core's
#: config-subentry bookkeeping. Everything else - every field the owner
#: touched - must be byte for byte what the snapshot holds.
MOVED_ENTITY_FIELDS: frozenset[str] = frozenset(
    {
        "platform",
        "config_entry_id",
        "config_subentry_id",
        "modified_at",
        "disabled_by",
        "capabilities",
        "supported_features",
        "original_name",
        "original_icon",
        "translation_key",
        "entity_category",
        "device_id",
        "has_entity_name",
        "object_id_base",
        "original_device_class",
        # legacy storage cruft: the top-level unit was replaced by
        # options["sensor"]["unit_of_measurement"] (kept and compared above);
        # core drops the old key when the entity is re-added.
        "unit_of_measurement",
    }
)
#: The same for devices: identity (identifiers/config entry/subentries),
#: bookkeeping (modified_at, derived disability, primary link) and the hub
#: metadata the new integration re-declares on the continued hub record.
MOVED_DEVICE_FIELDS: frozenset[str] = frozenset(
    {
        "identifiers",
        "config_entry_id",
        "config_entries",
        "primary_config_entry",
        "config_subentry_ids",
        "modified_at",
        "disabled_by",
        "id",
        "name",
        "manufacturer",
        "model",
        "model_id",
        "hw_version",
        "sw_version",
        "serial_number",
        "entry_type",
        "configuration_url",
        "connections",
        "via_device_id",
    }
)


def _takeover_data(entry: ConfigEntry[Any]) -> dict[str, Any]:
    data = entry.data.get(TAKEOVER_DATA_KEY, {})
    assert isinstance(data, dict)
    return data


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_adoption_completes_the_takeover(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Devices and entities move under the new entry; every frozen id and every carried field survives."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")

    await _load(hass, entry)

    record = entry.data[TAKEOVER_DATA_KEY]
    assert record[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    assert record[TAKEOVER_KEY_ADOPTED_AT].endswith("+00:00")
    assert set(record[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED
    assert record[TAKEOVER_KEY_NOT_MOVED] == record[TAKEOVER_KEY_COLLISIONS] == []  # nothing refused, nothing removed

    assert _entry_of(hass, "legacy-v5").state is ConfigEntryState.NOT_LOADED

    registry = er.async_get(hass)
    stored = {item["entity_id"]: item for item in legacy_storage["core.entity_registry"]["data"]["entities"]}
    for entity_id, frozen in stored.items():
        moved = registry.async_get(entity_id)
        assert moved is not None, entity_id
        assert moved.platform == DOMAIN, entity_id
        assert moved.config_entry_id == entry.entry_id, entity_id
        assert moved.unique_id == frozen["unique_id"], entity_id  # verbatim (decision A, D16)
    # a user-disabled record moves and stays disabled by its owner
    assert _entity(registry, KEEP_ALIVE_ENTITY).disabled_by is er.RegistryEntryDisabler.USER

    dev_reg = dr.async_get(hass)
    stored_devices = {item["id"] for item in legacy_storage["core.device_registry"]["data"]["devices"]}
    under_new = {item.id for item in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)}
    assert stored_devices <= under_new  # the fake's extra controls add fresh devices on top
    hub = dev_reg.async_get_device_by_identifier((DOMAIN, SERIAL), config_entry_id=entry.entry_id)
    assert hub is not None
    assert hub.id == "hub-504F94000001"  # the moved hub *is* the hub device
    dimmer = dev_reg.async_get_device_by_identifier((DOMAIN, UUID_DIMMER1), config_entry_id=entry.entry_id)
    assert dimmer is not None
    assert dimmer.id == "dev-dimmer"
    foreign = dev_reg.async_get("foreign-v5")
    assert foreign is not None
    assert foreign.config_entry_id == entry.entry_id
    assert foreign.identifiers == {("demo", "foreign-hub")}  # foreign identifiers kept verbatim
    assert dr.async_entries_for_config_entry(dev_reg, "legacy-v5") == []

    # the moved records are served: the fake replays their exact uuids
    assert hass.states.get("light.dimmer_1") is not None
    assert hass.states.get("sensor.miniserver_notifications") is not None
    # the diagnostics no planned entity claims serve from the store: the traffic
    # rates are polling sensors, the keep-alive record stays user-disabled, and
    # the firmware sensor rides the legacy software-version id (§3a, K-46).
    assert hass.states.get("sensor.miniserver_messages_in") is not None
    assert _entity(registry, KEEP_ALIVE_ENTITY).disabled_by is er.RegistryEntryDisabler.USER

    issues = ir.async_get(hass).issues
    review = issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert review.config_entry_id == entry.entry_id
    assert review.is_fixable  # C.5 owns the review now: Submit re-scans and closes it
    assert review.severity is ir.IssueSeverity.WARNING
    placeholders = review.translation_placeholders or {}
    assert set(placeholders["not_continued"].split(", ")) == V5_NOT_CONTINUED
    assert placeholders["findings"] == "none"  # C.5 replaced the stub; this fixture house has no automations
    assert placeholders["dropped_options"] == "none"  # v5 stores neither dropped key
    assert placeholders["not_moved"] == "none"  # nothing refused, nothing removed
    # Owner decision Q2 (WP-C.4 review r2): no finish card while the review
    # stands - finishing removes the rollback anchor, so it waits until the
    # review is closed; the test_finish flow shows Submit offering it.
    assert (DOMAIN, f"takeover_finish_{entry.entry_id}") not in issues


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_adoption_records_the_running_release(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Review L4, owner call on report §7.1: the adoption itself stores the running
    release, so the K-49 window counts from the takeover even if compat is never switched on.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    # compat off before the first setup: only the adoption's own write can fill the key in
    hass.config_entries.async_update_entry(entry, options={CONF_LEGACY_COMPAT: False})
    await _load(hass, entry)
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_HA_VERSION] == ha_const.__version__


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_snapshot_holds_the_pre_takeover_records_and_no_secrets(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The snapshot is the fixture verbatim (storage-layout.md §4): every record, no entry data, no secrets."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)

    key = snapshot_key("legacy-v5")
    assert key in hass_storage
    assert hass_storage[key]["version"] == SNAPSHOT_VERSION

    snapshot = await async_load_snapshot(hass, "legacy-v5")
    assert snapshot is not None
    assert set(snapshot) == {"entities", "devices"}
    expected_entities = {
        item["entity_id"]: _without(item, "modified_at")
        for item in legacy_storage["core.entity_registry"]["data"]["entities"]
    }
    actual_entities = {item["entity_id"]: _without(dict(item), "modified_at") for item in snapshot["entities"]}
    assert actual_entities == expected_entities  # the pre-takeover shape, platform ``loxone`` included
    expected_devices = {
        item["id"]: _without(item, "modified_at") for item in legacy_storage["core.device_registry"]["data"]["devices"]
    }
    actual_devices = {item["id"]: _without(dict(item), "modified_at") for item in snapshot["devices"]}
    # a device move materialises primary_config_entry onto the current one
    # (core's storage shape has no "primary follows the entry" derivation);
    # every other field, the snapshot's whole reason to exist, is verbatim.
    for device_id, device in actual_devices.items():
        if device["config_entry_id"] != expected_devices[device_id]["config_entry_id"]:
            expected_devices[device_id]["primary_config_entry"] = device["config_entry_id"]
    assert actual_devices == expected_devices

    # the legacy entry's password and token live in its ``data``, and a
    # snapshot holds no config-entry data (storage-layout.md §1/§5)
    legacy_data = legacy_storage["core.config_entries"]["data"]["entries"][0]["data"]
    text = json.dumps(snapshot)
    assert legacy_data["password"] not in text
    assert legacy_data["token"] not in text
    assert loxone_harness.fake.config.credential not in text


async def _await_health_sensors(hass: HomeAssistant, entry: ConfigEntry[Any]) -> None:
    """Wait until every health sensor the last ``/jdev/sys/info`` reply grows is in the registry.

    The health pass is a fire-and-forget background task (``health.py``
    ``async_setup_health``): after a connection drop the sensor rows it grows
    for the reported child counters (``_apply_sys_info``) can land during the
    reload below - that raced the reload tests' baselines on CI's latest row (run
    46868983389, ``close code 1006; reconnecting`` in the job log). The wait
    terminates on this fixture: the fake always answers ``/jdev/sys/info``
    with its two counters (``aioloxone/testing/server.py``) and every
    session runs one pass after setup (decision D20), so a settled registry
    is a fact, not a hope. Keys the device does not report stay absent: the
    predicate derives from the reply, never from ``HEALTH_KEYS``' full length.
    """

    def _settled() -> bool:
        state = health_state(entry)
        if state is None or state.sys_info is None:
            return False
        registry = er.async_get(hass)
        serial = entry.runtime_data.serial
        return all(
            registry.async_get_entity_id(Platform.SENSOR.value, DOMAIN, health_unique_id(serial, key)) is not None
            for key in HEALTH_KEYS
            if key.tag in state.sys_info.known_children
        )

    await wait_until(_settled, within=15.0)
    # non-vacuous: the fake reports child counters, so at least one health sensor exists
    state = health_state(entry)
    assert state is not None
    assert state.sys_info is not None
    assert state.sys_info.known_children, "the fake reported no health counters: the wait proved nothing"


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_second_boot_changes_nothing(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Phase ``done`` is the guard: a reload moves nothing, rewrites no snapshot, adds no issue (R8 §2.3)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    # WP-CI.5 review: the health pass is a background task; settle it before the baseline
    await _await_health_sensors(hass, entry)
    entities_before = _entity_fragments(hass)
    devices_before = _device_fragments(hass, entry.entry_id)
    adopted_at = entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_ADOPTED_AT]
    snapshot_before = await async_load_snapshot(hass, "legacy-v5")
    issues_before = set(ir.async_get(hass).issues)

    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED

    entities_after = _entity_fragments(hass)
    assert set(entities_after) == set(entities_before)
    for entity_id, after in entities_after.items():
        assert _without(after, "modified_at") == _without(entities_before[entity_id], "modified_at"), entity_id
    devices_after = _device_fragments(hass, entry.entry_id)
    assert set(devices_after) == set(devices_before)
    for device_id, after in devices_after.items():
        assert _without(after, "modified_at") == _without(devices_before[device_id], "modified_at"), device_id
    assert entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_ADOPTED_AT] == adopted_at
    assert await async_load_snapshot(hass, "legacy-v5") == snapshot_before
    assert set(ir.async_get(hass).issues) == issues_before


@pytest.mark.parametrize("legacy_storage", [("legacy_v5", True)], indirect=True)
async def test_the_owner_customisation_survives_the_move(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Renames, disabled/hidden state, areas, labels, aliases, options and the YAML record all survive (K-12/K-50)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)

    registry = er.async_get(hass)
    renamed = registry.async_get(RENAMED_ENTITY_ID)
    assert renamed is not None
    assert renamed.name == RENAMED_ENTITY_NAME
    assert renamed.aliases == ENTITY_ALIASES
    assert renamed.area_id == ENTITY_AREA_ID
    assert renamed.unique_id == UUID_DIMMER2
    assert renamed.platform == DOMAIN
    assert renamed.config_entry_id == entry.entry_id

    hidden = _entity(registry, HIDDEN_ENTITY_ID)
    assert hidden.hidden_by is er.RegistryEntryHider.USER
    assert hidden.labels == set(ENTITY_LABELS)

    overridden = _entity(registry, OVERRIDDEN_ENTITY_ID)
    assert overridden.options["sensor"]["unit_of_measurement"] == UNIT_OVERRIDE
    assert overridden.options["conversation"]["should_expose"] is True

    disabled = _entity(registry, INTERCOM_MUTE_ENTITY)
    assert disabled.disabled_by is er.RegistryEntryDisabler.USER

    device = _device(hass, "dev-contact")
    assert device.name_by_user == DEVICE_NAME_BY_USER
    assert device.area_id == DEVICE_AREA_ID  # owner-placed, and the room pass never moves an owner-placed device

    # the YAML ``platform: loxone`` sensor belongs to no config entry: untouched (R8 §2.4)
    yaml_sensor = registry.async_get(YAML_ENTITY_ID)
    assert yaml_sensor is not None
    assert yaml_sensor.platform == LEGACY_DOMAIN
    assert yaml_sensor.config_entry_id is None
    snapshot = await async_load_snapshot(hass, "legacy-v5")
    assert snapshot is not None
    assert YAML_ENTITY_ID not in {item["entity_id"] for item in snapshot["entities"]}

    # Review 7, the card's "every field unchanged" assertion: clearing icon,
    # categories or device labels in the move fails here (`entity_category` is not compared).
    _assert_moved_records_match_snapshot(hass, entry.entry_id, snapshot)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_domain_change_names_the_new_entity_and_says_history_stops(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The live fan case (review 8): the record moves, and the review names the new entity and says history stops.

    The stored temperature record rides ``fan`` (the reviewer's probe:
    PyLoxone's integration platform on this control was ``fan``); the plan
    builds a ``sensor`` for the same unique id. History cannot cross
    domains, so the review entry must carry the serving entity id and say
    so - the bare key ``domain_change`` explains nothing to the owner.
    """
    temperature = next(
        item
        for item in legacy_storage["core.entity_registry"]["data"]["entities"]
        if item["entity_id"] == "sensor.living_room_temperature"
    )
    temperature["entity_id"] = "fan.living_room_temperature"
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)

    registry = er.async_get(hass)
    moved = _entity(registry, "fan.living_room_temperature")
    assert moved.platform == DOMAIN  # the current behaviour is kept: moved, reported
    serving = registry.async_get_entity_id(Platform.SENSOR, DOMAIN, UUID_TEMP)
    assert serving is not None
    assert serving != "sensor.living_room_temperature"  # the old id belongs to the fan record

    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    entries = set((review.translation_placeholders or {})["not_continued"].split(", "))
    row = next(item for item in entries if item.startswith("fan.living_room_temperature: domain_change"))
    assert f"served by {serving}" in row  # names the entity that now answers
    assert "history" in row  # and says the new one starts without it
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5_dr2026_10", "upstream_v4_oldwrite"], indirect=True)
async def test_the_storage_shape_variants_adopt_end_to_end(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The card's open question, answered by running it: both storage-shape variants adopt cleanly.

    ``legacy_v5_dr2026_10`` stores the device registry at 1.12 so core's
    one-config-entry-per-device migration runs on boot **before** the
    takeover; ``upstream_v4_oldwrite`` stores config entries at 1.1, where
    core adds ``unique_id: null`` on load. Both then walk the whole chain:
    real flow, adopting boot, review left behind.
    """
    await boot(legacy_storage)
    stored = hass.config_entries.async_entries(LEGACY_DOMAIN)
    assert len(stored) == 1
    legacy_id = stored[0].entry_id
    entry = await _confirm_takeover(hass, loxone_harness, legacy_id)
    registry = er.async_get(hass)
    assert er.async_entries_for_config_entry(registry, legacy_id)

    await _load(hass, entry)

    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    left = [
        item.entity_id
        for item in er.async_entries_for_config_entry(registry, legacy_id)
        if item.platform == LEGACY_DOMAIN
    ]
    assert left == []  # nothing stayed behind
    assert (DOMAIN, f"takeover_review_{entry.entry_id}") in ir.async_get(hass).issues
    snapshot = await async_load_snapshot(hass, legacy_id)
    assert snapshot is not None
    assert snapshot["entities"]
    assert snapshot["devices"]
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["upstream_v4"], indirect=True)
async def test_the_review_names_what_the_takeover_dropped(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """v4's stored options lost four keys on the way in; the review names them (storage-layout.md §1)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-upstream-v4")
    await _load(hass, entry)

    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    placeholders = review.translation_placeholders or {}
    assert placeholders["dropped_options"] == DROPPED_V4_OPTIONS
    # the bare intercom output: the fake's Intercom is a V1, which builds no
    # output entity at all - no plan row claims the moved record (§3a).
    assert set((review.translation_placeholders or {})["not_continued"].split(", ")) == V5_NOT_CONTINUED | {
        f"{INTERCOM_OUTPUT_ENTITY}: no_plan_row",
    }


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_text_sensor_duplicate_is_reported_not_continued(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The legacy ``TextInput`` sensor and our ``text`` entity coexist; the old record is named (§3a)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    er.async_get(hass).async_get_or_create(
        Platform.SENSOR,
        LEGACY_DOMAIN,
        TEXT_INPUT_UID,
        config_entry=hass.config_entries.async_get_entry("legacy-v5"),
        suggested_object_id="display_text",
        original_name="Display Text",
    )
    await _load(hass, entry)

    registry = er.async_get(hass)
    moved = registry.async_get("sensor.display_text")
    assert moved is not None
    assert moved.platform == DOMAIN
    assert moved.config_entry_id == entry.entry_id
    assert registry.async_get_entity_id(Platform.TEXT, DOMAIN, TEXT_INPUT_UID) is not None
    reasons = dict(item.split(": ", 1) for item in entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_NOT_CONTINUED])
    assert reasons["sensor.display_text"] == "text_sensor_duplicate"
    assert set(reasons) == {item.split(": ", 1)[0] for item in V5_NOT_CONTINUED} | {"sensor.display_text"}


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_fresh_entity_duplicate_loses_to_the_moved_record(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A fresh install's entity for the same uuid is removed; the moved record keeps its entity_id (K-50)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    registry = er.async_get(hass)
    fresh = registry.async_get_or_create(
        Platform.LIGHT,
        DOMAIN,
        UUID_DIMMER1,
        config_entry=entry,
        suggested_object_id="fresh_dimmer",
        original_name="Fresh Dimmer",
    )
    await _load(hass, entry)
    await flush_registry_cleanup(hass)

    assert registry.async_get(fresh.entity_id) is None  # the fresh registration is gone
    moved = registry.async_get("light.dimmer_1")
    assert moved is not None
    assert moved.platform == DOMAIN
    assert moved.config_entry_id == entry.entry_id
    assert moved.unique_id == UUID_DIMMER1
    assert hass.states.get("light.dimmer_1") is not None
    # the removal is named, never silent (§4): history key and review placeholder
    record = _takeover_data(entry)
    assert record[TAKEOVER_KEY_COLLISIONS] == [
        f"{fresh.entity_id}: removed, the taken-over record continued in its place"
    ]
    assert record[TAKEOVER_KEY_NOT_MOVED] == []
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert fresh.entity_id in (review.translation_placeholders or {})["not_moved"]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_fresh_device_duplicate_loses_to_the_moved_device(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A fresh device under the same identifier dies: entities re-point, the legacy device keeps its id (K-12)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    dev_reg = dr.async_get(hass)
    fresh = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, UUID_CONTACT)}, name="Fresh Window"
    )
    orphan = er.async_get(hass).async_get_or_create(
        Platform.CAMERA,
        DOMAIN,
        "fresh-device-orphan",
        config_entry=entry,
        device_id=fresh.id,
        suggested_object_id="orphan_forecast",
    )
    await _load(hass, entry)
    await flush_registry_cleanup(hass)

    assert dev_reg.async_get(fresh.id) is None  # the fresh device was removed
    moved = dr.async_get(hass).async_get("dev-contact")
    assert moved is not None
    assert moved.config_entry_id == entry.entry_id
    assert moved.identifiers == {(DOMAIN, UUID_CONTACT)}
    assert _entity(er.async_get(hass), orphan.entity_id).device_id == "dev-contact"  # re-pointed
    # the legacy device's own records still ride it after all of this
    assert _entity(er.async_get(hass), "binary_sensor.office_window").device_id == "dev-contact"
    # and the death of the fresh device is a named finding, not silence (§4)
    record = _takeover_data(entry)
    assert record[TAKEOVER_KEY_COLLISIONS] == [
        f"{UUID_CONTACT}: fresh device removed, the taken-over device continued in its place"
    ]
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert UUID_CONTACT in (review.translation_placeholders or {})["not_moved"]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_unique_id_held_by_a_third_entry_blocks_the_whole_adoption(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A second Miniserver on a copied project: verbatim ids cannot serve both, so nothing moves.

    The platform would take the record over on setup (core's
    ``async_get_or_create`` rewrites ``config_entry_id`` for the entry that
    registers the unique id last), so a per-record refusal is not enough -
    the whole adoption stops and says which id conflicts.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    other = MockConfigEntry(domain=DOMAIN, entry_id="other-server", unique_id="504F94000002")
    other.add_to_hass(hass)  # never set up: it only has to own the colliding record
    registry = er.async_get(hass)
    foreign = registry.async_get_or_create(
        Platform.LIGHT, DOMAIN, UUID_DIMMER1, config_entry=other, suggested_object_id="other_dimmer"
    )
    # a real project's uuid carries the address of the box it was created on
    hardware_uid = "1b2c3d4e-0001-0002-ffff504f94abcdef"
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    registry.async_get_or_create(Platform.LIGHT, LEGACY_DOMAIN, hardware_uid, config_entry=legacy)
    registry.async_get_or_create(Platform.LIGHT, DOMAIN, hardware_uid, config_entry=other)

    await entry.async_setup_locked(hass)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR  # a blocking conflict aborts the setup
    survivor = registry.async_get(foreign.entity_id)
    assert survivor is not None
    assert survivor.config_entry_id == "other-server"  # its owner after the attempt: untouched
    stuck = _entity(registry, "light.dimmer_1")
    assert stuck.platform == LEGACY_DOMAIN  # nothing moved at all
    assert stuck.config_entry_id == "legacy-v5"
    assert _device(hass, "dev-dimmer").config_entry_id == "legacy-v5"
    assert (
        dr.async_get(hass).async_get_device_by_identifier((DOMAIN, UUID_DIMMER1), config_entry_id=entry.entry_id)
        is None
    )  # and no duplicate device appeared for the new entry
    conflict = ir.async_get(hass).issues[(DOMAIN, f"takeover_conflict_{entry.entry_id}")]
    assert conflict.config_entry_id == entry.entry_id
    named = (conflict.translation_placeholders or {})["unique_id"]
    assert UUID_DIMMER1 in named
    assert "1b2c3d4e-0001-0002-ffff…" in named  # the address stays out of a text every user can list (SI-14)
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_PENDING  # retries once resolved


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_fresh_device_with_children_refuses_the_collision(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Removing the fresh device would take its children down: the collision is refused and named instead."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    dev_reg = dr.async_get(hass)
    fresh = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, UUID_CONTACT)}, name="Fresh Window"
    )
    child = dev_reg.async_get_or_create_child(
        config_entry_id=entry.entry_id, parent_device_id=fresh.id, identifiers={(DOMAIN, "fresh-part")}
    )

    await _load(hass, entry)
    await flush_registry_cleanup(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert dr.async_get(hass).async_get(fresh.id) is not None  # nobody was cascade-deleted
    assert dr.async_get(hass).async_get(child.id) is not None
    stuck = _device(hass, "dev-contact")
    assert stuck.config_entry_id == "legacy-v5"  # the taken-over device stays rather than evict them
    record = _takeover_data(entry)
    assert f"{UUID_CONTACT}: the colliding fresh device has child devices" in record[TAKEOVER_KEY_NOT_MOVED]
    assert record[TAKEOVER_KEY_COLLISIONS] == []


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_enabled_legacy_entry_blocks_and_a_reload_finishes(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Re-enabled by hand, even before it loads, nothing moves; disable it again and a reload completes.

    The guard reads ``disabled_by``, not the load state (review 4): on boot
    both entries are enabled and the order in which Home Assistant sets them
    up is not ours to control, so waiting for ``LOADED`` would let the
    adoption race the legacy setup and duplicate every entity as ``…_2``.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    legacy = hass.config_entries.async_get_entry("legacy-v5")
    # Enabled again but *not* loaded: exactly the early-boot window the
    # state-based guard raced.
    object.__setattr__(legacy, "disabled_by", None)

    await entry.async_setup_locked(hass)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR  # the blocked guard aborts the setup

    blocked = ir.async_get(hass).issues[(DOMAIN, f"takeover_blocked_{entry.entry_id}")]
    assert blocked.config_entry_id == entry.entry_id
    assert blocked.translation_key == "takeover_blocked"  # the translated exception, not a raw string
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_PENDING
    registry = er.async_get(hass)
    assert _entity(registry, "light.dimmer_1").platform == LEGACY_DOMAIN  # nothing moved
    assert _entity(registry, "light.dimmer_1").config_entry_id == "legacy-v5"
    # and no fresh duplicate of the taken-over record exists (the "_2" case)
    assert registry.async_get_entity_id(Platform.LIGHT, DOMAIN, UUID_DIMMER1) is None

    object.__setattr__(legacy, "disabled_by", ConfigEntryDisabler.USER)  # disabled again
    await entry.async_setup_locked(hass)  # the next boot: past the guard now, it adopts for real
    await hass.async_block_till_done()
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE  # the retry adopted
    assert (DOMAIN, f"takeover_blocked_{entry.entry_id}") not in ir.async_get(hass).issues  # stale repair gone
    moved = _entity(registry, "light.dimmer_1")
    assert moved.platform == DOMAIN
    assert moved.config_entry_id == entry.entry_id
    await flush_registry_cleanup(hass)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_devices_that_cannot_move_stay_and_are_reported(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A child device under the legacy device: the refusal is reported, not a failed setup (card step 3)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    dev_reg = dr.async_get(hass)
    dev_reg.async_get_or_create_child(
        config_entry_id="legacy-v5",
        parent_device_id="dev-dimmer",
        identifiers={(LEGACY_DOMAIN, "dimmer-1-part")},
    )
    await _load(hass, entry)
    await flush_registry_cleanup(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    dev_reg = dr.async_get(hass)
    stuck_parent = _device(hass, "dev-dimmer")
    assert stuck_parent.config_entry_id == "legacy-v5"  # a device with children: never moved
    assert stuck_parent.identifiers == {(LEGACY_DOMAIN, UUID_DIMMER1)}
    assert _device(hass, "dev-dimmer-2").config_entry_id == entry.entry_id  # its siblings move regardless
    assert _device(hass, "dev-temp").config_entry_id == entry.entry_id
    # a stuck device keeps its entities (review 3): moving them off the staying
    # device would orphan its area, name_by_user, labels and device automations
    stuck_entity = _entity(er.async_get(hass), "light.dimmer_1")
    assert stuck_entity.platform == LEGACY_DOMAIN
    assert stuck_entity.config_entry_id == "legacy-v5"
    assert stuck_entity.device_id == "dev-dimmer"  # it never left its device
    # a takeover_finish inviting removal of the old entry would delete what
    # still sits under it: it exists only when nothing is left there (review 5)
    assert (DOMAIN, f"takeover_finish_{entry.entry_id}") not in ir.async_get(hass).issues
    # the uuid is still served, under a new entity_id the review's refusals explain
    served = er.async_get(hass).async_get_entity_id(Platform.LIGHT, DOMAIN, UUID_DIMMER1)
    assert served is not None
    assert served != "light.dimmer_1"
    # entities whose devices DO move still move
    assert _entity(er.async_get(hass), "sensor.living_room_temperature").platform == DOMAIN
    # the refusal is reported in the current state and the review, not swallowed
    record = _takeover_data(entry)
    assert record[TAKEOVER_KEY_NOT_MOVED] == [
        f"{UUID_DIMMER1}: device has child devices",
        f"light.dimmer_1: its device {UUID_DIMMER1} does not move (device has child devices)",
    ]
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert record[TAKEOVER_KEY_NOT_MOVED][0] in (review.translation_placeholders or {})["not_moved"]


@pytest.mark.parametrize("legacy_storage", [("legacy_v5", True)], indirect=True)
async def test_legacy_yaml_raises_its_repair(  # noqa: PLR0913 - six pytest fixtures travel together
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    loxone_harness: MiniserverHarness,
) -> None:
    """A ``platform: loxone`` block in the YAML: adoption scans it read-only and raises its repair."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    (tmp_path / "configuration.yaml").write_text("sensor:\n  - platform: loxone\n    name: custom\n", encoding="utf-8")
    monkeypatch.setattr(hass.config, "config_dir", str(tmp_path))
    await _load(hass, entry)

    issue = ir.async_get(hass).issues[(DOMAIN, f"yaml_config_present_{entry.entry_id}")]
    assert issue.config_entry_id == entry.entry_id
    assert not issue.is_fixable
    assert (issue.translation_placeholders or {})["legacy_domain"] == LEGACY_DOMAIN
    # the YAML entity itself is left exactly where the owner's file put it
    yaml_sensor = _entity(er.async_get(hass), YAML_ENTITY_ID)
    assert yaml_sensor.platform == LEGACY_DOMAIN
    assert yaml_sensor.config_entry_id is None


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_dropped_auth_failed_issue_goes_away(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """The legacy ``auth_failed`` repair is cleared by name; every other legacy issue stays (§4)."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    ir.async_create_issue(
        hass,
        LEGACY_DOMAIN,
        "auth_failed",
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key="auth_failed",
    )
    ir.async_create_issue(
        hass,
        LEGACY_DOMAIN,
        "some_other_repair",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="some_other_repair",
    )
    await _load(hass, entry)

    issues = ir.async_get(hass).issues
    assert (LEGACY_DOMAIN, "auth_failed") not in issues
    assert (LEGACY_DOMAIN, "some_other_repair") in issues


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_room_derived_areas_are_seeded(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A device whose area name opens its device name is seeded machine-placed; every other device is not (§1.4 [I])."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")

    areas = ar.async_get(hass)
    office = areas.async_create("Office")  # "Office Window" opens with it -> the legacy room-derived name
    living = areas.async_create("Living Room")  # "Living Room Temperature" likewise
    other = areas.async_create("Attic")  # no device name opens with it
    dev_reg = dr.async_get(hass)
    dev_reg.async_update_device("dev-contact", area_id=office.id)
    dev_reg.async_update_device("dev-temp", area_id=living.id)
    dev_reg.async_update_device("dev-dimmer", area_id=other.id)
    dev_reg.async_update_device("dev-dimmer-2", area_id=other.id)  # owner-placed, and no area matches it
    dev_reg.async_update_device("dev-intercom", area_id=other.id)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_CREATE_AREAS: False}
    )  # the room pass creates nothing in this test
    await _load(hass, entry)

    stored = hass_storage[area_store_key(entry.entry_id)]["data"]["applied"]
    assert {"dev-contact", "dev-temp"} <= set(stored)  # room-derived devices are seeded
    assert stored["dev-contact"] == office.id
    assert stored["dev-temp"] == living.id  # the moved, room-named devices are seeded
    # Seeding-if-broken would also record owner-placed taken-over devices and
    # re-claim their area on every boot; the room pass never moves them because
    # they already have an area, so they must stay out of the record.
    assert "dev-dimmer" not in stored, "owner-placed device must not be recorded"
    # the owner-placed devices keep their area and enter no record: the seeding
    # never adopts them and the room pass never moves them (they have an area).
    assert _device(hass, "dev-dimmer").area_id == other.id
    assert _device(hass, "dev-dimmer-2").area_id == other.id


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_crash_between_adopt_and_finish_recovers(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """A move that dies mid-run: the snapshot survives, the next boot completes the job and cannot overwrite it."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")

    real_move = er.EntityRegistry.__dict__["async_update_entity_platform"]
    registry = er.async_get(hass)
    calls = 0

    def crash_on_third(entity_id: str, new_platform: str, **kwargs: Any) -> Any:
        # the patch replaces the class attribute, so *self* arrives through the
        # registry the test resolved, not through bound-argument rewriting
        nonlocal calls
        calls += 1
        if calls == 3:
            msg = "injected: the process dies mid-adoption"
            raise HomeAssistantError(msg)
        return real_move(registry, entity_id, new_platform, **kwargs)

    with patch.object(er.EntityRegistry, "async_update_entity_platform", side_effect=crash_on_third):
        await entry.async_setup_locked(hass)
        await hass.async_block_till_done()
    registry = er.async_get(hass)
    moved_early = [
        i for i in registry.entities.values() if i.platform == DOMAIN and i.config_entry_id == entry.entry_id
    ]
    assert 0 < len(moved_early) < 11  # partial: some entities moved, the run died at the next one
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_PENDING

    # the snapshot of the half-finished run is still the *pre*-takeover shape
    snapshot = await async_load_snapshot(hass, "legacy-v5")
    assert snapshot is not None
    assert {item["entity_id"] for item in snapshot["entities"]} == {
        item["entity_id"] for item in legacy_storage["core.entity_registry"]["data"]["entities"]
    }
    assert all(item["platform"] == LEGACY_DOMAIN for item in snapshot["entities"])

    await entry.async_setup_locked(hass)  # the manager refuses a retry from SETUP_ERROR; the entry itself does not
    await hass.async_block_till_done()  # no patch: the second boot moves the rest
    assert entry.state is ConfigEntryState.LOADED
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_DONE
    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED
    for entity_id in (item["entity_id"] for item in legacy_storage["core.entity_registry"]["data"]["entities"]):
        assert _entity(registry, entity_id).platform == DOMAIN, entity_id
    # a snapshot a buggy second boot would have rewritten now holds the
    # half-moved registry; it still shows every record under the legacy platform
    after = await async_load_snapshot(hass, "legacy-v5")
    assert after == snapshot


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_first_report_itself_opens_the_review_before_any_scan(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Finding L3: a report that lists records opens the review itself - it does not wait for C.5's scanner.

    Between the finish pass (which closes the phase to ``done``) and the
    setup-end refresh that hands the review to the scanner, the K-17 cleanup
    gate is held shut only by the review issue existing. So when this report
    is the first one and it has lines, it creates the issue on the spot; the
    test rewinds the house to exactly that moment and runs the pass directly,
    with no scanner run in between.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    record = {
        **_takeover_data(entry),
        TAKEOVER_KEY_PHASE: TAKEOVER_PHASE_ADOPTED,
        TAKEOVER_KEY_NOT_CONTINUED: [],
    }
    hass.config_entries.async_update_entry(entry, data={**entry.data, TAKEOVER_DATA_KEY: record})
    ir.async_delete_issue(hass, DOMAIN, f"takeover_review_{entry.entry_id}")

    await async_finish_after_platforms(hass, entry, entry.runtime_data.plan)

    review_key = (DOMAIN, f"takeover_review_{entry.entry_id}")
    assert review_key in ir.async_get(hass).issues  # opened by the report, not by a later scan
    review = ir.async_get(hass).issues[review_key]
    assert "intercom_mute" in (review.translation_placeholders or {})["not_continued"]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_corrupt_snapshot_finishes_best_effort_not_as_a_failed_setup(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Garbage in the snapshot must not fail the setup: moves survive, phase stays adopted, no review."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    # adoption never rewrites the snapshot, so a hand-damaged one is what the
    # finish step has to survive - a str where a record belongs
    store: Store[Any] = Store(hass, SNAPSHOT_VERSION, snapshot_key("legacy-v5"))
    await store.async_save({"entities": ["not a record"], "devices": []})

    await _load(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert _takeover_data(entry)[TAKEOVER_KEY_PHASE] == TAKEOVER_PHASE_ADOPTED  # retried next boot
    moved = _entity(er.async_get(hass), "light.dimmer_1")
    assert moved.platform == DOMAIN  # the moves themselves are committed registry state
    # the review the adoption itself created stays at its pre-finish content:
    # not_continued is computed from the snapshot, and the finish never completed
    review = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert (review.translation_placeholders or {})["not_continued"] == "none"


@pytest.mark.parametrize("legacy_storage", ["two_miniservers"], indirect=True)
async def test_a_second_legacy_entry_is_left_alone(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Taking one Miniserver over never touches the other serial's entry, records or state (R8 §2.3)."""
    await boot(legacy_storage)
    two_before_e = {
        item["entity_id"]: _without(item, "modified_at")
        for item in legacy_storage["core.entity_registry"]["data"]["entities"]
        if item["config_entry_id"] == "legacy-v5-two"
    }
    two_before_d = {
        item["id"]: _without(item, "modified_at")
        for item in legacy_storage["core.device_registry"]["data"]["devices"]
        if item["config_entry_id"] == "legacy-v5-two"
    }
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)

    two = _entry_of(hass, "legacy-v5-two")
    assert two.state is ConfigEntryState.NOT_LOADED
    assert two.disabled_by is None  # only the taken-over entry is disabled
    registry = er.async_get(hass)
    for entity_id, frozen in two_before_e.items():
        item = registry.async_get(entity_id)
        assert item is not None, entity_id
        assert item.config_entry_id == "legacy-v5-two", entity_id
        assert _without(_fragment(item), "modified_at") == frozen, entity_id
    for device_id, frozen in two_before_d.items():
        assert _without(_fragment(_device(hass, device_id)), "modified_at") == frozen, device_id


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_refused_records_stay_across_a_second_boot(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Finding 4 (WP-C.3 review r2): refused records are **not** retried automatically.

    The adoption runs once: a device with children that stayed behind stays,
    its entity keeps being served by the fresh record of the new entry, and
    the review's refusal list is what the owner acts on (removing the legacy
    entry removes the stuck records with it). This test pins that behaviour,
    which the review text now states as such; the next test pins the text.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    dr.async_get(hass).async_get_or_create_child(
        config_entry_id="legacy-v5",
        parent_device_id="dev-dimmer",
        identifiers={(LEGACY_DOMAIN, "dimmer-1-part")},
    )
    await _load(hass, entry)
    refusals = _takeover_data(entry)[TAKEOVER_KEY_NOT_MOVED]
    assert refusals  # the refusal of ``test_devices_that_cannot_move_stay_and_are_reported``

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    stuck_parent = _device(hass, "dev-dimmer")
    assert stuck_parent.config_entry_id == "legacy-v5"  # still not moved: no second attempt
    stuck_entity = _entity(er.async_get(hass), "light.dimmer_1")
    assert stuck_entity.platform == LEGACY_DOMAIN
    assert stuck_entity.config_entry_id == "legacy-v5"
    assert _takeover_data(entry)[TAKEOVER_KEY_NOT_MOVED] == refusals  # the same list, not a shrinking one
    # the control keeps being served by the fresh record, and nothing invites
    # removing the legacy entry while records still live under it
    assert er.async_get(hass).async_get_entity_id(Platform.LIGHT, DOMAIN, UUID_DIMMER1) is not None
    assert (DOMAIN, f"takeover_finish_{entry.entry_id}") not in ir.async_get(hass).issues


def test_the_review_never_promises_a_retry_of_refusals() -> None:
    """Finding 4 (WP-C.3 review r2) text half: the review promises nothing that never runs.

    The old text said "keep that entry until this list is empty", implying a
    retry that never happens (the adoption stops at phase ``done``). WP-CI.3
    deleted the whole dead top-level ``description`` it sat in (the review is
    fixable and the repairs frontend renders only the fix-flow step body,
    ``ha-config-repairs.ts:136``); review round 1 M2 moved the true half
    ("these are not retried automatically") into that body. So the review
    now owes both halves at once: the promise that never runs must not
    appear in any text that ships, and the body must state plainly that the
    stranded records are not retried (WP-CI.3 review L2).
    """
    issue = json.loads(
        (Path(__file__).resolve().parents[2] / "custom/strings/en/takeover.json").read_text(encoding="utf-8")
    )["issues"]["takeover_review"]
    assert "keep that entry until this list is empty" not in json.dumps(issue)
    assert "description" not in issue  # the dead body is gone (WP-CI.3)
    step = issue["fix_flow"]["step"]["takeover_review"]["description"]
    assert "these are not retried automatically" in step  # the true half (review L2)


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_adopted_review_placeholder_is_fixable_with_the_entry_in_data(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """WP-CI.3: the review C.3 (re)creates is the fixable one the strings describe.

    ``takeover_review`` has no top-level ``description`` (hassfest group
    ``fixable``: the fix-flow step is the body), so an issue created
    ``is_fixable=False`` would show the owner a title and nothing else, and
    its fix flow would never be reachable - the flow also reads the entry
    from ``data``, which the old creator left empty.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    placeholders = {"findings": "x", "dropped_options": "none", "dropped_groups": "none"}
    _replace_review_issue(hass, cast("LoxoneConfigEntry", entry), dict(placeholders))
    issue = ir.async_get(hass).issues[(DOMAIN, f"takeover_review_{entry.entry_id}")]
    assert issue.is_fixable
    assert issue.data == {ISSUE_DATA_ENTRY_ID: entry.entry_id}
    assert issue.translation_placeholders == placeholders


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_adoption_leaves_the_finish_card_to_the_c4_refresh(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Q2 (WP-CI.3 review M1): the adoption opens **no** ``takeover_finish`` of its own.

    The adoption writes its review immediately above, so the review always
    stands here, and owner decision Q2 forbids a finish card while it does:
    finishing removes the legacy entry, the rollback anchor, over an unread
    report. The card belongs to C.4's end-of-setup refresh alone, which
    gates it on the review (``test_adopt``/``test_finish`` show it appear
    only after the review closes). Silencing just that refresh simulates
    the ``LoxoneError`` window between phase ``done`` and the refresh:
    before WP-CI.3 review M1 the adoption's own creator left a working
    Finish button standing there; now there is nothing to press.
    """

    async def _silent_refresh(hass_arg: HomeAssistant, entry_arg: LoxoneConfigEntry) -> None:
        return None

    monkeypatch.setattr(takeover_issues, "async_refresh_takeover_issues", _silent_refresh)
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    await _load(hass, entry)
    issues = ir.async_get(hass).issues
    assert (DOMAIN, f"takeover_review_{entry.entry_id}") in issues  # the unread report
    assert (DOMAIN, f"takeover_finish_{entry.entry_id}") not in issues
