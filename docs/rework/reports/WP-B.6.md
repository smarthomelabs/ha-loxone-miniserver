# WP-B.6 report: the light platform

Branch `wp/B.6-light` off `main` `c6db0e3`, worktree
`~/github/wt/B.6/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.6/aioloxone` at library `main` `ee37853` (step 0 green at the
start and at the end). Not pushed, not merged.

Prerequisites confirmed on `main`: B.5's `registry.py`, `entity.py`,
`commands.py`, `unique_ids.py`, `devices.py`, `platform_setup.py`, the `light.py`
stub and the parity scaffold with `tests/parity/pending/light.txt`; A.9's
`aioloxone.controls.lighting` (`LightControllerV2`, `Dimmer`, `EIBDimmer`,
`ColorPickerV2`, `LightsceneRGB`, `PickerType`, `lcv2_is_on`,
`lcv2_plain_turn_on_command`, `parse_mood_list`, `percent_to_position`,
`position_to_percent`, `color_temp_range`, `plan_turn_on`, `plan_temp_turn_on`)
at library `main`.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/light.py` | `SCHEMAS` (controller; standalone Dimmer/EIBDimmer; Dimmer/EIBDimmer, ColorPickerV2 and Switch circuits; LightsceneRGB), one class per family on `LoxoneEntity` (`LoxoneControllerLight`, `LoxoneDimmerLight`, `LoxonePickerLight`, `LoxoneSwitchCircuitLight`, `LoxoneLightsceneLight`), named helpers for every scale and [I] rule, the circuit gate on the add-entities callback, `PARALLEL_UPDATES = 1` |
| `strings/en/light.json` (+ generated `strings.json`, `translations/en.json`) | `exceptions.effect_unknown` |
| `tests/platforms/test_light.py`, `tests/platforms/snapshots/test_light.ambr` | 40 tests on the fake, one `snapshot_platform` (30 snapshots) |
| `tests/fixtures/controls/B.6.json` | synthetic overlay (`00000000-…c0xx` family): three controllers (with master, masterless, master-only), every circuit type, a lightscene, a lockable and a read-only dimmer, an intercom with a `Switch` sub-control |
| `tests/parity/pending/light.txt` | deleted: every light record is produced |
| `tests/parity/test_parity.py`, `tests/registry/test_registry.py`, `tests/test_runtime.py` | three assertions that only held while no platform had rows, restated for delivered platforms (all-pending → "a module with empty `SCHEMAS` keeps its records pending"; "no rows" → "the rows are `light`'s"; "one device" → "one hub") |
| `docs/decisions/B.6-lcv2-effects.md` | the effect-list decision |
| `LIVE-CHECKS.md` | WP-B.6 notes on `F#13`, `F#22`, `F#29`, `F#30`, `LC-I.F8-1`, `LC-I.F8-2` (status unchanged, no new id) |
| `CHANGELOG.md`, `docs/integration.md` | Unreleased entry; the light row of "Supported functionality" |

Commits (`git log --oneline main..`):

```
<this>  docs(report): WP-B.6 report
6b936fa docs(light): effects decision, changelog, user docs and live-check notes
bea10fa test(light): every light family on the fake Miniserver, plus the snapshot
4a11e44 feat(light): translated refusal for an effect the controller does not list
621c3a0 feat(light): controller, dimmer, picker, switch-circuit and lightscene lights
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched; **no
owner patch**.

## 2. Parity

`tests/parity/pending/light.txt` is gone and
`test_the_integration_matches_the_frozen_identity_list` passes: all 7 `light`
records of `tests/snapshots/entity_names.json` are produced with the frozen
unique id, entity id, `has_entity_name`, `original_name` and
`disabled_by_default`.

| Record | Shape | Done |
|---|---|---|
| `…2001` standalone Dimmer, `name None` | `<uuidAction>` | yes |
| `…a201` LightsceneRGB, `name None` | `<uuidAction>` | yes |
| `…ac01` LightControllerV2, `name None` | `<uuidAction>` | yes |
| `…ac01/AI1` Dimmer circuit "Downlight" | `<sub-control uuidAction>`, controller's device | yes |
| `…ac01/AI2` Switch circuit "Island" | same | yes |
| `…ac01/AI3` ColorPickerV2 circuit "Colour" | same | yes |
| `…ac01/AI4` EIBDimmer circuit "Pantry Dimmer" | same | yes |

**Disabled flag — the prompt and the snapshot disagree.** The prompt says the
circuit records "carry `disabled: true`"; the snapshot carries
`disabled_by_default: false` for all four. `light.md` §1 defines "disabled by
default" as *the option that creates them is off for new entries*, and the
option's own text is "Create a light for every circuit". So circuits are
**not created** while `generate_lightcontroller_subcontrols` is off or absent,
and are created **enabled** when it is on (the parity entry's takeover
population) — which is exactly what the snapshot says.

## 3. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` (start and end) | OK, `ee37853` == library `main` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **445 passed, 11 skipped** |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 94 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py` | gate passed (44 modules); **`light.py` 100 %** (283/283 statements, all branches) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | up to date |
| `uv run --frozen prek run --all-files` | all hooks pass |
| HA matrix, local floor `pytest-ha202611` (2026.11.0) | 444 passed, 11 skipped, **1 failed: `tests/test_runtime.py::test_runtime_data_is_the_typed_runtime`** — environmental and pre-existing on `main` since `cc8d92a`: that venv has no `numpy` / `PyTurboJPEG`, so `camera` is not forwarded there. Every light test passes on it. Owner: install the two camera test pins into `venv-ha202611`. |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| `docker run … hassfest` | not run: Docker is not running |

## 4. Non-vacuity

Each run with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` on the
committed tree: the test failed with the defect and passed without it. Listed
in the body of `6b936fa`. (a)-(d) are the four the prompt requires.

| # | Defect reintroduced in `light.py` | Test that failed |
|---|---|---|
| a | plain turn-on sends `changeTo/99` | `test_a_plain_turn_on_plays_the_library_plan` |
| b | `master or 0` for a masterless controller | `test_a_masterless_controller_without_reports_is_unknown_not_off` |
| c | HA→Loxone rescale without `min`/`max` | `test_a_dimmer_writes_and_reads_on_its_own_span` |
| d | optimistic state after a command | `test_a_dimmer_writes_and_reads_on_its_own_span` |
| e | circuits built with the option off | `test_no_circuit_lights_while_the_option_is_off` |
| f | master sub-controls built as circuits | `test_circuits_follow_the_entry_option` |
| g | off moods in the effect list | `test_moods_are_the_effects` |
| h | a level at `min` reads brightness 0 | `test_a_dimmer_writes_and_reads_on_its_own_span` |
| i | default Kelvin range instead of `TWMin`/`TWMax` | `test_picker_kelvin_is_clamped_into_its_range` |
| j | a dark picker re-sends brightness 0 | `test_a_dark_tunable_white_turns_on_bright_at_its_last_kelvin` |
| k | an unnamed picker type built as Rgb | `test_picker_colour_modes_per_picker_type` |
| l | no `light_controller` on a circuit | `test_a_dimmer_writes_and_reads_on_its_own_span` |
| m | `BRIGHTNESS` opened without `LC-I.F8-1` | `test_controller_brightness_waits_for_lc_i_f8_1` |

## 5. Evidence

- [D] Structure File v17: `changeTo/{id}` and `changeTo/0` (p. 97), `plus`
  (p. 98), Dimmer `{pos}`/`on`/`off` (p. 60), ColorPickerV2 `hsv()`/`temp()`,
  `pickerType`, `TWMin`/`TWMax` (p. 54-56), LightsceneRGB `on`/`off` (p. 99) —
  every segment comes from the library's builders.
- [O] the 2026-09-10 baseline sweep: 128 on a 50-100 circuit → 75, steps 1-2
  never off (`dimmer_position`, `dimmer_brightness`).
- [I], behind named helpers, each on an existing entry: off/all-on tokens and
  the plain turn-on (`F#29`, library `lcv2_*`); controller brightness
  (`CONTROLLER_BRIGHTNESS_VERIFIED`, `LC-I.F8-1`); effect order (`LC-I.F8-2`);
  picker integer types (`picker_color_modes`, `F#13`); TunableWhite turn-on
  and Kelvin span (`F#30`); lightscene on/off from `color` then `activeScene`
  (`lightscene_is_on`, `F#22` / `LC-R.5a-6`). **No new live-check id.**

## 6. Deviations, decisions and findings

Decisions taken here (each in the code docstrings; the effects one in its ADR):

1. **Effects** (`docs/decisions/B.6-lcv2-effects.md`): non-off moods only,
   names verbatim in list order, one entry per name; an unknown or off name is
   refused with `effect_unknown` before sending.
2. **Circuit gate** on the add-entities callback (`is_wanted`): `platform_setup`
   has no per-entry hook and the machinery is not a platform package's to edit.
   The wrapper is also what `runtime.add_entities[light]` holds, so B.25's late
   adds pass the same gate. **Suggestion for the machinery owner:** an
   entry-aware predicate on `ControlSchema` (B.7's `generate_scenes` needs the
   same).
3. **Rounding:** the library rescales without rounding ("the consumer's
   concern"); the integration rounds dimmer positions and picker percentages to
   whole numbers, floored at 1 for a non-zero request — the [O] sweep's 128 →
   75.
4. **At-min read:** a position at `min` is *on* with brightness 1 (light.md §2,
   prompt), although the library's `position_to_percent` calls it 0 %
   (library `LC-G.14-1`).
5. **Dark picker turn-on** (corrected in round 2, C1): the picker remembers the
   last level above 0 the Miniserver reported; a plain turn-on of a dark picker
   sends that level, and 100 % only when it was never reported lit since setup
   (F#30's pass text). It never re-sends 0; N7 still holds for an explicit 0.
6. **Unnamed picker type** (integer, unknown string): brightness only, until
   `F#13` names the mapping.
7. **Unknown, not unavailable,** before the first value (B.5's entity, light.md
   §9 and the prompt); light.md §2's "unavailable" sentence contradicts §9.
8. Commands carry no `VerifySpec` (the library builders return segments only),
   so results are honestly `verified=None`.

Out-of-scope findings (not in the diff):

- **Library:** `CIRCUIT_LEVEL_STATES` / `LightControllerV2.circuit_controls`
  leave `EIBDimmer` out, so an EIB circuit's level never counts for the
  controller's on/off (light.md §1 lists it as a circuit). Not worked around
  (AGENTS.md rule 3).
- **Library:** `color_temp_range` does not apply light.md §4's per-end
  validity (zero/negative → default) nor the min ≥ max rejection; a malformed
  structure would hand Home Assistant an invalid Kelvin range.
- **Spec vs library:** light.md §3's degenerate span ("fully bright at or above
  the value") differs from the library's pass-through; the library was
  followed.
- **`F#30` text** says the TunableWhite plain turn-on sends `setBrightness`;
  the library's `plan_temp_turn_on` (which the prompt names) sends `temp()`.
  The note added to `F#30` says what ships.
- **`F#22` doubt text** still describes the legacy channel shape; the added
  note says what ships.

Notes for dependent packages: B.7 (scenes) reads moods with `parse_mood_list`
like the controller does; every platform package adds its module to
`tests/registry/test_registry.py::test_production_registers_the_delivered_platforms_only`.

**BLOCKED:** nothing.

## 7. Owner live checks (after merge, not blocking; circuit option on for the picker steps)

1. **`F#29`** — read-only first, on one controller **with** a master and one
   **without**: watch `activeMoods` while (a) choosing a mood in the app, (b)
   switching the controller off, (c) changing one circuit, (d) moving the
   master; the HA light must match the lamps. Then a plain `light.turn_on`
   on each: expect `changeTo/777` when the mood list holds 777.
2. **`F#30`** — set an RGB picker circuit to `color_temp_kelvin: 2200` and read
   `color` back (`temp(<b>,2200)` passes). TunableWhite half: wherever one exists.
3. **`LC-I.F8-1`** — observe only: move the master in the app and note whether
   every lit circuit follows. The command step needs the flag flipped in a
   follow-up.
4. **`LC-I.F8-2`** — mix two moods in the app and note the `activeMoods` order.
5. **`F#13`**, **`F#22`** — on an installation with integer picker types / a
   configured LightsceneRGB.

## Round 2 (review `B.6-review.md`, verdict CHANGES)

Branch tip after round 2: see `git log --oneline -1`. Library still `ee37853`
(step 0 OK).

### Commits

```
d11c000 fix(light): a dark picker turns on at its previous reported level
64a797c test(registry): pin the light-typed controls the production rows match
<this>  docs(report): WP-B.6 round 2
```

### Findings

| # | Status | What changed |
|---|---|---|
| C1 dark picker at 100 % | fixed | `LoxonePickerLight._apply` (over the `LoxoneEntity` value hook) remembers `_last_lit`, the last reported level above 0; `turn_on_command` carries it, 100 only when never reported lit. Docstring, the `F#30` note in `LIVE-CHECKS.md` and decision 5 above now say this. Tests: `test_a_dark_tunable_white_turns_on_at_its_previous_level` (cold → `temp(100,4000)`; `temp(60,3000)` → `temp(0,3000)` → `temp(60,3000)`) and `test_a_dark_rgb_picker_turns_on_at_its_previous_level` (`hsv(120,50,0)` never lit → `hsv(120,50,100)`; `hsv(120,50,80)` → `hsv(120,50,0)` → `hsv(120,50,80)`). |
| C2 tautological assertion | fixed | `test_production_registers_the_delivered_platforms_only` keeps `all_schemas() == light.SCHEMAS` and now names the matched set literally (`DIMMER`, `KITCHEN`, `DOWNLIGHT`, `KITCHEN_CIRCUIT`, `SPOT`) and checks none of them is unmatched. |
| C3 surviving M13 | fixed | `test_picker_turn_on_is_one_command` adds `turn_on(hs_color=(240,100))` on a picker at `hsv(120,50,80)` → `hsv(240,100,80)`. |
| F1-F4 | not done here | scheduled separately by the coordinator (machinery gate, library `EIBDimmer` / `color_temp_range`, spec and live-check texts, orphaned circuits). |

### Verification (round 2)

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK, `ee37853` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **446 passed, 11 skipped** (30 snapshots unchanged) |
| `ruff check` / `ruff format --check` | clean |
| `mypy` | no issues in 94 files |
| `build_strings.py --check`, `gen_entity_names.py --check` | up to date |
| `check_coverage.py` | gate passed (44 modules); `light.py` 100 % (288/288) |
| `prek run --all-files` | all hooks pass |
| floor `pytest-ha202611` (2026.11.0, camera dependencies now installed) | **446 passed, 11 skipped** — round 1's camera failure is gone |
| hassfest | not run (Docker down) |

### Non-vacuity (round 2)

Each with `prove_nonvacuous.sh` on the committed tree: failed with the defect,
passed without it.

| Mutation | Test that failed |
|---|---|
| plain turn-on uses the current level only (round 1's behaviour) | `test_a_dark_tunable_white_turns_on_at_its_previous_level`, `test_a_dark_rgb_picker_turns_on_at_its_previous_level` |
| `_apply` does not record the lit level | the same two |
| M13: an hs turn-on with `brightness_pct=None` | `test_picker_turn_on_is_one_command` |
| the circuit row's predicate always true (top-level switches matched) | `tests/registry/test_registry.py::test_production_registers_the_delivered_platforms_only` |

Nothing is BLOCKED; no owner patch.
