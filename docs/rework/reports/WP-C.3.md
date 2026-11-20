# WP-C.3 run report — adoption engine

Branch `wp/C.3-adoption-engine`, worktree `~/github/wt/C.3/ha-loxone-miniserver`,
based on `main` at `818f8fc` (WP-C.2 merged). Home Assistant is the pinned
**2026.11.0** (`uv.lock`), test plugin `pytest-homeassistant==2026.11.0`,
library `aioloxone==0.0.1` editable from `../aioloxone` at `b9b5ac2` (library
`main`). No library change was needed; no protocol code was added here.

Nothing was pushed, merged or tagged; no issue or PR was opened, commented
on or closed; the owner's Miniserver and Home Assistant were never
contacted (AGENTS.md rule 1). Everything ran against the library's fake
Miniserver and the C.1 storage fixtures (`.invalid` hosts, fake serials,
placeholder credentials; rule 2). Every `uv` command ran with `--frozen`.
No commit carries an AI trailer or a `Signed-off-by`. Clean room held
throughout: no legacy project checkout, package, log or page was opened —
behaviour comes from `docs/spec/entities/storage-layout.md` §2–§4,
`foundation.md` §1/§1.4, `services-and-events.md` §4, R8 §2.1–§2.4/§3, the
skill `takeover-migration`, and Home Assistant 2026.11's own code.

## 1. What changed, and the commits

```
f3b15b0 feat(takeover): move the legacy entry's records under the new entry
1f9fba6 fix(takeover): name every record the adoption refused or removed
<docs>  docs(takeover): decision record, live check, changelog and this report
```

| File | What |
|---|---|
| `custom_components/loxone_miniserver/takeover/adopt.py` | the engine: `map_unique_id` (verbatim for every variant, empty refused — R8 §3 decision A), `async_adopt_if_needed` (guard → snapshot-once → move entities → move devices → phase `adopted`), `async_finish_after_platforms` (step 7: plan ∪ built claim set, not-continued reasons, review/finish issues, phase `done`; **best-effort** — a reporting failure logs and retries next boot, never costs the owner a booted entry), `_adopt_device`/`_adopt_entity` (legacy record wins K-12/K-50 and the removal is *named*; guards refuse child-device moves, a fresh colliding device with children, and a device still carrying a refused record; a unique id owned by a **third** entry is a blocking conflict — nothing moves, `takeover_conflict` names it, `_conflicting_unique_ids`), `_is_room_derived_placement` ([I], `LC-C.3-1`), `_yaml_repair` (read via `async_add_executor_job`), the dropped `auth_failed` repair, the review issue's placeholders (`findings` = `unknown` until WP-C.5) |
| `takeover/store.py` | `collect_records` + `snapshot_key`/`SNAPSHOT_VERSION`, `async_write_snapshot_once` (never overwrites), `async_load_snapshot`; unwraps `as_storage_fragment`'s `orjson.Fragment` through `json_loads_object(json_bytes({"record": …}))` and normalises the **derived** `disabled_by="config_entry"` back to `None` — both documented in `docs/decisions/C.3-adoption-order-and-conflicts.md` §2 |
| `takeover/__init__.py` | `TAKEOVER_PHASE_ADOPTED`, `TAKEOVER_KEY_ADOPTED_AT`, `TAKEOVER_KEY_NOT_CONTINUED` (keys C.6's rollback reads) |
| `entry.py` | adoption before the hub device and the platform forward, `async_finish_after_platforms` right after it |
| `runtime.py` | `built_registry_keys: set[(domain, unique_id)]` — what the new entry actually registered |
| `platform_setup.py` | the `async_add_entities` wrapper that records every added entity (and keeps calling the real callback); `__init__` of the storage record |
| `binary_sensor.py`, `sensor.py`, `weather.py` | the three custom add-entities paths now route through `entry.runtime_data.add_entities[platform]`, so extras (keep-alive, traffic, notifications) count as built |
| `strings/en/takeover.json` → regenerated `strings.json` / `translations/en.json` | issues `takeover_blocked`, `takeover_review`, `takeover_finish`, `yaml_config_present` |
| `tests/takeover/test_adopt.py` | 18 end-to-end tests, section 3 |
| `tests/takeover/test_adopt_units.py` | 10 unit functions (116 parametrised runs): mapping table, not-continued reasons, identifier rewrite, seeding rule |
| `tests/fixtures/controls/C.3.json` | the control set the fake serves so the plan claims exactly the fixture's records |
| `CHANGELOG.md`, `LIVE-CHECKS.md`, `docs/decisions/C.3-adoption-order-and-conflicts.md` | the user-visible story, `LC-C.3-1`, the deviations recorded |

`quality_scale.yaml` untouched (nothing here flips a rule);
`docs/integration.md` untouched (its takeover line stays a `TODO
(WP-C.2/C.4)` owned by the migration-guide package).

## 2. Semantics implemented, with sources

| Rule | Tag | Source | Where |
|---|---|---|---|
| Entities move before devices (deviation from R8 §2.2 order) | [D] core | `entity_registry.async_device_modified` deletes entities still on the device's old config entry — measured on 2026.11; decision doc §1 | `async_adopt_if_needed`, module docstring |
| Unique ids verbatim in every stored format; empty refused | decision | R8 §3 decision A (D16) | `map_unique_id` |
| Snapshot once, never overwritten, registry save shape minus the derived disable | [D] core + decision | R8 §2.3 step 2; decision doc §2 | `store.py` |
| Legacy record wins collisions: fresh entity removed, fresh device's entities re-pointed then device removed; every removal named on `takeover_review` (`not_moved`) and in `collisions` history, refusals in `not_moved` (current state, overwritten each boot) | decision | storage-layout §4, K-50/K-12 | `_adopt_entity`, `_adopt_device`, `_set_phase` |
| A record whose unique id is held by a **third** config entry (second Miniserver, copied project) blocks the whole adoption — verbatim ids can't serve both, core hands it to whoever registers it last | [D core] | `entity_registry.py:1640-1656`, decision §5 | `_conflicting_unique_ids` |
| A device still carrying a refused record does not move: core's device-move cleanup deletes exactly such an entity (the same cleanup that made entities move first) | [D] core | `entity_registry.async_device_modified` | `_move_devices` |
| Blocked adoption raises the translated `TakeoverBlockedError` (`ConfigEntryError`); a later success deletes the stale `takeover_blocked` repair | decision | card step 2, rule 7 | `exceptions.py`, `async_adopt_if_needed` |
| Move refused while a child device holds the target identity or the device has children — reported, not fought | [D] core | `async_get_child_device_by_identifier`, `async_entries_for_parent_device` | `_adopt_device` |
| Legacy entry LOADED → setup aborts with a translated error, no phase stored, next boot retries the guard | decision | card step 2, R8 §2.3 | `async_adopt_if_needed` |
| Not-continued records stay registered, get a reason (`text_sensor_duplicate` / `domain_change` / `no_plan_row`) and appear on `takeover_review`; `no_plan_row` is the honest fallback — a record no §3a row explains names a plan gap (`LC-C.3-2`), never dressed up as a named reason | [D spec] | storage-layout §3/§4, services-events §4 | `async_finish_after_platforms`, `_not_continued_reason` |
| Claim set = plan (domain, uid) ∪ runtime-built (domain, uid) | decision | decision doc §4 | finish step |
| v4's four dropped options named on the review | [D spec] | storage-layout §1 | `_dropped_options` |
| Room-derived area seeding, owner-placed never touched | [I] `LC-C.3-1` | foundation §1.4 | `_is_room_derived_placement` |
| YAML `platform: loxone` → non-fixable repair naming the domain; YAML entities untouched | decision | card step 6 | `_yaml_repair` |
| Legacy `auth_failed` repair deleted once it was ours | decision | card step 6 | `_legacy_auth_failed_gone` |
| Nothing assumed from a reply: the engine touches registries only; every claim about hardware semantics is [D]/[I] + `LC-C.3-1` | rule 7 | AGENTS.md | throughout |

## 3. Tests — `tests/takeover/` (237 runs; real `hass` + `hass_storage`, `load_registries=False`, fake Miniserver only, no HA API mocked)

The `boot` fixture (C.1) boots each storage variant; `_confirm_takeover`
runs the real C.2 flow (CREATE_ENTRY deferred by patching the integration's
own setup — the same state a failed boot leaves), and the first real setup
is the adoption. Fixture houses: **v5** 11 entities / 7 devices (one
foreign), **v4** 8 entities / 5 devices (one foreign).

End-to-end (`test_adopt.py`, 18): full takeover per variant (every record
under the new entry, identifiers rewritten, foreign entry untouched, device
ids stable); snapshot holds the pre-takeover records verbatim and no secret
keys; second boot changes nothing and rewrites no snapshot; renames,
aliases, areas, labels, overrides and the YAML entity survive the move; the
review names `findings=unknown`, v4's four dropped options and the
not-continued records — `switch.intercom_mute: no_plan_row` for v5 (the
fake is an **Intercom V1**: the plan models the mute input for `IntercomV2`
only, so no plan row claims the frozen record — `LC-C.3-2`) plus
`switch.intercom: no_plan_row` for v4; a text sensor
row reports `text_sensor_duplicate`; a fresh `light.living_room_2` entity
and device lose to the moved originals (K-50/K-12); a still-LOADED legacy
entry blocks with `takeover_blocked` + `ConfigEntryError`, nothing moves,
and the next boot after it is disabled adopts fully; devices with children
and child-held identifiers stay and are reported; the YAML repair fires;
the dropped `auth_failed` issue goes away; room-derived areas are seeded
and owner-placed devices never enter the record; a crash on the third
entity move leaves a partial, snapshot intact, and the next boot finishes
(then the two-Miniserver fixture stays frozen verbatim next to it); a
colliding record owned by a third entry blocks the whole adoption — nothing moves, the
record keeps its owner, and `takeover_conflict` names it; a fresh colliding
device *with children* blocks the collision instead of cascading a delete; a
hand-corrupted snapshot leaves the entry loaded with the phase at `adopted`
(best-effort finish) instead of a failed setup.

Units (`test_adopt_units.py`, 116 runs): every stored id format maps to
itself, empty refused; each not-continued row is exactly the reason that
covers it; `(loxone, x)` → `(loxone_miniserver, x)` with foreign ids kept;
the seeding rule table (10 name/area cases, both directions).

## 4. Non-vacuity proofs

Each defect was reintroduced into the **committed** code
(`.agents/skills/ha-testing/scripts/prove_nonvacuous.sh <defect.patch>
tests/takeover/test_adopt.py`), the suite run, and the patch reverted with
hash-check. Verbatim from the runs:

| Defect reintroduced | Witness (fails with the defect) |
|---|---|
| d1 device move keeps the legacy identifiers (`new_ids = set(device.identifiers)`) | `test_adoption_completes_the_takeover` fails at the moved device's identifiers (`('loxone', …)` remains), +1 error |
| d2 `map_unique_id` bypassed in `_adopt_entity` | **passes — by design**: decision A makes the mapping the identity, so this is not a defect; the table is pinned directly by the 116 unit runs instead |
| d3 colliding fresh entity not removed | `test_a_fresh_entity_duplicate_loses_to_the_moved_record` fails (`light.living_room_2` still registered under the new platform) |
| d4 colliding fresh device not removed | `test_a_fresh_device_duplicate_loses_to_the_moved_device` fails (the first-boot device survives under the new entry) |
| d5 blocked adoption returns instead of raising | `test_a_loaded_legacy_entry_blocks_and_a_reload_finishes` fails (the blocked boot silently loads a fresh install and the guard's abort disappears) |
| d6 snapshot keeps the derived `disabled_by` | `test_snapshot_holds_the_pre_takeover_records_and_no_secrets` fails (every moved record carries `disabled_by="config_entry"` C.6's rollback would misrestore) |
| d7 snapshot overwritten on a later boot | `test_a_crash_between_adopt_and_finish_recovers` fails (the post-crash registry overwrites the pre-takeover rollback target) |
| d8 area seeding un-gated (every unplaced device seeded) | `test_room_derived_areas_are_seeded` fails (an owner-placed device enters the record) |
| d9 devices move first (the two loop calls swapped) | `test_the_owner_customisation_survives_the_move` fails — core's device-move cleanup deletes the not-yet-moved records, which is the evidence for decision doc §1 |
| d10 the refused-entity device guard removed | `test_a_colliding_record_of_a_third_entry_is_refused_not_deleted` fails (`light.dimmer_1` is deleted by the device move it was refused behind) |
| d11 the third-entry owner check removed | `test_a_colliding_record_of_a_third_entry_is_refused_not_deleted` fails (the other entry's record is removed) |
| d12 the fresh-device children check removed | `test_a_fresh_device_with_children_refuses_the_collision` fails (the fresh device and its child are cascade-deleted) |
| d13 best-effort finish narrowed to `except KeyboardInterrupt` | `test_a_corrupt_snapshot_finishes_best_effort_not_as_a_failed_setup` fails (the entry does not load at all) |

All twelve ran against the committed tree (`1f9fba6`) and each ended with
`Non-vacuous: … fails with d<i>.defect applied (1 failed …), passes without
it (1 passed …)` (d2 as noted); d1-d8 were re-run after the review round
moved code into `_move_entities`/`_move_devices`, d9-d13 are new with it.
The full suite then passed again on the clean tree.

## 4a. Review round (two lanes: diff review + protocol evidence check)

Both lanes re-checked the core claims against pinned 2026.11.0 and confirmed
them (`entity_registry.async_device_modified` at `:1907-1917`, the
old-platform-only move check at `:2147-2155`, `async_get_child_device_by_identifier`
at `device_registry.py:2252`). Applied as `fix(takeover)` + `test(takeover)`:
translated `TakeoverBlockedError` (rule 7), the third-entry guard (mis-cited K-17, corrected to `entity_registry.py:1640-1656`), the
refused-entity device guard, the fresh-colliding-device children guard,
`not_moved`/`collisions` reporting (record keys + review placeholder), the
honest `no_plan_row` fallback replacing `never_pushed_register` (which
asserted a hardware history nothing observed), best-effort finish, stale
`takeover_blocked` repair deletion, YAML read off the event loop,
`list(new_entities)` generator guard, citations corrected, `event.py` hub
notifications routed through `runtime_data.add_entities`. **Not done, with
reason:** the `takeover_finish`/YAML issue lifecycle and the review display
of reason keys belong to C.4/C.5; the `docs/integration.md` TODO line
pre-dates this package and is owned by the migration-guide package; reason
keys stay untranslated spec identifiers in the review placeholder until C.5
owns that display. Both lanes' claim of an "untracked stub / other worktree"
was checked and is wrong: the file is tracked (29.6 KB) and
`git worktree list` shows no such path.

## 5. Deviations and open points

- **Entities before devices** (R8 §2.2 lists devices first) — evidence and
  reasoning: decision doc §1. The deviation is implemented *and* documented,
  the only place either direction may be revisited.
- **The snapshot normalises two derived values** (Fragment unwrap,
  `disabled_by`) — decision doc §2; without it the C.6 rollback target would
  claim every record was user-disabled.
- **Blocked = abort, not a stored phase** — decision doc §6.
- `LC-C.3-1` (area rule), `LC-C.3-2` (which real records report
  `no_plan_row` — intercom generations and any other plan gap) and
  `LC-I.F7-2` (real registry shapes) stay open; `findings` stays `unknown`
  until WP-C.5 fills the scanner.
- `built_registry_keys` is per-setup state (a fresh runtime object per
  setup), so a reload cannot carry stale keys; witnessed by the
  crash-recovery test's second boot finishing cleanly.

## 6. Commands and results (final tree)

```
$ uv run --frozen pytest -q
452 snapshots passed.
1740 passed, 10 skipped, 7 warnings in 272.45s (0:04:32)

$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 54 modules.

$ uv run --frozen prek run --all-files
Passed (all hooks; fast-subset pytest, mypy --strict on tests, gitleaks,
agent files, protected files included)

$ uv run --frozen python scripts/build_strings.py --check
generated translations and icons are up to date

$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date          # the takeover oracle, untouched
```

`tests/takeover` alone: 237 runs. Per-module numbers (informational — the
per-module gate is off until `test-coverage` reaches done): `adopt.py`
92 %, `store.py` 100 %; the config-flow gate keeps `takeover/flow.py`
at 100 %.
