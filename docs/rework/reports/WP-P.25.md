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
