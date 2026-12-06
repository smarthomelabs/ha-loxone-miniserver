"""Live pass vs. reload on the real platform packages (WP-B.25 review 2).

The reviewer's oracle: deploy an overlay through the running entry and
compare the registries with what a reload builds — the same entity ids,
unique ids and devices, including the extras the platform packages add
besides the plan rows (window contacts, per-platform sensors). Every test
here loads the integration's own ``PLATFORMS`` (no dummy rows), because
the gap review 2 found is exactly outside the dummy population.
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from custom_components.loxone_miniserver import unsupported
from custom_components.loxone_miniserver.const import DOMAIN
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from tests.conftest import FAKE_SERIAL
from tests.dynamic.conftest import ANNEX, ANNEX_CONTROL, HALL, Deployer, settle, watch
from tests.helpers import wait_until

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import Loxapp3With, SetupIntegration

#: Overlays the review lists as diverging between the live path and a reload.
DIVERGING_OVERLAYS = ("B.11", "B.13", "parity")

#: The synthetic ``weatherServer`` section, the same fixture the weather platform tests inject.
WEATHER_SECTION = Path(__file__).resolve().parent.parent / "fixtures" / "weather" / "B.23.json"

#: The ``notifications`` global state, the same synthetic uuid the sensor platform tests use.
NOTIFICATIONS_STATE = "00000000-0000-0000-000000000000d161"


@pytest.fixture
async def loaded_all(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> MockConfigEntry:
    """The entry loaded with the integration's real platform list — the full build a restart performs."""
    await setup_integration(hass, mock_config_entry)
    return mock_config_entry


#: What each section adds to the registry when it arrives with a deploy and no other payload:
#: the ``notifications`` state its hub sensor and event, the weather section nothing — its entity
#: waits for the first weather table (``weather.md`` §1, ``LC-B.23-1``, owner 2026-11-20).
SECTION_ROWS: Final = {
    "weatherServer": frozenset(),
    "notifications": frozenset({NOTIFICATIONS_STATE, f"{FAKE_SERIAL}-loxone_notifications"}),
}

#: One entity row of the comparison: ``(entity id, unique id, platform, owning device's loxone uuids)``.
type _EntityRow = tuple[str, str, str, tuple[str, ...] | None]


def _registry_state(
    hass: HomeAssistant, entry: MockConfigEntry
) -> tuple[tuple[_EntityRow, ...], tuple[tuple[str, ...], ...]]:
    """Return ``(entities, devices)`` as the registries present them: ids, unique ids, platforms, owning devices.

    Device ids are random per write, so an entity's owner is named by its
    ``loxone_miniserver`` identifiers instead; foreign identifiers are not
    this integration's account.
    """
    devices = dr.async_get(hass)
    owned = {
        device.id: tuple(sorted(value for domain, value in device.identifiers if domain == "loxone_miniserver"))
        for device in dr.async_entries_for_config_entry(devices, entry.entry_id)
    }
    entities = er.async_get(hass)
    rows: list[_EntityRow] = [
        (
            registered.entity_id,
            registered.unique_id or "",
            str(registered.platform),
            owned.get(registered.device_id) if registered.device_id is not None else None,
        )
        for registered in er.async_entries_for_config_entry(entities, entry.entry_id)
    ]
    return (tuple(sorted(rows)), tuple(sorted(owned.values())))


@pytest.mark.parametrize("overlay", DIVERGING_OVERLAYS)
async def test_a_deployed_overlay_lands_exactly_what_a_reload_builds(  # noqa: PLR0913 - overlay joins the standard set
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    loxapp3_with: Loxapp3With,
    overlay: str,
) -> None:
    """Review 2: after the settled pass the registries equal the reload's, with no duplicates.

    Entity ids, unique ids and devices alike.
    """
    before = _registry_state(hass, loaded_all)
    watch_before = watch(loaded_all, hass)

    full = loxapp3_with(overlay)
    deploy.deploy(lambda doc: doc.update(deepcopy(full)))
    await settle(hass, loaded_all)
    await wait_until(lambda: loaded_all.state is ConfigEntryState.LOADED)  # the settled pass reloaded the entry
    await hass.async_block_till_done()
    assert watch(loaded_all, hass) is not watch_before  # the pass ended in a reload, seen on the fresh watch
    live = _registry_state(hass, loaded_all)

    await hass.config_entries.async_reload(loaded_all.entry_id)
    await hass.async_block_till_done()
    assert live == _registry_state(hass, loaded_all)

    # The overlay really arrived (the comparison above is not two equal nothings) and every
    # (platform, unique id) is unique across all platforms, not just within one.
    assert len(live[0]) > len(before[0])
    assert len({(unique_id, platform) for _, unique_id, platform, _ in live[0]}) == len(live[0])


@pytest.mark.parametrize("section", ["weatherServer", "notifications"])
async def test_a_deployed_structure_section_lands_exactly_what_a_reload_builds(
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    section: str,
) -> None:
    """Review r2-1: sections no control and no plan row carries move the same reload trigger.

    ``weatherServer`` is what arms the weather platform's watch (the entity
    itself waits for the first table, ``weather.md`` §1); the ``notifications``
    global state is what the sensor and event
    platforms build their hub rows from. Both arrive with a deploy, not with a
    control, and must land live exactly as a reload builds them.

    B.29's health pass adds its hub rows after the first ``/jdev/sys/info`` reply, which can
    land at any moment around this test; the baseline is taken only once they exist, so
    ``grown`` compares what the deploy brought and nothing else.
    """
    await wait_until(
        lambda: any(
            unique_id.startswith(f"{FAKE_SERIAL}-health_")
            for _, unique_id, _, _ in _registry_state(hass, loaded_all)[0]
        )
    )
    before = _registry_state(hass, loaded_all)
    watch_before = watch(loaded_all, hass)

    def mutate(doc: dict[str, Any]) -> None:
        if section == "weatherServer":
            doc["weatherServer"] = json.loads(WEATHER_SECTION.read_text(encoding="utf-8"))
        else:
            doc["globalStates"]["notifications"] = NOTIFICATIONS_STATE

    deploy.deploy(mutate)
    await settle(hass, loaded_all)
    await wait_until(lambda: loaded_all.state is ConfigEntryState.LOADED)
    await hass.async_block_till_done()
    assert watch(loaded_all, hass) is not watch_before  # the settled pass reloaded on the extras signature
    live = _registry_state(hass, loaded_all)

    await hass.config_entries.async_reload(loaded_all.entry_id)
    await hass.async_block_till_done()
    assert live == _registry_state(hass, loaded_all)

    # The section really arrived (the reload trigger above); what rows follow is each platform's
    # own rule, not this gate's: the notifications state its hub rows, the weather section none,
    # because its entity waits for the first weather table (§1, ``LC-B.23-1``, owner 2026-11-20).
    grown = {unique_id for _, unique_id, _, _ in live[0]} - {unique_id for _, unique_id, _, _ in before[0]}
    assert grown == SECTION_ROWS[section]


async def test_a_kept_control_whose_type_changed_is_reconciled(
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Review 2: a kept control whose type changed is in ``changed``, not ``added`` — its rows still reconcile.

    The expected shape is read from the fixture's own ``Pushbutton`` control
    (no invented type), and the old switch rows stay in the registry the way
    a restart leaves them — the promise tested is live equality with reload.
    """
    before = _registry_state(hass, loaded_all)

    deploy.deploy(lambda doc: doc["controls"][HALL].__setitem__("type", "Pushbutton"))
    await settle(hass, loaded_all)
    await wait_until(lambda: loaded_all.state is ConfigEntryState.LOADED)
    await hass.async_block_till_done()
    live = _registry_state(hass, loaded_all)

    # ``changed`` alone built rows the old plan never had for this control.
    hall_uids_before = {unique_id for _, unique_id, _, _ in before[0] if unique_id.startswith(HALL)}
    hall_uids_live = {unique_id for _, unique_id, _, _ in live[0] if unique_id.startswith(HALL)}
    assert hall_uids_live - hall_uids_before

    await hass.config_entries.async_reload(loaded_all.entry_id)
    await hass.async_block_till_done()
    assert live == _registry_state(hass, loaded_all)


async def test_a_pure_removal_never_reloads_the_entry(
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The cheap live path stays for removals: the gate permits one, the entry is never reloaded for it."""
    watch_before = watch(loaded_all, hass)
    deploy.deploy(lambda doc: doc["controls"].pop(HALL))
    await settle(hass, loaded_all)
    await hass.async_block_till_done()
    assert loaded_all.state is ConfigEntryState.LOADED
    # A reload rebuilds the watch on entry setup: the same object means no reload ran.
    assert watch(loaded_all, hass) is watch_before


async def test_an_arrived_control_lands_live_without_a_reload(
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Audit M4: a plain arrival builds its rows through the stored callbacks, no reload.

    Devices and entities for the Annex switch appear with the settled pass,
    the watch object survives (a reload rebuilds it), and no entity of the
    entry blinks ``unavailable`` on the way — the pass adds, it never unloads.
    """
    before = _registry_state(hass, loaded_all)
    watch_before = watch(loaded_all, hass)

    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    await settle(hass, loaded_all)
    await wait_until(lambda: ANNEX in {unique_id for _, unique_id, _, _ in _registry_state(hass, loaded_all)[0]})

    assert loaded_all.state is ConfigEntryState.LOADED
    assert watch(loaded_all, hass) is watch_before  # no reload: the same watch object

    grown = {unique_id for _, unique_id, _, _ in _registry_state(hass, loaded_all)[0]} - {
        unique_id for _, unique_id, _, _ in before[0]
    }
    assert grown == {ANNEX}

    # Every row that had a state before still has its state: the live pass
    # adds; nothing is unloaded, so nothing blinks unavailable (disabled rows
    # and rows waiting for their first report carry no state, before and
    # after alike — the comparison is state-to-state).
    states_before = {entity_id: hass.states.get(entity_id) for entity_id, *_ in before[0]}
    for entity_id, *_ in _registry_state(hass, loaded_all)[0]:
        was = states_before.get(entity_id)
        if was is None:
            continue
        now = hass.states.get(entity_id)
        assert now is not None, entity_id
        assert now.state != STATE_UNAVAILABLE, entity_id
        assert now.state == was.state, entity_id


#: A uuid for the unknown-type control of the unsupported-sensor test.
FUTURE_UUID = "504F9400000100000f001"

#: A control of a type no registry row lists.
FUTURE_CONTROL: dict[str, object] = {
    "name": "Time Machine",
    "type": "MyFutureType",
    "uuidAction": FUTURE_UUID,
    "room": "00000000-0000-0000-0000000000000102",
    "isOnline": True,
    "details": {},
}


async def test_an_arrived_unknown_type_gets_its_unsupported_sensor_live(
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
) -> None:
    """Audit M4: an unknown type no registry row lists gets WP-B.26's sensor live."""
    registry = er.async_get(hass)
    watch_before = watch(loaded_all, hass)
    deploy.deploy(lambda doc: doc["controls"].update({FUTURE_UUID: FUTURE_CONTROL}))
    await settle(hass, loaded_all)

    assert watch(loaded_all, hass) is watch_before  # no reload
    unique_id = f"{FUTURE_UUID}-{unsupported.UNSUPPORTED_SCHEMA.key}"
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    assert entity_id is not None
    record = registry.async_get(entity_id)
    assert record is not None
    assert record.disabled_by is not None  # the diagnostic sensor is disabled by default
    assert record.device_id is not None
    device = dr.async_get(hass).async_get(record.device_id)
    assert device is not None
    assert (DOMAIN, FUTURE_UUID) in device.identifiers


async def test_an_arrival_whose_record_already_exists_is_not_added_twice(
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
) -> None:
    """Audit M4 guards: a moved-in record (takeover) survives the live pass untouched.

    Both registry guards run here: the planned row of the Annex switch and the
    ``Unsupported`` sensor of the future-type control already have registry
    records when they arrive, so the pass builds neither again - the existing
    records (and their hand-written entity ids) keep standing.
    """
    registry = er.async_get(hass)
    moved_uid = ANNEX
    registry.async_get_or_create(
        str(Platform.SWITCH),
        DOMAIN,
        moved_uid,
        suggested_object_id="moved annex",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    registry.async_get_or_create(
        str(Platform.SENSOR),
        DOMAIN,
        f"{FUTURE_UUID}-{unsupported.UNSUPPORTED_SCHEMA.key}",
        suggested_object_id="moved unsupported",
    )
    watch_before = watch(loaded_all, hass)

    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    deploy.deploy(lambda doc: doc["controls"].update({FUTURE_UUID: FUTURE_CONTROL}))
    await settle(hass, loaded_all)

    assert watch(loaded_all, hass) is watch_before  # no reload
    annex_id = registry.async_get_entity_id(str(Platform.SWITCH), DOMAIN, moved_uid)
    assert annex_id is not None
    assert "moved" in annex_id  # the record the pass skipped, not a new one
    future_id = registry.async_get_entity_id(
        str(Platform.SENSOR), DOMAIN, f"{FUTURE_UUID}-{unsupported.UNSUPPORTED_SCHEMA.key}"
    )
    assert future_id is not None
    assert "moved" in future_id


async def test_arrivals_on_an_entry_without_those_platforms_build_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    deploy: Deployer,
) -> None:
    """A platform the entry never forwarded has no stored callback: the pass adds nothing, loudly or otherwise.

    No device either (audit P.2 minor 9): the arrivals' devices are created
    only for rows a stored callback can build, so no device is left carrying
    nothing.
    """
    await setup_integration(hass, mock_config_entry, platforms=[Platform.BINARY_SENSOR])
    registry = er.async_get(hass)
    deploy.deploy(lambda doc: doc["controls"].update(ANNEX_CONTROL))
    deploy.deploy(lambda doc: doc["controls"].update({FUTURE_UUID: FUTURE_CONTROL}))
    await settle(hass, mock_config_entry)

    devices = dr.async_get(hass)
    for uuid in (ANNEX, FUTURE_UUID):
        assert devices.async_get_device_by_identifier((DOMAIN, uuid), mock_config_entry.entry_id) is None, uuid

    assert registry.async_get_entity_id(str(Platform.SWITCH), DOMAIN, ANNEX) is None
    assert (
        registry.async_get_entity_id(
            str(Platform.SENSOR), DOMAIN, f"{FUTURE_UUID}-{unsupported.UNSUPPORTED_SCHEMA.key}"
        )
        is None
    )


#: Controls-only overlays a running entry receives as a deploy (the platform packages' fixtures).
#: B.11 and B.13 are left out: they move a kept control's type and reload by design
#: (``test_a_deployed_overlay_lands_exactly_what_a_reload_builds`` covers them).
LIVE_OVERLAYS: Final = tuple(f"B.{number}" for number in range(6, 23) if f"B.{number}" not in DIVERGING_OVERLAYS)

#: One entity row of the full comparison: what the owner sees of the record.
type _FullEntityRow = tuple[str, str, str, tuple[str, ...] | None, str | None, str | None, str | None, str | None]

#: One device row of the full comparison: identifiers, name, area, parent identifiers, model.
type _FullDeviceRow = tuple[tuple[str, ...], str | None, str | None, tuple[str, ...] | None, str | None]


def _full_registry_state(
    hass: HomeAssistant, entry: MockConfigEntry
) -> tuple[tuple[_FullEntityRow, ...], tuple[_FullDeviceRow, ...]]:
    """Entity and device rows with everything a live add could get wrong (audit P.2 7b, review E6).

    Beyond :func:`_registry_state`: each entity's disabled state, category,
    original name and translation key; each device's name, area, parent and
    model.
    """
    devices = dr.async_get(hass)
    entry_devices = dr.async_entries_for_config_entry(devices, entry.entry_id)

    def ids(device_id: str | None) -> tuple[str, ...] | None:
        device = devices.async_get(device_id) if device_id is not None else None
        if device is None:
            return None
        return tuple(sorted(value for domain, value in device.identifiers if domain == DOMAIN))

    entity_rows: list[_FullEntityRow] = [
        (
            record.entity_id,
            record.unique_id or "",
            str(record.platform),
            ids(record.device_id),
            None if record.disabled_by is None else str(record.disabled_by),
            None if record.entity_category is None else str(record.entity_category),
            None if record.original_name is None else str(record.original_name),
            record.translation_key,
        )
        for record in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    ]
    device_rows: list[_FullDeviceRow] = [
        (
            ids(device.id) or (),
            device.name,
            device.area_id,
            ids(device.via_device_id),
            device.model,
        )
        for device in entry_devices
    ]
    return (tuple(sorted(entity_rows)), tuple(sorted(device_rows, key=repr)))


@pytest.mark.parametrize("overlay", LIVE_OVERLAYS)
async def test_the_live_arrival_matches_what_a_reload_builds(  # noqa: PLR0913 - overlay joins the standard set
    hass: HomeAssistant,
    loaded_all: MockConfigEntry,
    deploy: Deployer,
    freezer: FrozenDateTimeFactory,
    loxapp3_with: Loxapp3With,
    overlay: str,
) -> None:
    """Audit M4 parity without a reload in between: the live add equals the reload, field by field.

    A controls-only deploy lands through the stored platform callbacks (the
    watch object survives: no reload ran); only then is the entry reloaded and
    the two registry pictures compared — entity ids, unique ids, platforms,
    owning devices, disabled state, category, names, translation keys, and the
    devices' names, areas, parents and models.
    """
    before = _full_registry_state(hass, loaded_all)
    watch_before = watch(loaded_all, hass)

    full = loxapp3_with(overlay)
    deploy.deploy(lambda doc: doc.update(deepcopy(full)))
    await settle(hass, loaded_all)
    await wait_until(lambda: _full_registry_state(hass, loaded_all) != before)
    await hass.async_block_till_done()
    assert loaded_all.state is ConfigEntryState.LOADED
    assert watch(loaded_all, hass) is watch_before  # landed live: no reload rebuilt the watch
    live = _full_registry_state(hass, loaded_all)

    await hass.config_entries.async_reload(loaded_all.entry_id)
    await hass.async_block_till_done()

    assert live == _full_registry_state(hass, loaded_all)
    assert len(live[0]) > len(before[0])  # the overlay really arrived
