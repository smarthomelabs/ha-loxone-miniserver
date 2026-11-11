# climate (WP-B.9)

Room controllers (Intelligent Room Controller v2, and the legacy generation)
and air-conditioning controls. Sources: Structure File v17 — Intelligent Room
Controller v2 p. 72–78, Intelligent Room Controller p. 79–81, `ACControl`
p. 150–153. Live checks: `F#4` (legacy controller modes, open), `F#27` (command
casing, confirmed), `F#26` (override reasons), `F#32` (schedule preset during
an override), `LC-R.5a-18` (AC type string and mode ids); the library's own
checks `LC-A.11-1` (override `{until}` form, whether firmware 17 packs
`activeMode`) and `LC-A.11-7` (Eco+ writers) are cited where the library gates a
writer.

* **Type-name caution** for the air-conditioning control: the Structure File
  heads its section `ACControl`; the older integrations filtered on
  `AcControl`. Which spelling real structure files carry decides whether any
  AC entity is created at all — a silent feature loss if it never matches, the
  same risk `button.md` flags for its rocker input → `LC-R.5a-18`. The fix
  point is the **library's registered type name**, not a second alias list:
  the registry filters on the string the library registers, and `LC-R.5a-18`
  answers the sweep.
* **Daytimer sub-controls create no entity.** A room controller's schedule
  blocks (`IRCV2Daytimer`, and the legacy `IRCDaytimer`) are parsed as the
  schedule data the presets describe — never as entities of their own; the
  schedule editor stays in Loxone Config (aioloxone `controls/daytimer.md`
  keeps schedule writes out of modelled scope). A standalone daytimer block
  contributes no entity in 1.0 either.

One climate entity per control, unique id `<uuidAction>`, main entity on the
control's device. Sub-entities (override reason, comfort temperatures) are
sensors — see `sensor.md`.

## 1. Room controller V2

### 1.1 Operating mode and HVAC mode

Documented operating modes (`states.operatingMode`) [D] p. 73–74, the library's
`OperatingMode` enum (`AUTO_HEAT_COOL`, `AUTO_HEAT`, `AUTO_COOL`,
`MANUAL_HEAT_COOL`, `MANUAL_HEAT`, `MANUAL_COOL`, `OFF`; `from_code` reads them,
an unknown code yields `None`):

| Value | Meaning | HVAC mode shown |
|---|---|---|
| −1 | off | `off` |
| 0 | automatic, heating and cooling allowed | `auto` |
| 1 | automatic, heating only | `auto` |
| 2 | automatic, cooling only | `auto` |
| 3 | manual, heating and cooling | `heat_cool` |
| 4 | manual, heating | `heat` |
| 5 | manual, cooling | `cool` |

* **Read: the three *automatic* codes all read `auto`, the manual ones read
  `heat_cool` / `heat` / `cool`.** An automatic mode does **not** read as
  `heat` or `cool` because it happens to be heating right now: what the control
  is *doing* is `hvac_action` (§1.5), what it is *set to* is the mode, and mixing
  the two would make the mode change on its own under an automation. This
  presentation rule is **this spec's** [S]: the library's
  `OperatingMode.climate_mode` (docstring "The neutral mode this operating mode
  presents") states no such rule and, at aioloxone `main@b5c8bbb`, maps 1 / 2
  to `heat` / `cool`. The owner ruled (2026-11-11) that automatic modes read
  `auto`; the WP-B.9 library patch
  (`docs/provenance/proposed-patches/B.9-aioloxone-automatic-modes-read-auto.patch`)
  lands on aioloxone branch `wp/climate-auto-modes`. Until it is on library
  `main`, the platform carries this read table itself as a transitional table
  (`climate.IRC_MODE_TO_HVAC`); once the library agrees, the read is
  `OperatingMode.climate_mode` again. `currentMode` and the active override are
  never combined into the mode.

* The offered mode list comes from `details.possibleCapabilities`, a bitmask
  where bit 1 = active heating and bit 2 = active cooling [D] p. 72 (aioloxone
  `controls/climate.md` capabilities row); "range capable" means both bits, and
  such a controller also offers `heat_cool` when it supports two targets. A
  missing or unreadable capability value means "both" (the safe superset).
* Write: `setOperatingMode/{value}` [D] p. 78, and **which code each HVAC mode
  sends is stated once**, so a write cannot land on a mode the reader then shows
  as something else:

  | HVAC mode written | Sends | Why | Reads back as |
  |---|---|---|---|
  | `off` | `setOperatingMode/-1` | the documented off value [D] | `off` |
  | `auto` | `setOperatingMode/{n}` with *n* from the registered option `climate_auto_mode` (default `0`) | see the option paragraph below | `auto` — all three automatic codes map to `auto` |
  | `heat_cool` | `setOperatingMode/3` | manual, heating **and** cooling allowed — the only code that means "both targets are live" [D] | `heat_cool` |
  | `heat` | `setOperatingMode/4` | **manual heating**, not `1`: the automatic heat-only code keeps following the schedule, so it is the *`auto` family*, while asking for heat means asking for a heating target the controller now holds [D] code table, choice [I] → `LC-I.G11-2` | `heat` |
  | `cool` | `setOperatingMode/5` | the same choice, mirrored [I] → `LC-I.G11-2` | `cool` |
  | `dry`, `fan_only` | never sent | no documented equivalent on this family (`ClimateMode` has them for the AC control, §3) | — |

  Every row is symmetric: the code written is a code the reader decodes back to
  the mode the owner picked (the read/write symmetry rule in §6).
* `auto` maps to the operating mode
  the user configured as their automatic mode, because 0 is not always what the
  user means by "automatic". That setting is the **registered entry option
  `climate_auto_mode`** (`storage-layout.md` §1, new-options table: default
  `0`, owner B.9), which replaces the legacy `hvac_auto_mode` key listed in
  that file's takeover table — the stored legacy value is not silently
  re-interpreted. B.9 reads the value from there and must not invent a key or
  edit the options flow beyond what that table registers; the only other key
  climate may read is nothing else: the override-duration knob is **gone**
  (§1.4), and beyond the one registered key B.9 invents nothing.
  If a mode has no documented code, nothing is sent and the reason is logged —
  an unmapped mode must not silently become a different one.
* An unknown mode value keeps the previous mode and warns **once per distinct
  value**, not once per update.

### 1.2 Active mode (which target applies right now)

`states.activeMode` is a single number, decoded **through the library** —
`active_state_from_raw(raw)` → `ActiveState` with `.mode` (an `ActiveMode`
member or `None`) and `.custom` (a `CustomTemperature` or `None`), `.is_known`
saying whether anything decoded. Packing and unpacking live in
`packed_custom_temperature(temperature, heating=…, cooling=…)` and
`unpack_custom_temperature(mode_id)` — the flags are the library's constants
`CUSTOM_TEMPERATURE_FLAG` (`0x10`), `HEATING_ALLOWED_FLAG` (`0x20`),
`COOLING_ALLOWED_FLAG` (`0x40`) and `TEMPERATURE_SCALE`. The rule is a **bit
test, never a size threshold** (aioloxone `controls/climate.md`
§`activeMode` decoding), in this order:

1. **`raw & 0x10` is set → a packed custom temperature**: the low byte carries
   the mode/flags (`0x10` marks a custom temperature, `0x20` heating allowed,
   `0x40` cooling allowed — both = heat+cool), the next 16 bits the target × 10
   as a **signed int16** (2560 per kelvin, so a Fahrenheit project below zero
   round-trips) [D] p. 75–76 ("Manual Temperature Range in Schedule", whose
   worked example 22.5 °C heating = 57648 anchors the vectors). The document's
   own test is the bit: "If the 5th bit is set, the value contains a custom
   temperature" (it counts bits from 1, so the 5th bit is `0x10`).
2. otherwise the **whole value** is a timer mode: 0 economy, 1 comfort,
   2 building protection (frost/heat protection), 3 manual, 4 off [D] p. 73.
3. anything else — 5…15, or any value ≥ 16 without the `0x10` flag — decodes to
   *no information*, never a guessed label [S].

* **The old "at or above 112" split is deleted, and there is no "split point"
  to check.** It contradicted rule 1: 16 (`0x10`), 48 (`0x30`) and 80 (`0x50`)
  are custom temperatures of 0 °C with none/heating/cooling permission and a
  size threshold reads them as *unknown*. `LC-A.11-1` no longer carries a split
  point at all — what stays open there is the override command's `{until}` fill
  and whether firmware 17 ever packs `activeMode`.
* **14 is not a code**, and 112 is not a label: the labels around 14/112 that
  older tooling invented are in no table and stay out of the vocabulary
  [X + S, aioloxone `controls/climate.md`]; a raw value that neither rule
  decodes keeps the previous state and warns once per distinct value (`F#26`
  covers the related override-reason list).

### 1.3 Targets

Targets are not a single number: what a controller is aiming at depends on the
active mode, and a dual-mode controller has a heating and a cooling target.

| Active mode | Low (heating) target | High (cooling) target |
|---|---|---|
| comfort | `comfortTemperature` | `comfortTemperatureCool` |
| economy | `comfortTemperature` − `absentMinOffset` | `comfortTemperatureCool` + `absentMaxOffset` |
| building protect | `frostProtectTemperature` | `heatProtectTemperature` |
| manual | the manual target (`tempTarget` while manual is active) | the same value |
| custom (packed) | the unpacked custom temperature | the same value |

[D] p. 75 for the state names, and the whole plan is the library's:
`set_temperature_plan(ClimateTargetState(…), target_low, target_high, target)`
returns the command list (aioloxone `controls/climate.md` §The set-temperature
plan) — the entity computes no offsets of its own.
**The offset sign is defined once:** `absentMinOffset` and `absentMaxOffset`
are non-negative *deviations* from the comfort pair — economy heats
`comfort − offset`, economy cools `comfort + offset` — and the writers take the
same positive magnitude the reader consumes
(`setAbsentMinTemperature/{comfort − low}`,
`setAbsentMaxTemperature/{high − comfortCool}`) [D] p. 78 for the command words
and for "offsets, not temperatures". Reading the offsets as negative and writing
them as positive — two conventions in one file — is the defect this rule
replaces; **the sign of the *streamed* states is [I] → `LC-I.G11-1`**, its own
check, not a side effect of any other question.

* **Where the 0.5 comes from, stated once.** The entity's advertised **step** of
  0.5 (§Targets below) is Home Assistant's own UI/`number` validation value and
  the platform's validation against it stops a write that does not fit the step —
  an integration-side second floor on an offset is banned by §1.4's "checked, not
  tested for truthiness" rule. Nothing in the two offset commands documents a
  0.5 resolution at all: *Structure File* v17 words `setAbsentMin/MaxTemperature`
  as plain **offsets** [D] p. 78, and the 0.5 step the document does name belongs
  to the comfort-tolerance command (`setComfortTolerance/{x}`, whose 0.5–3.0
  domain *is* documented [D]) and to the temperature increase/decrease amount —
  not to these two. So: no sentence in this file may call an offset floor
  "documented", and whether a device accepts a 0.25 offset is part of
  `LC-I.G11-1`'s read-back.

* Step: 0.5 in the control's unit. Limits: the controller's own documented
  comfort range; where a structure file gives none, use a wide plausible span
  **in the control's resolved unit** — 5–40 for a Celsius project, its
  Fahrenheit equivalent (41–104) for a Fahrenheit one — and treat reading them
  from the device as the goal, not a hard-coded pair; a Celsius-only fallback
  would lock out a °F room controller. [I] the fallback span → `LC-R.5a-15`.
* Writes [D] pp. 77–78: `setComfortTemperature/{t}`,
  `setComfortTemperatureCool/{t}`, `setAbsentMinTemperature/{offset}`,
  `setAbsentMaxTemperature/{offset}`, `setManualTemperature/{t}`,
  `setComfortModeTemp/{t}` (the automatic-mode temporary target: the **absolute**
  temperature, not an offset — sending an offset here asks for half a degree
  instead of the room temperature). A custom-temperature request goes through
  the library override builder `override_command(packed, until=None, temp=t)` →
  `override/{packed}/{until or -1}/{temp}`, where the `{until}` slot is filled
  with the library's `OVERRIDE_UNTIL_OPEN` (`-1`) when no end time is given,
  because dropping the slot would slide the temperature into `{until}` [I] →
  `LC-A.11-1`; the command is **never hand-assembled** in the integration, not
  even from `packed_custom_temperature`'s number, and certainly not from
  `temperature*2560+112`.
* The building-protection writers `setecoplusmintemperature/{t}` /
  `setecoplusmaxtemperature/{t}` are **not in the v17 command list** — they
  come from the Config 17.2.8.28 command table [R] → `LC-A.11-7`. Until that
  check passes, the building-protection target is **read-only**: the entity
  shows `frostProtectTemperature` / `heatProtectTemperature` and refuses a
  target write naming the missing evidence.
* A write plan is computed from the *current* states, and a value that already
  matches is not sent. An offset write is only computed when both the comfort
  temperature and the new target are known — otherwise an unknown comfort value
  would be turned into a nonsense offset.
* **Every temperature argument is checked, not tested for truthiness**: a target
  of 0 °C (a legitimate value in a frost-free cellar, and the only value a test
  can use) must be sent as 0, and a missing target must send nothing.
  A fallback chain that reads "target or comfort" turns a real reading of 0 into
  a different room temperature.

### 1.4 Presets

* **One preset list:** the controller's timer modes (`details.timerModes`, a
  JSON list of `{id, name}` — the ids are what `activeMode` reports [D] p. 72),
  plus one permanent entry **Schedule** (return to schedule), plus one **read-only
  Custom** preset that appears only while `activeMode` decodes to a packed
  custom temperature. Activating a timer-mode preset sends `override/{modeId}`
  **with no `{until}` slot and no temperature** — built by
  `override_command(mode_id)` with `until=None` and `temp=None` (aioloxone
  `controls/climate.md` §Commands) — a preset override runs until it is stopped
  or the schedule takes over [D] p. 77 for the command, [I] the no-end reading
  → `LC-A.11-1`.
* **No override-duration option exists.** The `{until}` slot is an **absolute
  seconds-since-2009 timestamp**, not a duration (aioloxone
  `controls/climate.md` §Number encodings rule 3; the conversion lives in the
  protocol time base, never in a command builder), so an entry option that
  promises "how long an override lasts" would need a wall-clock conversion the
  integration does not own and would drift with the owner's clock. The decision
  is therefore the simple one: **preset overrides take no `{until}`** (the row
  above) and the temperature override uses the library's documented open-end
  fill, `OVERRIDE_UNTIL_OPEN` (`-1`), which is what `override_command` inserts
  when a temperature arrives without an end time (§1.3). The legacy
  `climate_override_duration` row in `storage-layout.md` §1 is dropped with this
  rule (owner decision O6), and no replacement key is registered; the fan's
  `fan_override_duration` is unaffected — `setTimer`'s first argument really is
  a duration in seconds (`F#3`). If a duration is ever wanted it is an
  **action** parameter converted at call time by the library's time-base helper
  — not an entry option. Selecting the
  **Custom** preset raises a translated error: it is how a Loxone program or
  the app parks the controller, and the entity shows it but never commands it.
* Returning to schedule [D] p. 77 for the stop command, through the library's
  `schedule_preset_commands(is_overridden=…, operating_mode=…)`: if the
  controller is overridden it returns `stopOverride` (which stops the override
  and leaves the operating mode alone); if it is not overridden,
  `setOperatingMode/0` so that the preset always does something. Accepted trade-off: from automatic-heating-only or
  automatic-cooling-only that also lifts the restriction — `F#32` records both
  branches.
* The open-window state is not a preset. While the window input is active the
  preset stays whatever the controller reports and the **action** reads idle
  (§1.5); inventing a "paused" preset would put a mode in the dropdown the
  controller cannot be commanded to.

### 1.5 Action, current temperature, unit

* Current temperature comes from the controller's reported room temperature
  state; unit from the state's own format text, falling back to the Miniserver's
  temperature unit (`foundation.md` §6) — never a hard-coded Celsius.
* `hvac_action` comes from the three states the control actually publishes —
  `openWindow`, `prepareState`, `currentMode` [D] p. 74 (prepare: −1 cooling
  down, 0 none, 1 heating up): an active open window reports `idle`; a prepare
  state of heating up reports `preheating`; cooling down reports `cooling` —
  Home Assistant's action vocabulary has no pre-cooling action and none is
  invented; with no prepare running the action is `idle` while a heating or
  cooling mode is active and `off` in the off mode. Unknown before the first
  report. Demand and valve-percentage states the library does not model are
  not read and not faked — a demand value that never arrives stays unknown.
  The precedence is ours [S]; the state names are [D].
* A missing current temperature is `unknown`, not 0.
* **HA 2026.11 contract (both points in one rule):** every temperature the
  entity reports is implemented through the **native** properties —
  `native_current_temperature`, `native_target_temperature`,
  `native_target_temperature_high` / `_low` and `native_temperature_unit`
  (the `_attr_` shorthands carry the same `native_` prefix) — each in the unit
  the Miniserver reports, so Home Assistant does the conversion and no code
  path pre-converts to Celsius. "It's set by the `ClimateEntity` base class and
  can't be overridden by integrations" — so the `temperature_unit` **state
  attribute** is asserted in tests but never set here; "The old names keep
  working, but implementing them, setting the `_attr_` attributes or reading
  them logs a warning. Support for the old names will be removed in Home
  Assistant Core 2027.11", and `min_temp`, `max_temp` and
  `target_temperature_step` are **not** renamed and stay in the native unit
  [D — HA contributors.home-assistant.io/blog/2026/10/08/climate-native-temperature/].
  A test for a °F installation therefore reads the
  `temperature_unit` attribute off the state and the `native_*` value off the
  entity, never a `_attr_temperature_unit` or `_attr_current_temperature`.
  The same naming covers the dual targets of §1.3. This integration has no
  `water_heater` platform, so the parallel rename of that domain is not a rule
  here. The
  entity also declares the `TURN_ON` / `TURN_OFF` feature, mapped through the
  **same table as the HVAC modes** — off is the family's documented off word (`setOperatingMode/-1`
  for V2, service mode 1 for the legacy controller, `off` for the AC control),
  on is the auto mapping **above** (§1.1). The turn-on/turn-off services are aliases of
  that table, never a second state source.

## 2. Legacy room controller (`IRoomController`)

Modes [D] p. 80: 0 automatic (heating or cooling by schedule), 1/2 automatic
and currently heating/cooling (read-only states), 3 automatic heating,
4 automatic cooling, 5 manual heating, 6 manual cooling. There is **no off mode**:
"off" is the *service* mode 1 ("heating and cooling off") [D] p. 80, written
through the `service` command [D] p. 81.

| Home Assistant mode | Write |
|---|---|
| `off` | service mode 1 (`service/1`) |
| `auto` | service mode 0 (when it was 1), then `mode/0` |
| `heat` | service mode 0 (when it was 1), then `mode/3` |
| `cool` | service mode 0 (when it was 1), then `mode/4` |

Read: service mode 1 wins (`off`) whatever the mode says; otherwise the table
above, modes 1/2 reading as `auto`, 3/5 as `heat` and 4/6 as `cool`.

* **Deliberate asymmetry with §1.1** (for the `F#4` volunteer): the legacy
  codes 3/4 are *automatic* heating/cooling [D p. 80] yet read and write as
  `heat`/`cool`, while the V2 automatic heat-only/cool-only codes 1/2 read as
  `auto`. The legacy write table follows the document's own instruction that
  1/2 are "not manually selectable … use 3 & 4 instead" [D p. 80], so `heat`/
  `cool` write 3/4 (not the manual 5/6, unlike V2's manual 4/5), and reading 3/4
  back as `heat`/`cool` keeps the table symmetric. `F#4`
  should confirm that 3/4 behave as the app's heating/cooling selection. As in
  §1.1, the library's `IRoomController.MODE_TO_CLIMATE` currently reads 1/2 as
  heat/cool; the platform's `LEGACY_MODE_TO_HVAC` is the transitional table.

An unknown code reads as `off`
(a heating system whose state we cannot read should not claim to be heating)
[D]/[I] → `F#4`, which is still open: no legacy controller exists on the test
installation, and no capture records the command argument form either, so the
usual slash-separated path arguments are assumed.

* The active comfort temperature index selects which of the configured comfort
  temperatures is the target, and the cooling index is used in the cooling
  variants (modes 2/4/6) [D]. A target write therefore addresses a specific
  index; sending it to the wrong one changes the other half of the schedule.
  [I] → `F#4`.
* `details.restrictedToMode` restricts the offered modes [D] p. 79: value 0
  lets the controller show both directions, 1 only cooling, 2 only heating.
* This whole family is unverified on hardware; if `F#4` cannot be run, **ship
  the legacy controller read-only** rather than with guessed writes.

## 3. Air-conditioning control (`ACControl`)

* On/off comes from the `status` power state [D] p. 151 (non-zero = on). The
  document says `mode` is the "active mode (1-5)" [D] p. 151 but never names
  the five; the conventional reading — 1 automatic, 2 heating, 3 cooling,
  4 drying, 5 fan-only — is [I] → `LC-R.5a-18`. Whatever the ids mean, the
  names the control itself publishes in `operatingmodes` are what the UI
  shows [D] p. 151.
* Write: `on` then `setMode/{code}`; `off` for off [D] pp. 152–153; the code
  table is the read table.
* Target temperature from `targetTemperature`, current from `temperature`,
  step 0.5, write `setTarget/{t}` [D] pp. 152–153.
* Fan and swing options are **lists the control itself publishes**: the
  `fanspeeds` and `airflows` states carry JSON arrays of the configured names
  [D] p. 151; whether the entries are plain names or `{id, name}` objects is
  [I] → `LC-R.5a-18`. Parse them once from the pushed value; the option list must not be
  re-parsed per state update, and a control that publishes no list offers no fan
  or swing feature. Selecting one writes `setFan/{id}` and the airflow command
  for the chosen id [D].
* Unit: the control's own format text, else the Miniserver setting.

## 4. Attributes

`device_type` (control type), plus the raw operating/active mode codes and the
override/diagnostic values a platform chooses to surface (override reason and
comfort temperatures are separate diagnostic **sensors**, see `sensor.md`, not
attributes of the climate entity). A JSON list state is parsed into structured
attributes, not handed out as a raw string.

## 5. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Legacy controller mode/service/target commands and argument syntax | [I] | `F#4` (open; not testable on the owner's installation) |
| Economy offset sign of the streamed states (`absentMinOffset` / `absentMaxOffset` positive deviations) | [I] | `LC-I.G11-1` (its own question; `F#32` is the schedule-preset check and cannot answer it) |
| Schedule preset ("back to schedule") branches during an override, incl. what `stopOverride` does for non-timer reasons | [I] | `F#32` (library side: `LC-A.11-5`) |
| Which operating mode a `heat` / `cool` write should send (manual 4/5 vs automatic-only 1/2), read back | [I] | `LC-I.G11-2` |
| Override argument form (`{until}` fill with −1, and whether firmware 17 packs `activeMode` at all) | [I] | `LC-A.11-1` (library-owned check; it holds **no** "split point" half — `activeMode` decodes on the `0x10` flag, §1.2) |
| Eco+ (building-protection) writers exist at all | [R] | `LC-A.11-7` (library-owned check) |
| Override-reason codes beyond the documented set | [I] | `F#26` |
| Command casing | [O] case-insensitive | `F#27` |
| Fallback temperature span when the structure file gives none (both units) | [I] | `LC-R.5a-15` |
| AC control type string (`ACControl` vs `AcControl`), mode 1–5 meanings, fan/airflow list shape | [I] | `LC-R.5a-18` |

## 6. Improvements

* **A temperature of 0 is a temperature.** No `or`-fallbacks anywhere on
  targets, currents, offsets or mode codes; explicit `None` tests, and "no value
  yet" stays `unknown`.
* **No state assumed from a command.** A mode write does not flip the displayed
  mode; the controller reports it. This matters most here because a controller
  that ignores a command would otherwise lie about the room.
* **Unknown mode codes never invent a mode.** Keep the previous mode, warn once,
  and never write a code that our own reader cannot decode back.
* **Read/write symmetry in one table per family**: what we send is exactly what
  our reader decodes, so a mode cannot be written as one number and read as
  another.
* **Capabilities, not guesses**: offered modes, fan list and swing list come from
  the control's own data; a control without them shows no feature.
* **No hard-coded unit**: the Miniserver can be set to Fahrenheit.
* **Entity naming**: the entity carries no name of its own (it takes the control
  name from the device). The legacy habit of renaming the entity to
  "`<room>` Climate" to please an external integration is gone — the room is the
  device's area, which is the supported way to say the same thing.
* **Presets are translated** (`translation_key`), and the timer-mode preset names
  stay the installer's own strings.
* **Legacy family gated on evidence**: no write path is shipped for a control
  family nobody has been able to test.
