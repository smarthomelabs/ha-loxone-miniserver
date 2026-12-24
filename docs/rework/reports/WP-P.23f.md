# WP P.23f — Core PR 1 polish

Work package P.23f, based on `0cbf577`. The baseline PR 1 export has 1,463
component Python lines, measured with `wc -l`.

## Step 1 — Explain the MAC connection in PR 1

The export removes consecutive comment lines above a cut, so the DHCP sentence
precedes the unmarked MAC explanation. The row 1 assertion checks that the
explanation is immediately above `connections` and that the DHCP sentence is
absent. The row 2 assertion checks that the DHCP sentence ships. The generated
custom component includes both comments.

Non-vacuous: tests/test_export_core.py::test_real_pr1_devices_suggests_the_room_area fails with restore-combined-mac-comment.patch applied (1 failed, 5 warnings in 1.24s), passes without it (1 passed, 5 warnings in 0.86s).

Non-vacuous: tests/test_export_core.py::test_real_later_rows_bring_back_their_machinery[2-# DHCP uses this connection to track address changes.-devices.py] fails with restore-combined-mac-comment.patch applied (1 failed, 5 warnings in 0.99s), passes without it (1 passed, 5 warnings in 0.74s).

Ruff check passed, all 312 files were formatted, and `build_custom.py --check`
confirmed the generated tree matches its sources. The initial exporter run
caught the comment order with one failure and 197 passes. The proof above
verified the corrected export. The complete exporter suite runs again in step 5.

STEP 1 READY: core: explain the Miniserver MAC connection in PR 1

Keep the serial-to-MAC explanation beside the registry connection in the first
core export. Schedule the DHCP sentence for row 2, where readers first see the
discovery behavior it describes.

## Step 2 — Use the device registry's default area suggestion

The integrator committed step 1 as `8ada8af` and reported green hooks and
exporter tests. The pinned Home Assistant 2026.11 and the core checkout both
provide the correct unset value as the `DeviceInfo.suggested_area` default.
Core uses `Undefined` and deprecates the two old aliases for removal in 2027.12.
The component now assigns an area suggestion only when there is a nonempty
room name and the area pass is absent. The custom build and exports from row
24 leave the field at its default so the area pass owns placement.

Non-vacuous: tests/test_export_core.py::test_real_core_exports_avoid_deprecated_undefined_imports[1] fails with restore-deprecated-device-sentinel.patch applied (1 failed, 5 warnings in 0.81s), passes without it (1 passed, 5 warnings in 0.52s).

Non-vacuous: tests/test_export_core.py::test_real_core_exports_avoid_deprecated_undefined_imports[24] fails with restore-deprecated-device-sentinel.patch applied (1 failed, 5 warnings in 1.70s), passes without it (1 passed, 5 warnings in 1.57s).

Non-vacuous: tests/test_export_core.py::test_real_core_exports_avoid_deprecated_undefined_imports[29] fails with restore-deprecated-device-sentinel.patch applied (1 failed, 5 warnings in 1.20s), passes without it (1 passed, 5 warnings in 1.09s).

The two exporter area checks passed. `tests_core` reported 84 passes and four
matching snapshots. Mypy passed on 242 source files, Ruff check and format
passed, and the custom build was current. The custom registry test
`test_device_infos_set_no_suggested_area` could not run because its fake server
was denied a loopback bind during fixture setup.

STEP 2 READY: core: use DeviceInfo's default for unset area suggestions

Let Home Assistant supply the unset value so the same integration source works
on the pinned release and core development checkout without deprecated imports.
Keep room suggestions in the early exports and let the custom build and later
exports continue to place devices through the area pass.

## Step 3 — Simplify configuration and setup

The integrator committed step 2 as `7dd8326` with green hooks, 2,523 tests
passing, and a refreshed coverage report that passed the gate.

- The validation helper returns form error dictionaries directly. The config
  flow makes the `no_serial` abort decision, and the error mapper returns only
  error keys. Step 3 routed the replacement repair through a separate
  `no_serial` abort. Step 3b restores the repair's retry behavior.
- Schema collection yields the descriptions directly in PR 1. Later rows
  still deduplicate shared descriptions by identity. Control matching returns
  the predicate expression and session dispatch tests the event type and
  runtime together. The planner checks writability before constructing a
  planned entity and preserves the priority of skipped-row reasons.
- The connection form uses Home Assistant's `Required` marker throughout.
  The certificate field remains conditional on HTTPS in the custom build and
  every core export. Both the pinned Home Assistant and the core development
  checkout support `visible=` on Home Assistant's schema markers.

Non-vacuous: tests/test_export_core.py::test_real_core_forms_use_one_required_marker[1] fails with omit-certificate-visibility.patch applied (1 failed, 5 warnings in 0.91s), passes without it (1 passed, 5 warnings in 0.78s).

Non-vacuous: tests/test_export_core.py::test_real_core_forms_use_one_required_marker[1] fails with mix-required-markers.patch applied (1 failed, 5 warnings in 0.88s), passes without it (1 passed, 5 warnings in 0.78s).

Non-vacuous: tests/test_export_core.py::test_real_core_forms_use_one_required_marker[29] fails with omit-certificate-visibility.patch applied (1 failed, 5 warnings in 1.45s), passes without it (1 passed, 5 warnings in 1.30s).

Non-vacuous: tests/test_export_core.py::test_real_core_forms_use_one_required_marker[29] fails with mix-required-markers.patch applied (1 failed, 5 warnings in 1.36s), passes without it (1 passed, 5 warnings in 1.28s).

The core-port suite, custom certificate visibility test, and five planner
cases reported 90 passes and four matching snapshots. Mypy passed on 242
source files. Ruff check and format, generated custom files, complete strings,
and supported controls all passed their checks. The coverage gate passed for
71 modules using the integrator's step 2 artifact.

The complete exporter suite reported `203 passed, 5 warnings in 154.19s`.

STEP 3 READY: core: simplify configuration and setup paths

Keep flow abort decisions at their callers, and simplify the schema, event
dispatch, and planner code that PR 1 ships. Use Home Assistant's required
marker throughout the connection form so the certificate field remains
conditional on HTTPS in every build.

## Step 3b — Keep the replacement repair open when the probe has no serial

The integrator committed step 3 as `9d9d5fe` with green hooks and 2,525 passing
tests. The refreshed coverage report gave `replaced.py` 94.44%. Its four
missing lines and three missing branches were in the special abort handling.

An incomplete probe now uses the repair's existing error mapping and shows
`cannot_connect` on the same confirmation form. The config flow still aborts
with `no_serial`. The regression test submits through Home Assistant's repair
flow manager and checks the flow ID, error, stored entry, and open issue.

Non-vacuous: tests/repairs/test_replaced.py::test_a_probe_without_serial_leaves_the_repair_open fails with restore-repair-missing-serial-abort.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.28s). The custom component was rebuilt for each run.

Fresh targeted coverage exercised the error mapper call and the branch that
returns the retry form. The core-port and selected repair tests reported 87
passes and four matching snapshots. Four focused exporter tests passed. Mypy,
Ruff check and format, and the generated custom build check passed. The full
coverage gate awaits the integrator's refreshed suite result for step 3b.

STEP 3b READY: repairs: keep the replacement form open after an incomplete probe

Map a probe with no serial to the existing `cannot_connect` error so the user
can retry without reopening the repair. Exercise the retry through Home
Assistant's repair flow manager and keep the setup flow's serial abort at its
caller.

## Step 4 — Cite work packages by ID

The integrator committed step 3b as `d091de0`. The hooks, all 2,526 tests, and
the refreshed coverage gate passed. The two brief references in the WP P.23e
report now cite the work-package ID. This report follows the same convention.

STEP 4 READY: docs: cite PR 1 review briefs by work package ID

Use the work-package ID in the review reports so readers can identify the
briefs without relying on local file names.
