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

(A **served** uid like `…ad01/on` self-heals its *entity id* — the platform
re-claims it as a fresh record — so this proof skips an unserved one. The
claim that the served case was "vacuous" was **wrong** and is corrected in
§9: with the registry-id assert of `76b0ad2` a skipped served uid fails
too.) Reverted; passes again.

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
(The count lines and the masked host line in this block are round 1 output;
review round 1, L1/L4, changed both — §9 quotes the current ones.)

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
- **Defect B** skips an *unserved* uid. This bullet first called the skipped
  *served* uid "vacuous by construction"; review round 1 showed that is
  wrong — a served record the adoption forgets is deleted by the device move
  and recreated, and the owner loses area, name, icon, labels, aliases,
  voice exposure, a `user` disable and the registry id. The mapping test now
  asserts the registry `id` (`76b0ad2`), so a skipped served uid fails as
  well; the unserved-uid proof above stands and is served by both.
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

(Updated at the end of review round 2: the branch was rebased onto `main`
(`fa09180`, WP-C.9) and now holds sixteen commits (nine fixes plus this
round's report, on the five of round 1); §9 is the round-2 record.
The round-1 numbers in §5 are kept as the historical record of that state.)

## 9. Review round 2 (MERGE-WITH-FIXES findings closed)

Review: `~/github/wt/C.7/C.7-review.md` (round 1). Every finding is fixed,
each with a hand-run probe: the defect (or stub) is introduced, the test is
run, its real failing line is quoted below, and the tree is edited back.
Nine commits on top of the rebase onto `fa09180`:

| Finding | Commit | Fix | Probe — the real failing line |
|---|---|---|---|
| M1 recreated ≠ moved | `76b0ad2` | mapping asserts the registry `id` survives | `sensor.hallway_export_meter_total was recreated, not moved (registry id 62b61b6a01c147858e6a61ffe6684e1b != e0087)` |
| M2 restored placeholders | `d51af5a` | a `restored` state object is rejected as an answer | `alarm_control_panel.hallway_house_alarm is a restored placeholder, no entity loaded` |
| H1 second-entry dial-out | `3f39543` | other entries neutralised, `sys.addaudithook` loopback guard, ThreadedResolver injection | `the dry run contacted the second entry 6 time(s)` (with the neutralisation stubbed off) |
| H2 user YAML never seen | `75abee7` | copies `configuration/automations/scripts.yaml`, blueprints and automation/script storage, sets those platforms up, parses from the original files | `assert 'loxone.set_value' in '\n**Entities configured in configuration.yaml…'` (pre-fix: the finding printed `none`) |
| M3 guards untested | `6987035` | flag refusal, sha256 digests of the input before/after, masked-output tests | `assert 0 != 0` (flag check stubbed — run proceeds); digest dict gains `takeover.marker`; `'miniserver-one.invalid' is contained here` |
| M4 live input possible | `ac8b0e0` | refuses `/config`+`/homeassistant`, held `.ha_run.lock`, `.HA_RESTORE`, sub-10-min documents (`--allow-recent` opts out), symlinks | all five checks, stubbed one by one: `assert 0 != 0` — the rehearsal runs through the removed check |
| M5 decision page | `9284bf1` | rewritten per the owner decision below; misplaced uuids fixed; `[I]` labels; `domain_change`/`option_disabled`/opt-out documented | docs change (owner decision recorded below) |
| L1/L4/L5/L6 | `cf71cc4` | full host mask, safe failure line (no `result!r`), snapshot-denominator counts, context registries copied, `/data/LoxAPP3.json` named | `assert '…alid' not in …` fails (`…alid` printed); `result!r` back prints `'title': 'PyLoxone (miniserver-one.invalid)'`; old count semantics: `assert 19 == 11` |
| L2 + L3 | `ac8b0e0` | kept `--keep-temp` copy stripped of `password`/`token` (count printed); symlinked inputs refused | `assert 'password/token field(s) removed' in …` (scrub call removed) |
| L7/L8/L9 | `1686567` | seeded `loxone/auth_failed`; energy-sum + states-table checks; reload **plus** the stores' serialized payloads read back | `assert [('loxone', 'auth_failed')] == []` (issue drop stubbed); real sum buckets `{'sum': 0.0}`, `{'sum': 40.0}` and `sensor.not_a_loxone_entity` missing from the states rows; `assert 'user' == 'wrong-probe'` against the saved payload |

### The §4/§7 "vacuous by construction" claim corrected

The review is right: a skipped **served** uid is not vacuous — core's device
move deletes the still-legacy record and the platform recreates it under the
same entity id, and the owner silently loses area, name, icon, labels,
aliases, voice exposure, a `user` disable and the registry id. §4 and §7 now
say so, and the mapping's new registry-`id` assert makes the served case fail
too (first probe line above); the unserved-uid proof still stands on its own.

### Owner decision (2026-11-24): the twelve phantom energy registers keep being MOVED

The owner decided the twelve records **move** to the new entry verbatim
(registry id, entity id, history, disabled state), stay permanently
unavailable because no platform serves them, and are listed `no_plan_row` —
"not continued" means "not served", never "not moved" and never "deleted".
The **spec wording** is what changes. `docs/decisions/C.7-not-continued.md`
records the decision; the spec files themselves are the owner's to edit.
Owner-approved replacement sentences:

- `sensor.md` §2.6, replacing "They are **not** adopted: … permanently
  `unavailable` card. They go on the 'not continued' list …":
  > They are **not served**: no platform builds an entity for them. A taken-over
  > install keeps their registry records — the takeover **moves** them verbatim
  > (registry id, entity id, history, disabled state) — so they stand as
  > permanently `unavailable` cards until the owner deletes them, and the review
  > lists each on its "not continued" list as `no_plan_row`
  > (`storage-layout.md` §3a, decision `C.7-not-continued.md`).
- `storage-layout.md` §3a, replacing "an entity whose value can never arrive is
  not adopted":
  > an entity whose value can never arrive is **served by no platform but still
  > moved**: the record crosses to the new entry with its ids and history, the
  > review lists it, and only the owner deletes it.

### L9's honest scope

The test plugin keeps `Store`s read-only — no `.storage` file exists during
tests — so the reload check reads the stores' **serialized payloads** through
core's own `json_bytes` (what a restart deserializes). The real boot-from-saved-
storage half is carried by `scripts/takeover_dry_run.py` and its tests, which
boot a Home Assistant from exactly such saved documents.

### Verification (final state, real last lines)

| Command | Last line |
|---|---|
| `uv run --frozen pytest -q` | `2058 passed, 4 skipped, 7 warnings in 357.71s (0:05:57)` |
| `uv run --frozen prek run --all-files` | `pytest (fast subset, no network)…Passed` (all 18 hooks Passed) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/wt/C.7/aioloxone at a6c021f2… == …/aioloxone@main` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `2058 passed, 4 skipped, 8 warnings in 354.50s (0:05:54)` |

Caveat carried forward: `tests/test_docs.py`'s mkdocs build step skips (mkdocs
is not installed in this venv); `docs/release/` joined `exclude_docs` in
`mkdocs.yml` in `cf71cc4` and the mkdocs nav test validates the config it can
read. Sixteen commits on `wp/C.7-takeover-e2e` atop `fa09180` (including
this report), branch unmerged and unpushed, working tree clean.

## 10. Review round 3 (R2 findings closed)

Review: `~/github/wt/C.7/C.7-review-r2.md` (round 2, verdict MERGE-WITH-FIXES,
taken at `4a9f14b`). All five M findings and all eleven L findings are
closed in four commits plus this report: `dfba408` (the YAML loader fix),
`f261db2` (the dry-run script and its tests), `6ea6a5a` (one test assert the
proofs themselves exposed), `cc6934e` (decision page and CHANGELOG wording).

Every fix carries a test, and every test was proven with
`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` — one defect patch
per run (`/tmp/c7r3/patches/d01…d16`), each patch touching production code
only. One adaptation: the script's temp-file cleanup line was changed to
*keep* the with-defect pytest output so the failing lines below are quotable;
the pytest invocation and the apply/run/revert/hash-check logic are the
skill script's, unchanged. Sixteen runs, sixteen non-vacuous verdicts.

| Finding | Fix | Probe — the real failing line |
|---|---|---|
| R2-M1 symlinked `.storage` | `f261db2`: `.storage` itself refused as a link; every check and every later read runs on the resolved directory; any link inside the storage dir is refused too | d01: `AssertionError: assert 'is a symlink - a link points at the original, live files' in '…real/.ha_run.lock is locked (Resource temporarily unavailable)…'` — without the check only the lock stands and the run reads the resolved tree. d02 (sweep removed): `assert 'is a symlink - a link points at the original file' in 'Traceback … helpers/collection.py, line 485, in _async_load_data … KeyError: \'version\''` — the rehearsal ran on and core itself read the linked document |
| R2-M2 `yaml_config_present` never fires | `dfba408`: the scan parses with `homeassistant.util.yaml.load_yaml` + `Secrets`, falling back to a tag-tolerant `SafeLoader`; `f261db2`: the report prints every `loxone_miniserver` issue (entry id masked), not only the review | d03 (`yaml.safe_load` back): `yaml.constructor.ConstructorError: could not determine a constructor for the tag '!include'`; d04 (tolerant retry removed): `assert False is True`; d05 (issues print removed): `IndexError: list index out of range` on the stdout split |
| R2-M3 packages not scanned | `f261db2`: `packages/` is copied and core's `merge_packages_config` runs before automation/script setup | d06: review holds only `[Legacy lighting] … loxone.set_value`; the packaged `[Packaged legacy] … loxone.event_websocket_command` line is gone — `AssertionError` on the findings snapshot |
| R2-M4 guard holes | `f261db2`: `getaddrinfo`/`gethostbyname`/`gethostbyname_ex`/`gethostbyaddr`/`getnameinfo` all checked, `address = args[1]` for `connect`/`bind`/`sendto`/`sendmsg`, `aiohttp` forced to `ThreadedResolver` before it is ever used | d07 (`args[3]` back): child dies `IndexError: tuple index out of range` at `probe('bind', …)` → `assert result.returncode == 0` fails; d08 (only `getaddrinfo` checked): same `IndexError` at `probe('byname', …)` — the name is not checked and the fall-through crashes; d09 (resolver force removed): `assert 'AsyncResolver:AsyncResolver' == 'ThreadedReso…eadedResolver'` |
| R2-M5 `http` refused, platforms dropped | `f261db2`: `http` set up on `127.0.0.1` on a free port, auth built as core builds it, report prints which of `camera`/`image`/`media_player` came up | d10 (setup call removed): `assert 'camera' in 'platform components set up: none'` |
| R2-L1 false risk claim | `f261db2`: release page and script docstring state what is true — the live-input risk is a torn read and links; the rehearsal writes only its own copy | docs |
| R2-L2/L3/L4/L5 | `f261db2`: kept copy scrubbed (`secrets.yaml` deleted; `password`/`token`/`api_key`/`apikey` popped from every entry's data and options, count printed); everything from the first copied byte inside the cleanup `finally`; `async_stop(force=True)` flushes the stores before the copy is handed over; the abort line carries `reason=` | d11: `AssertionError: ('foreign-1', 'data', 'api_key')` — `assert 'api_key' not in {'api_key': 'abc123', …}`; d12: `assert not True` — `kept/secrets.yaml` `exists()`; d13 (cleanup only on the happy path): `AssertionError: temp copy survived the failure: ['loxone-dry-run-4i7bstib']`; d14 (unforced stop): `AssertionError: the taken-over entry is missing` — the saved `core.config_entries` still shows `{'dry_run_foreign', 'loxone'}`; d15: `assert 'reason=smartmacherei_not_supported' in 'the flow stopped before the confirm step: type=abort step_id=None errors=None\n'` |
| R2-L6 `!secret` wording | `f261db2`: docs say what really happens — the script's own automation/script parse resolves `!secret` to the secret **name** (values never enter the parsed documents or a finding); the adoption scan uses core's loader, and nothing but the `platform:` key is ever read from it | docs |
| R2-L7 address in guard text | `f261db2`: every refusal message goes through `_mask_host` | d16 (`str(value)` back): `AssertionError: miniserver.home.arpa` — `assert 'miniserver.home.arpa' not in 'refused: ta…'` |
| R2-L8 spec wording | this report, replacement below | docs |
| R2-L9 decision page | `cc6934e`: `…f148`/`…f149` rows name their real block (`Wallbox`, the `f141` control — checked against `tests/parity/parity.json`); the §2.6 paragraph says the register-name-and-type requirement goes with the owner-replaced sentence | docs |
| R2-L10 test hygiene | `f261db2`: the keep-temp test runs with `TMPDIR=tmp_path`, asserts the kept dir is inside it and cleans up; extended to foreign entries, `api_key` and `secrets.yaml`; `6ea6a5a` (see below) | d01/d02/d11/d12 above |
| R2-L11 "a second boot" | `cc6934e`: "a registry reload with the stores' saved payloads read back" | docs |

### The first d01 proof came back VACUOUS — and what it changed

`prove_nonvacuous.sh` did not accept the first round of probes: d01 was
reported VACUOUS. `assert "symlink" in result.stderr` was already satisfied
by pytest's own tmp_path (`test_refuses_a_symlinked_storage_dir0/…`), so the
test passed even with the production check removed and the held-lock refusal
doing the work. All three symlink tests now assert the exact refusal sentence
(`6ea6a5a`), and d01 and d02 prove non-vacuous. Two patches were also found
to be unfaithful to the defect and were rewritten before counting: d13's
first form was syntactically invalid (the script died at import — the real
L3 defect is *cleanup skipped on the failure path*, rebuilt as
`except BaseException: raise / else:`), and d16's first form leaked only a
tail (the real L7 defect is the full host, rebuilt as `return str(value)`).

### The H2 test change (review-directed, documented here)

Per R2-M2, the H2 fixture no longer seeds a `core.entity_registry` leftover
and the test no longer asserts `sensor.legacy_yaml_temperature`: that assert
proved the seeded record moved, not that the YAML was seen. What is now
asserted is strictly more: a real `configuration.yaml` written with
`!include` and `!secret`, and `yaml_config_present` appearing under the
report's "other issues raised" section.

### R2-L8: proposed replacement for the §3a header parenthetical

`docs/spec/entities/storage-layout.md:397-399` (spec files are the owner's to
edit). Per the owner decision the record **moves** like every other row; the
review lists it; the owner deletes it; the stale sweep skips it as it skips
every moved record:

> **Not continued** (no platform **serves** the legacy record, but this table
> **moves** it like every other row — `takeover_review` lists it as
> `no_plan_row` and only the owner deletes it; the stale cleanup of
> `foundation.md` §1.3 skips moved records, and these records travel under
> that skip):

R2-L8's second observation stands as written: `stale.py` keeps the twelve
because `structure_uuids` counts state uuids — confirmed in the code, no
change needed.

### Not done, on purpose

- R2-L10's suggestion to probe `connect` against `0.0.0.0`: on macOS a
  `connect` to `0.0.0.0` goes to loopback, so the probe could no longer tell
  "allowed, because loopback" from "refused, because guarded". The guard test
  keeps `198.51.100.7` (TEST-NET-2, unroutable by design); the residual risk
  is one SYN through the gateway if the guard ever regresses. Owner's call.
- Home Assistant's own `get_source_ip` probe (a UDP "connect" toward
  `8.8.8.8`/`224.0.0.251`) is refused by the guard by design; core catches it
  (`could not auto detect your IP`) and carries on — the rehearsal binds
  `http` to `127.0.0.1` explicitly, so nothing depends on it.

### One flake observed, out of scope

The `pytest-fast` hook failed once mid-round on
`tests/takeover/test_shims_aliases.py::test_secured_alias_forwards_the_code`
(`assert all(TEST_CODE not in sent.command …)`, line 306, order-dependent).
It passed alone, ×3 in random file order, and inside both the 2066-test fast
subset and the full suite on the final tree. Nothing this round touches the
shims path. Noted, not fixed.

### Decisions made while fixing

- Auth and `http` are set up after `async_load_base_functionality` and
  before the scanner inputs: the auth store needs the device registry (core
  itself sets `hass.auth` at exactly that point, `core_config.py:379`),
  `http` needs `hass.auth` for its system user, and platform-carrying
  entries are only set up when the flow creates the new entry — so loopback
  `http` is up before anything needs it.
- `socket.gethostbyaddr` is guarded although R2-M4 did not list it: it is a
  DNS lookup like the others and costs one event name.

### Verification (final state, real last lines)

| Command | Last line |
|---|---|
| `uv sync --frozen` | `Checked 135 packages in 25ms` |
| `uv run --frozen pytest -q` | `2066 passed, 4 skipped, 7 warnings in 365.43s (0:06:05)` |
| `uv run --frozen pytest -q tests/takeover -p no:randomly` | `450 passed, 5 warnings in 75.99s (0:01:15)` |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `191 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 192 source files` |
| `uv run --frozen pytest -q && uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 62 modules.` (run directly after the full suite, whose `coverage.json` it reads) |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `uv run --frozen prek run --all-files` | `pytest (fast subset, no network)…Passed` (all 18 hooks Passed) |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/wt/C.7/aioloxone at a6c021f2… == …/aioloxone@main` |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `2066 passed, 4 skipped, 8 warnings in 364.12s (0:06:04)` |

Twenty-one commits on `wp/C.7-takeover-e2e` atop `fa09180` (including this
report), branch unmerged and unpushed, working tree clean.
