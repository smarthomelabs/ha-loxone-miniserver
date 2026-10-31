---
name: ha-testing
description: "Test policy for the Loxone Miniserver integration: real hass fixture from pytest-homeassistant-custom-component, real service calls with blocking=True, the aioloxone FakeMiniserver instead of mocks, syrupy snapshots, 100 percent config-flow coverage with error recovery, expected hardware values only from live checks, and the non-vacuity proof (scripts/prove_nonvacuous.sh). Use whenever you write, change, review or debug a test under tests/, or claim a bug is fixed."
license: Apache-2.0
metadata:
  version: "1"
  owner: ha-loxone-miniserver maintainers
---

# Testing the integration

## Why the rules are strict

The predecessor fork shipped four production bugs while 700+ tests were green, because the tests mocked
Home Assistant:

1. A sync callback was awaited; tests only ever passed `async def` callbacks.
2. The alarm arm-home/arm-away direction was inverted; the tests encoded the same wrong belief.
3. `ConfigEntry.async_update_entry` was called; it does not exist (the method is on
   `hass.config_entries` and is sync). A `MagicMock` entry has every attribute, so the test passed.
4. A command task was scheduled from an executor thread; sync service handlers run in the executor,
   and the test called the entity method directly instead of the service.

## Rules

1. **Real `hass`.** Use the `hass` fixture of `pytest-homeassistant-custom-component` (phcc). Set up
   with `MockConfigEntry(...).add_to_hass(hass)` and `await hass.config_entries.async_setup(entry.entry_id)`.
   Never build a `MagicMock`/`AsyncMock` config entry, registry, `hass` or service call.
   Never install `pytest-home-assistant` (core's in-tree plugin) next to phcc.
2. **Drive through HA.** Call actions with
   `await hass.services.async_call(domain, service, data, blocking=True)`. That is the only path that runs
   sync handlers in the executor, validates schemas and raises translated errors. Do not call entity
   methods or private integration helpers from tests.
3. **Assert what a user can observe:** `hass.states.get(...)`, registry entries, `entry.data` read back
   via `hass.config_entries.async_get_entry(entry_id)`, issues in the issue registry, frames the
   FakeMiniserver received. Not mock call counts.
4. **Mock only at the library boundary, and prefer not to.** Use `aioloxone.testing.FakeMiniserver`
   (aiohttp test server replaying redacted recorded frames from `tests/fixtures/recorded/<capture-id>/`).
   Push a state by feeding a frame, then `await hass.async_block_till_done()`. Patch `aioloxone`
   objects only for an error the fake cannot produce, and patch where used, not where defined.
5. **Snapshots.** One `snapshot_platform(hass, entity_registry, snapshot, entry.entry_id)` test per
   platform with `PLATFORMS` patched to that platform; plus diagnostics and device-registry snapshots.
   `uv run pytest --snapshot-update` only when the change is intended; review every `.ambr` diff in the
   PR. Do not assert by hand what a snapshot already pins.
6. **Config flow 100 %.** Every step (user, dhcp + discovery_confirm, reauth, reconfigure, options,
   takeover_select/confirm, integration_discovery). Each error (`cannot_connect`, `invalid_auth`,
   `unknown`) recovers **in the same test** to `CREATE_ENTRY` / `reauth_successful` /
   `reconfigure_successful`. Test the duplicate abort and assert the unique id. Patch
   `custom_components.loxone_miniserver.async_setup_entry` with `return_value=None` in flow tests.
7. **Hardware truth comes from hardware.** An expected value that encodes Miniserver behaviour (alarm
   direction, ventilation, meters, moods, casing) must come from a `LIVE-CHECKS.md` result or a recorded
   capture. Cite it in the test docstring (`"""... (LC-12, observed fw 17.2)."""`). If no result exists,
   the code uses a named helper, the test pins the helper's current assumption and says
   "assumption, LC-<n> open".
8. **Prove every new regression test non-vacuous.** Reintroduce the defect, watch the test fail, restore:
   `bash .agents/skills/ha-testing/scripts/prove_nonvacuous.sh defect.patch tests/test_x.py::test_y`.
   Put the printed line in the PR description.
9. **Style.** Annotate every test parameter (`hass: HomeAssistant`, `snapshot: SnapshotAssertion`,
   `freezer: FrozenDateTimeFactory`). No `if`/branching in a test body: split or parametrize with
   `pytest.param(..., id="...")`. Use `@pytest.mark.usefixtures` for fixtures you do not read. Use
   `Platform` members and `ATTR_*` constants, not string literals. Load substantial data with
   `load_json_object_fixture`. Time-based behaviour (token expiry, backoff) uses the `freezer` fixture
   (freezegun) and `async_fire_time_changed`, never `sleep`.
10. **Secrets never enter fixtures.** Recorded frames and structure files are redacted (no tokens, keys,
    salts, hashes, passwords, NFC `lastcode`/`lasttag`/`events`, real serials/MACs, names or rooms from a
    real house). Files under `tests/fixtures/recorded/` are immutable evidence: add, never edit.
11. **Run where CI runs.** The CI matrix pins min, latest and beta HA. A registry or flow change is not
    done until it passed on the min version too (the 2026.9 `via_device_id` lesson).

## Commands

```bash
uv run pytest -x -q                                   # whole suite, stop at first failure
uv run pytest tests/test_config_flow.py -q            # one module
uv run pytest -q -k reauth                            # by name
uv run pytest --snapshot-update tests/test_sensor.py  # intended snapshot change; review the .ambr diff
uv run pytest --cov=custom_components/loxone_miniserver --cov-report=term-missing
uv run python -c "import homeassistant.const as c; print(c.__version__)"   # which HA you test against
```

## Deeper material

- [reference/harness.md](reference/harness.md): the `conftest.py` fixtures (`mock_config_entry`,
  `fake_miniserver`, `setup_integration`, `push`) with code.
- [reference/fixtures-and-snapshots.md](reference/fixtures-and-snapshots.md): fixture layout, redaction,
  snapshots, the compatibility oracle `tests/snapshots/entity_names.json`.
- [scripts/prove_nonvacuous.sh](scripts/prove_nonvacuous.sh): the non-vacuity proof.
- Takeover tests: the `takeover-migration` skill, `reference/tests.md`.
