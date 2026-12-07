# WP-P.21r: seams so core PR 1 can be exported on its own

Branch `wp/P.21r-pr1-seams` from `main@a224590`. Role: int-builder. Input: the
P.21 report's strict `--pr 1` failure list (owner decision 2026-12-07, Q2 (a))
and core plan section 3 row 1. The P.21 scripts are not in this branch.

## Outcome in one paragraph

PR 1's files no longer import any later module at runtime. Of the 27 modules
on P.21's strict list, 24 are gone outright and the three left (`coordinator`,
`cover`, `dynamic`) are only type-only imports in `runtime.py` (Q2 below). The
registry reads its platform modules from `const.PLATFORMS`. Every later module
joins the entry through one hook list (`features.py`, a `FEATURE` per module, its
name in `const.FEATURES`). The config flow reaches the options and subentry flows
through Home Assistant's own classmethods. A new test copies only PR 1's 16
modules, cuts the two `const` tuples to them, and sets an entry up with a switch
in a separate process. The full build behaves as before: the suite, the 472
snapshots, the takeover suite, `test_core_boundary` and `test_core_standalone`
pass, and no existing test changed. The repository's own `action-setup` check
learned the feature route (justified below). Three questions remain. The const
cut needs the exporter (Q1). DHCP, reauth and reconfigure cannot leave
`config_flow.py`, because hassfest looks for them there (Q3). The runtime fields
are Q2.

## The seams

### 1. Registry: the platform table lives with its platform, the list is `const.PLATFORMS`

- **Change.** `registry.py` no longer names a platform. Its `_PLATFORM_MODULES`
  is `importlib.import_module(f"{package}.{platform}")` for each entry of
  `const.PLATFORMS`, at the same point as before: the bottom of the module, at
  package import, in Home Assistant's import executor. The rows stay in each
  platform module's `SCHEMAS` and are read at call time, as before.
- **Why this one.** `const.PLATFORMS` is the list `async_forward_entry_setups`
  already imports by name. Each platform pull request has to add its line there
  anyway, so that line is now the whole registration: one line, which is what
  the brief asks for. Importing a platform module by name is what Home
  Assistant's loader does. The alternative was self-registration at platform
  import. It would need the platforms imported before `plan_entry`, which runs
  before the forward. It would also break `all_schemas()` for its synchronous
  callers (`scripts/gen_supported.py`, the registry tests).
- **Closes.** The 17 `registry.py:244` lines of the P.21 list (alarm_control_panel
  … weather), and `cover.py: imported by registry.py`.
- **Behaviour.** The same modules, the same order (`test_every_platform_module_is_collected`
  unchanged, still green), and the same import time.

### 2. Entry setup: one feature hook list (`features.py`)

- **Change.** New core module `features.py`: a frozen `Feature` dataclass with
  one optional field per step, and one runner per step
  (`setup_domain`, `structure_store`, `identity_confirmed`, `identity_mismatch`,
  `control_excluded`, `async_before_updates`, `async_after_updates`,
  `structure_changed_steps`, `firmware_refused`, `async_remove_entry`,
  `remove_device`, `options_flow`, `subentry_types`). Each later module declares
  a module-level `FEATURE`:

  | module | joins |
  |---|---|
  | `structure_cache` | `structure_store=StructureFileStore`, `remove_entry=async_remove_structure_store` |
  | `issues` | `identity_mismatch` (replaced card), `identity_confirmed` (retire it), `firmware_refused` |
  | `selective` | `control_excluded` (planner) |
  | `dynamic` | `before_updates=async_watch_structure`, `structure_changed=async_handle_structure_changed` |
  | `value_links` | `after_updates=async_setup_value_links` |
  | `unsupported` | `after_updates=async_setup_unsupported` |
  | `coordinator` | `after_updates` → `async_setup_health` |
  | `services` | `setup_domain=async_setup_services` |
  | `stale` | `remove_device=async_remove_config_entry_device` |
  | `options_flow` (core and overlay) | `options_flow=LoxoneOptionsFlow` |
  | `subentry_flow` | `subentry_types=async_get_supported_subentry_types` |

  `const.FEATURES` lists the names in run order. `features.load()` imports them
  once, from the bottom of `__init__.py` (the executor, like the platforms).
  `features.features()` reads `FEATURE` from `sys.modules` at each call, so a
  test can replace one. `__init__.py`, `entry.py` and `platform_setup.py` call
  the runners and name no feature module. `platform_setup.py` reads the cleanup
  hold from `extension.current()` directly, not through `stale.cleanup_held`,
  which stays for `stale`'s own use.
- **Order kept.** async_setup → actions. Setup: connect → identity (replaced
  card raised or retired) → hub → plan (selective exclusion) → control devices
  → forward → wrapping build's `after_platforms` → `before_updates` (structure
  watch) → `start_updates()` → `after_updates` in const order (value links,
  unsupported, health; `test_the_after_updates_steps_keep_the_setup_order` pins
  it) → wrapping build's `after_start` → session task. Firmware refusal raises
  the card, then `FirmwareUnsupportedError`. Removal deletes the area record,
  then the structure cache, then revokes the token. The order in each of
  these is the one the old code had.
- **Why this one.** None of these modules can be named from `__init__.py`. In a
  single tree that holds PR 1's files and the whole integration, any import a
  later PR adds to `__init__.py` is also in PR 1's copy. Some list has to name
  them, and `const.PLATFORMS` is already such a list that every export must cut
  (Q1). Putting the features beside it gives the export a single place to cut
  and gives the code a single seam. Home Assistant has no per-entry hook API for
  an integration's own modules. The documented parts stay where Home Assistant
  looks: `async_setup` registers the actions (`action-setup`: the callback is
  still `services.async_setup_services`, still called from `async_setup`, never
  awaited), `async_remove_config_entry_device` and `async_remove_entry` stay in
  `__init__.py`, and the session cache is passed to the library as before.
- **Closes.** `__init__.py:32` (coordinator, dynamic, issues, unsupported,
  value_links), `__init__.py:46-48` (services, stale, structure_cache),
  `entry.py:72` (dynamic) and `entry.py:87` (structure_cache), plus the stale
  import in `platform_setup.py`.
- **PR 1 behaviour.** No features: no actions, no repair cards (the setup still
  raises `MiniserverReplacedError` / `FirmwareUnsupportedError`, translated, without the card),
  no structure cache (every setup downloads the structure), no structure watch
  (a `StructureChanged` updates `runtime.structure` only), and no device can be
  deleted (`async_remove_config_entry_device` answers `False`).

### 3. Config flow and planner

- **Change.** `config_flow.py` imports neither `options_flow` nor
  `subentry_flow`. `async_get_options_flow` returns the factory a feature
  brings, or raises `UnknownHandler` (what `ConfigFlow`'s own default raises).
  `async_supports_options_flow` (Home Assistant's documented classmethod: the
  frontend asks it before it shows *Configure*) answers whether a feature
  brings one. `async_get_supported_subentry_types` merges what the features
  offer. In the custom build, `features.load()` imports the package's
  `options_flow`, which is the overlay module, so the overlay declares its own
  `FEATURE` with its subclass. That is the same class the core flow built
  before, when `_core/config_flow.py` imported `..options_flow`.
  `platform_setup.py` imports neither `selective` nor `stale`.
- **Why this one.** These are the hooks Home Assistant reads: the default
  `async_supports_options_flow` only tests whether `async_get_options_flow` is
  overridden, so PR 1 must answer the question itself, or it would offer an
  options button with no flow behind it.
- **Closes.** `options_flow.py: config_flow.py:91`, `subentry_flow.py:
  config_flow.py:73`, `selective.py: platform_setup.py:53`,
  `stale.py: platform_setup.py:57`.
- **Not done: DHCP, reauth and reconfigure** stay methods of `LoxoneConfigFlow`
  in `config_flow.py`. hassfest requires them there. It reads the file's text for
  `async_step_dhcp` when the manifest has a `dhcp` key
  (`script/hassfest/config_flow.py:26-37`). Its quality-scale validators parse
  `config_flow.py` for `async_step_reconfigure`
  (`quality_scale_validation/reconfiguration_flow.py:15-31`) and for a discovery
  step (`discovery.py:22-59`); checked in the P.21 scratch core 2026.11.0. A
  mixin or a delegating stub in a separate module would still name that module
  from `config_flow.py`. So PR 1's `config_flow.py` cannot be this repository's
  file byte for byte (Q3).

## The const cut (what an export of a partial file set must do)

A platform's line in `const.PLATFORMS` and a feature's name in `const.FEATURES`
are the only places a PR 1 file names a later module. An export of PRs `1..n`
keeps a `Platform.X` line only when `x.py` is exported, and a feature name only
when its module is. `tests/test_core_pr1.py::cut_registrations` is that rule. It
fails on any line in either tuple it does not recognise, and it fails when a
tuple is missing. For PR 1 the result is `PLATFORMS = (Platform.SWITCH,)` and
`FEATURES = ()`. The exporter on the P.21 branch copies row files byte for byte,
so it needs this rule (Q1). `sync_from_core.py` has to treat those two tuples
like a generated key while core lags behind this repository.

## Test: PR 1 imported in isolation

`tests/test_core_pr1.py` (new):

- `test_core_pr1_files_set_an_entry_up_with_a_switch` (`slow`): copies only the
  16 modules of PR 1 (`__init__ commands config_flow const devices entity entry
  exceptions extension features platform_setup registry runtime serial switch
  unique_ids`) plus `manifest.json` (with a `version` added, as
  `test_core_standalone` does), `strings.json` and `icons.json` into a temporary
  `custom_components/loxone_miniserver`, cuts `const.py`, and runs a separate
  pytest process with only that copy on its path. The child uses the real
  `hass` fixture and the fake Miniserver. It sets an entry up (`LOADED`), finds
  only `switch` entities, and turns one on through `switch.turn_on` with
  `blocking=True`. It asserts that the domain has no actions, the flow offers no
  options and no subentry types, `features.features() == ()`, and that no
  package module outside the 16 was imported. Then it unloads.
- `test_cut_registrations_keeps_only_the_shipped_modules`: on the real
  `const.py`, the cut leaves `("switch",)` and `()`, and removes exactly the
  lines of the dropped entries.

`tests/test_features.py` (new, main suite, so `config_flow.py` stays at 100 %):
the registered features are `const.FEATURES` in order; the `after_updates`
order is value links, unsupported, health; without the options feature
`async_supports_options_flow` is false and `async_get_options_flow` raises
`UnknownHandler`; without the subentry feature no type is offered; without
`stale` no device is deletable; without the cache feature a session gets no
structure store.

Non-vacuity (`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`, defect patches kept in the session scratchpad):

```
Non-vacuous: tests/test_core_pr1.py::test_core_pr1_files_set_an_entry_up_with_a_switch fails with defect-pr1-import.patch applied (1 failed, 5 warnings in 1.63s), passes without it (1 passed, 5 warnings in 1.80s).
Non-vacuous: tests/test_features.py::test_without_the_options_feature_the_flow_offers_no_options fails with defect-options.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.10s).
```

The first defect puts `from . import dynamic` back into `__init__.py`; the
second makes `async_supports_options_flow` answer `True` again. The
quality-check change was mutated by hand, because the script refuses patches
under `tests/`: with `_setup_services_joins_as_feature` returning `True`
unconditionally, `test_action_setup_through_the_feature_seam` fails (`1 failed`).
Reverted, it passes (`1 passed`).

Static closure of the PR 1 file set (an AST scan of every relative import, the
P.21 exporter's rule):

```
before (a224590): alarm_control_panel binary_sensor button camera climate coordinator cover dynamic
                  event fan issues light media_player number options_flow scene select selective
                  sensor services stale structure_cache subentry_flow text unsupported value_links weather
after:            runtime.py:48 -> coordinator (TYPE_CHECKING)
                  runtime.py:49 -> cover (TYPE_CHECKING)
                  runtime.py:50 -> dynamic (TYPE_CHECKING)
```

## Touched test files, and why

- `tests/quality_scale/checks.py` is not an import-path change. `check_action_setup`
  wanted `async_setup` to call a name ending in `async_setup_services`. It now
  also accepts `setup_domain`, but only while some module declares
  `FEATURE = Feature(setup_domain=async_setup_services)`, and it flags either
  route from `async_setup_entry`. Without this, the repository's own
  `action-setup` rule test fails on a correct tree. Core's pylint checker
  (`pylint_home_assistant/checkers/actions/services_module.py`) checks where
  actions are registered (`services.py`, from `async_setup_services`) and not
  how `async_setup` reaches it, so this stays within the core rule.
- `tests/quality_scale/test_selftest.py`: one new self-test for the change above
  (positive; negative without the declaration; negative from
  `async_setup_entry`).
- `tests/test_core_pr1.py`, `tests/test_features.py`: new.
- No other test file changed.

## Gates (worktree, this session)

Run on `57990b3` (code commit); the report commit adds only this file and the CHANGELOG line. The `exit=` lines of pytest and prek are the command's own (`pipestatus`); the other `exit=` lines are `tail`'s, and the command's last line printed above them is the evidence (the aioloxone-ref check was re-run without a pipe, below).

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2271 passed, 7 skipped, 7 warnings in 435.34s (0:07:15)
exit=0
$ uv run --frozen python scripts/check_coverage.py
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 71 modules.
exit=0
$ uv run --frozen mypy
Success: no issues found in 217 source files
exit=0
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
287 files already formatted
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
exit=0
$ uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
exit=0
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
exit=0
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
exit=0
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
exit=0
$ scripts/check-aioloxone-ref.sh
FAIL: aioloxone in use is …/wt/P.21r/aioloxone at e4ecd1f02160f0cd9a4196d3648641304d01b289, but …/github/aioloxone@main is 601846341a52ba51ef235e88a2faf730b0b2a63b.
exit=1
$ git -C ../aioloxone describe --tags --exact-match HEAD
v0.1.0
$ AIOLOXONE_EXPECTED_REF=v0.1.0 scripts/check-aioloxone-ref.sh
OK: aioloxone resolves to …/wt/P.21r/aioloxone at e4ecd1f02160f0cd9a4196d3648641304d01b289 == …/github/aioloxone@v0.1.0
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
exit=0
```

The brief pins the library worktree at v0.1.0 (read only), so the default comparison against `aioloxone@main` fails by design; against the brief's ref it passes. The brief's own gate list does not include this check.

## Questions

**Q1. The const cut belongs to the exporter.** PR 1's `const.py` must list one
platform and no feature, while this repository's lists all 17 and 11.
- (a) The P.21 exporter applies `cut_registrations`' rule to `const.py` on every
  export, and `sync_from_core.py` compares those two tuples like a generated key.
  Cost: one rule in P.21's exporter plus its tests. The rule is already written
  and tested here.
- (b) Load by file presence: skip a listed module that is not there. No exporter
  change, but every final core build carries dead code a reviewer would reject.

Recommendation: (a). P.21 merges separately, so the exporter change is a P.21
fix round, or part of P.25.

**Q2. `runtime.py`'s three type-only imports** (`health:
LoxoneHealthCoordinator`, `structure_watch: StructureWatch`,
`message_center_sensors: dict[str, MessageCenterSensorView]`, `covers:
dict[str, LoxoneCover]`). They do not break PR 1 at runtime (the isolated test
passes), but core's mypy would fail on the missing modules.
- (a) A typed per-feature slot on the runtime (a `RuntimeKey[T]` like
  `HassKey`). Fully typed, but every `runtime.health`/`.covers`/… access
  changes, tests included, which goes beyond the brief's "only import paths may
  change in tests".
- (b) Type the four fields as `object` / `dict[str, object]` and cast in the
  owning modules (`dynamic`, `health`, `coordinator`, `services`). Tests stay
  untouched, but this loosens strict typing until PR 29.
- (c) Leave them, and let the export drop the four fields and their
  TYPE_CHECKING lines with the same cut as Q1 (mark them `# feature: <name>`).

Recommendation: (c) if Q1 is (a), because it is the same mechanism and keeps
the final core file idiomatic (in core the field arrives with its PR).
Otherwise (a) in its own package.

**Q3. DHCP, reauth and reconfigure live in `config_flow.py`** (hassfest, see
seam 3). PR 1's `config_flow.py` therefore differs from this repository's.
- (a) The exporter cuts the step methods of PRs 2–3 by name (`async_step_dhcp`,
  `async_step_discovery_confirm`, `async_step_reauth*`,
  `async_step_reconfigure`, `_host_updates`) from PR 1's copy, using the same
  mechanism as Q1. Cost: an AST-level cut and a test that the cut file still
  imports.
- (b) Hand-write PR 1's `config_flow.py` in the core checkout once; after it
  merges, core is the source (`sync_from_core.py`) and PRs 2–3 add their
  methods there.
- (c) Ship DHCP, reauth and reconfigure in PR 1 (~350 more lines, against the
  plan's size budget).

Recommendation: (b). It is a one-off, it matches the plan's direction of truth
after the merge, and it needs no fragile code-cutting.

## Not in scope, noticed

- `switch.py` still holds every switch row (TimedSwitch, intercom, room
  controller, lighting controller and audio-zone switches). The plan row asks
  for Switch rows only. That is a content cut for P.25, not an import seam.
- PR 1 keeps `CONFIG_SCHEMA` and an `async_setup` whose feature list is empty,
  and an `async_remove_config_entry_device` that always answers `False`. A core
  reviewer may ask for both to arrive with their PRs (8 and 24). That is the
  same kind of cut as Q3 (b).

## Commits

- `57990b3` core: join the optional modules through one feature hook list (the registry seam, `features.py`, config-flow and planner seams, overlay, the quality-check change, both new test files)
- the next commit: this report and the CHANGELOG line

No trailers. `git status` is clean after the report commit.
