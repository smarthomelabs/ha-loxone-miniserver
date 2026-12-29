"""The adoption runs before the session connects (WP-P.20a fix round, core plan §1.3/§1.4).

The custom build's ``__init__.py`` overlay moves the legacy records under the
new entry **before** the core setup builds and connects the session. Two
setup failures used to stop the setup before the adoption ran, and keep every
record under the legacy entry until a setup got past the login:

* the Miniserver does not answer (``cannot_connect``, a retry);
* a different Miniserver answers at the stored address (the replaced card,
  D-3).

Both now find the records already moved - entities and devices, under the
new entry, unique ids verbatim - with the phase at ``adopted`` (the "not
continued" report needs the platforms, so the phase closes only on a setup
that forwards them). The adoption is idempotent, so the retry that succeeds
moves nothing more and closes the phase.

Non-vacuity: with the adoption back after ``_check_identity`` in the core
setup (the pre-P.20a order) both tests fail at the first registry assertion
(``prove_nonvacuous.sh``, report WP-P.20 "P.20a fix round").
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest
from aioloxone import ConnectionState, LoxoneConnectionError
from aioloxone.testing import FakeClient, FakeMiniserverConfig, MiniserverHarness
from aioloxone.testing.device import FAKE_PASSWORD, FAKE_USER
from custom_components.loxone_miniserver import entry as core_entry
from custom_components.loxone_miniserver.compat.takeover import (
    TAKEOVER_DATA_KEY,
    TAKEOVER_KEY_PHASE,
    TAKEOVER_PHASE_ADOPTED,
    TAKEOVER_PHASE_DONE,
    adopt,
)
from custom_components.loxone_miniserver.compat.takeover import (
    scanner as takeover_scanner,
)
from custom_components.loxone_miniserver.const import CONFIG_ENTRY_MINOR_VERSION, CONFIG_ENTRY_VERSION, DOMAIN
from custom_components.loxone_miniserver.issues import ISSUE_KEY_REPLACED
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import (
    ATTR_RESTORED,
    CONF_HOST,
    CONF_PASSWORD,
    CONF_PORT,
    CONF_SSL,
    CONF_USERNAME,
    STATE_UNAVAILABLE,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant.common import MockConfigEntry
from tests.config_flow.conftest import address
from tests.conftest import FakeConfigFactory, HarnessFactory, Loxapp3With
from tests.probe import probe_reply
from tests.takeover.test_adopt import SERIAL, _confirm_takeover

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

pytestmark = pytest.mark.parametrize("load_registries", [False])

LEGACY_ENTRY_ID = "legacy-v5"
#: A synthetic serial of another Miniserver answering at the stored address.
OTHER_SERIAL = "504F94000099"


@pytest.fixture
def loxone_fake_config(
    loxone_fake_config_factory: FakeConfigFactory, loxapp3_with: Loxapp3With
) -> FakeMiniserverConfig:
    """The takeover house of ``test_adopt`` (the ``C.3`` overlay plus the notifications state)."""
    document = loxapp3_with("C.3")
    document.setdefault("globalStates", {})["notifications"] = "00000000-0000-0000-0000000000000304"
    return loxone_fake_config_factory(document)


def _frozen_records(storage: dict[str, Any]) -> tuple[dict[str, str], set[str]]:
    """The legacy entity ids with their unique ids, and the legacy device ids, as frozen."""
    entities = {
        item["entity_id"]: item["unique_id"]
        for item in storage["core.entity_registry"]["data"]["entities"]
        if item["config_entry_id"] == LEGACY_ENTRY_ID
    }
    devices = {
        item["id"]
        for item in storage["core.device_registry"]["data"]["devices"]
        if LEGACY_ENTRY_ID in item.get("config_entries", [])
    }
    return entities, devices


def _assert_adopted(hass: HomeAssistant, entry: ConfigEntry[Any], storage: dict[str, Any]) -> None:
    """Every frozen legacy record is now this entry's, ids verbatim; nothing is left on the legacy entry."""
    entities, devices = _frozen_records(storage)
    assert entities, "the fixture has legacy entities"
    registry = er.async_get(hass)
    for entity_id, unique_id in entities.items():
        moved = registry.async_get(entity_id)
        assert moved is not None, entity_id
        assert (moved.platform, moved.config_entry_id) == (DOMAIN, entry.entry_id), entity_id
        assert moved.unique_id == unique_id, entity_id
    dev_reg = dr.async_get(hass)
    assert devices <= {device.id for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)}
    assert er.async_entries_for_config_entry(registry, LEGACY_ENTRY_ID) == []
    assert dr.async_entries_for_config_entry(dev_reg, LEGACY_ENTRY_ID) == []


def _phase(entry: ConfigEntry[Any]) -> str:
    return str(entry.data[TAKEOVER_DATA_KEY][TAKEOVER_KEY_PHASE])


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_failed_connect_still_adopts_and_the_retry_finishes(  # noqa: PLR0913 - pytest fixtures
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config: FakeMiniserverConfig,
) -> None:
    """No answer at setup: the records move anyway, the entry retries, the next setup closes the phase."""
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, LEGACY_ENTRY_ID)
    await loxone_harness.fake.stop()  # the port stays in the entry; nothing listens on it now

    await entry.async_setup_locked(hass)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_connect"
    _assert_adopted(hass, entry, legacy_storage)
    assert _phase(entry) == TAKEOVER_PHASE_ADOPTED  # the report waits for a forward
    assert (DOMAIN, f"takeover_review_{entry.entry_id}") in ir.async_get(hass).issues

    # The Miniserver is back (a new fake for the same house and serial): the
    # retry's adoption finds nothing to move, the forward closes the phase.
    back = await loxone_harness_factory(loxone_fake_config)
    where = address(back)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HOST: where.host, CONF_PORT: where.port})
    await entry.async_setup_locked(hass)
    await hass.async_block_till_done()

    # mypy keeps the SETUP_RETRY narrowing across the retry; the state did change.
    assert entry.state is ConfigEntryState.LOADED  # type: ignore[comparison-overlap]
    _assert_adopted(hass, entry, legacy_storage)
    assert _phase(entry) == TAKEOVER_PHASE_DONE
    hub = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, SERIAL), config_entry_id=entry.entry_id)
    assert hub is not None
    assert hub.id == "hub-504F94000001"  # the moved hub is the hub device, not a second one


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_a_different_miniserver_answering_still_adopts(  # noqa: PLR0913 - pytest fixtures
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    loxone_harness_factory: HarnessFactory,
    loxone_fake_config_factory: FakeConfigFactory,
    loxapp3_with: Loxapp3With,
) -> None:
    """Serial mismatch at setup: the replaced card stops the setup, but after the adoption moved the records.

    The records are this entry's whatever box answers at the address: the
    takeover confirmed the serial when the owner chose it, and the replaced
    repair (D-3) moves the entry - with its records - to the new device.
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, LEGACY_ENTRY_ID)
    other = await loxone_harness_factory(loxone_fake_config_factory(loxapp3_with("C.3"), serial=OTHER_SERIAL))
    where = address(other)
    hass.config_entries.async_update_entry(entry, data={**entry.data, CONF_HOST: where.host, CONF_PORT: where.port})

    await entry.async_setup_locked(hass)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert (DOMAIN, f"{ISSUE_KEY_REPLACED}_{entry.entry_id}") in ir.async_get(hass).issues
    _assert_adopted(hass, entry, legacy_storage)
    assert _phase(entry) == TAKEOVER_PHASE_ADOPTED
    # the identity check still guards everything after it: no hub device for the stranger
    dev_reg = dr.async_get(hass)
    assert dev_reg.async_get_device_by_identifier((DOMAIN, OTHER_SERIAL), config_entry_id=entry.entry_id) is None


@pytest.mark.parametrize("legacy_storage", ["legacy_v5"], indirect=True)
async def test_the_takeover_steps_run_around_the_first_push_update(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    legacy_storage: dict[str, Any],
    loxone_harness: MiniserverHarness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The core hook runs the compat steps at their positions inside the error mapping (WP P.23a2, review M1).

    ``after_platforms`` closes the takeover phase while the session is still
    ``CONNECTING`` — before ``start_updates()`` arms the push stream, which is
    what keeps the "not continued" report ahead of the first mood list
    (``scene.py`` reads the closed phase there). ``after_start`` — scanner,
    takeover issues, alias re-check, event bridge, bridge card — runs last,
    with the stream up. Both ride the extension seam (``extension.py``), so
    an error from either one maps like every other setup error.

    Non-vacuity: moving the marked ``after_platforms`` call after
    ``start_updates()`` records ``CONNECTED`` and fails the first order
    assertion; moving ``after_start`` before it records ``CONNECTING`` and
    fails the second (``prove_nonvacuous.sh``).
    """
    await boot(legacy_storage)
    entry = await _confirm_takeover(hass, loxone_harness, LEGACY_ENTRY_ID)

    seen: list[tuple[str, ConnectionState]] = []
    real_finish = adopt.async_finish_after_platforms
    real_scanner = takeover_scanner.async_setup_scanner

    async def watch_finish(*args: Any, **kwargs: Any) -> Any:
        seen.append(("after_platforms", entry.runtime_data.session.state))
        return await real_finish(*args, **kwargs)

    async def watch_scanner(*args: Any, **kwargs: Any) -> Any:
        seen.append(("after_start", entry.runtime_data.session.state))
        return await real_scanner(*args, **kwargs)

    # The hooks resolve both through their modules at call time (compat/hooks.py),
    # so patching the target is what the registered step actually runs.
    monkeypatch.setattr(adopt, "async_finish_after_platforms", watch_finish)
    monkeypatch.setattr(takeover_scanner, "async_setup_scanner", watch_scanner)

    await entry.async_setup_locked(hass)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert [label for label, _ in seen] == ["after_platforms", "after_start"]
    assert seen[0][1] is ConnectionState.CONNECTING  # the report precedes the first push
    assert seen[1][1] is ConnectionState.CONNECTED  # the compat start follows the stream
    assert _phase(entry) == TAKEOVER_PHASE_DONE


async def test_an_error_from_the_last_step_maps_like_every_other_setup_error(
    boot: Callable[[dict[str, Any]], Awaitable[None]],
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Unload the forwarded switches and retry when ``after_start`` fails."""
    await boot({})
    fake = FakeClient(serial=SERIAL)
    monkeypatch.setattr(core_entry, "MiniserverClient", lambda *args, **kwargs: fake)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=SERIAL,
        version=CONFIG_ENTRY_VERSION,
        minor_version=CONFIG_ENTRY_MINOR_VERSION,
        data={
            CONF_HOST: "127.0.0.1",
            CONF_PORT: 80,
            CONF_SSL: False,
            CONF_USERNAME: FAKE_USER,
            CONF_PASSWORD: FAKE_PASSWORD,
        },
    )
    entry.add_to_hass(hass)

    async def refuse(*args: Any, **kwargs: Any) -> None:
        assert any(not state.attributes.get(ATTR_RESTORED) for state in hass.states.async_all(Platform.SWITCH))
        message = "scanner refused in the test"
        raise LoxoneConnectionError(message)

    monkeypatch.setattr(takeover_scanner, "async_setup_scanner", refuse)

    with probe_reply(SERIAL):
        await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.error_reason_translation_key == "cannot_connect"
    assert all(
        state.state == STATE_UNAVAILABLE and state.attributes.get(ATTR_RESTORED)
        for state in hass.states.async_all(Platform.SWITCH)
    )
