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
