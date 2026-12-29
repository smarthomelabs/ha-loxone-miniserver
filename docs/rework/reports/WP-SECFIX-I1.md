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
