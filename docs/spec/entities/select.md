# select (WP-B.17)

Three unrelated controls want a dropdown: a radio-button block (pick one of up to
sixteen outputs), a lighting controller's sun-automation mode, and a scene light's
scene list. An intercom's "play answer text" is **not** a fourth (§1.1). Sources: Structure File v17 `Radio` p. 112–113, `Jalousie` p. 87–90,
`LightsceneRGB` p. 99. Shared identity, naming and lock rules: `foundation.md`.

## 1. Entity inventory

| Control / feature | Entity | Unique id | Category | Default |
|---|---|---|---|---|
| `Radio` | one select, main entity | `<uuidAction>` | — | enabled |
| Jalousie sun automation | one select, name "Sun automation" | `<uuidAction>/sun-auto` (frozen, takeover) | config | enabled |
| `LightsceneRGB` with a non-empty scene list | one select, name "Scene" | `<uuidAction>/scene` (frozen, takeover) | config | enabled |

The sun-automation select is a **config-category** entity next to the cover in
`cover.md`; it exists because automations and cards need to *read* the mode, which a
cover service cannot do. The scene select sits on the same device as the light in
`light.md` §5; it is not the `scene` platform's entity (see `scene.md` §1).

### 1.1 Explicitly out: the IntercomV2 "play answer" select

`playTts/{idx}` plays one of the intercom's configured answer texts
(the library builder `IntercomV2.play_answer_command(index)`) [D `IntercomV2`
p. 83; aioloxone `controls/intercom.md` §Commands], but the
control reports **no state** naming which answer played or is playing. A
select must show a current option, and the only option list this control
could offer would therefore display whatever the user last asked for — the
optimistic lie this file bans for the sun-automation select (§3). Excluded
from 1.0: no entity, no id. If the capability is ever wanted it is an
explicit per-answer action (the action packages' territory), not a dropdown;
B.17 must not build the select.

## 2. Radio block

**Options** come from the block's output list [D] p. 112: a set of output names keyed
by their output ID, IDs `1`–`16`, **with gaps allowed** (`1,2,5,8` is valid).

* Options are ordered by numeric ID ascending, not by the order of the keys in the
  structure file.
* If the block carries an `allOff` detail with a non-empty name, that name is the
  **first** option [D]: "the name shown when no output is selected". An empty `allOff`
  string means "selecting none is not an option" [D], so no such entry is offered
  (no fallback label is invented — the library's option builder `radio_options`
  applies the same rule, aioloxone `controls/inputs.md` §Radio).
* Home Assistant requires option labels to be unique; Loxone does not. Duplicate names
  get a numeric suffix (`Stand 1`, then `Stand 1 (2)`) — the suffix is a display
  detail, the command still carries the original ID.
* An option list that ends up empty is not an entity: the block is skipped with one
  log line, never a select with zero options (Home Assistant rejects it).

**Current option**: the `activeOutput` state carries the active output's ID; `0` means
nothing is selected, which reads as the "all off" option when that option exists and
as **`unknown`** when it does not [D] p. 112. It is not read as "the first option".

**Commands** [D] p. 112–113:

| Chosen option | Command |
|---|---|
| A named output with ID *n* | `<n>` (the bare ID, `1` for the first output) |
| "all off" | `reset` |

`0` is not sendable: "0 cannot be selected directly, only via `reset`" [D]. The
documented `next` and `prev` commands (firmware 13.3.1.10 and newer) are **not**
exposed here — a dropdown selects, and nothing in the product asks for a "next
station" button. If one is ever wanted it belongs to `button.md`.

State is read back: after `select_option` the entity keeps the last reported
`activeOutput` until the Miniserver pushes it. A block whose `locked` state is set
refuses the command with the shared lock error (`foundation.md` §5) rather than
silently doing nothing.

## 3. Sun automation (Jalousie)

| Option (translation key → shown text) | Command | Reported as |
|---|---|---|
| `off` → "Off" | `NoAuto` | `JalousieAutoMode.OFF` |
| `auto` → "Auto" | `auto` | `JalousieAutoMode.AUTO` |
| `shade` → "Shade" | `shade` | one-shot action — never the current option |

[D] for all three command words (`Jalousie` p. 87–90). Writes go through the
library's single automation-command builder `jalousie_auto_command(mode)`
(aioloxone `controls/shading.md`), shared with the cover's two actions
(§"the same helper" below) so the two entry points cannot drift.

* **State source: the control's `autoActive` state** — the sun-automation
  marker, read through `Jalousie.auto_state_uuid` and decoded by the library's
  `jalousie_auto_mode(raw)` into `JalousieAutoMode` (aioloxone
  `controls/shading.md` §Jalousie, automation row: "the sun-automation *state*
  is `autoActive`, decoded through the auto-mode view"). The option shown
  therefore follows `autoActive`, decoded *off / auto*; the one-shot shade has
  no distinct reported state and is **never** returned as one [D §Jalousie
  3728-3737 + S].
* **The control's `mode` state is never read.** The library does not decode it
  ("ConfigMode, not documented"; the older off/auto reading of it "is fiction
  and must not return" — aioloxone `controls/shading.md` §Jalousie, `mode`
  row), so this platform has no reason to name it: no subscription, no
  attribute, no fallback when `autoActive` is missing. A control whose
  `states` map has no automation marker yields no select at all
  (`Jalousie.auto_state_uuid` is `None`), and the integration does not invent a
  state name to fill the gap.
* There is no second automation flag to keep apart: the automation-**run**
  value *is* `autoActive`, and `cover.md` §6 exposes that one value as
  `is_sun_automation_enabled` on the cover — the same state behind the same
  helper, not a second stream (older wording that called `autoActive` a
  separate run flag beside a `mode` marker described the fiction reading).
* The option list is exactly those three, in that order. `Shade` is a one-shot
  move to the Loxone-computed shade position [D]. **No optimistic option:**
  the current option follows *only* reported `off`/`auto` values — after
  choosing `Shade` the entity keeps showing whatever the control reports
  (normally `Auto`), never `Shade`; a dropdown that shows the action it was
  last asked for is a lie about a latched state. `Shade` is an action rendered
  as an option only because the select domain has no action vocabulary. What
  the control pushes around a `shade` move (nothing, the same value, or a
  transient) decides only whether the UI looks stuck → `LC-R.5a-13`.
* **Translated option keys.** Options carry lowercase internal keys
  (`off`/`auto`/`shade`) and the visible text is the translation of the key
  (`translation_key`, `strings.json`) — no hard-coded English words in code
  (`foundation.md` §2). `NoAuto` is a wire word and must never be shown to a
  user. **User-visible change, recorded for the automation scanner (C.5):**
  installed automations may call `select_option` with the legacy English
  option texts; those calls must be flagged, not silently broken.
* The cover platform's services for the same three actions are in `cover.md`
  §4; the select is the stateful half, and both go through
  `jalousie_auto_command` so they cannot drift apart.

## 4. Scene light scene list

A `LightsceneRGB` block lists its scenes in its details and reports the active one on
a dedicated scene state. Options are the scene names in the order the block lists
them; the current option is the name whose entry matches the reported active scene
(`light.md` §5 for the same block's light entity).

* Choosing an option sends the scene identifier the block documents for that scene
  (`light.md` §5: the bare `/{sceneNumber}`); the guess "send the scene *name*" is
  dead — a name with a space or a `/` in it is not a path segment, and nothing
  documents it.
* An unknown option raises the shared "not a scene of …" error; it never sends.
* Colour authority, scene numbering and whether the write is honoured at all:
  `LC-R.5a-6` / `F#22`. Until that runs, the entity is **read-only** (options shown,
  selection refused with a clear message) — an entity whose buttons do nothing is
  worse than one that says it cannot write yet.

## 5. Attributes

`foundation.md` §8 is the whole answer for this platform too: it names the
**complete shared set** — the five identity attributes plus §5's three lock
attributes — and no platform may drop a member of it for its own domain, so
this file lists no subset and quotes no count. Beyond that set this platform
adds nothing.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| `activeOutput` ID → option mapping and `reset` on hardware | [D] + confirm | `F#28` (control locks) covers the locked case; option mapping is [D] |
| What `autoActive` reports around a `shade` action (nothing, the same value, a transient) | [I] | `LC-R.5a-13` |
| LightsceneRGB scene numbering, write path, colour authority | [I] | `LC-R.5a-6`, `F#22` |
| Whether a scene list can hold duplicate names (dedupe suffix) | [I] | `LC-R.5a-11` |

## 7. Improvements

* **Gaps and duplicates handled explicitly.** The option list is built from the ID
  keys, so a block wired `1,2,5,8` shows four options and not five with a hole, and
  duplicated output names cannot make the entity fail to be created.
* **"All off" only when it exists.** A block that cannot select nothing does not get
  a fake option that would send a command the block rejects.
* **No optimistic current option.** The dropdown shows what the Miniserver reported,
  never what was last asked for; the command's reply is awaited and a failure is a
  translated error at the caller (`Code 200` proves nothing).
* **Lock respected at the entity**, not swallowed by the transport.
* **Names and icons from translations**, not a hard-coded `mdi:weather-sunny` and
  English "Sun auto"/"Scene" strings: `translation_key` on each sub-entity, icon in
  `icons.json`.
* **Config category for both sub-entity selects**, so a Jalousie's device page leads
  with the cover and a scene light's page leads with the light.
