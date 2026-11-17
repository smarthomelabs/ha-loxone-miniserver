# WP-B.17: select platform — report

Branch `wp/B.17-select` (base `main@cd33e27`), integration worktree
`~/github/wt/B.17/ha-loxone-miniserver`, library pinned to `main@6c0b771`
(`scripts/check-aioloxone-ref.sh` before every matrix run). Not merged; left
for review. Nothing pushed.

## 1. What changed and the commits

| commit | files |
|---|---|
| `55c3de5` feat(select): the radio block, the sun automation and the scene list | `custom_components/loxone_miniserver/select.py` (the three rows, one `LoxoneSelectEntity` with `options_fn`/`current_fn`/`select_cmd`), `strings/en/select.json`, `icons/select.json`, generated `strings.json`/`translations/en.json`/`icons.json`, `tests/fixtures/controls/parity.json` (one added `autoActive` state on the parity Jalousie), `scripts/gen_entity_names.py` (two rule conditions), `tests/snapshots/entity_names.json` (regenerated), `tests/parity/pending/select.txt` (deleted), `tests/registry/dummy.py`, `tests/registry/test_registry.py`, `tests/test_unique_ids.py` (one explicit, guarded exemption, §5.2) |
| `0e58a41` test(select): the three dropdowns against the fake Miniserver | `tests/platforms/test_select.py` (23 tests), `tests/platforms/snapshots/test_select.ambr`, `tests/fixtures/controls/B.17.json` |
| `336ffed` docs(select): the dropdowns in the changelog and the platform table | `CHANGELOG.md` (one Added pair, one Changed entry), `docs/integration.md` (the `select` table row) |

Behaviour implemented (spec citations in the code):

* **Radio** (`select.md` §2): options are the block's own output names by
  ascending output id, gaps included; "all off" appears **only** when the
  `allOff` detail carries a non-empty name — no fallback label is invented —
  and is first; duplicate names get the next free ` (2)`, ` (3)` suffix —
  labels are unique for real, because a choice maps back to its output by
  label — and the command carries the id; a named output sends its bare id,
  "all off" sends `reset`
  (`Radio.command_select`, `0` is not sendable [D Structure File v17 p. 112–113]);
  `activeOutput` is the state (`0` = the all-off option, or *unknown* when that
  option does not exist); a zero-option block gets no entity and one debug log
  line. `next`/`prev` are not exposed (§2). The IntercomV2 "play answer"
  select is not built (§1.1, out of scope).
* **Sun automation** (`select.md` §3): options `off`/`auto`/`shade` (translated
  keys), commands `NoAuto`/`auto`/`shade` through `jalousie_auto_command` —
  the same builder the cover's actions use, so the entry points cannot drift.
  The option follows **only** the reported `autoActive` (field-delivery
  `autoState` fallback, `LC-A.10-1`) decoded by `jalousie_auto_mode`; the
  one-shot `shade` is never the shown option and the control's `mode` state is
  never read. No marker → no entity.
* **Scene list** (`select.md` §4): `LightsceneRGB` with a non-empty
  `details.sceneList` gets a **read-only** select — options shown, a choice
  refused with `scene_selection_read_only`, nothing sent — until
  `LC-R.5a-6`/`F#22` runs; `lightscene_scene_command` stays unused; a scene is
  never addressed by name; `activeScene` decides the shown entry.
* Reads back, never optimistic; locked controls refuse through the shared
  command path (`foundation.md` §5); unknown options refuse before anything is
  sent; frozen ids `<uuidAction>`, `<uuidAction>/sun-auto`, `<uuidAction>/scene`
  through `unique_ids` (`storage-layout.md` §3). `PARALLEL_UPDATES = 1`
  (`foundation.md` §3).

Parity (goal 4): `tests/parity/pending/select.txt` is **deleted**; the oracle
is the two delivered select records in `tests/snapshots/entity_names.json`
(`…a301/sun-auto`, `…b801`), both produced by the real rows and field-checked
by `tests/parity/test_parity.py`. The `…a201/scene` record left the snapshot as
the card's goal 2 requires ("the fixture's two have none, as on the owner's
house; so it is not in the parity snapshot"): `gen_entity_names.py` now builds
that rule only for a block whose details carry a scene list the library's parse
accepts (`requires_scene_list`), and the sun-auto rule only for a block that
advertises one of the two marker spellings (`any_of_states`, spelled with the
library's constants — hardened in round 2, §8). The parity
Jalousie gained its `autoActive` state (real Jalousies advertise it; the card's
"no entity for a Jalousie **without** the auto state" is tested in the
overlay, so the parity block must have the marker).

## 2. Verification (final tree, after the last commit)

| command | last line |
|---|---|
| `uv sync --frozen` | `Checked 135 packages in 3ms` |
| `uv run --frozen pytest -q` | `966 passed, 11 skipped, 7 warnings in 144.68s (0:02:24)` (404 snapshots passed; `select.py` at 98 %) |
| `uv run --frozen ruff check .` | `All checks passed!` |
| `uv run --frozen ruff format --check .` | `108 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 109 source files` |
| `uv run --frozen python scripts/build_strings.py --check` | `generated translations and icons are up to date` |
| `uv run --frozen python scripts/gen_entity_names.py --check` | `entity_names.json is up to date` |
| `uv run --frozen python scripts/check_coverage.py` | `Coverage gate passed for 46 modules.` |
| `uv run --frozen prek run --all-files` | last hook: `pytest (fast subset, no network).............................................................Passed` (18 hooks Passed/Skipped, none failed) |
| HA matrix `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` (runner prints `HA 2026.11.0` = the `hacs.json` floor) | `966 passed, 11 skipped, 8 warnings in 147.82s (0:02:27)` (404 snapshots passed) |
| `pytest-ha2026.9` row | skipped: below floor (`hacs.json` floor is 2026.11.0) |
| hassfest (`docker run … ghcr.io/home-assistant/hassfest`) | skipped: Docker is not running locally; CI runs hassfest |

`select.py`'s one uncovered line is the defensive "empty option word" refusal
in `sun_automation_command`: Home Assistant's own `select_option` validation
rejects an option outside `entity.options` before the entity sees it, so the
branch is unreachable through a service call (the run card's rule "Never
remove a guard or error path just to reach coverage").

## 3. Non-vacuity evidence

Five defects, reintroduced once each via
`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh` (defect in production
code only), run by the implementation lane on the final tree:

```
Non-vacuous: …::test_a_radio_without_the_all_off_choice_reads_unknown fails with D1-invent-all-off-label.defect applied (1 failed…), passes without it (1 passed…)
Non-vacuous: …::test_a_radio_offers_the_project_own_names[empty-all-off] fails with D1-invent-all-off-label.defect applied (1 failed…), passes without it (1 passed…)
Non-vacuous: …::test_a_radio_sends_the_documented_command[all-off-is-reset] fails with D2-send-zero-not-reset.defect applied (1 failed…), passes without it (1 passed…)
Non-vacuous: …::test_the_sun_automation_shows_only_what_the_blind_reports fails with D3-echo-shade.defect applied (1 failed…), passes without it (1 passed…)
Non-vacuous: …::test_the_scene_list_is_read_only fails with D4-writable-scene.defect applied (1 failed…), passes without it (1 passed…)
Non-vacuous: …::test_a_radio_with_nothing_to_select_gets_no_entity fails with D5-zero-option-radio.defect applied (1 failed…), passes without it (1 passed…)
```

Independent orchestrator re-runs (D2 "send `0` instead of `reset`" and D5
"zero-option radio gets an entity"):

```
Non-vacuous: tests/platforms/test_select.py::test_a_radio_with_nothing_to_select_gets_no_entity fails with D5.defect.patch applied (1 failed, 5 warnings in 0.26s), passes without it (1 passed, 5 warnings in 0.23s).
Non-vacuous: tests/platforms/test_select.py::test_a_radio_sends_the_documented_command[all-off-is-reset] fails with D2.defect.patch applied (1 failed, 5 warnings in 0.26s), passes without it (1 passed, 5 warnings in 0.23s).
```

One vacuity was caught and fixed **before** committing: the all-off read leg
first asserted `unknown` after a bare `harness.push` + one `block_till_done`,
which also passed when an invented `"off"` option was present (the value had
not arrived yet). The test now proves the arrival first (push `7.0` →
`"Classical"`, then `0.0` → unknown, both through `_push`, which waits for the
written change).

Test names in `tests/platforms/test_select.py` — 27 cases
(parameterisation included), the final tree after review round 2:
`test_the_select_inventory`,
`test_a_radio_offers_the_block_own_names[all-off-and-duplicate|empty-all-off|suffix-collides-with-a-name]`,
`test_a_radio_sends_the_documented_command[named-output|the-second-of-two-same-names|all-off-is-reset|suffix-increments-past-a-used-name]`,
`test_a_radio_refuses_an_option_it_does_not_offer`,
`test_a_radio_shows_only_what_the_miniserver_reports`,
`test_a_radio_without_the_all_off_choice_reads_unknown`,
`test_a_radio_with_nothing_to_select_gets_no_entity`,
`test_the_sun_automation_sends_the_library_word[off|auto|shade]`,
`test_the_sun_automation_shows_only_what_the_blind_reports`,
`test_the_sun_automation_reads_the_field_delivery_marker`,
`test_the_blind_with_both_marker_names_follows_the_documented_one`,
`test_the_scene_list_is_read_only`, `test_the_scene_select_shows_the_reported_scene`,
`test_a_locked_radio_refuses_and_sends_nothing`,
`test_a_rejected_command_raises_command_failed`, `test_every_select_entity`,
`test_a_repeated_option_label_keeps_the_first_text`,
`test_the_command_of_a_label_the_block_lacks_is_refused`,
`test_the_marker_name_is_resolved_through_the_library`,
`test_the_description_defaults_are_never_a_silent_dropdown`.
(`test_a_radio_offers_the_block_own_names` ran under the name
`test_a_radio_offers_the_project_own_names` in the round-1 proof lines above;
renamed in round 2, review finding 8a.)

## 4. Evidence

| statement | tag | witness |
|---|---|---|
| Radio option order, all-off only when named, `reset` vs bare id, `0` not sendable, `activeOutput` semantics | [D] | Structure File v17 `Radio` p. 112–113, `select.md` §2; library builders/decoders `radio_options`, `Radio.command_select`, `Radio.decode` |
| `NoAuto`/`auto`/`shade` words; `autoActive` is the state; the one-shot has no reported state; `mode` is fiction | [D] | Structure File v17 `Jalousie` p. 87–90, `select.md` §3; `jalousie_auto_command`, `jalousie_auto_mode` |
| `autoState` as field-delivery marker spelling | [O] via library | `LC-A.10-1` (pending); the platform never prefers one spelling itself — the state is resolved through `Jalousie.auto_state_uuid` (round 2), the row subscribes to both names |
| Scene names come from `details.sceneList`, active scene from `activeScene`, by number never by name | [D] for the fields | Structure File v17 `LightsceneRGB` p. 99, `select.md` §4, `light.md` §5 |
| Which **entry** the reported `activeScene` number names (0- vs 1-based) | [I] | `LC-R.5a-6` (open, re-attempt `F#22`): the shown option is only as certain as the numbering; tagged in `scene_current` too — only the read-only ship keeps this from mattering for writes |
| Scene **write** path (which command a 14.x server honours) | [I] | not relied on — the entity is read-only until `LC-R.5a-6`/`F#22` runs |
| What the control pushes around a `shade` move | [I] | `LC-R.5a-13` (open); the entity design is push-independent (never optimistic), so nothing in the diff waits on it |
| Duplicate names inside a scene list | [I] | `LC-R.5a-11` (open); the dedupe suffix only protects Home Assistant's uniqueness rule, the display choice is polish per §7 |
| Frozen ids `<uuidAction>`, `/sun-auto`, `/scene` | frozen | `storage-layout.md` §3, `tests/snapshots/entity_names.json` |

**Live checks (none added; all rows already exist):**

* `LC-R.5a-13` — the package's **one** live check, owner steps as recorded in
  `LIVE-CHECKS.md` §LC-R.5a-13 including its dated correction of 2026-11-17:
  the shipped code never shows `Shade`, so the dropdown option follows only the
  reported off/auto value. The owner, present while the blind actually moves,
  chooses `shade` from Home Assistant and records the automation state
  **before, during and after** the move alongside what the dropdown shows.
  Pass: the option equals the reported off/auto value whenever the control has
  reported one. Fail (nothing pushed after `shade`): cosmetic only — the
  dropdown looks stuck until the next push — and no code change follows; an
  optimistic fallback is exactly what `select.md` §3 rules out.
* `F#22` / `LC-R.5a-6` — carried: the scene select stays read-only until the
  owner's configured scene-light block answers a documented scene-number
  command. When it passes, the row's `select_cmd=None` flips to
  `lightscene_scene_command` (one line, `select.md` §4).
* `LC-R.5a-11`, `LC-A.10-1` — referenced where the code tolerates the open
  question (duplicate labels; `autoState` spelling).

## 5. Decisions, deviations, owner questions

1. **`all_off` string not shipped** (deviation from the card's deliverable
   line). The card still lists `all_off` among `strings/en/select.json` keys,
   but its own goal 3 limits translated keys to `off`/`auto`/`shade`, and
   `select.md` §2 makes the all-off label the block's `allOff` detail
   (Loxone's own text) and forbids any fallback. A translation entry for it would be dead code that
   contradicts the spec. *Owner: confirm the card line is stale.*
2. **`tests/test_unique_ids.py` edited** (outside the coordinator's shared-file
   list): the frozen-`/scene` literal stays spelled in the suite but is exempted
   from snapshot membership by a named frozenset with two guard tests (the
   exemption must name a real case; the shape coverage check became one-way).
   This is the honest way to keep the byte-for-byte witness for an id the
   fixture house cannot produce an entity for. *Owner: review this file.*
3. **Sun-automation option values are a user-visible change** (flagged per the
   card): legacy stored `Off`, `Auto`, `Shade`; the new entity uses `off`,
   `auto`, `shade` (displayed translated). **C.5 scanner pattern:**
   `select.select_option` calls whose target is a taken-over select whose
   unique id ends `/sun-auto`, with `option: "Off" | "Auto" | "Shade"`
   (any capitalisation the YAML carries) — rewrite to `off`/`auto`/`shade`.
   A taken-over `/scene` select becomes read-only: automations selecting a
   scene by name will now get the refusal — the scanner should list those too.
4. **Parity fixture gained `autoActive`** on the Jalousie (one line): required
   by card goal 1; the card's own overlay test covers the without-marker case.
5. **A zero-option Radio counts as *unmatched*** (B.26 input) because the gate
   is the row's `predicate`, the established pattern (`switch.py`'s presence
   rows). Whether "supported type, empty shape" should instead use
   `ControlSchema.exclude` so B.26's unsupported list stays type-faithful is a
   B.26 design call — out of scope here, flagged for B.26.

## 6. Out-of-scope findings (no diff)

* `docs/development.md`'s floor row `pytest-ha2026.11b` cannot run the current
  suite: that venv carries the discontinued phcc and predates the
  `pytest-homeassistant` switch, so `tests/conftest.py` fails to import. The
  prebuilt `pytest-ha202611` (HA 2026.11.0 final + plugin, with the shim) is
  the working floor row; the docs' Setup block still names the stale one.
* The parity house still serves the `sceneList` **state** on `…a201`
  (`house.py` `SCENE_LIST`) while the library and spec read
  `details.sceneList`; nothing consumes the state. Harmless, but a parity
  cleanup candidate (its comment suggests the select was once planned to read
  it — it does not).
* `dedupe_labels` can in theory collide if a project already contains the
  literal `"X (2)"`; display-only, pathological, sits with `LC-R.5a-11`.

## 7. Notes for dependent packages

* **C.5 / C.7**: patterns in §5.3; the takeover `/scene` id is still frozen
  (`unique_ids.FROZEN_SUFFIXES` untouched) even though the fixture house
  produces no record for it — a house **with** a populated scene list adopts
  through the same id onto the read-only entity.
* **B.18/B.19** (number, text): nothing shared except the `SCHEMAS`-sum test
  — insert your platform between the neighbours in platform order, as done for
  `select`.
* **B.26**: the zero-option Radio question of §5.5; unmatched today means such
  a radio appears in the unsupported list.
* **B.21 (media_player)**: Radio and the audio zones are separate controls;
  the select takes the whole `Radio` type, no shared row.
