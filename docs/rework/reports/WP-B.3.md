# WP-B.3 report: entry.py, typed runtime_data, hub device, availability, test harness

Branch `wp/B.3-entry-runtime-harness` off `main` `ca0e697`, worktree
`~/github/wt/B.3/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.3/aioloxone` at library `main` `251bbee` (step 0 green before and
after the work). Not pushed, not merged.

The package was started by an earlier run that was interrupted before it
committed anything. This run reviewed that work against the deliverables, kept
it, fixed the lint and type findings, flipped the quality-scale rules, wrote the
documentation and this report, and recorded the non-vacuity proofs.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/entry.py` | new: `async_setup_entry`, `async_unload_entry`, `async_migrate_entry` and `async_remove_entry`, all returning `None`; the `foundation.md` §3 order; error mapping; the session-event handler |
| `custom_components/loxone_miniserver/runtime.py` | new: `LoxoneRuntime` dataclass, `type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]`, `signal_connection(entry_id)` (the dispatcher was chosen over a listener list; reason in the module docstring) |
| `custom_components/loxone_miniserver/devices.py` | new: `hub_device_info`, `hub_model`, `miniserver_url`, `PLAIN_MODEL` |
| `custom_components/loxone_miniserver/takeover/__init__.py` | new: no-op `async_adopt_if_needed` ("filled by WP-C.3") |
| `custom_components/loxone_miniserver/dynamic.py` | new: no-op `async_watch_structure` and `async_handle_structure_changed` ("filled by WP-B.25") |
| `custom_components/loxone_miniserver/__init__.py` | thin: re-exports the entry functions; `async_setup` stays for WP-B.28 |
| `custom_components/loxone_miniserver/const.py` | every `entry.data` key as a constant (incl. `CONF_SSL`, `CONF_VERIFY_SSL` and the `TokenData.to_mapping()` keys), entry version constants |
| `custom_components/loxone_miniserver/exceptions.py` | translated `CannotConnectError`, `AuthFailedError`, `FirmwareUnsupportedError`, `UnknownEntryVersionError`; `NotImplementedYet` removed |
| `custom_components/loxone_miniserver/config_flow.py` | placeholder `reauth` / `reauth_confirm` step (deviation 2) |
| `strings/en/exceptions.json`, `strings/en/config.json`, generated `strings.json`, `translations/en.json` | the six exception keys; `not_implemented` exception removed; `reauth_confirm` text |
| `custom_components/loxone_miniserver/quality_scale.yaml`, `tests/quality_scale/ownership.json` | six rules flipped to `done`; evidence ids for the two without a gated check |
| `tests/conftest.py` | the harness fixtures (section 6) |
| `tests/helpers.py` | Home Assistant-side waits and a probe platform; no fake, no fault helper |
| `tests/fixtures/LoxAPP3.json`, `tests/fixtures/controls/B.3.json` | synthetic fixture house, serial `504F94000001`, `storage-layout.md` §5 uuid family; now frozen |
| `tests/test_entry.py`, `tests/test_runtime.py` | 31 test functions (37 cases with parameters) |
| `tests/test_bootstrap.py` | the two WP-B.1 skeleton tests (entry parks in retry, trivial unload) removed |
| `docs/development.md` | new "Test harness" section; the stale `fake_miniserver` example replaced |
| `CHANGELOG.md` | `## Unreleased` entry |

Commits (`git log --oneline main..`):

```
208b10d docs(report): WP-B.3 report
d1e577a docs(changelog): the Miniserver connects and appears as a device
1946354 docs(harness): document the test harness and the WP-B.3 changelog entry
64a93fe chore(quality): flip the six WP-B.3 rules to done
0b4add5 test(harness): real-hass entry and runtime suites on the library's Miniserver harness
aafa7d4 feat(entry): connect through aioloxone with typed runtime data and the hub device
```

No commit carries an AI attribution trailer or a `Signed-off-by`. No protected
file was touched, so there is no owner patch under
`docs/provenance/proposed-patches/` from this package.

## 2. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` (start and end) | OK, `251bbee` == library `main` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **192 passed, 18 skipped** (the skips are the quality-scale checks of rules other WPs own) |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 36 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py --report` | pass: every module 100 % except `entry.py` 99.43 % (one partial branch, `170->exit`) |
| `uv run --frozen prek run --all-files` | all hooks pass |
| HA matrix, local: `uv` toolchain, Home Assistant 2026.11.0 + `pytest-homeassistant` 2026.11.0 | 192 passed, 18 skipped |
| HA matrix, local: `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611` (2026.11.0, nothing installed) | 192 passed, 18 skipped |
| `pytest-ha2026.11b` (2026.11.0b0, phcc runner) | not applicable: it has no `pytest_homeassistant` module (the I.2 switch-over retired that runner) |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| `docker run … hassfest` | not run: Docker is not running on this machine; CI is out of budget until 1 December |

## 3. Non-vacuity evidence

Each proof was run with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh`
on the committed tree. Each defect patch made its test fail, and the clean tree
passed again. They are also recorded in the body of `1946354`.

| # | Defect reintroduced | Test that failed |
|---|---|---|
| 1 | `start_updates()` before `async_forward_entry_setups` | `test_runtime.py::test_no_value_reaches_a_platform_before_it_is_set_up` |
| 2 | `_LOGGER.warning` before the `ConfigEntryNotReady` raise | `test_entry.py::test_unreachable_miniserver_retries_quietly` |
| 3 | connection loss logged at warning | `test_runtime.py::test_connection_loss_and_recovery_flip_availability_and_log_once_each` |
| 4 | `async_schedule_reload` on `TokenChanged` | `test_entry.py::test_token_is_persisted_without_a_reload` |
| 5 | `kill_token()` in `async_unload_entry` | `test_entry.py::test_unload_closes_the_session_and_keeps_the_token` |
| 6 | no `kill_token()` in `async_remove_entry` | `test_entry.py::test_removing_the_entry_revokes_the_token` |
| 7 | a MAC connection on the hub | `test_runtime.py::test_hub_device_fields` |
| 8 | runtime `AuthRequired` without `async_start_reauth` | `test_entry.py::test_user_blocked_at_runtime_starts_reauth_without_a_reconnect_storm` |
| 9 | `firmware-below-floor` mapped to `ConfigEntryNotReady` | `test_entry.py::test_firmware_below_the_floor_is_an_error_not_a_reauth` |
| 10 | no plain `Miniserver` model fallback | `test_runtime.py::test_hub_model_maps_unknown_to_the_plain_label` |
| 11 | no major-version check in `async_migrate_entry` | `test_entry.py::test_migrate_refuses_an_unknown_version_with_a_translated_reason` |

Proofs 1 to 4 are the four the prompt requires.

## 4. Evidence and live checks

- The setup order, the `start_updates()` gate and the absence of an HTTP-only
  step follow library `transport.md` §3.2/§3.7 and `foundation.md` §3 [D].
- Serial and firmware come from the probe (`snr`, `version`), never from
  `msInfo` (`foundation.md` §1.2, library `transport.md` §2) [D].
- The hub has no `connections` (owner decision O1).
- The kill policy follows library `auth.md` §4.8 and owner decision D7.
- The transient 401 grace window belongs to the library (`transport.md` §7.5,
  owner ruling in `contract-pending.md`). The integration only reacts to
  `AuthRequired` / `ConnectionChanged(AUTH_REQUIRED)`.
- `hub_model` uses the library's `MiniserverType` table; whether the app shows
  the same labels stays the library's `LC-R.5a-11`.
- **No live-check entry was added**, as the prompt specifies.

## 5. Deviations, decisions and items for the owner

1. **`loxone_harness` builds on `run_harness`, not on the `miniserver_harness`
   fixture.** The prompt asks for `loxone_harness` to request the kit's
   `miniserver_harness`. That fixture always runs `harness.setup()`, so the
   kit's own client would log in next to the integration's session. That adds
   a second connection, token and `enablebinstatusupdate` to `harness.sent`
   and to `fake.connections_opened`. It would also break the tests that count
   connection attempts, the reconnect-storm test and the token test. The
   fixture therefore enters the kit's own `run_harness(client_session=…,
   config=…)` and leaves `harness.session` unconnected. No kit fixture name is
   redefined, and teardown stays the kit's.
   **Library gap:** `miniserver_harness` has no way to leave the client
   unconnected. A proposed signature is either a `miniserver_harness_setup:
   bool` fixture that the consumer overrides (default `True`), or
   `run_harness(..., connect=False)` documented as the consumer path in
   `testing.md` §8.4. No library issue was opened, because hard rule 10
   forbids it; the owner files it.
2. **Placeholder reauth step in `config_flow.py`** (WP-B.4 territory). Home
   Assistant can only start the reauth flow that `ConfigEntryAuthFailed` and
   `entry.async_start_reauth` request when the handler defines
   `async_step_reauth`. Without the step, the reauth tests cannot see a flow
   in progress. The placeholder shows a `reauth_confirm` form (explicit
   `step_id`) and aborts with `not_implemented` on submit. WP-B.4 replaces it.
3. **No local firmware floor.** The prompt asks for a local 10.2 pre-connect
   gate until CG-F12-6 corrects the library constant. On `251bbee`,
   `MINIMUM_SUPPORTED_FIRMWARE` is already `(10, 2, 0)`, and `connect()` raises
   `LoxoneUnsupportedError("firmware-below-floor")` from the probe before the
   socket opens. The integration therefore keeps no floor of its own. It maps
   that reason to the translated `ConfigEntryError` `firmware_unsupported`,
   which leaves the entry in `SETUP_ERROR` with no reauth. A test also covers
   firmware exactly at the floor. Raising the **repair issue** for this case
   belongs to WP-B.29.
4. **No `snapshot()` seeding fallback.** CG-F12-1 (`connect()` /
   `start_updates()` split) is in the pin, so the two-phase order is used
   directly.
5. **Library constructor names differ from the contract wording.** The
   session is `aioloxone.transport.MiniserverClient(http, url, user=,
   password=, ssl=, token=)`. The token goes in as a `TokenData`, not as a
   `token_store`. `ssl=None` on a TLS entry lets the connector of
   `async_get_clientsession(verify_ssl=…)` decide verification, so no SSL
   context is built. *(Corrected in round 2.)* The constructor **does** take
   `structure_store: StructureStore | None` (CG-F12-7 / CG-G10-3, documented in
   `contract.md`), and the live re-read path (`modifications` → cache gate →
   download, apply, then `StructureChanged`, `transport.md` §7.7) is in the
   pin too. B.3 passes no store, because persisting the structure belongs to
   B.25.
6. **`async_remove_entry` connects a short-lived session** with the stored
   token to send `kill_token()`, because the unload has already closed the
   entry's session. The connection is bounded by 30 s, best-effort, and logged
   at debug only.
7. `pyproject.toml` is protected, so the test-only lint findings (PLR0913 on
   fixture-heavy tests, ASYNC110 in the polling `wait_until`) are silenced with
   reasoned `noqa` comments rather than with new per-file ignores.

Nothing is BLOCKED.

**Owner live-check steps:** none required by this package. An optional smoke
test after WP-B.4 lands: on a non-production Home Assistant, add the
integration against the Miniserver. Then confirm that the hub device shows
the name, model, firmware and serial and lists no MAC or IP. Reload once and
confirm the entry reconnects without a new login prompt, which shows the token
was kept.

## 6. Notes for dependent packages

**Library API used** (B.4/B.5 can rely on these at `251bbee`):

- `aioloxone`: `AuthRequired`, `ConnectionChanged`, `ConnectionState`,
  `StructureChanged`, `TokenChanged`, `TokenData` (`from_mapping`,
  `to_mapping`), `SessionEvent`, `StateValue`, `Command`, and the errors
  `LoxoneError`, `LoxoneAuthError`, `LoxoneUserBlockedError`,
  `LoxoneUserDisabledError` and `LoxoneUnsupportedError` (`.reason`).
- `aioloxone.transport`: `MiniserverClient`, with `connect`,
  `start_updates`, `run`, `close`, `kill_token`, `subscribe`,
  `subscribe_events`, `subscribe_connection`, `command`, `snapshot`, `probe`,
  `structure`, `token` and `state`. Also `ApiKeyInfo` (`.serial`,
  `.version`).
- `aioloxone.structure`: `Structure.ms_info` (`.generation`, `.ms_name`),
  `MiniserverType`, `software_version_string`.
- `aioloxone.testing`: `run_harness`, `MiniserverHarness` (`fake`, `push`,
  `push_text`, `sent`, `inject`, `clear_faults`), `Fault`,
  `FakeMiniserverConfig`, and the `client_session` fixture.

**Harness fixtures** (documented in `docs/development.md`, "Test harness"):
`loxapp3`, `loxapp3_with`, `loxone_fake_config_factory`, `loxone_fake_config`,
`loxone_harness`, `loxone_harness_factory`, `loxone_entry_factory`,
`mock_config_entry`, `setup_integration(hass, entry, *, platforms=None)`.
`tests/helpers.py` adds `wait_for_connection`, `wait_until` and
`install_probe_platform`.

**Quality-scale rules flipped to `done`:** `runtime-data`, `test-before-setup`,
`config-entry-unloading`, `log-when-unavailable`, `async-dependency`,
`inject-websession`.

**Availability:** an entity connects to `signal_connection(entry.entry_id)`
with `self.async_on_remove(async_dispatcher_connect(...))` and reads
`runtime.connected`. The runtime has no listener list.

**WP-B.5:** store the platform's `async_add_entities` in
`runtime.add_entities[Platform.X]`, and link control devices to the hub with
`via_device_id=runtime.hub_device_id`.

**WP-B.29:** turn the `firmware_unsupported` setup error into a repair issue
with `config_entry_id=`. `async_remove_entry` deliberately does no issue
cleanup.

## Round 2 (review `B.3-review.md`, verdict CHANGES)

The review found one correctness item and four weak tests. It also found one
error in this report, and four follow-ups.

### Commits

```
8c184b3 test(entry): pin the review B.3 findings 1-5
d5abeb0 fix(entry): replace the token keys as a set on TokenChanged
065242a test(entry): the runtime 401 test proves the 401s were sent
<this>  docs(report): WP-B.3 round 2
```

### Findings

| # | Status | What changed |
|---|---|---|
| 1 setup-time 401 | **open, deferred to round 3** (owner ruling) | The owner ruled that the **library** extends the transient-401 grace window to `connect()` when a stored token exists, through an injectable failure-history object that the integration keeps across setup retries. A library agent is implementing it. The setup error mapping is unchanged, and the integration builds no window of its own (R9 §6.4). The new test `test_setup_time_transient_401_with_a_stored_token_does_not_start_reauth` is a **strict xfail** named for the ruling. It sets up once, so a token is stored, and unloads. The fake then refuses one whole setup pass with 401 (`LlCode401(count=3)`: the token login, its retry and the password fallback; `count=1` and `count=2` are already absorbed by the library's password fallback, measured). Today that pass lands in `SETUP_ERROR` with a reauth flow open, so the xfail holds. **B.3 round 3 wires the library's mechanism** (keep the failure history on the entry across retries) and removes the xfail marker; strict mode turns an early pass into a failure. |
| 2 post-forward failure | fixed | The probe platform counts its setups. The test asserts 1 setup after the failed pass, 2 after the retry, and no `ERROR` record during the retry. |
| 3 serial source | fixed | New test `test_hub_serial_comes_from_the_probe_not_from_msinfo`. The fake forces `msInfo.serialNr` to its `serial`, so `fake.add_handler("jdev/cfg/apiKey", …)` answers a different `snr` (`504F940000FF`, synthetic). The test asserts the structure still says `504F94000001` and the hub uses the probe's serial. |
| 4 TLS / `verify_ssl` | fixed; `inject-websession` stays `done` | New parametrised test `test_session_is_built_on_the_shared_websession_with_the_entry_tls_choice` (plain, TLS without verify, TLS with verify). It wraps the **library** class (no Home Assistant API is patched) to record the constructor arguments. It asserts the session is `async_get_clientsession(hass, verify_ssl=…)` for the entry's choice, the URL scheme, and `ssl=False` / `ssl=None`. The fake has no TLS listener, so a TLS entry ends in `SETUP_RETRY`. |
| 5 lifecycle | fixed | Three new tests. `test_home_assistant_stop_ends_the_session`: `hass.async_stop(force=True)` leaves the session `CLOSED`, no fake connection and no `aioloxone-*` task. `test_token_revoke_on_removal_is_bounded_by_its_timeout`: `Fault.STALL` with `KILL_TOKEN_TIMEOUT` patched to 0.3 s; the removal finishes and nothing is logged at warning or above. `test_brief_runtime_401_reconnects_quietly_without_reauth`: `LlCode401(count=2)` then `DROP_TCP`; the session reconnects with no `AUTH_REQUIRED`, no reauth flow and the entry still `LOADED`. The test also asserts that at least three login commands were sent, so the 401s really happened (with the knob off, that assertion fails: 1 login). |
| 6 report error | fixed | Section 5 item 5 is corrected: `structure_store` and the CG-F12-7 re-read path are both in the pin. |
| 7 firmware reason string | open, library follow-up | `"firmware-below-floor"` is still a local constant. The owner should ask the library to name it in `contract.md` §Errors, or export it. |
| 8 outage logged ~4 times | documented, no code change | The integration logs exactly one info line each way (pinned by the availability test). The other two lines are the library supervisor's own (`aioloxone.transport.supervisor`, "pass ended … reconnecting" and "reconnected"). They belong to the library's logger, and a user can turn them down with Home Assistant's `logger` settings. If the owner wants a single pair in total, the library should log those lines at debug when a consumer owns availability. |
| 9 revoke does a full pass | not changed, noted | The library has no lighter kill path: `kill_token()` needs an authenticated pass, and `connect()` includes the structure step. The structure download could be avoided by passing the revoke session a `structure_store` that B.25 provides. The "skip the kill after an auth failure" idea is not small: Home Assistant resets the entry to `NOT_LOADED` (and clears its error reason) before `async_remove_entry` runs, so the integration would need to keep its own flag. The removal stays bounded by `KILL_TOKEN_TIMEOUT` (now tested). Proposed library item: a `kill_token` path that skips the structure step. |
| 10 stale optional token keys | fixed | `_token_changed` now drops every `TOKEN_DATA_KEYS` key before merging the new `to_mapping()`, so an omitted `token_rights` or `client_uuid` no longer survives from the previous token. New test `test_token_change_drops_optional_keys_the_new_token_omits`. It drives the entry's own handler with a `TokenChanged` whose token has no rights, because the fake always states them. |
| 11 redundant code | kept | As the review allows. |

### Non-vacuity (round 2)

Each proof was run with `prove_nonvacuous.sh` on the committed tree. Each
mutation failed its test, and the clean tree passed again.

| Mutation | Test that failed |
|---|---|
| `if forwarded:` → `if False:` | `test_start_updates_failure_unloads_the_platforms_and_retries` |
| hub identifier from `str(info.serial_nr)` | `test_hub_serial_comes_from_the_probe_not_from_msinfo` |
| `ssl=False` for every entry | `test_session_is_built_on_the_shared_websession_with_the_entry_tls_choice` (TLS cases) |
| `async_get_clientsession(hass)` without `verify_ssl` | same test (`tls-no-verify`) |
| no `entry.async_create_background_task` | `test_home_assistant_stop_ends_the_session` |
| `except LoxoneError` without `TimeoutError` | `test_token_revoke_on_removal_is_bounded_by_its_timeout` |
| reauth started on any non-connected `ConnectionChanged` | `test_brief_runtime_401_reconnects_quietly_without_reauth` |
| `kept = dict(entry.data)` (old merge) | `test_token_change_drops_optional_keys_the_new_token_omits` |

The xfail of finding 1 is its own proof: under `--runxfail` it fails today
(`SETUP_ERROR`, reauth open), and strict mode fails the suite once it passes.

### Verification (round 2)

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK, `251bbee` == library `main` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **200 passed, 18 skipped, 1 xfailed** (the finding-1 strict xfail) |
| `ruff check .` / `ruff format --check .` | clean |
| `mypy` | no issues in 36 files |
| `build_strings.py --check` | up to date |
| `check_coverage.py --report` | pass: every module 100 % except `entry.py` 99.44 % |
| `prek run --all-files` | all hooks pass |
| `pytest-ha202611` (Home Assistant 2026.11.0, no install) | 200 passed, 18 skipped, 1 xfailed |
| entry and runtime suites, 3 repeats | 49 passed, 1 xfailed each time (no flakes) |
| hassfest | not run: Docker is not running |

## Round 3: the setup-401 grace window (library `ee37853`, WP-A.7b)

The library merged the owner ruling of 2026-11-11. With a stored token,
`connect()` now judges a 401 against the same §7.5 line as the supervisor
(≥ 5 failures **and** ≥ 300 s), using a caller-owned
`aioloxone.transport.AuthFailureLedger`. Below the line it raises
`LoxoneConnectionError(code=401)`. Crossing the line raises
`LoxoneInvalidCredentialsError` once, and a success clears the ledger. The
library worktree moved to `ee37853`, and step 0 was re-run (OK).

### What changed

- `runtime.py`: one `AuthFailureLedger` per config entry for the entry's
  lifetime, under the typed key `AUTH_FAILURES =
  HassKey("loxone_miniserver_auth_failures")`, keyed by entry id.
  `auth_failure_ledger(hass, entry_id)` creates the ledger on first use, and
  `drop_auth_failure_ledger` removes it.
  - It cannot live on `runtime_data`, because that exists only after a
    successful setup, and the count has to survive the failed ones.
  - It is deliberately **not** `hass.data[DOMAIN]`. AGENTS.md and the gated
    `runtime-data` check (`test_no_hass_data_domain`) forbid that key, and the
    check still passes. `DOMAIN` is still absent from `hass.data`.
- `entry.py`: `_build_session` passes the entry's ledger to every
  `MiniserverClient` it builds, both the setup session and the revoke session
  at removal. `async_remove_entry` drops the ledger, including when there is
  no token to revoke.
- The setup error mapping is unchanged, as instructed. `LoxoneConnectionError`
  already mapped to `ConfigEntryNotReady` (`cannot_connect`), and
  `LoxoneInvalidCredentialsError` to `ConfigEntryAuthFailed` (`invalid_auth`,
  reauth). **Review finding 1 is closed.**

### Tests

All four are in `tests/test_entry.py`.

| Test | What it pins |
|---|---|
| `test_setup_time_transient_401_with_a_stored_token_does_not_start_reauth` | The strict xfail marker is removed. One refused setup pass ends in `SETUP_RETRY` (`cannot_connect`), with no reauth flow and a ledger at 1 failure |
| `test_setup_401s_cross_the_line_across_retries_and_reauth_once` | The same entry goes through 4 refused attempts (`SETUP_RETRY`, no reauth). The first failure's reading is then moved back by 301 s, and the 5th attempt ends in `SETUP_ERROR` (`invalid_auth`) with exactly one reauth flow; the ledger is empty again. The 300 s are simulated through the ledger's own reading, because the readings are the event loop's monotonic clock, which a test cannot advance |
| `test_successful_setup_after_401s_resets_the_window` | After 2 refused attempts the 401s stop. The setup loads, the ledger is the same object and is empty (`failures == 0`, `first_failure is None`), and there is no reauth |
| `test_removing_the_entry_drops_its_401_ledger` | The ledger survives an unload (same object) and is gone after removal |

### Non-vacuity (round 3)

Each proof was run with `prove_nonvacuous.sh` on the committed tree: the
mutation fails the test, and the clean tree passes.

| Mutation | Test that failed |
|---|---|
| the ledger is not passed (`auth_failures=None`) | `test_setup_401s_cross_the_line_across_retries_and_reauth_once` |
| a fresh ledger per setup | `test_setup_401s_cross_the_line_across_retries_and_reauth_once` |
| the ledger is not passed | `test_successful_setup_after_401s_resets_the_window` |
| the ledger is not dropped on removal | `test_removing_the_entry_drops_its_401_ledger` |

### Verification (round 3)

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK, `ee37853` == library `main` |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **204 passed, 18 skipped**, no xfail left |
| `ruff check .` / `ruff format --check .` | clean |
| `mypy` | no issues in 36 files |
| `build_strings.py --check` | up to date |
| `check_coverage.py --report` | pass: every module 100 % except `entry.py` 99.44 % |
| `prek run --all-files` | all hooks pass |
| `pytest-ha202611` (Home Assistant 2026.11.0, no install) | 204 passed, 18 skipped |
| `tests/test_entry.py`, 2 repeats | 33 passed each time |
| hassfest | not run: Docker is not running |

Still open from round 2 as library follow-ups: finding 7 (name or export the
`firmware-below-floor` reason), finding 8 (the supervisor's own reconnect log
lines) and finding 9 (a lighter kill path).
