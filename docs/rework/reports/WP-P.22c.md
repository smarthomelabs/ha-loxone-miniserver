# WP-P.22c — port `tests/test_entry.py` to the core layout (core PR 1)

Branch `wp/P.22c-core-tests-init`, worktree `wt/P.22c/ha-loxone-miniserver`.

## What was built

- `tests_core/loxone_miniserver/test_init.py` — 10 tests (11 cases) ported
  from `tests/test_entry.py` for core PR 1, faking the Miniserver with
  `aioloxone.testing.FakeClient` patched at the integration's `_build_session`
  seam (`runtime_module()` in the package conftest resolves the *running*
  module: the exported one under a stub core, `…_core` under the local alias;
  patching the alias package itself would create a second module object and
  the patch would miss — the first local run proved it by dialling a real
  socket, `HASocketBlockedError`).
- `tests_core/loxone_miniserver/test_reauth.py` — the tests that need
  `async_step_reauth` to exist: the runtime close-4003 test, and since the
  P.22c2 fix round the setup-auth reauth test too (review M1; the P.22a
  blocker-1 rule: never ship a test to a PR whose cut cannot run it; PR 1's
  export cuts the reauth step), listed on the PR 3 row of
  `docs/core/export-map.yaml`. Against the PR 1 export the flow cannot start
  and teardown raises `UnknownStep`.
- `tests_core/loxone_miniserver/conftest.py` — `runtime_module()`,
  `SessionSeam` + `fake_session` (queue of `FakeClient`s standing in for
  `_build_session`), `synthetic_entry()`, `setup_entry()`, and the shared
  `reauth_flows()` / `wait_until()` helpers.
- `tests_core/conftest.py` — the `…loxone_miniserver.exceptions` alias (a
  second module object would make `pytest.raises(UnknownEntryVersionError)`
  miss).
- `docs/core/export-map.yaml` — PR 1 `tests:` gains `test_init.py`; PR 3
  `tests:` gains `test_reauth.py`; the rows that `test_init.py` does **not**
  exercise are unclaimed (below).

## Rule → test → perturbation

Each perturbation was applied to a copy of the repo at `/tmp/p22c-perturb`
(venv + `../aioloxone` symlinked), the ported file run against it, then
reverted. Outputs are verbatim `pytest -q` tails.

| Rule (row) | Ported test(s) | Perturbation → result | Verdict |
|---|---|---|---|
| runtime-data (PR 1) | `two_entries_are_isolated`, `unload_closes_the_session_and_keeps_the_token`, (+ the other `runtime_data` readers) | `_core/__init__.py` `entry.runtime_data = runtime` → `hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime` → `5 failed, 6 passed` | claimed |
| test-before-setup (PR 1) | `unreachable_miniserver_retries_quietly` | `_LOGGER.warning("dialling failed")` before `raise CannotConnectError from err` → `1 failed` (that test) | claimed |
| config-entry-unloading (PR 1) | `start_updates_failure_unloads_the_platforms_and_retries`, `unload_closes_the_session_and_keeps_the_token` | failure-path `if forwarded:` → `if False:` → `1 failed, 1 error`; and `async_unload_platforms_or_raise(...)` → `pass` → `1 failed, 1 error` (the unload test's orphan-state assertion; note removing only `session.close()` is *not* caught — `entry.async_on_unload(session.close)` masks it, and `async_unload_entry → return None` is likewise not caught) | claimed |
| exception-translations (PR 1) | `migrate_refuses_an_unknown_version_with_a_translated_reason` | raise-site `translation_key="unknown_entry_version"` drifted → `1 failed` | claimed |
| log-when-unavailable (PR 1) | — | `entry.py` both `_LOGGER.info(` → `_LOGGER.debug(` → `11 passed` | **unclaimed** ("Not claimed yet (P.22c rule audit)" comment; the connection-loss log line is asserted by the custom suite's availability tests, not by anything PR 1 ships) |
| devices (PR 1) | — | `hub_device_info` identifiers line dropped / fixed `"miniserver"` / `sw_version` dropped (three variants) → `11 passed` each. The isolation test's `hub_device_id` inequality rides on the per-serial MAC `connections`, not the identifiers | **unclaimed** (same comment) |
| dynamic-devices, stale-devices (PR 24) | — | `dynamic.py async_watch_structure` → early `return`; `stale.py async_remove_config_entry_device` → early `return True` → `11 passed` each | **unclaimed** (PR 24 row comment) |

The export map now states exactly this: PR 1 keeps `runtime-data`,
`test-before-setup`, `config-entry-unloading` and the `exception-translations`
half it can back, and carries dated "Not claimed yet" comments for the rest.
`exception-translations` stays claimed in the map, but the claim names
`test_switch.py`, which PR 1 does not export, so the exporter renders it
`todo` (with a warning) in every export until `test_switch.py` is ported —
the same render as at base (P.22c2, review minor 4).

## Source tests not ported, with reasons

`tests/test_entry.py` has 28 tests; 10 functions (11 cases) ported to
`test_init.py`, 1 to `test_reauth.py` (P.22c2 added a second, setup-auth test
to that file; the split counts source tests), 17 stay custom-only:

- `test_token_is_persisted_without_a_reload`, `test_reload_reuses_the_stored_token`,
  `test_unreadable_stored_token_falls_back_to_the_password`,
  `test_token_change_drops_optional_keys_the_new_token_omits` — the
  in-memory `FakeClient` never issues a token (`token` is always `None`);
  token persistence needs the wire fake's login answers.
- `test_removing_the_entry_revokes_the_token`, `test_removal_proceeds_when_the_miniserver_is_gone`,
  `test_removing_an_entry_without_a_token_contacts_nothing`,
  `test_token_revoke_on_removal_is_bounded_by_its_timeout` — no token to
  revoke; the kill-token walk is wire-level.
- `test_setup_time_transient_401_with_a_stored_token_does_not_start_reauth`,
  `test_setup_401s_cross_the_line_across_retries_and_reauth_once`,
  `test_successful_setup_after_401s_resets_the_window`,
  `test_removing_the_entry_drops_its_401_ledger`,
  `test_brief_runtime_401_reconnects_quietly_without_reauth` — the fake runs
  no login commands, so the 401 ledger (`hass.data[AUTH_FAILURES]`, an
  integration internal) never fills.
- `test_firmware_below_the_floor_is_an_error_not_a_reauth`,
  `test_firmware_at_the_floor_loads` — the floor check lives inside the
  library's `probe()`, which the patched `_build_session` seam bypasses.
- `test_session_is_built_on_the_shared_websession_with_the_entry_tls_choice` —
  constructor-argument introspection of `_build_session`; an internals test,
  not one of PR 1's rules.
- `test_structure_change_refreshes_the_runtime_structure` — needs the wire
  fake's `CHANGE_LAST_MODIFIED`/`MODIFICATIONS_UUID` push rows; belongs with
  the dynamic-devices evidence (PR 24), not this row.

## Divergences inside the ported tests

- Wrong password: `Fault.HTTP_STATUS code=401` stands in for the wire suite's
  stored wrong password (same `invalid_auth` mapping).
- `Fault.CLOSE_4003/4006` stand in for the wire `LL_CODE_503` answers.
- `test_start_updates_failure…`: a `_RefusesStreamArming(FakeClient)` subclass
  raising `LoxoneConnectionError` in `start_updates` stands in for the
  503-on-`enablebinstatusupdate` injection; the restored-orphan entity state
  replaces the probe platform-setup counter.
- `test_unload…`: whole-`entry.data` compare replaces the stored-token
  compare; leftover-task names + `orphan` `STATE_UNAVAILABLE`/`ATTR_RESTORED`
  replace the closed socket; `reauth_flows(hass, entry) == []` kept.
- `test_user_blocked…` (now `test_reauth.py`): `stats.reconnects == 0` and
  `runtime.connected is False` replace the dispatcher flips and task-ending
  watch (the fake keeps `run()` alive after a fatal row).
- `test_home_assistant_stop…`: the session task being gone after stop replaces
  the wire close (the in-memory `run()` waits for the unload).
- The reauth-flow assertions of `test_wrong_password…` and
  `test_fatal_auth…` are absent from PR 1's file; since the P.22c2 fix round
  they live in `test_reauth.py::test_setup_auth_failure_starts_reauth`
  (parametrized `http-401` / `close-4003` / `close-4006`, review M1), on
  PR 3, because PR 1's export cuts `async_step_reauth` out of
  `config_flow.py`.

## Export proofs

`uv run --frozen python scripts/export_core.py --pr 1` lists
`tests/components/loxone_miniserver/test_init.py` (and not
`test_reauth.py`); `--pr 3` adds `test_reauth.py`. Stub-core runs (P.22a2
recipe; `translations/en.json` generated from the exported `strings.json`
because core CI runs `script.translations develop` and the raw export has no
translations directory — the migrate test reads `async_get_translations`):

```text
$ export --pr 1 → 30 passed          # test_config_flow + test_init against the PR 1 cut
$ export --pr 3 → 32 passed          # + test_dhcp, test_reauth (reauth step present)
```

The first PR 1 run was `5 failed` — exactly the reauth-flow assertions
(`assert 0 == 1` ×4 + `UnknownStep` teardown) and the missing-translation
harness gap — which produced the `test_reauth.py` move and the harness fix.

## Gates (all on the worktree, `--frozen`, `-p no:cacheprovider`)

```text
$ uv run --frozen pytest -q tests_core
32 passed, 5 warnings in 2.37s
$ uv run --frozen pytest -q tests/test_entry.py
32 passed, 5 warnings in 19.12s
$ uv run --frozen pytest -q tests/test_export_core.py tests/meta
141 passed, 5 warnings in 24.05s
$ uv run --frozen pytest   (full suite)
2431 passed, 7 skipped, 7 warnings in 458.98s (0:07:38)
472 snapshots passed.
$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 71 modules.
$ uv run --frozen mypy
Success: no issues found in 231 source files
$ uv run --frozen ruff check
All checks passed!
$ uv run --frozen ruff format --check
301 files already formatted
$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay
```

## Non-vacuity proof

The table above *is* the proof: each claimed rule's test was watched to fail
under a targeted defect in the code it claims (P1/P2/P3/P3d/P6 outputs pasted),
and the two rules whose defects the file does not catch were pulled from the
export map instead of being left falsely claimed.

## Notes for the reviewer

- No protected paths touched; `CHANGELOG.md` `## Unreleased` untouched is
  deliberate: this WP adds tests + an export-map honesty fix only, and the
  changelog entry belongs to the PR that ships the test set (P.24/P.25 text).
- `tests_core/` files are not generated, so `build_custom.py --check` is
  unaffected by them.

WP P.22c STATUS: DONE | head 50a39d0 | report docs/rework/reports/WP-P.22c.md | 11 entry-lifecycle tests ported to tests_core (test_init.py on PR 1, test_reauth.py on PR 3), six-rule audit done with perturbations: four claimed, log-when-unavailable/devices/dynamic/stale unclaimed in export-map.yaml, all gates green.
