# WP-B.13 report: the binary_sensor platform

Branch `wp/B.13-binary-sensor` off `main` `58c4c28` (the WP-B.12 merge), worktree
`~/github/wt/B.13/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.13/aioloxone`. Not pushed, not merged.

**Library ref.** Step 0 green at the start and again at the end:
`scripts/check-aioloxone-ref.sh` → `OK: aioloxone resolves to
~/github/wt/B.13/aioloxone at 6c0b7712dc6eec09fcc1ad4f737c9811810260a5 ==
~/github/aioloxone@main`. No library change was needed: everything this package
reads already exists there.

Prerequisites confirmed on `main`: B.5's `registry.py`, `entity.py`,
`unique_ids.py`, `platform_setup.py`, `window_contacts.py` and
`devices.contact_device_info`; B.11's decision to leave the ventilation
`presence` state to this platform, plus the shared
`locked`/`locked_by`/`lock_reason` attributes; B.12's sensor work (merged);
A.11's `aioloxone.controls.security` (`SmokeCause`, `smoke_causes`,
`SMOKE_CAUSE_BITS`) and `inputs` (`digital_value_is_on`, `infer_digital_kind`,
`DigitalKind`); A.12's `shading` window helpers (`parse_window_states`,
`window_position`, `window_unlocked`, `has_lock_info`); `binary_sensor.py` and
`tests/parity/pending/binary_sensor.txt` were stubs waiting for this package.

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/binary_sensor.py` | the delivered platform: `PARALLEL_UPDATES = 0`, `SCHEMAS = (*_OWN, *health.SCHEMAS)`; `LoxoneBinarySensorDescription` and the one `LoxoneBinarySensor`; rows `DIGITAL_STATUS` (`InfoOnlyDigital`), `PRESENCE_DETECTOR`, `SMOKE_ALARM`, four generated cause rows, `VENTILATION_PRESENCE`, `CONTACT`, `LOCK`; named helpers `inferred_device_class`, `reported_causes`, `smoke_device_class`, `_alarm_causes`, `_digital` (the shared decoder), `_contact_is_open`, `_contact_is_unlocked`, `_contact_attributes`; the two classes that do not fit the generic entity (`_LoxoneContactSensor`, `LoxoneContactLockSensor`) and `_ContactLocks`; `extra_entities` for the contact devices and the lock ids a takeover left; `ATTR_DEVICE_TYPE_SUB` on every digital row |
| `custom_components/loxone_miniserver/const.py` | `ATTR_DEVICE_TYPE_SUB = "device_type_sub"` |
| `strings/en/binary_sensor.json` (+ generated `strings.json`, `translations/en.json`) | `presence`, `lock`, `cause_smoke`, `cause_water`, `cause_temperature`, `cause_arc_fault`, and `smoke_alarm.state_attributes.alarm_cause` with the attribute's own name and **no** per-value `state` entries — Home Assistant's backend translates the value of one attribute, not an item of a list (the frontend was not checked), so the list carries the library's cause names and `LC-B.13-3` asks whether one translated value would be the better shape |
| `tests/platforms/test_binary_sensor.py`, `tests/platforms/snapshots/test_binary_sensor.ambr` | 50 tests (25 functions, seven parametrised) on the fake Miniserver, one whole-picture snapshot of 17 entities × (registry entry + state) = 34 records |
| `tests/fixtures/controls/B.13.json` | synthetic overlay, `0000…d5xx`/`d6xx`/`d7xx` families, described in the test module's docstring |
| `scripts/gen_entity_names.py`, `tests/snapshots/entity_names.json` | the generator learned the smoke causes (`CAUSE_SOURCE`, `CAUSE_LABELS`); four frozen cause records added to the oracle |
| `tests/fixtures/controls/parity.json`, `tests/parity/house.py`, `tests/parity/README.md` | the parity house's detector now carries `details.availableAlarms: 15` and a live `alarmCause` state, and its window monitor reports a lock bit, so the four cause records and the `-lock` record are produced by the parity run |
| `tests/parity/pending/binary_sensor.txt` | deleted: every binary_sensor record is produced |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | `binary_sensor.SCHEMAS` joins the delivered-rows assertion (plus the front-door contact in the matched set); the dummy suites keep their binary-sensor read row like the other delivered platforms |
| `tests/test_unique_ids.py` | one frozen case per smoke cause, so every id in the oracle is covered |
| `LIVE-CHECKS.md`, `CHANGELOG.md`, `docs/integration.md` | WP-B.13 section with two new ids; Unreleased entry; the `binary_sensor` row of "Supported functionality" |

Commits (`git log --oneline main..`):

```
<this>  docs(report): WP-B.13 report
2dc49cb test(binary_sensor): cover the contact and cause paths that were dead
9f2e10d feat(binary_sensor): digital states, presence, smoke causes and contacts
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched; **no
owner patch**. Nothing contacted the Miniserver or Home Assistant of the owner.

## 2. What the platform builds

| Row | Control and state | Unique id | Reading |
|---|---|---|---|
| `DIGITAL_STATUS` | `InfoOnlyDigital` → `active` | `<uuidAction>` | `digital_value_is_on`, class inferred from the block's own on/off texts, else its category, else none |
| `PRESENCE_DETECTOR` | `PresenceDetector` → `active` | `<uuidAction>` | same decoder, class `presence`; its other states never become entities |
| `SMOKE_ALARM` | `SmokeAlarm` → `level` | `<uuidAction>` | on at 1 (pre-alarm) and 2 (main alarm); class from the causes the block can report |
| cause rows (4) | `SmokeAlarm` → `alarmCause` | `<uuidAction>-cause_<name>` | one bit of the live mask; diagnostic, off by default; only for causes `details.availableAlarms` lists |
| `VENTILATION_PRESENCE` | `Ventilation` → `presence` | `<presence state uuid>` | only when the block advertises that state (B.11 left it here) |
| `CONTACT` | `WindowMonitor` → `windowStates`, per contact | `<contact uuid>-window` | on when tilted or open; unavailable when that contact reports offline |
| `LOCK` | same state, per contact | `<contact uuid>-lock` | on while unlocked; built only once that contact has reported a lock bit, or rebuilt when the registry already holds the id |

Cause names are the library's own words: `smoke`, `water`, `temperature`,
`arc_fault`. Nothing here invents a spelling: `key` and `translation_key` are
`cause_<name>`, the format is registered in B.5's new-id table
(`unique_ids.NEW_SUFFIXES`: `("-cause_{name}", "SmokeAlarm")`, owned by B.13), so
`unique_ids.py` and the takeover docs inherit it, and
`tests/test_unique_ids.py` carries one frozen case per cause.

**Choices the prompt left open**, made here (the cause names are since review round 2 an integrator ruling in `binary_sensor.md` §3, not a free choice): the cause names read "Smoke
cause", "Water cause", "Temperature cause", "Arc fault cause" (the spec forbids
inventing `smoke_` or `-cause-ArcFault` but not the wording); "Presence" and
"Lock" for the two named rows; and enabled-by-default — the four cause sensors are
off by default, everything else this platform builds is on. **No
`icons/binary_sensor.json`**: every row here carries a device class, whose icon
Home Assistant supplies, and the one shape that can end up class-less (an
`InfoOnlyDigital` whose wording table does not match) has no translation key to
hang an icon on and must not get an `_attr_icon`.

Deliberately **not** built, each with a test: the `Ventilation` presence does not
come back as a `state` or as a fan attribute; a lockable control gets no
`<uuidAction>-locked` sensor — `locked`/`locked_by`/`lock_reason` stay shared
attributes (`F#28`); a `WindowMonitor` block without `windowStates` builds
nothing; a contact the monitor does not report is not invented; and no
`PresenceDetector` sub-reading becomes a sensor (`F#23`).

`device_type_sub` is new: the frozen legacy `device_type` label stays what it was
(`digital_sensor` for the digital family, `WindowMonitor` for the window-monitor
entities — `foundation.md` §9, and both spellings are in the platform snapshot) so
takeover filters keep matching, and the real kind goes beside it
(`InfoOnlyDigital`, `presence`, `smoke`). It is naming material, so it is in
`_unrecorded_attributes` along with the other shared attributes — on the state for
filters, never in the recorder.

## 3. Parity

`tests/parity/pending/binary_sensor.txt` is gone and
`test_the_integration_matches_the_frozen_identity_list` passes: all 10
`binary_sensor` records of `tests/snapshots/entity_names.json` are produced with
the frozen unique id, entity id, `has_entity_name`, `original_name` and
`disabled_by_default`. Six were already frozen by the takeover work; four are new
(§5 says why).

| Record | Shape | Done |
|---|---|---|
| `…4001` `InfoOnlyDigital` → `binary_sensor.hallway_front_door_contact` | `<uuidAction>`, main entity | yes |
| `…a901` `PresenceDetector` → `binary_sensor.hallway_hall_presence` | `<uuidAction>`, main entity | yes |
| `…aa01` `SmokeAlarm` → `binary_sensor.hallway_hall_smoke` | `<uuidAction>`, main entity, unnamed | yes |
| `…aa01-cause_smoke` → `…hallway_hall_smoke_smoke_cause` | **new frozen format**, "Smoke cause", diagnostic, off by default | yes |
| `…aa01-cause_water` → `…hallway_hall_smoke_water_cause` | ditto, "Water cause" | yes |
| `…aa01-cause_temperature` → `…hallway_hall_smoke_temperature_cause` | ditto, "Temperature cause" | yes |
| `…aa01-cause_arc_fault` → `…hallway_hall_smoke_arc_fault_cause` | ditto, "Arc fault cause" | yes |
| `…ab02` `Ventilation` → `binary_sensor.hallway_ventilation_presence` | the `presence` **state** uuid, named "Presence" | yes |
| `…a611-window` → `binary_sensor.office_window` | contact uuid + `-window`, main entity of the contact device | yes |
| `…a611-lock` → `binary_sensor.office_window_lock` | contact uuid + `-lock`, named "Lock" | yes |

The four cause records were added to the oracle from the generator, not by hand:
`scripts/gen_entity_names.py` now walks `smoke_causes(availableAlarms)` for the
parity detector, so the oracle stays reproducible from the fixture. That needed
`details.availableAlarms: 15` and a live `alarmCause` state in
`tests/fixtures/controls/parity.json`, and the same bit is why
`tests/parity/house.py` now answers a window monitor's `windowStates` with `16`
(unlocked): without a lock bit the frozen `…a611-lock` record cannot be produced
at all. Both are fixture changes in the parity house only; no frozen record was
rewritten.

## 4. Verification

All from a clean tree at `2dc49cb`, after the non-vacuity runs had reverted.

| Command | Result |
|---|---|
| `bash scripts/check-aioloxone-ref.sh` | OK — `6c0b771` == library `main`, at the start and at the end |
| `uv sync --frozen` | OK, `uv.lock` untouched (`git status` clean afterwards) |
| `uv run --frozen pytest -q` | **875 passed, 11 skipped**, 348 snapshots passed |
| coverage (same run) | **`binary_sensor.py` 100 %** (195/195 statements, all branches), `TOTAL 3261 8 688 8 → 99 %` |
| `uv run --frozen python scripts/check_coverage.py` | gate passed for 46 modules; **`binary_sensor.py` 100.00 (195/195)** |
| `uv run --frozen mypy` | Success: no issues found in 106 source files |
| `uv run --frozen python scripts/build_strings.py --check` | `strings.json` and `translations/en.json` up to date |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `tests/snapshots/entity_names.json` up to date |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean (run through the `prek` hooks) |
| `uv run --frozen prek run --all-files` | **all hooks pass** (ruff, mypy --strict, gitleaks, protected files, aioloxone ref, guard parity, agent files, fast pytest) |
| floor row `PYTHONPATH=../aioloxone/src:. $D/pytest-ha202611 -q` (HA 2026.11.0) | **875 passed, 11 skipped**, ref-checked first |
| `$D/pytest-ha2026.11b`, `$D/pytest-ha2026.9` | **not runnable**: those two prebuilt venvs still carry the retired `pytest-homeassistant-custom-component` import (`ModuleNotFoundError: No module named 'pytest_homeassistant'` in `tests/conftest.py:62`), the gap `docs/development.md` "Local Home Assistant venvs" describes. Pre-existing and unrelated to this package; CI's matrix rows cover them |
| hassfest, the `.github` matrix | not run here (CI's) |

One note on the whole-picture snapshot: `snapshot_platform` refuses disabled
entities, so that one test runs under `entity_registry_enabled_by_default` and
shows all 17 sensors of the overlay house (16 of the at-setup inventory plus the
lock sensor the pushed report brings). The off-by-default state of the cause
sensors is pinned where it belongs — the cause test asserts
`disabled_by_default` and `entity_category`, and the parity oracle compares it
byte for byte against the frozen records.

## 5. Non-vacuity

Each run with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` against the
committed tree: the named test fails with the defect applied and passes again
after the revert. d1–d4 are the four the prompt asks for; the last two rows were
needed again after the second commit and are the same runs on the final tree.

| # | Defect reintroduced | Test | Script output |
|---|---|---|---|
| d1 | a digital sensor starts *off* instead of unknown | `test_nothing_reported_yet_means_unknown_everywhere` | `Non-vacuous: … fails with d1_unknown_is_off.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.24s).` |
| d2 | the text `"0"` reads as on | `test_a_digital_value_is_read_by_the_shared_decoder` | `Non-vacuous: … fails with d2_text_zero_is_on.patch applied (1 failed, 4 passed, 5 warnings in 0.90s), passes without it (9 passed, 5 warnings in 1.38s).` |
| d3 | the contact's lock sensor is built up front, without a lock bit | `test_the_lock_sensor_appears_only_with_a_lock_bit` | `Non-vacuous: … fails with d3_lock_sensor_up_front.patch applied (1 failed, 5 warnings in 0.31s), passes without it (1 passed, 5 warnings in 0.26s).` |
| d4 | an invented `<uuidAction>-locked` row per lockable control | `test_a_lockable_control_never_grows_a_locked_sensor` | `Non-vacuous: … fails with d4_locked_sensor_per_control.patch applied (1 failed, 5 warnings in 0.28s), passes without it (1 passed, 5 warnings in 0.29s).` |

Also pinned by tests that fail the same way on the same kind of defect, proved
during development: reading the live `alarmCause` mask as the *existence* of a
cause sensor (the inventory test), a cause class guessed as `smoke` for any mask
(the class tests), a contact treated as closed instead of unavailable when its
field is `0`, and the frozen contact/cause ids themselves
(`tests/test_unique_ids.py::test_every_snapshot_id_is_covered_by_a_frozen_case`
fails the moment the oracle grows without a case).

## 6. Evidence

- [D] Structure File v17, as cited by `docs/spec/entities/binary_sensor.md`:
  `InfoOnlyDigital` p. 71, `PresenceDetector` p. 113, `SmokeAlarm` p. 120–122
  (`level` 1 = pre-alarm, 2 = main alarm; `details.availableAlarms` and the live
  `alarmCause` mask on the same bit table; an unreadable mask claims no cause),
  `Ventilation` p. 96–97 (`presence` among the states), `WindowMonitor` p. 142
  (`details.windows` list, three-way position, lock bits). Every command, bit
  table and mask decode comes from the library
  (`inputs.digital_value_is_on`, `inputs.infer_digital_kind`,
  `security.smoke_causes`, `shading.window_position`/`window_unlocked`/
  `has_lock_info`), not from a copy here.
- [D] The parity oracle: 10 `binary_sensor` records — 6 frozen by the takeover work
  and 4 new `<uuidAction>-cause_<name>` records added here (`git diff 58c4c28 --
  tests/snapshots/entity_names.json`: four added, none rewritten), produced with
  their ids, names and `disabled_by_default` unchanged.
- [O] The on/off wording table and the window bit reading are the library's, from
  earlier WP-A captures and owner rulings; this package only maps the resulting
  `DigitalKind` and `WindowPosition` values onto Home Assistant classes.
- [I], each behind a named helper and each already on the open list:
  `inferred_device_class` → `F#16` / library `LC-A.9-6` (an unknown phrase gives
  **no** class, never a guessed one); `reported_causes` reading the static
  `details.availableAlarms` → `F#16` (asked again as `LC-B.13-1`); cause pushes
  while idle and several bits at once → `LC-I.F9-4`; a Gen-2 ventilation really
  pushing `presence` → `LC-I.F9-5`; a taken-over house still holding the dropped
  `<uuidAction>-locked` id or a `fan.*` ventilation presence → `LC-I.F7-2`;
  window bit meanings and the lock-bit-without-closed case → `F#24` / library
  `LC-A.10-3`; `jLocked` shapes behind the attributes this platform refuses to
  turn into a sensor → `F#28`.
- **New live-check ids** (drafted, not run — no hardware was contacted):
  - `LC-B.13-1` — does a detector's live cause mask ever name a cause its detail
    does not list? It settles whether the cause *sensors* are complete, since
    they are created from `availableAlarms` while the `alarm_cause` attribute
    comes from the live mask.
  - `LC-B.13-2` — does a window monitor re-report its lock bits on connect? It
    settles whether the lock sensor appears without someone unlocking first.

## 7. Decisions, deviations and owner follow-ups

Decisions taken here (each argued in the code docstrings):

- **Cause sensors exist per `availableAlarms`, not per live mask.** A house of
  detectors does not need four cards each, and an entity that appears and
  disappears with a transient value is worse for the owner than one that is
  simply off. The live mask still decides their state and the `alarm_cause`
  attribute, so the attribute can name a cause that has no entity — the gap
  `LC-B.13-1` asks about.
- **The smoke main sensor is unnamed** (`translation_key="smoke_alarm"` with
  only `state_attributes` in strings). The frozen record for `…aa01` has
  `original_name: None`, so the name belongs to the device; this follows
  B.11's `fan.ventilation` and climate's `room_controller`, the same pattern
  for "an entity that needs an attribute name but no entity name".
- **The lock sensor waits for a lock bit** (`_ContactLocks`). An always-present
  lock card on a window that never reports lock state is noise, and Home
  Assistant would show it as unknown forever. The takeover path is preserved: if
  the registry already holds `<contact uuid>-lock`, it is rebuilt at setup and a
  later lock bit adds no second one.
- **Contact entities ride the contact's device**, keyed on the contact uuid, with
  the reporting monitor as the `monitor` attribute; the offline code `0` means
  *unavailable*, not off and not unknown, because "we cannot see this contact"
  is not a statement about the window.
- **`device_type_sub`** keeps the frozen label stable while the real kind becomes
  filterable; excluded from the recorder, so history is unchanged.
- **Naming and enabled-by-default** are decided above (§2; the cause names by the round-2 integrator ruling in `binary_sensor.md` §3), as is
  the absence of an icons file.
- **One line removed, one guard removed by mistake.** The `_seen` short cut in
  `already_exists` could not be reached by any house (`monitored_contacts` hands
  each contact over once), so the second commit deletes it. The cause row's "no
  mask yet" guard was deleted here on the claim that the mask is that row's only
  state — **that claim was false**: every entity of a control also follows its
  `jLocked` (`foundation.md` §5), so the decision runs on pushes that are not a
  mask, and without the guard the cause sensor raised `KeyError('alarmCause')`
  (review finding 1). Round 2 restores the guard, drops the claim from the
  docstring and adds
  `test_a_lock_push_before_the_first_mask_leaves_the_cause_unknown`; with it
  `binary_sensor.py` is still 100 % line and branch from its own suite.

Deviations from the prompt: none in scope. Everything the prompt listed is
delivered, in one platform file, with the fake Miniserver and the real `hass`
fixture. Six things are worth the owner's eye:

1. **Parity fixture changes.** `tests/fixtures/controls/parity.json` gained
   `details.availableAlarms: 15` and a live `alarmCause` state, and
   `tests/parity/house.py` now answers a window monitor's `windowStates` with
   `16`. These make four frozen cause records and the frozen `-lock` record
   producible; if the owner prefers the parity house to stay exactly as captured,
   the alternative is four cause records and the `-lock` record marked as
   "not producible by the fake house", which is weaker evidence.
2. **The two stale prebuilt venvs** (`venv-ha202611b`, `venv-ha20269`) still
   import the retired plugin, so only the 2026.11.0 floor row could be run
   locally. Refreshing them is a tooling job outside this package.
3. **`F#16` is load-bearing for looks, not correctness.** Until the wording table
   is checked on real blocks, an `InfoOnlyDigital` whose on/off text is unknown
   publishes a card with no icon-class. `LC-B.13-1` and `F#16` stay open; nothing
   here should be treated as hardware-verified behaviour.
4. **Which `device_type_sub` wording is the rule?** (Corrected at merge: the conflict
   the review raised is that the code writes `InfoOnlyDigital` for a plain digital
   row while `binary_sensor.md` §1 says `digital`.) Within it, `foundation.md` §9 states the
   digital-family rule twice, in two shapes: the `InfoOnlyDigital` row reads
   "`digital_sensor` (with the real type in `device_type_sub`)", which puts the
   structure-file type there, while the `PresenceDetector` and `SmokeAlarm` rows read
   "`digital_sensor` / `presence`" and "`digital_sensor` / `smoke`", which put a
   refinement word there. The platform ships both shapes, one per row —
   `InfoOnlyDigital` on a plain digital row (snapshot lines for `…d641`, `…d642`,
   `…d644`), `presence` and `smoke` on the two rows that name them — because that is
   what §9 literally says. An automation cannot be written against an attribute whose
   shape depends on which row the author meant. If you want one shape, say which: it
   is a spec change and a snapshot change, not a code tweak, and taken-over
   automations filter on it.
5. **Is a class read off English words acceptable at all?** An `InfoOnlyDigital`
   block's device class comes from the library's `infer_digital_kind`
   (`aioloxone/controls/inputs.py:196-251`), which matches English phrases as
   substrings of the block's `text.on`/`text.off` pair and its category name
   (`LC-A.9-6`). A block worded in another language gets no class; a substring match
   can also hit inside a longer word. `device_type_sub` is not affected (it is a fixed
   string per row), and a smoke detector's class comes from its cause bits, not from
   wording. Choose: accept "no class for wording we cannot read" and say so in
   `docs/integration.md`, or have the library replace the substring/English table.
6. **A taken-over smoke detector can arrive in another class.** `binary_sensor.md` §3
   classes the main sensor by the causes its block reports, so a detector that reports
   water only is `moisture`, over-temperature only is `heat`, arc fault only is
   `problem`. `storage-layout.md` §3a freezes the legacy contract for the same entity
   as `"<uuidAction>" smoke alarm | binary_sensor | smoke`, and that table is what the
   takeover parity data is built from (E-22: B.30's `entity_contract`, tested by C.7).
   So a house whose detector reports exactly one non-smoke cause sees the class of an
   existing entity change under it — the icon and any automation filtering on
   `device_class` with it — while a house whose detector reports several causes keeps
   `smoke` because the ambiguous row now falls back to the family class. Say which
   rule wins for a taken-over entry: §3's per-cause class (what ships now), or §3a's
   `smoke` for that one entity, which would need a spec change before code.

## 8. Review round 2

Round 1 (`f394157`) came back with nine findings. Each behaviour fix is its own
commit with a regression test that was seen to fail with the defect put back; the
quoted line is that test's own failure output. The docs findings are separate commits
because they change no behaviour.

| # | Finding (severity) | Commit | Proof: failing line before the fix |
|---|---|---|---|
| 1 | Cause sensor crashed when a non-mask state arrived first (HIGH) | `f34e229` | `E KeyError: 'alarmCause'` in `test_a_lock_push_before_the_first_mask_leaves_the_cause_unknown`; `prove_nonvacuous.sh` then reported *fails with `defect1-cause-guard.patch` applied … passes without it* |
| 2 | An open or tilted contact still read locked (MEDIUM) | `9dba81e` | `E AssertionError: the last report is tilted: §4 reads unlocked` / `E assert 'off' == 'on'` in `test_several_lock_reports_build_one_lock_sensor` |
| 3 | The detector's own alarm states were missing (MEDIUM) | `4011d4f` | `E KeyError: 'timeServiceMode'` in `test_the_detectors_own_alarm_states_stay_attributes` |
| 4 | An unreadable or shared cause mask read `safety` (MEDIUM) | `1b91b89` | `E AssertionError: assert <BinarySensorDeviceClass.SAFETY: 'safety'> is <BinarySensorDeviceClass.SMOKE: 'smoke'>` for `…d631` (two causes) and `…d651` (none) |
| 5 | Cause display names not in the spec (LOW) | `d012dc3` | docs only: the four names go next to the cause table in `binary_sensor.md` §3, tagged as the integrator ruling of 2026-11-15, legacy had none |
| 6 | A short contact report was silent (LOW) | `8405849` | `E AssertionError: 1 log line per monitor, not per contact` / `E assert 0 == 1` in `test_a_short_contact_report_is_logged_once_per_monitor` (three contacts, two short updates) |
| 7 | `alarm_cause` was not translatable, and said it was (LOW) | `668c17f` | `E assert ['Smoke'] == ['smoke']` in `test_the_cause_attribute_carries_the_library_names_not_labels`, with `cause.value` mutated to a prettified label |
| 8 | Docs and comments that do not match the code (LOW) | `6609e81` `b1f09ed` `7a87b62` `bf83fef` `b1a481d` and the other docs commits of the round | no behaviour to prove; see §7 of this report and those commit messages |
| 9 | Two owner questions (no change invented) | this report | recorded as §7 items 4 and 5 |

Finding 4 also moves the parity house, in the safe direction: its detector
advertises all four causes (`details.availableAlarms: 15`), so its main sensor now
reads `smoke`, which is what `storage-layout.md` §3a freezes for `<uuidAction>`.
No parity test compares binary-sensor classes — only the energy contract compares
classes today — so this agreement is stated here rather than proven by a test, and
§7 item 6 asks the owner what should happen to the opposite case: a detector
reporting exactly one non-smoke cause.

Three of those deserve more than a table cell.

**Finding 1 was a deleted guard, not a missing one.** The round-1 commit had removed
the "no mask yet" test from `_cause_is_on` on the claim that the mask is that row's
only state. That claim is false — every entity of a control also follows `jLocked`
(`foundation.md` §5) — so the first `jLocked` push raised `KeyError`. The guard is
back, the claim is gone from the docstring, and `jLocked` is now a state of the
Kitchen detector in `tests/fixtures/controls/B.13.json` so the case stays reachable.

**Finding 2 changed what the sensors say, not only when.** Position wins over the
lock bits: a contact reporting `OPEN` or `TILTED` cannot be locked, so
`_contact_is_unlocked` answers *unlocked* before it looks at bit 1 or 2 (§4). One
shipped expectation moved with it — `binary_sensor.study_window_lock` now reads `on`
after a tilted report in `tests/platforms/snapshots/test_binary_sensor.ambr`. The
same commit covers the mirror case the review did not name: a contact the monitor
stops reporting stays **unavailable** instead of falling through to *unlocked*, which
is what the `None` return means.

**Finding 7 ended in a deletion.** Home Assistant translates the value of one
attribute (`…state_attributes.<attribute>.state.<value>`; `helpers/template/states.py`
returns anything that is not a string or an Enum unchanged), so the backend never translates a list. Whether the frontend translates list
items one by one was not checked (the frontend is not in the venv); the four `state`
entries written in round 1 are removed until `LC-B.13-3` settles the shape. They
are gone; the list carries the library's names verbatim, the spelling the frozen
`<uuidAction>-cause_<name>` ids use; `LC-B.13-3` asks on hardware whether the
attribute ever holds more than one name at once, because if it does not, one
translated value is the better shape.

Finding 3 kept `level` and `timeServiceMode` as raw numbers: aioloxone has no decoder
for pre-alarm versus main alarm and no exported name for its infinite service mode,
and rule 3 says no protocol code here. The three digital attributes do go through
`digital_value_is_on`, so `"0"` is off and an unreadable value is absent rather than
invented.

## 9. Verification (round 2)

Same commands as §Verification above, re-run on the last commit of this round; the
three additions the fix prompt asked for are included. The exact last lines follow,
from the runs, not from memory.

```
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date

$ uv run --frozen python scripts/build_strings.py --check
generated translations and icons are up to date

$ uv run --frozen python scripts/check_coverage.py
99.29    235/235  custom_components/loxone_miniserver/binary_sensor.py
Coverage gate passed for 46 modules.

$ uv run --frozen prek run --all-files
… (every hook Passed) …
fix end of files........................................................Passed
trim trailing whitespace.................................................Passed
ruff check................................................................Passed
ruff format...............................................................Passed
Detect hardcoded secrets..................................................Passed
mypy --strict.............................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG)....Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4)......Passed
guard parity (scripts/guard/* against PARITY.sha256)......................Passed
agent files in sync with AGENTS.md........................................Passed
agent files meta test.....................................................Passed
pytest (fast subset, no network)..........................................Passed

$ uv run --frozen pytest
--------------------------- snapshot report summary ----------------------------
348 snapshots passed.
=========== 881 passed, 11 skipped, 7 warnings in 123.78s (0:02:03) ===========

$ scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q
OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/B.13/aioloxone at
6c0b7712dc6eec09fcc1ad4f737c9811810260a5 == /Users/alexandergeeraerts/github/aioloxone@main
348 snapshots passed.
881 passed, 11 skipped, 8 warnings in 124.11s (0:02:04)

$ git status --porcelain
(empty)
```

`binary_sensor.py` is 235/235 lines with two partial branches, 541->550 and 543->545 (`check_coverage.py`
above, corrected at merge); the platform's own suite is 56 tests. Nothing here was run against real
hardware: `LC-B.13-1`, `LC-B.13-2` and the new `LC-B.13-3` are drafted, not executed.
