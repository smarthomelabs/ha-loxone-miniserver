# WP-B.11: sensor, core (analog, text, NFC, Tracker, window monitor, climate sub-sensors, Miniserver diagnostics)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.11-sensor-core` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.10, WP-A.11, WP-A.12 (merged) |
| Runs in parallel with | all platform WPs, including **B.12** (B.5 split the pending files: you own `tests/parity/pending/sensor.txt`, B.12 owns `energy.txt`); shared only: `sensor.py` imports (B.5 pre-wired `SCHEMAS` in `energy.py` and `health.py` for `sensor.py` to import; do not touch those lines) |
| Size | M (≈ 2 days) |
| Owner | hardware, after merge: NFC sensors read-only on the house (F#21), Tracker (F#17) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.11 -b wp/B.11-sensor-core main
cd ~/github/wt/ha-loxone-miniserver-B.11
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §3.5 (PresenceDetector, NfcCodeTouch), §3.6
(TextState, Tracker, MessageCenter), §3.7 (InfoOnly*), §4.3, R2 §2.4.

## Goal

1. Every non-energy sensor record of your domain in
   `tests/snapshots/entity_names.json` reappears with the same unique id and
   entity id (the energy registers are B.12's).
2. `sensor.py` owns the platform: generic `LoxoneSensor` entity built from
   descriptions; unit, `device_class`, `state_class` and
   `suggested_display_precision` from the control's format via A.8 units
   (`sensor.md` §1 and §11, `foundation.md` §6), never hard-coded English
   names (sub-entities use translation keys; primary entities `name None`).
3. NfcCodeTouch (`sensor.md` §6): `lastuser` sensor (the reader device's main
   entity), `-code_date` ("codes were last changed"), `-history_date`
   ("Last Access", only when that state exists), `-device_state` — a
   **bitmap**, not an enum: state `online`/`offline` from bit 0, the other
   bits as translated `flags` names, diagnostic, disabled by default; bit
   meanings [D], which bits real readers set is `LC-I.F9-2`. Timestamps are
   Unix **milliseconds** (not the 2009 epoch), decoded by one named helper
   that accepts both wire spellings (`F#21` date half and library
   `LC-A.10-4` open; the two dates answer different questions and are never
   merged). `lastcode`/`lasttag`/`events`/`lastid` are **credentials** — the
   library owns the table (`CREDENTIAL_STATES`, surfaced as
   `StructureIndex.credential_state_uuids`, CG-F12-8); they never appear in a
   state, attribute, event payload, log line or diagnostics output, and the
   `events` state's *values* go through the same exclusion list. `lastuser`
   is not a credential (`F#21`).
4. Window monitor (`sensor.md` §9): position sensors `<contact uuid>-state`
   (enum closed/tilted/open, via the library's `parse_window_states`) and one
   sensor per counter the monitor advertises — open and tilted enabled,
   closed/locked/unlocked disabled by default, offline disabled and
   diagnostic; integer counts, no unit and **no device class**,
   `state_class measurement`, on the **monitor's** device, unique id = the
   counter's state uuid (enabled/disabled split is ours, `LC-R.5a-11`).
5. IRoomControllerV2 sub-sensors (`sensor.md` §5): `Override Reason` (enum,
   state uuid, codes 9–20 via `F#26`), `Comfort Temperature`
   (`comfortTemperature`) **and `Comfort Temperature (cool)`
   (`comfortTemperatureCool`)** — both diagnostic temperature sensors.
6. Text (`sensor.md` §3): InfoOnlyText and TextState (icon/colour payload,
   `F#25`). There is **no** `TextInput` sensor: the writable text is the
   `text` domain entity (B.19), not a read-only twin here.
7. Tracker (`sensor.md` §4): keep the sensor(s) listed there for parity; the
   entry list is one text value (`|`-separated lines with `\x14` newlines)
   parsed by the library's `tracker_entries` — the JSON-array claim is [X];
   entries also become events in B.16.
8. ClimateController summary sensor; MessageCenter (`sensor.md` §7): a status
   sensor whose one state is `changed` [D] — whenever `changed` moves
   forward, **exactly one** entries request goes out **through the command
   path (`command()`)**, and a stale request is dropped if a newer `changed`
   is already in flight; no polling; its repair issues belong to B.29. The
   `globalStates.notifications` sensor ("Notifications", the frozen
   `4d53676c-…` id in the snapshot) continues unchanged.
9. Miniserver diagnostics on the hub device: keep-alive (disabled by
   default), software version, traffic in/out, unique ids
   `<serial>-loxone_keep_alive_sensor_uuid`,
   `<serial>-loxone_software_version_uuid`,
   `<serial>-loxone_traffic_inbound` / `_outbound` (byte-for-byte, R8 §3).
   Names via translation keys (the legacy `original_name`s such as "Loxone Last
   Keep Alive Message" explain the entity ids, which must still match).
10. Presence sub-readings (`sensor.md` §10): the structure file lists **no**
    illuminance or noise state on the block, and the community lux/noise
    reports are virtual-analog outputs (§1). Keep the path **guarded**: only
    states that actually exist in the control's `states` map become sensors,
    keyed by their own state uuid (frozen shape), on the detector's device,
    classified by §1.1 (lux → illuminance, dB → sound_pressure). No declared
    exception and no removal: a house that has such a sensor keeps it
    (`storage-layout.md` §3a). Whether any block publishes them is `F#23`
    (open): no test may assert the sensors exist, no doc presents them as a
    feature.
11. Ventilation sub-readings (`sensor.md` §2.8, decided with `fan.md` §5):
    the **whole table is owned here** — override end (`overwriteUntil`),
    reason (`ventReason`), airflow mode (the `mode` id named through
    `ventilation_mode_name`), presence/absence limits, humidity, air quality,
    temperature and the service message (`controlInfo`) — with the unique id,
    class, unit and enabled flag of each row exactly as the table says.
    `speed` is the fan's domain property and gets no row; the presence input
    is B.13's binary_sensor.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/sensor.md` — numeric sensors from virtual analog states, text
  sensors, enum sensors, room/climate sub-sensors, the NFC reader and its credential
  rules, the message centre, the hub diagnostics (frozen ids), window-monitor counters,
  presence sub-readings, attributes.
- `docs/spec/entities/sensor.md` §2 belongs to B.12; do not implement it here.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.
### Code from earlier WPs

`aioloxone.controls.inputs` (InfoOnly*, TextState, TextInput),
`.security` (NfcCodeTouch, PresenceDetector, Tracker), `.shading`
(WindowMonitor, `parse_window_states`), `.climate` (RoomControllerV2 states,
ClimateController, `ventilation_mode_name`), `.system` (MessageCenter,
notifications), `aioloxone.structure` units (A.8) and
`StructureIndex.credential_state_uuids` (CG-F12-8);
B.5 modules; `sensor.py` stub with pre-wired imports; B.3 harness
(`loxone_harness`).

## Deliverables

- `custom_components/loxone_miniserver/sensor.py`: `SCHEMAS` plus the
  pre-wired `SCHEMAS` imports from `energy.py`/`health.py`, the generic
  description-driven entity, the NFC, text, window, IRC, ventilation
  sub-reading, notifications, MessageCenter and Miniserver-diagnostic
  descriptions; `PARALLEL_UPDATES = 0` (`foundation.md` §3: a read-only
  platform updates in parallel).
- `strings/en/sensor.json` (sub-entity names, enum states for override
  reason and window position, NFC names, diagnostic names);
  `icons/sensor.json` (state icons for window position; `icons.json` is the only
  place an icon is set — and check every MDI name exists before shipping it, two
  legacy ones did not).
- `tests/platforms/test_sensor.py` + snapshot (core part; B.12 uses
  `tests/platforms/test_sensor_energy.py`).
- Empty and delete `tests/parity/pending/sensor.txt` (every core record of
  your domain; the energy ones are in B.12's `energy.txt`)
  (whichever of B.11/B.12 merges last deletes the file).
- `tests/parity/declared_exceptions/sensor.yaml` (create if B.5 did not; the
  §2.6 declared exceptions are B.12's rows — you list only what §10/§4
  actually declares, which today is nothing).

## Parity target

Every core `sensor` record of your domain in
`tests/snapshots/entity_names.json` (the file is the oracle; do not copy ids
here). The frozen shapes to reproduce: WindowMonitor counters (`<state uuid>`)
and contact positions (`<contact uuid>-state`), NfcCodeTouch `<uuidAction>`
plus `-code_date`/`-device_state`/`-history_date`, the Miniserver
`<serial>-loxone_*` diagnostics (keep-alive disabled), Tracker `<uuid>` and
the nested alarm sensor, IRCv2 `Comfort Temperature` (+ the new cool row,
improvement not parity), the ventilation §2.8 rows, InfoOnlyAnalog,
InfoOnlyText, TextState, ClimateController, MessageCenter and Notifications.
No TextInput row, no presence illuminance/noise parity row.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Value stream decoded via `analog_value`; −1 = no reading until the library's WP-F.12 **public-API row** lands (interface regeneration, per `sensor.md` §1) — the integration inherits the decoder and adds **no −1 rule of its own** (`foundation.md` §6) | [D]/[I] | `sensor.md` §1, `foundation.md` §6 | `analog_value` | – |
| Unit / device class from format tokens and `msInfo.tempUnit` | [D] formats, [I] mapping | `sensor.md` §1.1, `foundation.md` §6 | A.8 units + `match_sensor_description` equivalent | – |
| NFC `codeDate` / `historyDate` are Unix ms, both wire spellings | [D] v17, [O] partly | `sensor.md` §6 | A.10 `nfc_timestamp` | `F#21` (open half), library `LC-A.10-4` |
| `lastcode`/`lasttag`/`events`/`lastid` are credentials | [D]/[O] | `sensor.md` §6, `foundation.md` §10 | `CREDENTIAL_STATES` via `StructureIndex.credential_state_uuids` (CG-F12-8) | – |
| `deviceState` bitmap (bit 0 offline, 1 dummy, 2 NFC unavailable) | [D] bits, [I] real usage | `sensor.md` §6 | (this package) | `LC-I.F9-2` |
| Tracker entries `\|`-separated, `\x14` newlines; JSON-array claim is [X] | [D] shape | `sensor.md` §4 | `tracker_entries` | `F#17` (open) |
| TextState icon payload | [I] | `F#25` | A.9 | `F#25` |
| Override reasons 9–20 | [I] | `F#26` | A.11 enum | `F#26` |
| MessageCenter resync: one request per `changed` advance, via `command()` | [D] + [I] args | `sensor.md` §7 | `command()` path | library `LC-A.12-9` (+ `LC-R.5a-10`) |
| Presence illuminance/noise: guarded, only states that exist | [X] for the block, [I] publication | `sensor.md` §10 | §1 classification | `F#23` (open) |
| Window states (`parse_window_states`); counters no class, monitor device | [D] | `sensor.md` §9 | `parse_window_states` | `F#24`, split `LC-R.5a-11` |

## Tests

- Parity: every core id of your domain, with the entity ids and disabled
  flags the specs freeze.
- Units: `%.1f°C` → °C temperature measurement; `%.0fkWh` style formats
  are B.12; a `°F` installation; non-numeric formats → no state class;
  `analog_value`'s −1 → no state.
- Unknown until the first value for every sensor.
- NFC: push `codeDate` ms → timestamp; push `lastcode` → no state,
  attribute, log record or event contains it (caplog at DEBUG + bus
  listener + `hass.states.async_all()` scan), including the `events`
  state's value; `device_state` bitmap → online/offline + translated flags.
- Window position enum via `parse_window_states`; counters on the monitor's
  device, no device class, disabled flags per §9.
- MessageCenter: two `changed` pushes in quick succession → exactly one
  entries request, sent through the command path; no timer-based polling.
- Ventilation §2.8 rows appear for the states the fake pushes; the fan keeps
  no shadow attributes for them.
- Presence guard: a detector **without** lux/noise states gets no such
  sensor; one with an added analog state gets it keyed by that state uuid.
- Override reason enum states are translation keys; comfort-cool sensor
  exists beside comfort temperature.
- Miniserver diagnostics on the hub device with serial-prefixed ids.
- Snapshot.
- **Non-vacuity:** expose `lastcode` as an attribute; treat NFC dates as
  seconds; make the presence path unguarded (create sensors for states that
  never arrived); poll MessageCenter on a timer instead of on `changed`;
  record failing tests.

## Documentation

CHANGELOG (the presence lux/noise wording: the path is guarded, not a
feature; MessageCenter resync); `LIVE-CHECKS.md` carry F#17, F#21, F#23
(still open — guarded path), F#24, F#25, F#26 and the new
`LC-I.F9-2`, `LC-R.5a-11` references.

## Out of scope

Energy registers (B.12), `/jdev/sys/info` health sensors (B.29,
`health.py`), NFC access events and Tracker events (B.16), MessageCenter
repair issues (B.29), weather sensors (B.23).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  checkout and package listed in `AGENTS.md`, and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`; never
copy the private structure file. Commits `feat(sensor): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

No `Signed-off-by`.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: CI runs min/latest/beta per the root CI workflow; the local venvs
# named in docs/rework/prompts/README.md run this suite on the pinned Home
# Assistant versions when they are present.
```

## Report

README §4.8, plus the parity outcome (reproduced / declared), the
Structure File v17 finding for PresenceDetector, and any unit or state
class that differs from the legacy value for the same entity id (statistics
risk, R8 §2.1).
