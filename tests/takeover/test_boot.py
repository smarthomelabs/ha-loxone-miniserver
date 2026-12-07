"""Every takeover fixture boots through core's own loading code (WP-C.1).

``hass_storage`` + ``load_registries=False`` + a boot (see ``conftest``); the
registries load through Home Assistant's real load and migration paths, and
the reader classifies each variant as the spec and R8 §2.3 say it must.
Counts are pinned so a silently dropped record - which core logs and skips -
fails here instead of in C.3.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.compat.takeover.legacy import (
    LEGACY_DOMAIN,
    Variant,
    read_legacy_entries,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from tests.takeover import customise
from tests.takeover.conftest import EXPECTED, VARIANTS

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

pytestmark = pytest.mark.parametrize("load_registries", [False])


@pytest.mark.parametrize("variant_case", VARIANTS, indirect=True)
async def test_fixture_boots_and_the_reader_classifies_it(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    caplog: pytest.LogCaptureFixture,
    hass: HomeAssistant,
    variant_case: tuple[str, dict[str, Any], dict[str, Any]],
) -> None:
    """Each variant loads whole: right counts, right variant, state NOT_LOADED, no warnings."""
    _variant, storage, expected = variant_case
    await boot(storage)
    entries = read_legacy_entries(hass)
    assert len(entries) == expected["entries"]
    assert [entry.variant for entry in entries] == [Variant(expected["variant"])] * len(entries)
    assert [entry.state for entry in entries] == [ConfigEntryState.NOT_LOADED] * len(entries)
    assert (
        sum(len(er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)) for entry in entries)
        == expected["entities"]
    )
    assert (
        sum(len(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)) for entry in entries)
        == expected["devices"]
    )
    # a boot always logs DEBUG chatter (store, restore-state); a *warning* means
    # core skipped or rewrote a record the fixture did not ask it to.
    assert [record.message for record in caplog.get_records("call") if record.levelno >= logging.WARNING] == []


@pytest.mark.parametrize("legacy_storage", ["legacy_v5_dr2026_10"], indirect=True)
async def test_the_migration_variant_is_migrated_by_core(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    caplog: pytest.LogCaptureFixture,
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """Core migrated the 1.12 file to one config entry per device - proven, not assumed.

    The WP card requires asserting the migration ran, not just that the
    variant boots (review 4). Both witnesses belong to the version-3 migration
    alone: its log line (``core:homeassistant/helpers/storage.py``, ``"Migrating
    %s storage from %s.%s to %s.%s"``) and the singular ownership it writes -
    every device ends with ``config_entry_id`` set (1.12 stored only the plural
    ``config_entries`` list), including the deleted device the file carries.
    """
    await boot(legacy_storage)
    assert "Migrating core.device_registry storage from 1.12 to 3.4" in [
        record.message for record in caplog.get_records("call")
    ]
    entry_id = read_legacy_entries(hass)[0].entry_id
    dev_reg = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(dev_reg, entry_id)
    assert len(devices) == int(EXPECTED["legacy_v5_dr2026_10"]["devices"])
    assert {device.config_entry_id for device in devices} == {entry_id}
    deleted = [
        device
        for device in dev_reg._deleted_devices.values()  # noqa: SLF001 - the public property is deprecated (report_usage raises in tests, removal 2027.9); the container is the current view
        if device.id == "deleted-legacy"
    ]
    assert [device.config_entry_id for device in deleted] == [entry_id]


@pytest.mark.parametrize("variant_case", VARIANTS, indirect=True)
async def test_every_fixture_keeps_a_foreign_device_identifier(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    variant_case: tuple[str, dict[str, Any], dict[str, Any]],
) -> None:
    """Each variant carries, per legacy entry, a device whose identifier is not ``loxone``-namespaced.

    C.4's rollback must not touch it; it loads verbatim here
    (``storage-layout.md`` §2: foreign identifiers are kept).
    """
    _, storage, _ = variant_case
    await boot(storage)
    for entry_id in {entry.entry_id for entry in read_legacy_entries(hass)}:
        foreign = [
            device
            for device in dr.async_entries_for_config_entry(dr.async_get(hass), entry_id)
            if all(domain != LEGACY_DOMAIN for domain, _ in device.identifiers)
        ]
        assert len(foreign) == 1, entry_id


#: The per-variant shape facts the WP card names, checked on the built files.
#: Values: option keys that must be on disk (in ``options``, or ``data`` for
#: the ``data:``-prefixed set), and whether the ``unique_id`` key is present.
SHAPE_CASES = [
    pytest.param(
        "upstream_v4",
        {
            # carried keys and dropped keys, both, so C.2 has them to tell apart (§1)
            "options": {
                "generate_lightcontroller_subcontrols",
                "generate_scenes",
                "alarm_code_format",
                "generate_groups",
                "generate_scenes_delay",
                "hvac_auto_mode",
                "verify_ssl",
            },
            "data": set(),  # R8 SS6: the upstream_v4 row says unique_id: null, at 1.5
            "has_unique_id_key": True,
        },
        id="upstream_v4-carried-and-dropped-options-unique-id-null",
    ),
    pytest.param(
        "upstream_v4_oldwrite",
        {
            "options": {
                "generate_lightcontroller_subcontrols",
                "generate_scenes",
                "alarm_code_format",
                "generate_groups",
                "generate_scenes_delay",
                "hvac_auto_mode",
                "verify_ssl",
            },
            "data": set(),
            "has_unique_id_key": False,  # key absent, not null (very old write, §1)
        },
        id="upstream_v4_oldwrite-unique-id-key-absent",
    ),
    pytest.param(
        "legacy_v5",
        {
            "options": {"generate_scenes", "alarm_code_format"},
            # credentials plus the four integration-owned token keys (placeholders, §1)
            "data": {
                "host",
                "port",
                "username",
                "password",
                "verify_ssl",
                "token",
                "hash_alg",
                "valid_until",
                "unsecure_password",
            },
            "has_unique_id_key": True,
        },
        id="legacy_v5-token-keys-in-data",
    ),
    pytest.param(
        "smartmacherei",
        {
            "options": {"udp_port", "auto_configure_udp"},  # R8 §2.3 markers
            "data": set(),
            "has_unique_id_key": True,
        },
        id="smartmacherei-udp-option-markers",
    ),
]


@pytest.mark.parametrize(("legacy_storage", "shapes"), SHAPE_CASES, indirect=["legacy_storage"])
def test_built_shapes_round_trip_through_the_reader(legacy_storage: dict[str, Any], shapes: dict[str, Any]) -> None:
    """The shapes the card names are in the built files, key by key, before any boot.

    Both the carried and the dropped option keys and the smartmacherei
    markers (``storage-layout.md`` §1, R8 §2.3); a v4 entry whose
    ``unique_id`` key is **absent**, not null (§1); the v5 token keys, which
    the reader must not surface; the hub device with the legacy identifier
    shape (model ``Miniserver``, identifier value = serial, §2); the
    window-contact parts and the notifications sensor (§3) with a boot
    assertion below.
    """
    (entry,) = legacy_storage["core.config_entries"]["data"]["entries"]
    devices = legacy_storage["core.device_registry"]["data"]["devices"]
    hub = next(device for device in devices if device["model"] == "Miniserver")
    assert shapes["options"] <= set(entry["options"])
    # exact, not a subset check: the v4 and smartmacherei rows state data == {}
    # (storage-layout.md SS1), and the v5 row names its full key set; a subset
    # comparison passes for any superset and is vacuous against the empty cases.
    assert set(entry["data"]) == shapes["data"]
    assert ("unique_id" in entry) is shapes["has_unique_id_key"]
    assert hub["identifiers"] == [[LEGACY_DOMAIN, "504F94000001"]]


@pytest.mark.parametrize("legacy_storage", ["legacy_v5", "upstream_v4"], indirect=True)
async def test_window_contacts_and_notifications_sensor_round_trip(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """Window-contact entities and the notifications sensor survive the load verbatim.

    The frozen ``<contact uuid>-window`` / ``-lock`` / ``-state`` shapes and
    the ``<state uuid>`` notifications sensor of ``storage-layout.md`` §3; the
    card requires both in the built fixtures and asserts they round-trip.
    """
    await boot(legacy_storage)
    ent_reg = er.async_get(hass)
    unique_ids = {
        entity.unique_id for entity in er.async_entries_for_config_entry(ent_reg, read_legacy_entries(hass)[0].entry_id)
    }
    assert {
        "00000000-0000-0000-000000000000a611-window",
        "00000000-0000-0000-000000000000a611-lock",
        "00000000-0000-0000-000000000000a611-state",
    } <= unique_ids
    assert "00000000-0000-0000-0000000000000304" in unique_ids
    contact = ent_reg.async_get("binary_sensor.office_window")
    assert contact is not None
    assert contact.device_class == "window"


@pytest.mark.parametrize("legacy_storage", [("legacy_v5", True)], indirect=True)
def test_customise_is_idempotent(legacy_storage: dict[str, Any]) -> None:
    """Applying the customisation a second time changes nothing."""
    from tests.takeover.conftest import load_variant

    storage = load_variant("legacy_v5")
    context = {
        "core.entity_registry": storage["core.entity_registry"],
        "core.device_registry": storage["core.device_registry"],
    }
    customise.customise(context)
    devices_once = json.dumps(context["core.device_registry"], sort_keys=True)
    entities_once = json.dumps(context["core.entity_registry"], sort_keys=True)
    customise.customise(context)
    assert json.dumps(context["core.entity_registry"], sort_keys=True) == entities_once
    assert json.dumps(context["core.device_registry"], sort_keys=True) == devices_once
    # and the customised fixture the fixture loader produced matches too
    assert json.dumps(legacy_storage["core.entity_registry"], sort_keys=True) == entities_once


@pytest.mark.parametrize("legacy_storage", [("legacy_v5", True)], indirect=True)
async def test_every_customised_field_survives_the_boot(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
) -> None:
    """After a boot every customisation is on the live registry, field for field.

    These are the records the takeover (C.2-C.7) must hand back untouched: a
    renamed entity_id, a user-disabled entity, a hidden entity with labels,
    aliases, an entity area, a device area and ``name_by_user``, the voice
    exposure option, a unit override and the YAML sensor without a config
    entry (R8 §6 "customised").
    """
    await boot(legacy_storage)
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)

    renamed = ent_reg.async_get(customise.RENAMED_ENTITY_ID)
    assert renamed is not None
    assert renamed.name == customise.RENAMED_ENTITY_NAME
    assert set(renamed.aliases) == set(customise.ENTITY_ALIASES)
    assert renamed.area_id == customise.ENTITY_AREA_ID

    disabled = ent_reg.async_get(customise.DISABLED_ENTITY_ID)
    assert disabled is not None
    assert disabled.disabled_by == er.RegistryEntryDisabler.USER

    hidden = ent_reg.async_get(customise.HIDDEN_ENTITY_ID)
    assert hidden is not None
    assert hidden.hidden_by == er.RegistryEntryHider.USER
    assert set(hidden.labels) == set(customise.ENTITY_LABELS)

    overridden = ent_reg.async_get(customise.OVERRIDDEN_ENTITY_ID)
    assert overridden is not None
    # the shape core 2026.11 reads: a plain unit string
    # (sensor/entity.py, _custom_unit_or_undef: sensor_options[secondary_key] in VALID_UNITS)
    assert overridden.options["sensor"]["unit_of_measurement"] == customise.UNIT_OVERRIDE
    assert overridden.options["conversation"]["should_expose"] is True

    exposed = ent_reg.async_get(customise.EXPOSED_ENTITY_ID)
    assert exposed is not None
    assert exposed.options["conversation"]["should_expose"] is True

    device = next(
        candidate
        for candidate in dr.async_entries_for_config_entry(dev_reg, "legacy-v5")
        if (LEGACY_DOMAIN, customise.UUID_CONTACT) in candidate.identifiers
    )
    assert (device.area_id, device.name_by_user) == (customise.DEVICE_AREA_ID, customise.DEVICE_NAME_BY_USER)

    yaml_sensor = ent_reg.async_get(customise.YAML_ENTITY_ID)
    assert yaml_sensor is not None
    assert yaml_sensor.config_entry_id is None
    assert yaml_sensor.device_id is None
