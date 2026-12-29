"""The legacy ``loxone.*`` service aliases (WP-C.6, R8 §4.1, spec §1).

Every assertion goes through a real ``hass.services.async_call(..., blocking=True)``
on the **legacy** name and lands on the fake Miniserver or the real registries:
the command the device received, the ``call_service`` event and its context, the
created area. Nothing inspects the shim internals for behaviour.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from custom_components.loxone_miniserver import services
from custom_components.loxone_miniserver.compat.takeover import CONF_LEGACY_COMPAT, TAKEOVER_DATA_KEY
from custom_components.loxone_miniserver.compat.takeover.shims import (
    LEGACY_SERVICE_MAP,
    async_reassess_legacy_aliases,
    async_remove_legacy_aliases,
)
from custom_components.loxone_miniserver.const import CONF_CREATE_AREAS, DOMAIN
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState, UnknownEntry
from homeassistant.const import ATTR_ENTITY_ID, EVENT_CALL_SERVICE, EVENT_HOMEASSISTANT_STARTED, Platform
from homeassistant.core import Context, Event, HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry
from tests.services.conftest import BLIND, VAULT, entity_id, writes

# loxone_fake_config is this suite's fixture override: importing it here registers it.
from tests.takeover.shims_helpers import (  # noqa: F401
    LEGACY_ID,
    TEST_CODE,
    loxone_fake_config,
    save_compat,
    taken_over_entry,
)

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from homeassistant.auth.models import User
    from tests.conftest import EntryFactory, SetupIntegration

# The frozen alias names of spec §1, stated from the spec here, not read from the map.
SPEC_ALIASES = {
    "event_websocket_command",
    "event_secured_websocket_command",
    "sync_areas",
    "reload",
    "refresh_token",
    "enable_sun_automation",
    "disable_sun_automation",
    "quick_shade",
}

LIVING_ROOM = "Living Room"


async def set_up(
    hass: HomeAssistant,
    harness: MiniserverHarness,
    entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
    *,
    options: dict[str, object] | None = None,
) -> MockConfigEntry:
    """A taken-over entry, compat on (the D11 default), with the cover platform the entity aliases target."""
    entry = taken_over_entry(harness, entry_factory)
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={CONF_LEGACY_COMPAT: True, **(options or {})})
    await setup_integration(hass, entry, platforms=[Platform.COVER])
    return entry


def add_legacy_entry(hass: HomeAssistant, *, disabled_by: ConfigEntryDisabler | None = None) -> MockConfigEntry:
    """A ``loxone``-domain config entry, added but not set up (that domain has no code here)."""
    legacy = MockConfigEntry(domain="loxone", entry_id="legacy-live", title="PyLoxone", disabled_by=disabled_by)
    legacy.add_to_hass(hass)
    return legacy


async def fire_started(hass: HomeAssistant) -> None:
    """Run the ``homeassistant_started`` alias re-check (the test harness booted already)."""
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()


def new_writes(harness: MiniserverHarness, before: int) -> list[str]:
    """The plain io writes the device received since ``before = len(writes(harness))``."""
    return writes(harness)[before:]


def test_the_legacy_service_map_is_c6_whole_table() -> None:
    """C.6 builds every alias from this table — rows, targets and field renames included (§1).

    Moved from ``tests/services/test_registration.py`` with the table (WP-P.20,
    review P.20 item 3): the table lives in the shim now.
    """
    assert LEGACY_SERVICE_MAP == {
        # device -> entity_id: the legacy field held an entity id (owner decision, review M2/Q1);
        # the rename is the one _LEGACY_FIELD_RENAMES table, referenced here, not restated.
        "event_websocket_command": ("loxone_miniserver", "send_command", {"device": "entity_id"}),
        "event_secured_websocket_command": ("loxone_miniserver", "send_secured_command", {"device": "entity_id"}),
        "enable_sun_automation": ("loxone_miniserver", "enable_sun_automation", {}),
        "disable_sun_automation": ("loxone_miniserver", "disable_sun_automation", {}),
        "quick_shade": ("loxone_miniserver", "quick_shade", {}),
        # HA's own entry reload; the id naming follows §2 (legacy id while legacy_compat is on).
        "reload": ("homeassistant", "reload_config_entry", {"entry_id": "entry_id"}),
        # Not a service: the alias runs the foundation §1.4 area pass once, honouring its own
        # create_areas (devices.async_apply_room_areas); the alias owns no logic (§1).
        "sync_areas": ("loxone_miniserver", None, {"create_areas": "create_areas"}),
        # The no-op alias (owner decision O5 default): nothing to refresh in the new session.
        "refresh_token": (None, None, {}),
    }


def test_the_alias_table_lives_in_the_shim_and_core_keeps_none() -> None:
    """Review P.20 item 3: the core-bound ``services.py`` names no ``loxone`` alias table.

    Only the shim reads the table, so it moved with the shim; the rename
    column still *is* the core actions' one rename table (review M2/Q1), not
    a copy of it. Non-vacuous: with the table back in ``services.py`` the
    first assertion fails.
    """
    assert not hasattr(services, "LEGACY_SERVICE_MAP")
    for row in ("event_websocket_command", "event_secured_websocket_command"):
        assert LEGACY_SERVICE_MAP[row][2] is services._LEGACY_FIELD_RENAMES  # noqa: SLF001 - the one shared table


async def test_every_alias_is_registered_for_a_taken_over_entry(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Every name of spec §1's table exists under the legacy domain after a taken-over setup."""
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert entry.state is ConfigEntryState.LOADED
    registered = set(hass.services.async_services().get("loxone", set()))
    assert registered >= SPEC_ALIASES
    assert registered == set(LEGACY_SERVICE_MAP)  # the spec table and B.28's map are one frozen set


async def test_no_alias_for_a_fresh_install(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """No takeover record and no ``loxone`` entry: the aliases are not this user's world (§1)."""
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.COVER])
    assert entry.state is ConfigEntryState.LOADED
    await fire_started(hass)
    assert "loxone" not in hass.services.async_services()


async def test_no_alias_while_a_loxone_entry_is_loaded(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A loaded legacy entry owns the namespace: no alias, even for a taken-over entry (§1)."""
    legacy = add_legacy_entry(hass)
    legacy.mock_state(hass, ConfigEntryState.LOADED)
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    await fire_started(hass)
    assert "loxone" not in hass.services.async_services()


async def test_no_alias_for_a_fresh_entry_beside_a_disabled_legacy_entry(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Owner decision (review round 1): a fresh entry beside a disabled legacy entry gets none."""
    entry = loxone_entry_factory(loxone_harness)
    await setup_integration(hass, entry, platforms=[Platform.COVER])
    assert "loxone" not in hass.services.async_services()
    add_legacy_entry(hass, disabled_by=ConfigEntryDisabler.USER)
    await fire_started(hass)
    assert "loxone" not in hass.services.async_services()
    assert entry.state is ConfigEntryState.LOADED


async def test_no_alias_while_a_legacy_entry_is_enabled_but_not_loaded(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The startup race (review H1): an enabled, not-yet-loaded legacy entry owns its namespace."""
    add_legacy_entry(hass)  # enabled (disabled_by is None), NOT_LOADED: our setup can win the race today
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    await fire_started(hass)
    assert "loxone" not in hass.services.async_services()


async def test_the_alias_home_reacts_to_the_config_entry_signals_alone(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """No started event, no entry hook: add/disable of any entry re-decides the aliases (P.18).

    The dispatcher listener registered by ``async_setup_legacy_shims`` is the
    alias home's ear for the foreign domain: the legacy entry appearing (ADDED)
    takes the namespace back and disabling it (UPDATED) hands it back — with
    nothing but config-entry signals, which is all the overlay will have.
    """
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert set(hass.services.async_services().get("loxone", set())) >= SPEC_ALIASES
    # The real add path (not add_to_hass's back door): ConfigEntries.async_add dispatches ADDED.
    legacy = MockConfigEntry(domain="loxone", entry_id="legacy-live", title="PyLoxone")
    await hass.config_entries.async_add(legacy)
    await hass.async_block_till_done()
    assert "loxone" not in hass.services.async_services()
    await hass.config_entries.async_set_disabled_by(legacy.entry_id, ConfigEntryDisabler.USER)  # UPDATED
    await hass.async_block_till_done()
    assert set(hass.services.async_services().get("loxone", set())) >= SPEC_ALIASES


async def test_removal_leaves_a_foreign_handler_in_place(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The reclaim removes only a service whose handler is still ours (review H1, R8 §2.5 step 1)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    seen: list[ServiceCall] = []

    async def foreign(call: ServiceCall) -> None:  # the legacy integration took its own name back
        seen.append(call)

    hass.services.async_register("loxone", "event_websocket_command", foreign)
    async_remove_legacy_aliases(hass)
    assert hass.services.has_service("loxone", "event_websocket_command")
    assert not hass.services.has_service("loxone", "sync_areas")  # ours are gone
    await hass.services.async_call("loxone", "event_websocket_command", {}, blocking=True)
    assert len(seen) == 1  # and the survivor is the foreign handler, not a ghost of ours


async def test_removing_the_entry_removes_the_aliases(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Review L5: the last taken-over entry leaving the install ends the window —
    after ``async_remove`` no ``loxone`` service of the map answers anymore.
    """
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert hass.services.has_service("loxone", "quick_shade")
    await hass.config_entries.async_remove(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert not any(hass.services.has_service("loxone", name) for name in LEGACY_SERVICE_MAP), (
        "the entry is gone, yet a loxone.* alias still answers"
    )


async def test_the_aliases_follow_the_compat_option_both_directions(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Owner decision (review H2/Q3): option off removes all eight, on registers them, through the real flow."""
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert hass.services.has_service("loxone", "quick_shade")
    await save_compat(hass, entry, value=False)
    assert not any(hass.services.has_service("loxone", name) for name in LEGACY_SERVICE_MAP), (
        "legacy_compat is off, yet a loxone.* alias still answers"
    )
    await save_compat(hass, entry, value=True)
    assert set(hass.services.async_services().get("loxone", set())) == set(LEGACY_SERVICE_MAP)


async def test_alias_reaches_the_fake_miniserver_as_the_right_io_command(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The raw-command alias forwards to ``send_command``, which sends the write to the device."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    before = len(writes(loxone_harness))
    await hass.services.async_call("loxone", "event_websocket_command", {"uuid": BLIND, "value": "on"}, blocking=True)
    assert new_writes(loxone_harness, before) == [f"{BLIND}/on"]


async def test_alias_preserves_the_caller_context(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The forwarded call runs under the caller's context, not a fresh one (R8 §4.1)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    captured: list[tuple[str, str, Context]] = []

    @callback
    def capture(event: Event) -> None:
        captured.append((str(event.data.get("domain")), str(event.data.get("service")), event.context))

    hass.bus.async_listen(EVENT_CALL_SERVICE, capture)
    caller = Context(id="caller-context-id")
    await hass.services.async_call(
        "loxone",
        "event_websocket_command",
        {"uuid": BLIND, "value": "on"},
        blocking=True,
        context=caller,
    )
    await hass.async_block_till_done()
    forwarded = [
        context for domain, service, context in captured if (domain, service) == ("loxone_miniserver", "send_command")
    ]
    assert forwarded, "the shim never forwarded to loxone_miniserver.send_command"
    assert any(context.id == "caller-context-id" for context in forwarded), (
        "the forwarded service call lost the caller's context"
    )


async def test_device_field_renames_to_the_target_the_new_action_reads(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The legacy ``device`` field held an **entity id** (owner decision, review M2).

    The forwarded call must carry it as ``entity_id`` — not left as
    ``device``, and not renamed to ``device_id`` as round 1 did.
    """
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    forwarded_data: list[dict[str, Any]] = []

    @callback
    def capture(event: Event) -> None:
        if event.data.get("domain") == "loxone_miniserver" and event.data.get("service") == "send_command":
            forwarded_data.append(dict(event.data.get("service_data") or {}))

    unsub = hass.bus.async_listen(EVENT_CALL_SERVICE, capture)
    cover = entity_id(hass, Platform.COVER, BLIND)
    before = len(writes(loxone_harness))
    await hass.services.async_call("loxone", "event_websocket_command", {"device": cover, "value": "on"}, blocking=True)
    unsub()
    assert new_writes(loxone_harness, before) == [f"{BLIND}/on"]
    assert forwarded_data, "the shim never forwarded to loxone_miniserver.send_command"
    assert forwarded_data[-1].get(ATTR_ENTITY_ID) == cover  # renamed to the field the new action reads
    assert "device" not in forwarded_data[-1]  # the legacy name is not left in the call


async def test_secured_alias_forwards_the_code(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """``loxone.event_secured_websocket_command`` rides ``send_secured_command`` (CG-F12-2)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    before = len(list(loxone_harness.sent))
    await hass.services.async_call(
        "loxone",
        "event_secured_websocket_command",
        {"uuid": VAULT, "value": "arm", "code": TEST_CODE},
        blocking=True,
    )
    secured = [sent for sent in list(loxone_harness.sent)[before:] if f"/{VAULT}/arm" in sent.command]
    assert [sent.secured for sent in secured] == [True]  # the secured route, exactly like the new action
    assert writes(loxone_harness) == []  # never a plain io write
    assert all(TEST_CODE not in sent.command for sent in list(loxone_harness.sent))  # no code on the wire


async def test_cover_alias_calls_the_entity_method(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The cover entity aliases reach the entity's own command path (§1: ``auto`` for the sun automation)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    cover = entity_id(hass, Platform.COVER, BLIND)
    before = len(writes(loxone_harness))
    await hass.services.async_call("loxone", "enable_sun_automation", {ATTR_ENTITY_ID: cover}, blocking=True)
    assert new_writes(loxone_harness, before) == [f"{BLIND}/auto"]


async def test_refresh_token_is_a_no_op_that_succeeds(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """``loxone.refresh_token`` answers without calling anything (O5 default, §1)."""
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    before = len(list(loxone_harness.sent))
    await hass.services.async_call("loxone", "refresh_token", {}, blocking=True)
    await hass.async_block_till_done()
    assert len(list(loxone_harness.sent)) == before


async def test_reload_resolves_the_legacy_entry_id(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """A passed **legacy** id reloads the taken-over entry while compat is on (K-14/K-23)."""
    assert await async_setup_component(hass, "homeassistant", {})
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    opened = loxone_harness.fake.connections_opened
    await hass.services.async_call("loxone", "reload", {"entry_id": LEGACY_ID}, blocking=True)
    assert entry.state is ConfigEntryState.LOADED
    assert loxone_harness.fake.connections_opened > opened


async def test_reload_without_an_id_reloads_every_entry(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """No id means every entry of the domain — what the legacy service reloaded (§1)."""
    assert await async_setup_component(hass, "homeassistant", {})
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    opened = loxone_harness.fake.connections_opened
    await hass.services.async_call("loxone", "reload", {}, blocking=True)
    assert entry.state is ConfigEntryState.LOADED
    assert loxone_harness.fake.connections_opened > opened


async def test_reload_forwards_an_unrelated_id_to_home_assistant(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """An id that is nobody's legacy id passes through: Home Assistant reports the unknown entry (K-14)."""
    assert await async_setup_component(hass, "homeassistant", {})
    await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    opened = loxone_harness.fake.connections_opened
    with pytest.raises(UnknownEntry):
        await hass.services.async_call("loxone", "reload", {"entry_id": "no-such-entry"}, blocking=True)
    assert loxone_harness.fake.connections_opened == opened  # nothing was reloaded


async def test_reload_without_an_id_ignores_entries_that_are_not_loaded(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The all-entries loop reloads the loaded ones and passes an unloaded entry by (§1)."""
    assert await async_setup_component(hass, "homeassistant", {})
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    dormant = taken_over_entry(loxone_harness, loxone_entry_factory)
    dormant.add_to_hass(hass)
    opened = loxone_harness.fake.connections_opened
    await hass.services.async_call("loxone", "reload", {}, blocking=True)
    assert entry.state is ConfigEntryState.LOADED
    assert dormant.state is not ConfigEntryState.LOADED
    assert loxone_harness.fake.connections_opened > opened


async def test_sync_areas_creates_areas_for_this_run_only(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The call's own ``create_areas`` governs the run even though the entry option says no (§1)."""
    await set_up(
        hass,
        loxone_harness,
        loxone_entry_factory,
        setup_integration,
        options={CONF_CREATE_AREAS: False},
    )
    dormant = taken_over_entry(loxone_harness, loxone_entry_factory)
    dormant.add_to_hass(hass)  # an entry of the domain that is not loaded: the pass skips it
    assert ar.async_get(hass).async_get_area_by_name(LIVING_ROOM) is None
    response = await hass.services.async_call(
        "loxone",
        "sync_areas",
        {"create_areas": True},
        blocking=True,
        return_response=True,
    )
    assert ar.async_get(hass).async_get_area_by_name(LIVING_ROOM) is not None
    assert response is not None
    # Review L1, probe P5: the response must name the real numbers — the fixture
    # house has 25 room-backed devices and 2 rooms — not the 1 that round 1's
    # int(changed) reported however many devices moved.
    assert response == {"devices_moved": 25, "areas_created": 2}


async def test_sync_areas_honours_create_areas_false(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """``create_areas: false`` on the call creates nothing (§1)."""
    await set_up(
        hass,
        loxone_harness,
        loxone_entry_factory,
        setup_integration,
        options={CONF_CREATE_AREAS: False},
    )
    await hass.services.async_call("loxone", "sync_areas", {"create_areas": False}, blocking=True)
    assert ar.async_get(hass).async_get_area_by_name(LIVING_ROOM) is None


async def test_a_foreign_service_registration_is_left_alone(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """Something else owns ``loxone.reload``: we skip it and never remove it (§1)."""

    async def foreign(call: ServiceCall) -> None:
        msg = "the foreign handler ran"
        raise AssertionError(msg)

    hass.services.async_register("loxone", "reload", foreign)
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    registered = set(hass.services.async_services().get("loxone", set()))
    assert registered >= SPEC_ALIASES  # the name stays registered…
    assert registered == SPEC_ALIASES  # …and we added no second one

    # The name still routes to the foreign handler, not to us: the call raises its error.
    with pytest.raises(AssertionError, match="the foreign handler ran"):
        await hass.services.async_call("loxone", "reload", {}, blocking=True)

    async_remove_legacy_aliases(hass)  # our removal API…
    assert "reload" in hass.services.async_services().get("loxone", set())  # …keeps the foreign handler
    assert "refresh_token" not in hass.services.async_services().get("loxone", set())  # ours are gone
    assert entry.state is ConfigEntryState.LOADED


async def test_a_reload_rides_the_alias_and_removal_leaves_none(
    hass: HomeAssistant,
    loxone_harness: MiniserverHarness,
    loxone_entry_factory: EntryFactory,
    setup_integration: SetupIntegration,
) -> None:
    """The aliases exist while the taken-over entry runs (owner decision, review L5).

    A reload of the only entry rides these very names (``loxone.reload``) and
    reloads unload-and-set-up as one operation, so the reassessment's removal
    in its unload is unobservable: the alias still answers. An entry that
    stays **unloaded** keeps none — the window belongs to the running entry —
    and :func:`async_remove_legacy_aliases` (the rollback's first step,
    R8 §2.5) stays idempotent on top of that.
    """
    entry = await set_up(hass, loxone_harness, loxone_entry_factory, setup_integration)
    assert await async_setup_component(hass, "homeassistant", {})  # for homeassistant.reload_config_entry
    assert "reload" in hass.services.async_services().get("loxone", set())
    # the alias answers across a reload of the only entry:
    await hass.services.async_call("loxone", "reload", {}, blocking=True)
    assert entry.state is ConfigEntryState.LOADED
    await hass.config_entries.async_unload(entry.entry_id)
    assert "reload" not in hass.services.async_services().get("loxone", set())  # L5: no running entry, no window
    async_remove_legacy_aliases(hass)  # idempotent on top of the reassessment
    assert "reload" not in hass.services.async_services().get("loxone", set())


async def test_sync_areas_requires_admin(hass: HomeAssistant, hass_read_only_user: User, hass_admin_user: User) -> None:
    """Even with the compatibility aliases active a reader cannot run the area pass."""
    MockConfigEntry(domain=DOMAIN, state=ConfigEntryState.SETUP_RETRY, data={TAKEOVER_DATA_KEY: {}}).add_to_hass(hass)
    async_reassess_legacy_aliases(hass)
    areas = ar.async_get(hass)
    devices = dr.async_get(hass)
    before = dict(areas.areas), list(devices.devices)
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            "loxone",
            "sync_areas",
            {"create_areas": True},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
            return_response=True,
        )
    assert (dict(areas.areas), list(devices.devices)) == before
    response = await hass.services.async_call(
        "loxone",
        "sync_areas",
        {"create_areas": True},
        blocking=True,
        context=Context(user_id=hass_admin_user.id),
        return_response=True,
    )
    assert response == {"devices_moved": 0, "areas_created": 0}
    async_remove_legacy_aliases(hass)
    assert not hass.services.has_service("loxone", "sync_areas")
