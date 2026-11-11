# WP-B.5 report: control registry, generic entity, command path, parity scaffold

Branch `wp/B.5-registry-and-entity` off `main` `f413b1f`, worktree
`~/github/wt/B.5/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.5/aioloxone` at library `main` `ee37853` (step 0 green at the
start and at the end). Not pushed, not merged.

Prerequisites confirmed on `main`: B.3's `entry.py`, `runtime.py`, `devices.py`
(hub), the availability signal and `loxone_harness`; A.8's structure model,
`Restrictions`, `parse_lock` / `LockState` / `is_writable` at library `main`.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/unique_ids.py` | new: one builder per frozen shape of `storage-layout.md` §3 (`primary`, `sub_control`, `state`, `suffixed`, `mood`, `miniserver_diag`), `FROZEN_SUFFIXES` and the complete `NEW_SUFFIXES` table, both keyed by (suffix, control type), `new_id`, `UnregisteredIdError` |
| `.../registry.py` | new: `ControlSchema`, `all_schemas()`, `schemas_for()`, `unmatched_controls()` |
| `.../entity.py` | new: `LoxoneEntityDescription`, `LoxoneEntity`, `strip_device_prefix`, `device_type_of`, `LEGACY_DEVICE_TYPES` (§9), `SHARED_ATTRIBUTES` (§8) |
| `.../commands.py` | new: `async_send`, `@loxone_command`, `translate_error`, `on_unverified`, `signal_unverified` |
| `.../devices.py` | extended: `device_control`, `control_device_info`, `contact_device_info`, `claim_unique_id`, `async_setup_control_devices` (devices + the §1.4 area pass + its store), `area_store_key`, `NamedPart` |
| `.../platform_setup.py` | new: `async_setup_platform`, `plan_entities`, `device_controls`, `PlannedEntity` |
| 20 platform stubs + `energy.py`, `health.py`, `unsupported.py`, `value_links.py`, `media_diagnostics.py` | `PARALLEL_UPDATES` (0 sensor/binary_sensor/event, 1 the rest), empty `SCHEMAS`, `async_setup_entry` → `platform_setup`; `sensor.py` / `binary_sensor.py` aggregate the shared modules |
| `.../const.py` | appended block: `PLATFORMS`, `STATE_LOCKED`, the eight `ATTR_*` |
| `.../entry.py` | forwards `const.PLATFORMS`; creates the control devices before the platforms; `async_remove_entry` deletes the area record |
| `strings/en/entry.json` (+ generated `strings.json`, `translations/en.json`) | the eight command error keys |
| `quality_scale.yaml`, `tests/quality_scale/ownership.json`, `docs/quality-scale.md` | seven rules flipped; evidence for the three without a gated check |
| `tests/quality_scale/checks.py`, `test_selftest.py` | `has-entity-name` check accepts the class-attribute form (see §5 item 9) |
| `tests/registry/` | dummy schema set and the registry, entity, command and device suites |
| `tests/test_unique_ids.py` | every frozen shape against the snapshot literal and the spec tables |
| `tests/parity/` (`house.py`, `checks.py`, `conftest.py`, `test_parity.py`, `pending/*.txt`, `declared_exceptions/README.md`), `tests/snapshots/entity_names.json` | the parity scaffold |
| `tests/fixtures/controls/B.5.json`, `parity.json` | synthetic overlays (`00000000-` family) |
| `scripts/gen_entity_names.py`, `scripts/gen_parity_pending.py` | snapshot and pending-list generators |
| `tests/conftest.py`, `tests/test_runtime.py` | autouse `forward_importable_platforms`; one B.3 assertion follows the forwarded platforms |
| `docs/development.md` | "Adding a control type" with a complete example |
| `docs/decisions/B.5-unique-ids.md`, `B.5-device-model.md`, `B.5-attributes.md` | the three ADRs |
| `LIVE-CHECKS.md`, `CHANGELOG.md` | `LC-I.B5-1`; the Unreleased entry |

Commits (`git log --oneline main..`):

```
<this>  docs(report): WP-B.5 report
ad6ce53 docs: adding a control type, the three WP-B.5 decisions, LC-I.B5-1
c394248 chore(quality): flip the seven WP-B.5 rules to done
167f5d0 test(parity): frozen identity list, pending lists and the parity scaffold
630aee3 test(entity): registry, generic entity and command path on the fake Miniserver
292a7b8 feat(registry): control registry, generic entity, command path and platform stubs
```

No commit carries an AI attribution trailer or a `Signed-off-by`. No protected
file was touched; **no owner patch** under `docs/provenance/proposed-patches/`.

## 2. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` (start and end) | OK, `ee37853` == library `main` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **322 passed, 14 skipped** (skips: quality-scale checks of rules other WPs own) |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 79 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py --report` | gate passed (per-module gate still off until B.30). B.5 modules: `commands`, `devices`, `platform_setup`, `registry`, `unique_ids` 100 %, `entity` 99 % (two impossible branches), `entry` 99.46 % (B.3's partial branch); **`camera.py` 87.5 %** (§5 item 1) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | up to date (also a test) |
| `uv run --frozen prek run --all-files` | all hooks pass |
| HA matrix, local: `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611` (2026.11.0) | 322 passed, 14 skipped |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| `docker run … hassfest` | not run: Docker is not running; CI is out of budget until 1 December |

## 3. Non-vacuity evidence

Each proof ran `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` on the
committed tree: the defect made the named test fail, the clean tree passed again.
Recorded in the body of `ad6ce53`.

| # | Defect reintroduced | Test that failed |
|---|---|---|
| 1 | command path fire-and-forget (`hass.async_create_background_task`) | `tests/registry/test_commands.py::test_a_refused_command_raises_command_failed` |
| 2 | always write state | `tests/registry/test_entity.py::test_an_unchanged_value_writes_no_state` |
| 3 | ignore `jLocked` | `tests/registry/test_entity.py::test_lock_attributes_and_refused_write` |
| 4 | prefix the unique id with the serial | `tests/registry/test_entity.py::test_unique_ids_and_names` |
| 5 | build a write entity for a read-only control | `tests/registry/test_entity.py::test_a_read_only_control_gets_no_write_entity` |
| 6 | a circuit gets its own device | `tests/registry/test_devices.py::test_a_circuit_rides_the_controller_device` |
| 7 | `LoxoneCommandError` matched before `LoxoneLockedError` | `tests/registry/test_commands.py::test_error_translation_matches_the_specific_class_first[locked]` |
| 8 | `suggested_area` on the control device | `tests/registry/test_devices.py::test_device_infos_set_no_suggested_area` |
| 9 | `areas` option ignored | `tests/registry/test_devices.py::test_no_area_is_created_when_the_option_is_off` |
| 10 | no name stripping | `tests/registry/test_devices.py::test_strip_device_prefix[starts-with-the-device-name]` |
| 11 | a `NEW_SUFFIXES` row dropped | `tests/test_unique_ids.py::test_new_suffixes_are_the_complete_spec_table` |
| 12 | `/override` instead of `_override` | `tests/test_unique_ids.py::test_frozen_shape_matches_the_snapshot_literal[_override]` |
| 14 | no structure-presence check | `tests/registry/test_entity.py::test_a_control_that_left_the_structure_is_unavailable` |
| 15 | unverified result not reported | `tests/registry/test_commands.py::test_an_unconfirmed_write_is_reported_not_raised` |

Proofs 1-4 are the four the prompt requires. **Proof 13** (remove the
integration's own lock pre-check in `async_send`) is **not observable**: the
library refuses a locked or read-only control before sending
(`MiniserverClient._check_writable`) and the error maps to the same translated
key. The pre-check is defence in depth, as the prompt asks; reported, not hidden.

## 4. Evidence and live checks

- `jLocked` codes 0/1/2 and the empty string [D] v16/v17 (library SR-6.3, `F#28`
  for the attribute spellings); `restrictions` bits 1/5 [D] SF17 p. 15-16
  (library SR-6.1/SR-6.4) — decoding and the write gate are the library's
  (`parse_lock`, `is_writable`), not re-implemented.
- `Code 200` proves nothing [O] R4 §2.8: `verify=True` keeps the command's
  `VerifySpec`; `verified=False` logs at debug and signals for B.29.
- Name stripping [O] `foundation.md` §2 (`strip_device_prefix`).
- **Live check added:** `LC-I.B5-1` (read-only inspection of the house
  structure for `restrictions` bits 1/5).
- Observed on Home Assistant 2026.11 (code, `entity_registry.py`): a new
  entity's id is composed from **area + device + entity name**. Because the
  §1.4 pass places each device before its entities register, fresh entity ids
  carry the area (`switch.hallway_hall_light`); the snapshot follows it.

## 5. Deviations, decisions and owner items

1. **Camera is not forwarded in tests.** Home Assistant's `camera` component
   imports `stream`, which needs `numpy` and `av` — component requirements the
   test venv does not install, and adding a dependency is the owner's call.
   Production forwards every platform (`const.PLATFORMS`); the autouse fixture
   `forward_importable_platforms` in `tests/conftest.py` leaves `camera` out.
   Consequence: `camera.py` is 87.5 % covered, below the 95 % per-module gate
   B.30 will switch on. **Owner question:** add `numpy` and `av` (exact pins of
   Home Assistant 2026.11.0's `stream` manifest: `numpy==2.3.2`, `av==19.0.0`,
   `PyTurboJPEG==1.8.3`) to the test dependency group before B.22, or keep the
   exclusion and exempt `camera.py`.
2. **Command error keys** live in B.5's own fragment `strings/en/entry.json`,
   not `exceptions.json`, so the parallel B.4 fragments stay untouched. Two keys
   beyond the prompt's six: `command_argument_invalid` (`LoxoneArgumentError`,
   which the contract maps to `ServiceValidationError`) and
   `secured_code_required` (`command()` on an `isSecured` control without a
   code, `LoxoneUnsupportedError("secured-control")`).
3. **`Code 500` → `LL_CODE_477`.** The kit has no plain-`io` `Code 500` fault;
   any non-success code is the same `LoxoneCommandRejected`, so the test uses
   `Fault.LL_CODE_477` routed to the write.
4. **`not_connected` by patching the session.** Home Assistant skips an
   unavailable entity in a service call, and availability follows the same
   connection signal, so the fake cannot produce the library's "no open pass"
   through a service call; the test reproduces that refusal on the session
   object (ha-testing rule 4: only for an error the fake cannot produce).
5. **Snapshot seeding is kept** although CG-F12-1 is in the pin: an entity added
   after `CONNECTED` (B.25's path) seeds from `snapshot()` (tested).
6. **Lifecycle hooks:** `async_prepare_to_add_to_hass` is **not** implemented —
   no `foundation.md` rule needs work before the add. `async_entity_id_changed`
   is implemented (opt-in, nothing keyed on the entity id) and tested with an
   in-place rename.
7. **Device pass in `entry.py`.** Control devices (and areas) are created once,
   after the hub and before the platforms, so entities carry an
   identifiers-only `DeviceInfo` and can never rename the device they ride.
8. **The `areas` option key** is read as `devices.OPTION_AREAS = "areas"`
   (default on, `storage-layout.md` §1). B.4 owns the key; after B.4 merges,
   point this at B.4's `const.py` constant.
9. **Quality-scale checker fix.** `check_has_entity_name` only recognised
   `self._attr_has_entity_name = True`; the class attribute (Home Assistant's
   idiom, accepted by pylint) failed. Fixed in `tests/quality_scale/checks.py`
   with two selftest cases (B.2's file, not protected).
10. **`contact_device_info(contact, runtime, *, monitor)`**: an extra keyword
    gives the contact device its `model` (the reporting monitor's type). The
    library has no typed window-monitor contact; `NamedPart` (`uuid`, `name`) is
    the shape B.13 hands over.
11. **D13** default applied with **I-D1** as ruled 2026-11-05 (no child device);
    **D16** unanswered in README §5 → default applied (frozen shapes, no serial
    prefix). Both in their ADRs.
12. **Parity options.** The parity entry turns `generate_lightcontroller_subcontrols`
    and `generate_scenes` on (`storage-layout.md` §1 carried keys; B.4 creates
    them) — the takeover population that sees every frozen shape.

**Out-of-scope findings (not in the diff):**

- `.agents/skills/ha-integration-dev/SKILL.md` ("Controls: … `suggested_area`
  from the Loxone room") and its `reference/patterns.md` device example
  contradict `foundation.md` §1.2/§1.4 (no `suggested_area`). The skill should
  follow the spec.
- Spec gaps: the "New ids" table names no control **type** per row (B.5 took
  them from the platform inventories; the rocker uses the library's
  `UpDownDigital`, real string `LC-R.5a-9`); `sensor.md` §3 does not state the
  `TextState` sensor's unique id (B.5 used `foundation.md` §1.1's `<state uuid>`
  "TextState text" row — the `textAndIcon` uuid); names the specs leave open are
  snapshot placeholders marked in each record's `source` (`Comfort override`,
  `Position`, `Lock`).
- `docs/integration.md` gets no section from B.5 (no user-facing platform yet);
  the area behaviour belongs to B.4's options text and C.9.

**BLOCKED:** nothing.

**Owner live-check steps:** `LC-I.B5-1` — read-only: count the controls in the
house structure whose `restrictions` value has bit 1 or 5 set (types and counts
only, nothing else enters the repo). No command is sent.

## 6. Notes for dependent packages

**Public names** platform WPs use:

- `registry`: `ControlSchema(control_types, platform, description, entity_cls,
  predicate=None, sub_controls=False)`, `all_schemas()`, `schemas_for()`,
  `unmatched_controls(structure)` (B.26).
- `entity`: `LoxoneEntityDescription(state_keys, unique_id_fn, value_fn,
  available_fn, attrs_fn, writes, primary, device_type)`; `LoxoneEntity(entry,
  control, description, *, device_control)` with `values`, `described_value`,
  `lock_state`, `control`, `runtime`, `entry`; `strip_device_prefix`,
  `device_type_of`, `LEGACY_DEVICE_TYPES`, `SHARED_ATTRIBUTES`. Pattern: one
  description class per platform inheriting `LoxoneEntityDescription` and Home
  Assistant's description, and `entity_description: <that class>` on the entity.
- `commands`: `async_send(entity, command, *, secured_code=None, verify=True)`,
  `@loxone_command`, `translate_error`, `signal_unverified(entry_id)` (B.29
  connects; payload `entity, command, result`), `CommandErrorKey`.
- `unique_ids`: the builders above; `HubDiagnostic`; `new_id(owner, suffix,
  control_type, **fields)` (B.29's frozen health-key set is still its own to
  fix, `sensor.md` §8.1).
- `devices`: `device_control`, `control_device_info`, `contact_device_info`,
  `claim_unique_id` (C.4), `async_setup_control_devices` (B.25 re-runs it on a
  structure change), `area_store_key`.
- `platform_setup`: `async_setup_platform`, `plan_entities`, `device_controls`;
  `runtime.add_entities[platform]` holds every forwarded platform's callback.
- `const`: `PLATFORMS`, `STATE_LOCKED`, `ATTR_*`.

**Pending file sizes** (42 records): `binary_sensor` 6, `button` 4,
`climate` 1, `cover` 1, `energy` 2, `event` 1, `light` 5, `scene` 2,
`select` 2, `sensor` 14, `switch` 4. The `-lock` window-contact record exists
only after a lock bit was pushed (B.13 pushes one in its parity setup); mood
scenes need the mood list the parity fake already serves.

**Shared-file edits for the B.4 merge:** `const.py` (one appended block at the
end), `strings/en/entry.json` (B.5's fragment) plus the generated
`strings.json` / `translations/en.json` (re-run `scripts/build_strings.py` after
merging), `tests/conftest.py` (autouse `forward_importable_platforms`, two
imports), `tests/test_runtime.py` (one assertion), `entry.py`,
`quality_scale.yaml` (seven lines), `tests/quality_scale/ownership.json` (three
rows), `docs/quality-scale.md` (one list), `docs/development.md` (one new
section), `CHANGELOG.md`, `LIVE-CHECKS.md` (appended).

**B.25:** add `async_structure_updated` to `entity.py`; the entity already
re-checks presence on `StructureChanged` and writes when it flips.
