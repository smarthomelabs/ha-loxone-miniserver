"""Fixtures for the WP-B.25 dynamic and stale device suites.

The fake serves the plain fixture house (no ``B.5`` overlay: the sweep must have
a small, pinned population to judge). The suites deploy structure changes with
:meth:`Deployer.deploy` — the same three moves the fake needs for every deploy
(a new ``structure_text``, a moved ``lastModified``, a ``modifications`` push,
library ``transport.md`` §7.7) — and let the 5 s debounce expire with the
frozen clock (``ha-testing`` rule 9: ``tick=True``, then
``async_fire_time_changed``; never a sleep). The watch state is read through
``entry.runtime_data.structure_watch`` (audit M5), so a test can assert
*when* a pass was armed and fired, not only what it did.

Everything a deploy adds is the "Annex Light" switch of :data:`ANNEX`; orphans
for the stale sweep are built by :func:`add_orphan` before the entry loads.
All names, serials and credentials here are synthetic (AGENTS.md rule 2).
"""

from __future__ import annotations

import json
from datetime import timedelta
from itertools import count
from typing import TYPE_CHECKING, Any, Final, cast

import pytest
from custom_components.loxone_miniserver import dynamic
from custom_components.loxone_miniserver.const import DOMAIN
from freezegun.api import FrozenDateTimeFactory, freeze_time
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed
from tests.helpers import wait_until
from tests.registry import dummy

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from aioloxone.testing import FakeMiniserverConfig, MiniserverHarness
    from homeassistant.core import State
    from homeassistant.helpers.device_registry import DeviceEntry
    from tests.conftest import FakeConfigFactory, SetupIntegration

P: Final = "00000000-0000-0000-"
HALL: Final = P + "0000000000001001"
HALL_ACTIVE: Final = P + "0000000000001002"
DIMMER: Final = P + "0000000000002001"
HALL_ROOM: Final = P + "0000000000000102"
MODIFICATIONS: Final = P + "0000000000000303"
HALLWAY: Final = "Hallway"

#: The switch every "added control" test deploys into the house.
ANNEX: Final = P + "000000000000b001"
ANNEX_ACTIVE: Final = P + "000000000000b002"
ANNEX_CONTROL: Final[dict[str, Any]] = {
    ANNEX: {
        "name": "Annex Light",
        "type": "Switch",
        "uuidAction": ANNEX,
        "room": HALL_ROOM,
        "cat": P + "0000000000000201",
        "defaultRating": 0,
        "isSecured": False,
        "states": {"active": ANNEX_ACTIVE},
    }
}


class Deployer:
    """Deploy structure changes to the fake, keeping the served document between deploys.

    The fake answers ``data/LoxAPP3.json`` from ``config.structure_text`` when
    one is set, so a deploy mutates the suite's own copy of the document —
    what the fake serves is always the whole current state, never an overlay
    over a stale base.
    """

    def __init__(self, harness: MiniserverHarness) -> None:
        """Start from what the fake serves now; stamps and pushes count up from there."""
        self._fake = harness.fake
        self.document: dict[str, Any] = self._fake.config.resolved_structure()
        self._stamps = count(1)
        self._values = (float(step) for step in count(1))
        self.last_stamp: str = str(self.document.get("lastModified", ""))

    def deploy(self, mutate: Callable[[dict[str, Any]], None]) -> None:
        """Apply *mutate* to the served document, move the marker and push ``modifications``."""
        mutate(self.document)
        stamp = f"2026-05-01 00:00:{next(self._stamps):02d}"
        self.last_stamp = stamp
        self.document["lastModified"] = stamp
        self._fake.config.structure_text = json.dumps(self.document)
        self._fake.set_last_modified(stamp)
        self._fake.push(MODIFICATIONS, next(self._values))


@pytest.fixture
def loxone_fake_config(loxone_fake_config_factory: FakeConfigFactory) -> FakeMiniserverConfig:
    """The plain fixture house: a small pinned population for the sweep to judge."""
    return loxone_fake_config_factory()


@pytest.fixture
def dummy_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    """Register the dummy rows for this test (``tests/registry/dummy.py``)."""
    dummy.install(monkeypatch)


@pytest.fixture
def freezer() -> Iterator[FrozenDateTimeFactory]:
    """Freeze the wall clock with ``tick=True`` (``ha-testing`` rule 9)."""
    with freeze_time(tick=True) as frozen_clock:
        yield cast("FrozenDateTimeFactory", frozen_clock)


@pytest.fixture
def deploy(loxone_harness: MiniserverHarness) -> Deployer:
    """The suite's deployer: ``deploy.deploy(mutate)`` moves the structure and signals it."""
    return Deployer(loxone_harness)


@pytest.fixture
async def loaded(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    mock_config_entry: MockConfigEntry,
    setup_integration: SetupIntegration,
    dummy_registry: None,
) -> MockConfigEntry:
    """The entry loaded with the dummy platforms only — every registry row is a dummy row.

    Depends on ``freezer`` deliberately: the websocket channel stamps
    ``last_frame_at`` from the injected clock at creation, and the aioloxone
    watchdog compares against it. A channel created before the freeze starts
    and read after it sees a gap of decades and closes the moment the loop
    gets a chance — the connection must be born under the same clock the
    test runs on.
    """
    await setup_integration(hass, mock_config_entry, platforms=dummy.DUMMY_PLATFORMS)
    return mock_config_entry


def watch(entry: MockConfigEntry, _hass: HomeAssistant) -> dynamic.StructureWatch:
    """The entry's live structure watch: ``baseline`` and the debounce ``timer`` handle."""
    return cast("dynamic.StructureWatch", entry.runtime_data.structure_watch)


async def settle(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Let the debounce expire the frozen-clock way and run the pass to completion."""
    await wait_until(lambda: watch(entry, hass).timer is not None)
    fire_time(hass, dynamic.DEBOUNCE_SECONDS + 1)
    await hass.async_block_till_done()


def fire_time(hass: HomeAssistant, seconds: float) -> None:
    """Run every loop timer the frozen clock has passed (``ha-testing`` rule 9)."""
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))


def downloads(harness: MiniserverHarness) -> int:
    """How many times the session fetched ``data/LoxAPP3.json`` from this fake."""
    return sum(1 for sent in harness.sent if "LoxAPP3.json" in sent.command)


def device_for(hass: HomeAssistant, entry: MockConfigEntry, uuid: str) -> DeviceEntry | None:
    """This entry's device with identifier ``(loxone_miniserver, uuid)``, if it has one."""
    return dr.async_get(hass).async_get_device_by_identifier((DOMAIN, uuid), entry.entry_id)


def require_device(hass: HomeAssistant, entry: MockConfigEntry, uuid: str) -> DeviceEntry:
    """This entry's device with identifier ``(loxone_miniserver, uuid)``; the premise is that it exists."""
    device = device_for(hass, entry, uuid)
    assert device is not None, uuid
    return device


def state_of(hass: HomeAssistant, entity_id: str) -> State:
    """The entity's current state; it must exist."""
    state = hass.states.get(entity_id)
    assert state is not None, entity_id
    return state


def add_orphan(hass: HomeAssistant, entry: MockConfigEntry, uid: str) -> DeviceEntry:
    """Create a device and a switch registry row keyed on ``uid`` before the entry loads.

    Built straight on the registries the way a stale ``.storage`` restore
    presents them: this is exactly what the sweep of ``foundation.md`` §1.3
    judges at setup. The entry goes into Home Assistant's store first (the
    registries refuse to link to an unknown entry); ``setup_integration``
    notices it is already there.
    """
    if hass.config_entries.async_get_entry(entry.entry_id) is None:
        entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    device = registry.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, uid)})
    er.async_get(hass).async_get_or_create(
        Platform.SWITCH,
        DOMAIN,
        uid,
        config_entry=entry,
        device_id=device.id,  # a stale record rides its device, as a real one does
        suggested_object_id=f"orphan_{uid[-4:]}",
    )
    return device
