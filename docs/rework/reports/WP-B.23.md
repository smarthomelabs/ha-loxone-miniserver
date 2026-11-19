# WP-B.23 run report — weather: one hub entity from the pushed weather tables

Branch `wp/B.23-weather`, based on `origin/main` at `6f86587` (the camera
merge, which landed as this branch's base mid-work). Three commits carried the
work, a fourth was the first run report, and a further set addresses review
round 1 (see "Review round 2" at the end). Worktrees
`~/github/wt/B.23/ha-loxone-miniserver` and `~/github/wt/B.23/aioloxone`.
Nothing was pushed, merged, tagged or
published; no issue or PR was opened or commented on; the owner's Miniserver
and Home Assistant were never contacted — everything runs against the fake
Miniserver from `aioloxone.testing`. The legacy projects and the library's
`legacy/` directory were never opened; fixture values are synthetic. The one
library change (test-kit `push_weather`, §1) was merged by the coordinator into
library `main` at `b9b5ac2`; the library worktree is detached at that commit.
Home Assistant is the pinned **2026.11.0** (`uv.lock`).

## 1. What changed, and the commits

```
8324304 docs(weather): user row, changelog entry and the LC-B.23-1 live check
364d378 test(weather): pushed tables on the fake, German fixture texts, one hub entity
b3413d4 feat(weather): the Miniserver's weather service as one hub entity
```

| File | What |
|---|---|
| `custom_components/loxone_miniserver/weather.py` | the platform: `LoxoneWeather`, one hub-level entity built in `extra_entities` (the registry plans per control, and the weather service is not a control, so `SCHEMAS = ()`); subscribes to the two stream uuids via `WeatherServer.actual_uuid`/`forecast_uuid`, routes tables by the stream the section's stream map resolves the table's uuid to (`WeatherServer.stream_of`, delivered as `WeatherSnapshot.kind`; `None` for any other uuid); current conditions from the **first** `actual` entry; `CONDITIONS` maps the library's `WeatherCondition` to HA condition words — ids outside the library table publish `None` and keep the raw `weather_type` attribute; hourly forecast only, pushed with `async_update_listeners`; native values with units taken only from the service's `format` strings (hPa through a weather-owned `PRESSURE_UNITS`, because `sensor.md` §1.1 — the table behind `units.UNITS` — has no pressure row; a value with an unmapped unit token is not published at all); precipitation spelled only on forecast entries, mm per entry; attributes `last_update`, `weather_type`, `solar_radiation`; unavailable while the connection is down, values `None` before the first table |
| `tests/platforms/test_weather.py` | 13 tests on real `hass` + the fake, pushing real identifier-7 tables through `FakeMiniserver.push_weather`; forecast reads go through the `weather.get_forecasts` service; a socket-order barrier proves delivery order independence |
| `tests/fixtures/weather/B.23.json` | synthetic `weatherServer` section, German `weatherTypeTexts` (id 2 = "Teilweise bewölkt" vs the id→sunny mapping proves text is never matched) |
| `tests/platforms/snapshots/test_weather.ambr` | snapshot artifact, reviewed: `friendly_name: 'Test Miniserver Weather'`, entity on the hub device, `unique_id: 504F94000001-loxone_weather` |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | `weather.SCHEMAS` added to the schema-sum and blanked in `dummy.install()` — two lines each, following the camera lines |
| `strings/en/weather.json` + regenerated `strings.json`/`translations/en.json` | entity name/translation strings |
| `docs/integration.md` | weather row in the platforms table |
| `CHANGELOG.md` | WP-B.23 entry under Unreleased |
| `LIVE-CHECKS.md` | `LC-B.23-1`, file end |
| `docs/rework/reports/WP-B.23.md` | this report |

Library repository (`~/github/wt/B.23/aioloxone`, branch `test/fake-push-weather`,
**not merged, not pushed**):

```
16e39d4 test(testing): push a weather table from the fake
```

`FakeMiniserver.push_weather` encodes one `WeatherTableEntry` with the kit's
own `encode_weather_table` and broadcasts it beside `push`/`push_text`;
`MiniserverHarness.push_weather` is the passthrough §8.4 names. Initial tables
and `_table()` are untouched — the fake keeps no weather state of its own.
Confined to `src/aioloxone/testing/`, its tests and CHANGELOG. Proved
non-vacuous inside its own commit message (the harness test times out when
`push_weather` broadcasts an empty table). Re-verified on the final tree:
`uv run --frozen pytest -q tests/testing/test_kit_scenarios.py::test_harness_push_weather_arrives_as_a_weather_event`
→ `1 passed in 2.10s`; tree clean.

## 2. Verification (final tree, commands and last lines as run)

All against HA 2026.11.0 from `uv.lock`. The venv imports `aioloxone` editable
from `~/github/wt/B.23/aioloxone/src`, i.e. from the library branch — the
integration tests need `push_weather`, so the branch stays checked out for the
reviewer.

| Command | Result |
|---|---|
| `uv sync --frozen` | `Checked 135 packages in 16ms` |
| `uv run --frozen pytest -q` | **1182 passed, 11 skipped, 7 warnings in 185.30s**; `452 snapshots passed` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `115 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 116 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 46 modules.` `weather.py` at **94.81 % (125/128)** — the per-module gate is `gated off` repo-wide until WP-B.30 flips it (quality_scale `test-coverage`) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen prek run --all-files` | every hook Passed (yaml/json/toml, ruff check+format, mypy --strict, gitleaks, protected files, guard parity, agent files, fast pytest subset) |
| `scripts/check-aioloxone-ref.sh` | **FAIL — by design**, see below |

The ref gate fails because the library worktree has the unmerged
`test/fake-push-weather` branch checked out, which is what the tests import:

```
FAIL: aioloxone in use is /Users/alexandergeeraerts/github/wt/B.23/aioloxone at 16e39d4a35905a70dae9722859be31f2b6d757de, but /Users/alexandergeeraerts/github/aioloxone@main is b7215eb26b13ee6566b1c65de639295e13c607db.
```

The prompt forbids overriding it with `AIOLOXONE_EXPECTED_REF`; once the
coordinator merges `16e39d4` and the worktree is re-detached at `main`, the
gate passes unchanged. Every other check above was run with the same tree.

Weather-only runs on the final tree: `tests/platforms/test_weather.py` → 13
passed; `tests/platforms/test_weather.py tests/registry` → 119 passed.

## 3. Non-vacuity evidence (re-run fresh on the final tree, 12 defect patches)

Each line: the defect reintroduced into `weather.py` → the named test fails;
reverted → it passes. Verbatim last lines:

- Non-vacuous: `test_first_actual_table_fills_current_conditions` fails with d1-text-mapping applied (1 failed, 5 warnings in 6.07s), passes without it (1 passed, 5 warnings in 1.03s)
- Non-vacuous: `test_condition_ids_map_through_the_library_table` fails with d1-text-mapping applied (1 failed, 5 warnings in 6.03s), passes without it (1 passed, 5 warnings in 1.12s)
- Non-vacuous: `test_forecast_delivery_does_not_overwrite_the_current_reading` fails with d2-last-table-wins applied (1 failed, 5 warnings in 1.07s), passes without it (1 passed, 5 warnings in 1.01s)
- Non-vacuous: `test_forecast_is_the_whole_table_with_one_conversion` fails with d3-double-conversion applied (1 failed, 5 warnings in 1.01s), passes without it (1 passed, 5 warnings in 0.98s)
- Non-vacuous: `test_first_actual_table_fills_current_conditions` fails with d4-current-precip applied (1 failed, 5 warnings in 1.07s), passes without it (1 passed, 5 warnings in 1.15s)
- Non-vacuous: `test_snapshot` fails with d4-current-precip applied (1 failed, 5 warnings in 1.01s), passes without it (1 passed, 5 warnings in 1.03s)
- Non-vacuous: `test_unknown_weather_type_publishes_no_condition_and_keeps_the_id` fails with d5-invent-unknown applied (1 failed, 5 warnings in 1.07s), passes without it (1 passed, 5 warnings in 1.06s)
- Non-vacuous: `test_table_on_an_unrelated_uuid_changes_nothing` fails with d6-any-uuid applied (1 failed, 5 warnings in 1.18s), passes without it (1 passed, 5 warnings in 1.01s)
- Non-vacuous: `test_unmapped_units_publish_no_value` fails with d7-guess-units applied (1 failed, 5 warnings in 1.05s), passes without it (1 passed, 5 warnings in 0.97s)
- Non-vacuous: `test_new_forecast_replaces_the_old_one_and_pushes_listeners` fails with d8-no-listener-push applied (1 failed, 5 warnings in 6.15s), passes without it (1 passed, 5 warnings in 1.04s)
- Non-vacuous: `test_unavailable_while_down_and_reading_again_after_the_reconnect` fails with d9-blind-available applied (1 failed, 5 warnings in 6.07s), passes without it (1 passed, 5 warnings in 2.05s)
- Non-vacuous: `test_no_weather_section_means_no_entity` fails with d10-no-section-entity applied (1 failed, 5 warnings in 0.98s), passes without it (1 passed, 5 warnings in 0.96s)
- Non-vacuous: `test_entity_appears_from_the_section_on_the_hub` fails with d11-wrong-unique-id applied (1 failed, 5 warnings in 1.05s), passes without it (1 passed, 5 warnings in 0.92s)
- Non-vacuous: `test_snapshot` fails with d11-wrong-unique-id applied (1 failed, 5 warnings in 1.01s), passes without it (1 passed, 5 warnings in 0.97s)
- Non-vacuous: `test_forecast_may_arrive_before_the_actual_table` fails with d12-order-dependence applied (1 failed, 5 warnings in 6.11s), passes without it (1 passed, 5 warnings in 1.00s)

Defects: d1 condition mapped from the localised text; d2 current conditions
taken from whichever table arrived last; d3 the forecast entry `datetime`
re-converted on top of the library's conversion (re-converting
`last_update` instead fails `test_first_actual_table_fills_current_conditions`
and `test_snapshot`, not the forecast test);
d4 current intensity published by relabelling it into
`extra_state_attributes`; d5 an unknown id invents a condition; d6 any uuid's
table accepted; d7 unmapped units guessed metric; d8 new forecast not pushed
to listeners; d9 availability blind to the connection; d10 entity built even
without the section; d11 wrong unique id; d12 the code requires the `actual`
table before the forecast. Two proofs were initially vacuous and were fixed,
not waved through: d4 first relabelled a value HA does not read (Home
Assistant's `WeatherEntity` has no current-conditions precipitation field at
all — in the pinned 2026.11.0 precipitation is spelled only on the forecast
entries, `homeassistant/components/weather/entity.py`; nothing was "removed in
2026.11"), and d6 first
used `async_block_till_done` where delivery order is not controllable — it was
rewritten onto an ordered-socket barrier. `test_snapshot` is proven through
d4/d11, which change what it renders.

## 4. Evidence

Confirmed from documents ([D] in `docs/spec/entities/weather.md`): the
`weatherServer` section exists only when a cloud weather is configured
(Structure File v17 p. 12); the two stream markers `actual`/`forecast`
(p. 13); the 96 h horizon (p. 13); condition from the numeric id, texts are
project-language (p. 13); the identifier-7 table layout and the entry field
list with integer/float types (Communicating with the Miniserver v16
p. 22–23); precipitation is an intensity in l/m²·h (CW16 p. 23) over hourly
entries [D + confirm]. Library contract facts ([contract], read at library
`main`): `WeatherEvent(uuid, last_update, entries)`, `decode_weather_table`,
`WeatherServer.state_name(uuid)`/`actual_uuid`/`forecast_uuid`, and the
`WeatherCondition` id table (ids 0–7 and 10–29 named, 8–9 documented as not in
use, everything else unknown). Platform-contract facts: hourly-only forecast
plus `async_update_listeners`; precipitation on forecast entries is a depth in
mm; **HA 2026.11 has no current-conditions precipitation attribute at all**.
The owner's 2026-10-18 capture [O] shows a `weatherServer` section with 22
typed fields (recorded in library `SR-3.6`).

Still inferred, each behind a named live check — `LC-B.23-1` (integration
side) with `LC-R.5a-14`, library `LC-A.12-8` (wording of ids 4–7) and library
`LC-A.12-5` (with `LC-A.3-3`):

| Question | Tag | Where it lands |
|---|---|---|
| id → HA condition words (`CONDITIONS` in `weather.py`, built on the library enum) | [I] | one table entry to correct per wrong id |
| per-entry epoch (Unix vs Loxone-2009) | [I] | library `weather_entry_time` only — this platform never converts a timestamp, and `last_update` is published exactly as the library delivered it |
| hourly cadence, no gaps (backs the mm-per-entry reading) | [D]+confirm | the multiplier sentence in the docstring |
| `windDirection` degrees vs a sector index (the binary table types it int32 [D CW16 p. 23], so a cardinal string cannot arrive) | [I] | the one mapping helper |
| units actually delivered on the owner's subscription | [O] capture | unmapped tokens publish no value, so a surprise is a gap, not a wrong number |

**Added live check:** `LC-B.23-1` — owner, read-only, after merge. Observe:
nothing to start, the entity appears and updates by itself (no weather
command, no polling). Test through Developer Tools → States (condition vs the
sky and the Loxone app, `weather_type` beside it, `wind_bearing`, temperature/
wind/pressure numbers) and Actions → `weather.get_forecasts` with `type:
hourly` (rows hourly, ~96, first row near *now* — wrong is about 39 years off
either way: Unix seconds read on the library's 2009 base land the rows near
2065, 2009-based seconds read as Unix near 1987; never 2009 or 1970). Optional
`aioloxone` debug logging shows only outgoing
`sent …` commands, proving nothing polls. Fail paths name the one place each
answer would change. Step 4 records, read-only from the Loxone project, which
`weatherFieldTypes` entries carry a `unit` and what it says (§5 deviation 5's
owner question, solar radiation included). No diagnostics involvement, per the
card.

## 5. Deviations and owner items

1. **`LoxoneWeather` subclasses `WeatherEntity` directly, not `LoxoneEntity`.**
   `LoxoneEntity` is built around a Control (it takes and stores one); the
   weather service has no control, no `uuidAction` and no registry row, so
   there was nothing to hand it. The entity still follows the shared rules by
   construction: hub device, `translation_key`, availability from the one
   connection signal, symmetric subscriptions via `async_on_remove`.
2. **Entity built via `extra_entities()`, `SCHEMAS = ()`.** The registry plans
   per control; a hub-level entity has no row. This follows the delivered
   notifications sensor and event (WP-B.16), the integration's existing
   hub-level `extra_entities` entities; only the `dummy.install()` blanking and
   the `test_registry.py` schema-sum lines follow the camera lines, as the card
   directs.
3. **No current-conditions precipitation anywhere.** The spec rule "leave the
   current value unset" is enforced by the platform and pinned by an assertion
   that the attribute is absent from the state. It is also *unavoidable*: Home
   Assistant's `WeatherEntity` has no current-conditions precipitation field at
   all — in the pinned 2026.11.0 precipitation appears only as `Forecast` keys
   and `precipitation_unit` (`homeassistant/components/weather/entity.py`), in
   every version present locally. Nothing was "removed in 2026.11"; the entity
   publishes none because the field does not exist. The docstring and
   CHANGELOG say precipitation is spelled only on the forecast entries;
   `docs/integration.md` says the current conditions carry no precipitation
   because the entry value is a rate and precipitation on a weather entity is
   an amount.
4. **`PRESSURE_UNITS` lives in `weather.py`.** `units.UNITS` is the
   `sensor.md` §1.1 table, and §1.1 has no pressure row — adding an `hPa` row
   there would hand every hPa *sensor* a unit and class the sensor spec does
   not list (and the library keeps no unit-category table either:
   `structure.md` §5, "There is **no unit enum**"). So the weather platform
   owns its one-unit pressure map. `units.py` itself is *not* protected for
   this package — only `unique_ids.py` and `sensor.py` are — the row is out
   because of the sensor spec, not the file list. If a later package needs
   weather-side pressure too, a `units.pressure_unit()` helper (the
   `foundation.md` §10 "one unit parser" line) is the place.
5. **`weatherFieldTypes` field ids are never read — an owner question, not a silent
   choice.** `weather.md` §3's unit table says the source is "the service's `format`
   list and `weatherFieldTypes`, where an explicit field `unit` outranks its format
   string [D] p. 13 (`LIB structure` SR-3.6)". **That rule cannot be implemented
   as written**: no document maps a `weatherFieldTypes` field id to a table column
   (the section lists 22 typed fields without binding ids to quantities; the
   library itself calls the field types "labelling material, never a decoding
   input"), so the code maps *unit tokens from the five documented format keys*
   and never guesses a quantity from an id. The same missing map is why
   `solar_radiation` is published as a bare number: `weather.md` §4 wants "the
   unit its field carries, W/m² when the field says so", but which field that is
   cannot be bound to the table's value. **Owner question (needs an answer, spec
   owner):** should `weather.md` drop the field-unit precedence rule and the
   field-carried-unit claim, or name the id→column table? `LC-B.23-1` step 4 asks
   the owner to record, read-only, which `weatherFieldTypes` entries carry a
   `unit` and what the text says (including the solar-radiation field), so the
   decision can be taken from the real project.
6. **The library commit subject was rewrapped** (`testing:` → `test(testing):`)
   to keep the `type(scope):` rule; the amend changed only the subject.
7. **The `foundation.md` §8 shared attributes are not on the weather entity — spec
   conflict, spec-owner question, no code change.** `weather.md` §4: *"The eight
   shared attributes of `foundation.md` §8 apply as everywhere, and the legacy
   `platform`/`state_uuid` pair is not reproduced beyond that set."*
   `foundation.md` §8's citable sentence: *"every entity carries `uuid`,
   `device_type`, `state_uuid`, `room`, `category` (above) plus `locked`,
   `locked_by`, `lock_reason` (§5 — every entity subscribes to `jLocked`, so
   every entity carries them): those eight, no less."* The entity emits none of
   them — and cannot honestly emit most: the weather service is no control, so
   there is no action uuid, no control type, no room, no category and no
   `jLocked` (§1); `state_uuid` alone could carry the `actual` stream. It
   matches every other hub-level entity of this integration (`LoxoneHubSensor`,
   `LoxoneNotificationEvent` carry none either), so this is a spec conflict
   rather than a coding slip. **Spec-owner question:** should §8/§4 exempt
   hub-level entities, or name the values each of the eight takes for one (e.g.
   `state_uuid` = the `actual` stream, the rest empty)? Until answered the code
   stays as delivered, and the docstring's attribute note says what is emitted.

**Two items need an owner or spec-owner decision** (deviation 5's field-unit
precedence question above, and the hub-entity shared-attribute conflict,
deviation 7): neither blocks merge — the code does the only implementable thing
and records the question — but both need an answer before `weather.md` can be
called settled. After merge the owner runs `LC-B.23-1` (§4), whose step 4 now
collects the field-unit list deviation 5 needs. The coordinator's part is done:
`test/fake-push-weather` (`16e39d4`) is merged on library `main` (`b9b5ac2`) and
the ref gate passes on the re-detached worktree.

## 6. Notes for dependents

- `weather.py` coverage is 94.81 % (125/128); the repo-wide per-module gate is
  gated off until WP-B.30 flips it. If B.30 enforces 95 %, the three uncovered
  defensive lines are the target.
- WP-B.30/gate work: the check-aioloxone-ref gate in CI must run against
  library `main`, so it only goes green after `16e39d4` merges.
- `entity_names.json` is unchanged (the entity is not in the takeover oracle's
  scope: no legacy weather entity exists).
- If a capture later shows the epoch is Unix, the flip is the library's
  `weather_entry_time` base and nothing in this platform.
- If a firmware adds weather-type ids, extending the library enum plus one
  `CONDITIONS` line is the whole change; until then those ids publish `None`
  with the raw id in `weather_type`.
