# binary_sensor (WP-B.13)

Digital inputs, presence detectors, smoke/water detectors, window contacts and
the plain "virtual state" blocks. Sources: Structure File v17 —
`InfoOnlyDigital` p. 71, `PresenceDetector` p. 113, `SmokeAlarm` p. 120–122,
`WindowMonitor` p. 142. Live checks: `F#16` (device-class inference),
`F#23` (presence sub-readings), `F#24` (window decoding).

## 1. Entity inventory

| Control | Entities | Unique id | Notes |
|---|---|---|---|
| `InfoOnlyDigital` (virtual state) | one binary sensor | `<uuidAction>` | value arrives on the control address |
| `PresenceDetector` | one binary sensor (`presence`) | `<uuidAction>` | illuminance/noise sub-readings are sensors → `sensor.md` |
| `SmokeAlarm` | one binary sensor | `<uuidAction>` | reads the alarm level |
| Window-monitor contact | one binary sensor (contact) | `<uuidAction>-window` | plus a position sensor and, when a lock is reported, a lock sensor |
| Anything with a `bell` state (intercom) | no binary sensor | — | it is an **event** entity → `event.md` |

`InfoOnlyDigital`, `PresenceDetector` and `SmokeAlarm` overwrite the entity's
own control-type attribute with a lowercase label (`digital_sensor` plus a
sub-label `digital` / `presence` / `smoke`) — frozen for the attribute, see
`foundation.md` §9; the device `model` should be the real control type going
forward (a migration question, `LC-R.5a-11`).

## 2. On semantics

Every binary sensor reads its value through the shared decoder
(`foundation.md` §7):

* a number above zero → on; `0`, `0.0` and `"0"` → off;
* the words `on` / `off` → their plain meaning;
* unparseable or missing → **no information**: keep the previous state, stay
  unknown before the first value.

An inverted polarity is never silently applied. If a block's wiring inverts a
contact, that is the installer's business, exposed by the installer (a Home
Assistant invert, or a Loxone inverter), not guessed by the integration.

Which state is read:

* `PresenceDetector` → `active` ("presence state") [D] p. 113;
* `SmokeAlarm` → `level`, where 1 = pre-alarm and 2 = main alarm [D] p. 121: on
  when the level is at least 1. Pre-alarm and main alarm are distinguishable
  through an attribute, and the acoustic and test states
  (`acousticAlarm`, `testAlarm` [D] p. 121) are diagnostics, not the main state.
* `InfoOnlyDigital` → the control address itself (a virtual state has one value).
* Window-monitor contact → see §4.

## 3. Device class

* `PresenceDetector` → `presence`; a smoke-detector family control → `smoke` by
  default. [D] for the family, [I] for anything finer → `F#16`.
* For a detector block, the device class comes from the documented bitmasks
  rather than a guess [D] p. 120–121: `details.availableAlarms` (0x01 smoke,
  0x02 water, 0x04 temperature, 0x08 arc fault) picks the class when exactly one
  alarm type is configured — water → `moisture`, smoke → `smoke`, temperature →
  `heat`, arc fault → `power`; with several types configured (or none readable)
  the class is `safety`, and `alarm_cause` (the same bit values on the live
  state [D] p. 121) is exposed as an attribute so an automation can tell what
  went off.
* `InfoOnlyDigital` (a virtual state, no inherent meaning): infer from the block's
  own on/off texts (`details.text.on` / `details.text.off`) and then from the
  category name, through one table, matched on whole normalised phrases —
  never a substring test on a user label. German and English wording both appear
  in real installations. A miss means **no device class** (a plain binary
  sensor), which is honest; a wrong class is worse. [I] the table is a
  best-effort list of user wording → `F#16`. Text-matched labels are user data:
  match them case-insensitively, whitespace-normalised, and never translate them
  into the entity name.

## 4. Window-monitor contacts

A window/door monitor publishes the state of all its contacts in **one** text
state (`windowStates`): a comma-separated list of numbers, position-by-position
against the monitor's `details.windows` list [D] p. 142.

Bit meanings: 1 closed, 2 tilted, 4 open, 8 locked, 16 unlocked; 0 = offline.
[D] p. 142 documents the three-way position; the lock bits are documented for
the monitor family and [O] observed as a sequence `8 → 16 → 4 → 16 → 8` on a
lockable door, i.e. a lockable contact can report the lock bits **without** the
closed bit. Live check `F#24`.

One entity per physical contact, keyed by the contact's uuid. Houses commonly
run a central monitor alongside the room monitors, and the central one reports
uuids other monitors already reported — each uuid still gets exactly one
entity, fed by the first monitor seen for it:

| Entity | Unique id | Rule |
|---|---|---|
| contact binary sensor, device class `window` | `<uuid>-window` | on when tilted or open |
| position sensor, enum `closed` / `tilted` / `open` | `<uuid>-state` | see `sensor.md` |
| lock binary sensor, device class `lock` (on = unlocked) | `<uuid>-lock` | the entity appears once the contact has pushed a lock bit at least once — or already exists in the registry, e.g. from a takeover |

* An open or tilted contact cannot be locked → reads unlocked.
* A contact whose uuid belongs to a motorised `Jalousie`, `Gate` or `Window`
  control is **skipped**: that control is already a cover with its own position.
* A contact that shares its uuid with an existing control uses that control's
  device; otherwise it gets its own device named after the contact.
* A contact is unavailable when its monitor reports `0` (offline) or when the
  value list is shorter than the configured contact list (a mismatch is logged
  once per monitor, not once per contact per update).
* The monitor's counters (`num*` states) are diagnostic sensors → `sensor.md`.

## 5. Extra attributes

`state_uuid`, `device_type` (+ `device_type_sub` for the digital family), and
for window contacts `monitor`, `install_place`, `raw_state`. No personal data:
a contact's name and install place are the installer's labels and stay in the
device/entity name only, never in an event payload.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| The `InfoOnlyDigital` device-class wording table | [I] | `F#16` |
| Window-monitor bit meanings, lock-bit-without-closed case | [O] | `F#24` |
| Presence detector illuminance/noise sub-readings | [I] | `F#23` |
| Whether a detector's `availableAlarms` bitmask is present on older firmware | [I] | `F#16` (extend: read-only, dump one detector block's details) |

## 7. Improvements

* **Truthiness is banned** (shared decoder): `"0"` is off, not on.
* **No invented polarity.** Nothing in this platform flips a value; where the
  installer needs a flip, Home Assistant's own per-entity option does it.
* **Device class from documented data** (alarm bitmasks) before any text
  guessing, and no class at all rather than a wrong one.
* **Pre-alarm vs main alarm** and the acoustic/test states are exposed as
  diagnostics, not folded into one on/off.
* **No binary sensor for a doorbell.** A ring is a momentary event; it belongs to
  the `event` platform, where a replayed `1` on reconnect cannot fire an
  automation (see `event.md`).
* **Contacts do not duplicate covers**, and lock entities appear only when the
  hardware proves it has a lock input — a permanently unavailable "Lock" entity
  on every window in the house is noise.
* **Names via `translation_key`** (`Contact`, `Lock`, …), icons via `icons.json`.
