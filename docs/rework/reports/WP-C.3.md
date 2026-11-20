# WP-C.3 run report — adoption engine

Branch `wp/C.3-adoption-engine`, worktree `~/github/wt/C.3/ha-loxone-miniserver`,
based on `main` at `818f8fc` (WP-C.2 merged). Home Assistant is the pinned
**2026.11.0** (`uv.lock`), test plugin `pytest-homeassistant==2026.11.0`,
library `aioloxone==0.0.1` editable from `../aioloxone` at `a6c021f` (library
`main`, verified by `scripts/check-aioloxone-ref.sh`). No library change was needed; no protocol code was added here.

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
e1ece09 docs(takeover): the adoption decisions, live check and run report
1f9fba6 fix(takeover): name every record the adoption refused or removed
fefffbd docs(takeover): the review round, the honest reason keys and LC-C.3-2
c0f7583 fix(takeover): read built entities from the registry, un-edit the forbidden files   (review 2/6)
50214a4 fix(takeover): a third entry owning a unique id blocks the whole adoption          (review 2/2)
2aab2dd fix(takeover): a device that stays behind keeps its entities                        (review 2/3)
1d79b51 fix(takeover): block adoption while the legacy entry is enabled, loaded or not      (review 2/4)
18ba669 fix(takeover): the option sweep waits for the takeover review                       (review 2/1)
e213278 fix(takeover): texts and the finish issue say only what is true                     (review 2/5)
c70523e test(takeover): compare every moved field, run both storage-shape variants          (review 2/7)
ea1d226 fix(takeover): the domain-change report names the serving entity and stops history  (review 2/8)
<docs>  docs(takeover): review round 2, the owner requests and the final numbers            (review 2/9)
```

Round 1 was the first four; the eight after them are the round-2 fixes, one
commit per review finding (section 7 lists each with its failing line).

| File | What |
|---|---|
| `custom_components/loxone_miniserver/takeover/adopt.py` | the engine: `map_unique_id` (verbatim for every variant, empty refused — R8 §3 decision A), `async_adopt_if_needed` (guard → snapshot-once → move entities → move devices → phase `adopted`), `async_finish_after_platforms` (step 7: plan ∪ built claim set, not-continued reasons, review/finish issues, phase `done`; **best-effort** — a reporting failure logs and retries next boot, never costs the owner a booted entry), `_adopt_device`/`_adopt_entity` (legacy record wins K-12/K-50 and the removal is *named*; guards refuse child-device moves, a fresh colliding device with children, and a device still carrying a refused record; a unique id owned by a **third** entry is a blocking conflict — nothing moves, `takeover_conflict` names it, `_conflicting_unique_ids`), `_is_room_derived_placement` ([I], `LC-C.3-1`), `_yaml_repair` (read via `async_add_executor_job`), the dropped `auth_failed` repair, the review issue's placeholders (`findings` = `unknown` until WP-C.5) |
| `takeover/store.py` | `collect_records` + `snapshot_key`/`SNAPSHOT_VERSION`, `async_write_snapshot_once` (never overwrites), `async_load_snapshot`; unwraps `as_storage_fragment`'s `orjson.Fragment` through `json_loads_object(json_bytes({"record": …}))` and normalises the **derived** `disabled_by="config_entry"` back to `None` — both documented in `docs/decisions/C.3-adoption-order-and-conflicts.md` §2 |
| `takeover/__init__.py` | `TAKEOVER_PHASE_ADOPTED`, `TAKEOVER_KEY_ADOPTED_AT`, `TAKEOVER_KEY_NOT_CONTINUED` (keys C.6's rollback reads) |
| `entry.py` | adoption before the hub device and the platform forward, `async_finish_after_platforms` right after it |
| `platform_setup.py` | `EntryPlan.option_disabled_keys` (the one set behind sweep and report) and the shared `takeover_review_open` gate on `async_remove_unplanned` — review 2/1. The round-1 `async_add_entities` wrapper and the `binary_sensor.py`/`sensor.py`/`weather.py`/`event.py`/`runtime.py` edits were **reverted to main** (review 2/6): the built set is read from `entity_sources` instead, no integration-side ledger |
| `strings/en/takeover.json` → regenerated `strings.json` / `translations/en.json` | issues `takeover_blocked`, `takeover_review`, `takeover_finish`, `takeover_conflict`, `yaml_config_present`; round 2 rewrote the blocked/review texts to what is true (review 2/5) |
| `tests/takeover/test_adopt.py`, `test_adopt_sweep.py` | 21 end-to-end tests, section 3 |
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
| A device that cannot move keeps its entities (`_device_refusal_reason` consulted **before** the entity pass, review 2/3); a device still carrying a refused record does not move: core's device-move cleanup deletes exactly such an entity (the same cleanup that made entities move first) | [D] core | `entity_registry.async_device_modified` | `_move_devices` |
| Blocked adoption raises the translated `TakeoverBlockedError` (`ConfigEntryError`); a later success deletes the stale `takeover_blocked` repair | decision | card step 2, rule 7 | `exceptions.py`, `async_adopt_if_needed` |
| Move refused while a child device holds the target identity or the device has children — reported, not fought | [D] core | `async_get_child_device_by_identifier`, `async_entries_for_parent_device` | `_adopt_device` |
| Legacy entry **enabled** (`disabled_by is None`, loaded or not) → setup aborts with a translated error, no phase stored, next boot retries the guard — a state-based guard raced the boot order (review 2/4) | decision | card step 2, R8 §2.3 | `async_adopt_if_needed` |
| Not-continued records stay registered, get a reason (`text_sensor_duplicate` / `domain_change` / `no_plan_row`) and appear on `takeover_review`; `no_plan_row` is the honest fallback — a record no §3a row explains names a plan gap (`LC-C.3-2`), never dressed up as a named reason | [D spec] | storage-layout §3/§4, services-events §4 | `async_finish_after_platforms`, `_not_continued_reason` |
| Claim set = plan (domain, uid) ∪ what the platforms serve right now (this entry's registry records whose `entity_id` is in core's `entity_sources`); a disabled record is a standing opt-out, never reported | decision | decision doc §4, review 2/6 | finish step |
| v4's four dropped options named on the review | [D spec] | storage-layout §1 | `_dropped_options` |
| Room-derived area seeding, owner-placed never touched | [I] `LC-C.3-1` | foundation §1.4 | `_is_room_derived_placement` |
| YAML `platform: loxone` → non-fixable repair naming the domain; YAML entities untouched | decision | card step 6 | `_yaml_repair` |
| Legacy `auth_failed` repair deleted once it was ours | decision | card step 6 | `_legacy_auth_failed_gone` |
| Nothing assumed from a reply: the engine touches registries only; every claim about hardware semantics is [D]/[I] + `LC-C.3-1` | rule 7 | AGENTS.md | throughout |

## 3. Tests — `tests/takeover/` (241 runs; real `hass` + `hass_storage`, `load_registries=False`, fake Miniserver only, no HA API mocked)

The `boot` fixture (C.1) boots each storage variant; `_confirm_takeover`
runs the real C.2 flow (CREATE_ENTRY deferred by patching the integration's
own setup — the same state a failed boot leaves), and the first real setup
is the adoption. Fixture houses: **v5** 11 entities / 7 devices (one
foreign), **v4** 8 entities / 5 devices (one foreign).

End-to-end (`test_adopt.py` 20, `test_adopt_sweep.py` 1): full takeover per variant (every record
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
and child-held identifiers stay **with their entities** and are reported; the YAML repair fires;
the dropped `auth_failed` issue goes away; room-derived areas are seeded
and owner-placed devices never enter the record; a crash on the third
entity move leaves a partial, snapshot intact, and the next boot finishes
(then the two-Miniserver fixture stays frozen verbatim next to it); a
colliding record owned by a third entry blocks the whole adoption — nothing moves, the
record keeps its owner, and `takeover_conflict` names it; a fresh colliding
device *with children* blocks the collision instead of cascading a delete; a
hand-corrupted snapshot leaves the entry loaded with the phase at `adopted`
(best-effort finish) instead of a failed setup. Round 2 added: a renamed light
sub-circuit record with the option off survives the adopting boot, reports
`option_disabled` and is swept only after the review closes
(`test_adopt_sweep.py`); the `legacy_v5_dr2026_10` and `upstream_v4_oldwrite`
fixtures adopt end to end; a stored `fan` record whose plan row is a `sensor`
names the serving entity id on the review; and the customisation test now
compares every moved record's storage fragment against its snapshot.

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
| d5 blocked adoption returns instead of raising | `test_an_enabled_legacy_entry_blocks_and_a_reload_finishes` fails: `assert <ConfigEntryState.LOADED> is <ConfigEntryState.SETUP_ERROR>` (the blocked boot silently loads a fresh install) |
| d6 snapshot keeps the derived `disabled_by` | `test_snapshot_holds_the_pre_takeover_records_and_no_secrets` fails (every moved record carries `disabled_by="config_entry"` C.6's rollback would misrestore) |
| d7 snapshot overwritten on a later boot | `test_a_crash_between_adopt_and_finish_recovers` fails (the post-crash registry overwrites the pre-takeover rollback target) |
| d8 area seeding un-gated (every unplaced device seeded) | `test_room_derived_areas_are_seeded` fails (an owner-placed device enters the record) |
| d9 devices move first (the two loop calls swapped) | `test_the_owner_customisation_survives_the_move` fails at `assert renamed is not None` → `assert None is not None` — core's device-move cleanup deleted the renamed record, the evidence for decision doc §1 |
| d10 the staying-entity refusal removed (entities follow their refusing device) | `test_devices_that_cannot_move_stay_and_are_reported` fails: `assert 'loxone_miniserver' == 'loxone'` (`light.dimmer_1` rode the device move off its staying device) |
| d11 the third-entry blocking scan removed (`_conflicting_unique_ids` returns empty) | `test_a_unique_id_held_by_a_third_entry_blocks_the_whole_adoption` fails: `assert <ConfigEntryState.LOADED> is <ConfigEntryState.SETUP_ERROR>` (nothing blocks, the platform would take the third entry's record over) |
| d12 the fresh-device children check removed | `test_a_fresh_device_with_children_refuses_the_collision` fails (the fresh device and its child are cascade-deleted) |
| d13 best-effort finish narrowed to `except KeyboardInterrupt` | `test_a_corrupt_snapshot_finishes_best_effort_not_as_a_failed_setup` fails (the entry does not load at all) |

Twelve proofs (d1–d13 minus d2, which is not a defect) ran twice: on
`1f9fba6` in round 1 and re-run on the final round-2 tree, where d9–d12 had
to be re-aimed at the moved code (`_move_entities`/`_move_devices`,
`_device_refusal_reason`, `_conflicting_unique_ids`). Each run: the named
test passes clean, fails with the defect (witness above), and the file is
restored from the saved text and sha256-checked — no `git checkout`, no
`git restore`. The full suite passed again on the restored tree.

## 4a. Review round (two lanes: diff review + protocol evidence check)

**Plainly, per review 9: these two "lanes" were subagents** (`Reviewer Agent`
and `Protocol-Verifier Agent`), and one full-suite run of round 1 went to the
background — all three against the round-1 prompt's rules. What they produced
was re-verified and applied by the main agent; round 2 ran everything in the
foreground, one at a time.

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
- The built-entity claim set is read after the forward from core's
  `entity_sources` (review 2/6), not an integration-side ledger: no state to
  go stale, and the custom add-entities paths count without touching the
  platform files. Witnessed by the full-takeover test (every served record
  claimed, `switch.intercom_mute` reported) and its second-boot twin.
- **C.3 is not to be shipped to the owner's house before B.7 (moods) is
  merged** (review 8): until then the 46 mood-scene records arrive as
  `no_plan_row` / `option_disabled` findings — correct, visible and kept,
  but the review should not open with them. The finding-1 fix (sweep gate)
  is what keeps them from being deleted meanwhile.

## 6. Commands and results (final tree)

Rounded on the final round-2 tree (the round-1 numbers in this report's
first revision were the four-commit tree; these are the twelve-commit one).

```
$ uv run --frozen pytest -q
452 snapshots passed.
1744 passed, 10 skipped, 7 warnings in 271.90s (0:04:31)

$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 54 modules.

$ uv run --frozen python scripts/build_strings.py --check
generated translations and icons are up to date

$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date          # the takeover oracle, untouched

$ uv run --frozen prek run --all-files
Passed (all hooks; fast-subset pytest, mypy --strict on tests, gitleaks,
agent files, protected files, aioloxone-source guard, guard parity included)

$ scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q
OK: aioloxone resolves to .../aioloxone at a6c021f... == .../aioloxone@main
452 snapshots passed.
1744 passed, 10 skipped, 8 warnings in 297.48s (0:04:57)   # the 2026.11 floor row
```

`tests/takeover` alone: 241 runs. Per-module numbers (informational — the
per-module gate is off until `test-coverage` reaches done): `adopt.py`
90 % (89.8 % measured), `store.py` 100 %; the config-flow gate keeps
`takeover/flow.py` at 100 %.

## 7. Review round 2 — item, change, commit, witness

Each code item was committed with a test that fails without it; the failing
line is verbatim from the run before the fix ("docs only" where no code
moved). Every item ran in the foreground, one at a time.

| # | Change | Commit | Failing line before the fix |
|---|---|---|---|
| 1 CRITICAL | option sweep honours the shared `takeover_review_open` gate (gate extended: an unfinished takeover counts as open); moved records of option-disabled rows survive, report `option_disabled`, and the normal sweep applies only after the review closes; `EntryPlan.option_disabled_keys` is the one set behind both | `18ba669` | `assert survivor is not None` → `E assert None is not None` (the renamed `light <uuid c101>/AI1` record was deleted on the adopting boot) |
| 2 HIGH | a unique id held by a third config entry **blocks the whole adoption**: step-1b scan `_conflicting_unique_ids`, translated `TakeoverConflictError`, `takeover_conflict` repair naming the id, finish deletes the stale repair; K-17 mis-citation corrected to `entity_registry.py:1640-1656`; CHANGELOG clause fixed | `50214a4` | `E assert <ConfigEntryState.LOADED: 'loaded'> is <ConfigEntryState.SETUP_ERROR: 'setup_error'>` |
| 3 MEDIUM | `_device_refusal_reason` is the one predicate for the three device guards; the entity pass consults it first and refuses every record riding a staying device; each refusal named; wrong test comment replaced | `2aab2dd` | `E AssertionError: assert 'loxone_miniserver' == 'loxone'` |
| 4 MEDIUM | blocked guard reads `legacy.disabled_by is None`, not `state is LOADED` | `1d79b51` | `E assert <ConfigEntryState.LOADED: 'loaded'> is <ConfigEntryState.SETUP_ERROR: 'setup_error'>` (enabled, not-yet-loaded legacy entry raced past) |
| 5 MEDIUM | `takeover_blocked` says setup fails; `takeover_finish` created only when nothing is left under the legacy entry; the review's not-moved bullet says refused records stay linked there; "Nothing else was removed" → "Nothing outside these lists"; CHANGELOG claim made true | `e213278` | `E AssertionError: assert ('loxone_miniserver', 'takeover_finish_01M7XF6Y27VZFGQK3QA0BM16FW') not in {…}`; text changes are docs only |
| 6 MEDIUM | `sensor.py`, `storage-layout.md`, the skill's rule 4 and the platform/`runtime.py`/wrapper edits reverted to main; the built set read from `entity_sources` after the forward; disabled records = standing opt-out | `c0f7583` | `AttributeError: 'LoxoneRuntime' object has no attribute 'built_registry_keys'` → `E assert 'adopted' == 'done'` |
| 7 LOW | customise carries icon/categories/entity_category + device labels; every moved record's fragment compared to its snapshot (documented exclusions, `suggested_*` options and room-seeded area normalised); `legacy_v5_dr2026_10` and `upstream_v4_oldwrite` run end to end — **both adopt cleanly** | `c70523e` | defect probes, not a code fix: `{'icon': None} != {'icon': 'mdi:light-recessed'}` and `{'labels': []} != {'labels': ['owner-favourites']}` |
| 8 LOW | domain-change entries name the serving entity id and say history does not continue; "indistinguishable from the store's side" softened to a choice of input; §3a questions → owner requests below; spec untouched | `ea1d226` | `E assert 'served by sensor.living_room_living_room_temperature' in 'fan.living_room_temperature: domain_change'` |
| 9 LOW | this section, the corrected commit/proof counts, the subagent disclosure (§4a), the Owner requests (§8) | `<docs>` | docs only |

## 8. Owner requests

Nothing below was changed by the agent; each file named is owner-owned.

1. **AGENTS.md takeover contract + skill `takeover-migration` hard rule 4 +
   R8 §2.2** all order the move *devices then entities*; the engine moves
   **entities first** on measured evidence (decision doc §1, deviation 1).
   Rule 4 and AGENTS.md must change together, by the owner — the round-1
   edit to rule 4 was reverted in round 2 (review 6) precisely because the
   trio is the owner's to amend.
2. **`storage-layout.md` §2, "one per control" row**: proposal to tag
   "name from the control's name plus its room" as `[I]` (settled by
   `LC-C.3-1`/`LC-I.F7-2`) — applied in round 1, reverted in round 2 as a
   forbidden-file edit; the owner rules.
3. **§3a rows for the reasons the code reports** (a finding with no row is
   a bug, so either the table grows or the reasons change):
   - `option_disabled` (new with the finding-1 fix) — no §3a row covers an
     option-switched row whose moved record the review keeps;
   - `domain_change` for the live fan→sensor case — §3a says the
     domain-change exception is "retired", yet the case exists and is now
     reported with its serving entity id;
   - "registers whose stream can never arrive" — detectable from the
     structure, so the claim that they are indistinguishable is a choice of
     input, not a fact;
   - §3a says not-continued records are "neither moved nor silently
     deleted" while the card and the code **move** them (kept, entity id
     and history intact) — one of the two wordings is wrong.
4. **`docs/integration.md`**'s takeover line stays `TODO (WP-C.2/C.4)`; the
   migration-guide package owns it. The `takeover_finish`/YAML issue
   lifecycle and the review display of reason keys belong to C.4/C.5.

## Owner decisions and integrator fixes at merge

Owner decisions (2026-11-20):

- **Order:** entities first, then devices. AGENTS.md's takeover contract, the takeover skill's algorithm and a dated note in research R8 say so on main since `714f9a7`; the skill's hard rule 4 is amended in the same spirit at this merge.
- **Domain change** (a legacy record whose new row is another domain under the same unique id, e.g. a legacy `fan` that was really a temperature → new `sensor`): accepted as built — moved, reported as `domain_change` with the serving entity named; its state history does not continue (a `fan` never had long-term statistics). A §3a row saying so is a spec-owner follow-up.

Review round 3 (`~/github/wt/C.3/C.3-review-r2.md`, MERGE-WITH-FIXES), fixed by the integrator:

| Item | Change |
|---|---|
| r2-6 | `takeover_conflict` texts name a **unique id**, not an entity id; `takeover_review` no longer claims every entity kept its history (domain changes and refused records do not). |
| r2-7 | `adopt.py`'s docstring describes the entity-first order as the owner's decision on main, not as a pending request. |
| r2-5 | The customisation test's comment no longer claims `entity_category` is compared. |
| r2-2 (docstring) | `stale.takeover_review_open` no longer says no review issue exists after the move; the phase keeps the gate closed until `done`. |

Open, carried to later packages: **r2-1** (must be fixed when WP-B.7 merges and before C.3 runs on the owner's house: the "not continued" report runs before the first mood list, so adopted mood scenes would be listed as `no_plan_row`; B.7 exports one predicate `_async_finish` uses to treat a mood scene as served or option-disabled), r2-2 (a test for the gate's phase check; the crash-then-manual-removal path), r2-3 (an owner-disabled record of a switched-off row is deleted after the review closes without being listed — C.4/C.5), r2-4 (refused records are not retried after `done`; comment at `adopt.py:747` and the review text overstate it — C.4).
