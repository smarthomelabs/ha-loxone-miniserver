# WP-LF.2 — ventilation capability gate and the weather entity's first table

Branch `wp/LF.2-ventilation-flags` (integration) off `main` `714f9a7`, library
worktree detached at `a6c021f2a6afff9303f864f77782b7f6ca0bf959` (library
`main`); `scripts/check-aioloxone-ref.sh --path ../aioloxone` passed before the
first edit and again after the last one (below). Home Assistant **`2026.11.0`**
(from `uv.lock`, and `hacs.json`'s floor), `aioloxone 0.0.1` (editable
`../aioloxone`).

No library file was edited; the library worktree was read-only throughout and is
still clean. Nothing here contacted a Miniserver or a Home Assistant instance:
every observation below comes from the live checks recorded on 2026-11-20
(`LIVE-CHECKS.md`) or from the fake Miniserver. No parity record was added, so
no parity record needed a spec row; `tests/snapshots/entity_names.json` is
untouched (last commit touching it: `a03afa7`).

## Commits

Round 1, on the pre-rebase base `714f9a7`; the hashes are the post-rebase ones
(review round 3 rebased the branch onto `main` `4072d32`, so every hash here
moved — the pre-rebase hashes `f847757`, `30cbaac`, `3e3b434`, `ffe7d96`,
`fef52c4` no longer exist on this branch). The round 1 sections below still
cite the pre-rebase hashes in their headings and proof commands, as executed
at the time; the round 2 table's commit column was updated to the post-rebase
hashes. The mapping is `f847757`→`181d3e6`, `30cbaac`→`7290d25`,
`3e3b434`→`064c4f4`, `ffe7d96`→`cdcbebc`, `fef52c4`→`dc18402`, and for round 2
`2249292`→`b947244`, `ef789af`→`d8f457a`, `0c0da9d`→`f5fca0b`,
`fef3e00`→`9f48b39`, `c9c04dd`→`2ddc63b`, `5be8f3f`→`c8c81bf`,
`e74bd92`→`dd96e04`, `966ce62`→`acdad04`:

| Commit | Subject |
|---|---|
| `181d3e6` | `fix(ventilation): build optional entities only for advertised features` |
| `7290d25` | `fix(weather): create the entity when the first weather table arrives` |
| `064c4f4` | `docs(ventilation): the capability gate cites the live check, not a ruling` |
| `cdcbebc` | `docs(live-checks): close the weather half of LC-B.23-1 and ship the gate` |
| `dc18402` | `docs(rework): report the WP-LF.2 capability gate and weather first table` |

Round 2 adds seven commits and round 3 the rebase plus four more; their tables
are in their own sections below.

## 1. Ventilation: optional entities only for advertised features (commit `f847757`, cited `3e3b434`)

The owner's Gen-2 block reports its features as absent and still got a card for
each one, and the card read as a reading rather than as absence: the presence
input always off, indoor humidity 0 %, the presence/absence limits 0 %
(`LC-I.F9-5`, [O] 2026-11-20). The gate now comes from the block's own capability
details, read through the library — no mapping was invented:

`aioloxone/docs/spec/controls/ventilation.md` §States, "Details" paragraph
(lines 35-40): *"`hasPresence`, `hasAbsenceMin/Max`, `hasPresenceMin/Max`,
`hasHumidityMax`, `hasIndorHumidity` — accept the documented misspelling **and**
a corrected spelling if one appears"*. `VentilationDetails`
(`aioloxone/src/aioloxone/controls/climate.py` 1517-1527) answers exactly those
as `has_presence`, `has_absence_min`, `has_absence_max`, `has_presence_min`,
`has_presence_max`, `has_humidity_max`, `has_indoor_humidity`, each
`bool = False` — so a block whose `details` names no flag does not advertise it
(`_details_flag`, same file 1538-1540, reads a name only `if name in details`).
The accessor is `Ventilation.typed_details`, not `.details` (a `mappingproxy`).

| Row | File, line | Gate (detail line) |
|---|---|---|
| `VENTILATION_PRESENCE` (binary sensor) | `binary_sensor.py` 612, predicate `_reports_presence` 349, used at 688 | `states["presence"]` **and** `has_presence` |
| `humidity` (`humidityIndoor`) | `sensor.py` 811-818 | `has_indoor_humidity` (817) |
| `humidity_limit` (`humidityMax`) | `sensor.py` 819-828 | `has_humidity_max` (827) |
| `presence_minimum` (`presenceMin`) | `sensor.py` 841-849 | `has_presence_min` (848) |
| `presence_maximum` (`presenceMax`) | `sensor.py` 850-858 | `has_presence_max` (857) |
| `absence_minimum` (`absenceMin`) | `sensor.py` 859-867 | `has_absence_min` (866) |
| `absence_maximum` (`absenceMax`) | `sensor.py` 868-876 | `has_absence_max` (875) |

Both gates need the state as well as the detail: `_reading` takes an optional
`capability` (639-673) and builds its predicate from `_has(state)` **and**
`_advertises(capability)` (655-658), so a row without a capability behaves exactly
as before. `_reports_presence` likewise checks the state first. A detail naming a
feature whose state the block does not carry still builds nothing — "no state, no
entity" (`sensor.md` §2.8) is unchanged and is what
`test_a_detail_without_its_state_builds_nothing` pins.

**Left as it was, deliberately:** `air_quality` (`airQualityIndoor`,
`sensor.py` 829-831) and `air_quality_limit` (`airQualityMax`, 832-840) keep the
state-only rule, because neither the spec's Details line nor `VentilationDetails`
names a flag for them — see *Prerequisite gap* below. `temperatureIndoor` still
publishes `-99` where a block streams it (see *Owner questions*).

### Tests

`tests/platforms/test_ventilation_flags.py` (new, 11 tests) on the new
`tests/fixtures/controls/LF.2.json` — three synthetic `Ventilation` blocks with
the same reading states and different details, uuids `…e201` / `…e211` / `…e221`:

* *Quiet Handler* (`…e201`): every documented `has*` present and `false`, plus
  `hasAirQuality: false` and `hasHeatExchanger: false` — the block `LC-I.F9-5`
  recorded. `test_a_block_that_advertises_no_feature_builds_none_of_them` (178):
  none of humidity, humidity limit, the four limits or the presence sensor is
  registered, while the two air-quality sensors and the indoor temperature are.
* *Full Handler* (`…e211`): each documented detail `true`.
  `test_one_detail_builds_only_its_own_entity` (217), parametrised over
  `hasPresence`, `hasIndorHumidity`, `hasIndoorHumidity`, `hasHumidityMax`,
  `hasPresenceMin`, `hasPresenceMax`, `hasAbsenceMin`, `hasAbsenceMax` — one flag
  on builds exactly the one entity that flag names, no neighbour.
* *Flagged Handler* (`…e221`): every flag `true` but only `humidityIndoor` and
  `presence` in `states`. `test_a_detail_without_its_state_builds_nothing` (267).
* `test_a_detail_that_is_not_there_is_no_feature` (242): a block that names no
  `has*` key at all — the library default is *not advertised*, so no entity.

Fixture housekeeping (same commit): the `Ventilation` blocks in
`tests/fixtures/controls/parity.json`, `B.11.json` and `B.13.json` now name the
features their states already report. Without that the frozen identity list
would have lost those cards, and `tests/snapshots/entity_names.json` is not a
file this package may edit — the fixtures describe a block that has the feature,
which is what the states always implied. `docs/integration.md`: the `fan`,
`sensor` and `binary_sensor` rows now say the card only appears for a feature the
block's own details advertise, and why (a card for a missing feature reads 0).

### Proof (foreground, final code state)

Defect reintroduced on the final tree by `git restore --source=f847757^` of
`sensor.py` and `binary_sensor.py` only (tests and fixtures kept), then restored:

```
FAILED tests/platforms/test_ventilation_flags.py::test_a_block_that_advertises_no_feature_builds_none_of_them
FAILED tests/platforms/test_ventilation_flags.py::test_one_detail_builds_only_its_own_entity[hasPresence]
… 8 more …
FAILED tests/platforms/test_ventilation_flags.py::test_a_detail_that_is_not_there_is_no_feature
10 failed, 1 passed, 5 warnings in 4.52s
```

and the assertion of the first:

```
E       AssertionError: assert [('sensor', '...00e20b'), ...] == [('sensor', '...00e21b'), ...]
E         At index 0 diff: ('sensor', '00000000-0000-0000-000000000000e204') != ('sensor', '00000000-0000-0000-000000000000e214')
E         Left contains 7 more items, first extra item: ('sensor', '00000000-0000-0000-000000000000e218')
```

The 11th test (`test_a_detail_without_its_state_builds_nothing`) passed before
the fix as well: the old state-only gate already covered it, so it guards the
combination rather than the new rule.

## 2. Weather: the entity waits for the first table (commit `30cbaac`)

`LC-B.23-1`: the owner's structure carries a `weatherServer` section and no
weather table ever arrives; the owner confirms there is no weather subscription
behind it (owner, 2026-11-20). `docs/spec/entities/weather.md` §1 reads "section
present → one entity", which that shows to be only half true: the section proves
a service is *configured*, not that it delivers. The entity built from the
section alone sat *unknown* forever, with no way to tell "no subscription" from
"broken integration".

* `weather.py` `async_watch_first_table` (537) replaces `extra_entities`: the
  platform subscribes to the session, and the first `WeatherEvent` on one of the
  two streams the section names adds the hub entity. A table on any other uuid is
  not this service's evidence (§2), and the section itself is still required — no
  section, no watch, no entity (§1).
* `LoxoneWeather.__init__` takes `initial:` (327, parameter at 332, stored at 360)
  through the new `_store_actual` / `_store_forecast` (456, 488), split out of
  `_apply_actual` / `_apply_forecast` so a table can be taken before the entity
  is added, without a state write. The entity appears already carrying the table
  that created it instead of waiting for the next one.
* An entity a table once created is never removed by this rule. Across a reload
  the registry entry and entity id survive and read *unavailable* until the first
  table on the new connection (Home Assistant behaviour for a registered entity
  with no pushed state), then reading again — library `LC-A.5-2` (whether a
  Miniserver pushes a table on a new connection) stays open.
* `SCHEMAS` stays empty and `dynamic.py`'s comment now points at the watch
  instead of at `extra_entities`.

### Tests

`tests/platforms/test_weather.py` (26 tests). §1 existence, previously one test,
is five: `test_no_weather_section_means_no_entity` (220, unchanged),
`test_a_section_without_a_weather_table_builds_no_entity` (236),
`test_the_first_actual_table_adds_the_entity_on_the_hub` (256, and the state is
already the table's), `test_the_first_forecast_table_adds_the_entity_with_the_forecast`
(283), `test_the_entity_returns_with_the_tables_after_a_restart` (302, same entity
id, *unavailable* between reload and table). The module's `_state()` and
`_forecast_rows()` tolerate "no entity yet" so the value tests below §1 read as
before. `tests/dynamic/test_dynamic_full_platforms.py`: the parametrised
deploy/reload comparison takes `SECTION_ROWS` (57) — `notifications` lands its two
rows, `weatherServer` lands none — replacing a branch on the section name.
`docs/integration.md`: the `weather` row describes the new lifecycle.

### Proof (foreground, final code state)

Defect reintroduced by `git restore --source=30cbaac^` of `weather.py` and
`dynamic.py` only, then restored:

```
FAILED tests/platforms/test_weather.py::test_a_section_without_a_weather_table_builds_no_entity
FAILED tests/platforms/test_weather.py::test_the_first_actual_table_adds_the_entity_on_the_hub
FAILED tests/platforms/test_weather.py::test_the_entity_returns_with_the_tables_after_a_restart
FAILED tests/dynamic/test_dynamic_full_platforms.py::test_a_deployed_structure_section_lands_exactly_what_a_reload_builds[weatherServer]
4 failed, 29 passed, 5 warnings in 9.50s
```

with:

```
E       AssertionError: no table on the section's streams, so no weather entity (§1)
E       assert 'weather.test_miniserver_weather' is None
E       AssertionError: nothing but a table re-adds it (library LC-A.5-2)
E       assert 'unknown' == 'unavailable'
```

`test_the_first_forecast_table_adds_the_entity_with_the_forecast` passed before
the fix too: the section had already created the entity the test then fills.

## 3. LIVE-CHECKS.md and CHANGELOG.md (commit `ffe7d96`)

* `LC-I.F9-5` gains a `WP-LF.2 (2026-11-20)` bullet: which §2.8 rows the library's
  detail list gates, which keep the state-only rule, what the block observed here
  therefore loses, and that `-99` is unchanged with the grep evidence below.
* `LC-B.23-1`'s result replaces the coordinator run's "most likely … (unconfirmed)"
  with the owner's confirmation, says what shipped the same day, and keeps steps
  1-4 (condition words, bearing, cadence and epoch, field units) **open** — those
  need an install that really has a weather service.
* `CHANGELOG.md`, `## Unreleased` → `### Changed`, two bullets in the wording a
  user of a taken-over install reads: which cards disappear on a block that
  reports them absent, and when the weather card appears.

## Prerequisite gap: air quality has no flag to gate on

The live-check card asked for `hasAirQuality`. It does not exist:
`VentilationDetails` (library 1517-1527) has no `has_air_quality`, and the spec's
Details line names only `hasPresence`, `hasAbsenceMin/Max`, `hasPresenceMin/Max`,
`hasHumidityMax`, `hasIndorHumidity` [D]. The owner's block does stream
`hasAirQuality: false`, and the library's parser ignores unknown detail keys, so
`airQualityIndoor` and `airQualityMax` stay state-only gated. Gating them needs a
library field first, which is outside this package (AGENTS.md rule 3: no protocol
work here, and the library was read-only). It is owner question 1, with WP-LF.1's
proposed `VentilationDetails` patch still unapplied.

## Owner questions

1. **`hasAirQuality` (library + spec owner).** Same as WP-LF.1 question 1, now
   narrowed: `hasPresence`, `hasIndorHumidity`, `hasHumidityMax`,
   `hasPresenceMin/Max`, `hasAbsenceMin/Max` are gated as of `f847757`; air quality
   is not, because the flag exists only in observed `details`, not in the library.
   Adding `has_air_quality` to `VentilationDetails` + the spec's Details line makes
   the last two rows a one-line change each; nothing here is blocked on it.
2. **`-99` on `temperatureIndoor`.** Still unanswered, so still unpublished as a
   rule and still shown verbatim. Evidence [D absence]: `-99` appears 0 times in
   `aioloxone/src/aioloxone`, 0 times in this repository's `docs/spec`, 0 times in
   `custom_components`; the 44 hits in `aioloxone/docs/spec` are all inside uuid
   strings (0 remain once uuid fragments are excluded). The library decodes
   temperatures with "`0` is a reading, not absence" (`_decode_temperature`,
   library 1543-1550), so a sentinel needs a document, not a guess.
3. **`weather.md` §1 must be corrected (spec owner).** `docs/spec/` is the
   owner's, so it was not touched here. §1's source column should read "first
   `actual` or `forecast` table arrives" rather than "`weatherServer` section
   present", with the section kept as a precondition; the `LC-B.23-1` result and
   `weather.py`'s module docstring already carry the corrected rule. Until §1 is
   amended, code and spec differ on this one row.
4. **Do the integration specs have to *require* the ventilation gate?**
   `sensor.md` §2.8 and `binary_sensor.md` §1/§2 still describe the state-only
   condition (`binary_sensor.md` line 26: "only when the block reports the
   state"). The gate ships as the rule the library's own detail list supports;
   whether the specs must name it is the open spec-owner question WP-LF.1 filed,
   unchanged. `docs/integration.md` is updated, the specs are not.

## Verification (round 1 tree — kept for history; the final-tree table is in "Review round 3")

Run one at a time in the foreground on the round 1 tree (this report file
present, working tree otherwise clean). Home Assistant is `2026.11.0` per
`uv.lock`; the last line of each command, verbatim:

| Command | Last line(s) printed |
|---|---|
| `uv run --frozen pytest -q` | `452 snapshots passed.` / `1620 passed, 10 skipped, 7 warnings in 278.99s (0:04:38)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `151 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 152 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 52 modules.` |
| `uv run --frozen prek run --all-files` | every hook `Passed` (last hook line: `pytest (fast subset, no network).............................................................Passed`) |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `OK: aioloxone resolves to ~/github/wt/LF.2/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == ~/github/aioloxone@main` / `452 snapshots passed.` / `1620 passed, 10 skipped, 8 warnings in 428.26s (0:07:08)` |

Per-module coverage of the files this package touched (from the same
`check_coverage.py` run): `binary_sensor.py` 98.94 %, `sensor.py` 97.91 %,
`weather.py` 99.15 %, `registry.py` 100 % — all above the 95 % floor, and
`config_flow.py` / `diagnostics.py` untouched at their enforced 100 %.

Notes:

* The suite count moved from 1606 (WP-LF.1) to 1620: +11 ventilation, +4 weather
  §1 tests, −1 weather test replaced by them.
* `scripts/check_coverage.py` reads `coverage.json`, so it only passes after a
  `pytest` run without `--no-cov`; the row above is that order.
* The wording fix in `3e3b434` exists because `f847757`'s message and docstrings
  said "the owner decided" for the ventilation gate. Only `LC-B.23-1` carries an
  owner decision (the weather half); `LC-I.F9-5` records the observed block and
  the absent features, and the gate is the rule the library's detail list
  supports. The commit messages of `f847757` are history and were left as they
  are; the code and test docstrings cite the live check now.
* No live check was run by this package. `LC-I.F9-5` and `LC-B.23-1` are the
  owner's 2026-11-20 results; both keep open steps that this change does not
  answer (the weather condition words, bearing, cadence and field units still
  need an install with a real weather service).

## Review round 2

Review verdict MERGE-WITH-FIXES (7 findings). Each fix is one commit with a
test that failed before it; the real failing line is pasted verbatim from the
foreground proof run ("docs only" where an item touches no code).

| # | Finding (review grade) | Change | Commit | Real failing line before the fix |
|---|---|---|---|---|
| 1 | The weather watch outlives its platform (Medium) | The first-table watch adds nothing unless the entry is `LOADED`/`SETUP_IN_PROGRESS` **and** this entry's weather platform is still registered (`async_get_platforms`); a state guard alone is not enough — `async_unload_platforms` leaves the entry `LOADED` with the platform gone | `b947244` | `AssertionError: a table for a platform that is gone adds no entity` / `assert 'weather.test_miniserver_weather' is None` |
| 2 | Restart left the entity `unavailable` (Medium) | A registry record under the entry's serial-bearing unique id re-adds the entity at setup, *unknown* until a table; the watch is armed only with no record; the restart test got stricter (`unknown`, not `unavailable`) and a reload-without-table test pins it | `d8f457a` | `AssertionError: the record restores the entity at setup` / `assert 'unavailable' == 'unknown'` |
| 3 | A missing detail hid the entity (Medium, owner decision) | A feature is hidden only when its detail is *present* and `false`; key presence read from `control.details` under both spellings (`hasIndorHumidity`/`hasIndoorHumidity`, library `LIB ventilation` §States), the value still `typed_details`; `parity.json`, `B.11.json`, `B.13.json` restored to their main content (no added `true` flags) | `f5fca0b` | `AssertionError: a detail that is not there is no refusal` / `assert [] == [('sensor', '00000000-0000-0000-000000000000e214'), ...]` |
| 4 | Existing installs kept refused cards as orphans (Low/Medium, owner decision) | A named-`false` detail is now a row *refusal*: the row applies and is unplanned under a new reason `Unplanned.NOT_ADVERTISED`, the second reason the existing `async_remove_unplanned` sweep removes for (no copy of it); this entry only, never while the `takeover_review_<entry>` issue is open | `9f48b39` | `AssertionError: named false: the record is gone` / `assert 'sensor.pre_e204' is None` |
| 5 | `-99` on `temperatureIndoor` shown as a reading (owner decision) | The value fn for exactly that state publishes exactly `-99` as no reading; the code comment quotes the live observation (`LC-I.F9-5`, owner's house 2026-11-20) as an observation, not a spec rule; every other number and every other state unchanged | `2ddc63b` | `AssertionError: -99 on this sensor is no sensor` / `assert '-99.0' == 'unknown'` |
| 6 | The `added` latch had no test (Low) | New weather test: a second table after creation leaves one platform entity, one weather state and no error log line | `c8c81bf` | proven by hand with the latch removed: `AssertionError: no duplicate-add error logged` / `assert ['Platform lo...rver_weather'] == []` (`Platform … does not generate unique IDs. ID … already exists`) |
| 7 | Home path in the committed report (Low) | the floor-row line now reads `~/github/...` and `../aioloxone`; a grep of the branch diff for home paths and the owner name comes back empty | `dd96e04` | docs only |

Notes:

* Item 1 and 2 interact by design: the restore at setup (2) is what makes the
  watch rare, and the platform-scoped guard (1) is what makes the remaining
  watches safe during the exact window (a reload re-runs the watch while tables
  of the old connection may still land).
* Item 4 reuses `platform_setup.async_remove_unplanned` as the review asked,
  not a copy: `registry.ControlSchema` gained a `refused` gate next to
  `wanted`, and the sweep acts on `NOT_WANTED` (as before) plus
  `NOT_ADVERTISED` (new, gated on `stale.takeover_review_open`).
* **Owner note (`no_plan_row`, from review 4):** the mislabelled
  `no_plan_row` reason lives on `main` in `takeover/adopt.py` (its docstring
  reads "the plan or the §3a table is incomplete — LC-C.3-2"); that file is
  not in this branch's tree and this WP did not touch it. With item 4 the
  refused rows now *are* plan rows (unplanned with their own reason), so a
  takeover adopting them has a truthful reason to read once `adopt.py`
  follows; the labelling fix itself belongs to the C line, not here.
* The air-quality sensor stayed out of this round (no documented detail flag
  exists; owner decides) — unchanged from round 1.

## Review round 3

Review verdict MERGE-WITH-FIXES again: all seven round-2 fixes verified
FIXED, three LOW test gaps and one docs finding left, plus the merge
requirement (M1). Round 3 is the rebase and four small commits.

### Rebase onto main and the `platform_setup.py` conflict (M1)

The branch was cut before C.3 merged (`git merge-base main HEAD` was
`714f9a7`); `git merge-tree` conflicted in `platform_setup.py`. The branch
was rebased onto `main` `4072d32` (which carries C.3's takeover adoption,
B.29's health pass and the later merges). Twelve commits were replayed; only
the sweep commit conflicted, resolved exactly as the review's M1 describes and
landed as `9f48b39`: main's docstring paragraphs (plus a sentence naming the
second reason and saying the refused rows wait for the same gate) and main's
early `if takeover_review_open(hass, entry): return` are kept, then

```python
switched_off = [item for item in plan.unplanned if item.reason is Unplanned.NOT_WANTED]
refused = [item for item in plan.unplanned if item.reason is Unplanned.NOT_ADVERTISED]
planned = {item.registry_key for item in plan.entities}
drop = plan.option_disabled_keys() | ({item.registry_key for item in refused} - planned)
removable = [*switched_off, *refused]
```

with `emptied` computed over `removable` (both reasons) and `drop` driving the
entity removal. `option_disabled_keys()` stays NOT_WANTED-only, so the
takeover never labels a detail-refused record `option_disabled`. The branch's
round-2 comment about options behaving ungated "before this reason existed"
is gone: with C.3 in, the whole sweep waits for the review.

After the rebase the full suite ran once. One test failed — a semantic, not
textual, conflict: round 1 had tightened
`test_a_deployed_structure_section_lands_exactly_what_a_reload_builds` to an
exact growth-set comparison (correct on the old base), and B.29's health
poller now lands its two hub rows between the two snapshots. Fixed by taking
the baseline only once the first health pass has added them, keeping the
exact comparison (`b51c200`). `tests/takeover/test_adopt_sweep.py` passes
unchanged — the M1 failure scenario (option-disabled record deleted during an
open review) does not reproduce on this tree.

### Fix items

| # | Finding (review grade) | Change | Commit | Real failing line |
|---|---|---|---|---|
| 0 | Rebase + conflict resolution (Medium, M1) | Rebase onto `4072d32`, M1 resolution in `9f48b39`; health-pass baseline for the section-growth test | rebase + `b51c200` | on the rebased tree before `b51c200`: `AssertionError: assert {'504F9400000...dog_warnings'} == frozenset()` / `Extra items in the left set: '504F94000001-health_auth_errors', '504F94000001-health_watchdog_warnings'` |
| L1 | "-99 only, on that sensor" unpinned (Low) | The sentinel test keeps `-99.5` and `-98` as indoor readings and `-99` on the outdoor sensor as a reading | `0a5b656` | proven against the defects: broadened to `<= -99` → `AssertionError: -99.5 is a reading, not the sentinel` / `assert 'unknown' == '-99.5'`; sentinel on outdoor → `AssertionError: -99 on the outdoor sensor is a reading` / `assert 'unknown' == '-99.0'` |
| L2 | Corrected spelling present-and-false untested (Low) | Parametrized test: a block naming only `hasIndoorHumidity` `false` hides the humidity sensor; one not naming it (only `hasPresence` `false`) keeps it | `b073ac6` | proven against the defect: with only the misspelling in the `_Capability` names → `AssertionError: assert [('sensor', '...00e21b'), ...] == [('sensor', '...0000000e21e')]` / `At index 0 diff: ('sensor', '...00e214') != ('sensor', '...00e215')` |
| L3 | Restore path "never a duplicate" unpinned (Low) | The restart test ends with one entity on the weather platform and no error record, as the latch test does | `d29a668` | proven against the defect (restore's `return` removed, watch armed too): `AssertionError: no duplicate-add error logged` / `assert ['Platform lo...rver_weather'] == []` (`Platform loxone_miniserver does not generate unique IDs. ID … already exists`) |
| L4 | Verification table not from the final tree (docs) | Round 1's table is labelled as the round 1 tree; this section carries the final-tree table below; hashes remapped after the rebase | (this file) | docs only |

### Verification (final tree; every uv command `--frozen`, all foreground)

Run after the last code commit (`d29a668`); the only later commit is this
docs-only report update, which no check below can observe differently.
Home Assistant is `2026.11.0` per `uv.lock`; last line of each, verbatim:

| Command | Last line(s) printed |
|---|---|
| `uv run --frozen pytest -q` | `462 snapshots passed.` / `1804 passed, 9 skipped, 7 warnings in 329.63s (0:05:29)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `164 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 165 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 58 modules.` |
| `uv run --frozen prek run --all-files` | every hook `Passed` |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `OK: aioloxone resolves to ~/github/wt/LF.2/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == ~/github/aioloxone@main` / `462 snapshots passed.` / `1804 passed, 9 skipped, 8 warnings in 335.70s (0:05:35)` |

Per-module coverage of the files this package touched: `binary_sensor.py`
99.3 %, `sensor.py` 98.12 %, `weather.py` 98.81 %, `registry.py` 100 %,
`platform_setup.py` 100 %, `config_flow.py` and `diagnostics.py` at their
enforced 100 %.

Notes:

* The counts moved from round 2 (`1627 passed, 10 skipped`) because `main`
  brought its own tests (takeover, health, diagnostics) and round 3 added two
  parametrized cases; the two round-2 tests that changed (L1, L3) grew
  assertions, not counts.
* Round-2 notes stand except where the rebase superseded them: the sweep is
  no longer "options' removals ungated, refused rows gated" — with C.3 the
  whole sweep waits for the review, and the round-2 sentence describing the
  half-gate is history of the pre-rebase commits.
* The review's I1 (watch identity, not entry liveness) and I2 (a present-but-
  unreadable flag counts as false) are info, not fix items; neither was
  changed here.
