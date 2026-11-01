# button (WP-B.15)

Momentary actions: pushbuttons (`Pushbutton`), the two sides of a virtual rocker
(`UpDownLeftRight digital`), intercom outputs, and the intercom "answer" action.
Sources: Structure File v17 `Pushbutton` p. 110, `UpDownLeftRight digital`
p. 134–135, `Intercom` p. 81, `IntercomV2` p. 83. Live check `F#18`.

## 1. Entity inventory

| Control / feature | Entities | Unique id | Name |
|---|---|---|---|
| `Pushbutton` | one button | `<uuidAction>` | the control name (main entity) |
| Virtual rocker (`UpDownLeftRight digital`) | two buttons | `<uuidAction>/up`, `<uuidAction>/down` | `Up`, `Down` |
| Intercom output (a sub-control typed `Pushbutton`) | one button per output | the output's own `<uuidAction>` | the output's own name, on the **intercom's** device |
| Intercom answer | one button | `<uuidAction>/answer` | `Answer` |

## 2. Commands

* `Pushbutton`: a press sends `pulse` — "impulse on the output" [D] p. 110 (also
  `on` = keep it engaged, `off` = release; a button must never use those, because
  a retained output is a switch, not a press).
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

`device_type` (`Pushbutton` for both a real pushbutton and an intercom output,
`UpDownDigital` for a rocker side — frozen label, see `foundation.md` §9),
`state_uuid` when an echo stream exists. Intercom buttons carry the parent's
device identity, not their own device.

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
