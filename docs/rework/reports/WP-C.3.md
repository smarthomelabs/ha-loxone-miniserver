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
<docs>  docs(takeover): decision record, live check, changelog and this report
```

| File | What |
|---|---|
| `custom_components/loxone_miniserver/takeover/adopt.py` | the engine: `map_unique_id` (verbatim for every variant, empty refused — R8 §3 decision A), `async_adopt_if_needed` (guard → snapshot-once → move entities → move devices → phase `adopted`), `async_finish_after_platforms` (step 7: plan ∪ built claim set, not-continued reasons, review/finish issues, phase `done`), `_adopt_device`/`_adopt_entity` (legacy record wins K-12/K-50; guards refuse child-device moves), `_is_room_derived_placement` ([I], `LC-C.3-1`), `_yaml_repair`, the dropped `auth_failed` repair, the review issue's placeholders (`findings` = `unknown` until WP-C.5) |
| `takeover/store.py` | `collect_records` + `snapshot_key`/`SNAPSHOT_VERSION`, `async_write_snapshot_once` (never overwrites), `async_load_snapshot`; unwraps `as_storage_fragment`'s `orjson.Fragment` through `json_loads_object(json_bytes({"record": …}))` and normalises the **derived** `disabled_by="config_entry"` back to `None` — both documented in `docs/decisions/C.3-adoption-order-and-conflicts.md` §2 |
| `takeover/__init__.py` | `TAKEOVER_PHASE_ADOPTED`, `TAKEOVER_KEY_ADOPTED_AT`, `TAKEOVER_KEY_NOT_CONTINUED` (keys C.6's rollback reads) |
| `entry.py` | adoption before the hub device and the platform forward, `async_finish_after_platforms` right after it |
| `runtime.py` | `built_registry_keys: set[(domain, unique_id)]` — what the new entry actually registered |
| `platform_setup.py` | the `async_add_entities` wrapper that records every added entity (and keeps calling the real callback); `__init__` of the storage record |
| `binary_sensor.py`, `sensor.py`, `weather.py` | the three custom add-entities paths now route through `entry.runtime_data.add_entities[platform]`, so extras (keep-alive, traffic, notifications) count as built |
| `strings/en/takeover.json` → regenerated `strings.json` / `translations/en.json` | issues `takeover_blocked`, `takeover_review`, `takeover_finish`, `yaml_config_present` |
| `tests/takeover/test_adopt.py` | 15 end-to-end tests, section 3 |
| `tests/takeover/test_adopt_units.py` | 10 unit functions (116 parametrised runs): mapping table, not-continued reasons, identifier rewrite, seeding rule |
| `tests/fixtures/controls/C.3.json` | the control set the fake serves so the plan claims exactly the fixture's records |
| `CHANGELOG.md`, `LIVE-CHECKS.md`, `docs/decisions/C.3-adoption-order-and-conflicts.md` | the user-visible story, `LC-C.3-1`, the deviations recorded |

`quality_scale.yaml` untouched (nothing here flips a rule);
`docs/integration.md` untouched (its takeover line stays a `TODO
(WP-C.2/C.4)` owned by the migration-guide package).

## 2. Semantics implemented, with sources

| Rule | Tag | Source | Where |
|---|---|---|---|
| Entities move before devices (deviation from R8 §2.2 order) | [D] core | `entity_registry.async_device_modified` deletes entities still on the device's old config entry — measured on 2026.11; §4 of the decision doc | `async_adopt_if_needed`, module docstring |
| Unique ids verbatim in every stored format; empty refused | decision | R8 §3 decision A (D16) | `map_unique_id` |
| Snapshot once, never overwritten, registry save shape minus the derived disable | [D] core + decision | R8 §2.3 step 2; decision doc §2 | `store.py` |
| Legacy record wins collisions: fresh entity removed, fresh device's entities re-pointed then device removed | decision | storage-layout §4, K-50/K-12 | `_adopt_entity`, `_adopt_device` |
| Move refused while a child device holds the target identity or the device has children — reported, not fought | [D] core | `async_get_child_device_by_identifier`, `async_entries_for_parent_device` | `_adopt_device` |
| Legacy entry LOADED → setup aborts with a translated error, no phase stored, next boot retries the guard | decision | card step 2, R8 §2.3 | `async_adopt_if_needed` |
| Not-continued records stay registered, get a reason (`text_sensor_duplicate` / `domain_change` / `never_pushed_register`) and appear on `takeover_review` | [D spec] | storage-layout §3/§4, services-events §4 | `async_finish_after_platforms` |
| Claim set = plan (domain, uid) ∪ runtime-built (domain, uid) | decision | decision doc §4 | finish step |
| v4's four dropped options named on the review | [D spec] | storage-layout §1 | `_dropped_options` |
| Room-derived area seeding, owner-placed never touched | [I] `LC-C.3-1` | foundation §1.4 | `_is_room_derived_placement` |
| YAML `platform: loxone` → non-fixable repair naming the domain; YAML entities untouched | decision | card step 6 | `_yaml_repair` |
| Legacy `auth_failed` repair deleted once it was ours | decision | card step 6 | `_legacy_auth_failed_gone` |
| Nothing assumed from a reply: the engine touches registries only; every claim about hardware semantics is [D]/[I] + `LC-C.3-1` | rule 7 | AGENTS.md | throughout |

## 3. Tests — `tests/takeover/` (234 runs; real `hass` + `hass_storage`, `load_registries=False`, fake Miniserver only, no HA API mocked)

The `boot` fixture (C.1) boots each storage variant; `_confirm_takeover`
runs the real C.2 flow (CREATE_ENTRY deferred by patching the integration's
own setup — the same state a failed boot leaves), and the first real setup
is the adoption. Fixture houses: **v5** 11 entities / 7 devices (one
foreign), **v4** 8 entities / 5 devices (one foreign).

End-to-end (`test_adopt.py`, 15): full takeover per variant (every record
under the new entry, identifiers rewritten, foreign entry untouched, device
ids stable); snapshot holds the pre-takeover records verbatim and no secret
keys; second boot changes nothing and rewrites no snapshot; renames,
aliases, areas, labels, overrides and the YAML entity survive the move; the
review names `findings=unknown`, v4's four dropped options and the
not-continued records — `switch.intercom_mute: never_pushed_register` for
v5 (the fake is an **Intercom V1**: it builds the mute but no output
switch) plus `switch.intercom: never_pushed_register` for v4; a text sensor
row reports `text_sensor_duplicate`; a fresh `light.living_room_2` entity
and device lose to the moved originals (K-50/K-12); a still-LOADED legacy
entry blocks with `takeover_blocked` + `ConfigEntryError`, nothing moves,
and the next boot after it is disabled adopts fully; devices with children
and child-held identifiers stay and are reported; the YAML repair fires;
the dropped `auth_failed` issue goes away; room-derived areas are seeded
and owner-placed devices never enter the record; a crash on the third
entity move leaves a partial, snapshot intact, and the next boot finishes
(then the two-Miniserver fixture stays frozen verbatim next to it).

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

Each proof ends with `Non-vacuous: … fails with d<i>.patch applied …, passes
without it …` (d2 as noted). All 15 e2e tests then passed again on the
clean tree.

## 5. Deviations and open points

- **Entities before devices** (R8 §2.2 lists devices first) — evidence and
  reasoning: decision doc §1. The deviation is implemented *and* documented,
  the only place either direction may be revisited.
- **The snapshot normalises two derived values** (Fragment unwrap,
  `disabled_by`) — decision doc §2; without it the C.6 rollback target would
  claim every record was user-disabled.
- **Blocked = abort, not a stored phase** — decision doc §6.
- `LC-C.3-1` (area rule) and `LC-I.F7-2` (real registry shapes) stay open;
  `findings` stays `unknown` until WP-C.5 fills the scanner.
- `built_registry_keys` is per-setup state (a fresh runtime object per
  setup), so a reload cannot carry stale keys; witnessed by the
  crash-recovery test's second boot finishing cleanly.

## 6. Commands and results (final tree)

```
$ uv run --frozen pytest -q
452 snapshots passed.
1737 passed, 10 skipped, 7 warnings in 270.32s (0:04:30)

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

`tests/takeover` alone: 234 runs. Per-module numbers (informational — the
per-module gate is off until `test-coverage` reaches done): `adopt.py`
73.8 %, `store.py` 93.3 %; the config-flow gate keeps `takeover/flow.py`
at 100 %.
