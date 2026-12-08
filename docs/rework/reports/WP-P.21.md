# WP-P.21: core export tooling

Branch `wp/P.21-core-export` from `main@a224590`. Scope: core plan row P.21 (sections
2.1, 2.4, 2.7 and the PR table in section 3). Role: core-pr-preparer. Scratch core
checkout `~/github/wt/P.21/core` (Home Assistant core 2026.11.0, `74cf5a49`).

## Outcome in one paragraph

The three scripts, the export map, the tests and the owner patch are in place. All
worktree gates pass. PR 1 **cannot** be exported as the plan's row says today: the
row files import 27 modules of later PRs. `registry.py` imports all 17 platforms,
and `__init__.py`/`entry.py`/`config_flow.py`/`platform_setup.py` wire services,
dynamic, stale, issues, value links, options, subentries and selective. The exporter
fails loudly on that, as designed. With `--with-closure` the whole core-bound tree
(47 modules) exports, imports cleanly as `homeassistant.components.loxone_miniserver`,
and passes every hassfest plugin except one. The tier `bronze` is rejected while
`brands` and `dependency-transparency` are `todo`, and the plan asks for exactly
that combination (Q1). pylint and core pytest are blocked by packages missing from
the uv cache (listed below).

## What each script does

### `scripts/export_core.py --pr <n> [--dest <core>] [--with-closure]`

- Reads `docs/core/export-map.yaml` (new): one row per core PR 1–29 from plan
  section 3, with `files`, `tests`, `tier`, `quality_scale` claims and `merged`.
  The export for PR `n` is cumulative over rows `1..n`. A test pins that every
  file of `integration/loxone_miniserver/` sits in exactly one row or is
  generated, and that there are 29 rows.
- Copies the row files byte for byte. It replaces
  `<core>/homeassistant/components/loxone_miniserver/` and
  `<core>/tests/components/loxone_miniserver/` as whole directories, so the
  checkout holds exactly the subset. It refuses a destination without
  `homeassistant/components` and `script/hassfest`, and writes nothing when any
  problem is found.
- **Manifest (2.1).** It drops `version` and `issue_tracker` and sets the core
  documentation URL, `loggers: ["aioloxone"]` and `quality_scale` from the row's
  tier. Keys the map schedules for later PRs stay out: `dhcp` appears from PR 2
  on. Keys are written in hassfest order. The `categories` question in plan 2.1
  is answered: hassfest 2026.11.0 accepts both entries.
- **strings.json (2.4).** A key is kept when the exported code names it: a string
  literal (docstrings excluded), an `async_step_<id>` method, an f-string prefix
  (`f"cause_{…}"` keeps `cause_*`), a `const.py` constant that another exported
  module references, or a key implied by a Home Assistant flow helper
  (`_abort_if_unique_id_mismatch` implies `unique_id_mismatch`). Sections owned by
  a module (`config`→`config_flow.py`, `options`, `config_subentries`,
  `services`, `system_health`) go when their module does. `entity.<platform>`
  needs `<platform>.py`. `services.<x>` needs `services.yaml`.
  `[%key:component::loxone_miniserver::…%]` targets are pulled in, and a dangling
  one is an error.
- **translation_key check.** Every `translation_key=` keyword and
  `_attr_translation_key` assignment is resolved. Literals, module constants and
  f-string prefixes are checked against `exceptions` (a call carrying
  `translation_domain=` or named `*Error`), `issues`, `selector` or
  `entity.<platform>`. Keys computed at runtime (a parameter) are listed as notes.
- **icons.json** is reduced to the entity keys and actions that survive.
- **quality_scale.yaml (2.7).** All 54 rules, in the repository's order and tier
  groups. A rule is `done`/`exempt` only when a row up to `n` claims it, and every
  other rule is `todo`. `brands` stays `todo` until `brands_merged: true`. A `done`
  claim whose repository status is not `done` is an error, and so is an exemption
  without a comment. The exporter warns when the declared tier has unmet rules
  (hassfest's own check) or when a test rule is claimed without exported tests.
- **Custom-only guard.** It fails on any import whose module path or imported name
  hits `compat`, `takeover`, `legacy_compat` (or `LEGACY_COMPAT`/`TAKEOVER`
  names), any module that only `custom/overlay/` has, any absolute self-import
  (`custom_components…`, `homeassistant.components.loxone_miniserver…`, bare
  `loxone_miniserver…`), and relative imports above the package.
- **Closure guard.** A relative import of a module that belongs to a later row is
  an error naming importer and line, with `(TYPE_CHECKING)` marked.
  `--with-closure` adds those modules (plus `services.yaml` with `services.py`)
  and tags them `(closure)` in the listing.
- `brand/` and `translations/` can never be listed in a row.

### `scripts/sync_from_core.py --core <core> [--apply | --init-base]`

For rows with `merged: true`, core is the source. For each row file and row test
it compares the repository file, the core file and a base hash in
`docs/core/core-sync.json`:

| state | action |
|---|---|
| repo == core | in sync |
| repo == base, core differs | dry run shows the diff, and `--apply` writes core's version and moves the base |
| repo != base | **refused** (local edit of a merged file), also with `--apply` |
| no base | refused, and `--init-base` records it when the PR merges |
| missing in core or in the repository | refused |

Generated files (`manifest.json`, `strings.json`, `icons.json`,
`quality_scale.yaml`) are diffed against what the exporter writes today and are
never written: their sources must be reconciled by hand. Dry run is the default.
Exit 1 when anything is refused. Today no row is merged, so it prints "nothing to
sync".

### `scripts/core_test.sh [--core DIR] [--venv NAME] [--aioloxone PATH|SPEC] [--online] [--any-ha] STEP`

Steps are `venv | hassfest | import | pylint | pytest | all`. Exit codes: 0 ok,
1 a check failed, 2 usage/setup, 3 a package is not available offline (uv's
message names it), 4 no core tests exported.

**How the venv is built** (`<core>/.venv-loxone`, `uv venv` + `uv pip install`,
`--offline` unless `--online`):

- `pytest-homeassistant[bluetooth]==<core version>`. This is the plugin core's
  2026.11 tests are built on (core's `tests/conftest.py` is a stub; the fixtures
  come from the plugin). It pins `homeassistant==<core version>`. The `[bluetooth]`
  extra brings `aiohasupervisor`, which core's `tests/components/conftest.py`
  imports.
- At core's own pins, read from `requirements_test*.txt`,
  `package_constraints.txt` and `requirements_all.txt`: `tqdm` (hassfest), `ruff`
  (hassfest formats generated files), `pylint`, `astroid`,
  `pylint-per-file-ignores`, `pytest-cov`, `pytest-unordered`, `pytest-timeout`,
  `numpy` and `PyTurboJPEG` (the camera platform imports `stream`).
- The integration's requirements from the exported manifest, or `--aioloxone`
  (a directory is installed editable).
- `homeassistant` is imported from the checkout, not the wheel. Every step runs
  from `<core>`, and the import step asserts the origin. The checkout's version
  must equal this repository's `pytest-homeassistant` pin unless `--any-ha` is
  given.
- `hassfest`: `PYTHONPATH=packages/hassfest python -m script.hassfest --integration-path homeassistant/components/loxone_miniserver`.
  In 2026.11 hassfest is split into a package, and without that path it fails
  with `No module named 'hassfest'`.
- `pylint`: core's own config with `PYTHONPATH=packages/pylint-home-assistant`.
- `pytest`: `script.translations develop --integration loxone_miniserver` (tests
  load `translations/en.json`), then `pytest tests/components/loxone_miniserver`.

## PR 1 export file list

Strict export, `--pr 1` (pasted, exit 1):

```
$ uv run --frozen python scripts/export_core.py --pr 1 --dest ../core
export_core: PR 1 cannot be exported:
  - alarm_control_panel.py: imported by registry.py:244 but not in PRs 1..1 (move the code, add the file to a row, or export with --with-closure)
  - binary_sensor.py: imported by registry.py:244 but not in PRs 1..1 (…)
  - button.py: imported by registry.py:244 …
  - camera.py: imported by registry.py:244 …
  - climate.py: imported by registry.py:244 …
  - coordinator.py: imported by __init__.py:32, runtime.py:48 (TYPE_CHECKING) …
  - cover.py: imported by registry.py:244, runtime.py:49 (TYPE_CHECKING) …
  - dynamic.py: imported by __init__.py:32, entry.py:72, runtime.py:50 (TYPE_CHECKING) …
  - event.py: imported by registry.py:244 …
  - fan.py: imported by registry.py:244 …
  - issues.py: imported by __init__.py:32 …
  - light.py: imported by registry.py:244 …
  - media_player.py: imported by registry.py:244 …
  - number.py: imported by registry.py:244 …
  - options_flow.py: imported by config_flow.py:91 …
  - scene.py: imported by registry.py:244 …
  - select.py: imported by registry.py:244 …
  - selective.py: imported by platform_setup.py:53 …
  - sensor.py: imported by registry.py:244 …
  - services.py: imported by __init__.py:46 …
  - stale.py: imported by __init__.py:47, platform_setup.py:57 …
  - structure_cache.py: imported by __init__.py:48, entry.py:87 …
  - subentry_flow.py: imported by config_flow.py:73 …
  - text.py: imported by registry.py:244 …
  - unsupported.py: imported by __init__.py:32 …
  - value_links.py: imported by __init__.py:32 …
  - weather.py: imported by registry.py:244 …
exit=1
```

(The "…" stands for the same suffix as the first line. Full output is in the run
log; the lines are otherwise verbatim.)

PR 1 row files (map, from plan section 3 plus the two helper modules the row's
setup needs): `__init__.py`, `entry.py`, `extension.py`, `config_flow.py`,
`const.py`, `runtime.py`, `entity.py`, `registry.py`, `platform_setup.py`,
`devices.py`, `unique_ids.py`, `commands.py`, `exceptions.py`, `serial.py`,
`switch.py`; generated: `manifest.json`, `strings.json`, `icons.json`,
`quality_scale.yaml`. `entry.py` and `extension.py` are not named in the plan row
but hold PR 1's setup helpers (P.12) and the entity seams (P.20a).

With `--with-closure` (exit 0), 52 component files, 0 test files (corrected in P.21b; the first version said 51):

```
row (15):     __init__ entry extension config_flow const runtime entity registry platform_setup
              devices unique_ids commands exceptions serial switch
generated (4): manifest.json strings.json icons.json quality_scale.yaml
closure (33): alarm_control_panel binary_sensor button camera climate coordinator cover dynamic
              energy event fan health issues light media_diagnostics media_player number
              options_flow scene select selective sensor services services.yaml stale
              structure_cache subentry_flow text units unsupported value_links weather
              window_contacts
not exported: diagnostics.py repairs.py replaced.py system_health.py
warning: quality_scale: config-flow-test-coverage claimed done but the export carries no core tests
warning: quality_scale: tier bronze declared but these rules are todo (hassfest rejects that): brands, dependency-transparency
warning: no core tests for PRs 1..1 under tests_core/loxone_miniserver (P.22 ports them)
note: commands.py:125: exceptions translation_key computed at runtime, not checked
note: commands.py:124: exceptions translation_key computed at runtime, not checked
note: issues.py:121: issues translation_key computed at runtime, not checked
note: services.py:242: exceptions translation_key computed at runtime, not checked
note: services.py:260: exceptions translation_key computed at runtime, not checked
note: sensor.py:700: entity translation_key computed at runtime, not checked
note: health.py:150: entity translation_key computed at runtime, not checked
written: …/P.21/core/homeassistant/components/loxone_miniserver
removed (no tests): …/P.21/core/tests/components/loxone_miniserver
```

(The listing is condensed into the groups above; the exporter prints one path per
line.) With the closure the strings subset equals the full core `strings.json`:
the closure is the whole tree, so the reduction only becomes visible after the
split. The tests pin the reduction on a fake tree.

Exported manifest:

```json
{
  "domain": "loxone_miniserver",
  "name": "Loxone Miniserver",
  "categories": ["hubs_protocols.building_automation", "hubs_protocols.smart_home_hubs"],
  "codeowners": ["@alxzndr"],
  "config_flow": true,
  "documentation": "https://www.home-assistant.io/integrations/loxone_miniserver",
  "integration_type": "hub",
  "iot_class": "local_push",
  "loggers": ["aioloxone"],
  "quality_scale": "bronze",
  "requirements": ["aioloxone==0.1.0"]
}
```

Exported `quality_scale.yaml` statuses: Bronze `done` for appropriate-polling
(core comment, no coordinator in PR 1), common-modules, config-flow,
config-flow-test-coverage, docs-high-level-description,
docs-installation-instructions, docs-removal-instructions, entity-event-setup,
entity-unique-id, has-entity-name, runtime-data, test-before-configure,
test-before-setup, unique-config-entry. Bronze `exempt`: action-setup and
docs-actions ("This pull request adds no actions"), docs-conditions, docs-triggers.
Bronze `todo`: brands, dependency-transparency. Every Silver, Gold and Platinum
rule is `todo`. Evidence for each `done`: the repository's `quality_scale.yaml`
has it `done` (the exporter refuses otherwise), and hassfest's rule validators
for config-flow, runtime-data, test-before-setup and unique-config-entry ran on
the exported code without a finding (output below). config-flow-test-coverage is
claimed, but the export has no tests yet: the exporter warns, and P.22 makes it true.

## Scratch-checkout outputs (core 2026.11.0)

Venv used: `core/.venv-loxone`. It was built offline by hand before
`core_test.sh` existed, with the packages that are in the uv cache:
`pytest-homeassistant==2026.11.0`, `-e ../aioloxone`, `tqdm==4.70.1`,
`pytest-cov==7.1.0`, `pytest-unordered==0.8.0`, `pytest-timeout==2.4.0`,
`numpy==2.3.2`, `PyTurboJPEG==1.8.3`, and **`ruff==0.15.20`** (core pins 0.17.3,
which is not cached). Core's `pyproject.toml` requires ruff `>=0.17.3`. In the
**scratch checkout only** I commented that `required-version` line, because
otherwise hassfest dies in its first generator (`ruff failed: Required version
>=0.17.3 does not match the running version 0.15.20`). That is a deviation from
core; it affects only the formatting of generated files.

`core_test.sh venv` itself, offline (exit 3, as documented):

```
$ bash scripts/core_test.sh --core ../core --aioloxone ../aioloxone venv
core_test: venv …/P.21/core/.venv-loxone (Home Assistant 2026.11.0, offline)
Using CPython 3.14.8 interpreter at: /opt/homebrew/opt/python@3.14/bin/python3.14
  × No solution found when resolving dependencies:
  ╰─▶ Because ruff==0.17.3 needs to be downloaded from a registry and you
      require ruff==0.17.3, we can conclude that your requirements are
      unsatisfiable.
core_test: the venv cannot be built offline - the packages named above are not in the uv cache
exit=3
```

### hassfest

```
$ bash scripts/core_test.sh --core ../core hassfest
Validating application_credentials... done in 0.08s
Validating bluetooth... done in 0.04s
Validating codeowners... done in 0.00s
Validating conditions... done in 0.00s
Validating config_schema... done in 0.00s
Validating dependencies... done in 0.53s
Validating dhcp... done in 0.04s
Validating icons... done in 0.00s
Validating integration_info... done in 0.00s
Validating integration_type... done in 0.00s
Validating json... done in 0.00s
Validating labs... done in 0.04s
Validating lorawan... done in 0.04s
Validating manifest... done in 0.00s
Validating mqtt... done in 0.04s
Validating quality_scale... done in 0.01s
Validating requirements... done in 0.00s
Validating services... done in 0.00s
Validating ssdp... done in 0.04s
Validating translations... done in 0.01s
Validating triggers... done in 0.00s
Validating usb... done in 0.04s
Validating zeroconf... done in 0.04s
Validating config_flow... done in 0.03s

Integrations: 1
Invalid integrations: 1

Integration loxone_miniserver - homeassistant/components/loxone_miniserver:
* [ERROR] [QUALITY_SCALE] Quality scale tier bronze requires quality scale rules to be met:
  brands: todo
  dependency-transparency: todo

exit=1
```

The only error is the tier/`todo` conflict (Q1). manifest, translations,
icons, services, config_flow, dependencies, dhcp, codeowners and the
quality-scale rule validators all pass.

### CODEOWNERS and generated files

```
$ PYTHONPATH=packages/hassfest .venv-loxone/bin/python -m script.hassfest --action generate -p codeowners,config_flow,dhcp,integration_info
Integrations: 1563
Invalid integrations: 0
--- CODEOWNERS
+/homeassistant/components/loxone_miniserver/ @alxzndr
--- homeassistant/generated/config_flows.py
+        "loxone_miniserver",
--- homeassistant/generated/integrations.json
+    "loxone_miniserver": { "name": "Loxone Miniserver", "integration_type": "hub",
+      "categories": [...two entries...], "config_flow": true, "iot_class": "local_push" },
```

There is no `/tests/components/loxone_miniserver/` CODEOWNERS line yet: hassfest
adds it only when that directory exists (P.22). `integrations.json` also gained 65
unrelated `"name"` lines for other integrations. That is an artefact of this
scratch checkout lacking generated translations, not of our files.

### Import check

```
$ bash scripts/core_test.sh --core ../core import
core_test: imported 47 modules of homeassistant.components.loxone_miniserver
exit=0
```

(`homeassistant` is asserted to come from the checkout.)

### pylint (blocked)

```
$ bash scripts/core_test.sh --core ../core pylint
…/P.21/core/.venv-loxone/bin/python: No module named pylint
exit=1
```

### core pytest (blocked; scratch smoke only)

```
$ bash scripts/core_test.sh --core ../core pytest
core_test: no core tests at tests/components/loxone_miniserver (export_core.py exported none for this PR)
exit=4
```

To exercise core's harness at all, I wrote a throw-away smoke test **in the
scratch checkout only** (`tests/components/loxone_miniserver/test_smoke.py`; it is
not in this repository and is not a PR test). It loads the integration as built-in
with tier bronze and opens the user step form:

```
$ .venv-loxone/bin/python -m script.translations develop --integration loxone_miniserver
Generating translations for loxone_miniserver
$ .venv-loxone/bin/python -m pytest tests/components/loxone_miniserver -p no:cacheprovider -q   # with core conftests
ImportError while loading conftest '…/P.21/core/tests/components/conftest.py'.
tests/components/conftest.py:16: in <module>
    from aiohasupervisor import SupervisorClient, SupervisorNotFoundError
E   ModuleNotFoundError: No module named 'aiohasupervisor'
exit=4

$ .venv-loxone/bin/python -m pytest tests/components/loxone_miniserver -p no:cacheprovider -q --noconftest   # plugin fixtures only
..                                                                       [100%]
2 passed in 0.52s
exit=0
```

Non-vacuity of the smoke: with the tier assertion changed to `"gold"`, it failed
with `AssertionError: assert 'bronze' == 'gold'`. The `--noconftest` run is
partial evidence: it uses the `pytest_homeassistant` plugin fixtures without core's
`tests/conftest.py` and `tests/components/conftest.py`.

## Blocked, and exactly what it needs

| Step | Blocked by | Needs (not in the uv cache, no download allowed) |
|---|---|---|
| `core_test.sh venv` offline | resolver stops at the first missing package | `ruff==0.17.3`, `pylint==4.1.3`, `astroid==4.3.4`, `pylint-per-file-ignores==4.0.0`, `aiohasupervisor==0.8.1`, `aiousbwatcher==1.1.2`, `serialx==1.15.1` (the last three come via `pytest-homeassistant[bluetooth]`). Checked one by one with `uv pip install --offline --dry-run`. Cached: `pytest-homeassistant==2026.11.0`, `bluetooth-adapters==2.4.0`, `bluetooth-auto-recovery==1.6.4`, `bluetooth-data-tools==1.29.24`, `habluetooth==7.1.2`, `tqdm`, `pytest-cov`, `pytest-unordered`, `pytest-timeout`, `numpy`, `PyTurboJPEG`. |
| pylint plugin | `pylint` missing | `pylint==4.1.3`, `astroid==4.3.4`, `pylint-per-file-ignores==4.0.0` |
| core pytest with core's conftests | `aiohasupervisor` missing | `aiohasupervisor==0.8.1` (and the rest of the `[bluetooth]` extra) |
| core pytest proper | no core-layout tests exist | P.22 (port the PR 1 test list onto `FakeClient`) |
| hassfest with core's ruff | `ruff==0.17.3` missing | `ruff==0.17.3`; with it, no edit to core's `pyproject.toml` is needed |

Owner command once online: `bash scripts/core_test.sh --core <core> --online all`
(or the workflow below).

## Owner patch

`docs/provenance/proposed-patches/P.21-core-checks.patch`. It changes only
`.github/workflows/core-checks.yml`. Base `main@a224590`; sha256
`166258d797ca7dc0bd7bfa0c53d0ad799902a16dc804a3a56bcf9c31200e59dd`.
`git apply --check` passes in a scratch clone at `a224590`. Applied there, the
result is byte-identical to the proposed workflow. The README sha table has a row
for it. The brief names `docs/rework/owner-patches/`; the patch sits in
`docs/provenance/proposed-patches/` instead, where the protocol skill, the
P.19 precedent and the README's sha table put owner patches.

What it changes: inputs `pr` (default 1), `with_closure` (default true until PR 1
is cut down) and `core_ref` (default `dev`). The job exports with
`export_core.py` (`uv run --no-project --with pyyaml`) instead of copying
`custom_components/`. `core_test.sh --online --any-ha venv` replaces
`pip install -r requirements_test.txt`. Then `hassfest`, `import`, `pylint` (core's
own config, no `--disable=import-error`) and `pytest` steps run, each with
`if: !cancelled()` so every result shows. The last step regenerates
CODEOWNERS/`config_flows.py` and prints the diff. The job keeps
`continue-on-error: true` and `workflow_dispatch` only.

Note: the guard refuses shell commands that name the workflow path, even reads and
scratch copies. The patch was built from Read/Write copies with a difflib script
and checked with `git apply --check` (that command does not name the path).

## Tests and non-vacuity

- `tests/test_export_core.py` (51): real-tree map coverage, strict PR 1 failure
  on the real tree, the closure export's core shape, map validation (8 cases),
  cumulative subsets, closure plus TYPE_CHECKING labelling, `services.yaml`
  companion, 12 custom-only import spellings (checkout untouched afterwards),
  manifest variant and order, the exact strings subset, PR 2 additions, icons,
  4 unresolved-key kinds, runtime-key notes, dangling placeholder, quality-scale
  statuses, brands gating, 3 false claims, the test-rule warning, missing tests,
  directory replacement, refusal of a non-core destination, CLI listing.
- `tests/test_sync_from_core.py` (11): nothing merged, non-core destination,
  in sync after export, no base, dry run then apply (base moves), local edit
  refused with `--apply`, missing in core, missing here, generated diff never
  written, generated not compared when the export fails, binary diff.
- `tests/test_core_test_script.py` (14): usage errors, `--help` recipe, non-core
  dir, version guard and `--any-ha`, the exact offline `uv` command lines (fake
  `uv` on PATH), `--online` and editable `--aioloxone`, exit 3 offline, missing
  export, missing venv, import step success and failure, pytest exit 4.
- Shared fake trees: `tests/core_export_helpers.py`.

Non-vacuous: each guard was reverted in place and the suite re-run (then
restored):

| mutation | result |
|---|---|
| `export_core.py`: custom-only check skipped | 12 failed |
| `sync_from_core.py`: local-edit refusal `elif False:` | 1 failed (`test_local_edit_of_a_merged_file_is_never_overwritten`) |
| `core_test.sh`: `--offline` dropped | 1 failed (`test_venv_recipe_is_offline_and_pinned_by_core`) |
| `export_core.py`: `manifest_keys_from` schedule ignored | 2 failed |

During development the strings test caught a real bug: assignment targets in
`const.py` counted as references, so every constant looked used.

Coverage: the gate measures `custom_components/loxone_miniserver` only. The
scripts add no integration code, and the gate still passes (below).

## Gates (worktree, this session)

```
$ uv run --frozen pytest -p no:cacheprovider -q -x
472 snapshots passed.
2338 passed, 7 skipped, 7 warnings in 470.26s (0:07:50)
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 70 modules.            exit=0
$ uv run --frozen mypy
Success: no issues found in 220 source files    exit=0
$ uv run --frozen ruff check .
All checks passed!                              exit=0
$ uv run --frozen ruff format --check .
289 files already formatted                     exit=0
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date exit=0
```

```
$ uv run --frozen prek run --all-files      (with this package's files staged)
check yaml / check json / check toml / broken symlinks / large files / private key ... Passed
fix end of files / trim trailing whitespace / ruff check / ruff format ............ Passed
Detect hardcoded secrets / mypy --strict ........................................... Passed
protected files / aioloxone uv source / guard parity ............................. Passed
agent files in sync with AGENTS.md / agent files meta test ........................ Passed
pytest (fast subset, no network) .................................................. Passed
prek exit=0
```

## Questions

**Q1. Tier `bronze` in PR 1 while `brands` and `dependency-transparency` are `todo`.**
Plan 2.7 asks for both: manifest `"quality_scale": "bronze"`, and `brands` `todo`
until the brands PR merges. hassfest 2026.11.0 rejects the combination
(`Quality scale tier bronze requires quality scale rules to be met: brands: todo,
dependency-transparency: todo`; `script/hassfest/quality_scale.py:2162-2175`).

- (a) Keep `bronze` and make both rules true before PR 1 is opened: brands PR
  merged (OS-8) and aioloxone 0.2.0 published with attestations (OS-1–OS-3). Then
  set `brands_merged: true` and claim `dependency-transparency: done` in row 1.
  This costs PR 1's opening date, which waits for both.
- (b) Open PR 1 with `brands`/`dependency-transparency` `todo` and expect red
  hassfest until they land. A core reviewer will not merge that.
- (c) Mark them `exempt`. That is not honest for either rule.

Recommendation: (a). The map already has the switch (`brands_merged`, the row-1
claim). P.25 flips them when OS-3 and OS-8 are done.

**Q2. PR 1's closure is the whole tree.** As written in plan section 3, PR 1
needs the code split first. `registry.py` must stop importing every platform (a
per-platform registration, or the table moving into each platform module).
`__init__.py`/`entry.py` must stop wiring services, dynamic, stale, issues,
unsupported, value links and the structure cache unconditionally.
`config_flow.py` must stop importing `options_flow`/`subentry_flow`, and
`platform_setup.py` must stop importing `selective`/`stale`. Options:

- (a) A refactor WP before P.25 that introduces those seams, so that strict
  `--pr 1` passes. This is the plan's intent.
- (b) Grow row 1 to the closure. That is 18,889 lines of `.py` (including
  docstrings and comments; the 15 row files alone are 3,923) against the plan's
  ~2,000 code lines and its 1,500 floor.

Recommendation: (a). The exporter's strict failure list above is that WP's
checklist, and `--with-closure` keeps the core checks usable meanwhile.

## Owner steps

- Apply `P.21-core-checks.patch` (protected workflow); run "Core checks
  (manual)" once with `pr=1`, `with_closure=true` to get the online pylint and
  pytest results.
- Answer Q1 and Q2.

## Not verified

- pylint with the core plugin, and core pytest with core's conftests: blocked
  offline (table above). Owner: `bash scripts/core_test.sh --core <core> --online all`.
- hassfest with core's pinned `ruff==0.17.3` (run here with 0.15.20 and core's
  `required-version` commented out in the scratch checkout).
- Core's socket policy against the loopback fake (P.22's question).
- The proposed workflow has not run on GitHub (no push allowed). Its YAML parses
  with PyYAML (3 inputs `core_ref`, `pr`, `with_closure`; 10 steps), and the
  steps it calls ran locally as above.

## Commit and status

One commit on `wp/P.21-core-export` (`core: add export, sync and core-test tooling`).
No trailers. `git status` is clean afterwards. The scratch core checkout keeps the
PR 1 closure export, the regenerated CODEOWNERS/`config_flows.py`, the
commented ruff `required-version` and the smoke test. It is throwaway.

---

# P.21b: fix round

Brief `~/github/wt/opencode/P.21b-prompt.md`; review
`~/github/wt/P.0/reports/P.21-review.md` (FIX FIRST). Same branch, one more commit
on top of `10bebe1`. The orchestrator fetched the seven packages missing from the uv
cache in P.21 (with the owner's approval), so the venv, hassfest with core's own
ruff, pylint and core pytest now run offline. Their output is below.

## Owner decisions recorded (2026-12-07)

- **Q1 (tier `bronze` while `brands` and `dependency-transparency` are `todo`).**
  PR 1 waits until the brands PR is merged and aioloxone 0.2.0 is published with
  attestations. Row 1 keeps `tier: bronze`, and the map keeps its switches
  (`brands_merged: false`; `dependency-transparency` is not claimed). Nothing is
  marked exempt. The export says `submission: NOT READY` until then.
- **Q2 (PR 1's closure is the whole tree).** A separate refactor work package (not
  this one) introduces the seams. `--with-closure` stays as the diagnostic. The
  workflow now defaults to the strict export. The checklist for that refactor is
  below.

## Review items

| # | Review item | Result |
|---|---|---|
| 1 | Strict PR 1 cannot produce the planned submission | **Refactor WP** (owner, Q2). Not fixed here; checklist below. `--with-closure` is opt-in in the workflow now (default `false`). |
| 2 | quality_scale claims without code or tests | Fixed: evidence per claim, test rules need exported tests, action exemptions follow exported actions. |
| 3 | CRITICAL: `--init-base` discards a local edit | Fixed: refused unless `--force-base`, with the diff that would be lost. |
| 4 | strings check misses keys the code uses | Fixed: a resolver finds every key, and an unresolvable key is an error. |
| 5 | custom-only guard skips exported tests | Fixed. |
| 6 | no tier schedule | Fixed: Silver at 20, Gold at 25, Platinum + strict typing at 29; `.strict-typing` written. |
| 7 | `core_test.sh` status loss and wrong exit classes | Fixed. |
| 8 | workflow default `dev` | Fixed: default is the pinned release `2026.11.0`; `--any-ha` and the `any_ha` input documented. |
| 9 | report closure counts | Fixed: 52 component files and 33 closure additions (corrected in place above). |

### Refactor checklist (the strict PR 1 failure list, review item 1 / Q2)

`uv run --frozen python scripts/export_core.py --pr 1 --dest ../core`, exit 1, this
session. Each line is one import the refactor must remove from PR 1's row files.
Strict `--pr 1` passes when the list is empty.

1. `alarm_control_panel.py`: imported by registry.py:244
2. `binary_sensor.py`: imported by registry.py:244
3. `button.py`: imported by registry.py:244
4. `camera.py`: imported by registry.py:244
5. `climate.py`: imported by registry.py:244
6. `coordinator.py`: imported by __init__.py:32, runtime.py:48 (TYPE_CHECKING)
7. `cover.py`: imported by registry.py:244, runtime.py:49 (TYPE_CHECKING)
8. `dynamic.py`: imported by __init__.py:32, entry.py:72, runtime.py:50 (TYPE_CHECKING)
9. `event.py`: imported by registry.py:244
10. `fan.py`: imported by registry.py:244
11. `issues.py`: imported by __init__.py:32
12. `light.py`: imported by registry.py:244
13. `media_player.py`: imported by registry.py:244
14. `number.py`: imported by registry.py:244
15. `options_flow.py`: imported by config_flow.py:91
16. `scene.py`: imported by registry.py:244
17. `select.py`: imported by registry.py:244
18. `selective.py`: imported by platform_setup.py:53
19. `sensor.py`: imported by registry.py:244
20. `services.py`: imported by __init__.py:46
21. `stale.py`: imported by __init__.py:47, platform_setup.py:57
22. `structure_cache.py`: imported by __init__.py:48, entry.py:87
23. `subentry_flow.py`: imported by config_flow.py:73
24. `text.py`: imported by registry.py:244
25. `unsupported.py`: imported by __init__.py:32
26. `value_links.py`: imported by __init__.py:32
27. `weather.py`: imported by registry.py:244

Grouped by cause: items 1-5, 7, 9-10, 12-14, 16-17, 19, 24 and 27 (16 platforms) come
from `registry.py:244` importing every platform. `__init__.py`/`entry.py` wire
coordinator, dynamic, issues, services, stale, structure cache, unsupported and value
links unconditionally. `config_flow.py` imports `options_flow` and `subentry_flow`.
`platform_setup.py` imports `selective` and `stale`. `runtime.py` has
`TYPE_CHECKING` imports of coordinator, cover and dynamic. Those still count,
because core's mypy and pylint resolve them.

## Item 2: quality_scale claims need the code and the tests

- A map claim may now carry `files:` (the code) and `tests:` (core-layout test
  files). The exporter writes `done` only when every named file and test is in the
  export. Otherwise it writes `todo` and prints
  `quality_scale: <rule> claimed done but <x> is not in the export; written as todo`.
- Test rules: `test-coverage` needs at least one exported test, and
  `config-flow-test-coverage` needs `test_config_flow.py`. Both are built in, so
  they apply even when the claim names no tests.
- Action rules (`action-setup`, `action-exceptions`, `docs-actions`): an `exempt`
  ("adds no actions") is written `todo` once the export registers actions, and the
  warning names them.
- A map test pins that every `done` claim of a rule core proves in code names its
  tests. The exempt set is `NO_TEST_RULES`: docs rules, metadata, typing and
  constants.
- The listing ends with `submission: NOT READY - <n> rules of the declared tier are
  not met` while the tier has unmet rules. `Export.ready` carries the same fact.
- Row 1 claims now name their evidence (`config_flow.py` + `test_config_flow.py`,
  `__init__.py` + `test_init.py`, `entity.py` + `test_switch.py`, ...). The test
  names are core's conventional ones; the porting WP (P.22) updates the map if it
  names them otherwise.

## Item 3: `--init-base` never discards a recorded local edit

`sync_from_core.py --init-base` now records a base only where none exists. A file
that still equals its base keeps it (`base kept (unchanged)`). A file edited since
its base is refused: `refused: base kept, <file> has a local edit since its base;
recording it as the base would let --apply replace it with core's version, losing
the lines marked + below (send the edit to core first, or --force-base to re-base
on purpose)`, followed by the diff core → local, so the `+` lines are what would be
lost. Exit 1. Only `--init-base --force-base` replaces such a base, and it names
each file (`base replaced (--force-base)`). `--force-base` without `--init-base` is
a usage error (exit 2). The review's sequence (init, edit both, init again, apply)
is a test: the second init is refused, the base file is unchanged byte for byte,
the apply still refuses, and the edit survives.

## Item 4: every translation key the exported code uses

The old check resolved literals and constants, and turned the rest into notes or a
prefix match. `KeyResolver` replaces it. For every key site (a `translation_key=`
keyword, an `_attr_translation_key`/`translation_key` assignment, or a
`"translation_key":` dict entry) it resolves the finite set of keys:

1. a key set declared in the map for that `(module, expression)`
   (`computed_translation_keys`);
2. a string literal; both arms of a conditional;
3. a parameter with a `Literal[...]` annotation, directly or through a type alias:
   every member is required (`commands._error(key: CommandErrorKey)`,
   `services._fail(key: ServiceErrorKey)`);
4. any other parameter: the argument at every call site that can reach the function
   (same module by name, importing modules by name, any module by attribute;
   private and nested helpers only in their module), resolved recursively
   (`sensor._reading(..., "outdoor_temperature")`, `issues._create(..., "firmware_unsupported")`,
   energy's nested `register(...)`). A function passed around as a value, or a
   call with `*args`/`**kwargs`, is an error;
5. a loop or comprehension variable over a literal sequence, a comprehension, a
   parameter's call-site sequences or a module constant, unpacked by position
   (`for state, key, enabled, diag in ((...), ...)`);
6. a local variable: the union of its assignments; a module constant.

Anything else is an error: `<module>.py:<line>: translation_key <expr> cannot be
resolved statically (declare its keys under computed_translation_keys in the export
map)`. A declaration for an exported module whose expression the code no longer has
is a stale-declaration error. Each resolved key must be in the reduced
`strings.json` under the site's section. Entity keys are scoped to the site's
platform: the module's own name, or `entity_platforms` for modules such as
`energy.py → sensor` and `window_contacts.py → binary_sensor`. A key only another
platform has fails. A `x.translation_key` re-read (the diagnostics rows) is a copy
of a key checked where it was set, and is skipped.

Six computed sites are declared: `cause_*` over `SmokeCause`, energy
`total_*`/`total_neg_*` over `_PERIODS` and `charge_power_1..7`, the 26 health keys
over `HEALTH_KEYS`, and `legacy_field_*`. `test_declared_key_sets_match_the_code`
pins each declaration to the code's own source, so the list cannot drift.

The review's deletions, on a copy of the real tree, exporting PR 29 (all modules):
`entity.sensor.firmware_version`, `entity.sensor.outdoor_temperature`,
`entity.binary_sensor.cause_water`, `exceptions.command_timeout`,
`issues.firmware_unsupported` and `entity.sensor.sd_errors` each fail the export
(`test_real_tree_missing_key_fails_the_export`, 6 cases). The unmodified tree
resolves every key: `--pr 29` exits 0.

## Item 5: the custom-only guard covers exported tests

Every exported test `.py` file goes through `test_import_problems`. The supported
`homeassistant.components.loxone_miniserver[.x]` import is allowed. Errors are
`custom_components…` and `pytest_homeassistant_custom_component`, and any
`compat`/`takeover`/`legacy_compat`/overlay-only module or a
`LEGACY_COMPAT`/`TAKEOVER` name, through the core spelling or a relative import.
There are six failing spellings and one passing case.

## Item 6: tiers per row and strict typing

| row | tier from here | claims added |
|---|---|---|
| 1 | bronze | Bronze rules, plus the Silver/Gold rules whose code is in PR 1 (unloading, unavailable, log-when-unavailable, parallel-updates, integration-owner, devices, entity/exception/icon translations, action-exceptions) |
| 2 | | discovery, discovery-update-info |
| 3 | | reauthentication-flow, reconfiguration-flow |
| 4 | | entity-category, entity-device-class, entity-disabled-by-default |
| 8 | | action-setup, action-exceptions, docs-actions (the actions arrive) |
| 20 | **silver** | docs-configuration-parameters, test-coverage |
| 21 | | diagnostics |
| 24 | | dynamic-devices, stale-devices |
| 25 | **gold** | repair-issues, the remaining docs-* Gold rules |
| 29 | **platinum** | async-dependency, inject-websession, strict-typing |

With `strict-typing` written `done`, `write_export` inserts
`homeassistant.components.loxone_miniserver.*` into core's `.strict-typing` in sorted
position. An export without it removes the line again. The workflow regenerates
`mypy.ini` (`-p mypy_config`) and shows the diff. In the scratch checkout:

```
$ uv run --frozen python scripts/export_core.py --pr 29 --dest ../core
PR 29: 56 component files, 0 test files
…
submission: NOT READY - 31 rules of the declared tier are not met
strict typing: homeassistant.components.loxone_miniserver.* in .strict-typing
exit=0
$ git -C ../core diff -- .strict-typing
@@ -394,6 +394,7 @@ homeassistant.components.london_underground.*
 homeassistant.components.lookin.*
 homeassistant.components.lorawan.*
 homeassistant.components.lovelace.*
+homeassistant.components.loxone_miniserver.*
 homeassistant.components.luftdaten.*
$ bash scripts/core_test.sh --core ../core hassfest     (PR 29 export)
Integrations: 1
Invalid integrations: 1
* [ERROR] [QUALITY_SCALE] [strict-typing] Requirements ['aioloxone==0.1.0'] do not conform PEP 561 (https://peps.python.org/pep-0561/)
* [ERROR] [QUALITY_SCALE] [strict-typing] They should be typed and have a 'py.typed' file
* [ERROR] [QUALITY_SCALE] Please check the documentation at https://contributors.home-assistant.io/core/quality-scale/strict-typing/
* [ERROR] [QUALITY_SCALE] Quality scale tier bronze requires quality scale rules to be met:
  (31 rules: todo)
exit=1
```

The excerpt above is **abridged**: hassfest prints one `Quality scale tier <tier>
requires quality scale rules to be met:` block per unmet tier, with the rule names
under it, and the paste keeps only the lowest ("bronze") heading and a count.
Review P.21b item 4 asked for the breakdown; the full run printed three headings
and P.21c re-derived the same three from the exporter's own tier map:

| tier | unmet rules | which |
|---|---|---|
| bronze | 12 | action-setup, brands, config-flow, config-flow-test-coverage, dependency-transparency, entity-event-setup, entity-unique-id, has-entity-name, runtime-data, test-before-configure, test-before-setup, unique-config-entry |
| silver | 6 | action-exceptions, config-entry-unloading, entity-unavailable, log-when-unavailable, reauthentication-flow, test-coverage |
| gold | 13 | devices, diagnostics, discovery, discovery-update-info, dynamic-devices, entity-category, entity-device-class, entity-disabled-by-default, entity-translations, exception-translations, reconfiguration-flow, repair-issues, stale-devices |

12 + 6 + 13 = 31, the number the exporter reports and the number hassfest counted.
The `.strict-typing` PEP 561 finding is printed before those blocks and is not one
of the 31.

hassfest accepts the `.strict-typing` entry: no "missing from .strict-typing" error.
The PEP 561 error is an artefact of the venv: aioloxone is installed editable from
`../aioloxone` (`--aioloxone`), and the editable distribution's file list has no
`py.typed`, although `../aioloxone/src/aioloxone/py.typed` exists. See "Not
verified". hassfest reports the lowest unmet tier ("bronze") first; the exported
manifest says `"quality_scale": "platinum"`. The scratch checkout was then reset to
the PR 1 closure export. `.strict-typing` is back to core's own content.

## Item 7: `core_test.sh`

- The manifest is parsed in a command substitution whose status is checked, not in
  a process substitution. A manifest that does not parse, or whose `requirements`
  is not a list of strings, exits 2
  (`cannot read the requirements of …/manifest.json: …`) before any `uv pip install`.
- `--core`, `--venv` and `--aioloxone` without a value exit 2 with
  `<option> needs a value` (before: 1 from `set -u`).
- `uv venv` failing exits 2 (`cannot create the venv`).
- Exit 3 is reserved for an offline install whose uv output says a package "needs
  to be downloaded". Any other uv failure, online or offline (a resolver conflict),
  exits 2 with `the venv cannot be built - uv failed`.
- The header documents the exit classes and `--any-ha`: it skips the pin check, but
  the venv still installs `pytest-homeassistant` at the checkout's version, so the
  ref must be a released tag.

## Item 8: workflow owner patch

`docs/provenance/proposed-patches/P.21-core-checks.patch`, rebuilt. Base
`main@a224590` (scratch copy of the workflow verified identical to blob `e97c0e61`).
**sha256 `8722fcc5b35d7aaeb873257a47b5c065344753c41bcfa9af4c59d7e5d392d569`**
(replaces `166258d7…`, README row updated; the sha is of the file as committed, after prek's
trailing-whitespace hook trimmed the blank context lines, re-checked afterwards). `git apply --check` passes in a scratch
clone at `a224590`. Applied there, the workflow is byte-identical to the intended
file, and it parses: inputs `any_ha, core_ref, pr, with_closure`, 10 steps.
Changes against the P.21 version:

- `core_ref` defaults to `2026.11.0`, the release this repository pins, not `dev`.
  The header explains why: `pytest-homeassistant==<checkout version>` exists only
  for released tags.
- `with_closure` defaults to `false`: the strict export, and the diagnostic is
  opt-in (Q2).
- `--any-ha` is no longer hard-coded. A boolean input `any_ha` (default `false`)
  adds it to every step, for a released tag other than the pin.
- The generate step also regenerates `mypy_config` and diffs `mypy.ini` and
  `.strict-typing`.

As in P.21, the guard refuses shell commands naming the workflow path. The base
was read with the Read tool, written to the scratchpad, and its git blob hash
compared with `git ls-tree a224590 .github/workflows/`. The patch was produced with
difflib and checked with `git apply`.

## Scratch-checkout outputs, P.21b (core 2026.11.0, offline, unmodified core)

The scratch checkout was reset first. Core's `pyproject.toml` `required-version`
line is restored (P.21 had commented it out), and the generated files are reset, so
the checks below run against core 2026.11.0 as released, plus the export. The venv
was deleted and rebuilt by the script.

### PR 1 export with `--with-closure` (diagnostic)

```
$ uv run --frozen python scripts/export_core.py --pr 1 --dest ../core --with-closure
PR 1: 52 component files, 0 test files
warning: quality_scale: action-setup claimed exempt but the export registers actions (disable_sun_automation, enable_sun_automation, quick_shade, send_command, send_secured_command); written as todo
warning: quality_scale: config-flow-test-coverage claimed done but the export carries no core tests; written as todo
warning: quality_scale: config-flow claimed done but test_config_flow.py is not in the export; written as todo
warning: quality_scale: docs-actions claimed exempt but the export registers actions (disable_sun_automation, enable_sun_automation, quick_shade, send_command, send_secured_command); written as todo
warning: quality_scale: entity-event-setup claimed done but test_switch.py is not in the export; written as todo
warning: quality_scale: entity-unique-id claimed done but test_switch.py is not in the export; written as todo
warning: quality_scale: has-entity-name claimed done but test_switch.py is not in the export; written as todo
warning: quality_scale: runtime-data claimed done but test_init.py is not in the export; written as todo
warning: quality_scale: test-before-configure claimed done but test_config_flow.py is not in the export; written as todo
warning: quality_scale: test-before-setup claimed done but test_init.py is not in the export; written as todo
warning: quality_scale: unique-config-entry claimed done but test_config_flow.py is not in the export; written as todo
warning: quality_scale: action-exceptions claimed done but test_switch.py is not in the export; written as todo
warning: quality_scale: config-entry-unloading claimed done but test_init.py is not in the export; written as todo
warning: quality_scale: entity-unavailable claimed done but test_switch.py is not in the export; written as todo
warning: quality_scale: log-when-unavailable claimed done but test_init.py is not in the export; written as todo
warning: quality_scale: devices claimed done but test_init.py is not in the export; written as todo
warning: quality_scale: entity-translations claimed done but test_switch.py is not in the export; written as todo
warning: quality_scale: exception-translations claimed done but test_init.py, test_switch.py are not in the export; written as todo
warning: quality_scale: tier bronze declared but these rules are todo (hassfest rejects that): action-setup, brands, config-flow, config-flow-test-coverage, dependency-transparency, docs-actions, entity-event-setup, entity-unique-id, has-entity-name, runtime-data, test-before-configure, test-before-setup, unique-config-entry
warning: no core tests for PRs 1..1 under tests_core/loxone_miniserver (P.22 ports them)
submission: NOT READY - 13 rules of the declared tier are not met
written: ~/github/wt/P.21/core/homeassistant/components/loxone_miniserver
removed (no tests): ~/github/wt/P.21/core/tests/components/loxone_miniserver
exit=0
```

(33 lines `… (closure)` and 4 `… (generated)` omitted; 15 row + 33 closure +
4 generated = 52.) Every Bronze claim with named tests is now `todo`, because P.22
has not ported any tests. The action exemptions are `todo` too, because the closure
carries five actions.

### `core_test.sh venv` (offline, built by the script)

```
$ bash scripts/core_test.sh --core ../core --aioloxone ../aioloxone venv
core_test: venv ~/github/wt/P.21/core/.venv-loxone (Home Assistant 2026.11.0, offline)
Using CPython 3.14.8 interpreter at: /opt/homebrew/opt/python@3.14/bin/python3.14
Creating virtual environment at: ~/github/wt/P.21/core/.venv-loxone
Activate with: source ~/github/wt/P.21/core/.venv-loxone/bin/activate
 + webrtc-models==0.3.0
 + yarl==1.25.1
 + zeroconf==0.152.0
exit=0
```

### hassfest (core's own ruff 0.17.3; nothing in core edited)

```
$ bash scripts/core_test.sh --core ../core hassfest
Integrations: 1
Invalid integrations: 1

Integration loxone_miniserver - homeassistant/components/loxone_miniserver:
* [ERROR] [QUALITY_SCALE] Quality scale tier bronze requires quality scale rules to be met:
  action-setup: todo
  brands: todo
  config-flow: todo
  config-flow-test-coverage: todo
  dependency-transparency: todo
  docs-actions: todo
  entity-event-setup: todo
  entity-unique-id: todo
  has-entity-name: todo
  runtime-data: todo
  test-before-configure: todo
  test-before-setup: todo
  unique-config-entry: todo

exit=1
```

All 24 validators ran (`Validating application_credentials … config_flow`, as in
P.21). The only finding is the tier conflict. Now that the claims are honest it
lists 13 rules: `brands` and `dependency-transparency` (Q1, waiting on OS-8 and
0.2.0), the 9 Bronze rules whose tests are not ported yet (P.22), and the two action
exemptions that the closure invalidates. The strict PR 1 export will not carry the
actions.

### Import

```
core_test: imported 47 modules of homeassistant.components.loxone_miniserver
exit=0
```

### pylint with core's plugin and config (now runs)

```
$ bash scripts/core_test.sh --core ../core pylint
************* Module homeassistant.components.loxone_miniserver.coordinator
homeassistant/components/loxone_miniserver/coordinator.py:79:0: C7411: Derived SensorEntity is recommended to be placed in the 'sensor' module (home-assistant-enforce-class-module)
************* Module homeassistant.components.loxone_miniserver.event
homeassistant/components/loxone_miniserver/event.py:611:4: W7442: The name of translation_key 'doorbell' is the same as the name of device class 'doorbell' ("Doorbell"); remove only its name from strings.json, the key is also used for other translations, icons or in code (home-assistant-redundant-translation-key)
************* Module homeassistant.components.loxone_miniserver.sensor
homeassistant/components/loxone_miniserver/sensor.py:150:4: E7403: Return type should be ['StateType', 'str', 'int', 'float', None, 'date', 'datetime', 'Decimal'] in native_value (home-assistant-return-type)
************* Module homeassistant.components.loxone_miniserver.unsupported
homeassistant/components/loxone_miniserver/unsupported.py:108:0: C7411: Derived SensorEntityDescription is recommended to be placed in the 'sensor' module (home-assistant-enforce-class-module)
homeassistant/components/loxone_miniserver/unsupported.py:127:0: C7411: Derived SensorEntity is recommended to be placed in the 'sensor' module (home-assistant-enforce-class-module)
homeassistant/components/loxone_miniserver/unsupported.py:145:8: W0621: Redefining name 'device_control' from outer scope (line 66) (redefined-outer-name)
************* Module homeassistant.components.loxone_miniserver.media_player
homeassistant/components/loxone_miniserver/media_player.py:160:14: W0621: Redefining name 'wire_volume' from outer scope (line 174) (redefined-outer-name)
homeassistant/components/loxone_miniserver/media_player.py:397:37: E7402: Argument 2 should be of type MediaType | str in async_play_media (home-assistant-argument-type)
************* Module homeassistant.components.loxone_miniserver.value_links
homeassistant/components/loxone_miniserver/value_links.py:128:0: C7413: 'CONF_OFFSET' is already defined in homeassistant.const with the same value, import it instead of redefining it (home-assistant-duplicate-const)
homeassistant/components/loxone_miniserver/value_links.py:742:0: C7411: Derived SensorEntity is recommended to be placed in the 'sensor' module (home-assistant-enforce-class-module)
************* Module homeassistant.components.loxone_miniserver.binary_sensor
homeassistant/components/loxone_miniserver/binary_sensor.py:475:8: C7402: User visible logger messages must start with a capital letter or downgrade to debug (home-assistant-logger-capital)
homeassistant/components/loxone_miniserver/binary_sensor.py:617:4: W7442: The name of translation_key 'presence' is the same as the name of device class 'presence' ("Presence"); remove the translation_key and its strings.json entry (home-assistant-redundant-translation-key)
homeassistant/components/loxone_miniserver/binary_sensor.py:635:4: W7442: The name of translation_key 'lock' is the same as the name of device class 'lock' ("Lock"); remove the translation_key and its strings.json entry (home-assistant-redundant-translation-key)
************* Module homeassistant.components.loxone_miniserver.select
homeassistant/components/loxone_miniserver/select.py:423:12: C7412: Setting `select_cmd=None` is redundant, it is already the default (home-assistant-entity-description-redundant-default)
homeassistant/components/loxone_miniserver/select.py:424:12: C7412: Setting `writes=False` is redundant, it is already the default (home-assistant-entity-description-redundant-default)
************* Module homeassistant.components.loxone_miniserver.devices
homeassistant/components/loxone_miniserver/devices.py:143:46: W7429: format_mac() is unnecessary with CONNECTION_NETWORK_MAC; the device registry normalizes MAC addresses automatically (home-assistant-unnecessary-format-mac)
************* Module homeassistant.components.loxone_miniserver.const
homeassistant/components/loxone_miniserver/const.py:51:0: C7413: 'CONF_TOKEN' is already defined in homeassistant.const with the same value, import it instead of redefining it (home-assistant-duplicate-const)
homeassistant/components/loxone_miniserver/const.py:160:0: C7413: 'ATTR_LOCKED' is already defined in homeassistant.const with the same value, import it instead of redefining it (home-assistant-duplicate-const)
exit=1
```

That is 18 findings in the 52-file closure. Only three are in PR 1 row files:
`devices.py:143` (`format_mac()` unnecessary) and `const.py:51`/`const.py:160`
(`CONF_TOKEN`, `ATTR_LOCKED` duplicate `homeassistant.const`). The rest belong to
later rows: platform-class placement in `coordinator.py`/`unsupported.py`/`value_links.py`,
redundant translation keys `doorbell`/`presence`/`lock`, `sensor.py:150` return
type, `media_player.py:397` argument type, a logger capital, two redundant
description defaults, two redefined names and `CONF_OFFSET`. They are integration
code findings for the PR packages that export those files. This fix round
(tooling only) does not change them. Listed for the orchestrator under "Owner
steps".

### core pytest

```
$ bash scripts/core_test.sh --core ../core pytest
core_test: no core tests at tests/components/loxone_miniserver (export_core.py exported none for this PR)
exit=4
```

No core-layout tests exist yet (P.22). To prove that core's harness now loads, a
throwaway smoke test was written **in the scratch checkout only**
(`tests/components/loxone_miniserver/test_smoke.py`: built-in integration with tier
`bronze`, user step through core's flow manager). It ran through the script, with
core's `tests/conftest.py` and `tests/components/conftest.py` (no `--noconftest`
this time; `aiohasupervisor` is installed):

```
$ bash scripts/core_test.sh --core ../core pytest -- -q
Generating translations for loxone_miniserver
..                                                                       [100%]
2 passed in 0.39s
exit=0
```

Non-vacuous: with the tier assertion changed to `"gold"`, the run printed
`E AssertionError: assert 'bronze' == 'gold'`, `1 failed, 1 passed`. The smoke test
was then deleted, and the next export removed its directory.

## Tests and non-vacuity, P.21b

New tests, each failing on the P.21 code first. Run before the fix:
`30 failed, 54 passed` in `tests/test_export_core.py` (every new test except the
literal-key case, which P.21 already caught, and the unmodified-tree case). The
sync tests showed `2 failed, 12 passed`, and the core_test.sh tests `7 failed, 14 passed`.

- `tests/test_export_core.py`: test rule without tests → todo; evidence missing
  or present (2); evidence file of a later row; action exemption follows exported
  actions; real closure claims nothing it cannot back; map claims name their tests;
  real tier schedule; real PR 29 platinum + `.strict-typing` written and removed;
  real-tree missing key fails (6); real tree resolves every key; resolution rules
  (7: Literal alias, call site, local conditional, unresolvable caller, undeclared
  f-string, dict entry, wrong platform); declared sets required and stale
  declaration; unused helper; custom-only test imports (6) and the allowed core
  import; declared sets equal the code's sources.
- `tests/test_sync_from_core.py`: init-base refuses over a local edit and the
  apply still refuses; `--force-base`; `--force-base` alone is a usage error (that
  one already passed before, because argparse rejected the unknown flag).
- `tests/test_core_test_script.py`: invalid manifest exits 2 before any install;
  option without operand (3); online failure is 2, not 3; offline conflict without a
  download is 2; `uv venv` failure is 2.
- Changed: the old "runtime key is a note" test is gone (such a key is now resolved
  or is an error), the prefix case expects the new error, the test-rule warning
  carries "; written as todo", and the listing test expects the `NOT READY` line.
  The fake map declares the fake `cause_*` key set.

Mutation run on the final code. Each defect was reintroduced in place, the three
tooling test files were run, and the file was restored. Script:
`scratchpad/mutate.py`; output verbatim:

```
| item 2: claims never downgraded | 6 failed, 112 passed, 5 warnings in 10.00s |
    tests/test_export_core.py::test_test_rule_claim_without_core_tests_warns
    tests/test_export_core.py::test_test_rule_without_exported_tests_is_written_todo
    tests/test_export_core.py::test_done_claim_needs_its_evidence_in_the_export[evidence-missing]
    tests/test_export_core.py::test_evidence_file_of_a_later_row_downgrades
    tests/test_export_core.py::test_action_exemption_follows_the_exported_actions
    tests/test_export_core.py::test_real_pr1_closure_claims_nothing_it_cannot_back
| item 5: test-import guard off | 6 failed, 112 passed, 5 warnings in 10.06s |
    tests/test_export_core.py::test_custom_only_import_in_an_exported_test_fails[custom-components]
    tests/test_export_core.py::test_custom_only_import_in_an_exported_test_fails[core-compat]
    tests/test_export_core.py::test_custom_only_import_in_an_exported_test_fails[core-takeover]
    tests/test_export_core.py::test_custom_only_import_in_an_exported_test_fails[phcc]
    tests/test_export_core.py::test_custom_only_import_in_an_exported_test_fails[name]
    tests/test_export_core.py::test_custom_only_import_in_an_exported_test_fails[overlay]
| item 4: Literal annotations ignored | 5 failed, 113 passed, 5 warnings in 9.78s |
    tests/test_export_core.py::test_real_pr1_with_closure_is_core_shaped
    tests/test_export_core.py::test_real_pr1_closure_claims_nothing_it_cannot_back
    tests/test_export_core.py::test_real_pr29_exports_platinum_with_strict_typing
    tests/test_export_core.py::test_real_tree_resolves_every_key
    tests/test_export_core.py::test_translation_key_resolution[literal-alias]
| item 4: call sites ignored | 8 failed, 110 passed, 5 warnings in 9.67s |
    tests/test_export_core.py::test_real_pr1_with_closure_is_core_shaped
    tests/test_export_core.py::test_real_pr1_closure_claims_nothing_it_cannot_back
    tests/test_export_core.py::test_real_pr29_exports_platinum_with_strict_typing
    tests/test_export_core.py::test_real_tree_missing_key_fails_the_export[helper-call-site]
    tests/test_export_core.py::test_real_tree_missing_key_fails_the_export[issue-helper]
    tests/test_export_core.py::test_real_tree_resolves_every_key
    tests/test_export_core.py::test_translation_key_resolution[call-site]
    tests/test_export_core.py::test_translation_key_resolution[unresolvable-caller]
| item 4: declared key sets not required | 3 failed, 115 passed, 5 warnings in 10.03s |
    tests/test_export_core.py::test_real_tree_missing_key_fails_the_export[declared-enum-set]
    tests/test_export_core.py::test_real_tree_missing_key_fails_the_export[health-attribute]
    tests/test_export_core.py::test_declared_computed_keys_are_required
| item 6: .strict-typing not written | 1 failed, 117 passed, 5 warnings in 9.51s |
    tests/test_export_core.py::test_real_pr29_exports_platinum_with_strict_typing
| item 3: --init-base overwrites the base (old behaviour) | 2 failed, 116 passed, 5 warnings in 10.10s |
    tests/test_sync_from_core.py::test_init_base_never_discards_a_recorded_local_edit
    tests/test_sync_from_core.py::test_init_base_force_rebases_on_purpose
| item 7: every install failure exits 3 | 2 failed, 116 passed, 5 warnings in 10.08s |
    tests/test_core_test_script.py::test_online_install_failure_is_a_setup_error_not_a_cache_miss
    tests/test_core_test_script.py::test_offline_failure_without_a_download_is_a_setup_error
| item 7: manifest error ignored | 1 failed, 117 passed, 5 warnings in 10.37s |
    tests/test_core_test_script.py::test_invalid_manifest_is_a_setup_error_before_any_install
| item 7: operand check removed | 3 failed, 115 passed, 5 warnings in 10.35s |
    tests/test_core_test_script.py::test_option_without_operand_is_a_usage_error[--core]
    tests/test_core_test_script.py::test_option_without_operand_is_a_usage_error[--venv]
    tests/test_core_test_script.py::test_option_without_operand_is_a_usage_error[--aioloxone]
```

## Gates, P.21b (worktree, this session, final code)

```
$ uv run --frozen pytest -p no:cacheprovider -q
472 snapshots passed.
2380 passed, 7 skipped, 7 warnings in 445.27s (0:07:25)
exit=0
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 70 modules.                exit=0
$ uv run --frozen mypy
Success: no issues found in 220 source files        exit=0
$ uv run --frozen ruff check .
All checks passed!                                  exit=0
$ uv run --frozen ruff format --check .
289 files already formatted                         exit=0
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay   exit=0
$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date     exit=0
```

`prek run --all-files` (changes staged). The first run failed only on two hooks,
which fixed the files: `end-of-file-fixer` (this report) and `trailing-whitespace`
(the patch's blank context lines; re-verified and re-hashed above). The final run is
pasted under "Commit, P.21b".

## Not verified, P.21b

- The strict-typing PEP 561 check against the released aioloxone wheel. Here
  aioloxone is an editable install of `../aioloxone` (0.1.0 placeholder), whose
  file list lacks `py.typed`. Owner, once 0.2.0 is published:
  `bash scripts/core_test.sh --core <core> --online venv` (no `--aioloxone`, so the
  manifest pin is installed from the index), export `--pr 29`, then `hassfest`.
- Core pytest on real PR tests: none exist until P.22. Only the scratch smoke test
  ran, and it is not part of the repository.
- The workflow has not run on GitHub (no push allowed). Its steps ran locally as
  above.
- The test file names in the map's evidence (`test_config_flow.py`,
  `test_init.py`, `test_switch.py`, ...) are core's conventions, not yet checked
  against P.22's ported files.

## Owner steps, P.21b

- Apply `P.21-core-checks.patch` (sha above). Run "Core checks (manual)" with
  defaults (strict, `2026.11.0`) to see the refactor checklist in CI, or with
  `with_closure: true` for the diagnostic run.
- For the orchestrator, not this WP: the refactor WP (checklist above); P.22 test
  ports matching the map's evidence names; the 18 pylint findings, routed to the
  PR packages of the files they sit in (3 in PR 1 row files: `devices.py:143`,
  `const.py:51`, `const.py:160`).

## Commit, P.21b

One commit on `wp/P.21-core-export` on top of `10bebe1` (`core: fix the export
tooling after the P.21 review`), with no trailers. `git status` is clean afterwards.
The scratch core checkout holds the PR 1 closure export and the `.venv-loxone`
built offline. Core's own files are back to 2026.11.0. Final prek run, with the
changes staged:

```
check yaml...................................................................................Passed
check json...................................................................................Passed
check toml...................................................................................Passed
check for broken symlinks....................................................................Passed
check for added large files..................................................................Passed
detect private key...........................................................................Passed
fix end of files.............................................................................Passed
trim trailing whitespace.....................................................................Passed
ruff check...................................................................................Passed
ruff format..................................................................................Passed
Detect hardcoded secrets.....................................................................Passed
mypy --strict................................................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).......................Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).........................Passed
guard parity (scripts/guard/* against PARITY.sha256).........................................Passed
agent files in sync with AGENTS.md...........................................................Passed
agent files meta test........................................................................Passed
pytest (fast subset, no network).............................................................Passed
prek exit=0
```

## P.21c: the exporter's cuts for PR 1, and four review items

Branch `wp/P.21-core-export` (with main's WP-P.21r seams merged), role int-builder.
Input: the orchestrator's P.21c brief and `P.0/reports/P.21b-review.md`. Nothing
under `custom/overlay/takeover/`, no unique id and no device identifier is touched.

### Part 0 — the merge fallout

The twelve failing tests came from two places, and neither was a missing key.

- `docs/core/export-map.yaml` row 1 did not list `features.py`, the seam module every
  PR 1 file imports (P.21r). `test_map_assigns_every_core_bound_file_to_exactly_one_pr`
  failed on it, and every export of the real tree stopped with `features.py: imported
  by __init__.py:39, config_flow.py:75, …`. It is row 1's file now: it ships with an
  empty `const.FEATURES`, which is exactly the PR-1 shape `tests/test_core_pr1.py`
  proves. `_core/options_flow.py` needs no row: it is not a source file but what
  `scripts/build_custom.py` writes when the overlay's `options_flow.py` replaces the
  core one (P.20), and `tests/test_custom_build.py` still pins it. `options_flow.py`
  itself stays in row 20.
- `health.py:150: translation_key 'auth_errors' is not in strings.json entity.sensor`
  was a consequence, not a cause. With only row 1 exported, the closure pulled
  `coordinator.py` through `runtime.py`'s TYPE_CHECKING import; `health.py` came with
  it and `sensor.py`, the platform whose `entity.sensor` section holds its 26 keys, did
  not. Every key then read as missing. The keys were in the real `strings.json` all
  along; the fix is Part A2's marker cut, after which `coordinator` never enters the
  closure and the six key-deletion probes still fail.

Three tests asserted the pre-P.21r shape of the tree (`registry.py` importing
`light.py`, the closure carrying `services.yaml`, the closure carrying actions). They
are rewritten against the seams, not weakened: `test_real_pr1_exports_strictly`
(closure empty, the row's files exactly), `test_real_pr1_is_core_shaped` (manifest,
quality-scale and translation checks on the strict export) and
`test_real_pr1_claims_only_what_it_can_back` (no tests, no action, so the test rules
stay `todo` while the two action exemptions hold). The loud-failure path keeps a
real-tree test of its own: `test_real_pr1_fails_when_a_seam_module_is_scheduled_later`
moves `features.py` to row 26 and asserts the export names it.

### Part A — what the exporter cuts

**A1. The registrations.** The map now says `registrations: {module: const.py, tuples:
[PLATFORMS, FEATURES]}`. A line in either tuple is a module's whole registration
(P.21r), so `cut_registrations` keeps a `Platform.X` line only while `x.py` is exported
and a feature line only while its module is. It refuses a tuple the file has not, a
file that does not hold one registration line per module, and a line naming a module of
no file. PR 1 exports `PLATFORMS = (Platform.SWITCH,)` and `FEATURES = ()` — the same
result as `tests/test_core_pr1.py::cut_registrations`; PR 29 exports all 17 and 11 and
its `const.py` is byte-identical to `integration/`'s.
`scripts/sync_from_core.py` treats the registrations module, a module with a scheduled
member and a module with a marker (`export_core.scheduled_files`) as the exporter's own
files: it diffs them against what the exporter writes (`cut const.py: in sync`), never
writes them, and records no base for them.

**A2. The marked lines.** A source line may carry `# feature: <owner>`; the line goes
when its owner is not in the export, where an owner is a member of that file the map
schedules, else a module stem, and anything else fails the export. `runtime.py` marks
four fields (`health`, `structure_watch`, `message_center_sensors`, `covers`) and three
TYPE_CHECKING imports (`coordinator`, `dynamic`, `cover`). PR 1's runtime keeps its
other fields, the rest of the TYPE_CHECKING block and `LoxoneConfigEntry`.
`LoxoneRuntime`'s docstring still describes the four fields: a docstring is not a
statement the cut can take, and it documents the finished shape.

**A3. The flow's later steps.** `members_from` schedules `async_step_dhcp`,
`async_step_discovery_confirm`, `DHCP_PROBE_PORT` and `_host_updates` for PR 2 and
`async_step_reauth*` + `async_step_reconfigure` for PR 3. `cut_module` removes the whole
definition (decorators and the section divider above it), settles the blank run the
removal leaves, drops the imports it left unused (a whole statement, or only the names
that went), and drops a `TYPE_CHECKING` block it emptied. PR 1's `config_flow.py` keeps
`async_step_user`, the two form helpers, `_async_validate`, `_async_claim_serial`,
`_entry_with_serial`, `_create_entry` and the module functions; `asyncio` stays (the
validation login needs `asyncio.sleep`), `ip_address`, `auth_failure_ledger`,
`DhcpServiceInfo` and `SOURCE_REAUTH`/`SOURCE_RECONFIGURE` go.

Two decisions inside this item, recorded because the brief's list does not settle them:

- `_host_updates` leaves with **PR 2**, not PR 3: its only caller is `async_step_dhcp`
  (`_async_claim_serial(..., discovered_host=…)`). Keeping the call and cutting the
  function would leave a name that resolves nowhere — the import test passes, ruff
  (F821) and core mypy (name-defined) do not, and core mypy on the export is this
  item's gate.
- Two statements inside `_async_claim_serial` therefore carry a marker: the
  reauth/reconfigure branch and the host-update computation. The source restates the
  latter as `if known is not None and discovered_host: updates = _host_updates(...)`
  after `updates: dict[str, Any] | None = None`, which is the behaviour it had (the
  conditional expression's else arm was `None`) and leaves a lint-clean PR 1. The same
  docstring's `:func:`_host_updates`` cross-reference is rephrased for the same reason.
  Both are source edits in `integration/loxone_miniserver/config_flow.py`, and nothing
  else about the flow changed.

The import test of the cut module lives in `tests/test_export_core.py`: it writes the
export to a temporary directory and imports it as one package **in a child process**
(`ConfigFlow`'s metaclass registers the flow class for the domain at import, so an
in-process import takes the integration's handler away from every later test — the
first version of this test did exactly that and broke 27 value-link tests; the child
process is the fix, and it is why the assertion reads what the child reports). The child
confirms `async_step_user` is the class's only own step, `PLATFORMS == (SWITCH,)`,
`FEATURES == ()`, and that only the exported modules load.

**Gate.** The strict export into `<core>` (Home
Assistant 2026.11.0) and core's own checks on it:

```
$ uv run --frozen python scripts/export_core.py --pr 1 --dest ../core
PR 1: 20 component files, 0 test files
cut: config_flow.py: DHCP_PROBE_PORT, _host_updates, async_step_dhcp, async_step_discovery_confirm, async_step_reauth, async_step_reauth_confirm, async_step_reconfigure, import DhcpServiceInfo, import SOURCE_REAUTH, import SOURCE_RECONFIGURE, import auth_failure_ledger, import ip_address, statement (feature: async_step_dhcp), statement (feature: async_step_reauth)
cut: const.py: alarm_control_panel, binary_sensor, button, camera, climate, coordinator, cover, dynamic, event, fan, issues, light, media_player, number, options_flow, scene, select, selective, sensor, services, stale, structure_cache, subentry_flow, text, unsupported, value_links, weather
cut: runtime.py: covers (feature: cover), health (feature: coordinator), message_center_sensors (feature: coordinator), statement (feature: coordinator), statement (feature: cover), statement (feature: dynamic), structure_watch (feature: dynamic)
submission: NOT READY - 11 rules of the declared tier are not met
written: <core>/homeassistant/components/loxone_miniserver
removed (no tests): <core>/tests/components/loxone_miniserver
exit=0
$ bash scripts/core_test.sh --core ../core --aioloxone ../aioloxone import
core_test: imported 16 modules of homeassistant.components.loxone_miniserver
exit=0
$ bash scripts/core_test.sh --core ../core --aioloxone ../aioloxone hassfest
Integrations: 1
Invalid integrations: 1
* [ERROR] [QUALITY_SCALE] Quality scale tier bronze requires quality scale rules to be met:
  brands: todo
  config-flow: todo
  config-flow-test-coverage: todo
  dependency-transparency: todo
  entity-event-setup: todo
  entity-unique-id: todo
  has-entity-name: todo
  runtime-data: todo
  test-before-configure: todo
  test-before-setup: todo
  unique-config-entry: todo
exit=1
$ bash scripts/core_test.sh --core ../core --aioloxone ../aioloxone pylint
homeassistant/components/loxone_miniserver/devices.py:143:46: W7429: format_mac() is unnecessary with CONNECTION_NETWORK_MAC; the device registry normalizes MAC addresses automatically (home-assistant-unnecessary-format-mac)
homeassistant/components/loxone_miniserver/const.py:51:0: C7413: 'CONF_TOKEN' is already defined in homeassistant.const with the same value, import it instead of redefining it (home-assistant-duplicate-const)
homeassistant/components/loxone_miniserver/const.py:150:0: C7413: 'ATTR_LOCKED' is already defined in homeassistant.const with the same value, import it instead of redefining it (home-assistant-duplicate-const)
exit=1
```

hassfest finds no manifest, structure or `config_flow.py` problem in the cut export; the
bronze rules are unmet because the core tests arrive with P.22, as before. pylint's
three findings are the P.21b ones, in files the exporter copies byte for byte, and none
of the three sits in a cut module: no `unused-import` or `undefined-variable` came out
of a cut.

Core mypy on the same export:

```
$ cd ../core && PYTHONPATH=<repo>/.venv/lib/python3.14/site-packages .venv-loxone/bin/python \
    -m mypy --config-file mypy.ini homeassistant/components/loxone_miniserver
homeassistant/components/loxone_miniserver/entity.py:319: error: Method "available" is not using @override but is overriding a method in class "homeassistant.helpers.entity.Entity"  [explicit-override]
homeassistant/components/loxone_miniserver/entity.py:329: error: Method "extra_state_attributes" is not using @override but is overriding a method in class "homeassistant.helpers.entity.Entity"  [explicit-override]
homeassistant/components/loxone_miniserver/entity.py:355: error: Method "async_added_to_hass" is not using @override but is overriding a method in class "homeassistant.helpers.entity.Entity"  [explicit-override]
homeassistant/components/loxone_miniserver/entity.py:386: error: Method "async_entity_id_changed" is not using @override but is overriding a method in class "homeassistant.helpers.entity.Entity"  [explicit-override]
homeassistant/components/loxone_miniserver/switch.py:281: error: Method "is_on" is not using @override but is overriding a method in class "homeassistant.helpers.entity.ToggleEntity"  [explicit-override]
homeassistant/components/loxone_miniserver/switch.py:286: error: Method "async_turn_on" is not using @override but is overriding a method in class "homeassistant.helpers.entity.ToggleEntity"  [explicit-override]
homeassistant/components/loxone_miniserver/switch.py:291: error: Method "async_turn_off" is not using @override but is overriding a method in class "homeassistant.helpers.entity.ToggleEntity"  [explicit-override]
Found 23 errors in 10 files (checked 16 source files)
```

Two caveats, both recorded rather than papered over. mypy 2.4.0 (core's pin in
`requirements_test.txt`) is not in the offline uv cache, so the run uses this
repository's mypy 2.4.1 against core's `mypy.ini` and core's venv (pydantic installed
there from the cache; without it the `pydantic.mypy` plugin aborts the run). Of the 23
findings, 16 are in Home Assistant's own files (`frontend`, `matter`, `stream`, `tts`,
`config`, `util/file`) — an artefact of that mixed venue — and 7 are ours, all
`explicit-override` in `entity.py` and `switch.py`, i.e. `available`,
`extra_state_attributes`, `async_added_to_hass`, `async_entity_id_changed`, `is_on`,
`async_turn_on`, `async_turn_off` without `@override`. Both files are byte-identical to
`integration/`'s (`sha256` compared, the other three differ because they are cut), so
they are a pre-existing submission gap, not a cut artefact: core's mypy enables
`explicit-override` and this repository's strict config does not. Routed to the
submission packages below rather than fixed here.

### Part B — the four review items

**1. A test file is not test evidence.** `_test_cases` counts a `test_*` function
(module level or on a class); an initializer, a fixture module and a snapshot count for
nothing. The review's probe — only a docstring `tests_core/loxone_miniserver/__init__.py`,
PR 20 with closure — now leaves `test-coverage` `todo`;
`test_an_initializer_only_test_package_is_no_evidence` is that case, with
`test_a_test_file_with_a_test_case_is_evidence` as its positive control.

**2. The action rules follow the code.** `registered_actions` reads the exported Python:
`async_register*_service` (the action is the third argument) and
`hass.services.async_register` (the second), literal names or the literals a
`for … in (…)` unpacks, and a computed name fails the export instead of being guessed.
`_action_disagreement` fails the export when the code registers an action and no
`services.yaml` travels with it, when the descriptor file describes an action nothing
registers, and when the two lists differ. The exemption follows the registrations; the
`services` strings still follow the descriptor, and the two are equal whenever both
exist. The review's probe — emptying only `services.yaml` — now fails with
`quick_shade: registered in the exported code but not described in services.yaml`.

**3. A binding belongs to its module.** `KeyResolver` keeps constants and `Literal`
aliases per module plus the module's explicit imports: a name binds in its own module or
through `from .x import NAME` / `from . import x` and `x.NAME`, and a name that resolves
to neither is still reported as unresolvable. Both reviewer probes are tests: the
`CommandErrorKey` alias planted in `weather.py` no longer hides a deleted
`exceptions.secured_code_wrong`, and `ISSUE_KEY_REPLACED` in `subentry_flow.py` no
longer hides a deleted `issues.miniserver_replaced`.

**4. The PR 29 hassfest excerpt.** Done in the P.21b section above: the paste is
labelled abridged and the 12/6/13 bronze-silver-gold breakdown is a table, re-derived
from the exporter's tier map and equal to the 31 the run counted.

### Non-vacuity

`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` with `ALLOW_DIRTY=1` (this
round's code is not committed yet; the script hash-checks the revert either way). The
defect patches are in the session scratchpad, not the repository.

```
Non-vacuous: tests/test_export_core.py::test_an_initializer_only_test_package_is_no_evidence fails with defect-test-files.patch applied (1 failed, 5 warnings in 0.22s), passes without it (1 passed, 5 warnings in 0.13s).
Non-vacuous: tests/test_export_core.py::test_action_exemption_follows_the_exported_registrations fails with defect-exempt-blind.patch applied (1 failed, 5 warnings in 0.21s), passes without it (1 passed, 5 warnings in 0.14s).
Non-vacuous: tests/test_export_core.py::test_registered_and_described_actions_must_agree fails with defect-no-agreement.patch applied (1 failed, 5 warnings in 0.22s), passes without it (3 passed, 5 warnings in 0.16s).
Non-vacuous: tests/test_export_core.py::test_an_unrelated_type_alias_does_not_shadow_a_missing_key fails with defect-global-binding.patch applied (1 failed, 5 warnings in 1.52s), passes without it (1 passed, 5 warnings in 1.41s).
Non-vacuous: tests/test_export_core.py::test_an_unrelated_constant_does_not_shadow_a_missing_issue_key fails with defect-global-binding.patch applied (1 failed, 5 warnings in 1.52s), passes without it (1 passed, 5 warnings in 1.41s).
Non-vacuous: tests/test_export_core.py::test_a_constant_binds_through_an_explicit_import fails with defect-no-imports.patch applied (1 failed, 5 warnings in 0.85s), passes without it (1 passed, 5 warnings in 1.44s).
Non-vacuous: tests/test_export_core.py::test_a_constant_binds_through_a_module_alias fails with defect-no-module-alias.patch applied (1 failed, 5 warnings in 0.21s), passes without it (1 passed, 5 warnings in 0.12s).
Non-vacuous: tests/test_export_core.py::test_const_keeps_one_line_per_exported_module fails with defect-no-const-cut.patch applied (1 failed, 5 warnings in 0.35s), passes without it (1 passed, 5 warnings in 0.93s).
Non-vacuous: tests/test_export_core.py::test_real_pr1_runtime_drops_the_marked_fields_and_imports fails with defect-markers-ignored.patch applied (1 failed, 5 warnings in 0.33s), passes without it (1 passed, 5 warnings in 0.28s).
Non-vacuous: tests/test_export_core.py::test_real_pr1_config_flow_drops_the_later_steps_and_still_imports fails with defect-members-ignored.patch applied (1 failed, 5 warnings in 0.36s), passes without it (1 passed, 5 warnings in 1.16s).
Non-vacuous: tests/test_sync_from_core.py::test_a_cut_file_is_diffed_never_written fails with defect-sync-verbatim.patch applied (1 failed, 5 warnings in 0.19s), passes without it (1 passed, 5 warnings in 0.12s).
```

The review's own probes are the *before* proof for the rest: the initializer-only
package, the emptied `services.yaml` and the two shadowing names all exported cleanly on
`f46151b`, and `test_an_initializer_only_test_package_is_no_evidence`,
`test_registered_and_described_actions_must_agree[registered-not-described]` and the two
shadow tests failed against that head when they were first added (`5 failed, 94 passed`
in `tests/test_export_core.py`).

Two of the new tests are controls rather than defect-catchers and are not claimed above:
`test_a_name_it_cannot_bind_is_reported` pins the message an unresolvable name already
produced, and `test_a_test_file_with_a_test_case_is_evidence` is the positive half of
item 1.

### Gates, P.21c (worktree, this session, final code)

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2412 passed, 7 skipped, 7 warnings in 446.04s (0:07:26)
exit=0
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 71 modules.
exit=0
$ uv run --frozen mypy
Success: no issues found in 223 source files
exit=0
$ uv run --frozen ruff check
All checks passed!
exit=0
$ uv run --frozen ruff format --check
293 files already formatted
exit=0
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
exit=0
$ uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
exit=0
$ uv run --frozen python scripts/export_core.py --pr 1 --dest ../core
PR 1: 20 component files, 0 test files
exit=0
$ uv run --frozen prek run --all-files
check yaml...................................................................................Passed
check json...................................................................................Passed
check toml...................................................................................Passed
check for broken symlinks....................................................................Passed
check for added large files..................................................................Passed
detect private key...........................................................................Passed
fix end of files.............................................................................Passed
trim trailing whitespace.....................................................................Passed
ruff check...................................................................................Passed
ruff format..................................................................................Passed
Detect hardcoded secrets.....................................................................Passed
mypy --strict................................................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).......................Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).........................Passed
guard parity (scripts/guard/* against PARITY.sha256).........................................Passed
agent files in sync with AGENTS.md...........................................................Passed
agent files meta test........................................................................Passed
pytest (fast subset, no network).............................................................Passed
```

### Left out, P.21c

- A *strict* export of PRs 4..25 still fails: `binary_sensor.py:54` and `sensor.py:76`
  import `health.py` (row 26), and `sensor.py` imports `value_links.py` (row 28). It is
  the same class of cross-PR import P.21r closed for PR 1, and it belongs to those
  rows' submission packages. PR 1 and PR 29 are the two the brief names, and both are
  clean.
- The seven `explicit-override` findings (entity.py, switch.py) and pylint's three
  (`devices.py:143`, `const.py:51`, `const.py:150`) are routing work for the submission
  packages, not this fix round: they sit in files this round does not cut, and this
  repository's own gates do not enable those checks.
- `LoxoneRuntime`'s docstring keeps its four feature-field paragraphs (Part A2).

## P.21d — the P.21c review's three minors and two nits

Follow-up round on `wp/P.21-core-export` for the read-only review in
`P.0/reports/P.21c-review-ds.md` (verdict MERGE, three minors, two nits). Base `5c40185`. Every
item below has the test that fails when its fix is reverted, and no gate of the repository changed
meaning.

### 1. Minor 1 — the exported tree was not clean under core's ruff, and not only in two files

The review reproduced `I001` on the export's `runtime.py` and a formatter complaint on `const.py`
with `--isolated --select I` (defaults), and recorded that it could not run core's exact
configuration. With core's own `[tool.ruff.lint.isort]` (`known-first-party = ["homeassistant"]`,
`force-sort-within-sections`, `combine-as-imports`, no trailing-comma split) the export was worse
than reported: **all 20 files** failed `I001`, because core sorts `homeassistant` into the
first-party section where this repository sorts it third-party, so every `from aioloxone …` /
`from homeassistant …` pair needs a blank line that `integration/` must not have. `ruff format
--check` flagged `const.py` only. Both reproduced before the change:

```
$ ruff check --isolated --select I --line-length 120 --config "lint.isort.known-first-party=['homeassistant']" … <pr1 export>
20  I001  [*] unsorted-imports          # every file, not just runtime.py
$ ruff format --check --isolated --line-length 120 <pr1 export>
Would reformat: …/loxone_miniserver/const.py      # PLATFORMS = (\n    Platform.SWITCH,\n)
```

Fix: the exporter now normalizes the Python it writes. `_core_style` (called from `build_export`
on the component files and the tests alike) writes the staged text into a temporary directory and
runs `ruff check --select I --fix` and `ruff format` under an explicit list of core's settings
(`CORE_RUFF_CONFIG`, `_CORE_RUFF_RUNS`) with `--isolated`, so neither this repository's
`pyproject.toml` nor a parent one can change the answer. The two artefacts the review named go
with it — the `TYPE_CHECKING` block keeps the blank line between its two groups, and a one-item
registration is written on one line — plus the 18 files the review's settings could not see. A
missing ruff is an `ExportError`, as is a ruff failure, which carries ruff's own message.

Chosen over "make the cut emit correct text" because the largest part of the gap is not the cut at
all: it is a whole-tree difference between core's isort sections and this repository's, which no
site in this repository can check. Normalizing the written text cannot drift from the rule, and it
keeps `scripts/sync_from_core.py` honest, since the comparison for every cut and generated file
runs through `build_export` and therefore sees the same normalized text.

Test: `tests/test_export_core.py::test_the_strict_pr1_export_is_clean_under_cores_ruff` writes the
strict export into a temporary core checkout, writes core's settings as that checkout's
`pyproject.toml` (an oracle independent of the exporter's flag list) and runs `ruff check --select
I` and `ruff format --check` with `cwd` there; it also pins the two shapes by name.

### 2. Minor 2 — PR 1's flow no longer documents or carries steps it does not have

Three things came from later rows, and each needed a different seam:

- **The module docstring** advertised `user, DHCP discovery, reauth and reconfigure` while the file
  has `async_step_user` only. A docstring is not a statement a cut can take, and removing it would
  fail core's `D100`, so its summary line is reworded in
  `integration/loxone_miniserver/config_flow.py` to what is true at every cut level: `The config
  flow: one step per way in, each validated before it writes (WP-B.4).` The body paragraphs stay,
  on the standard recorded for `LoxoneRuntime`'s docstring in P.21c (Part A2): they describe the
  finished shape; they do not list this file's steps.
- **The orphan `#:` block** above `DHCP_PROBE_PORT` (the port comment) stayed because a comment is
  not part of the statement's span. `cut_module` now takes the comment block directly above a
  removed statement with it — the rule that used to be the `# ----` divider special case
  (`_DIVIDER` is gone, and is not re-added under another name). A comment block above a kept
  statement is untouched.
- **The dead `discovered_host` parameter**: `members_from` now also names a parameter, and
  `discovered_host: 2` in `docs/core/export-map.yaml` makes PR 1's signature
  `async def _async_claim_serial(self, serial: str) -> None:`. The parameter list is rebuilt from
  the parameters that stay (`_cut_parameters`, `_signature_edits`, `_signature_text`), so the
  keyword-only `*` goes with the last of its parameters instead of leaving
  `(self, serial: str, *)`, and `/`, `*args` and `**kwargs` survive while they still have one. A
  cut parameter that the rest of the module still names is an `ExportError` — which is what forced
  the second docstring edit: `_async_claim_serial`'s docstring described writing
  `*discovered_host*`, so it now says "the discovered host". Both source edits are docstring-only;
  `custom_components/` is a fresh `scripts/build_custom.py` run (`_core/config_flow.py` is the only
  file it writes) and behaviour is untouched.

Tests: `test_a_cut_statement_takes_its_comment_block`,
`test_a_scheduled_parameter_leaves_the_signature`,
`test_a_cut_parameter_the_rest_still_names_fails_the_export`, and on the real tree
`test_real_pr1_config_flow_carries_no_cut_step` (first line, no `DHCP_PROBE_PORT`, no port comment,
the exported signature, and the full build's signature still carrying `discovered_host`).

### 3. Minor 3 — the report's owner-local paths

Three absolute owner-local paths in the P.21c gate paste (lines 1255, 1265, 1266) read `<core>`
now; a case-sensitive search for the owner's home prefix over this file finds nothing.

### 4. The two nits

- `docs/core/export-map.yaml`: "A module one line per module, so an export of a partial file set
  must cut it" reads "One line per module, …".
- A `# feature:` marker whose statement is the only one of its block now fails with the exporter's
  own error, ``config_flow.py:5: `# feature: sensor` would leave the block started on line 4 empty
  (an indented block needs a statement)``, instead of a raw `IndentationError` out of
  `_prune_imports`. `_empty_suite` makes the same check for a scheduled member; a `TYPE_CHECKING`
  block is deliberately exempt, because an export that cannot fill it drops it whole, which is
  what the `runtime.py` markers need. Test:
  `test_a_marker_that_would_empty_a_block_fails_the_export`.

### Failing before, and the non-vacuity proofs

Each defect was reintroduced into the final tree, the named test run with `-x`, then the file
restored from a saved copy (no `git stash`, no `SKIP=`, no `--no-verify`):

| Defect reintroduced | Test | Result |
| --- | --- | --- |
| `build_export` writes the cut text unnormalized | `test_the_strict_pr1_export_is_clean_under_cores_ruff` | fails: `AssertionError: I001 [*] Import block is un-sorted or un-formatted` |
| a cut statement leaves its `#:` block behind | `test_a_cut_statement_takes_its_comment_block` | fails: `assert 'The port th… step probes' not in …` |
| same defect, real tree | `test_real_pr1_config_flow_carries_no_cut_step` | fails on the same assertion |
| the scheduled parameter stays in the signature | `test_a_scheduled_parameter_leaves_the_signature` | fails: the signature is unchanged |
| same defect | `test_a_cut_parameter_the_rest_still_names_fails_the_export` | fails: `DID NOT RAISE ExportError` |
| same defect, real tree | `test_real_pr1_config_flow_carries_no_cut_step` | fails on the exported signature |
| the block-emptying guard removed | `test_a_marker_that_would_empty_a_block_fails_the_export` | fails: `IndentationError: expected an indented block after function definition on line 4` |
| the module docstring back to the step list | `test_real_pr1_config_flow_carries_no_cut_step` | fails: `assert False` (the first line is no longer the exported one) |

The suite went from 116 to 125 tests in the two export modules (2418 in the repository). One
existing test moved and no assertion was weakened:
`tests/test_sync_from_core.py::test_a_cut_file_is_diffed_never_written` edited core's `const.py` by
inserting a line into a three-line `PLATFORMS` tuple, and the export now writes that tuple on one
line, so its edit targets `(ha_const.Platform.SWITCH,)`; its diff assertion is unchanged.

### Decisions and what was left out

- **PR 1 still carries `self._discovered_host = ""`** in `LoxoneConfigFlow.__init__`. It is dead
  until PR 2's DHCP step sets it, but `__init__` holds nothing else, so cutting it would leave an
  empty block — which this round's own guard refuses, correctly. `__init__: 2` under
  `members_from: config_flow.py` is the whole change if the owner wants it out of PR 1 (PR 2
  restores it); it is a scheduling decision, not a review fix, so it did not ride along here.
- **Ruff version drift.** The export is normalized with this repository's ruff (0.15.20). Core
  requires `>= 0.17.3` and this worktree cannot run core's exact configuration: core's
  `pyproject.toml` refuses a lower ruff (`Required version >=0.17.3 does not match the running
  version 0.15.20`) and `uv run` inside the core checkout fails on a missing Python 3.14.10. The
  two rules the export must satisfy are stable across those versions (a section blank line, a
  one-item tuple), so the gate below runs ruff 0.15.20 with core's settings spelled out. A core-side
  `ruff format` is the only thing that could still disagree; the first CI run on the real PR is
  where that shows.
- **`_core_style` needs ruff.** `build_export` now fails with `the export formats its files with
  ruff, which this environment does not have (uv sync)` where ruff is absent. That is a dev-group
  dependency and every gate here runs under `uv run --frozen`, so it costs nothing today; it is
  named because it is a new dependency of the exporter, not of the integration.
- No change to `quality_scale.yaml` statuses, strings, icons, snapshots, `custom/overlay/`, or any
  protected path.

### Gates, P.21d (worktree, this session, final code)

```
$ uv run --frozen --no-sync pytest -q -p no:cacheprovider
2418 passed, 7 skipped, 7 warnings in 450.85s (0:07:30)
$ uv run --frozen --no-sync python scripts/check_coverage.py
Coverage gate passed for 71 modules.
$ uv run --frozen --no-sync mypy
Success: no issues found in 223 source files
$ uv run --frozen --no-sync ruff check .
All checks passed!
$ uv run --frozen --no-sync ruff format --check .
293 files already formatted
$ uv run --frozen --no-sync python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen --no-sync python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
$ uv run --frozen --no-sync prek run --all-files
ruff check…Passed  ruff format…Passed  mypy --strict…Passed  protected files…Passed
agent files…Passed  pytest (fast subset, no network)…Passed          # 17 hooks, exit 0
$ uv run --frozen --no-sync python scripts/export_core.py --pr 1 --dest <core>
PR 1: 20 component files, 0 test files
cut: config_flow.py: DHCP_PROBE_PORT, _host_updates, async_step_dhcp, async_step_discovery_confirm, async_step_reauth, async_step_reauth_confirm, async_step_reconfigure, import DhcpServiceInfo, import SOURCE_REAUTH, import SOURCE_RECONFIGURE, import auth_failure_ledger, import ip_address, parameter discovered_host, statement (feature: async_step_dhcp), statement (feature: async_step_reauth)
submission: NOT READY - 11 rules of the declared tier are not met
written: <core>/homeassistant/components/loxone_miniserver
removed (no tests): <core>/tests/components/loxone_miniserver
exit=0
$ ruff check --isolated --select I … <core>/homeassistant/components/loxone_miniserver
All checks passed!
$ ruff format --check --isolated … <core>/homeassistant/components/loxone_miniserver
16 files already formatted
```

The last two run this worktree's ruff binary with core's settings on the tree the export wrote
(core's own `pyproject.toml` cannot be used with 0.15.20, above). The strict export is unchanged in
size and shape: 20 files, one step, `PLATFORMS = (Platform.SWITCH,)`, `FEATURES = ()`.

## P.21e — the P.21 final review's two blockers, its major and its minor

Owner-approved last fix round on `wp/P.21-core-export`, head `20a287e`, for the read-only final
review in `P.0/reports/P.21-final-review.md` (verdict FIX FIRST: two sync blockers, a wrong line
length, one minor). Each item below has the test that fails when its fix is reverted, run before the
fix and pasted here. Nothing outside the review's four items changed: no gate changed meaning, no
protected path was touched, no unique id or device identifier moved.

### 1. Blocker 1 — the marker scan only ever saw a file's last line

`_MARKER` (`scripts/export_core.py:567`) ends in `\s*$` and had no `re.MULTILINE`, and
`scheduled_files` ran it over whole files (`:600`). `$` then only matches at the end of the text, so
a `# feature:` marker made its file the exporter's only when nothing followed it. On the real tree
`scheduled_files` returned `{'config_flow.py', 'const.py'}` and left out `runtime.py`, which carries
seven markers — so `sync_from_core.py --apply` treated `runtime.py` as core's verbatim file and
would write PR 1's cut copy over the full build (losing `health`, `structure_watch`,
`message_center_sensors`, `covers`). The test passed because its marker sat on the fixture's last
line, the one case that worked.

Failing first:

```
$ uv run --frozen --no-sync pytest tests/test_sync_from_core.py -q -p no:cacheprovider
FAILED tests/test_sync_from_core.py::test_a_marked_module_is_a_cut_file
  AssertionError: assert 'auto.py' in {'const.py'}
FAILED tests/test_sync_from_core.py::test_the_real_tree_reaches_every_marked_module
  AssertionError: assert {'config_flow... 'runtime.py'} <= {'config_flow.py', 'const.py'}
    Extra items in the left set:
    'runtime.py'
2 failed, 15 passed, 5 warnings in 4.98s
```

Fix: `_MARKER` compiles with `re.MULTILINE`, which is also what the per-line scan of `cut_module`
wanted. `tests/test_sync_from_core.py::test_a_marked_module_is_a_cut_file` now puts its marker above
`VALUE = 1` instead of on the last line (its `TYPE_CHECKING` block became a plain marked import:
emptying that block is a separate error the exporter already reports). A new real-tree test,
`test_the_real_tree_reaches_every_marked_module`, asserts `{'config_flow.py', 'const.py',
'runtime.py'} <= scheduled_files(<repo root>, …)`. On the real tree the round trip now reports
`cut config_flow.py`, `cut const.py` and `cut runtime.py`.

### 2. Blocker 2 — sync compared uncut bytes and wrote the exporter's own files back

Since P.21d the exporter formats every Python file it writes (`_core_style`, `:2122`), so 12 of PR
1's 16 modules are not byte-identical to `integration/`: core sorts `homeassistant` first-party, this
repository third-party, and the formatter splits long lines. `sync_from_core.py` compared only the
files `scheduled_files` named as cuts and compared every other file byte for byte, so a round trip
saw "core moved on" for files that are simply restyled and copied them into `integration/` — after
which this repository's `ruff --select I` reports import-order errors, because the copied bytes carry
core's import sections.

Failing first, with a fixture whose `switch.py` the exporter restyles:

```
$ uv run --frozen --no-sync pytest tests/test_sync_from_core.py -q -p no:cacheprovider
E       assert 'would update' not in "..."
E         'would update' is contained here:
E           would update from core: integration/loxone_miniserver/switch.py
E           --- a/integration/loxone_miniserver/switch.py
E           +++ b/core/integration/loxone_miniserver/switch.py
E           @@ -1,6 +1,7 @@
E            "Switch."
E
E            from aioloxone.controls.inputs import Switch
E           +
E            from homeassistant.components.switch import SwitchEntity
FAILED tests/test_sync_from_core.py::test_a_dry_run_after_the_export_finds_nothing_to_update
FAILED tests/test_sync_from_core.py::test_the_round_trip_leaves_the_integration_tree_byte_identical
2 failed, 17 passed, 5 warnings in 5.29s
```

Fix: the export is the only thing that knows what core's bytes should look like here. `sync()` now
builds `_exporter_files(...)` = `build_export(repo_root, last_merged)`, keyed by repository path, and
`_own_files(...)` marks every exported file whose bytes differ from this repository's — a cut or a
restyle. Those are skipped in the pair loop and compared in `_exporter_side` against the export's own
bytes, labelled `cut <name>` (as before) or by their repository path, with the diff shown and never
written (`differs: reconcile the source by hand (never written)`). Files the exporter passes through
unchanged keep the base-hash three-way logic of core plan 1.1, so `--apply` still pulls a genuine
core review edit of such a file. `_generated` became `_exporter_side` and takes the already-computed
export, and the per-file decision table moved into `_pair_outcome` (ruff PLR0912).

One deliberate new refusal: while the export of the highest merged row fails, a merged `.py` whose
bytes differ from core's is refused (`refused: the export fails, so nothing can say whether this file
is the exporter's (fix it first)`) instead of pulled, because the broken export cannot say whether
the file is restyled. The export-failure outcome (`not compared: export of PR <n> fails (...)`) and
the refusal for a file missing in core are unchanged.

Tests, both in `tests/test_sync_from_core.py`: `test_a_dry_run_after_the_export_finds_nothing_to_update`
(export, `--init-base`, dry run: no `would update`, `in sync: integration/…/switch.py`) and
`test_the_round_trip_leaves_the_integration_tree_byte_identical` (export, `--init-base`, `--apply`:
every byte under `integration/` unchanged, then `ruff check --select I` with this repository's
`pyproject.toml` clean). Their fixture `_RESTYLED_SWITCH` is one `aioloxone`/`homeassistant` import
block: legal here, restyled for core.

Real tree, PR 1 marked merged in a copy, export into `<core>`, then `--init-base`, dry run and
`--apply`:

```
in sync: generated manifest.json / strings.json / icons.json / quality_scale.yaml
in sync: cut config_flow.py
in sync: cut const.py
in sync: cut runtime.py
in sync: integration/loxone_miniserver/{__init__,commands,devices,entity,entry,exceptions,
         extension,features,platform_setup,registry,serial,switch,unique_ids}.py
                                     # 20 lines, no "would update", no "refused", exit 0
$ … --apply                    → exit 0, nothing written
$ diff <integration checksums before/after>                → identical
$ ruff check --select I --config <this repo's pyproject.toml> <copy>/integration → All checks passed!
```

### 3. Major — the exporter invented core's line length

`CORE_RUFF_CONFIG` set `line-length = 120`, and the test copied the mistake into `_CORE_PYPROJECT`.
Core's `pyproject.toml` sets no line length, so ruff's default of 88 applies to both the isort pass
and the formatter. Under 88 the strict export failed core's ruff: the import splitter wraps what the
formatter then re-wraps, and 15 of 16 files needed reformatting.

Failing first:

```
$ uv run --frozen --no-sync pytest tests/test_export_core.py -q -p no:cacheprovider -k "cores_ruff or real_ruff_settings"
E       AssertionError: assert {'lint.isort....ssfest'], ...} == {'line-length...istant'], ...}
E         Right contains 1 more item:
E         {'line-length': 120}
E       AssertionError: I001 [*] Import block is un-sorted or un-formatted
E         Found 6 errors.
```

Fix: the `line-length` entry is gone from `CORE_RUFF_CONFIG`, so both ruff runs use ruff's default 88
and the export is what core's own settings produce. Dropping the setting was chosen over reading
`[tool.ruff]` from the destination checkout: `build_export` runs without a destination (`--dest` is
optional and sync calls it in memory), and core's `[tool.ruff]` is exactly the isort block that
`CORE_RUFF_CONFIG` already mirrors. `_CORE_PYPROJECT` now carries core's real `[tool.ruff]` (no line
length), and a new `test_the_export_uses_cores_real_ruff_settings` parses that file with `tomllib` and
asserts the exporter's flag list equals it, so a 120 cannot come back unnoticed.

Three expectations encoded the 120-column text and now encode the 88-column one: the `switch.py`
fixture's `raise HomeAssistantError(...)` is written pre-wrapped (so
`test_export_is_cumulative_and_exact` still proves a row file is carried unchanged), the
`keep_separators` signature in `test_a_scheduled_parameter_leaves_the_signature` is asserted in its
wrapped form, and `test_const_keeps_one_line_per_exported_module` compares the last row's `const.py`
with the source modulo the one line core's formatter wraps
(`CONF_GENERATE_LIGHTCONTROLLER_SUBCONTROLS`, 90 columns in `integration/`).

Strict export into `<core>`, then core's settings (`line-length = 88` + core's isort block):

```
$ python -m ruff check --select I --config <core settings> <core>/homeassistant/components/loxone_miniserver
All checks passed!
$ python -m ruff format --check --config <core settings> …/loxone_miniserver
16 files already formatted
```

### 4. Minor 1 — PR 1's flow still named the steps later rows bring

The exported `config_flow.py` mentioned reauth, reconfigure and DHCP in its module docstring, in
`_async_claim_serial`'s docstring and in two comments, and it kept `self._discovered_host = ""` and a
`updates` local that is always `None` once the DHCP block is cut.

Failing first:

```
$ uv run --frozen --no-sync pytest tests/test_export_core.py -q -p no:cacheprovider -k "mentions_only_the_steps"
E           AssertionError: reauth
E             'reauth' is contained here:
E               ddress; a reauth or reconfigure flow aborts
```

Fix, all by the marker mechanism and one map row, with the full build's behaviour untouched:

- the reauth/reconfigure token-set sentence moved from the module docstring into
  `async_step_reauth_confirm`'s docstring (a row-3 member, so PR 1 never sees it), and the extension
  paragraph says "a different serial aborts" instead of "on reconfigure";
- `_async_claim_serial`'s docstring keeps only the contract common to every flow; the
  reauth/reconfigure sentence is a comment directly above the marked `if`, and the DHCP host-update
  sentence is a comment directly above the marked `if` — a marked statement takes its comment block
  with it (P.21d minor 2), so both leave PR 1;
- `__init__` is scheduled for row 2 in `docs/core/export-map.yaml` (`__init__: 2`), so PR 1's class
  has no initialiser and no `_discovered_host` at all;
- `updates` disappears by construction: the ambiguity is removed from the full build too.
  `_async_claim_serial` now aborts with the host update on the DHCP branch and then, unmarked, aborts
  plainly:

  ```python
  if known is not None and discovered_host:  # feature: async_step_dhcp
      self._abort_if_unique_id_configured(updates=_host_updates(known, discovered_host))
  self._abort_if_unique_id_configured()
  ```

  The first call raises (a known serial always aborts), so the full build makes exactly the call it
  made before with exactly the same `updates` argument — `_host_updates` only reads `entry.data`, so
  moving it after `async_set_unique_id` changes nothing. A marker cannot replace one line by another,
  which is why the shape is two calls rather than an if/else.
- the "DHCP card may stand" comment above `async_set_unique_id` and the "reconfigure flow" comment in
  `_async_validate` are reworded to the discovery/flow wording both builds share.

Test: `test_real_pr1_config_flow_mentions_only_the_steps_it_carries` asserts that
`reauth`, `reconfigure`, `dhcp`, `DHCP`, `discovered` and `updates` appear nowhere in PR 1's exported
`config_flow.py`, that it ends in `self._abort_if_unique_id_configured()`, and that the full build
still carries `self._discovered_host` and the `updates=` abort. `custom_components/loxone_miniserver`
is rebuilt (`build_custom.py`: only `_core/config_flow.py` changed), which is what keeps the custom
build byte-identical in behaviour.

### Out of scope, routed to core PR preparation

Not touched, as the brief says, and both recorded for the core PR preparation package:

- PR 1 starts a reauth flow it cannot handle: `entry.py` calls `async_start_reauth` and
  `__init__.py` raises `ConfigEntryAuthFailed`, but PR 1 ships no reauth step, so core raises
  `UnknownStep`. That is how the steps split across rows, not a defect of this round.
- `TID251` (core bans `from __future__ import annotations`) and `RUF100` (unused `noqa`) against
  core's full ruff selection: older style, 16 and 15 hits, not this round's scope.

### Gates, P.21e (worktree, this session, final code)

```
$ uv run --frozen --no-sync pytest -q -p no:cacheprovider
2423 passed, 7 skipped, 7 warnings in 448.84s (0:07:28)
$ uv run --frozen --no-sync python scripts/check_coverage.py
Coverage gate passed for 71 modules.
$ uv run --frozen --no-sync mypy
Success: no issues found in 223 source files
$ uv run --frozen --no-sync ruff check .
All checks passed!
$ uv run --frozen --no-sync ruff format --check .
293 files already formatted
$ uv run --frozen --no-sync python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ uv run --frozen --no-sync python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
$ uv run --frozen --no-sync python scripts/export_core.py --pr 1 --dest <core>
PR 1: 20 component files, 0 test files
cut: config_flow.py: DHCP_PROBE_PORT, __init__, _host_updates, async_step_dhcp,
     async_step_discovery_confirm, async_step_reauth, async_step_reauth_confirm,
     async_step_reconfigure, import DhcpServiceInfo, import SOURCE_REAUTH,
     import SOURCE_RECONFIGURE, import auth_failure_ledger, import ip_address,
     parameter discovered_host, statement (feature: async_step_dhcp),
     statement (feature: async_step_reauth)
cut: const.py: alarm_control_panel … weather          # 27 modules, unchanged
cut: runtime.py: covers, health, message_center_sensors, structure_watch and three
     statements (feature: cover / coordinator / dynamic)
submission: NOT READY - 11 rules of the declared tier are not met
written: <core>/homeassistant/components/loxone_miniserver
$ python -m ruff check --select I --config <core's ruff settings> <core>/…/loxone_miniserver
All checks passed!
$ python -m ruff format --check --config <core's ruff settings> <core>/…/loxone_miniserver
16 files already formatted
```

Sync round trip on the real tree (a copy of the worktree with `merged: true` on row 1, `<core>` as
the core side): `--init-base` exit 0; dry run exit 0 with 20 `in sync` lines, no `would update` and
no `refused`; `--apply` exit 0 writing nothing; `integration/` checksums identical before and after;
`ruff check --select I` on the copy's `integration/` clean.

```
$ uv run --frozen --no-sync prek run --all-files
ruff check…Passed  ruff format…Passed  gitleaks…Passed  mypy --strict…Passed
protected files…Passed  guard parity…Passed  agent files…Passed
pytest (fast subset, no network)…Passed     # 18 hooks, exit 0
```

The first `prek` run reported the fast-test hook as "files were modified by this hook": this session
was running `pytest` in another shell at the same time, and the hook's own pytest saw the working
tree change under it. The second run, alone in the tree, passes every hook.

### Not verified, P.21e

- No hardware: nothing here reads or writes a Miniserver, so no live check is owed.
- Core's own pytest, hassfest and pylint on the exported tree were not re-run this round; the export's
  file set is unchanged (20 files) and only its formatting and PR 1's prose moved. The P.21b run in
  `<core>` remains the evidence for those.
- The 11 unmet Bronze rules are the declared tier waiting for the P.22 test port, not a regression.
