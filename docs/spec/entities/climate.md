# climate (WP-B.9)

Room controllers (Intelligent Room Controller v2, and the legacy generation)
and air-conditioning controls. Sources: Structure File v17 — Intelligent Room
Controller v2 p. 72–78, Intelligent Room Controller p. 79–81, `ACControl`
p. 150–153. Live checks: `F#4` (legacy controller modes, open), `F#27` (command
casing, confirmed), `F#26` (override reasons), `F#32` (schedule preset during
an override), `LC-R.5a-18` (AC type string and mode ids).

* **Type-name caution** for the air-conditioning control: the Structure File
  heads its section `ACControl`; the older integrations filtered on
  `AcControl`. Which spelling real structure files carry decides whether any
  AC entity is created at all — a silent feature loss if it never matches, the
  same risk `button.md` flags for its rocker input → `LC-R.5a-18`.

One climate entity per control, unique id `<uuidAction>`, main entity on the
control's device. Sub-entities (override reason, comfort temperatures) are
sensors — see `sensor.md`.

## 1. Room controller V2

### 1.1 Operating mode and HVAC mode

Documented operating modes (`states.operatingMode`) [D] p. 73–74:

| Value | Meaning | HVAC mode |
|---|---|---|
| −1 | off | `off` |
| 0 | automatic, heating and cooling allowed | `auto` |
| 1 | automatic, heating only | `heat` |
| 2 | automatic, cooling only | `cool` |
| 3 | manual, heating and cooling | `heat_cool` |
| 4 | manual, heating | `heat` |
| 5 | manual, cooling | `cool` |

* The offered mode list comes from `details.possibleCapabilities`, a bitmask
  where bit 0 = heating and bit 1 = cooling [D]; a controller with both also
  offers `heat_cool` when it supports two targets. A missing or unreadable
  capability value means "both" (the safe superset).
* Read: an *automatic* operating mode that is not currently overridden reads as
  `auto`; mode 3 that **is** overridden reads as `heat_cool` (the override makes
  it a manual target pair); otherwise the table above.
* Write: `setOperatingMode/{value}` [D] p. 78. `auto` maps to the operating mode
  the user configured as their automatic mode (an entry option), because 0 is not
  always what the user means by "automatic". If a mode has no documented code,
  nothing is sent and the reason is logged — an unmapped mode must not silently
  become a different one.
* An unknown mode value keeps the previous mode and warns **once per distinct
  value**, not once per update.

### 1.2 Active mode (which target applies right now)

`states.activeMode` is a single number: below 112 it is one of
0 = economy, 1 = comfort, 2 = building protect (frost/heat protection),
3 = manual, 4 = off [D] p. 73; 14 = fixed, and 112 plus an offset encodes a
**dynamic fixed** value where the fractional part carries the fixed temperature
[I] (codes beyond 0–4 are not in the document) → `F#32`. Values ≥ 112 decode as "fixed dynamic" with the remainder divided by
2560 to recover the temperature [I] the exact encoding is inferred from
documented examples → `F#32`.

* Unknown codes keep the previous state and warn once (`F#26` covers the related
  override-reason list).

### 1.3 Targets

Targets are not a single number: what a controller is aiming at depends on the
active mode, and a dual-mode controller has a heating and a cooling target.

| Active mode | Low (heating) target | High (cooling) target |
|---|---|---|
| comfort | `comfortTemperature` | `comfortTemperatureCool` |
| economy | `comfortTemperature` + `absentMinOffset` (offsets are negative) | `comfortTemperatureCool` + `absentMaxOffset` |
| building protect | `frostProtectTemperature` | `heatProtectTemperature` |
| manual / fixed | the manual or fixed value | the same value |

[D] p. 75 for the state names; the offset arithmetic [I] → `F#32`.

* Step: 0.5 °C. Limits: the controller's own documented comfort range; where a
  structure file gives none, use a wide plausible span (5–40 °C) and treat
  reading them from the device as the goal, not a hard-coded pair. [I] the
  fallback span → `LC-R.5a-15`.
* Writes [D] pp. 77–78: `setComfortTemperature/{t}`,
  `setComfortTemperatureCool/{t}`, `setAbsentMinTemperature/{offset}`,
  `setAbsentMaxTemperature/{offset}`, `setecoplusmintemperature/{t}`,
  `setecoplusmaxtemperature/{t}`, `setManualTemperature/{t}`,
  `setComfortModeTemp/{t}` (the automatic-mode temporary target: the **absolute**
  temperature, not an offset), and for a dynamic fixed value
  `override/{temperature*2560+112}/{temperature}`.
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

* The controller's timer modes (`details.timerModes`, a JSON list of
  `{id, name}`) are the presets, plus one permanent preset for **returning to
  schedule** [D] p. 72. Activating a timer-mode preset sends
  `override/{modeId}`; activating "schedule" ends the current override.
* Returning to schedule [D] p. 77 for the stop command: if the controller is overridden, send
  `stopOverride` (which stops the override and leaves the operating mode alone);
  if it is not overridden, send `setOperatingMode/0` so that the preset always
  does something. Accepted trade-off: from automatic-heating-only or
  automatic-cooling-only that also lifts the restriction — `F#32` records both
  branches.
* Two more presets are stable, not gaps in the timer list: **fixed** and
  **fixed (dynamic)**, from active mode 14 and ≥ 112. A preset is never
  presented as an empty/unknown slot.
* While the open-window input is active, the preset reads
  **paused (door/window)** — the controller is not following any schedule.
  [D] for the open-window state, [I] for presenting it as a preset → `F#32`.

### 1.5 Action, current temperature, unit

* Current temperature comes from the controller's reported room temperature
  state; unit from the state's own format text, falling back to the Miniserver's
  temperature unit (`foundation.md` §6) — never a hard-coded Celsius.
* `hvac_action`: an open window means nothing is happening (`off`); a prepare
  state of "heating up" / "cooling down" reports `preheating`/`precooling`;
  otherwise the heating/cooling demand of the owning climate controller (1 =
  heating, −1 = cooling, 0 = idle), and where no demand has ever been reported,
  the controller's own valve outputs (a valve above 0 = heating / cooling).
  [D] for the state names; the precedence is ours. A demand value that has never
  arrived is *not* the same as an idle one — hence the valve fallback.
* A missing current temperature is `unknown`, not 0.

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
above, modes 1/2 reading as `auto`. An unknown code reads as `off`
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
| Fixed-dynamic encoding, comfort/absent offset arithmetic, schedule preset branches | [I] | `F#32` |
| Override-reason codes beyond the documented set | [I] | `F#26` |
| Command casing | [O] case-insensitive | `F#27` |
| Fallback temperature span when the structure file gives none | [I] | `LC-R.5a-15` |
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
