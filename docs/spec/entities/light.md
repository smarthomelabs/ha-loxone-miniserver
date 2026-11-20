# light (WP-B.6)

Lights come from three kinds of object: a **lighting controller**
(`LightControllerV2`), its **circuits** (`Switch`, `Dimmer`, `EIBDimmer`,
`ColorPickerV2` sub-controls), and standalone controls of those types that are
wired directly rather than through a controller. A standalone `LightsceneRGB`
also produces a light. A standalone `ColorPickerV2` does **not**: the type
occurs only as a `LightControllerV2` sub-control [D, aioloxone
`controls/lighting.md` §ColorPickerV2], so no entity source exists for it
outside a controller.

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
| `LightControllerV2` | one light (the controller itself) | `<uuidAction>` | the controller | `BRIGHTNESS` when `masterValue` names a sub-control — `LC-I.F8-1` passed 2026-11-20 (§1.1); `ONOFF` otherwise |
| `Dimmer` (circuit of a controller) | one light | `<uuidAction>` of the circuit | the **controller's** device, named after the controller (§1.2 sub-entity rule; I-D1 ruled for this) | `BRIGHTNESS` |
| `Dimmer` (standalone) | one light | `<uuidAction>` | its own device, `model = Dimmer` | `BRIGHTNESS` |
| `EIBDimmer` | one light | `<uuidAction>` | circuit: the controller's device; standalone: own device `model = EIBDimmer` | `BRIGHTNESS` |
| `ColorPickerV2` (circuit of a controller), `pickerType` `Rgb` or `Lumitech` | one light | `<uuidAction>` | the **controller's** device | `COLOR_TEMP` + `HS` |
| `ColorPickerV2` (circuit of a controller), `pickerType` `TunableWhite` | one light | `<uuidAction>` | the **controller's** device | `COLOR_TEMP` only |
| `Switch` circuit | one light | `<uuidAction>` | the controller's device | `ONOFF` |
| `LightsceneRGB` | one light | `<uuidAction>` | its own device, `model = LightsceneRGB` | see §5 |

`ColorPickerV2` is **never** a standalone entity and `Lumitech` /
`TunableWhite` are `pickerType` values, not models: they decide the colour
mode of a circuit light whose device is the controller's (`foundation.md`
§1.2 — a sub-entity passes the parent's name and type). There is no row here
for a picker on its own device because the library models no such control
(§intro).

**A circuit gets no device of its own.** Home Assistant does have child
devices, and a `LightControllerV2` circuit passes their test — "The parts of a
child-device relationship are **one physical product**" (`foundation.md` §1.2,
which documents the mechanism and where it is available in core). This
integration does not use that mechanism for circuits: owner decision **I-D1**
was ruled on 2026-11-05 for the riding shape, because in both lineages of the
legacy `loxone` domain a circuit's device *was* the controller's device: the
legacy `.storage` identifiers key a circuit entity's device on the
**controller**, while the circuit's own `uuidAction` was and is only its
**entity** unique id (`storage-layout.md` §2 and §3). The code evidence for
that — which this directory may not point at directly — is in the audit trail,
`docs/rework/research/01-current-state-audit.md` §4.2-§4.3 and §4.2.1, and the
ruling's own record is `docs/rework/reports/WP-I.1.md` §12. A circuit entity
therefore rides `(loxone_miniserver, <controller uuidAction>)` at takeover, and
a takeover does not create a device per circuit: that is a **device move** for
taken-over entities, which the takeover contract and `foundation.md` §1.2's
identity rule forbid without an explicit owner device decision plus a live
check. The riding shape is itself unobserved on real hardware until `LC-I.I1-1`
confirms, on the owner's install, that a taken-over circuit really appears on
the controller's device and reads its area from there. If the owner later wants
the child shape, it is a deliberate device move with its own ADR and migration,
not a default this file may assume.


Circuits of a controller are **disabled by default**: the entry option that
creates them ("create sub-controls of a lighting controller") is off for new
entries, and an entry whose options do not carry the key is read as off. The
one legacy population that sees circuits on: entries that were migrated from
entry version 1, which the migration stamped `true` (the three cases are
pinned in `storage-layout.md` §1, and C.3 must read them from stored data,
not assume). A circuit's entity name is the
circuit's own name from the structure file; the device it rides is the
**controller's** and is named after the controller, even when the circuit
entity is registered first, so the name stripping of `foundation.md` §2 runs
against the controller's name and a circuit called "Kitchen Downlight" on the
"Kitchen Lightcontroller" reads as "Downlight".

### 1.1 Master circuits and the controller's `BRIGHTNESS`

The controller's `details.masterValue` and `details.masterColor` are the
uuids of two optional sub-controls — a `Dimmer`-typed master brightness and
a `ColorPickerV2`-typed master colour [D p. 95–96; the library treats both
as optional: the survey found `masterValue` missing on some controllers,
aioloxone `controls/lighting.md` §LightControllerV2 states table]. Neither
becomes an entity of its own; both are excluded from the circuit list.

* **Read:** the controller light's brightness follows the master dimmer's
  own `position` state, scaled exactly like a circuit (§3). `BRIGHTNESS` is
  advertised only when `masterValue` names a sub-control; otherwise the
  controller is `ONOFF`.
* **Write:** a brightness request on the controller is sent as the
  documented Dimmer position command `{pos}` **at the master sub-control's
  own uuidAction** — the same command, scaling and floor rules as any other
  dimmer (§3), addressed at `masterValue`. There is no brightness command at
  the controller address itself, and none is invented.
* Writing the master dimmer does dim the whole controller: `{pos}` at the master's
  own address moved every lit circuit of one light controller (each within its own
  limits), dark circuits stayed 0, and `activeMoods` emptied to manual mode while the
  circuits stayed lit [O `LC-I.F8-1`, owner's house, 2026-11-20]. While the check was
  open the controller light shipped as `ONOFF` only ("read-only until proven", §9);
  now that it passed, `BRIGHTNESS` is offered with the write rule above — the gating
  flag (`light.CONTROLLER_BRIGHTNESS_VERIFIED`) and the write helper
  (`LoxoneControllerLight._master_command`) are one place. A controller whose
  `masterValue` names no dimmer stays `ONOFF`.
* `masterColor` is read for display only; no colour write is ever sent to
  it (no picker command has been observed at that address → `F#22` covers
  the picker write shapes).

## 2. On/off semantics

* A circuit light is on when its reported level is **above zero**: numeric `0`,
  `0.0` and `"0"` are off, a non-numeric value is no information. [O] the shared
  decoder rule; `F#29` for the controller.
* Before the first value the light is **unavailable**, not off. A command does
  not set the state; the state changes when the Miniserver pushes it. [D] the
  Miniserver reports the real level, so assuming one is never necessary.
* Controller (`LightControllerV2`): on/off is decided by its **active moods**
  (`activeMoods`, a JSON list of mood ids) [D] p. 95, through the library's
  decision order `lcv2_is_on(active_moods, master_position, circuit_levels)`.
  **Mood ids are opaque text tokens, never integers**: `lcv2_mood_id(value)`
  normalises each element to a string (`7` and `7.0` → `"7"`, `" 7 "` → `"7"`,
  `"007"` stays `"007"`, `ID1` stays `ID1`; a boolean, a container, a blank
  string or `None` is no information), every comparison runs on that text with
  no case folding and no integer coercion, and one element that will not
  normalise drops the whole read as no information rather than dropping one id
  (aioloxone `controls/lighting.md` §Mood ids are text tokens). The
  `int | None` typing in the interface snapshot at library `main` is the older
  reading: the type change is a documented public-API change with no gate item
  (WP-F.12's report §6), so this rule is **pending lane** and carries the pin
  dependency — B.6 must not build its own integer parse in the meantime.
  Whether firmware 17 streams `ID…` tokens or bare numbers is
  **`LC-F.12-3`**; `lcv2_mood_id` accepts both, so no rule here waits on it.
  * mood id `"0"` is the off mood — always [D] p. 97 ("The moodID 0 is always
    'off'"), a **text** `"0"` and therefore never falsy-skipped;
  * the off set is **`OFF_MOOD_IDS` = {"0", "778"}** and the all-on id is
    **`ALL_ON_MOOD_ID` = "777"**: 778 and 777 appear in real project mood
    lists and in no document [I — `LC-A.9-1`; they are entries of one library
    capability table of *texts*, not code branches];
  * any active mood token outside that set → **on**;
  * the **empty array `[]` and a list that never arrived are the same thing:
    *no mood information*** (aioloxone `controls/lighting.md` §On-state, step 1
    and §5.1: the controller reports `[]` after the last mood ended, and
    circuits are driven without any mood, so `[]` decides nothing — pinned by
    `ctl-lt-006`/`ctl-lt-007`). There is therefore **no "empty means all moods
    off" rule and no "missing means unknown" rule**; the decision order falls
    through, first deciding step wins:
    1. mood axis — a supplied non-empty array decides as above;
    2. **circuit levels** — any known circuit level above 0 → **on**; at least
       one known level and all of them 0 → **off** (an explicit `0.0` decides,
       it is not absence). So while no mood is active the circuits have
       authority: any reported circuit above 0 → on even with a master at 0,
       every reported circuit at 0 → off even with the master above 0 —
       dimming an already-dark set of circuits does not light a room
       (`F#29`'s pass criteria; [I] the reading "Stimmung Manuell": the master
       clears the list while circuits stay lit → `F#29` / `LC-A.9-1`);
    3. **master level** — same rule as the circuits, consulted only when no
       circuit level has been reported;
    4. nothing reported at all → **unknown** (no information).
  A controller without a master brightness circuit must not be read as off
  just because its master level is missing.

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
  fully bright — and never the result of a truthiness test (see §6). The
  controller's master brightness, when enabled, uses the same mapping and the
  same commands at the master sub-control's address (§1.1).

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
  `setBrightness/0` — which is **field behaviour, not documentation**: the
  v17 section words `setBrightness` as "updates the sequencers brightness", so
  treating `setBrightness/0` as this type's off command is [I] → library
  `LC-A.9-2` (aioloxone `controls/lighting.md` §ColorPickerV2 commands); the
  builder emits the segment either way. A turn-on produces **one** command,
  not one per property:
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

Documented facts [D] p. 99: `details.sceneList` is an array of scene names (the
library accepts an array or an id→name mapping and preserves order —
`lightscene_scene_lookup(details)`); `activeScene` reports the current scene
**number**; `color` reports
`hsv(h, s, v)`; commands are `off` (scene 0, all off), `on` (all on),
`{sceneNumber}` (activate that scene) and `{sceneNumber}/learn`.

* Colour is read from the `color` hsv string [D]. Some live blocks additionally
  push `red` / `green` / `blue` states — **integers 0–255 per channel**, the
  scale the library records from real blocks [O, aioloxone
  `controls/lighting.md` §LightsceneRGB states table; not percentages, not in
  the v17 section]; which source is authoritative is unresolved → `F#22`
  (needs a configured block).
* A turn-on with no colour asks the block to come on with `on` [D].
* **Colour writes are not implemented** until `F#22` settles on a block with
  scenes configured: the shapes tried on live hardware (`{channel}/{value}`,
  `hsv(...)`, `setColor/hsv(...)`, `color/hsv(...)`) produced no state change,
  and the Structure File documents no colour-write command for this control.
  Exposing a write path that has never been observed to work is worse than
  exposing none. Owner decision: run `F#22` on a configured block, or ship this
  control read-only.
* Until then the light advertises no brightness/colour-setting feature. The
  scene choice is a **select** (`select.md` §4) — the scene platform does not
  duplicate this control's scenes as `scene` entities (§intro of `scene.md`);
  references to "the scene entity for an RGB scene" are stale and must not
  be implemented. Scene numbering and whether index 0 doubles as "off" →
  `LC-R.5a-6`.

## 6. Controller moods

* `moodList` (a JSON array of objects with `name`, `shortName`, `id`, `static`,
  `used`) drives the mood list, parsed once by the library's
  `parse_mood_list(raw)` into `Mood` records whose `id` is the normalised mood
  token (§2) [D] p. 95–96; `favoriteMoods` and `additionalMoods` are mood-id
  token arrays that split it into the two visual groups. An entry needs a
  normalisable `id` **and** a string `name`, or the library skips it.
* Moods are exposed as **effects** on the controller light and as **scene
  entities** (see `scene.md`). Activating an effect sends
  `changeTo/{moodId}` — "this will activate the mood, other moods will be
  deactivated" [D] p. 97; that is the only mood-play command this platform
  uses. The controller's mood-*editing* commands (mix a mood in, take one
  away, move, rename, delete) are out of modelled scope (WP-R §5.6; the
  library models moods, on/off, learn and presence only — aioloxone
  `controls/lighting.md` §LightControllerV2 commands).
* Several moods can be active at once (mixing is what an installer's logic
  or the Loxone app does on the Loxone side, not something this
  integration ever commands). The reported **effect** is then deterministic:
  the first entry of `activeMoods` that names a listed mood token and is not an
  off-set token wins; tokens with no match in `moodList` are ignored for
  display; when only off-set tokens are active there is no effect (the light
  reads off by §2). Display and activation both address the mood by its
  normalised token — never by a position in the list, because `setmoodid`
  renumbers moods and `learn`/`delete` edit the list, so a cached id→name map
  goes stale on a config change and the structure-changed re-fetch is the
  refresh (aioloxone `controls/lighting.md` §Mood ids are text tokens).
  `activeMoods` arrives in **activation order**, so the rule above shows the
  mood switched on **first**: `changeTo/1` then `addMood/777` produced
  `[1, 777]` and the reverse produced `[777, 1]`; while two moods are mixed
  `activeMoodsNum` is `-1`, so it is not a usable mood count
  [O `LC-I.F8-2`, owner's house, 2026-11-20].
* Turning the controller off sends `changeTo/0` — the off mood token `"0"`
  (§2) [D] p. 97.
* A plain turn-on with no effect and no brightness is **not documented** as a
  command. Intended behaviour, in order: play the "all on" mood when the mood
  list contains it, else the first non-off mood of the list, else `plus`
  ("changes to the next mood" [D] p. 98). The whole plan is the library's
  `lcv2_plain_turn_on_command(mood_list)`, which emits
  `changeTo/{mood id}` for the token it picked; the all-on token is **"777"**
  (§2) and a mood id of 99 is documented nowhere and must never be sent.
  [I] the order and the token's meaning on other firmware → `F#29` /
  `LC-A.9-1`.

## 7. Attributes

`device_type` (`LightControllerV2` for a controller and for its circuits, the
control type for standalone ones), `state_uuid`, `light_controller` (the
controller's name, on circuits), plus the mood/master diagnostics a platform
chooses to expose. Colour, brightness and on/off are first-class entity
properties, never attributes.

## 8. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Off moods other than token `"0"`, manual mode, plain turn-on | [I] | `F#29` |
| Whether firmware 17 streams mood ids as `ID…` tokens or bare numbers (changes only which vectors pin, never a rule) | [I] | `LC-F.12-3` (library-owned) |
| `activeMoods` ordering when several moods are active (which one the effect shows) | [O] settled 2026-11-20: activation order, the effect names the mood switched on first (§6) | `LC-I.F8-2` |
| Controller `BRIGHTNESS`: does writing `{pos}` at `details.masterValue` dim the whole controller | [O] settled 2026-11-20: yes, every lit circuit follows (§1.1) | `LC-I.F8-1` |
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
  valid picker type; `"0"` is a valid off level; `"0"` as a mood token is the
  documented off mood — a text token is never "empty" because it starts with a
  zero; an empty colour string is no information, not colour black.
* **No optimistic state.** A light does not show the level it was asked for; it
  shows what the Miniserver reports. `available` stays false until then.
* **Unknown is not off.** A controller shows `unknown` (not off) until *anything*
  has been reported — a mood token, a circuit level or the master level — because
  the decision order's last step is "nothing reported", so automations on the light
  do not fire on a startup replay.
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
