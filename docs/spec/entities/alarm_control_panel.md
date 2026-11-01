# alarm_control_panel (WP-B.20)

One control: the burglar alarm block. Sources: Structure File v17 `Alarm` p. 27–29,
`AalSmartAlarm` p. 26, `securedDetails` p. 24–25. Confirmed on hardware: `F#1`
(arm direction), `F#33` (secured alarm with a non-digit password). Shared rules:
`foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `Alarm` | one alarm panel, main entity | `<uuidAction>` | — | enabled |
| `AalSmartAlarm` | **no entity** | — | — | — |

A smart-alarm block is a presence-based auto-arm helper: its documented input is
`DisMv` and its only command is `disable/0`/`disable/1` [D] p. 26. It is not an alarm
panel — it cannot be armed away, it does not report levels — so it is not exposed as
one; its disable toggle is a config switch (`switch.md`) if it is exposed at all.

## 2. Read: state from the reported status

The alarm reports several independent states; the panel state is derived from them in
this precedence order:

| Condition, first match wins | Panel state |
|---|---|
| current alarm level ≥ 1 | `triggered` |
| an arming countdown is running **or** the arm timestamp is set but the panel is not yet armed | `arming` |
| armed **and** movement is suppressed | `armed_home` |
| armed, movement not suppressed | `armed_away` |
| not armed, and at least one status has been received | `disarmed` |
| nothing received yet | `unknown` |

* Level IDs are documented: 1 silent, 2 acoustic, 3 optical, 4 internal, 5 external,
  6 remote [D] p. 28. Level `0` means no active alarm; any other value means the
  alarm is going off, whatever the armed flag says — that is why the level is checked
  first.
* "Movement suppressed" is the control's own movement-disabled flag [D] p. 28
  (`disabledMove`), not an inference from the arm command that was last sent.
* The arm timestamp is a Unix timestamp in seconds, with an initial value of `0`
  meaning "not armed" [D] p. 28. A truthiness test on it is therefore correct only
  when `0` is treated as false; an empty/absent value must not read as arming.
* **`unknown` before the first push** — never `disarmed`. An alarm that shows
  "disarmed" while it is armed is a safety lie, and it is exactly what happens after
  a Home Assistant restart if the state is defaulted. `LC-R.5a-12` measures how long
  the window is; the behaviour is not negotiable regardless of the answer.
* Prefer the current fields over the deprecated ones: the arm timestamp and the
  next-level timestamp replaced the two delay counters in firmware 13.0 [D] p. 27–28.
  The remaining-time attributes are computed from the timestamps when they are
  available, and from the delay counters only as a fallback.

## 3. Write: commands

| Panel action | Command | Evidence |
|---|---|---|
| Arm home | `delayedon/0` | [O] `F#1`, [D] p. 29 "delayed arm without movement" |
| Arm night | `delayedon/0` | [O] `F#1` — Loxone has no separate night command |
| Arm away | `delayedon/1` | [O] `F#1`, [D] p. 29 "delayed arm with movement" |
| Arm vacation | `delayedon/1` | [O] `F#1` |
| Disarm | `off` | [D] p. 29 |
| Acknowledge / silence | `quit` | [D] p. 29 |

* The `/0` argument **suppresses** movement (interior motion is ignored — you stay in
  the house) and `/1` leaves movement armed. `F#1` measured this on a live
  Miniserver: `delayedon/0` sets the movement-disabled flag to 1, `delayedon/1` to 0.
  An earlier revision of the legacy code had it the other way round; that inversion is
  what made "arm home" disarm the interior sensors on an away arm. Do not re-guess
  this from the argument's name.
* The `delayedon` prefix asks for the configured exit delay (parameter `Da` in Loxone
  Config) [D] p. 29. The immediate forms (`on`, `on/{0,1}`) are the documented
  alternates; they are not used because an integration that skips the exit delay can
  trigger the alarm by arming while someone is still walking to the door. If a
  no-delay arm is ever wanted it must be an explicit, opt-in choice, not a silent
  change of command word.
* Home Assistant's four arm states collapse onto two commands. Night is home (people
  asleep inside), vacation is away (nobody home). Advertising the four features is
  worth it because the standard cards expose them; the collapse lives in one helper so
  the mapping cannot drift.
* `quit` (acknowledge an alarm) is documented and was missing from the legacy
  implementation. It is advertised as the panel's acknowledge/silence capability.
* The movement-only toggle `dismv/{0,1}` [D] p. 29 is **not** exposed as an arm action
  — changing the movement mask is not arming. It belongs to a config switch if the
  owner wants it.
* Every command awaits the reply and raises a translated error on failure (`Code 200`
  proves nothing). No command sets the panel state locally; the state changes when the
  Miniserver pushes it, and `arming` is what the countdown looks like, not an assumed
  armed state.

## 4. Code

* A **secured** alarm (the control's secured-details flag is set) needs the
  visualisation password with arm and disarm: code-required is on, and the code format
  follows the entry option `alarm_code_format` (`text` or `number`, default `text`)
  [O] `F#33`: Loxone Config does not restrict that password to digits, so `number`
  would reject a correct password on the UI.
* An **unsecured** alarm asks for no code at all, regardless of what the option says.
  A code the Miniserver does not want must not be demanded on every arm.
* The code travels only in the command request. It is never stored on the entity,
  never logged, never in an event or diagnostics (`foundation.md` §10) — this includes
  the secured-details request itself, which is what carries intercom credentials.

## 5. Attributes

`device_type` label `Alarm` (frozen, `foundation.md` §9). The raw level, arm
timestamp, next-level timestamp and the countdown values are exposed as attributes
with a documented unit (seconds / Unix seconds) so a card can render the exit delay
without parsing; timestamps are rendered as datetimes, not as raw numbers, where the
attribute is meant for a card. The legacy `state_uuid`/`platform` attributes are not
reproduced (`foundation.md` §8).

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Arm command direction (`/0` = movement suppressed) | [O] | `F#1` (confirmed 2026-09-13) |
| Secured alarm, non-digit visualisation password | [O] | `F#33` |
| `unknown` before the first push, and how long that window is; code prompt on an unsecured alarm | [I] | `LC-R.5a-12` |
| Whether `quit` is accepted by every firmware generation | [D] + confirm | `LC-R.5a-10` |
| Whether the arming countdown can be derived from the arm timestamp alone (firmware ≥ 13.0) | [I] | `LC-R.5a-12` |

## 7. Improvements

* **Honest pre-state.** `unknown` until the Miniserver speaks; no restart shows
  "disarmed".
* **Acknowledge is possible** (`quit`), which the legacy implementation never offered:
  a triggered alarm could be armed and disarmed but not silenced from Home Assistant.
* **Current fields over deprecated fields** (timestamps instead of the two counters
  deprecated in 13.0), with the counters kept only as a fallback for old firmware.
* **One mapping helper** for the four arm states → two commands, with `F#1` cited in
  the code, so a future reader cannot "fix" the direction again.
* **Code format from the entry option**, defaulting to text, so a password with a
  letter is not rejected by the UI before it reaches the Miniserver.
* **No second alarm entity** for a smart alarm, and no alarm-panel entity for an alarm
  *chain* or a smoke alarm: those are binary sensors (`binary_sensor.md`) because they
  report an event, not a panel state.
