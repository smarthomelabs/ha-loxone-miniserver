# WP P.26 — PR 1 reviewer follow-up

Base `798fb78` on `wp/P.26-pr1-reviewer-points`.

## Step 1 — Config-flow suggestions

The user and discovery confirmation forms suggest the submitted non-password fields. Reconfigure suggests the stored connection settings on open and the submitted settings after an error. Reauth keeps its password field empty on open and on retry. The tests cover the TLS toggle and certificate verification visibility. The custom build was regenerated. There are no snapshot changes or new strings.

Non-vacuity proof from `prove_nonvacuous.sh`:

```text
Non-vacuous: tests_core/loxone_miniserver/test_config_flow.py::test_each_error_shows_and_then_recovers[invalid_host] fails with default-refills.patch applied (1 failed, 5 warnings in 0.35s), passes without it (1 passed, 5 warnings in 0.17s).
Non-vacuous: tests_core/loxone_miniserver/test_reauth.py::test_reauth_replaces_password_and_token_and_reloads fails with stored-password-suggestion.patch applied (1 failed, 5 warnings in 0.29s), passes without it (1 passed, 5 warnings in 0.20s).
Non-vacuous: tests/config_flow/test_reconfigure.py::test_reconfigure_suggests_stored_then_submitted_connection_settings fails with default-refills.patch applied (1 failed, 5 warnings in 0.26s), passes without it (1 passed, 5 warnings in 0.19s).
```

Gate results from the existing frozen environment (pytest used `-p no:cacheprovider --no-cov`):

| Check | Result |
| --- | --- |
| `pytest -q tests_core` | `84 passed, 5 warnings in 10.48s` and `4 snapshots passed.` |
| `pytest -q tests/test_export_core.py` | `203 passed, 5 warnings in 161.48s` |
| `mypy` | `Success: no issues found in 242 source files` |
| `ruff check` | `All checks passed!` |
| `ruff format --check` | `312 files already formatted` |
| `python scripts/build_custom.py --check` | `custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay` |
| `python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |
| `scripts/check-aioloxone-ref.sh` | The resolved library matched `main` at `4bd565f`. |
| `pytest -q -x` | Stopped in the DHCP fake-server fixture with `PermissionError: [Errno 1]` on loopback bind. The DHCP retry assertions need the integrator's run. |
| `python scripts/check_coverage.py` | `coverage gate: cannot read coverage.json: [Errno 2] No such file or directory: 'coverage.json'` |
| `prek run --all-files` | `end-of-file-fixer` could not open `.agents/skills/ha-quality-scale/SKILL.md` under the sandbox permissions. |

STEP 1 READY: config flow: use suggested values for form refills

Use Home Assistant's suggested values for connection settings and usernames so a form refill leaves schema defaults independent of the last submission. Keep password fields empty and verify the behavior through the Home Assistant flow manager.

Integrator committed step 1 as `4dd96dc` and reported 2,527 passing tests and a passing coverage gate.

## Step 2 — Setup planner, authentication and event dispatch

The planner checks each schema directly and adds planned entities to the list in the same pass. Later rows record whether any schema matched, including rows that skip a control for options, capability or write restrictions. The module-level `device_controls` function still deduplicates device owners in plan order. Setup, dynamic updates, cleanup and takeover call it directly.

The setup error handler raises `ConfigEntryAuthFailed` once using `auth_failure_key`. The export map retains all three translations and a test checks its declaration against `AuthFailureKey`. The `StructureChanged` handler continues the `if`/`elif` chain. The exporter now recognizes a marked `elif` as removable with the rest of its chain tail. PR 1 omits the handler and the later export keeps it.

Non-vacuity proof from `prove_nonvacuous.sh`:

```text
Non-vacuous: tests/test_export_core.py::test_real_pr1_simplifies_setup_and_retains_auth_errors fails with planner-list-and-wrapper.patch applied (1 failed, 5 warnings in 1.04s), passes without it (1 passed, 5 warnings in 0.75s).
Non-vacuous: tests/test_export_core.py::test_real_pr1_simplifies_setup_and_retains_auth_errors fails with repeated-auth-raises.patch applied (1 failed, 5 warnings in 0.81s), passes without it (1 passed, 5 warnings in 0.69s).
Non-vacuous: tests/test_export_core.py::test_real_structure_changes_join_the_later_event_dispatch fails with separate-structure-handler.patch applied (1 failed, 5 warnings in 1.49s), passes without it (1 passed, 5 warnings in 1.41s).
Non-vacuous: tests/test_export_core.py::test_real_pr1_runtime_drops_the_marked_fields_and_imports fails with reject-elif-cut.patch applied (1 failed, 5 warnings in 0.45s), passes without it (1 passed, 5 warnings in 0.66s).
```

Gate results from the frozen environment (pytest used `-p no:cacheprovider --no-cov`):

| Check | Result |
| --- | --- |
| `pytest -q tests_core` | `84 passed, 5 warnings in 10.59s` and `4 snapshots passed.` |
| `pytest -q tests/test_export_core.py` | `205 passed, 5 warnings in 156.79s` |
| Targeted planner and registry tests | `14 passed, 5 warnings in 0.49s` |
| `python scripts/check_coverage.py` | `Coverage gate passed for 71 modules.` Used the integrator's step 1 coverage report. |
| `mypy` | `Success: no issues found in 242 source files` |
| `ruff check` | `All checks passed!` |
| `ruff format --check` | `312 files already formatted` |
| `python scripts/build_custom.py --check` | `custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay` |
| `python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `python scripts/gen_compat.py --check` | `docs/compatibility.md is current` |

The socket-backed planner test stopped at the fake-server fixture with a loopback bind `PermissionError`. The full suite needs the integrator's run. The step 1 sandbox denial still applies to `prek run --all-files`. There are no snapshot changes or new strings.

STEP 2 (superseded) READY: core export: simplify setup planning and event dispatch

Plan matching schemas directly and use one shared device-owner function so PR 1 reads as a single pass through the controls. Route setup authentication failures through the existing key mapper, and let the exporter omit the later structure-change `elif` while retaining the rest of the dispatch chain.

### Step 2 recheck

The integrator found that `test_exceptions_translated` requires a literal `translation_key` at each direct raise site. Restored the existing authentication branches in the source, regenerated the custom build, and removed the computed exception keys from the proposed export map. The checker is unchanged. The authentication consolidation is dropped from this step.

| Check | Result |
| --- | --- |
| `pytest -q tests/test_quality_scale.py::test_exceptions_translated` | `1 passed, 5 warnings in 5.53s` |
| `pytest -q tests/test_quality_scale.py` | `31 passed, 1 skipped, 5 warnings, 1 error in 61.25s`. The fake server for `test_config_flow_fields_translated` could not bind loopback in the sandbox. |
| Targeted exporter tests | `4 passed, 201 deselected, 5 warnings in 3.85s` |
| Targeted setup authentication tests | `5 passed, 26 deselected, 5 warnings in 0.55s` |
| `ruff check` and `ruff format --check` | `All checks passed!` and `312 files already formatted` |
| `python scripts/build_custom.py --check` | `custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay` |

```text
Non-vacuous: tests/test_export_core.py::test_real_pr1_plans_matching_schemas_directly fails with planner-list-and-wrapper.patch applied (1 failed, 5 warnings in 0.88s), passes without it (1 passed, 5 warnings in 0.95s).
```

STEP 2 READY: core export: simplify setup planning and event dispatch

Plan matching schemas directly and use the shared device-owner function so PR 1 reads as a single pass through the controls. Keep the structure-change handler in the `elif` chain on later rows and cut that clause from the early exports.

Integrator committed step 2 as `c2d1cb7` and reported 2,529 passing tests and a passing coverage gate.

## Step 3 — Roomless switch device registration

The Core device registration test adds a synthetic switch without a `room` field to the fake client's structure. It verifies that the switch is registered with `area_id is None`, alongside the existing switch assigned to its reported room. PR 1 carries the assertion and the roomless path at `devices.py:84 → 86`. The targeted branch-coverage run on the generated custom component hit both edges of the corresponding room check, `127 → 128` and `127 → 130`.

```text
Non-vacuous: tests_core/loxone_miniserver/test_init.py::test_the_hub_device_is_registered_in_full fails with suggest-area-for-roomless-switch.patch applied (1 failed, 5 warnings in 0.69s), passes without it (1 passed, 5 warnings in 0.59s).
```

| Check | Result |
| --- | --- |
| `pytest -q tests_core` | `84 passed, 5 warnings in 10.43s` and `4 snapshots passed.` |
| `pytest -q tests/test_export_core.py` | `205 passed, 5 warnings in 160.11s` |
| `python scripts/check_coverage.py` | `Coverage gate passed for 71 modules.` Used the integrator's step 2 report. |
| `mypy` | `Success: no issues found in 242 source files` |
| `ruff check` | `All checks passed!` |
| `ruff format --check` | `312 files already formatted` |
| `python scripts/build_custom.py --check` | `custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay` |
| `python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |

The full suite needs the integrator's loopback access. The sandbox denial from step 1 still applies to `prek run --all-files`. This step changes only the test fixture and assertions.

STEP 3 READY: tests: cover device registration for a switch without a room

Add a roomless switch to the Core setup test and verify through Home Assistant's device registry that it has no area. Keep the existing room-assigned switch in the same fixture so both outcomes run together.

Integrator committed step 3 as `e80df39` and reported 2,529 passing tests and a passing coverage gate.

## Step 4 — Cut fallbacks when their feature ships

The inverse marker `# feature: !<owner>` keeps a fallback in Core exports before the owner ships. The custom builder drops these statements because it ships every feature. The schema collector, meter model, and room suggestion use the marker to remove the code after the feature-specific returns. Both builds use the same marker syntax and source-span calculation.

The regression tests inspect each exportable Core row and the custom build for statements following an unconditional return. Row 4 already failed on the base because `health.py` references sensor keys missing from that row's strings. It is the only row excluded from the regression and lint sweeps.

```text
Non-vacuous: tests/test_export_core.py::test_real_core_exports_have_no_statements_after_returns[5] fails with retained-schema-fallback.patch applied (1 failed, 5 warnings in 1.75s), passes without it (1 passed, 5 warnings in 1.48s).
Non-vacuous: tests/test_export_core.py::test_custom_build_has_no_statements_after_returns fails with custom-copies-fallbacks.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.32s).
```

| Check | Result |
| --- | --- |
| Core Pylint 4.2.0 with `--disable=all --enable=W0101` | `W0101 count: 0 across 1066 Python files in 28 Core exports and the custom build.` |
| `pytest -q tests/test_export_core.py` | `234 passed, 5 warnings in 197.14s` |
| `pytest -q tests_core` | `84 passed, 5 warnings in 11.86s` and `4 snapshots passed.` |
| Custom build and targeted area export tests | `15 passed, 5 warnings in 5.17s` |
| Quality-scale tests excluding the loopback-backed config flow test | `31 passed, 1 skipped, 1 deselected, 5 warnings in 56.45s` |
| `python scripts/check_coverage.py` | `Coverage gate passed for 71 modules.` Used the integrator's step 3 report. |
| `mypy` | `Success: no issues found in 243 source files` |
| `ruff check` | `All checks passed!` |
| `ruff format --check` | `313 files already formatted` |
| `python scripts/build_custom.py --check` | `custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay` |
| `python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |

The full custom suite needs the integrator's loopback access. The sandbox denial from step 1 still applies to `prek run --all-files`.

STEP 4 READY: core export: drop fallbacks when their feature ships

Keep the schema, model, and area fallbacks in the Core rows that use them. Cut each fallback once its feature ships and omit it in the custom build so later exports and HACS contain reachable code paths.

Integrator committed step 4 as `39662c8` and reported 2,558 passing tests and a passing coverage gate.

## Step 5 — Detect indirect uses of the deprecated sentinels

The Core export test checks component and test sources for direct imports of `UNDEFINED` and `UndefinedType` and for access through a qualified module name or alias. It reports the file, line, and deprecated name. The scan accepts the supported `Undefined` spelling and leaves standard-library `typing` imports outside the Home Assistant check.

```text
Non-vacuous: tests/test_export_core.py::test_real_core_exports_avoid_deprecated_undefined_imports[1] fails with aliased-module-undefined.patch applied (1 failed, 5 warnings in 1.20s), passes without it (1 passed, 5 warnings in 0.74s).
Non-vacuous: tests/test_export_core.py::test_real_core_exports_avoid_deprecated_undefined_imports[1] fails with from-helpers-undefined-type.patch applied (1 failed, 5 warnings in 0.93s), passes without it (1 passed, 5 warnings in 0.75s).
Non-vacuous: tests/test_export_core.py::test_real_core_exports_avoid_deprecated_undefined_imports[1] fails with qualified-module-undefined.patch applied (1 failed, 5 warnings in 0.92s), passes without it (1 passed, 5 warnings in 0.84s).
```

| Check | Result |
| --- | --- |
| Deprecated-sentinel tests for rows 1, 24 and 29 | `3 passed, 231 deselected, 5 warnings in 4.41s` |
| `pytest -q tests/test_export_core.py` | `234 passed, 5 warnings in 201.83s` |
| `pytest -q tests_core` | `84 passed, 5 warnings in 10.68s` and `4 snapshots passed.` |
| `python scripts/check_coverage.py` | `Coverage gate passed for 71 modules.` Used the integrator's step 4 report. |
| `mypy` | `Success: no issues found in 243 source files` |
| `ruff check` | `All checks passed!` |
| `ruff format --check` | `313 files already formatted` |
| `python scripts/build_custom.py --check` | `custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay` |
| `python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |

The full custom suite needs the integrator's loopback access. The sandbox denial from step 1 still applies to `prek run --all-files`.

STEP 5 READY: tests: catch indirect imports of deprecated HA sentinels

Resolve the Home Assistant typing module's import aliases when auditing a Core export. This catches deprecated sentinel attributes accessed through a module alias or a qualified name as well as directly imported aliases.

Integrator committed step 5 as `76baad7` and reported 2,558 passing tests and a passing coverage gate.

## Step 6 — Use the entity registry's default during takeover

`hacs.json` and the test pin set the Home Assistant floor at 2026.11.0. That version's `helpers.typing` exports `UNDEFINED` and lacks `Undefined`. The Core checkout identifies itself as 2027.1.0.dev0 and exports `Undefined`. Runtime signature checks confirmed that `async_update_entity_platform` defaults `new_unique_id` to the corresponding sentinel in both versions.

Adoption and rollback omit the keyword when the registry should keep the existing unique id. They still pass a replacement id when the existing mapping or snapshot supplies a different one. The custom build was regenerated, and the AST audit now checks all shipped Python files, including the takeover overlay. The registry test also verifies that the default preserves the moved switch's unique id.

```text
Non-vacuous: tests/test_export_core.py::test_custom_build_avoids_deprecated_undefined_imports fails with rollback-imports-deprecated-sentinel.patch applied (1 failed, 5 warnings in 0.44s), passes without it (1 passed, 5 warnings in 0.34s).
Non-vacuous: tests/test_export_core.py::test_custom_build_avoids_deprecated_undefined_imports fails with takeover-imports-deprecated-sentinel.patch applied (1 failed, 5 warnings in 0.46s), passes without it (1 passed, 5 warnings in 0.34s).
```

| Check | Result |
| --- | --- |
| Current Core import smoke test | `Custom adoption and rollback imported on current Core without deprecated sentinel warnings.` |
| `pytest -q tests/takeover/test_adopt_guard_paths.py tests/takeover/test_adopt_units.py` | `128 passed, 5 warnings in 1.94s` on HA 2026.11.0 |
| Core and custom deprecated-sentinel tests | `4 passed, 231 deselected, 5 warnings in 4.08s` |
| `pytest -q tests/test_export_core.py` | `235 passed, 5 warnings in 182.76s` |
| `pytest -q tests_core` | `84 passed, 5 warnings in 7.29s` and `4 snapshots passed.` |
| `python scripts/check_coverage.py` | `Coverage gate passed for 71 modules.` Used the integrator's step 5 report. |
| `mypy` | `Success: no issues found in 243 source files` |
| `ruff check` | `All checks passed!` |
| `ruff format --check` | `313 files already formatted` |
| `python scripts/build_custom.py --check` | `custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay` |
| `python scripts/build_strings.py --check --require-complete` | `generated translations and icons are up to date` |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |

Both variants of the rollback round-trip test stopped during fake-server setup with a loopback bind `PermissionError`. The full custom suite needs the integrator's loopback access. The sandbox denial from step 1 still applies to `prek run --all-files`.

STEP 6 READY: takeover: use registry defaults for unchanged unique IDs

Omit `new_unique_id` when the entity registry should keep the existing identifier. This lets both the minimum supported Home Assistant release and current Core supply their own sentinel. Audit the generated custom package for both deprecated aliases.

Integrator committed step 6 as `8eacbd1` and reported 2,559 passing tests and a passing coverage gate.

## Step 7 — PR 1 description claims

| Claim | Verdict | Proposed wording |
| --- | --- | --- |
| “encrypted websocket” | True with this rewording | “It connects over a local WebSocket and uses encrypted token exchanges. Gen 1 uses plain WebSocket transport. Enabling HTTPS on a compatible Miniserver selects a TLS-secured WebSocket.” |
| “Gen 1 and Gen 2” | True with this rewording | “A local push hub designed for the Loxone Miniserver Gen 1 and Gen 2 on firmware 10.2.0 or newer. The compatibility matrix records Gen 1 behavior on hardware. Gen 2 hardware verification is pending.” |

The transport follows the HTTP scheme, `http` to `ws` and `https` to `wss` [D, P]. The documented token exchanges use message-level encryption [D, P]. The Gen 1 observations used plain HTTP and `ws` [O]. See aioloxone `docs/spec/transport.md` §§2.2–2.3, `docs/spec/auth.md` §7.6, and `src/aioloxone/transport/cloud.py` (`ws_url`).

The library recognizes both generations [D], and the supported firmware floor is 10.2.0 [P]. The Gen 1 hardware observations cover the protocol. The repository's matrix records Gen 2 as untested on hardware. See `docs/spec/entities/foundation.md` §1.2, `docs/compatibility.md`, and aioloxone `src/aioloxone/structure/model.py` (`MiniserverType`) and `structure/firmware.py` (`MINIMUM_SUPPORTED_FIRMWARE`).

## Step 8 — Final Core harness and export verification

Verification covered `8eacbd1` against Core `32531a32d6` (Home Assistant 2027.1.0.dev0). The component and tests were exported into a temporary copy. Pytest used the checkout's existing venv and loaded Home Assistant and the test fixtures from the temporary source tree. The linter versions were Ruff 0.17.7 and Pylint 4.2.0.

### Core harness

| Check | Result |
| --- | --- |
| `python -m script.translations develop --all` | `Generated translation files for all integrations`. The PR 1 English translation file was produced. |
| Pytest combined with branch coverage | `67 passed, 1 warning in 3.23s` |
| Pytest with one fresh process and temp directory per case | `67/67 passed in separate pytest processes.` |
| Core Ruff check and format | `All checks passed!` and `20 files already formatted` across component and tests. |
| Core Pylint | Exit 0 with no diagnostics for component and tests. |
| Component deprecation warnings | None in 68 logs. The deprecation warning came from the `acme` dependency. |

| Component file | Covered lines | Statements | Line coverage |
| --- | ---: | ---: | ---: |
| `__init__.py` | 71 | 71 | 100.00% |
| `commands.py` | 42 | 42 | 100.00% |
| `config_flow.py` | 121 | 121 | 100.00% |
| `const.py` | 18 | 18 | 100.00% |
| `devices.py` | 32 | 32 | 100.00% |
| `entity.py` | 105 | 107 | 98.13% |
| `entry.py` | 75 | 75 | 100.00% |
| `exceptions.py` | 13 | 13 | 100.00% |
| `platform_setup.py` | 32 | 32 | 100.00% |
| `registry.py` | 15 | 15 | 100.00% |
| `runtime.py` | 18 | 18 | 100.00% |
| `serial.py` | 6 | 6 | 100.00% |
| `switch.py` | 50 | 50 | 100.00% |
| `unique_ids.py` | 8 | 8 | 100.00% |
| **Total** | **606** | **608** | **99.67%** |

Core covered 121 of 124 branches, including the roomless path at `devices.py:84 → 86`.

### Export comparison

Ran rows 1–29 with closure against base `798fb78` and head `8eacbd1` using the same Ruff version. The 28 exportable rows kept the same component and test file sets and identical JSON and YAML. Row 4 had the same 26 missing health sensor translation errors at both revisions.

| Rows | Reviewed differences |
| --- | --- |
| 1–3 | Suggested values in the config flow and assertions for submitted form values in tests. Planner iteration and device-owner call sites simplified. Setup tests cover a roomless switch. |
| 5–23 | The same changes, with the meter and schema fallbacks cut and structure changes folded into the dispatch chain. |
| 24–29 | The same changes, with the early area suggestion cut once the area pass ships. Dynamic updates use the shared device-owner function. Later rows reflect the claim and unmatched tracking changes. |

`wc -l` on the exported PR 1 component measured 1,447 → 1,442 Python lines and 1,640 → 1,635 lines including JSON and YAML.

### Repository gates

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | `84 passed, 5 warnings in 5.17s`. Four snapshots passed. |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py` | `235 passed, 5 warnings in 172.28s` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 71 modules.` Used the integrator's step 6 coverage report. |
| `uv run --frozen mypy` | `Success: no issues found in 243 source files` |
| `uv run --frozen ruff check` and `uv run --frozen ruff format --check` | `All checks passed!` and `313 files already formatted` |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current. |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current. |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current. |
| Full custom pytest suite | Integrator reported `2559 passed` at `8eacbd1`. The sandbox could not bind the fake Miniserver on loopback. |
| `uv run --frozen prek run --all-files` | The builder's sandbox stopped `end-of-file-fixer` at a read-only file. The integrator ran it outside the sandbox at `8eacbd1`: every hook passed, no file changed. |

WP P.26 STATUS: DONE | head 8eacbd1 (integrator commits) | Core verification passed; the integrator ran the all-files prek pass the sandbox blocked, and it is green.

## Fix round P.26b

STEP 1 READY: core export: validate inverse feature markers

Require each `# feature: !<owner>` statement to immediately follow a return marked for the same owner in the same block. Both builders use the same validation so a misplaced marker raises an error before it can silently remove live code.

- Non-vacuous: `test_export_rejects_misplaced_fallback` failed with the guard removed (`1 failed, 5 warnings in 0.56s`) and passed after restoration (`1 passed, 5 warnings in 0.12s`).
- Non-vacuous: `test_custom_build_rejects_misplaced_fallback` failed with the guard removed (`1 failed, 5 warnings in 0.22s`) and passed after restoration (`1 passed, 5 warnings in 0.12s`).
- Focused export tests: `31 passed, 206 deselected, 5 warnings in 36.53s`. Mypy found no issues in 243 files. Ruff check and format passed on the four edited Python files. The generated custom tree is current.

Integrator committed step 1 as `50733ae` and reported 2,561 passing tests and a passing coverage gate.

STEP 2 (superseded) READY: devices: cut the entire early room-area fallback

Put both early-row return paths inside the marked room conditional so a single cut removes the area suggestion and its control flow. Rows below 24 still suggest a named room and return device info for a roomless control. The custom build and rows 24 onward use the feature-specific return alone. The export check also detects an `if` that returns the same local name as the immediately following return.

- The feature split retains the `info` local for the early rows and keeps both early returns in one marked statement. The two scoped Ruff suppressions document these source layout constraints.
- Non-vacuous: `test_real_core_exports_have_no_redundant_return_paths[24]` failed with the old fallback (`1 failed, 5 warnings in 1.97s`) and passed after restoration (`1 passed, 5 warnings in 1.87s`).
- Non-vacuous: `test_custom_build_has_no_redundant_return_paths` failed with the old fallback (`1 failed, 5 warnings in 0.52s`) and passed after restoration (`1 passed, 5 warnings in 0.40s`).
- Rows 1 and 23 retain the area assignment. Rows 24 and 29 have one return and no area assignment. Focused export tests: `31 passed, 206 deselected, 5 warnings in 43.91s`. `tests_core`: `84 passed, 5 warnings in 8.99s`, with four passing snapshots. Mypy, the custom build check, and Ruff check and format on the three edited Python files passed.

STEP 2 (superseded) READY: devices: keep the room fallback before a shared return

Accept an inverse marker immediately before a plain return in the same block as well as after a same-owner marked return. Mark the whole room conditional so early exports retain the area suggestion and all builds share one `return info`. Assign the existing hub link after constructing `DeviceInfo` so the custom build and later rows pass Ruff with the shared return and no lint suppressions.

- Non-vacuous: `test_fallback_before_plain_return` failed with the after-return-only guard (`1 failed, 5 warnings in 0.41s`) and passed after restoration (`1 passed, 5 warnings in 0.69s`). It checks retention in an early row and removal in a later row and the custom build.
- Non-vacuous: `test_export_rejects_misplaced_fallback` and `test_custom_build_rejects_misplaced_fallback` place the marker on a live assignment in the middle of a function. Removing validation made both tests fail (`0.53s` and `0.31s`). Restoring it made both pass (`0.22s` each).
- Non-vacuous: `test_real_core_exports_have_no_redundant_return_paths[24]` and `test_custom_build_has_no_redundant_return_paths` still fail with the original room fallback (`1.99s` and `0.57s`) and pass with the revised layout (`1.83s` and `0.42s`).
- Rows 1, 23, 24 and 29 and the custom build each have one return, with the area assignment present in rows 1 and 23. Focused export tests: `32 passed, 206 deselected, 5 warnings in 45.58s`. `tests_core`: `84 passed, 5 warnings in 10.25s`, with four passing snapshots. Mypy, the custom build check, and Ruff check and format on the five edited Python files passed.

STEP 2 READY: devices: keep the room fallback before a shared return

Accept a fallback immediately before a plain return so early Core exports keep the room suggestion and row 24 onward and the custom build keep the shared return. Update the row 24 regression test to verify that the export ships the room-area pass and carries no `suggested_area` assignment.

- Non-vacuous: `test_real_areas_row_ships_the_pass_again` failed after removing the inverse marker to restore the area suggestion (`1 failed, 5 warnings in 1.88s`) and passed after restoring the marker (`1 passed, 5 warnings in 1.62s`).
- Full `tests/test_export_core.py` with frozen offline dependencies, `-p no:cacheprovider` and `--no-cov`: `238 passed, 5 warnings in 171.87s (0:02:51)`. Ruff check and format passed on the updated test file.

Integrator committed step 2 as `5249acd` and reported 2,562 passing tests and a passing coverage gate.

STEP 3 READY: changelog: clarify form refills and the startup warning

Remove the password note because the forms already opened with an empty password field. Describe the deprecated alias fix by quoting the warning users saw at startup.

- Reviewed the two edits under `Unreleased`. `git diff --check` passed.

Integrator committed step 3 as `a6b35ef` and reported that the full suite and the coverage gate passed.

STEP 4 READY: setup: reuse the device owner and TLS choice

Resolve the owner once per control and reuse it across planned and unplanned rows. Give the probe and client the same TLS argument and pass through the credential strings supplied by the selectors. This preserves entity selection and the TLS settings applied by the HTTP client.

- Full `tests/test_export_core.py`: `238 passed, 5 warnings in 198.25s (0:03:18)`.
- `tests_core`: `84 passed, 5 warnings in 10.18s`, with four passing snapshots.
- Mypy: `Success: no issues found in 243 source files`. Ruff: `All checks passed!` and `313 files already formatted`. The custom build check and `git diff --check` passed.

Integrator committed step 4 as `d0feaba` and reported 2,562 passing tests and a passing coverage gate.

STEP 5 READY: docs: record P.26b verification

Verify PR 1 in a temporary copy of Core and compare all staged exports with `171efa4`. Record the test and lint results, the unchanged row 4 error, and the change in component size so the integrator can review the final export.

### Core harness

Ran against a temporary copy of Core `32531a32d6` with its existing environment. Exported PR 1 into the copy and ran `python -m script.translations develop --all`, which generated the English component translation.

| Check | Result |
| --- | --- |
| PR 1 tests together with branch coverage | `67 passed, 1 warning in 5.30s`. Component deprecation warnings were treated as errors. |
| PR 1 tests individually | `67/67 passed`, each in its own pytest process and temporary directory. |
| Per-file line coverage | `entity.py` covered 105 of 107 lines (98.13%). The other 13 component files reached 100%. Total line coverage was 608 of 610 (99.67%), with 121 of 124 branches covered. |
| Core Ruff check and format | `All checks passed!` and `20 files already formatted`. |
| Core Pylint | Exit 0 with no diagnostics. |

### Export comparison

Rows 1–3 and 5–29 exported at both `171efa4` and `d0feaba`. Row 4 had the same 26 missing health sensor translations at both revisions. Exported file sets, all test bytes, and all JSON and YAML bytes matched. Only `config_flow.py`, `devices.py`, and `platform_setup.py` changed. The Python syntax trees matched across all 28 exportable rows after accounting for the credential and TLS cleanup, the device-owner lookup, and the room fallback and hub link changes. `wc -l` for PR 1 measured 1,442 → 1,441 Python lines and 1,635 → 1,634 lines including JSON and YAML.

### Repository gates

| Gate | Result |
| --- | --- |
| `pytest -q -p no:cacheprovider --no-cov tests_core` | `84 passed, 5 warnings in 9.70s`, with four passing snapshots. |
| `pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py` | `238 passed, 5 warnings in 203.38s (0:03:23)`. |
| `mypy` | `Success: no issues found in 243 source files`. |
| `ruff check` | `All checks passed!`. |
| `ruff format --check` | `313 files already formatted`. |
| `python scripts/build_custom.py --check` | The generated custom tree is current. |
| `python scripts/build_strings.py --check --require-complete` | Generated translations and icons are up to date. |
| `python scripts/gen_supported.py --check` | `docs/supported-controls.md` is up to date. |

The requested repository gates ran through `uv run --frozen --offline --no-sync`. The full custom suite requires loopback for the fake Miniserver, so the full-suite and coverage results at `d0feaba` are from the integrator. The all-files prek run was left to the integrator's commit hook.

WP P.26 STATUS: DONE | head d0feaba (integrator commits) | PR 1 harness and repository gates passed, and the 29-row sweep matched the intended changes.

## Recheck fix (integrator)

The P.26b recheck (Opus) found that the widened guard accepted any statement
directly before a plain return, so a `!` marker on the live `if` in
`hub_model` silently cut it. The before-return form now only accepts an `if`
without `else` whose body only assigns attributes of the name the following
return returns (the room-suggestion shape in `devices.py`). Four negative
cases, including the `hub_model` shape, fail without the narrowing and pass
with it; the probe on a scratch copy is rejected by `build_custom.py --check`.

STEP 6 READY: core export: accept a fallback before a return only as an attribute-only if

A marker directly before a plain return could cut live control flow at the end of any function. Restrict that form to an if without else that only sets attributes of the returned name, which is the one shape it exists for, and test the rejected shapes in both cut paths.

Recheck 2 (Opus): MERGE, with one minor applied: the before-return form also
refuses a call or await anywhere in the statement and a returned `self`. Two
new negative cases fail without that check and pass with it.

STEP 7 READY: core export: refuse calls and self state in a before-return fallback

A misplaced marker on an attribute-only if could still drop a call, an await or a state change on self. Refuse those shapes too; the room suggestion only reads attributes and still qualifies.
