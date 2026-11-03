# text (WP-B.19)

One control: the virtual text input, used in Loxone configurations for a command
string, a device name, or a value the installer wants to type. Source: Structure File
v17 `TextInput` p. 132–133. Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `TextInput` | one text entity, main entity | `<uuidAction>` | — | enabled |

A `TextInput` produces **exactly one** entity: the text entity. It is not
duplicated as a read-only text sensor — the text entity's own state *is* the
value, and the same text twice on one device is the duplication this
specification forbids (`number.md` §1 says the same for numbers).
`sensor.md` carries text sensors for controls that have no writable entity of
their own (`InfoOnlyText`, `TextState`); if a row there ever mentions a
TextInput sensor, this file is the rule it must defer to (hand-off recorded
for the sensor-platform owner).

## 2. Value, commands, limits

| | Behaviour | Evidence |
|---|---|---|
| Read | the control's `text` state — "TextEvent with text" — which has its **own** state uuid | [D] p. 132 |
| Write | the new text as the command: `jdev/sps/io/<uuidAction>/<text>` | [D] p. 133, "Commands: `{text}`" |
| Length limit | `max_length` from the control's details, capped at the platform's own maximum (255); a structure file spelling the detail `maxLength` is accepted as the alias; absent or invalid detail → the platform maximum | [O] observed on real blocks (not listed in the v17 section; aioloxone `controls/inputs.md` §TextInput) |

* The value is **not** published under the control's own address: the `text`
  state's uuid is the subscription, and the control address is only the write
  target. An entity that listened on the control address never saw a value — the
  previously installed integration did exactly that, and its text stayed empty.
  A control without a `text` state uuid falls back to the control address and is
  reported in the log, because such a control is unexpected.
* A pushed value longer than the entity's own limit is **cut to the entity's limit**
  before it is set: Home Assistant refuses to build a `state` for an over-long value
  and the entity would go stale — a truncated value is honest and visible, a stale
  entity is not.
* The limit is only applied when the detail is a positive integer; `0`, a string, a
  boolean or a missing detail fall back to the platform maximum rather than producing
  an entity with a limit of zero (which Home Assistant rejects).

## 3. What gets escaped on the way out — the library's job, not the entity's

**The entity passes the text through and never escapes anything itself.** The
value goes to the library's text builder (`text_input_command(value)` for the
family, `command_set_text(text)` on the typed control), and that builder's
output is the **final** action segment: the transport inserts it verbatim
(aioloxone `controls/inputs.md` §TextInput, `docs/spec/controls/README.md`
§Command construction). An entity-side encoder would escape twice, and a `/` in
a name would arrive as `%252F`.

What the builder does, so this file can say what reaches the wire: it escapes
exactly `%` → `%25`, `/` → `%2F`, `?` → `%3F`, `#` → `%23`, with `%` **first** so
an existing escape sequence cannot masquerade as one, and sends everything else
raw — spaces, parentheses, semicolons, non-ASCII text (`SET(Ap;Fav;4)` and
`Küche 21°C` both leave unchanged) [I — library **`LC-A.9-5`**, vectors
`ctl-in-008`]. That set is deliberate:

* Where the Structure File wants an encoded payload it says so inside the
  command template — `{uriEncodedReason}` on the alarm's name-carrying commands
  and the wallbox profile names; the `TextInput` command is a plain `{text}`
  [D] p. 133.
* Values like `SET(Ap;Fav;4)` are pushed through the raw-command path on live
  hardware — one of `F#31`'s test values — so the punctuation survives untouched
  in practice.
* Blanket URI encoding is the *other* reading, and the library applies it on
  purpose in one place only: the audio `tts` builder, for the opposite reason
  (aioloxone `controls/audio.md` §Commands vs `controls/inputs.md` §TextInput).
  Two escapers, two checks, one rule for each — this platform is not the place
  to reconcile them.
* Nothing truncates the text library-side; a display-length cap is a
  presentation choice, and this platform's own cap is the entity limit (§2).

Whether even those four characters need escaping is the open half of `F#31`
(the entity-side question) and `LC-A.9-5` (the library-side escape set): the
owner types a text containing `/`, `?`, `#` and `%` and reads back what the
block holds. Escaping stays until those answers land — sent raw, those
characters break the path with certainty; escaped, the worst case is a literal
`%2F`. Whichever way they come back, the flip is one library helper and no
entity code changes.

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
| Command encoding: are `%2F`-style escapes accepted, and is raw `Ä` accepted (entity side `F#31`; the escape set itself is library `LC-A.9-5`) | [I] | `F#31`, `LC-A.9-5` |
| Which spelling real files carry: `max_length` (library field observation) vs `maxLength` | [O] + sweep | `LC-R.5a-11` |

## 6. Improvements

* **Subscribe to the value stream.** The single most user-visible fix in this file:
  reading the control address instead of the `text` state's uuid leaves the value in
  Home Assistant empty or stale while the Loxone visualisation shows the text.
* **Cut to the entity's own limit**, not to a constant: an entity configured with a
  limit of 20 does not accept a 40-character push.
* **The escape rule lives in one library helper**, not in the entity: the text goes
  out raw from this side, so a text that legitimately contains spaces or an umlaut
  arrives at the control as the same text the user typed, and no second pass can
  double-escape it.
* **No optimistic value**: the entity shows the text the Miniserver reported after the
  write, and a failed write is an error at the caller, not a value that was never set.
* **One entity per control, no duplicates** (§1): the text entity is the only entity
  for a `TextInput`; a read-only text *state* on another control (an information-only
  text) is a sensor (`sensor.md`), never a second text entity, and a TextInput never
  gets a shadow sensor either.
