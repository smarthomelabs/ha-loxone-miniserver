"""Fixtures for the takeover storage fixtures (WP-C.1).

Pattern (WP card, R8 §6): ``@pytest.mark.parametrize("load_registries",
[False])`` plus ``hass_storage``, as Home Assistant's own takeover test does
(``core:tests/components/marketplace/test_takeover.py:196-271``): the three
storage documents go into ``hass_storage`` and a boot loads config entries and
registries from them - through core's own loading and migration code, with no
registry API patched.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant import loader
from pytest_homeassistant.common import load_json_object_fixture

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from homeassistant.core import HomeAssistant

#: The storage keys a legacy install leaves behind, in the shape they have on disk.
REGISTRY_KEYS = ("core.config_entries", "core.entity_registry", "core.device_registry")

#: The fixture variants ``scripts/record_takeover_fixtures.py`` builds.
VARIANTS = (
    "upstream_v4",
    "upstream_v4_oldwrite",
    "legacy_v5",
    "two_miniservers",
    "smartmacherei",
    "legacy_v5_dr2026_10",
)

#: What each variant holds, as built (the boot tests assert these counts so a
#: record core would skip with a log line cannot pass unnoticed).
EXPECTED: dict[str, dict[str, int | str]] = {
    "upstream_v4": {"entries": 1, "entities": 8, "devices": 5, "variant": "upstream_v4"},
    "upstream_v4_oldwrite": {"entries": 1, "entities": 8, "devices": 5, "variant": "upstream_v4"},
    "legacy_v5": {"entries": 1, "entities": 11, "devices": 7, "variant": "legacy_v5"},
    "two_miniservers": {"entries": 2, "entities": 24, "devices": 14, "variant": "legacy_v5"},
    "smartmacherei": {"entries": 1, "entities": 3, "devices": 3, "variant": "smartmacherei"},
    "legacy_v5_dr2026_10": {"entries": 1, "entities": 11, "devices": 7, "variant": "legacy_v5"},
}


def load_variant(variant: str, *, customised: bool = False) -> dict[str, Any]:
    """Read one fixture variant's three storage documents (optionally customised).

    ``customise`` is imported here, not at module scope: it mutates registry
    records, and a test that does not ask for it must see the fixture as built.
    """
    from tests.takeover.customise import customise

    storage = {key: load_json_object_fixture(f"takeover/{variant}/{key}.json") for key in REGISTRY_KEYS}
    if customised:
        storage["core.entity_registry"] = customise(
            {
                "core.entity_registry": storage["core.entity_registry"],
                "core.device_registry": storage["core.device_registry"],
            }
        )
    return storage


@pytest.fixture
def legacy_storage(request: pytest.FixtureRequest) -> dict[str, Any]:
    """One variant's storage documents, as ``legacy_storage("legacy_v5")``.

    Parameterise the test with ``@pytest.mark.parametrize("legacy_storage",
    ["legacy_v5"], indirect=True)``; pass ``("legacy_v5", True)`` for the
    customised registries.
    """
    args = request.param if isinstance(request.param, tuple) else (request.param,)
    variant, customised = (*args, False)[:2]
    return load_variant(variant, customised=customised)


@pytest.fixture
def variant_case(request: pytest.FixtureRequest) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """``(variant name, storage documents, expectations)`` for one fixture variant.

    Parameterise with ``@pytest.mark.parametrize("variant_case", VARIANTS,
    indirect=True)``.
    """
    name: str = request.param
    return name, load_variant(name), EXPECTED[name]


@pytest.fixture
def boot(hass: HomeAssistant, hass_storage: dict[str, Any]) -> Callable[[dict[str, Any]], Awaitable[None]]:
    r"""Return ``await boot(storage)``: load stored entries and registries, like a start.

    The stored documents go into the ``hass_storage`` mock, then core's own
    ``async_load_base_functionality`` does the rest - it is what
    ``async_from_config_dict`` calls on a real boot, and it loads the device
    and entity registries, the stored config entries and the restore-state
    helper concurrently (``core:homeassistant/bootstrap.py``). No registry API
    is patched and nothing is re-initialised by hand.
    """

    async def boot(storage: dict[str, Any]) -> None:
        from homeassistant import bootstrap

        hass_storage.update(storage)
        assert await bootstrap.async_load_base_functionality(hass)
        await hass.async_block_till_done()

    return boot


@pytest.fixture
def legacy_code(hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Install the legacy stub as this run's ``loxone`` integration (rollback re-enables and loads it).

    Core discovers custom components by scanning ``custom_components.__path__``
    - every ``custom_components`` directory on ``sys.path`` [D core,
    ``loader.py``, ``_get_custom_components`` (2026.11.0)]. The stub therefore
    goes into a fresh ``custom_components`` package under the test's temp dir,
    which ``syspath_prepend`` adds to the namespace path, and the loader's
    custom-components cache is dropped so the scan happens after that. The
    real PyLoxone is never installed or contacted: the stub loads entries
    without a network (``tests/fixtures/legacy_stub/loxone``).
    """
    stub = Path(__file__).resolve().parents[1] / "fixtures" / "legacy_stub" / "loxone"
    shutil.copytree(stub, tmp_path / "custom_components" / "loxone")
    monkeypatch.syspath_prepend(str(tmp_path))
    hass.data.pop(loader.DATA_CUSTOM_COMPONENTS, None)
