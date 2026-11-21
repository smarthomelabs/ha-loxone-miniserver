"""The adopted mood-scene record in the "not continued" report (WP-C.3 review r3, finding r2-1).

C.3's report runs once, after the platform forward and therefore before the
first state push; B.7 builds a mood scene only when the first mood list
arrives. The fake here serves ``moodList`` without a value, so at report time
an adopted ``<uuidAction>-777`` record has no plan row and no added entity:
without the scene platform's answer (:func:`.scene.is_mood_scene_served`) the
report lists it as ``no_plan_row`` although it continues, and as
``no_plan_row`` instead of ``option_disabled`` when the option is off. The
fake house is the takeover one plus the B.7 kitchen
(``tests/fixtures/controls/B.7.json``), whose controller uuid the adopted
record carries.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

import pytest
from aioloxone.testing import FakeMiniserverConfig
from custom_components.loxone_miniserver.const import CONF_GENERATE_SCENES, DOMAIN
from custom_components.loxone_miniserver.takeover import TAKEOVER_KEY_NOT_CONTINUED
from custom_components.loxone_miniserver.takeover.legacy import LEGACY_DOMAIN
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import entity_sources
from tests.conftest import FakeConfigFactory, Loxapp3With
from tests.helpers import wait_until
from tests.takeover.test_adopt import (
    NOTIFICATIONS_UID,
    V5_NOT_CONTINUED,
    _confirm_takeover,
    _load,
    _takeover_data,
)
from tests.takeover.test_steps import flush_registry_cleanup

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aioloxone.testing import MiniserverHarness

pytestmark = pytest.mark.parametrize("load_registries", [False])

#: The B.7 kitchen controller and its mood-list stream; the adopted record is mood ``777``.
P: Final = "00000000-0000-0000-000000000000"
KITCHEN: Final = P + "e701"
KITCHEN_MOOD_LIST: Final = P + "e703"
SCENE_UID: Final = f"{KITCHEN}-777"
SCENE_ENTITY_ID: Final = "scene.kitchen_bright"

#: The list the Miniserver pushes after the report has already been written.
MOODS: Final = '[{"id":0,"name":"Off"},{"id":3,"name":"Cosy"},{"id":777,"name":"Bright"},{"id":778,"name":"All off"}]'


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The takeover house plus the B.7 kitchen; the mood list is still empty at connect.

    No mood list is served for ``moodList`` (a text state reads as the empty
    string), so the scene platform builds nothing until the test pushes: the
    report is written before the first mood list, exactly as on the owner's
    house.
    """
    document = loxapp3_with("C.3", "B.7")
    document.setdefault("globalStates", {})["notifications"] = NOTIFICATIONS_UID
    return loxone_fake_config_factory(document)


def _adopt_scene_record(hass: HomeAssistant, legacy_entry_id: str) -> None:
    """The legacy integration's mood-scene record for the kitchen's mood ``777``.

    What ``.storage`` restores and the adoption moves: ``(scene, loxone,
    <uuidAction>-777)`` under the legacy entry, entity id included - the
    record :class:`tests.takeover.test_adopt_sweep` creates for the owner's
    renamed circuit, in the scene shape.
    """
    legacy = hass.config_entries.async_get_entry(legacy_entry_id)
    assert legacy is not None
    record = er.async_get(hass).async_get_or_create(
        Platform.SCENE, LEGACY_DOMAIN, SCENE_UID, config_entry=legacy, suggested_object_id="kitchen_bright"
    )
    assert record.entity_id == SCENE_ENTITY_ID


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_adopted_mood_scene_continues_and_the_first_list_makes_it_live(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Option on: the report asks the scene platform, so ``-777`` is not listed; the list brings it.

    Before the fix the record was listed ``no_plan_row`` at report time,
    although the first mood list adds exactly this scene - under the moved
    record's own ``entity_id``, the frozen identity (``map_unique_id``,
    decision A). The wait is on ``entity_sources``, not on the state: the
    moved record's state is *restored* (unavailable) from boot, so a state
    check would hold before the pushed list was ever applied.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    _adopt_scene_record(hass, "legacy-v5")

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED
    registry = er.async_get(hass)
    assert registry.async_get(SCENE_ENTITY_ID) is not None  # moved here, not yet served
    assert SCENE_ENTITY_ID not in entity_sources(hass)

    loxone_harness.push_text(KITCHEN_MOOD_LIST, MOODS)
    await wait_until(lambda: SCENE_ENTITY_ID in entity_sources(hass))
    await flush_registry_cleanup(hass)  # the four scene records arm the 10 s registry-cleanup debounce
    assert registry.async_get_entity_id(str(Platform.SCENE), DOMAIN, SCENE_UID) == SCENE_ENTITY_ID


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_an_adopted_mood_scene_of_the_disabled_option_reports_option_disabled(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
) -> None:
    """Option off: the record survived through the review gate and says so, and stays while it is open.

    Before the fix this read ``no_plan_row``, hiding the owner's real choice -
    the "Generate scenes" option versus the record. The retire pass of
    ``scene.py`` waits for the review (K-17), so the record is still here when
    the report is written and no entity serves it.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, "legacy-v5")
    _adopt_scene_record(hass, "legacy-v5")
    hass.config_entries.async_update_entry(entry, options={CONF_GENERATE_SCENES: False})

    await _load(hass, entry)

    assert set(_takeover_data(entry)[TAKEOVER_KEY_NOT_CONTINUED]) == V5_NOT_CONTINUED | {
        f"{SCENE_ENTITY_ID}: option_disabled"
    }
    registry = er.async_get(hass)
    moved = registry.async_get(SCENE_ENTITY_ID)
    assert moved is not None  # survived the adopting boot
    assert moved.platform == DOMAIN
    assert SCENE_ENTITY_ID not in entity_sources(hass)  # and no entity serves it while the option is off
