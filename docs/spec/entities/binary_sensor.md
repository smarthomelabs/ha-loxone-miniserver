# binary_sensor (WP-B.13)

Digital inputs, presence detectors, smoke/water detectors, window contacts,
the ventilation presence input and the plain "virtual state" blocks. Sources:
Structure File v17 — `InfoOnlyDigital` p. 71, `PresenceDetector` p. 113,
`SmokeAlarm` p. 120–122, `WindowMonitor` p. 142, `Ventilation` p. 96–97.
Library side: aioloxone `docs/spec/controls/inputs.md`,
`controls/access-security.md`
(`LIB access`, the file that carries the smoke-alarm and presence rules:
`smoke_causes`, `SmokeCause`, `PresenceDetector`), `controls/ventilation.md`
(`LIB ventilation`), read at library `main`. Live checks: `F#16` (device-class
inference, open), `F#23` (presence sub-readings, open), `F#24` (window
decoding, open).

Section numbers are referenced from `cover.md` (`§4`) and `WP-B.13`
(`§1`, `§3`, `§4`): they keep their numbers.

## 1. Entity inventory

| Control | Entities | Unique id | Notes |
|---|---|---|---|
| `InfoOnlyDigital` (virtual state) | one binary sensor | `<uuidAction>` | value arrives on the control address |
| `PresenceDetector` | one binary sensor (`presence`) | `<uuidAction>` | illuminance/noise sub-readings, if a real block has them, are sensors → `sensor.md` §10 |
| `SmokeAlarm` (and the smoke-detector family) | one binary sensor, plus one per reported cause | `<uuidAction>`, `<uuidAction>-cause_<name>` | causes are §3's table; the new-id spelling is frozen in `storage-layout.md` §3 |
| Window-monitor contact | one binary sensor (contact), one position sensor, and once the hardware proves a lock input, one lock sensor | **`<contact uuid>-window`**, `<contact uuid>-state`, `<contact uuid>-lock` | keyed on the **contact's** uuid, never the reporting monitor's `uuidAction`, because monitors share contacts (`foundation.md` §1.1); **one device per contact** (§4) |
| `Ventilation` | one binary sensor (`presence`), only when the block reports the state | the `presence` **state uuid** — no suffix | a frozen `<state uuid>` shape, **not** a new suffix on the fan's `<uuidAction>` (`storage-layout.md` §3); on the ventilation device, next to the fan entity |
| Anything with a `bell` state (intercom) | no binary sensor | — | it is an **event** entity → `event.md` |

* `InfoOnlyDigital`, `PresenceDetector` and `SmokeAlarm` overwrite the entity's
  own control-type attribute with a lowercase label (`digital_sensor` plus a
  sub-label `digital` / `presence` / `smoke`) — frozen for the attribute, see
  `foundation.md` §9; the device `model` should be the real control type going
  forward (a migration question, `LC-R.5a-11`).
* A smoke detector's siren-mute and acknowledge are **buttons** (`button.md`,
  ids `<uuidAction>/mute` and — if B.15 keeps it — `<uuidAction>/confirm`),
  not binary sensors: a sensor reports, a button acts.

## 2. On semantics

Every binary sensor reads its value through the shared decoder
(`foundation.md` §7), which is the library's `digital_value_is_on` [O table]:

* a number above zero → on; `0`, `0.0`, `-1` and `"0"` → off;
* the words `on` / `off`, any capitalisation → their plain meaning;
* unparseable or missing → **no information**: keep the previous state, stay
  unknown before the first value.

An inverted polarity is never silently applied. If a block's wiring inverts a
contact, that is the installer's business, exposed by the installer (a Home
Assistant invert, or a Loxone inverter), not guessed by the integration.

Which state is read:

* `PresenceDetector` → `active` ("presence state") [D] p. 113. Its
  `activeSince` is seconds since 2009 and `time` is the current overrun —
  attributes at most, never a second entity [D] (`LIB security`).
* `SmokeAlarm` → `level`, where 1 = pre-alarm and 2 = main alarm [D] p. 121:
  on when the level is at least 1. Pre-alarm and main alarm are distinguishable
  through an attribute, and the acoustic and test states (`acousticAlarm`,
  `testAlarm` [D] p. 121), the service-mode countdown (`timeServiceMode`,
  where **99999 means "infinite", not a duration to format** [D]) and
  `areAlarmSignalsOff` (10.3+ [D]) are attributes of the main sensor, never the
  main state and never separate entities.
* `Ventilation` → `presence`, a digital "the presence input of the ventilation
  block is active" [D] p. 96 (`LIB ventilation` lists `presence` among the
  block's numeric/digital states). It is the ventilation block's presence
  **input**, not a room-occupancy claim; it does not make the fan entity a
  presence device.
* `InfoOnlyDigital` → the control address itself (a virtual state has one
  value).
* Window-monitor contact → see §4.

## 3. Device class

* `PresenceDetector` → **`presence`**. [D] the block is a presence detector
  (p. 113); the class is Home Assistant's own word for it.
  **No occupancy move** (E-19/F.7 §3a arbitration): `WP-B.13` asked for
  `occupancy`, which would be a takeover-visible class change — under the
  sticky-columns rule of `storage-layout.md` §3a (owner decision Q5) a moved
  entity keeps its legacy device class unless the owner approves a
  `declared_exceptions` row. The owner refused this move: the requested class
  change and its `binary_sensor.presence_to_occupancy` exception row are
  **not in** `storage-layout.md` §3a — the row was removed and the exception
  retired by the ids owner — so the legacy `presence` class stands. It is what
  the Loxone block documents itself as, it is what a taken-over house already
  carries, and half the entities of one house on one class and the newly added
  ones on the other is worse for the owner than either choice. [I] If the
  owner reverses this, a registered §3a row plus an `LC-I.F7-2` record is the
  whole work — not a code change.
* A smoke-detector family control → `smoke` by default [D] for the family.
  For a detector block, the class comes from the documented bitmasks rather
  than a guess [D] p. 120–121 (`LIB security`: `details.availableAlarms` and
  the live `alarmCause` carry the same bits — 0x01 smoke, 0x02 water,
  0x04 temperature, 0x08 arc fault, arc fault since Miniserver 9.3):

  | Reported cause bit | Main sensor's class (when exactly one cause is configured) | Cause sensor's class |
  |---|---|---|
  | smoke (0x01) | `smoke` | `smoke` |
  | water (0x02) | `moisture` | `moisture` |
  | temperature (0x04) | `heat` | `heat` |
  | arc fault (0x08) | **`problem`** | **`problem`** |
  | several configured, or none readable | `smoke` — [S] integrator ruling 2026-11-15 (WP-B.13 merge), keeps the §3a legacy class | — (no cause sensors) |

  Arc fault is `problem`, **not** `power`: Home Assistant's `power` device
  class means an electrical *quantity*, and a device class that renders a
  lightning-bolt icon under "Problem" is the honest version of "something is
  wrong with this circuit". Nothing documented says an arc-fault bit means
  "power". (E-88.)

  The cause sensors' display names, one per cause the library can name. The
  legacy integration had no cause entity at all, so there is no legacy name to
  keep; `<name>` in the id stays the library's cause name verbatim, as above.

  | Cause (`translation_key`) | Display name | Tag |
  |---|---|---|
  | `cause_smoke` | Smoke cause | [S] integrator ruling 2026-11-15 (WP-B.13 merge); legacy had none |
  | `cause_water` | Water cause | [S] integrator ruling 2026-11-15 (WP-B.13 merge); legacy had none |
  | `cause_temperature` | Temperature cause | [S] integrator ruling 2026-11-15 (WP-B.13 merge); legacy had none |
  | `cause_arc_fault` | Arc fault cause | [S] integrator ruling 2026-11-15 (WP-B.13 merge); legacy had none |

* `alarm_cause` (the live bitmask [D] p. 121) is exposed as a translated
  attribute — the decoded cause names, through `smoke_causes` — so an
  automation can tell what went off even on a device that shows only the main
  sensor. An unreadable bitmask claims **no** cause [D] (`LIB security`).
* **Cause sensors** (`<uuidAction>-cause_<name>`, new id, registered in
  `storage-layout.md` §3): one binary sensor per cause the block can report,
  on when that bit is set in `alarmCause`, device class per the table above,
  diagnostic, **disabled by default** — they exist to answer "what set it
  off" after the fact, and a house of smoke detectors does not need four extra
  cards each. `<name>` is the library's cause name verbatim (`smoke`, `water`,
  `temperature`, `arc_fault`), which freezes the spelling; a package may not
  invent `smoke_` or `-cause-ArcFault`. [D] the bitmask; [I] whether a real
  detector ever pushes a cause bit while its level is 0, and whether several
  bits arrive together → `LC-I.F9-4`.
* The **per-control lock binary sensor** (`<uuidAction>-locked`, the row E-19
  put to this package) is **dropped**: `foundation.md` §5 already gives every
  entity `locked`, `locked_by` and `lock_reason`, which is the automatable
  form of the same fact and carries the *reason* a binary sensor cannot, and a
  second lock-flavoured binary sensor in this platform would run opposite to
  the window contact's `-lock` sensor (on = unlocked, §4) on purpose or by
  accident. The id therefore stays **unregistered** — `storage-layout.md` §3
  carries no `<uuidAction>-locked` row and must not gain one — and B.13 does not
  build it (`foundation.md` §1.1: an unregistered id is not built). A platform
  that genuinely wants a lock entity registers the id in `storage-layout.md` §3
  first, in that file's own change, not in a platform file.
* `InfoOnlyDigital` (a virtual state, no inherent meaning): infer from the
  block's own on/off texts (`details.text.on` / `details.text.off`) and then
  from the category name, through one table, matched on whole normalised
  phrases — never a substring test on a user label. German and English wording
  both appear in real installations. A miss means **no device class** (a plain
  binary sensor), which is honest; a wrong class is worse. [I] the table is a
  best-effort list of user wording → `F#16` (**open**), and the library keeps
  its own copy of the same question under `LC-A.9-6`. Text-matched labels are
  user data: match them case-insensitively, whitespace-normalised, and never
  translate them into the entity name.
* The device-class keyword list is *frozen data* for a taken-over house: a
  drifted list flips classes without changing any identity, which is why
  `storage-layout.md` §3a treats a different list as a takeover-visible
  change needing `declared_exceptions.binary_sensor.info_only_inference`.

## 4. Window-monitor contacts

A window/door monitor publishes the state of all its contacts in **one** text
state (`windowStates`): a comma-separated list of numbers, position-by-position
against the monitor's `details.windows` list [D] p. 142.

Bit meanings: 1 closed, 2 tilted, 4 open, 8 locked, 16 unlocked; 0 = offline.
[D] p. 142 documents the three-way position and the lock bits for the monitor
family. The observation that a lockable contact reports the lock bits
**without** the closed bit rests on a reporter's sequence `8 → 16 → 4 → 16 → 8`
from the upstream report [X reporter-observed, not one of our own live checks];
this repository's check of the decoding is `F#24`, which is **open** — the
decoding below is written so a single-value `8` or `16` reads as locked/closed
rather than as a position.

One entity per physical contact, keyed by the contact's uuid:

| Entity | Unique id | Rule |
|---|---|---|
| contact binary sensor, device class `window` | `<contact uuid>-window` | on when tilted or open |
| position sensor, enum `closed` / `tilted` / `open` | `<contact uuid>-state` | see `sensor.md` §4 |
| lock binary sensor, device class `lock` (on = unlocked) | `<contact uuid>-lock` | the entity appears once the contact has pushed a lock bit at least once — or already exists in the registry, e.g. from a takeover |

* **Devices**: one device per contact, keyed by the contact's own uuid and
  named after the contact (`foundation.md` §1.2) — unless the contact shares
  its uuid with a real control, whose device it then uses. A monitor-keyed
  device would fragment or duplicate, because houses run a central monitor
  alongside the room monitors and the central one re-reports the same contacts.
  The monitor itself is a device too, and holds only the counters (`sensor.md`
  §9).
* An open or tilted contact cannot be locked → reads unlocked.
* A contact whose uuid belongs to a motorised `Jalousie`, `Gate` or `Window`
  control is **skipped**: that control is already a cover with its own position
  (`cover.md`).
* A contact is unavailable when its monitor reports `0` (offline) or when the
  value list is shorter than the configured contact list (a mismatch is logged
  once per monitor, not once per contact per update).
* The monitor's counters (`num*` states) are diagnostic sensors →
  `sensor.md` §9.

## 5. Extra attributes

Beyond the eight shared attributes (`foundation.md` §8 — `uuid`,
`device_type` (+ `device_type_sub` for the digital family, `foundation.md` §9),
`state_uuid`, `room`, `category`, and the three lock attributes), this platform
adds: `monitor` and `install_place` for window contacts (the installer's own
labels — device/entity naming material, never an event payload), `raw_state`
(the undecoded number, so a decoding question can be answered without a
capture), and the translated `alarm_cause` list on a detector. No personal
data: a contact's name and install place stay in names and attributes, never
in an event payload (`event.md` §3).

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| The `InfoOnlyDigital` device-class wording table | [I] | `F#16` (open) + library `LC-A.9-6` |
| Window-monitor bit meanings, lock-bit-without-closed case | [X] reporter sequence; check **open** | `F#24` |
| Presence detector illuminance/noise sub-readings | [I] | `F#23` (open) |
| Whether a detector's `availableAlarms` bitmask is present on older firmware | [I] | `F#16` (extend: read-only, dump one detector block's details) |
| Smoke cause bits: pushed while idle? several at once? | [I] | `LC-I.F9-4` |
| Ventilation `presence` actually pushed on a Gen-2 block (and the other readings) | [I] | `LC-I.F9-5` |
| Whether a taken-over house holds entities this platform no longer builds (the dropped `-locked`, a `fan.*` ventilation presence) | [I] | `LC-I.F7-2` |

## 7. Improvements

* **Truthiness is banned** (shared decoder): `"0"` is off, not on, and −1 is
  off, not "on because it is not zero".
* **No invented polarity.** Nothing in this platform flips a value; where the
  installer needs a flip, Home Assistant's own per-entity option does it.
* **Device class from documented data** (alarm bitmasks) before any text
  guessing, and no class at all rather than a wrong one — including
  arc fault → `problem` instead of a class that claims an electrical
  quantity.
* **Causes are entities, not archaeology**: the reason a detector went off is
  a sensor an owner can automate on, disabled by default so it costs nothing
  until it is wanted.
* **Pre-alarm vs main alarm** and the acoustic/test/service states are exposed
  as attributes, not folded into one on/off.
* **No second lock sensor** on a control whose lock state is already shared
  state (§3): one value, one place that owns it.
* **No binary sensor for a doorbell.** A ring is a momentary event; it belongs
  to the `event` platform, where a replayed `1` on reconnect cannot fire an
  automation (see `event.md`).
* **Contacts do not duplicate covers**, and lock entities appear only when the
  hardware proves it has a lock input — a permanently unavailable "Lock" entity
  on every window in the house is noise.
* **Names via `translation_key`** (`Contact`, `Lock`, `Presence`, `Smoke`,
  per cause), icons via `icons.json`.
