# WP P.23e — Core PR 1 review

Work package `wt/opencode/P.23e-codex-prompt.md`, based on `d0456fd`.

## Step 1 — Plan only the switches that PR 1 can build

- Row 4 introduces capability refusals for ventilation binary sensors. Row 6
  introduces exclusions with energy sensors. Row 7 introduces option predicates
  with lights.
- Row 20 introduces the selective-import preview planner, registry keys, and
  skipped-row records used by options cleanup. Row 25 adds the registry claim
  inputs, and row 26 adds unmatched-control reporting.
- The exported setup calls `plan_entry(structure)` and keeps the read-only
  guard. Later exports and the custom build use the same planner with the
  additional inputs. The existing switch inventory and device registry tests
  cover the setup behavior previously checked by inspecting the private plan.
  The moved tests ship with rows 4, 7, 20, and 26.
- PR 1 has 1,594 component Python lines, down from 1,666 at the baseline.

Non-vacuous: tests_core/loxone_miniserver/test_switch.py::test_a_nested_switch_is_not_registered fails with allow-nested-switch.patch applied (1 failed, 5 warnings in 0.41s), passes without it (1 passed, 5 warnings in 0.26s).

Non-vacuous: tests/test_export_core.py::test_real_pr1_ships_only_the_setup_machinery fails with export-the-registry-key-early.patch applied (1 failed, 5 warnings in 0.95s), passes without it (1 passed, 5 warnings in 0.90s).

Core compiled translations in the scratch checkout. The exported tests
reported `71 passed in 2.86s`. Every component file exceeded 95% line
coverage. The lowest was `registry.py` at 96.67%, followed by
`platform_setup.py` at 97.37%. Core Ruff check and format passed, and Core
Pylint exited successfully.

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 87 passed, four snapshots matched |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py` | 182 passed |
| Isolated `tests/test_core_pr1.py` run | Sandbox denies the fake server's loopback bind. Reproduced at `d0456fd`. |
| `uv run --frozen pytest -q -p no:cacheprovider` | The custom suite did not pass in the sandbox. The first error on the fail-fast rerun was a denied loopback bind in the DHCP fixture. The integrator runs this gate at commit. |
| Pure planner cases in `tests/registry/test_plan.py` | 6 passed |
| `uv run --frozen mypy` | No issues in 241 source files |
| `uv run --frozen ruff check` and `ruff format --check` | All checks passed, 311 files formatted |
| Custom build, complete strings, supported controls, entity names, and compatibility checks | Generated files current |
| `scripts/check-aioloxone-ref.sh` | Library matches the expected ref |
| `uv run --frozen prek run --all-files` | Sandbox denies the end-of-file hook's access to `.agents/skills/ha-quality-scale/SKILL.md`. |
| `uv run --frozen python scripts/check_coverage.py` | The integrator's `coverage.json` was unavailable in this worktree. |

STEP 1 READY: core: limit entity planning in the first export

Ship refusal predicates, selective-import planning, registry claims, and
unmatched-control reporting with the features that use them. Keep PR 1's
read-only switch guard and verify nested switch exclusion through Home
Assistant's registries. The full custom build keeps its planner features and
the later exports carry their corresponding tests.

The integrator committed step 1 as `21fdd28`. The hooks and coverage gate
passed, and the full custom suite reported 2,506 passed.

## Step 2 — Load platform descriptions during entry setup

The registry asks Home Assistant's integration loader for the platform modules
after the Miniserver connects and passes their descriptions into the planner.
The loader uses the same modules when setup forwards the entry. Description
order still follows `PLATFORMS`, with shared descriptions included once.
Dynamic replanning uses the same loader. The later rows retain the synchronous
schema lookup for previews and reports, and the supported-controls generator
can still read the descriptions without a Home Assistant instance.

The export import probe now checks that importing the config flow leaves the
switch platform unloaded. The exported tests exercise the subsequent setup and
switch registration through Home Assistant. The local ported-test alias points
at the custom registry so a combined run reads and patches the same platform
modules as the custom tests.

The scratch Core checkout compiled translations. The exported suite reported
`71 passed in 1.90s`, and every component file exceeded 95% line coverage.
`registry.py` was the lowest at 96.88%. Core Ruff check, Ruff format, and
Pylint passed.

Non-vacuous: tests/test_export_core.py::test_real_pr1_config_flow_drops_the_later_steps_and_still_imports fails with restore-import-time-platform-loading.patch applied (1 failed, 5 warnings in 1.37s), passes without it (1 passed, 5 warnings in 1.10s).

| Gate | Result |
| --- | --- |
| `tests_core`, custom registry tests, and supported-page tests | 102 passed, four snapshots matched |
| `tests/test_export_core.py` | 182 passed |
| `tests/test_core_pr1.py` | The socket test still hits the sandbox's loopback restriction recorded in step 1. |
| `scripts/check_coverage.py` with the integrator's step 1 report | Passed for 71 modules |
| Mypy, Ruff check and Ruff format | Passed |
| Custom build, complete strings, supported controls, entity names, and compatibility checks | Generated files current |
| Full custom suite and hooks | Integrator gates. The loopback and protected-file restrictions recorded in step 1 still apply locally. |

STEP 2 (superseded) READY: core: load descriptions through the platform loader

Resolve platform descriptions through Home Assistant during setup so importing
the integration or its config flow leaves the switch platform unloaded. Use the
loaded descriptions for the entry plan and keep the synchronous schema lookup
with the later exports that use it for previews and reports.

### Integrator follow-up

The integrator found that the retry and setup-order tests never reached their
probe platform. Home Assistant's batch platform load can replace an object
injected into the loader cache when it loads the other platforms. The shared
test helper now replaces the real sensor module's setup hook, so the loader
uses the platform's descriptions and forwarding invokes the probe.

The two named tests reached the sandbox's loopback restriction during fixture
setup. The full requested run of `tests/test_entry.py tests/test_runtime.py
tests/registry` reported 46 passed, 11 failed, and 100 setup errors. All 111
failures and errors were denied loopback binds. Both original test bodies
passed with their existing assertions using the real `hass` fixture and a
temporary in-process `aioloxone.testing.FakeClient` adapter for session arming
and retry. The adapter was removed after verification. Mypy, Ruff, the
generated-file checks, and the coverage gate on the integrator's report passed.

STEP 2 READY: core: load descriptions through the platform loader

Load the platform descriptions through Home Assistant during entry setup so
config-flow imports leave the switch platform unloaded. Install the two test
probes on the sensor module's setup hook so the loader, planner, and forwarding
use the same platform module. The tests retain their setup-order, first-value,
unload, and retry assertions.

The integrator committed step 2 as `610e5fd`. The hooks and coverage gate
passed, and the full custom suite reported 2,505 passed.

## Step 3 — Simplify session dispatch and keep discovery code with DHCP

The session dispatcher passes the runtime to connection and structure handlers
once it exists. Token and reauthentication events still use the entry directly
while the session is connecting. The structure handler's docstring now
describes the update it applies. PR 1 claims a manual flow's serial with
`raise_on_progress=False`, and row 2 adds the DHCP priority rule and host
updates. The duplicate-device and unverified-command loggers arrive with
their callers in rows 25 and 26.

Entry setup, retry, and unload read the platform list directly. Test fixtures
patch the forwarding module's binding, and flow tests patch the module paths
used by the Core and custom builds. The exported suite drops the threaded UDP
source scan and retains the behaviour tests for manual setup and DHCP.

Non-vacuous: tests/test_export_core.py::test_real_pr1_config_flow_mentions_only_the_steps_it_carries fails with restore-pr1-discovery-priority.patch applied (1 failed, 5 warnings in 0.57s), passes without it (1 passed, 5 warnings in 0.47s).

Non-vacuous: tests/test_export_core.py::test_real_pr1_floors_keep_the_behaviour_it_can_still_show fails with export-the-command-logger-early.patch applied (1 failed, 5 warnings in 0.58s), passes without it (1 passed, 5 warnings in 0.49s).

| Gate | Result |
| --- | --- |
| Scratch Core PR 1 export, including translations | 70 passed, all component files above 95% line coverage, Core Ruff and Pylint passed |
| Scratch Core row 2 export, including translations | 71 passed |
| `tests_core`, custom registry tests, and supported-page tests | 101 passed, four snapshots matched |
| `tests/test_export_core.py` | 185 passed |
| Custom DHCP host-update and ignore cases | 6 passed |
| Custom DHCP probe socket test and `tests/test_core_pr1.py` | Sandbox denies loopback binds |
| `scripts/check_coverage.py` with the integrator's step 2 report | Passed for 71 modules |
| Mypy, Ruff, custom build, complete strings, supported controls, entity names, and compatibility checks | Passed |
| Full custom suite and hooks | Integrator gates. The loopback and protected-file restrictions recorded in step 1 still apply locally. |

STEP 3 READY: core: simplify session event and discovery setup

Keep the initial token and authentication callbacks available during connection
while directing connection and structure events to the initialized runtime.
Keep discovery priority and later loggers in their owning exports. Patch the
real forwarding and flow bindings in the tests.

The integrator committed step 3 as `6964ad9`. The hooks and coverage gate
passed, and the full custom suite reported 2,508 passed.

## Step 4 — Share Home Assistant setup labels and errors

PR 1 now references the common host, port, username, and password labels and
the common connection, authentication, and unexpected error messages. Core
compiled those references. With the pinned Home Assistant 2026.11.0,
`build_strings.py` rendered the same labels and messages into the custom
English translations. The integration guide carries the connection and
credential checks and the pointer to Home Assistant logs.

Integration, takeover, and test callers import the connection field constants
from `homeassistant.const`. Command errors use the existing `STATE_LOCKED`
constant for the lock reason. The exporter keeps one blank separator when
cutting a section, and Ruff spaces function and class definitions.

Non-vacuous: tests/test_export_core.py::test_real_pr1_uses_home_assistants_config_labels_and_errors fails with restore-literal-host-label.patch applied (1 failed, 5 warnings in 0.57s), passes without it (1 passed, 5 warnings in 0.47s).

Non-vacuous: tests/test_export_core.py::test_const_keeps_one_line_per_exported_module fails with restore-double-blank-lines-after-cuts.patch applied (1 failed, 5 warnings in 0.58s), passes without it (1 passed, 5 warnings in 2.61s).

| Gate | Result |
| --- | --- |
| Scratch Core PR 1 export, including translations | 70 passed, all component files above 95% line coverage, Core Ruff and Pylint passed |
| `tests_core`, string builder, registry, and supported-page tests | 115 passed, four snapshots matched |
| `tests/test_export_core.py` | 186 passed |
| Custom DHCP matching, fake sessions, and takeover unit tests | 123 passed. Two DHCP cases require loopback sockets that the sandbox denies. |
| `tests/test_core_pr1.py` and `tests/test_core_standalone.py` | Sandbox denies the socket fixtures' loopback binds. |
| `scripts/check_coverage.py` with the integrator's step 3 report | Passed for 71 modules |
| Mypy, Ruff, custom build, complete strings, supported controls, entity names, and compatibility checks | Passed |
| Full custom suite and hooks | Integrator gates. The loopback and protected-file restrictions recorded in step 1 still apply locally. |

STEP 4 (superseded) READY: core: use shared setup strings and connection constants

Use the common Home Assistant setup labels and errors so Core compiles them
and the custom build renders them from the pinned version. Import Home
Assistant's connection keys at their users, reuse the existing lock name,
and remove extra blank separators introduced by export cuts.

### Integrator follow-up

The documentation test resolves shared references in the merged English
fragment with the same resolver as `build_strings.py`. It still checks that
the configuration documentation includes every rendered field label. The
takeover test checks the two distinct shared messages and still verifies the
`cannot_connect` form error and that the corrected host and port are saved.

- `tests/test_docs.py` reported 25 passed and 1 skipped.
- `tests/takeover/test_steps.py` reported 8 passed and 38 setup errors. Every
  setup error was a sandbox-denied loopback bind.
- The affected takeover test body passed with the real `hass` fixture and a
  temporary in-process Miniserver fake. The adapter was removed after the run.
- Mypy, Ruff check, and Ruff format passed.

STEP 4 READY: core: use shared setup strings and connection constants

Use the common Home Assistant setup labels and errors, and resolve those
references in the docs check just as the custom build does. Check the shared
takeover error messages while verifying that the corrected address is saved.
Import connection keys at their users, reuse the lock name, and tidy spacing
left by export cuts.

The integrator committed step 4 as `1146a38`. The hooks and coverage gate
passed, and the full custom suite reported 2,509 passed.

## Step 5 — Verify the first export's quality claims

Core registers all five rules without individual validators in
`script/hassfest/quality_scale_validation`. The claims were checked against
Core's rule list and the repository's cached quality-scale checklists.

- `appropriate-polling` is exempt in PR 1. The manifest declares local push,
  entities disable polling, and the session delivers state over the WebSocket.
  Row 26 claims appropriate polling for the health coordinator's 15-minute
  system-information check.
- `async-dependency` and `inject-websession` are done. The pinned
  `aioloxone==0.2.0` uses asyncio and aiohttp. The entry and flow give it
  Home Assistant's client session, which it uses for HTTP and WebSocket calls.
  The TLS flow test checks the session and certificate-verification setting.
- `log-when-unavailable` is done. The Core entry test checks the exact INFO
  records and availability changes after connection loss and recovery. It also
  delivers a connection attempt during an outage to check that no additional
  loss is logged. Row 19 defers the claim for its media-player logging.
- `test-coverage` is done in PR 1. The Core run covered 653 of 657 lines,
  with every component file above 95% and all 127 flow lines covered. Row 2
  resets the claim because its flow covers 155 of 167 lines (92.81%).

The Core entry module drops the export list. Entity and switch overrides carry
`@override`, and switch descriptions now require their readers and command
builders. The three tests of the former defaults and sentinel were removed.
The switch inventory and service tests still exercise the descriptions through
Home Assistant. In `aioloxone` 0.2.0, `probe` is `ApiKeyInfo | None` and the
resolved target's serial is `str | None`, so both existing casts are needed.

Non-vacuous: tests_core/loxone_miniserver/test_init.py::test_connection_loss_and_recovery_log_once_each_at_info fails with repeat-loss-on-each-reconnect-attempt.patch applied (1 failed, 5 warnings in 0.49s), passes without it (1 passed, 5 warnings in 0.41s).

Non-vacuous: tests/test_export_core.py::test_real_pr1_claims_only_what_it_can_back fails with drop-measured-pr1-coverage-claim.patch applied (1 failed, 5 warnings in 0.58s), passes without it (1 passed, 5 warnings in 0.48s).

| Gate | Result |
| --- | --- |
| Scratch Core PR 1 export, including translations | 69 passed. Lowest line coverage was 96.88%. Core Ruff and Pylint passed. |
| Scratch Core row 2 export, including translations | 70 passed |
| `tests_core` and custom quality checks, omitting the socket fixture case | 116 passed, 1 skipped, 1 deselected. Four snapshots matched. |
| `tests/test_export_core.py` | 186 passed |
| Custom switch comfort fallback | 1 passed |
| `test_config_flow_fields_translated` and `tests/test_core_pr1.py` | Sandbox denies loopback binds. |
| `scripts/check_coverage.py` on the integrator's step 4 report | Passed for 71 modules |
| Mypy, Ruff, custom build, complete strings, supported controls, entity names, compatibility, and library ref checks | Passed |
| Full custom suite and hooks | Integrator gates. The loopback and protected-file restrictions recorded in step 1 still apply locally. |

STEP 5 READY: core: record verified quality claims and simplify switch descriptions

Record the first export's push exemption, async library and injected session,
availability logging, and measured coverage. Adjust later rows when DHCP,
media-player logging, or health polling changes the evidence. Require the
switch builders at construction and annotate the inherited entity methods.

The integrator committed step 5 as `76e4526`. The hooks and coverage gate
passed, and the full custom suite reported 2,507 passed. Step 6 adds this
verification report.

## Step 6 — Final verification

The PR 1 export ran in a scratch copy of the Core checkout with its existing
Python environment (Home Assistant 2027.1.0.dev0). The repository gates used
the frozen 2026.11.0 environment. The Core run used these commands, with
`CORE_COPY` and `CORE_PYTHON` pointing to the scratch checkout and Core
interpreter.

~~~bash
UV_OFFLINE=1 uv run --frozen python scripts/export_core.py --pr 1 --dest "$CORE_COPY"
cd "$CORE_COPY"
"$CORE_PYTHON" -m script.translations develop --all
"$CORE_PYTHON" -m pytest -q -p no:cacheprovider tests/components/loxone_miniserver
"$CORE_PYTHON" -m pytest --collect-only -q -p no:cacheprovider tests/components/loxone_miniserver
"$CORE_PYTHON" -m pytest -q -p no:cacheprovider --basetemp "$CASE_TMP" "$NODE"
"$CORE_PYTHON" -m coverage run --branch --include='homeassistant/components/loxone_miniserver/*' \
  -m pytest -q -p no:cacheprovider tests/components/loxone_miniserver
"$CORE_PYTHON" -m coverage json -o ../core-coverage.json
"$CORE_PYTHON" -m ruff check --no-cache homeassistant/components/loxone_miniserver tests/components/loxone_miniserver
"$CORE_PYTHON" -m ruff format --check --no-cache homeassistant/components/loxone_miniserver tests/components/loxone_miniserver
"$CORE_PYTHON" -m pylint --rcfile=pyproject.toml homeassistant/components/loxone_miniserver tests/components/loxone_miniserver
~~~

Core compiled translations. The suite reported `69 passed in 2.93s`.
All 69 collected nodes also passed in separate pytest processes with separate
temporary directories. The two Ruff checks and Pylint passed on the Core
export. Coverage ran against the exported Core tests alone.

| Component file | Covered lines | Statements | Line coverage |
| --- | ---: | ---: | ---: |
| `__init__.py` | 71 | 71 | 100.00% |
| `commands.py` | 42 | 42 | 100.00% |
| `config_flow.py` | 127 | 127 | 100.00% |
| `const.py` | 18 | 18 | 100.00% |
| `devices.py` | 32 | 32 | 100.00% |
| `entity.py` | 116 | 118 | 98.31% |
| `entry.py` | 80 | 80 | 100.00% |
| `exceptions.py` | 13 | 13 | 100.00% |
| `platform_setup.py` | 37 | 38 | 97.37% |
| `registry.py` | 31 | 32 | 96.88% |
| `runtime.py` | 22 | 22 | 100.00% |
| `serial.py` | 6 | 6 | 100.00% |
| `switch.py` | 50 | 50 | 100.00% |
| `unique_ids.py` | 8 | 8 | 100.00% |
| **Total** | **653** | **657** | **99.39%** |

Core branch coverage was 132 of 138 (95.65%). The line counts below use
`wc -l` on the exported files before Core generates translations. The test
line counts include Python files only.

| PR 1 export | `d0456fd` | `76e4526` | Difference |
| --- | ---: | ---: | ---: |
| Component Python | 1,666 | 1,544 | −122 |
| Component JSON and YAML | 193 | 193 | 0 |
| **Component total** | **1,859** | **1,737** | **−122** |
| Test Python | 2,324 | 2,234 | −90 |
| **Component and test Python plus the component metadata** | **4,183** | **3,971** | **−212** |

### Export rows 1–29 against `d0456fd`

Each revision used its own exporter. Rows 1–3 and 28–29 exported strictly.
Rows 5–27 exported with dependency closure. Both versions reported the same
26 missing health-sensor translation keys for row 4, so a scratch-only
comparison filtered those diagnostics to inspect the assembled row. Strict
and closure diagnostics matched across the sweep after accounting for source
line numbers.

The import probe reproduced the baseline closure errors in rows 5–7
(missing `FEATURES`) and rows 8–19 (missing `CONF_EXCLUDED`). All other rows
with a normal export imported successfully on both revisions. With the
row 4 translation diagnostics filtered, the baseline import also reached
a binary-sensor constructor error for the missing `value_fn` field. The
final scratch row 4 package imported with platform loading deferred.

| Compared | Result |
| --- | --- |
| Members moved | The capability, exclusion and option gates begin in rows 4, 6 and 7. Pure planning, skipped-row records and synchronous schema lookup begin in row 20. Unmatched-control support begins in row 26. Discovery priority begins in row 2, the device logger in row 25, and the command logger in row 26. |
| Members removed or replaced | The internal `_plan` is folded into `plan_entry`. The eager module cache and package prefix give way to the loader and schema collector. The six Home Assistant connection-key re-exports, the Core entry export list, and the two switch fallback functions leave the component. |
| Tests | The schema-gate test moves to row 7, the pure plan and registry-key tests to row 20, and the unmatched test to row 26. The original nested-control unit check is covered by the PR 1 registry test and the row 4 parent-device test. The private plan inspection, threaded UDP source scan, and incomplete switch description test were removed as documented in steps 1, 3 and 5. All remaining test functions are present and all exported snapshots match byte for byte. |
| Strings | Every translation key is present in the same rows. The edited values are the step 4 shared references and wording. |
| Claims | Every rule key is present in the same rows. Only the push-polling, async dependency, websession injection, availability logging and coverage claims change, as recorded in step 5. |
| Manifests and closure files | Identical on all 29 rows. |

### Repository gates

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 85 passed, four snapshots matched |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 186 passed. The sandbox denied the PR 1 smoke test fake's loopback bind, reproduced in its child process. The integrator's full suite at `76e4526` passed. |
| `uv run --frozen python scripts/check_coverage.py` | Passed for 71 modules using the integrator's step 5 report |
| `uv run --frozen mypy` | No issues in 241 source files |
| `uv run --frozen ruff check` and `uv run --frozen ruff format --check` | All checks passed, 311 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |
| Entity names, compatibility generation and library ref checks | Passed |
| Full custom suite and hooks | 2,507 passed and hooks green in the integrator's run at `76e4526`. |

STEP 6 READY: docs: record final PR 1 export verification

Record the Core translation build, isolated test runs, per-file coverage and
size measurements. Reconcile the planned changes against all 29 baseline
exports and record the existing closure limitations and repository gate
results.

WP P.23e STATUS: DONE | head 76e4526 (integrator commits) | PR 1 passed all 69 Core tests together and individually, every component file exceeded 95% line coverage, and the 29-row sweep matched the planned changes.

## Step 7 — Read the loaded registry on the event loop

The final verification report was committed as `2e8f8a2`. This follow-up
addresses the findings assigned by `wt/opencode/P.23e-fix-prompt.md`.

Runtime schema consumers read the platform modules Home Assistant already
loaded, in platform order, from `sys.modules`. The supported-controls command
loads those modules by absolute name before generating the page. Tests that
use a registry consumer without setting up an entry first load platforms
through Home Assistant or the generator, according to the path they exercise.

The regression test loads platforms through the real `hass` fixture, enables
Home Assistant's blocking-call guard with its test bypass disabled, and
classifies unsupported controls on the loop. It failed on the original code
because Home Assistant logged the relative `import_module` calls.

Non-vacuous: tests/registry/test_registry.py::test_runtime_registry_reads_schemas_without_blocking_imports fails with restore-relative-runtime-platform-import.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.08s).

| Gate | Result |
| --- | --- |
| Registry tests with the import guard regression | 9 passed |
| Supported-controls tests in a fresh process | 7 passed |
| Selective preview and unsupported-control checks | 7 passed |
| `tests_core` with the in-process session test | 86 passed, four snapshots matched |
| `tests/test_export_core.py` | 186 passed. PR 1's exported component and test bytes match `2e8f8a2`. |
| `tests/test_core_pr1.py` | Sandbox denies the wire fake's loopback bind. |
| Mypy, Ruff, custom build, complete strings, supported controls, and integrator coverage report | Passed |

STEP 7 READY: registry: reuse platform modules already loaded by Home Assistant

Read platform descriptions from the loaded modules during setup, preview,
and diagnostics. Leave explicit platform imports to the command-line
generator. The event-loop regression test exercises the same unsupported
control lookup as entry setup with Home Assistant's blocking-call guard active.

The integrator committed step 7 as `dd96f77`. The hooks and coverage gate
passed, and the full custom suite reported 2,508 passed.

## Step 8 — Defer the remaining optional planner fields

- The first binary-sensor predicates ship at row 4. Identity deduplication
  starts at row 5, where both sensor platforms read the shared health
  descriptions. The parent lookup starts with the exclusion callback at row 6.
  The light circuit's parent predicate starts at row 7. The planned unique ID
  accessor ships with the registry-key helpers at row 20.
- The availability transition guard handles repeated reports during an
  outage. The test comment now sits on the retry event that arrives after
  the initial loss.
- The changelog leads with the English setup error messages and points to the
  troubleshooting hints. The English setup description explains why HTTPS
  needs the DNS name, and the replacement form confirms that an authentication
  failure made no changes.

The scratch Core export compiled translations and passed 69 tests. Core Ruff
check, format, and Pylint passed. Every component file exceeded 95% line
coverage. The registry, planner, and session entry modules each reached 100%.
Row 4 reproduced its 26 health translation diagnostics.

Non-vacuous: tests/test_export_core.py::test_real_pr1_ships_only_the_setup_machinery fails with export-deduplication-before-shared-rows.patch applied (1 failed, 5 warnings in 0.56s), passes without it (1 passed, 5 warnings in 0.46s).

Non-vacuous: tests_core/loxone_miniserver/test_init.py::test_connection_loss_and_recovery_log_once_each_at_info fails with remove-connection-state-guard.patch applied (1 failed, 5 warnings in 0.38s), passes without it (1 passed, 5 warnings in 0.29s).

| Gate | Result |
| --- | --- |
| `tests_core`, registry, strings, and documentation checks | 133 passed, 1 skipped, four snapshots matched |
| `tests/test_export_core.py` | 191 passed |
| String, documentation, and selected export checks after regenerating the final English text | 41 passed, 1 skipped |
| `tests/test_core_pr1.py` | Sandbox denies the wire fake's loopback bind. |
| Mypy, Ruff, custom build, complete strings, supported controls, and integrator coverage report | Passed |

STEP 8 READY: core: defer optional planner helpers and clarify setup guidance

Ship planner predicates, parent lookup, schema deduplication, and registry
keys with their first consumers. Rely on the connection-state guard to avoid
repeat loss logs, and explain the shared English errors and the HTTPS host
requirement in the setup guidance.

The integrator committed step 8 as `c2fd3e9`. The hooks and coverage gate
passed, and the full custom suite reported 2,513 passed.

## Step 9 — Trim the remaining PR 1 helpers

The availability and attribute callbacks ship with the binary sensors in
row 4. The runtime structure and its update handler ship with contact setup
in the same row, alongside the existing structure-update test. The hub
sensors first read the runtime serial in row 5. Entry setup always supplies
the plan, so the empty-plan default and its two tests went away. Both initial
setup and dynamic updates still seed subscriptions from the session snapshot.

The user flow logs unexpected connection errors directly, with the original
error mappings and aborts preserved. The replacement repair's error helper
ships in row 25. An in-process custom-build check exercised the takeover
menu's setup form, a rejected password, and a successful retry on the same
step. Reauth resolves its password label from Home Assistant's common key.
The DHCP comment ships with discovery in row 2. PR 1 imports `Platform`
directly, names `jLocked` as `LOCK_STATE_NAME`, and calls
`plan_entry(structure, schemas)` on one line.

### Reviewer Q&A

**Why does entry setup plan the switches before forwarding the platform?**
Entry setup uses the platform descriptions to identify which controls will
produce entities and registers their device-owning controls before forwarding
platform setup. Each platform then instantiates its entities from that same
plan. The switch platform is the first consumer, and later platforms use the
same plan so device registration and entity setup agree on which controls to
include.

Non-vacuous: tests/test_export_core.py::test_real_pr1_entity_ships_no_lock_attributes fails when the availability callback is exported in PR 1 and passes when it ships in row 4. The relocated structure-update test fails when the session event no longer updates the runtime structure and passes when the write is restored.

| Gate | Result |
| --- | --- |
| Scratch Core PR 1 tests and translations | 67 passed. All files exceeded 95% line coverage. The lowest was `entity.py` at 98.13%, and `config_flow.py` reached 100%. Core Ruff check, format, and Pylint passed. |
| `tests_core`, in-process registry tests, documentation, and strings | 132 passed, 1 skipped, four snapshots matched. |
| `tests/test_export_core.py` | 198 passed. |
| Custom wire-fake tests and `tests/test_core_pr1.py` | The sandbox denies the loopback bind. The full custom suite and fresh custom coverage remain for the integrator. |
| Mypy, Ruff, custom build, complete strings, supported controls, and step 8 integrator coverage report | Passed. |

STEP 9 READY: core: trim unused runtime and config flow machinery from PR 1

Ship runtime fields and entity callbacks with the platforms that first use
them, and require the entity plan at entry setup. Keep the core user flow and
its unexpected-error path direct while preserving the custom takeover setup
form and later repair behavior.

The integrator committed step 9 as `f474978`. The hooks and all 2,519 custom
tests passed. The coverage gate reported 98.80% for `_core/config_flow.py`
because the replacement repair's unexpected-error path was unreached.

## Step 9b — Exercise unexpected replacement repair errors

The repair still receives unexpected library exceptions. A test opens the
replacement issue through Home Assistant's repair flow manager and injects
an unexpected probe failure at the Miniserver boundary. It checks that the
exception is logged, the password form returns with `unknown`, and the issue
and entry remain intact.

Non-vacuous: tests/repairs/test_replaced.py::test_an_unexpected_probe_error_leaves_the_repair_open fails with drop-unexpected-repair-error.patch applied (1 failed), passes without it (1 passed).

Coverage.py combined the integrator's step 9 data with the new test's
measured branch coverage. The refreshed `coverage.json` reports 100% for
`_core/config_flow.py`, and the gate passes for all 71 modules. The three
in-process repair checks, Mypy, Ruff, and custom build checks passed. The
full suite still needs the integrator's run because the sandbox blocks
loopback binds.

STEP 9b READY: test: cover unexpected Miniserver replacement errors

Exercise the replacement repair through Home Assistant so the remaining
unexpected-error branch is covered and the user can retry without losing
their entry or dismissing the issue.
