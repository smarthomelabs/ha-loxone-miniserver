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
* The current override state (`activeMode`, `activeTimerProfile`,
  `overwriteUntil`, `ventReason`) tells whether the block is running
  automatically or under a timed override [D] p. 139–140. [O] on the test block
  `activeMode` reported an override enumeration (0 = automatic, 6 = manual
  override) rather than the airflow-mode id the document describes — the
  hardware reading is what the code must follow, and it is why the airflow modes
  must not be read from it (`F#2`).

## 2. Speed

* Read: `speed`, clamped to an integer 0–100. Non-numeric or non-finite →
  `unknown`, not 0.
* Write: `setTimer/{interval}/{speed}/{modeId}/-1` [D] p. 141 — a manual
  override for `interval` seconds at the given percentage. [O] confirmed:
  `setTimer/3600/50/2/-1` set `speed` to 50, moved `activeTimerProfile` to −1,
  set `overwriteUntil` and `ventReason` 7 (`F#3`).
* **A speed change is always a temporary override that expires back to
  automatic.** Model it as such: the override duration and its end time are
  visible (diagnostic attributes or sensors), and the UI must not promise a
  permanent speed. Guessing a "permanent set speed" verb produced a control that
  looked right in tests and did nothing on hardware (`F#2`).
* The percentage is clamped to 0–100 and sent as an integer; the mode argument is
  the block's **own current mode id**, read from its states — never a literal
  from a table. If the current mode id is unknown, refuse the write and say why:
  inventing a mode id turns a speed change into an airflow-mode change.

## 3. Presets

* Presets are the block's **timer profiles** [D] p. 136–137, named with the
  installer's own profile names, plus a permanent preset for **returning to
  automatic** (`setTimer/0` — "stops any currently running timer, returns to
  automatic mode" [D] p. 141).
* Selecting a profile sends `setTimer/{interval}/{speed}/{modeId}/{index}` with
  the profile's own interval, its speed (when the profile is allowed to change
  speed) and its default mode [D]. A profile whose `speed.enabled` is false is
  still selectable; its speed is then whatever the profile implies on the device.
* The current preset is derived from `activeTimerProfile` (the index into the
  profile list; −1 = manual override, and no override = automatic) [D]/[O].
* There is **no** documented command that selects an airflow mode, and `setMode`
  was confirmed to do nothing on hardware (`F#2`). Do not offer airflow modes as
  presets, and do not resurrect a guessed command: if selecting a profile turns
  out to need a different verb, find it in a capture, not by trial (`LC-R.5a-3`).

## 4. On and off

* On/off is **speed**, not a separate relay: on when the reported percentage is
  above 0, off at exactly 0, unknown before the first report. `0` and `"0"` are
  off; there is no truthiness involved.
* `turn_off` cannot promise "stopped": the documented way back is `setTimer/0`
  (return to automatic), which may well leave the fan running. Two honest
  options: (a) offer a "return to automatic" action and no `off`; (b) offer `off`
  only if a stop is proven to exist. `LC-R.5a-3` decides it — it asks whether a
  timed override with speed 0 stops the fan durably.
* `turn_on` with no percentage restores the last percentage the integration
  saw, or the block's own presence minimum (`presenceMin` [D] p. 140) when it
  never saw one; it never sends a bare `on` (no such command is documented for
  this family).

## 5. Attributes and diagnostics

`device_type` (`Ventilation`) plus, as diagnostic **sensors** where they are
worth a graph and attributes where they are not: override end time
(`overwriteUntil`, a real datetime), the ventilation reason code
(`ventReason`), the active mode, and the configured presence/absence minimum and
maximum percentages. Filter-change and offline messages
(`alarm`/`level` payload with `title`, `desc`, `link` and an `action` — see
`sensor.md`) are surfaced as a diagnostic sensor, and the documented
`ackFilterChange` command is the action that clears it [D] p. 141.

## 6. Improvements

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
