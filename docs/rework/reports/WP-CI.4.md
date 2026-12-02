# WP-CI.4 — beta-row snapshot failures on HA 2026.12.0b3 (report)

Date 2026-12-01, branch `wp/CI.4-beta-snapshots` (from `2bfa0e0`). Task: the CI
`beta` row of run 46692982163 failed `test_climate.py::test_every_climate_entity`,
`test_cover.py::test_every_cover_entity` and `test_weather.py::test_snapshot`
and reported 42 unused snapshots. Reproduce, classify every differing
attribute, fix without weakening the min/latest snapshots, document, verify all
rows. No product code changed, so no CHANGELOG entry; no `.ambr` file was
touched or re-recorded.

## Pinned pair and local reproduction

`uv run --frozen python scripts/beta_pair.py --locked 2026.11.0 --floor 2026.11.0`
resolved to **`2026.12.0b3`** for both `homeassistant` and
`pytest-homeassistant` — identical to the CI beta row ("beta row runs: pair
homeassistant==2026.12.0b3 pytest-homeassistant==2026.12.0b3"). Local replica
(recipe now in `docs/development.md`): throwaway venv
`~/Library/Caches/pyloxone/venv-ha202612b3` (Python 3.14,
`homeassistant==2026.12.0b3 pytest-homeassistant==2026.12.0b3 pytest-cov
numpy==2.3.2 PyTurboJPEG==1.8.3`) plus runner
`~/Library/Caches/pyloxone/pytest-ha202612b3` (same import-`homeassistant`-first
workaround as `pytest-ha202611`). The beta venv carries syrupy **7.0.2**; the
repo venv (min/latest) carries syrupy 6.1.1. The plugin's own `syrupy.py`
(snapshot serializer) is byte-identical between 2026.11.0 and 2026.12.0b3
(`diff` clean) — every snapshot delta comes from HA **core**, not from the
plugin.

All three tests failed locally with the exact CI signature (CI job
142805172773, identical blocks pasted):

```
FAILED tests/platforms/test_climate.py::test_every_climate_entity
    EntityRegistryEntrySnapshot({
      ...
        <ClimateEntityCapabilityAttribute.TARGET_TEMP_STEP: 'target_temp_step'>: 0.5,
  +     <ClimateEntityCapabilityAttribute.TEMPERATURE_UNIT: 'temperature_unit'>: <UnitOfTemperature.CELSIUS: '°C'>,
      }),
FAILED tests/platforms/test_cover.py::test_every_cover_entity
    EntityRegistryEntrySnapshot({
      'area_id': None,
  -   'capabilities': None,
  +   'capabilities': dict({
  +     <CoverEntityCapabilityAttribute.CLOSED_TILT_POSITIONS: 'closed_tilt_positions'>: list([ 0 ]),
  +     <CoverEntityCapabilityAttribute.OPEN_TILT_POSITION: 'open_tilt_position'>: 100,
  +   }),
FAILED tests/platforms/test_weather.py::test_snapshot
    EntityRegistryEntrySnapshot({
      'area_id': None,
  -   'capabilities': None,
  +   'capabilities': dict({
  +     <WeatherEntityCapabilityAttribute.PRECIPITATION_UNIT: 'precipitation_unit'>: <UnitOfPrecipitationDepth.MILLIMETERS: 'mm'>,
  +     <WeatherEntityCapabilityAttribute.PRESSURE_UNIT: 'pressure_unit'>: <UnitOfPressure.HPA: 'hPa'>,
  +     <WeatherEntityCapabilityAttribute.TEMPERATURE_UNIT: 'temperature_unit'>: <UnitOfTemperature.CELSIUS: '°C'>,
  +     <WeatherEntityCapabilityAttribute.VISIBILITY_UNIT: 'visibility_unit'>: <UnitOfLength.KILOMETERS: 'km'>,
  +     <WeatherEntityCapabilityAttribute.WIND_SPEED_UNIT: 'wind_speed_unit'>: <UnitOfSpeed.KILOMETERS_PER_HOUR: 'km/h'>,
  +   }),
```

## Classification — every differing attribute is (a): core changed what it reports

None of these values comes from our entities or from the Miniserver; each is
an instance-level core value (unit system / cover tilt constants) that core
moved into the entity registry's *capability attributes* in 2026.12. Evidence
[D] = installed source read directly in both venvs.

| attribute (registry capabilities) | core change | 2026.11.0 | 2026.12.0b3 [D] | class |
|---|---|---|---|---|
| climate `temperature_unit` = `°C` | core#191531 "Move the climate temperature unit to capability attributes" | no `TEMPERATURE_UNIT` member in `ClimateEntityCapabilityAttribute`; `capability_attributes` omits it | `components/climate/entity.py` `capability_attributes` sets it from `hass.config.units.temperature_unit` | (a) |
| cover `open_tilt_position` = 100, `closed_tilt_positions` = `[0]` (every `SET_TILT_POSITION` cover) | core#193982 | `CoverEntityCapabilityAttribute` has only `SUPPORTED_SPEEDS` | `components/cover/entity.py` `capability_attributes` emits both from the `OPEN_TILT_POSITION`/`CLOSED_TILT_POSITIONS` constants | (a) |
| weather `temperature_unit`, `pressure_unit`, `wind_speed_unit`, `visibility_unit`, `precipitation_unit` | core#191533 | weather `entity.py` has **no** `capability_attributes` and no capability enum at all | all five set from the instance unit system | (a) |

The three PRs are merged Nov 2026 → land in 2026.12 (`gh api search/issues`,
home-assistant/core). Behind the first failing assert (pytest short-circuits)
sat the **state-attribute** fallout, verified locally: core's
`helpers/entity.py` `_async_compute_state_data` merges capabilities first and
state attributes over them, and the moved keys are `StrEnum`s whose values
equal the deprecated `*StateAttribute` names — so on beta the climate/weather
unit lines in the state are re-keyed from the state-enum member to the
capability-enum member in the snapshot, and the two cover tilt lines newly
appear in states. Same classification (a); the values never change.

No (b) finding: no failing behaviour of our code on beta was found.

## The 42 unused snapshots

min and latest report **0 unused** ("472 snapshots passed."). The beta 42
decompose exactly:

- **41** snapshot slots of the three failing tests. Each test asserts one
  snapshot per entity in sequence (`snapshot_platform` / explicit loop); the
  first failed assert aborts the test, so every later slot of that test is
  never asserted: climate 21 + cover 19 + weather 1 = 41. Proof: after the fix
  the same beta run reports 472 passed and these 41 gone.
- **1** phantom: beta's syrupy 7.0.2 counts the takeover oracle
  `tests/snapshots/entity_names.json` (not a syrupy file; `gen_entity_names.py`
  writes it, `tests/takeover/` compares it directly) as an
  `Unused unknown snapshot collection`. syrupy 6.1.1 (min/latest) does not
  report it. It does not fail the session ("2098 passed … 1 snapshot unused",
  exit 0). Out of our control; belongs to syrupy/plugin if anything.

## The fourth beta failure is not ours

CI also failed `tests/takeover/test_dry_run.py::test_loopback_guard_refuses_everything_off_loopback`
with `refused: [Errno 22] Invalid argument` on all three rows. That is not a runner issue:
the probe sent a 1-byte IP_TTL cmsg that Linux rejects. WP-CI.2 fixed it on main (`0eb15f9`);
this branch's base (`2bfa0e0`) predates that fix, and this package does not touch `tests/takeover/`.
(Corrected by the integrator after the Opus review.)

CI's beta row on main `0eb15f9` also failed `tests/registry/test_commands.py::test_an_unconfirmed_write_is_reported_not_raised`
(`assert 0 == 1`). Not a 2026.12 change: the dispatcher target was a plain lambda, which HA runs in an
executor thread, so the assert raced it. Fixed here by marking it `@callback`.

## Mechanism (tests only)

One `.ambr` set must serve min (2026.11.0), latest (uv.lock: 2026.11.0 /
plugin 2026.11.0) and beta (2026.12.0b3). Version-suffixed snapshot files were
rejected: every row would report the other rows' entries unused. Instead the
suite normalizes *exactly* the moved keys:

- `tests/snapshot_compat.py` (new): `HA_STORES_2026_12_CAPABILITIES`
  (`(MAJOR_VERSION, MINOR_VERSION) >= (2026, 12)`); the ten moved capability
  keys as `(enum class name, attribute name)` pairs (matched by name — the
  members do not exist on the floor; `StrEnum` makes `str(key)` the wire name;
  the class name keeps same-named keys of other domains out of reach);
  `CapabilityNeutralSerializer(HomeAssistantSnapshotSerializer)` drops those
  keys from registry capabilities (a dict emptied to nothing becomes `None`
  again — weather stored `None` on 2026.11; an entity that legitimately stores
  `{}` on every version, media_player, keeps it), and neutralizes state
  attributes (climate/weather unit lines re-keyed onto the deprecated state
  enum members, which exist in **both** versions with the same values; cover
  tilt lines dropped — they never existed in a 2026.11 state);
  `CapabilityNeutralSnapshotExtension` swaps in the serializer and keeps the
  plugin's `VERSION` and `dirname`, so every `.ambr` stays where it is.
- `tests/conftest.py`: `snapshot` fixture override
  (`snapshot.use_extension(CapabilityNeutralSnapshotExtension)`), same pattern
  as the plugin's own fixture override.
- Pinning tests, so the normalization list cannot rot:
  `test_climate.py:1122/:1146`, `test_cover.py:586/:609`,
  `test_weather.py:1088/:1119` — one `skipif`-guarded test per version
  asserting what core *actually* stores (2026.12: the exact capability dict;
  floor: `capabilities is None` / unit absent). On every row exactly one of
  each pair runs. Nothing else is normalized: any other new difference still
  fails the snapshot tests, loudly.

Near-miss worth recording: the first serializer version emptied an *already
empty* capabilities dict to `None` and broke `test_media_player.py` on
min/latest (media_player stores `{}` on every version). Caught by running the
full latest suite; the `and capabilities` guard above is the fix. This is why
the battery below includes full runs on all three rows, not just the three
failing files.

## Non-vacuity proof (rule 5)

Both new-logic probes were run on the beta venv by reintroducing the defect,
watching failure, and reverting (tree clean afterwards):

1. `CLIMATE_TEMPERATURE_UNIT` in `tests/snapshot_compat.py` →
   `"temperature_unit_WRONG"`: `KeyError: 'temperature_unit_WRONG'` at
   `tests/platforms/test_climate.py:1138` (pin fails → the test really reads
   the registry), and the snapshot tests fail (→ the serializer really keys on
   that constant).
2. cover 2026.12 pin `COVER_OPEN_TILT_POSITION: 100` → `99`:
   `AssertionError: assert {<CoverEntityCapabilityAttribute...: [0]} ==
   {'open_tilt_position': 100, ...}` — the pin compares real values, not a
   skip-on-both-versions no-op. Conversely the pairs are non-skipping by
   construction: each row ran its own pin (2098 passed = 2094 + 6 pins − 3
   skipped; verified identically on all three rows).

## Decisions

- `docs/compatibility.md` / `docs/compat.yaml` **not** changed: the matrix
  cells are evidence-backed (Miniserver, HA-version) install pairs and the
  generator pins the first column to the hacs floor; a beta core-behaviour
  note has no place there. Documented in `docs/development.md` instead
  (beta row locally + version-dependent snapshot expectations).
- CHANGELOG untouched: no file under `custom_components/` changed.
- Not fixed here (report-only finding): beta logs carry
  `The deprecated alias UNDEFINED was used from loxone_miniserver … removed in
  HA Core 2027.12` (latest: zero). Sites:
  `takeover/adopt.py:86` (uses at `:448`, `:464`) and `takeover/rollback.py:103`
  (use at `:286`) import `homeassistant.helpers.typing.UNDEFINED`. It is a
  warning, not a failure, and 2026.11 has **no** `Undefined` symbol (only
  `UndefinedType`/`UNDEFINED`), so the swap needs a version-guarded shared
  import — belongs to a takeover/ deprecation WP with a calendar entry, not to
  this snapshot fix. (`config_flow.py`'s `probatio.UNDEFINED` is a different
  library — not affected.)

## Verification (final tree, last line of each)

| check | result |
|---|---|
| `uv run --frozen pytest -q -p no:cacheprovider` (latest) | `472 snapshots passed.` / `2098 passed, 7 skipped, 7 warnings in 385.67s (0:6:25)` |
| beta venv full run (`PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202612b3 -q -p no:cacheprovider --no-cov`) | `2098 passed, 7 skipped, 364 warnings in 385.61s (0:6:25)` (472 snapshots passed + the 1 syrupy-7 phantom, exit 0) |
| floor row (`scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q --no-cov`) | ref `e4ecd1f0…` OK; `472 snapshots passed.` / `2098 passed, 7 skipped, 8 warnings in 376.21s (0:6:16)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `192 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 193 source files` |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `uv run --frozen prek run --all-files` | every hook `Passed` (incl. gitleaks, mypy --strict, protected files, fast pytest) |

Every `.ambr` file is byte-identical to `2bfa0e0` (`git status` shows no
snapshot changes); `strings/`, `translations/`, `pyproject.toml`, `uv.lock`
and all protected paths untouched.
