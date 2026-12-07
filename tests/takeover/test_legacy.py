"""The legacy-entry reader and classifier (WP-C.1).

Real ``hass``, real registries; only the stored legacy entries are built here
(``MockConfigEntry`` of the legacy domain, which loads without its code —
R8 §2.1). Fixture-variant coverage lives in ``test_boot.py``; this file pins
the classifier table, the credential sources, the serial fallback and the
token and password guarantees with hand-made entries.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver.compat.takeover.legacy import (
    DEFAULT_LEGACY_PORT,
    LEGACY_DOMAIN,
    LEGACY_TOKEN_KEYS,
    LegacyEntry,
    Variant,
    classify,
    read_legacy_entries,
    refusal_reason,
)
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

if TYPE_CHECKING:
    from homeassistant.helpers import device_registry as dr
    from homeassistant.helpers import entity_registry as er

#: Synthetic stand-in values (AGENTS.md rule 2): never a real host, credential
#: or token; assembled from fragments so no scanner mistakes them for the real
#: thing, which is also what the assertions below look for.
HOST = "miniserver.invalid"
PASSWORD = "vis" + "ualisation"
TOKEN = "sen" + "tinel-token"

#: The stored credentials of every hand-made entry here, in the mapping the
#: variant keeps them in (``storage-layout.md`` §1).
CREDENTIALS: dict[str, Any] = {
    "host": HOST,
    "port": 8080,
    "username": "test",
    "password": PASSWORD,
    "verify_ssl": False,
}

#: The four integration-owned token keys of a v5 entry (``storage-layout.md``
#: §1) with synthetic stand-in values, seeded into stored ``data`` so the
#: tests can show none of it reaches the reader's output.
TOKEN_KEYS: dict[str, Any] = {
    "token": TOKEN,
    "hash_alg": "sha256",
    "valid_until": 1_800_000_000,
    "unsecure_password": False,
}


def _add_legacy_entry(
    hass: HomeAssistant,
    *,
    version: int = 4,
    data: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
    unique_id: str | None = None,
) -> MockConfigEntry:
    """Add a stored legacy entry to *hass* and return it (not set up, never connected)."""
    entry = MockConfigEntry(
        domain=LEGACY_DOMAIN,
        title="PyLoxone",
        version=version,
        data={} if data is None else data,
        options={} if options is None else options,
        unique_id=unique_id,
    )
    entry.add_to_hass(hass)
    return entry


def _add_v5_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Add a stamped v5 entry: credentials in ``data``, unique id = serial (§1)."""
    return _add_legacy_entry(hass, version=5, data={**CREDENTIALS, **TOKEN_KEYS}, unique_id="504F94000001")


def _add_registry_entity(
    ent_reg: er.EntityRegistry,
    *,
    entity_id: str,
    unique_id: str,
    entry: MockConfigEntry,
    platform: str = LEGACY_DOMAIN,
) -> None:
    """Register a *platform* entity the way the legacy integration left it on disk."""
    ent_reg.async_get_or_create(
        domain=entity_id.split(".", 1)[0],
        platform=platform,
        unique_id=unique_id,
        suggested_object_id=entity_id.split(".", 1)[1],
        config_entry=entry,
    )


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        pytest.param(1, Variant.UPSTREAM_V1_V3, id="v1"),
        pytest.param(2, Variant.UPSTREAM_V1_V3, id="v2"),
        pytest.param(3, Variant.UPSTREAM_V1_V3, id="v3"),
        pytest.param(4, Variant.UPSTREAM_V4, id="v4"),
        pytest.param(6, Variant.UNKNOWN, id="v6-unknown"),
        pytest.param(9, Variant.UNKNOWN, id="v9-unknown"),
    ],
)
async def test_classify_by_entry_version(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    version: int,
    expected: Variant,
) -> None:
    """The version alone decides v1-v3, v4 and the unknown future shapes (R8 §2.3)."""
    entry = _add_legacy_entry(hass, version=version, options=dict(CREDENTIALS))
    assert classify(entry, entity_registry, device_registry) is expected


@pytest.fixture
def version_case(request: pytest.FixtureRequest) -> tuple[int, dict[str, Any], Variant]:
    """The (version, data, expected) case of the two stored shapes the version alone decides."""
    case: tuple[int, dict[str, Any], Variant] = request.param
    return case


@pytest.mark.parametrize(
    "version_case",
    [
        pytest.param((5, {}, Variant.LEGACY_V5), id="v5-wins-over-empty-data"),
        pytest.param((4, {"unexpected": "payload"}, Variant.UPSTREAM_V4), id="v4-with-data-is-still-v4"),
    ],
    indirect=True,
)
async def test_classify_version_five_is_the_stamped_shape(
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    version_case: tuple[int, dict[str, Any], Variant],
) -> None:
    """``version == 5`` is the stamped v5 shape; nothing outranks it (R8 §2.3).

    A v4 entry that carries ``data`` matches no stored shape in
    ``storage-layout.md`` §1; it stays v4 because its credentials are still
    read from ``options`` (the table's credential column decides).
    """
    version, data, expected = version_case
    entry = _add_legacy_entry(hass, version=version, data=data, options=dict(CREDENTIALS))
    assert classify(entry, entity_registry, device_registry) is expected


async def test_classify_smartmacherei_by_option_keys(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """The UDP option keys mark a smartmacherei v4 entry (R8 §2.3) [X]."""
    entry = _add_legacy_entry(
        hass,
        options={**CREDENTIALS, "udp_port": 7090, "auto_configure_udp": True},
    )
    assert classify(entry, entity_registry, device_registry) is Variant.SMARTMACHEREI


async def test_classify_smartmacherei_by_marker_entities_only(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """The connection-sensor suffixes mark it just as well, without any option key (R8 §2.3) [X]."""
    entry = _add_legacy_entry(hass, options=dict(CREDENTIALS))
    _add_registry_entity(entity_registry, entity_id="sensor.udp_status", unique_id="devkey-udp_status", entry=entry)
    assert classify(entry, entity_registry, device_registry) is Variant.SMARTMACHEREI


async def test_classify_marker_entities_of_other_platforms_do_not_count(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """A ``-ha_connected`` entity another integration registered does not make it smartmacherei."""
    entry = _add_legacy_entry(hass, options=dict(CREDENTIALS))
    _add_registry_entity(
        entity_registry,
        entity_id="sensor.ha_connected",
        unique_id="devkey-ha_connected",
        entry=entry,
        platform="some_other_integration",
    )
    assert classify(entry, entity_registry, device_registry) is Variant.UPSTREAM_V4


async def test_refusal_reason_refuses_smartmacherei_and_unknown_variants(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """smartmacherei and unrecognised versions abort with their keys; the known shapes proceed (R8 §2.3, owner call)."""
    refused = _add_legacy_entry(hass, options={**CREDENTIALS, "udp_port": 7090})
    unknown = _add_legacy_entry(hass, version=9, options=dict(CREDENTIALS))
    proceeds = _add_legacy_entry(hass, options=dict(CREDENTIALS))
    assert refusal_reason(classify(refused, entity_registry, device_registry)) == "smartmacherei_not_supported"
    assert refusal_reason(classify(unknown, entity_registry, device_registry)) == "unknown_variant_not_supported"
    assert refusal_reason(classify(proceeds, entity_registry, device_registry)) is None


async def test_read_v5_entry_takes_credentials_from_data_not_options(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """A stamped v5 entry keeps credentials in ``data`` and its serial as unique id (§1)."""
    entry = _add_legacy_entry(
        hass,
        version=5,
        data={**CREDENTIALS, **TOKEN_KEYS},
        options={"generate_scenes": True, "host": "stale-options-host"},
        unique_id="504F94000001",
    )
    (read,) = read_legacy_entries(hass)
    assert read == LegacyEntry(
        entry_id=entry.entry_id,
        title="PyLoxone",
        variant=Variant.LEGACY_V5,
        host=HOST,
        port=8080,
        username="test",
        password=PASSWORD,
        verify_ssl=False,
        serial="504F94000001",
        disabled_by=None,
        state=ConfigEntryState.NOT_LOADED,
    )


async def test_read_v4_entry_takes_credentials_from_options(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """Everything up to v4 keeps credentials in ``options`` with ``data == {}`` (§1)."""
    _add_legacy_entry(hass, version=4, options={**CREDENTIALS, "verify_ssl": True})
    (read,) = read_legacy_entries(hass)
    assert (read.variant, read.host, read.port, read.username, read.password, read.verify_ssl) == (
        Variant.UPSTREAM_V4,
        HOST,
        8080,
        "test",
        PASSWORD,
        True,
    )


async def test_read_serial_from_hub_device_identifier(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """Without a stamped unique id, the hub device's legacy identifier carries the serial (§2)."""
    entry = _add_legacy_entry(hass, version=4, options=dict(CREDENTIALS))
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(LEGACY_DOMAIN, "504F94000001")},
        model="Miniserver",
        name="PyLoxone",
    )
    (read,) = read_legacy_entries(hass)
    assert read.serial == "504F94000001"


async def test_read_serial_is_none_without_unique_id_or_hub_device(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """No unique id and no hub device: the serial is read on connect later (C.2, R8 §2.3)."""
    _add_legacy_entry(hass, version=4, options=dict(CREDENTIALS))
    (read,) = read_legacy_entries(hass)
    assert read.serial is None


async def test_read_serial_never_takes_a_control_identifier(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """Without a stamped unique id, only the hub (legacy model ``Miniserver``) gives a serial.

    A control device's legacy identifier is a ``uuidAction``
    (``storage-layout.md`` §2); returning it as a serial would be a guess.
    """
    entry = _add_legacy_entry(hass, version=4, options=dict(CREDENTIALS))
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(LEGACY_DOMAIN, "00000000-0000-0000-0000000000004001")},
        model="Dimmer",
        name="Dimmer 1",
    )
    (read,) = read_legacy_entries(hass)
    assert read.serial is None


async def test_read_stamped_unique_id_wins_over_the_device_identifier(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """A stamped serial on the entry is the serial; a hub device never overrides it."""
    entry = _add_legacy_entry(hass, version=5, data=dict(CREDENTIALS), unique_id="504F94000001")
    device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(LEGACY_DOMAIN, "504F94000002")},
        model="Miniserver",
        name="PyLoxone",
    )
    (read,) = read_legacy_entries(hass)
    assert read.serial == "504F94000001"


async def test_read_legacy_entries_is_empty_without_legacy_installs(
    hass: HomeAssistant,
) -> None:
    """A fresh Home Assistant has nothing to take over."""
    assert read_legacy_entries(hass) == []


async def test_read_two_entries_keeps_both_and_their_shared_uuid_entities(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """Both Miniservers are reported, each with its own serial; shared-uuid entities survive."""
    first = MockConfigEntry(
        domain=LEGACY_DOMAIN,
        title="PyLoxone (first)",
        version=5,
        data=dict(CREDENTIALS),
        unique_id="504F94000001",
    )
    second = MockConfigEntry(
        domain=LEGACY_DOMAIN,
        title="PyLoxone (second)",
        version=5,
        data=dict(CREDENTIALS),
        unique_id="504F94000002",
    )
    first.add_to_hass(hass)
    second.add_to_hass(hass)
    shared = "00000000-0000-0000-0000000000000001"
    _add_registry_entity(entity_registry, entity_id="light.first_dimmer", unique_id=shared, entry=first)
    _add_registry_entity(entity_registry, entity_id="light.second_dimmer", unique_id=shared, entry=second)
    first_read, second_read = read_legacy_entries(hass)
    assert (first_read.entry_id, first_read.serial) == (first.entry_id, "504F94000001")
    assert (second_read.entry_id, second_read.serial) == (second.entry_id, "504F94000002")


async def test_read_disabled_legacy_entry_reports_its_disabler_and_state(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """The flow must see a user-disabled entry as it is (R8 §6 test group 5)."""
    entry = MockConfigEntry(
        domain=LEGACY_DOMAIN,
        title="PyLoxone",
        version=4,
        options=dict(CREDENTIALS),
        disabled_by=ConfigEntryDisabler.USER,
    )
    entry.add_to_hass(hass)
    (read,) = read_legacy_entries(hass)
    assert (read.disabled_by, read.state) == (ConfigEntryDisabler.USER, ConfigEntryState.NOT_LOADED)


async def test_read_entry_without_a_stored_port_uses_the_spec_default(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """A stored entry missing ``port`` reads the documented default of 8080 (§1)."""
    options = {key: value for key, value in CREDENTIALS.items() if key != "port"}
    _add_legacy_entry(hass, version=4, options=options)
    (read,) = read_legacy_entries(hass)
    assert read.port == DEFAULT_LEGACY_PORT


@pytest.mark.parametrize(
    "port",
    [
        pytest.param("not-a-port", id="text"),
        pytest.param(None, id="null"),
        pytest.param(True, id="bool"),
        pytest.param(8080.9, id="float"),
        pytest.param([8080], id="list"),
    ],
)
async def test_read_entry_with_a_junk_port_is_skipped_with_a_reason(
    caplog: pytest.LogCaptureFixture,
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
    port: object,
) -> None:
    """A port that is not an integer is never guessed: the entry is refused, by name."""
    entry = _add_legacy_entry(hass, version=4, options={**CREDENTIALS, "port": port})
    assert read_legacy_entries(hass) == []
    warnings = [record.message for record in caplog.get_records("call") if record.levelno >= logging.WARNING]
    assert len(warnings) == 1
    assert entry.entry_id in warnings[0]
    # the reason names the entry and its stored port, never its credentials
    assert PASSWORD not in warnings[0]
    assert HOST not in warnings[0]


async def test_read_skips_only_the_malformed_entry(
    caplog: pytest.LogCaptureFixture,
    hass: HomeAssistant,
    device_registry: dr.DeviceRegistry,
    entity_registry: er.EntityRegistry,
) -> None:
    """One broken install must not hide the healthy one (review 3): the menu still lists it."""
    before = _add_legacy_entry(hass, version=5, data=dict(CREDENTIALS), unique_id="504F94000001")
    _add_legacy_entry(hass, version=5, data={**CREDENTIALS, "port": None}, unique_id="504F94000002")
    after = _add_legacy_entry(hass, version=5, data=dict(CREDENTIALS), unique_id="504F94000003")
    read = read_legacy_entries(hass)
    # the malformed entry sits between two healthy ones: both are still read
    assert [entry.entry_id for entry in read] == [before.entry_id, after.entry_id]
    assert [entry.serial for entry in read] == ["504F94000001", "504F94000003"]


async def test_read_entry_without_verify_ssl_defaults_to_validating(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """A missing ``verify_ssl`` means "default on" (§1), not "off"."""
    options = {key: value for key, value in CREDENTIALS.items() if key != "verify_ssl"}
    _add_legacy_entry(hass, version=4, options=options)
    (read,) = read_legacy_entries(hass)
    assert read.verify_ssl is True


async def test_token_keys_never_reach_the_result_or_the_repr(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, entity_registry: er.EntityRegistry
) -> None:
    """The legacy token is not copied (R8 §2.3, §7.2 R5) and the password is redacted.

    The stored v5 entry carries every token key with a sentinel value; none of
    them may appear in the reader's output or its ``repr``, and no
    :class:`LegacyEntry` field could hold one even if the code tried.
    """
    _add_v5_entry(hass)
    (read,) = read_legacy_entries(hass)
    assert repr(read) == (
        "LegacyEntry(entry_id='" + read.entry_id + "', title='PyLoxone', variant=<Variant.LEGACY_V5: 'legacy_v5'>, "
        f"host='{HOST}', port=8080, username='test', password='**redacted**', verify_ssl=False, "
        "serial='504F94000001', disabled_by=None, state=<ConfigEntryState.NOT_LOADED: 'not_loaded'>)"
    )
    assert TOKEN not in repr(read)
    assert all(field.name not in LEGACY_TOKEN_KEYS for field in LegacyEntry.__dataclass_fields__.values())
