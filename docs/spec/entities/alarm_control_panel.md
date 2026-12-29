# alarm_control_panel (WP-B.20)

One control: the burglar alarm block. Sources: Structure File v17 `Alarm`
p. 27–29, `AalSmartAlarm` p. 26, the control mandatory fields (the
`isSecured` / `securedDetails` flags) p. 24–25. Library side: aioloxone
`docs/spec/controls/access-security.md` (`LIB security`: `Alarm`,
`alarm_mode_from_states`, `alarm_arm_command`, `alarm_ack_command`,
`alarm_delay`, `requires_code`), read at library `main`. Confirmed on hardware:
`F#1` (arm direction, confirmed 2026-09-13). Still **open**: `F#33` (secured
alarm with a non-digit visualisation password). Shared rules:
`foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `Alarm` | one alarm panel, main entity | `<uuidAction>` | — | enabled |
| `AalSmartAlarm` | **no entity** | — | — | — |

A smart-alarm block is a presence-based auto-arm helper: its documented input
is `DisMv` and its only command is `disable/0`/`disable/1` [D] p. 26. It is not
an alarm panel — it cannot be armed away, it does not report levels — so it is
not exposed as one; its disable toggle is a config switch (`switch.md`) if it
is exposed at all.

Smoke detectors and alarm *chains* are not panels either: they report an event,
not a panel state, and live in `binary_sensor.md` §3 / `event.md`.

## 2. Read: state from the reported states

The alarm reports several independent states; the panel state is derived from
them in one place — the library's `alarm_mode_from_states(armed,
disabled_move)` is the single decider for the armed part, and the level check
sits in front of it [D] (`LIB security`):

| Condition, first match wins | Panel state | Source |
|---|---|---|
| alarm level ≥ 1 | `triggered` | [D] p. 28 — level `0` is "no active alarm", any other value is the alarm going off whatever the armed flag says |
| not armed, and `armedAt` is a timestamp in the future | `arming` | [D] p. 28 (`armedAt` = the arm instant, Unix seconds, `0` = never armed); the exit-delay reading is [I] → `LC-R.5a-12` |
| armed **and** movement disabled (`disabledMove` on) | `armed_home` | [D] p. 28, read back [O] `F#1` |
| armed, movement not disabled | `armed_away` | [D] p. 28, [O] `F#1` |
| not armed, and at least one state has been received | `disarmed` | [D] |
| nothing received yet | `unknown` | design, `foundation.md` §3 |

* Level ids are documented: 1 silent, 2 acoustic, 3 optical, 4 internal,
  5 external, 6 remote [D] p. 28. The panel does not branch on them; the level
  is an attribute (`§5`) and an event (`event.md` §1).
* "Movement disabled" is the control's own `disabledMove` state [D] p. 28, not
  an inference from the arm command that was last sent, and not an inference
  from which arm button the owner pressed.
* `armedAt` and `nextLevelAt` are Unix **seconds** with the documented initial
  value `0` meaning "never armed / no next level" [D] p. 28 (`LIB security`):
  `0` is a value, not a missing one, so the check is `> 0` / "is this a real
  timestamp", never truthiness on a falsy datetime, and never a fallback to the
  clock.
* **`PENDING` is not used.** Home Assistant's `pending` means "an entry delay is
  running". `nextLevelAt` documents when the *next alarm level* fires during an
  alarm (`LIB security`), which is an escalation timer, not an entry delay, and
  nothing documents an entry-delay state on this block. Advertising `pending`
  from an escalation timer would tell an owner their entry delay is running when
  the siren is already scheduled. [D] the state's meaning; the decision not to
  map it is ours, it is final, and `WP-B.20` implements exactly this.
* **`unknown` before the first push** — never `disarmed`. An alarm that shows
  "disarmed" while it is armed is a safety lie, and it is exactly what happens
  after a Home Assistant restart if the state is defaulted. `LC-R.5a-12`
  measures how long the window is; the behaviour is not negotiable regardless of
  the answer.
* Prefer the current fields over the deprecated ones: the arm timestamp and the
  next-level timestamp replaced the two delay counters in firmware 13.0 [D]
  p. 27–28. The remaining-time attributes are computed from the timestamps when
  they are available (`alarm_delay`), and from the delay counters only as a
  fallback for old firmware.

## 3. Write: commands

| Panel action | Command | Evidence |
|---|---|---|
| Arm home | `delayedon/0` | [O] `F#1`, [D] p. 29 "delayed arm without movement" |
| Arm night | `delayedon/0` | [O] `F#1` — Loxone has no separate night command |
| Arm away | `delayedon/1` | [O] `F#1`, [D] p. 29 "delayed arm with movement" |
| Arm vacation | `delayedon/1` | [O] `F#1` |
| Disarm | `off` | [D] p. 29 |
| Trigger (fire the alarm from Home Assistant) | *not offered* | no documented "raise the alarm now" command; `alarm_trigger` stays unadvertised rather than arming or silencing by accident |
| Acknowledge / silence | **not a panel action** — see below | [D] p. 29 documents `quit`, and Home Assistant's panel has no acknowledge service to hang it on |

* The `/0` argument **suppresses** movement (interior motion is ignored — you
  stay in the house) and `/1` leaves movement armed. `F#1` measured this on a
  live Miniserver (2026-09-13, read back from `armed` + `disabledMove`):
  `delayedon/0` sets the movement-disabled flag to 1, `delayedon/1` to 0. An
  earlier revision of the previous implementation had it the other way round;
  that inversion is what made "arm home" disarm the interior sensors on an away
  arm. Do not re-guess this from the argument's name.
* The `delayedon` prefix asks for the configured exit delay (parameter `Da` in
  Loxone Config) [D] p. 29. The immediate forms (`on`, `on/{0,1}`) are the
  documented alternates; they are not used because an integration that skips the
  exit delay can trigger the alarm by arming while someone is still walking to
  the door. If a no-delay arm is ever wanted it must be an explicit, opt-in
  choice, not a silent change of command word.
* Home Assistant's four arm states collapse onto two commands. Night is home
  (people asleep inside), vacation is away (nobody home). Advertising the four
  features is worth it because the standard cards expose them; the collapse
  lives in one helper (`alarm_arm_command`) so the mapping cannot drift.
* **Acknowledge is a button, not a panel capability** (E-83). Home Assistant's
  alarm-panel services are arm/disarm/trigger; there is no acknowledge or
  silence service to map `quit` onto, and quietly sending `quit` from a
  disarm would silence a real intrusion the owner meant to answer. So:
  * the panel does **not** advertise an acknowledge capability and never sends
    `quit`;
  * `quit` is a **button** on the alarm device: `button.md`, unique id
    `<uuidAction>/quit`, registered in `storage-layout.md` §3, built by
    `WP-B.15`, named "Acknowledge" through `translation_key`;
  * the command builder is the library's `alarm_ack_command()`;
  * `WP-B.20` builds no `quit` path and `WP-B.15` builds no panel entity: the
    split is decided here and needs no further alignment step.
* The movement-only toggle `dismv/{0,1}` [D] p. 29 is **not** exposed as an arm
  action — changing the movement mask is not arming. Its polarity is a live
  question of its own (`LIB security` carries it as `LC-R.2c-1`, open); if a
  switch is ever wanted, it reads `disabledMove` back and refuses while the
  control is locked (`foundation.md` §5).
* Every command awaits its reply and raises a translated error on failure
  (`Code 200` proves nothing, `foundation.md` §4). No command sets the panel
  state locally; the state changes when the Miniserver pushes it, and `arming`
  is what the countdown looks like, not an assumed armed state.

## 4. Code: `isSecured`, not the `securedDetails` flag

* **`isSecured` on the control marks that the visualisation password is
  required** [D] p. 24–25; the library exposes exactly that as
  `requires_code(is_secured=…)` [D] (`LIB security`). So:
  `code_arm_required` and `code_format` come from `isSecured` — a secured alarm
  asks for the code on arm **and** disarm, an unsecured one asks for nothing.
* The `securedDetails` **flag** is a different thing: it says the control has
  secured *details* to fetch (`camera.md` §2 uses it for a camera's stream
  credentials). Keying the code prompt on it means a real secured alarm never
  asks for a code and the Miniserver rejects the command with a code error the
  owner never got a chance to answer (E-82). A panel must not read that flag.
* The code **format** follows the entry option `alarm_code_format` (`text` or
  `number`, default `text`) [R] the reverse-engineering note on secured
  controls saw no digit restriction on the visualisation password, and `F#33`
  (**open**) is the check that settles it on the owner's alarm: `number` would
  reject a correct password with a letter in it in the UI, before it ever
  reaches the Miniserver.
* This integration sends the code only in the secured command request. It never
  stores it on the entity, logs it, fires it in an event of its own or puts it
  in diagnostics (`foundation.md` §10). It **cannot** promise that for Home
  Assistant: core fires `call_service` with the original service data before it
  invokes the handler [D core, `core.py` `ServiceRegistry.async_call`
  (2026.11.0)], so the code is on the bus and, with the recorder's defaults, in
  the database. The user docs say so and name the recorder exclusion. The secured request itself carries credentials
  (`camera.md` §3), so it is excluded from every capture path too.
  *Dependency*: the per-command secured write is `secured_command(cmd, code)` —
  the member already on `MiniserverSession` in the interface snapshot, whose
  contract documentation and error mapping are gate item **CG-F12-2**
  (aioloxone `docs/rework/reports/WP-F.12.md` §2), **not yet applied** at library
  `main`. At `main` the contract's documented fourth operation is the *read*
  (`secured_details(uuid)`, contract decision 1) and the secured write path
  belongs to the transport. `WP-B.20` blocks until CG-F12-2 is applied — the
  name this file pins is `session.secured_command(cmd, code)` from
  `aioloxone.contract`, and no alignment package restates it.

## 5. Attributes

`foundation.md` §8 is the shared set and the whole answer to "which attributes
does every entity carry" — no subset is restated here and no member is dropped,
including `device_type` (frozen to the `Alarm` label, `foundation.md` §9) and
`state_uuid`. Plus this platform's own:

| Attribute | Value | Unit |
|---|---|---|
| `level` | the current alarm level id (0 = none) [D] p. 28 | — |
| `next_level` | the level that will fire next, when one is scheduled [D] p. 28 | — |
| `armed_at` | the arm instant, rendered as a datetime for cards; absent when `armedAt` is 0 [D] p. 28 | — |
| `next_level_at` | the scheduled next-level instant, same rendering rule [D] p. 28 | — |
| `armed_delay` | remaining exit/escalation time, computed from the timestamps when present (`alarm_delay`) | seconds |
| `armed_delay_total` | the full length of that delay (the deprecated counter on pre-13.0 firmware) [D] p. 27–28 | seconds |

Timestamps meant for a card are rendered as datetimes, not raw numbers. The one
legacy attribute this platform does **not** carry is `platform`: it named the
legacy integration's own grouping and has no meaning here (the shared
`device_type` does that job, frozen in `foundation.md` §9). No code, no
password, no secured-detail value is ever an attribute (`foundation.md` §10).

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Arm command direction (`/0` = movement suppressed) | [O] | `F#1` (confirmed 2026-09-13, read back) |
| Secured alarm, non-digit visualisation password | [R] + check **open** | `F#33` |
| `unknown` before the first push, how long that window is, and whether a future `armedAt` really is the exit delay (the `arming` row) | [I] | `LC-R.5a-12` |
| `dismv` polarity, if a movement switch is ever built | [I] | library `LC-R.2c-1` |
| Whether `quit` is accepted by every firmware generation (the button, not the panel) | [D] + confirm | `LC-R.5a-10` |
| Whether a taken-over panel carries a code format the owner set (`alarm_code_format` must survive) | [I] | `LC-I.F7-2` (`storage-layout.md` §1) |

## 7. Improvements

* **Honest pre-state.** `unknown` until the Miniserver speaks; no restart shows
  "disarmed".
* **Acknowledge exists where Home Assistant can show it** (`quit` as a button on
  the alarm device), instead of a panel capability that does not exist in the
  domain and a disarm that would silently silence a break-in.
* **The code question is asked of the right flag** (`isSecured`), so a secured
  alarm asks for the code and an unsecured one does not.
* **No invented `pending`.** An escalation timer is not an entry delay
  (`§2`).
* **Current fields over deprecated fields** (timestamps instead of the two
  counters deprecated in 13.0), with the counters kept only as a fallback for
  old firmware.
* **One mapping helper** for the four arm states → two commands, with `F#1`
  cited in the code, so a future reader cannot "fix" the direction again.
* **Code format from the entry option**, defaulting to text, so a password with
  a letter is not rejected by the UI before it reaches the Miniserver.
* **No second alarm entity** for a smart alarm, and no alarm-panel entity for an
  alarm chain or a smoke alarm.
