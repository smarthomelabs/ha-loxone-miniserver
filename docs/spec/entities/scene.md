# scene (WP-B.7)

A Loxone lighting-controller **mood** is a scene: it is activated by one command
and restores a whole set of circuits. Sources: Structure File v17 `LightControllerV2`
p. 95–98; live check `F#22` for the RGB scene control.

## 1. What becomes a scene

* One scene per mood of each lighting controller (`LightControllerV2`), from the
  controller's `moodList` state — a JSON array of objects with at least `id` and
  `name` [D] p. 95–96. `favoriteMoods` and `additionalMoods` are ordering
  information only.
* Scenes are created as soon as the controller pushes its mood list (a live
  Miniserver pushes it right after connecting), not by scraping other platforms'
  entities and not after a timer. A controller whose mood list never arrives
  simply yields no scenes; the subscription is cancelled with the entry.
* A mood list that arrives more than once is parsed once: the first non-empty
  list creates the scenes, later pushes do not duplicate them.
* A `LightsceneRGB` scene is a **select**, not a scene entity, and its
  `sceneList` is a flat array of names [D] p. 99 — see `select.md`. (Whether an
  RGB scene should also be a scene entity is a product decision, not evidence.)

## 2. Identity and naming — frozen (takeover)

| | Rule |
|---|---|
| Unique id | `<light-controller uuidAction>-<mood id>` [I] the exact spelling of the mood id in the id string (as delivered, usually a decimal string) → `LC-R.5a-8` |
| Name | The mood's own `name` from the mood list — user data, shown as it is |
| Device | The controller's device (`(loxone, <uuidAction>)`, named after the controller) |

## 3. Activation

* `changeTo/{moodId}` at the controller's action uuid — "this will activate the
  mood, other moods will be deactivated" [D] p. 97.
* Activation is fire-and-forget at the protocol level, but the command still
  awaits its reply and a failed command is reported to the caller.
* **No artificial delay.** A scene activation does not sleep, and there is no
  "scene generation delay" behaviour attached to activation. The legacy
  delay option (a number of seconds to wait so that other automations settle) is
  a user-facing option of the *entry*, not of the scene entity; if it is kept at
  all it belongs to the options flow and is documented as a workaround, not
  baked into activation. The legacy habit of creating scenes lazily through a
  timer that also fired after unload is not to be reproduced.
* The off mood (id `0`) is a legitimate scene: "all lights off" is useful, and it
  is documented as always existing [D] p. 97.

## 4. Improvements

* **Scenes are never created by reading another platform's entity list.** They
  come from the controller's own state.
* **No silent failure**: an activation that the Miniserver rejects is reported;
  a scene that could not be created (bad mood list) logs one warning naming the
  controller, not a stack trace per retry.
* **No unbounded scene creation**: a mood list is parsed once per controller and
  the mood ids are validated (non-empty string) before an entity is registered.
* **Mood learning is out of scope** for 1.0 (`learn/{moodId}/{name}` exists [D]
  p. 98); if it is ever added it is a service, not a scene feature.
