"""The unsupported-control sensor, the debug line and the diagnostics section (WP-B.26).

Real ``hass``, the library's fake Miniserver, no mocked Home Assistant API: the
fixture house plus ``tests/fixtures/controls/B.26.json`` —

* "Attic Sauna": a control of the unknown type ``Sauna``, two states, details with
  a nested object, a list, texts and a details key called ``name`` (whose value
  must not survive the snippet);
* "Time Machine": a second unknown type, ``MyFutureType``;
* "Hidden Helper": ``type: ""`` — *do not visualise* [D Structure File v17 p. 15],
  skipped silently, no sensor, no device.

Rules under test (WP-B.26 card goals 1 and 2, ``sensor.md`` §8.1): one **disabled**
diagnostic sensor per unsupported control **on the control's own device**, unique
id ``<uuidAction>-unsupported``, state = the Loxone type, attributes listing the
state **names**; one debug line per type; the section the WP-B.29 diagnostics export
will embed carrying counts and copyable redacted snippets; **no repair issue**.
"""

from __future__ import annotations

import json
import logging
import re
from typing import TYPE_CHECKING, Final

import pytest
from aioloxone.structure import Structure, parse_structure
from custom_components.loxone_miniserver import unsupported
from custom_components.loxone_miniserver.const import DOMAIN
from homeassistant.components.sensor import SensorEntityDescription
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

if TYPE_CHECKING:
    from aioloxone.structure import Control
    from aioloxone.testing import FakeMiniserverConfig
    from pytest_homeassistant.common import MockConfigEntry

P: Final = "00000000-0000-0000-"
SAUNA: Final = P + "000000000000d801"
MACHINE: Final = P + "000000000000d811"
HIDDEN: Final = P + "000000000000d821"
RADIO: Final = P + "000000000000d831"

_LOGGER_NAME: Final = "custom_components.loxone_miniserver.unsupported"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.26 overlay."""
    return loxone_fake_config_factory(loxapp3_with("B.26"))


@pytest.fixture
def structure(loxapp3_with: Loxapp3With) -> Structure:
    """The same house the fake serves, parsed by the library for the pure tests."""
    return parse_structure(json.dumps(loxapp3_with("B.26")).encode())


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    await setup_integration(hass, entry, platforms=[Platform.SENSOR])


def _entry_for(hass: HomeAssistant, uid: str) -> er.RegistryEntry:
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, uid)
    assert entity_id is not None, uid
    item = registry.async_get(entity_id)
    assert item is not None
    return item


async def test_the_unsupported_controls_get_one_disabled_diagnostic_sensor_each(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Two unknown types, two sensors; no other control grows one, ``type: ""`` none at all."""
    await _set_up(hass, mock_config_entry, setup_integration)

    sauna = _entry_for(hass, f"{SAUNA}-unsupported")
    machine = _entry_for(hass, f"{MACHINE}-unsupported")
    assert sauna.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert sauna.entity_category is EntityCategory.DIAGNOSTIC
    assert sauna.has_entity_name is True
    assert sauna.original_name == "Unsupported Sauna"
    assert machine.original_name == "Unsupported MyFutureType"

    registry = er.async_get(hass)
    all_ids = {item.unique_id for item in er.async_entries_for_config_entry(registry, mock_config_entry.entry_id)}
    assert sorted(uid for uid in all_ids if uid and uid.endswith("-unsupported")) == sorted(
        [f"{SAUNA}-unsupported", f"{MACHINE}-unsupported"]
    )
    # the type-less control is skipped silently and never keys an entity
    assert not [uid for uid in all_ids if uid and HIDDEN in uid]
    # a *supported* control never grows the sensor
    assert "00000000-0000-0000-0000000000001001-unsupported" not in all_ids


async def test_the_sensor_sits_on_the_controls_own_device(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """Device ``(loxone_miniserver, <uuidAction>)``, named and modelled from the control."""
    await _set_up(hass, mock_config_entry, setup_integration)

    sauna = _entry_for(hass, f"{SAUNA}-unsupported")
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SAUNA), mock_config_entry.entry_id)
    assert device is not None
    assert sauna.device_id == device.id  # the sensor rides the device named for its own control
    assert (DOMAIN, SAUNA) in device.identifiers
    assert device.name == "Attic Sauna"
    assert device.model == "Sauna"
    # the type-less control grows no device either
    assert not any(
        (DOMAIN, HIDDEN) in candidate.identifiers
        for candidate in dr.async_entries_for_config_entry(dr.async_get(hass), mock_config_entry.entry_id)
    )


async def test_the_enabled_sensor_shows_the_type_and_the_state_names(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry, setup_integration: SetupIntegration
) -> None:
    """State = the Loxone type string; the extra attribute lists the state **names**, not values."""
    await _set_up(hass, mock_config_entry, setup_integration)

    registry = er.async_get(hass)
    registry.async_update_entity(_entry_for(hass, f"{SAUNA}-unsupported").entity_id, disabled_by=None)
    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get(_entry_for(hass, f"{SAUNA}-unsupported").entity_id)
    assert state is not None
    assert state.state == "Sauna"
    assert state.attributes["states"] == ["active", "temp"]
    assert (
        "device_type" not in state.attributes
    )  # D-4: the static five are diagnostics now; the state itself names the type
    # the names of the *values* never appear: neither of the control's state uuids
    # is in the attributes, and no ``state_uuid`` is claimed (nothing is subscribed)
    dumped = json.dumps(dict(state.attributes))
    assert P + "000000000000d802" not in dumped
    assert P + "000000000000d803" not in dumped
    assert "state_uuid" not in state.attributes


async def test_one_debug_line_per_type_and_no_repair_issue(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Unknown types are tolerated at debug level; no repair issue is created (card goal 2)."""
    with caplog.at_level(logging.DEBUG, logger=_LOGGER_NAME):
        await _set_up(hass, mock_config_entry, setup_integration)

    lines = [record.getMessage() for record in caplog.records if record.name == _LOGGER_NAME]
    assert sum("Sauna" in line for line in lines) == 1
    assert sum("MyFutureType" in line for line in lines) == 1
    assert not [line for line in lines if "Attic Sauna" in line or "Time Machine" in line]  # project text stays out
    assert not [line for line in lines if HIDDEN in line]  # the type-less control is not even mentioned
    assert [issue for (issue_domain, _), issue in ir.async_get(hass).issues.items() if issue_domain == DOMAIN] == []


@pytest.mark.usefixtures("loaded_platform_schemas")
async def test_the_debug_section_lists_types_with_counts_and_snippets(structure: Structure) -> None:
    """The section the WP-B.29 diagnostics export will embed: per type a count, the states, a snippet."""
    section = unsupported.async_update_unsupported_debug(structure)

    assert section["total"] == 2
    assert section["types"]["Sauna"]["count"] == 1
    assert section["types"]["Sauna"]["states"] == ["active", "temp"]
    assert section["types"]["MyFutureType"]["count"] == 1
    assert "" not in section["types"]  # "do not visualise" is not a type to report


def test_the_snippet_is_shape_only_and_carries_no_project_text(structure: Structure) -> None:
    """No uuid, name, room, serial or value survives — the user pastes this into an issue."""
    sauna = structure.all_controls[SAUNA]
    snippet = unsupported.structure_snippet(sauna)
    parsed = json.loads(snippet)

    assert parsed["type"] == "Sauna"
    assert parsed["state_names"] == ["active", "temp"]
    assert parsed["detail_shape"]["maxTemp"] == "number"
    assert parsed["detail_shape"]["mode"] == "str"
    assert parsed["detail_shape"]["limits"] == {"max": "number", "min": "number"}
    assert parsed["detail_shape"]["history"] == ["number"]
    assert parsed["detail_shape"]["name"] == "str"  # the key survives, its value cannot

    for forbidden in (
        SAUNA,
        f"{SAUNA}-",
        "d802",
        "Attic Sauna",
        "sauna-hidden-label",
        "Living Room",
        "504F94000001",
        "110",  # the installer's value, not a type name
    ):
        assert forbidden not in snippet, forbidden
    assert re.search(r"[0-9a-f]{8}-[0-9a-f]{4}", snippet) is None


async def test_the_snippet_goes_through_the_library_hook(monkeypatch: pytest.MonkeyPatch, structure: Structure) -> None:
    """The payload still passes the library hook (its backstop for marked fields).

    The *shape reduction itself* is this module's own local redaction (module
    docstring, review round 2); the spy proves the hook runs over the finished
    payload on the way out.
    """
    calls: list[object] = []
    real = unsupported.redacted_payload

    def spy(payload: object) -> object:
        calls.append(payload)
        return real(payload)

    monkeypatch.setattr(unsupported, "redacted_payload", spy)
    unsupported.structure_snippet(structure.all_controls[MACHINE])

    assert len(calls) == 1
    assert calls[0] == {
        "type": "MyFutureType",
        "state_names": ["level"],
        "detail_shape": {"empty": "null", "flag": "bool", "label": "str"},
    }


def test_details_keys_that_are_not_schema_keys_never_reach_the_snippet() -> None:
    """Review 4: a details tree keyed by a uuid or by project text leaks neither.

    Card goal 2 / security row: the snippet must not leak "names, rooms, uuids,
    serial, users" — so ``_detail_shape`` keeps only schema-shaped keys
    (``_SCHEMA_KEY``: ASCII identifier, camelCase or snake_case) and replaces
    every other key with the fixed placeholder.
    """
    document = {
        "controls": {
            MACHINE: {
                "name": "Future Thing",
                "type": "MyFutureType",
                "uuidAction": MACHINE,
                "states": {},
                "details": {
                    "0f1e2d3c-1234-5678-9abcdef01234": {"text": "Kitchen"},
                    "Living Room": 1,
                    "ünbekannt": True,
                    "maxTemp": 50,
                    "a1b2c3d4e5f60718293a4b5c6d7e8f90": 2,
                },
            }
        }
    }
    parsed = parse_structure(json.dumps(document).encode())
    snippet = unsupported.structure_snippet(parsed.all_controls[MACHINE])

    for leaked in ("0f1e2d3c", "9abcdef01234", "a1b2c3d4", "Living Room", "ünbekannt", "Kitchen"):
        assert leaked not in snippet, leaked
    shape = json.loads(snippet)["detail_shape"]
    assert shape["maxTemp"] == "number"
    assert shape["<key>"] in ("number", "bool", {"text": "str"})  # the three stand-ins collapsed to one


@pytest.mark.usefixtures("loaded_platform_schemas")
def test_the_type_level_rule_excludes_supported_types_the_plan_flags() -> None:
    """Non-vacuity guard for the type-level rule: a known type builds no "Unsupported" sensor.

    The plan's per-instance ``unmatched`` lists a control whose row a ``predicate``
    declines (an empty ``Radio``, a ``WindowMonitor`` whose entity is its contacts);
    the sensor must not follow it there — only a type with **no row at all** is
    unsupported (``registry.type_unsupported_controls``, module docstring).
    """
    from custom_components.loxone_miniserver.registry import type_unsupported_controls, unmatched_controls

    document = {
        "controls": {
            RADIO: {"name": "Empty Radio", "type": "Radio", "uuidAction": RADIO, "states": {}, "details": {}},
            SAUNA: {"name": "Sauna", "type": "Sauna", "uuidAction": SAUNA, "states": {}, "details": {}},
        }
    }
    parsed = parse_structure(json.dumps(document).encode())

    unsupported_uuids = {control.uuid for control in type_unsupported_controls(parsed)}
    assert unsupported_uuids == {SAUNA}  # Radio is a known type: never an "Unsupported" sensor
    assert RADIO in {control.uuid for control in unmatched_controls(parsed)}  # the plan does flag it per-instance


def test_the_sensor_description_is_the_frozen_shape() -> None:
    """The card's frozen schema: sensor, diagnostic, off by default, id ``<uuidAction>-unsupported``."""
    description = unsupported.UNSUPPORTED_SCHEMA
    assert isinstance(description, SensorEntityDescription)
    assert description.entity_category is EntityCategory.DIAGNOSTIC
    assert description.entity_registry_enabled_default is False
    assert description.translation_key == "unsupported_control"
    assert description.state_keys == ()
    assert description.unique_id_fn(structure_control(_structure(), SAUNA)) == f"{SAUNA}-unsupported"
    assert unsupported.SCHEMAS == ()  # not a registry row: the module docstring says why


def _structure() -> Structure:
    """A parsed one-control structure for the pure description test."""
    document = {
        "controls": {
            SAUNA: {
                "name": "Attic Sauna",
                "type": "Sauna",
                "uuidAction": SAUNA,
                "states": {"temp": P + "000000000000d802"},
                "details": {},
            }
        }
    }
    return parse_structure(json.dumps(document).encode())


def structure_control(structure: Structure, uuid: str) -> Control:
    """One Control out of a parsed house."""
    return structure.all_controls[uuid]
