# lock (WP-B.24)

**Decision: no `lock` entity.** This file records why, what replaces it, and what would
change the answer. Sources: Structure File v17 "Locking and Unlocking Controls"
p. 16–17, `Intercom` p. 81–83, `Pushbutton` p. 110. The previously installed
integration had no lock platform, so nothing here is a takeover concern.

## 1. The two things that look like a lock

| Loxone thing | What it is | What it is not |
|---|---|---|
| the control lock (`lockcontrol`, `unlockcontrol`, `jLocked`) | an administration switch: "Controls that are locked can't be controlled via API or logic inputs" [D] p. 16 | a door lock; it does not lock or open anything physical |
| a door opener (an intercom's output, a gate's unlock input) | a momentary output that releases a strike for a moment | a lock with a state you can read back |

## 2. Why neither becomes a `lock` entity

* **The control lock is admin-only and means something else.** Both commands are
  "Only available for admins!" [D] p. 17, and the lock states are `0` not locked,
  `1` locked by the visualisation, `2` locked by logic [D] p. 16–17 — i.e. *who is
  allowed to operate the control*. Rendering that as a padlock card on a living-room
  device invites an owner to "unlock the door" and instead silently disables API
  control of a blind. Home Assistant's lock domain means "secured against entry", with
  open/close/lock/unlock semantics and a code prompt; a control lock has none of that.
* **A door opener has no state.** The intercom's documented command is `answer` (which
  deactivates the bell [D] p. 82) and its outputs are pushbuttons [D] p. 83/85; the
  gate's documented inputs are momentary. A `lock` entity must report locked/unlocked;
  a strike that springs back reports nothing. An entity that shows "unlocked" five
  seconds after every press, because that is the last thing we asked for, is a lie
  about a door.
* **A lock entity that cannot be trusted is a safety problem** in a way a blind entity
  is not: the owner reads it as "the house is secured".

## 3. What is delivered instead

| Need | Where it lives |
|---|---|
| "is this control locked, and why?" | the read-only lock diagnostic on the control's entities: `locked` plus the reason text from the documented `jLocked` JSON (`locked` 0/1/2 and `reason`) [D] p. 16–17 — see `foundation.md` §5 |
| "open the door / ring-back release" | a **button** on the device (`button.md`): a momentary press is exactly what a button means |
| "the gate is closed and locked" | the cover entity's open/closed state, plus the gate's own safety inputs as **cover attributes** `prevent_open` / `prevent_close` (`cover.md` §6) — `binary_sensor.md` builds no gate-safety sensors and none may be announced here |
| "let me lock a control from Home Assistant" | a possible later **admin-only action** (`loxone_miniserver.lock_control`, with the reason as a parameter, registered with admin privileges); not part of this specification, and it must never be an entity |
| "mute the intercom" | a switch (`switch.md`), which is what the documented `mute/{0,1}` command is |

`lock.py` therefore stays a stub: an empty schema table and a comment pointing here, so
the platform exists but contributes no entities, and a future reader finds the reasoning
instead of re-litigating it.

## 4. What would change the answer

* A control that documents a **reported** locked/unlocked state for a physical lock —
  e.g. a key switch whose state says "locked" and stays there — becomes a real lock
  entity on that control, with `lock`/`unlock` commands from its own documented command
  list. Nothing in the current Structure File describes such a control.
* If the owner's installation has a block that behaves like that, it is a live-check
  question first (`LC-R.5a-10` is the catch-all for classification questions), and then
  a registry entry — not a change to this decision.

## 5. Improvements

* **No padlock card that means something else**, and no admin-only call hidden behind a
  dashboard button an owner can press by accident.
* **The lock reason is visible** where it belongs (a diagnostic on the affected control)
  instead of being swallowed: a locked blind that "does nothing" is one of the most
  confusing failures in this system, and the Miniserver does say why.
* **Momentary stays momentary.** A door strike is a button on purpose; the previously
  installed integration had already migrated away from switch-shaped door openers, and a
  lock-shaped one would have been the same mistake with a different icon.
