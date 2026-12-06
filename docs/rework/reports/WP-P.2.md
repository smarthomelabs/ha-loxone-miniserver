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
`test_the_live_arrival_matches_what_a_reload_builds` keeps the parity gate.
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
* **m3**: no change needed — the manifest already carried
  `"loggers": ["custom_components.loxone_miniserver", "aioloxone"]` since
  `2ea019a` (verified at base `6bc76f3`).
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
and the manifest pin test. Non-vacuity (m7a: manifest flag removed; m7b: MAC
connection removed) — the address-change test fails with each reverted,
passes with the branch code. No snapshot changed (the hub device is not in an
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
