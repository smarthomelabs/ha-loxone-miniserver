# WP-P.2 — Platinum audit fixes (report)

Date 2026-12-06, branch `wp/P.2-platinum-fixes`, base `6bc76f3`.
Eight brief items, thirteen commits:

| commit | topic |
|---|---|
| `abd8733` | B2 — config-entry hooks defined in `__init__.py` |
| `6689ac8` | action-setup — `async_setup_services` is a sync `@callback`; claim scoped |
| `d8b0136` | M5 — health pass, structure watch and compat bridges live on `runtime_data` |
| `3fa2f41` | M6 — the health pass becomes the integration's one `DataUpdateCoordinator` |
| `6205cd7` | M4 — arrived controls build live instead of reloading the entry |
| `fe1da24` | M9 — lock/valve/image stubs dropped, LoxLIVE discovery wired (also carries the M4 follow-up: the `Unsupported` sensor of an arrived unknown control lands live too — it rode this commit's `git add -A`) |
| `bda8fef` | m2 + m6 — one mapped return per branch; one broad catch in the flow |
| `89356ab` | m4 + m9 — log levels; table-build asserts replace the runtime `NotImplementedError` defaults |
| `db08704` | m5 — state-machine assertions where entity objects were fetched |
| `093d0a0` | m7 — internal ids stripped from `docs/integration.md` |
| `af0d522` | item 8 — truthful `quality_scale.yaml` comments (no status change) + CHANGELOG |
| `1721574` | M6 follow-up — the refusal episode signals without the base's generic line |
| `b0e74a2` | M4 follow-up — dead `_rows` gone; live-add registry guards covered |

## B2 / action-setup / M5

Hooks moved so core's `[runtime-data]`/import rules hold and the services
registration is a `@callback` pinned by `check_setup_services_callback`;
`runtime.py` gained `health`, `message_center_sensors` and `covers` fields
that M6 and M4 then used. No behavioural claim beyond relocation.

## M6 — the health pass is a coordinator (`3fa2f41`, `1721574`)

`coordinator.py`: `LoxoneHealthCoordinator(DataUpdateCoordinator[HealthState])`
with `update_interval = HEALTH_POLL_INTERVAL`; `LoxoneHealthSensor` is a
`CoordinatorEntity`; the two private `entity_component.DATA_INSTANCES` /
cover `DATA_COMPONENT` reads are replaced by the runtime registries
(`test_the_package_reads_no_private_entity_component_instances` bans them at
source level). A `/jdev/sys/info` rights refusal raises one repair and logs
one line per episode.

`1721574` is an honest correction of the first attempt: this HA build handles
`UpdateFailed` inline in `_async_refresh` (it never calls
`async_set_update_error`), logs `Error fetching <name> data` for every failed
episode itself, and resets `last_update_success` for any returned data. The
first override was therefore dead code. The refusal now parks its
`UpdateFailed` in `_signal_refusal` and applies the
`last_exception`/`last_update_success` flip in `_async_refresh_finished`,
after the base's bookkeeping and before the listeners are notified; the test
asserts the generic line never appears.

Test-oracle changes (legitimately changed expectations, both explained):

* `tests/takeover/test_mapping.py` waits for the first health pass and gained
  the two `<serial>-health_watchdog_warnings` / `_auth_errors` rows in
  `FRESH_ONLY_ROWS` — under M6 the first pass lands deterministically (~9 ms)
  where the baseline raced a `LoxoneTimeoutError` and often missed them.
* `tests/parity/test_entity_contract.py` filters `-health_` unique ids out of
  the built set for the same reason.
* `tests/health/test_health.py`'s refusal test asserts
  `last_update_success` False and True around the recovery (the old version
  was vacuous against the monitor).

No snapshot changed: the entity set itself is unchanged (all generated-file
checks pass).

Non-vacuity (each defect patch = a real `git diff` reverting the product
code, `prove_nonvacuous.sh`, all **Non-vacuous**):

* m6a `update_interval` removed → `test_the_health_pass_is_the_one_coordinator` fails.
* m6b `UpdateFailed` swallow restored → the refusal test fails.
* m6c `CoordinatorEntity` base dropped → `test_the_health_sensor_is_a_coordinator_entity` fails.
* m6d a `DATA_INSTANCES` read reintroduced → the source-level ban fails.
* m6e the `value_links` unload guard removed (see the double-write section) → the reload-count test fails.
* m6f raising the refusal instead of parking it → the refusal test fails on the generic line.

### The double-write product bug found while landing M6

Core dispatches the entry's own `UPDATED` during its unload;
`value_links.on_entry_changed` reacted by scheduling a **second** entry
reload behind the running one, and the fresh link start wrote the linked
value into the house again while the previous session was still open. The
baseline ran the same double reload — only the timing of the second physical
write differed (proven by counting `ConfigEntries.async_reload` bodies on the
baseline: "reloaded twice"). `value_links.py` now returns early when the
updated entry's state is `UNLOAD_IN_PROGRESS` or `FAILED_UNLOAD`. Test:
`tests/value_links/test_link.py::test_a_link_added_to_a_loaded_entry_starts_without_a_manual_reload`
plus the new `test_adding_one_link_reloads_the_entry_exactly_once` (counts
reload bodies through a monkeypatched `async_reload`).

## M4 — live adding instead of reload (`6205cd7`, part of `fe1da24`, `b0e74a2`)

`_async_apply_change` reloads the entry only when a **kept** control's planned
rows moved (a type change — both sides filtered to controls present before and
after, so plain arrivals no longer trip it) or a structure section the platform
extras read moved (`weatherServer`, `notifications`, MessageCenter, window
contacts — those rows cannot be built live). Every other arrival goes through
`_async_add_arrived`: devices first, then entities through the stored
`add_entities` callbacks; rows whose registry record already exists (takeover
moves) are skipped; platforms the entry never forwarded build nothing. An
arrived control of a type no registry row lists gets the same
`UnsupportedControlSensor` `unsupported.py` builds at setup — same schema, same
selective gate — so unknown types land live too and the reload trigger for them
is gone.

Tests (`tests/dynamic/test_dynamic_full_platforms.py`):
`test_an_arrived_control_lands_live_without_a_reload` (watch object survives,
grown set == the Annex, no entity blinks `unavailable`),
`test_an_arrived_unknown_type_gets_its_unsupported_sensor_live`,
`test_an_arrival_whose_record_already_exists_is_not_added_twice`,
`test_arrivals_on_an_entry_without_those_platforms_build_nothing`;
`test_the_live_arrival_matches_what_a_reload_builds` keeps the parity gate
(**corrected in P.2b**: that test did not exist when this was written; it was
added in `c69d85b`).
Non-vacuity: m4a (live branch stubbed to `pass`) **Non-vacuous**.
Stale docstrings fixed as the brief demanded (`runtime.add_entities`,
`platform_setup`).

## M9 — dead platforms and the LoxLIVE seam (`fe1da24`)

`lock`, `valve` and `image` left `PLATFORMS`; the modules were deleted. Their
`SCHEMAS` were empty, no registry row targeted them, the takeover maps no
legacy domain onto them, and controls of such types follow the
unsupported-control rules — the docs said exactly that while the integration
still paid three component setups for nothing. `tests/registry/test_platforms.py`
pins the platform set against the modules on disk in both directions (it is
the flipping test for this change). The takeover dry run rehearses only
`camera`/`media_player` now.

`loxlive.async_discover` stopped being an always-None stand-in: the pinned
library floor ships the probe (evidence: `aioloxone` `git tag --contains` for
`src/aioloxone/discovery.py` answers `v0.1.0`, and the pin is
`aioloxone==0.1.0`), so the seam is the one library call
`await discover(timeout)` — the socket work runs in a worker thread inside the
library. Tests never broadcast: an autouse fixture answers the probe with
nothing (`tests/conftest.py`), `test_the_seam_delegates_to_the_library_probe`
pins the delegation and the timeout pass-through. Non-vacuity: m9a (seam body
reverted to `return None`) **Non-vacuous**.

`docs/integration.md` and the limitations bullets reworded: the integration
*has no* image/lock/valve platform.

## Minors

* **m1 + item 8** (`af0d522`): `repair-issues`' comment no longer claims
  nothing deletes issues by hand — it names the two retire-one-card
  `ir.async_delete_issue` calls (`devices.py` clash card, `takeover/adopt.py`
  legacy auth card). `brands` documents the local substitute (four assets in
  `brand/`; a custom integration is not in core's brands repository). No
  status changed; `appropriate-polling` already named the M6 coordinator.
* **m2** (`bda8fef`): every branch of `_translate_service_error` returns; the
  single raise site chains `from err` for the locked/read-only/secured-code
  refusals too.
* **m3**: ~~no change needed~~ — **corrected in P.2b**: the brief asked for
  `["aioloxone"]`; the manifest carried both names. Done in `9381208`.
* **m4** (`89356ab`): the self-healing structure-cache reads and the five
  mistyped-legacy-event refusals log at info; a uuid two Miniservers own stays
  a warning. The routed-send silence test asserts on the message, not the
  level, so the L3 rule still bites.
* **m5** (`db08704`): converted the sensor unit/class and binary-sensor
  device-class assertions to the state machine. **Remaining, listed on
  purpose**: `test_camera.py`'s private reads (each `noqa`'d with the guard it
  tests as the unit under test, plus the test's own request-recorder),
  `registry/test_entity.py`'s subscriber-count reads (needs a public
  subscriber count in `aioloxone` — a library follow-up, rule 3 forbids a
  workaround here), `takeover/test_steps.py`'s spies on
  `config_entries.async_reload`/`async_set_disabled_by` (flow-internals
  probes; converting them means redesigning the takeover step tests), and the
  per-token `native_unit_of_measurement` reads (they assert pre-conversion
  units the state machine cannot show).
* **m6** (`bda8fef`): probe and authenticated session are one validation with
  one broad catch; `AbortFlow` and the `_StepTaken` carrier re-raise, so serial
  conflicts and the replacement seam keep their control flow (the first
  version of this hunk swallowed `_StepTaken`; the reconfigure suite caught
  it).
* **m7** (`093d0a0`): `docs/integration.md` names no `LC-*`/`CG-*`/`F#`/`WP-*`
  id any more — each gated limitation says in plain words which hardware
  evidence it waits for; install steps and the flow walk-through were already
  present; no stray escapes remained. `tests/test_docs.py` enforces the new
  contract (≥5 limitations naming their live check; zero internal ids on the
  page) — the old assertion demanded the ids this minor removes.
* **m9** (`89356ab`): the per-module `NotImplementedError` defaults remain the
  type-level safety net, but the invariant is now checked at table build with
  import-time asserts in `switch.py`, `button.py`, `scene.py` and `event.py`
  (the NFC row is exempt: its own entity class runs the edge path).
  Non-vacuity: m9b — stripping the first switch row's command builders makes
  `import switch` fail with the guard's own `AssertionError` (pytest exits 4,
  a collection-time failure; `prove_nonvacuous` reports INCONCLUSIVE for
  import-time defects by design, and the import failure is the proof: no row
  lacking a builder can ever be imported).

## Commits, coverage and the gate

`b0e74a2` removed the dead `_rows` helper and covered the live-add guards.
`1721574` covered the coordinator's issue-check and mirror guards
(`test_a_message_centre_without_its_sensor_leaves_the_mirror_unchecked`,
`test_a_failing_issue_check_does_not_sink_the_health_pass`).

Final gate, all green on the pinned HA versions (2026-12-06):

```text
uv run --frozen pytest -q -p no:cacheprovider
  472 snapshots passed.
  2131 passed, 7 skipped, 7 warnings in 378.58s (0:06:18)
uv run --frozen python scripts/check_coverage.py
  100 % file diagnostics.py: enforced
  Coverage gate passed for 60 modules.
uv run --frozen mypy                      Success: no issues found in 192 source files
uv run --frozen ruff check .              All checks passed!
uv run --frozen ruff format --check .     191 files already formatted
scripts/build_strings.py --check --require-complete   generated translations and icons are up to date
scripts/gen_entity_names.py --check       entity_names.json is up to date
scripts/gen_supported.py --check          docs/supported-controls.md is up to date
scripts/gen_compat.py --check             docs/compatibility.md is current
uv run --frozen prek run --all-files      every hook Passed
```

Snapshots: nothing under `tests/snapshots/` or any `.ambr` changed on this
branch — the built entity set is identical; only oracle *timings* changed (M6
section). `CHANGELOG.md` `## Unreleased` carries the user-visible items.
The baseline-comparison worktree `../P2-base-check` was removed after the
baseline reload-count experiment.

---

# P.3 — owner decisions D-2/D-3/D-4 and audit M1/M2/M3/M7 (2026-12-06)

Four items, four commits, on top of `c210ea0`. Everything below ran on the
pinned HA versions with `uv --frozen`.

## P.15 — follow registered Miniservers outside the OUI prefix (`683dfd7`, D-2/M7)

`manifest.json` `dhcp` now carries `{"registered_devices": true}` beside the
`504F94*` OUI entry, and `devices.hub_device_info` registers the hub device's
MAC connection as `(CONNECTION_NETWORK_MAC, format_mac(probe.serial))` — the
serial *is* the MAC — so DHCP advertisements of a known device match the
registry even when the prefix does not. `takeover/rollback.py` restores
`connections` on rollback (it was the one device field not rolled back).

Tests: `test_a_registered_miniserver_outside_the_prefix_is_followed_to_its_new_address`
(`tests/config_flow/test_dhcp.py`), `test_hub_device_fields` and
`test_hub_device_info_leaves_unset_fields_undefined` (`tests/test_runtime.py`)
and the manifest pin test. ~~Non-vacuity (m7a: manifest flag removed; m7b: MAC
connection removed) — the address-change test fails with each reverted,
passes with the branch code.~~ **Corrected in P.2b (review M-3):** that claim
was false — the address-change test starts the flow by hand and passed with
both reverted; only the pin tests failed. The routing is now tested in
`tests/config_flow/test_dhcp_matching.py` (`8710b82`), which does fail with
each revert. No snapshot changed (the hub device is not in an
`entity_names.json` row).

## P.16 — repair a replaced Miniserver (`62039e6`, D-2/D-3/M1)

The nested replace flow (`SOURCE_REPLACE`, `_ReplacePlan`,
`async_step_replaced_confirm`, `async_step_replace`, …) is deleted; reconfigure
aborts `unique_id_mismatch` before login like every other foreign serial.
Setup now compares the probe serial with the entry unique id after connect: a
different box answering fails the entry with one info log and raises the
fixable `miniserver_replaced` card (`issues.async_raise_miniserver_replaced`,
bound with `config_entry_id=`). The card's fix is a real `RepairsFlow`
(`replaced.MiniserverReplacedFixFlow`, registered with
`register_fix_flow`): asks the new box's password, probes first and aborts
`already_configured` without logging in when another entry claims the serial,
then `async_adopt_serial` re-keys the hub device (identifiers, `serial_number`,
MAC connections) and every `<old>-…` unique id of the entry via
`async_update_entity(new_unique_id=…)` — entity ids, history and statistics
stay (D-3) — stores a fresh token and reloads.

Tests: `tests/repairs/test_replaced.py` (10 tests, through the real repairs
UI: `start_repair_fix_flow`/`process_repair_fix_flow`; the integration is
really set up, the fake answers with `NEW_SERIAL` or a 500 on
`/jdev/cfg/apiKey`), `tests/config_flow/test_reconfigure.py` rewritten (3
tests: mismatch aborts, same serial reconfigures, no nested flow).
Non-vacuity: p16a (setup identity check removed → the setup-fails-and-raises
test fails), p16b (adopt call removed → the repair test fails). New strings in
`strings/{en,de,nl,cs}/issues.json` + `exceptions.json` + `config.json`;
de/nl/cs carry **English text and need translation review** (owner
instruction). Docs: reconfigure paragraph + troubleshooting row in
`docs/integration.md`.

## P.17 — the state carries only the lock attributes (`5ad7953`, D-4/M3)

`entity.py` splits the shared attributes: `STATIC_ATTRIBUTES` (`uuid`,
`device_type`, `state_uuid`, `room`, `category`) leave every entity state;
`LOCK_ATTRIBUTES` and each platform's own extras stay. `SHARED_ATTRIBUTES`
(recorder exclusion) is unchanged. The static five stay on states **only** for
a taken-over entry with *Legacy compatibility* on — one predicate,
`takeover.legacy.legacy_compat_enabled`, is the whole seam. The device
diagnostics download now carries `attributes` (`uuid`, `device_type`,
`state_uuid`) per entity row, matched from the runtime plan by unique id
(room/category stay out of diagnostics: project text, SR-7.5).

Snapshot explanation (reviewed): `tests/snapshots/*` platform snapshots lost
exactly 1055 lines = `uuid`+`room`+`device_type`+`category` × 216 entities +
`state_uuid` × 191 (25 entities have no state uuid); zero other keys changed.
`tests/diagnostics` `.ambr` gained 25 lines (5 keypad rows × the `attributes`
dict). `docs/decisions/B.5-attributes.md` carries a dated amendment.

Tests: the shared-attributes test split into plain/compat tests; 14 tests
re-pointed at the new `legacy_compat_entry` fixture (root `tests/conftest.py`);
recorder tests plain + compat; unsupported-control test asserts `device_type`
absent. Non-vacuity: p17a (static attrs unconditional → plain test fails),
p17b (predicate always False → compat test fails), p17c (diagnostics attach
dropped → device diagnostics snapshot fails).

## P.18 — the legacy aliases get one home that listens (`2a73627`, M2)

`async_setup_services` was already the sync `@callback` (rule satisfied).
The whole `loxone.*` alias lifecycle now lives in
`takeover/shims.async_setup_legacy_shims`, called once from `async_setup`:
initial reassessment, the started re-check (was `_started_recheck` in
`__init__.py`) and a new `SIGNAL_CONFIG_ENTRY_CHANGED` dispatcher listener, so
a foreign `loxone` entry being added or disabled re-decides the aliases at
once instead of at the next hook. Entry setup/unload forward only the load-state
moment core emits no signal for, through `async_note_legacy_entry` — the
single named seam the custom overlay takes over at P.20 (config-entry *state*
changes have no public listener; `SIGNAL_CONFIG_ENTRY_CHANGED` is
ADDED/REMOVED/UPDATED only, verified at `config_entries.py:2387,2440,2711`).
`quality_scale.yaml` `action-setup` now records the owner decision: met for
`loxone_miniserver.*` only, the aliases outside the claim, moving to the
overlay at P.20.

Test: `test_the_alias_home_reacts_to_the_config_entry_signals_alone` (real
`async_add` + `async_set_disabled_by`, no started event, no entry hook).
Non-vacuity p18a (dispatcher listener removed → the test fails).

## Skipped by owner instruction

`validate_command_path()` (P.18's second half) waits for the aioloxone 0.2.0
path-validation API; nothing here validates paths against the structure.

## Gate, P.3 final

```text
uv run --frozen pytest -q -p no:cacheprovider
  472 snapshots passed.
  2133 passed, 7 skipped, 7 warnings in 379.86s (0:06:19)
uv run --frozen python scripts/check_coverage.py
  100 % file diagnostics.py: enforced
  Coverage gate passed for 61 modules.
uv run --frozen mypy                      Success: no issues found in 194 source files
uv run --frozen ruff check .              All checks passed!
uv run --frozen ruff format --check .     193 files already formatted
scripts/build_strings.py --check --require-complete   generated translations and icons are up to date
scripts/gen_entity_names.py --check       entity_names.json is up to date
scripts/gen_supported.py --check          docs/supported-controls.md is up to date
scripts/gen_compat.py --check             docs/compatibility.md is current
uv run --frozen prek run --all-files      every hook Passed
```

Every non-vacuity proof ran with
`ALLOW_DIRTY=1 .agents/skills/ha-testing/scripts/prove_nonvacuous.sh` on the
production-code revert patch only (m7a, m7b, p16a, p16b, p17a, p17b, p17c,
p18a); the revert was applied, the named test failed, the revert was undone
and the test passed.

---

# P.2b — fix round for the P.2 + P.3 review (FIX FIRST, 2026-12-06)

Review: `P.0/reports/P.2-review.md`. Nine commits on top of `9e1a6c2`; every
item below names its commit, its test and its non-vacuity proof. Proofs ran
with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` (with
`UV_FROZEN=1`; `ALLOW_DIRTY=1` where the fix was not yet committed), each on a
production-code-only patch; the script applied it, saw the named test fail,
reverted it and saw it pass.

| item | commit | test(s) | non-vacuity |
|---|---|---|---|
| M-1 card retired once the own serial answers | `c6c548d` | `tests/repairs/test_replaced.py::test_the_card_goes_once_the_entrys_own_serial_answers_again` | delete call removed → fails |
| M-2 refusing swapped box still gets the card | `c6c548d` | `…::test_a_swapped_box_refusing_the_login_still_raises_the_card[token]`, `[password]` | probe check in the error branch removed → fails |
| M-3 DHCP routing through core's inputs | `8710b82` | `tests/config_flow/test_dhcp_matching.py` (3 tests) | manifest `registered_devices` removed → fails; hub MAC connection removed → fails |
| M-4 LoxLIVE seam removed | `8a73c13` | `tests/config_flow/test_user.py::test_the_package_runs_no_threaded_udp_discovery`, `::test_the_user_form_opens_empty` | `aioloxone.discovery` import re-added → fails |
| minor 1 no false "recovered" | `bf21d49` | `tests/health/test_health.py::test_a_refused_health_read_degrades_the_sensors_and_raises_one_repair` | later-pass raise replaced by `pass` → fails |
| minor 2 `loggers: ["aioloxone"]` | `9381208` | `tests/test_bootstrap.py::test_manifest_keys_and_values` | manifest reverted → fails |
| minor 3 fix-flow strings/placeholders | `59ce0fc` | `tests/repairs/test_replaced.py::test_every_error_the_fix_flow_can_show_has_a_text`, `::test_a_serial_claimed_by_another_entry_aborts_the_fix_and_changes_nothing` (placeholders), `::test_a_wrong_password_shows_the_form_again_and_changes_nothing` (form placeholders) | strings.json reverted → fails; abort placeholders dropped → fails |
| minor 4 stale reconfigure text | `59ce0fc` | text only (strings build check) | — |
| minor 5 D-4 text vs diagnostics | `ee932a1` (+ entity docstring in `4e338be`) | docs only | — |
| minor 6 CHANGELOG log level | `ee932a1` | docs only | — |
| minor 7a whole circle | `c6c548d` | `tests/repairs/test_replaced.py::test_the_whole_circle_setup_fails_card_fix_loaded` | identity check removed → fails |
| minor 7b parity test under the cited name | `c69d85b` | `tests/dynamic/test_dynamic_full_platforms.py::test_the_live_arrival_matches_what_a_reload_builds[B.6…B.22]` (15) | live-add device creation removed → all 15 fail |
| minor 7c split of the 14 moved tests | `4e338be` | 9 compat siblings (14 cases) + the moved tests back on `mock_config_entry` | compat predicate forced `False` → 14/14 compat cases fail; forced `True` → the plain tests fail |
| minor 9 devices after the callback check | `c69d85b` | `tests/dynamic/test_dynamic_full_platforms.py::test_arrivals_on_an_entry_without_those_platforms_build_nothing` | old order restored → fails |
| minor 8, 10 | — | left for P.25 / P.20 as the brief says | — |

## M-1 and M-2 (`c6c548d`)

`__init__._check_identity` is the one identity check. After `connect()` it
raises the card on a foreign serial or, on the entry's own serial, deletes a
standing card (`issues.async_delete_miniserver_replaced`; `quality_scale.yaml`
`repair-issues` now names this third direct delete). In the `except
LoxoneError` branch it runs first whenever `session.probe` is set (the library
sets it before any login), so a swapped box that refuses the stored token and
password fails with `MiniserverReplacedError` and the card instead of
`ConfigEntryNotReady`/reauth; on that failed pass a matching serial deletes
nothing (the retirement waits for a setup that gets past the login). Tests use
the fake's `serial` knob and `LlCode401(count=10_000)`; the reauth dead end of
the review is closed because no reauth starts (asserted).

## M-3 — honest scope (`8710b82`)

Core's DHCP watcher (`homeassistant.components.dhcp.WatcherBase`) **cannot be
imported in this test environment**: the component imports `aiodhcpwatcher`,
`aiodiscover` and `cached-ipaddress`, none of them a dev dependency, and adding
one changes the protected `pyproject.toml`/`uv.lock` (owner decision; not
proposed here). The new tests therefore drive the two real inputs of the
watcher's decision — `homeassistant.loader.async_get_dhcp` on the real
`manifest.json` and `DeviceRegistry.async_get_devices(connections=…)` on the
hub device a real entry setup registers, with a serial outside `504F94` — and
start the DHCP flow only when those inputs route the MAC to the domain. Not run:
the watcher's own short `if` that joins them. The pins stay. The false P.15
claim above is struck through and corrected. The old hand-started test's
docstring now says it covers the flow half only.

## M-4 (`8a73c13`)

`loxlive.py`, its call site, its three tests and the autouse broadcast stand-in
are deleted; the user form opens empty (as before M9). The changelog line that
announced the prefill is removed (it never shipped). `async-dependency: done`
stays true; the source-level test keeps `aioloxone.discovery` out of the package.

## Minors

* **1** (`bf21d49`): the first pass of a refusal episode stays parked (no
  generic line); every later pass while `sys_info_refused` stands raises the
  same `UpdateFailed`, which the base logs nothing for on an already failed
  state — so no `data recovered` INFO and `last_update_success` stays false.
  The stale `async_set_update_error` comment in the test is gone.
* **2** (`9381208`): `"loggers": ["aioloxone"]`, pin updated.
* **3** (`59ce0fc`): the fix flow's errors moved from `step.confirm.error`
  (never read by Home Assistant for a repair form) to `fix_flow.error`, plus
  `user_blocked`, `user_disabled`, `firmware_unsupported`; the form passes
  `minimum_firmware`, the `already_configured` abort passes `new_serial`.
* **4** (`59ce0fc`): reconfigure description says the flow stops on another
  serial and points at the repair card.
* **5** (`ee932a1`): diagnostics hold `uuid`, `device_type`, `state_uuid`;
  `room`/`category` stay out (the safer choice, kept). CHANGELOG and
  `docs/integration.md` now say so. **Owner note:** D-4 as written said all
  five travel in diagnostics; the implementation keeps the two project-text
  fields out.
* **6** (`ee932a1`): CHANGELOG says Home Assistant logs the setup error at
  error level; it also describes the card retiring itself and the refusing box.
* **7a/7b/7c, 9**: table above. 7c: the alarm, binary-sensor, climate, cover,
  light (2), media-player, switch and text tests and the two late-entity tests
  in `tests/registry/test_entity.py` are back on a plain entry and assert the
  static attributes absent; the tests whose subject *is* the static set (circuit
  room/category, unplaced control, platform override) stay on the compat entry.
  9: setup itself still creates the plan's devices for every planned platform,
  so with a reduced platform list a reload would create the Annex device while
  the live pass now does not; production forwards every platform, so this
  only matters in tests (noted, not changed).
* **8** (coordinator shape) and **10** (P.18 residue): left for P.25 and P.20.

## Strings for nl/de/cs review

New or changed English strings (`strings/en/issues.json`,
`strings/en/config.json`):

* `issues.miniserver_replaced.fix_flow.error.{cannot_connect, invalid_auth, unknown}` — moved, text unchanged; de/nl/cs still carry English (from P.3).
* `issues.miniserver_replaced.fix_flow.error.{user_blocked, user_disabled, firmware_unsupported}` — new; de/nl/cs reuse the already reviewed `config.error` translations.
* `config.step.reconfigure.description` — changed: "… if a different Miniserver answers, the flow stops and nothing changes. A replaced Miniserver is taken over through its repair card instead." de/nl/cs are fresh agent translations: **review needed**.

## Not done / questions

* Core's DHCP watcher stays un-run (M-3 above); running it needs three dev
  dependencies — the owner's call.
* No proposed patches; nothing protected was touched.

## Gate, P.2b final (run in this session, head `c69d85b` + this report)

```text
$ uv run --frozen pytest -q -p no:cacheprovider
  472 snapshots passed.
  2169 passed, 7 skipped, 7 warnings in 402.58s (0:06:42)
$ uv run --frozen python scripts/check_coverage.py
    100.00    196/196  custom_components/loxone_miniserver/config_flow.py
     98.16    170/171  custom_components/loxone_miniserver/coordinator.py
    100.00    116/116  custom_components/loxone_miniserver/dynamic.py
     96.00     94/97   custom_components/loxone_miniserver/replaced.py
  Coverage gate passed for 60 modules.
$ uv run --frozen mypy
Success: no issues found in 194 source files
$ uv run --frozen ruff check .
All checks passed!
$ uv run --frozen ruff format --check .
193 files already formatted
$ build_strings --check --require-complete
generated translations and icons are up to date
$ gen_entity_names --check
entity_names.json is up to date
$ gen_supported --check
docs/supported-controls.md is up to date
$ gen_compat --check
docs/compatibility.md is current
$ scripts/check-aioloxone-ref.sh
OK: aioloxone resolves to ~/github/wt/P.2/aioloxone at e4ecd1f02160f0cd9a4196d3648641304d01b289 == ~/github/aioloxone@main
$ uv run --frozen prek run --all-files
  every hook Passed or Skipped (exit 0)
```

Non-vacuity script summary lines (m3a/m3b and the two bulk lines abbreviated by hand):

```text
m1: Non-vacuous: tests/repairs/test_replaced.py::test_the_card_goes_once_the_entrys_own_serial_answers_again fails with m1.patch applied (1 failed, 5 warnings in 0.36s), passes without it (1 passed, 5 warnings in 0.30s).
m2: Non-vacuous: tests/repairs/test_replaced.py::test_a_swapped_box_refusing_the_login_still_raises_the_card fails with m2.patch applied (1 failed, 5 warnings in 0.44s), passes without it (2 passed, 5 warnings in 0.49s).
circle: Non-vacuous: tests/repairs/test_replaced.py::test_the_whole_circle_setup_fails_card_fix_loaded fails with circle.patch applied (1 failed, 5 warnings in 0.40s), passes without it (1 passed, 5 warnings in 0.35s).
m3a (manifest registered_devices removed): Non-vacuous ... fails with m3a.patch applied (1 failed), passes without it (1 passed)
m3b (hub MAC connection removed): Non-vacuous ... fails with m3b.patch applied (1 failed), passes without it (1 passed)
Non-vacuous: tests/config_flow/test_user.py::test_the_package_runs_no_threaded_udp_discovery fails with m4.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.10s).
Non-vacuous: tests/health/test_health.py::test_a_refused_health_read_degrades_the_sensors_and_raises_one_repair fails with n1.patch applied (1 failed, 5 warnings in 0.43s), passes without it (1 passed, 5 warnings in 1.39s).
Non-vacuous: tests/test_bootstrap.py::test_manifest_keys_and_values fails with n2.patch applied (1 failed, 5 warnings in 0.16s), passes without it (1 passed, 5 warnings in 0.10s).
Non-vacuous: tests/repairs/test_replaced.py::test_a_serial_claimed_by_another_entry_aborts_the_fix_and_changes_nothing fails with n3a.patch applied (1 failed, 5 warnings in 0.39s), passes without it (1 passed, 5 warnings in 0.25s).
Non-vacuous: tests/repairs/test_replaced.py::test_every_error_the_fix_flow_can_show_has_a_text fails with n3b.patch applied (1 failed, 5 warnings in 0.17s), passes without it (1 passed, 5 warnings in 0.10s).
Non-vacuous: tests/platforms/test_alarm_control_panel.py::test_a_panel_is_unknown_until_the_miniserver_reports fails with split_True.patch applied (1 failed, 5 warnings in 0.39s), passes without it (1 passed, 5 warnings in 0.47s).
Non-vacuous: tests/platforms/test_text.py::test_a_text_is_unknown_until_the_text_state_arrives fails with split_True.patch applied (1 failed, 5 warnings in 0.26s), passes without it (1 passed, 5 warnings in 0.36s).
Non-vacuous: tests/platforms/test_switch.py::test_the_switch_inventory fails with split_True.patch applied (1 failed, 5 warnings in 0.29s), passes without it (1 passed, 5 warnings in 0.21s).
Non-vacuous: tests/platforms/test_alarm_control_panel.py::test_a_compat_panel_carries_the_static_attributes fails with split_False.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.26s).
Non-vacuous: tests/platforms/test_media_player.py::test_a_compat_zone_carries_the_static_attributes fails with split_False.patch applied (1 failed, 5 warnings in 0.51s), passes without it (1 passed, 5 warnings in 0.32s).
Non-vacuous: tests/platforms/test_light.py::test_compat_dimmers_keep_their_frozen_device_types fails with split_False.patch applied (1 failed, 5 warnings in 0.34s), passes without it (1 passed, 5 warnings in 0.32s).
7c bulk: predicate-False -> 14 failed (every compat sibling, -k compat); predicate-True -> plain tests fail (15 failed in the selection)
Non-vacuous: tests/dynamic/test_dynamic_full_platforms.py::test_arrivals_on_an_entry_without_those_platforms_build_nothing fails with n9.patch applied (1 failed, 5 warnings in 0.34s), passes without it (1 passed, 5 warnings in 0.31s).
7b: live-add device creation removed (p7b.patch) -> tests/dynamic/test_dynamic_full_platforms.py -k live_arrival_matches: 15 failed; without it 15 passed
Non-vacuous: tests/dynamic/test_dynamic_full_platforms.py::test_the_live_arrival_matches_what_a_reload_builds[B.6] fails with p7b.patch applied (1 failed, 5 warnings in 0.55s), passes without it (1 passed, 5 warnings in 0.50s).
```
