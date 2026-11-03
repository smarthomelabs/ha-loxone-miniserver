# button (WP-B.15)

Momentary actions: pushbuttons (`Pushbutton`), the two sides of a virtual rocker
(`UpDownLeftRight digital`), intercom outputs, the intercom "answer" action, and
the acknowledge/mute commands of security and ventilation controls that no other
domain can host. Sources: Structure File v17 `Pushbutton` p. 110,
`UpDownLeftRight digital` p. 134–135, `Intercom` p. 81, `IntercomV2` p. 83,
`Alarm` p. 27–29 (`quit`), `SmokeAlarm` p. 120–122 (`mute`, `confirm`),
`Ventilation` p. 141 (`ackFilterChange`). Live check `F#18`.

## 1. Entity inventory

| Control / feature | Entities | Unique id | Name |
|---|---|---|---|
| `Pushbutton` | one button | `<uuidAction>` | the control name (main entity) |
| Virtual rocker (`UpDownLeftRight digital`) | two buttons | `<uuidAction>/up`, `<uuidAction>/down` | `Up`, `Down` |
| Intercom output (a sub-control typed `Pushbutton`) | one button per output | the output's own `<uuidAction>` | the output's own name, on the **intercom's** device |
| Intercom answer | one button | `<uuidAction>/answer` | `Answer` |
| Alarm acknowledge | one button | `<uuidAction>/quit` (new id, registered) | `Acknowledge` |
| Smoke alarm mute | one button | `<uuidAction>/mute` (new id, registered) | `Mute siren` |
| Smoke alarm confirm | one button | `<uuidAction>/confirm` (**new id, pending registration**) | `Confirm alarm` |
| Ventilation filter change | one button | `<uuidAction>/ack-filter-change` (new id, registered) | `Acknowledge filter change` |

The four bottom rows have **no legacy counterpart**, so their ids are new and
belong to the new-id table in `storage-layout.md` §3. The ids owner (WP-F.7)
registered three of them verbatim, following the existing `<uuidAction>/<key>`
convention: `/quit`, `/mute`, `/ack-filter-change`. A distinct `uuidAction` per
control keeps the smoke-alarm `/mute` apart from the frozen intercom mute
switch (`switch.md` §1). `/confirm` is this package's addition, which F.7's
registration left out on purpose ("register the id first" — WP-F.7 hand-off):
`/confirm` is **this file's claim on a new id** and the row that registers it is
`storage-layout.md` §3 "New ids": until that row exists B.15 must not ship a
confirm button on an unregistered id (`foundation.md` §1.1), and the ids owner
adds the row in that file, not here. The names follow the command word, not
the panel feature, so the string never shifts when the surrounding entity
moves.

## 2. Commands

* `Pushbutton`: a press sends `pulse` — "impulse on the output" [D] p. 110 (also
  `on` = keep it engaged, `off` = release; a button must never use those, because
  a retained output is a switch, not a press). A pushbutton's `details.type`
  decides its platform, not its verb: type **511** is a scene and belongs to
  `scene.md` §1 (never a button), type **71** is a virtual input shown as a
  button and behaves exactly like a push button (`pulse`), and a missing or
  other type is a plain push button [D §Pushbutton type table; aioloxone
  `controls/inputs.md` §Pushbutton].
* Virtual rocker: the documented verbs are `PulseUp` and `PulseDown`
  ("impulse on up/right / down/left output", since Config 8.0) [D] p. 134–135;
  `UpOn`/`UpOff`/`DownOn`/`DownOff` activate and deactivate a side and are the
  wrong verb for a press. [I] whether every firmware in the field has
  `PulseUp`/`PulseDown`, and whether the legacy `UpOn` press leaves the side
  engaged → `LC-R.5a-9`.
  * **Type-name caution**: the Structure File calls this block
    `UpDownLeftRight digital`; a control type string that real structure files
    carry for it has to be confirmed before the platform filters on it →
    `LC-R.5a-9`. If the filter never matches, no buttons are created — a silent
    feature loss, which is exactly why it needs a check.
* Intercom output: `pulse` [D] p. 81/83. An output is a pushbutton in the
  structure file; a press fires it once, exactly like the intercom's own key.
* Answer: `answer`, which stops the bell [D] p. 81/83.
* **Alarm acknowledge:** `quit` — "quits the alarm (acknowledges it)" [D
  §Alarm; aioloxone `controls/access-security.md` §Alarm commands, builder
  `alarm_ack_command`]. The alarm panel domain has no acknowledge action, so
  the capability is a button on the alarm's device (`alarm_control_panel.md`
  §2). Pressing it acknowledges an active alarm; it never arms or disarms
  anything, and the panel's state moves only when the Miniserver pushes it.
* **Smoke alarm:** `mute` silences the siren, `confirm` acknowledges the
  alarm [D §SmokeAlarm; aioloxone `controls/access-security.md` §SmokeAlarm
  commands]. Two buttons, both momentary, created only for a block whose
  `details.availableAlarms` advertises the capability (a static detail, read at
  creation — entity availability stays the shared connection signal); a mute
  never claims the alarm is over — the state streams say that. The test
  alarm (`startDrill`) and `servicemode/{n}` are **not entities** — out of
  1.0 scope; if ever added they are explicit actions, not dashboard buttons.
* **Ventilation filter change:** `ackFilterChange` clears the block's
  `controlInfo` message [D §Ventilation; aioloxone `controls/ventilation.md`
  §Commands, builder `command_ack_filter_change`]. The button exists to
  clear the message surfaced by `fan.md` §5; when no message is present the
  press is harmless but pointless, and the entity's availability follows the
  connection like every other entity (the button is not hidden per-state).
* A button sends its command, awaits the reply and reports a failure. It does not
  pretend to know a state.

## 3. Press echo

A pushbutton has an `active` state [D] p. 110: it is 1 while the input is
engaged. That is a *press echo*, not the button's state — a button entity has no
state.

* The last observed echo time may be exposed as a diagnostic attribute; the
  entity's own state stays the button domain's "no state".
* A press echo of a **rocker** does not exist (the block publishes no states at
  all [D] p. 134–135), so no press echo is tracked for it.
* The echo is read with the shared decoder: `1` is a press, `0` is not, and a
  non-numeric value is no information.

## 4. Attributes

`device_type` is the control's own type string: `Pushbutton` for a real
pushbutton and an intercom output, the rocker's registered wire type for a
rocker side (the string the type sweep of `LC-R.5a-9` / `LC-A.9-4` confirms).
`foundation.md` §9 lists the frozen `device_type` labels and the button
platform adds none to that list: no legacy button reported an invented label.
(The rocker-side buttons are frozen by their **ids** `/up`, `/down` —
`storage-layout.md` §3 — not by a label, and the acknowledge buttons did not
exist at all.) `state_uuid` when an echo stream exists. Intercom buttons carry the parent's device identity, not their own
device.

## 5. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Rocker press verbs and the structure-file type string | [I] | `LC-R.5a-9`, `F#18` |
| Intercom outputs: pulse behaviour on real hardware | [I] | `F#17` |

## 6. Improvements

* **A button is a momentary action.** No state, no `assumed_state`, no
  self-flipping "reset after 3 s" timer; the last press is a diagnostic
  attribute at most.
* **The impulse verb, not the latch verb.** `PulseUp` / `PulseDown` / `pulse`
  where documented; pressing something must never leave an output engaged.
* **Obsolete switch entities are cleaned up once, with a repair issue** naming
  the replacement button — the pattern `services-and-events.md` §5 applies to
  the deprecated auto-groups, and what the legacy domain did (repair key
  `intercom_switches_replaced`) when its intercom outputs became buttons.
