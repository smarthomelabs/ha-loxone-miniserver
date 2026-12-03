"""The scene platform on the fake Miniserver (WP-B.7, ``docs/spec/entities/scene.md``).

Real ``hass``, real ``scene`` service calls with ``blocking=True``, the library's
fake: the fixture house plus ``tests/fixtures/controls/B.7.json``:

* "Kitchen" (Living Room): a ``LightControllerV2`` whose ``moodList`` arrives as
  runtime text — by default already served, in some tests pushed later;
* "Attic" (Hallway): a controller **without** a ``moodList`` state — it yields
  no scenes (``scene.md`` §1);
* "Cellar" (Hallway): a read-only controller (``restrictions`` bit 1) with a
  mood list — no scenes for a control the structure marks read-only;
* "Movie Scene": a ``Pushbutton`` with ``details.type`` 511 — a scene whose
  activation sends ``pulse`` (``scene.md`` §1/§3);
* "Door Bell Button": a plain push button — no scene.

Every value is synthetic. A command never moves a state here: activation sends
and awaits (``scene.md`` §3); the only state a scene entity carries is the
scene domain's own activation stamp, never a reading from the Miniserver.
"""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from aioloxone.testing import Fault
from custom_components.loxone_miniserver import scene, unique_ids
from custom_components.loxone_miniserver.const import CONF_EXCLUDED, CONF_GENERATE_SCENES, DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import MATCH_ALL, STATE_UNKNOWN, Platform
from homeassistant.core import Event, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import snapshot_platform
from tests.conftest import initial_states
from tests.helpers import wait_until

if TYPE_CHECKING:
    from collections.abc import Callable

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from syrupy.assertion import SnapshotAssertion
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
KITCHEN: Final = P + "e701"
KITCHEN_MOODS, KITCHEN_MOOD_LIST = P + "e702", P + "e703"
KITCHEN_MOOD_LIST_MOVED: Final = P + "e704"
ATTIC: Final = P + "e711"
CELLAR: Final = P + "e721"
CELLAR_MOOD_LIST: Final = P + "e723"
SCENE_BTN: Final = P + "e731"
PLAIN_BTN: Final = P + "e741"
MODIFICATIONS: Final = P + "0303"

#: A project mood list: the off mood, a project mood, the all-on mood and the field-known off token.
MOODS: Final = '[{"id":0,"name":"Off"},{"id":3,"name":"Cosy"},{"id":777,"name":"Bright"},{"id":778,"name":"All off"}]'
ALL_KITCHEN_SCENES: Final = frozenset({f"{KITCHEN}-0", f"{KITCHEN}-3", f"{KITCHEN}-777", f"{KITCHEN}-778"})
SCENES_ON: Final[dict[str, Any]] = {CONF_GENERATE_SCENES: True}
SCENES_OFF: Final[dict[str, Any]] = {CONF_GENERATE_SCENES: False}


@pytest.fixture
def dropped(request: pytest.FixtureRequest) -> frozenset[str]:
    """State uuids the fake does not serve at all (a test parametrizes this to start from nothing)."""
    return cast("frozenset[str]", getattr(request, "param", frozenset()))


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With, dropped: frozenset[str]
) -> FakeMiniserverConfig:
    """The fixture house plus the WP-B.7 overlay; the mood lists as text, ``dropped`` left out."""
    document = loxapp3_with("B.7")
    states = initial_states(document)
    states.update({KITCHEN_MOOD_LIST: MOODS, CELLAR_MOOD_LIST: MOODS})
    for uuid in dropped:
        states.pop(uuid, None)
    return loxone_fake_config_factory(document, states=states)


# --------------------------------------------------------------------- inventory


async def test_the_mood_list_builds_one_scene_per_mood_including_the_special_ids(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Every mood entry is a scene — off moods and all-on included — on the controller's device (§1/§2).

    Id ``0`` and the field-known ``778`` are entries like any other (a scene
    set that drops id ``0`` is the defect §1 forbids); "Attic" names no mood
    list and "Cellar" is read-only, so neither yields a scene. The value
    table's neutral ``0.0`` on Attic's mood stream is no information and logs
    no warning (§4).
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    controller = devices.async_get_device_by_identifier((DOMAIN, KITCHEN), mock_config_entry.entry_id)
    assert controller is not None

    assert _scene_ids(hass, mock_config_entry.entry_id) == ALL_KITCHEN_SCENES | {f"{SCENE_BTN}-scene"}
    for uid, mood_name in ((f"{KITCHEN}-0", "Off"), (f"{KITCHEN}-777", "Bright"), (f"{KITCHEN}-778", "All off")):
        entry = entities.async_get(_entity_id(hass, uid))
        assert entry is not None
        assert entry.original_name == mood_name  # the mood's own name, shown as it is (§2)
        assert entry.has_entity_name
        assert entry.device_id == controller.id
        assert entry.disabled_by is None
    ours = [record for record in caplog.records if record.name == scene.__name__]
    assert not [record for record in ours if record.levelno >= logging.WARNING]


@pytest.mark.parametrize("dropped", [{KITCHEN_MOOD_LIST}], indirect=True)
async def test_scenes_are_created_as_soon_as_the_list_is_pushed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """No timer and no scraping: the pushed ``moodList`` text creates the scenes (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration, options=SCENES_ON)
    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{KITCHEN}-3") is None

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await wait_until(lambda: f"{KITCHEN}-3" in _scene_ids(hass, mock_config_entry.entry_id))

    assert _kitchen_scene_ids(hass, mock_config_entry.entry_id) == ALL_KITCHEN_SCENES  # the off mood came along too
    pushed = hass.states.get(_entity_id(hass, f"{KITCHEN}-3"))
    assert pushed is not None
    assert pushed.state == STATE_UNKNOWN  # no state assumed (§3)


@pytest.mark.parametrize("dropped", [{KITCHEN_MOOD_LIST}], indirect=True)
async def test_a_moved_mood_stream_is_followed(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A redeploy that moves the ``moodList`` state uuid keeps the live sync (contract §StructureChanged)."""
    await _set_up(hass, mock_config_entry, setup_integration, options=SCENES_ON)

    _deploy(loxone_harness, _move_mood_stream)
    await wait_until(
        lambda: (
            mock_config_entry.runtime_data.structure.all_controls[KITCHEN].states["moodList"] == KITCHEN_MOOD_LIST_MOVED
        )
    )
    loxone_harness.push_text(KITCHEN_MOOD_LIST_MOVED, '[{"id":9,"name":"New"}]')
    await wait_until(lambda: f"{KITCHEN}-9" in _scene_ids(hass, mock_config_entry.entry_id))

    assert hass.states.get(_entity_id(hass, f"{KITCHEN}-9")) is not None


async def test_a_dropped_control_stops_the_mood_sync(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """When the controller leaves the structure, late pushes on its old stream create nothing (§1).

    The late list carries a mood the house never had (id ``9``), so a ``-9``
    scene could only come from this push; none appears and the old scenes stay.
    With a mood the list already held the push was a no-op with or without the
    guard (review 1, finding 3); with this new id the test fails when the
    ``_stop()`` of ``_MoodScenes`` is patched out (``_stop`` → ``return``:
    ``-9`` appears), so it does judge the guard here — the review's copy
    observed the library stopping delivery of a dropped stream, this tree does
    not. The existing rows go with the control through WP-B.25's gated sweep,
    which the dynamic suite tests — only the settled pass removes them.
    """
    await _set_up(hass, mock_config_entry, setup_integration)

    _deploy(loxone_harness, _drop_controller)
    await wait_until(lambda: KITCHEN not in mock_config_entry.runtime_data.structure.all_controls)
    loxone_harness.push_text(KITCHEN_MOOD_LIST, '[{"id":9,"name":"Late"}]')
    with pytest.raises(TimeoutError):
        await wait_until(lambda: f"{KITCHEN}-9" in _kitchen_scene_ids(hass, mock_config_entry.entry_id), within=0.5)

    assert _kitchen_scene_ids(hass, mock_config_entry.entry_id) == ALL_KITCHEN_SCENES


# ------------------------------------------------------------------- live changes


async def test_a_removed_mood_removes_its_scene_and_registry_entry(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The scene list follows the mood list: a removed mood's scene and registry row go (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    cosy = _entity_id(hass, f"{KITCHEN}-3")

    loxone_harness.push_text(KITCHEN_MOOD_LIST, '[{"id":0,"name":"Off"},{"id":777,"name":"Bright"}]')
    await wait_until(lambda: _kitchen_scene_ids(hass, mock_config_entry.entry_id) == {f"{KITCHEN}-0", f"{KITCHEN}-777"})

    assert er.async_get(hass).async_get(cosy) is None
    assert hass.states.get(cosy) is None


async def test_a_renamed_mood_updates_the_name(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A renamed mood updates its scene's name without touching its id (§1/§2)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entity_id = _entity_id(hass, f"{KITCHEN}-3")

    loxone_harness.push_text(KITCHEN_MOOD_LIST, '[{"id":3,"name":"Comfy"}]')
    await wait_until(lambda: _original_name(hass, f"{KITCHEN}-3") == "Comfy")

    assert _original_name(hass, f"{KITCHEN}-3") == "Comfy"
    assert _entity_id(hass, f"{KITCHEN}-3") == entity_id  # the id survived the rename


async def test_a_mood_that_leaves_and_returns_keeps_its_frozen_id(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A returning mood re-registers under the same unique id and entity id, keeping history (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    before = _entity_id(hass, f"{KITCHEN}-3")

    loxone_harness.push_text(KITCHEN_MOOD_LIST, '[{"id":0,"name":"Off"}]')
    await wait_until(lambda: f"{KITCHEN}-3" not in _kitchen_scene_ids(hass, mock_config_entry.entry_id))
    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await wait_until(lambda: f"{KITCHEN}-3" in _kitchen_scene_ids(hass, mock_config_entry.entry_id))

    assert _entity_id(hass, f"{KITCHEN}-3") == before


async def test_an_identical_repush_changes_nothing(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The first non-empty list and a later equal list behave the same (§1)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    before = {uid: _entity_id(hass, uid) for uid in _kitchen_scene_ids(hass, mock_config_entry.entry_id)}

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await hass.async_block_till_done()

    assert {uid: _entity_id(hass, uid) for uid in _kitchen_scene_ids(hass, mock_config_entry.entry_id)} == before


async def test_a_bad_mood_list_logs_one_warning_and_keeps_the_scenes(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Not a JSON list: one warning naming the controller, scenes untouched; ``[]`` is a real empty list (§1/§4)."""
    caplog.set_level(logging.WARNING)
    await _set_up(hass, mock_config_entry, setup_integration)

    loxone_harness.push_text(KITCHEN_MOOD_LIST, "{not a list")
    await wait_until(lambda: any(r.name == scene.__name__ for r in caplog.records), within=2.0)
    loxone_harness.push_text(KITCHEN_MOOD_LIST, "{still not a list")
    await wait_until(
        lambda: mock_config_entry.runtime_data.session.snapshot().states[KITCHEN_MOOD_LIST].value == "{still not a list"
    )

    warnings = [record for record in caplog.records if record.name == scene.__name__ and KITCHEN in record.getMessage()]
    assert len(warnings) == 1
    assert _kitchen_scene_ids(hass, mock_config_entry.entry_id) == ALL_KITCHEN_SCENES

    loxone_harness.push_text(KITCHEN_MOOD_LIST, "[]")
    await wait_until(lambda: _kitchen_scene_ids(hass, mock_config_entry.entry_id) == set())


# -------------------------------------------------------------------- activation


async def test_activating_a_mood_scene_sends_the_command_and_fires_nothing_of_ours_on_the_bus(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """``scene.turn_on`` sends ``changeTo/{moodId}`` at the controller uuid; our own bus stays silent (§3).

    The listener is ``MATCH_ALL`` filtered to ``loxone*``/domain event types
    (review 1, finding 4): a fire under any name of ours is heard, not only
    under hand-picked ones.
    """
    await _set_up(hass, mock_config_entry, setup_integration)
    seen: list[Event] = []

    @callback
    def record(event: Event) -> None:
        if str(event.event_type).startswith(("loxone", DOMAIN)):  # the MATCH_ALL listener hears every type
            seen.append(event)

    unsubscribe = hass.bus.async_listen(MATCH_ALL, record)
    try:
        await _activate(hass, f"{KITCHEN}-3")
    finally:
        unsubscribe()

    assert f"{KITCHEN}/changeTo/3" in _writes(loxone_harness)
    assert seen == []
    await _activate(hass, f"{KITCHEN}-0")  # the off mood activates like any other: changeTo/0
    assert f"{KITCHEN}/changeTo/0" in _writes(loxone_harness)
    assert seen == []


async def test_activating_a_scene_pushbutton_sends_pulse(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """The type-511 scene is its block's main entity; activation sends ``pulse`` and reads nothing back (§1/§3)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    entity_id = _entity_id(hass, f"{SCENE_BTN}-scene")
    entry = er.async_get(hass).async_get(entity_id)
    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SCENE_BTN), mock_config_entry.entry_id)
    assert entry is not None
    assert device is not None
    assert entry.original_name is None  # main entity: the device's own name (``scene.md`` §2)
    assert entry.device_id == device.id
    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{PLAIN_BTN}-scene") is None

    await _activate(hass, f"{SCENE_BTN}-scene")

    assert f"{SCENE_BTN}/pulse" in _writes(loxone_harness)
    activated = hass.states.get(entity_id)
    assert activated is not None
    assert activated.state != STATE_UNKNOWN  # the domain's own activation stamp, no device state


async def test_a_refused_activation_is_reported(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    loxone_harness: MiniserverHarness,
) -> None:
    """A command the Miniserver rejects reaches the caller as a translated error (§3, §4)."""
    await _set_up(hass, mock_config_entry, setup_integration)
    loxone_harness.inject(Fault.LL_CODE_477, route=f"jdev/sps/io/{KITCHEN}")

    with pytest.raises(HomeAssistantError) as raised:
        await _activate(hass, f"{KITCHEN}-777")

    assert raised.value.translation_key == "command_failed"


# -------------------------------------------------------------------- the gate


@pytest.mark.parametrize("options", [None, SCENES_ON], ids=["absent-defaults-on", "on"])
async def test_the_option_default_is_on(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    options: dict[str, Any] | None,
) -> None:
    """A new entry and an entry with the key set build the scenes (``storage-layout.md`` §1, default on)."""
    await _set_up(hass, mock_config_entry, setup_integration, options=options)

    assert _kitchen_scene_ids(hass, mock_config_entry.entry_id) == ALL_KITCHEN_SCENES
    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{SCENE_BTN}-scene") is not None


async def test_the_option_off_builds_no_scene_at_all(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Option off: neither a mood scene nor the type-511 scene is created (§1, K-53)."""
    await _set_up(hass, mock_config_entry, setup_integration, options=SCENES_OFF)

    assert _scene_ids(hass, mock_config_entry.entry_id) == set()


async def test_flipping_the_option_removes_the_scenes_and_restores_them_under_their_ids(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A flip reloads to no scenes and back; the frozen ids and entity ids survive the absence (§1/§2)."""
    await _set_up(hass, mock_config_entry, setup_integration, options=SCENES_ON)
    before = {uid: _entity_id(hass, uid) for uid in _scene_ids(hass, mock_config_entry.entry_id)}

    await _flip_option(hass, mock_config_entry, SCENES_OFF)
    assert _scene_ids(hass, mock_config_entry.entry_id) == set()

    await _flip_option(hass, mock_config_entry, SCENES_ON)

    assert {uid: _entity_id(hass, uid) for uid in _scene_ids(hass, mock_config_entry.entry_id)} == before


async def test_a_selectively_excluded_controller_builds_no_scene(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A control the entry excludes (WP-B.26) builds no scene, exactly as it builds no other entity."""
    await _set_up(
        hass,
        mock_config_entry,
        setup_integration,
        options={**SCENES_ON, CONF_EXCLUDED: {"rooms": [], "types": [], "controls": [KITCHEN]}},
    )

    assert _kitchen_scene_ids(hass, mock_config_entry.entry_id) == set()
    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{SCENE_BTN}-scene") is not None


async def test_rows_of_an_excluded_or_read_only_controller_survive_setup(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """The retire pass never judges an excluded row or a read-only control — K-17, review 1 finding 1.

    A takeover may have moved such rows here before its review; the shared
    rule (:func:`.platform_setup.async_remove_unplanned`) judges
    ``NOT_WANTED`` only — "never an excluded row, a read-only control or a
    refused id" (``foundation.md`` §1.3). So a pre-existing ``-777`` row of
    the read-only Cellar and of the excluded Kitchen survive setup.
    """
    _adopt_mood_row(hass, mock_config_entry, f"{CELLAR}-777")
    _adopt_mood_row(hass, mock_config_entry, f"{KITCHEN}-777")

    await _set_up(
        hass,
        mock_config_entry,
        setup_integration,
        options={**SCENES_ON, CONF_EXCLUDED: {"rooms": [], "types": [], "controls": [KITCHEN]}},
    )

    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{CELLAR}-777") is not None
    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{KITCHEN}-777") is not None


async def test_the_option_off_setup_retires_adopted_mood_rows(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """Rows the switched-off option no longer wants go at setup, outside an open takeover review."""
    _adopt_mood_row(hass, mock_config_entry, f"{KITCHEN}-777")

    await _set_up(hass, mock_config_entry, setup_integration, options=SCENES_OFF)

    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{KITCHEN}-777") is None


async def test_the_retire_pass_waits_for_the_takeover_review(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """K-17: with an open ``takeover_review`` even the option-off retire waits — adopt, review, cleanup."""
    _adopt_mood_row(hass, mock_config_entry, f"{KITCHEN}-777")
    _open_takeover_review(hass, mock_config_entry)

    await _set_up(hass, mock_config_entry, setup_integration, options=SCENES_OFF)

    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{KITCHEN}-777") is not None


async def test_a_row_for_a_mood_the_first_list_does_not_carry_is_retired_at_setup(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """A mood deleted while Home Assistant was down leaves no orphan: the first real list sweeps it (§1).

    The in-memory diff cannot see a row with no entity behind it, so without
    the first-list sweep the row would sit restored and unavailable forever —
    B.25's sweep keeps it (the uuid is in the structure) and the retire pass
    keeps it (the controller is wanted). The registered ``-scene`` id is never
    a mood and never swept (review 2).
    """
    _adopt_mood_row(hass, mock_config_entry, f"{KITCHEN}-5")

    await _set_up(hass, mock_config_entry, setup_integration)

    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{KITCHEN}-5") is None
    assert _kitchen_scene_ids(hass, mock_config_entry.entry_id) == ALL_KITCHEN_SCENES


async def test_the_orphan_sweep_waits_for_the_takeover_review(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
) -> None:
    """K-17: an adopted ``-5`` row survives the first list while the review is open."""
    _adopt_mood_row(hass, mock_config_entry, f"{KITCHEN}-5")
    _open_takeover_review(hass, mock_config_entry)

    await _set_up(hass, mock_config_entry, setup_integration)

    assert er.async_get(hass).async_get_entity_id("scene", DOMAIN, f"{KITCHEN}-5") is not None


# ------------------------------------------------------------------ unit checks


def test_scene_pushbutton_id_is_the_registered_shape() -> None:
    """``<uuidAction>-scene`` exactly as ``storage-layout.md`` §3 "New ids" registers it (the hyphen is part of it)."""
    assert unique_ids.new_id(SCENE_BTN, "-scene", "Pushbutton") == f"{SCENE_BTN}-scene"
    assert unique_ids.mood(KITCHEN, "0") == f"{KITCHEN}-0"  # the mood scene's frozen shape


def test_the_description_default_is_never_a_silent_activation() -> None:
    """A row without a command is a defect: it raises instead of activating nothing."""
    description = scene.LoxoneSceneDescription(key="bare")

    assert description.writes is True
    with pytest.raises(NotImplementedError):
        description.activate_cmd(object())  # type: ignore[arg-type]


# -------------------------------------------------------------------- snapshot


async def test_every_scene_entity(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    snapshot: SnapshotAssertion,
) -> None:
    """Registry entry and state of every scene this house builds."""
    await _set_up(hass, mock_config_entry, setup_integration)

    await snapshot_platform(hass, er.async_get(hass), snapshot, mock_config_entry.entry_id)


# --------------------------------------------------------------------- helpers


async def _set_up(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    *,
    options: dict[str, Any] | None = None,
) -> None:
    """Load the scene platform against the fake (the module's ``loxone_fake_config`` fixture steers the device)."""
    entry.add_to_hass(hass)
    if options is not None:
        hass.config_entries.async_update_entry(entry, options=options)
    await setup_integration(hass, entry, platforms=[Platform.SCENE])


async def _flip_option(hass: HomeAssistant, entry: MockConfigEntry, options: dict[str, Any]) -> None:
    """Set the options and reload — the way ``OptionsFlowWithReload`` ends an edit."""
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


def _scene_ids(hass: HomeAssistant, entry_id: str) -> set[str]:
    """The scene unique ids of this entry currently in the registry."""
    return {
        registered.unique_id
        for registered in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        if registered.domain == str(Platform.SCENE)
    }


def _kitchen_scene_ids(hass: HomeAssistant, entry_id: str) -> set[str]:
    """The kitchen controller's scene unique ids currently in the registry."""
    return {uid for uid in _scene_ids(hass, entry_id) if uid.startswith(f"{KITCHEN}-")}


def _entity_id(hass: HomeAssistant, uid: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("scene", DOMAIN, uid)
    assert entity_id is not None, uid
    return entity_id


def _adopt_mood_row(hass: HomeAssistant, entry: MockConfigEntry, unique_id: str) -> None:
    """A mood-scene registry row a takeover adopted here — the shape ``.storage`` restores."""
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        Platform.SCENE, DOMAIN, unique_id, config_entry=entry, suggested_object_id=f"adopted_{unique_id[-4:]}"
    )


def _open_takeover_review(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Raise the entry's ``takeover_review`` issue — the K-17 gate the sweeps and the retire pass respect."""
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"takeover_review_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="takeover_review",
        config_entry_id=entry.entry_id,
    )


def _original_name(hass: HomeAssistant, uid: str) -> str | None:
    """The registry's shown name of one scene, or ``None`` when it has no registry row."""
    entry = er.async_get(hass).async_get(_entity_id(hass, uid))
    return None if entry is None else entry.original_name


async def _activate(hass: HomeAssistant, uid: str) -> None:
    await hass.services.async_call("scene", "turn_on", {"entity_id": _entity_id(hass, uid)}, blocking=True)


def _writes(harness: MiniserverHarness) -> list[str]:
    """Every ``io`` write the fake accepted, as ``<uuid>/<action>``."""
    prefix = "jdev/sps/io/"
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]


def _deploy(harness: MiniserverHarness, mutate: Callable[[dict[str, Any]], None]) -> None:
    """Deploy a structure change: mutate the served document, move the marker, push ``modifications``.

    The same three moves ``tests/dynamic/conftest.py`` uses (library
    ``transport.md`` §7.7); this suite does not wait for B.25's debounce.
    """
    fake = harness.fake
    document: dict[str, Any] = fake.config.resolved_structure()
    mutate(document)
    stamp = "2026-05-01 00:00:01"
    document["lastModified"] = stamp
    fake.config.structure_text = json.dumps(document)
    fake.set_last_modified(stamp)
    fake.push(MODIFICATIONS, 7.0)


def _move_mood_stream(document: dict[str, Any]) -> None:
    document["controls"][KITCHEN]["states"]["moodList"] = KITCHEN_MOOD_LIST_MOVED


def _drop_controller(document: dict[str, Any]) -> None:
    del document["controls"][KITCHEN]
