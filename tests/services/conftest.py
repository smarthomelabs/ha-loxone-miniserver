"""Fixtures for the WP-B.28 action suite (real ``hass``, fake Miniserver).

One document with every overlay the actions address: the WP-B.8 covers
(sun automation on "Living Blind", a read-only "Cellar Blind", Gates and
Windows), the WP-B.21 audio zones (TTS on "Study Speaker") and the WP-B.20
alarms (the secured "Vault" plus the fake's synthetic visualisation code).
The suite sets up the cover and media_player platforms only — the raw actions
address controls through the structure, the device registry and the entity
registry, and an unneeded platform would only add entities nobody asserts on.

All uuids, names and credentials are synthetic (AGENTS.md rule 2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from homeassistant.const import Platform
from homeassistant.helpers import entity_registry as er
from tests.conftest import initial_states

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockConfigEntry
    from tests.conftest import FakeConfigFactory, Loxapp3With, SetupIntegration

P: Final = "00000000-0000-0000-000000000000"
#: The automatic "Living Blind" (B.8 overlay): sun automation and slats.
BLIND: Final = P + "d801"
#: The non-automatic "Bedroom Shutter" (B.8 overlay).
SHUTTER: Final = P + "d811"
#: The "Driveway Gate" (B.8 overlay): no Jalousie methods at all.
GATE: Final = P + "d851"
#: The "Roof Window" (B.8 overlay): a motorised window, no Jalousie methods either.
WINDOW: Final = P + "d871"
#: The read-only "Cellar Blind" (B.8 overlay, ``restrictions`` 2): no cover
#: entity, the raw actions must still refuse to command it.
CELLAR: Final = P + "d881"
#: The "Study Speaker" audio zone (B.21 overlay).
STUDY: Final = P + "d601"
#: The secured "Vault" alarm (B.20 overlay, ``isSecured`` true).
VAULT: Final = P + "d5a1"

#: The synthetic visualisation password the fake accepts (never a real one).
TEST_CODE: Final = "ab12"

#: Plain ``io`` writes are addressed like this on the wire; a secured write is
#: not one (its route carries the password hash instead).
IO_PREFIX: Final = "jdev/sps/io/"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The fixture house plus the cover, media and alarm overlays; the fake's visu code is ``TEST_CODE``."""
    document = loxapp3_with("B.8", "B.21", "B.20")
    return loxone_fake_config_factory(document, states=initial_states(document), visu_code=TEST_CODE)


async def set_up(hass: HomeAssistant, entry: MockConfigEntry, setup_integration: SetupIntegration) -> None:
    """Set the entry up with the cover and media_player platforms (the entity actions' targets)."""
    entry.add_to_hass(hass)
    await setup_integration(hass, entry, platforms=[Platform.COVER, Platform.MEDIA_PLAYER])


def entity_id(hass: HomeAssistant, platform: Platform, uid: str) -> str:
    """The entity id of ``uid`` (unique id = command uuid, ``storage-layout.md`` §3)."""
    found: str | None = er.async_get(hass).async_get_entity_id(platform, "loxone_miniserver", uid)
    assert found is not None, uid
    return found


def writes(harness: MiniserverHarness) -> list[str]:
    """Every plain ``io`` write the fake accepted, as ``<uuid>/<action>`` (a secured write is not one)."""
    prefix = IO_PREFIX
    return [sent.command.removeprefix(prefix) for sent in harness.sent if sent.command.startswith(prefix)]
