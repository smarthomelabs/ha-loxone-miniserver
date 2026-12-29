# WP-SECFIX-I1 — diagnostics and repairs privacy

Base `03a6424`, code head `1b0bf21`. Library: v0.3.0, read only, unchanged.

SI-1, SI-3, SI-14, NEW-5, NEW-6 and the integration side of SI-2 are fixed in
code. NEW-3 and NEW-4 are docs corrections. One leak in the scope's area stays
open and needs a library release: see *Library follow-up*.

## Items

| Finding | Change | Commit | Tests |
| --- | --- | --- | --- |
| SI-1 | `config.data` in the entry diagnostics is an allow-list (`port`, `ssl`, `verify_ssl`). The takeover record ships as phase, variant, closed flag and four counts, through a new `diagnostics` answer on the extension seam, so core code does not name the takeover. | `9c48c80`, `1b0bf21` | `test_diagnostics.py::test_the_takeover_record_ships_as_counts_never_as_entity_ids`, `test_extension.py::test_the_core_answers_hold_nothing_and_judge_nothing` (extended) |
| SI-3 | Every hardware address inside a uuid is replaced, not only the entry's own serial. Each address gets one placeholder per download, so rows can still be matched. New module `hardware_ids.py`. | `9c48c80` | `test_diagnostics.py::test_every_hardware_address_inside_a_uuid_is_replaced_consistently` |
| NEW-5 | Device diagnostics export only this domain's identifiers. | `9c48c80` | `test_diagnostics.py::test_device_diagnostics_leave_foreign_identifiers_out` |
| SI-2 (integration side) | The `duplicate_uuid_across_miniservers` id ends in a digest instead of the unique id. | `109e393` | `test_duplicate_uuid.py::test_the_card_never_carries_a_hardware_address_and_retires_the_ids_that_did`, `::test_two_uuids_of_one_project_never_share_a_card` |
| SI-14 | The replaced-Miniserver issue has no serial in its placeholders or `data`; the admin form reads the new serial from memory. The Message Center, duplicate and takeover-conflict texts mask the address inside a uuid. | `109e393` | `test_replaced.py::test_the_serials_show_in_the_admin_form_and_never_in_the_listing`, `test_repairs.py::test_the_mirror_text_hides_the_serial_inside_the_entry_uuid`, `test_adopt.py::test_a_unique_id_held_by_a_third_entry_blocks_the_whole_adoption` (extended) |
| NEW-6 | `takeover_review` carries no placeholders. The fix flow, which needs an administrator, builds the five lists when it opens. | `122969a` | `test_scanner.py::test_the_listing_every_user_reads_names_nothing_the_review_lists` |
| NEW-3, NEW-4 | `docs/integration.md` and two specs corrected. | `515dcf8` | none, docs only |

SI-2 and SI-14 share one commit because both change the same functions in
`issues.py`.

### Changed stable id and its migration

Only the duplicate-uuid issue id changed shape. In the same commit, setup
deletes the ids in the old format and carries an ignored state over to the new
card. No unique_id and no device identifier changed.

The digest is taken over the uuid **after** masking the hardware block. A plain
hash of the uuid could be searched for the serial, because the rest is known.

### Behaviour users notice

- The takeover review form lists what is true when it opens. Before, it showed
  the lists of the last rebuild; an automation loaded later was missing.
- The entry diagnostics no longer contain the client id and the redacted
  credential keys. Token facts are still under `connection.token`.

### Limited by Home Assistant

- The original service data goes on the bus before the handler runs. The docs
  now say that the code of a secured alarm is recorded by default, how to
  exclude `call_service`, and that traces, bus listeners and debug logs are not
  covered by that exclusion.
- A device download's file name contains the device name, and every download
  lists all issue ids of the domain. The docs tell users what to rename and
  remove.
- Every signed-in user can list repairs. The duplicate card still shows the
  control's name and the other entry's title: it is not fixable, so there is no
  admin form to move them to, and the user needs them to act.

## Library follow-up

- `message_center_issue_id` ends in the message's entry uuid, which can end in
  the serial. The id is in every diagnostics download and in the listing. The
  library needs an opaque suffix, hashed after masking the hardware block (see
  `hardware_ids.opaque_id`). Then bump the pin and retire the old ids, as
  `_async_retire_old_duplicate_ids` does for the duplicate card. Until then
  this part of SI-2 is open; the user docs tell people to search the file.

## Merge notes

- Files shared with SECFIX-I2: `issues.py`, `diagnostics.py`. `config_flow.py`
  is untouched. Also changed: `replaced.py`, `devices.py`, `extension.py`.
- **SI-9 (SECFIX-I2):** `new_serial` is no longer in the issue's `data`. Code
  that needs the expected serial must call
  `issues.async_replaced_serial(hass, entry)`.
- `docs/core/export-map.yaml`: `hardware_ids.py` added to row 21, and
  `duplicate_issue_prefix` to row 25.
- `scripts/takeover_dry_run.py` read the findings from the issue; it now prints
  the form's text.

## Failing first and non-vacuity

The diagnostics, SI-2 and SI-14 tests were run before their fix and failed (3
and 8 failures; three of the 8 are existing cases with a tightened assertion on
the issue's `data`). The NEW-6 test was written before its fix, but was first
run after it; its failure is shown only by the proof below. The core-default
assertion in `test_extension.py` was added after the coverage gate failed.

`prove_nonvacuous.sh`, run with `UV_FROZEN=1`. The defect patches restore the
base version of the module, or the defect itself where the base version no
longer imports.

```
test_the_takeover_record_ships_as_counts_never_as_entity_ids fails with diagnostics.patch applied (1 failed, 5 warnings in 0.91s), passes without it (1 passed, 5 warnings in 0.82s).
test_every_hardware_address_inside_a_uuid_is_replaced_consistently fails with diagnostics.patch applied (1 failed, 5 warnings in 1.05s), passes without it (1 passed, 5 warnings in 0.78s).
test_device_diagnostics_leave_foreign_identifiers_out fails with diagnostics.patch applied (1 failed, 5 warnings in 0.84s), passes without it (1 passed, 5 warnings in 0.86s).
test_the_card_never_carries_a_hardware_address_and_retires_the_ids_that_did fails with repairs.patch applied (1 failed, 5 warnings in 0.79s), passes without it (1 passed, 5 warnings in 0.72s).
test_two_uuids_of_one_project_never_share_a_card fails with repairs.patch applied (1 failed, 5 warnings in 0.21s), passes without it (1 passed, 5 warnings in 0.13s).
test_the_mirror_text_hides_the_serial_inside_the_entry_uuid fails with repairs.patch applied (1 failed, 5 warnings in 0.87s), passes without it (1 passed, 5 warnings in 0.78s).
test_the_serials_show_in_the_admin_form_and_never_in_the_listing fails with repairs.patch applied (1 failed, 5 warnings in 0.51s), passes without it (1 passed, 5 warnings in 0.45s).
test_a_unique_id_held_by_a_third_entry_blocks_the_whole_adoption fails with conflict.patch applied (1 failed, 5 warnings in 0.62s), passes without it (1 passed, 5 warnings in 0.46s).
test_the_listing_every_user_reads_names_nothing_the_review_lists fails with review.patch applied (1 failed, 5 warnings in 1.08s), passes without it (1 passed, 5 warnings in 1.02s).
test_the_core_answers_hold_nothing_and_judge_nothing fails with core.patch applied (1 failed, 5 warnings in 0.21s), passes without it (1 passed, 5 warnings in 0.15s).
```

## Tests changed and snapshots

- The takeover tests that read the review's placeholders now open the real fix
  flow (`tests/takeover/review_helpers.py`) and keep their assertions.
- Removed: `test_the_adoption_writes_the_rendered_findings_text_never_a_bare_count`.
  It spied on the adoption's own rendering of the lists, which no longer exists.
- `test_the_review_lists_the_findings_as_markdown_and_rebuilds_on_reload` no
  longer expects "none" before the first reload, because the form scans when it
  opens.
- `tests/diagnostics/snapshots/test_diagnostics.ambr`, one snapshot:
  `config.data` lost `client_uuid`, `hash_alg`, `host`, `password`, `token`,
  `token_rights`, `unsecure_password`, `username` and `valid_until`. That is the
  allow-list.

## Gates

pytest, coverage and prek ran on `1b0bf21`. The other commands ran on
`515dcf8`; the only later code change is one assertion in a test file, which
passed `ruff check` and `ruff format --check` again.

```
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
317 files already formatted
$ uv run --frozen mypy
Success: no issues found in 246 source files
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2601 passed, 5 skipped, 7 warnings in 800.47s (0:13:20)
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 72 modules.
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
$ uv run --frozen prek run --all-files
all 19 hooks Passed, exit 0
```

`scripts/check-aioloxone-ref.sh` **fails with its default** (exit 1): it compares
with the library's `main`, which has moved past the v0.3.0 this package was
briefed on. With the script's documented override it passes:

```
$ AIOLOXONE_EXPECTED_REF=v0.3.0 scripts/check-aioloxone-ref.sh
OK: aioloxone resolves to <worktree>/aioloxone at e0c8a53… == <library>@v0.3.0
```

The first coverage run failed (`extension.py` 93.10 %, the new default was never
run). `1b0bf21` fixes that with an assertion.

## Notes

- New English strings for nl/de/cs review: none. Proposed patches: none.
  Questions: none.
- Left out: log lines that name uuids (SI-12) are outside the scope.
- Early in the session, helper scripts were written to the session's temporary
  directory, outside the worktree. The write guard then refused that location,
  and nothing was written there afterwards. The scripts already there were
  still run to edit files in this worktree.
- Two more commands were refused by the guard and replaced by plainly written
  ones. Nothing was bypassed.

## Round 2

Answers the FIX FIRST review of `dabafa3`. Code head `c3561bc`. All nine findings
are fixed. Where this section and the text above differ, this section holds.

| # | Change | Commit | Tests |
| --- | --- | --- | --- |
| 1 | The ids of 0.3.0 are retired for the whole domain in `async_setup`, before any entry is set up. Ignored cards wait in a private store until their entry has planned, then are ignored under the new id, once. | `5d2026c` | `test_duplicate_uuid.py::test_old_ids_of_an_entry_that_never_loads_are_in_no_download_and_stay_ignored` (disabled, failing), `::test_removing_an_entry_forgets_the_choice_that_waited_for_it`, `::test_removing_an_entry_of_a_domain_that_never_started_works` |
| 2 | The id is an HMAC over the full uuid, with a random key made once per install. New module `duplicate_ids.py`. | `5d2026c` | `::test_two_uuids_that_differ_in_the_address_alone_have_their_own_cards` (both plan orders), `::test_two_clashes_are_ignored_and_cleared_one_by_one`, `::test_an_unusable_id_store_starts_over`, `::test_a_store_of_a_newer_release_starts_over` |
| 3 | Any hardware address that stands on its own is replaced, with or without colons, so prior hub identifiers and serial-prefixed unique ids are covered. The registries are untouched. | `16cc76f` | `test_diagnostics.py::test_the_serial_of_a_previous_hub_is_replaced_and_its_registry_rows_stay` |
| 4 | Entry options go through an allow-list, exclusions ship as counts, and entity rows ship `option_count`. | `16cc76f` | `test_diagnostics.py::test_options_ship_as_known_switches_and_counts` |
| 5 | The listing carries the masked uuid only. The control's name and the other entry's title are in a repair form, which needs an administrator. | `5d2026c` | `test_duplicate_uuid.py::test_the_names_are_in_the_admin_form_and_never_in_the_listing` (host as title) |
| 6 | Docs: backups keep earlier calls until they are deleted; one instruction for sharing a download; a message uuid *can* contain a serial. | `c3561bc` | docs only |
| 7 | Removing the entry clears the replacement serial. | `040e82c` | `test_replaced.py::test_removing_the_entry_forgets_the_serial_that_answered` |
| 8 | The reload tests accept the notices first, so a finding alone opens the review, and assert the registry before opening the form. The listing test checks success, the listed issue and the exact data. | `61edccd` | the tests in `test_scanner.py` named below |
| 9 | `quality_scale.yaml` describes the two download paths and the one-time migration. No status changed. | `c3561bc` | `test_quality_scale.py` |

### Choices to check

- **Finding 2 uses a key, not a stored table.** The brief asks for a persistent
  private mapping. The stored key gives one: distinct, stable ids that cannot be
  searched without it. A table would need a write during planning, which is
  synchronous. Cost: if the store `loxone_miniserver.duplicate_ids` is lost,
  ignored cards show again.
- **Finding 5 makes the card fixable**, because only a repair form is limited to
  administrators. It has an *Ignore* option, as core's `integration_not_found`
  form does, since I expect the frontend not to offer Ignore on a fixable card.
  I did not check that in a browser. The title now ends in the masked uuid.
- **New domain step.** `features.py` has `prepare_domain`, awaited in
  `async_setup` before `setup_domain`. `const.FEATURES` lists `duplicate_ids`.
- Entity `options` in the device download is now the number `option_count`. The
  takeover section has a `legacy_compat` flag, which used to ship in the options.
- Home Assistant still puts an old id on the bus once, in the removal event.

### Coordination with SECFIX-I2 (merges first)

- `issues.py`, three hunks: the import from `.devices` is gone,
  `_async_retire_old_duplicate_ids` is replaced by `_async_forget_replaced`, and
  in `FEATURE` `before_updates` is replaced by `remove_entry`.
- The replacement repair changes in that `remove_entry` hook only.
  `replaced.py` is unchanged this round. The SI-9 note above still holds.
- `repairs.py`: new `DuplicateUuidFixFlow` and its registration.
- `docs/core/export-map.yaml`: `duplicate_ids.py` is in row 25, and the two
  `duplicate_issue_*` members of `devices.py` are gone.

### Library follow-up, corrected

`hardware_ids.opaque_id` no longer exists. An id hashed after masking gives two
messages that differ in the address alone one id (finding 2). The library helper
should take a caller-supplied opaque suffix or key instead.

### Failing first

Run before the fix and failed: the tests of findings 3, 4 and 7, and
`test_removing_an_entry_of_a_domain_that_never_started_works` (that defect was
in my own first version). The tests of findings 1, 2 and 5 were written before
the code but first run after it, because they import the new module. The changed
tests of finding 8 cover behaviour that already worked. For all of these the
proofs below show the failure.

`prove_nonvacuous.sh` with `UV_FROZEN=1`; each line reported "Non-vacuous: fails
with the patch, passes without it":

```
no-domain-migration    ..._never_loads_are_in_no_download_and_stay_ignored[disabled], [failing]
ignored-not-carried    ..._never_loads_are_in_no_download_and_stay_ignored[disabled], [failing]
waiting-not-forgotten  test_removing_an_entry_forgets_the_choice_that_waited_for_it
remove-needs-setup     test_removing_an_entry_of_a_domain_that_never_started_works
masked-digest          ..._differ_in_the_address_alone_have_their_own_cards[taken-then-free], [free-then-taken]
masked-digest          test_two_clashes_are_ignored_and_cleared_one_by_one
store-not-guarded      test_an_unusable_id_store_starts_over, test_a_store_of_a_newer_release_starts_over
names-listed           test_the_names_are_in_the_admin_form_and_never_in_the_listing
host-listed            test_the_names_are_in_the_admin_form_and_never_in_the_listing
uuid-addresses-only    test_the_serial_of_a_previous_hub_is_replaced_and_its_registry_rows_stay
entry-options-whole    test_options_ship_as_known_switches_and_counts
entity-options-whole   test_options_ship_as_known_switches_and_counts
serial-kept            test_removing_the_entry_forgets_the_serial_that_answered
no-automation-rescan   test_the_review_lists_the_findings_as_markdown_and_rebuilds_on_reload
no-script-rescan       test_a_script_reload_rebuilds_the_review
no-script-rescan       test_only_script_reload_calls_schedule_a_rescan_and_one_debounce_serves_a_burst
review-listed          test_the_listing_every_user_reads_names_nothing_the_review_lists
```

### Tests and snapshots

- Removed: `test_two_uuids_of_one_project_never_share_a_card`, which required the
  aliasing, and
  `test_the_card_never_carries_a_hardware_address_and_retires_the_ids_that_did`,
  replaced by the test of finding 1.
- `test_every_hardware_address_inside_a_uuid_is_replaced_consistently` reads
  entity rows now, because excluded rooms ship as a count.
- `test_diagnostics.ambr`, two snapshots: `options` became `option_count` in five
  entity rows, and the entry options gained the three `excluded` counts.

### Gates, on `c3561bc`

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2613 passed, 5 skipped, 7 warnings in 980.67s (0:16:20)
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 73 modules.
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
319 files already formatted
$ uv run --frozen mypy
Success: no issues found in 247 source files
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
$ uv run --frozen prek run --all-files
all 19 hooks Passed, exit 0
```

`scripts/check-aioloxone-ref.sh` still fails with its default ref and passes with
`AIOLOXONE_EXPECTED_REF=v0.3.0`, as in round 1.

**Existing test race.** Two commit attempts were stopped by the hook, each on one
Message Center test in `tests/repairs/test_repairs.py`
(`test_the_mirror_uses_the_sensor_entries_and_never_polls`,
`test_a_failing_sys_info_read_does_not_stop_the_mirror`). They start the health
pass when the request is sent, not when its answer is processed. With eight
copies in parallel, 11 of 24 runs failed on `dabafa3` and 8 of 24 on `040e82c`,
so it is not from this round. Not changed here; it will hit CI on a slow runner.

### For review

- New strings, nl/de/cs written by me and not checked by a speaker:
  `issues.duplicate_uuid_across_miniservers.fix_flow` → `abort.clash_gone`,
  `abort.issue_ignored`, `step.init.menu_options.ignore`. The description moved
  into the form unchanged.
- Proposed patches: none. Questions: none.
- Scratch files (defect patches, a clone for the race comparison) are in the
  session's temporary directory, outside the worktree.

## Round 3

- Finding 1: restored the hardware-bearing duplicate-UUID listing regression,
  including the exact masked placeholder and the active issue id in both
  diagnostics downloads (`e1dacceaee`).
- Finding 2: recheck the issue and clash immediately before Ignore, returning
  `clash_gone` for a stale menu; the two-menu ordering test also preserves the
  other dismissal (`1f0cd4cfc3`).
- Non-vacuity proofs with `UV_FROZEN=1` both reported failure with the defect
  and success without it:

  ```
  Non-vacuous: tests/takeover/test_duplicate_uuid.py::test_the_names_are_in_the_admin_form_and_never_in_the_listing fails with .secfix-i1-devices-defect.patch applied (1 failed, 5 warnings in 0.63s), passes without it (1 passed, 5 warnings in 0.60s).
  Non-vacuous: tests/takeover/test_duplicate_uuid.py::test_two_clashes_are_ignored_and_cleared_one_by_one fails with .secfix-i1-repairs-defect.patch applied (1 failed, 5 warnings in 0.57s), passes without it (1 passed, 5 warnings in 0.63s).
  ```

- Gates run in this round:

  ```
  $ uv run --frozen python scripts/build_custom.py
  wrote repairs.py
  $ uv run --frozen pytest -q -p no:cacheprovider tests/takeover tests/repairs
  pytest: 543 passed, 5 warnings in 170.79s (0:02:50)
  $ uv run --frozen ruff check
  All checks passed!
  $ uv run --frozen mypy
  Success: no issues found in 247 source files
  $ uv run --frozen python scripts/build_custom.py --check
  custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
  ```
