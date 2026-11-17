# WP-B.18: number platform — report

Branch `wp/B.18-number` (base `main@3af8f19`), integration worktree
`~/github/wt/B.18/ha-loxone-miniserver`, library pinned to `main@6c0b771`
(`scripts/check-aioloxone-ref.sh` before every matrix run). Not merged; left for
review. Nothing pushed.

## 1. What changed and the commits

| commit | files |
|---|---|
| `ad1e53c` feat(number): the slider, the value selector and the analog rocker | `custom_components/loxone_miniserver/number.py` (the 33-line WP-B.5 stub becomes a 399-line platform: `NumberRange`, `details_range`, `has_details_range`, `selector_range`, `analog_reading`, `set_value_command`, `increase_only_attribute`, `_value_reported`, `_number_format`, `LoxoneNumberDescription`, one `LoxoneNumberEntity`, three `SCHEMAS` rows), `tests/registry/dummy.py`, `tests/registry/test_registry.py` (the delivered-platform list gains `number`), `tests/parity/pending/number.txt` (deleted) |
| `a551ea7` test(number): the three numbers against the fake Miniserver | `tests/platforms/test_number.py` (20 tests, 23 cases), `tests/platforms/snapshots/test_number.ambr` (new), `tests/fixtures/controls/B.18.json` (new) |
| `c1120f7` docs(number): the numbers in the changelog and the platform table | `CHANGELOG.md` (one Added entry), `docs/integration.md` (the `number` table row) |
| `915348a` docs(live-checks): LC-B.18-1 for an out-of-range number command | `LIVE-CHECKS.md` (new `LC-B.18-1`, one dated note on `LC-R.5a-9`) |

Behaviour implemented (spec citations in the code):

* **Range where the control publishes it** (`number.md` §2). `Slider` and
  `UpDownAnalog` read `min`/`max`/`step` from the library's `typed_details` (no
  step detail → the documented default 1; a non-positive step counts as none);
  `ValueSelector` reads its `min`/`max`/`step` **states**, which Loxone can
  change while the house runs. Each component falls back on its own through
  `_first_known(candidate, last-known, placeholder)` — so a bad push never erases
  a known limit, a non-positive `step` state leaves the last known step in force,
  and a block that reports only its `max` does not get an invented minimum. A
  step is never derived from the maximum. The selector's *details* are never
  consulted: the parity block carries `min: 0, max: 4` there precisely so a test
  can prove they are not read.
* **Skip, don't half-build** (§2). `predicate=has_details_range`: a control whose
  details carry no min/max pair builds no entity and logs exactly one DEBUG line.
* **Unavailable until its value is seen** (§2). The selector row carries
  `available_fn=_value_reported`, so the entity is unavailable until its value has
  been seen and a write in that window reaches nothing (§5.4). Once the value is in,
  a limit state that has not arrived keeps its placeholder, so the range on offer can
  be wider than the block's own; §2's consequence ("the placeholder is never
  actionable") therefore holds only while the value is missing, and whether the gate
  should also wait for the limits a block advertises is the owner question in §5.8.
* **Reads, never assumed** (§3). The value comes from `analog_reading` (library
  `analog_value`: every number, negatives included, is a reading; a non-number is
  no information, ignored with one DEBUG line). A command never moves a state:
  the shown value changes only when the Miniserver pushes it. The `error` state —
  which `Slider` and `UpDownAnalog` have and `ValueSelector` does not [D] — makes
  the entity unavailable with one INFO line.
* **Writes** (§3). `command_set_value(value)` builds the bare value as one path
  segment at `uuid_action`: a requested 25.0 goes out as
  `jdev/sps/io/<uuidAction>/25` (`format_wire_number` drops the `.0`) with no
  command word in front of it. Nothing is
  clamped or rewritten: Home Assistant's own `number` validation refuses an
  out-of-range request (`number/out_of_range`, translated by core) before anything
  is sent, a refused command is a translated `HomeAssistantError` after the
  reply, and a locked block refuses through the shared command path. The
  library's clamp of a continuous setter is quoted in `set_value_command`'s
  docstring as the **complement** of that rule, so nobody "fixes" one against the
  other.
* **Unit** (§2). `units.words` + `units.classify_format` (the A.8 parser the
  sensors use) gives `native_unit_of_measurement` from the `format` detail
  (`%.1f °C` → `°C`, `%.0f %%` → `%`). Its decimals are not applied — §5.1.
* **Modes and attributes.** `NumberMode.SLIDER` for the slider, `BOX` for the
  value selector and the analog rocker; `increase_only` from `increaseOnly` is an
  attribute of the selector row only (`attrs_fn`).
* `unique_id` is `unique_ids.primary` = `<uuidAction>`; `PARALLEL_UPDATES = 1`;
  no icon and no translation key — a number is its control's main entity
  (`name=None`).

Parity (goal 4): `tests/parity/pending/number.txt` is deleted. The three frozen
records in `tests/snapshots/entity_names.json` (`…af01` `Slider`, `…b001`
`ValueSelector`, `…b101` `UpDownAnalog`) are produced by the real rows and
field-checked by `tests/parity/test_parity.py`, and
`scripts/gen_entity_names.py --check` reports the oracle unchanged — so
`number.living_room_heating_setpoint`, `number.living_room_fan_level` and
`number.living_room_volume_rocker` keep their ids and history.

## 2. Verification (final tree, after the last commit before the report, `915348a`; the report commit that follows touches only this file)

| command | last line |
|---|---|
| `uv sync --frozen` | `Checked 135 packages in 17ms` |
| `uv run --frozen pytest -q` | `997 passed, 11 skipped, 7 warnings in 158.78s (0:02:38)` (420 snapshots passed) |
| `uv run --frozen pytest tests/platforms/test_number.py tests/parity tests/registry -q` | `171 passed, 5 warnings in 27.07s` (12 snapshots passed; 23 number cases, 148 parity plus registry) |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 46 modules.` — `100.00 120/120 custom_components/loxone_miniserver/number.py` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `110 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 111 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` (nothing was added: §5.7) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` — the oracle was not edited and still matches the built entities |
| `uv run --frozen prek run --all-files` | 18 hooks Passed/Skipped, 0 Failed |
| HA floor row, as `docs/development.md` spells it: `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` (`OK: aioloxone resolves to …/wt/B.18/aioloxone at 6c0b7712… == …/github/aioloxone@main`; that venv is HA 2026.11.0 = the `hacs.json` floor) | `997 passed, 11 skipped, 8 warnings in 151.60s (0:02:31)` (420 snapshots passed) |
| `pytest-ha2026.9` row | skipped: below floor (`hacs.json` floor is 2026.11.0) |
| hassfest (`docker run … ghcr.io/home-assistant/hassfest`) | skipped: no Docker running locally; CI runs it |

`number.py` is at 100 % (120/120 statements); the coverage gate itself is still
gated off for the per-module rule until WP-B.30, but the module clears the bar
anyway. Nothing in the diff needed a snapshot regeneration beyond the new
`test_number.ambr`: the existing 420 snapshots are untouched.

## 3. Non-vacuity evidence

Six defects put back into `number.py` (production code only, one at a time, tree
hash-checked after each restore) with the test that catches it:

| defect put back in | test that fails | failing line |
|---|---|---|
| selector range read from the block's `details` (`raw.get("min"/"max"/"step")`) | `test_the_value_selector_is_unavailable_until_its_value_arrives` | `assert (0.0, 4.0, 1.0) == (0.0, 100.0, 1.0)` |
| limits widened to ±1e9 **and** the value clamped in the setter — the rewrite §3 forbids | `test_an_out_of_range_value_is_refused_and_nothing_is_sent[above-the-slider-maximum]` | `Failed: DID NOT RAISE <class 'homeassistant.exceptions.ServiceValidationError'>` |
| skip predicate replaced by `if True` (entity with a guessed range) | `test_a_slider_without_a_maximum_is_skipped_with_one_log_line` | `AssertionError: assert 'number.living_room_nameless_level' is None` |
| `error` state ignored (`return super().available`) | `test_the_error_flag_makes_the_number_unavailable[analog-rocker]` | `TimeoutError` in the availability wait |
| step taken from the maximum when the step state is missing | `test_the_value_selector_range_follows_states_arriving_after_the_value` | `assert 10.0 == 1.0` |
| value set from the command (optimistic echo) | `test_a_slider_write_sends_the_bare_value_and_waits_for_the_push` | `assert '25.0' == '22.5'` |

`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` (with `ALLOW_DIRTY=1`,
the files still uncommitted at that point) reports the same for every pair, e.g.:

```
Non-vacuous: tests/platforms/test_number.py::test_the_value_selector_placeholder_is_never_actionable fails with d1-selector-range-from-details.patch applied (1 failed, 5 warnings in 0.35s), passes without it (1 passed, 5 warnings in 0.20s).
Non-vacuous: tests/platforms/test_number.py::test_the_value_selector_range_follows_states_arriving_after_the_value fails with d5-step-from-max.patch applied (1 failed, 5 warnings in 0.36s), passes without it (1 passed, 5 warnings in 0.25s).
```

That quoted output names the test under its old name: round 1 asked for a name
that says what it asserts, so it is now `test_the_value_selector_is_unavailable_until_its_value_arrives` (§8), and the run above predates
the rename. The non-vacuity table above names it as it is now.

One vacuity was caught **before** committing: the first details-read defect read
`getattr(control.typed_details, "min", None)`, which passed the test —
`ValueSelectorDetails` exposes only `format` and `increase_only`, so the defect
touched nothing. Read from the raw `details` mapping instead, where the parity
block's `0`/`4` live, the same test fails as it should.

`tests/platforms/test_number.py` — 20 tests, 23 cases with parameterisation:
`test_the_number_inventory`,
`test_a_slider_without_a_maximum_is_skipped_with_one_log_line`,
`test_a_slider_is_unknown_until_the_miniserver_reports`,
`test_a_slider_write_sends_the_bare_value_and_waits_for_the_push`,
`test_a_pool_slider_shows_its_unit_and_defaults_its_step`,
`test_the_value_selector_is_unavailable_until_its_value_arrives`,
`test_the_value_selector_range_follows_its_states_arriving_first`,
`test_the_value_selector_range_follows_states_arriving_after_the_value`,
`test_the_value_selector_ignores_a_step_state_that_would_lock_the_entity`,
`test_the_value_selector_reports_increase_only`,
`test_an_out_of_range_value_is_refused_and_nothing_is_sent[above-the-slider-maximum|below-the-slider-minimum|above-the-rocker-maximum]`,
`test_the_analog_rocker_is_a_number_with_its_own_details_range`,
`test_the_error_flag_makes_the_number_unavailable[analog-rocker|slider]`,
`test_a_non_numeric_value_is_ignored_with_a_debug_line`,
`test_a_locked_rocker_refuses_and_sends_nothing`,
`test_a_rejected_command_raises_command_failed`, `test_every_number_entity`,
`test_each_row_reads_its_range_where_the_control_publishes_it`,
`test_the_analog_reading_passes_numbers_and_refuses_the_rest`,
`test_the_rows_write_and_name_their_modes`.

The snapshot `tests/platforms/snapshots/test_number.ambr` (12 entries: registry
entry plus state for each of the six numbers) was generated, not hand-written,
and reviewed: synthetic values only, the selector at `5.0/20.0` from its pushed
limit states, the rocker at `10.0/90.0` step 5 with unit `%`, the pool at
`10.0/40.0` unit `°C`, `increase_only: True` on the selector, and no
`suggested_display_precision` in any registry option (§5.1 explains why not).

## 4. Evidence

| statement | tag | witness |
|---|---|---|
| Type strings `Slider`, `ValueSelector`, `UpDownAnalog`, matched through `loxone_type`, never spelled in this repository | [D] via library | `aioloxone.controls.inputs.*.loxone_type`; `LC-R.5a-9` (open, with its WP-B.18 note) |
| Slider and rocker limits and step live in `details`, step defaults to 1, the command is the bare `{value}` between min and max | [D] | Structure File v17 p. 120, 128–129; `number.md` §2/§3; `Slider.typed_details`, `UpDownAnalog.typed_details`, `command_set_value` |
| The value selector's range lives in its `min`/`max`/`step` states, its details carry none, `increaseOnly` exists, and the type has no `error` state | [D] | Structure File v17 p. 135–136; `number.md` §2; `ValueSelector.decode`, `ValueSelectorDetails` fields |
| `analog_value`: a number is a reading, a non-number is no information, there is no "no value" marker | [S] via library | `controls/inputs.md` §Analog values; `analog_reading` |
| The library clamps a continuous setter when both bounds are known; this platform is refused before that point is reachable | [D] both sides | `controls/README.md` §Arguments out of range; `set_value_command` docstring; the out-of-range test's `_writes() == []` |
| `error` set means the block calls its own value invalid → unavailable | [D] field, [I] exact trigger | `number.md` §3; `LC-B.18-1` for what a block does with an out-of-range write |
| Frozen ids `<uuidAction>` for all three types | frozen | `storage-layout.md` §3; `tests/snapshots/entity_names.json` |
| Home Assistant 2026.11: `number` validates against the entity's own min/max and raises `number/out_of_range` before the entity is called; an unavailable entity drops the call; the domain has no display-precision attribute and the registry emits a precision for `sensor` only | [D] core | read in the pinned venv: `components/number/services.py:20-22` (`ServiceValidationError`, `translation_key="out_of_range"`), `components/number/entity.py` (`NumberEntity`, no precision attribute), `helpers/entity_registry.py:363-367` (`if self.domain == "sensor"`), `helpers/service.py:743` (only `e.available` entities get the call) |

**Live checks.** New `LC-B.18-1`: does a block answer an out-of-range `{value}`
with an error, clamp quietly, or accept it — asked because a *stale* limit or the
selector's placeholder can still put such a write on the wire even though Home
Assistant refuses it. `LC-R.5a-9` carries a dated note: its structure-file
observe step is where the analog rocker's type string gets settled, and only an
`UpDownAnalog` block can settle it — a slider or a value selector in the same
project says nothing about that spelling. A wrong spelling builds nothing,
silently. Both entries say so, and both say the owner's house has none of these
three blocks, so each needs a volunteer project that has one. The other question
in `number.md` §5 — whether a selector's limit states can arrive after its value
— needs no hardware: both orders are implemented and both are tested.

## 5. Decisions, deviations, owner questions

1. **Precision is not applied — a real deviation from `number.md` §2's "Unit /
   precision" row and §6's "format-aware unit and precision" bullet.** Home
   Assistant 2026.11 has no display precision for the number domain:
   `components/number/entity.py` has no `suggested_display_precision` on
   `NumberEntity` (its only "precision" is the `ceil_decimal`/`floor_decimal`
   helpers), and the entity registry emits a precision only inside
   `if self.domain == "sensor"` (`helpers/entity_registry.py:363-367`). The first
   draft set `self._attr_suggested_display_precision = found.precision` anyway —
   an assignment with no reader, i.e. a claim of behaviour that does not exist —
   so it is gone, with the reason as a comment in `__init__`.
   **§2's goal does not hold.** The sensor *does* round: `sensor.py:141` sets
   `_attr_suggested_display_precision = found.precision`. A `%.1f °C` block that
   reports `26.25` therefore shows `26.3` as a sensor and `26.25` as a number —
   the value the pool test deliberately pins — so a slider and a sensor with the
   same format can show different digits. The number cannot match the sensor
   without an attribute the number domain does not have, so this stays a
   deviation for the coordinator to settle in the spec (or accept); no spec file
   was touched here.
2. **`LC-B.18-1` instead of the ids the spec cites.** `number.md` §5 points at
   `LC-R.5a-10` and `LC-R.5a-11`, both of which already belong to other entries
   in `LIVE-CHECKS.md` (sensor/binary-sensor classification; the naming and
   model-label bundle). The new entry records the collision in its own "Naming
   note" so the next reader does not file the same question twice.
3. **Skip line at DEBUG.** §2 fixes "one log line" but not its level. DEBUG
   follows how B.17's zero-option radio and the other skip lines behave, so a
   normal INFO level is not filled with "your slider has no limits". That there is
   *exactly one* line per control is pinned by a test.
4. **An unavailable entity swallows the call.** Home Assistant does not raise when
   a service is called on an unavailable entity, so the placeholder test asserts
   silence on the wire (`_writes() == []`) — the property that matters — and says
   so in the test rather than pretending a refusal happened.
5. **The state keeps the pushed float.** A wire `25` reads as `"25.0"`: core
   renders `str(float)`, nothing collapses it to `"25"` and nothing rounds it to
   the format's decimals (§5.1). The same is true of `"26.25"` for a `%.1f`
   block, which the pool test pins deliberately: rounding *to the format* is the
   behaviour this platform does not have.
6. **The selector's placeholder falls back per component**, never as a set: after
   a `max` of 10 with no other state the entity is `0–10` step 1, and the step
   stays 1 (never 10) until the step state arrives.
7. **No new strings and no icons.** `strings/en/number.json` and
   `icons/number.json` stay `{}`: a number is its control's main entity
   (`name=None`, no `translation_key`), refusals use core's `number/out_of_range`
   and the shared `command_failed`/lock text from the foundation work, and
   `build_strings.py --check` confirms the generated files were already current.
8. **Owner question (round 1, review 1).** Should a `ValueSelector` that advertises
   `min`/`max` states also wait for those states before it becomes available? As
   built, and as `number.md` §2 literally reads, the gate is the value alone: with the
   value reported and the limit states not yet arrived the entity is available over
   0-100 step 1, so writing 50 to a block whose own maximum is 4 does reach the wire.
   The alternative gate is one predicate — `value_seen` **and** every limit state the
   control advertises present in its reported values — plus a test where the value
   arrives first and the entity stays unavailable until `max` arrives. Nothing was
   changed for this: it is a product choice about whether a selector is worth showing
   before its limits are known, and a stricter gate hides a working block longer.
   `LC-B.18-1` is the other open question and it changes documentation, not code —
   unless it shows a block that reports a value outside its own limits, in which case
   the platform's docs must narrow the claim (§3 of `number.md`).

## 6. Out-of-scope findings (no diff)

* `docs/spec/entities/number.md` §2, §5 and §6 need two coordinator edits: the
  precision wording (§5.1) and the two already-taken live-check ids (§5.2).
* Home Assistant's number domain cannot express a "`+` only" control.
  `increase_only` is there for automations to read, and nothing prevents a
  template from writing a lower value: what a `+`-only block does with one is the
  same unknown as `LC-B.18-1`. Making the UI refuse it would be a new spec
  question, not a WP-B.18 change.
* `ValueSelector` also underlies option-style blocks; the `select` side is
  WP-B.17's and untouched here. No parity exception file was needed for `number`.

## 7. Notes for dependent packages

* **C.5 (takeover)**: every number uses `<uuidAction>` with no suffix and the
  oracle records are unchanged, so taken-over numbers keep entity id, history and
  statistics. The three ids above are the ones to show in the takeover summary.
* **B.26 (unsupported controls)**: the only number-relevant skip is a
  `Slider`/`UpDownAnalog` whose details carry no min/max pair — one DEBUG line
  naming the control and its uuid. The honest page line is "set both limits in
  Loxone Config, then reload", not "this block is unsupported".
* **B.29 (diagnostics)**: a number's state carries the shared attributes every
  Loxone entity has (`uuid`, `state_uuid`, `room`, `category`, `device_type`,
  `locked`, …, each absent when unknown) plus `increase_only` on a value selector;
  nothing personal, nothing new to redact.
* **B.30 (translations)**: nothing to translate and no icon (§5.7).
* **B.19 (text)**: `number.py` calls the shared `units.words` /
  `units.classify_format` helpers directly and wraps nothing, so the text
  platform reaches for the same single parser.
