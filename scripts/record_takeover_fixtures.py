"""Build the takeover storage fixtures by hand, from the spec (WP-C.1).

    uv run --frozen python scripts/record_takeover_fixtures.py

Why hand-built. A takeover has to read the stored shapes users have on disk;
the cards authority for those shapes is ``docs/spec/entities/storage-layout.md``
(§1 entry, §2 devices, §3 frozen unique ids, §5 redaction) - see also R8 §6
"Fixtures". The integration that wrote them is **not** installed on this
machine, its code is off-limits (clean room, WP-R §3), and its registry
entries were never created through a flow this machine can replay; per the WP
card the files are therefore assembled directly from the spec and tagged
[spec], never recorded from another project and never created through a
config-flow REST call. ``docs/decisions/C.1-takeover-fixtures.md`` carries the
full rationale.

What is produced, under ``tests/fixtures/takeover/<variant>/`` (one full
Home Assistant storage document per file, i.e. ``{"version", "minor_version",
"key", "data"}`` so the test can hand the document to ``hass_storage`` as is):

* ``core.config_entries``   version 1, minor 5   (config_entries.STORAGE_VERSION)
* ``core.entity_registry``  version 1, minor 24  (entity_registry.STORAGE_VERSION)
* ``core.device_registry``  version 3, minor 4   (device_registry.STORAGE_VERSION)

The pinned Home Assistant is 2026.11 (``uv.lock``); these are the versions its
registries write and load. There are two deliberate exceptions, both there to
run core's own migrations on a shape that only exists on disk in the old
format: ``legacy_v5_dr2026_10`` writes its device registry in the pre-3.0
shape - minor 1.12, devices carrying a ``config_entries`` **list** and a
``config_entries_subentries`` mapping - so the 2026.8 one-config-entry-per-
device rewrite runs on load (the card names that shape "the 2026.10 device-
registry format"; the 1.x format was actually current up to 2026.7 - 2026.8
already wrote 3.x - the exercise value is unchanged), and
``upstream_v4_oldwrite`` writes its config entries at minor 1.1, the only
version at which a record without the ``unique_id`` key can exist (a 1.5
file without it crashes the loader); the ``upstream_v4`` itself is the shape
R8 §6 names - 1.5 with ``unique_id`` null. Both folders document this in
``meta.json``; see the report.

Field sets: every current-version record carries exactly the fields core
writes, no more and no fewer (entity fields per
``entity_registry.RegistryEntry.as_storage_fragment``, device fields per
``device_registry.DeviceEntry.as_storage_fragment``, entry fields per
``config_entries.ConfigEntry.as_dict``), and nothing relies on a migration.
``tests/takeover/test_roundtrip.py`` boots each variant, lets core save, and
compares all three payloads with these files, allowing only the differences
core's own migrations make. R8 §6's "Fields that matter" table is covered
except where the card says otherwise; the report lists gaps.

Re-running is safe and expected when Home Assistant's storage versions bump:
the script is deterministic (fixed synthetic ids, no clock, no randomness) and
overwrites the folders it owns.

No real credentials, serials, hosts or names (AGENTS.md rule 2, and the spec's
own rule at the top of ``storage-layout.md``): uuids are the
``00000000-…-000000000001`` family (``00000001-`` for the second Miniserver),
serials are the harness fake's ``504F94000001``/``504F94000002``, hosts are
``.invalid``, passwords and tokens are fixed placeholders.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_ROOT = REPO_ROOT / "tests" / "fixtures" / "takeover"

#: Everything is stamped with this fixed instant so the output is byte-stable.
STAMP = datetime(2026, 11, 19, 12, 0, 0, tzinfo=UTC).isoformat()
STAMP_EPOCH = datetime(2026, 11, 19, 12, 0, 0, tzinfo=UTC).timestamp()

SERIAL_ONE = "504F94000001"
SERIAL_TWO = "504F94000002"

#: The uuids of the fixture house, in the family and printable shape the
#: frozen id table (``storage-layout.md`` §3) uses.
UUID_DIMMER = "00000000-0000-0000-0000000000004001"
UUID_INTERCOM = "00000000-0000-0000-0000000000007001"
UUID_CONTACT = "00000000-0000-0000-000000000000a611"
#: Stand-in for ``globalStates.notifications``; ``tests/fixtures/LoxAPP3.json``
#: has no notifications global state, so the value is invented here in the
#: same family (the frozen ``<state uuid>`` shape, §3).
UUID_NOTIFICATIONS = "00000000-0000-0000-0000000000000304"
#: A uuid with no special role: the one entity two copied projects share
#: (the ``two_miniservers`` deliberate collision).
UUID_SHARED = "00000000-0000-0000-00000000000000aa"
#: An analog information-only sensor with a temperature format (``Sensor
#: analog`` device model and the ``<uuidAction>`` temperature row, spec SS2
#: and SS3a); the target of the customise unit override, which only makes
#: sense on a convertible device class.
UUID_TEMP = "00000000-0000-0000-000000000000b001"

#: Synthetic credential stand-ins (never a real password or token, §5).
PASSWORD_PLACEHOLDER = "visualisation-placeholder"  # noqa: S105 - placeholder text, never a credential (spec SS5)
TOKEN_PLACEHOLDER = "token-placeholder"  # noqa: S105 - placeholder text, never a credential (spec SS5)


def uuid2(uuid: str) -> str:
    """Shift a fixture-family uuid onto the second Miniserver's prefix."""
    if not uuid.startswith("00000000-0000-0000-"):
        raise ValueError(f"not a fixture-family uuid: {uuid}")
    return "00000001-0000-0000-" + uuid[len("00000000-0000-0000-") :]


def credentials(host: str, *, with_verify_ssl_in_options: bool) -> dict[str, Any]:
    """The stored credential mapping (``storage-layout.md`` §1).

    ``verify_ssl`` belongs in ``options`` only for entries that never reached
    version 5 (the 3-to-4 migration added it there, the 4-to-5 migration moved
    it to ``data``); the caller says which shape it is building.
    """
    base: dict[str, Any] = {
        "host": host,
        "port": 8080,
        "username": "test",
        "password": PASSWORD_PLACEHOLDER,
    }
    if with_verify_ssl_in_options:
        base["verify_ssl"] = True
    return base


def config_entry(
    *,
    entry_id: str,
    title: str,
    version: int,
    data: dict[str, Any],
    options: dict[str, Any],
    unique_id: str | None = None,
    very_old: bool = False,
) -> dict[str, Any]:
    """One stored entry document (``storage-layout.md`` §1).

    ``very_old=True`` writes the *pre-1.2* record - no ``unique_id``, no
    ``created_at``/``modified_at``, no ``discovery_keys``/``subentries`` - the
    shape "on very old writes the key may be absent entirely" (§1) has on
    disk. It belongs in a ``core.config_entries`` document stored at minor 1,
    because Home Assistant's config-entry migration to 1.2 adds ``unique_id``
    (``core:homeassistant/config_entries.py`` ``_async_migrate_func``) and a
    1.5 file *without* the key crashes the loader (`entry["unique_id"]`,
    ``config_entries.py:2498``). Booting it therefore exercises the same
    migration a real old install went through once.
    """
    entry: dict[str, Any] = {
        "data": data,
        "disabled_by": None,
        "domain": "loxone",
        "entry_id": entry_id,
        "minor_version": 1,
        "options": options,
        "pref_disable_new_entities": False,
        "pref_disable_polling": False,
        "source": "user",
        "title": title,
        "version": version,
    }
    if not very_old:
        entry["created_at"] = STAMP
        entry["discovery_keys"] = {}
        entry["modified_at"] = STAMP
        entry["subentries"] = []
        entry["unique_id"] = unique_id
    return entry


def device(
    *,
    device_id: str,
    entry_id: str,
    identifiers: list[list[str]],
    name: str,
    model: str,
    via_device_id: str | None = None,
    manufacturer: str | None = "Loxone",
    sw_version: str | None = None,
) -> dict[str, Any]:
    """One main device record as ``core.device_registry`` 3.4 stores it (§2).

    Exactly the keys of ``device_registry.DeviceEntry.as_storage_fragment``:
    since the version-3 migration (2026.8) a device stores the *singular*
    ``config_entry_id``/``config_subentry_id`` and NOT the deprecated
    ``config_entries``/``config_entries_subentries`` - the migration pops them
    ("v3 stores only the singular config_entry_id / config_subentry_id",
    ``core:homeassistant/helpers/device_registry.py``, ``_async_migrate_func``),
    so ``tests/takeover/test_roundtrip.py`` fails against records carrying them.
    """
    return {
        "area_id": None,
        "composite_device_id": None,
        "composite_primary_config_entry": None,
        "config_entry_id": entry_id,
        "config_subentry_id": None,
        "configuration_url": None,
        "connections": [],
        "created_at": STAMP,
        "disabled_by": None,
        "entry_type": None,
        "has_composite_identifiers": False,
        "hw_version": None,
        "id": device_id,
        "identifiers": identifiers,
        "labels": [],
        "manufacturer": manufacturer,
        "model": model,
        "model_id": None,
        "modified_at": STAMP,
        "name": name,
        "name_by_user": None,
        "primary_config_entry": entry_id,
        "serial_number": None,
        "split_at": None,
        "sw_version": sw_version,
        "via_device_id": via_device_id,
    }


def deleted_device_1_12(*, device_id: str, entry_id: str, identifiers: list[list[str]]) -> dict[str, Any]:
    """One deleted-device record as stored before version 3 (the 1.12 file only).

    Only the keys that exist at 1.12, per the version-3 migration code's own
    "Introduced in" comments (``core:homeassistant/helpers/device_registry.py``):
    ``orphaned_timestamp`` (1.2), ``created_at``/``modified_at`` (1.8),
    ``config_entries_subentries`` (1.9), ``area_id``/``disabled_by``/``labels``/
    ``name_by_user`` (1.10), ``disabled_by_undefined`` (1.12), plus the required
    ``id``/``identifiers``/``connections``/plural ``config_entries``. The
    singular ``config_entry_id``/``config_subentry_id`` and ``domain`` are what
    the version-3 migration ADDS (``domain`` as ``None``), so a 1.12 record
    must not carry them; 3.4 files in this set hold no deleted devices.
    """
    return {
        "area_id": None,
        "config_entries": [entry_id],
        "config_entries_subentries": {entry_id: [None]},
        "connections": [],
        "created_at": STAMP,
        "disabled_by": None,
        "disabled_by_undefined": False,
        "id": device_id,
        "identifiers": identifiers,
        "labels": [],
        "modified_at": STAMP,
        "name_by_user": None,
        "orphaned_timestamp": None,
    }


def device_1_12(
    *, device_id: str, entry_id: str, identifiers: list[list[str]], name: str, model: str, via: str | None = None
) -> dict[str, Any]:
    """One device record in the pre-3.0 shape: ``config_entries`` is a list.

    This is the stored field Home Assistant 2026.8's version-3 migration
    rewrites (``device_registry._async_migrate_func``): it derives the singular
    ``config_entry_id``/``config_subentry_id`` from the plural mapping and pops
    both plural keys. A 3.x device therefore does NOT carry them any more - the
    card's R8 sentence that a regular device "is still serialised with
    ``config_entries``" is false for 2026.11 (deviation in the WP-C.1 report) -
    so only this builder, for the migration variant, writes the plural keys.
    """
    return {
        "area_id": None,
        "configuration_url": None,
        "config_entries": [entry_id],
        "config_entries_subentries": {entry_id: [None]},
        "connections": [],
        "created_at": STAMP,
        "disabled_by": None,
        "entry_type": None,
        "hw_version": None,
        "id": device_id,
        "identifiers": identifiers,
        "labels": [],
        "manufacturer": "Loxone",
        "model": model,
        "model_id": None,
        "modified_at": STAMP,
        "name": name,
        "name_by_user": None,
        "primary_config_entry": entry_id,
        "serial_number": None,
        "sw_version": None,
        "via_device_id": via,
    }


def entity(
    *,
    entity_id: str,
    unique_id: str,
    entry_id: str,
    device_id: str | None,
    original_name: str | None,
    has_entity_name: bool = True,
    unit_of_measurement: str | None = None,
    device_class: str | None = None,
    entity_category: str | None = None,
    disabled_by: str | None = None,
) -> dict[str, Any]:
    """One entity record as ``core.entity_registry`` 1.24 stores it (§3).

    The unique id is always a frozen shape from ``storage-layout.md`` §3; the
    unit and device-class values, where set, come from the §3a legacy contract
    table; ``platform`` is the legacy domain because that is what wrote it.
    """
    return {
        "aliases": [],
        "aliases_v2": [],
        "area_id": None,
        "capabilities": None,
        "categories": {},
        "compat_name": None,
        "config_entry_id": entry_id,
        "config_subentry_id": None,
        "created_at": STAMP,
        "device_class": device_class,
        "device_id": device_id,
        "disabled_by": disabled_by,
        "entity_category": entity_category,
        "entity_id": entity_id,
        "has_entity_name": has_entity_name,
        "hidden_by": None,
        "icon": None,
        "id": "e" + entity_id.replace(".", ""),
        "labels": [],
        "modified_at": STAMP,
        "name": None,
        "object_id_base": None,
        "options": {},
        "original_device_class": None,
        "original_icon": None,
        "original_name": original_name,
        "platform": "loxone",
        "previous_unique_id": None,
        "suggested_object_id": None,
        "supported_features": 0,
        "translation_key": None,
        "unit_of_measurement": unit_of_measurement,
        "unique_id": unique_id,
    }


def foreign_device(*, device_id: str, entry_id: str, key: str) -> dict[str, Any]:
    """A device on the legacy entry whose identifier is not ``loxone``-namespaced.

    C.4's rollback must not touch it (the WP card's "foreign identifier on the
    same entry"); ``storage-layout.md`` §2 keeps foreign identifiers verbatim.
    ``manufacturer=None`` because it belongs to a different integration.
    """
    return device(
        device_id=device_id,
        entry_id=entry_id,
        identifiers=[["demo", key]],
        name=f"Foreign {key}",
        model="Demo",
        manufacturer=None,
    )


def _upstream_v4(*, very_old: bool) -> dict[str, Any]:
    """The v4 house the older distribution stops at (spec §1 "The v4 shape").

    ``data`` is empty, credentials live in ``options``, both carried and
    dropped option keys are present so C.2 has them to tell apart, devices
    carry the serial for the reader to find, and the entry carries the
    intercom **output** ``switch`` on the bare ``<uuidAction>`` shape that
    only the older distribution wrote: R8 §6 names it in the ``upstream_v4``
    row ("an intercom ``switch`` entry"), and ``storage-layout.md`` §3a says
    the intercom outputs of an older-distribution install are ``switch`` (the
    not-continued case a takeover must see). The frozen ``/mute`` switch sits
    beside it as the shape that IS continued.

    ``very_old`` picks the stored shape (R8 §6 wants ``unique_id: null``, the
    review keeps the key-absent write as the second variant):

    * ``False`` - ``upstream_v4``, the shape most owners have: stored at
      ``core.config_entries`` 1.5 with ``unique_id: null`` (every HA since
      config-entries storage 1.2 rewrote the file in this shape).
    * ``True`` - ``upstream_v4_oldwrite``: the pre-1.2 record with no
      ``unique_id`` key at all, stored at 1.1, the only version at which that
      can exist (a 1.5 file without the key crashes the loader,
      ``core:homeassistant/config_entries.py:2498``); core's migration adds
      the key as null on the first boot.
    """
    entry_id = "legacy-upstream-v4"
    options: dict[str, Any] = {
        **credentials("miniserver-one.invalid", with_verify_ssl_in_options=True),
        # carried keys (spec §1 "Options a takeover carries over"):
        "generate_lightcontroller_subcontrols": True,  # a migrated-v1 entry keeps true
        "generate_scenes": True,
        "alarm_code_format": "number",
        # dropped keys, with the meaning they had on disk:
        "generate_groups": True,  # an entry predating the option has no key = on
        "generate_scenes_delay": 3,
        "hvac_auto_mode": 2,
    }
    devices = [
        device(
            device_id="hub-one",
            entry_id=entry_id,
            identifiers=[["loxone", SERIAL_ONE]],
            name="PyLoxone",
            model="Miniserver",
            sw_version="17.2.8.28",
        ),
        device(
            device_id="dev-dimmer-one",
            entry_id=entry_id,
            identifiers=[["loxone", UUID_DIMMER]],
            name="Dimmer 1",
            model="Dimmer",
            via_device_id="hub-one",
        ),
        device(
            device_id="dev-intercom-one",
            entry_id=entry_id,
            identifiers=[["loxone", UUID_INTERCOM]],
            name="Intercom",
            model="Intercom",
            via_device_id="hub-one",
        ),
        # one device per contact, keyed on the contact's own uuid (§2); the
        # window monitor is in the frozen shape table (§3) and on the older
        # distribution too.
        device(
            device_id="dev-contact-one",
            entry_id=entry_id,
            identifiers=[["loxone", UUID_CONTACT]],
            name="Office Window",
            model="WindowMonitor",
            via_device_id="hub-one",
        ),
        foreign_device(device_id="foreign-one", entry_id=entry_id, key="foreign-hub"),
    ]
    entities = [
        entity(
            entity_id="light.dimmer_1",
            unique_id=UUID_DIMMER,
            entry_id=entry_id,
            device_id="dev-dimmer-one",
            original_name="Dimmer 1",
        ),
        entity(
            entity_id="switch.intercom_mute",
            unique_id=f"{UUID_INTERCOM}/mute",
            entry_id=entry_id,
            device_id="dev-intercom-one",
            original_name="Mute",
        ),
        # the older distribution's intercom OUTPUT, a switch on the bare
        # <uuidAction>: R8 SS6's "an intercom switch entry", storage-layout.md
        # SS3a's not-continued divergence ("the intercom outputs of an
        # older-distribution install are switch").
        entity(
            entity_id="switch.intercom",
            unique_id=UUID_INTERCOM,
            entry_id=entry_id,
            device_id="dev-intercom-one",
            original_name="Intercom",
        ),
        entity(
            entity_id="binary_sensor.office_window",
            unique_id=f"{UUID_CONTACT}-window",
            entry_id=entry_id,
            device_id="dev-contact-one",
            original_name="Window",
            device_class="window",
        ),
        entity(
            entity_id="binary_sensor.office_window_lock",
            unique_id=f"{UUID_CONTACT}-lock",
            entry_id=entry_id,
            device_id="dev-contact-one",
            original_name="Lock",
            device_class="lock",
        ),
        entity(
            entity_id="sensor.office_window_position",
            unique_id=f"{UUID_CONTACT}-state",
            entry_id=entry_id,
            device_id="dev-contact-one",
            original_name="Position",
            device_class="enum",
        ),
        entity(
            entity_id="sensor.miniserver_last_state_message",
            unique_id=f"{SERIAL_ONE}-loxone_keep_alive_sensor_uuid",
            entry_id=entry_id,
            device_id="hub-one",
            original_name="Last state message",
            device_class="timestamp",
            entity_category="diagnostic",
            disabled_by="user",
        ),
        entity(
            entity_id="sensor.miniserver_notifications",
            unique_id=UUID_NOTIFICATIONS,
            entry_id=entry_id,
            device_id="hub-one",
            original_name="Notifications",
        ),
    ]
    return {
        "entries": [
            config_entry(
                entry_id=entry_id,
                title="PyLoxone (miniserver-one.invalid)",
                version=4,
                data={},
                options=options,
                unique_id=None,
                very_old=very_old,
            )
        ],
        "devices": devices,
        "entities": entities,
        **({"config_entries_version": (1, 1)} if very_old else {}),
    }


def upstream_v4() -> dict[str, Any]:
    """The v4 shape most owners have: stored at 1.5, ``unique_id`` null (R8 §6)."""
    build = _upstream_v4(very_old=False)
    build["notes"] = [
        "core.config_entries is 1.5 with unique_id null - the shape R8 SS6 names: any HA since"
        " config-entries storage 1.2 rewrote an old file into it",
    ]
    return build


def upstream_v4_oldwrite() -> dict[str, Any]:
    """The key-absent record kept as its own variant: stored at 1.1 (see ``_upstream_v4``)."""
    build = _upstream_v4(very_old=True)
    build["notes"] = [
        "core.config_entries is stored at 1.1 on purpose: a file whose entry lacks the unique_id key"
        " exists on disk only below storage 1.2; core's own migration adds unique_id=null on the first"
        " boot (config_entries.py _async_migrate_func)",
    ]
    return build


def _v5_entities(entry_id: str, hub_id: str, devices: dict[str, str]) -> list[dict[str, Any]]:
    """The v5 fixture house: window contacts, a temperature sensor, notifications, hub diagnostics.

    Every unique id is a frozen §3 shape; units and device classes follow the
    §3a legacy contract rows (window position ``enum``, traffic ``msg/min`` +
    precision 1, keep-alive ``timestamp`` + diagnostic + off).
    """
    return [
        entity(
            entity_id="light.dimmer_1",
            unique_id=UUID_DIMMER,
            entry_id=entry_id,
            device_id=devices["dimmer"],
            original_name="Dimmer 1",
        ),
        entity(
            entity_id="light.dimmer_2",
            unique_id="00000000-0000-0000-0000000000004002",
            entry_id=entry_id,
            device_id=devices["dimmer2"],
            original_name="Dimmer 2",
        ),
        entity(
            entity_id="switch.intercom_mute",
            unique_id=f"{UUID_INTERCOM}/mute",
            entry_id=entry_id,
            device_id=devices["intercom"],
            original_name="Mute",
        ),
        entity(
            entity_id="binary_sensor.office_window",
            unique_id=f"{UUID_CONTACT}-window",
            entry_id=entry_id,
            device_id=devices["contact"],
            original_name="Window",
            device_class="window",
        ),
        entity(
            entity_id="binary_sensor.office_window_lock",
            unique_id=f"{UUID_CONTACT}-lock",
            entry_id=entry_id,
            device_id=devices["contact"],
            original_name="Lock",
            device_class="lock",
        ),
        entity(
            entity_id="sensor.office_window_position",
            unique_id=f"{UUID_CONTACT}-state",
            entry_id=entry_id,
            device_id=devices["contact"],
            original_name="Position",
            device_class="enum",
        ),
        entity(
            entity_id="sensor.living_room_temperature",
            unique_id=UUID_TEMP,
            entry_id=entry_id,
            device_id=devices["temp"],
            original_name="Living Room Temperature",
            unit_of_measurement="°C",
            device_class="temperature",
        ),
        entity(
            entity_id="sensor.miniserver_notifications",
            unique_id=UUID_NOTIFICATIONS,
            entry_id=entry_id,
            device_id=hub_id,
            original_name="Notifications",
        ),
        entity(
            entity_id="sensor.miniserver_last_state_message",
            unique_id=f"{SERIAL_ONE}-loxone_keep_alive_sensor_uuid",
            entry_id=entry_id,
            device_id=hub_id,
            original_name="Last state message",
            device_class="timestamp",
            entity_category="diagnostic",
            disabled_by="user",
        ),
        entity(
            entity_id="sensor.miniserver_messages_in",
            unique_id=f"{SERIAL_ONE}-loxone_traffic_inbound",
            entry_id=entry_id,
            device_id=hub_id,
            original_name="Messages in",
            unit_of_measurement="msg/min",
            entity_category="diagnostic",
        ),
        entity(
            entity_id="sensor.miniserver_messages_out",
            unique_id=f"{SERIAL_ONE}-loxone_traffic_outbound",
            entry_id=entry_id,
            device_id=hub_id,
            original_name="Messages out",
            unit_of_measurement="msg/min",
            entity_category="diagnostic",
        ),
    ]


def _v5_devices(
    entry_id: str, *, serial: str, dimmer_uuid: str, intercom_uuid: str, contact_uuid: str
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """The hub, dimmer, intercom and window-contact devices of the v5 house (§2)."""
    hub_id = f"hub-{serial}"
    devices = [
        device(
            device_id=hub_id,
            entry_id=entry_id,
            identifiers=[["loxone", serial]],
            name="PyLoxone",
            model="Miniserver",
            sw_version="17.2.8.28",
        ),
        device(
            device_id="dev-dimmer",
            entry_id=entry_id,
            identifiers=[["loxone", dimmer_uuid]],
            name="Dimmer 1",
            model="Dimmer",
            via_device_id=hub_id,
        ),
        device(
            device_id="dev-dimmer-2",
            entry_id=entry_id,
            identifiers=[["loxone", "00000000-0000-0000-0000000000004002"]],
            name="Dimmer 2",
            model="Dimmer",
            via_device_id=hub_id,
        ),
        device(
            device_id="dev-intercom",
            entry_id=entry_id,
            identifiers=[["loxone", intercom_uuid]],
            name="Intercom",
            model="Intercom",
            via_device_id=hub_id,
        ),
        # one device per contact: the contact is keyed on its own uuid (§2).
        device(
            device_id="dev-contact",
            entry_id=entry_id,
            identifiers=[["loxone", contact_uuid]],
            name="Office Window",
            model="WindowMonitor",
            via_device_id=hub_id,
        ),
        # an analog information-only sensor: legacy model "Sensor analog" (§2).
        device(
            device_id="dev-temp",
            entry_id=entry_id,
            identifiers=[["loxone", UUID_TEMP]],
            name="Living Room Temperature",
            model="Sensor analog",
            via_device_id=hub_id,
        ),
    ]
    return devices, {
        "hub": hub_id,
        "dimmer": "dev-dimmer",
        "dimmer2": "dev-dimmer-2",
        "intercom": "dev-intercom",
        "contact": "dev-contact",
        "temp": "dev-temp",
    }


def legacy_v5() -> dict[str, Any]:
    """`legacy_v5`: the stamped shape - credentials in ``data``, unique id = serial, token keys present (§1)."""
    entry_id = "legacy-v5"
    data: dict[str, Any] = {
        **credentials("miniserver-one.invalid", with_verify_ssl_in_options=False),
        "verify_ssl": True,
        # integration-owned keys (a token refresh rewrites these): placeholders only.
        "token": TOKEN_PLACEHOLDER,
        "hash_alg": "sha256",
        "valid_until": 1_800_000_000,
        "unsecure_password": False,
    }
    options: dict[str, Any] = {"generate_scenes": True, "alarm_code_format": "text"}
    devices, ids = _v5_devices(
        entry_id, serial=SERIAL_ONE, dimmer_uuid=UUID_DIMMER, intercom_uuid=UUID_INTERCOM, contact_uuid=UUID_CONTACT
    )
    entities = _v5_entities(entry_id, ids["hub"], ids)
    devices.append(foreign_device(device_id="foreign-v5", entry_id=entry_id, key="foreign-hub"))
    return {
        "entries": [
            config_entry(
                entry_id=entry_id,
                title="PyLoxone (miniserver-one.invalid)",
                version=5,
                data=data,
                options=options,
                unique_id=SERIAL_ONE,
            )
        ],
        "devices": devices,
        "entities": entities,
    }


def legacy_v5_dr2026_10() -> dict[str, Any]:
    """`legacy_v5_dr2026_10`: the v5 house, device registry in the pre-3.0 shape.

    Identical entries and entities as ``legacy_v5``; the device registry is
    written as minor 1.12 so Home Assistant's own migration to one config
    entry per device runs on load (R8 §6 "Fixtures"; card names the shape
    2026.10 - 1.x was last written by 2026.7, the migration exercise is the
    same). One deleted device rides along to exercise that leg of the
    migration.
    """
    build = legacy_v5()
    devices = [
        device_1_12(
            device_id=item["id"],
            entry_id=item["config_entry_id"],
            identifiers=item["identifiers"],
            name=item["name"] or "",
            model=item["model"] or "",
            via=item["via_device_id"],
        )
        for item in build["devices"]
    ]
    return {
        "entries": build["entries"],
        "devices": devices,
        "deleted_devices": [
            deleted_device_1_12(device_id="deleted-legacy", entry_id="legacy-v5", identifiers=[["loxone", UUID_SHARED]])
        ],
        "entities": build["entities"],
        "device_registry_version": (1, 12),
        "notes": [
            "core.device_registry is stored at 1.12 (the last minor 2026.7 wrote; the card names the shape"
            " 2026.10) so core's one-config-entry-per-device migration runs on load; the entry record is 1.5 as usual",
        ],
    }


def two_miniservers() -> dict[str, Any]:
    """`two_miniservers`: two stamped entries; the second is a uuid-shifted copy of the house (R8 §6).

    The second entry holds the whole fixture house rebuilt with its uuids on
    the ``00000001-`` prefix, its own serial on the hub identifier and on the
    serial-derived diagnostics, prefixed device ids and ``_2``-suffixed entity
    ids (both id spaces are registry-global); one sensor carries
    :data:`UUID_SHARED` on **both** entries - the copied-project collision C.2
    and the duplicate-uuid guard (C.4) must cope with.
    """
    build = legacy_v5()
    entry_id = "legacy-v5-two"
    second_entry = config_entry(
        entry_id=entry_id,
        title="PyLoxone (miniserver-two.invalid)",
        version=5,
        data={**credentials("miniserver-two.invalid", with_verify_ssl_in_options=False), "verify_ssl": True},
        options={"generate_scenes": True},
        unique_id=SERIAL_TWO,
    )
    foreign_two = foreign_device(device_id="foreign-two", entry_id=entry_id, key="foreign-hub-two")
    shared = "sensor.copied_project"
    extra_entities = [
        entity(
            entity_id=shared,
            unique_id=UUID_SHARED,
            entry_id="legacy-v5",
            device_id=None,
            original_name="Copied Project",
            has_entity_name=False,
        ),
        entity(
            entity_id="sensor.copied_project_2",
            unique_id=UUID_SHARED,
            entry_id=entry_id,
            device_id=None,
            original_name="Copied Project",
            has_entity_name=False,
        ),
    ]
    # The second house is the whole fixture house again, uuid-shifted (card:
    # "the second built from a uuid-shifted copy of the fixture"; R8 SS6's
    # two_miniservers row): hub, dimmers, intercom, contact, temperature
    # sensor, notifications and the serial-derived diagnostics, every uuid on
    # the 00000001- family and the keep-alive/traffic unique_ids on the second
    # serial. Registry-global ids move with it: device ids get a "two-" prefix,
    # entity ids the _2 suffix core's own scheme gives a repeated name.
    second_devices, second_ids = _v5_devices(
        entry_id,
        serial=SERIAL_TWO,
        dimmer_uuid=UUID_DIMMER,
        intercom_uuid=UUID_INTERCOM,
        contact_uuid=UUID_CONTACT,
    )
    second_entities = _v5_entities(entry_id, second_ids["hub"], second_ids)
    uuid_shift = {
        SERIAL_ONE: SERIAL_TWO,
        UUID_DIMMER: uuid2(UUID_DIMMER),
        "00000000-0000-0000-0000000000004002": uuid2("00000000-0000-0000-0000000000004002"),
        UUID_INTERCOM: uuid2(UUID_INTERCOM),
        UUID_CONTACT: uuid2(UUID_CONTACT),
        UUID_TEMP: uuid2(UUID_TEMP),
        UUID_NOTIFICATIONS: uuid2(UUID_NOTIFICATIONS),
    }

    def shift(value: str) -> str:
        """Swap a first-house serial/uuid (or a unique id built on one) for its second-house twin."""
        for old_id, new_id in uuid_shift.items():
            if value.startswith(old_id):
                return new_id + value[len(old_id) :]
        return value

    id_map = {record["id"]: f"two-{record['id']}" for record in second_devices}
    for record in second_devices:
        record["id"] = id_map[record["id"]]
        if record["via_device_id"] is not None:
            record["via_device_id"] = id_map[record["via_device_id"]]
        record["identifiers"] = [["loxone", shift(value)] for _, value in record["identifiers"]]
    for record in second_entities:
        record["entity_id"] = f"{record['entity_id']}_2"
        record["unique_id"] = shift(record["unique_id"])
        if record["device_id"] is not None:
            record["device_id"] = id_map[record["device_id"]]
    return {
        "entries": [*build["entries"], second_entry],
        "devices": [*build["devices"], *second_devices, foreign_two],
        "entities": [*build["entities"], *second_entities, *extra_entities],
    }


def smartmacherei() -> dict[str, Any]:
    """`smartmacherei`: hand-built from the R8 §2.3 markers and spec §1.

    There is no recorded smartmacherei install here (that is ``LC-C.1-1``);
    this folder shows the *marker* shape the classifier recognises - the
    ``udp_port`` / ``auto_configure_udp`` options and the ``-udp_status`` /
    ``-ha_connected`` entities - and, per R8 §2.3, devices keyed by a hardware
    ``dev_key`` rather than a control uuid. The folder README repeats this.
    """
    entry_id = "legacy-smartmacherei"
    options: dict[str, Any] = {
        **credentials("miniserver-one.invalid", with_verify_ssl_in_options=True),
        "auto_configure_udp": True,
        "udp_port": 7090,
    }
    devices = [
        device(
            device_id="hub-smart",
            entry_id=entry_id,
            identifiers=[["loxone", SERIAL_ONE]],
            name="PyLoxone",
            model="Miniserver",
            sw_version="17.2.8.28",
        ),
        # devices keyed by hardware, not control uuids (R8 §2.3); the model
        # label is one of the legacy device fields of spec §2.
        device(
            device_id="dev-hardware-smart",
            entry_id=entry_id,
            identifiers=[["loxone", "hwkey-0001"]],
            name="Sensor analog",
            model="Sensor analog",
            via_device_id="hub-smart",
        ),
        foreign_device(device_id="foreign-smart", entry_id=entry_id, key="foreign-hub"),
    ]
    entities = [
        entity(
            entity_id="sensor.udp_status",
            unique_id="hwkey-0001-udp_status",
            entry_id=entry_id,
            device_id="dev-hardware-smart",
            original_name="UDP Status",
            entity_category="diagnostic",
        ),
        entity(
            entity_id="sensor.ha_connected",
            unique_id="hwkey-0001-ha_connected",
            entry_id=entry_id,
            device_id="dev-hardware-smart",
            original_name="HA Connected",
            entity_category="diagnostic",
        ),
        entity(
            entity_id="sensor.analog_temperature",
            unique_id="hwkey-0001",
            entry_id=entry_id,
            device_id="dev-hardware-smart",
            original_name="Temperature",
            unit_of_measurement="°C",
            device_class="temperature",
        ),
    ]
    return {
        "entries": [
            config_entry(
                entry_id=entry_id,
                title="PyLoxone (miniserver-one.invalid)",
                version=4,
                data={},
                options=options,
                unique_id=None,
            )
        ],
        "devices": devices,
        "entities": entities,
    }


VARIANTS: dict[str, Any] = {
    "upstream_v4": upstream_v4,
    "upstream_v4_oldwrite": upstream_v4_oldwrite,
    "legacy_v5": legacy_v5,
    "two_miniservers": two_miniservers,
    "smartmacherei": smartmacherei,
    "legacy_v5_dr2026_10": legacy_v5_dr2026_10,
}

_SMARTMACHEREI_README = """# `smartmacherei` - hand-built marker fixture

Built by `scripts/record_takeover_fixtures.py` from the smartmacherei markers
of `docs/rework/research/08-domain-switch-workplan.md` §2.3 (options
`udp_port` / `auto_configure_udp`, entities `...-udp_status` /
`...-ha_connected`, devices keyed by a hardware `dev_key` rather than control
uuids) and `docs/spec/entities/storage-layout.md` §1 (a v4-shape entry:
`data == {}`, credentials in `options`). It is **not** a recording of a real
smartmacherei install: no volunteer's redacted `.storage` exists yet, which is
exactly the open question `LC-C.1-1` asks. When that recording lands and the
markers differ, the script and this folder change with it.

The takeover refuses this variant in 1.0 (`refusal_reason`), so the fixture
only needs the classifier to recognise it.
"""


def storage_document(key: str, version: int, minor: int, data: dict[str, Any]) -> dict[str, Any]:
    """Wrap one registry's data in the document Home Assistant's Store reads."""
    return {"data": data, "key": key, "minor_version": minor, "version": version}


def build_variant(name: str, build: dict[str, Any]) -> list[Path]:
    """Write the three storage documents plus `meta.json` for one variant."""
    folder = FIXTURE_ROOT / name
    folder.mkdir(parents=True, exist_ok=True)
    entries = build["entries"]
    entities = build["entities"]
    devices = build["devices"]
    device_version, device_minor = build.get("device_registry_version", (3, 4))
    entries_version, entries_minor = build.get("config_entries_version", (1, 5))

    written = [
        _write(
            folder / "core.config_entries.json",
            storage_document("core.config_entries", entries_version, entries_minor, {"entries": entries}),
        ),
        _write(
            folder / "core.entity_registry.json",
            storage_document(
                "core.entity_registry",
                1,
                24,
                {"deleted_entities": [], "entities": entities, "settings": {"entity_id_parts": None}},
            ),
        ),
        _write(
            folder / "core.device_registry.json",
            storage_document(
                "core.device_registry",
                device_version,
                device_minor,
                {
                    "devices": devices,
                    "deleted_devices": build.get("deleted_devices", []),
                    # "Version 3.4 adds child devices, introduced in 2026.9"
                    # (device_registry._async_migrate_func): only a 3.x document has it.
                    **({"child_devices": []} if (device_version, device_minor) >= (3, 4) else {}),
                },
            ),
        ),
    ]
    meta = {
        "generated_by": "scripts/record_takeover_fixtures.py",
        "generated_on": "2026-11-19",
        "homeassistant": _homeassistant_version(),
        "storage_versions": {
            "core.config_entries": f"{entries_version}.{entries_minor}",
            "core.entity_registry": "1.24",
            "core.device_registry": f"{device_version}.{device_minor}",
        },
        "provenance": "hand-built from docs/spec/entities/storage-layout.md SS1-SS3 and R8 SS2.3/SS6 (spec-built, [spec])",  # noqa: E501 - one meta line a reviewer reads as-is
        "secrets": (
            "no real credentials, serials, hosts or names; placeholder password and token, .invalid hosts,"
            " serials 504F94000001/504F94000002 (the harness fake's)"
        ),
    }
    if notes := build.get("notes"):
        meta["notes"] = notes
    written.append(_write(folder / "meta.json", meta))
    if name == "smartmacherei":
        (folder / "README.md").write_text(_SMARTMACHEREI_README, encoding="utf-8")
        written.append(folder / "README.md")
    return written


def _write(path: Path, payload: dict[str, Any]) -> Path:
    """Write *payload* as sorted, stable JSON with a trailing newline."""
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _homeassistant_version() -> str:
    """The version of the Home Assistant this repository currently tests against."""
    from homeassistant.const import __version__  # noqa: PLC0415 - only at build time

    return str(__version__)


def main() -> int:
    """Build every variant and print what was written."""
    for name, build in VARIANTS.items():
        for path in build_variant(name, build()):
            print(path.relative_to(REPO_ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
