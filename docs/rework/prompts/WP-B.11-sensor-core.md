# WP-B.11: sensor, core (analog, text, NFC, Tracker, window monitor, climate sub-sensors, Miniserver diagnostics)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.11-sensor-core` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.10, WP-A.11, WP-A.12 (merged) |
| Runs in parallel with | all platform WPs, including **B.12** (B.5 split the pending files: you own `tests/parity/pending/sensor.txt`, B.12 owns `energy.txt`); shared only: `sensor.py` imports (B.5 pre-wired `energy.SENSOR_SCHEMAS` and `health.SENSOR_SCHEMAS`; do not touch those lines) |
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
(TextState, Tracker, MessageCenter), §3.7 (InfoOnly*), R1 §3.2 (NFC row),
§3.4 (security fixes), §4.3, R2 §2.4.

## Goal

1. Every non-energy sensor the specs list reappears with the same unique id and
   entity id: **38** of the 53 `sensor` records in `tests/snapshots/entity_names.json`
   (the other 15 are B.12's energy registers).
2. `sensor.py` owns the platform: generic `LoxoneSensor` entity built from
   descriptions; unit, `device_class`, `state_class` and
   `suggested_display_precision` from the control's format via A.8 units
   (`sensor.md` §1 and §11, `foundation.md` §6), never hard-coded English
   names (sub-entities use translation keys; primary entities `name None`).
3. NfcCodeTouch: `lastuser` sensor (primary id), `-code_date`,
   `-history_date` ("Last Access"), `-device_state`; timestamps are Unix
   **milliseconds** (A.10 helper); `lastcode`/`lasttag` never appear in a
   state, attribute, log or diagnostics (the 1.1.1 fix is the baseline).
4. Window-monitor position sensors (`<contact uuid>-state`, enum
   closed/tilted/open) and counters (`numOpen`, … per monitor; Closed,
   Locked, Offline, Unlocked disabled by default, as `binary_sensor.md` §4 says).
5. IRoomControllerV2 sub-sensors: `Override Reason` (enum, state uuid),
   `Comfort Temperature` (state uuid), as `sensor.md` §5 says; the
   override-reason codes as translated enum states (`F#26` covers the undocumented
   ones).
6. Text: InfoOnlyText, TextState (icon/colour payload, F#25), the
   read-only `TextInput` sensor (same unique id as the B.19 `text`
   entity; allowed because the domain differs).
7. Tracker: keep a sensor (two records in the frozen list, `sensor.md` §4) for
   parity; entries also become events in B.16.
8. ClimateController summary sensor; MessageCenter severity sensor (its
   repair issues belong to B.29) and `globalStates.notifications`
   sensor ("Notifications", `4d53676c-…` id).
9. Miniserver diagnostics on the hub device: keep-alive (disabled by
   default), software version, traffic in/out, unique ids
   `<serial>-loxone_keep_alive_sensor_uuid`,
   `<serial>-loxone_software_version_uuid`,
   `<serial>-loxone_traffic_inbound` / `_outbound` (byte-for-byte, R8 §3).
   Names via translation keys (the legacy `original_name`s such as "Loxone Last
   Keep Alive Message" explain the entity ids, which must still match).
10. PresenceDetector `Illuminance` / `Noise` are fiction (R4 M1, F#23):
    confirm against the Structure File v17 PresenceDetector states. If v17
    does not document them, **do not create them**; add both ids to
    `tests/parity/declared_exceptions/sensor.yaml` with the evidence.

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
(WindowMonitor), `.climate` (RoomControllerV2 states, ClimateController),
`.system` (MessageCenter, notifications), `aioloxone.structure` units;
B.5 modules; `sensor.py` stub with pre-wired imports; B.3 harness.

## Deliverables

- `custom_components/loxone_miniserver/sensor.py`: `SCHEMAS`, the generic
  description-driven entity, the NFC, text, window, IRC, notifications,
  MessageCenter and Miniserver-diagnostic descriptions;
  `PARALLEL_UPDATES = 0` (read-only platform).
- `strings/en/sensor.json` (sub-entity names, enum states for override
  reason and window position, NFC names, diagnostic names);
  `icons/sensor.json` (state icons for window position; `icons.json` is the only
  place an icon is set — and check every MDI name exists before shipping it, two
  legacy ones did not).
- `tests/platforms/test_sensor.py` + snapshot (core part; B.12 uses
  `tests/platforms/test_sensor_energy.py`).
- Empty and delete `tests/parity/pending/sensor.txt` (the 38 core records; the energy ones are in B.12's `energy.txt`)
  (whichever of B.11/B.12 merges last deletes the file).
- `tests/parity/declared_exceptions/sensor.yaml` (presence fiction, if
  confirmed).

## Parity target (domain `sensor`, core: 38)

| Pattern | Count |
|---|---|
| WindowMonitor counters `<state uuid>` (2 monitors × 6; Closed/Locked/Offline/Unlocked disabled) | 12 |
| Window contact position `<contact uuid>-state` (incl. the InfoOnlyDigital contact `63746c3a-0301-…-state`) | 4 |
| NfcCodeTouch `<uuid>`, `-code_date`, `-device_state`, `-history_date` | 4 |
| Miniserver `TEST-SERIAL-0001-loxone_*` (keep-alive disabled) | 4 |
| Tracker `<uuid>` and nested `<alarm uuid>/sensors` | 2 |
| IRCv2 `Comfort Temperature`, `Override Reason` (state uuids) | 2 |
| `Sensor analog` (InfoOnlyAnalog) | 2 |
| PresenceDetector `Illuminance`, `Noise` (state uuids) | 2 (fiction, see Goal 10) |
| InfoOnlyText, TextState, TextInput, ClimateController, MessageCenter, Notifications | 6 |

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Unit / device class from format tokens and `msInfo.tempUnit` | [D] formats, [I] mapping | `sensor.md` §1, `foundation.md` §6, R4 §2.9 | A.8 units + `match_sensor_description` equivalent | – |
| NFC `codeDate` / `historyDate` are Unix ms | [D] v17, [O] partly | R4 §2.13, F#21 | A.10 `nfc_timestamp` | F#21 |
| `lastcode`/`lasttag` are credentials | [D]/[O] | proposal §9, R1 §3.4 | A.8 `credential_state_uuids` | – |
| Tracker entries `|`-separated, `\x14` newlines | [O] shape | F#17 | A.10 `tracker_entries` | F#17 |
| TextState icon payload | [I] | F#25 | A.9 | F#25 |
| Override reasons 9–20 | [I] | F#26 | A.11 enum | F#26 |
| Presence illuminance/noise | fiction unless v17 documents | R4 M1, F#23 | none | F#23 closed as "removed" |
| Window states bitmask (1 closed, 2 tilted, 4 open, 8 locked, 16 unlocked) | [D] | R4 §3.2, F#24 | A.10 | F#24 |

## Tests

- Parity: the 38 ids (or 36 + 2 declared) with the entity ids and disabled flags
  the specs freeze.
- Units: `%.1f°C` → °C temperature measurement; `%.0fkWh` style formats
  are B.12; a `°F` installation; non-numeric formats → no state class.
- Unknown until the first value for every sensor.
- NFC: feed `codeDate` ms → timestamp; feed `lastcode` → no state,
  attribute, log record or event contains it (caplog at DEBUG + bus
  listener + `hass.states.async_all()` scan).
- Window position enum from bitmask; counters.
- Override reason enum states are translation keys.
- Miniserver diagnostics on the hub device with serial-prefixed ids.
- Snapshot.
- **Non-vacuity:** expose `lastcode` as an attribute; treat NFC dates as
  seconds; create the presence fiction sensors; record failing tests.

## Documentation

CHANGELOG (presence illuminance/noise removed, if confirmed: say so
plainly with the entity ids); `LIVE-CHECKS.md` carry F#17, F#21, F#23
(resolved: removed), F#24, F#25, F#26.

## Out of scope

Energy registers (B.12), `/jdev/sys/info` health sensors (B.29,
`health.py`), NFC access events and Tracker events (B.16), MessageCenter
repair issues (B.29), weather sensors (B.23).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`; never
copy the private structure file. Commits `feat(sensor): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

No `Signed-off-by`.

## Verification

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
```

## Report

README §4.8, plus the parity count (reproduced / declared), the
Structure File v17 finding for PresenceDetector, and any unit or state
class that differs from the legacy value for the same entity id (statistics
risk, R8 §2.1).
