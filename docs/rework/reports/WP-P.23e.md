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
