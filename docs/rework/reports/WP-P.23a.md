# WP-P.23a — core PR 1 structure (B1, B2, M6, minor 1, minor 2)

Branch `wp/P.23a-core-structure` in `wt/P.23a/ha-loxone-miniserver`, base
`bce9a41`. Brief `/Users/alexandergeeraerts/github/wt/opencode/P.23a-prompt.md`;
input `P.0/reports/P.23-core-readiness.md`. One commit per step:
`5fe4eaf` (step 1), `7965157` (step 2), `151cd95` (step 3), `5d9ae20` (step 4),
this docs commit (step 5 + changelog + report).

STATUS: BLOCKED — the only unfinished item is step 3's planner-move half; the
brief's own escape hatch ("or report BLOCKED with the reason if the exporter
cannot express that") applies; reason and evidence below. Everything else is
done and gated.

## What was built

### Step 1 — `5fe4eaf` feature and extension seams out of PR 1

- `features.py` retimed to row 8, `extension.py` to row 18 of
  `docs/core/export-map.yaml`. **Deviation (a):** the brief suggested an
  overlay move; both modules are imported by name by later core-bound modules
  (`__init__.py`, `config_flow.py`, `platform_setup.py`), so an overlay copy
  would break the custom build's imports. Retiming the rows keeps the files
  core-bound and lets the exporter cut them out of PR 1; every call site
  gained a `# feature: features` / `# feature: extension` marker so the
  exporter prunes the statement, not just the import.
- `after_platforms` / `after_start` kwargs (the extension hooks' plumbing)
  deleted from `runtime.py`/`entry.py`; `tests/test_core_pr1.py` retargeted
  to the PR 1 cut.
- Exporter fix found on the way: `_prune_imports` dropped nothing when a
  single-line import was only *partially* pruned; regression test
  `test_a_partial_single_line_import_loses_the_unused_name`.
- Entity legacy-compat members (`LEGACY_DEVICE_TYPES`, `device_type_of`,
  `static_attributes_of`, `state_uuid_of`, `placement_of`,
  `_legacy_state_attributes_wanted`) member-timed to row 21 (diagnostics/
  compat row, their other reader; owner decision D-4).

### Step 2 — `7965157` domain hooks PR 1 has nothing behind

**Deviation (b):** the hooks stay in their source modules (core convention:
`async_setup` lives in `__init__.py`); the export map's `members_from`
timings cut them out of PR 1's export instead of overlay-moving them:

| member | row |
|---|---|
| `__init__.py::CONFIG_SCHEMA`, `async_setup` | 8 (health/row-8 feature) |
| `config_flow.py::async_get_options_flow`, `async_supports_options_flow` | 20 (options_flow.py) |
| `__init__.py::async_remove_config_entry_device` | 24 |
| `config_flow.py::async_get_supported_subentry_types` | 27 (subentry feature hooks) |

The exporter gained `_prune_exports` (drop member-timed defs the row does
not schedule) plus the idempotence guard, and `tests/test_core_pr1.py`
asserts the PR 1 cut strictly (each hook *absent*, and the export still
imports and sets an entry up).

### Step 3 — `151cd95` page metadata and the table assert

- `registry.py`'s `ControlSchema` lost `live_checks`, `evidence` and `notes`;
  `scene.py` stopped passing those kwargs. `scripts/gen_supported.py` carries
  the metadata in `_ROW_METADATA: dict[tuple[str, str], tuple[str, tuple[str, ...], str]]`
  keyed `(platform, key)` (currently `("scene", "scene_pushbutton")` →
  `D`, `LC-B.7-1`, "type 511 only; activation sends pulse"). The generated
  supported-types page is byte-identical (`build_strings`/gen check green).
- The module-level contract assert in `switch.py` (minor 1) is deleted; the
  contract is now `test_a_writable_switch_row_names_both_builders` in both
  `tests_core/loxone_miniserver/test_switch.py` and
  `tests/platforms/test_switch.py` (every `writes` row of `switch.SCHEMAS`
  names a real command, not `switch._no_command`).
- **BLOCKED half — the planner move.** The brief's row-4 move of
  `registry.py`/`platform_setup.py` (switch building from a direct list)
  cannot be expressed, for three independent reasons:
  1. The export markers are forward-only: `_owner()`
     (`scripts/export_core.py:633-646`) keeps a marked statement *while* its
     feature row is exported; there is no inverse marker ("include only
     when row N"), and the exporter has no statement-level "else" form.
  2. The dual-statement shape the mechanism would need (planner call + a
     direct-list call) would run `async_add_entities` twice in the custom
     build; a runtime `if` branch would be the forbidden custom/core fork in
     core-bound code.
  3. Substance: `async_setup_control_devices` (`devices.py:307`, row 1)
     consumes `runtime.plan.device_controls()`, and `plan_entry` fills that
     plan — the planner is load-bearing in PR 1 itself (hub + control
     devices), so PR 1 genuinely *does* need these modules today. A row-4 PR
     1 would have to drop control devices, which is M2/M3 scope the brief
     excludes.

### Step 4 — `5d9ae20` one plain patch point (M6, minor 2)

- Renamed public in `entry.py` + all callers (minor 2; rename chosen over
  merging `entry.py` into `__init__.py`, the other allowed option — smaller
  cutover, `entry.PLATFORMS`/`KILL_TOKEN_TIMEOUT` stay steerable):
  `_build_session`→`build_session`, `_auth_failure_key`→`auth_failure_key`,
  `_async_run_session`→`async_run_session`, `_SessionEvents`→`SessionEvents`.
- The session seam is now `entry.MiniserverClient` — the one constructor
  call inside `build_session`. Patching the *constructor* (not
  `build_session`) is deliberate: `__init__.py` and the overlay bind
  `build_session` by value at import, so a function patch would miss one of
  the two layouts; `MiniserverClient` is a global lookup in `entry.py` at
  call time and the alias file makes the `homeassistant.components`
  spelling resolve to the running module, so **one** patch string works in
  stub core *and* the alias run. The real `build_session` still runs
  (identity, 401 ledger, TLS choice); only the client is the fake.
- Deleted: `flow_module()`, `init_module()`, `runtime_module()` probing and
  the `_core` fallback in `tests_core/loxone_miniserver/conftest.py`;
  `SessionSeam.build` ignores constructor args and no longer records
  `entries` (tests that needed the entry now hold the one they built —
  `entry = synthetic_entry(); await setup_entry(hass, entry)`);
  `custom_components.loxone_miniserver` dropped from `_OUR_LOGGERS`
  (test_init reads the running package's `__name__`, the pattern the flow
  tests already used). `tests_core/conftest.py` gained the
  `.entry` alias (same P.22c duplicate-module reason as `.exceptions`).
- Feature-hook tests (B1): the whole feature-hooks section moved verbatim
  from `test_config_flow.py` to new
  `tests_core/loxone_miniserver/test_feature_hooks.py`, listed on **row 27**
  (row 27's export ⊇ row 20's options hooks ⊇ row 8's `features.py`, so all
  six run; row 20 alone would miss the subentry hook).

## Step 5 — stub-core verification

P.22a2 recipe: exported component under a tree whose
`homeassistant/components` + `script/hassfest` dirs exist, component dir
appended to `homeassistant.components.__path__` from a root `conftest.py`,
run from the tree cwd (pytest-homeassistant loads no `custom_components`);
`pytest.ini` carries the repo's `-p no:aioloxone -p no:respx`;
`translations/en.json` generated from the exported `strings.json` (core CI
runs `script.translations develop`; P.22c recipe).

```text
--pr 1  → 41 passed    (test_config_flow + test_init + test_switch + conftest)
--pr 2  → 42 passed    (+ test_dhcp)
--pr 3  → 46 passed    (+ test_reauth)
--pr 27 → 52 passed    (+ test_feature_hooks; exported with --with-closure, see note)
package.__file__ = the exported file; 'custom_components' not in sys.modules
```

Note: bare `--pr 27` refuses on `value_links.py: imported by sensor.py:76
but not in PRs 1..27` — pre-existing on the base map (sensor.py is row 24,
value_links.py row 28; nothing this package touched), so the local proof
used the exporter's own `--with-closure`; the real core tree has both by
then (row 28 precedes the submission's completion, and each PR runs in a
core checkout that carries its predecessors).

B1 non-vacuity (the move proves itself): the same
`test_feature_hooks.py` run against the **PR 1 export** → `5 failed, 1
passed` (`AttributeError: module ... has no attribute 'features'` — exactly
why the tests could not stay in PR 1); against the **row 27 export** → `6
passed`.

Coverage claim check: `--pr 1` export, `test_config_flow.py` alone (19
tests) → exported `config_flow.py` **112 statements, 0 missed, 100 %** —
the map's `config-flow-test-coverage: done` on row 1 still holds after the
hook tests left.

## Export size (PR 1, `wc -l` of the exported component's `.py`)

| after | lines |
|---|---|
| base `bce9a41` | 4332 |
| step 1 | 3802 |
| step 2 | 3789 |
| step 3 | 3768 |
| step 4 | 3768 (tests/structure only) |

## Restore list for later pull requests

Everything this package cut from PR 1 rides the row named here (all
recorded in `docs/core/export-map.yaml` itself): row 8 `features.py` +
`CONFIG_SCHEMA`/`async_setup`; row 18 `extension.py`; row 20
`async_get_options_flow`/`async_supports_options_flow` (with
`options_flow.py`); row 21 entity legacy members; row 24
`async_remove_config_entry_device`; row 27
`async_get_supported_subentry_types` + `test_feature_hooks.py`.

## Non-vacuity proofs (rule 5)

1. `_prune_imports` partial-single-line fix: new exporter test fails when
   the fix is reverted (the pruned name stays in the import).
2. Step 2: `tests/test_core_pr1.py` strict assertions fail when a
   `members_from` row entry is removed from the map (hook reappears).
3. Step 1 map revert: re-adding `features.py`/`extension.py` to PR 1 errors
   "already a file of PR 8"/"PR 18" (rows are disjoint by construction).
4. Switch contract test: `sed` `switch.py:337` `turn_on_cmd=switch_on` →
   `_no_command` makes `test_a_writable_switch_row_names_both_builders`
   fail (both layouts); restored green.
5. Patch point: mangling the `fake_session` target to
   `entry.NoSuchName` → `13 errors` (`<module
   'custom_components.loxone_miniserver.entry'> does not have the attribute`
   — proof the string resolves through the alias to the *running* module);
   restored → `52 passed`. The renames (step 4a): 33 source tests
   (`tests/test_entry.py`, `tests/test_fake_client_session.py`) green on
   the public names; grep proves zero `_build_session`/`_auth_failure_key`/
   `_async_run_session`/`_SessionEvents` remain.
6. Feature-hooks move: 5 failed vs PR 1 export, 6 passed vs row 27 export
   (step 5 above).

## Gates (worktree, `--frozen`, `-p no:cacheprovider`)

```text
uv run --frozen pytest -q tests_core                    52 passed
uv run --frozen pytest -q tests/test_export_core.py tests/test_core_pr1.py
                                                        115 passed
uv run --frozen pytest -q (full suite)                  2436 passed, 5 skipped (446 s)
uv run --frozen python scripts/check_coverage.py        gate passed, 71 modules
uv run --frozen mypy                                    Success: 233 source files
uv run --frozen ruff check . / ruff format --check .    clean
uv run --frozen python scripts/build_custom.py --check  current with integration/ + custom/overlay/
uv run --frozen prek run --all-files                    all hooks Passed (442 s):
  yaml toml json symlinks large-files private-key end-of-file whitespace,
  ruff check, ruff format, gitleaks, mypy --strict, protected files,
  aioloxone uv source (J-4), guard parity, agent files x2, custom build
  generated, pytest (fast subset)
```

## Deviations and notes

- (a) features/extension retimed via rows + `# feature:` markers, not
  overlay-moved (import graph, step 1).
- (b) domain hooks cut by `members_from`, not overlay-moved (core keeps
  hooks in their modules; the export, not the source, is PR-scoped).
- (c) step 3 planner move BLOCKED (three reasons, step 3 section).
- `custom_components/` regenerated after each source edit and committed.
- No new hardware assumptions: no live-check entries. No protected path
  touched; no `ALLOW_PROTECTED_EDIT`.
