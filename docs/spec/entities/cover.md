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
* Slats (tilt) are only meaningful for the blind animation type; for every other
  animation the document names — shutters, curtains — and for any value it does
  not name there is no tilt and the entity must not advertise tilt features.
  The document restricts `shadePosition` to "important only for animation
  0 = blinds" [D] (aioloxone `controls/shading.md` §The animation values the
  document does not name), and no animation value stands for an awning in either
  structure-file export, so no row here may claim one.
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
| Move to position *p* | `manualPosition/{(100 − p)}` | `manualPosition/{p}` (see below) | `moveToPosition/{p}` |
| Slats | `manualLamelle/{(100 − tilt)}` | — | — |
| Sun automation on / off | `auto` / `NoAuto` | — | — |
| One-shot shade | `shade` | — | — |

Command words are all [D]: jalousie p. 88–89, gate p. 68–69, window p. 142.
Position arguments are whole percentages 0–100 on the wire, in each control's
own orientation: the Window's `moveToPosition/{p}` counts 0 = closed,
100 = open [D] (window p. 142); the Jalousie's `manualPosition` counts
0 = open, 100 = closed [D] p. 88–89, hence the complement on the jalousie row
above. **The gate's position command is not documented at all**:
`manualPosition` is the *Jalousie's* word and `moveToPosition` is the
*Window's* — the Gate section documents no position command (aioloxone
`controls/shading.md` §Gate) — so the shape offered for gates,
`manualPosition/{p}` with no inversion and 100 = open, is the one reported
working in field traffic [I] → `LC-R.5a-5` is the single live check for it
(the library's `gate_position_command(position)` is the one flip point); until
it passes, position writes to a gate are refused, only its documented
`open`/`close`/`stop` run.

* A stop is a **stop**: `stop` is documented for all three controls. Re-sending
  the opposite direction instead of stopping moves the object somewhere the user
  did not ask for — never do that. `stop` is documented for the gate [D] p. 69;
  `F#34` records the still-open hardware check that a gate really halts rather
  than reverses.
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
* A numeric argument is formatted by the **library's** shared number rule — the
  shortest round-tripping decimal form (`75`, `75.5`), not a local
  three-decimal convention (aioloxone `controls/README.md` §Numbers on the
  wire). A slat command is **bare**: this platform calls the library's
  module-level builder as `lamelle_command(position, jitter=0)`. The
  `jitter` parameter exists only on that function (`lamelle_command(position,
  jitter: float | None = None)` in aioloxone `controls/shading`), not on the
  control's own `Jalousie.lamelle_command(open_tilt_percent)`, whose default is
  the library's `0.005` sub-percent delta for a repeat-equal command
  [I → `LC-A.10-1`]; passing `0` is the documented way to get the bare
  `manualLamelle/{target}` segment. Owner decision Q1 (default used): jitter
  stays banned until `LC-A.10-1` shows the Miniserver actually ignores a
  repeat-equal slat command; if it does, the answer is a documented library
  decision, not a perturbed position.

## 4. Features

* `OPEN`, `CLOSE`, `STOP` always.
* `SET_POSITION` only when the control actually reports a position stream [D]
  (a gate without a `position` state cannot follow a position command; a jalousie
  without end positions may report it always). A gate that reports position
  still ships **read-only position** until `LC-R.5a-5` has confirmed the write
  word and orientation (§3): advertising a feature whose command may be silently
  discarded is what this file refuses everywhere else.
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
| Gate | 0 garage door | `garage` |
| | 1–3 single/double gate | `gate` |
| | 4–5 folding door left/right | `door` |
| Window | any | `window` |

[D] p. 87 (jalousie), p. 68 (gate). The classes are the library's, through
`cover_kind(animation, gate=False)` / `Jalousie.cover_kind` (aioloxone
`controls/shading.md` §Jalousie and §The animation values the document does not
name). The jalousie table runs 0–5 and neither structure-file export contains a
`6` or the word "awning" anywhere: `cover_kind(6)` is **no class**, exactly like
every other unnamed value, and `3` — the document's own "Not supported" — is no
class either, not a shutter. The merged library table still answers
`CoverKind.AWNING` for 6 (another client's mapping [X]) and a shutter for 3;
both are retired by the library spec, `CoverKind.AWNING` has no producer in the
family, and **`LC-F.12-2`** asks whether any real project reports 6 or 3 and
behind what drive. Until that answer lands, an animation the document does not
name gets no device class rather than a guessed one — and keeping an "awning"
label for a drive nobody has identified is the guess this rule forbids.

## 6. Extra attributes

`device_type` (the control type, `foundation.md` §8), plus:

| Control | Attribute | Meaning |
|---|---|---|
| Jalousie | `target_position`, `current_position_loxone_style` | `target_position` is the control's own reported target on the **raw Loxone scale** — a 0…1 number, 0 = fully up, exactly as `targetPosition` streams [D] p. 88; it is *not* a Home Assistant open-percent (that conversion applies only to position and tilt). `current_position_loxone_style` is the same raw scale for the live position |
| Jalousie, automatic | `automatic_text`, `is_sun_automation_enabled`, `target_position` | from `infoText` (`Jalousie.auto_text_uuid`) and `autoActive` (`Jalousie.auto_state_uuid`) [D] p. 88: `autoActive` is the sun-automation **state** — the one value the select in `select.md` §3 reads, decoded by `jalousie_auto_mode` — so `is_sun_automation_enabled` is that decoded value rendered as a boolean, not a second stream and not a second helper; the control's `mode` state is **never** read or exposed (aioloxone `controls/shading.md` §Jalousie); the leading `is_` is part of the frozen spelling |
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
| Gate honours `stop` (does not reverse) | [D] word, hardware check open | `F#34` |
| The gate's position command and its orientation (0 = closed vs 100 = open), and the self-close report | [I] | `LC-R.5a-5` (the single id for this question; the library's `gate_position_command` flip lives under its own `LC-A.10-1`) |
| Whether a repeat-equal slat command is ignored (the only argument for jitter; it also decides the Gate's position word and base) | [I] | `LC-A.10-1` (library-owned check) |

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
* **No jitter on a position argument.** The library function's default sub-percent
  lamelle delta is explicitly turned off at the call site
  (`lamelle_command(position, jitter=0)`), and no random perturbation is ever
  added: a value changed to defeat an
  unchanged-value check destroys reproducibility (a live check cannot be
  repeated) and makes two identical commands behave differently. If the
  Miniserver really discards a repeat-equal slat command, the fix is a
  documented decision in the library's command layer after `LC-A.10-1` — not a
  perturbed position here.
* **Feature bits are Home Assistant's.** No private feature flags invented above
  the domain's range: sun automation and quick shade are entity actions plus a
  select, so nothing outside Home Assistant's cover vocabulary leaks into
  `supported_features`.
* **Device class never guessed** from a name; unknown animation → no class.
* Tilt and position writes use the **same** orientation conversion as the reads,
  in one helper, so a blind cannot be commanded to a mirrored position.
