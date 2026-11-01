# text (WP-B.14)

One control: the virtual text input, used in Loxone configurations for a command
string, a device name, or a value the installer wants to type. Source: Structure File
v17 `TextInput` p. 132–133. Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `TextInput` | one text entity, main entity | `<uuidAction>` | — | enabled |

## 2. Value, commands, limits

| | Behaviour | Evidence |
|---|---|---|
| Read | the control's `text` state — "TextEvent with text" — which has its **own** state uuid | [D] p. 132 |
| Write | the new text as the command: `jdev/sps/io/<uuidAction>/<text>` | [D] p. 133, "Commands: `{text}`" |
| Length limit | `maxLength` from the control's details, capped at the platform's own maximum (255); absent detail → the platform maximum | [R] |

* The value is **not** published under the control's own address; the legacy comment
  that said it was is wrong, and an entity that listened on the control address never
  saw a value. The `text` state's uuid is the subscription; the control address is
  only the write target. A control without a `text` state uuid falls back to the
  control address and is reported in the log, because such a control is unexpected.
* A pushed value longer than the entity's own limit is **cut to the entity's limit**
  before it is set: Home Assistant refuses to build a `state` for an over-long value
  and the entity would go stale — a truncated value is honest and visible, a stale
  entity is not.
* The limit is only applied when the detail is a positive integer; `0`, a string, a
  boolean or a missing detail fall back to the platform maximum rather than producing
  an entity with a limit of zero (which Home Assistant rejects).

## 3. What gets escaped on the way out

The command is one path segment, so only the characters that break the path are
percent-encoded, in this order:

1. `%` → `%25` — first, so that a text already containing `%2F` cannot masquerade as
   an escape,
2. `/` → `%2F`,
3. `?` → `%3F`,
4. `#` → `%23`.

Everything else goes out unchanged, **including spaces and non-ASCII text** ("Küche
21°C"). This is deliberate [R]:

* The Structure File writes `{uriEncodedReason}` explicitly where it does want an
  encoded payload (the alarm's name-carrying commands, the wallbox profile names);
  `TextInput`'s command is plain `{text}` [D] p. 133.
* The legacy recipe in the project's own README sends a raw `SET(Ap;Fav;4)` through
  the raw websocket command action on real hardware, so `(`, `)`, `;` and `,` survive.
* A general percent-encoder would also encode spaces, brackets, semicolons, commas and
  every non-ASCII character, which is a larger payload than the control was configured
  to hold and is what the earlier version of this code did.

Whether the Miniserver wants the four escaped characters escaped at all is
`F#31` — the check is: type a text containing `/`, `?`, `#` and `%` and see what
the block reports back. Until then the escaping above is the safest guess: the four
characters cannot be sent raw without breaking the path, whatever the answer.

## 4. Mode

The platform's mode (`text` or `password`) is a fixed choice per entity: `text`. A
Loxone text input is a configuration value shown on the visualisation, not a secret;
nothing in the structure file marks one as sensitive. If a future control does carry a
secret, it belongs in an entry option, not in a text entity — and secrets never reach
the log, an event or diagnostics (`foundation.md` §10).

## 5. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| `text` state vs control address on hardware | [D] + confirm | `F#31` |
| Command encoding: are `%2F`-style escapes accepted, and is raw `Ä` accepted | [I] | `F#31` |
| Whether `maxLength` is present in current firmware details | [R] | `LC-R.5a-11` |

## 6. Improvements

* **Subscribe to the value stream.** The single most user-visible fix in this file:
  the legacy entity read the control address, so the value in Home Assistant stayed
  empty or stale while the Loxone visualisation showed the text.
* **Cut to the entity's own limit**, not to a constant: an entity configured with a
  limit of 20 does not accept a 40-character push.
* **Minimal escaping** instead of blanket URL-encoding, so a text that legitimately
  contains spaces or an umlaut arrives at the control as the same text the user typed.
* **No optimistic value**: the entity shows the text the Miniserver reported after the
  write, and a failed write is an error at the caller, not a value that was never set.
* **One entity per control, no duplicates**: the text entity is the only entity for a
  `TextInput`; a read-only text *state* on another control (an information-only text)
  is a sensor (`sensor.md`), not a second text entity.
