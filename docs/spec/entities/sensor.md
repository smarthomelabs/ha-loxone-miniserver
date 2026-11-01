# sensor (WP-B.11 core, WP-B.12 energy)

Numeric, text and enum sensors, meters and the diagnostic sensors of the
Miniserver itself. Sources: Structure File v17 — `msInfo` p. 9, `InfoOnlyAnalog`
p. 70, `InfoOnlyText` p. 71, `Status` p. 125, `Meter` p. 101, `EnergyManager`
p. 60, `EnergyManager2` p. 61, `PowerUnit` p. 143, `Wallbox` (Gen 1) p. 41–42,
`PresenceDetector` p. 113, `Tracker` p. 134, `WindowMonitor` p. 142,
Intelligent Room Controller v2 p. 72–78, `ClimateController` p. 45–48, and
the `messageCenter` section p. 14–15. Live checks: `F#17` (tracker payload), `F#19` (meter
registers), `F#21` (NFC timestamps), `F#23` (presence sub-readings), `F#25`
(status icon payload), the 2026-09-10 baseline sweep (meter registers).

## 1. Numeric sensors from virtual analog states (`InfoOnlyAnalog`)

* One sensor per control, unique id `<uuidAction>`: a virtual analog state is
  addressed by its own control uuid. [D] p. 70.
* Unit and display precision come from the control's `details.format`
  (`foundation.md` §6); the Miniserver's temperature unit fills in a bare `°`.
* Classification by unit first, then by the control's own name and category:

| Unit | Device class | State class |
|---|---|---|
| °C / °F | temperature | measurement |
| km/h | wind_speed | measurement |
| kWh / MWh / Wh | energy | total_increasing |
| W / kW | power | measurement |
| V / mV | voltage | measurement |
| A / mA | current | measurement |
| l/s, l/min, m³/h … | volume_flow_rate | measurement |
| l | water | total_increasing |
| lx | illuminance | measurement |
| ppm (and named as CO₂ by name/category) | carbon_dioxide | measurement |
| % **and** the name or category says humidity | humidity | measurement |
| % **and** the name or category says battery | battery | measurement |

  [I] this table maps Loxone wording onto Home Assistant classes; the ambiguous
  percent cases are exactly where a wrong class would put a wrong number on a
  dashboard → `LC-R.5a-10`.
* A percent value whose name and category say nothing about humidity or battery
  gets **no device class** (plain number) — a bare `%` is not a claim.
* A percent value that looks like a running total (its name or category contains
  a metering word — total, meter, Zähler, compteur, counter) keeps
  `total_increasing`; everything else with a resetting shape (a "today" counter)
  is `measurement`, so a daily reset does not appear as a spike. [I] the keyword
  list is wording-based → `LC-R.5a-10`.
* A text-valued control must never carry a numeric state class.
* The error sentinel −1 → `unknown`. [O] baseline sweep.

## 2. Meters and the energy model (WP-B.12)

`Meter` and the newer metering controls (`EnergyManager`, `EnergyManager2`,
`PowerUnit`, `Wallbox`) expose the same register set; only the registers the
control actually advertises as states become sensors. [D] p. 101 (Meter),
p. 60–61, p. 143, p. 41–42; live check `F#19`.

| Register | Meaning | Name | Device class | State class | Format detail |
|---|---|---|---|---|---|
| `actual` | current power | `Actual` | power | measurement | `actualFormat` |
| `total` | running total | `Total` | energy | total_increasing | `totalFormat` |
| `totalNeg` | reverse (fed-in) total | `Total Neg` | energy | total_increasing | `totalFormatNeg`, falling back to `totalFormat`, then `%.1f` [D] p. 101 |
| `storage` | stored energy / tank level | `Level` | energy | measurement | `storageFormat` |

* All registers of one meter are **one device**: they carry the parent control's
  identifier, name and model, so the device registry merges them. A sub-sensor
  must never be able to rename or re-model the shared device.
* Device `model` for the meter family: the control type. A legacy `Meter`
  with a free-form `details.type` (say `Module Meter`) instead shows that text
  with only its first letter in upper case, followed by a space and the word
  `Meter` — a literal composition rule, because the string sits on the device
  card. A `Meter` without that detail is `Meter`. [I] the exact spelling is
  user-visible data → `LC-R.5a-11`.
* A missing format detail does not abort the platform: it falls back to one
  neutral default, and the sensor is created with no unit rather than a wrong one.
* **Energy dashboard eligibility**: `total` and `totalNeg` are the energy
  sensors (`energy` + `total_increasing` + a valid energy unit); `actual` is a
  power sensor; `storage` is a **measurement**, not a total — treating a tank
  level as a monotonic total produces nonsense in the energy dashboard. The
  rewrite never guesses `total_increasing` from a unit string alone.
* A meter whose total decreases (a replaced meter, a cleared counter) is left to
  Home Assistant's statistics: the entity reports what the Miniserver says and
  keeps `total_increasing`; the integration must not compensate. [I] whether
  Loxone ever resets a register in place → `F#19`.

## 3. Text sensors

* `InfoOnlyText` and `TextInput` also produce a **read-only text sensor** (in
  addition to the `text` entity a `TextInput` gets): unique id `<uuidAction>`,
  state = the text. [D] p. 71.
* `Status` (structure type `TextState`): the text state is the sensor value; the
  block also publishes `iconAndColor`, a JSON object with `icon` (a Loxone icon
  path, not a Home Assistant icon name) and `color` (`#rrggbb`), available since
  13.1 [D] p. 125. Both are exposed as attributes (`loxone_icon`, `color`) and
  **never** as the entity's icon — a Loxone icon path is not an `mdi:` name.
  [I] the payload shape → `F#25`.
* A `Status` block only ever pushes text; nothing is written into it, so the
  sensor exposes no setter, and no write path is carried along that nothing
  can reach.
* Long text is truncated to a bounded length so a huge payload cannot bloat the
  state machine; the bound is a constant, not a per-call guess.

## 4. Enum sensors

* Window-monitor contact position: options `closed` / `tilted` / `open`,
  translated (`translation_key`), unique id `<uuid>-state` — see
  `binary_sensor.md` §4. [D] p. 142.
* Room-controller **override reason**: an enumeration of the twenty-one codes
  the document lists for `overrideEntries.reason` (p. 74: none, presence →
  comfort, window open → eco+, comfort/eco/eco+ overrides, the two prepare
  states, source demand, heating or cooling forbidden, manual, no heating or
  cooling available, low request, pause timer, different mode, load shedding,
  locked, device offline, mode differs from the central one), each shown
  through a translated state value, plus `unknown` for any code outside the
  list — the option list grows when an unseen code arrives so the value is
  never dropped. Diagnostic. Unique id = the `overrideReason` **state uuid**.
  [D] p. 75 for the state and p. 74 for the code list; behaviour of codes a
  firmware sends beyond the documented set → `F#26`.
* Tracker entries: the control publishes its entry list as a JSON list of
  strings on the `entries` state; the sensor offers them as enum options
  (translated labels are not possible — these are installer strings) [D] p. 134,
  [I] the wire shape → `F#17`. A tracker nested under another control (for
  instance an alarm's sensor list) is found by walking sub-controls too.

## 5. Room-controller and climate-controller sub-sensors

| Sensor | Unique id | Notes |
|---|---|---|
| Comfort temperature | the `comfortTemperature` state uuid | diagnostic, temperature class |
| Comfort temperature (cool) | the `comfortTemperatureCool` state uuid | diagnostic |
| Override reason | the `overrideReason` state uuid | see §4 |
| Climate controller demand summary | `<uuidAction>` of the `ClimateController` / `ClimateControllerUS` control | state is a summary of how many rooms are heating or cooling; the per-room demand is published to the room controllers internally |

* All sub-sensors of one control share the **parent's** device.
* The climate controller's list state is a JSON array of per-room objects with a
  `demand` field (1 = heating, −1 = cooling, 0 = idle) [D] p. 46; an unparsable
  payload is logged at debug and leaves the previous summary.

## 6. NFC reader (`NfcCodeTouch`) — credential rules

This is an access-control device. The reader's `lastcode` and `lasttag` states
are **credentials**, and every user-facing channel — state, attribute, event
payload, log line, diagnostics output — runs them through the single exclusion
list (`foundation.md` §10). The `events` text can carry a code too (an installer
can name an action after one), so its **values** go through the same list. [I] the
documented state list of the reader does not include these runtime states, so the
set of credential-carrying states cannot be sourced from the document → `F#21`.

| Entity | Unique id | Category | Value |
|---|---|---|---|
| Last user | `<uuidAction>` | — | the `lastuser` text (who) |
| Code date | `<uuidAction>-code_date` | diagnostic | timestamp: the reader's `codeDate` |
| Last access | `<uuidAction>-history_date` | diagnostic | timestamp: `historyDate`; only created when that state exists |
| Device state | `<uuidAction>-device_state` | diagnostic | the reader's online/offline text |

* Timestamps: `codeDate` and `historyDate` are **Unix milliseconds** — the
  reader section says exactly that ("unix timestamp in milliseconds",
  [D] p. 90) — not the 2009 Loxone epoch. Reading them as 2009-epoch
  milliseconds put a 2026 event in 2065. [O] `F#21`.
* A per-authentication **event** is fired when the code/history date changes,
  carrying the control uuid, the control name, the owning config entry id, the
  user and the parsed instant (ISO-8601 UTC). Nothing credential-shaped is in
  the payload. The first value seen in a session is a baseline and fires nothing.
  → `event.md`.
* The last-user sensor is the **main** entity of the reader device (no name of its
  own); its state is a "who", so it must never be recorded if it could contain a
  code — it cannot, by construction, because it reads `lastuser` only.

## 7. Message centre and notifications

* The document gives the top-level `messageCenter` section as the System
  Status with one state, `changed` [D] p. 14–15. That the section holds one
  control per message category, and what the entry fields are once the
  entries are fetched, are not documented [I] → `LC-R.5a-10`, which records
  the payload keys from a live reply. On that shape the platform builds one
  diagnostic sensor per message-centre control: the state is the highest
  active severity class (0 = nothing active) and an attribute carries the
  per-severity counts. Unique id = that control's `uuidAction`.
* An entry whose severity is high enough is mirrored as a **repair issue**
  (non-persistent, per config entry and per message-centre entry) so the user is
  told in the UI; when the entry is resolved the issue is removed. [I] which
  entry fields exist and which severities deserve an issue → `LC-R.5a-10`.
* Resync is driven by the counter: whenever `changed` moves forward, exactly one
  request for the entries goes out. The document calls `changed` a "Unixtimestamp"
  [D] p. 15; the recorded evidence has it as milliseconds on the 2009 Loxone
  epoch — see `foundation.md` §6 before "correcting" it. The reply arrives
  without a stream uuid, so it is delivered on the entry's whole-message
  signal [I] the request verb and the reply shape → `LC-R.5a-10`.
* The Miniserver's global notification text (the `notifications` entry of
  `globalStates` [D] p. 11) is one diagnostic sensor on the hub device,
  unique id = that state uuid.

## 8. Hub diagnostics (unique ids frozen)

| Sensor | Unique id | Class | Default |
|---|---|---|---|
| Last state message | `<serial>-loxone_keep_alive_sensor_uuid` | timestamp, diagnostic | **disabled** |
| Firmware version | `<serial>-loxone_software_version_uuid` | diagnostic | enabled |
| Messages in | `<serial>-loxone_traffic_inbound` | measurement, `msg/min`, 1 decimal, diagnostic | enabled |
| Messages out | `<serial>-loxone_traffic_outbound` | measurement, `msg/min`, 1 decimal, diagnostic | enabled |

* All four sit on the hub device and need the serial for a stable id; without a
  serial they are not created.
* The keep-alive sensor is disabled by default: it is a debugging aid, and an
  always-on per-minute timestamp sensor is noise in the recorder. [I] the
  disabled-by-default choice is ours → `LC-R.5a-11`.
* Traffic rates are sampled on a fixed interval; when nothing arrives the next
  sample reads 0 rather than continuing to report the last busy rate, and the
  cumulative counter is an attribute.
* The firmware string is normalised: `softwareVersion` arrives as a list of
  numeric parts on some servers (recorded by the 2026-09-10 baseline sweep) and
  as one completed string on others, so parts are joined and strings pass
  through whole — iterating a string as if it were parts produces nonsense
  built from single characters [O]. An unusable value leaves the sensor
  `unknown` [D] `msInfo` p. 9.

## 9. Window-monitor counters

One sensor per counter the monitor advertises: open and tilted (enabled),
closed, locked and unlocked (disabled by default — they are only interesting
when something is wrong), offline (disabled, diagnostic). Measurement class,
integer values, all on the monitor's device, unique id = the counter's state
uuid. [D] p. 142; [I] the enabled/disabled split is ours → `LC-R.5a-11`.

## 10. Presence sub-readings

A presence detector may publish illuminance and noise readings [I]: the
Structure File's state list for the block does not include them, and the
community evidence is that users get lux/noise by enabling the block's outputs
as virtual analog sensors (which then arrive as `InfoOnlyAnalog`, §1). Keep the
path, guarded: only states that actually exist become sensors, and they share the
presence detector's device. → `F#23`.

## 11. Attributes

`device_type`, `state_uuid`, `room`, `category` (see `foundation.md` §8), plus:
`total` on the traffic sensors, the per-severity counts on a message-centre
sensor, `loxone_icon` / `color` on a status sensor, `raw_state` / `monitor` /
`install_place` on window contacts. Numeric values are numbers, not strings.

## 12. Improvements

* **`-1` is "no reading", 0 is a number.** The sentinel check is numeric and
  explicit; a genuine 0 % humidity or 0 W reading is reported as 0.
* **Precision 0 is a precision.** A format of `%.0f lx` sets a display precision
  of 0, not "unset" — tested separately from the no-precision case.
* **No state class from a unit alone**: energy-looking units on a resetting
  counter (a daily total) are `measurement`; monotonic registers are
  `total_increasing`; storage levels are `measurement`. A wrong state class
  silently corrupts long-term statistics.
* **No device class from a substring of a label.** Matching "…F…" inside a label
  like "°C Fußboden" once made every floor temperature Fahrenheit. Match whole
  unit tokens.
* **Credentials never leave the entity layer** (§6) — enforced by one rule shared
  with the event bus stripping and diagnostics, not by a copy in each place.
* **Diagnostic-first naming**: everything that describes the *connection*
  (keep-alive, firmware, traffic) is diagnostic and on the hub device; nothing
  that describes the house is.
* **Translated enum sensors**: window position and override reason use
  `translation_key` + `options`; installer-authored lists (tracker entries, moods)
  stay verbatim.
* **One sensor per value, no duplicate from a second platform**: a value that
  both a sensor and a binary sensor could show (a presence detector's lux) is
  decided here, and the other platform references the same device instead of
  creating a second entity.
