# WP-P.23a — core PR 1 structure (B1, B2, M6, minor 1, minor 2)

Branch `wp/P.23a-core-structure` in `wt/P.23a/ha-loxone-miniserver`, base
`bce9a41`. Brief `wt/opencode/P.23a-prompt.md`;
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

## Fix round P.23a2 (review of 2026-12-10, `P.0/reports/P.23a-review.md`)

Worktree `wt/P.23a2/ha-loxone-miniserver`, branch `wp/P.23a-core-structure`,
base head `1dbf3e8`. One commit per item: M1 `30ff116`, M2 `1a6971b`,
Minor 1 `a4d5e8a`, Minor 2 `7592e14` (carries the `device_type` retime found
by its verification, see below), Minor 3 `9c4b4fe`, Minor 5 `632f810`,
Minor 6 `9006401`, Minor 7 `882b79d`. Minor 4 is this report section.

### M1 — the takeover steps run inside the core hook again (`30ff116`)

The extension seam gained `after_platforms` / `after_start` (default no-op in
`extension.py`); `__init__.py` marks the two calls inside `async_setup_entry`'s
error mapping (`after_platforms` after the platforms forward, before
`start_updates`; `after_start` after `features.async_after_updates`), and the
overlay registers the real bodies in `custom/overlay/compat/hooks.py` (adopt
finish; scanner, takeover issues, legacy-note, event bridge, bridge-issue
refresh). The overlay's own hook is now a thin wrapper again.

New order test `tests/takeover/test_setup_order.py::test_the_takeover_steps_run_around_the_first_push_update`
pins the seam: at `async_finish_after_platforms` the session is still
`CONNECTING` and the entry has its "not continued" report; at the scanner step
it is `CONNECTED` and the phase is done. Non-vacuity proven both directions:
moving the `after_platforms` call past `start_updates` fails the first assert;
moving it before the platform forward fails the second.

### M2 — the PR 1 residue (`1a6971b`)

- `const.FEATURES` is now a `members_from` row-8 member of `const.py` (its
  first reader is `features.py`, row 8) instead of an emptied tuple in every
  export: rows 1-7 have no tuple at all; row 8 has the four features of its
  own row. `cut_registrations` gained the `already_cut` tolerance (a declared
  tuple a scheduled member already carried out is absent on purpose; the
  exact label only, not a prefix). Two synthetic tests pin both edges, each
  proven red by its mutation. `tests/test_core_pr1.py` and the export test
  now expect absence, not emptiness.
- `build_session(hass, entry, *, structure_store: StructureStore | None = None)`
  — the caller decides. Setup marks its `features.structure_store(...)`
  lookup; PR 1's export keeps only the honest default (`store = None`, the
  library's own default value) and a comment. The kill-token pass simply
  calls `build_session(hass, entry)`: no store, so it cannot write back the
  cache file it just deleted. The docstring is caller-agnostic now.
- `STATIC_ATTRIBUTES` and the five `ATTR_*` constants ride row 21 (their only
  reader is the row-21 static path); `SHARED_ATTRIBUTES` is
  `SHARED_ATTRIBUTES = LOCK_ATTRIBUTES` plus a marked union line, so PR 1's
  `_unrecorded_attributes` is exactly what PR 1 puts on the state.
  `ATTR_DEVICE_TYPE_SUB` (row 4's binary_sensor) and the lock attributes stay
  in row 1.

Consequence found while verifying Minor 2 and fixed in `7592e14`: the review's
literal "schedule `device_type` with row 21" breaks every export of rows
6-27 — `energy.py` (row 6) and `light.py` (row 7) pass `device_type=` to the
description, and building their schemas raised `TypeError` (reproduced on the
row-20 export). The field therefore rides row 6, its first writer; the
static-attribute path keeps row 21. If the owner wants the field at 21 after
all, rows 6/7 must not ship before it — that is a submission-plan decision,
not a code question.

### Minor 1 — subentry hook row (`a4d5e8a`)

`async_get_supported_subentry_types` now ships at row 28 with
`subentry_flow.py`; verified on the exports: row 27 has neither the hook nor
the module, row 28 has both.

### Minor 2 — hook tests per row (`7592e14`)

`tests_core/loxone_miniserver/test_feature_hooks.py` split: the four options
tests moved to `test_options_flow_hooks.py` (row 20's `tests:`), the two
subentry tests stay in `test_feature_hooks.py` (row 28's). Row-verified in a
stub core: options file 4 passed on row 20, 4 failed on row 19; subentry
file 2 passed on row 28, 1 failed + 1 passed on row 19 (the {}-default test
passes early by design — it asserts the absent-hook behaviour). The shared
helpers are duplicated between the files on purpose: the exporter copies
files, and each must run alone against its row's export.

### Minor 3 — no private name in an exported test (`9c4b4fe`)

`test_a_writable_switch_row_names_both_builders` left
`tests_core/loxone_miniserver/test_switch.py`; `test_every_writable_row_ships_a_command_builder`
turns HALL and PORCH on and off through the services and asserts the four
wire commands on the fake. Non-vacuity: swapping the plain row's
`turn_on_cmd` back to `_no_command` fails it with `NotImplementedError`; the
table-identity twin (which covers later rows too) stays in
`tests/platforms/test_switch.py`.

### Minor 4 — stale docstrings in the PR 1 export (this section; P.23c's pass)

P.23c's comment pass should fix these exported-docstring statements this WP
made false (they are true of the custom source, false of rows 1-7):

- `__init__.py:11` — "`async_setup` stays the domain-level hook" (cut);
  `__init__.py:16-21` — `:mod:\`.features\`` and "the custom distribution's
  own `__init__.py`" (cut module); after M2 also the "No feature offers a
  structure cache…" comment is only true vacuously.
- `entry.py:13,20-30,48` — the `custom_components…` module refs, the takeover
  steps 4/7 (M1 made these *more* false: they now name `after_platforms`/
  `after_start`), `const.FEATURES` (gone from row 1 since M2).
- `config_flow.py:17-22` — the custom overlay paragraph.
- after M2, `entity.py`'s class docstring keeps its `:device_type:`
  paragraph in PR 1's export while the field itself ships only from row 6
  (the member cut takes the field line, not the class docstring line —
  confirmed on the PR 1 export: docstring present, field absent). The
  `SHARED_ATTRIBUTES` docstring's "whatever ends up on the state" likewise
  reads oddly in rows 1-20, where the static half is absent. Both are
  comment-only fixes for P.23c.

The exporter deliberately does not fail on `custom_components`/`takeover` in
docstrings (the review's alternative): too blunt while rows 1-7 legitimately
reference later rows in prose.

### Minor 5 (`632f810`), Minor 6 (`9006401`), Minor 7 (`882b79d`)

- Owner-local path replaced by `wt/opencode/P.23a-prompt.md`; `grep /Users/`
  over the report is empty.
- `fake_miniserver` patches both seams through the string target
  `homeassistant.components.loxone_miniserver.entry.…` (one spelling with
  `fake_session`); verified in the aliased run (52 passed) and in the PR 1
  stub-core export (14+19+8 passed with the new conftest).
- Three synthetic `_prune_exports` tests (computed entry, non-list, empty)
  next to the prune-imports test; each proven red by deleting/mutating its
  guard in the exporter.

### Gates (final tree, `--frozen`, `-p no:cacheprovider`)

```text
uv run --frozen pytest -q                        2442 passed, 5 skipped (443 s), 472 snapshots
uv run --frozen python scripts/check_coverage.py gate passed, 71 modules
uv run --frozen mypy                             Success: 234 source files
build_custom --check / build_strings --check     current / up to date
gen_supported --check                            up to date
export sweep 1..29 vs base 1dbf3e8               intended diffs only:
  component: __init__/const/entity/entry (+features from 5, +extension from 18,
  config_flow at 27); tests: conftest+test_switch (Minor 3/6),
  test_options_flow_hooks from 20, test_feature_hooks 27 -> 28; no lost names,
  no rule changes; row 4 ExportError identical to base (pre-existing).
stub core, per-row runs: PR1 14+19+8, PR2 dhcp 1, PR3 reauth 4,
  PR19 options-file 4 failed / PR20 options-file 4 passed, PR28 hooks 2 passed.
PR 1 component: 18 files, 3748 lines of Python.
```

M1 is user-visible in the custom build only (setup ordering/error mapping);
M2 and the minors change the export and tests only. `CHANGELOG.md`
`## Unreleased` carries both fix-round sentences in the P.23a entry.

WP P.23a2 STATUS: DONE | head 882b79d (+this report commit) | report docs/rework/reports/WP-P.23a.md | M1, M2 and Minor 1,2,3,5,6,7 fixed, one commit each, all gates and per-row export runs green; device_type retimed to row 6 (owner decision flagged).
