# WP-B.7 — Scene platform

Branch `wp/B.7-scene` on `818f8fc` (WP-C.2 merge); final state = 2 commits.
Library `../aioloxone` untouched, detached at main. Nothing pushed; merge and
PR are the owner's. Home Assistant pinned `2026.11.0` (`uv.lock`).

## 1. What changed

| File | Change |
| --- | --- |
| `custom_components/loxone_miniserver/scene.py` | The platform. `LoxoneSceneEntity` (activation = the one command path: `changeTo/<mood>` / `pulse`, awaited, translated failure, nothing fired on the bus, no delay); `_MoodScenes` — one watcher per wanted `LightControllerV2` that seeds from the subscribed `moodList` snapshot, follows `StructureChanged` (a moved stream re-subscribes and re-seeds) and diffs every pushed list: add, rename (registry name follows the mood), remove; a non-list push logs one warning naming the controller and changes nothing, an empty list removes all scenes. `async_remove_retired_mood_scenes` retires this entry's mood-shaped registry rows the current options no longer want (option off, selective exclusion, read-only control), the scene share of the flip. One registry `SCHEMAS` row: `Pushbutton` details.type 511, `wanted=wants_scenes` (the `generate_scenes` option, default on), unique id `<uuidAction>-scene`, command `pulse`, `live_checks=("LC-B.7-1",)`. `PARALLEL_UPDATES = 1`. |
| `tests/fixtures/controls/B.7.json` | Overlay: Kitchen (`LightControllerV2` + `moodList`), Attic (no `moodList`), Cellar (read-only, `restrictions` 2, has a list), Movie Scene (`Pushbutton` details.type 511), a plain push button. |
| `tests/platforms/test_scene.py` | 20 tests on the real `hass`, real `scene.turn_on` with `blocking=True`, the library fake: inventory (id `0`, `777`, `778` included — the forbidden drop), live add / rename / remove / return under the frozen id, identical re-push, bad list, moved stream, dropped control, activation commands + bus silence + `pulse` + refused activation, option default/off/flip under the same ids, selective exclusion, snapshot. |
| `tests/platforms/snapshots/test_scene.ambr` | Generated; reviewed by hand (§2). |
| `tests/registry/test_registry.py`, `tests/registry/dummy.py` | Small additive edits: the scene module joins the schema concatenation and the dummy blanking list (parallel-WP merge discipline). |
| `tests/parity/pending/scene.txt` | Deleted — the two mood records it held (`…ac01-0`, `…ac01-777`) are produced now ("lists only shrink", parity README). |
| `tests/parity/test_parity.py` | Three lines: the scaffold seeded a temp `pending/` directory instead of `copytree`-ing the real one — scene.txt was the last pending file, so the directory no longer exists in the tree and the test must not require one. |
| `docs/supported-controls.md` | Regenerated: Pushbutton gains `scene`, evidence `D`, live check `LC-B.7-1`. |
| `docs/integration.md` | The `TODO (WP-B.7)` platform row becomes the scene reference. |
| `CHANGELOG.md` | One prose `Added` entry: scenes are commands, not bus traffic. |
| `LIVE-CHECKS.md` | `LC-B.7-1` (volunteer with a scene pushbutton): does one `pulse` run the block's scene program. |

```
146b9af docs: scenes for moods and scene pushbuttons, changelog and LC-B.7-1
d5894c0 feat(scene): moods and type-511 pushbuttons as scenes, following the mood list live
```

## 2. Shipped contract

* **Mood scenes are not registry rows** (N per control, a runtime fact): each
  wanted controller (`generate_scenes` on, not excluded, writable) gets a
  `_MoodScenes` watcher in `async_setup_entry`, before `start_updates()`.
  Every entry of the parsed list becomes a scene — off moods and all-on
  included — unique id `<uuidAction>-<token>` via `unique_ids.mood` with the
  library's normalised token verbatim (`0`, `3`, `777`, `778`), on the
  controller's device, named exactly as the project names the mood (project
  text, so `strings/en/scene.json` stays `{}`).
* **Runtime adds** use the platform's own `async_add_entities` callback (also
  stored by B.5's `platform_setup` in `runtime.add_entities[SCENE]`); B.25's
  re-plan API is reload-only and is not used here.
* **Removal** goes through the entity registry (`stale.py`'s pattern):
  `er.async_remove(entity_id)` — the entity's own registry listener drops it
  and its state. An entity's own `async_remove()` alone deliberately keeps
  the row and writes an unavailable *restored* state; that was caught by the
  removal test failing first (deviation note in §5, it is why §3's removal
  tests are non-vacuous by construction).
* **Type-511 pushbutton** is a plan row with the option gate; unique id
  `<uuidAction>-scene` (`unique_ids.new_id`, registered "New ids" suffix
  `-scene`); its own device, main entity (device name).
* Activation: `commands.async_send` only; state stays `unknown` until the
  scene domain's own activation stamp; a refused command (`Fault 477` in the
  fake) raises the translated `HomeAssistantError`.
* Option flip: off reloads to no scenes (watchers never start; the retire
  pass removes 511 rows via `async_remove_unplanned` and mood rows via
  `async_remove_retired_mood_scenes`); on reloads to the same ids.
* `tests/snapshots/entity_names.json` and `unique_ids.py` untouched.

## 3. Verification (final tree, all `uv run --frozen`)

| Command | Result |
| --- | --- |
| `pytest` | **1626 passed, 10 skipped** in 4:31; 462 snapshots passed |
| `prek run --all-files` | all 18 hooks **Passed** (ruff, format, gitleaks, mypy --strict, protected files, guard parity, agent files, fast pytest) |
| `ruff check .` | All checks passed! |
| `ruff format --check .` | 151 files already formatted |
| `mypy` | Success: no issues found in 152 source files |
| `python scripts/build_strings.py --check` | generated translations and icons are up to date |
| `python scripts/check_coverage.py` | Coverage gate passed for 52 modules (`scene.py` 96.02 %, 156/159 lines) |
| `python scripts/gen_entity_names.py --check` | entity_names.json is up to date |
| `python scripts/gen_supported.py --check` | docs/supported-controls.md is up to date |

## 4. Non-vacuity evidence

Defect reintroduced → test fails → reverted → test passes (each verified this
session; production files committed and clean at the time):

| Defect (production-code) | Test that failed with it |
| --- | --- |
| activation fires `hass.bus.async_fire("loxone_miniserver_scene", …)` instead of `async_send` | `test_activating_a_mood_scene_sends_the_command_and_fires_nothing_of_ours_on_the_bus` (also fails: `test_activating_a_scene_pushbutton_sends_pulse`, `test_a_refused_activation_is_reported`) |
| off-mood filter `if mood.id in ("0", "778"): continue` in `_MoodScenes._sync` | `test_the_mood_list_builds_one_scene_per_mood_including_the_special_ids` |
| `async_remove_retired_mood_scenes(hass, entry)` call removed from `async_setup_entry` | `test_flipping_the_option_removes_the_scenes_and_restores_them_under_their_ids` |
| (observed during development) removal done as bare `entity.async_remove()` — left the registry row and a restored state behind | `test_a_removed_mood_removes_its_scene_and_registry_entry` |

## 5. Evidence

* [D] Structure File v17 (p. 95-96 mood list as runtime text; Pushbutton type
  table 511 = scene; pushbutton command `pulse`) — implemented as documented.
* [O] fake Miniserver only: text-table seed, live pushes, echo-free io writes
  (`Code 200` proves nothing — activation never assumes state), `Fault 477`.
* [I] stays [I]: whether one `pulse` runs a real 511 block's scene program —
  `LC-B.7-1` (new, volunteer, non-blocking; the registry row references it).
* `LC-R.5a-8` (mood id spelling inside the frozen unique id) stays open and
  is unchanged: this package builds `<uuidAction>-<normalised token>` exactly
  as `storage-layout.md` §3 registers it and `unique_ids.mood` implements it.

## 6. Deviations and owner items

1. **Live-check id renamed** `LC-I.B7-1` (card draft) → `LC-B.7-1`, per the
   `LC-<WP>-<n>` scheme of `LIVE-CHECKS.md` §header. No other change from the
   card's semantics table.
2. **Removal path**: the card's "state and registry entry go together"
   assumption is false for `entity.async_remove()` in HA 2026.11 — it keeps
   the row and writes a restored unavailable state. Implemented the
   project's existing registry-first pattern (`stale.py`,
   `async_remove_unplanned`) instead; the module docstring says so.
3. **Parity scaffold edit** (`tests/parity/test_parity.py`, three lines):
   deleting the last pending list removed the `pending/` directory the
   scaffold copied; it now seeds a temp directory. Content lists untouched.
4. **Owner question (parity `-scene` record)** — `tests/parity/README.md`
   hands B.7 the row "new id `-scene` … the owning package adds its rule row
   and parity-house control in a reviewed diff", but the standing review rule
   for this worktree keeps `tests/snapshots/entity_names.json` (and the
   parity house) owner-only, so this package shipped without that record.
   Proposed diff, if the owner wants it: rule row
   `(control_type="Pushbutton", uid="<uuidAction>-scene", domain="scene",
   source="scene.md §2 (type 511)")` in `scripts/gen_entity_names.py` plus a
   house control `00000000-0000-0000-000000000000ac11` (`Pushbutton`,
   `details.type` "511", room Living Room, name "Parity Scene") and a
   reviewed `--snapshot-update` adding `scene.living_room_parity_scene`.
   **Question: add that row and control now, or keep `-scene` out of the
   frozen list until the takeover review (C.3) settles `LC-R.5a-8`?**
5. **For C.3 (takeover ids)**: scene unique ids are
   `<lcv2 uuidAction>-<normalised token>` (e.g. `-0`, `-777`;
   `unique_ids.mood`) and `<uuidAction>-scene` (`unique_ids.new_id`, "New
   ids" — never copied from legacy, the legacy integration had no such
   entity). `entity_names.json` was not touched; the two mood records
   (`…ac01-0`, `…ac01-777`) that `pending/scene.txt` withheld are produced
   and match the frozen entity ids (`scene.living_room_kitchen_off` etc.).
6. **Out of scope, unchanged**: LCV2 effect list (light), `LightsceneRGB`
   select (B.17), `setMoods`, `addMood`/`removeMood` services.
