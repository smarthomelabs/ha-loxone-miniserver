# event (WP-B.16)

Event entities are how a Loxone system reports *something happened*: a doorbell
press, an NFC access, a pushbutton press, a new tracker line, a system
notification, an alarm going off. They replace the legacy "fire the whole
message on the bus" behaviour and the device-trigger wish. Sources: Structure
File v17 `Intercom` p. 81–83, `IntercomV2` p. 83–85, `NFC Code Touch` p.
90–93, `Pushbutton` p. 110, `Tracker` p. 134, `globalStates` p. 11–14, `Alarm`
p. 27–29. Library side: aioloxone `docs/spec/controls/access-security.md`
(`LIB access`: `nfc_access_events`, `NfcAccessEvent`, `NfcHistoryType`,
`tracker_entries`, `parse_notification` is in `controls/system.md`) and
`docs/contract.md` (`command()` → `CommandResult.value`), read at library
`main`. Shared rules: `foundation.md`.

## 1. Entity inventory

Every row's `event_types` is the entity's declared list; a fired event carries
exactly one of them as `event_type`. Names are translation keys
(`§5`); HA's own standard values are used where a device class has them.

| Source | Entity | Unique id | `event_types` | Device | Default |
|---|---|---|---|---|---|
| `Intercom` / `IntercomV2` doorbell | event, device class doorbell | `<uuidAction>/bell` (frozen, takeover) | `ring` | the intercom | enabled |
| `NfcCodeTouch` access | event | `<uuidAction>/access` | `access_granted`, `access_denied`, `access_first_factor`, `access` | the keypad | enabled |
| `Pushbutton` press | event, device class button | `<uuidAction>/press` | `press` (and `release` only if `§2` justifies it) | the button | **disabled** |
| `Tracker` new entry | event | `<uuidAction>/entries` | `entry` | the tracker control | **disabled** |
| `Alarm` level change | event | `<uuidAction>/level` | `alarm`, `cleared` | the alarm | enabled |
| system notifications | event, on the hub device | `<serial>-loxone_notifications` | `notification` | the Miniserver hub | enabled |

* The id spellings above are the frozen/new-id rows of
  `storage-layout.md` §3 — path separators included; a package may not
  register a second spelling. The doorbell keeps `<uuidAction>/bell`; there is
  no separate "doorbell picture" event id (the picture is the `image` entity,
  `image.md`).
* `ring` is what the owner reads on a doorbell; Home Assistant's standard
  doorbell event type is `press`. Owner item (default: keep `ring`): the entity
  declares its own list, so a UI trigger picker offers `ring` and works; the
  argument for `press` is only that a generic doorbell card may look for the
  standard value. Nothing else in this file changes either way.
* Event entities are **read-only signals**: no commands, no device triggers
  (Home Assistant's direction for integrations), state is the timestamp of the
  last event.

## 2. Edges, not levels

An event fires on a transition, never on a level, and never on the first
observation.

* **Baseline rule**: a start, a reconnect or a structure reload establishes the
  current values as the baseline and fires **nothing**. An automation that rings
  the house on every Home Assistant restart is worse than no event at all.
* **Doorbell**: `bell` is `0` = not ringing, `1` = ringing [D] p. 82/84; the
  library's predicate treats a value ≥ 0.5 as ringing [I, library `LC-A.10-6`].
  A `ring` is a `0 → 1` transition. `1 → 1` is not a new ring.
* **Pushbutton**: `active` is the button's state [D] p. 110; `press` is
  `0 → 1`. A `release` event type exists only if the edge model proves useful on
  hardware; the default is press only.
* **NFC access**: `historyDate` is a Unix timestamp in **milliseconds** of the
  newest history entry and is `0` when there is no history [D] p. 90. A *change*
  of that value is the trigger to look at the history; it is not itself the
  event (`§3`). `codeDate` changes when a **code is edited** [D] p. 90 and must
  never trigger an access event — the previous implementation used `codeDate`
  as its trigger, so editing a code in the app produced a fake doorbell-style
  event (`sensor.md` §6, `storage-layout.md` §3).
* **Tracker**: the entry list is one text value whose entries are separated by
  `|`, with `\x14` marking a newline *inside* an entry — the documented form and
  the library's parse [D] p. 134 (`LIB access`). New entries are diffed against
  the previous list, oldest first, and one `entry` event is emitted per new
  entry (not one per update). Re-sending the same list fires nothing. An
  unreadable payload is *no information* (the previous list is kept); an empty
  payload is the empty list [D]. [I] the payload spelling on current firmware →
  `F#17` (**the tracker row** — `LIVE-CHECKS.md` carries a second, unrelated
  `F#17` for the intercom; cite the subject with the number; the duplication is
  reported to the owner) and library `LC-A.10-5`.
* **Alarm**: level `0` → non-zero is `alarm`, back to `0` is `cleared` [D] p. 28.
  The six documented level ids (1 silent, 2 acoustic, 3 optical, 4 internal,
  5 external, 6 remote [D] p. 28) are the event's `level` attribute, not six
  event types: the level is a value of one happening, and an automation picks
  the *kind* from a closed list it can read at a glance.
* **Notifications**: the pushed message carries a uid, timestamp, type, title,
  message and a data object with a level (1 Info, 2 Error, 3 SystemError) and an
  optional control uuid [D] p. 13–14 (`LIB system` `parse_notification`); each
  push with a new uid is one `notification` event. A payload that is plain text
  instead of the object, or an object without a string uid, is *no
  notification*: the sensor (`sensor.md` §7) still shows the text, the event
  does not fire [D + O].

## 3. NFC access detail — and what must never appear

The keypad's history entries are documented in detail [D] p. 91–92: each entry
carries a timestamp (Unix **seconds**), the triggered output, a **type** `0`–`13`,
an optional user name, an optional description, and for external media an extra
medium/authority pair. The library parses them with `nfc_access_events` into
`NfcAccessEvent(user, output, type, ts)` [contract] and this file uses that
record, nothing else.

* **Fetching: one request per change.** When `historyDate` changes, exactly one
  `history` request goes to the control (the library's `history_command()`),
  through the session's `command()` operation, and the entries are read from
  the reply's `CommandResult.value` — there is no unsolicited history push and
  no message-level subscription to fall back on [contract] (`aioloxone`
  `docs/contract.md`). A newer change while a request is in flight supersedes
  it. The reply is parsed, diffed against what was already seen, and the rest is
  discarded. At connect the value is only a baseline: no request is needed to
  know the current newest access, so nothing is fetched and nothing fires.
* **New entries, not "something changed"**: an entry is new when its
  `(ts, output, type, user)` triple was not in the previous set. One event per
  new entry, oldest first — two accesses in one push are two events.
* **Granted and denied come from the documented type**, through the library's
  `NfcHistoryType` members and the parsed record's `NfcAccessEvent.allowed`
  property (aioloxone `controls/access-security.md` §NfcCodeTouch, decoder
  `nfc_access_events`), not from a guess and not from a deny-list the
  integration keeps of its own [D] p. 91–92:
  * `access_granted`: `code` (0), `code_named` (1), `code_ambiguous` (2),
    `nfc` (3), `nfc_named` (4), `nfc_ambiguous` (5), `app` (6),
    `allowed_external` (10);
  * `access_denied`: `denied_code` (7), `denied_nfc` (8), `denied_app` (9),
    `denied_external` (11), `code_disabled` (12), `nfc_disabled` (13), **and**
    any entry whose output is `-1` (the documented "not routed to an output =
    denied" reading [D] p. 91);
  * `access_first_factor`: output `0` — the first factor of a two-factor access
    [D] p. 91, a distinct event, not a granted access;
  * `access`: an entry whose `type` id is outside the documented list. The
    library keeps `type=None` for those rather than guessing, and its
    `allowed` property is `False` — so an unknown type is **never** reported as
    granted, which is the safety half of the library's rule ("an unknown type
    code counts as denied (never assume permission)", `LIB access`).
  * **A deliberate difference, stated rather than hidden:** the library answers
    the *permission* question ("was this not granted"), this platform answers
    "which event do we fire", and firing `access_denied` for a code nobody has
    documented would report an undocumented id as a documented denial — a
    specific claim the evidence does not support. So an unknown type fires the
    neutral `access` type, never `access_granted`. The parsed record carries no
    raw numeric id (`NfcAccessEvent` has `user`, `output`, `type`, `ts`), so the
    event cannot name the unknown id either; asking the library to carry it is a
    library request, not an entity rule. [D] the type list, [I] which ids a given
    firmware emits → `LC-R.5a-10`.
* With `show_nfc_user_names` off, omit `user` on new and restored events.
  Keep the event type, timestamp and history deduplication rules unchanged.
  With names on, Recorder can store the name with each access.
* **The user comes from the history entry**: the event's `user` attribute is
  `NfcAccessEvent.user` — the name attached to *that* code or tag by the
  installer. `lastuser` (whose main sensor is the reader's) is **not** a
  substitute: it names whoever acted last, which after a two-access push is not
  necessarily whoever this event is about. When the entry has no user, the
  attribute is simply absent — an absent user is honest, a wrong name is not.
  If the `history` request fails or the firmware does not answer it, the entity
  degrades to one generic `access` event type with no user: still a signal that
  someone authenticated, never a guess about who or how.
* **No `description`, anywhere, ever.** The library drops the entry's
  `description` from the parsed record on purpose: Loxone lets an installer name
  a code or an action after the code itself, so the description can echo a
  credential (`LIB access`, PS-27). This platform therefore exposes no
  `description` attribute, no fallback identifier built from it, and no log line
  containing it. The earlier rule "when the entry has no user, use its
  description as the identifier" is retired: an absent user beats a possible
  code on the event bus.
* **Never exposed, anywhere**: the keypad's code and tag states (`lastcode`,
  `lasttag`, `lastid`) and the raw `events` payload. They are credential
  material, they never leave the library [contract], and they are not read into
  an attribute, not put in an event, not logged, not in diagnostics
  (`foundation.md` §10).

## 4. Intercom extras

The doorbell is the intercom's only event, but two documented states make it
better:

* `lastBellEvents` — pipe-separated `YYYYMMDDHHMMSS` timestamps of **unanswered**
  bell activity [D] p. 82 (the library's `parse_last_bell_events` keeps the raw
  order; "oldest first" rests on the document's example alone [I, library
  `LC-A.10-6`]), and `lastBellTimestamp` — the timestamp of the current ring
  [D] p. 82, since firmware 12.2.9.14. A new entry in that list is a per-press
  signal, which is what settles the "two quick presses, one event" worry
  (`LC-R.5a-1`): the ring *event* comes from the `bell` edge, and the press list
  tells the owner how many presses happened while nobody answered. Those stamps
  carry no time zone and are **not** converted here (`image.md` §2 owns the one
  interpretation rule for them).
* `answer` is the documented command that silences the bell [D] p. 82/85; it is
  a **button** on the event entity's device (`button.md`, id
  `<uuidAction>/answer`), not a state and not an action on the event entity.
* `deviceState` on an `IntercomV2` is a **code table**: 0 unknown, 1 ok,
  2 rebooting, 3 initialising [D] p. 84 (library `IntercomDeviceState`; unknown
  codes → `unknown`, never a guess). It is an attribute on the intercom's
  entities: "the intercom is rebooting" explains a doorbell that did not fire.
  This is a *different* encoding from the NFC reader's `deviceState`, which is a
  bitmap (`sensor.md` §6) — one name, two controls, no shared decoder.

## 5. Names, translations, categories

Event type names (`ring`, `press`, `access_granted`, `access_denied`,
`access_first_factor`, `access`, `entry`, `alarm`, `cleared`, `notification`)
are translation keys with entries in every shipped language, and the icons live
in `icons.json` — no hard-coded English strings, no per-entity icon attributes
(`foundation.md` §2). The pushbutton and tracker events are disabled by default
because they are chatty; the doorbell, the NFC access, the alarm level and the
notification events are enabled. Event *entities* are named through
`translation_key` too (`Doorbell`, `Access`, `Press`, `Entries`, `Alarm`,
`Notifications`), except where the entity is the main entity of its device.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| One `ring` per press, and re-trigger behaviour | [I] | `LC-R.5a-1` |
| Intercom outputs, doorbell and mute | [I]/[X] | `F#17` (**the intercom row**, open) |
| NFC `codeDate`/`historyDate` raw wire spelling and what marks one authentication | [I] | `F#21` (open, date half) + library `LC-A.10-4` |
| Tracker entries payload shape | [I] | `F#17` (**the tracker row**, open) + library `LC-A.10-5` |
| Whether history-entry types `10`–`13` appear on the owner's firmware, and what unknown ids a newer firmware emits | [D] + confirm | `LC-R.5a-10` |
| Notification push payload on current firmware (the plain-text variant is recorded [O]) | [D] + confirm | `LC-R.5a-10` |
| Bell-stamp ordering and the ringing threshold | [I] | library `LC-A.10-6` |

## 7. Improvements

* **The whole message is no longer an event payload.** The previous
  implementation fired the raw `{uuid: value}` map for every push on a single
  bus event, credential states included; the rewrite emits typed events on
  named entities and keeps credentials in the library
  (`services-and-events.md` for the compatibility shim).
* **Every entity declares its types.** `event_types` is a closed, enumerated,
  translated list per entity (§1), so the automation UI shows what can
  actually arrive instead of an empty picker.
* **Trigger on the right timestamp, and read the answer.** Access events follow
  the history timestamp *plus one history request*, so editing a code no longer
  looks like someone rang the doorbell and the event can say who and how.
* **Baseline on reconnect.** The previous doorbell entity carried this rule; it
  is now in the shared entity base so every event entity — NFC, tracker, alarm,
  notification — gets it, instead of only the doorbell having it.
* **Denied access is visible.** A tag that was refused at the door is an event
  an owner can automate on, and an unknown type is never reported as a granted
  access.
* **No credential echo.** No `description`, no `lastcode`, no `lasttag`, no
  `lastid`, no raw `events` — not as an attribute, not as a fallback identifier,
  not in a debug line.
* **Chatty entities off by default**, so a fresh install does not fill the log
  with pushbutton presses until the owner asks for them.
* **No device triggers.** Automations trigger on the event entity; the
  integration does not add a second, trigger-only surface.
