# WP-P.25 — fixes for the live findings of 2026-12-25

Role: int-builder (skills: herdr-worker, int-builder). Branch `wp/P.25-live-findings`
from integration `main` @ `798fb78`, worktree clean at start (`git status --short`
empty, `git log --oneline main..HEAD` empty). Scope: observations O1–O4 of the
brief (O5 is information only and was left alone). No network, no contact with
any Miniserver, Home Assistant or LAN host; the sibling `aioloxone` was only read.

## Commits

| Commit | Item |
|---|---|
| `2566dbf` weather: add the entity only with this session's first table | 1 (O1) |
| `a5244bb` sensor: add a ventilation's indoor temperature on its first real reading | 2 (O2) |
| `6b68bb6` stale: let empty devices go even while their control is in the structure | 3 (O3) |
| `14745e3` platform_setup: remove emptied devices without remove_config_entry_id | 4 (O4) |
| `da58dc1` tests: ignore the camera library notice in the weather error checks | test fix found by the non-vacuity run |
| `96bcbb2` tests: cover the cleanup hold and the mid-session indoor seed | coverage of two new branches |

Item 5 (CHANGELOG `## Unreleased` → Fixed, `docs/integration.md`) is in the
commit of each item, one bullet and one doc sentence per item.

## Item 1 — O1, weather entity unknown for good

**Cause.** `weather.py` already added the entity only on the first weather table
(WP-B.23, `LC-B.23-1`). But when a registry record existed, setup re-added the
entity from the record and armed no watch. The owner's record dates from a build
before B.23, when the entity was created from the `weatherServer` section alone.
That record kept the entity *unknown* for good.

**Structure-level signal?** None that works. `weather.md` §1 treats "section
present" as "subscription present", and the owner's Miniserver disproves that: it
has the section and sends no table. No other structure field says weather data
will arrive. The first table stays the only creation trigger.

**Decision: remove the earlier record at setup and let the first table create the
entity again** (option "covered by cleanup" of the brief, done in the weather
platform itself because the weather unique id starts with the serial and the
uuid sweep never judges it). Reasons:

- Keeping the record and waiting for a table leaves a "no longer provided"
  orphan for good on a Miniserver without weather data, which the brief rules out.
- Home Assistant restores a removed entity when the same (domain, platform,
  unique id) is created again: entity id, name, area, labels, enabled/hidden
  state, options, registry id (`entity_registry.py`, `deleted_entities`, pinned
  2026.11 and core dev). History stays under the same entity id.
- The cost: on a house with weather data, the entity is absent from setup
  until the first table of the new session. Before this change it was
  *unknown* in that window, so it carried no value either.
- A takeover review hold (`cleanup_held`) keeps the record. That path is the
  helper's `# feature: extension` early return, so it leaves the core export
  with the extension rows.

Once created, the entity behaves as before: it stays for the session and is
*unknown* after a reconnect until the next table.

Tests (`tests/platforms/test_weather.py`):

- `test_a_record_from_an_earlier_build_without_tables_is_removed_at_setup` (new: the owner's case; a later table returns the same entity id)
- `test_the_entity_returns_with_the_first_table_after_a_reload` (replaces `test_the_entity_returns_with_the_tables_after_a_restart`: no entity until the first table, then same entity id and the user's name restored, one entity, no duplicate-add error)
- `test_a_reload_with_a_registry_record_restores_the_entity_without_a_table` was removed: it asserted exactly the behaviour O1 reports.
- `test_a_held_cleanup_keeps_the_earlier_record` (new, commit `96bcbb2`)

Non-vacuity (`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`, run with
`UV_FROZEN=1` because the script calls plain `uv run`, which would rewrite the
protected `uv.lock`):

```
Non-vacuous: tests/platforms/test_weather.py::test_a_record_from_an_earlier_build_without_tables_is_removed_at_setup fails with d1_weather_restores_record.patch applied (1 failed, 5 warnings in 0.71s), passes without it (1 passed, 5 warnings in 0.51s).
Non-vacuous: tests/platforms/test_weather.py::test_the_entity_returns_with_the_first_table_after_a_reload fails with d1_weather_restores_record.patch applied (1 failed, 5 warnings in 0.75s), passes without it (1 passed, 5 warnings in 0.73s).
Non-vacuous: tests/platforms/test_weather.py::test_a_held_cleanup_keeps_the_earlier_record fails with d1b_weather_hold_ignored.patch applied (1 failed, 5 warnings in 0.71s), passes without it (1 passed, 5 warnings in 0.55s).
```

`d1` puts back the old "record → add at setup" branch. `d1b` drops the hold check.
The first run of the reload test came back BROKEN: run on its own, the test sees
Home Assistant's one-time libturbojpeg notice from the camera import, and its
"no error logged" check failed. That check is older than this package. Commit
`da58dc1` filters out that one logger, and the proof above is the rerun.

## Item 2 — O2, ventilation indoor temperature unknown for good

**Are first state values known at entity creation? No.** In `__init__.py` the
order is `async_forward_entry_setups` first, then `session.start_updates()`, so
when the platforms build their rows the session has no state values at all.
`ControlSchema.predicate` sees only the `Control`. So the cheap "decide at
creation" signal does not exist.

**Decision: add the sensor when the first non-sentinel value arrives** (rather
than creating it disabled by default). A disabled-by-default default does nothing
for the owner's existing, enabled record, and for a block with an indoor sensor
it would hide a real reading. Implementation, all in `sensor.py` so PR 1
(`registry.py`, `platform_setup.py`) stays byte-identical:

- `LoxoneIndoorTemperatureSensor` (a marker subclass) is the `entity_cls` of
  the `temperatureIndoor` row.
- `_hold_back_indoor` wraps the platform's add callback, which is also the one
  the dynamic pass uses. It passes every other entity through and arms
  `_watch_indoor` for each indoor sensor. That function subscribes to the
  state and adds the entity on the first value that is a number other than
  `-99`. The dynamic pass re-forwards platforms on a running session, so it
  also seeds from the session snapshot when arming. Like the weather watch, it
  adds nothing to a platform that is gone.
- The unique id is unchanged. A record an earlier setup left is removed before
  arming (unless the cleanup is held), and the first reading brings it back
  under the same entity id (Home Assistant's deleted-entity restore, as in
  item 1). Once added, a later `-99` publishes nothing, as before (`LC-I.F9-5`).

**Siblings with the same pattern:** none. `sensor.py` has one no-sensor sentinel
(`_NO_INDOOR_SENSOR = -99.0` on `temperatureIndoor`). The `-99` pins in
`test_minus_ninety_nine_on_the_indoor_temperature_is_no_reading` keep the
outdoor temperature's `-99` a reading. The only other sentinel in the
integration is `energy.py`'s documented `-1337` "no price" on wallbox prices. That
is a missing value on a meter that does exist, not a missing sensor, so it keeps
its entity.

Tests (`tests/platforms/test_ventilation_flags.py`, `tests/platforms/test_sensor.py`):

- `test_a_block_that_streams_only_minus_ninety_nine_gets_no_indoor_sensor` (new)
- `test_an_indoor_record_of_a_block_without_a_sensor_is_removed_at_setup` (new)
- `test_a_sensor_platform_set_up_mid_session_seeds_the_indoor_sensor` (new, commit `96bcbb2`)
- adapted: `test_minus_ninety_nine_on_the_indoor_temperature_is_no_reading` (no longer asserts the entity exists before a value); `test_ventilation_readings` (waits for the entity from its first reading); `test_every_sensor_is_unknown_until_its_first_value` (indoor sensor absent, count 30 → 29); `test_snapshot` pushes one indoor reading.

Snapshot diff (`tests/platforms/snapshots/test_sensor.ambr`), one line:
`sensor.hallway_air_handler_indoor_temperature-state`: `'state': 'unknown'` →
`'state': '21.0'`. Without a value the entity no longer exists, so the test
pushes 21.0 to keep the entity in the snapshot. Its registry entry is unchanged.

```
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_a_block_that_streams_only_minus_ninety_nine_gets_no_indoor_sensor fails with d2_indoor_not_held_back.patch applied (1 failed, 5 warnings in 0.64s), passes without it (1 passed, 5 warnings in 0.71s).
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_an_indoor_record_of_a_block_without_a_sensor_is_removed_at_setup fails with d2b_indoor_record_kept.patch applied (1 failed, 5 warnings in 0.60s), passes without it (1 passed, 5 warnings in 0.54s).
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_a_sensor_platform_set_up_mid_session_seeds_the_indoor_sensor fails with d2c_no_snapshot_seed.patch applied (1 failed, 5 warnings in 0.77s), passes without it (1 passed, 5 warnings in 0.67s).
```

## Item 3 — O3, empty devices the user cannot delete

`stale.py`:

- `_is_empty(hass, entry, device)` is true when the device is not the hub,
  carries **no entity at all** (disabled ones and other integrations' included)
  and is the `via_device_id` parent of no device of this entry. The brief says
  "no entity of this entry", but deleting a device takes every entity on it
  along. The existing `test_the_sweep_keeps_a_device_that_still_carries_an_entity`
  (a `template` entity riding the device) failed under the narrower reading, so
  any entity counts.
- `async_remove_config_entry_device` still answers True for a device whose
  control is gone, and now also for an empty device whose control is still in
  the structure.
- `async_remove_empty_devices(hass, entry, planned)` runs once at setup, after
  the uuid sweep, in `dynamic.async_watch_structure` (after the platforms are
  forwarded, before updates start). It keeps every device that backs a planned
  row, because such a device may be waiting for a deferred entity (item 2's
  indoor sensor). It runs only when `async_remove_stale` trusted the structure:
  that function now returns `False` while the cleanup is held or the
  more-than-half guard refused, so "nothing at all is removed" stays true.
- Test helper `tests/dynamic/conftest.py::add_orphan` now links the orphan's
  switch record to its device, as a real stale record does. Unlinked, the
  orphan devices looked empty, and the share-guard tests failed for that reason
  only.

Tests (`tests/dynamic/test_stale.py`):

- `test_the_setup_sweep_removes_an_empty_device_of_a_present_control` (a `<present uuid>/sensors` device, as in the owner's tracker device, is gone after setup; the control's own device stays)
- `test_the_removal_gate_allows_an_empty_device_of_a_present_control` (empty → True; disabled entity → False; another integration's entity → False; parent of a child device → False)

```
Non-vacuous: tests/dynamic/test_stale.py::test_the_removal_gate_allows_an_empty_device_of_a_present_control fails with d3_manual_refuses_empty.patch applied (1 failed, 5 warnings in 0.54s), passes without it (1 passed, 5 warnings in 0.52s).
Non-vacuous: tests/dynamic/test_stale.py::test_the_setup_sweep_removes_an_empty_device_of_a_present_control fails with d3b_sweep_keeps_empty.patch applied (1 failed, 5 warnings in 0.54s), passes without it (1 passed, 5 warnings in 0.53s).
Non-vacuous: tests/dynamic/test_stale.py::test_the_removal_gate_allows_an_empty_device_of_a_present_control fails with d3c_only_own_entities_count.patch applied (1 failed, 5 warnings in 0.55s), passes without it (1 passed, 5 warnings in 0.63s).
Non-vacuous: tests/registry/test_plan.py::test_the_sweep_keeps_a_device_that_still_carries_an_entity fails with d3c_only_own_entities_count.patch applied (1 failed, 5 warnings in 0.64s), passes without it (2 passed, 5 warnings in 0.91s).
```

## Item 4 — O4, deprecated `remove_config_entry_id`

What the two versions offer: on core dev (`helpers/device_registry.py`
`async_update_device`), `remove_config_entry_id` naming the device's owning
entry with no pending move **removes the device**, because a device has
exactly one config entry. The same holds on the pinned 2026.11 (the existing
comment in `stale.py`, review 7). Both versions have
`DeviceRegistry.async_remove_device`. Both call sites (`platform_setup.py`
`async_remove_unplanned`, `unsupported.py`) list devices through
`async_entries_for_config_entry` for this entry and remove a device only after
checking that it carries no entity. That is the case the platform_setup
docstring names: the device belongs to this entry alone. Both now call
`async_remove_device(device.id)`.

Test: `tests/meta/test_deprecated_device_api.py` parses every `.py` file under
`integration/loxone_miniserver` and `custom/overlay` and fails on any call that
passes the keyword `remove_config_entry_id` (an AST scan, so a comment naming
it does not trip it, and it runs the same on every Home Assistant version). It
has a probe case that shows the scan finds the keyword.

```
Non-vacuous: tests/meta/test_deprecated_device_api.py::test_no_source_passes_remove_config_entry_id fails with d4_deprecated_keyword_back.patch applied (1 failed, 5 warnings in 0.29s), passes without it (2 passed, 5 warnings in 0.27s).
```

The existing option-sweep and unsupported-sweep tests (`tests/registry/test_plan.py`,
`tests/unsupported/`) still pass on the new call.

## Item 6 — export check

Compared `scripts/export_core.py` `build_export(row, with_closure=True)` for every
row between `798fb78` (extracted with `git archive`) and this branch:

```
row 1: []
row 2: []
row 3: []
4 error in ['old', 'new']        # row 4 fails on main too (health.py translation keys), unrelated
row 5..17:  ['sensor.py', 'unsupported.py']
row 18..19: ['sensor.py', 'stale.py', 'unsupported.py']
row 20..21: ['platform_setup.py', 'sensor.py', 'stale.py', 'unsupported.py']
row 22..23: ['platform_setup.py', 'sensor.py', 'stale.py', 'unsupported.py', 'weather.py']
row 24..29: ['dynamic.py', 'platform_setup.py', 'sensor.py', 'stale.py', 'unsupported.py', 'weather.py']
```

**PR 1 is byte-identical.** `async_remove_unplanned` is cut from row 1 by its
feature marker, so the `platform_setup.py` change first shows in row 20. A first
version imported `stale` into `weather.py`/`sensor.py`, and then a bare
`extension` call. Both pulled extra modules into earlier closures (`stale.py`
into row 8's `FEATURES`, and `extension.py` plus the marked lines of
`__init__.py`/`config_flow.py` into rows 5–17); `test_export_core` caught the
first. The final code reads the hold through a `# feature: extension` early
return, the same shape `platform_setup.py` uses, so later rows change only in
the files this package edits.

```
$ uv run --frozen pytest -q -p no:cacheprovider tests/test_export_core.py
203 passed, 5 warnings in 152.64s (0:02:32)
```

## Gates (on `96bcbb2`)

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2535 passed, 5 skipped, 7 warnings in 856.08s (0:14:16)

$ uv run --frozen python scripts/check_coverage.py
100 % file _core/config_flow.py: enforced
100 % file _core/options_flow.py: enforced
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 71 modules.
#   sensor.py 98 %, stale.py 99 %, weather.py 98 %, unsupported.py 97 %, dynamic.py and platform_setup.py 100 %

$ uv run --frozen mypy
Success: no issues found in 243 source files
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
313 files already formatted
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current

$ uv run --frozen prek run --all-files
ruff check..........................Passed
ruff format.........................Passed
Detect hardcoded secrets............Passed
mypy --strict.......................Passed
protected files (owner-only list, licence, policy, released CHANGELOG)...Passed
guard parity (scripts/guard/* against PARITY.sha256)...Passed
agent files in sync with AGENTS.md..Passed
custom build generated from integration/ + custom/overlay/...Passed
pytest (fast subset, no network)....Passed
(every hook Passed)
```

`scripts/check-aioloxone-ref.sh` (an int-builder gate, not in the brief's list)
passed early in the session (`OK: aioloxone resolves to <worktree>/aioloxone at
4bd565f… == <home>/github/aioloxone@main`). On `96bcbb2` it fails because library
`main` moved to `55dcb34` during the session. The sibling worktree is read-only
for this package, so it was not moved. This package uses no new library API.
Rerun against current `main` before merge.

## Strings, patches, questions, left out

- No new or changed `strings.json` text, so nothing needs nl/de/cs review.
- No protected path touched, no proposed patch.
- No questions.
- Left out on purpose: O5 (notifications sensor *unknown* is the honest state);
  `weather.md` §1 still says "section present = subscription". The B.23
  spec-owner question already covers that, and `docs/spec/` was not edited.
- Line `sensor.py` 595 (the entry-state arm of `_platform_live`) is not covered:
  the subscriptions are released on unload, so a value cannot reach it in a
  test. The same arm in `weather.py` is in the same position.

## Fix round P.25b

Review: Codex, FIX FIRST on `66924c5` (one blocker, four majors, one minor).
Branch `wp/P.25-live-findings`, clean at `66924c5` at the start; only commits
were added. Library sibling left at `4bd565f` as the brief says.

| Commit | Findings |
|---|---|
| `8e9b960` sensor: keep a pending indoor record and follow the plan while waiting | 1 (sensor), 2 |
| `4b84a96` weather: keep an earlier record until the structure drops the service | 1 (weather), 6 |
| `0ac12cf` weather: keep the session's latest table for a late weather platform | 3 |
| `62cb387` stale: never remove shared or parent devices, and gate manual removal | 4, 5 |
| `fb78f5d` tests: pin that a replaced sensor platform's indoor watch adds nothing | 2 (extra test) |
| `0c16b22` sensor: name no dynamic-pass function in the indoor watch docstring | export hygiene (rows 5–23) |

The defect patches used for every proof below put one generated module back to
its `66924c5` version (`git diff HEAD 66924c5 -- custom_components/loxone_miniserver/<m>.py`):
`defect_sensor.patch`, `defect_weather.patch`, `defect_stale.patch`. The script ran with
`UV_FROZEN=1`, as in round 1.

### Finding 1 (blocker): never release a record before the session proves the entity dead

**Design chosen: keep the registry record and add the entity object only when data
arrives.** The other option the brief named (add the entity at once and keep it
*unavailable* until the first value) leaves a permanently unavailable entity on
the owner's house, where no weather table ever arrives. That is the O1 complaint
under another state name, and it would also show an entity that has never had a
value. A kept record without an entity object is what Home Assistant already
shows for a record that nothing provides right now: *unavailable* with
`restored: true`, marked "no longer provided", never *unknown*, and deletable by
the user. It reserves the entity id, so the id and the recorder history stay
joined whenever data comes.

What counts as proof of death, per entity:

- **Ventilation indoor temperature:** a `-99` value on the block, the no-sensor
  sentinel of `LC-I.F9-5` (owner decision 2026-11-21). Only then is the record
  removed (`_forget_record`), unless the cleanup is held. A first real reading
  adds the entity under the kept record.
- **Weather:** only a structure without a `weatherServer` section (finding 6).
  A section without tables proves nothing, so the record stays. **Consequence for
  the owner's house:** the earlier `weather.<hub>_weer` record stays as a "no
  longer provided" entity. The owner deletes it once in its entity settings, and
  nothing recreates it unless a table arrives. This is in `docs/integration.md`
  (weather row) and `CHANGELOG.md`. A time-based proof such as "no table within N
  hours" was rejected: no document gives a delivery interval, so N would be a
  guess.

Tests:

- `tests/platforms/test_ventilation_flags.py::test_an_indoor_record_keeps_its_entity_id_until_the_first_reading`:
  the first table has no indoor value. The record is kept. Another entity that
  asks for the same object id gets another one. The first reading brings the
  sensor back with the same entity id and the same registry id.
- `tests/platforms/test_weather.py::test_a_record_of_an_earlier_setup_keeps_its_entity_id_until_the_first_table`:
  the same check for weather (rival entity, same entity id and registry id after the first table).
- `tests/platforms/test_weather.py::test_the_entity_returns_with_the_first_table_after_a_reload`
  (changed): after a reload the record is kept and only Home Assistant's
  not-provided placeholder (`unavailable`, `restored: true`) exists until the
  first table.
- Round-1 tests that still hold unchanged: `test_a_block_that_streams_only_minus_ninety_nine_gets_no_indoor_sensor`,
  `test_an_indoor_record_of_a_block_without_a_sensor_is_removed_at_setup` (now
  removed on the `-99`, which its first table carries).
- Removed: `test_a_record_from_an_earlier_build_without_tables_is_removed_at_setup`
  asserted the released record that the blocker rejects. Its replacement is the
  weather test above.

```
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_an_indoor_record_keeps_its_entity_id_until_the_first_reading fails with defect_sensor.patch applied (1 failed, 5 warnings in 0.59s), passes without it (1 passed, 5 warnings in 0.50s).
Non-vacuous: tests/platforms/test_weather.py::test_a_record_of_an_earlier_setup_keeps_its_entity_id_until_the_first_table fails with defect_weather.patch applied (1 failed, 5 warnings in 0.59s), passes without it (1 passed, 5 warnings in 0.44s).
Non-vacuous: tests/platforms/test_weather.py::test_the_entity_returns_with_the_first_table_after_a_reload fails with defect_weather.patch applied (1 failed, 5 warnings in 0.58s), passes without it (1 passed, 5 warnings in 0.67s).
```

The recorder is not loaded in these tests. "History stays joined" is shown by
its key: the recorder stores states by entity id, and the test asserts that the
entity id and the registry id are unchanged.

### Finding 2 (major): pending watchers follow the plan

The indoor watch is now a small class (`_IndoorWatch`, `sensor.py`). It looks up
its row in `runtime.plan` at every step:

- `dynamic._async_apply_change` sends a new dispatcher signal,
  `dynamic.signal_plan_changed(entry_id)`, once per settled pass after the stale
  sweep. The watch then re-reads its row, stops when the row left the plan, and
  resubscribes when the row's `temperatureIndoor` state moved.
- Before every add it re-validates the row. The entity it adds is built from
  the **current** row, not from the object the first setup built.
- A reload ends the watch through `entry.async_on_unload`, as before.
- It belongs to the platform object that armed it (`async_get_current_platform()`
  in the platform setup). The old check, "any sensor platform of this entry is
  live", let the watch of a replaced platform add through the platform that was
  gone. Weather got the same change (`_weather_platform_live(hass, entry, platform)`).

Export: the two signal lines in `sensor.py` are marked `# feature: dynamic`, so
rows 5–23 ship without them. Commit `0c16b22` drops the one docstring mention
those rows would still have carried.

Tests:

- `test_a_pending_indoor_sensor_whose_block_left_the_structure_never_appears`:
  a deploy removes the block (no reload), then a late value on the old state
  registers nothing.
- `test_a_pending_indoor_watch_of_a_replaced_platform_adds_nothing`: the sensor
  platform is unloaded and set up again before the first reading. The reading
  adds the sensor once, on the live platform, with no error logged. This test also
  drives the watch's re-validation before an add (`_offer` → `follow_plan`).

```
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_a_pending_indoor_sensor_whose_block_left_the_structure_never_appears fails with defect_sensor.patch applied (1 failed, 5 warnings in 0.52s), passes without it (1 passed, 5 warnings in 0.55s).
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_a_pending_indoor_watch_of_a_replaced_platform_adds_nothing fails with defect_sensor.patch applied (1 failed, 5 warnings in 0.48s), passes without it (1 passed, 5 warnings in 0.52s).
```

### Finding 3 (major): a table before the weather platform is not lost

`LoxoneRuntime.weather_table` holds the session's latest `WeatherEvent`.
`entry.SessionEvents.handle`, which runs at entry scope from before the platforms
are forwarded, sets it. `async_watch_first_table` takes it as its first table
when it is armed. A cold setup still forwards the platforms before
`start_updates()`, so routine setups do not change. In the export the field and
the two handler lines are scheduled with the weather row (`docs/core/export-map.yaml`:
`entry.py` and `runtime.py`, `weather_table: 22`). In rows 1–21 they are cut, and
the `WeatherEvent` import goes with them.

Test: `test_a_table_before_the_weather_platform_is_set_up_is_not_lost`. The entry
is loaded with the sensor platform only, a table is pushed, and the weather
platform is then forwarded. The entity appears with that table's reading.

```
Non-vacuous: tests/platforms/test_weather.py::test_a_table_before_the_weather_platform_is_set_up_is_not_lost fails with defect_weather.patch applied (1 failed, 5 warnings in 0.58s), passes without it (1 passed, 5 warnings in 0.63s).
```

### Finding 4 (major): shared devices and foreign parents

- `_shared(devices, device)`: the device has a `composite_device_id` and other
  splits share it (`async_get_devices_for_composite_device_id`; on 2026.11 and
  core dev). Neither the empty-device sweep nor the uuid sweep removes such a
  split.
- The parent scan now covers **every** device in the registry
  (`for other in devices.devices`, the supported iteration; `.values()` is
  deprecated on 2026.11). The empty sweep and the manual path skip a device that
  any device names as its parent. The uuid sweep skips only a parent of
  **another** entry's device: a parent of this entry's own children goes with
  them, as before.
- Leftover child devices (`ChildDeviceEntry`, a separate registry API) are not
  scanned: this integration creates none (owner decision I-D1), as before.

Tests (`tests/dynamic/test_stale.py`):

- `test_the_setup_sweep_keeps_this_entrys_split_of_a_shared_device`: a
  pre-2026.8 device registry document (`load_registries=False` plus
  `hass_storage`, core's own migration splits the device, no API patched) with
  one device of this entry and another. After setup, both splits are still there.
- `test_the_setup_sweep_keeps_an_empty_device_another_entrys_device_names_as_parent`:
  the parent stays, and the other entry's `via_device_id` still points at it.

```
Non-vacuous: tests/dynamic/test_stale.py::test_the_setup_sweep_keeps_this_entrys_split_of_a_shared_device fails with defect_stale.patch applied (1 failed, 5 warnings in 0.48s), passes without it (1 passed, 5 warnings in 0.51s).
Non-vacuous: tests/dynamic/test_stale.py::test_the_setup_sweep_keeps_an_empty_device_another_entrys_device_names_as_parent fails with defect_stale.patch applied (1 failed, 5 warnings in 0.49s), passes without it (1 passed, 5 warnings in 0.41s).
```

### Finding 5 (major): manual removal honours the hold and checks entities first

`async_remove_config_entry_device` now runs its checks in this order:

1. refuse when the entry is not loaded;
2. refuse while the cleanup is held;
3. refuse for the hub, for any device carrying any entity, and for any device
   another device names as its parent;
4. only then the structure: allow when no identifier is in the structure;
5. otherwise allow only when the device is not a shared split.

Behaviour change: a device whose control is gone from the structure but that
still carries an entity is now refused. Until P.25b, deleting it took the
entities along. The stale sweep removes such entities itself unless the
share guard tripped. Then the user deletes the entities first.

Tests:

- `test_the_removal_gate_refuses_while_the_cleanup_is_held`: an empty device of a
  present control and a device of a removed control are both refused under the
  takeover hold.
- `test_the_removal_gate_checks_entities_and_children_before_the_structure`: a
  device of a removed control is refused while it carries another integration's
  entity, refused while another entry's device names it as parent, and allowed
  when bare.

```
Non-vacuous: tests/dynamic/test_stale.py::test_the_removal_gate_refuses_while_the_cleanup_is_held fails with defect_stale.patch applied (1 failed, 5 warnings in 0.52s), passes without it (1 passed, 5 warnings in 0.44s).
Non-vacuous: tests/dynamic/test_stale.py::test_the_removal_gate_checks_entities_and_children_before_the_structure fails with defect_stale.patch applied (1 failed, 5 warnings in 0.60s), passes without it (1 passed, 5 warnings in 0.40s).
```

### Finding 6 (minor): weather record without a weatherServer section

`async_watch_first_table` now checks the serial first, then the section. With no
section it removes this entry's weather record (`_forget_record`, unless held)
and arms no watch.

- `test_a_record_is_removed_when_the_structure_has_no_weather_section` (new).
- `test_a_held_cleanup_keeps_the_earlier_record` now uses a structure without the
  section, the only case where a record can still go. On `66924c5` that case
  never removed anything, so the test passes there. It pins the hold on the new
  removal, and is proven against a patch that drops that hold check
  (`defect_weather_hold.patch`: `if False and extension.current().cleanup_held(...)`):

```
Non-vacuous: tests/platforms/test_weather.py::test_a_record_is_removed_when_the_structure_has_no_weather_section fails with defect_weather.patch applied (1 failed, 5 warnings in 0.76s), passes without it (1 passed, 5 warnings in 0.52s).
VACUOUS: tests/platforms/test_weather.py::test_a_held_cleanup_keeps_the_earlier_record passes with defect_weather.patch applied (1 passed, 5 warnings in 0.45s). The test does not catch the defect.
Non-vacuous: tests/platforms/test_weather.py::test_a_held_cleanup_keeps_the_earlier_record fails with defect_weather_hold.patch applied (1 failed, 5 warnings in 0.48s), passes without it (1 passed, 5 warnings in 0.45s).
```

### Docs

`CHANGELOG.md` `## Unreleased` → Fixed: the ventilation, weather and empty-device
bullets are reworded to match, plus the late-table sentence.
`docs/integration.md`: the sensor row, the weather row (the not-provided
placeholder and deleting it on a Miniserver without weather data), and the
device-cleanup paragraph (shared splits, foreign parents, hold, entities first).
No `strings.json` change, so nothing needs nl/de/cs review.

### Gates

The full suite and coverage ran on `62cb387`. `fb78f5d` adds one test, run on
its own and through the fast hook subset. `0c16b22` changes one docstring and
passed the commit hooks (ruff, mypy, build check, fast pytest). The export test
and `prek --all-files` ran on `fb78f5d`. The static and generation checks ran on
`62cb387` and again on `0c16b22` through the commit hooks.

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2543 passed, 5 skipped, 7 warnings in 690.65s (0:11:30)

$ uv run --frozen python scripts/check_coverage.py
100 % file _core/options_flow.py: enforced
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 71 modules.
#   sensor.py 96.5 %, weather.py 97.7 %, stale.py 97.9 %, entry.py 98.2 %, dynamic.py and runtime.py 100 %

$ uv run --frozen mypy
Success: no issues found in 243 source files
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
313 files already formatted
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current

$ uv run --frozen pytest -q -p no:cacheprovider tests/test_export_core.py
203 passed, 5 warnings in 129.70s (0:02:09)

$ uv run --frozen prek run --all-files
check yaml / check json / check toml / broken symlinks / large files / private key /
end of files / trailing whitespace ... Passed
ruff check Passed
ruff format Passed
Detect hardcoded secrets Passed
mypy --strict Passed
protected files (owner-only list, licence, policy, released CHANGELOG) Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4) Passed
guard parity (scripts/guard/* against PARITY.sha256) Passed
agent files in sync with AGENTS.md Passed
agent files meta test Passed
custom build generated from integration/ + custom/overlay/ Passed
pytest (fast subset, no network) Passed

$ scripts/check-aioloxone-ref.sh
FAIL: aioloxone in use is <worktree>/aioloxone at 4bd565f…, but <home>/github/aioloxone@main is a3346d9….
$ AIOLOXONE_EXPECTED_REF=4bd565f077c7fc48fae9dcc00a1ea4519f6fa5f2 scripts/check-aioloxone-ref.sh
OK: aioloxone resolves to <worktree>/aioloxone at 4bd565f… == <home>/github/aioloxone@4bd565f…
```

The plain run fails against library `main`, as the brief expected. Pinned to the
released ref the sibling sits on, it passes. No new library API is used.

**Export, per row against `798fb78`** (`build_export(row, with_closure=True)`,
component files; the base tree was extracted with `git archive`):

```
row 1: []
row 2: []
row 3: []
row 4: error in ['old', 'new']        # fails on main too (health.py translation keys), unrelated, as in round 1
row 5..17:  ['sensor.py', 'unsupported.py']
row 18..19: ['sensor.py', 'stale.py', 'unsupported.py']
row 20..21: ['platform_setup.py', 'sensor.py', 'stale.py', 'unsupported.py']
row 22..23: ['entry.py', 'platform_setup.py', 'runtime.py', 'sensor.py', 'stale.py', 'unsupported.py', 'weather.py']
row 24..29: ['dynamic.py', 'entry.py', 'platform_setup.py', 'runtime.py', 'sensor.py', 'stale.py', 'unsupported.py', 'weather.py']
```

PR 1 (rows 1–3) is byte-identical. `entry.py` and `runtime.py` change first in
row 22 (the scheduled `weather_table`), `dynamic.py` in row 24. The `sensor.py`
of rows 5–23 carries no plan-changed signal lines.

### Coverage left open in touched code

- `sensor.py`: the entry-state arm of `_platform_live`, the held arm of
  `_forget_record`, the "same state, already subscribed" early return of
  `follow_plan`, and `_offer`'s `None`-value return. The first two are the same
  shape as round 1's uncovered weather arm (an unload releases the
  subscriptions first). The last two are guards that the fake's values do not
  reach.
- `stale.py`: the uuid sweep's skip of a shared split (the shared-split test
  goes through the empty sweep: its control is present).
- `weather.py`: the entry-state arm of `_weather_platform_live` (as in round 1)
  and the `not serial` return (deliberately untested, see the test module).

### Questions, patches, left out

- No protected path touched, no proposed patch, no questions.
- Two guard denials, both respected: a `cp` and a `git apply --check` naming
  scratch paths through shell variables. Backups were not made; the defect
  patches were written with `git diff` to literal scratch paths instead.
- Left out: scanning `ChildDeviceEntry` children (none exist, I-D1).

## Fix round P.25c

Recheck `P.0/reports/P.25-recheck.md` (FIX FIRST), five items, base `46e9c24`.
Where a fix could remove code it did: `_forget_record` in `sensor.py`, the
structure check in manual removal and `_ours_alone` in `stale.py` are gone.

### Commits

```
7e16798 sensor: keep a recorded indoor sensor through -99 readings
d006686 tests: start the reloaded session on -99 in the indoor reload case
fb70554 sensor: end a pending indoor watch's plan listener with its row
c877e1c entry: retain only this connection's tables on the weather streams
f6f0f54 stale: refuse a shared split before any manual approval
6bec2a7 stale: keep a stale device that a child or a kept entry still uses
```

`d006686` belongs to item 1. The first version of the reload test passed on the
old code (the new session's first table carried 21.5 and seeded the sensor
before the -99 arrived). The non-vacuity run caught that, and the test now has
the block report -99 before the reload.

### Item 1 (blocker): a recorded indoor sensor is never released

The brief's rule, applied as written. `_hold_back_indoor` only holds back an
indoor sensor that has **no** registry entry. A recorded one (it has had a real
reading, or an earlier build or the takeover registered it) is added at once
like any other reading, and a `-99` publishes *unknown* through
`_indoor_temperature`. The watch never removes anything, so `_forget_record` and
the `extension` import of `sensor.py` are gone.

Visible change: an indoor record that an earlier build made for a block without
a sensor now stays as an *unknown* card. In P.25b it was removed on the first
`-99`. The user can disable it. The P.25b test that pinned the removal was
rewritten to pin the new rule
(`test_an_indoor_record_of_a_block_without_a_sensor_stays_unknown`). CHANGELOG
and `docs/integration.md` were updated.

Tests (`tests/platforms/test_ventilation_flags.py`):
- `test_a_minus_ninety_nine_after_reload_keeps_the_indoor_entity_id`: a real
  reading, then -99, reload, the new session starts on -99, a rival asks for the
  object id and gets another one, and the next real reading lands on the same
  entity id and registry id.
- `test_an_indoor_record_of_a_block_without_a_sensor_stays_unknown`.

```
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_a_minus_ninety_nine_after_reload_keeps_the_indoor_entity_id fails with item1.patch applied (1 failed, 5 warnings in 0.62s), passes without it (1 passed, 5 warnings in 0.73s).
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_an_indoor_record_of_a_block_without_a_sensor_stays_unknown fails with item1.patch applied (1 failed, 5 warnings in 0.59s), passes without it (1 passed, 5 warnings in 0.52s).
```

### Item 2 (major): a pending watch ends with its plan listener

`_IndoorWatch.stop()` now ends the state subscription **and** the plan-changed
listener. The listener's remover is kept on the watch (`unplan`, set in
`_watch_indoor` on the `# feature: dynamic` line) and is no longer only an
unload callback. `follow_plan` drops just the state subscription when the state
moved (`_drop_state`), and ends the whole watch when the row or its platform is
gone or the entity was added. `stop` stays registered on unload and is
idempotent.

Test: `test_a_pending_indoor_block_removed_and_added_again_is_watched_once`.
The block is removed, then deployed again, while its indoor row is pending.
The first reading adds the sensor once, and no ERROR is logged. On the old code
the failure is the recheck's: "Platform loxone_miniserver does not generate
unique IDs. ID …e202 already exists".

```
Non-vacuous: tests/platforms/test_ventilation_flags.py::test_a_pending_indoor_block_removed_and_added_again_is_watched_once fails with item2.patch applied (1 failed, 5 warnings in 0.52s), passes without it (1 passed, 5 warnings in 0.43s).
```

### Item 3 (major): the retained weather table matches and belongs to the connection

`SessionEvents._retain_weather_table` (`entry.py`, `# feature: weather_table`)
keeps a table only when `WeatherServer.from_info(structure.weather_server)
.stream_of(event.uuid)` names one of the two streams. This is the library's
existing API, so no library change was needed. `_connection_changed` sets
`runtime.weather_table = None` when the connection goes. The `runtime.py`
comment and the `weather.py` docstring now say so.

Tests (`tests/platforms/test_weather.py`), the recheck's two reproductions:
- `test_an_unrelated_table_does_not_replace_the_retained_one`
- `test_a_table_of_a_lost_connection_is_not_retained` (drop TCP, reconnect,
  forward the weather platform: no entity; the next table creates it)

```
Non-vacuous: tests/platforms/test_weather.py::test_an_unrelated_table_does_not_replace_the_retained_one fails with item3.patch applied (1 failed, 5 warnings in 0.66s), passes without it (1 passed, 5 warnings in 0.59s).
Non-vacuous: tests/platforms/test_weather.py::test_a_table_of_a_lost_connection_is_not_retained fails with item3.patch applied (1 failed, 5 warnings in 1.54s), passes without it (1 passed, 5 warnings in 1.51s).
```

### Item 4 (major): manual removal checks `_shared` first

`async_remove_config_entry_device` is now "loaded, not held, `_is_empty`":
not the hub, no entity, no child, not a shared split. Once `_shared` is checked
up front, the structure lookup decides nothing any more (both of its branches
allowed an empty, unshared device), so it is removed.

Test: `test_the_removal_gate_refuses_a_shared_split_of_a_control_gone_from_the_structure`
uses a real registry migration (`_composite_storage`, now with the split's
identifier as a parameter) on a uuid absent from the structure.

```
Non-vacuous: tests/dynamic/test_stale.py::test_the_removal_gate_refuses_a_shared_split_of_a_control_gone_from_the_structure fails with item4.patch applied (1 failed, 5 warnings in 0.55s), passes without it (1 passed, 5 warnings in 0.60s).
```

### Item 5 (major, pre-existing): the uuid sweep removes only bare devices

The stale entities go first. A stale device then goes only once it is `_bare`:
no registry entry of any kind on it, and no device of any entry naming it as
parent. The sweep loops so that a stale child goes before its stale parent.
`_bare` replaces the other-entry half of `_ours_alone`, and `_carries_nothing`
is now "not the hub and bare". The shared-split exclusion stays, and so does
the share guard, which still counts stale candidates. CHANGELOG has one
sentence for this.

Test: `test_the_uuid_sweep_keeps_a_stale_device_that_still_carries_something`.
It sets up a stale parent with a surviving same-entry child (the link is kept),
a stale device carrying a foreign entity (device and entity are kept), and a
bare stale device (removed).

```
Non-vacuous: tests/dynamic/test_stale.py::test_the_uuid_sweep_keeps_a_stale_device_that_still_carries_something fails with item5.patch applied (1 failed, 5 warnings in 0.40s), passes without it (1 passed, 5 warnings in 0.46s).
```

Each defect patch is `git diff <fix> <parent> -- custom_components/`, the
reverse of the fix, applied to the generated tree that the tests import.
Every parent has the same code as `46e9c24` for the module under test.

### Export, per row against `46e9c24`

`build_export(row, with_closure=True)`, component files, base extracted with
`git archive`:

```
row 1..3:   []
row 4:      error ExportError        # fails on the base too, as in rounds 1 and 2
row 5..17:  ['sensor.py']
row 18..21: ['sensor.py', 'stale.py']
row 22..29: ['entry.py', 'runtime.py', 'sensor.py', 'stale.py', 'weather.py']
```

PR 1 (rows 1 to 3) is byte-identical. `entry.py` changes first in row 22, where
`weather_table` is scheduled, as in P.25b.

### Gates (on `6bec2a7`)

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2550 passed, 5 skipped, 7 warnings in 653.09s (0:10:53)
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 71 modules.
$ uv run --frozen mypy
Success: no issues found in 243 source files
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check                                   exit 0
$ uv run --frozen python scripts/build_custom.py --check                exit 0
$ uv run --frozen python scripts/build_strings.py --check --require-complete   exit 0
$ uv run --frozen python scripts/gen_entity_names.py --check            exit 0
$ uv run --frozen python scripts/gen_supported.py --check               exit 0
$ uv run --frozen python scripts/gen_compat.py --check                  exit 0
$ AIOLOXONE_EXPECTED_REF=4bd565f077c7fc48fae9dcc00a1ea4519f6fa5f2 scripts/check-aioloxone-ref.sh   exit 0
$ uv run --frozen pytest -q -p no:cacheprovider tests/test_export_core.py
203 passed, 5 warnings in 131.47s (0:02:11)
$ uv run --frozen prek run --all-files
trim trailing whitespace Passed
ruff check Passed
ruff format Passed
Detect hardcoded secrets Passed
mypy --strict Passed
protected files (owner-only list, licence, policy, released CHANGELOG) Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4) Passed
guard parity (scripts/guard/* against PARITY.sha256) Passed
agent files in sync with AGENTS.md Passed
agent files meta test Passed
custom build generated from integration/ + custom/overlay/ Passed
pytest (fast subset, no network) Passed
$ git -C ../aioloxone rev-parse --short HEAD
4bd565f
```

Every commit ran its hooks. No hook was bypassed, and no protected-edit
override was set. The plain `check-aioloxone-ref.sh` (against library `main`)
was not run again: it fails by design while the sibling sits on `4bd565f`, as
P.25b recorded.

### Strings, patches, questions, left out

- No new English strings, no protected path, no proposed patch, no questions.
- Guard denials, all respected: a shell redirection through a variable (the
  defect patch was then written to a literal scratch path instead), a Write of
  a draft test to the scratchpad (the test went straight into the repository),
  and a first commit of this report whose text quoted the hook-bypass flags by
  name (reworded).
- Left out: no change in the library. A taken-over or earlier-build indoor
  record of a block without a sensor stays an *unknown* card (the cost of
  item 1's rule, see above).

## Fix round P.25d

Brief `P.25d-prompt.md` (opencode folder), recheck `P.25c-recheck.md` (P.0
reports, FIX FIRST). Base `24236a1`; two fix commits added, nothing rewritten.
The library sibling stays at `4bd565f`.

| Commit | Item |
|---|---|
| `d92f881` stale: keep a stale parent of a child device | 1, blocker (pre-existing) |
| `73b9aa3` stale: leave a parent another entry uses out of the share guard | 2, major (regression of `6bec2a7`) |

### Item 1: child devices through `parent_device_id`

Change: `_bare` also asks Home Assistant's own helper
`dr.async_entries_for_parent_device(devices, device_id)` (present in the
installed 2026.11.0 `helpers/device_registry.py`). `async_remove_device`
removes every child device of a parent, and the entity registry then drops
the entries on them. `_bare` is the one check behind the uuid sweep
(`async_remove_stale`), the empty-device sweep and the manual-removal gate, so
none of the three removes a parent with a child device any more. Child devices
are never judged themselves (`dr.async_entries_for_config_entry` lists parents
only), so this adds no new removal. `CHANGELOG.md` (`## Unreleased`, the
device-cleanup bullet) and `docs/integration.md` name the child-device case.

Test `tests/dynamic/test_stale.py::test_neither_path_removes_a_stale_parent_of_a_child_device`,
on real registries: a stale parent (`GONE_A`), a child device made with
`async_get_or_create_child(parent_device_id=parent.id)` and a `template`
entity on the child. After setup the parent, the child (still listed by
`async_entries_for_parent_device`) and the child's entity are kept, and
`async_remove_config_entry_device` refuses the parent.

### Item 2: the share guard counts only removable devices

Change: the stale-device candidates exclude `_pinned` devices again: this
entry's split of a shared device (as before) and a parent of another config
entry's device, the exclusion `46e9c24` had in `_ours_alone`. The sweep never
removes another entry's device, so such a parent can never become bare;
counted, it only pushed unrelated leftovers past the guard. The regression was
never released, so no changelog line.

Test `tests/dynamic/test_stale.py::test_a_stale_parent_another_entry_keeps_does_not_count_toward_the_share_guard`,
the recheck's fixture shape: the 5 baseline judged objects, a stale parent
(`GONE_C`) of an `other_integration` device, two full orphans (`GONE_A`,
`GONE_B`) and a lone stale device (`GONE_D`): 11 judged. Counting the parent
made 6 of 11 (guard trips, nothing goes, one warning); now 5 of 11: no
warning, both orphans and the lone device go, the parent stays.

Not changed (outside the two items): a stale parent of a *child device* still
counts as a guard candidate, though item 1 now keeps it. This integration makes
no child devices today (owner decision I-D1), so it cannot tip the guard on a
real install; adding it to `_pinned` is one clause if wanted.

### Non-vacuity

Against `24236a1` (both `stale.py` files checked out from `24236a1`, tests
from HEAD, then restored):

```
FAILED tests/dynamic/test_stale.py::test_neither_path_removes_a_stale_parent_of_a_child_device
FAILED tests/dynamic/test_stale.py::test_a_stale_parent_another_entry_keeps_does_not_count_toward_the_share_guard
2 failed, 5 warnings in 0.70s
# at HEAD:
2 passed, 5 warnings in 0.86s
```

Per commit, the defect patch is the reverse of that commit's diff on
`integration/loxone_miniserver/stale.py` and `custom_components/loxone_miniserver/stale.py`:

```
Non-vacuous: tests/dynamic/test_stale.py::test_neither_path_removes_a_stale_parent_of_a_child_device fails with defect1.patch applied (1 failed, 5 warnings in 0.45s), passes without it (1 passed, 5 warnings in 0.45s).
Non-vacuous: tests/dynamic/test_stale.py::test_a_stale_parent_another_entry_keeps_does_not_count_toward_the_share_guard fails with defect2.patch applied (1 failed, 5 warnings in 0.47s), passes without it (1 passed, 5 warnings in 0.39s).
```

Before item 1's fix the test failed on the sweep (`the uuid sweep keeps a
parent of a child device`). Before item 2's fix it failed on the warning
`The structure answers no uuid for 6 of 11 registry objects ...`.

### Export, per row against `24236a1`

`build_export(root, row, with_closure=True)`, component and test bytes, base
from `git archive 24236a1`:

```
row 1..3:   [] []
row 4:      ExportError          # fails on the base too, as in earlier rounds
row 5..17:  [] []
row 18..29: ['stale.py'] []
```

PR 1 (rows 1 to 3) is byte-identical.

### Gates (on `73b9aa3`)

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2552 passed, 5 skipped, 7 warnings in 654.55s (0:10:54)
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 71 modules.
$ uv run --frozen mypy
Success: no issues found in 243 source files
$ uv run --frozen ruff check && uv run --frozen ruff format --check
All checks passed!
313 files already formatted
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
$ AIOLOXONE_EXPECTED_REF=4bd565f077c7fc48fae9dcc00a1ea4519f6fa5f2 scripts/check-aioloxone-ref.sh   exit 0
OK: aioloxone resolves to the P.25 sibling at 4bd565f == aioloxone@4bd565f
$ uv run --frozen pytest -q -p no:cacheprovider tests/test_docs.py tests/test_export_core.py
228 passed, 1 skipped, 5 warnings in 153.83s (0:02:33)   # item 1 tree; both also ran in the full suite at HEAD
$ uv run --frozen prek run --all-files    exit 0 (19 hooks passed, none failed)
```

The plain `check-aioloxone-ref.sh` (against library `main`, now `a3346d9`)
fails by design while the sibling sits on `4bd565f`, as P.25b and P.25c
recorded. Both commits ran their hooks; no hook was bypassed and no
protected-edit override was set. The guard refused three shell commands
before they ran: two because a shell-variable path could not be ruled out
from a protected directory (repeated with literal scratchpad paths, which
touch no protected file), one because it could not parse a heredoc (this
section was then written with the editor tool).

### Strings, patches, questions

No new strings, no proposed patches, no questions.

WP P.25 int-builder STATUS: DONE | head 73b9aa3 | report docs/rework/reports/WP-P.25.md | Both P.25c recheck items are fixed with tests that fail on 24236a1, every gate passed, and PR 1 is byte-identical.
