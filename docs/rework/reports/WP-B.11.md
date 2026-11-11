# WP-B.11 report: the sensor platform, core part

Branch `wp/B.11-sensor-core` off `main` `b023332`, worktree
`~/github/wt/B.11/ha-loxone-miniserver`. Library: the detached worktree
`~/github/wt/B.11/aioloxone`, started at library `main` `ee37853`; library `main`
moved to `4c2478b` (WP-A.15: CLI, anonymiser, LoxLIVE discovery — no control,
structure or transport change) during the run, the worktree was moved to it and
the whole verification below was re-run there (step 0 OK at `4c2478b`). Not
pushed, not merged.

Prerequisites confirmed on `main`: B.5's `registry.py`, `entity.py`,
`commands.py`, `unique_ids.py`, `devices.py`, `platform_setup.py`, the `sensor.py`
stub with the pre-wired `SCHEMAS` imports and `tests/parity/pending/sensor.txt`;
A.9 (`aioloxone.controls.inputs`), A.10 (`.security`, `.shading`), A.11
(`.climate`), A.12 (`.system`) and A.8's units and `StructureIndex.credential_state_uuids`
at library `main`.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/units.py` | **new, shared** (B.12 reads it): `sensor.md` §1.1's token table `UNITS` (Loxone token → Home Assistant unit and class), the §1.2 word lists and `keyword_class` [I, `LC-R.5a-10`], `classify_format` / `classify_unit` / `temperature` over the library's `parse_format`, `clean_unit`, `temperature_unit` |
| `custom_components/loxone_miniserver/window_contacts.py` | **new, shared** (B.13 reads it): `monitored_contacts` (each contact once, first monitor wins, motorised `Jalousie`/`Gate`/`Window` uuids skipped) and `async_create_contact_devices` (one device per contact through B.5's `contact_device_info`) |
| `custom_components/loxone_miniserver/sensor.py` | `LoxoneSensorDescription` (+ `format_fn`), `LoxoneSensor` (credential streams dropped through the library's index), `LoxoneTrackerSensor`, `LoxoneDemandSensor`, `LoxoneContactSensor`; the hub sensors (`LoxoneNotificationSensor`, `LoxoneMessageCenterSensor`, `LoxoneFirmwareSensor`, `LoxoneTrafficSensor`, `LoxoneKeepAliveSensor`); 36 registry rows; `extra_entities`; named helpers `nfc_date`, `nfc_device_state`, `demand_summary`; `PARALLEL_UPDATES = 0` |
| `strings/en/sensor.json`, `icons/sensor.json` (+ generated `strings.json`, `translations/en.json`, `icons.json`) | 37 translated entity names, enum states (override reason, window position, ventilation reason, service message, system status, device state), the `flags` attribute states; state icons, every MDI name checked against `tests/quality_scale/mdi_icons.txt` |
| `tests/platforms/test_sensor.py`, `tests/platforms/snapshots/test_sensor.ambr` | 44 tests on the fake, one `snapshot_platform` (106 snapshots) |
| `tests/platforms/test_sensor_units.py` | 36 table tests of the unit helper |
| `tests/fixtures/controls/B.11.json` | synthetic overlay (`00000000-…d0xx`/`d1xx` family) |
| `tests/parity/pending/sensor.txt` | 18 → 2 lines: only B.21's AudioZoneV2 `-client_state` / `-server_state` remain (not the core sensor rows) |
| `tests/parity/declared_exceptions/sensor.yaml` | new, empty (`{}`): §4/§10 retire nothing |
| `scripts/gen_entity_names.py`, `tests/snapshots/entity_names.json`, `tests/parity/house.py`, `tests/fixtures/controls/parity.json`, `tests/parity/README.md` | the new identity rows (see §2) |
| `tests/registry/test_registry.py`, `tests/registry/test_devices.py` | two assertions that only held while `sensor` had no rows, restated (the sensor-typed fixture controls now match and get devices) |
| `CHANGELOG.md`, `docs/integration.md`, `LIVE-CHECKS.md` | Unreleased entry; the sensor row of "Supported functionality"; WP-B.11 notes on `F#17`, `F#21`, `F#23`, `F#24`, `F#25`, `F#26`, `LC-R.5a-10`, `LC-R.5a-11`, `LC-I.F9-2`, `LC-I.F9-5` (status unchanged, no new id) |

Commits (`git log --oneline main...HEAD`):

```
<this>  docs(report): WP-B.11 report
da4a5c8 docs(sensor): changelog, user docs, live-check notes, parity bookkeeping
52f6845 test(sensor): wait for a pushed value that changes nothing before asserting it
9dfe987 test(sensor): the core sensor platform on the fake Miniserver
0a6a703 refactor(sensor): the wording split names only the units it decides
c5d90cd feat(sensor): the core sensor platform
f803536 feat(sensor): one unit and class table for numeric sensors
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched; **no
owner patch** under `docs/provenance/proposed-patches/`.

## 2. Parity

`test_the_integration_matches_the_frozen_identity_list` passes. Every core
`sensor` record of `tests/snapshots/entity_names.json` is produced with its
frozen unique id, entity id, `has_entity_name`, original name and disabled flag:

| Records | Shape | Note |
|---|---|---|
| InfoOnlyAnalog `…3001`, InfoOnlyText `…b701`, ClimateController `…b601` | `<uuidAction>`, `name None` | |
| TextState `…6002` | `<state uuid>` of `textAndIcon` | `foundation.md` §1.1 |
| IRCv2 `…a402` comfort, `…a403` override reason, **`…a404` comfort cool (new row)** | `<state uuid>` | |
| NfcCodeTouch `…a501`, `-code_date`, `-history_date`, `-device_state` | `<uuidAction>` + frozen suffixes | two reviewed snapshot changes, below |
| WindowMonitor contact `…a611-state` | `<contact uuid>-state`, contact's own device, no area | |
| **window counters** `…a603`–`…a608` (new rows) | `<state uuid>` | open/tilted enabled, the rest disabled |
| **ventilation** `…ab03`–`…ab12` (16 new rows) | `<state uuid>` | §2.8's enabled flags |
| **Tracker** top-level `…ba01` and nested `…ad04` under the alarm (new rows) | `<uuidAction>` / sub-control `<uuidAction>` | nested rides the alarm's device, name stripped |
| **message centre** `…bb01` (new row) | `<uuidAction>` | hub device |
| notifications `…0304`, the four `504F94000001-loxone_*` | `<state uuid>`, `<serial>-…` | keep-alive disabled |

Reviewed snapshot diffs (entity ids are fresh-install oracles, the frozen
identity is unchanged):

1. `-code_date`: original name "Code date" → **"Codes last changed"** —
   `sensor.md` §6 asks that "its name and translation say so"; the fresh entity id
   becomes `…_codes_last_changed`. A taken-over entity keeps its id.
2. `-device_state`: `disabled_by_default` false → **true** — `sensor.md` §6
   ("diagnostic, disabled by default"). A taken-over entity keeps its registry state.

Declared exceptions: none (`sensor.yaml` is `{}`). No TextInput row, no presence
illuminance/noise parity row. `pending/sensor.txt` is **not deleted**: its last two
lines are B.21's AudioZoneV2 diagnostics, not core rows — whichever of B.12/B.21
empties it deletes it (`energy.txt` is untouched, B.12's).

**Structure File v17 finding for PresenceDetector** (`F#23`, read in the
document text): p. 113-114 list the states `activeSince`, `active`, `locked`,
`infoText`, `time` — no illuminance, no noise — and a `trackerSubcontrol`
sub-control, which the nested-tracker row (sub-controls on) already covers.
The path is kept guarded (rows exist; a sensor only for a detector that
advertises the state); only the synthetic overlay has such states.

## 3. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` (start: `ee37853`; end: `4c2478b`) | OK both times |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **526 passed, 11 skipped**, 136 snapshots |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 98 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py` | gate passed (46 modules); `sensor.py` 96.7 %, `units.py` 100 %, `window_contacts.py` 100 % |
| `uv run --frozen python scripts/gen_entity_names.py --check` | up to date |
| `uv run --frozen prek run --all-files` | all hooks pass |
| floor `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611` (2026.11.0) | **526 passed, 11 skipped** |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| hassfest | not run (Docker down) |
| **trial merge with current `main` `9c27a9d` (B.8 + B.14 merged meanwhile)**, in a throwaway detached worktree, discarded | conflicts only in `CHANGELOG.md` (keep both), the three generated files (re-run `build_strings.py`) and `tests/registry/test_registry.py` (combine: `cover + light + sensor + switch` rows, matched `lights | switches | sensors`); with that resolution **579 passed, 11 skipped**, ruff/mypy/build_strings clean, `entity_names.json` up to date |

`prove_nonvacuous.sh` calls plain `uv run pytest`; every proof ran with
`UV_FROZEN=1` so `uv.lock` was never rewritten (J-3; `git status` clean after).

## 4. Non-vacuity

Each with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` on the committed
tree: the test failed with the defect and passed without it. (a)–(d) are the four
the prompt requires.

| # | Defect reintroduced | Test that failed |
|---|---|---|
| a | `lastcode` read as a state key and exposed as an attribute, with the credential-stream filter removed (and, separately, with the filter kept) | `test_nfc_credentials_reach_no_channel` |
| b | NFC dates read as Unix **seconds** | `test_nfc_dates_are_unix_milliseconds` |
| c | presence rows unguarded (sensors for states that never arrived) | `test_presence_sub_readings_are_guarded` |
| d | message centre polled on a timer instead of on `changed` | `test_the_message_centre_never_polls` |
| e | stale entries reply applied instead of dropped | `test_the_message_centre_resyncs_once_per_change` |
| f | one request per `changed` push (no coalescing while in flight) | `test_the_message_centre_resyncs_once_per_change` |
| g | contact position keyed on the monitor's uuid | `test_window_positions_ride_the_contact_devices` |
| h | an unlisted override code shown as option `unknown` | `test_room_controller_sub_sensors` |
| i | device state "offline" for any set bit | `test_the_device_state_is_a_bitmap` |
| j | a −1 marker added to the analog decoder | `test_minus_one_is_a_reading` |
| k | an unreadable tracker payload clears the list | `test_tracker_entries` (vacuous at first; fixed by commit `52f6845`, then failing as it should) |
| l | a reserved ventilation reason mapped to "basic" | `test_ventilation_diagnostic_readings` |
| m | a bare `°` ignores `msInfo.tempUnit` | `test_a_bare_degree_follows_a_fahrenheit_installation` |
| n | a unit on the window counters | `test_window_counters_ride_the_monitor` |
| o | `-history_date` built without `historyDate` | `test_a_reader_without_history_gets_no_last_access_sensor` |
| p | unit token matched as a substring | `test_sensor_units.py::test_a_letter_inside_a_label_is_no_unit` |
| q | an offline contact stays available | `test_an_offline_or_missing_contact_is_unavailable` |
| r | an unparsable climate-controller list clears the summary | `test_climate_controller_demand_summary` |

## 5. Evidence

- [D] Structure File v17: `InfoOnlyAnalog` p. 70, `InfoOnlyText` p. 71, `TextState`
  p. 125, `ClimateController` `controls` p. 46 (`[{uuid, demand -1/0/1}]`, read in
  the document text), IRCv2 override reasons p. 74, NFC p. 90 (Unix ms, `deviceState`
  bits), `Tracker` p. 134, `WindowMonitor` p. 142, `messageCenter` p. 14–15,
  `PresenceDetector` p. 113 (no lux/noise).
- [D] library: `analog_value` (−1 is a reading), `nfc_timestamp`, `tracker_entries`,
  `parse_window_states` / `window_position`, `override_reason`,
  `ventilation_mode_name`, `parse_message_entries` / `message_center_summary`,
  `parse_notification`, `software_version_string`, `CREDENTIAL_STATES` /
  `credential_state_uuids`, `MESSAGE_CENTER_GET_ENTRIES_COMMAND` (via
  `MessageCenter.get_entries_command`).
- [I] behind named helpers on existing entries: word lists (`units.py`,
  `LC-R.5a-10`); enabled/disabled bundle (`LC-R.5a-11`); `nfc_device_state`
  (`LC-I.F9-2`); `nfc_date` spellings (`F#21`, library `LC-A.10-4`); override codes
  9–20 (`F#26`); status payload (`F#25`); tracker shape (`F#17`); presence path
  (`F#23`); ventilation states pushed (`LC-I.F9-5`); message-centre fields and
  `getEntries/2` (library `LC-A.12-9`). **No new live-check id.**

## 6. Decisions, deviations and findings

Decisions taken here (docstrings carry them):

1. **One entity per reading through the registry.** Each sub-reading is its own
   `ControlSchema` row with a "state advertised" predicate — no machinery change.
   The entities that are not one control's (window contacts, notifications, message
   centre, hub diagnostics) are built by `sensor.extra_entities` after the registry
   rows; contact devices are created first (`window_contacts.py`).
2. **Message centre resync semantics.** At most one request in flight; a `changed`
   move during it marks the reply stale (dropped) and exactly one request for the
   newest value follows, however many moves came meanwhile; a refused request keeps
   the previous status. The status is the highest open severity bucket (enum
   `info`/`warning`/`error`/`critical`), the four counts are attributes; the sensor
   sits on the hub device. `entries` is public for B.29's repairs.
3. **Notification sensor state** = the parsed notification's `message` (its
   `title` when there is no message), or the raw text when the state is plain text.
4. **Climate-controller summary** = number of rooms asking for heating or cooling
   (measurement, no unit), attributes `rooms_heating`, `rooms_cooling`, `rooms`.
5. **"Last state message"** (`…keep_alive_sensor_uuid`) = when the last keep-alive
   reply arrived (`now − SessionStats.seconds_since_keepalive`), sampled every minute
   with the traffic rates (no network: library counters). Its test sets the session
   counter (the library's 30 s keep-alive clock cannot be advanced from a test).
6. **Contact availability**: offline (0) or a too-short list → unavailable (the
   `binary_sensor.md` §4 rule, applied to the position sensor too).
7. **Override-reason state keys** are the library's slugs with `_` for `-` (Home
   Assistant's convention).
8. Text bound = Home Assistant's `MAX_LENGTH_STATE_STATE` (255).

**Statistics risk (same entity id, different unit/class than the legacy row of
`storage-layout.md` §3a):** presence `noise` gains `sound_pressure` (legacy none;
unit unchanged); an `InfoOnlyAnalog` with an energy/volume unit but **no** metering
word loses its device class (legacy energy + measurement, which Home Assistant
refuses anyway; unit and state class unchanged); a `%s`-format `InfoOnlyAnalog`
loses its unit (text, no statistics). The climate-controller summary's legacy
value type is not recorded in the spec: if it was text, statistics now start on
it (`LC-I.F7-2` shows it).

Out-of-scope findings (not in the diff):

- **Library:** no decoder for `ClimateController.controls` (the demand list, [D]
  p. 46) — `sensor.demand_summary` reads only the documented `demand` field and
  should move into `aioloxone.controls.climate`. `Control` has no generic `decode`
  (each family has its own). The NFC `deviceState` bitmap decoder is in the
  integration as the prompt asked; the library may want it beside `nfc_timestamp`.
- **Spec:** `sensor.md` §1's table lists V/mV/A/mA, §1.1's normalisation table
  omits them (implemented as §1). §1.1 sends every `m3` volume to `water`, so a
  gas meter in m³ with a metering word becomes water (Home Assistant has `gas`).
  `storage-layout.md` §3 lists no row for the message-centre `<uuidAction>` id
  (`sensor.md` §7 names it; built with `unique_ids.primary`). `storage-layout.md`
  §3a gives presence noise no device class, `sensor.md` §10 `sound_pressure`
  (followed `sensor.md`). §7 "the sensor's state is the text" and §5 "a summary
  of how many rooms" are open to reading (decisions 3 and 4).
- **Tooling:** `prove_nonvacuous.sh` runs plain `uv run pytest`, which can rewrite
  the protected `uv.lock` (J-3); it should use `--frozen` (skill file, not mine).

## 7. Shared-file edits

All additive except where named: `strings/en/sensor.json` and `icons/sensor.json`
(own fragments) plus the generated `strings.json`, `translations/en.json`,
`icons.json`; `CHANGELOG.md` (one entry); `LIVE-CHECKS.md` (notes only);
`docs/integration.md` (the sensor row); `tests/fixtures/controls/parity.json`
(states on `a401`, `a601`, `ab01`; a nested Tracker on `ad01`; new `ba01`);
`tests/parity/house.py` (a `messageCenter` section); `scripts/gen_entity_names.py`
and `tests/snapshots/entity_names.json` (new rule rows, two changed rows);
`tests/parity/README.md`; `tests/registry/test_registry.py` and
`tests/registry/test_devices.py` (assertions). **Not touched:** `const.py`,
`quality_scale.yaml`, `tests/quality_scale/ownership.json`, the machinery modules.

## 8. Notes for dependent packages

- **B.12:** read `units.classify_format` / `classify_unit` / `temperature`; the
  description class is `sensor.LoxoneSensorDescription` (with `format_fn`), the
  entity `sensor.LoxoneSensor`; rows go in `energy.SCHEMAS`.
- **B.13:** use `window_contacts.monitored_contacts` and
  `async_create_contact_devices` so the contact set and devices agree; contact
  entities re-key on the contact the way `sensor.LoxoneContactSensor` does.
- **B.16:** the tracker's parsed list is `LoxoneTrackerSensor._entries` (same
  `tracker_entries`); NFC access events must use `historyDate`, never `codeDate`.
- **B.25:** `extra_entities` is not re-planned on a structure change.
- **B.29:** `LoxoneMessageCenterSensor.entries` holds the last fetched entries.
- **Merge:** resolve as the trial merge did (§3).

**BLOCKED:** nothing.

## 9. Owner live checks (after merge, read-only, no command sent)

1. **`F#21` date half** — authenticate once at an NFC reader: "Last access" shows
   that minute in 2026 (not 2065, not 1970); "Codes last changed" does not move.
2. **`LC-I.F9-2`** — enable "Device state" on one reader; note its state and
   `flags` over a day.
3. **`F#17`** — compare a tracker sensor's `entries` attribute with the app's list.
4. **`F#23`** — look at a real `PresenceDetector`'s `states` in a diagnostics dump:
   no `illuminance` / `noise` expected (types and keys only, nothing else enters
   the repo).
5. **`F#24`** — open and tilt one window; the position sensor follows.
6. **`F#25`** — compare a status sensor's `loxone_icon` / `color` with the app.
7. **`F#26`** — note the override reason while a room sits in an override 9–20.
8. **Library `LC-A.12-9`** — when a message-centre entry appears or clears, the
   status sensor follows after one `getEntries/2`.
9. **`LC-R.5a-11`** — review the enabled/disabled bundle on the first build's
   entity list.

## Round 2 (review `B.11-review.md`, verdict CHANGES)

Library still `4c2478b` (step 0 OK). Main **not** merged (the coordinator merges
after F1). New commits, no history rewritten:

```
aa82c16 fix(sensor): review round 1 — failed fetch, unit token, fixed-unit wording, bare F/C
92ed034 test(sensor): review round 1 — message centre paths, contact dedupe, tracker bound
<this>  docs(report): WP-B.11 round 2
```

| # | Status | What changed |
|---|---|---|
| 1 failed fetch drops a newer `changed` | fixed | `_async_resync`: on `LoxoneError`, `continue` once when `changed` moved during the request, else return. Test `test_a_failed_request_still_fetches_a_newer_change` (the refusal held back with `REPLY_DELAY` while a newer `changed` arrives: exactly two requests, status set). |
| 2 message-centre paths | covered | `test_an_identical_changed_sends_no_fetch`; `test_a_removed_message_centre_cancels_its_fetch_and_a_new_one_seeds` (removal mid-request: task cancelled, no state, no error log; a sensor added later seeds from the snapshot and fetches without a new push); `test_a_failed_entries_request_keeps_the_previous_status` now sets a status first, sees exactly one refused request (no retry loop) and the next `changed` asking again. |
| 3 unit from a label | fixed | `units.classify_unit` reads only the **first** token of the unit text; vectors `%.0f Zone A` → no unit, `%.1f °C Zone A` → °C, `%.0f Fenster W` → no unit. |
| 4 fixed-unit wording | fixed | `sensor._fixed` passes no wording (`sensor.md` §2.8); rows that want a class name it. Test over the four presence/absence rows with parent names carrying humidity, battery and CO₂ words. |
| 5 bare `F` / `C` | fixed | `classify_format` returns the temperature row for a first token `F`/`C`, with the unit the library's `temperature_unit` decided; test that it equals `units.temperature()` on both installations. |
| 6 M8, M13 | covered | the window test asserts `monitored_contacts` reports each contact once and no "already exists" / error is logged; the tracker test asserts the 255-character state bound with all entries kept in the attribute. |

**Reviewer mutations** (`b11_mut.py`, re-pointed at this worktree; M3, M4 and M12
re-anchored to the new code, same defects): **all 16 killed** — Re, Rb, M1-M14,
including the four that survived round 1 (M1, M2, M8, M12, M13). Three more for
this round's fixes, all killed: N1 failure ignores a newer `changed`, N2 fixed-unit
rows take the parent's wording, N3 bare F/C not a temperature.

| Command | Result |
|---|---|
| `uv run --frozen pytest -q` | **538 passed, 11 skipped**, 136 snapshots |
| ruff / format / mypy (98 files) / `build_strings --check` / `gen_entity_names --check` | clean |
| `check_coverage.py` | gate passed; `sensor.py` 98 %, `units.py` and `window_contacts.py` 100 % |
| `prek run --all-files` | all pass |
| floor `pytest-ha202611` (2026.11.0) | **538 passed, 11 skipped** |
