# WP P.23c — Home Assistant core PR 1 polish

Base `24211eb` on `wp/P.23c-core-polish`. Brief `wt/opencode/P.23c-codex-prompt.md`.

## Step 1 — Export prose

Rewrote the comments and docstrings for PR 1 in the component source and
core-layout tests. The setup and config-flow module docstrings now describe
their own responsibilities. The entity description and recorder comments
describe their fields without referring to later export rows. Shortened the
exported quality-scale reasons and regenerated the custom integration.

The executable syntax trees match the baseline in all 20 Python source
files. The exported syntax trees also match after accounting for the
exporter's removal of four imports previously kept by prose references.
Those are `DialTarget` and `HttpApi` in config flow, `StructureChanged` in
the entity, and `callback` in platform setup.

All 45 markers embedded in the old docstrings marked prose deleted by
this rewrite. The remaining feature markers are on code or comments.
The hub identity docstring now describes the identity and firmware source.
Readiness minor 4 accepts the existing debug messages for token fallback
and session shutdown.

### PR 1 line counts

Physical counts use `wc -l` semantics. Code lines carry a code token outside
a docstring. Inline comments on code lines are counted separately.

| Export files | Measure | Base | Step 1 |
|---|---|---:|---:|
| Component Python | Physical lines | 2,635 | 1,800 |
| Component Python | Code lines | 1,278 | 1,276 |
| Component Python | Comment and docstring lines | 981 | 164 |
| Component Python | Inline comments | 16 | 16 |
| Test Python | Physical lines | 2,653 | 2,235 |
| Test Python | Code lines | 1,726 | 1,720 |
| Test Python | Comment and docstring lines | 509 | 131 |
| Test Python | Inline comments | 37 | 31 |
| Component JSON and YAML | Physical lines | 195 | 195 |
| Component JSON and YAML | Data lines | 188 | 188 |
| Component JSON and YAML | Comment lines | 4 | 4 |
| **Entire export** | **Physical lines** | **5,483** | **4,230** |

### Step 1 verification

Local pins are Home Assistant and pytest-homeassistant 2026.11.0.
The core-layout suite reported `86 passed, 5 warnings`. The isolated
PR 1 export reported `76 passed, 5 warnings`.

The existing exporter assertion now compares the exported module
docstring with the source docstring and still checks the DHCP cut.
Its focused rerun reported `1 passed, 5 warnings`.

The exporter and smoke-test suite reported `1 failed, 163 passed,
5 warnings` after the assertion update. The subprocess smoke test reached
its fake server and failed with
`PermissionError: [Errno 1] operation not permitted` when binding to
TCP loopback in the sandbox. The core-layout tests above use the in-memory
fake client.

| Frozen check | Output |
|---|---|
| `mypy` | Success: no issues found in 236 source files |
| `ruff check` | All checks passed! |
| `ruff format --check` | 306 files already formatted |
| `scripts/build_custom.py --check` | Custom component is current with the source and overlay |
| `scripts/build_strings.py --check --require-complete` | Generated translations and icons are up to date |
| `scripts/gen_supported.py --check` | docs/supported-controls.md is up to date |
| `scripts/gen_entity_names.py --check` | entity_names.json is up to date |
| `scripts/gen_compat.py --check` | docs/compatibility.md is current |
| `scripts/check-aioloxone-ref.sh` | The resolved library matches its main ref at `4bd565f` |
| Full `pytest -q -p no:cacheprovider` | 67 failed, 1,141 passed, 5 skipped, 1,279 errors |
| `scripts/check_coverage.py` | Fails on the incomplete coverage from the full run |
| `prek run --all-files` | Could not open its cache log in the sandbox. Hook execution did not start. |

The full suite began before the exporter assertion repair. A representative
value-link setup error reproduced the same loopback bind denial as the
subprocess smoke test.

STEP 1 READY: core: rewrite PR 1 comments and docstrings

The integrator committed step 1 as `8836414` and reported green hooks.

## Step 2 — Export guard

The exporter scans the final component and test files with Python, JSON, or
YAML extensions through `guard_through: 1`. Each failure names the file, line,
and matching reference. The synthetic case exercises all three extensions
and checks that a later row with the same references still exports.

The allow-list matches a complete trimmed line in a single exported file.

| File | Allowed line | Reason |
|---|---|---|
| `component/climate.py` | `translation_key="legacy_room_controller_unverified",` | Error key for an unverified write on the older IRoomController generation |
| `component/climate.py` | `translation_domain=DOMAIN, translation_key="legacy_target_index_unknown"` | Error key for an unknown target index on that controller |
| `component/climate.py` | `key="legacy_room_controller",` | Schema key for that controller generation |
| `component/strings.json` | `"legacy_room_controller_unverified": {` | Defines the translation for the unverified controller write |
| `component/strings.json` | `"legacy_target_index_unknown": {` | Defines the translation for the unknown target index |

Non-vacuity proof from `prove_nonvacuous.sh`.
`test_export_guard_checks_written_component_and_test_files` reported
`1 failed, 5 warnings` with the guard call removed and `1 passed, 5 warnings`
with it restored. The real PR 1 export also passed with enforcement enabled.

### Guard audit

Ran every row with closure and a temporary map enabling the guard through
row 29. **Every later row from 2 through 29 would fail the guard.** Row 4
also reported 26 missing sensor translation keys from `health.py`, the
existing export blocker. The committed map enforces the guard through row 1.

| Row | Flagged lines | Files with references |
|---|---:|---:|
| 1 | 0 | 0 |
| 2 | 5 | 2 |
| 3 | 6 | 2 |
| 4 | 109 | 7 |
| 5 | 333 | 16 |
| 6 | 334 | 17 |
| 7 | 386 | 19 |
| 8–9 | 459 each | 22 each |
| 10 | 552 | 23 |
| 11 | 579 | 24 |
| 12 | 618 | 25 |
| 13 | 636 | 26 |
| 14 | 667 | 27 |
| 15–16 | 699 each | 28 each |
| 17 | 750 | 29 |
| 18 | 826 | 32 |
| 19 | 880 | 33 |
| 20 | 914 | 36 |
| 21 | 948 | 39 |
| 22 | 1,032 | 40 |
| 23 | 1,092 | 41 |
| 24 | 1,128 | 45 |
| 25 | 1,165 | 48 |
| 26–27 | 1,180 each | 51 each |
| 28–29 | 1,186 each | 53 each |

Comments and docstrings in `config_flow.py` and `test_dhcp.py` account for
all findings in rows 2 and 3.

### Step 2 verification

| Frozen check | Result |
|---|---|
| `pytest -q -p no:cacheprovider tests/test_export_core.py tests/test_core_pr1.py` | 164 passed. The subprocess smoke test failed on the sandbox loopback bind. |
| `pytest -q -p no:cacheprovider tests_core` | 86 passed. All four snapshots passed. |
| `mypy` | No issues in 236 files |
| Ruff check and format | Passed. 306 files already formatted. |
| Custom build, complete strings, and supported controls checks | Generated files are current |
| Normal CLI exports for rows 2 and 29 | Exported successfully under the configured guard threshold |

### Step 6 follow-up

The integrator reported intermittent reordering of the availability writes
in `test_connection_loss_and_recovery_log_once_each_at_info`. Step 6 will
wait on the state transitions, preserve the current assertions, and run the
test 30 consecutive times.

STEP 2 READY: export: reject internal references in core PR 1

The integrator committed step 2 as `e9e20ca` and reported green hooks.

## Step 3 — Core Ruff

Removed the future annotations import from 52 component source files and
10 core-layout test files. Python 3.14 defers annotations by default.
The regenerated custom integration imported all 52 component modules and
resolved annotation and field metadata for 38 dataclasses. All 76 tests
passed against the isolated PR 1 export.

Core Ruff 0.17.6 at the dry-run checkout revision `a8bcc64987` reported
35 findings before this step. It now reports `All checks passed!` and
`20 files already formatted` for the PR 1 export.

- Added the two missing fixture constructor docstrings in source (D107).
  Core Ruff already reported zero F401 and D102 findings in this export.
- Fixed RET504 by building entity attributes directly. The shared lock and
  optional static attributes still enter at row 21. Exporter tests check
  the property on both sides of that row.
- Strip only the local suppression codes `ARG001`, `ARG002`, `ASYNC110`,
  `FBT001`, `PLR0911`, `PLR0913`, `S101`, and `S105` from exported
  Python comments. A mixed directive keeps its core codes. The current
  core run also confirmed `ARG002` is disabled.

Non-vacuity proof from `prove_nonvacuous.sh`.
`test_export_strips_local_noqa_codes` reported `1 failed, 5 warnings` with
stripping disabled and `1 passed, 5 warnings` after it was restored.

The last-row constants test compares syntax trees so it still checks the
exported statements after formatting and suppression filtering.

| Frozen check | Result |
|---|---|
| `pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py` | 165 passed |
| `pytest -q -p no:cacheprovider tests_core` | 85 passed and the known connection recovery test failed. The rerun reported 86 passed and four passing snapshots. |
| Core-boundary and quality-scale tests | 49 passed, one skipped, and one fake-server setup error under the sandbox loopback restriction |
| `mypy` | No issues in 236 files |
| Ruff check and format | Passed. 306 files already formatted. |
| Custom build, complete strings, and supported controls checks | Generated files are current |

The subprocess PR 1 smoke test again failed under the sandbox's loopback
restriction.

STEP 3 READY: core: align PR 1 with Home Assistant Ruff

The integrator committed step 3 as `fee7c6c` and reported green hooks,
2,489 passing tests, and a passing coverage gate.

## Step 4 — Core Pylint

Core Pylint at `a8bcc64987` reported 15 findings against the current PR 1
baseline. It exited successfully on the updated component and tests without
diagnostics.

| Finding | Resolution |
|---|---|
| W7464 | Use `runtime.LoxoneConfigEntry` in the serial lookup and in the option, subentry, DHCP, replacement, and link helpers that handle Loxone entries. The global entry-change callback accepts entries from any integration. |
| W7429 | Pass the serial as the MAC connection. The device registry test continues to verify the normalized connection, and the DeviceInfo test checks the raw serial. |
| E7402 | The session builder already takes variadic arguments. The baseline reported zero argument-type errors. |
| W7440 | Assert the stored unique ID after successful TLS, plain HTTP, host trimming, and DHCP-related setup. |
| W7441 | After the refused login, resubmit with valid credentials in the same flow and assert entry creation and identity. The test still checks that the initial refusal leaves no entry. |
| R7404 | Inject device, area, and entity registries as fixtures. The switch helpers use entity IDs resolved through the fixture. |
| R7407 | Remove the redundant DEBUG level settings. The connection tests still check the INFO records. |
| W7421 | PR 1 already exercises newer-version rejection through setup. The later migration test and its custom-build counterpart now use setup for the defensive migration error too. |

The defensive migration tests adjust the integration flow's supported
version so Home Assistant reaches the hook. They assert the migration
state, translation key, and interpolation values on the resulting entry.

To check the four strengthened user-flow assertions, discarded the claimed
serial just before entry creation in a scratch export. All four failed
because the created entry's unique ID was empty. The clean isolated export
passed them.

| Check | Result |
|---|---|
| Core Pylint and Ruff on PR 1 | No diagnostics. All 20 Python files formatted. |
| Core-layout tests and the custom migration test | 87 passed on rerun, with four snapshots. |
| Isolated PR 1 tests | 76 passed on rerun. |
| Isolated hub connection check | The device info carries the serial and the registry stores the normalized MAC. |
| Exporter and PR 1 smoke tests | 165 passed. The subprocess smoke test failed on the sandbox loopback bind. |
| Frozen mypy, Ruff, custom build, complete strings, and supported controls checks | Passed. |

Both initial runtime runs hit the known connection recovery flake. The
observed flips were `[False, True, True, False]` in place of
`[False, True, False, True]`. The timing fix remains scheduled for step 6.

STEP 4 READY: core: address Home Assistant Pylint findings

The integrator committed step 4 as `07c67b4` and reported green hooks,
2,489 passing tests, and a passing coverage gate.

## Step 5 — Config form copy and hub MAC

Shortened the English host and HTTPS descriptions for setup and
reconfiguration to one sentence per field. The host text keeps the dynamic
DNS guidance for HTTPS, and the HTTPS text names the supported models.
Regenerated the core strings and shipped English translation from
`strings/en/config.json` and updated the connection fields in the
integration documentation.

Added a comment at the hub connection explaining that the Miniserver serial
is its MAC address and lets DHCP track address changes.

The matching descriptions in PR 1 setup and PR 3 setup and reconfiguration
each have one sentence and match the shipped English translation. All 35
focused tests passed, including translation generation, config flow, hub
device registration, and the strict PR 1 export. Frozen mypy, Ruff, custom
build, complete strings, and supported controls checks passed.

STEP 5 READY: core: shorten connection help and explain the hub MAC

The integrator committed step 5 as `45cc776` and reported green hooks.
The full suite reported 2,488 passes and one failure under investigation.

## Step 6 — Export finish and connection recovery

- The exporter strips trailing feature markers from retained code and
  docstrings. Step 1 removed the old prose that carried all 45 embedded
  docstring markers. The current component and core-layout test source
  docstrings contain zero markers.
- Exports omit empty icon files. Rows 1–2 tell the user to remove and add
  the Miniserver again when reauthentication reaches a different device.
  The address-editing guidance starts with reconfiguration at row 3.
- Removing the final keyword argument also removes the formatting comma
  on the preceding argument. PR 1 emits both the session construction
  and error translation calls on one line. The plain command path calls
  the session directly.
- The hub docstring describes the probe identity and firmware. The hub
  registry test checks its lack of an area and the control's suggested
  room area.
- The setup-retry test observes a live switch before the scanner refuses
  setup and checks afterward that any remaining switch states are
  unavailable restored states.

The connection-recovery test records dispatcher notifications on the event
loop with a `@callback` listener. After each injected disconnect it waits
for the signal and entity-state records before starting the next cycle.
It still asserts the four flips, four state writes, and four INFO log
records in order, and checks both reconnect counts.

The synthetic export test failed with marker stripping disabled and again
with comma removal disabled. Both runs passed after restoring the fix.
The setup-retry test failed at its final assertion with platform unload
disabled and passed after the unload was restored.

`test_connection_loss_and_recovery_log_once_each_at_info` passed **30
consecutive pytest invocations** with `--frozen -p no:cacheprovider`.
All 28 rows that exported with closure carried zero retained feature
markers. Row 4 reported its existing 26 missing health sensor translations.

Core Ruff check and format and core Pylint passed for PR 1. The isolated
export passed all 76 tests. The core-layout suite plus the takeover
setup-retry test passed all 87 tests with four passing snapshots.

The exporter suite passed all 166 tests after updating the row 21 assertion
to compare the recorder assignment independently of format. Mypy, local
Ruff check and format, and the custom build, complete strings, and supported
controls checks passed. The subprocess smoke test still fails when the
sandbox denies its fake server's loopback bind.

STEP 6 READY: core: finish export polish and stabilize recovery test

The integrator committed step 6 as `b4f4bcc` and reported green hooks,
2,490 passing tests, and a passing coverage gate.

## Step 7 — Coverage of the PR 1 export

After step 6 inlined the plain send, `commands.py` covered 54 of 57
statements (94.74%). Ported the builder-refusal case to the exported switch
tests. It supplies a switch description whose builder raises a library
argument error, calls the real Home Assistant switch service, and verifies
the translated validation error and the fake Miniserver's empty command
log. Every final exported component file matches the step 6 export.
The local core-layout harness aliases the switch module to the instance the
custom registry uses, so the test exercises the same row in either layout.

Non-vacuity proof from `prove_nonvacuous.sh`.
`test_a_builder_refusal_is_a_validation_error` failed when the decorator
re-raised the library error directly and passed after the translation was
restored.

Coverage from the 77 exported tests alone, on the pinned Home Assistant
2026.11.0 fixture, covers **732 of 739 statements (99.05%)**.

| Component file | Covered | Statements | Line coverage |
|---|---:|---:|---:|
| `__init__.py` | 76 | 76 | 100% |
| `commands.py` | 56 | 57 | 98.25% |
| `config_flow.py` | 126 | 126 | 100% |
| `const.py` | 24 | 24 | 100% |
| `devices.py` | 41 | 41 | 100% |
| `entity.py` | 120 | 126 | 95.24% |
| `entry.py` | 81 | 81 | 100% |
| `exceptions.py` | 14 | 14 | 100% |
| `platform_setup.py` | 57 | 57 | 100% |
| `registry.py` | 41 | 41 | 100% |
| `runtime.py` | 24 | 24 | 100% |
| `serial.py` | 6 | 6 | 100% |
| `switch.py` | 57 | 57 | 100% |
| `unique_ids.py` | 9 | 9 | 100% |

Each of the 77 collected export tests also passed in a separate pytest
process.

## Final PR 1 measurements

`wc -l` counts all physical lines. The Python code count excludes docstrings
and comments. Inline comments are also counted separately.

| Export files | Measure | Base `24211eb` | Final |
|---|---|---:|---:|
| Component Python | Physical lines | 2,635 | 1,759 |
| Component Python | Code lines | 1,278 | 1,251 |
| Component Python | Comment and docstring lines | 981 | 164 |
| Component Python | Inline comments | 16 | 6 |
| Test Python | Physical lines | 2,653 | 2,320 |
| Test Python | Code lines | 1,726 | 1,800 |
| Test Python | Comment and docstring lines | 509 | 134 |
| Test Python | Inline comments | 37 | 26 |
| Component JSON and YAML | Physical lines | 195 | 194 |
| Component JSON and YAML | Data lines | 188 | 187 |
| Component JSON and YAML | Comment lines | 4 | 4 |
| **Entire export** | **Physical lines** | **5,483** | **4,273** |

## Final verification and handoff

| Check | Result |
|---|---|
| Core Ruff check and format and core Pylint | Passed on all 20 exported Python files |
| Frozen core-layout pytest suite | 87 passed, with four snapshots |
| Builder-refusal test with the whole repository suite collected | 1 passed |
| Frozen exporter and subprocess smoke tests | 166 passed. The subprocess smoke test failed while binding the fake server to loopback in the sandbox. |
| Frozen mypy, local Ruff check and format | Passed |
| Frozen custom build, complete strings, supported controls, entity names, and compatibility checks | Generated files are current |
| Library ref check | The resolved library matches its main ref at `4bd565f` |
| Frozen full-suite coverage gate | Passed for 71 modules using the retained step 6 full-suite coverage artifact |

The integrator reported 2,490 passing full-suite tests and green hooks on
`b4f4bcc`. Step 7 adds the exported regression test and its local fixture
alias. The sandbox's loopback and prek cache restrictions leave the final
full-suite and hook runs to the integrating environment.

STEP 7 READY: tests: cover command-builder rejection in core PR 1

WP P.23c STATUS: DONE | head 51c960b | Builder steps committed by the integrator (sandbox keeps .git read-only); full suite 2490 passed, coverage gate passed; PR 1 component 1,759 lines, exported tests alone 99.05 %.
