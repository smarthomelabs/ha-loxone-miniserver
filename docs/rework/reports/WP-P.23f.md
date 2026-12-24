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
