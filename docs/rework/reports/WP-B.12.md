# WP-B.12 report: sensor, energy model (Meter family, EnergyManager2, PowerUnit, Wallbox2, EnergyFlowMonitor)

Branch `wp/B.12-sensor-energy` off `main` `83bf1bc` (B.9 climate merged), worktree
`~/github/wt/B.12/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.12/aioloxone` at library `main` `6c0b771` (`scripts/check-aioloxone-ref.sh`
green at the start and at the end). Not pushed, not merged, no issue or PR touched.

Prerequisites confirmed before writing code: B.5's `registry.py`, `entity.py`,
`unique_ids.py`, `units.py`, the `energy.py` stub with `SCHEMAS = ()` and the
`sensor.py` line that imports it (`sensor.py` was **not** edited); B.11's
`sensor.py` generic entity, `platform_setup.py`, `registry.unmatched_controls`; A.12's
`aioloxone.controls.energy` on library `main` — `Meter` (`meter_registers`,
`meter_format`, `storage_level_percent`, `EnergyRole`), `EnergyManager`,
`EnergyManager2`, `PowerUnit` (`fuses`, `device_info_flags`), `Wallbox`/`Wallbox2`
(`parse_wallbox_session`), `EnergyFlowMonitor`, `supply_time_remaining`,
`storage_percent`. Every builder the prompt names ships under that name; **no
library gap, no owner patch**. `supply_time_remaining` is used as it ships — the
Unix-seconds conversion and the `0`-is-unknown rule are not re-implemented here.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/energy.py` | the row table for the energy families (36 `SCHEMAS` rows, 100 % covered): `SCHEMAS` is built through a module `__getattr__`, because `sensor.py` imports this module and the rows need `LoxoneSensorDescription`/`LoxoneSensor` — the import cycle is deferred, documented in the module docstring, and costs nothing at runtime. Named helpers: `register_format` (role → class, unit and precision from the register's own format detail), `storage_format`, `storage_level_value`, `storage_is_a_level`, `price_format`, `_price` (the −1337 sentinel), `supply_time_value`, `wallbox_session_attributes`, `power_unit_attributes` |
| `strings/en/energy.json`, `icons/energy.json` (+ generated `strings.json`, `translations/en.json`, `icons.json`) | 31 translated sub-entity names (`actual` … `price_per_kwh`, `supply_time_remaining`) — the keys the 36 rows share — and their icons; no hard-coded English, no `_attr_icon` |
| `tests/platforms/test_sensor_energy.py`, `tests/platforms/snapshots/test_sensor_energy.ambr` | 36 tests on the real `hass` fixture and the library's fake Miniserver (102 snapshots: registry entry and state of every overlay and house sensor) |
| `tests/fixtures/controls/B.12.json` | synthetic overlay (uuid family `…f0xx`): bidirectional Meter, storage Meter (`storageMax` 12000), free-form-type Meter, a Meter with no format detail at all, two `EnergyManager2` (one with `MaxSpwrLocked`), `EnergyManager` v1, `PowerUnit`, `Wallbox` (alias spelling, rate price) and `Wallbox2` (bare currency), a format-less `Wallbox2`, a `PowerUnit` without bitmasks, an `EnergyFlowMonitor` with a node tree |
| `tests/fixtures/controls/parity.json` | seven energy controls for the parity house: a bidirectional `Meter` with period totals, a storage `Meter`, an `EnergyManager2`, `EnergyManager`, `PowerUnit`, `Wallbox` and `Wallbox2` — each block that the legacy loop ran over also advertises the registers that block never reports, which is what makes the phantom ids real records |
| `scripts/gen_entity_names.py` | energy rules (§2.1–§2.5); `ENERGY_FAMILIES` writes the `Wallbox2`/`Wallbox` group once; `_advertises` raises on a state the control does not advertise unless the rule row is `optional` (a one-way meter has no `Total Neg`); round 1 skipped silently |
| `tests/snapshots/entity_names.json` | 45 new records (134 total, from 89): 47 energy records, 35 produced and 12 declared. Round 1 wrote "34 new records" here; the count was wrong, the 47/35/12 split was not |
| `tests/parity/checks.py` | `list_file` returns the stem `sensor_energy` for the energy split (the name `sensor.md` §2.6 gives the file) and `ENERGY_MODELS` gains the `Wallbox2` spelling |
| `tests/parity/declared_exceptions/sensor_energy.yaml` | the twelve phantom ids, four each on `EnergyManager` and `EnergyManager2`, two on `PowerUnit`, two on `Wallbox`, each with its per-type v17 section as evidence |
| `tests/parity/pending/energy.txt` | **deleted** (both records delivered); `tests/parity/README.md` and `declared_exceptions/README.md` updated |
| `tests/parity/energy_contract.json`, `tests/parity/test_energy_contract.py` | the statistics contract: 35 hand-written rows (unit, device class, state class per frozen id) and the test that builds the parity house and compares |
| `docs/decisions/B.12-energy-model.md` | the ADR (ten rulings) |
| `CHANGELOG.md`, `docs/integration.md` | Unreleased Added entry and the fiction removal with the twelve ids; the energy half of the `sensor` row of "Supported functionality" replaces the `Energy blocks: WP-B.12` placeholder, including the Energy dashboard's own derivation of a power-only sensor |
| `LIVE-CHECKS.md` | `F#19` carried open with a narrowed doubt, the gated rows tabulated, `LC-B.12-1` drafted (§9) |

Commits (`git log --oneline main..`):

```
b93273d test(energy): name what the block carries and the spec leaves out
77cf6b5 fix(parity): the only documented energy spelling pair is the wallbox
51b1d5c  docs(energy): record the energy model, its fiction list and the open rows
6057eb2 test(parity): add the energy statistics contract
df68525 feat(energy): read each block's own states, never the meter table
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched; no live
Miniserver, Home Assistant or legacy checkout contacted.

## 2. Parity

The energy half of the frozen identity list (47 records — full list in
`tests/snapshots/entity_names.json`, filter `checks.list_file(record) == "sensor_energy"`):

| Group | Ids | State |
|---|---|---|
| `Meter` registers of the parity house | `…a702`, `…a703` (the two that were pending), `…f102`–`…f10c` (bidirectional meter with the eight period totals), `…f112` (storage `Level`) | **produced**, entity id, `has_entity_name`, `original_name` and the disabled flag match the frozen record field for field; `pending/energy.txt` deleted |
| `EnergyManager2` states (§2.3) | `…f122`–`…f127` | **produced** (`MinSoc`, `MaxSpwr` diagnostic and disabled by default, as recorded) |
| `PowerUnit` states (§2.4) | `…f132`–`…f136` | **produced** (one `CP` card per advertised output) |
| Wallbox, both spellings (§2.5) | `…f142`, `…f143` (the frozen meter-form ids), `…f144`–`…f146`, `…f162`–`…f166` | **produced** |
| the legacy register loop's ids on blocks that do not push them (§2.6) | `…f128`–`…f12b`, `…f139`, `…f13a`, `…f148`, `…f149`, `…f153`–`…f156` | **declared exceptions** (`sensor_energy.yaml`), not produced — `test_the_integration_matches_the_frozen_identity_list` asserts absence and the presence of the four fields for the rest |
| `EnergyManager` v1 and `EnergyFlowMonitor` | — | no record at all: §2.3 and §2.7 give them no sensor; both stay *supported* (`registry.unmatched_controls` excludes them, tested) |

`storage-layout.md` §3a's takeover-visible row is the storage `Level` (`…f112`):
produced with the **new** model (`%`, `battery`, `measurement`), so a takeover
needs the owner's `declared_exceptions` entry `sensor.storage_level_model` before
C.7 accepts it. The contract test asserts both triples for that id — the legacy
one (`%`, `energy`, `measurement`, which the platform refuses) and the new one —
so the difference is on the record instead of hidden by a skipped row.

## 3. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK: `6c0b771` == library `main` (start and end) |
| `uv sync --frozen` | OK, 135 packages, `uv.lock` untouched |
| `uv run --frozen pytest -q` | **806 passed, 11 skipped** (304 snapshots) |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean / 104 files already formatted |
| `uv run --frozen mypy` | no issues in 105 source files (`--strict`) |
| `uv run --frozen python scripts/build_strings.py --check` | generated translations and icons up to date |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json` is up to date |
| `uv run --frozen python scripts/check_coverage.py` | gate passed for 46 modules; **`energy.py` 100 %** (160/160 statements, 30/30 branches) |
| `uv run --frozen prek run --all-files` | all 18 hooks pass (exit 0) |
| Home Assistant under test | `2026.11.0` — the `hacs.json` floor and the locked `pytest-homeassistant==2026.11.0` pair, so the pinned venv *is* the CI `min` row; `tests/test_bootstrap.py::test_toolchain_meets_floor` passes unconditionally |
| CI `beta` row | not run locally (it needs the newest pre-release pair; CI owns that row) |
| hassfest | not run (not in this package's verification list; CI runs it) |

## 4. Non-vacuity

Six defects were reintroduced into the committed `energy.py`, one at a time, each
run through `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`, which fails
unless the named test fails with the defect and passes again after the exact
revert (file hashes re-checked):

| # | Defect reintroduced | Test that caught it |
|---|---|---|
| a | the Meter register table also matches `EnergyManager2` (the legacy loop) | `test_sensor_energy.py::test_the_meter_register_table_is_never_run_over_the_other_blocks` **and** `test_parity.py::test_the_integration_matches_the_frozen_identity_list` (a declared exception produced) |
| b | every register reads `totalFormat` (`totalFormatNeg` dropped) | `test_sensor_energy.py::test_a_meter_register_reads_its_own_format_detail[total-neg-format]` |
| c | `total` published as `measurement` instead of `total_increasing` | `test_energy_contract.py::test_an_energy_entity_keeps_the_statistics_identity_of_its_id[hallway_export_meter_total]` — the statistics contract, as the prompt requires |
| d | `supplyTimeRemaining` 0 rendered as a timestamp instead of unknown (the 1970 card) | `test_sensor_energy.py::test_supply_time_zero_is_unknown_and_not_1970` |
| e | the storage register reported raw instead of `storage_percent` | `test_sensor_energy.py::test_the_storage_register_is_a_battery_level` |
| f | an attribute document (`session`, `fuse`) treated as a condition for the reading | `test_sensor_energy.py::test_a_wallbox_without_a_session_state_still_reports_power` |

`test_the_energy_contract`'s third test (every built energy entity must have a
contract row) is non-vacuous by construction: adding a row to `energy.py`
without a row in `energy_contract.json` fails it.

## 5. Evidence

* [D] Structure File v17 by page, through the library's `docs/spec/controls/energy.md`:
  `Meter` p. 101 (registers, format keys, `storageMax` = "100 % filled storage",
  period totals since 13.01 and absent-not-zero), `EnergyManager` p. 60 (only the
  `loads` text), `EnergyManager2` p. 61 (`Gpwr`/`Spwr`/`Ppwr` kW signed, `Ssoc`/`MinSoc` %,
  `MaxSpwr` and its lock), `PowerUnit` p. 143 (`outputPower`, `CP1…CP7`,
  `batteryStateOfCharge`, `supplyTimeRemaining` as the end of the backup supply with
  0 = unknown, `fuse`/`deviceInfo` bitmasks), `Wallbox2` p. 41 (`actual` + `total`
  "see Meter", `limit`, prices, `session` JSON; §Wallbox2 6343-6402 for the states
  this package leaves alone).
* [D] Home Assistant 2026.11 release note for the Energy dashboard's own
  derivation of an energy sensor from a power sensor (`sensor.md` §2.1, quoted there),
  which is why no `RiemannSumHelper` and no sum fed from a power state exists here.
* [O] `actual` = power/`measurement` and `total` = energy/`total_increasing` are the
  recorded 2026-09-10 baseline-sweep rows for seven meters (`LIVE-CHECKS.md`),
  reused through `storage-layout.md` §3a. Everything else in the rows is derived
  from §3a and §2.1–§2.5 — no new hardware claim.
* [I] rows kept behind their live-check ids, none of them resolved here:
  `LC-I.F7-2` (what an installed legacy energy entity really carries, including the
  phantom ids), `LC-I.F9-3` (which EFM nodes carry `actualEfmState` and in what unit
  — no EFM sensor is built), `LC-I.F9-6` (real price-format spellings; a bare currency
  is what earns `monetary` + `total`), library `LC-A.12-1` (the app-side percentage)
  and `LC-A.12-3` (the four blocks' real `states`/`details`). `F#19` is carried open.
* Every expected value in a test is a spec value or a value the test itself pushed.
  The fixture house and overlay are synthetic (`…f0xx`, fixture serial, invented
  names); no structure file, log or diagnostics dump from a real Miniserver entered
  this repository (`untrusted-input`, `storage-layout.md` §5).

## 6. Decisions, deviations and findings

| # | Finding | What was done |
|---|---|---|
| B12-F1 | The first draft required *every* state a row lists — including the attribute document — before building the reading, so a `Wallbox2` without a `session` state lost its **power** card (and a `PowerUnit` without `fuse` its output card). Coverage work exposed it: the fixtures all advertised both. | The predicate now tests the row's own state; `extra_states` are subscriptions for attributes only. Two tests and the format-less/`session`-less overlay blocks keep it honest (§4 f). Not in the spec as a new rule — it follows from §2.5 ("`session` is an attribute") and §2.1 (a register is built when it is advertised). |
| B12-F2 | `EnergyMeter` appears in `tests/parity/checks.py`'s `ENERGY_MODELS` and in the abandoned first attempt at this package, but nowhere in the specification, `storage-layout.md` §3 or `aioloxone.controls.energy`. | No row, no rule and no record was written for it (`77cf6b5`). **Corrected in review round 2:** this row claimed the `checks.py` entry was B.5's file and harmless. It is not — `df68525`, a commit of this package, added it; the base `83bf1bc` has no such entry. The invented type is therefore removed here: `ENERGY_MODELS`, `CHANGELOG.md` and `docs/integration.md` no longer name `EnergyMeter` (§7). If a capture ever shows the type string, it is a spec row first. |
| B12-F3 | `tests/parity/declared_exceptions/README.md` said the energy list is `energy.yaml`; `sensor.md` §2.6 and this prompt name `sensor_energy.yaml`, and `checks.list_file` derived the stem `"energy"`. | The spec's name wins: `list_file` now returns `sensor_energy`, the file is `sensor_energy.yaml`, and both READMEs say so. The deleted `pending/energy.txt` is unaffected (the split's pending file would be `pending/sensor_energy.txt` if one ever returns). Shared-file edit for the merge: §7. |
| B12-F4 | `snapshot_platform` refuses disabled entities, so an overlay full of disabled-by-default rows cannot be snapshotted as is. | The snapshot test uses Home Assistant's own `entity_registry_enabled_by_default` fixture (the same route `test_sensor.py` takes), and the disabled flags are asserted separately and in the contract test. |
| B12-F5 | `test_the_energy_contract` must not read its expectations from the code under test. | `energy_contract.json` is hand-written from §3a/§2.1–§2.5/§6 of `foundation.md`; only `unique_id` and `entity_id` were copied from the frozen list, which is itself generated from the spec rules by text substitution. A row the spec does not settle is not in the file: the format-less price case is tested as *classless and unitless*, which is what §2.5 says regardless of `LC-I.F9-6`. |
| B12-F6 | The two spellings `Wallbox` / `Wallbox2` are one block (§2.5, and the prompt's alias row). | One row group lists both type strings in `energy.py`; the oracle writes the group once (`ENERGY_FAMILIES`), so a future package cannot give the alias a second, different identity. |

States the blocks carry that get **no entity** in 1.0 (so nobody hunts for them
later; [D] `aioloxone` `docs/spec/controls/energy.md`):

* `EnergyManager`: `loads` (a text list — §2.7, an attribute/diagnostic, and no
  sensor at all for this block).
* `EnergyManager2`: `hasActual`, `active`, `activeUntil`,
  `activeDueToDailyRuntime` (§2.3 lists no row for them; the managed-load list is
  §2.7). `MinSocLocked` / `MinSoc` / `MaxSpwr` locks reach the shared `locked`
  attribute through `foundation.md` §5, not a card of their own.
* `PowerUnit`: `fuse`, `deviceInfo` (attributes, decoded); the fuse bits get **no
  binary sensors in 1.0** (`binary_sensor.md`); `supplyMode` and `Outputs` are details.
* `Wallbox2` / `Wallbox`: `session` (one parsed attribute); `connected`, `enabled`,
  `active`, `loadshed`, `phaseSwitching` get **no binary sensors in 1.0**
  (`binary_sensor.md`); `mode`, `modeUnplug`, `priority`, `limitedBy` are a select
  and writes (post-1.0, S8, and B.17/B.18 territory).
* `EnergyFlowMonitor`: every node and every view — no sensor, no total in 1.0
  (§2.7, `LC-I.F9-3`).

## 7. Shared-file edits (for the orchestrator's merge)

* `scripts/gen_entity_names.py` — energy rules, `ENERGY_FAMILIES`,
  `_advertises`/`_state_name`, and `_applicable(control)` (the family filter moved
  out of `build`, which also drops the complexity warning).
* `tests/snapshots/entity_names.json` — 45 records added in round 1; round 2
  changed only the `source` column of the five wallbox price/limit records.
* `tests/parity/checks.py` — the `sensor_energy` stem and `Wallbox2` in
  `ENERGY_MODELS`; round 2 dropped the invented `EnergyMeter` from that set.
* `tests/parity/README.md` — the covered list names §2.1–§2.5; the B.12 row of
  "Pending for addition" is gone.
* `tests/parity/declared_exceptions/README.md` — the file-name rule as implemented
  (F3).
* `tests/fixtures/controls/parity.json` — seven controls added; **no existing
  control was touched**, which is why every other platform's snapshot and the
  other parity files moved not at all.
* `custom_components/loxone_miniserver/{strings.json,translations/en.json,icons.json}`
  — generated only (`scripts/build_strings.py`).

Round 2 adds to that list:

* `custom_components/loxone_miniserver/devices.py` — **B.5's file**: the meter
  half of `control_device_info` now goes through `meter_model` (§2.1).
* `docs/spec/entities/sensor.md` — §2.1 (model composition, spelled out), §2.2
  (`legacy`/free-form are non-storage too), §2.5 (the wallbox names table, and
  "whole unit text" for a bare currency). Spec text, owner review before merge.
* `LIVE-CHECKS.md` — `LC-B.12-1`'s chain, corrected to the per-register one.
* `tests/fixtures/controls/B.12.json` + `tests/platforms/snapshots/test_sensor_energy.ambr`
  — three synthetic meters added (`Yard`, `Broken Store`, `Loft`) and the five
  entities (ten snapshot entries) that come of them.

## 8. Notes for dependent packages
* **Owner (spec ruling needed, kept as is here)**: §2's `[O]` note says the four
  hub blocks advertise none of the meter registers, while §2.6 calls the legacy
  ids "state uuids of streams those controls do not push" — and the parity
  fixture (`tests/fixtures/controls/parity.json`) makes `EnergyManager`,
  `EnergyManager2`, `PowerUnit` and `Wallbox` advertise them anyway. The
  phantom set therefore follows the fixture, not the spec, and PowerUnit carries
  2 of the 4 registers. Do the hubs really advertise meter registers? The ruling
  changes §2 or §2.6 first, and the fixture, the 12 declared ids and C.7's
  "not continued" list follow it (`LC-A.12-3`, `LC-I.F7-2`).

* **C.3 / C.7 (takeover)**: the "not continued" energy list is
  `declared_exceptions/sensor_energy.yaml` (12 ids) plus `sensor.yaml`; each entry
  carries its evidence and the ADR. `energy_contract.json` is the machine-readable
  statistics expectation per id, including the `takeover_visible_change` block for
  the storage `Level` (entry `sensor.storage_level_model`) — C.7 must not apply
  that change without the owner's decision recorded next to it (`LC-I.F7-2`).
* **B.13 (binary_sensor)**: the wallbox `connected` / `active` / `enabled` /
  `loadshed` / `phaseSwitching` states and the PowerUnit fuse bits are yours; the
  energy overlay already advertises the wallbox ones, and
  `test_no_entity_is_invented_for_the_states_the_spec_leaves_out` fixes the sensor
  inventory until then, so your row will be a deliberate addition.
* **B.17 / B.18 (select, number)**: the wallbox limitation `mode` and `limit`
  writes are post-1.0 (S8); `limit` is published read-only as a power sensor here.
* **B.26 / B.29 (unsupported, repairs)**: `EnergyManager` and `EnergyFlowMonitor`
  are *supported and empty* (excluded rows, not `unsupported`) — do not add them to
  an unsupported list; `registry.unmatched_controls` already proves it.
* **C.9 (docs)**: the energy paragraph in "Supported functionality" is the owner
  text; the Known-limitations section should keep the sentence that a power-only
  meter is derived by Home Assistant itself, not by this integration.
* **B.30 (quality scale)**: `energy.py` is at 100 %; the per-module gate still
  reports `test-coverage` as not done (that is your flip, not a B.12 gap).

## 9. Owner live checks (after merge; none of these were run by an agent)

| Id | What it asks | Read-only? |
|---|---|---|
| `F#19` | a structure file of any of the four non-meter energy blocks, to confirm the v17 state lists exactly (shared with library `LC-A.12-3`) | read-only (structure dump) |
| `LC-I.F7-2` | the legacy entity-registry dump: which installs hold the twelve phantom shapes, and what the taken-over `Level` really carries | read-only (`.storage` inspection by the owner) |
| `LC-I.F9-6` | real `details.format` of every price-bearing control: bare currency or rate, present at all | read-only |
| `LC-I.F9-3` | which `EnergyFlowMonitor` nodes carry `actualEfmState`, with what unit | read-only |
| `LC-B.12-1` (new, drafted) | does any real `Meter` ship a register without a format detail — the only way the documented unitless `%.1f` fallback fires | read-only (counts and keys only) |
| library `LC-A.12-1` | whether the Loxone app renders the same storage percentage | read-only, app-side |

Nothing in this package **writes** to a Miniserver: every energy entity is
read-only, and the two writable values of these blocks (`setMinSoc`, wallbox
limit) are out of scope (post-1.0, S8).

## 10. Review round 2 (2026-11-14)

The review of `77629f0` said CHANGES. `main` (`2c7d297`) merged in clean
(`06d7ff6`), `scripts/check-aioloxone-ref.sh` says OK against aioloxone
`6c0b771`, and each finding below got its own commit on top.

| # | Finding | What was done | Commit |
|---|---|---|---|
| 1 | `EnergyMeter` is an invented type this package ships, and B12-F2 blamed it on B.5 | Removed from `ENERGY_MODELS`, `CHANGELOG.md` and `docs/integration.md`; §6 B12-F2 now says the entry came from `df68525`, a commit of this package (the base `83bf1bc` has none) | `4fb83cf` |
| 2 | `Charge Power Limit` and `Price per Hour` had no spec row | `sensor.md` §2.5 gains a names table for the wallbox device: those two are `[S]` "integrator ruling at the WP-B.12 merge; legacy had no name", next to `Price per kWh`; the oracle now cites the row it applies. Ids and entity names unchanged | `ca884de` |
| 3 | §2.2's storage rule only looked at `storageMax` | `storage_is_a_level` also requires `MeterType.STORAGE` (legacy and free-form included, §2.2); `Yard Meter` (bidirectional with a capacity) and `Broken Store Meter` (capacity −1) carry the two cases and report the raw value with no device class | `736d2ec` |
| 4 | The bare-currency test read only the first unit token | `_bare_currency` compares the **whole** stripped unit text with the token set, spelled exactly; `%.2f € / kWh`, `%.2f EUR pro h` and `%.2f eur` are no longer monetary (§2.5 and the changelog updated) | `1d69824` |
| 5 | (round 1's §1 count) | 45 records were added, not 34 — corrected in §1 above | this commit |
| 6 | Three stale `energy.yaml` / `energy.txt` references after the rename | `declared_exceptions/sensor.yaml`, `gen_entity_names.py` and `checks.py` all say `sensor_energy` | `75ec055` |
| 7 | The oracle skipped a rule whose state no control advertises | `Rule.optional` states the skip **per row** (the meter registers, and the two wallbox rows §2.5 denies); anything else raises again. A misspelt state now breaks the build. The generated list is byte-identical | `e4bcd03` |
| 8 | Twelve synthetic fixture ids in the user-facing changelog | Dropped from `CHANGELOG.md`; the yaml keeps them with their evidence. §8 now records the ruling the phantom set waits on: §2 says the hubs advertise no meter register, §2.6 calls those ids streams they do not push, and the fixture advertises them anyway (PowerUnit 2 of 4) | `8b9e071` |
| 9 | §2.1's device-model rule was neither built nor reported | Built: `devices.meter_model` — `legacy` or free-form `details.type` becomes that text plus the word `Meter` (`legacy` → `Legacy Meter`), the documented spellings and a missing detail stay the control type; §2.1 records the reading, `Loft Meter` tests it. **`devices.py` is B.5's file**: shared-file edit | `db8f27d` |
| 10 | The contract test's legacy half was JSON against constants | The recorded triple goes into a real `SensorEntity` on Home Assistant's own platform and the test asserts the platform refuses it (`state class … impossible considering device class`); §1's count row above is the only remaining prose change | `ee046ca` |
| 11 | Spec question, not blocking: `monetary` + `total` on a **rate** that happens to be spelled as a bare currency (`pricePerHour`, `pricePerkWh`) | Not changed — §2.5 is the owner's call and this package follows it. Summed price deltas in long-term statistics is the argument against; it sits with `LC-I.F9-6`, which is where the price spellings get settled | — |
| 12 | `LC-B.12-1` described one global format chain | The entry now describes the per-register chain the library implements: `actual` → `actualFormat`, every total → `totalFormat`, `storage` → `storageFormat`, only `totalNeg*` trying `totalFormatNeg` first, each ending at `"%.1f"` on its own | `ed7815a` |

Non-vacuity of the new tests (`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`, each defect
reintroduced and reverted):

| Defect | Test | Result |
|---|---|---|
| drop the `meter_type` check | `test_a_storage_register_on_a_plain_meter_is_no_level`, `test_only_a_storage_meter_with_a_usable_maximum_is_a_level` | fails with it, passes without |
| `storageMax > 0` → `!= 0` (round 1's surviving M1) | `test_a_negative_storage_maximum_is_no_level`, `test_only_a_storage_meter_with_a_usable_maximum_is_a_level` | **killed** |
| first token, case-insensitive, as the currency | `test_only_a_whole_currency_unit_makes_a_price_monetary` | the three cases the review named (`€ / kWh`, `EUR pro h`, `eur`) fail with it |
| silent skip in `_advertises` | `test_a_rule_that_names_a_state_the_house_lacks_raises` | fails with it |
| `model=meter_model(control)` → `model=control.type` | `test_the_meter_device_model_follows_its_type_text` | fails with it |
| legacy triple in `energy_contract.json` set to a legal one | `test_the_storage_level_change_is_the_documented_one` | fails (`Home Assistant accepted the legacy triple`), passes when reverted — checked by hand: the script refuses to patch a test fixture |

The suite is 821 passed, 11 skipped (was 806 / 11); 314 snapshots, all
reviewed: `test_sensor_energy.ambr` gained the three new synthetic meters'
rows and nothing else, and `entity_names.json` changed only in its `source`
column.
