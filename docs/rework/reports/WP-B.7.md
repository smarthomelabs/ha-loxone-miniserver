# WP-B.7 — Scene platform

Branch `wp/B.7-scene`, rebased onto `6aa4111` (WP-LF.2; round 3 onto
`2e7594b`, §9, round 4 onto `4072d32`, §11) in round 5; final state = 20
commits: round 1's three, round 2's four fixes and report, round 3's fix
and report, round 4's four fixes and report, round 5's four fixes and
tests and this report; listed below.
Library `../aioloxone` untouched, detached at main. Nothing pushed; merge and
PR are the owner's. Home Assistant pinned `2026.11.0` (`uv.lock`).

> **Review round 1 ran (MERGE-WITH-FIXES); this state is round 5.** Where
> §1–§6 describe the round 1 tree, §7 is the truth on the retire scope, the
> first-list sweep, the dropped-control test and the bus listener; the
> header and §1's retire row are already corrected. Round 3 (the WP-C.3
> review r3 finding r2-1 and the base change to `2e7594b`) is §9; round 4
> (WP-B.7 review r3's findings 1, 3, 4 and 6 and the base change to
> `4072d32`) is §11; round 5 (WP-B.7 review r4's findings A–E and the base
> change to `6aa4111`) is §13. Evidence line numbers cited anywhere in this
> report were re-derived against this final tree (finding E).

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

## 9. Review round 3 (WP-C.3 review r3, finding r2-1)

**Base: rebased onto main `2e7594b`, not merged.** The round card asked for
`git merge --no-edit main`; the merge was attempted first and both conflicts
were resolved keeping both sides' intent (LIVE-CHECKS.md: main's
LC-B.25-2 `PASS` result **and** our full LC-B.7-1 entry;
`docs/integration.md`: main's updated light row **and** our scene row).
Concluding the merge commit, however, is impossible for an agent by this
repository's own design: main carries the owner-approved `AGENTS.md` update
(entity-first takeover contract, owner calls of `2e7594b`), so any merge
commit here shows `AGENTS.md` modified against its first parent, and the
`protected-files` hook refuses it — its own comment states that the
`ALLOW_PROTECTED_EDIT=1` toggle "is what makes that switch a human act",
which this round's hard rules deny an agent (as they deny `--no-verify` or
any other hook bypass; `SKIP=…` is the same bypass). `after-c3.md` itself
sanctions the alternative — "Rebase/merge B.7 onto main first (C.3 is
merged)" — and a rebase brings main in as the *base*, where main's
owner-approved text is inherited rather than agent-committed. The same two
resolutions applied to the replayed commits, the remaining six applied
cleanly, and the final tree is what the merge would have produced. main was
never touched. After the update the full suite ran once:
`1769 passed, 10 skipped` — the base change broke nothing and **no scene
test needed adapting** to C.3's gate or reasons.

**Finding r2-1 — commit `1d566b5`.** C.3's "not continued" report
(`adopt._async_finish`) runs once, before the first state push, while a mood
scene exists only from the first pushed mood list on — so an adopted
`<uuidAction>-777` record read `no_plan_row` although it continues (option
on), and `no_plan_row` instead of `option_disabled` (option off). `scene.py`
now exports the one predicate, `is_mood_scene_served(entry, unique_id)`:
`True` — mood-scene shape `<uuidAction>-<token>` of a controller this entry
serves (imported, writable, carries a `moodList`) with `generate_scenes` on,
the scene arrives with that first list; `False` — the same record with the
option off (it survived the sweeps only through the review gate — exactly
`option_disabled`); `None` — not a mood scene this entry serves: other
control types, the registered `-scene` id, excluded or read-only controllers
and controllers without a `moodList` keep C.3's own reasons, unchanged.
`_async_finish` consumes it through a new `_report_reason` helper (skip, or
`option_disabled`); `scene` is imported there late — the documented ring
`stale → takeover → adopt → scene → platform_setup → stale` — with the
house `# noqa: PLC0415`, and `_async_finish` carries `# noqa: C901` (one
branch over the limit, the skip itself; precedent `selective.py:138`).

**Tests — `tests/takeover/test_adopt_scenes.py`, two, on C.1's booted
fixtures** (`boot` + `legacy_v5`, the takeover house plus the B.7 overlay
`loxapp3_with("C.3", "B.7")`, `(scene, loxone, <KITCHEN>-777)` created under
the legacy entry the way `test_adopt_sweep` creates the owner's circuit).
The fake serves `moodList` without a value, so the report really is written
before the first mood list — on the owner's house too. Option on: the record
is not in the not-continued list (exact set) and the first pushed list makes
the scene live **under the moved record's own entity id** (frozen identity);
option off: it is listed `option_disabled`, the record survives (the retire
pass waits for the review, K-17) and no entity serves it
(`entity_sources`, core's own added-entity registry — a bare state check
would match the *restored* `unavailable` state a moved record carries from
boot). Correction per review r4, finding 6: the teardown error's fix is
`flush_registry_cleanup(hass)` in the option-on test (the existing
helper from `tests/takeover/test_steps.py`, 18 call sites), which fires the
10 s device-registry cleanup debounce the four new scene registrations arm
— a real drain, not a suppression (removing it reproduces the teardown
error). The `entity_sources` wait matters for a different reason: it waits
for the real add rather than that restored state, which is also what makes
the "live after the first list" assertion non-vacuous. Failing lines before
the fix (defect: `mood_scene = None`, foreground):

```
E  AssertionError: assert {'scene.kitch… no_plan_row'} == {'switch.inte… no_plan_row'}
E  Extra items in the left set:
E  'scene.kitchen_bright: no_plan_row'
tests/takeover/test_adopt_scenes.py:124: AssertionError

E  AssertionError: assert {'scene.kitch… no_plan_row'} == {'scene.kitch… no_plan_row'}
E  Extra items in the left set:
E  'scene.kitchen_bright: no_plan_row'
E  Extra items in the right set:
E  'scene.kitchen_bright: option_disabled'
tests/takeover/test_adopt_scenes.py:158: AssertionError
```

**Verification** (final tree, all `uv run --frozen`, each last line
pasted): see §10.

## 10. Verification (final tree, round 3)

| Command | Last line |
| --- | --- |
| `uv run --frozen pytest` | `1771 passed, 10 skipped, 7 warnings in 329.67s (0:05:29)` (462 snapshots passed; +2 tests over the rebase) |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `157 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 158 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 54 modules.` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` |
| floor row `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/aioloxone at a6c021f… == …/aioloxone@main` |
| floor row `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `1771 passed, 10 skipped, 8 warnings in 283.99s (0:04:43)` |

`CHANGELOG.md` is unchanged again: round 3 changes no user-visible wording —
the scene entry of the round-1 cycle already promises exactly what the fixed
report now says. The parity `-scene` owner question (§6 item 4) still stands;
nothing in round 3 touches `tests/snapshots/entity_names.json`,
`unique_ids.py`, `sensor.py`, `AGENTS.md` (inherited from main by the
rebase, not written), the library or the spec; no test was loosened.

## 11. Review round 4 (review round 3 verdict: MERGE-WITH-FIXES)

**Base: rebased onto main `4072d32` (WP-B.29), as in round 3.** The one
conflict was the `LIVE-CHECKS.md` hunk review r3 finding 2 predicted: main's
`LC-I.B29-1`/`LC-I.B29-2` and our `LC-B.7-1` appended after the same entry.
Resolved keeping both — and, as the finding warned, giving each block its
own `- **Result:**` line: git had folded the shared final line into the
context, which would have left the first block without one. Verified in the
final tree: B29-1 (`:3431`), B29-2 (`:3459`) and B.7-1 (`:3489`) each close
with their own result line. Full suite once after the rebase:
`1808 passed, 9 skipped` (472 snapshots) — the base change broke nothing and
again **no scene test needed adapting**. (The 10th skipped row of §10 is
main's: WP-B.29's tree carries 9 skips.)

**Finding 1 (Medium) — commit `6b906cb`: an adopted mood row the first list
does not back now joins the open review.** The report runs before the first
push, so `<uuidAction>-5` of a served controller read continued; the list
then did not back it, and K-17 kept the sweep from deleting it — an unnamed
restored scene through the whole review, silently deleted after it (46
adopted mood records on the house make stale moods plausible). While the
review is open, the first-list path (`_sweep_rows_outside_the_list`, rows
collected by the new `_rows_outside_the_list`) reports those rows through
the new `adopt.report_late_not_continued`: C.3 owns the record and the
`takeover_review` refresh (`_create_review_issue` now delegates to a single
`_replace_review_issue`, no copied `ir.async_create_issue`), keeps the line
format `<entity_id>: <reason>`, dedups (every (re)subscribe re-arms the
first-list sweep) and only writes a `done` takeover with an open issue. The
reason is **`no_plan_row`, quoted, not invented**: C.3 defines exactly four
(`adopt.py:159-162` — `domain_change`, `text_sensor_duplicate`,
`no_plan_row`, `option_disabled`) and `no_plan_row` is its own fallback,
"a record no §3a row claims" (`adopt.py:529-532`); no "device no longer
offers this" code exists, so none was coined. Test: adopted `-5` and `-777`
on the booted fixtures, list `0,3,777,778` pushed → the record's and the
issue's lists grow by `scene.kitchen_loft: no_plan_row` and nothing else,
`-777` (backed) stays unlisted (the existing option-on test now also pins
the unchanged list after its push), the row survives unserved while the
review is open. Proof — late report removed:

```
E  AssertionError: assert {'switch.inte… no_plan_row'} == {'scene.kitch… no_plan_row'}
E  Extra items in the right set:
E  'scene.kitchen_loft: no_plan_row'
tests/takeover/test_adopt_scenes.py:201: AssertionError
```

**Finding 3 (Low) — commit `dd3278b`: every guard has its test.** Five
parametrised cases (`no_plan_row` expected for all) plus the excluded
kitchen in its own test; each guard removed on its own fails its line:

| Guard removed | Failing case (line) |
| --- | --- |
| excluded half of `scene.py:424` | `scene.kitchen_bright` (`:381`) |
| read-only half of `scene.py:424` | `scene.cellar_bright` (`:352`) |
| `-scene` half of `scene.py:422` | `scene.kitchen_registered` (`:352`) |
| `moodList` half of `scene.py:422` | `scene.attic_bright` (`:352`) |
| adopt's `moved.domain == SCENE` gate | `switch.kitchen_mood` (`:352`) |

Each failed as `Extra items in the right set: '<entity>: no_plan_row'`.
The type check (`scene.py:418`) was written up here as redundant with the
`moodList` guard — true **with the option on**, because no realistic
non-light controller carries a `moodList`: in the library only
`LightControllerV2.typed_states` reads that state
(`../aioloxone/src/aioloxone/controls/lighting.py:912`;
`CentralLightController` models none, `:1368`) and no fixture gives one to
anything else, so removing the type check alone left the option-on cases
green (removing **both** guards together failed: `Extra items in the right
set: 'scene.movie_bright: no_plan_row'`, `:352`). **Correction per review
r4 finding B: it is not redundant.** Finding 4 moved the option check ahead
of the `moodList` guard, so with the option off the type check is the only
thing between the prefix match and `option_disabled` — a fate the retire
pass, filtered by that same type, would never carry out. It now has its own
test, and removing it alone fails (`§13`, item 2).

**Finding 4 (Nit) — commit `02e1d50`: the report now says `option_disabled`,
whichever selection the controller is in.** Of the two allowed fixes the
predicate's own docstring decides: it defined `option_disabled` as the fate
of a row that "survived the sweeps only through the takeover-review gate" —
true verbatim for an excluded row under a flipped option — and the retire
pass (`async_remove_retired_mood_scenes`) judges by `wants_scenes` **only**,
so the excluded controller's row dies by the option once the review closes.
The option check therefore moved first in the predicate (after the shape
match, before `-scene`/`moodList` and selection): report and retire pass
now agree on every shape, including `-scene` ids and moodList-less
controllers under a flipped option, which the same rule already retired.
With the option on nothing changes — selection still answers `None` →
`no_plan_row` (finding 3's cases). Proven per case: with the old order both
new parametrised tests fail —

```
E  Extra items in the left set:
E  'scene.kitchen_bright: no_plan_row'
E  Extra items in the right set:
E  'scene.kitchen_bright: option_disabled'
tests/takeover/test_adopt_scenes.py:424: AssertionError
```

(and the `scene.cellar_bright` equivalent; 2 failed).

**Finding 6 (Nit) — commit `357e9b3`: §9 reworded.** The teardown error was
drained by `flush_registry_cleanup` (the existing 18-call-site helper, a
real drain of the 10 s device-registry debounce); the `entity_sources` wait
matters for the restored-state reason only. Findings 2 and 5 needed no code:
2 is the rebase resolution above; 5 (upper-case uuids) remains theoretical —
the predicate's docstring still states "the shape is judged lower-cased, the
token verbatim", which is the documented comparison rule.

**Verification** (final tree, all `uv run --frozen`, each last line
pasted): see §12.

## 12. Verification (final tree, round 4)

| Command | Last line |
| --- | --- |
| `uv run --frozen pytest` | `1817 passed, 9 skipped, 7 warnings in 345.31s (0:05:45)` (472 snapshots passed; +9 tests over the rebase) |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `165 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 166 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 58 modules.` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` |
| floor row `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/aioloxone at a6c021f… == …/aioloxone@main` |
| floor row `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `1817 passed, 9 skipped, 8 warnings in 344.40s (0:05:44)` |

`CHANGELOG.md` is unchanged again: round 4 adds no user-visible feature —
the late review line uses C.3's own reasons and the existing review
surface. The parity `-scene` owner question (§6 item 4) still stands;
nothing in round 4 touches `tests/snapshots/entity_names.json`,
`unique_ids.py`, `sensor.py`, `AGENTS.md` (inherited from main by the
rebase, not written), the library or the spec; no guard was removed and no
test was loosened.

## 13. Review round 5 (review round 4 verdict: MERGE-WITH-FIXES)

**Base: rebased onto main `6aa4111` (WP-LF.2), as in rounds 3 and 4.** No
conflicts — LF.2 touches nothing this branch edits. Full suite once after
the rebase: `1840 passed, 9 skipped` (472 snapshots) — again no scene test
needed adapting.

**Finding A (Low/borderline Medium) — commit `97077fa`: the late line
rebuilds the whole review issue from the record.** `takeover_review` is
non-persistent, so core restores it after any restart inactive and with
`translation_placeholders=None` (`issue_registry.py:527-543`) while the
review is meant to stay open for days; merging the new line into the
registry's empty placeholders re-created the repair with `not_continued`
alone — `findings`, `dropped_options` and `not_moved` gone, the owner's
text rendering with holes. `report_late_not_continued` now takes every
placeholder from the sources `_async_finish` itself used — `not_moved` and
`collisions` from the takeover record, `dropped_options` from the legacy
entry (`_dropped_options`, `none` when it is gone), `findings` from C.5's
"no answer yet" (`FINDINGS_UNKNOWN`, the scanner stub's answer) — and calls
`_create_review_issue`, no copy. The new test restores the issue to core's
restored shape (via `dataclasses.replace`, the frozen entry) and delivers
the late line; with the old merge it failed, re-derived on the final tree:

```
E  AssertionError: assert {'not_continued'} == {'dropped_opt…, 'not_moved'}
tests/takeover/test_adopt_scenes.py:297: AssertionError
```

The review's pre-observation stands as C.3/C.5's, not ours: a restored
issue is inactive (hidden in Repairs) yet still holds the K-17 gate.

**Finding B (Low) — commit `a9d586a`: the type check has its option-off
test, and §11 is corrected.** With the option off, the type check is the
only guard between the prefix match and `option_disabled`, and the retire
pass — filtered by that same type — would never carry that fate out. A new
test adopts `<pushbutton>-777` with the option off and holds
`no_plan_row`; reducing the type check to the prefix test fails it
(re-derived):

```
E  Extra items in the left set:
E  'scene.movie_bright: option_disabled'
E  Extra items in the right set:
E  'scene.movie_bright: no_plan_row'
tests/takeover/test_adopt_scenes.py:453: AssertionError
```

§11's "deliberately redundant" paragraph is rewritten in place: redundant
with the `moodList` guard only with the option on, load-bearing with it
off.

**Finding C (Nit) — commit `e178594`: the dedup has a shipped test.** The
joins-the-review test now reloads the entry (which re-arms the first-list
sweep, the one reachable path) and pushes again, pinning the line exactly
once in the record and once in the issue; removing the dedup fails it
(re-derived), the review's own probe result:

```
E  AssertionError: assert 2 == 1
E   +  where 2 = [..., 'scene.kitchen_loft: no_plan_row', 'scene.kitchen_loft: no_plan_row'].count
tests/takeover/test_adopt_scenes.py:219: AssertionError
```

The phase and issue gates stay defensive and unreachable, as the review
found (D5/D4 survived), and are commented as such.

**Finding D (Nit) — commit `35e9d5d`: the late path honours the standing
opt-out.** `_async_finish` never lists a record the owner switched off —
"an unserved disabled record is a standing opt-out, not a silent removal —
the review lists surprises" — the reporting loop now skips `disabled_by`
rows the same way, the rule quoted at the skip; the delete path after the
review is untouched. New test: an owner-disabled `-5` stays out of record
and issue; removing the skip lists it (re-derived):

```
E  Extra items in the left set:
E  'scene.kitchen_loft: no_plan_row'
tests/takeover/test_adopt_scenes.py:251: AssertionError
```

The ordering comment (finish runs before `session.start_updates()`, so no
list can precede the report) went into `report_late_not_continued` with
`97077fa`. The review's other two D observations stand as accepted: a row
this integration itself created during the review is harmlessly listed
under the same reason, and a returning mood keeps its line — the review is
a snapshot.

**Finding E (Nit) — this commit: no stale line references.** The flush
reference in §9 had already lost its line number in the round-4 rewording;
§11's guard references now name the current lines (`scene.py:418/422/424`)
and **every** evidence line number in §9 and §11 was re-derived by
re-running that defect against this final tree (`:124`, `:158`, `:201`,
`:381`, `:352`, `:424`), which is also what produced the quoted lines
above. The header states the rule: all cited numbers hold for the final
tree.

**Verification** (final tree, all `uv run --frozen`, each last line
pasted): see §14.

## 14. Verification (final tree, round 5)

| Command | Last line |
| --- | --- |
| `uv run --frozen pytest` | `1843 passed, 9 skipped, 7 warnings in 298.69s (0:04:58)` (472 snapshots passed; +3 tests over the rebase) |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `166 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 167 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 58 modules.` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/gen_supported.py --check` | `docs/supported-controls.md is up to date` |
| `uv run --frozen prek run --all-files` | all 18 hooks `Passed` |
| floor row `scripts/check-aioloxone-ref.sh --path ../aioloxone` | `OK: aioloxone resolves to …/aioloxone at a6c021f… == …/aioloxone@main` |
| floor row `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` | `1843 passed, 9 skipped, 8 warnings in 344.77s (0:05:44)` |

`CHANGELOG.md` is unchanged again: round 5 fixes the review's own reporting
surface, no user-visible feature. The parity `-scene` owner question (§6
item 4) still stands; nothing in round 5 touches
`tests/snapshots/entity_names.json`, `unique_ids.py`, `sensor.py`,
`AGENTS.md` (inherited from main by the rebase, not written), the library
or the spec; no guard was removed and no test was loosened.
