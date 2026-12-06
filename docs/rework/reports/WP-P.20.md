# WP-P.20a — decouple the takeover from the core-bound tree (entry, config flow, options flow)

Branch `wp/P.20-decouple-takeover` from `main` `2a06779` (P.19 merged). Library
`../aioloxone` at `v0.1.0`, read only. Scope: the first half of core plan row
P.20 (§1.3, §1.4; `core-plan.md` in the orchestrator's P.0 reports). Move code, change no
behaviour.

## Result in one paragraph

Done and committed: the move into `custom/overlay/compat/`, the overlay
`config_flow.py` and `options_flow.py`, and the strings split. The shipped
custom build behaves as before. The full suite, all 472 snapshots and the
whole takeover suite pass, and only import paths and patch targets changed in
tests. The release zip differs only by the expected moves; `strings.json`,
the four translations and the manifest are byte-identical. **The overlay
`__init__.py` is not done.** The core plan's wrapper ("adoption before the core
setup, `async_finish_after_platforms` … after it") cannot be built without a
behaviour change. Run after the whole core setup, the "not continued" finish
moves behind `session.start_updates()`, and 21 takeover tests fail plus 5
errors (evidence in §4). That needs a decision: **Q1**. The `repairs.py` and
`runtime.py` couplings depend on the overlay `__init__.py`, so they wait too.

## 1. Moves

| Commit | What moved | From → to |
|---|---|---|
| `39630b2` | the takeover package, verbatim (10 modules incl. `shims.py` = the `loxone.*` shim, `legacy.py`) | `custom/overlay/takeover/` → `custom/overlay/compat/takeover/` |
| `39630b2` | D-4 predicate "does this entry keep the five static attributes" | `entity.py` → new `compat/legacy_attributes.py` (`legacy_attributes_wanted`); the attribute *values* stay in core `entity.static_attributes_of`, which diagnostics also uses |
| `39630b2` | `TakeoverBlockedError`, `RollbackFinishingError` (raised only by the takeover) | core `exceptions.py` → `compat/takeover/exceptions.py` |
| `52763d3` | `TakeoverFlowMixin` base, the user menu, the `setup` step | core `config_flow.py` → overlay `config_flow.py`: `class LoxoneConfigFlow(TakeoverFlowMixin, _core LoxoneConfigFlow, domain=DOMAIN)` |
| `785d40d`, `73cfe24` | the `compat` options step, `_is_taken_over`, `OPTION_STEP_COMPAT`; the core `OPTION_STEPS` loses `compat` | core `options_flow.py` → overlay `options_flow.py` (subclass; `_visible_steps` = `super()._visible_steps()` + `EXTRA_OPTION_STEPS`, `compat` filtered for a fresh entry) |
| `785d40d` | `CONF_LEGACY_COMPAT` (core plan §1.2: no `legacy_compat` in core `const.py`) | core `const.py` → `compat/takeover/__init__.py`; stored key string unchanged |
| `943fcf0` | 112 key paths per language (448 leaves): `config.step.{setup,takeover_*}`, `config.step.user.menu_options`, 5 takeover aborts, 2 errors, `options.step.compat`, `options.step.init.menu_options.compat`, `options.abort.not_taken_over`, `exceptions.{takeover_blocked,takeover_conflict,rollback_finishing}`, `issues.{takeover_blocked,takeover_conflict,takeover_finish,takeover_rollback,takeover_review,takeover_shims_deprecated,yaml_config_present}`, `common.takeover_review_*` | `strings/<lang>/*.json` → `custom/strings/<lang>/*.json` |

Kept in core on purpose: `issues.legacy_field_device` and `exceptions.legacy_*`.
Core code raises them (`services.py`'s legacy `device` field rename, the
climate legacy room controller), so they are core keys. The keys were sorted
by which tree references each one, checked by script (`"<key>"` literals and
f-string prefixes in each tree).

Build and tooling changes that carry the layout:

- `scripts/build_custom.py`
  - Every `_core/` copy starts with `# ruff: noqa: TID252 - generated …`. prek lints the generated tree, and the deepened `from ..x` imports are parent-relative by design.
  - New rule: the overlay `strings.json` is deep-merged onto the core one and written sorted. A key path both trees define is a `LayoutError`.
- `scripts/build_strings.py`
  - Writes the core `strings.json` from `strings/en` only, a generated `custom/overlay/strings.json` from `custom/strings/en`, and the four translations from both.
  - The shadow check and `--require-complete` span both trees.
  - `merge_fragments` now deep-copies each fragment. The same fragments are merged twice, and the old adopt-by-reference merge mutated them, which surfaced as a false duplicate key.
- `scripts/check_coverage.py`: the 100 % list names `compat/takeover/flow.py`, `_core/config_flow.py` and `_core/options_flow.py`.
- Overlay re-exports. In the custom build, a core module's `from .config_flow import …` resolves to the overlay module. The overlay re-exports, explicitly, the names core `replaced.py` takes (`NO_SERIAL`, `_flow_error`, `_placeholders`, `_without_token`) and `OPTION_DEFAULTS`. A new name fails at import, never silently.
- Temporary: `custom/overlay/config_flow.py` and `options_flow.py` begin with `# ruff: noqa: INP001, RUF100`. The overlay root has no `__init__.py` until the overlay `__init__.py` exists; the line goes with Q1's implementation.

## 2. Remaining allow-list (`tests/test_core_boundary.py`), 14 keys

> **Status after the fix rounds: the allow-list is empty.** The table is the
> P.20a state, kept as history. The fix round (`6a2b576`) removed the
> `__init__.py`, `repairs.py` and `runtime.py` keys; fix round 2 (`a171a29`)
> removed the `entity.py`, `scene.py` and `stale.py` keys. See
> "P.20a fix round" and "P.20a fix round 2" at the end.

| Core file | Key(s) | Who removes it |
|---|---|---|
| `__init__.py` | `compat.takeover`, `compat.takeover.issues`, `compat.takeover.scanner`, `compat.takeover.shims:{async_note_legacy_entry, async_setup_legacy_event_bridge, async_setup_legacy_shims}` | P.20a after **Q1** (overlay `__init__.py`) |
| `repairs.py` | `compat.takeover.repairs` (lazy side-effect import that registers the takeover fix-flow prefixes) | P.20a after Q1: the overlay `__init__.py` imports `compat.takeover.repairs` at module load, so core needs no lazy import |
| `runtime.py` | `compat.takeover.shims:LegacyEventBridge` (`TYPE_CHECKING`, type of `LoxoneRuntime.legacy_bridge`) | P.20a after Q1, or P.20b: the bridge handle has to live somewhere the overlay owns (per-entry data held by the shim, or the field typed `object`) |
| `entity.py` | `compat.legacy_attributes:legacy_attributes_wanted` | **P.20b** (overlay `entity.py`) |
| `scene.py` | `compat.takeover.adopt`, `compat.takeover.adopt:NOT_CONTINUED_NO_PLAN_ROW` | **P.20b** (overlay `scene.py`) |
| `stale.py` | `compat.takeover:{GATE_CLOSED_PHASES, TAKEOVER_DATA_KEY, TAKEOVER_KEY_PHASE}` | **P.20b** (overlay `stale.py`) |

Removed in this package: `config_flow.py` → `compat.takeover.flow:TakeoverFlowMixin`
and `options_flow.py` → `compat.takeover:TAKEOVER_DATA_KEY`. The allow-list went
from 16 to 14 keys.

Coupling without an import, still in core, for P.20b and P.21:

- `config_flow._SOURCES_WINNING_OVER_PROGRESS` names `SOURCE_INTEGRATION_DISCOVERY` for the bridge card. That is harmless in core, but it is takeover knowledge. Moving it means an overlay override of `_async_claim_serial`. Left for P.21's core trim.
- `services.py` keeps the `legacy_field_device` rename repair (P.21: O-4 decides `send_command`).
- Core `options_flow.LoxoneOptionsFlow._visible_steps()` is a two-line method that exists for the overlay to extend. The overlay calls it through `super()`, so it is covered at 100 %. P.21 may inline it if core review objects, and then the overlay overrides `async_step_init`.

Done since P.20a and moved out of this list:

- `platform_setup.py` and `scene.py` calling `stale.takeover_review_open`, and `stale.py` holding `TAKEOVER_REVIEW_ISSUE` and the gate: fix round 2. Core now asks `stale.cleanup_held`, which answers through `extension.py`; the gate is `compat/takeover/gate.py`.
- `services.py`'s `LEGACY_SERVICE_MAP`: fix round (`f520cac`), now in `compat/takeover/shims.py`.
- The boundary test's two escape probes that rode on allow-listed lines: fix round 2 rewrote them to add their own overlay imports, since no allow-listed line is left.

## 3. Tests touched, and why

No assertion changed in a behaviour test. Every edit is one of: (a) an import
path; (b) a patch target moved to where the core code reads the name; (c) a
fragment file path; (d) tooling tests for the layout.

| File | Change | Kind |
|---|---|---|
| `tests/conftest.py`, `tests/dynamic/test_stale.py`, `tests/config_flow/test_options.py`, `tests/test_runtime.py`, `tests/test_docs.py` (2 imports), 19 files under `tests/takeover/` | `custom_components.loxone_miniserver.takeover…` → `….compat.takeover…` (imports and `patch("…")` strings) | a |
| `tests/config_flow/test_options.py`, `tests/test_docs.py`, `tests/takeover/{shims_helpers,test_shims_events,test_shims_aliases,test_adopt}.py` | `CONF_LEGACY_COMPAT` from `compat.takeover` instead of `const` | a |
| `tests/config_flow/test_options.py` | the single-step test patches `_core.options_flow.OPTION_STEPS` (`73cfe24`): the core flow reads it there | b |
| `tests/config_flow/test_dhcp.py`, `tests/takeover/test_steps.py` | `from custom_components.loxone_miniserver._core import config_flow` (they patch `DHCP_PROBE_PORT`) | b |
| `tests/config_flow/test_user.py` | adds `_core.config_flow as core_config_flow` for the `MiniserverClient`/`HttpApi`/`DHCP_PROBE_PORT` patches; the package-path check keeps the package-level module | b |
| `tests/repairs/test_replaced.py` | `_AUTH_ERROR_KEYS` read from `_core.config_flow` | b |
| `tests/config_flow/test_extension_points.py`, `tests/test_quality_scale.py` | `patch("…_core.config_flow.DHCP_PROBE_PORT")` (the latter split onto two lines for E501) | b |
| `tests/takeover/test_rollback.py`, `tests/takeover/test_adopt.py` | the takeover fragments are read from `custom/strings/en/` | c |
| `tests/test_docs.py` | `_english_fragment(name)` merges `strings/en/<name>` and `custom/strings/en/<name>`: the docs describe the custom build, whose options and config texts now come from both | c |
| `tests/quality_scale/ast_helpers.py`, `checks.py` | `core_module(tree, name)`: a core rule reads `_core/<name>` when the overlay replaces the module; `check_flow_steps` uses it | d |
| `tests/quality_scale/test_selftest.py` | new `test_flow_steps_read_the_core_copy_when_the_overlay_replaces_the_flow` | d |
| `tests/test_core_boundary.py` | allow-list follows the module paths and loses the two flow lines; the two escape probes re-pointed at `scene.py`/`stale.py`; docstrings | d |
| `tests/test_custom_build.py` | `_core/` expectations carry `CORE_COPY_HEADER`; the refused-collision probe uses `icons.json` (`strings.json` now merges); 2 new tests for the strings rule | d |
| `tests/test_build_strings.py` | 2 new tests: custom fragments stay out of core `strings.json`; a key in both trees is refused | d |

No snapshot was updated (`472 snapshots passed` before and after).

### Non-vacuity

```
Non-vacuous: tests/test_custom_build.py::test_overlay_strings_are_deep_merged_onto_the_core_strings fails with strings-merge.patch applied (1 failed, 5 warnings in 0.19s), passes without it (1 passed, 5 warnings in 0.10s).
Non-vacuous: tests/test_custom_build.py::test_a_text_both_trees_define_is_refused fails with strings-shadow.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.10s).
Non-vacuous: tests/test_custom_build.py::test_colliding_core_module_moves_to_core_copy_with_deeper_imports fails with core-header.patch applied (1 failed, 5 warnings in 0.18s), passes without it (1 passed, 5 warnings in 0.10s).
Non-vacuous: tests/test_build_strings.py::test_custom_only_fragments_stay_out_of_the_core_strings fails with core-strings-leak.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.10s).
Non-vacuous: tests/test_build_strings.py::test_a_key_in_a_core_and_a_custom_fragment_is_refused fails with custom-shadow.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.10s).
```

Defects:
- `strings-merge`: the overlay `strings.json` replaces the core one.
- `strings-shadow`: a shared leaf is overwritten silently.
- `core-header`: no ruff header on `_core/` copies.
- `core-strings-leak`: core `strings.json` built from both trees.
- `custom-shadow`: custom fragments merged with `|=`, no shadow check.

The quality-scale helper lives under `tests/`, which the script refuses as a
"production" patch, so I proved it by hand. With `core_module` reverted to
`tree.get(name)`, both `test_flow_steps_read_the_core_copy…` and the real-tree
`test_quality_scale.py::test_config_flow_steps_exist` fail
(`2 failed, 5 warnings in 0.66s`). Restored: `2 passed, 5 warnings in 0.59s`.

## 4. Evidence for Q1: what the takeover suite says about the `__init__.py` wrapper

Two experiments on the core `__init__.py`, each followed by `build_custom.py` and
the full suite (`pytest -n 8 --no-cov`). Neither is committed; the tree was
restored and rebuilt.

1. **Adoption before connect.** `await takeover.async_adopt_if_needed(hass, entry)` moved from after `session.connect()` and the identity check to the first line of `async_setup_entry`, before the session is built:
   ```
   472 snapshots passed.
   2196 passed, 7 skipped, 47 warnings in 126.37s (0:02:06)
   ```
   The takeover suite accepts the order the brief asks for (core plan §1.3 prerequisite).
2. **Finish after the whole core setup** (what a pure wrapper does). Adoption as in 1, plus `async_finish_after_platforms` moved from right after `async_forward_entry_setups` to after the setup's last line (behind `dynamic.async_watch_structure`, `session.start_updates()`, value links, unsupported, health and the session task):
   ```
   21 failed, 2175 passed, 7 skipped, 47 warnings, 5 errors in 134.14s (0:02:14)
   ```
   - 18 failures in `tests/takeover/test_rollback.py` (e.g. `test_rollback_flow_restores_the_pre_takeover_registries_exactly`, `test_a_cut_rollback_never_deletes_the_records_still_under_the_entry[…]`).
   - 1 failure in `tests/takeover/test_e2e.py::test_takeover_rollback_takeover_again_leaves_no_shim_leaks`.
   - 2 failures plus errors in `tests/takeover/test_adopt_scenes.py`: `test_a_clean_takeover_whose_review_closed_by_itself_still_reports_the_first_list` and `test_the_first_mood_list_after_a_finish_is_still_judged_and_listed`.

   The cause is documented in `compat/takeover/adopt.py` (`report_late_not_continued`, review r4 D): "entry.py runs async_finish_after_platforms before session.start_updates(), so no list can be reported here before the phase is done". `start_updates()` delivers the initial value and text tables, so the first mood list reaches the scene platform while the phase is still `adopted`. `judge_first_mood_list` then consumes no marker, and the report comes out different.

## Questions

**Q1 — How does the overlay `__init__.py` keep `async_finish_after_platforms` between the platform forward and `session.start_updates()`?**

The core plan (§1.3) describes the wrapper as "adoption before the core setup,
`async_finish_after_platforms`, scanner, takeover issues and the shim after it".
Adoption before connect works (§4.1). Finishing after the core setup does not
(§4.2). The overlay needs a point *inside* the core setup, after the forward and
before the push stream starts.

| Option | What it is | Cost |
|---|---|---|
| **A. Pure wrapper** (the plan as written) | `async_adopt_if_needed`; `await _core.async_setup_entry(...)`; then finish, scanner, issues, shims | Behaviour change: 21 takeover tests fail plus 5 errors, and the reviewed first-mood-list invariant breaks. Out, unless the owner accepts that change and the tests and `adopt.py`'s rules are rewritten. |
| **B. Recompose from core helpers** (recommended) | Core `async_setup_entry` is split into named private steps (prepare: identity, hub, runtime, devices; forward; start: watch, `start_updates`, links, unsupported, health, session task) and one error mapper (`except LoxoneError`: identity on a refused probe, unload forwarded platforms, map to the translated error). Core calls them in order. The overlay `async_setup_entry` runs adoption, then the same steps with `async_finish_after_platforms` between forward and start, then scanner, issues and shims, inside the same `try`/error mapper. | The overlay repeats about 15 lines of step order, guarded by a test that compares the overlay's call sequence with core's apart from the takeover calls. Core gets a slightly longer but plainer `__init__.py`. Exact behaviour. Adoption can go before connect (the brief) or stay where it is (zero change). |
| C. Inject at import | The overlay replaces a module global of `_core/__init__.py` at import time (e.g. a `dynamic` proxy whose `async_watch_structure` runs the finish first) | No duplication and exact order, but monkeypatching a generated module: invisible in core, and it breaks the day core reorders its setup. Not recommended. |

Recommendation: **B**, with adoption before connect as the brief says (§4.1
proves the takeover suite accepts it). The core refactor stays inside
`integration/loxone_miniserver/__init__.py`, and core PR 1 gets helpers it can
keep. B also settles `repairs.py` (the overlay imports `compat.takeover.repairs`
at module load) and, with the shim keeping the bridge handle, `runtime.py`. That
leaves the allow-list with only P.20b's six keys.

## 5. Release zip before and after

```
$ uv run --frozen python scripts/build_release_zip.py before.zip --root <git archive 2a06779>
before.zip: 73 entries, 567037 bytes
$ uv run --frozen python scripts/build_release_zip.py after.zip        # at 73cfe24
after.zip: 79 entries, 571651 bytes
3911434f9cd16623c3ab03f26d0da81b540ab76123178f63da04f9d92b849729  before.zip   (= P.19's)
a4de9922e4bd0a8179d2df786ba8b8689e9eebb1e0edbe99820a1c7d1cf8b049  after.zip
moved (identical bytes):
   takeover/{flow,issues,repairs,scanner,shims,store}.py -> compat/takeover/…
removed: takeover/__init__.py, takeover/adopt.py, takeover/legacy.py, takeover/rollback.py
added:   _core/__init__.py, _core/config_flow.py, _core/options_flow.py, compat/__init__.py,
         compat/legacy_attributes.py, compat/takeover/{__init__,adopt,exceptions,legacy,rollback}.py
changed: __init__.py config_flow.py const.py entity.py exceptions.py options_flow.py
         repairs.py runtime.py scene.py stale.py
```

Every difference is expected:
- The four "removed" takeover files are the four "added" ones under `compat/takeover/`, each with an import edit: `adopt` and `rollback` take their exception from `.exceptions`; `legacy` takes its constants from `compat.takeover`; `__init__` gains `CONF_LEGACY_COMPAT`.
- `exceptions.py` lost the two classes and `const.py` lost `CONF_LEGACY_COMPAT`.
- `config_flow.py` and `options_flow.py` are the overlay subclasses, with the core flows in `_core/`.
- The other core files changed only in their `compat.` import paths.
- Unchanged: `strings.json`, `translations/*.json`, `manifest.json`, `icons.json`, `services.yaml`, `quality_scale.yaml` and every platform.

One visible side effect for advanced users: the takeover's logger names gain
`.compat`, e.g. `custom_components.loxone_miniserver.compat.takeover.adopt`. A
`logger:` filter on the integration's root name still covers them.

## 6. Gates (this session)

All run from outside the repository (`uv --directory <worktree> run --frozen …`),
serially, at `73cfe24` plus the uncommitted docs and report (prek ran last, alone).
The first serial run found one real failure, the coverage gate at 98.96 % for
`_core/options_flow.py` (the overlay overrode `_visible_steps` without calling it).
`73cfe24` fixed it; everything below is the run after the fix.

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2200 passed, 7 skipped, 7 warnings in 425.09s (0:07:05)
$ uv run --frozen python scripts/check_coverage.py
100 % file diagnostics.py: enforced
Coverage gate passed for 66 modules.
$ uv run --frozen mypy
Success: no issues found in 203 source files
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
267 files already formatted
$ uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ AIOLOXONE_EXPECTED_REF=v0.1.0 scripts/check-aioloxone-ref.sh
OK: aioloxone resolves to ../aioloxone at e4ecd1f02160f0cd9a4196d3648641304d01b289 == <aioloxone checkout>@v0.1.0
(paths shortened to repository-relative labels in the P.20a fix round; commit and tag verbatim)
$ uv run --frozen prek run --all-files
prek rc=0: all 18 hooks Passed (check yaml/json/toml, broken symlinks, large files, private key,
end of files, trailing whitespace, ruff check, ruff format, gitleaks, mypy --strict, protected files,
uv sources, guard parity, agent files, agent files meta test, pytest fast subset)
```

## 7. Not done, and new strings

- Still open for P.20b: the bridge repair issue for `legacy_compat` entries (§1.4 item 4).
- Done since P.20a, out of this list: the overlay `__init__.py` and the `repairs.py`/`runtime.py` couplings (fix round, Q1 settled by the two setup steps below); the `entity.py`, `stale.py`, `platform_setup.py` and `scene.py` couplings (fix round 2, through `extension.py` instead of overlay replacement files).
- No new English strings: the 112 key paths only moved, verbatim in all four languages, so there is nothing for nl/de/cs review.
- No owner patch. No protected path needed a change: the ruff exemption for `_core/` is a generated header, not a `pyproject.toml` entry.
- One flaky observation: `tests/repairs/test_repairs.py::test_a_failing_sys_info_read_does_not_stop_the_mirror` failed once under `pytest -n 8`. It passed alone three times, in its module, and in every later full run; it looks timing-dependent under parallel load and is unrelated to this package.

## P.20a fix round

Brief: the review of P.20a (FIX FIRST, items 1 to 5), after merging `main`
(T.2 translations, P.24 brands) at `efae7e1`. Commits `efae7e1..b9916a9`.
This section was missing after the round (review P.20a-fix item 3) and is
written in fix round 2; the round's own gate transcripts were not recorded,
so the gates that cover these commits are the fix round 2 runs below, at a
head that contains every commit listed here.

| Item | Change | Commit | Tests |
|---|---|---|---|
| merge | `main` merged; T.2's `custom/overlay/takeover/` changes carried to `compat/takeover/`, strings and custom tree rebuilt | `efae7e1` | the reviewer compared T.2's delta file by file: scanner byte-identical, translations byte-identical to `main` |
| 1 | overlay `custom/overlay/__init__.py` wraps the core hooks: adoption **before** the session is built, then the core `async_setup_entry` with two keyword-only steps, `after_platforms` (the "not continued" finish, between the platform forward and `start_updates()`) and `after_start` (scanner, takeover issues, alias re-check, legacy event bridge); `repairs.py` and `runtime.py` lose their couplings | `6a2b576`, `b9916a9` | `tests/takeover/test_setup_order.py` (both tests), `tests/test_core_standalone.py` (strict xfail in this round) |
| 2 | boundary checker resolves every relative import against both trees; the moved `takeover` root stays reserved | `589320e` | `tests/test_core_boundary.py::test_escape_stale_import_of_the_moved_takeover_root`, `::test_unresolved_relative_imports_are_named` |
| 3 | `LEGACY_SERVICE_MAP` moved from core `services.py` to `compat/takeover/shims.py` | `f520cac` | `tests/takeover/test_shims_aliases.py` |
| 4 | CHANGELOG names the new takeover logger path and the root filter that covers it | `047c0de` | `tests/docs/test_p20_docs.py::test_changelog_names_the_changed_logger_names`, `::test_takeover_loggers_follow_their_module` |
| 5 | repository-relative paths in this report | `047c0de` | `tests/docs/test_p20_docs.py::test_the_package_report_has_no_personal_paths` |

**Q1 closed.** The implemented answer is neither A nor C of §Questions and
lighter than B: core `async_setup_entry` takes two keyword-only steps,
`after_platforms` and `after_start`, which Home Assistant never passes (it
calls the hook with two positional arguments) and which run inside the
core's own error mapping. The overlay passes the finish as `after_platforms`,
so it runs exactly where it ran before (after the forward, before
`dynamic.async_watch_structure` and `session.start_updates()`), and no step
order is duplicated. Adoption runs before connect, as the brief asked; §4.1
had shown that order passes the takeover suite.

**Remaining standalone blocker after this round:** `stale.py`, `scene.py`,
`entity.py` (and `platform_setup.py` through `stale`) still imported `compat`
at module load, so `tests/test_core_standalone.py` stayed a strict xfail
(review P.20a-fix item 1). Fix round 2 removes it.

Non-vacuity of the setup-order tests (proved in fix round 2 at `cfd9f7f`;
the defect moves `async_adopt_if_needed` from the start of the overlay
`async_setup_entry` into `after_platforms`, i.e. after connect and the
identity check, the pre-P.20a order):

```
Non-vacuous: tests/takeover/test_setup_order.py::test_a_failed_connect_still_adopts_and_the_retry_finishes fails with defect_adopt_after_connect.patch applied (1 failed, 5 warnings in 3.36s), passes without it (1 passed, 5 warnings in 3.67s).
Non-vacuous: tests/takeover/test_setup_order.py::test_a_different_miniserver_answering_still_adopts fails with defect_adopt_after_connect.patch applied (1 failed, 5 warnings in 0.47s), passes without it (1 passed, 5 warnings in 0.45s).
```

Items 2 to 5 were proved non-vacuous by the reviewer of this round against
the pre-fix tree (review P.20a-fix, "What I ran": the three stale imports
`1 passed` at `4e7f7d7` and `1 failed` at the fix head; the two wording tests
`2 failed` on the old documents and `2 passed` on the new ones).

## P.20a fix round 2

Brief: review P.20a-fix (FIX FIRST, items 1 to 4). Commits `a171a29..HEAD`.

### Item 1: the core-bound tree imports and sets an entry up on its own (`a171a29`)

Every import-time and setup-time dependency of the core tree on the overlay
was a judgement core asked the takeover for. The direction is inverted: the
core tree has a new module `extension.py` with four seams, each with the
core answer, and the overlay registers the takeover's answers into it at
package import. Core never names the overlay.

| Seam | Core answer | Overlay answer (`compat/hooks.py`) | Core readers |
|---|---|---|---|
| `cleanup_held` | `False` | `compat/takeover/gate.py:takeover_review_open` (moved verbatim from core `stale.py`, with `TAKEOVER_REVIEW_ISSUE` replaced by the takeover's own `ISSUE_KEY_REVIEW`, same string) | `stale.cleanup_held` → `stale.async_remove_stale`, `platform_setup.async_remove_unplanned`, `scene` (both sweeps) |
| `judge_first_mood_list` | `False` | `adopt.judge_first_mood_list` | `scene._MoodScenes._sweep_rows_outside_the_list` |
| `report_unbacked_mood_row` | no-op | `adopt.report_late_not_continued(…, NOT_CONTINUED_NO_PLAN_ROW, first_list=…)` | same |
| `legacy_state_attributes` | `False` | `compat/legacy_attributes.legacy_attributes_wanted` | `entity._legacy_state_attributes_wanted` |

- Registration: overlay `__init__.py` calls `extension.register(COMPAT_EXTENSION)` at import. Home Assistant imports the integration package before any platform, flow or repairs module, and a test importing any submodule imports the package first, so the answers are in place before the first reader.
- Overlay `issues.py` and `repairs.py` import the gate from `.gate` instead of the core `stale` module. Three test modules import it from `compat.takeover.gate` (`tests/dynamic/test_stale.py`, `tests/takeover/test_scanner.py`, `tests/takeover/test_rollback.py`); no assertion changed.
- `tests/test_core_boundary.py`: `ALLOWED_COUPLING` is empty. The two escape probes that rode on allow-listed lines (`test_escape_new_name_from_an_overlay_module`, `test_escape_widened_symbol_import`) now add their own overlay imports and assert the per-name keys.
- `tests/test_core_standalone.py`: the strict `xfail` is gone. The child (real `hass` fixture, only the core-bound package copied, fake Miniserver) sets an entry up, asserts `LOADED`, a light entity, no `compat` or `_core` module in `sys.modules`, `extension.current() is extension.CORE`, and unloads.
- `tests/test_extension.py` (`3dbb6f0`): checks the core answers in-process on an entry the takeover would hold, checks that the custom build registered its answers, and checks that `register()` is what the core readers see.
- The custom build behaves the same as before: the same functions answer, now called through the registry. No snapshot changed.
- Commit `1d4aa80` points the overlay `issues.py` docstring at the moved gate.

### Item 2: an initializer's own stale import is no binding (`56cc430`)

`_top_level_names` now skips `from . import …` inside a package's
`__init__.py`: there that line binds a name only when the name is a
submodule, which `_is_any_module` already decides. Regression
`tests/test_core_boundary.py::test_package_initializer_does_not_vouch_for_its_own_stale_import`
uses the reviewer's scratch shape (`probe_core/__init__.py` with only
`from . import moved_module`), plus the same line in the top-level
initializer and a sibling relying on it; a real submodule and a defined name
still resolve.

### Item 3: this report

The "P.20a fix round" section above; the done items moved out of §2's
coupling list and §7's open list.

### Item 4: CHANGELOG (`cfd9f7f`)

"follows on the first setup that reaches the Miniserver" → "follows once a
setup has checked the Miniserver's identity and forwarded the platforms",
which is where `integration/loxone_miniserver/__init__.py` runs `after_platforms`.

### Non-vacuity

```
Non-vacuous: tests/test_core_standalone.py::test_the_core_bound_tree_sets_an_entry_up_without_the_overlay fails with defect_core_imports_compat.patch applied (1 failed, 5 warnings in 2.25s), passes without it (1 passed, 5 warnings in 2.78s).
Non-vacuous: tests/test_extension.py::test_the_core_answers_hold_nothing_and_judge_nothing fails with defect_core_holds.patch applied (1 failed, 5 warnings in 0.18s), passes without it (1 passed, 5 warnings in 0.09s).
```

Defects: `defect_core_imports_compat` makes core `stale.py` import
`GATE_CLOSED_PHASES` from `.compat.takeover` again; `defect_core_holds`
makes the core `cleanup_held` answer `True`.

By hand (the script refuses patches under `tests/`, and the registration
defect touches a whole suite rather than one node):

- Overlay registration removed (`_register_extension(COMPAT_EXTENSION)` replaced by `pass` in the generated `__init__.py`): `tests/takeover tests/dynamic -n auto` gave `20 failed, 532 passed, 65 warnings, 12 errors`. Restored: green (see the flake note below).
- Checker fix reverted (the two `continue` lines removed from `_top_level_names`): `FAILED tests/test_core_boundary.py::test_package_initializer_does_not_vouch_for_its_own_stale_import`, `1 failed, 17 passed`. Restored: `18 passed`.

### Gates (this session)

All at `3dbb6f0` (the head before this report commit), serially, plus
the uncommitted report only. An earlier full run at `cfd9f7f` gave `2 failed`:
`tests/test_bootstrap.py::test_generated_files_are_current` and
`tests/test_custom_build.py::test_committed_custom_build_is_current`. Both
came from an overlay docstring edit made while that run was going and not
yet rebuilt; `1d4aa80` rebuilt the tree. The next full run passed, but the
coverage gate then found `extension.py` at 82.61 %, because the core answers
ran only in the standalone child process. `3dbb6f0` added `tests/test_extension.py`.
The runs below are after that.

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2255 passed, 7 skipped, 7 warnings in 435.28s (0:07:15)
$ uv run --frozen python scripts/check_coverage.py
100 % file diagnostics.py: enforced
Coverage gate passed for 69 modules.
$ uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/takeover
488 passed, 5 warnings in 100.04s (0:01:40)
$ uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_core_standalone.py tests/test_core_boundary.py tests/test_extension.py
22 passed, 5 warnings in 3.49s
$ uv run --frozen mypy
Success: no issues found in 212 source files
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
280 files already formatted
$ uv run --frozen python scripts/build_strings.py --check --require-complete
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_entity_contract.py --check      (silent, rc=0)
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
$ AIOLOXONE_EXPECTED_REF=v0.1.0 scripts/check-aioloxone-ref.sh     (at cfd9f7f; no dependency change since)
OK: aioloxone resolves to <worktree>/aioloxone at e4ecd1f02160f0cd9a4196d3648641304d01b289 == <aioloxone checkout>@v0.1.0
$ uv run --frozen prek run --all-files
prek rc=0: no hook reported anything but Passed or Skipped
$ DOCKER_HOST=unix://$HOME/.rd/docker.sock docker run --rm --platform linux/amd64 -v "$PWD:/github/workspace:ro" ghcr.io/home-assistant/hassfest
Integrations: 1
Invalid integrations: 0
```

The commit hooks (prek's commit stage, fast pytest subset included) passed
on every commit of this round.

### Notes

- Flake: `tests/takeover/test_boot.py::test_fixture_boots_and_the_reader_classifies_it[legacy_v5-False]` failed once in eight `tests/takeover tests/dynamic -n auto` runs (the run right after the registration defect was reverted; that run also showed one more failure that did not reproduce). It passed in the seven other parallel runs and three serial runs. The test boots legacy storage only and loads no code of this package; its "no warning logged" assertion is the likely load-sensitive part. Recorded, not changed.
- No new English strings; nothing for nl/de/cs review. No owner patch; no protected path changed.
