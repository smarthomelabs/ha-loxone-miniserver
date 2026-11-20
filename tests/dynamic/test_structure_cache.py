"""The entry-scoped structure cache behind the library's ``structure_store`` seam (WP-B.25).

``data/LoxAPP3.json`` is fetched once per marker, not once per boot [D R04 §2.4
step 5; library contract §StructureStore, CG-F12-7]: a restart whose
``LoxAPPversion3`` answer has not moved is answered from the cache; a moved
marker, an unreadable cache and a removed entry each do the documented
opposite. Every test drives ``harness.sent`` — what actually left Home Assistant
on the wire — not an internal call count.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, cast

import pytest
from custom_components.loxone_miniserver import structure_cache
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from tests.dynamic.conftest import downloads

if TYPE_CHECKING:
    from aioloxone.testing import MiniserverHarness
    from pytest_homeassistant.common import MockConfigEntry

pytestmark = pytest.mark.usefixtures("dummy_registry")


async def _reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Unload and set the entry up again — the restart path without losing the fake."""
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_a_restart_with_an_unchanged_marker_skips_the_download(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    loxone_harness: MiniserverHarness,
) -> None:
    """CG-F12-7: the second connect compares the marker and never asks for the file again."""
    assert downloads(loxone_harness) == 1  # the first connect downloaded and cached it

    await _reload(hass, loaded)

    assert downloads(loxone_harness) == 1
    assert loaded.runtime_data.structure.last_modified == "2026-01-01 00:00:00"


async def test_a_moved_marker_downloads_and_re_reads(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    loxone_harness: MiniserverHarness,
) -> None:
    """The marker moved: the file is fetched, applied and stored under the new marker."""
    loxone_harness.fake.set_last_modified("2026-07-07 07:07:07")

    await _reload(hass, loaded)

    assert downloads(loxone_harness) == 2
    assert loaded.runtime_data.structure.last_modified == "2026-07-07 07:07:07"
    record = await _cache_record(hass, loaded)
    assert record["last_modified"] == "2026-07-07 07:07:07"


async def _cache_record(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, object]:
    """The entry's structure-cache record; the premise is that a well-shaped one exists."""
    store: Store[dict[str, object]] = Store(
        hass, structure_cache.STRUCTURE_STORE_VERSION, structure_cache.structure_store_key(entry.entry_id)
    )
    record = await store.async_load()
    assert record is not None
    return record


async def test_an_unreadable_cache_falls_back_to_the_download(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    loxone_harness: MiniserverHarness,
) -> None:
    """A store that does not hold the documented shape reads as empty: the pass re-downloads."""
    store: Store[dict[str, object]] = Store(
        hass, structure_cache.STRUCTURE_STORE_VERSION, structure_cache.structure_store_key(loaded.entry_id)
    )
    await store.async_save({"junk": True})  # an interrupted write, a foreign file

    await _reload(hass, loaded)

    assert downloads(loxone_harness) == 2
    record = await _cache_record(hass, loaded)
    assert record["last_modified"] == "2026-01-01 00:00:00"  # rewritten well again


@pytest.mark.parametrize(
    ("payload", "store_version"),
    [
        ([1, 2, 3], 1),  # a foreign file: a list where a record belongs
        ("not a record", 1),  # a string body
        ({"last_modified": "x", "structure": {}}, 2),  # a downgrade after a future version bump
    ],
    ids=["list", "string", "version-2"],
)
async def test_a_malformed_cache_store_never_blocks_setup(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    payload: object,
    store_version: int,
) -> None:
    """Review 3: a store the entry cannot read never blocks setup — it loads, downloads and heals it."""
    await Store[dict[str, int]](hass, store_version, structure_cache.structure_store_key(loaded.entry_id)).async_save(
        cast("dict[str, int]", payload)
    )

    await _reload(hass, loaded)

    assert loaded.state is ConfigEntryState.LOADED
    assert downloads(loxone_harness) == 2  # no usable cache: the file was fetched again
    record = await _cache_record(hass, loaded)
    assert record["last_modified"] == "2026-01-01 00:00:00"  # the store healed to a well-shaped record


async def test_the_cache_names_load_miss_and_save_without_naming_the_document(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    loxone_harness: MiniserverHarness,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Review 4: the live checks observe the cache through these lines — ``saved`` is exactly a fetch."""
    with caplog.at_level(logging.DEBUG, logger="custom_components.loxone_miniserver.structure_cache"):
        await _reload(hass, loaded)  # unchanged marker: served from the cache
        assert any("structure cache loaded for marker 2026-01-01 00:00:00" in m for m in caplog.messages)
        assert not any("structure cache saved" in m for m in caplog.messages)

        caplog.clear()
        loxone_harness.fake.set_last_modified("2026-08-08 08:08:08")
        await _reload(hass, loaded)  # marker moved: the fetch announces itself
        assert any("structure cache saved for marker 2026-08-08 08:08:08" in m for m in caplog.messages)

    # The document is project data: no cache line carries its content, only markers.
    cache_lines = [r.getMessage() for r in caplog.records if r.name.endswith(".structure_cache")]
    assert cache_lines  # the window above did capture the cache's own lines
    assert all("controls" not in m.lower() and "Hall Light" not in m for m in cache_lines)


async def test_the_round_trip_returns_the_very_bytes_that_went_in(
    hass: HomeAssistant,
) -> None:
    """Review 6: the document rides as text — no parse, no re-encode — so the bytes survive byte for byte."""
    store = structure_cache.StructureFileStore(hass, "round-trip-entry")
    body = b'{\n  "Controls": {\n    "a": 1\n  }\n}'  # whitespace a dumps/loads round trip would eat

    await store.save(body, "marker-1")

    assert await store.load() == (body, "marker-1")


async def test_removing_the_entry_drops_the_cache_for_good(
    hass: HomeAssistant,
    loaded: MockConfigEntry,
    loxone_harness: MiniserverHarness,
) -> None:
    """``async_remove_entry`` deletes the store and the kill-token pass may not write it back."""
    store: Store[dict[str, object]] = Store(
        hass, structure_cache.STRUCTURE_STORE_VERSION, structure_cache.structure_store_key(loaded.entry_id)
    )
    assert await store.async_load() is not None  # the premise: there is a cache to lose

    await hass.config_entries.async_remove(loaded.entry_id)
    await hass.async_block_till_done()

    assert await store.async_load() is None
