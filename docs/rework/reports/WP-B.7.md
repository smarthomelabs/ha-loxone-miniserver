# WP-B.7 — Scene platform

Branch `wp/B.7-scene` on `818f8fc` (WP-C.2 merge); final state = 8 commits:
round 1's three, round 2's four fixes and this report; listed below.
Library `../aioloxone` untouched, detached at main. Nothing pushed; merge and
PR are the owner's. Home Assistant pinned `2026.11.0` (`uv.lock`).

> **Review round 1 ran (MERGE-WITH-FIXES); this state is round 2.** Where
> §1–§6 describe the round 1 tree, §7 is the truth on the retire scope, the
> first-list sweep, the dropped-control test and the bus listener; the
> header and §1's retire row are already corrected.

## 1. What changed

| File | Change |
| --- | --- |
| `custom_components/loxone_miniserver/scene.py` | The platform. `LoxoneSceneEntity` (activation = the one command path: `changeTo/<mood>` / `pulse`, awaited, translated failure, nothing fired on the bus, no delay); `_MoodScenes` — one watcher per wanted `LightControllerV2` that seeds from the subscribed `moodList` snapshot, follows `StructureChanged` (a moved stream re-subscribes and re-seeds) and diffs every pushed list: add, rename (registry name follows the mood), remove; a non-list push logs one warning naming the controller and changes nothing, an empty list removes all scenes. `async_remove_retired_mood_scenes` retires this entry's mood-shaped registry rows a switched-off option no longer wants (round 2: the option only — never an excluded or read-only control, and never during the takeover review; §7 item 1), the scene share of the flip. One registry `SCHEMAS` row: `Pushbutton` details.type 511, `wanted=wants_scenes` (the `generate_scenes` option, default on), unique id `<uuidAction>-scene`, command `pulse`, `live_checks=("LC-B.7-1",)`. `PARALLEL_UPDATES = 1`. |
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
  removal test failing first (deviation note in §6, it is why §3's removal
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

## 7. Review round 2 (review round 1 verdict: MERGE-WITH-FIXES)

```
84cba7b fix(scene): retire adopted mood rows only for a switched-off option, never during the review
5bc7b54 fix(scene): the first mood list retires this controller's rows it no longer backs
a58d80d test(scene): the late list after a dropped control carries a new mood, so it judges the stop guard
f423554 test(scene): hear every loxone-named event when asserting activation keeps the bus silent
```

**Item 1 (Medium) — commit `84cba7b`.** `async_remove_retired_mood_scenes`
retires only what a switched-off `generate_scenes` no longer wants; an
excluded row and a read-only control are never judged, and the whole pass
returns while `stale.takeover_review_open(hass, entry)`. It applies the
shared rule quoted from `platform_setup.async_remove_unplanned` — "never an
excluded row, a read-only control or a refused id: those are structural or
another entry's, and a takeover may have moved such an entry here before its
review" — and K-17 (`foundation.md` §1.3, "The order is adopt → review →
cleanup"). Module docstring corrected here and in `scene.py`. Failing lines
before the fix (rows pre-created, default options, Kitchen excluded):
`test_rows_of_an_excluded_or_read_only_controller_survive_setup` —
`E AssertionError: assert None is not None` / `+ where None =
async_get_entity_id('scene', 'loxone_miniserver',
'00000000-0000-0000-000000000000e721-777')`;
`test_the_retire_pass_waits_for_the_takeover_review` — same assertion for
`…e701-777` at `tests/platforms/test_scene.py:469`.
`test_the_option_off_setup_retires_adopted_mood_rows` is the regression
guard that the option-off delete still happens outside a review.

**Item 2 (Medium) — commit `5bc7b54`.** `_MoodScenes` now sweeps, on the
first real list after a (re)subscribe (`_first_list_pending`, re-armed in
`_resubscribe`), this entry's scene-domain rows with prefix
`<uuidAction>-` whose token the list does not carry — registry-first like
every other removal, never judging a `-scene` id, skipped whole while the
takeover review is open (K-17). Failing line before the fix:
`test_a_row_for_a_mood_the_first_list_does_not_carry_is_retired_at_setup` —
`E AssertionError: assert 'scene.adopted_01_5' is None` (adopted `…e701-5`,
list without mood `5`). `test_the_orphan_sweep_waits_for_the_takeover_review`
guards the K-17 skip.

**Item 3 (Low) — commit `a58d80d`, test only.** The dropped-control test now
pushes `[{"id":9,"name":"Late"}]` — a mood the house never had, so only this
push could create `-9` — waits 0.5 s for it, and asserts no `-9` appears and
the old scenes stay. Measured on this tree the test **does** judge the
`_stop()` guard: patching `_stop` to `return` makes it fail (the late push
is still delivered here and `-9` appears; suite `1 failed, 24 passed`), so
the docstring states that and records that the review's copy instead
observed the library stopping delivery of a dropped stream. The old push of
the already-held `MOODS` was indeed a no-op with or without the guard, as
the review said.

**Item 4 (Low) — commit `f423554`, test only.** The bus-silence listener is
`hass.bus.async_listen(MATCH_ALL, …)` filtered on
`str(event.event_type).startswith(("loxone", DOMAIN))` (the cast is for
mypy: a `MATCH_ALL` listener's `event_type` is `EventType | str`). Proof it
hears what the three hand-picked names missed — defect firing
`loxone_scene_generated` beside the unchanged `changeTo` command (so only
the bus assertion could catch it):
`E assert [<Event loxone_scene_generated[L]: entity_id=scene.living_room_kitchen_cosy>] == []`.

**Item 5 (Nit) — this commit, docs only.** Header said "2 commits"; the
branch carries the round-1 three plus round 2's four and this report. The
cross-reference in §2 read "deviation note in §5"; deviations are §6. The
parity `-scene` owner item is §6 item 4 — confirmed, unchanged. The
reviewer's recommendation on that item (add the rule row and parity-house
control in an owner-reviewed diff; `-scene` is a new id and does not wait
for `LC-R.5a-8`) is noted; it stays the owner's call.

**Review-round-2 verification** (final tree, all `uv run --frozen`, each
last line pasted): see §8.

## 8. Verification (final tree, round 2)

| Command | Last line |
| --- | --- |
| `uv run --frozen pytest` | `1631 passed, 10 skipped, 7 warnings in 262.98s (0:04:22)` (462 snapshots passed; +5 tests over round 1) |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `151 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 152 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 52 modules.` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` (last: `pytest (fast subset, no network) ... Passed`) |
| floor row `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/aioloxone at a6c021f… == …/aioloxone@main` |
| floor row `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `1631 passed, 10 skipped, 8 warnings in 257.78s (0:04:17)` |

`CHANGELOG.md` is unchanged: the round-1 entry already describes the
shipped behaviour; round 2 corrected it within the same unreleased cycle.
`tests/snapshots/entity_names.json`, `unique_ids.py`, `sensor.py`, the
library and the spec were not touched; no test was loosened.
