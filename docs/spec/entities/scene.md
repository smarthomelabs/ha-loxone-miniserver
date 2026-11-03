# scene (WP-B.7)

A Loxone lighting-controller **mood** is a scene: it is activated by one command
and restores a whole set of circuits. Sources: Structure File v17 `LightControllerV2`
p. 95–98, `Pushbutton` p. 110 (the scene type); live check `F#22` for the RGB scene
control, `F#29` for the mood ids.

## 1. What becomes a scene

* **Mood scenes are created only when the entry's `generate_scenes` option is
  on.** That option is carried verbatim through the takeover
  (`storage-layout.md` §1: legacy `generateScenes` → `generate_scenes`, default
  on, owner B.4) and it is the owner's "do not fill my dashboard with scenes"
  switch. An entry that has it off creates **no** scene entity at all — neither
  a mood scene nor a type-511 pushbutton scene — because a takeover that flips
  a legacy off-switch creates entities the owner had deliberately turned off.
  Flipping the option is a reload, and the reload adds or removes the scene
  entities under their frozen ids (§2), which is why the ids survive being
  absent for a while.
* One scene per mood of each lighting controller (`LightControllerV2`), from the
  controller's `moodList` state — a JSON array of objects with at least `id` and
  `name` [D] p. 95–96, parsed by the library's `parse_mood_list` (§2's ids use
  its normalised `Mood.id`). `favoriteMoods` and `additionalMoods` are ordering
  information only.
* **Every mood list entry becomes a scene, including the special ids.** The
  off moods (`"0"`, and `"778"` where a project carries it — the library's
  `OFF_MOOD_IDS`) and the all-on mood (`"777"` = `ALL_ON_MOOD_ID`) are entries
  like any other: their special meaning belongs to the controller's *on-state*
  rule (`light.md` §2), never to scene creation. Mood `"0"` is a legitimate
  scene — "all lights off" is useful, it is documented as always existing
  [D] p. 97, and it has a frozen id (§2). A scene set that silently drops
  id `"0"` is the defect this rule forbids.
* Scenes are created as soon as the controller pushes its mood list (a live
  Miniserver pushes it right after connecting), not by scraping other platforms'
  entities and not after a timer. A controller whose mood list never arrives
  simply yields no scenes; the subscription is cancelled with the entry.
* **The scene list follows the mood list.** Each parsed mood list is diffed
  against the current one: an added mood adds its scene live, a removed mood
  removes its scene, a renamed mood updates the name. An identical re-push
  does nothing (the first non-empty list and later equal lists behave the
  same). An installer adding a mood in Loxone Config and pushing the project
  must not need an HA reload to see it. Owner decision Q2 (default used:
  yes — a product decision, not a hardware inference, so it carries no [I]
  tag): the sync is live, and a mood that disappears and returns re-registers
  under its **frozen** id, keeping history.
* A `LightsceneRGB` scene is a **select**, not a scene entity, and its
  `sceneList` is a flat array of names [D] p. 99 — see `select.md` §4. (Whether an
  RGB scene should also be a scene entity is a product decision, not evidence.)
* A `Pushbutton` block whose `details.type` is **511** is a scene, not a
  button: "consumers route the scene type to scene handling" [D §Pushbutton,
  type table 511 = scene, aioloxone `controls/inputs.md` §Pushbutton]. One
  scene per such block: unique id `<uuidAction>-scene` (§2), device and name
  are the block's own; activation sends `pulse` [D §Pushbutton commands].
  The scene does its work inside the Loxone program — Home Assistant fires
  the press and reads nothing back (a pushbutton's `active` echo is the
  button platform's concern; this entity has no state to track).

## 2. Identity and naming — frozen (takeover)

| | Rule |
|---|---|
| Unique id | `<light-controller uuidAction>-<mood>` — the mood part is the library's **normalised token** (`lcv2_mood_id`, so `7`, `7.0` and `"7"` all give `…-7`, and a token like `ID1` is kept verbatim, never case-folded and never re-typed as a number: aioloxone `controls/lighting.md` §Mood ids are text tokens) [I] whether that spelling is the one a legacy install stored (the legacy id carried the *delivered* spelling) → `LC-R.5a-8`; `storage-layout.md` §3a keeps the takeover row honest until that dump lands |
| Unique id, off mood | `<light-controller uuidAction>-0` — mood `0` is **kept**, not skipped: frozen (takeover), the same shape as any mood |
| Unique id, type-511 scene | `<uuidAction>-scene` (the pushbutton's own action uuid) — a **new** suffix, not frozen (the previously installed integration had no such entity). It must be **registered in `storage-layout.md` §3 "New ids" before B.7 builds it**: an unregistered id is not built (`foundation.md` §1.1), the ids owner registers the final list, and this file's claim to the suffix is this row. It differs from the frozen `<uuidAction>/scene` — the separator is part of the string |
| Name | The mood's own `name` from the mood list — user data, shown as it is |
| Device | Mood scenes: the controller's device (`(loxone_miniserver, <uuidAction>)`, named after the controller — the rewritten namespace rule of `foundation.md` §1.2, WP-F.7). Type-511 scenes: the pushbutton's own device |

## 3. Activation

* Mood scenes: `changeTo/{moodId}` at the controller's action uuid, built by the
  library's `command_change_mood(mood_id)` from the token verbatim — "this will
  activate the mood, other moods will be deactivated" [D] p. 97.
* Type-511 pushbutton scenes: `pulse` at the block's own action uuid [D
  §Pushbutton].
* Activation is fire-and-forget at the protocol level, but the command still
  awaits its reply and a failed command is reported to the caller.
* **No artificial delay.** A scene activation does not sleep, and there is no
  "scene generation delay" behaviour attached to activation. The legacy
  `generate_scenes_delay` option is a **dead option**: `storage-layout.md` §1
  drops it on takeover, it must not reappear in an options flow, and scene
  creation and activation are never delayed. The legacy habit of creating
  scenes lazily through a timer that also fired after unload is not to be
  reproduced.

## 4. Improvements

* **Scenes are never created by reading another platform's entity list.** They
  come from the controller's own state.
* **No silent failure**: an activation that the Miniserver rejects is reported;
  a scene that could not be created (bad mood list) logs one warning naming the
  controller, not a stack trace per retry.
* **Mood ids are validated, not guessed**: a mood entry is registered only when
  the library's parser keeps it — a normalisable `id` **and** a string `name` —
  and the token that goes into the unique id is that one normalised text,
  character for character, never a position in the list and never a re-typed
  number.
* **Mood learning is out of scope** for 1.0 (`learn/{moodId}/{name}` exists [D]
  p. 98); if it is ever added it is a service, not a scene feature.
