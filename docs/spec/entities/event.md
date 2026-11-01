# event (WP-B.16)

Event entities are how a Loxone system reports *something happened*: a doorbell press,
an NFC access, a pushbutton press, a new tracker line, a system notification, an alarm
going off. They replace the legacy "fire the whole message on the bus" behaviour and
the device-trigger wish. Sources: Structure File v17 `Intercom` p. 81–83,
`IntercomV2` p. 83–85, `NFC Code Touch` p. 90–93, `Pushbutton` p. 110, `Tracker`
p. 134, `globalStates` p. 11–14, `Alarm` p. 27–29. Shared rules: `foundation.md`.

## 1. Entity inventory

| Source | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `Intercom` / `IntercomV2` doorbell | event, device class doorbell, type `ring` | `<uuidAction>/bell` (frozen, takeover) | the intercom | enabled |
| `NfcCodeTouch` access | event, type per access kind | `<uuidAction>/access` | the keypad | enabled |
| `Pushbutton` press | event, device class button, type `press` | `<uuidAction>/press` | the button | **disabled** |
| `Tracker` new entry | event, one per new line | `<uuidAction>/entries` | the tracker control | **disabled** |
| `Alarm` level change | event, types `alarm` / `cleared` | `<uuidAction>/level` | the alarm | enabled |
| system notifications | event, on the hub device | `<serial>-loxone_notifications` | the Miniserver hub | enabled |

Event entities are **read-only signals**: no commands, no device triggers (Home
Assistant's direction for integrations), state is the timestamp of the last event.

## 2. Edges, not levels

An event fires on a transition, never on a level, and never on the first observation.

* **Baseline rule**: a start, a reconnect or a structure reload establishes the
  current values as the baseline and fires **nothing**. An automation that rings the
  house on every Home Assistant restart is worse than no event at all.
* **Doorbell**: `bell` is `0` = not ringing, `1` = ringing [D] p. 82/84. A `ring` is a
  `0 → 1` transition. `1 → 1` is not a new ring.
* **Pushbutton**: `active` is the button's state [D] p. 110; `press` is `0 → 1`. A
  `release` event type exists only if the edge model proves useful on hardware; the
  default is press only.
* **NFC access**: `historyDate` is a Unix timestamp in **milliseconds** of the newest
  history entry and is `0` when there is no history [D] p. 90. A *change* of that value
  is one access. `codeDate` changes when a **code is edited** [D] p. 90 and must never
  trigger an access event — the legacy implementation used `codeDate` as its trigger,
  so editing a code in the app produced a fake doorbell-style event.
* **Tracker**: the entry list is `|`-separated lines [D] p. 134; new lines are diffed
  against the previous value, oldest first, and one event is emitted per new line (not
  one per update). Re-sending the same list fires nothing.
* **Alarm**: level `0` → non-zero is `alarm`, back to `0` is `cleared` [D] p. 28.
* **Notifications**: the pushed message carries a uid, timestamp, type, title, message
  and a data object with a level and a uuid [D] p. 13–14; each push is one event.

## 3. NFC access detail — and what must never appear

The keypad's history entries are documented in detail [D] p. 91–92: each entry carries
a timestamp, the triggered output, a **type** `0`–`13`, an optional user name, an
optional description, and for external media an extra medium/authority pair.

* Granted and denied are read from the documented type, not guessed:
  * granted: `0` code, `1` code with name, `2` ambiguous code, `3` NFC tag, `4` named
    tag, `5` ambiguous tag, `6` via app, `10` allowed external;
  * denied: `7` denied code, `8` denied tag, `9` denied app attempt, `11` denied
    external, `12` keycode disabled, `13` nfc disabled;
  * output `-1` also means denied, and output `0` means the first factor of a
    two-factor access (a distinct event type, not "granted").
  The type list ends at 13 in the current document; an unknown type is reported as a
  generic access event with the number as an attribute, never dropped.
* The event's `user` attribute comes from the entry's user name; when the entry has
  none (types `1`, `2`, `4`, `5`) the entry's description — the *name* given to the
  code or tag — is the identifier. Nothing else is exposed.
* **Never exposed, anywhere**: the keypad's code and tag states (`lastcode`, `lasttag`,
  `lastid` and the raw `events` payload). They are credential material. They are not
  read into an attribute, not put in an event, not logged, not in diagnostics
  (`foundation.md` §10). The history command's answer is parsed for type, timestamp,
  user and description and the rest is discarded.
* The access event is derived from `historyDate` plus a `history` request [D] p. 91
  ("reload the history if this updates"). If the request is unavailable on a firmware
  generation, the entity degrades to one generic `access` event type with no user —
  still useful, never a guess.

## 4. Intercom extras

The doorbell is the intercom's only event, but two documented states make it better:

* `lastBellEvents` — pipe-separated `YYYYMMDDHHMMSS` timestamps of **unanswered** bell
  activity [D] p. 82, and `lastBellTimestamp` — the timestamp of the current ring
  [D] p. 82, since firmware 12.2.9.14. A new entry in that list is a per-press signal,
  which is what settles the "two quick presses, one event" worry (`LC-R.5a-1`): the
  ring *notification* comes from the `bell` edge, and the press list tells the owner
  how many presses happened while nobody answered.
* `answer` is the documented command that silences the bell [D] p. 82/85; it is an
  **action on the event entity's device** (see `services-and-events.md`), not a state.
* `deviceState` (unknown / ok / rebooting / initialising [D] p. 84) is an attribute on
  the intercom's entities: "the intercom is rebooting" explains a doorbell that did not
  fire.

## 5. Names, translations, categories

Event type names (`ring`, `press`, `access_granted`, …) are translation keys with
entries in every shipped language, and the icons live in `icons.json` — no hard-coded
English strings, no per-entity icon attributes (`foundation.md` §7). The pushbutton and
tracker events are disabled by default because they are chatty; the doorbell, the NFC
access, the alarm level and the notification events are enabled.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| One `ring` per press, and re-trigger behaviour | [I] | `LC-R.5a-1` |
| Intercom outputs, doorbell and mute | [O] | `F#17` |
| NFC `codeDate` format and the auth-event trigger | [O] partial | `F#21` |
| Tracker entries payload shape | [O] | `F#17` (tracker row) |
| Whether history-entry types `10`–`13` appear on the owner's firmware | [D] + confirm | `LC-R.5a-10` |
| Notification push payload on current firmware | [D] + confirm | `LC-R.5a-10` |

## 7. Improvements

* **The whole message is no longer an event payload.** The legacy integration fired the
  raw `{uuid: value}` map for every push on a single bus event, credential states
  included; the rewrite emits typed events on named entities and keeps credentials in
  the library (`services-and-events.md` §legacy for the compatibility shim).
* **Trigger on the right timestamp.** Access events follow the history timestamp
  instead of the code-change timestamp, so editing a code no longer looks like someone
  rang the doorbell.
* **Baseline on reconnect.** The legacy doorbell entity carried this rule; it is now in
  the shared entity base so every event entity — NFC, tracker, alarm, notification —
  gets it, instead of only the doorbell having it.
* **Denied access is visible.** A tag that was refused at the door is an event an owner
  can automate on ("notify me when the pool house code is denied"), where the legacy
  code reported every keypad change the same way.
* **Chatty entities off by default**, so a fresh install does not fill the log with
  pushbutton presses until the owner asks for them.
* **No device triggers.** Automations trigger on the event entity; the integration does
  not add a second, trigger-only surface.
