# sensor (WP-B.11 core, WP-B.12 energy)

Numeric, text and enum sensors, meters and the energy blocks, and the
diagnostic sensors of the Miniserver itself. Sources: Structure File v17 —
`msInfo` p. 9, `InfoOnlyAnalog` p. 70, `InfoOnlyText` p. 71, `Status` p. 125,
`Meter` p. 101, `EnergyManager` p. 60, `EnergyManager2` p. 61, `PowerUnit`
p. 143, `Wallbox` (Gen 1) p. 41–42, `EnergyFlowMonitor` p. 61–63,
`PresenceDetector` p. 113, `Tracker` p. 134, `WindowMonitor` p. 142,
Intelligent Room Controller v2 p. 72–78, `ClimateController` p. 45–48, and
the `messageCenter` section p. 14–15. Library side of the same facts:
aioloxone `docs/spec/structure.md` §5.4 (the unit-category table, cited as
`LIB structure §5.4`), `docs/spec/controls/energy.md` (`LIB energy`),
`controls/access-security.md` (`LIB access`), `controls/system.md`
(`LIB system`) and `controls/ventilation.md` (`LIB ventilation`), read at
library `main`; the library names this file uses are the names those files
publish today, and aioloxone `WP-F.12` (unmerged) may only add to them.
Live checks: `F#17` (tracker payload — the *sensor* row, not the intercom
row, see `LIVE-CHECKS.md`), `F#19` (meter registers), `F#21` (NFC
timestamps, open), `F#23` (presence sub-readings), `F#25` (status icon
payload), the 2026-09-10 baseline sweep (meter registers, confirmed).

Section numbers are referenced from other files (`number.md`, `weather.md`,
`valve.md`, `WP-B.9`, `WP-B.11`, `WP-B.12`): §1, §2, §4, §5, §6, §11 keep
their numbers, new material is a subsection or a new number at the end.

## 1. Numeric sensors from virtual analog states (`InfoOnlyAnalog`)

* One sensor per control, unique id `<uuidAction>`: a virtual analog state is
  addressed by its own control uuid. [D] p. 70.
* Unit and display precision come from the control's `details.format`
  (`foundation.md` §6); the Miniserver's temperature unit fills in a bare `°`.
* The library decodes the value stream through `analog_value` (aioloxone
  `controls/inputs.md` §Analog values): **the generic decoder carries no
  marker** — "−1 on an analog value is a reading, not 'no reading'" — and the
  integration adds no −1 rule of its own (`foundation.md` §6). [D] aioloxone
  `controls/inputs.md` §InfoOnlyAnalog; the old error sentinel is retired by
  that spec, with the interface regeneration pending the library's WP-F.12
  public-API row — the shipped interface file still exports the sentinel and
  `analog_value` still maps −1 to "no reading" until that row lands (the same
  pending-lane disclosure as `foundation.md` §6). Whether some *named* analog
  state nevertheless carries a no-value marker stays an open question in the
  library's live-check ledger — and such a marker is handled by the table that
  owns that state, never by a generic rule here.
* Classification is by **unit token first**, then by the control's own name
  and category (§1.2). A unit token is matched whole, never as a substring of
  a label (`§12`).

| Unit token | Device class | State class |
|---|---|---|
| °C / °F / ° (resolved) | temperature | measurement |
| km/h | wind_speed | measurement |
| Wh / kWh / MWh | energy | see §1.2 — never `measurement` |
| W / kW | power | measurement |
| V / mV | voltage | measurement |
| A / mA | current | measurement |
| l, m3 | water (a metered volume) or none (a level) | see §1.2 |
| l/h, l/min, l/s, m3/h | volume_flow_rate | measurement |
| lx | illuminance | measurement |
| W/m² | irradiance | measurement |
| ppm (and named as CO₂ by name/category) | carbon_dioxide | measurement |
| dB | sound_pressure | measurement |
| % **and** the name or category says humidity | humidity | measurement |
| % **and** the name or category says battery | battery | measurement |
| % with nothing else to go on | none | measurement |
| currency per energy (`€/kWh`, `₽/kWh`, …) | none | measurement (see §2.5) |
| anything else, or no token | none | measurement |

* Home Assistant's own compatibility table (`homeassistant.components.sensor.const`)
  is binding and is the reason two rows above have no `measurement`:
  `energy`, `water`, `gas` and `volume` accept **only** `total` or
  `total_increasing`; `battery` accepts only `measurement`; `monetary`
  accepts only `total`; `timestamp` accepts none. A combination outside that
  table is refused by the platform (it logs "using state class … which is
  impossible considering device class") and never reaches a dashboard
  usefully.

### 1.1 Unit normalisation (Loxone token → Home Assistant unit)

The Loxone side spells units the way the library's category table records
them (`LIB structure §5.4`); Home Assistant expects its own strings, and
`l`, `m3` and `l/h` are not among them. One table, in one helper, applied to
every numeric sensor of every control family — a token that is not in the
table gets **no unit and no device class**, and the number is still shown.

| Loxone token | Home Assistant unit | Device class | Source |
|---|---|---|---|
| `°C` / `°F` / `℃` / bare `°` | `°C` / `°F` (bare `°` from `msInfo.tempUnit`) | temperature | [D] `foundation.md` §6 |
| `Wh`, `kWh` | `Wh`, `kWh` | energy | [D] `LIB structure §5.4` |
| `MWh` | `MWh` | energy | [I] the token is in no observed format — `LC-R.2b-3` (library-owned) |
| `W`, `kW` | `W`, `kW` | power | [D] `LIB structure §5.4` |
| `l` | `L` | water, or none for a level | [R] documented unit-template set; the class split is §1.2 |
| `m3` | `m³` | water, or none for a level | [R] as above |
| `l/h` | `L/h` | volume_flow_rate | [R] as above |
| `l/min`, `l/s` | `L/min`, `L/s` | volume_flow_rate | [I] seen in project formats, no document enumerates them — `LC-R.2b-3` |
| `m3/h` | `m³/h` | volume_flow_rate | [R] as above |
| `%` (from `%%`) | `%` | §1.2 keyword split | [D] `foundation.md` §6 |
| `lx` | `lx` | illuminance | [D] `LIB structure §5.4` |
| `W/m²` | `W/m²` | irradiance | [D] `LIB structure §5.4` (the weather field table carries it [O]) |
| `ppm` | `ppm` | carbon_dioxide only with a CO₂ name/category, else none | [I] → `LC-R.5a-10` |
| `km/h` | `km/h` | wind_speed | [D] weather/`format` strings |
| `s`, `min`, `h`, `d` | the matching Home Assistant time unit | duration | [I] the single-letter suffix is unobserved — `LC-R.2b-3` |
| anything else, including a currency-per-energy rate and a label-only suffix | *no unit* | none | intended behaviour: an unmapped token is not a claim |

* Case matters going **out**, not going **in**: the token is matched
  case-insensitively, the emitted unit is Home Assistant's own spelling
  (`L`, not `l`; `L/h`, not `l/h`), because the recorder and the unit
  converters key on that spelling.
* A percent, a bare number and an unmapped token never gain a device class
  from the *name* alone; the keyword split of §1.2 is the only naming rule.

### 1.2 Running totals, resetting counters and the keyword list

* A counter that only ever grows is `total_increasing`. A counter that
  **resets by design** (a period total, a "today" register) is
  `total_increasing` too, or `total` together with `last_reset` when the
  integration can name the reset moment — never `measurement` with an energy
  or water device class, which the platform refuses (§1's table), and never a
  silent `measurement` with the class dropped so the number survives: the
  reset is what `total_increasing` means to the statistics engine.
* Whether a Loxone value is a counter or a level is a wording question,
  because the block does not say so. One keyword list decides it, matched on
  whole normalised words of the control's name and category, case-insensitive,
  in the installer's language: `total`, `meter`, `zähler`, `compteur`,
  `counter`, `count`, `summe`. A hit means counter (`total_increasing`);
  no hit with an energy or volume token means the class is **dropped to none**
  and the state class to `measurement` — an honest plain number — rather than
  guessing a counter. [I] the word list is wording-based → `LC-R.5a-10`; the
  taken-over side of the same rule is `storage-layout.md` §3a.
* A text-valued control must never carry a numeric state class. [D] a `%s`
  format is text.
* −1 on the analog stream is a number like any other (§1): there is no
  generic sentinel to map to `unknown`, and 0 is a number. `unknown` appears
  where no value has arrived, or where the table owning a **named** state
  documents a marker for it — never from a blanket rule.

## 2. Meters and the energy blocks (WP-B.12)

**The register set belongs to `Meter` alone.** The library's register loop
finds nothing on `EnergyManager`, `EnergyManager2`, `PowerUnit` or `Wallbox`
— those four advertise none of `actual`/`total`/`totalNeg`/`storage` as
states, and the library regression-tests that emptiness [O field-run over
real controls] (`LIB energy`, "Meter never yields registers for the other
energy blocks"). Running the Meter table over them produced sensors whose
state uuid pointed at a stream that never exists: the sensors exist, the
values never do. Each of the five energy families therefore gets **its own
table** below, and a control only yields sensors for the states it actually
advertises. [D] per-type state lists, `LIB energy`; [O] the emptiness above;
`F#19` (which asked this question on a Miniserver without those four blocks)
stays open for the four blocks and is **not** evidence for the shared table.

`tests/parity/not_continued.yaml` (B.12's ids, moved by the release gate: owner
decision Q2 — these are removals, not exceptions; C.7) is where the
ids of §2.6 go; nothing else may retire a frozen id.

### 2.1 `Meter` — the one block with registers

`meter_registers(meter)` yields one register per **advertised** state, in the
structure file's state order [D] p. 101 (`LIB energy`, "Meter"):

| Register | Role (library) | Name | Device class | State class | Unit | Format detail | Default |
|---|---|---|---|---|---|---|---|
| `actual` | power | `Actual` | power | measurement | from format | `actualFormat` | enabled |
| `total` | energy total | `Total` | energy | `total_increasing` | from format | `totalFormat` | enabled |
| `totalNeg` | energy export | `Total Neg` | energy | `total_increasing` | from format | `totalFormatNeg` → `totalFormat` → `%.1f` [D] p. 101 | enabled |
| `storage` | storage percent | `Level` | see §2.2 | measurement | `%` | `storageFormat` | enabled |
| `totalDay`, `totalWeek`, `totalMonth`, `totalYear` | period energy totals | `Total Day`, `Total Week`, `Total Month`, `Total Year` | energy | `total_increasing` (owner Q2) | from format | `totalFormat` | **disabled** |
| `totalNegDay`, `totalNegWeek`, `totalNegMonth`, `totalNegYear` | period export totals | `Total Neg Day`, … | energy | `total_increasing` (owner Q2) | from format | `totalFormatNeg` chain | **disabled** |

* [O] `actual` → power/measurement and `total` → energy/`total_increasing` are
  the one recorded row: the 2026-09-10 baseline sweep read it on 7 meters.
  [D] p. 101 documents the registers and their format details; the period
  totals are documented since 13.01 and are **absent, not zero**, on older
  meters (`LIB energy`, Improvements).
* Period totals are disabled by default: they are four more cards per meter
  that restate the same energy, and the energy dashboard uses the running
  totals. [I] the disabled-by-default choice is ours → `LC-R.5a-11`.
* **A meter that reports power only stays a power sensor.** Home Assistant
  2026.11 derives the energy figure itself when the owner adds such a device to
  the Energy dashboard: "Add an individual device, a solar panel, or your home
  consumption with only a power sensor, and when you save, Home Assistant offers
  to derive the energy sensor from it, or to reuse one you derived from the same
  sensor earlier" [D — HA www.home-assistant.io/blog/2026/11/04/release-202611/]. The
  split this file already draws stays the rule: where Loxone reports an energy
  register (`total`, `totalNeg`, and the period totals on a meter that has them)
  the integration publishes **its own** energy sensor — that counter is the
  Miniserver's own value, its entity id is frozen for the takeover and
  `§3a`'s statistics rows key on it, and a derived sensor must not shadow it.
  Where a meter or an `EnergyFlowMonitor` node reports only power, the power
  sensor is published as it is and nothing integrates it further: **no
  integration-side sum** (`RiemannSumHelper` or a `total_increasing` sensor fed
  from a power state), because a total this code computes is a claim about
  metered energy that only the Miniserver may make, it would reset its history
  on every restart of an entity that has no source counter, and the owner gets
  the same figure from Home Assistant in one click. `docs/integration.md` names
  the option for the owner (B.12's documentation step).
* All registers of one meter are **one device**: they carry the parent
  control's identifier, name and model, so the device registry merges them. A
  sub-sensor must never be able to rename or re-model the shared device
  (`foundation.md` §1.2).
* Unique ids are the register's own **state uuid** (frozen,
  `storage-layout.md` §3), not `<uuidAction>-<register>`.
* Device `model` for the meter family: the control type. A legacy `Meter`
  with a free-form `details.type` (say `Module Meter`) instead shows that text
  with only its first letter in upper case, followed by a space and the word
  `Meter` — a literal composition rule, because the string sits on the device
  card. The rest of the text is kept exactly as the block spells it, so
  `legacy` becomes `Legacy Meter` and `Module Meter` becomes
  `Module Meter Meter` [S]; the composition never trims a repeated word.
  A `Meter` without that detail is `Meter`. [I] the exact spelling is
  user-visible data → `LC-R.5a-11`.
* A missing format detail does not abort the platform: it falls back to the
  library's chain and then to the bare default `"%.1f"`, which carries **no
  unit** — a sensor with no unit rather than a wrong one.
* A meter whose total decreases (a replaced meter, a cleared counter) is left
  to Home Assistant's statistics: the entity reports what the Miniserver says
  and keeps `total_increasing`; the integration must not compensate. [I]
  whether Loxone ever resets a register in place → `F#19` (open).

### 2.2 The storage register — one model (owner Q1)

`storage` is a **storage meter's state of charge**, not an amount of energy:
the library's `storage_percent(raw, storageMax)` divides the raw value by
`details.storageMax`, which the document states "equals 100 % filled storage"
[D] p. 101 (`LIB energy`), and returns `None` when either side is missing.

* Model: percent of `storageMax`, `device_class=battery`,
  `state_class=measurement`, unit `%`, unclamped (an over-full value is
  reported as it arrives [D]) — `battery` is the only Home Assistant
  percentage class whose state class is `measurement`, so the pair is legal.
* **Takeover-visible** (owner Q1, recorded for `storage-layout.md` §3a and
  `declared_exceptions`): a taken-over `Level` sensor arrives as energy +
  `measurement`, which the platform refuses outright (§1's table), so this is
  a correction, not a preference; it still needs the owner's
  `declared_exceptions` entry before C.7 may accept it, and the record of what
  the install really stored is `LC-I.F7-2`.
* Whether the Loxone app renders the same percentage is unverified → library
  `LC-A.12-1`. The entity does not wait for it: the division is documented.
* No `storageMax` (or a non-positive one): `storage_percent` is `None`, so the
  sensor reports the **raw** value with its own format unit and **no device
  class** — a number, not a fake percent. A storage register on a
  *non-storage* meter (`details.type` unidirectional/bidirectional) is not a
  state of charge either; it is exposed the same plain way. The document's
  `legacy` label for old meter objects and any free-form type text are
  non-storage too — a battery card would claim a state of charge the block
  never reported [S]. [I] which `details.type` spellings real storage meters
  carry → `LC-G.14-2` (the library's meter-type census); a real storage meter
  that turns out to carry another spelling moves this rule, with the census.
* The sensor is never `energy` and never a `total_increasing`: a level that
  goes down is not a counter, and an energy-class level corrupts the energy
  dashboard.

### 2.3 `EnergyManager` (v1) and `EnergyManager2`

Not meters. Sensors only for the states the block advertises; unique id = the
**state uuid** of each (`storage-layout.md` §3, `<state uuid>` row).

| Control | State | Name | Device class | State class | Unit | Notes |
|---|---|---|---|---|---|---|
| `EnergyManager2` | `Gpwr` | `Grid Power` | power | measurement | kW | signed: negative = export [D] p. 61 |
| `EnergyManager2` | `Spwr` | `Provided Power` | power | measurement | kW | [D] p. 61 |
| `EnergyManager2` | `Ppwr` | `Consumed Power` | power | measurement | kW | [D] p. 61 |
| `EnergyManager2` | `Ssoc` | `State of Charge` | battery | measurement | % | [D] p. 61 |
| `EnergyManager2` | `MinSoc` | `Minimum State of Charge` | battery | measurement | % | diagnostic, disabled by default [D] p. 61 |
| `EnergyManager2` | `MaxSpwr` | `Maximum Power` | power | measurement | kW | diagnostic, disabled by default; hidden when `details.MaxSpwrLocked` says it is not writable [D] p. 61 |
| `EnergyManager` | *(none)* | — | — | — | — | the v1 block's only value states are its `loads` **text** event; the load list is an attribute/extra, not a sensor (§2.7) [D] p. 60 |

* [D] the state lists are `LIB energy` §EnergyManager/§EnergyManager2 with
  their units; the *device classes and which of them are diagnostic* are ours,
  derived from §1.1 — no new hardware claim.
* A negative power is a real value (export), never `unknown`: §1 knows no
  generic sentinel and the library's energy decoders define none
  (`foundation.md` §6).

### 2.4 `PowerUnit`

| State | Name | Device class | State class | Unit / decoding | Notes |
|---|---|---|---|---|---|
| `outputPower` | `Output Power` | power | measurement | kW | [D] p. 143 |
| `CP1`…`CP7` | `Charge Power 1`…`7` | power | measurement | kW | one sensor per **advertised** state, so a 3-CP unit has three [D] p. 143 |
| `batteryStateOfCharge` | `Battery` | battery | measurement | % | [D] p. 143 |
| `supplyTimeRemaining` | `Supply Time Remaining` | **timestamp** | none | — | the document's value is the *end of backup supply* as a Unix timestamp, and **0 means unknown / not applicable** [D] p. 143 (`LIB energy`) → `unknown`, not 1970 |
| `fuse` | — | — | — | — | a bitmask, not a number: no sensor here, it belongs to a diagnostic attribute (§2.7) [D] p. 143 |
| `deviceInfo` | — | — | — | — | a bitmask decoded by the library's `device_info_flags`; not a sensor state (§2.7) [D] p. 143 |

* Bitmasks never become numeric sensors: a number on a card invites an
  automation on a bit layout the document does not freeze. The bit-base
  reading itself is open on the library side (`LC-A.12-2`).

### 2.5 `Wallbox2` (alias `Wallbox`), prices

* Meter-like registers, exactly `actual` + `total` ("see Meter") [D] p. 41
  (`LIB energy`) — the same rows and classes as §2.1's first two, and **no**
  `totalNeg`, `storage` or period registers.
* Other value states: `limit` (power, measurement, kW) [D] p. 41;
  `pricePerHour` and `pricePerkWh` (§1.1's rate row); `session` is a JSON
  document the library parses (`parse_wallbox_session`), not a sensor (§2.7).
* **Names on the wallbox device** (each state's entity name; ids stay the
  state uuid, `storage-layout.md` §3):

  | State | Name | Evidence |
  |---|---|---|
  | `actual` | `Actual` | §2.1's first row, applied by "see Meter" above [D] p. 41 |
  | `total` | `Total` | §2.1's second row, applied by "see Meter" above [D] p. 41 |
  | `limit` | `Charge Power Limit` | [S] integrator ruling at the WP-B.12 merge (2026-11-14), the name the package first shipped; legacy had no name |
  | `pricePerHour` | `Price per Hour` | [S] integrator ruling at the WP-B.12 merge (2026-11-14), the name the package first shipped; legacy had no name |
  | `pricePerkWh` | `Price per kWh` | the prices row below, which names it [S] |

* **Prices**: `monetary` requires `state_class=total` (§1's table), which an
  instantaneous price is not, and the unit must be a plain currency. A Loxone
  price format is a *rate* (`%.3f€/kWh` for a `SpotPriceOptimizer` [D]
  `LIB energy`), so the honest row is: no device class, no unit, `measurement`,
  and a name that says what the number is (`Price per kWh`). Only a format
  whose **whole** unit text is one bare currency token — the symbol or the
  upper-case ISO 4217 code, nothing else — gets `monetary` + `total`; a rate,
  a text that merely starts with a currency (`%.2f € / kWh`, `%.2f EUR pro h`)
  and a lower-case spelling (`%.2f eur`) do not. [I] which
  spellings real formats carry, and whether `details.format` is present at all
  on a wallbox → `LC-I.F9-6`.
* The currency is never read from `msInfo.currency` to build a unit: the
  library lists `currency` among the structure file's project fields that must
  not reach logs, fixtures or docs (`LIB structure` SR-7.5). The unit comes
  from the control's own format string or nowhere.
* The documented price sentinel −1337 means "no price identifier" and decodes
  to *no value* [D] (`LIB energy`): the sensor is `unknown`, not −1337 and not
  0.

### 2.6 Declared exceptions: legacy ids this spec no longer produces

The legacy integration ran §2.1's register table over all five energy
families, so a taken-over house can hold `Actual` / `Total` / `Total Neg` /
`Level` sensors on an `EnergyManager`, `EnergyManager2`, `PowerUnit` or
`Wallbox` device whose ids are state uuids of streams those controls do not
push. This spec does not produce them (§2).

* They are **not** adopted: an entity that can never receive a value is a
  permanently `unavailable` card. They go on the "not continued" list of the
  takeover (`storage-layout.md` §3a, C.3), each with the register name and the
  control type; B.12 wrote the id set with the per-type document section as
  its evidence, and the release gate keeps it in
  `tests/parity/not_continued.yaml` (owner decision Q2: removals, not
  exceptions).
* The `Meter` rows themselves are **not** exceptions: they keep their frozen
  ids, units and classes verbatim (§2.1's first four rows are the parity
  rows).
* The `Level` model change (§2.2) is a separate, single takeover-visible
  change and stays on a `Meter`.
* [I] whether a real install still holds such entities is a registry question,
  not a hardware one → `LC-I.F7-2` (the owner's entity-registry dump), which is
  what `storage-layout.md` §3a is corrected from.

### 2.7 Energy data that is not a sensor

Kept named here so no package re-invents an entity for it:

* load lists (`EnergyManager.loads`, `EnergyManager2.loads`), the wallbox
  `session`, and the `fuse` / `deviceInfo` bitmasks are **attributes or
  diagnostics**, decoded by the library helpers named in `LIB energy`; the
  timestamps inside them are in the bases that file records (seconds since
  2009 for `activeUntil`/`minimumActiveUntil`, Unix seconds in a wallbox
  session), converted by the shared helper (`foundation.md` §6).
* `EnergyFlowMonitor` is a node **tree**, not a state list: nodes carry
  `actualEfmState` only on root-level nodes [D] (`LIB energy`), so
  `storage-layout.md` §3's `<state uuid>` shape is the id for a sensor built
  from one, the node's title is its name, and the node type fixes the sign:
  Grid < 0 exporting / > 0 consuming, Storage < 0 charging / > 0
  discharging, Production > 0, Load > 0 [D] p. 61–63. Sign is reported as it
  arrives; the integration never flips a grid value to "positive means import".
* EFM **totals and views** (`get/{view}`, `getNodeValue/…`, views
  `actual, day, week, month, year, lifetime` [D]) are **not in 1.0**: they
  arrive as command replies, which needs a coordinator and a fetch policy this
  file does not have a rule for yet. `WP-B.12` ships no EFM total. [I] which
  nodes carry `actualEfmState` and what unit their format carries on a real
  EFM → `LC-I.F9-3`; the per-node actual sensor is conditional on it.
* B.12's list of EFM states (`Ppwr`, `Gpwr`, `Spwr`, `Pre`, `Pri`, `CO2`) is
  not a documented state list for this block [D absence, `LIB energy`]: those
  sensors are **not in 1.0** unless a document or a capture names them.

### 2.8 Ventilation sub-readings (decided with `fan.md`)

The ventilation block publishes its readings as its own states [D] p. 96–97
(`LIB ventilation`); `fan.md` owns the fan entity and points here. Every
reading is a sensor on the **parent control's** device with the reading's
**state uuid** as its unique id (frozen `<state uuid>` row) — never a suffix
on the fan's `<uuidAction>`, and never a fan attribute.

This table is the **single inventory**: `fan.md` lists no parallel table and
the fan keeps no shadow attributes for any of these values — one home per
reading (§12), decided once so a parallel wave cannot orphan a row.

| State | Name | Device class | State class | Unit / decoding | Default |
|---|---|---|---|---|---|
| `temperatureIndoor` | `Indoor Temperature` | temperature | measurement | from format | enabled |
| `temperatureOutdoor` | `Outdoor Temperature` | temperature | measurement | from format | enabled |
| `temperatureTarget` | `Target Temperature` | temperature | measurement | from format | diagnostic, disabled |
| `humidityIndoor` | `Humidity` | humidity | measurement | % | enabled |
| `humidityMax` | `Humidity Limit` | humidity | measurement | % | diagnostic, disabled |
| `airQualityIndoor` | `Air Quality` | carbon_dioxide | measurement | ppm | enabled |
| `airQualityMax` | `Air Quality Limit` | carbon_dioxide | measurement | ppm | diagnostic, disabled |
| `presenceMin` / `presenceMax` | `Presence Minimum` / `Presence Maximum` | none | measurement | % | diagnostic, disabled |
| `absenceMin` / `absenceMax` | `Absence Minimum` / `Absence Maximum` | none | measurement | % | diagnostic, disabled |
| `frostTemp` | `Frost Protection` | temperature | measurement | from format | diagnostic, disabled |
| `overwriteUntil` | `Override End` | timestamp | — | Unix seconds → datetime; **0 = no timer** → state `unknown` | diagnostic, disabled |
| `ventReason` | `Ventilation Reason` | enum | — | translated name, static options | diagnostic, disabled |
| `mode` | `Airflow Mode` | none | — | the `details.modes` name for the reported id, installer text | diagnostic, disabled |
| `controlInfo` | `Service Message` | enum | — | the decoded `level` word; `title` / `desc` / `link` as attributes | diagnostic, disabled |

* [D] the state list and units are `LIB ventilation` §States (aioloxone
  `controls/ventilation.md`); the class and enabled split follows
  §1.1/§1.2 and is ours → `LC-R.5a-11`.
* `speed` has **no row**: it is the fan entity's own domain property
  (`fan.md` §2), and a second sensor repeating the percentage the fan card
  already shows is the duplicate §12 forbids. `presence` is a
  **binary_sensor** (`binary_sensor.md`), likewise not a row here.
* `overwriteUntil` is **Unix seconds** [D] (`LIB ventilation` §States):
  greater than 0 → the override end rendered as a datetime through the shared
  conversion (`foundation.md` §6); `0` means *no timer* → state `unknown`,
  never a 1970 timestamp.
* `ventReason` options are the documented codes, translated
  (`translation_key`): 0 basic ventilation, 1 increased ventilation, 4 stop (`St` input),
  5 window (`Iw`), 6 turbo (`Tb`), 7 manual (timer), 8 exhaust (`Ex`),
  9 fall-asleep (`Sl`), 10 frost protection [D] (`LIB ventilation` §States);
  2–3 are reserved. The library's parse keeps an unknown code as a raw
  value; the **sensor maps only documented codes** — anything else leaves the
  state `unknown` (§4's static-options rule, no option literally named
  `unknown`).
* `mode` shows the name the installer gave the airflow mode
  (`details.modes`, named back by the library's `ventilation_mode_name`);
  project text stays verbatim, and an id with no entry leaves the state
  `unknown`.
* `controlInfo` [D] (`LIB ventilation` §States) is the JSON object
  `{level, title?, desc, link?, action?{name, cmd}}` — never printed raw: the
  state is the decoded level word (0 ok / 1 error / 2 warning / 3 info,
  translated enum), `title`, `desc` and `link` are attributes, and the
  action's `cmd` is a **command word — never an attribute**. Clearing the
  message is the `ackFilterChange` button (`button.md` §2), not this sensor.
* `temperatureSupport` (−1 cooling / 0 none / 1 heating) is a **capability**,
  not a reading: it lands in diagnostics (`diagnostics` rules), never in an
  entity.
* Which of these states a Gen-2 block actually pushes (in particular
  `presence`, `airQualityIndoor` on a non-CO₂ project, and the limits) is
  [I] → `LC-I.F9-5`. A state that is not in the control's `states` map creates
  no entity, so the failure mode is a missing card, never an orphan.

## 3. Text sensors

* `InfoOnlyText` produces a read-only sensor: unique id `<uuidAction>`, state
  = the text [D] p. 71. Long text is truncated to a bounded length so a huge
  payload cannot bloat the state machine; the bound is a constant, not a
  per-call guess.
* A `TextInput` gets **no** sensor. Its writable `text` entity (`text.md`,
  B.19) shows the same value and can change it; a second read-only entity for
  one value is the duplicate §12 forbids, and it doubles the state-machine
  churn for no information. **Takeover-visible**: if `LC-I.F7-2`'s registry
  dump shows a taken-over `sensor.<text input>` with id `<uuidAction>`, it is
  a "not continued" entity in C.3 (the value survives in the `text` entity with
  the same id shape), never an adopted duplicate — `text.md` owns the writable
  entity and B.19 builds it.
* `Status` (structure type `TextState`): the text state is the sensor value;
  the block also publishes `iconAndColor`, a JSON object with `icon` (a Loxone
  icon path, not a Home Assistant icon name) and `color` (`#rrggbb`), available
  since 13.1 [D] p. 125 (`LIB inputs` documents `textAndIcon` /
  `iconAndColor`). Both are exposed as attributes (`loxone_icon`, `color`) and
  **never** as the entity's icon — a Loxone icon path is not an `mdi:` name.
  [I] the payload contents → `F#25` (open) and library `LC-A.9-7`.
* A `Status` block only ever pushes text; nothing is written into it, so the
  sensor exposes no setter, and no write path is carried along that nothing
  can reach.

## 4. Enum sensors

* Window-monitor contact position: options `closed` / `tilted` / `open`,
  translated (`translation_key`), unique id **`<contact uuid>-state`** (frozen
  shape, `foundation.md` §1.1 — keyed on the contact's uuid, never the
  reporting monitor's) — see `binary_sensor.md` §4. [D] p. 142.
* Room-controller **override reason**: an enumeration of the twenty-one codes
  the document lists for `overrideEntries.reason` (p. 74: none, presence →
  comfort, window open → eco+, comfort/eco/eco+ overrides, the two prepare
  states, source demand, heating or cooling forbidden, manual, no heating or
  cooling available, low request, pause timer, different mode, load shedding,
  locked, device offline, mode differs from the central one), each shown
  through a translated state value. A code outside the list leaves the state
  `unknown` (Home Assistant's own unknown state): the option list is **static
  and carries no option literally named `unknown`** — inventing an option the
  code table does not name is how enum entities grow phantom states. Diagnostic. Unique id = the `overrideReason` **state uuid**.
  [D] p. 75 for the state and p. 74 for the code list; behaviour of codes a
  firmware sends beyond the documented set → `F#26` (open).
* Tracker entries: the control publishes its entry list as one **text** value
  whose lines are separated by `|`, with the control character `\x14` marking a
  newline inside a line — the library's `tracker_entries` owns that parse and
  it is the documented form [D] p. 134 (`LIB access` §Tracker). A JSON-array
  payload is accepted by the library as a tolerated alternative, seen by others
  and not here [X, `LC-A.10-5`]; this spec does not treat it as the shape, so
  no branch here is written for it.
  * The sensor's state is the entry lines joined with `, `, truncated to the
    same bounded length §3 uses (owner Q4: keep the readable list — the state
    is what the legacy card showed); the parsed list and its count are
    attributes (`entries`, `count`). [I] the payload shape on current firmware
    → `F#17` (the tracker row, **open**) and library `LC-A.10-5`.
  * An unreadable payload is *no information*: the sensor keeps its previous
    list; an empty payload is the empty list — different facts [D] (`LIB
    access`).
  * A tracker nested under another control (for instance an alarm's sensor
    list) is found by walking sub-controls too; its id is the **sub-control's
    own** `<uuidAction>` (`foundation.md` §1.1).
  * The same value is also an event stream (`event.md` §2, one event per new
    line): the sensor is the level, the event is the edge, and neither is a
    reason to drop the other.

## 5. Control sub-sensors

All sub-sensors of one control share the **parent's** device
(`foundation.md` §1.2).

| Sensor | Unique id | Notes |
|---|---|---|
| Comfort temperature | the `comfortTemperature` state uuid | diagnostic, temperature class |
| Comfort temperature (cool) | the `comfortTemperatureCool` state uuid | diagnostic |
| Override reason | the `overrideReason` state uuid | see §4 |
| Climate controller demand summary | `<uuidAction>` of the `ClimateController` / `ClimateControllerUS` control | state is a summary of how many rooms are heating or cooling; the per-room demand is published to the room controllers internally |
| Ventilation readings | the reading's own state uuid | §2.8 |
| Smoke-alarm cause | `<uuidAction>-cause_<name>` | a **binary** sensor, `binary_sensor.md` §3; listed here because both platforms read the same bitmask |

* The climate controller's list state is a JSON array of per-room objects with
  a `demand` field (1 = heating, −1 = cooling, 0 = idle) [D] p. 46; an
  unparsable payload is logged at debug and leaves the previous summary.

## 6. NFC reader (`NfcCodeTouch`) — credential rules

This is an access-control device. The reader's `lastcode` and `lasttag` states
are **credentials**, and every user-facing channel — state, attribute, event
payload, log line, diagnostics output — runs them through the single exclusion
list (`foundation.md` §10). The `events` text can carry a code too (an installer
can name an action after one), so its **values** go through the same list. [D/O]
the library owns the credential-state table (`CREDENTIAL_STATES`,
`LIB access`), which covers `lastcode`, `lasttag`, `events` and the raw tag id
`lastid`; the set is confirmed for the reader and the *nested placement*
question is library `LC-R.2b-6`. `lastuser` is **not** a credential — it is a
display name the library exposes deliberately [O] `F#21` (confirmed half).

| Entity | Unique id | Category | Value |
|---|---|---|---|
| Last user | `<uuidAction>` | — | `lastuser` text when `show_nfc_user_names` is on, otherwise `unknown` |
| Code date | `<uuidAction>-code_date` | diagnostic | timestamp: the reader's `codeDate` — **"the codes were last changed"**, nothing else |
| Last access | `<uuidAction>-history_date` | diagnostic | timestamp: `historyDate`; only created when that state exists |
| Device state | `<uuidAction>-device_state` | diagnostic | see below — a **bitmap**, not a word |

* Timestamps: `codeDate` and `historyDate` are **Unix milliseconds**, 0 =
  nothing yet [D] p. 90 (`LIB access`: "unix timestamp in milliseconds") — not
  the 2009 Loxone epoch. Reading them as 2009-epoch milliseconds put a 2026
  event in 2065. The documented base is [D]; the **raw wire spelling** (a
  number or a date string) is still open → `F#21` (**open**, date half) and
  library `LC-A.10-4`, so the conversion is one named helper with both
  spellings accepted and no claim about which arrives.
* The two timestamps answer **different** questions and must not be merged:
  `codeDate` changes when a code is **edited**, `historyDate` changes when
  someone **authenticates** [D] p. 90. Only `historyDate` drives the access
  event (`event.md` §3); firing an access event on a code-date change reported
  an intrusion every time an installer edited a code. The code-date sensor
  means "codes last changed", and its name and translation say so.
* `deviceState` (10.2+) is a **bitmap**: bit 0 offline, bit 1 dummy, bit 2 NFC
  unavailable [D] p. 90 (`LIB access`). It is therefore **not** a three-value
  enum. One sensor, `device_class` none, whose state is `offline` or `online`
  (bit 0, the only bit that changes availability), with the other bits as an
  attribute list (`flags: ["dummy"]`-style names, translated), diagnostic,
  disabled by default. A sensor that showed only "ok" would hide a reader
  whose NFC reader part is dead while it stays online. [D] the bit meanings;
  [I] which bits a real reader ever sets and how often the state is pushed →
  `LC-I.F9-2`. (The *intercom's* `deviceState` is a different thing: a code
  table, `camera.md` §5.)
* The last-user sensor is the **main** entity of the reader device (no name of
  its own). When names are off, skip both the snapshot and the subscription
  for `lastuser`. Keep the main sensor, its ID and all other reader states.
  When names are on, Recorder can store the name as entity state.

## 7. Message centre and notifications

* The document gives the top-level `messageCenter` section as the System
  Status with one state, `changed` [D] p. 14–15 (`LIB structure` SR-3.7: one
  entry per block, with uuid, name, command uuid and a states map). That the
  entry fields are once the entries are fetched is not documented [I] →
  library `LC-A.12-9` (which records the payload keys from a live reply), with
  `LC-R.5a-10` next to it for the classification side.
* **How the entries arrive.** There is no unsolicited "whole message" signal to
  listen on and this spec does not assume one. The resync is an ordinary
  command on the block's command address, through the session's `command()`
  operation, and the entries are read from the reply's
  `CommandResult.value` [contract] (`aioloxone` `docs/contract.md`, "The three
  operations"). The literal command word is the library's
  `MESSAGE_CENTER_GET_ENTRIES_COMMAND` (`getEntries/2`) [X another client's
  literal, settled-working in the field]; what the `/2` argument means is
  undocumented and must not be "fixed" to another number → `LC-A.12-9`.
* Resync is driven by the counter: whenever `changed` moves forward, exactly
  one request for the entries goes out, and a reply that arrives late is
  dropped if a newer `changed` already has a request in flight. The document
  calls `changed` a "Unixtimestamp" [D] p. 15; older evidence claims
  2009-epoch milliseconds, and the check that claim traced to (`F#21`) has its
  date half **open** — so the base is [I] and `foundation.md` §6 + library
  `LC-A.12-9` decide it. Until then nothing is "corrected" on the strength of
  either wording and no arithmetic runs on an unrecorded value; the *change*
  detection (which is all the resync needs) does not care about the base.
* One diagnostic sensor per message-centre control: state = the highest
  severity class present among open entries, an attribute carries the
  per-severity counts. Unique id = that control's `uuidAction`. [D] the block
  layout (`LIB structure` SR-3.7); [X]/[I] the severity buckets the library
  uses (`coerce_severity` / `message_center_summary`: raw > 3 critical, > 2
  error, > 0 warning, else info; a corrupt value coerces to 0 and can never
  escalate) → `LC-A.12-9`. Entries flagged historic are **counted out** [X].
* An entry whose severity is high enough is mirrored as a **repair issue**
  (non-persistent, per config entry and per message-centre entry, id from the
  library's `message_center_issue_id`) so the user is told in the UI; when the
  entry is resolved the issue is removed. Which severities deserve an issue is
  ours, and the issue text is translated → `LC-R.5a-10` (`repairs.py`, B.29).
* The Miniserver's global notification text (the `notifications` entry of
  `globalStates` [D] p. 11) is one diagnostic sensor on the hub device,
  unique id = that state uuid. **This sensor continues**: it is the taken-over
  entity, B.11 builds it, C.3 adopts it verbatim, and it is *never* re-paired
  with the notification **event** entity (`<serial>-loxone_notifications`,
  `event.md` §1) — moving `sensor` history into the `event` platform would
  break both (`storage-layout.md` §3, decision E-26). The event's payload comes
  from the same state through the library's `parse_notification` (title,
  message, level 1 Info / 2 Error / 3 SystemError, optional control uuid [D]);
  the sensor's state is the text.
* A notification state that carries plain text instead of the documented JSON
  object is not a parse failure: the library returns *no notification* and the
  sensor still shows the text [O] (`LIB system`).

## 8. Hub diagnostics (unique ids frozen)

| Sensor | Unique id | Class | Default |
|---|---|---|---|
| Last state message | `<serial>-loxone_keep_alive_sensor_uuid` | timestamp, diagnostic | **disabled** |
| Firmware version | `<serial>-loxone_software_version_uuid` | diagnostic | enabled |
| Messages in | `<serial>-loxone_traffic_inbound` | measurement, `msg/min`, 1 decimal, diagnostic | enabled |
| Messages out | `<serial>-loxone_traffic_outbound` | measurement, `msg/min`, 1 decimal, diagnostic | enabled |
| Weather service | `<serial>-loxone_weather` | the `weather` entity, not a sensor | `weather.md` §1 |
| Notification | the `globalStates.notifications` **state uuid** | diagnostic text sensor | enabled (§7) |

* All serial-bearing ids need the serial for a stable id; without a serial
  they are not created. The serial is never in an attribute or a log line
  (`storage-layout.md` §5).
* The keep-alive sensor is disabled by default: it is a debugging aid, and an
  always-on per-minute timestamp sensor is noise in the recorder. [I] the
  disabled-by-default choice is ours → `LC-R.5a-11` (the taken-over entity
  keeps whatever the owner's registry says).
* Traffic rates are sampled on a fixed interval; when nothing arrives the next
  sample reads 0 rather than continuing to report the last busy rate, and the
  cumulative counter is an attribute.
* The firmware string comes from the **connection probe**, never from
  `msInfo`: the probe reply carries `version`, and firmware 17's `msInfo`
  contains no version field at all [D] aioloxone `spec/transport.md` §2,
  `spec/structure.md` §MsInfo (SR-3.1). The typed probe result is public but
  unnamed in the interface stubs — **pending lane** — so this rule names the
  source, not a class. The value is normalised: it arrives as a list of
  numeric parts on some servers and as one completed string on others
  [O] 2026-09-10 baseline sweep (a list joined correctly), so parts are joined
  and strings pass through whole — iterating a string as if it were parts
  produces nonsense built from single characters. An unusable value leaves the
  sensor `unknown`.
* The serial in the frozen ids above is the probe's `snr`, forwarded verbatim
  by the transport [D] aioloxone `spec/transport.md` §2; `msInfo`'s serial
  field is **not** a second source — one probe result pins both the ids and
  the version.

### 8.1 New-id diagnostics (registered shapes, other builders)

These have no legacy counterpart, so their ids come from the new-id table of
`storage-layout.md` §3 and were confirmed by this package's report:

| Sensor | Unique id | Built by | Rule |
|---|---|---|---|
| Health check, one per `/jdev/sys/info` child name | `<serial>-health_<key>` | B.29 | one diagnostic sensor per **frozen** health key [D] aioloxone `controls/system.pyi` (`parse_sys_info`, `SysInfo`): the key set (watchdog, reboot reason, carrier/SD/socket/DNS/NTP/mail error counters, `MaxHeap`, …) is **fixed in the integration's id module**, seeded once from the names `SysInfo.known_children` reported at spec time — `<key>` is that frozen module name, never a live library field or raw XML tag, so neither a library rename nor a firmware rename can silently move a frozen id. `SysInfo.unknown_children` stay in diagnostics and get **no** entity, because their set is firmware-specific and incomplete [O + I, `LC-A.12-6`]. Values are integers with no unit; a counter of 0 is a fact, not absence. `sys_info` is a caller-initiated read the library never polls [D] aioloxone `spec/transport.md` §5.7: **B.29 owns the poll timer** and its interval. |
| Value link, one per config-subentry link | `<uuidAction>-link_<subentry-id>` | B.27 | a diagnostic sensor that shows where a control's input is currently linked; the subentry id is stable across reloads, and a package that stores more than one link per subentry appends that link's own key. The link *name* is project text → attribute only, never the entity name. |
| Unsupported control | `<uuidAction>-unsupported` | B.26 | diagnostic, on the device the control could not be typed for; **never** the bare `<uuidAction>`, which is a frozen shape (`storage-layout` §3). |

* Confirmed here (E-19 arbitration): all three rows are specced and stay in
  the new-id table.

## 9. Window-monitor counters

One sensor per counter the monitor advertises: open and tilted (enabled),
closed, locked and unlocked (disabled by default — they are only interesting
when something is wrong), offline (disabled, diagnostic). Integer values with
no unit and **no device class** (a count is not a flow), `state_class`
`measurement`, all on the **monitor's** device (the contacts have devices of
their own, `foundation.md` §1.2), unique id = the counter's state uuid. [D]
p. 142; [I] the enabled/disabled split is ours → `LC-R.5a-11`.

## 10. Presence sub-readings

The structure file's state list for a presence detector is `active`,
`activeSince`, `locked`, `infoText` and `time` [D absence for anything else,
`LIB access`]: it lists **no illuminance and no noise state**, and the
community report that says users get lux/noise from the block describes
enabling the block's outputs as virtual analog sensors, which then arrive as
`InfoOnlyAnalog` (§1) [X]. So these sensors are not a documented feature of
the block.

* Keep the path, guarded: only states that actually exist in the control's
  `states` map become sensors, keyed by their own **state uuid** (frozen
  shape), sharing the presence detector's device, classified by §1.1 (a lux
  reading is `illuminance`/measurement, a dB reading is
  `sound_pressure`/measurement). This is also what keeps a taken-over lux/noise sensor alive in a
  house that has one (`storage-layout.md` §3a lists the row), so "drop the
  path" is not free.
* [I] whether any block publishes them at all → `F#23` (**open**). Until it
  lands, no test may assert the sensors exist, and no doc or UI presents them
  as a feature.

## 11. Attributes

The shared set is the eight attributes of `foundation.md` §8 (`uuid`,
`device_type`, `state_uuid`, `room`, `category`, `locked`, `locked_by`,
`lock_reason`) — this platform adds no subset rule and drops none of them.
Extras, only where the value exists: `device_type_sub` for the digital family
(`foundation.md` §9), `total` on the traffic sensors, the per-severity counts
on a message-centre sensor, `loxone_icon` / `color` on a status sensor,
`entries` / `count` on a tracker sensor, `raw_state` / `monitor` /
`install_place` on window contacts, the decoded bitmask flags on a device-state
sensor, the group/load/session/fuse decode on an energy sensor. Numeric values
are numbers, not strings. No URL, host, serial, user, password, code or tag is
ever an attribute (`foundation.md` §10, `storage-layout.md` §5).

## 12. Improvements

* **−1 is a reading and 0 is a number** — the generic analog decoder carries
  no marker (aioloxone `controls/inputs.md` §Analog values); a marker for a
  named state lives only in the table that names it. A format of `%.0f lx`
  sets a display precision of 0, not "unset"; a genuine 0 % humidity, a 0 W
  power and a −1 kW export are all reported as they are. The takeover note
  this change carries — a −1 that the legacy decoder hid now reaches history
  and statistics — belongs to `storage-layout.md` §3a (hand-off to the ids
  owner).
* **One register table per control type.** The energy families are not
  variations on `Meter`; a shared loop invents sensors whose streams do not
  exist (§2, §2.6).
* **No state class from a unit alone, no unit from a label.** §1.1 normalises
  tokens, §1.2 decides counters vs levels, and Home Assistant's own device
  class/state class table is the veto. Matching "…F…" inside a label like
  "°C Fußboden" once made every floor temperature Fahrenheit.
* **A level is not a counter and not an energy amount** (§2.2): the storage
  register is a percent of `storageMax`, `battery` + `measurement`.
* **Timestamps say what they timestamp** (§6): a code edit is not an access.
* **A bitmap is decoded, not printed** (§6): a raw `deviceState` number on a
  card is a number nobody can act on.
* **Replies are read from the reply** (§7): `command()` and
  `CommandResult.value`, never a hoped-for listener for whole messages.
* **Credentials never leave the entity layer** (§6) — enforced by one rule
  shared with the event bus stripping and diagnostics, not by a copy in each
  place.
* **Diagnostic-first naming**: everything that describes the *connection* or
  the *box* (keep-alive, firmware, traffic, health) is diagnostic and on the
  hub device; nothing that describes the house is.
* **Translated enum sensors**: window position and override reason use
  `translation_key` + `options`; installer-authored lists (tracker entries,
  moods) stay verbatim.
* **One sensor per value, no duplicate from a second platform**: a value that
  two platforms could show is decided here or there, once (§2.8 ventilation
  speed with `fan.md`, the `TextInput` value with `text.md`, a presence
  detector's lux with `binary_sensor.md`), and the other platform references
  the same device instead of creating a second entity.

## 13. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Percent vs counter keywords, CO₂ wording, message-centre classification | [I] | `LC-R.5a-10` |
| Model labels, enabled-by-default bundle | [I] | `LC-R.5a-11` |
| Meter-family registers on EM/EM2/PowerUnit/Wallbox **as installed** (the library's emptiness is recorded [O]; a real install decides the §2.6 exception list) | [O]/[I] | `F#19` (open) + `LC-I.F7-2` |
| Tracker `entries` payload on current firmware | [I] | `F#17` (the tracker row, open) + library `LC-A.10-5` |
| `TextState` `iconAndColor` contents | [I] | `F#25` (open) + library `LC-A.9-7` |
| NFC `codeDate`/`historyDate` raw wire spelling | [I] | `F#21` (open, date half) + library `LC-A.10-4` |
| NFC `deviceState` bitmap: which bits a reader sets, how often it is pushed | [I] | `LC-I.F9-2` |
| Message-centre entry fields, severity classes, `changed` base, the `getEntries/2` argument | [X]/[I] | library `LC-A.12-9` (+ `LC-R.5a-10`) |
| Storage percent rendering vs the Loxone app | [I] | library `LC-A.12-1` |
| EFM root nodes carrying `actualEfmState`, their format/unit | [I] | `LC-I.F9-3` |
| Price formats: plain currency or a rate, and is `details.format` present | [I] | `LC-I.F9-6` |
| Ventilation reading states actually pushed (presence, air quality, limits) | [I] | `LC-I.F9-5` |
| Presence illuminance/noise states at all | [I] | `F#23` (open) |
| What a taken-over registry really holds (TextInput sensors, §2.6 orphans, class of `Level`) | [I] | `LC-I.F7-2` |
