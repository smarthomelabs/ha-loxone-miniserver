# WP-B.5 follow-up F1 (+ F4): options-aware planning, stale gated entities

Branch `wp/B.5-f1-options-aware-planning` off `main` `b023332`. Worktree
`~/github/wt/F1/ha-loxone-miniserver`; the library is the detached worktree
`~/github/wt/F1/aioloxone`. Library `main` moved during the run (`ee37853` →
`4c2478b`, WP-A.15). The worktree was moved to the new tip and every gate below
was re-run there. Step 0 is green at `4c2478b`. Not pushed, not merged.

Input: B.6 review (`/tmp/claude-501/r3-review/B.6-review.md`), follow-ups F1 and F4.
Specs: `foundation.md` §1.2/§1.3, `storage-layout.md` §1, `light.md` §1/§1.1,
the WP-B.25 and WP-B.26 prompts.

## 1. What changed

| File | What |
|---|---|
| `registry.py` | `ControlSchema` gains two **optional** fields: `parent_predicate(control, parent)` (structural, part of `matches`) and `wanted(control, parent, options)` (entry gate, `wanted_by`). `matches(control, parent=None)`; new `parent_of(control, structure)`; `schemas_for(..., *, parent=None)`; `unmatched_controls` is now parent-aware |
| `platform_setup.py` | new `EntryPlan` (`entities`, `unplanned`, `unmatched`; `for_platform`, `device_controls`), `plan_entry(hass, entry, structure)` (one pass: match → wanted → writable → `claim_unique_id`), `async_remove_unplanned` (the F4 sweep); `plan_entities` gains `options=`; `PlannedEntity.unique_id` / `.registry_key`; `async_setup_platform` builds from `runtime.plan` |
| `runtime.py` | `LoxoneRuntime.plan: EntryPlan` (defaults to an empty plan) |
| `entry.py` | plans once, runs the sweep, creates devices from `runtime.plan.device_controls()` |
| `light.py` | circuit rows use `parent_predicate=is_controller_part` and `wanted=wants_circuit` (option + master exclusion); `is_wanted`, `builds_circuits` and the add-entities wrapper are removed |
| `tests/platforms/test_light.py` | plan agreement on/off; the circuits on → off → on round trip through the real options flow |
| `tests/registry/test_plan.py` | new: the mechanism with the dummy rows (11 tests) |
| `tests/registry/test_registry.py` | `schemas_for` gets the parent (C2's concrete assertion is unchanged) |
| `docs/development.md` | "Adding a control type" step 4, plus a new section "Parent- and option-aware rows" (the B.7 recipe) |
| `CHANGELOG.md`, `docs/integration.md` | Unreleased entry; the circuit option's row says that turning it off removes the lights |

Commits (`git log --oneline main..`):

```
8a4d952 test(runtime): a runtime made before planning holds an empty plan
adbeb62 docs(development): parent- and option-aware rows and the entry plan
f3a0631 test(registry): one plan for devices, entities, unmatched and the sweep
3c3656a refactor(light): keep a controller's masters matched, gated by wanted
8d37426 feat(registry): plan each entry once, with parent- and option-aware rows
```

(The report commit follows.)

## 2. API change (for B.7, B.8, B.11, B.14, B.25, B.26, C.4)

**Backward compatible.** Every existing row, call and signature still works
unchanged:
- the new fields default to `None`;
- `parent` and `options` are optional;
- `async_setup_platform` keeps its signature.

- `ControlSchema(..., parent_predicate=None, wanted=None)`:
  - `parent_predicate` decides whether the row **applies**. A refused control is
    *unmatched*.
  - `wanted` decides whether **this entry** builds the entity. A refused control
    stays *matched*: it is supported and gets no B.26 sensor.
- `ControlSchema.matches(control, parent=None)` and `wanted_by(control, parent, options)`.
- `registry.parent_of(control, structure)`; `registry.schemas_for(control, schemas=None, *, parent=None)`.
- `platform_setup.plan_entities(structure, *, platform=None, schemas=None, options=None)`:
  `None` options means `{}`, so each gate answers with its own default.
- New in `platform_setup`:
  - `plan_entry(hass, entry, structure, *, schemas=None) -> EntryPlan`;
  - `EntryPlan`;
  - `async_remove_unplanned(hass, entry, plan)`;
  - `PlannedEntity.unique_id` / `.registry_key`.
- `LoxoneRuntime.plan`.

**Behaviour that moved:**
- `claim_unique_id` is now asked inside `plan_entry` (before devices exist), not
  in `async_setup_platform`. C.4 fills the same function, so its signature is
  unchanged.
- A platform must **not** filter entities in `async_setup_entry` or wrap the
  callback. `docs/development.md` now says so.

**For B.25:** after a structure change, call `plan_entry` again and assign the
result to `runtime.plan`. Add new entities through `runtime.add_entities` from
the new plan's `for_platform`.

**For B.26:** read `runtime.plan.unmatched`. It equals
`registry.unmatched_controls(structure)`.

## 3. Decisions

1. **Unmatched means "no row applies", not "nothing planned".** B.26's rule is
   "whose type has no schema", and options are the owner's choice.
   - A circuit with the option off is therefore **not** unmatched. Otherwise B.26
     would put an "unsupported control" sensor on every circuit of a house whose
     owner turned circuits off.
   - The intercom's `Switch` sub-control **is** unmatched (with the option on or
     off), because no light row applies to a sub-control of a non-controller
     (`light.md` §1, "a sub-control of any other parent is not a light").
   - This is the reading I chose for the prompt's "where the spec says so".
2. **Masters are matched but not wanted.** A controller's
   `masterValue`/`masterColor` sub-control (`light.md` §1.1) is the controller's
   own brightness and colour. That makes it a supported control that is never a
   light, so the master exclusion sits in `wanted`, not in `parent_predicate`.
   Mutation M9 pins this.
3. **The F4 sweep only judges what a row could build.** It removes:
   - an entry entity whose (domain, unique id) belongs to an `unplanned` row and
     to no planned row;
   - then a device of such a row's control, but only if no planned entity rides
     it **and** it carries no entity at all. Removal uses
     `async_update_device(remove_config_entry_id=…)`, HA's stale-devices pattern.
     In HA 2026.11 a device has exactly one owner, so this removes it.

   Entities and devices made by any other path are never touched: a B.26 sensor,
   a hub diagnostic, a window contact, another integration's entity. Tests pin
   both limits (M6, M7).
4. **The read-only rule and a refused unique id also land in `unplanned`.** So a
   control that turns read-only loses its write entity on the next reload. A
   refused id is registered to another entry, so our entry never holds it, and
   the sweep cannot touch the other entry's registration.

## 4. What B.25 keeps (not implemented here)

From the B.25 prompt, its "Deliverables" and `foundation.md` §1.3:
- **Controls that left the structure:** the uuid sweep (case-insensitive,
  "anywhere in the file", `STALE_REMOVAL_MAX_SHARE`, log instead of repair), and
  the K-17 takeover exemption. `async_remove_unplanned` judges only uuids still in
  the structure whose rows build nothing. It is a different set, and the two
  sweeps do not overlap.
- `async_remove_config_entry_device`, the structure diff and debounce,
  `stale.py`, `structure_cache.py`, and the `dynamic-devices` / `stale-devices`
  quality-scale flips.
- **Re-planning on `StructureChanged`** (call `plan_entry`, assign `runtime.plan`,
  sweep). The hook is ready; the call is B.25's.
- **The area record store** keeps the device id of a device this sweep removed.
  That is harmless: Home Assistant 2026.11 keeps a `DeletedDeviceEntry`, and
  `DeletedDeviceEntry.to_device_entry` restores the device's **id**, `area_id`,
  `name_by_user`, labels and `disabled_by` when it is recreated, so the record
  still matches. (Round 1 claimed a recreated device gets a new id; that was
  wrong, the conclusion holds.) No pruning is needed.
- **Round 2:** the sweep now acts on option-switched-off rows
  (`Unplanned.NOT_WANTED`) only. Excluded rows (masters), read-only controls and
  refused ids never remove a registry entry, so a legacy entity a takeover
  moved here for any of those reasons survives until C.3/C.4 and B.25 decide
  (see §9).
- **Open question for C.3/C.4:** should the option sweep honour the K-17 takeover
  exemption too?
  - Today the takeover carries `generate_lightcontroller_subcontrols` and
    `generate_scenes` verbatim (`storage-layout.md` §1), so a taken-over entry
    plans what it had. Nothing is lost by default.
  - If C.3 ever adopts entities whose gate is off, the order adopt → review →
    cleanup would need the same exemption here. It is noted, not built, because
    takeover is a stub on `main`.
- **Already-created empty "Front Door" devices** from a development install of
  B.6 are not removed by this sweep, because no row applies to an intercom
  `Switch`. B.6 was never released, so only development installs carry one.
  B.25's stale pass does not cover it either, since the uuid is still in the
  structure. Delete it by hand, or B.25's `async_remove_config_entry_device`
  could allow removing a device with no entity.

## 5. Verification (library `main` `4c2478b`, step 0 OK)

| Command | Result |
|---|---|
| `uv run --frozen pytest -q` | **460 passed, 11 skipped** (main: 446 passed, 11 skipped); 30 snapshots passed, unchanged |
| HA 2026.11.0 floor (`~/Library/Caches/pyloxone/pytest-ha202611`, `--path ../aioloxone` checked) | **460 passed, 11 skipped** |
| `scripts/check_coverage.py` | gate passed (44 modules). `platform_setup.py`, `registry.py`, `light.py`, `runtime.py`: 100 %; `entry.py`: 99 % |
| `ruff check .` / `ruff format --check .` | clean / 94 files formatted |
| `mypy` | no issues in 95 files |
| `build_strings.py --check` | up to date |
| `gen_entity_names.py --check` | up to date |
| `prek run --all-files` | all hooks pass |
| parity (`tests/parity/`) | green, records unchanged |
| B.6 suite (`tests/platforms/test_light.py`) | every B.6 test is unchanged and green; snapshot `test_every_light_entity` unchanged |

## 6. Non-vacuity

Each mutation was applied to production code. Columns: the mutation, then the
tests that failed (light suite, registry suite and parity run). All 10 are
killed. M2, M3, M5 and M6 were also run through
`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`, which printed
"Non-vacuous" for each.

| # | Mutation | Failed |
|---|---|---|
| M1 | `wanted` ignored in planning | 13, incl. `test_no_circuit_lights_while_the_option_is_off[absent/off]`, `test_devices_entities_and_unmatched_follow_one_plan[on/off]`, `test_a_gated_off_control_gets_no_device`, snapshot |
| M2 | circuit `parent_predicate` accepts any parent (the old leak) | 15, incl. `test_devices_entities_and_unmatched_follow_one_plan` (script-proven) |
| M3 | devices from planned + unplanned rows (the empty Intercom device) | `test_devices_entities_and_unmatched_follow_one_plan[on/off]` (script-proven), `test_a_gated_off_control_gets_no_device`, `test_a_refused_unique_id_gets_no_entity_and_no_device`, +2 |
| M4 | a not-wanted row counts as unmatched | `test_devices_entities_and_unmatched_follow_one_plan[on/off]`, `test_turning_circuits_off_removes_their_entities_on_reload`, +3 |
| M5 | no sweep on setup (F4) | `test_turning_circuits_off_removes_their_entities_on_reload` (script-proven), `test_turning_an_option_off_removes_entities_and_emptied_devices`, +1 |
| M6 | sweep removes a device another entity still rides | `test_the_sweep_keeps_a_device_that_still_carries_an_entity` (script-proven) |
| M7 | sweep removes every entry entity the plan does not build | `test_the_sweep_leaves_entities_the_registry_does_not_plan` |
| M8 | `claim_unique_id` not asked in planning | `test_a_refused_unique_id_gets_no_entity_and_no_device`, `test_commands.py::test_the_duplicate_uuid_hook_can_veto_an_entity` |
| M9 | masters refused by `parent_predicate` (so unmatched) | `test_devices_entities_and_unmatched_follow_one_plan[on/off]` |
| M10 | sweep never removes an emptied device | `test_turning_an_option_off_removes_entities_and_emptied_devices`, `test_the_sweep_keeps_a_device_that_still_carries_an_entity` |

## 7. Evidence

No new protocol claim and no new live check.
- The circuit and master rules are `light.md` §1 and §1.1 as B.6 built them.
- The option default is from `storage-layout.md` §1.
- The stale-device call is Home Assistant 2026.11's
  `DeviceRegistry.async_update_device(remove_config_entry_id=…)`. Read in the
  installed core: on the sole owner it deletes the device unless a pending move
  is armed.

## 8. Deviations and owner questions

- **Deviation.** The prompt suggested one predicate `(control, parent, options)`.
  I built two fields, because B.26 needs to tell "unsupported" apart from
  "supported but switched off". With a single predicate, every circuit of an
  option-off house would become an "unsupported control" sensor.
- **Owner question.** Confirm decision 1: an option-gated control (circuits off,
  later scenes off, B.26's own exclusions) is **not** listed as unsupported.

## 9. Round 2 (review `F1-review.md`, CHANGES 1-5)

Merged `main` `9c27a9d` (B.14 switch, B.8 cover) into the branch, with a
merge commit and no rebase. Library `main` is still `4c2478b`, and step 0 is green.

| Review item | Fix |
|---|---|
| 1. Narrow the F4 sweep (R-1, K-17) | `PlannedEntity.reason` is an `Unplanned` value: `EXCLUDED`, `NOT_WANTED`, `READ_ONLY` or `REFUSED`, defaulting to `None`. `async_remove_unplanned` acts on `NOT_WANTED` only. The masters moved out of `wanted` into a new optional field `ControlSchema.exclude(control, parent)` (`light.is_master`, which guards against a missing parent). `wanted_circuit` is now the option alone. One test per reason. |
| 2. Data-loss guards | R1: `test_the_sweep_keeps_a_device_that_still_carries_an_entity[disabled]`, which checks that the device and its disabled rider both survive. R6: `registry.is_unmatched` is now the one rule, used by both `unmatched_controls` and the plan; `test_a_control_that_is_not_visualised_is_never_unmatched` covers it. |
| 3. Platform-robust light test | Merge resolution: the plan test's device assertions are scoped to `device_controls(plan.for_platform(Platform.LIGHT))`. `test_registry` is parent-aware, with `cover + light + switch` and `matched == lights \| switches`. CHANGELOG keeps all entries. Re-running `build_strings.py` changed nothing. |
| 4. Report §4 | Corrected. HA restores a recreated device's id and area through `DeletedDeviceEntry.to_device_entry`, so no pruning is needed. |
| 5. Optional | `is_master` is guarded against `parent is None`. `claim_unique_id` documents that it runs on every re-plan, so it must be idempotent (for C.4). Tests added for R2, R4 and R8. |

**API delta in round 2** (all optional and backward compatible):
- `ControlSchema.exclude` and `ControlSchema.excludes(control, parent)`;
- `registry.is_unmatched(control, applying)`;
- `platform_setup.Unplanned` and `PlannedEntity.reason`.

Masters now count as `EXCLUDED`, not as not-wanted. This matters for B.7 and
B.26: put option gates in `wanted` and structural "never through this row" cases
in `exclude`.

**Mutations, round 2.** Each was applied to production code and run against the
light, registry and parity suites. All are killed.

| # | Mutation | Killed by |
|---|---|---|
| R1 | sweep ignores disabled entities | `test_the_sweep_keeps_a_device_that_still_carries_an_entity[disabled]` (`prove_nonvacuous.sh`: non-vacuous) |
| R2 | `- kept` dropped | `test_a_device_another_row_now_plans_is_not_swept` |
| R4 | `- planned` dropped | `test_a_key_another_row_still_plans_is_not_swept` |
| R6 | unmatched ignores `visualised` | `test_a_control_that_is_not_visualised_is_never_unmatched` (`prove_nonvacuous.sh`: non-vacuous) |
| R8 | sweep matches the unique id only | `test_the_sweep_judges_domain_and_unique_id_together` |
| S1 | sweep acts on every reason | `test_the_sweep_acts_on_switched_off_rows_only[excluded/read_only/refused]` (`prove_nonvacuous.sh`: non-vacuous) |
| S2 | the circuit rows lose `exclude` | 5 light tests and the snapshot |
| S3 | an excluded row is reported as `NOT_WANTED` | the light plan test `[on/off]` and `[excluded]` |

R3 (drop `platform == DOMAIN`) and R5 (masters checked by `uuid` only, a gap that
predates B.6) are still not pinned; the reviewer rated both low.

**Owner question, extended.** Excluded rows (masters), read-only controls and
refused ids no longer remove anything. Should B.25 or C.3/C.4 ever remove a legacy
entry for those reasons, once `takeover_review` is resolved? `foundation.md` §1.3
has no rule for it today.
