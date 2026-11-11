# WP-B.10 report: the fan platform (Ventilation)

Branch `wp/B.10-fan` off `main` `9c27a9d` (B.6 light, B.8 cover, B.14 switch
merged), worktree `~/github/wt/B.10/ha-loxone-miniserver`, library pinned to the
detached worktree `~/github/wt/B.10/aioloxone` at library `main` `4c2478b`
(step 0 green at the start and at the end). Not pushed, not merged.

Prerequisites confirmed on `main`: B.5's `registry.py`, `entity.py`,
`commands.py`, `platform_setup.py`, `unique_ids.py`, the `fan.py` stub,
`tests/parity/pending/fan.txt` and the registered option `fan_override_duration`
(`const.py`, `options_flow.py`); in the library, A.11's `controls.climate`
(`Ventilation` with `presets`, `modes`, `command_timer`, `command_preset`,
`command_automatic`, `decode`; `ventilation_speed`, `ventilation_mode_name`,
`VentilationPreset`, `VentilationTimerState`, `VENTILATION_MANUAL_PROFILE`).
Every builder the package needed ships under the name the prompt gives (N6); no
library gap, **no owner patch**.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/fan.py` | `LoxoneFanDescription`, `LoxoneVentilationFan(LoxoneEntity, FanEntity)`, one `SCHEMAS` row (`Ventilation`, primary, `translation_key` `ventilation`), named helpers `fan_percentage`, `fan_is_on`, `preset_labels`, `current_preset`, `current_mode_id`, `override_seconds`; `PARALLEL_UPDATES = 1` |
| `strings/en/fan.json`, `icons/fan.json` (+ generated `strings.json`, `translations/en.json`, `icons.json`) | translated preset `automatic`; exceptions `ventilation_mode_unknown`, `ventilation_mode_not_listed`; entity and preset icons |
| `tests/platforms/test_fan.py`, `tests/platforms/snapshots/test_fan.ambr` | 32 tests on the fake (one `snapshot_platform`, 4 snapshots) |
| `tests/fixtures/controls/B.10.json` | synthetic overlay (`…e1xx` family): two writable Ventilations (one with three modes and three v17-shaped `timerProfiles`, one with none), a read-only one, a `ClimateController` |
| `tests/parity/pending/fan.txt` | deleted: the primary id is produced, the presence id is declared |
| `tests/parity/declared_exceptions/fan.yaml` | new: the legacy fan-platform ventilation presence |
| `scripts/gen_entity_names.py`, `tests/snapshots/entity_names.json` | one rule / one record: the legacy `fan` presence record (see §2) |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | `fan` among the delivered platforms; its rows kept out of the dummy suites |
| `docs/decisions/B.10-ventilation-model.md` | the ADR (model, refusals, presets, no on/off, ClimateController, parity break) |
| `CHANGELOG.md`, `docs/integration.md` | Unreleased entry; the fan row of "Supported functionality" |
| `LIVE-CHECKS.md` | WP-B.10 bullet with exact steps in `LC-R.5a-3`; close-out notes on `F#2`, `F#3`; a `## WP-B.10 — fan` section with the integration side of `LC-A.11-6` |

Commits (`git log --oneline main..`):

```
<this>  docs(report): WP-B.10 report
4ee0459 docs(fan): decision record, changelog, user docs and live-check notes
a3a7598 test(fan): the Ventilation fan on the fake Miniserver, plus the snapshot
5c507e5 feat(fan): Ventilation as a fan on the timed-override model
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched.

## 2. Parity

*(Revised in review round 1, §10: the first round's added oracle record and
`declared_exceptions/fan.yaml` were removed.)*

| Unique id (frozen) | Domain | Entity id | State |
|---|---|---|---|
| `…ab01` (`<uuidAction>`) | fan | `fan.hallway_ventilation` | **produced**, every field matches; `pending/fan.txt` deleted |
| `…ab02` (`presence` state uuid) | binary_sensor | `binary_sensor.hallway_ventilation_presence` | still pending in `pending/binary_sensor.txt` (B.13); not built on the fan platform (tested) |

**Parity exception (report and ADR §8, not the oracle):** a very old legacy
version may have left a `fan.*` ventilation-presence entity id whose unique id is
the `presence` state uuid. `storage-layout.md` §3 says that id has no registry
data and is "a parity exception in B.10's report, not a registry move". It is
therefore **not** a record of `tests/snapshots/entity_names.json` and has no
`declared_exceptions` entry: nobody has recorded such a registry entry's name,
flags or entity id. Gated on **`LC-I.F7-2`**: if the owner's legacy registry dump
shows one, the takeover lists it as "not continued" (a move cannot change the
domain), and a declared-exception entry with the *recorded* values may follow only
after a reviewed amendment of `storage-layout.md` §3.

## 3. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK: `4c2478b` == library `main` (start and end) |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **527 passed, 11 skipped** (74 snapshots) |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 97 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py` | gate passed (44 modules); **`fan.py` 100 %** |
| `uv run --frozen python scripts/gen_entity_names.py --check` | up to date |
| `uv run --frozen prek run --all-files` | all hooks pass (exit 0) |
| floor `pytest-ha202611` (HA 2026.11.0), ref-checked `--path ../aioloxone` | **527 passed, 11 skipped** |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| `docker run … hassfest` | not run (not part of the package's verification list; CI runs it) |

## 4. Non-vacuity

Each defect was applied to the committed `fan.py`, then `tests/platforms/test_fan.py`
and `tests/parity/test_parity.py` were run whole; every listed test failed with the
defect and passed without it. Rows a-c (the three the prompt requires) were also run
through `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` (`UV_FROZEN=1`):
"Non-vacuous: … fails with … applied, passes without it". Listed in the body of
`a3a7598`.

| # | Defect reintroduced in `fan.py` | Tests that failed |
|---|---|---|
| a | presets send `setMode/<defaultMode>` | `test_a_preset_sends_the_profiles_own_timer[index-0, index-1, speed-not-changeable]`, `test_no_write_is_ever_set_mode` |
| b | presence row built on the fan platform | `test_the_fan_inventory`, `test_every_fan_entity`, `test_parity::test_the_integration_matches_the_frozen_identity_list`, `test_parity::test_the_scaffold_catches_a_produced_but_pending_id` |
| c | truthiness test skips profile index 0 | `test_the_preset_follows_the_active_timer_profile[index-0]`, `test_every_fan_entity` |
| d | literal mode id 2 | `test_a_percentage_is_a_timed_override_in_the_current_mode`, `test_the_override_lasts_the_entry_option`, `test_an_unknown_mode_refuses_the_override`, `test_an_unlisted_mode_refuses_the_override` |
| e | `TURN_ON`/`TURN_OFF` advertised | `test_speed_and_presets_only_never_turn_on_or_off`, `test_every_fan_entity` |
| f | unknown speed read as 0 | `test_everything_is_unknown_before_the_first_report`, `test_on_and_off_is_the_reported_speed[zero, zero-text]`, `test_every_fan_entity` |
| g | option ignored (literal 3600) | `test_the_override_lasts_the_entry_option` |
| h | −3 read as automatic | `test_the_preset_follows_the_active_timer_profile[someone-else]` |
| i | on/off by truthiness of the raw value | `test_on_and_off_is_the_reported_speed[zero-text, unreadable]` |
| j | unlisted mode handed to the library | `test_an_unlisted_mode_refuses_the_override` |
| k | duplicate profile labels merged | `test_every_profile_gets_a_unique_selectable_label` |

## 5. Evidence

- [D] Structure File v17 `Ventilation` p. 136-141: `details.modes` and
  `timerProfiles` shape (`name`, `useCase`, `interval`, `speed{value, enabled}`,
  `modes`, `defaultMode`; manual timers are the app's own), `speed` 0-100, `mode`
  as an id into `details.modes`, `activeTimerProfile` −1/−2/−3,
  `overwriteUntil` 0 = no timer, `setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}`
  with −1 for manual, `setTimer/0` back to automatic. All read in the cached
  `StructureFile-v17.txt`; every command word comes from the library's builders.
- [O] `F#2` (setMode does nothing — nothing here sends it) and `F#3`
  (`setTimer/3600/50/2/-1` moves speed and reverts — the model of
  `async_set_percentage`, default interval 3600).
- [I], no code relies on it: a durable stop (`LC-R.5a-3`, so no
  `TURN_ON`/`TURN_OFF`); profile selection and a non-changeable profile's speed
  (`LC-A.11-6`, library-owned; this platform passes the profile to
  `command_preset`); whether real installs hold the fan-domain presence
  (`LC-I.F7-2`).
- **No new `LC-B.10-<n>` entry**: nothing the platform does is inferred beyond
  those existing rows.

## 6. Decisions, deviations and findings

Decisions (each in `docs/decisions/B.10-ventilation-model.md` and the docstrings):

1. **Refusal reasons:** two translated keys — `ventilation_mode_unknown` (no
   reported `mode`) and `ventilation_mode_not_listed` (placeholder `mode`) —
   checked before the library would refuse with the generic
   `command_argument_invalid`.
2. **Preset labels:** the installer's names verbatim; a duplicate, empty or
   literally `automatic` name becomes `"<name> #<index>"` (`"#<index>"`), so
   every profile stays selectable. `automatic` is first and translated.
3. **`is_on`** is overridden to speed only: Home Assistant's default would call
   the fan on whenever a preset (e.g. `automatic` at 0 %) is set.
4. **Not implemented** `turn_on`/`turn_off`; Home Assistant refuses the calls with
   `ServiceNotSupported` because the features are absent (tested, also `toggle`).
5. **ClimateController/ClimateControllerUS:** nothing on the fan platform; the
   summary sensor stays B.11's; an `autoMode` select is post-1.0 (S14).
6. **Naming/icons (free per spec):** main entity, no name of its own;
   `mdi:fan`/`mdi:fan-off`, `mdi:fan-auto` for the automatic preset,
   `mdi:timer-outline` for the profiles. Not disabled by default.
7. A profile without a `defaultMode` or a speed is refused by the library's
   `command_preset` (`command_argument_invalid`); the platform does not substitute
   the current mode.

Out-of-scope findings (not in the diff):

- **`LC-R.5a-3` text:** its "Observe first" names `level`, `levelStat`,
  `boostLevelStat` — not states of a `Ventilation` block. The B.10 bullet names
  the right states; the entry's own body should be rewritten by its owner.
- **C.7 1:1 mapping test:** it builds a v5 registry from *every* snapshot record.
  The snapshot now has two records with unique id `…ab02` (legacy `fan`, new
  `binary_sensor`); C.7 must treat the `fan` one as the "not continued" legacy
  record (it is in `declared_exceptions/fan.yaml`) and not seed both into one
  legacy registry as if a house held both.
- **Declared-exception schema drift:** the WP prompt's fields (`unique_id`,
  `legacy_entity_id`, `reason`, `replacement`) differ from
  `checks.DECLARED_FIELDS` (`reason`, `evidence`, `owner`, `decision`); the file
  carries both. B.30/C.7 own the single schema.
- **Library (possible improvement):** `command_preset` could fall back to the
  current mode when it is in the profile's `modes` and the profile names no
  `defaultMode`; today it refuses. Inside `LC-A.11-6`.
- **Visibility of the revert** (`fan.md` §2) depends on B.11's
  `overwriteUntil` sensor (`sensor.md` §2.8); the B.11 branch has the
  ventilation rows in scope.

## 7. Shared-file edits (for the orchestrator's merge)

- `CHANGELOG.md` — one Unreleased bullet, inserted before the WP-B.14 switches bullet.
- `docs/integration.md` — the `fan` row of "Supported functionality".
- `LIVE-CHECKS.md` — a bullet inside `LC-R.5a-3`, one inside each of `F#2` and
  `F#3`, and a new `## WP-B.10 — fan` section appended at the end.
- `tests/registry/test_registry.py` — `fan` added in alphabetical place:
  `cover.SCHEMAS + fan.SCHEMAS + light.SCHEMAS + switch.SCHEMAS` (B.11 adds
  `sensor`, B.9 `climate`).
- `tests/registry/dummy.py` — `fan` import and `monkeypatch.setattr(fan, "SCHEMAS", ())`.
- `scripts/gen_entity_names.py` + `tests/snapshots/entity_names.json` — one rule,
  one record (regenerate after merging others' rules).
- Generated: `strings.json`, `translations/en.json`, `icons.json` (re-run
  `scripts/build_strings.py` after merging).
- **Not touched:** `const.py`, `options_flow.py`, `quality_scale.yaml`,
  `tests/parity/test_parity.py`, the `binary_sensor` pending list.

## 8. Notes for dependent packages

- **B.13:** build `…ab02` as `binary_sensor` and delete it from
  `pending/binary_sensor.txt`; the legacy `fan` record stays a declared
  exception in `fan.yaml`.
- **B.11:** the override end (`overwriteUntil`) sensor is what makes a fan speed
  write's revert visible (`fan.md` §2, §5).
- **B.15:** `ackFilterChange` is a button; the fan ignores `controlInfo`.
- **C.3/C.7:** consume `declared_exceptions/fan.yaml` for the "not continued" list.
- When `LC-R.5a-3` is answered: add `TURN_OFF` (and `TURN_ON` per `fan.md` §4's
  rule) to `_attr_supported_features` and implement the two methods; the tests
  `test_speed_and_presets_only_never_turn_on_or_off` and the snapshot change with it.

**BLOCKED:** nothing.

## 9. Owner live checks (after merge; these **write** — never run by an agent)

The full procedures are in `LIVE-CHECKS.md` (rewritten in review round 1): the
`LC-R.5a-3` entry and the `## WP-B.10 — fan` section (the integration side of
`LC-A.11-6`). Both start with a read-only baseline (`speed`, `mode`,
`activeTimerProfile`, `overwriteUntil`, `ventReason`, and the override-duration
option), switch debug logging on, and end with a restore to exactly that baseline
(the option to its recorded value, a running profile re-selected) and logging off.

1. **`LC-R.5a-3` — durable stop.** Option to 300 s; `fan.set_percentage` 0 →
   `setTimer/300/0/<baseline mode>/-1`, read back speed 0, −1, `overwriteUntil` ≈
   now+300, `ventReason` 7, and whether the unit physically stops; **wait 330 s**
   for the revert; 40 % then "Automatic" (`setTimer/0`). Only if the app has its own
   stop: use it once, record, **undo it in the app**, then "Automatic", then compare
   with the baseline. `ventReason` 4 is the wired St input and is not expected.
2. **`LC-A.11-6` — profile selection.** Flag (and never select) any profile with
   interval ≤ 0, no `defaultMode` or no `speed.value`; check `preset_modes`; select
   index 0 → `setTimer/{interval}/{speed}/{defaultMode}/0` and read back; a
   `speed.enabled: false` profile if any; restore with "Automatic" and check `speed`
   and `mode` against the baseline.

## 10. Review round 1 (2026-11-11)

The review (verdict CHANGES) was addressed with new commits on top of `a9de882`;
no history was rewritten.

| Commit | What |
|---|---|
| `20708ef` | `git merge main` (`437327f`: F1 options-aware planning, B.11 core sensors). Resolved: `docs/integration.md` keeps the fan row and B.11's sensor row; the generated JSONs re-run through `build_strings.py`; `test_registry.py` is `cover + fan + light + sensor + switch` with main's parent-aware `schemas_for` and `matched == lights \| switches \| sensors`; `dummy.py` keeps the cover/sensor blanking and adds fan. CHANGELOG auto-merged with every entry kept. The fan row uses only `ControlSchema` defaults beyond type, platform, description and class, so F1's `wanted`/`exclude`/`parent_predicate` leave it planned as before (all fan and parity tests pass on the merged tree). |
| `226d3a7` | Item 1: removed the generator rule, its `entity_names.json` record and `declared_exceptions/fan.yaml`; the fan-domain presence is a report/ADR parity exception gated on `LC-I.F7-2` (§2 above, ADR §8). CHANGELOG softened ("an old `fan.…` presence entity id, where one survives, is not continued"). |
| `74ae9c5` | Items 4-7 and the non-blocking pin: `preset_labels` reserves every installer name and grows a fallback until it is free; `override_seconds` clamps to 60 … 86 400 s (bounds moved to `const.py`, shared with the options form); incomplete profiles are **refused with a translated reason, not hidden** (`ventilation_profile_incomplete`, placeholders `profile`, `detail`) — the profile is the installer's and the app may run it, so the fan must still show it as the active preset; `PARALLEL_UPDATES == 1` pinned. |
| `8955d9c` | Items 2 and 3: `LC-R.5a-3` body rewritten as one procedure (right states, `fan.md` §4/§6, baseline before any write, logging on/off, undo for the app's stop then "Automatic" then a baseline check, option restored to its recorded value, no `ventReason` 4 expectation); the `LC-A.11-6` integration steps gain a baseline, never select a flagged profile (interval ≤ 0, no `defaultMode`, no `speed.value`), and restore `speed`/`mode`. ADR §1, §3, §5, §8 updated. |
| this | report |

**Library pin:** library `main` moved to `b5c8bbb` (WP-A.15b, anonymiser and CLI
only; no control module changed); the detached worktree was moved there and every
gate below re-run. Step 0 is green at `b5c8bbb`.

**Verification (round 1, on the merged tree):**

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK, `b5c8bbb` == library `main` |
| `uv run --frozen pytest -q` | **653 passed, 11 skipped** (180 snapshots) |
| ruff check / ruff format --check | clean (101 files) |
| mypy | no issues in 102 files |
| `build_strings.py --check`, `gen_entity_names.py --check` | up to date |
| `check_coverage.py` | gate passed (46 modules); **`fan.py` 100 %** |
| `prek run --all-files` | all hooks pass (one earlier run failed `tests/registry/test_commands.py:118`, a caplog count in a main-owned test, while the floor suite ran in parallel; re-run alone: prek green, and the module passed 3/3 times) |
| floor `pytest-ha202611` (HA 2026.11.0), ref-checked `--path ../aioloxone` | **653 passed, 11 skipped** |

**Mutations (round 1),** each applied to `fan.py`, `tests/platforms/test_fan.py` run:

| Defect | Killed by |
|---|---|
| R1 `is_on` also on when `activeTimerProfile` is reported (reviewer M1b) | `test_automatic_at_zero_percent_is_off` |
| R2 `is_on` also on when a preset is active (reviewer M11) | `test_automatic_at_zero_percent_is_off`, `test_everything_is_unknown_before_the_first_report`, `test_on_and_off_is_the_reported_speed[unreadable]`, `test_every_fan_entity` |
| R3 Home Assistant's default `is_on` with unknown kept | `test_automatic_at_zero_percent_is_off` |
| R4a the round-0 fallback (no collision loop) | `test_a_fallback_label_never_takes_an_installers_name`, `test_an_installers_name_stays_on_its_own_profile` |
| R4b collision loop without reserving installer names | `test_an_installers_name_stays_on_its_own_profile` |
| R5 no clamp | `test_the_override_lasts_the_entry_option[zero-clamped, negative-clamped, huge-clamped]` |
| R6-R8 interval / `defaultMode` / `speed.value` check removed | `test_an_incomplete_profile_is_offered_but_refused[interval / defaultMode / speed.value]` |

`PARALLEL_UPDATES = 0` (reviewer M9) is now killed by `test_the_platform_updates_serially`.

**Still open, not this package's:** the library could refuse an interval ≤ 0 in
`command_preset` itself (the integration now refuses first); `sensor.md` §2.8 makes
the override-end sensor diagnostic and disabled by default while `fan.md` §2/§7 want
the expiry visible — a spec reconciliation for the spec owner and B.11; the library's
own `LC-A.11-6` step 5 needs the same restore line. The §6 findings about the
duplicate-`…ab02` C.7 seeding and the declared-exception schema drift no longer
apply to B.10 (no fan record exists).
