"""The Marketplace-style ``_customize`` for the takeover fixtures (WP-C.1).

Applies, to loaded ``core.entity_registry`` / ``core.device_registry`` storage
documents, what an owner has done to their registries over the years; the
takeover tests (C.2-C.7) must find every one of these fields unchanged after a
move. Modelled on ``core:tests/components/marketplace/test_takeover.py:196-271``
(``_customize``: a renamed entity_id, a user-disabled entity, a hidden entity
with labels, a device area, a device ``name_by_user``), extended with the
records the WP card names: aliases, an entity area, the voice-exposure option
``conversation.should_expose``, a unit override
``sensor.unit_of_measurement`` and a YAML ``platform: loxone`` sensor
(``config_entry_id: None``, deliberately not carried over, R8 §2.4).

Each customisation targets one fixture record by its frozen unique id
(``storage-layout.md`` §3) and applies only when that record is present, so
the function is safe on every variant; ``legacy_v5`` carries all targets.
Idempotent: applying it twice changes nothing.
"""

from __future__ import annotations

from typing import Any

from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN

#: Customised entity ids and values, exported so tests assert exactly these.
RENAMED_ENTITY_ID = "light.living_room_main_dimmer"
RENAMED_ENTITY_NAME = "Living Room Main Dimmer"
DISABLED_ENTITY_ID = "switch.intercom_mute"
HIDDEN_ENTITY_ID = "binary_sensor.office_window"
OVERRIDDEN_ENTITY_ID = "sensor.living_room_temperature"
EXPOSED_ENTITY_ID = "sensor.miniserver_notifications"
YAML_ENTITY_ID = "sensor.custom_loxone_value"
ENTITY_AREA_ID = "living_room"
DEVICE_AREA_ID = "office"
DEVICE_NAME_BY_USER = "Attic Window"
ENTITY_LABELS = ["favorites"]
ENTITY_ALIASES = ["main dimmer"]
#: The unit override, a plain unit string: the value shape core 2026.11 reads.
UNIT_OVERRIDE = "°F"
#: Review 7: fields a clearing bug in the move must not be able to drop
#: silently. They ride the owner-disabled record, which no platform ever
#: serves, so nothing but the move can legitimately change them.
ENTITY_ICON = "mdi:light-recessed"
ENTITY_CATEGORY = "diagnostic"
ENTITY_CATEGORIES = {"personalities": "personalities.owner_cat"}
#: The owner's label on a device: ``labels=set()`` in the move must fail here.
DEVICE_LABELS = ["owner-favourites"]

#: The customisable targets, by frozen unique id (§3).
UUID_DIMMER2 = "00000000-0000-0000-0000000000004002"
UUID_MUTE = "00000000-0000-0000-0000000000007001/mute"
UUID_CONTACT = "00000000-0000-0000-000000000000a611"
UUID_NOTIFICATIONS = "00000000-0000-0000-0000000000000304"
UUID_DIMMER1 = "00000000-0000-0000-0000000000004001"
UUID_TEMP = "00000000-0000-0000-000000000000b001"


def customise(storage: dict[str, Any]) -> dict[str, Any]:
    """Return the entity-registry document of *storage* with the owner's customisations.

    *storage* is ``{"core.entity_registry": <document>,
    "core.device_registry": <document>}`` - the device document is mutated in
    place (its area and ``name_by_user``), the entity document is returned
    customised, as the Marketplace test's ``_customize`` does.
    """
    entity_document: dict[str, Any] = storage["core.entity_registry"]
    entities = {entity["unique_id"]: entity for entity in entity_document["data"]["entities"]}

    if (renamed := entities.get(UUID_DIMMER2)) is not None:
        renamed |= {
            "entity_id": RENAMED_ENTITY_ID,
            "name": RENAMED_ENTITY_NAME,
            "aliases_v2": list(ENTITY_ALIASES),
            "area_id": ENTITY_AREA_ID,
        }
    if (disabled := entities.get(UUID_MUTE)) is not None:
        disabled |= {
            "disabled_by": "user",
            "icon": ENTITY_ICON,
            "entity_category": ENTITY_CATEGORY,
            "categories": dict(ENTITY_CATEGORIES),
        }
    if (hidden := entities.get(f"{UUID_CONTACT}-window")) is not None:
        hidden |= {"hidden_by": "user", "labels": list(ENTITY_LABELS)}
    if (overridden := entities.get(UUID_TEMP)) is not None:
        overridden["options"] = {
            "sensor": {"unit_of_measurement": UNIT_OVERRIDE},
            "conversation": {"should_expose": True},
        }
    if (exposed := entities.get(UUID_NOTIFICATIONS)) is not None:
        exposed["options"] = {"conversation": {"should_expose": True}}

    _add_yaml_sensor(entity_document, entities)

    for device in storage["core.device_registry"]["data"]["devices"]:
        if [LEGACY_DOMAIN, UUID_CONTACT] in device["identifiers"]:
            device.update(
                {
                    "area_id": DEVICE_AREA_ID,
                    "name_by_user": DEVICE_NAME_BY_USER,
                    "labels": list(DEVICE_LABELS),
                }
            )

    return entity_document


def _add_yaml_sensor(entity_document: dict[str, Any], entities: dict[str, dict[str, Any]]) -> None:
    """Append the YAML ``platform: loxone`` sensor: same platform, no config entry.

    The legacy ``LoxoneCustomSensor`` was YAML-only (R8 §1.1 last row, §2.4):
    ``config_entry_id: None`` and a ``<uuid>-<name>`` unique id. It rides the
    first control's record so the field set matches what core writes; only the
    identity fields differ. Skipped when already present (idempotency).
    """
    if YAML_ENTITY_ID in {entity["entity_id"] for entity in entity_document["data"]["entities"]}:
        return
    template = entities.get(UUID_DIMMER1) or entity_document["data"]["entities"][0]
    yaml_sensor = dict(template)
    yaml_sensor |= {
        "entity_id": YAML_ENTITY_ID,
        "id": "eyaml",
        "config_entry_id": None,
        "config_subentry_id": None,
        "device_id": None,
        "unique_id": f"{UUID_DIMMER1}-custom",
        "original_name": "Custom Loxone Value",
        "has_entity_name": False,
        "name": "Custom Loxone Value",
        "options": {},
        "area_id": None,
        "aliases_v2": [],
        "labels": [],
        "disabled_by": None,
        "hidden_by": None,
    }
    entity_document["data"]["entities"].append(yaml_sensor)
