# Shared entity behaviour

Rules every platform inherits. Package **B.5** implements them once (entity
base, registry, devices, unique ids); platform packages only add what is
specific to their domain.

## 1. Identity

### 1.1 Unique ids — frozen (takeover)

A takeover keeps the existing entity registry entries, so every unique id
string below must be reproduced byte for byte. Nothing here is prefixed with
the Miniserver serial except the hub diagnostics, which have no control uuid to
use.

| Shape | Used by | Notes |
|---|---|---|
| `<uuidAction>` | The main entity of a control, and any entity whose value stream *is* the control address | `SF17 p. 15`: every control has one action uuid |
| `<state uuid>` | An entity whose value arrives on a named state stream (`TextState` text, notifications, room-controller sub-readings) | The state uuid is itself a Loxone uuid |
| `<uuidAction>/mute`, `/bell`, `/answer`, `/scene`, `/sun-auto`, `/up`, `/down` | Sub-entities of one control | Intercom mute/bell/answer, RGB scene select, sun-automation select, rocker sides |
| `<uuidAction>_override` | The room-controller comfort-override switch | Underscore, not slash: reproduce exactly |
| `<uuidAction>-code_date`, `-history_date`, `-device_state` | NFC reader diagnostics | |
| `<uuidAction>-window`, `-state`, `-lock` | Window-contact binary sensor, position sensor, lock sensor | |
| `<light-controller uuid>-<mood id>` | One scene per light-controller mood | Mood id as it appears in the mood list (usually a decimal string) |
| `<serial>-loxone_keep_alive_sensor_uuid` | Hub: last state message received | |
| `<serial>-loxone_software_version_uuid` | Hub: firmware version | |
| `<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound` | Hub: message rate | the id suffix is `inbound`/`outbound`, not the display direction |

Any new entity the legacy code never had (access reads, camera, weather,
notifications) picks a **new** suffix and registers it in the new-suffix table,
so it can never collide with a frozen shape.

### 1.2 Devices — frozen identifiers, improving content

* One device per control: identifier `(loxone, <uuidAction>)`. [D] the control
  uuid is the only stable per-control id.
* The hub device is `(loxone, <serial>)`, created before the platforms are set
  up; every control device links to it with `via_device_id`. A device never
  links to itself.
* Device `name` = the control's own name from the structure file; `model` = the
  control type string; `suggested_area` = the resolved room name;
  `manufacturer` = `Loxone`. Sub-entities pass the **parent control's** name and
  type, so a sub-sensor registered first cannot rename or re-model the shared
  device.
* The hub device's `model` comes from the Miniserver type code: `0` →
  `Miniserver (Gen 1)`, `1` → `Miniserver Go (Gen 1)`, `2` → `Miniserver (Gen 2)`,
  `3` → `Miniserver Go (Gen 2)`, `4` → `Miniserver Compact`, anything else → no
  model. [I] the code-to-name table is not in the Structure File →
  `LC-R.5a-11` (read-only: compare `msInfo.miniserverType` with the label in the
  Loxone app). `sw_version` = the normalised firmware string. No network
  connection (MAC/IP) is ever registered for the hub device.
* Device identifiers and unique ids must never be empty or `None`: a device
  that cannot be identified silently detaches every entity carrying it.

### 1.3 Stale objects

On setup, entities and devices whose unique id / identifier begins with a Loxone
uuid that appears **nowhere** in the current structure file are removed. Ids are
compared case-insensitively, and any uuid found anywhere in the structure file
counts as present (including ids that only appear as data, such as the contacts
of a window monitor). If more than half of the judged entries would be removed,
nothing is removed and the suspicion (a structure file captured mid-upload) is
logged. [I] the half threshold is a judgement call, not a Loxone fact —
`LC-R.5a-11` covers confirming it does not fire on a rebuilt house.

## 2. Naming

* `has_entity_name` is on for every entity. The main entity of a control carries
  **no** name of its own and takes the device name; sub-entities carry a short
  name (`Total`, `Contact`, `Doorbell`, `Sun auto`, …).
* A control name that already starts with its device name has that prefix
  stripped from the entity name, so the user-visible name is not repeated. A
  name equal to the whole device name is kept as it is. Frozen-adjacent: this is
  user-visible naming, not identity; it may change with a snapshot update, but
  not the unique id.
* Sub-entities of a light controller keep the circuit's own name (installers
  name circuits after the controller, which is what the stripping rule above is
  for).
* **No hard-coded English and no hard-coded icons.** Sub-entity names go through
  `translation_key`; icons go in `icons.json`. The legacy naming that a takeover
  keeps is limited to *entity ids and unique ids* — display names are free to be
  fixed. See each platform's Improvements.

## 3. State fan-out and availability

* The integration is push-only: `should_poll = False`, `PARALLEL_UPDATES = 0` in
  every platform.
* Each entity subscribes to exactly the stream uuids it reads, on attach, and
  unsubscribes through the entity's own removal hook — add and remove are
  symmetric, so a reload cannot leak listeners.
* Subscribing is per (config entry, stream uuid); one Miniserver's states can
  never reach another entry's entities.
* **Unknown until reported.** An entity is `unavailable` (or has state
  `unknown`) until the Miniserver has reported a value for it. A command never
  sets a state. Any "we just sent on, so show on" behaviour is a defect — see
  each platform's Improvements. [D] protocol-level: a reply of code 200 does not
  prove anything (`F#27`).
* Availability is one connection signal for the whole entry: when the session
  drops, every entity of the entry goes unavailable at once; when it returns,
  entities become available again as their values are re-pushed. Losing and
  regaining the connection are each logged once at info level, never per entity.
* A value that cannot be parsed leaves the previous state untouched (and the
  entity stays unknown if it never had a value) — it never crashes the handler
  and never writes a plausible-looking zero.

## 4. Commands

* Outgoing commands are addressed to a control's action uuid with the shape
  `jdev/sps/io/<uuid>/<command>[/<argument>]`. [D] `SF17 p. 24` (control
  commands), command names per control section.
* **Command words are matched case-insensitively** by the Miniserver. [O] `F#27`
  (confirmed 2026-10-18, firmware 17.2.8.28). Use the Structure File's spelling.
* Commands wait for their reply; a failed command raises a translated
  `HomeAssistantError`. A reply of code 200 with value `0` is *not* proof that
  the command exists (`F#27`).
* Commands are sent from the event loop; a synchronous service handler must hop
  to the loop rather than touch it from a worker thread (a lost command in that
  window is silent).
* Arguments that would break the command path are escaped, and only those:
  `%` first (so an existing escape cannot be confused with a literal), then `/`,
  `?`, `#`. Non-ASCII text is sent raw. [I] this is the recipe that works on
  real hardware for text values → `F#31`.
* A numeric argument is sent with an explicit decimal format, never through a
  language-level "pretty" number conversion (an unintended exponent or a
  locale comma is a broken command).

## 5. Locked controls

A control carries a `jLocked` state: text holding `{"locked": 0|1|2,
"reason": "..."}` — 1 = locked by the visualisation, 2 = locked by logic; an
empty string means unlocked. [D] `SF17` (locking of controls).

* An unreadable value reads as **unlocked** (a parse problem must never block a
  control).
* Every entity knows its control's lock state (it subscribes to `jLocked` even
  when its platform does not otherwise read it) and refuses a command to a
  locked control with a translated error naming who holds the lock. Sending the
  command anyway would be worse than refusing it: the Miniserver ignores
  commands to a locked control, so the user would see a successful no-op.
* Attributes: `locked` (boolean), `locked_by` (`visualisation` / `logic`),
  `lock_reason`. When unlocked, only `locked: false` is exposed. [I] the
  attribute spellings are legacy user-visible data — `F#28`.

## 6. Units, formats and precision

* A Loxone numeric state carries a printf-style format (`%.1f °C`, `%d`, `%.0f lx`).
  The unit is the text after the conversion; `%` alone means a literal percent,
  and a bare `°` means **the Miniserver's temperature unit**, taken from
  `msInfo.tempUnit` (`0` = °C, `1` = °F; unknown = °C). [D] `SF17` (`msInfo`),
  Loxone Config's own default temperature formats.
* Value placeholders of the form `<v.1>` are not a unit and are stripped before
  looking for one.
* A format with `.0` means a display precision of **0** digits: zero is a real
  precision, not an absent one. Treat "no precision stated" as a separate case
  from "0".
* A temperature format's unit is decided by whole tokens of the unit text, never
  by a substring test: `%.1f°C Fußboden` is Celsius; `%.1f°F` and a bare `F` are
  Fahrenheit; `℃` is Celsius; a bare `°` defers to the Miniserver setting.
* Percent-like formats that end in `s` (seconds) or carry no type at all are not
  numeric formats and must not be classified by unit.
* The error sentinel: a numeric state whose value is exactly `-1` means
  "no reading" and maps to `unknown`, not to −1. [D] the Miniserver's error
  value; [O] confirmed for meter registers in the 2026-09-10 baseline sweep.
* Two epochs coexist. The **Loxone epoch** counts from 2009-01-01T00:00:00Z
  and appears as seconds in override timers [D] p. 74 ("Seconds since 2009")
  and as the unit of the message centre's `changed` counter: the document
  calls that one a "Unixtimestamp" [D] p. 15, but the recorded evidence has
  it on the 2009 epoch in **milliseconds** [O] `F#21` — do not "fix" it to
  Unix on the strength of the document's wording alone; `LC-R.5a-10` records
  the raw value. **Unix** time appears where the document says so explicitly,
  e.g. the NFC reader's `codeDate`/`historyDate` in **milliseconds**
  [D] p. 90. Mixing the families put a 2026 event in 2065.

## 7. 0/1 and text state decoding — the shared decoder

A state's JSON type is not predictable from the state's kind. Recorded checks
show the same kind of value arriving structured at one moment and as text at
another: a list either parsed or carried as a string (`F#17`), a date either
numeric or a date string (`F#21`), a zero delivered as the string `"0"` in a
reply (`F#27` note). No document lists the spellings a digital or flag state
can take; `LC-R.5a-16` records what real structures actually push. [I] Until
that sweep has run, every platform decodes on/off-style values through exactly
one shared helper, and no platform may pre-filter a value before the helper
sees it.

The helper answers one of three questions — *on*, *off*, *no information* —
and is explicit about zero at every step:

* a value that never arrived, and the empty string → no information;
* a boolean → itself;
* a number → on exactly when it is above zero (a smoke detector level of `0.5`
  is on; `0` is off);
* text that reads as a number → that number decides, so `"0"` and `"0.0"` are
  **off** and `"2"` is on;
* the words `on` and `off`, in any capitalisation → their plain meaning
  [I] such texts are seen on real streams but documented nowhere →
  `LC-R.5a-16`;
* every other text → no information.

"No information" is a designed answer, not a failure: the entity keeps the
state it had and stays `unknown` before its first value.

Consequences of the rule, stated positively because they are the common defect:

* Truthiness on a value is banned. An empty string, `0`, `0.0` and `"0"` all have
  a defined meaning; `value or default` and `if value:` silently replace that
  meaning with a guess.
* A fallback chain uses `is None` / `is not None` at every step, including for a
  brightness of 0, an absent temperature offset of 0, and an empty text.
* Where a value is genuinely unknown, the entity's state is `unknown`; it is not
  defaulted to off, closed, 0 or 100.

## 8. Attributes

Every entity carries:

| Attribute | Value | Recorded? |
|---|---|---|
| `uuid` | The control's action uuid | no |
| `device_type` | The control type string the entity was created for | no |
| `state_uuid` | The stream the entity reads, when it is not the control address | no |
| `room` | Resolved room name, when known | no |
| `category` | Resolved category name, when known | no |

These five are the **complete shared set** and the whole answer to "which
attributes does every entity carry": platform files list only their extras and
never restate this rule. They stay on the state because users and existing
automations filter on them and the legacy auto-groups were built from
`device_type` (§9 freezes its label values; `storage-layout.md` §2 lists the
legacy ones). They are noise in the *recorder* and excluded there — excluding
from the recorder is not dropping from the state. Legacy entities carried one
more shared attribute, `platform`, repeating what the entity's own domain
already says; it is the only legacy shared attribute not reproduced.
`services-and-events.md` §5 points here for compatibility reports.

## 9. Naming of the control type in `device_type` — frozen (takeover)

Where the legacy code reported a made-up lowercase label instead of the real
control type, the takeover still sees that label. Reproduce it, then fix the
**device `model`** (not the attribute) if a fix is wanted, and only in a tested
migration:

| Control type (structure file) | Legacy `device_type` value |
|---|---|
| `InfoOnlyAnalog` | `Sensor analog` |
| `InfoOnlyDigital` | `digital_sensor` (with the real type in `device_type_sub`) |
| `PresenceDetector` | `digital_sensor` / `presence` |
| `SmokeAlarm` | `digital_sensor` / `smoke` |
| `TimedSwitch` | `TimeSwitch` (missing the `d`) |
| Meter family | `analog` |
| Window monitor entities | `WindowMonitor` |
| Room controller (legacy, V1) | `RoomController` |

## 10. Improvements (shared)

* **No truthiness on states or service arguments** (§7). Every fallback is an
  explicit `None` test. This is the single most common legacy defect and is
  listed per platform below.
* **State comes from the Miniserver, never from a command.** No optimistic
  writes, no `assumed_state` on an entity that does get feedback.
* **Unknown is a real state.** Entities start unavailable/unknown instead of
  "closed", "off", "disarmed", "idle" or volume 0.
* **Translated names and icons only**: `translation_key` for every sub-entity,
  `icons.json` for every icon, translated exceptions. No `entity_id` or
  `_attr_icon` is ever set from code.
* **One decoder, one unit parser, one lock parser** shared by all platforms, so
  a fix cannot land in three places and miss the fourth.
* **Diagnostics-first**: connection state, firmware and message rate are
  diagnostic entities on the hub device, disabled by default only where the
  signal is genuinely noise.
* **No auto-created groups.** The legacy integration created and re-created
  `group.*` entities; the rewrite does not (see `services-and-events.md`).
* **Credentials are structurally invisible.** The NFC reader's code/tag states
  and the intercom's secured details share one exclusion rule
  (`sensor.md` §6, `storage-layout.md` §5); no code path leads from them to a
  state, attribute, event payload, log line or diagnostic.
