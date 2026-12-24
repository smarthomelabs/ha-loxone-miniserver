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
  error keys. Step 3 made the replacement repair's existing `no_serial` abort explicit.
  Step 3b fixes that abort instead (see below).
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

This fixes a bug that predates the round. Before step 3, the shared error
mapper raised `AbortFlow(no_serial)` from inside the repair's
`except Exception` handler, so the repair ended with a `no_serial` abort that
has no text in its translations. Step 3 only made that abort explicit. An
incomplete probe now uses the repair's error mapping and shows
`cannot_connect` on the same confirmation form, so the user can retry. The config flow still aborts
with `no_serial`. The regression test submits through Home Assistant's repair
flow manager and checks the flow ID, error, stored entry, and open issue.

Non-vacuous: tests/repairs/test_replaced.py::test_a_probe_without_serial_leaves_the_repair_open fails with repair-missing-serial-abort.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.28s). The custom component was rebuilt for each run.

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

## Step 5 — Verify the final PR 1 export

Verification covered `a4e1aa2`, the integrator's step 4 commit with green hooks.
The scratch Core checkout used its existing Home Assistant 2027.1.0.dev0
environment. The local repository gates used the pinned 2026.11.0 environment.

### Core harness

`script.translations develop --all` generated the English component
translations. The combined run reported `67 passed, 5 warnings in 5.35s`.
All 67 cases also passed in separate pytest processes with separate temporary
directories. Core Ruff check and format passed on all 20 files, and Core
Pylint exited successfully. The combined and isolated test logs contained no
deprecation warning from the component. The deprecations came from Core's
HTTP server and `backoff`.

| Component file | Covered lines | Statements | Line coverage |
| --- | ---: | ---: | ---: |
| `__init__.py` | 71 | 71 | 100% |
| `commands.py` | 42 | 42 | 100% |
| `config_flow.py` | 122 | 122 | 100% |
| `const.py` | 18 | 18 | 100% |
| `devices.py` | 32 | 32 | 100% |
| `entity.py` | 105 | 107 | 98.13% |
| `entry.py` | 75 | 75 | 100% |
| `exceptions.py` | 13 | 13 | 100% |
| `platform_setup.py` | 34 | 34 | 100% |
| `registry.py` | 15 | 15 | 100% |
| `runtime.py` | 18 | 18 | 100% |
| `serial.py` | 6 | 6 | 100% |
| `switch.py` | 50 | 50 | 100% |
| `unique_ids.py` | 8 | 8 | 100% |
| **Total** | **609** | **611** | **99.67%** |

Core covered 118 of 122 branches. `wc -l` on the exported PR 1 component
measured 1,463 Python lines at `0cbf577` and 1,447 at `a4e1aa2`. With the
component JSON and YAML, the totals were 1,656 and 1,640 lines.

### Export rows 1–29 against `0cbf577`

Rows 1–3 and 28–29 exported strictly. Rows 5–27 required dependency closure.
Row 4 produced the same 26 health translation diagnostics on both revisions.
Filtering those diagnostics for the scratch comparison let both row 4
packages import. The closure imports reproduced the same missing `FEATURES`
in rows 5–7 and missing `CONF_EXCLUDED` in rows 8–19. The other packages
imported on both revisions.

File sets, dependency closure lists, translation strings, manifests, icons,
quality claims, exported tests, and snapshots matched in every row. The
component differences were confined to `config_flow.py`, `devices.py`,
`entry.py`, `platform_setup.py`, and `registry.py` across the sweep, plus
`replaced.py` in rows 25–29. The diffs contain the MAC comment, default area
suggestion, validation and form changes, schema and planner simplifications,
and the replacement repair retry. Every row kept certificate visibility
conditional on HTTPS and used Home Assistant's schema markers. None imported
the deprecated Home Assistant sentinel aliases. The existing `brands: todo`
still blocks hassfest submission for PR 1.

### Repository gates

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 84 passed and four snapshots matched |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py` | 203 passed |
| `uv run --frozen python scripts/check_coverage.py` | Passed for 71 modules using the integrator's refreshed step 3b report. `replaced.py` reached 100% |
| `uv run --frozen mypy` | No issues in 242 source files |
| `uv run --frozen ruff check` and `uv run --frozen ruff format --check` | All checks passed and 312 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |
| Entity names, compatibility generation, and library ref checks | Passed |
| Local full custom suite and `tests/test_core_pr1.py` | The sandbox denied the fake server's loopback bind in both runs |
| Local `uv run --frozen prek run --all-files` | The sandbox stopped `end-of-file-fixer` at the read-only quality-scale skill file |
| Integrator full suite and hooks | 2,526 passed with green hooks at `d091de0`. The step 4 documentation commit also passed hooks |

STEP 5 READY: docs: record final PR 1 verification

Record the Core harness results and the 29-row export comparison so the
integrator can verify the final PR 1 scope and distinguish the baseline
diagnostics from the changes in this work package.

WP P.23f STATUS: DONE | head a4e1aa2 (integrator commits) | PR 1 passed 67 Core tests together and individually, and the 29 export rows matched the expected changes.
