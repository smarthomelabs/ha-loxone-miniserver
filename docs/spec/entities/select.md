# select (WP-B.17)

Three unrelated controls want a dropdown: a radio-button block (pick one of up to
sixteen outputs), a lighting controller's sun-automation mode, and a scene light's
scene list. Sources: Structure File v17 `Radio` p. 112–113, `Jalousie` p. 87–90,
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
`light.md`; it is not the `scene` platform's entity (see `scene.md` §2).

## 2. Radio block

**Options** come from the block's output list [D] p. 112: a set of output names keyed
by their output ID, IDs `1`–`16`, **with gaps allowed** (`1,2,5,8` is valid).

* Options are ordered by numeric ID ascending, not by the order of the keys in the
  structure file.
* If the block carries an `allOff` detail with a non-empty name, that name is the
  **first** option [D]: "the name shown when no output is selected". An empty `allOff`
  string means "selecting none is not an option" [D], so no such entry is offered.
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

| Option | Command | Reported as |
|---|---|---|
| `Off` | `NoAuto` | automation state falsy |
| `Auto` | `auto` | automation state truthy |
| `Shade` | `shade` | one-shot action, no distinct state |

[D] for all three command words (`Jalousie` p. 87–90). The automation state is the
control's `autoState` stream.

* The option list is exactly those three, in that order. `Shade` is a one-shot move to
  the Loxone-computed shade position [D], so after choosing it the entity keeps
  showing `Shade` only until the next automation-state push, which reports `Off` or
  `Auto` again — that is honest, and the alternative (pinning `Shade`) is a lie about a
  latched state. Which value the control leaves its automation state at after `shade`
  is `LC-R.5a-13`.
* Options are the plain words above; the command word for "off" is `NoAuto`, which is
  not a Home Assistant word and must never be shown to a user.
* The cover platform's services for the same three actions are in `cover.md` §5; the
  select is the stateful half, and both must go through one shared command helper so
  they cannot drift apart.

## 4. Scene light scene list

A `LightsceneRGB` block lists its scenes in its details and reports the active one on
a dedicated scene state. Options are the scene names in the order the block lists
them; the current option is the name whose entry matches the reported active scene
(`light.md` §4 for the same block's light entity).

* Choosing an option sends the scene identifier the block documents for that scene
  (`light.md` §4: `/<sceneNumber>`); the guess "send the scene *name*" is dead — a
  name with a space or a `/` in it is not a path segment, and nothing documents it.
* An unknown option raises the shared "not a scene of …" error; it never sends.
* Colour authority, scene numbering and whether the write is honoured at all:
  `LC-R.5a-6` / `F#22`. Until that runs, the entity is **read-only** (options shown,
  selection refused with a clear message) — an entity whose buttons do nothing is
  worse than one that says it cannot write yet.

## 5. Attributes

None beyond the shared set (`foundation.md` §8). The legacy `state_uuid`,
`device_type` and `platform` attributes are not reproduced for a select: the
`device_type` label the takeover must keep is documented in `foundation.md` §9 and
only for the domains that carry devices.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| `activeOutput` ID → option mapping and `reset` on hardware | [D] + confirm | `F#28` (control locks) covers the locked case; option mapping is [D] |
| `autoState` value after `shade` | [I] | `LC-R.5a-13` |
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
