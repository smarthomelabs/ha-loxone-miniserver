# WP-P.22e — 100 % flow coverage for the core PR 1 export; claim config-flow

Branch `wp/P.22e-pr1-flow-coverage`, worktree `wt/P.22e/ha-loxone-miniserver`,
on main `e2453c5`.

## What was built

- `tests_core/loxone_miniserver/test_config_flow.py` — six tests (commit
  `6d30b74` five, commit `e28b755` one) driving the three flow-class hooks the
  PR 1 export keeps, through Home Assistant's **public** routes only:
  - `entry.supports_options` (False/True) covers
    `async_supports_options_flow`;
  - `hass.config_entries.options.async_init(entry.entry_id)` covers
    `async_get_options_flow` both ways — `UnknownHandler` with no factory, and
    a real flow built and run (`async_abort(reason="synthetic")`) with one —
    the second test is what closed the last uncovered line (`return factory()`);
  - `entry.supported_subentry_types` covers
    `async_get_supported_subentry_types` with an unloaded entry (`{}`, true in
    both layouts) and with a feature-supplied type (reconfigure-aware dict).
  The features seam (`features.options_flow` / `features.subentry_types`) is
  patched per test through `FeatureHooks`, so the registered-side assertions
  read the same in the custom build (takeover subclass registers the features)
  and in the export (PR 1 cuts `options_flow.py`/`subentry_flow.py`);
  `ensure_handler_registered()` imports the flow module and then pins that
  `config_entries.HANDLERS` really holds our flow class, so the property
  assertions cannot pass vacuously on an empty registry (as written in this
  run's first round the import came after the read, which only worked when an
  earlier test had imported the flow — fixed in P.22e2 below). Synthetic flow
  classes are invented (rule 2); no hardware semantics enter.
- `docs/core/export-map.yaml` — `members_from: config_flow.py:` gains
  `_without_token: 3` (commit `e28b755`): the token-stripping helper's only
  callers (`async_step_reauth*`, `async_step_reconfigure`) already ride PR 3,
  so PR 1 cuts the helper too and its `TOKEN_DATA_KEYS` import prunes itself.
  `tests/test_export_core.py::test_real_token_helper_rides_the_reauth_pull_request`
  pins both sides of the schedule (PR 1 export: neither name; PR 3 export:
  both).
- `docs/core/export-map.yaml` — PR 1 `quality_scale:` replaces the "Not
  claimed yet (P.22a review major 2)" comment with
  `config-flow: {status: done, files: [config_flow.py], tests: [test_config_flow.py]}`
  and `config-flow-test-coverage: {status: done, tests: [test_config_flow.py]}`;
  `tests/test_export_core.py::test_real_pr1_claims_only_what_it_can_back`
  flips to expect `done` for both and still `not export.ready` (commit
  `678b35e`). `CHANGELOG.md` `## Unreleased` gains the WP P.22e entry.

## Proofs (stub core trees, P.22a2 recipe)

Trees: `homeassistant/components` + `script/hassfest` dirs, exported component
appended to `homeassistant.components.__path__` via `-p` plugin, run from the
tree cwd so no `custom_components` loads. `translations/en.json` = the
exported `strings.json` verbatim (core CI runs `script.translations develop`;
WP-P.22c harness note; the raw export ships no translations dir and
`test_init.py`'s migrate test reads `async_get_translations`). Coverage via
`coverage run --branch --source=<component dir>` + `--no-cov` for pytest-cov
(the copied pyproject's addopts would otherwise trace
`custom_components/...` and clash with the outer tracer).

1. **PR 1 export at 100 %.** `uv run --frozen python scripts/export_core.py
   --pr 1 --dest /tmp/p22e-core`; the `cut:` line now lists
   `_without_token` and `import TOKEN_DATA_KEYS`:

   ```text
   cut: config_flow.py: DHCP_PROBE_PORT, __init__, _host_updates, _without_token, async_step_dhcp, async_step_discovery_confirm, async_step_reauth, async_step_reauth_confirm, async_step_reconfigure, ... import TOKEN_DATA_KEYS, ...
   STUB config_flow.__file__: /tmp/p22e-core/homeassistant/components/loxone_miniserver/config_flow.py
   STUB custom_components loaded: False
   43 passed, 5 warnings in 0.70s
   homeassistant/components/loxone_miniserver/config_flow.py  132  0  22  0  100%
   ```

2. **PR 3 export green.** `--pr 3 --dest /tmp/p22e-core3`: `test_reauth.py`
   exported, `grep -c "_without_token" config_flow.py` = 3, and

   ```text
   48 passed, 5 warnings in 0.68s
   ```

3. **Non-vacuity.** Dropping tests one at a time from the export's
   `test_config_flow.py` and rerunning coverage of the exported flow:

   ```text
   baseline:                                     43 passed   132 stmts  0 miss  22 branch  0 part  100%
   without test_an_options_flow_factory_builds_the_flow:        42 passed  ...  1 miss  ...  1 part  99%
   without test_no_options_flow_factory_raises_unknown_handler: 42 passed  ...  1 miss  ...  1 part  99%
   without both:                             41 passed   132 stmts  4 miss (166-169)  96%
   ```

   (the four `supports_options` / `supported_subentry_types` tests keep 100 %
   coverage when dropped one at a time — their hook bodies are straight-line
   single expressions already executed by the two factory tests; their
   non-vacuity is behavioural: they fail when the hook returns the wrong
   value, which the coverage number alone cannot see.) The brief's check —
   delete one hook test, coverage falls below 100 % — passes: each of the two
   `async_get_options_flow` tests alone takes the export to 99 %.

4. **List-only warning.** After the claims,
   `uv run --frozen python scripts/export_core.py --pr 1 --dest /tmp/p22e-exp1`:

   ```text
   warning: quality_scale: tier bronze declared but these rules are todo (hassfest rejects that): brands, dependency-transparency
   submission: NOT READY - 2 rules of the declared tier are not met
   ```

   — only `brands` (forced todo while `brands_merged: false`) and
   `dependency-transparency` (owner decision) remain, as intended.

## Gates (all on the worktree, `--frozen`, `-p no:cacheprovider`)

```text
$ uv run --frozen pytest -q tests_core
48 passed, 5 warnings in 2.94s
$ uv run --frozen pytest -q tests/test_export_core.py tests/meta
142 passed, 5 warnings in 25.73s
$ uv run --frozen pytest -q tests/config_flow
62 passed, 5 warnings in 7.45s
$ uv run --frozen pytest   (full suite)
2432 passed, 7 skipped, 7 warnings in 466.48s (0:07:46)
472 snapshots passed.
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 71 modules.
$ uv run --frozen mypy
Success: no issues found in 232 source files
$ uv run --frozen ruff check . ; uv run --frozen ruff format --check .
All checks passed!
302 files already formatted
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
```

Every commit ran the prek hooks (ruff, mypy --strict, gitleaks,
protected-files, commit-trailers, fast pytest subset) green. No protected
paths touched; no owner patch needed; no live check needed (no hardware
semantics enter — the synthetic flow classes are invented and marked as such).

## Notes

- A stub-tree run with `--cov=<dotted module>` breaks the export's tests
  (pytest-cov imports the module before `hass` exists and HA's loader then
  waits on a cached `Integration` as a future — `'Integration' object has no
  attribute 'add_done_callback'`, 37 failed). The outer-`coverage run` +
  `--no-cov` recipe above is clean; a PR 1 tree exported **before** this WP
  fails identically, so it is a harness artefact, not a product one.
- `docs/integration.md` untouched: nothing user-visible changed.

## Questions for the owner

- None blocking. If PR 3's export proof (proof 2, 48 passed) should also be a
  permanent test rather than a report proof, that is the same stub-core
  machinery core CI does not have; the exporter-level pin
  (`test_real_token_helper_rides_the_reauth_pull_request`) is in the suite.

WP P.22e STATUS: DONE | head 678b35e (+this report commit) | report docs/rework/reports/WP-P.22e.md | exported PR 1 config_flow.py at 100% line+branch (43 passed, non-vacuity 99% per hook test), _without_token scheduled to PR 3, config-flow + config-flow-test-coverage claimed done, bronze-todo only brands + dependency-transparency, all gates green. (Superseded below by P.22e2.)


## P.22e2 (fix round)

Review: `P.0/reports/P.22e-review.md` (FIX FIRST). One commit per finding;
`pyproject.toml` and every other protected path untouched.

### M1 — four hook tests depended on test order in the core layout (commit `1c062ba`)

`ensure_handler_registered()` read `config_entries.HANDLERS` before importing
the flow module, so in the core export a lone test or a `-k` selection failed
on the empty registry (4 of 6). Fix: import first, then read and assert.

Proof (fresh PR 1 stub-core export at head, P.22a2 recipe — empty
`homeassistant/components` + `script/hassfest` dirs, exported component
appended to `homeassistant.components.__path__` by a `/tmp` conftest, run from
the tree cwd, `translations/en.json` = exported `strings.json`):

```text
test_no_options_flow_means_the_entry_offers_no_options -> 1 passed
test_an_options_flow_from_a_feature_is_offered -> 1 passed
test_no_options_flow_factory_raises_unknown_handler -> 1 passed
test_an_options_flow_factory_builds_the_flow -> 1 passed
test_an_unloaded_entry_offers_no_subentry_types -> 1 passed
test_a_subentry_type_from_a_feature_is_offered -> 1 passed
$ pytest <file> -k "options or subentry"   -> 6 passed, 19 deselected
```

Reverting the one-line order in a copy of the export reproduces the review's
result (`-k` group: 2 failed, 4 passed), so the fix is what makes them pass.

### M2 — the coverage claim carried done into PRs 2-29 (commit `2399dc1`)

Rows 2 and 3 of `docs/core/export-map.yaml` now override
`config-flow-test-coverage` to `todo` with a comment (DHCP for PR 2, reauth
and reconfigure for PR 3; their flow tests are not ported, so the exported
`config_flow.py` measures 91 % / 81 % there); the row-3 override carries to
PRs 4-29 since claims are cumulative. The new test
`test_coverage_claim_is_overridden_until_the_flow_tests_arrive` in
`tests/test_export_core.py` pins PR 1 `done` and PRs 2, 3 and 10 `todo`
through `exporter.build_export`. One CHANGELOG line added to the P.22e entry.

### Minors

1. `0771119`: `test_an_options_flow_from_a_feature_is_offered` passes
   `SyntheticOptionsFlow`, not `SyntheticSubentryFlow`, as the options factory.
2. `888b182`: the PR 1 `config-flow-test-coverage` claim names
   `files: [config_flow.py]`.
3. This section; the sentence above about `ensure_handler_registered()` is
   corrected.
4. (exported `config_flow.py` ruff `F401`/`I001` under default rules) —
   pre-existing at base, left as the review said.

### Gates (P.22e2, all `--frozen`, `-p no:cacheprovider`)

```text
$ uv run --frozen pytest -q tests_core                     48 passed
$ uv run --frozen pytest -q tests/test_export_core.py      113 passed
$ uv run --frozen pytest -q tests/config_flow              62 passed
$ uv run --frozen pytest (full)                            2433 passed, 7 skipped; 472 snapshots
$ uv run --frozen python scripts/check_coverage.py         Coverage gate passed for 71 modules.
$ uv run --frozen mypy                                     Success: no issues found in 232 source files
$ uv run --frozen ruff check .                             All checks passed!
$ uv run --frozen ruff format --check .                    302 files already formatted
$ uv run --frozen python scripts/build_custom.py --check   custom_components/loxone_miniserver is current
```

PR 1 stub export re-run at head with coverage (outer `coverage run --branch
--source=<component dir>` + `--no-cov`, the Notes recipe): 43 passed,
`homeassistant/components/loxone_miniserver/config_flow.py 132 0 22 0 100%`.
