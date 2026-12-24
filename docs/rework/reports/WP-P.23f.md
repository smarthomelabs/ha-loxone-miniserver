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
