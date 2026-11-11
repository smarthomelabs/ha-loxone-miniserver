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
<report commit>  docs(report): WP-B.3 report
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
   context is built. There is no `structure_store` seam (CG-F12-7 is not in
   the pin).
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
