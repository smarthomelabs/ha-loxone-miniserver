# cover (WP-B.8)

Shading controls (`Jalousie`), gates (`Gate`), motorised windows (`Window`) and,
with the window-monitor sensors in `binary_sensor.md`, plain contacts.
Sources: Structure File v17 — `Jalousie` p. 87–90, `Gate` p. 68–69,
`Window` p. 141–142. Live checks: the 2026-09-10 baseline sweep (jalousie
position inversion), `F#34` (gate stop).

## 1. Entity inventory

| Control | Entities | Unique id | Device model |
|---|---|---|---|
| `Jalousie` | one cover | `<uuidAction>` | `Jalousie` |
| `Gate` | one cover | `<uuidAction>` | `Gate` |
| `Window` | one cover | `<uuidAction>` | `Window` |

One cover per control, main entity, no name of its own (takes the device name).
The sun-automation mode of a jalousie is a **select**, not a cover attribute
(see `select.md`).

## 2. Position and tilt semantics

* Jalousie `position` and `shadePosition` are **0 = upper / 0 = horizontal to
  1 = lower / 1 = vertical** [D] p. 87–88. Home Assistant covers count the other
  way: 0 = closed (fully down), 100 = open (fully up). So Home Assistant position
  = (1 − Loxone value) × 100, for both the shading and the slats.
  [O] confirmed on hardware: Loxone `position: 1.0` → Home Assistant position 0,
  closed (2026-09-10 baseline sweep).
* `targetPosition` and `targetPositionLamelle` are the same 0…1 scale, and are
  reported separately from the real position [D] p. 88 — expose the target as
  an attribute, never as the position.
* A gate's `position` is already oriented the Home Assistant way: 1 = open,
  0 = closed [D] p. 68, so it is **not** inverted: Home Assistant position =
  value × 100.
* A motorised window's `position`: 0 = fully closed, 1 = fully open [D] p. 141 —
  also not inverted.
* Slats (tilt) are only meaningful for the blind animation type; for shutters,
  curtains and awnings there is no tilt and the entity must not advertise tilt
  features.
* Before the first position report, position and tilt are **unknown** and the
  closed/open flags are unknown too; `is_closed` is not defaulted to "closed".
* Moving state comes from dedicated states, not from comparing positions:
  a jalousie has `up` and `down` flags [D] p. 87; a gate reports `active`
  −1 = closing, 0 = idle, 1 = opening [D] p. 68; a window reports `direction`
  −1 = closing, 0 = idle, 1 = opening [D] p. 141.

## 3. Commands

| Action | Jalousie | Gate | Window |
|---|---|---|---|
| Open fully | `FullUp` | `open` | `fullopen` |
| Close fully | `FullDown` | `close` | `fullclose` |
| Stop | `stop` | `stop` | `stop` |
| Move to position *p* | `manualPosition/{(100 − p)}` | `manualPosition/{p}` | `moveToPosition/{p/100}` |
| Slats | `manualLamelle/{(100 − tilt)}` | — | — |
| Sun automation on / off | `auto` / `NoAuto` | — | — |
| One-shot shade | `shade` | — | — |

All [D]: jalousie p. 88–89, gate p. 68–69, window p. 142. Position arguments are
percentages on the wire, in each control's own orientation.

* A stop is a **stop**: `stop` is documented for all three controls. Re-sending
  the opposite direction instead of stopping moves the object somewhere the user
  did not ask for — never do that. `F#34` records the hardware confirmation for
  a gate.
* Jog mode for a window (`open/on`, `open/off`, `close/on`, `close/off` [D]
  p. 142) is not exposed in 1.0; it would need a hold-to-move UI.
* A partially-open gate command (`PartiallyOpen` [D] p. 69) and the forced
  open/close variants (`forceOpen`, `forceClose`, since 12.1) are not exposed as
  cover features; if they are ever added they are explicit actions, because a
  force command overrides safety inputs.
* Position and slat commands are sent **separately and never as a combined
  `manualPosBlind/…` unless both were asked for in one call** [D] p. 89 lists the
  combined command; using it only when both targets exist avoids a half-applied
  request.
* A numeric argument is written with an explicit decimal format (three decimals
  is plenty) and is **never perturbed with random jitter** to make the Miniserver
  accept a repeat — see Improvements.

## 4. Features

* `OPEN`, `CLOSE`, `STOP` always.
* `SET_POSITION` only when the control actually reports a position stream [D]
  (a gate without a `position` state cannot follow a position command; a jalousie
  without end positions may report it always).
* Tilt features (`OPEN_TILT`, `CLOSE_TILT`, `SET_TILT_POSITION`, plus the shade
  action) only for the blind animation type with a `shadePosition` state.
* Sun-automation and quick-shade actions are advertised only for a control that
  says it is automatic (`details.isAutomatic`) and has the automation state.
  These are **actions on the entity** (services) and their own select — see
  `select.md` and `services-and-events.md`. If the Home Assistant cover domain
  grows standard features for these, use them.

## 5. Device class

From `details.animation`, whose values are documented:

| Control | animation | device class |
|---|---|---|
| Jalousie | 0 blinds | `blind` |
| | 1 shutters | `shutter` |
| | 2 curtain both sides | `curtain` |
| | 3 not supported by the document | none |
| | 4 curtain left, 5 curtain right | `curtain` |
| | 6 (documented as awning elsewhere in the shading family) | `awning` |
| Gate | 0 garage door | `garage` |
| | 1–3 single/double gate | `gate` |
| | 4–5 folding door left/right | `door` |
| Window | any | `window` |

[D] p. 87 (jalousie), p. 68 (gate). An unknown or missing animation gives no
device class rather than a guessed one; an animation the document marks as "not
supported" must not be mapped to a shutter.

## 6. Extra attributes

`device_type` (the control type, `foundation.md` §8), plus:

| Control | Attribute | Meaning |
|---|---|---|
| Jalousie | `target_position`, `current_position_loxone_style` | the reported target, and the raw Loxone-oriented position (0 = up) |
| Jalousie, automatic | `automatic_text`, `is_sun_automation_enabled`, `target_position` | from `infoText` and `autoActive` [D] p. 88; the leading `is_` is part of the frozen spelling |
| Jalousie | `safety_active`, `movement_locked` | booleans from `safetyActive` / `locked` [D] p. 88 |
| Gate | `prevent_open`, `prevent_close` | booleans from `preventOpen` / `preventClose` [D] p. 68 |
| Window | `target_position` | from `targetPosition` [D] p. 142 |

**Complete legacy attribute set of a jalousie**, because C.5's automation
scanner must know what installed automations could read, not just what the
rewrite keeps: `device_type`, `current_position`, `current_shade_mode`,
`current_position_loxone_style`, and on an automatic block also `automatic_text`,
`auto_state`, `is_sun_automation_enabled`, `target_position`. Everything not in
the table above is dropped deliberately, and the drops are: `current_position`
(it repeated the entity's own position), `current_shade_mode` (a text rendering
of the slat angle; the numeric position stays native) and `auto_state` (the raw
value behind `is_sun_automation_enabled`). A report about an automation that
reads one of the three is handled case by case, like the attribute reports in
`services-and-events.md` §5.

Boolean flag states are exposed as booleans derived with the shared decoder
(`> 0` is true), never as raw 0/1 numbers or strings. The attribute spellings
above are legacy user-visible names; changing them is a documented break
(`LC-R.5a-11` bundles "do any users depend on cover attributes" with the other
naming questions).

## 7. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Gate honours `stop` (does not reverse) | [O] open | `F#34` |
| Whether `manualPosition` on a gate is oriented like its `position` state | [I] | `LC-R.5a-5` |
| Sun-automation state name | [D] `autoActive`, `infoText` (p. 88) | — |

## 8. Improvements

* **A stop is a stop.** No direction reversal, no "close instead", no
  "open if it was closing". [D] supports this for all three control types.
* **No commands suppressed by a stale position.** "Do nothing because the
  position already reads closed" must never swallow a user command: if the
  position is unknown, send the command; if it says closed and the user asks for
  closed, send it anyway (a manual override on the physical device may have
  changed reality and the Miniserver is the authority).
* **`is_closed` unknown before the first report**, not "closed". A blind that is
  assumed closed will report a false security state.
* **No random jitter on a position argument.** Perturbing a value by a
  sub-percent amount to defeat an unchanged-value check destroys reproducibility
  (a live check cannot be repeated), can land outside the accepted format, and
  makes two identical commands behave differently. If a command is discarded, the
  fix belongs in the library's command layer with a documented reason.
* **Feature bits are Home Assistant's.** No private feature flags invented above
  the domain's range: sun automation and quick shade are entity actions plus a
  select, so nothing outside Home Assistant's cover vocabulary leaks into
  `supported_features`.
* **Device class never guessed** from a name; unknown animation → no class.
* Tilt and position writes use the **same** orientation conversion as the reads,
  in one helper, so a blind cannot be commanded to a mirrored position.
