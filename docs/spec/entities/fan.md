# fan (WP-B.10)

Ventilation controllers (`Ventilation`). Sources: Structure File v17 `Ventilation`
p. 136–141. Live checks: `F#2` (mode command does nothing on hardware —
confirmed) and `F#3` (speed is a self-reverting timed override — confirmed).

One fan per control, unique id `<uuidAction>`, main entity on the control's
device. Its presence/humidity/air-quality/temperature readings are sensors on
the **same device** — see `sensor.md`.

## 1. What a ventilation control actually is

* `details.modes` is the list of airflow modes the block can run
  (`{name, id}`, e.g. exhaust air, supply air, heat exchanger on/off) [D] p. 136.
  These are **configuration**, not user-selectable fan speeds.
* `details.timerProfiles` is the list of user-facing profiles
  (`{name, useCase, interval, speed{value, enabled}, modes[], defaultMode}`)
  [D] p. 136–137. A profile is what the Loxone app offers ("Resting",
  "Quick Ventilating", …): a speed for a duration, valid for certain modes.
* `speed` is the current fan percentage 0–100 [D] p. 139–140.
* The current state is read from four named streams (aioloxone
  `controls/ventilation.md` §States): `mode` — the **airflow-mode id**, an id
  into `details.modes`, value passed raw [D] p. 139; `activeTimerProfile` —
  the preset index, with −1 = the app's own manual timer, **−2 = no timer**,
  **−3 = someone else is changing settings** [D] p. 139–140; `overwriteUntil`
  — Unix seconds, 0 = no timer active [D]; `ventReason` — why the block runs
  (0 basic … 7 manual timer … 10 frost protection) [D] p. 138.
  [O] `F#2` confirmed on the test block that an older tool read an override
  enumeration (0 automatic, 6 manual) where the airflow mode belongs, and that
  `setMode` changes nothing — which is exactly why the airflow mode is read
  from `mode` only, and never commanded.

## 2. Speed

* Read: `speed`, clamped to an integer 0–100. Non-numeric or non-finite →
  `unknown`, not 0.
* Write: `setTimer/{interval}/{speed}/{modeId}/-1` [D] p. 141 — a manual
  override for `interval` seconds at the given percentage. [O] confirmed:
  `setTimer/3600/50/2/-1` set `speed` to 50, moved `activeTimerProfile` to −1,
  set `overwriteUntil` and `ventReason` 7 (`F#3`). `{interval}` is the
  registered entry option `fan_override_duration` (`storage-layout.md` §1,
  default 3600 s — the interval `F#3` observed; that table lets B.10's ADR pin
  it as a constant instead, in which case WP-F.10 drops the option row).
* **A speed change is always a temporary override that expires back to
  automatic.** Model it as such: the override duration and its end time are
  visible (diagnostic attributes or sensors), and the UI must not promise a
  permanent speed. Guessing a "permanent set speed" verb produced a control that
  looked right in tests and did nothing on hardware (`F#2`).
* The percentage is clamped to 0–100 and sent as an integer; the mode argument is
  the block's **own current mode id**, read from its `mode` state (§1) — never
  a literal from a table. If the current mode id is unknown, refuse the write
  and say why: inventing a mode id turns a speed change into an airflow-mode
  change.

## 3. Presets

* Presets are the block's **timer profiles** [D] p. 136–137, named with the
  installer's own profile names, plus a permanent preset for **returning to
  automatic** (`setTimer/0` — "stops any currently running timer, returns to
  automatic mode" [D] p. 141).
* Selecting a profile sends `setTimer/{interval}/{speed}/{modeId}/{index}` with
  the profile's own interval, its speed (when the profile is allowed to change
  speed) and its default mode [D]. A profile whose `speed.enabled` is false is
  still selectable; its speed is then whatever the profile implies on the device.
* The current preset follows `activeTimerProfile` exactly: **−2** (no timer) →
  the **automatic** preset is active; **−3** (another operator is changing
  settings) → **no preset**; **−1** (a manual timer — the app's or this
  integration's speed write) → no preset, the entity shows the percentage and
  the override end; any **index, 0 included** — index 0 is a real profile, not
  an absent value, and no truthiness test may skip it [D] p. 139–140.
* There is **no** documented command that selects an airflow mode, and `setMode`
  was confirmed to do nothing on hardware (`F#2`). Do not offer airflow modes as
  presets, and do not resurrect a guessed command: if selecting a profile turns
  out to need a different verb, find it in a capture, not by trial (`LC-R.5a-3`).

## 4. On and off

* On/off is **speed**, not a separate relay: on when the reported percentage is
  above 0, off at exactly 0, unknown before the first report. `0` and `"0"` are
  off; there is no truthiness involved.
* **0 % while `TURN_OFF` is not offered:** the percentage range starts at 0,
  and a request for 0 % is the same timed override as any other level — with
  speed 0. `0` is a real speed [D] p. 139–140, so writing it is honest; it is
  **not** an off command, so it reverts at the interval end exactly like every
  other override, and the UI must not render it as "off forever". `TURN_ON` /
  `TURN_OFF` are not advertised at all until `LC-R.5a-3` shows a durable stop
  (below); a fan entity that silently reverts is documented behaviour here, a
  fan entity that claims to be off while the schedule may restart it is not.
* `turn_off` cannot promise "stopped": the documented way back is `setTimer/0`
  (return to automatic), which may well leave the fan running. Until
  `LC-R.5a-3` is answered, the entity offers **no** `TURN_OFF`: returning to
  automatic is the **automatic preset** (§3), which says in its name what it
  does. If the check shows a timed override at speed 0 stops the unit durably,
  `TURN_OFF` is added (mapping to that override, 0 % included per above); if
  it shows a documented stop word, `TURN_OFF` maps there. Either way the
  answer comes from the capture, never from a guess (`F#2`).
* `turn_on` with no percentage restores the last percentage the integration
  saw, or the block's own presence minimum (`presenceMin` [D] p. 140) when it
  never saw one; it never sends a bare `on` (no such command is documented for
  this family).

## 5. Readings — sensors, not attributes

The fan entity carries **only** the shared attribute set (`foundation.md` §8)
and its own domain properties. Decided once, so a parallel wave cannot leave
these orphaned: every ventilation reading is a **diagnostic sensor** on the
fan's device, listed here and owned by `sensor.md` (the sensor-platform owner
registers the rows — this file is the decision, `sensor.md` the inventory):

| Reading | Source state | Evidence |
|---|---|---|
| override end (a real datetime) | `overwriteUntil` (0 = no timer) | [D] p. 140 |
| ventilation reason | `ventReason` (0 = basic is a fact) | [D] p. 138 |
| airflow mode | `mode` → the name from `details.modes` | [D] p. 136 |
| presence / absence min and max percentages | `presenceMin/Max`, `absenceMin/Max` | [D] p. 140 |
| humidity, air quality, indoor/outdoor/target temperature | the matching states | [D] p. 140 |
| service message | `controlInfo` — JSON `{level 0 ok / 1 error / 2 warning / 3 info, title, desc, link, action{name,cmd}}` | [D] p. 140 |

`controlInfo` is the state's name (aioloxone `controls/ventilation.md`
§States); the older `alarm`/`level` wording is not a state of this control and
must not appear in code. The filter-change acknowledgement that clears the
message is the **button** of `button.md` §2 (`ackFilterChange` [D] p. 141) —
not a fan feature and not an attribute.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| A durable stop: does a speed-0 timed override stop the unit, and how does an off unit report its level | [I] | `LC-R.5a-3` |
| Profile selection on the device (speed on a `speed.enabled: false` profile, what `modeId` selects per project) | [I] | `LC-A.11-6` (library-owned check) |
| `setMode` does nothing (no writer until evidence says otherwise) | [O] confirmed negative | `F#2` |
| Speed writes are always self-reverting timed overrides | [O] confirmed | `F#3` |

## 7. Improvements

* **Presets from the device, not from a fixed table.** The legacy preset list
  (`Low`/`Medium`/`High`/`Auto`/`Away` from numbers 2–6) was a guess about a
  different enumeration and was confirmed non-functional (`F#2`); the rewrite
  reads profiles from `details.timerProfiles` and labels them with the
  installer's names.
* **No command that nobody has seen work.** Every write in this platform is
  either documented or observed on hardware; an unknown verb is a live-check
  question, never a fallback.
* **Honest override semantics.** A speed change is shown with its expiry, so the
  user learns the fan returns to automatic; a UI that silently reverts looks
  broken.
* **Unknown before first report** — not 0 %, not "off".
* **Refuse rather than guess** when the current mode id is unknown.
* **Translated preset ids** for the permanent presets (automatic), installer
  strings preserved for the profiles.
* **One home per reading.** The fan entity hoards no shadow attributes: every
  ventilation value is either a domain property or a sensor with its own
  history (§5), so a graph exists for the values that deserve one and no
  value lives in two places.
