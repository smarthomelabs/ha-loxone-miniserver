# light (WP-B.6)

Lights come from three kinds of object: a **lighting controller**
(`LightControllerV2`), its **circuits** (`Switch`, `Dimmer`, `EIBDimmer`,
`ColorPickerV2` sub-controls), and standalone controls of those types that are
wired directly rather than through a controller. A standalone
`ColorPickerV2` and a standalone `LightsceneRGB` also produce lights.

Sources: Structure File v17 — `LightControllerV2` p. 95–98, `Dimmer` p. 59–60,
`ColorPickerV2` p. 54–56, `LightsceneRGB` p. 99, `Pushbutton` p. 110.
`EIBDimmer` is the one type string in this file with no page behind it: no
structure-file document has a section by that name; it is what installed
structures are reported to carry for EIB-wired dimmers [I] — `LC-R.5a-9`'s
type sweep (it lists every distinct `Type` string) records the truth.
Live checks: `F#13`, `F#22`, `F#29`, `F#30`, and the 2026-09-10 baseline sweep.

## 1. Entity inventory

| Control | Entity | Unique id | Device | Colour mode |
|---|---|---|---|---|
| `LightControllerV2` | one light (the controller itself) | `<uuidAction>` | the controller | `ONOFF`, or `BRIGHTNESS` when the controller has a master brightness circuit |
| `Dimmer` (circuit of a controller) | one light | `<uuidAction>` of the circuit | the **controller's** device, named after the controller | `BRIGHTNESS` |
| `Dimmer` (standalone) | one light | `<uuidAction>` | its own device, `model = Dimmer` | `BRIGHTNESS` |
| `EIBDimmer` | one light | `<uuidAction>` | controller device, or own device `model = EIBDimmer` | `BRIGHTNESS` |
| `ColorPickerV2`, `pickerType` `Rgb` or `Lumitech` | one light | `<uuidAction>` | controller device, or own device (`model = ColorPickerV2` / `Lumitech`) | `COLOR_TEMP` + `HS` |
| `ColorPickerV2`, `pickerType` `TunableWhite` | one light | `<uuidAction>` | controller device, or own device (`model = TunableWhite` when standalone) | `COLOR_TEMP` only |
| `Switch` circuit | one light | `<uuidAction>` | controller device | `ONOFF` |
| `LightsceneRGB` | one light | `<uuidAction>` | its own device, `model = LightsceneRGB` | see §5 |

Circuits of a controller are **disabled by default**: the entry option that
creates them ("create sub-controls of a lighting controller") is off for new
entries, and an entry whose options do not carry the key is read as off. The
one legacy population that sees circuits on: entries that were migrated from
entry version 1, which the migration stamped `true` (the three cases are
pinned in `storage-layout.md` §1, and C.3 must read them from stored data,
not assume). A circuit's entity name is the
circuit's own name from the structure file; the shared device is named after
the controller even when the circuit entity is registered first.

Master circuits are never entities. The controller's `details.masterValue` and
`details.masterColor` name the sub-controls that hold the master brightness and
master colour; they are excluded from the circuit list and the master
brightness is followed through the controller entity instead.

## 2. On/off semantics

* A circuit light is on when its reported level is **above zero**: numeric `0`,
  `0.0` and `"0"` are off, a non-numeric value is no information. [O] the shared
  decoder rule; `F#29` for the controller.
* Before the first value the light is **unavailable**, not off. A command does
  not set the state; the state changes when the Miniserver pushes it. [D] the
  Miniserver reports the real level, so assuming one is never necessary.
* Controller (`LightControllerV2`): on/off is decided by its **active moods**
  (`activeMoods`, a JSON list of mood ids) [D] p. 95:
  * mood id `0` is the off mood — always [D] p. 97 ("The moodID 0 is always
    'off'");
  * any active mood that is not an off mood → **on**;
  * an **empty** list means the controller is in manual mode, and there the
    **circuits have authority**: any reported circuit above 0 → on, even with a
    master at 0; every reported circuit at 0 → off, even with the master above 0
    — dimming an already-dark set of circuits does not light a room. Only while
    no circuit level has ever arrived does the master decide on its own;
  * no `activeMoods` received yet → **unknown**, not off.
  [I] the empty-list-as-manual-mode reading and the master/circuit tie-break are
  not spelled out in the document → `F#29`. A controller without a master
  brightness circuit must not be read as off just because its master level is
  missing.
* A second off-mood id (778) was observed on one installation [O] — `F#29`.
  Mood ids are **opaque strings** [D] (the document's own examples are of the
  form `ID1`), so id comparison must not assume a number; numeric spellings are
  accepted next to strings.

## 3. Brightness (dimmer and master brightness)

Levels are percentages 0–100 on the Loxone side [O] (2026-09-10 baseline sweep,
`min = 50, max = 100` circuit: Home Assistant 128 → Loxone 75, read back).

* Read: the circuit's `position` state, mapped from its own `min`…`max` span
  onto 0–255. Any mapped value above zero is **at least 1**, so a level just
  above the minimum never reads as off. A degenerate span (`min >= max`) reads
  as fully bright at or above the value and off below it. With `min`/`max` not
  yet known, map the percentage straight onto 0–255.
* Write: Home Assistant 1–255 maps onto the control's `min`…`max` span and is
  **floored at 1** (span unit), so brightness 1 never becomes Loxone 0 = off;
  brightness 0 (or absent on an off request) maps to 0. The write path uses the
  same `min`/`max` as the read path — ignoring them means a circuit limited to
  50–100 % can never be commanded correctly. [O] proven by the baseline sweep.
* Commands: a numeric level is sent as the bare value to the circuit address
  (`jdev/sps/io/<circuit uuid>/<value>`) [D] p. 60 (`{pos}`); plain on and off
  are `on` and `off` [D] p. 60 ("on: sets the dimmer to the last known
  position", "off: disables the dimmer, sets position to 0"). The Miniserver
  clamps a value into the control's own limits [D] p. 60.
* A level written with an explicit value is sent **exactly**; the brightness
  that goes on the wire is the requested one, else the last reported one, else
  fully bright — and never the result of a truthiness test (see §6).

## 4. Colour pickers

* Colour arrives on the `color` state as a string, either `hsv(h, s, v)` with
  brightness `v` in 0–100, or `temp(brightness, kelvin)` [D] p. 54.
  Unparsable text is ignored and logged at debug; it never resets the light.
* Brightness from an `hsv` value is `v` mapped onto 0–255; from a `temp` value it
  is the first argument mapped onto 0–255. `hsv(0,0,0)` is a real report meaning
  off with brightness 0 and must publish a state (it is not "no data").
* Colour-temperature limits come from `details.TWMin` / `details.TWMax` in
  kelvin [D] p. 54, whose documented defaults are 2700 and 6500. Structure files
  that use the older names `minKelvin` / `maxKelvin` are read as a fallback per
  end [D] (v16 names). An end that is absent, not a number, or zero-or-negative
  falls back to the documented default **for that end only**; a pair with min ≥ max is
  rejected and the defaults are used. Sending a request outside the picker's own
  range must be impossible: every kelvin written is clamped into the range.
  [I] the default kelvin used when a tunable-white picker is turned on with no
  temperature ever reported (4000, clamped into the range) → `F#13`.
* Commands [D] p. 55–56: `setBrightness/{value}`, `hsv({hue},{saturation},{value})`,
  `temp({brightness},{temperature})`, value percentages 0–100. Off is
  `setBrightness/0`. A turn-on produces **one** command, not one per property:
  colour, temperature and brightness travel together in `hsv()`/`temp()`, so
  there is no ordering problem and no intermediate flicker.
* `pickerType` decides the class: `Rgb` and `Lumitech` support colour
  temperature **and** RGB, `TunableWhite` colour temperature only [D] p. 54–56.
  [I] some Miniservers are said to send integers instead of these strings; the
  integer-to-kind mapping is documented nowhere → `F#13`. `0` is a valid, falsy
  picker type and must never be skipped by a truthiness test.
* A colour picker has no documented on/off words. Do not invent `On`/`Off`
  beyond `setBrightness/0` for off; a turn-on with no colour or brightness
  information sends the last known colour state.

## 5. LightsceneRGB

Documented facts [D] p. 99: `details.sceneList` is an array of scene names;
`activeScene` reports the current scene **number**; `color` reports
`hsv(h, s, v)`; commands are `off` (scene 0, all off), `on` (all on),
`{sceneNumber}` (activate that scene) and `{sceneNumber}/learn`.

* Colour is read from the `color` hsv string [D]. Some live blocks additionally
  push undocumented `red` / `green` / `blue` percentage states; which source is
  authoritative is unresolved → `F#22` (needs a configured block).
* A turn-on with no colour asks the block to come on with `on` [D].
* **Colour writes are not implemented** until `F#22` settles on a block with
  scenes configured: the shapes tried on live hardware (`{channel}/{value}`,
  `hsv(...)`, `setColor/hsv(...)`, `color/hsv(...)`) produced no state change,
  and the Structure File documents no colour-write command for this control.
  Exposing a write path that has never been observed to work is worse than
  exposing none. Owner decision: run `F#22` on a configured block, or ship this
  control read-only.
* Until then the light advertises no brightness/colour-setting feature; the
  scene list is a `select` (see `select.md`), and scene activation is also a
  scene entity (see `scene.md`).
* Scene numbering and whether index 0 doubles as "off" → `LC-R.5a-6`.

## 6. Controller moods

* `moodList` (a JSON array of objects with `name`, `shortName`, `id`, `static`,
  `used`) drives the mood list [D] p. 95–96; `favoriteMoods` and
  `additionalMoods` split it into the two visual groups.
* Moods are exposed as **effects** on the controller light (`changeTo/{moodId}`
  to activate, `addMood/{moodId}` to mix in, `removeMood/{moodId}` to take one
  away) [D] p. 97–98, and as **scene entities** (see `scene.md`).
* Turning the controller off sends `changeTo/0` [D] p. 97.
* A plain turn-on with no effect and no brightness is **not documented** as a
  command. Intended behaviour, in order: play the "all on" mood when the mood
  list contains it, else the first non-off mood of the list, else `plus`
  ("changes to the next mood" [D] p. 98). [I] which mood id means "all on"
  (777 on one installation) and whether a plain turn-on should move the
  circuits instead → `F#29`.

## 7. Attributes

`device_type` (`LightControllerV2` for a controller and for its circuits, the
control type for standalone ones), `state_uuid`, `light_controller` (the
controller's name, on circuits), plus the mood/master diagnostics a platform
chooses to expose. Colour, brightness and on/off are first-class entity
properties, never attributes.

## 8. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Off moods other than id 0, manual mode, plain turn-on | [I] | `F#29` |
| Colour-temperature defaults, integer picker types | [I] | `F#13` |
| Tunable-white plain turn-on and the `TWMin`/`TWMax` pair on hardware | [I] | `F#30` |
| `LightsceneRGB` colour authority, colour write path | [I] | `F#22` (inconclusive so far) |
| Scene number base and off-doubling on `LightsceneRGB` | [I] | `LC-R.5a-6` |

## 9. Improvements

* **An explicit brightness of 0 % is sent as 0 %** — never fallen through to the
  last level or to fully bright. The brightness that goes on the wire is chosen
  with explicit `None` tests at every step; a chain that treats `0`, `0.0`, `"0"`
  or `""` as absent is banned (WP-R §5.1, `N7`). This was a real user-visible
  defect: asking a light for 0 % produced light.
* **No truthiness on a picker type, mood id, level or colour string.** `0` is a
  valid picker type; `"0"` is a valid off level; an empty colour string is no
  information, not colour black.
* **No optimistic state.** A light does not show the level it was asked for; it
  shows what the Miniserver reports. `available` stays false until then.
* **Unknown is not off.** A controller shows `unknown` (not off) before its first
  `activeMoods`, so automations on the light do not fire on a startup replay.
* **One command per property change**, no sleep-and-resend sequences and no
  random jitter added to a value to make the Miniserver accept it: if a value is
  discarded, find out why (a repeated identical value is a no-op by design)
  instead of perturbing it. Jitter also breaks reproducibility of a live check.
* **Colour-temperature clamping happens once**, in the range helper, so no code
  path can send a kelvin outside the picker's range.
* **No hard-coded icons**: every light icon comes from `icons.json`; mood and
  effect names are the Miniserver's own strings (user data, not ours to
  translate).
* **Read-only until proven** for `LightsceneRGB` colour writes; a control whose
  write path nobody has observed working ships without that feature.
