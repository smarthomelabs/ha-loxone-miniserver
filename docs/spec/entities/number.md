# number (WP-B.18)

Two virtual-input controls become numbers: a slider and a +/- push button. Both write
a bare numeric command and both read their value from a state that is *not* the
control address. Source: Structure File v17 `Slider` p. 120, `ValueSelector` p. 135–136.
Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `Slider` | one number, main entity | `<uuidAction>` | — | enabled |
| `ValueSelector` | one number, main entity | `<uuidAction>` | — | enabled |

One number per control, no extra entities. A sensor is **not** created for either
control's value: the same number must not exist twice on one device.

## 2. Range, step, unit

| | `Slider` | `ValueSelector` |
|---|---|---|
| Minimum | `min` from the control's details [D] | the `min` **state** [D] |
| Maximum | `max` from the control's details [D] | the `max` **state** [D] |
| Step | `step` from the details, default 1 [D] | the `step` **state**, default 1 |
| Unit / precision | from the `format` detail, same rules as the analog sensors (`sensor.md` §1) | same |
| Extra detail | — | "only a `+` input" (`increaseOnly`) [D] |

* A control whose minimum or maximum is missing is skipped with one log line: a
  Home Assistant number without a valid range cannot be created, and a guessed range
  lets a caller write a value the control will reject.
* A `ValueSelector` starts with a placeholder range of 0–100 and step 1 **only** until
  its `min`/`max`/`step` states arrive; the entity is unavailable until its value has
  been seen, so the placeholder is never actionable. A non-positive `step` state is
  ignored (it would make the entity unsettable), and a step is taken from the step
  state — never from the maximum.
* Precision follows the decimal count in the format string, the same helper the
  sensors use, so a temperature slider and a temperature sensor show the same digits.

## 3. Commands and state

| Action | Command | Evidence |
|---|---|---|
| Set value | the bare value, e.g. `42.5` | [D] both types: "`{number}`"/"`{value}`", "between min and max" |
| Read value | the control's `value` state | [D] both types |

* The value is sent as one path segment under the control's address. There is no
  command word in front of it, and there must not be one added (`set/42.5` is not a
  documented command).
* The number keeps its last reported value until the `value` state arrives; it does
  not show the requested number as if it were the state. A command that the
  Miniserver rejects is a translated error at the caller, after the reply.
* A non-numeric push on the value stream is ignored with a debug line — it must not
  reach the entity's value, and it does not make the entity unavailable.
* The slider's `error` state [D] ("indicates an invalid value of the slider") is a
  documented problem signal: when it is set the entity reports itself unavailable with
  one info-level log, rather than showing a value the control says is invalid.
* `ValueSelector` exposes `increase_only` as an attribute [D] `increaseOnly`, so an
  automation can tell a `+`-only button from a `+`/`−` button; for a `+`-only control
  nothing in the entity pretends to be able to decrease.

## 4. Which control becomes what

`Slider` and `ValueSelector` are the **only** controls this platform creates.
Percentage-valued controls (dimmers, blinds, ventilation levels, media volume) belong
to their own domains; a text-valued virtual input is `text.md`; a state that only
reports is `sensor.md`. The type→entity table in the registry is the single place that
decides this.

## 5. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Whether `ValueSelector` range states ever arrive after the value (order of first push) | [I] | `LC-R.5a-11` |
| Whether a `Slider` with an out-of-range command replies with an error or silently clamps | [I] | `LC-R.5a-10` |

## 6. Improvements

* **Range and step from the control, never from a constant or a derivation.** The
  table in §2 reads each limit where its control actually publishes it — details for
  the slider, states for the selector — and the step always comes from the step
  value. A maximum is never repurposed as a step: it would pin every accepted value
  to multiples of the maximum. The 0–100 placeholder exists only until the real
  values arrive and is never actionable.
* **Skip, don't half-build.** Missing limits mean no entity plus one log line, not an
  entity with a fictional range.
* **Format-aware unit and precision** shared with the sensors, so a slider showing
  degrees does not suggest "1.000" and does not carry no unit.
* **Real state, not assumed state.** `assumed_state` stays false: both controls report
  their value, so there is no reason to tell the UI the number is a guess.
* **The invalid-value signal is honoured** (the slider's `error` state), instead of
  showing a number the control has flagged as wrong.
