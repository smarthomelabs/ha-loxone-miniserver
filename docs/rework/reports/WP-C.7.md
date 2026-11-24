# WP-C.7 run report — takeover end-to-end suite

Branch `wp/C.7-takeover-e2e`, worktree `~/github/wt/C.7/ha-loxone-miniserver`,
based on `52e12ed` (WP-B.30 merged). Home Assistant is the pinned **2026.11.0**,
library `aioloxone==0.0.1` editable from `../aioloxone` at `a6c021f`
(`scripts/check-aioloxone-ref.sh`: OK). Nothing was pushed, merged or tagged;
no issue or PR was opened or commented on; the owner's Miniserver and Home
Assistant were never contacted (rule 1); every `uv` command ran `--frozen`;
no commit carries an AI trailer (rule 11). Clean room: only `docs/spec/`,
the frozen oracle, `entity_contract.json`, `not_continued.yaml`, the C.1
fixtures and C.3–C.6 tests were read — no legacy package was opened.

## 1. Deliverables and commits

| Commit | Content |
|---|---|
| `ed68af6` | `tests/takeover/test_e2e.py` — R8 §6 items 1, 3, 4, 5, 8, 9 as full journeys (18 tests), coverage table in the module docstring |
| `ca4e901` + `8199f0c` | `tests/takeover/test_e2e_statistics.py` — item 2 with the real recorder; validator channel added in `8199f0c` |
| `6ab1076` + `8199f0c` | `tests/takeover/test_mapping.py` — item 7, the 1:1 mapping over every frozen identity record |
| `44671f9` | `scripts/takeover_dry_run.py` + `docs/release/takeover-dry-run.md` (folder created) + `docs/decisions/C.7-not-continued.md` + CHANGELOG line |

`tests/snapshots/entity_names.json` and `unique_ids.py` were not touched.
`uv.lock` stayed clean throughout (all commands `--frozen`).

## 2. R8 §6 coverage

The item-by-item map lives in `tests/takeover/test_e2e.py`'s module docstring
(§6 item → test; C.1–C.6 tests that already prove an item are named there and
not duplicated). New in this package:

| §6 item | New test |
|---|---|
| 1 per variant, second boot | `test_end_to_end_per_variant` — all six parameterisations (`upstream_v4`, `legacy_v5`, `two_miniservers`, each plain and `customise`d); every snapshot field compared byte-for-byte through C.3's allowlist; user-disabled stays `user`, entry-derived disability becomes `None`; carried options exactly the §1 table; dropped ones named in the review; no legacy-domain issue; a reload that moves nothing, rewrites no snapshot and opens no issue |
| 2 statistics | `test_statistics_imported_before_the_takeover_answer_under_the_same_ids` — `async_import_statistics` for two taken-over sensors **before** the takeover, real in-memory recorder; after it the same ids answer with the same rows, and core's own `validate_statistics` names neither entity |
| 3 crash / flow twice | `test_a_crash_after_n_moves_completes_on_the_next_boot` (N ∈ {1, half, all-1}); `test_the_takeover_flow_run_twice_for_one_serial_aborts_already_configured` (snapshot and registry byte-identical after the refused second run) |
| 4 collisions | `test_a_fresh_entry_created_first_loses_its_duplicate_entities`, `test_a_fresh_device_collision_keeps_the_taken_over_device` (area, `name_by_user`, labels stay on the winner) |
| 5 guards | `test_a_loaded_legacy_entry_blocks_the_adoption`; "legacy code uninstalled" is every other test here (they boot without the stub) plus C.4's `test_no_rollback_card_without_the_legacy_code` |
| 6+9 combined round | `test_takeover_rollback_takeover_again_leaves_no_shim_leaks` — take over, roll back, take over again: aliases exactly once, one listener set, legacy-domain service names gone (minus the stub's own registration) |
| 8 scanner | `test_the_review_names_the_legacy_yaml_set_after_every_takeover` — C.5's YAML set over every fixture variant, placeholder text asserted |
| 7 mapping | `test_mapping.py::test_every_frozen_record_continues_exactly_once` — legacy storage **built from the oracle**: all **143** records + 2 fabricated §3a records (145 seeded), parity-house devices, the fake serving that house; every record continues under its own id or is reported; the report equals `not_continued.yaml` + the two fabrications **exactly**; the B.30 contract claims read back from the moved records (D/O reject, I warn) |

## 3. The not-continued list (frozen allowlist)

`docs/decisions/C.7-not-continued.md` records it with its why. The suite
demands the review's `not_continued` equals exactly:

- the **twelve** uuids of `tests/parity/not_continued.yaml` — the never-pushed
  energy registers (`…f153`–`…f156` `EnergyManager`, `…f128`–`…f12b`
  `EnergyManager2`, `…f139`/`…f13a` `PowerUnit`, `…f148`/`…f149` `Wallbox2`);
  the Structure File v17 state lists (pp. 60, 61, 143, 41) name no meter
  register behind them, so the legacy sensor could never receive a value
  (removals, not exceptions — owner decision Q2);
- `switch.hallway_old_intercom_mute` (`…b501/mute`): the V1 intercom builds no
  output/mute row — `no_plan_row`;
- `sensor.hallway_display_text_legacy_copy` (`…b201`): the legacy `TextInput`
  sensor duplicate of the uuid we serve as `text` — `text_sensor_duplicate`.

Nothing else, and every reported record stays a registry record (the takeover
never deletes what it cannot serve).

## 4. Non-vacuity proofs (reintroduce → fail → revert → pass)

Every proof run with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`
or the equivalent apply/run/revert cycle; each defect was run **at least
three times** because one of the four initially showed intermittent
behaviour; all four are now deterministic (results below are from repeated
runs on the final code).

### Defect A — a wrong unit row (card: tests 2 and 7 must fail)

```diff
--- a/custom_components/loxone_miniserver/units.py
+++ b/custom_components/loxone_miniserver/units.py
@@ -79,7 +79,7 @@ class UnitRow:
 UNITS: Final[dict[str, UnitRow]] = {
-    "°c": UnitRow("°C", SensorDeviceClass.TEMPERATURE),
+    "°c": UnitRow("%", None),
```

Fails, every time:

- **§6 item 7** `tests/takeover/test_mapping.py::test_every_frozen_record_continues_exactly_once[False]`:
  `sensor 00000000-0000-0000-0000-0000000000003001: unit_of_measurement is '%', the contract claims '°C'`
- **§6 item 2** `test_e2e_statistics.py::test_statistics_imported_before_the_takeover_answer_under_the_same_ids[legacy_v5-False]`,
  through the recorder's own validator:
  `assert {'sensor.livi…StatisticUnitVerificationIssue…} == {}` —
  "a °C sensor now says something else and the recorder refuses its history"
  is core's issue, caught because `_metadata()` states the **oracle** unit
  instead of reading it from the registry (deriving it from the registry
  passed on the defect — the vacuous version was found and fixed in `8199f0c`).

Reverted; both pass again.

### Defect B — skip one entity in the adoption (card: test 7 names the uid)

```diff
--- a/custom_components/loxone_miniserver/takeover/adopt.py
+++ b/custom_components/loxone_miniserver/takeover/adopt.py
@@ _move_entity
+    if record.unique_id == "00000000-0000-0000-0000-00000000f153":
+        return None  # injected: adoption forgets this entity
```

Fails, every time: `test_every_frozen_record_continues_exactly_once[False]`
with the unique id named —

`AssertionError: unique id 00000000-0000-0000-0000-00000000f153 (sensor.hallway_old_energy_manager_actual) has no registry record after the takeover`

(A **served** uid like `…ad01/on` self-heals — the platform re-claims it as a
fresh entity — so the proof deliberately skips an unserved one: a skipped
served uid is the vacuous variant, tried first.) Reverted; passes again.

### Defect C — a second boot may re-run the takeover / rewrite the snapshot (card: tests 1 and 12 fail)

```diff
--- a/custom_components/loxone_miniserver/takeover/adopt.py
@@ async_adopt_if_needed
-    if record is None or record.get(TAKEOVER_KEY_PHASE) in GATE_CLOSED_PHASES:
+    if record is None:
--- a/custom_components/loxone_miniserver/takeover/store.py
@@ async_write_snapshot_once
-    if await store.async_load() is not None:
-        return False
     await store.async_save(records)
```

Fails, every time (8 tests): all six
`test_end_to_end_per_variant` cases — the second boot rewrites the snapshot
("…snapshot was rewritten on a second boot"), re-stamps `adopted_at`
(`'…35.755745+00:00' != '…35.851619+00:00'`) and recomputes `not_continued`
(`assert [] == ['switch.intercom_mute: no_plan_row']`) — plus
`test_rollback.py::test_takeover_finish` (test 12: "end_takeover leaves
behind: …legacy alias/services") and `test_takeover_second_boot`. Reverted;
passes again.

## 5. Verification (real output, final state)

All commands from the worktree root; the takeover subset and the floor row
re-run after the last test change.

| Command | Last line |
|---|---|
| `uv sync --frozen` | `Checked 135 packages in 3ms` |
| `uv run --frozen pytest -q` | `2018 passed, 4 skipped, 7 warnings in 327.47s (0:05:27)` |
| `uv run --frozen pytest -q tests/takeover -p no:randomly` | `428 passed, 5 warnings in 52.68s` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `188 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 189 source files` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` |
| `uv run --frozen prek run --all-files` | `pytest (fast subset, no network)…Passed` (all 18 hooks Passed) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/wt/C.7/aioloxone at a6c021f… == …/aioloxone@main` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `2018 passed, 4 skipped, 8 warnings in 334.44s (0:05:34)` (three runs; the number is the run that shared no window with a defect patch) |

Runtime: the fast suite is 5.5 min locally and on the 2026.11 floor; the
takeover directory alone runs in 53 s; the dry-run rehearsal takes ~5 s.

## 6. Dry-run script — smoke (synthetic inputs only)

`uv run --frozen python scripts/takeover_dry_run.py --storage-dir <copy of
tests/fixtures/takeover/legacy_v5>/.storage --structure-file
tests/fixtures/LoxAPP3.json --i-made-a-copy` ends:

```
entry state: ConfigEntryState.LOADED
devices continued: 12  entities continued: 19
options carried:   {'generate_lightcontroller_subcontrols': False, 'generate_scenes': True, 'alarm_code_format': 'text'}
dropped options:   none
phase:             done
not_moved (0):
collisions (0):
not_continued (8):
  - binary_sensor.office_window: no_plan_row
  …
  - switch.intercom_mute: no_plan_row
review findings:
none
legacy host (masked): …alid  serial (masked): …0001
nothing outside the temp directory was written; the copy above is the rehearsal result
```

Without `--i-made-a-copy` it refuses (`error: --i-made-a-copy is required`),
and the input directory is byte-identical after a run. It was never run
against the owner's storage — that is C.10, the owner's call (out of scope).

## 7. Deviations from the card, and follow-ups

- **"110 records"**: the card counted the oracle before B.5/B.12/B.13 grew
  it; the file holds **143** records and the mapping seeds all of them (+2
  fabrications = 145). The card's count is stale, the file is the contract.
- **`entity_category`** is not re-read after enabling ships-disabled records
  in the mapping test (B.30's `test_entity_contract` reads exactly that on
  the fresh install of the same house); the deviation is named in the test
  module docstring.
- **Statistics pair**: the card asked for "a Meter energy sensor and a
  temperature sensor"; the C.3 fixture house serves no Meter row, so the
  test uses the two taken-over °C measurement sensors
  (`sensor.living_room_temperature`, `sensor.living_room_outdoor_temperature`).
  The channel under test — imported ids and rows survive, the validator
  stays quiet — is the one the card named; a follow-up can add a Meter row to
  the house when the plan table grows one.
- **Non-vacuity A** surfaces through the contract-claim loop and the
  recorder validator; `test_end_to_end_per_variant` is deliberately not
  unit-sensitive (carrying a record is unit-independent), so the card's
  "test 2" maps to §6 item 2 (statistics), not to the per-variant test.
- **Defect B** skips an *unserved* uid — a skipped *served* uid self-heals
  through the platform claim and is vacuous by construction (documented
  above).
- The dry run boots with `loader.async_setup` + `async_load_base_functionality`
  + `network` (the part of a boot that reads `.storage`), not
  `bootstrap.async_setup_hass`, which installs every default integration a
  rehearsal never looks at.
- **C.4 follow-ups** (rehearsal-time niceties noted during the combined
  round, e.g. the review text after a re-takeover) are out of scope per the
  card and were **not** changed here; nothing in C.3–C.6 needed a fix, so
  no minimal fix was made either.

## 8. State at hand-off

Five commits on `wp/C.7-takeover-e2e` on top of `52e12ed`, branch unmerged
and unpushed, working tree clean. The scratch artefacts of this package
(`.dry-run-smoke/`, `defect_*.patch`) were deleted after their content was
recorded above; none was ever committed.
