# WP-C.4 — Finish, rollback, "Miniserver replaced", duplicate-uuid guard

Branch `wp/C.4-finish-rollback-rekey` (base `314ee81`), worktree
`~/github/wt/C.4/ha-loxone-miniserver`. Home Assistant **2026.11.0** (local venv;
test plugin `pytest-homeassistant` 2026.11.0 — the plugin version is the HA it
pins), `aioloxone==0.0.1` pinned in `manifest.json`, resolved from the editable
sibling checkout `../aioloxone` (floor row below). 2026-11-23.

## 1. What changed

| File | One line |
|---|---|
| `takeover/rollback.py` (new, 322 l) | six-step rollback: aliases → disable ours → entities back → devices back → enable legacy → remove ours, restoring every snapshot field the public API allows |
| `takeover/repairs.py` (new, 253 l) | the two fix flows: `takeover_finish` (confirm → snapshot question → uninstall note) and `takeover_rollback` (confirm with counts), with refusal aborts |
| `takeover/issues.py` (new, 163 l) | the refresh that offers/retires those two cards (gate: `GATE_CLOSED_PHASES`), keeps the rollback card on an unanswerable probe, and owns the legacy-code probe |
| `takeover/__init__.py` | `TAKEOVER_PHASE_FINISHED`, `GATE_CLOSED_PHASES = {done, finished}`, `entry_is_finished()` |
| `takeover/adopt.py` | refuse-reason data the finish re-check reads; `not_continued` unchanged contract after the done-phase gate |
| `config_flow.py` | "Miniserver replaced": `replaced_confirm` step, serial checked **before** any login, nested `replace` create flow, `async_on_create_entry` removes the old entry; C.3-r2 findings 2/3 (main-entry-only done callbacks, per-step gate) |
| `devices.py` | `claim_unique_id` + `duplicate_issue_id`: a uuid another entry already owns is skipped (no entity, no device) and named in a `duplicate_uuid_across_miniservers` card |
| `platform_setup.py` (via planning hook) | the planning refusal (`Unplanned.REFUSED`) now consults `claim_unique_id` |
| `repairs.py`, `entry.py` | register the two takeover fix flows on setup |
| `stale.py`, `takeover/scanner.py` | finished entries are closed ground: the stale sweep and the scanner stay silent for them |
| `strings/en/c4_finish.json` (new), `config_reconfigure.json`, `config.json`, `takeover.json`, `strings.json`, `translations/en.json` | all issue/flow texts, no inline English |
| `tests/fixtures/legacy_stub/loxone/` (new) | the loadable `loxone` stub for rollback tests (below) |
| `tests/takeover/test_finish.py` (new, 4 tests), `test_rollback.py` (new, 11), `test_duplicate_uuid.py` (new, 2), `test_reconfigure.py` (+5), `test_adopt.py`/`test_adopt_sweep.py`/`test_stale.py`/`conftest.py` | end-to-end tests over the real repair fix flows and the real config-flow API |
| `tests/quality_scale/checks.py` | the `async_remove` detection fix (found while wiring `repairs.py` registration) |
| `docs/decisions/C.4-rollback.md`, `CHANGELOG.md` | the ADR (incl. the C.9 wording hand-over) and the Unreleased entry |

Commits (`git log --oneline main..HEAD` minus the C.6 merge rows — base is `314ee81`):

```
156045a test(takeover): pin the retired card, the codeless refusal and the stale answer
d5e1d7d docs(takeover): record the rollback decision and the replaced-Miniserver exchange
fd270a0 test(takeover): drive the finish fix flow end to end
e6bee72 feat(devices): one uuid, one Miniserver: skip and report the duplicate
23e436f feat(config_flow): Miniserver replaced: replace the entry, never re-key an id
7ce3633 feat(takeover): finish and rollback a takeover; report a vanished legacy entry
```

No merges, no pushes.

## 2. Verification (each command, last lines)

```
$ uv run --frozen pytest -q
472 snapshots passed.
1916 passed, 9 skipped, 7 warnings in 302.18s (0:05:02)

$ uv run --frozen python scripts/check_coverage.py
  100.00    263/263  custom_components/loxone_miniserver/config_flow.py
100 % file config_flow.py: enforced
Coverage gate passed for 61 modules.

$ uv run --frozen ruff check . && uv run --frozen ruff format --check .
All checks passed!
176 files already formatted

$ uv run --frozen mypy
Success: no issues found in 177 source files

$ uv run --frozen python scripts/build_strings.py --check
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date

$ uv run --frozen prek run --all-files
agent files in sync with AGENTS.md.......................................Passed
agent files meta test....................................................Passed
pytest (fast subset, no network).........................................Passed
(all other hooks Passed or Skipped)

# HA matrix (README §4.6): the local venv for the floor, HA 2026.11 = the
# hacs.json floor itself, so the floor row is the whole local matrix; other
# local venvs would be "skipped: below floor".
$ scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q
OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/C.4/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == /Users/alexandergeeraerts/github/aioloxone@main
472 snapshots passed.
1916 passed, 9 skipped, 8 warnings in 300.07s (0:05:00)
```

## 3. Non-vacuity proof

Every defect below was reintroduced in the working tree, the named test was
observed red, and the tree was reverted (`git checkout`). Node ids are from the
run output; `-False` is the plugin's dev-mode param. All FAIL-as-EXPECTED.

| # | Defect reintroduced | Failing test(s) — observed line |
|---|---|---|
| 1 | adoption moves **devices before entities** | `tests/takeover/test_adopt.py::test_adoption_completes_the_takeover[legacy_v5-False]` — `AssertionError: assert set() == {'switch.inte…: no_plan_row'}` (the entities are deleted with the legacy entry, so no plan is left) |
| 2 | rollback releases the aliases **after** re-enabling the legacy entry | `test_rollback.py::test_release_of_the_compatibility_surface_happens_before_the_legacy_entry_loads[legacy_v5-False]` — `test_rollback.py:290: assert ['legacy_on', …] == ['bridge', 'aliases', 'legacy_on']` |
| 3 | rollback restores devices **without the snapshot's foreign identifiers** (rebuilt set) | `test_rollback_flow_restores_the_pre_takeover_registries_exactly` — `:190: assert 'abort' == 'create_entry'`; `test_the_new_entry_says_rollback_before_the_legacy_entry_loads` — `:241: assert [] == [('rollback', …)]` |
| 4 | reconfigure: no replace path on a **serial mismatch** (guard removed) | `test_reconfigure.py::test_reconfigure_offers_replacement_for_another_miniserver` — `assert <FlowResultType.ABORT> is <FlowResultType.FORM>`; `…aborts_when_the_new_serial_is_taken` — `KeyError: 'step_id'` |
| 5 | finish ignores the **still-linked** re-check | `test_finish.py::test_finish_refuses_while_a_record_still_lives_under_the_legacy_entry` — `AssertionError: assert 'form' == 'abort'` |
| 6 | the snapshot is deleted **without the owner's tick** | `test_finish_removes_the_legacy_entry_and_everything_moved_survives` — `assert await async_load_snapshot(hass, LEGACY_ID) is not None` → `assert None is not None` (default keep broken) |
| 7 | `refresh.async_keep(bare_id)` instead of `[issue_id]` (core iterates the str) | `test_rollback.py::test_an_unanswerable_probe_keeps_the_standing_card` — `AssertionError: assert ('loxone_miniserver', 'takeover_rollback_01M…') in {…only the finish card…}` |
| 8 | the duplicate-uuid guard is removed (second entry **lets it through**) | `test_duplicate_uuid.py::test_the_second_entry_skips_a_uuid_the_first_entry_owns` — `assert None is not None` (the stolen record); `…card_retires_when_the_clash_goes_away` — `AssertionError: … duplicate_uuid_across_miniservers_… in {}` |
| 9 | `GATE_CLOSED_PHASES` without `finished` (post-finish refresh cancelled) | `test_finish_removes_the_legacy_entry_and_everything_moved_survives` — `AssertionError: assert ('loxone_miniserver', 'takeover_rollback_01M…') not in {…translation_key='takeover_rollback'…}` — the rollback card survives the finish (this assert was added by `156045a` *because* the mutation found the gap) |
| 10 | the replace path **keeps the old entry** | `test_reconfigure_replacement_creates_a_new_entry_and_removes_the_old` — `assert 2 == 1` |
| 11 | the rollback flow trusts its card, no **legacy-code** re-check | `test_rollback_by_hand_is_refused_once_the_legacy_code_is_gone` — `assert 'form' == 'abort'` (the new test `156045a` exists for this branch) |
| 12 | finish offered by hand on a **missing legacy entry** | `test_finish_is_not_offered_on_a_disabled_or_missing_legacy_entry_by_hand` — AttributeError (500) where an abort was asserted |
| 13 | `replaced_confirm` **trusts the earlier probe** (no re-validation) | `test_reconfigure_replacement_shows_the_form_again_when_the_answer_is_stale` — `AttributeError: 'dict' object has no attribute 'serial'` past the point where the form must be re-shown (test added by `156045a`, covers `config_flow.py:401`) |
| 14 | the replacement **re-keys the old entry** instead of replacing it | `test_reconfigure_replacement_creates_a_new_entry_and_removes_the_old` — `assert 2 == 1` (two entries sharing one unique id) |

The card's own six defects map to rows 2, 1, 4, 8, 14, 3 (aliases-after-enable,
device-first move, serial-mismatch, duplicate, re-key, foreign identifiers).
Row 1's note: the card listed "move entities back **before** devices" for the
rollback; the owner ruling recorded in `rollback.py`'s module docstring keeps
entities-before-devices there too (symmetry with adoption, which is the side
with the provable deletion hazard — row 1). The rollback works in either order;
what is *not* vacuous is the adoption order, proven in row 1. Deviation from
the card, deliberate, documented in `docs/decisions/C.4-rollback.md`.

## 4. Evidence

**[D] (core, read in 2026.11.0):** `async_get_or_create` reuses a
`(domain, platform, unique_id)` record and re-points it to the requesting
entry (`entity_registry.py:1640-1656`) — why the guard skips instead of
creating; the platform-move uniqueness check runs against the **old** platform
only (`:2147-2155`) — why rollback pre-checks the legacy slot; creating an
entry inside a reconfigure flow is refused (`config_entries.py:3656-3660`) —
why the replace is a nested flow; `async_finish_flow` calls
`async_on_create_entry` after `async_add` (`:1943-1972`); a
`ConfigSubentryChangeResult` swallows listener exceptions (`:1855-1890`) — why
done callbacks live on main entries only; a missing flow handler ends setup
(`:1295-1300`) and 5/1 skips migration (`:1308-1311`) — the stub's shape;
`async_set_disabled_by` awaits the (re-)setup. The fix-flow completion retiring
its own issue (leaving the *other* card to our refresh) was observed against
real core behaviour and is pinned by the `156045a` assert.

**[R] (recorded decisions/spec):** alias-before-legacy-registration order and
the `has_service` guard (R8 §2.5, reproduced by the stub); replace-never-re-key
(`storage-layout.md` §4); copied-project uuid repetition (R8 §3, exercised by
the C.1 two-Miniserver fixture pair); rollback order — owner ruling in the
`rollback.py` docstring and the ADR.

**[O]:** every test value is read back from the fake Miniserver or the real
registries; the duplicate test's shared uuid
(`00000000-0000-0000-0000000000002001`) is a fixture constant.

**[I]:** none relied on. **Live checks:** none added — nothing here asserts
hardware behaviour; finish/rollback/replacement/guard are registry and flow
mechanics verified against core and the fake. `LIVE-CHECKS.md` gains no `LC-C.4`
entries (rationale: the claims are [D], [R] or [O] above).

## 5. The registry diff after a rollback (measured)

`tests/takeover/test_rollback.py::_assert_restored` compares **every** snapshot
record (entity and device) field by field after a complete
takeover→confirm-rollback circle, and the only differences are the declared
sets:

* entities: `modified_at`, `disabled_by`, `object_id_base`;
* devices: `modified_at`, `disabled_by`, `primary_config_entry`.

`object_id_base` is core-owned: core re-derives it at platform re-registration
(`entity_registry.py:1651`, `:1726`), the public `async_update_entity` cannot
clear it, and the effective `entity_id` slug is byte-identical in the observed
cases (custom ids never carry the field, and for generated ids the re-derived
value equals the old one). The field's exclusion is documented at
`test_rollback.py:70-78` and on `rollback._ENTITY_FIELDS`.
**Question for the owner:** accept the `object_id_base` churn as-is (current,
tested), or do you want rollback to preserve the field itself, which needs a
private-registry touch and a core-change wish?

## 6. How the `loxone` stub was built

`tests/fixtures/legacy_stub/loxone/` (104 lines, test-only, copied into a temp
`custom_components` dir): `manifest.json` (domain `loxone`, version 5.0);
`config_flow.py` with `LegacyStubFlow` `VERSION = 5`, `MINOR_VERSION = 1` —
exactly the frozen fixtures' version, so `async_migrate` neither aborts on a
missing handler nor rewrites the data; `__init__.py` sets up and unloads
entries **without any network** and registers `loxone.event_websocket_command`
behind the *same* `hass.services.has_service(DOMAIN, …)` guard the legacy
integration uses — the guard is why rollback releases the aliases first, and
`test_release_of_the_compatibility_surface…` drives exactly that handover.

## 7. Exact repair texts

Verbatim from `strings/en/c4_finish.json` (titles/descriptions abridged to one
line each; the files are the reference):

* `takeover_rollback` — title "The old Loxone entry is still there: you can
  roll the takeover back"; Fix → step `confirm` "Roll the takeover back":
  "This moves {entity_count} entities and {device_count} devices back under
  the old Loxone entry, re-enables that entry and removes this one. … Choose
  Submit to do it, Cancel to keep everything as it is."; aborts
  `not_available` / `legacy_not_found` ("…A Home Assistant backup is the only
  way back from there.") / `legacy_code_missing` ("The old Loxone integration
  is no longer installed, so a rollback would leave the moved entities with
  nothing to serve them. …") / `snapshot_missing` / `rollback_failed` ("The
  rollback did not complete and nothing else changed; you can try again. …").
* `takeover_finish` — Fix → `confirm` "Finish the takeover" ("Nothing is
  linked to the old {legacy_domain} entry any more. This removes that entry -
  it holds no entities and no devices - and marks the takeover as finished;
  …"), → `delete_snapshot` "Keep or delete the pre-takeover snapshot" (default
  Off = keep), → `uninstall` "One thing is left for you" (uninstall in
  Settings → Marketplace; the old session token stays on the Miniserver until
  removed in Loxone Config); aborts `not_available` / `legacy_not_found` /
  `still_linked` ("Something is still linked to the old Loxone entry, so
  removing it would delete that too. Review the takeover report first.").
* `duplicate_uuid_across_miniservers` — "The control \"{control}\" (unique id
  {unique_id}) is already served by the entry {other_entry}, so this entry
  skips it: … Whichever entry registered the id first serves it; … Give the
  second Miniserver its own project (upload it from Loxone Config) to end
  this."
* `replaced_confirm` (`strings/en/config_reconfigure.json`) — "Miniserver
  replaced?": "A different Miniserver answered at the new address:
  {new_serial} instead of {old_serial}. If you replaced the hardware, Home
  Assistant sets up the new Miniserver as a new entry and removes the entry
  for \"{title}\". Entities of the old Miniserver are removed with it; their
  history stays in your recorder. Cancel to keep the entry as it is and fix
  the address instead."; abort `replaced` "The new Miniserver was set up and
  the entry for the old one was removed."

## 8. Deviations, findings, owner leftovers

1. **Rollback order** (entities before devices) vs the card's defect wording —
   deliberate, owner ruling, documented (see §3).
2. **The adoption move does not consult the duplicate guard** (C.3 seam):
   core's platform-move check looks only at the old platform
   [`entity_registry.py:2147-2155`], so taking over *both* legacy entries of
   one copied project can still land two records with the same
   `(domain, platform, unique_id)`. C.4's guard covers fresh creation, which
   is what the card assigns it; the adoption seam is for C.5/C.7 — suggested
   there: check before `_move_entity` and keep such entities as orphans with
   their collision-free legacy ids.
3. **Finish does not require the review to be closed** — it requires phase
   `done` + "nothing linked"; a house that never pressed Submit still finishes
   when its review issue closes otherwise. Not ruled by any input; noted in
   the ADR's Open edges. **Owner question:** should `finish` also require the
   review card to be dismissed?
4. **`{other_entry}` names a config-entry id** — it can be a subentry id,
   `async_get_entry` has no public accessor; the card wording says "entry",
   which stays accurate for the observed case.
5. Tests added beyond the card's list (`156045a`): the by-hand codeless
   rollback refusal, the retired-rollback-card-after-finish assert, and the
   stale-answer replace test — each found non-vacuous by mutations 11, 9 and
   13 above; the last one took `config_flow.py` back to 100 %.
6. `scripts/check-aioloxone-ref.sh` compares versions, not branches (a
   detached checkout of the tip says OK too) — noted for C.6/C.10 tooling.

For C.9 the wording hand-over is the ADR's last section; for C.5/C.6/C.7 the
findings above are the input. Nothing here is pushed or merged.
