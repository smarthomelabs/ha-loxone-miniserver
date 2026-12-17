# WP P.23d — Core PR 1 final fixes

Work package `wt/opencode/P.23d-codex-prompt.md`, based on `3c88fd2`.

## Step 1 — Reauthentication translation ownership

The exporter leaves `config.abort.reauth_successful` to the `homeassistant`
domain. Home Assistant 2026.11.0 also supplies that domain for the default
reauth success result. The custom build keeps its existing translation
sources and generated files. `already_configured` still resolves to “Device
is already configured” through the common key because the duplicate-entry
helper uses the integration's translation domain. The compiled PR 1 config
abort keys have no overlap with the compiled `homeassistant` config abort
keys. The distinct reconfigure text still ships from row 3.

Core verification used a copy of the existing core checkout under `/tmp`
and the checkout's existing `.venv`. These commands ran from the integration
worktree with `CORE_COPY` pointing to that copy and `CORE_PYTHON` to the venv
interpreter.

```bash
UV_OFFLINE=1 uv run --frozen python scripts/export_core.py --pr 1 --dest "$CORE_COPY"
cd "$CORE_COPY"
"$CORE_PYTHON" -m script.translations develop --all
"$CORE_PYTHON" -m pytest -q -p no:cacheprovider tests/components/loxone_miniserver
```

The baseline reported `77 passed, 3 errors in 1.84s`. Each error came from
Core's teardown check for the duplicate reauth success translation. The fixed
export compiled all translations and reported `77 passed in 1.83s`.

Both exporter regressions were proved non-vacuous with `prove_nonvacuous.sh`
and a reverse patch that restored the reauth translation. Each reported one
failure with the patch and one pass after its removal.

- `tests/test_export_core.py::test_real_pr1_drops_the_strings_no_exported_step_reaches`
- `tests/test_export_core.py::test_reload_and_abort_reasons_follow_the_steps_the_flow_spells`

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 87 passed, four snapshots passed |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 166 passed. The PR 1 subprocess smoke test failed because the sandbox denied the fake server's loopback bind. |
| `uv run --frozen mypy` | No issues in 236 source files |
| `uv run --frozen ruff check` | All checks passed |
| `uv run --frozen ruff format --check` | 306 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |
| Frozen full suite with `-p no:cacheprovider --maxfail=1` | The sandbox denied the fake server's loopback bind during DHCP fixture setup |
| `uv run --frozen python scripts/check_coverage.py "$COVERAGE_JSON"` | No report was produced by the stopped full-suite run |

STEP 1 READY: strings: use the shared reauthentication success text in core exports

Home Assistant's default reauthentication abort already selects the shared
translation domain. Omit the duplicate from core exports so the reauth tests
pass Core's translation check, and retain the translations the custom build
and later export rows carry.

The integrator committed step 1 as `2f397f3` and reported green hooks and
2,490 passing tests for the full suite.

## Step 2 — Quality claims and member scheduling

- PR 1's `docs-triggers` exemption now says the integration provides no
  triggers. The `icon-translations` claim stays `todo` through the early rows
  and becomes `done` in row 5. Rows 1 through 3 export without icons, and
  row 5 exports sensor icons with `--with-closure`. Row 4 still reports its
  existing missing health sensor translations with that option.
- `NamedPart` is scheduled with `contact_device_info` in row 4. PR 1 has
  neither definition, and the next exportable row contains both.
- The flow-source comment describes when a flow can set its unique ID while
  another flow is in progress. The source and regenerated custom config flow
  both match their step 1 Python ASTs.

`prove_nonvacuous.sh` caught the old PR 1 claims, the early icon claim, and
`NamedPart` leaking into PR 1. Each of the three tests failed with the step 1
map restored and passed with the new map. The row 5 `NamedPart` case failed
when its schedule was moved to row 6 and passed after restoring row 4.

| Gate | Result |
| --- | --- |
| PR 1 Core harness, using the step 1 commands | All translations compiled, 77 passed in 2.85s |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 87 passed, four snapshots passed |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 168 passed. The PR 1 subprocess smoke test failed because the sandbox denied the fake server's loopback bind. |
| Custom quality-scale docs and icon checks | `test_docs_sections` and `test_no_attr_icon_and_mdi_icons_exist` passed against the cached rule text and icon list |
| `uv run --frozen python scripts/check_coverage.py` | Passed for 71 modules using the integrator's step 1 coverage report |
| `uv run --frozen mypy` | No issues in 236 source files |
| `uv run --frozen ruff check` | All checks passed |
| `uv run --frozen ruff format --check` | 306 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |

STEP 2 READY: core: align quality claims and contact typing with export rows

Make the trigger exemption describe the switch-only export and defer the icon
translation claim until the sensor icons ship. Schedule the contact protocol
with the helper that uses it and describe the flow-source flag in terms that
apply before discovery is added.

The integrator committed step 2 as `8918a76` and reported green hooks and
2,492 passing tests for the full suite.

## Step 3 — Schedule builder refusals with light

Row 7 adds the first builders that can raise `LoxoneArgumentError`, including
the light effect builder's `command_change_mood` call. The `loxone_command`
decorator, its switch uses, and the moved `test_builder_refusal.py` all start
in that row. The exporter now handles a feature marker on a single-line
decorator by dropping the decorator line and keeping the method. The source
and generated custom switch ASTs match the step 2 commit. The local switch
alias is still used by the moved test's schema patch.

All three `test_builder_refusal_support_starts_with_light` cases failed with
the previous scheduling restored by `prove_nonvacuous.sh` and passed with the
change. The moved refusal test passed in `tests_core`. The scratch row 7 Core
export with dependencies included stops during import because `features.py`
expects `FEATURES` in `const.py`. The step 2 commit reproduced the same error.
The scratch row 8 check stops during import on `CONF_EXCLUDED` in `const.py`.

PR 1 Core verification used the step 1 export and translation commands and
ran pytest under line coverage with only the exported integration tests.

```bash
"$CORE_PYTHON" -m coverage run --include='homeassistant/components/loxone_miniserver/*' \
  -m pytest -q -p no:cacheprovider tests/components/loxone_miniserver
"$CORE_PYTHON" -m coverage json -o ../step3-core-coverage.json
```

All 76 tests passed. `commands.py` covered 46 of 47 lines (97.87%), and the
export covered 714 of 721 lines (99.03%) overall.

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 88 passed, four snapshots passed |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 171 passed. The PR 1 subprocess smoke test failed because the sandbox denied the fake server's loopback bind. |
| `uv run --frozen python scripts/check_coverage.py` | Passed for 71 modules using the integrator's step 2 coverage report |
| `uv run --frozen mypy` | No issues in 237 source files |
| `uv run --frozen ruff check` | All checks passed |
| `uv run --frozen ruff format --check` | 307 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |

STEP 3 READY: core: defer builder refusal support to the light export

Start the decorator and its exported test with the light builders that can
raise a library argument error. Keep PR 1's switch methods and their command
error translation in the earlier export.

The integrator committed step 3 as `b2f8dce` and reported green hooks and
2,495 passing tests for the full suite. Isolated collection from that commit
found 87 core-layout tests. The earlier 88-pass run overlapped the regression
probe that temporarily restored the refusal test in its old location.

## Step 4 — PR 1 code and test cleanup

- `UnregisteredIdError` starts with the row 4 ID builders. The sensor value
  accessor and its description field start in row 5. The entity's entry
  accessor starts with climate in row 10. The platform callback cache and
  `UnknownEntryVersionError` start with dynamic devices and migration in row
  24. Verified the retained definitions in the first exportable rows.
- Entry setup and unload use the registered platform tuple directly. The
  mutable copy and entry-module alias are gone, and tests that narrow the
  platform set patch the tuple where setup reads it. Home Assistant now calls
  the session close and event unsubscribe once through `async_on_unload`.
- Removed the entity ID change override and the test-only `async_send`
  verification switch. The read-back test now sends a command without a
  verification request and still checks that no unverified signal is emitted.
- The identity helper takes a Home Assistant instance from row 8, when repair
  hooks use it. The login flow uses the probe guaranteed by successful
  `connect()`. The decorator uses a typed cast for its entity argument, the
  reload test reads the entry from the config-entry registry, and the flow
  log assertion uses the integration domain.
- The switch seed test returns a confirmed snapshot value with an empty
  initial stream. It asserts the seeded switch turns on and the other switch
  starts unknown. The unload test tracks closes and each event unsubscribe
  on the fake session.

`prove_nonvacuous.sh` failed each updated assertion with the defect restored
and passed it after removal. The probes skipped applying the snapshot value,
closed the session twice, and exported `UnknownEntryVersionError` early.

| Gate | Result |
| --- | --- |
| PR 1 Core harness, using the step 1 commands | All translations compiled and all 76 tests passed |
| Core Ruff check and format | All checks passed, 20 files already formatted |
| PR 1 line coverage from the exported suite, using the step 3 commands | 693 of 696 lines (99.57%). `commands.py` 44 of 44, `config_flow.py` 126 of 126, and `entity.py` 113 of 115. |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 87 passed, four snapshots passed |
| Core layout, unique ID and quality-scale suites together | 184 passed, one skipped. The config-flow translation fixture hit the sandbox's loopback restriction. |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 171 passed. The PR 1 subprocess smoke test hit the sandbox's loopback restriction. |
| `uv run --frozen python scripts/check_coverage.py` | Passed for 71 modules using the integrator's step 3 coverage report |
| `uv run --frozen mypy` | No issues in 237 source files |
| `uv run --frozen ruff check` and `uv run --frozen ruff format --check` | All checks passed, 307 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |

STEP 4 READY: core: trim PR 1 setup and entity code to active paths

Ship shared helpers with the features that use them. Let Home Assistant own
session cleanup, remove test-only production paths and suppressions, and
exercise the entity's initial state through the session snapshot.

The integrator committed step 4 as `8b9c868` and reported green hooks and
2,495 passing tests. The fresh branch coverage report put the generated
core config flow at 99.59%. Its sole missing arc was `334 -> 336`.

## Step 4b — Login cleanup coverage

The missing arc would fall through from the cleanup guard to the second
identity check without constructing a session. A probe or constructor
failure returns a form error or aborts, so it cannot take that arc. The
login helper now registers `session.close` with an `AsyncExitStack` as soon
as construction succeeds. The existing error handler still maps probe,
constructor and connect failures. Cleanup stays outside that handler and
finishes before the second identity check.

The same 27 config-flow and reauth tests passed before and after the change
with frozen pytest, `--cov-branch`, and `-p no:cacheprovider`. In the
generated module, `_async_validate` went from 24 of 24 lines and one of two
branch exits covered to 23 of 23 lines and zero branch exits. The missing
arc disappeared, and the module's total branch exits fell from 44 to 42.

The core-layout suite and two PR 1 exporter checks passed all 89 tests with
four snapshots. Core compiled translations, passed all 76 PR 1 tests, and
passed Ruff check and format. The frozen repository Ruff, mypy, custom build,
complete strings, and supported controls checks passed. The full-suite
coverage gate awaits a fresh report from the integrator because the sandbox
denies the full suite's fake server loopback bind.

STEP 4b READY: config-flow: register login cleanup after client construction

Register cleanup for the client that was actually constructed. This keeps
cleanup outside login error mapping and removes the unreachable fallthrough
that lowered branch coverage for the custom config flow.

The integrator committed step 4b as `c4184d6` and reported green hooks,
2,495 passing tests, and a passing repository coverage gate.

## Step 5 — Export guard and entity attributes

The export guard recognizes uppercase letter-and-number IDs with a dot or
hyphen, such as `I.7` and `J-2`. PR 1 passes with the existing exceptions,
which name keys for the older room controller in `climate.py` and
`strings.json`. The tests verify that an exception applies only to its
original file and full trimmed line, and that the guard reports a reference
alongside an earlier quality-scale error in the same failure.

PR 1 now returns a direct `dict(...)` copy of the platform attributes. Row 21
and the custom build merge the shared attributes afterward, preserving key
order and the shared values' precedence.

All five `prove_nonvacuous.sh` runs failed with their defects and passed
after restoration. The probes removed the new ID pattern, let an exception
apply in every file, let an exception match a line prefix, discarded the
earlier export error, and restored the one-item dictionary unpacking.

| Gate | Result |
| --- | --- |
| PR 1 Core harness, using the step 1 commands | All translations compiled and all 76 tests passed |
| Core Ruff check and format | All checks passed, 20 files already formatted |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 87 passed, four snapshots passed |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 174 passed. The sandbox denied the fake server's loopback bind in the PR 1 subprocess smoke test. |
| `uv run --frozen python scripts/check_coverage.py` | Passed for 71 modules using the integrator's step 4b coverage report |
| `uv run --frozen mypy` | No issues in 237 source files |
| `uv run --frozen ruff check` and `uv run --frozen ruff format --check` | All checks passed, 307 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |

STEP 5 READY: core: catch short internal references and simplify entity attributes

Reject short internal IDs and test the file-and-line exception scope and
diagnostic aggregation. Use a direct dictionary copy for PR 1 attributes
and keep the shared attribute merge with the row that introduces it.

The integrator committed step 5 as `4ef8edf` and reported green hooks,
2,498 passing tests, and a passing repository coverage gate.

## Step 6 — Final verification

Core Pylint flagged the snapshot test's timestamp. The test now uses Home
Assistant's `dt_util.utcnow()`. The final PR 1 export passed Core Ruff check,
Ruff format, and Pylint on all 20 Python files. Core compiled all translations
and passed 76 tests together and 76 of 76 in separate pytest processes.

The Core commands below ran in the temporary checkout after the step 1
export and translation commands. Coverage measured the exported component
while running only its exported tests.

```bash
"$CORE_PYTHON" -m pytest -q -p no:cacheprovider tests/components/loxone_miniserver
"$CORE_PYTHON" -m coverage run --branch --include='homeassistant/components/loxone_miniserver/*' \
  -m pytest -q -p no:cacheprovider tests/components/loxone_miniserver
"$CORE_PYTHON" -m coverage json -o ../step6-core-coverage-final.json
"$CORE_PYTHON" -m ruff check --no-cache homeassistant/components/loxone_miniserver tests/components/loxone_miniserver
"$CORE_PYTHON" -m ruff format --check --no-cache homeassistant/components/loxone_miniserver tests/components/loxone_miniserver
"$CORE_PYTHON" -m pylint --rcfile=pyproject.toml homeassistant/components/loxone_miniserver tests/components/loxone_miniserver
```

### PR 1 coverage and size

| Component file | Covered lines | Statements | Line coverage |
| --- | ---: | ---: | ---: |
| `__init__.py` | 71 | 71 | 100% |
| `commands.py` | 44 | 44 | 100% |
| `config_flow.py` | 126 | 126 | 100% |
| `const.py` | 24 | 24 | 100% |
| `devices.py` | 36 | 36 | 100% |
| `entity.py` | 113 | 115 | 98.26% |
| `entry.py` | 79 | 80 | 98.75% |
| `exceptions.py` | 13 | 13 | 100% |
| `platform_setup.py` | 56 | 56 | 100% |
| `registry.py` | 41 | 41 | 100% |
| `runtime.py` | 22 | 22 | 100% |
| `serial.py` | 6 | 6 | 100% |
| `switch.py` | 54 | 54 | 100% |
| `unique_ids.py` | 8 | 8 | 100% |
| **Total** | **693** | **696** | **99.57%** |

Branch coverage was 135 of 140 (96.43%). The `wc -l` totals count the
exported files before generated Core translations.

| Export files | `main` (`3c88fd2`) | Final |
| --- | ---: | ---: |
| Component Python | 1,759 | 1,666 |
| Component JSON and YAML | 194 | 193 |
| **Component total** | **1,953** | **1,859** |
| Test Python | 2,320 | 2,324 |
| **Entire export** | **4,273** | **4,183** |

### Rows 1–29 against `main`

Rows 1–3 and 28–29 exported strictly on both trees. Rows 5–27 exported with
dependency closure. Row 4 still reports the same 26 missing health sensor
translations with closure. For the structural comparison only, a scratch
probe filtered those same diagnostics on each side so row 4's members,
tests, strings and claims could be compared.

| Compared | Differences |
| --- | --- |
| Later-row members | `NamedPart` and `UnregisteredIdError` start at 4, the described-value accessor and its description members at 5, `loxone_command` at 7, the entity entry accessor at 10, and the platform callback cache and `UnknownEntryVersionError` at 24. |
| Deleted members | The redundant entity ID change override, mutable platform copy, and duplicate unload subscription list leave all rows. |
| Tests | The builder-refusal test moves from `test_switch.py` to `test_builder_refusal.py` and starts in row 7. Other test names and snapshots match. |
| Strings | The shared `config.abort.reauth_successful` translation leaves the integration payload. All other leaves match. |
| Claims | The trigger exemption has accurate wording. The icon claim starts in row 5. All other claims match. |

### Repository gates

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 87 passed, four snapshots passed |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 174 passed. The sandbox denied the fake server's loopback bind in the PR 1 subprocess smoke test. |
| `uv run --frozen python scripts/check_coverage.py` | 71 modules passed using the integrator's step 5 full-suite coverage report |
| `uv run --frozen mypy` | No issues in 237 source files |
| `uv run --frozen ruff check` and `uv run --frozen ruff format --check` | All checks passed, 307 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |

STEP 6 READY: tests: use Home Assistant's UTC helper and record final export verification

Use the Core-approved timestamp helper in the snapshot-seeding test. Record
the final Core test, coverage, lint and size results and the 29-row comparison
so the integrator can review the PR 1 export against `main`.

WP P.23d STATUS: DONE | head (integrator commits; see git log) | PR 1 passes all 76 Core tests together and alone, every component file exceeds 95% line coverage, and all 29 rows match the planned changes.
