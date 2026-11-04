# Tests the takeover needs

Real `hass` only (see `ha-testing`). Pattern from core's `tests/components/marketplace/test_takeover.py`:
seed `hass_storage` with the three registry files and parametrize `load_registries` to `False` so the
registries load from the seeded storage:

```python
@pytest.mark.parametrize("load_registries", [False])
async def test_takeover_fork_v5(hass: HomeAssistant, hass_storage: dict[str, Any]) -> None:
    hass_storage.update(load_takeover_fixture("fork_v5"))
    await async_load_registries_and_entries(hass)  # helper in tests/takeover/conftest.py
    ...
```

## Fixtures: `tests/fixtures/takeover/<variant>/`

Three storage files in the format HA 2026.11 writes: `core.config_entries` (1.5),
`core.entity_registry` (1.24), `core.device_registry` (3.4). Plus one variant in the 2026.10
device-registry format (1.x with a `config_entries` list) to run core's own migration on the way in.
Prefer recording them from a throwaway HA instance running the fork 1.1.0 and upstream 0.10.2 against
the FakeMiniserver; hand-written only where recording is impossible, and say so in the variant's
`README.md`. Synthetic serials, names and areas only.

| Variant | Contains |
|---|---|
| `upstream_v4` | `data == {}`, credentials in `options`, `unique_id: null`, an intercom `switch` entry |
| `fork_v5` | credentials in `data`, `unique_id` = serial, token keys present |
| `two_miniservers` | two v5 entries with disjoint uuids plus one deliberate shared uuid |
| `smartmacherei` | expects a refusal |
| `customised` (applied to each above) | renamed entity_id, user-disabled entity, hidden entity with labels, aliases, device area, device `name_by_user`, entity area, voice exposure option, unit override option, a YAML `platform: loxone` sensor |

Fields to compare before/after: entry `entry_id, domain, version, minor_version, data, options,
unique_id, title, source, disabled_by, pref_disable_new_entities`; entity `entity_id, id, platform,
unique_id, config_entry_id, device_id, area_id, name, icon, labels, aliases, categories, options,
disabled_by, hidden_by, has_entity_name, original_name, unit_of_measurement, device_class,
previous_unique_id`; device `id, identifiers, config_entry_id, via_device_id, area_id, name_by_user,
labels, disabled_by`.

## Test groups (all required)

1. **End-to-end per variant.** Boot, run the flow, set up. Every compared field unchanged except
   platform, config entry and identifiers. `user`-disabled entities stay `user`; `config_entry`-derived
   ones become `None`. Device ids unchanged. Legacy entry disabled. Legacy issues deleted.
   **A second boot changes nothing** (compare full registry dumps).
2. **Statistics.** With `recorder_mock`: `async_import_statistics` for a sensor before; after the takeover
   `statistics_during_period` and `list_statistic_ids` return identical results.
3. **Idempotency and crash.** Patch `async_update_entity_platform` to raise after N moves, restart,
   assert completion; the snapshot file is not overwritten; running the flow twice for one serial aborts
   `already_configured`.
4. **Collisions.** User created a fresh `loxone_miniserver` entry first (`..._2` entities): the legacy
   record wins and the duplicate is removed. A device identifier already claimed: entities are re-pointed.
5. **Guards.** Legacy entry `LOADED` → no adoption, `takeover_blocked` raised. Legacy code uninstalled
   (no `custom_components/loxone`) → takeover still works, rollback not offered.
6. **Rollback.** Full round trip: registries equal the fixture except `modified_at`; aliases removed
   first, the old services register afterwards.
7. **1:1 mapping (`tests/takeover/test_mapping.py`).** Build a v5 registry from
   `tests/snapshots/entity_names.json` (110 records); take over; set up against the same `LoxAPP3.json` on
   the FakeMiniserver. Every `(domain, unique_id)` is claimed by a **loaded** entity with the identical
   entity_id; no entity_id ends in `_2`; the "not continued" list is empty or exactly the declared
   exceptions (intercom `switch` → `button`); `unit_of_measurement`, `state_class` and `device_class`
   equal the extended snapshot.
8. **Scanner.** Fixture `automations.yaml` / `scripts.yaml` with every pattern of the scan table, a
   blueprint automation and one that fails validation; assert the exact findings list.
9. **Shims.** Alias registration skipped when a `loxone` entry is loaded or the service exists;
   forwarding preserves `context`; `loxone_send` honoured only for known uuids; legacy events fired only
   for taken-over entries and never carry any of the five SR-7.1 credential states
   (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult` — library structure spec, finding K-20).
10. **Matrix.** All of the above on the minimum HA (`hacs.json`), latest and beta, as in `ci.yaml`.

Each new takeover test gets the non-vacuity proof (`ha-testing`): e.g. swap the device/entity move order
and show group 1 fails on `disabled_by`; drop the collision pre-check and show group 4 fails.
