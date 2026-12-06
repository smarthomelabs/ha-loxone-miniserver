"""The refusal and collision guards of the adoption, reached directly (WP-B.30).

``test_adopt.py`` walks the adoption through a real takeover of a real house;
the branches here are the ones a healthy adoption only ever shows as a report
line. They are exercised on hand-built registry states with the real
registries: a child device holding a target identifier, a fresh device that
loses its place to the legacy one, a core move refusal, an entity record
without a unique id, and a unique id held by a foreign entry. Same rules as
everywhere else: nothing of Home Assistant is mocked, only the Miniserver is
fake — and it is never contacted here.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest import mock

import pytest
from custom_components.loxone_miniserver.compat.takeover import adopt
from custom_components.loxone_miniserver.compat.takeover.adopt import AdoptionResult
from custom_components.loxone_miniserver.compat.takeover.legacy import LEGACY_DOMAIN
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import UNDEFINED
from pytest_homeassistant.common import MockConfigEntry

if TYPE_CHECKING:
    from custom_components.loxone_miniserver.runtime import LoxoneConfigEntry

# These tests drive the real registries by hand rather than booting fixture
# storage, so they need the registries loaded the ordinary way.
pytestmark = pytest.mark.parametrize("load_registries", [True])

#: A legacy switch unique id (the plain uuidAction shape, maps verbatim).
UID = "00000000-0000-0000-0000000000001001"


def _entry(entry_id: str, *, takeover: bool = False) -> MockConfigEntry:
    """A registry entry, not set up: the adoption reads records and moves them.

    ``takeover`` carries the marker a takeover-created entry has (the one
    ``_legacy_entry_id`` reads); nothing runs, so no runtime is needed.
    """
    data: dict[str, Any] = {"host": "1.2.3.4", "username": "u", "password": "p"}
    if takeover:
        data["takeover"] = {"legacy_entry_id": "legacy-entry"}
    return MockConfigEntry(domain=DOMAIN, entry_id=entry_id, data=data)


def _legacy(hass: HomeAssistant) -> MockConfigEntry:
    legacy = MockConfigEntry(domain=LEGACY_DOMAIN, entry_id="legacy-entry", title="Old Loxone", data={})
    legacy.add_to_hass(hass)
    return legacy


def _as_entry(mock: MockConfigEntry) -> LoxoneConfigEntry:
    return cast("LoxoneConfigEntry", mock)


def _add_switch(
    ent_reg: er.EntityRegistry,
    *,
    platform: str,
    config_entry: MockConfigEntry,
    device: dr.DeviceEntry | None,
    object_id: str,
) -> er.RegistryEntry:
    return ent_reg.async_get_or_create(
        domain="switch",
        platform=platform,
        config_entry=config_entry,
        unique_id=UID,
        suggested_object_id=object_id,
        device_id=device.id if device is not None else None,
    )


def test_a_plain_entry_names_no_legacy_entry(hass: HomeAssistant) -> None:
    """Without a takeover record there is no legacy entry: ``None``, and no KeyError."""
    plain = _entry("plain")
    assert adopt._legacy_entry_id(_as_entry(plain)) is None  # noqa: SLF001


def test_an_identifier_held_by_a_child_device_refuses_the_move(hass: HomeAssistant) -> None:
    """The child-device identifier guard: a child under the new entry blocks the rewrite.

    The hand-built shape a partial adoption can leave: the control's identifier
    already sits on a *child* device of the new entry (children are found only
    through ``async_get_child_device_by_identifier``, where core's main-device
    move would collide mid-setup), and the legacy record wants it back.
    """
    entry = _entry("new", takeover=True)
    entry.add_to_hass(hass)
    legacy = _legacy(hass)
    dev_reg = dr.async_get(hass)
    parent = dev_reg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, "hub-x")})
    dev_reg.async_get_or_create_child(
        config_entry_id=entry.entry_id, parent_device_id=parent.id, identifiers={(DOMAIN, UID)}
    )
    device = dev_reg.async_get_or_create(config_entry_id=legacy.entry_id, identifiers={(LEGACY_DOMAIN, UID)})

    reason = adopt._device_refusal_reason(dev_reg, device, _as_entry(entry))  # noqa: SLF001
    assert reason is not None
    assert "child device" in reason
    with pytest.raises(adopt.DeviceMoveError, match="child device"):
        adopt._adopt_device(dev_reg, er.async_get(hass), device, _as_entry(entry), [])  # noqa: SLF001


def test_a_fresh_colliding_device_gives_way_to_the_legacy_one(hass: HomeAssistant) -> None:
    """K-12 on a bare registry state: the fresh device is removed, its entity re-pointed."""
    entry = _entry("new", takeover=True)
    entry.add_to_hass(hass)
    legacy = _legacy(hass)
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    fresh = dev_reg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, UID)})
    _add_switch(ent_reg, platform=DOMAIN, config_entry=entry, device=fresh, object_id="fresh")
    device = dev_reg.async_get_or_create(config_entry_id=legacy.entry_id, identifiers={(LEGACY_DOMAIN, UID)})
    _add_switch(ent_reg, platform=LEGACY_DOMAIN, config_entry=legacy, device=device, object_id="legacy")
    collisions: list[str] = []

    # The entity pass moved the legacy record first (entity before device):
    # a bare platform move, exactly what card step 4 performs for a clean
    # record. Only then does the device pass meet the fresh collision.
    ent_reg.async_update_entity_platform(
        "switch.legacy", DOMAIN, new_config_entry_id=entry.entry_id, new_unique_id=UNDEFINED
    )
    adopt._adopt_device(dev_reg, ent_reg, device, _as_entry(entry), collisions)  # noqa: SLF001

    assert any("fresh device removed" in line for line in collisions)
    assert dev_reg.async_get(fresh.id) is None
    moved = dev_reg.async_get(device.id)
    assert moved is not None
    assert moved.config_entry_id == entry.entry_id
    re_pointed = ent_reg.async_get("switch.fresh")
    assert re_pointed is not None
    assert re_pointed.device_id == device.id  # its entity rides the continued device now
    continued = ent_reg.async_get("switch.legacy")
    assert continued is not None
    assert continued.platform == DOMAIN
    assert continued.config_entry_id == entry.entry_id


def test_a_core_move_refusal_surfaces_as_a_device_move_error(hass: HomeAssistant) -> None:
    """Whatever core's move guard refuses, the adoption reports verbatim."""
    entry = _entry("new", takeover=True)
    entry.add_to_hass(hass)
    legacy = _legacy(hass)
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_or_create(config_entry_id=legacy.entry_id, connections={("host", "aa:bb:cc:00:00:01")})

    def refuse(*args: object, **kwargs: object) -> None:
        msg = "core refuses this move"
        raise HomeAssistantError(msg)

    monkey = pytest.MonkeyPatch()
    monkey.setattr(dr.DeviceRegistry, "async_update_device", refuse)
    with pytest.raises(adopt.DeviceMoveError, match="core refuses this move"):
        adopt._adopt_device(dev_reg, er.async_get(hass), device, _as_entry(entry), [])  # noqa: SLF001
    monkey.undo()


def test_a_record_without_a_unique_id_still_moves_to_the_entry(hass: HomeAssistant) -> None:
    """A unique-id-less legacy record cannot be keyed, and it still belongs to the entry.

    Core stores the missing id as ``UNDEFINED``; the adoption's ``None`` check
    is reached through the legacy loader, which rewrites it. That loader is
    the seam here: the record handed to the real move is the one without an
    id, and the real :func:`_move_entities` decides its fate.
    """
    entry = _entry("new", takeover=True)
    entry.add_to_hass(hass)
    legacy = _legacy(hass)
    ent_reg = er.async_get(hass)
    orphan = ent_reg.async_get_or_create(
        domain="switch",
        platform=LEGACY_DOMAIN,
        config_entry=legacy,
        unique_id="",
        suggested_object_id="orphan",
    )
    idless = SimpleNamespace(
        entity_id=orphan.entity_id,
        platform=orphan.platform,
        device_id=orphan.device_id,
        unique_id=None,
    )
    result = AdoptionResult(outcome="finished")

    with mock.patch(
        "custom_components.loxone_miniserver.compat.takeover.adopt.er.async_entries_for_config_entry",
        return_value=[idless],
    ):
        adopt._move_entities(ent_reg, _as_entry(entry), legacy.entry_id, result, staying={})  # noqa: SLF001

    assert result.entities_moved == 1
    assert result.entities_not_moved == []
    moved = ent_reg.async_get("switch.orphan")
    assert moved is not None
    assert moved.config_entry_id == entry.entry_id


def test_a_unique_id_held_by_a_foreign_entry_refuses_the_entity(hass: HomeAssistant) -> None:
    """The verbatim-id key taken by a third entry is a refusal, not a theft."""
    entry = _entry("new", takeover=True)
    entry.add_to_hass(hass)
    legacy = _legacy(hass)
    foreign = MockConfigEntry(domain="demo", entry_id="foreign-entry", title="Foreign")
    foreign.add_to_hass(hass)
    ent_reg = er.async_get(hass)
    ent_reg.async_get_or_create(
        domain="switch",
        platform=DOMAIN,
        config_entry=foreign,
        unique_id=UID,
        suggested_object_id="thief",
    )
    stolen = ent_reg.async_get_or_create(
        domain="switch",
        platform=LEGACY_DOMAIN,
        config_entry=legacy,
        unique_id=UID,
        suggested_object_id="legacy",
    )

    with pytest.raises(adopt.EntityMoveError, match="another config entry"):
        adopt._adopt_entity(ent_reg, stolen, _as_entry(entry), [])  # noqa: SLF001


def test_a_refused_entitys_device_is_not_moved(hass: HomeAssistant) -> None:
    """A device that still carries a refused record stays: core's move cleanup would delete it."""
    entry = _entry("new", takeover=True)
    entry.add_to_hass(hass)
    legacy = _legacy(hass)
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_or_create(config_entry_id=legacy.entry_id, identifiers={(LEGACY_DOMAIN, "d-kept")})
    result = AdoptionResult(outcome="finished")

    adopt._move_devices(  # noqa: SLF001
        dev_reg,
        er.async_get(hass),
        _as_entry(entry),
        legacy.entry_id,
        result,
        refused_device_ids={device.id},
        staying={},
    )

    assert result.devices_moved == 0
    assert any("still carries entity records" in line for line in result.devices_not_moved)
