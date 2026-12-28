# WP-P.27 — adopt aioloxone ErrorReason

STEP 1 (superseded) READY: integration: use aioloxone error reasons

Use the library’s `ErrorReason` members in the seven firmware, probe, lock and secured-control comparisons. Their string equality preserves the current error translations. Keep `jLocked` as a state name and keep the secured-control feature markers on the statements the exporter schedules for row 12.

Ruff check passed and Ruff format reported `6 files already formatted` for the six edited source files. `git diff --check` passed.

STEP 1 READY: integration: use aioloxone error reasons

Use the library’s `ErrorReason` members in the seven comparisons to keep the integration’s error mappings aligned with the library. Rebuild the custom tree so the shipped integration uses the same comparisons and preserves the existing translations and export feature markers.

- `python scripts/build_custom.py --check` reported the custom tree is current.
- `python scripts/build_strings.py --check --require-complete`, the bootstrap test’s command, reported that translations and icons are up to date.
- `python scripts/gen_supported.py --check` reported that `docs/supported-controls.md` is up to date.
- The bootstrap and custom-build tests that failed in the hook both passed (`2 passed, 5 warnings in 0.61s`).

Step 1 committed as `62c57fc`.

STEP 2 READY: tests: record coverage for aioloxone error mappings

Document the existing cases that reach each of the seven comparisons and assert the translated error or abort. The tests that supply literal reasons continue to exercise string equality with `ErrorReason`, so every changed branch already has a test.

| Comparison | Existing test |
| --- | --- |
| Entry setup checks the firmware floor | `tests/test_entry.py::test_firmware_below_the_floor_is_an_error_not_a_reauth` and `tests_core/loxone_miniserver/test_init.py::test_firmware_below_the_floor_is_a_friendly_error` |
| Config flow checks the firmware floor | `tests/config_flow/test_user.py::test_each_error_shows_and_then_recovers[firmware_unsupported]` and its counterpart in `tests_core/loxone_miniserver/test_config_flow.py` |
| Config flow checks an unparseable identity probe | `test_a_device_without_serial_aborts` in both user-flow test files |
| Entity command translates a lock refusal | `tests/registry/test_commands.py::test_error_translation_matches_the_specific_class_first[locked]` and `tests_core/loxone_miniserver/test_switch.py::test_a_locked_command_from_the_device_is_named` |
| Entity command translates a missing secured code | `tests/registry/test_commands.py::test_error_translation_matches_the_specific_class_first[secured-control]` |
| Raw action translates a lock refusal | `tests/services/test_send_command.py::test_every_library_failure_reaches_the_caller_translated[locked]` |
| Raw action translates a missing secured code | `tests/services/test_send_command.py::test_every_library_failure_reaches_the_caller_translated[secured]` |

The four listed Core-layout tests passed locally (`4 passed, 5 warnings in 0.55s`). The eight focused custom cases stopped at fake Miniserver startup with `PermissionError: [Errno 1] ... bind ... operation not permitted` (`2 failed, 6 errors`). No tests were added, so a new non-vacuity proof is unnecessary. The custom build, complete strings and supported-controls checks all passed again.

The integrator accepted step 2 as report-only and confirmed that all 38 custom cases passed outside the sandbox.

STEP 3 READY: changelog: note the aioloxone error reason requirement

Record the switch to `ErrorReason` under Unreleased → Changed and identify aioloxone 0.3.0 as the version that provides it. The custom tree was rebuilt in step 1 for the commit hook. Re-running the builder produced no changes, and the custom build, complete strings and supported-controls checks all passed.

Step 3 committed as `6432510`.

STEP 4 READY: docs: record ErrorReason verification

Record the repository gates and the 29-row export comparison so the pin update can be reviewed with the exact dependency blocker. The repository venv resolves `ErrorReason` from the sibling checkout at `a3346d9`. The Core venv’s installed aioloxone 0.2.0 cannot import it.

### Core harness

Exported PR 1 into a temporary copy of Core `fa6cb87440` and ran it with the Core checkout’s existing venv. The PR 1 manifest still requires `aioloxone==0.2.0`, matching the version installed in that venv.

| Check | Result |
| --- | --- |
| `python -m script.translations develop --all` | `Generated translation files for all integrations`. The integration’s `translations/en.json` was produced. |
| Core pytest with branch coverage | Exit 4 while importing the test `conftest.py`: `ImportError: cannot import name 'ErrorReason' from 'aioloxone'`. No cases or coverage file were produced, so the 95% per-file gate remains unverified. |
| Core Ruff 0.17.7 check and format | `All checks passed!` and `20 files already formatted`. |
| Core Pylint 4.2.0 | Exit 2 with three `E0611` diagnostics for `ErrorReason`, one each in `__init__.py`, `commands.py` and `config_flow.py`. |

### Export comparison

Exported rows 1–29 with closure against `94db67d` and `6432510` using the same Ruff version. All 28 exportable rows kept identical file sets, test bytes, JSON and YAML. After accounting for the intended comparison, import, constant and docstring changes, the Python syntax trees matched. Row 4 reported the same 26 missing health sensor translations at both revisions.

| Rows | Changed component files |
| --- | --- |
| 1–3, 5–7 | `__init__.py`, `entry.py`, `config_flow.py`, `commands.py` |
| 8–24 | The same four files plus `services.py`. The secured entity-command branch still first appears in row 12. |
| 25–29 | The same five files plus the reference in `issues.py`. |

`wc -l` for PR 1 measured 1,441 → 1,438 Python lines and 1,634 → 1,631 lines including JSON and YAML.

### Repository gates

The repository commands used `uv run --frozen --offline --no-sync --no-cache`. The two pytest gates used `-p no:cacheprovider --no-cov`.

| Gate | Result |
| --- | --- |
| `pytest -q tests_core` | `84 passed, 5 warnings in 7.22s`, including four passing snapshots. |
| `pytest -q tests/test_export_core.py` | `244 passed, 5 warnings in 185.03s (0:03:05)`. |
| `mypy` | `Success: no issues found in 244 source files`. |
| `ruff check` | `All checks passed!`. |
| `ruff format --check` | `314 files already formatted`. |
| `python scripts/build_custom.py --check` | The generated custom tree is current. |
| `python scripts/build_strings.py --check --require-complete` | Generated translations and icons are up to date. |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md` is up to date. |
| `python scripts/gen_entity_names.py --check` | `entity_names.json` is up to date. |
| `python scripts/gen_compat.py --check` | `docs/compatibility.md` is current. |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | The sibling checkout matches `a3346d9`. |
| `python scripts/check_coverage.py` | `Coverage gate passed for 71 modules` using the existing repository coverage report. |

The local full custom suite and all-files prek run were deferred to the integrator because the fake Miniserver requires a loopback socket. The integrator confirmed 38 focused custom cases passed. No snapshots, translation keys or dependency pins changed.

WP P.27 STATUS: BLOCKED | head 6432510 (integrator commits) | Repository gates passed and Core needs aioloxone 0.3.0 to verify pytest, coverage and Pylint.
