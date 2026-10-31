# WP-B.2 run report — quality-scale file and self-check suite

Branch `wp/B.2-quality-scale-suite` (8 commits on `3c6c008`), worktree
`~/github/wt/ha-loxone-miniserver-B.2`. Nothing pushed, nothing merged; no
`mcp__loxone__*` call; the live Miniserver and the owner's Home Assistant
were never contacted. No secret left code, fixture, log or this report.

## 1. What changed and the commits

| File | Change |
|---|---|
| `custom_components/loxone_miniserver/quality_scale.yaml` | new — all 54 rules in core's scaffold format; `done`: `brands`, `integration-owner`; `exempt` + comments: `docs-conditions`, `docs-triggers`; rest `todo` |
| `tests/quality_scale/tiers.json` | new — 54 rule ids with tier, vendored from developers.home-assistant @ `50b5188` |
| `tests/quality_scale/mdi_icons.txt` | new — 7447 MDI names, `@mdi/svg` 7.4.47 `meta.json` (npm) |
| `tests/quality_scale/ownership.json` | new — rule → owning WP (drives skip reasons; mirrored by the docs table) |
| `tests/quality_scale/ast_helpers.py` | new — source-tree parsing: functions, classes, cross-module base resolution, raises, calls, `self._attr_*` stores, statement blocks |
| `tests/quality_scale/rulefile.py` | new — readers for `quality_scale.yaml` and the vendored lists |
| `tests/quality_scale/checks.py` | new — the 23 checks, each returning problem lines (R7 §7.3 substitutes) |
| `tests/test_quality_scale.py` | new — the gated suite on the real tree; the flow-manager check uses the real `hass` fixture |
| `tests/quality_scale/test_selftest.py` | new — every check proven on synthetic defective + clean trees |
| `scripts/check_coverage.py` | new — per-module coverage gate with rule-status gating and `--report` |
| `tests/quality_scale/test_check_coverage.py` | new — threshold pins (94.96 fails, 95.01 passes, 95.00 fails, `config_flow.py` 99 % fails once its rule is done) |
| `.github/workflows/ci.yaml` | coverage-gate step: inline heredoc replaced by `uv run --no-sync python scripts/check_coverage.py coverage.json` |
| `.github/workflows/core-checks.yml` | new — manual `workflow_dispatch` job with the real hassfest + pylint plugin (advisory) |
| `docs/quality-scale.md` | new — why the suite exists, gating, flip procedure, coverage gate, ownership table (54 rows) |
| `pyproject.toml` | mypy `ignore_missing_imports` override for `yaml` (stubs are `types-PyYAML`, not added as a dependency) |
| `scripts/__pycache__/sync-agent-files.cpython-314.pyc` | untracked (REVIEW-B.1 follow-up 3 — it blocked every prek commit in fresh worktrees; needed for this WP to commit at all) |
| `CHANGELOG.md` | one `## Unreleased` entry in prose voice |

```
d8506a1 docs(quality-scale): how the self-check works and how to flip a rule
849d6a9 build(ci): manual job running the real hassfest and pylint plugin
ccde84e build: per-module coverage gate, wired into the CI coverage job
d329fa8 test(quality-scale): gated self-check suite with synthetic-tree proofs
4750f57 test(quality-scale): AST helpers and rule-file reader
d0bdbe3 test(quality-scale): vendor the HA tier list, MDI names and rule ownership
5d28d46 build: untrack the compiled agent-file helper
41e09d3 feat(quality-scale): rule file in core's scaffold format
```

## 2. Verification (all run in the worktree, 2026-10-31)

| Command | Result |
|---|---|
| `uv sync --frozen` | pass (per the orchestrator, `--locked` still fails on main from `aioloxone`'s WIP dev group — untouched, no re-lock) |
| `uv run ruff check .` / `ruff format --check .` | pass, 18 files |
| `uv run mypy` | success, 18 source files (strict) |
| `uv run pytest` | **78 passed, 24 skipped**, coverage 100 % (33 statements; 4 modules complete) |
| `PYTHONPATH=~/github/aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q` | **floor row: 78 passed, 24 skipped, 1 warning** (the known preexisting venv warning) |
| `uv run python scripts/check_coverage.py` | exit 0; table + "per-module gate: gated off (test-coverage not done; WP-B.30 flips it)" |
| `uv run python scripts/build_strings.py --check` | up to date |
| `uv run prek run --all-files` | 15/16 hooks pass; `trailing-whitespace` fails only on `docs/rework/prompts/WP-A.1-repo-bootstrap.md` and `WP-B.15-button.md` — preexisting on main, owner-owned prompt files, left untouched (restored after the hook's dry run) |
| `pytest-ha2026.9`, `PyLoxone/.venv` (2026.8.1) | **skipped: below floor** (D2 floor is 2026.11.0) |
| Docker hassfest / HACS action | not run — Docker not running; CI-only jobs |

The 24 skips are exactly the gated checks; every skip reason names the
owning WP, e.g. `rule parallel-updates is todo, owned by WP-B.5`, plus the
informational todo listing, the docs heading check (`no docs-* rule is
done yet (owned by WP-C.9)`) and the coverage pointer
(`implemented in scripts/check_coverage.py (CI coverage job)`). The 4
passes today: rule-file completeness, ownership completeness,
`integration-owner` (manifest) and `brands` (PNG headers, no symlinks).

## 3. Non-vacuity evidence

End-to-end on the real tree (both restored afterwards):

1. `parallel-updates` flipped to `done` + scratch
   `custom_components/loxone_miniserver/light.py` without `PARALLEL_UPDATES`
   → `test_parallel_updates_every_platform` **failed** with
   `light.py: platform module without a module-level PARALLEL_UPDATES`.
2. `entity-category: todo` deleted from `quality_scale.yaml` →
   `test_rule_file_lists_all_rules` **failed** with
   `rule 'entity-category' is missing from quality_scale.yaml`.

Per-check, before any rule is done: `tests/quality_scale/test_selftest.py`
runs every check twice on synthetic trees — the defective tree (module
without `PARALLEL_UPDATES`, raise without `translation_key`, log before a
raise, `_attr_icon`, unknown `mdi:` icon, 255×255 PNG, missing
`data_description`, unpaired `async_set_unique_id`, `hass.data[DOMAIN]`,
missing `runtime_data` assignment, wrong entry annotation, entity without
has-entity-name/unique-id, placeholder mismatch, hard-coded `_attr_name`,
services registered in `async_setup_entry` and removed on unload,
SCAN_INTERVAL/update_interval outside the allowed modules, missing
`async_unload_platforms_or_raise`, own `ClientSession`, out-of-order docs
headings, done section with a TODO) and the clean tree. The coverage script
is proven by `test_check_coverage.py`: 94.96 % fails, 95.01 % passes,
95.00 % fails (at-or-below), `config_flow.py` 99 % fails only with its rule
done, empty report fails, `--report` never fails. All captured in commit
`d329fa8` and `ccde84e`.

## 4. Evidence

* hassfest skips `quality_scale.yaml` for custom integrations — [O] core
  code (`validate_iqs_file` early return, `script/hassfest/quality_scale.py`,
  via R7 §1); this suite exists because of it.
* `test-coverage` is **per module, above 95 %, not rounded** — [D] rule page
  (R7 §5.1); implemented as `percent <= 95.0` failing, unrounded.
* 54 rules (20/10/21/3) — [D] vendored `tiers.json` @ `50b5188`; **compared
  with core `script/hassfest/quality_scale.py::ALL_RULES` at dev
  `56d268c2a67efa2df4f053fa4eb89d3a0a165e99` (2026-10-31): identical, 54
  ids, no tier difference.**
* MDI list: `@mdi/svg` **7.4.47** `meta.json`, 7447 names (npm tarball,
  fetched 2026-10-31). `mdi:notifications` and `mdi:dashboard` (the fork's
  blanks, R7 §8.2 [O]) are correctly absent from the list and the check
  names them.
* Brand sizes 256²/512²/128–256/256–512 — [D] R7 §4 / brands README.

**Live-check entries added: none.** The package introduces no inferred
hardware semantics — every statement above is [D] or [O]; nothing needed an
`LC-B.2-<n>` helper.

## 5. Deviations, assumptions and owner notes

* **The CI coverage-gate heredoc (WP-B.1) was replaced by the script.** The
  heredoc enforced 100 % flow files and > 95 % modules on every push; the
  package's gate is status-conditional, so between flips the job prints
  instead of failing. One source of truth; flag it in the merge summary.
* Two checks beyond the package's table, taken from the `ha-quality-scale`
  skill's substitute list: `test_py_typed_in_aioloxone` (gated
  strict-typing — `aioloxone` already ships `py.typed`) and
  `test_session_injected` (gated inject-websession). Both skip today.
* `pyproject.toml`: mypy override `ignore_missing_imports` for `yaml`
  instead of adding `types-PyYAML` (dependency additions need owner
  approval; PyYAML itself ships with HA).
* Untracked `scripts/__pycache__/*.pyc` (REVIEW-B.1 follow-up 3) in its own
  commit: as a tracked file it was rewritten by every pytest run and
  prek's auto-stash then blocked every commit in a fresh worktree.
* Substitutes **not** built, with reasons: `test_docs_actions_complete`,
  `test_docs_options_complete`, `test_docs_setup_fields_complete`,
  `test_docs_supported_functions_generated` (inputs do not exist yet:
  `services.yaml`, registry-generated tables — arrive with WP-B.28/B.26/C.9;
  the heading/TODO floor is built and documented in docs/quality-scale.md);
  `tests-config-flow-unique-id`/`-error-recovery` (judgment checks in core,
  covered by WP-B.4's 100 % flow tests); the options-flow `data_description`
  walk via the manager (needs a loaded entry — WP-B.4's own tests plus the
  CI translations job cover it; documented).
* The `ha-quality-scale` skill's reference file says the vendored lists
  live at `tests/fixtures/quality_scale/`; the package specifies
  `tests/quality_scale/` and the package won. The skill text (agent files)
  needs a one-line catch-up — owner/agent-files workstream, not this WP.
* `appropriate-polling` (done by WP-B.29 per D20) must list its allowed
  modules in the rule `comment` as `*.py` names; the check reads them from
  there (regex `[A-Za-z0-9_/]+\.py`).

## 6. Notes for dependent packages

* **WP-B.3** (`runtime-data`, `test-before-setup`, `config-entry-unloading`,
  `log-when-unavailable`): the entry alias must be exactly
  `LoxoneConfigEntry` (check string-matches the annotation of `entry`/
  `config_entry` on every `async_setup_entry`/`async_unload_entry`/
  `async_migrate_entry`/diagnostics/options-flow function);
  `async_setup_entry` must assign `entry.runtime_data` and raise a
  `ConfigEntry*` error (package subclasses resolve via AST bases); no
  `_LOGGER.*` immediately before a raise in the same block; no
  `hass.data[DOMAIN]` including `.setdefault/.pop/.get`;
  `async_unload_entry` must call `async_unload_platforms_or_raise`.
* **WP-B.4** (`config-flow`, `config-flow-test-coverage`, `discovery`,
  `unique-config-entry`, `reconfiguration-flow`, `reauthentication-flow`):
  `config_flow.py` needs the user/dhcp/reauth/reconfigure steps; every
  `async_set_unique_id` needs an `_abort_if_unique_id_configured` in the
  same function; every shown form field needs `data` + `data_description`
  in `en.json` (the check drives the real flow manager for sources
  user/dhcp/reauth/reconfigure/integration_discovery — make the forms
  reachable from bare inits or expect the source to be skipped);
  flipping `config-flow-test-coverage` switches the 100 % enforcement on
  for `config_flow.py` (and later `options_flow.py` etc., each as soon as
  the file appears in `coverage.json`).
* **WP-B.5** (`parallel-updates`, `has-entity-name`, `entity-unique-id`,
  `common-modules`, `devices`, `entity-*`): every platform module needs
  `PARALLEL_UPDATES` (integers only not required, just defined); the base
  `LoxoneEntity` must set `_attr_has_entity_name = True` and
  `_attr_unique_id` (or a `unique_id` property) — subclasses inherit the
  proof via AST base resolution; `entity.py` must hold the base entity.
* **WP-B.29** (`diagnostics`, `repair-issues`, `appropriate-polling`):
  100 % for `diagnostics.py` starts with the flip; list allowed polling
  modules in the rule comment.
* **WP-B.30** (`test-coverage`, translations trio, `strict-typing`): the
  per-module gate bites on flip; exception/entity/icon translation checks
  compare against `translations/en.json` and the vendored MDI list;
  `aioloxone` already ships `py.typed`.
* **WP-C.9** (docs trio set): every template heading must exist in order
  (they do today) and each flipped rule's section must lose its `TODO`.
* Everyone: flip exactly one line per rule in `quality_scale.yaml`;
  `exempt` requires a `comment`; the suite runs in the fast prek subset, so
  an over-claim is caught at the committing WP's own commit.
