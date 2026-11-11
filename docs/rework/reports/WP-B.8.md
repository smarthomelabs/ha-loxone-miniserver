# WP-B.8 report: the cover platform

Branch `wp/B.8-cover` off `main` `b023332`, worktree
`~/github/wt/B.8/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.8/aioloxone`. Not pushed, not merged.

**Library ref.** Step 0 was green at `ee37853` at the start. Library `main` moved
to `4c2478b` (WP-A.15: CLI, anonymiser, LoxLIVE discovery) during the run; the
detached worktree was moved to it and the whole verification re-run there. A.15
does not touch `aioloxone.controls.shading`.

Prerequisites confirmed on `main`: B.5's `registry.py`, `entity.py`,
`commands.py`, `unique_ids.py`, `platform_setup.py`, the `cover.py` stub and
`tests/parity/pending/cover.txt`; A.10's `aioloxone.controls.shading`
(`Jalousie`, `Gate`, `Window`, `cover_kind`, `jalousie_open_percent`,
`jalousie_position_command`, `lamelle_command`, `gate_stop_command`,
`gate_position_command`, `window_stop_command`, `jalousie_auto_command`,
`jalousie_auto_mode`) at library `main`.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/cover.py` | `SCHEMAS` (Jalousie, Gate, Window), `LoxoneJalousieCover`, `LoxoneGateCover`, `LoxoneWindowCover` on a shared `LoxoneCover`; named helpers `device_class_of`, `whole_percent`, `motion_flags`, `has_tilt`, `has_sun_automation`, the three `*_attributes`; the flag `GATE_POSITION_VERIFIED` (`LC-R.5a-5`); the entity methods `async_enable_sun_automation`, `async_disable_sun_automation`, `async_quick_shade`; `PARALLEL_UPDATES = 1` |
| `strings/en/cover.json` (+ generated `strings.json`, `translations/en.json`) | `exceptions.gate_position_unverified`, `quick_shade_unsupported`, `sun_automation_unsupported` |
| `tests/platforms/test_cover.py`, `tests/platforms/snapshots/test_cover.ambr` | 27 tests on the fake, one `snapshot_platform` (20 snapshots) |
| `tests/fixtures/controls/B.8.json` | synthetic overlay (`00000000-…d8xx` family), described in the test module's docstring |
| `tests/parity/pending/cover.txt` | deleted: every cover record is produced |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | the delivered-rows assertion is `cover.SCHEMAS + light.SCHEMAS`; the dummy suites blank `cover.SCHEMAS` like they blank the other delivered platforms |
| `LIVE-CHECKS.md` | WP-B.8 notes on `F#34` and `LC-R.5a-5` (no new id) |
| `CHANGELOG.md`, `docs/integration.md` | Unreleased entry; the cover row of "Supported functionality" |

Commits (`git log --oneline main..`):

```
<this>  docs(report): WP-B.8 report
2c4d015 docs(cover): changelog, user docs and live-check notes
bc18aec test(cover): every cover family on the fake Miniserver, plus the snapshot
076727c refactor(cover): abstract motion on the base cover, one automation send
2484b20 feat(cover): Jalousie, Gate and Window covers
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched; **no
owner patch**.

## 2. Parity

`tests/parity/pending/cover.txt` is gone and
`test_the_integration_matches_the_frozen_identity_list` passes: all 3 `cover`
records of `tests/snapshots/entity_names.json` are produced with the frozen
unique id, entity id, `has_entity_name`, `original_name` (`None`) and
`disabled_by_default`.

| Record | Shape | Done |
|---|---|---|
| `…a301` Jalousie "Office Blind" → `cover.living_room_office_blind` | `<uuidAction>` | yes |
| `…b301` Gate "Garage Door" → `cover.hallway_garage_door` | `<uuidAction>` | yes |
| `…b401` Window "Skylight" → `cover.hallway_skylight` | `<uuidAction>` | yes |

New entity ids carry the area (owner ruling); the parity house's Jalousie has no
`details`, so it gets no device class and no tilt, as `cover.md` §5 says. The
`…a301/sun-auto` select record stays pending in `select.txt` (B.17).

## 3. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK at the start (`ee37853`) and at the end (`4c2478b` == library `main`) |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **473 passed, 11 skipped** (50 snapshots) |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 95 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py` | gate passed (44 modules); **`cover.py` 100 %** (206/206, all branches) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | up to date |
| `uv run --frozen prek run --all-files` | all hooks pass |
| HA matrix, local floor `pytest-ha202611` (2026.11.0), `PYTHONPATH=../aioloxone/src:.` | **473 passed, 11 skipped** |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| `pytest-ha2026.11b`, hassfest | not run (the beta row and Docker are CI's) |

## 4. Non-vacuity

Each run with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` on the
committed tree: the test failed with the defect and passed without it. (a)-(d)
are the four the prompt requires.

| # | Defect reintroduced in `cover.py` | Test that failed |
|---|---|---|
| a | Jalousie position not inverted (`Window.open_percent`) | `test_a_jalousie_position_and_tilt_are_inverted` |
| b | Window `stop` only while opening or closing | `test_window_stop_is_unconditional` |
| c | Gate advertises `SET_POSITION` without `GATE_POSITION_VERIFIED` | `test_a_gate_position_write_is_refused_while_lc_r5a_5_is_open` |
| d | slat command with the library's default jitter | `test_slat_commands_are_bare` |
| e | optimistic position written after `set_cover_position` | `test_a_jalousie_position_write_is_inverted_and_not_optimistic` |
| f | automation read from `mode` instead of `autoActive` | `test_jalousie_attributes` |
| g | tilt for any Jalousie with a `shadePosition` (shutter included) | `test_features_follow_the_control` |
| h | a guessed class (shutter) for an unnamed animation | `test_device_classes_come_from_the_animation` |
| i | `is_closed` defaults to closed before a report | `test_a_jalousie_is_unknown_until_reported` |
| j | sun automation sent on a non-automatic Jalousie | `test_sun_automation_is_refused_without_the_automatic` |
| k | Gate stop sends the opposite direction (`close`) | `test_gate_open_close_stop_words` |

## 5. Evidence

- [D] Structure File v17: Jalousie p. 87-90 (`position`/`shadePosition` 0 = up /
  horizontal, `up`/`down`, `targetPosition`, `autoActive`, `safetyActive`,
  `locked`, `FullUp`/`FullDown`/`stop`/`manualPosition`/`manualLamelle`/
  `auto`/`NoAuto`/`shade`, `animation` table), Gate p. 68-69 (`position` 1 = open,
  `active`, `preventOpen`/`preventClose`, `open`/`close`/`stop`), Window
  p. 141-142 (`position` 0 = closed, `direction`, `targetPosition`,
  `fullopen`/`fullclose`/`moveToPosition`/`stop`). Every segment comes from the
  library's builders.
- [O] 2026-09-10 baseline sweep: Loxone `position` 1.0 → Home Assistant 0.
- [I], behind named helpers on existing entries: Gate position write
  (`GATE_POSITION_VERIFIED`, `LC-R.5a-5`; word and base library `LC-A.10-1`);
  Gate stop (`gate_stop_command`, `F#34`); Window stop mid-travel
  (`window_stop_command`, library `LC-A.10-2`); bare slat command (owner Q1,
  library `LC-A.10-1`); animation 3/6 (`cover_kind`, library `LC-F.12-2`).
  **No new live-check id.**

## 6. Decisions, deviations and findings

Decisions taken here (each in the code docstrings):

1. **Quick shade needs slats.** `cover.md` §4 lists "the shade action" with the
   tilt features (blind animation with `shadePosition`) and the sun automation
   with `isAutomatic` + the automation state; `async_quick_shade` requires both,
   the two automation switches only the second. Refusals are translated
   `ServiceValidationError`s (`quick_shade_unsupported`,
   `sun_automation_unsupported`).
2. **Tilt open/close** are `lamelle_command(100, jitter=0)` / `(0, jitter=0)`:
   `manualLamelle/0` (horizontal) and `manualLamelle/100` (vertical). The spec
   names no separate word.
3. **Window `target_position`** is the raw 0-1 `targetPosition`, like the
   Jalousie's (§6 gives the Jalousie's scale explicitly and the Window's not);
   one attribute name, one scale.
4. **Gate position service.** With `SET_POSITION` not advertised, Home Assistant
   itself refuses `cover.set_cover_position` (`ServiceNotSupported`); the entity
   method also refuses on its own (`gate_position_unverified`), so B.28 or a
   direct call cannot bypass it.
5. **Unknown, not unavailable,** before the first report (B.5's entity); motion
   is unknown until `up`/`down`, `active` or `direction` arrived.
6. `target_position` and `current_position_loxone_style` are excluded from the
   recorder (they change with every travel step), like the shared eight.
7. **`automatic_text`** reads the library's `Jalousie.auto_text_uuid`, which the
   spec names; see the first finding.

Out-of-scope findings (not in the diff):

- **Spec vs library:** `cover.md` §6 says `automatic_text` comes "from
  `infoText` (`Jalousie.auto_text_uuid`)" [D p. 88], but the library's
  `auto_text_uuid` returns `autoInfoText`, a field-delivery state in no
  structure-file version. On a structure with only `infoText` the attribute is
  therefore absent. The spec owner should say which stream is meant; the change
  is one line in `cover.py` or in the library.
- **`LC-R.5a-5` text** names `actualPosition` and `doorState`/`positionIndicator`;
  the Gate section documents `position` (and no `actualPosition`). The added note
  says what ships; the doubt text needs a re-read.
- **Library:** `CoverKind.AWNING` still has no producer (library spec says so);
  the platform maps no class for it. `Jalousie.lamelle_command` (the method)
  still defaults to the 0.005 jitter, so a future caller who uses the method
  instead of the module-level function silently reintroduces jitter.
- `LC-A.10-1`, `LC-A.10-2` and `LC-F.12-2` live only in the library's
  live-check file; this repository cites them, it does not copy them.

Notes for dependent packages:

- **WP-B.28** registers the cover services and calls, on
  `LoxoneJalousieCover`: `async_enable_sun_automation()`,
  `async_disable_sun_automation()`, `async_quick_shade()` (no arguments; they
  raise translated `ServiceValidationError`s when unsupported and go through
  `async_send`, so the lock refusal applies).
- **WP-B.17** (sun-automation select) reads the same `Jalousie.auto_state_uuid`
  through `jalousie_auto_mode` and writes through `jalousie_auto_command`;
  `cover.has_sun_automation` is the predicate both share.
- **WP-B.13** builds no safety/lock binary sensors for a Jalousie: they are the
  cover attributes `safety_active` / `movement_locked`.
- Every platform package adds its rows to
  `tests/registry/test_registry.py::test_production_registers_the_delivered_platforms_only`
  and blanks its `SCHEMAS` in `tests/registry/dummy.install`.

**Shared-file edits** (all additive): `CHANGELOG.md` (one bullet),
`LIVE-CHECKS.md` (two notes), `docs/integration.md` (the cover row),
`strings/en/cover.json` + the generated `strings.json` / `translations/en.json`,
`tests/registry/test_registry.py` (one assertion), `tests/registry/dummy.py`
(one import name, one line). Not touched: `const.py`, `quality_scale.yaml`,
`tests/quality_scale/ownership.json`.

**BLOCKED:** nothing.

## 7. Owner live checks (after merge, house: one Gate, one Jalousie; writes only with your go at the time)

1. **`F#34`** (Gate stop) — observe `position` and `active` from the state feed;
   then start the gate opening from the Loxone app and press Stop on the HA
   cover. Pass: it halts between the end positions, `active` → 0. Fail: it
   reverses or runs on.
2. **`LC-R.5a-5`** (Gate position) — observe only now: open the gate halfway in
   the app and record `position` at closed, half and open, and which states move
   during a self-close. The HA position should read 0 / ~50 / 100. The command
   step needs `cover.GATE_POSITION_VERIFIED = True` in a follow-up first.
3. **Jalousie** (read-only first): move the blind in the app and compare the HA
   position with the blind (0 = down); tilt the slats and check
   `current_tilt_position` (100 = horizontal) — only if the block is animation 0.
   Then, with permission, `cover.set_cover_tilt_position` to the value it
   already shows and note whether the slats react (library `LC-A.10-1`, the
   repeat-equal question; the command is sent bare).
4. **Library `LC-A.10-2`** (Window stop mid-travel) — on an installation with a
   motorised window.
