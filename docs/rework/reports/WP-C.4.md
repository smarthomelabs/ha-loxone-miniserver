# WP-C.4 — Finish, rollback, "Miniserver replaced", duplicate-uuid guard

Branch `wp/C.4-finish-rollback-rekey` (rebased onto `main` at `a9fdc5c`),
worktree `~/github/wt/C.4/ha-loxone-miniserver`. Home Assistant **2026.11.0**
(local venv; test plugin `pytest-homeassistant` 2026.11.0 — the plugin version
is the HA it pins), `aioloxone==0.0.1` pinned in `manifest.json`, resolved from
the sibling checkout `../aioloxone` (floor row below). First round 2026-11-23,
review round 2 the same day.

## 1. What changed

| File | One line |
|---|---|
| `takeover/rollback.py` (new, 421 l) | six-step rollback: release the legacy namespace → mark phase `rollback` and disable ours → entities back (resolved by registry id, renamed records get their snapshot entity id back) → devices back (snapshot identifiers verbatim) → enable the legacy entry (or restore the owner's own disabled state) → remove ours; a **merged** takeover instead keeps the pre-existing entry (Q4) |
| `takeover/repairs.py` (new, 268 l) | the two fix flows: `takeover_finish` (confirm → snapshot question → uninstall note) and `takeover_rollback` (confirm with counts), with refusal aborts; the finish confirmation refreshes right after the phase flips |
| `takeover/issues.py` (new, 177 l) | the refresh that offers/retires those two cards (gate: `GATE_CLOSED_PHASES`), offers `takeover_finish` **only once the takeover review is closed** (Q2), keeps the rollback card on an unanswerable probe, runs the refresh for plain entries too (so a merged rollback's cards retire), and owns the legacy-code probe |
| `takeover/__init__.py` | `TAKEOVER_PHASE_FINISHED`, `GATE_CLOSED_PHASES = {done, finished}`, and the rollback's record keys `TAKEOVER_KEY_MERGED_ENTRY` / `TAKEOVER_KEY_LEGACY_DISABLED_BY` (Q4) |
| `takeover/flow.py` | writes those two record keys: which entry the takeover ran onto, whether it merged, and who disabled the legacy entry before |
| `takeover/adopt.py` | setup in phase `rollback` re-adopts forward (M3); the two late-mood-line gates accept every report-closing phase, `done` **or** `finished` (M4); the first adoption report itself opens the review card before the automation scan runs (the `not_continued` clause in the done path) |
| `config_flow.py` | "Miniserver replaced": `replaced_confirm` step, serial checked **before** any login, nested `replace` create flow, and the gone Miniserver's entry removed **before** the create (Q5) so a copied project continues its entity ids — `async_on_create_entry` keeps an idempotent safety net that asks the registry |
| `devices.py` | `claim_unique_id` + `duplicate_issue_id`: a uuid another entry already owns is skipped (no entity, no device) and named in a `duplicate_uuid_across_miniservers` card; a docstring records why no orphan-holder exemption exists (core deletes a removed entry's records at remove time) |
| `repairs.py`, `entry.py` | `async_create_fix_flow` imports the takeover module lazily on the first fix-flow request, which registers its two flows (a repair can open before this integration's setup has run); setup-end calls the C.4 refresh |
| `stale.py`, `takeover/scanner.py` | `finished` closes the K-17 gate's *phase arm* like `done`, but the *issue arm* still holds the stale sweep off while the review issue stands — finished entries are not closed ground; and after a finish the scanner keeps owning the review (open findings still hold it open, an empty review still closes itself, `scanner.py` docstring); the review's Submit step re-runs the C.4 refresh (closing the review is what offers the finish card) |
| `strings/en/c4_finish.json` (new), `config_reconfigure.json`, `config.json`, `takeover.json`, `strings.json`, `translations/en.json` | all issue/flow texts, no inline English; review-round-2 text fixes (audit-trail snapshot wording, finish card wording, merged/disabled rollback wording, replaced-create-first wording) |
| `tests/fixtures/legacy_stub/loxone/` (new) | the loadable `loxone` stub for rollback tests (§6) |
| `tests/takeover/test_finish.py` (new, 5 tests), `test_rollback.py` (new, 17), `test_duplicate_uuid.py` (new, 2), `test_reconfigure.py` (7), `test_scanner.py`, `test_adopt.py`, `test_adopt_sweep.py`, `tests/dynamic/test_stale.py`, `conftest.py` | end-to-end tests over the real repair fix flows and the real config-flow API |
| `tests/quality_scale/checks.py` | the `async_remove` detection fix (found while wiring `repairs.py` registration) |
| `docs/decisions/C.4-rollback.md`, `CHANGELOG.md` | the ADR (incl. the C.9 wording hand-over) and the Unreleased entry |

Commits (`git log --oneline main..HEAD`; first the original round, then review
round 2 — no merges, no pushes):

```
febad8c docs(config-flow): say the replacement removal runs before the create
(this report is one more docs(rework) commit on top)
def32bb fix(config-flow): make the replacement removal idempotent by asking the registry
c85be1f fix(takeover): finish only after the review closes; a merged rollback keeps the entry
371cb64 fix(config-flow): remove the replaced entry before the create so ids continue
f4881f1 fix(takeover): drop refusal lines whose record or legacy entry is gone
32b5201 fix(takeover): judge and list the first mood line after a finish too
9e98af9 fix(takeover): release the legacy namespace again right before step five
1580242 fix(takeover): mark the rollback before step two and let a stopped one retry
5ba9bfd fix(takeover): resolve rollback records by registry id, restore a renamed entity id
214ce4e docs(rework): report WP-C.4 finish, rollback, replaced and the duplicate guard
232e8fa test(takeover): pin the retired card, the codeless refusal and the stale answer
307af7d docs(takeover): record the rollback decision and the replaced-Miniserver exchange
6ae2505 test(takeover): drive the finish fix flow end to end
8a252ec feat(devices): one uuid, one Miniserver: skip and report the duplicate
4a15b62 feat(config_flow): Miniserver replaced: replace the entry, never re-key an id
c25edbe feat(takeover): finish and rollback a takeover; report a vanished legacy entry
```

## 2. Verification (each command, last lines)

Run on the final tree of review round 2:

```
$ uv run --frozen pytest -q
472 snapshots passed.
1986 passed, 9 skipped, 7 warnings in 318.08s (0:05:18)

$ uv run --frozen python scripts/check_coverage.py
100 % file diagnostics.py: enforced
Coverage gate passed for 62 modules.

$ uv run --frozen ruff check . && uv run --frozen ruff format --check .
All checks passed!
180 files already formatted

$ uv run --frozen mypy
Success: no issues found in 181 source files

$ uv run --frozen python scripts/build_strings.py --check
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date

$ uv run --frozen prek run --all-files
(all hooks Passed or Skipped; last ones:)
guard parity (scripts/guard/* against PARITY.sha256).......................Passed
agent files in sync with AGENTS.md.........................................Passed
agent files meta test.....................................................Passed
pytest (fast subset, no network)..........................................Passed

# HA matrix (README §4.6): the local venv for the floor, HA 2026.11 = the
# hacs.json floor itself, so the floor row is the whole local matrix.
$ scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q
OK: aioloxone resolves to the ../aioloxone checkout at a6c021f2… == ~/github/aioloxone@main
472 snapshots passed.
1986 passed, 9 skipped, 8 warnings in 329.28s (0:05:29)
```

## 3. Round 1 — mutation proofs recorded during implementation

Each defect below was reintroduced in the working tree, the named test was
observed red, and the defect was edited out again (by hand — no
`git checkout`/`git restore`). `-False` is the plugin's dev-mode param.

| # | Defect reintroduced | Failing test(s) — observed line |
|---|---|---|
| 1 | adoption moves **devices before entities** | `tests/takeover/test_adopt.py::test_adoption_completes_the_takeover[legacy_v5-False]` — `AssertionError: assert set() == {'switch.inte…: no_plan_row'}` (the entities are deleted with the legacy entry, so no plan is left) |
| 2 | rollback restores devices **without the snapshot's foreign identifiers** (rebuilt set) | `test_rollback_flow_restores_the_pre_takeover_registries_exactly` — `:190: assert 'abort' == 'create_entry'`; `test_the_new_entry_says_rollback_before_the_legacy_entry_loads` — `:241: assert [] == [('rollback', …)]` |
| 3 | reconfigure: no replace path on a **serial mismatch** (guard removed) | `test_reconfigure.py::test_reconfigure_offers_replacement_for_another_miniserver` — `assert <FlowResultType.ABORT> is <FlowResultType.FORM>`; `test_reconfigure_replacement_aborts_when_the_new_serial_is_taken` — `KeyError: 'step_id'` |
| 4 | finish ignores the **still-linked** re-check | `test_finish.py::test_finish_refuses_while_a_record_still_lives_under_the_legacy_entry` — `AssertionError: assert 'form' == 'abort'` |
| 5 | the snapshot is deleted **without the owner's tick** | `test_finish_removes_the_legacy_entry_and_everything_moved_survives` — `assert None is not None` (default keep broken) |
| 6 | `refresh.async_keep(bare_id)` instead of `[issue_id]` (core iterates the str) | `test_rollback.py::test_an_unanswerable_probe_keeps_the_standing_card` — `AssertionError: assert ('loxone_miniserver', 'takeover_rollback_01M…') in {…only the finish card…}` |
| 7 | the duplicate-uuid guard is removed (second entry **lets it through**) | `test_duplicate_uuid.py::test_the_second_entry_skips_a_uuid_the_first_entry_owns` — `assert None is not None` (the stolen record); `…card_retires_when_the_clash_goes_away` — `AssertionError: … duplicate_uuid_across_miniservers_… in {}` |
| 8 | `GATE_CLOSED_PHASES` without `finished` (post-finish refresh cancelled) | `test_finish_removes_the_legacy_entry_and_everything_moved_survives` — `AssertionError: assert ('loxone_miniserver', 'takeover_rollback_01M…') not in {…translation_key='takeover_rollback'…}` — the rollback card survives the finish (the assert exists *because* the mutation found the gap, `232e8fa`) |
| 9 | the replace path **keeps the old entry** | `test_reconfigure_replacement_creates_a_new_entry_and_removes_the_old` — `assert 2 == 1` |
| 10 | the rollback flow trusts its card, no **legacy-code** re-check | `test_rollback_by_hand_is_refused_once_the_legacy_code_is_gone` — `assert 'form' == 'abort'` (the `232e8fa` test exists for this branch) |
| 11 | finish offered by hand on a **missing legacy entry** | `test_finish_is_not_offered_on_a_disabled_or_missing_legacy_entry_by_hand` — AttributeError (500) where an abort was asserted |
| 12 | `replaced_confirm` **trusts the earlier probe** (no re-validation) | `test_reconfigure_replacement_shows_the_form_again_when_the_answer_is_stale` — `AttributeError: 'dict' object has no attribute 'serial'` past the point where the form must be re-shown (`232e8fa`, covers `config_flow.py`) |

Round 1 also claimed a mutation of the alias-release ordering; that row is
withdrawn — review round 2 proved the release was incomplete (§4, H2) and the
current, real proof is the H2 line there. Entities move before devices in both
adoption and rollback (owner ruling in the `rollback.py` module docstring and
`docs/decisions/C.4-rollback.md`); the adoption order is what row 1 proves.

## 4. Review round 2 — findings, changes, and the real failing lines

The review (`../C.4-review.md`) returned NOT-READY with H1, H2, M1–M5, L1–L7.
Every fix below was proven by editing the defect back in, watching the named
test fail, and editing it out again; the observed failing line is pasted.
Owner decisions Q1–Q5 (§5) landed in the same round.

| Item | Change | Commit | Observed failing line with the defect back in |
|---|---|---|---|
| H1 | rollback resolves each record by the snapshot's registry `id` (never the entity id) and restores a renamed record's snapshot `entity_id` | `5ba9bfd` | `AssertionError: the renamed record was deleted instead of moved back: sensor.owner_renamed_after_takeover` |
| M2 | the rollback fix flow re-opens when the phase already says `rollback` (a stopped rollback is retryable from the card) | `1580242` | `assert 'abort' == 'form'` |
| M3 | phase `rollback` is written **before** step 2's disable, marking every stop after it; setup in phase `rollback` re-adopts forward | `1580242` | `AssertionError: assert 'done' == 'rollback'` |
| H2 | the legacy namespace is released **again** right before step 5: step 2's unload re-runs C.6's alias reassessment, which re-registers what step 1 removed while a second taken-over entry wants the compat surface (probe P10) | `9e98af9` | `assert [True] == [False]` (the legacy stub registered its real handlers only when it had the namespace) |
| M4 | the two late-mood-line gates in `adopt.py` judged only `phase == done`, so the first mood list after a finish judged nothing and its row died unseen; both now accept every report-closing phase (`done` **or** `finished`, `GATE_CLOSED_PHASES`) | `32b5201` | `AssertionError: assert 'scene.kitchen_loft: no_plan_row' in []` |
| M5 | refusal lines whose record or legacy entry is gone are dropped, not listed: a probe answers `none` where the old code reported a stale line | `f4881f1` | `AssertionError: assert '00000000-000…hild devices)' == 'none'` |
| M1 / Q5 | `async_step_replace` removes the gone Miniserver's entry **before** the create (core schedules the created entry's setup immediately, so a remove-after-create plans the new entry while the old one still holds every uuid: duplicate-guard refusals naming an entry about to be gone); safety net kept idempotent by asking the registry | `371cb64`, `def32bb` | `assert ['duplicate_u…1/press', …] == []` with a `duplicate_uuid_across_miniservers_…_…00000000-0000-0000-0000000000001001` card standing, and `assert '01M84WX407Q0YEC9G5ZXYWZM6V' != '…'` (the old entry still present); `def32bb` fixes the coverage gate the safety net's bookkeeping broke: `99.69 % config_flow.py (needs 100 %)` |
| Q2 | `takeover_finish` is offered only while no `takeover_review` issue is open; the review's Submit re-runs the C.4 refresh so the card appears the moment the last review closes | `c85be1f` | `AssertionError: assert ('loxone_miniserver', 'takeover_finish_…') not in issues` (card stood while the review was open); without the Submit refresh the owner hits `Error: 400, {"message":"issue id takeover_finish_… is not found"}` |
| L5 | the finish confirmation refreshes right after `_set_phase(FINISHED)`, so both cards retire without waiting for a reload | `c85be1f` | `assert ('loxone_miniserver', 'takeover_finish_…') not in issues` |
| Q4 / L6 | a merged rollback keeps the entry that predates the takeover (record cleared, plain entry, cards retired — the refresh now runs for plain entries too) and restores a legacy entry the owner had disabled **disabled** (flow records `legacy_disabled_by`; the entry's state is settled before the records come back, so core never rewrites the owner's disabled settings) | `c85be1f` | `assert None is not None` (at `assert kept is not None` — the entry had been removed) and `AssertionError: assert None is <ConfigEntryDisabler.USER: 'user'>` (the pre-disabled entry came back enabled) |
| L1 | the rollback card's phase/state is pinned as the literal `[("rollback", ConfigEntryState.LOADED)]` | `c85be1f` | `assert [('rolling_ba…')] == [('rollback', <ConfigEntryState.LOADED: 'loaded'>)]` |
| L2 | round-trip exclusions tightened to `modified_at`+`object_id_base` (entities) and `modified_at` (devices); the test user-disables `light.dimmer_1` post-takeover and pins it comes back disabled | `c85be1f` | `AssertionError: entity light.dimmer_1: {'disabled_by': ('user', None)}` on both fixture variants |
| L3 | new test drives `async_finish_after_platforms` directly: the first adoption report itself opens the review before the automation scan runs (the `not_continued` clause in `adopt.py` closes the K-17 gate window) | `c85be1f` | `assert ('loxone_miniserver', 'takeover_review_…') in …issues` (no card stood when the scan ran) |
| L4 | texts corrected to what the flows do: snapshot = audit trail after the old entry is gone; finish card says finish-by-removing and points at Fix; merged/disabled exceptions and "automations on `loxone_miniserver` stop working" in the rollback wordings; `replaced_confirm` says the old entry is removed and ids continue | `c85be1f` | text-only (pinned indirectly by the flows' abort/step assertions; no invented behaviour) |
| L7 | this report rewritten: describes only the tree, no round-1 claims the tree cannot show | this commit | — |

## 5. Owner decisions (Q1–Q5, answered in the review)

* **Q1** — `object_id_base` churn on rollback is **accepted** as-is: core
  re-derives it at platform re-registration (`entity_registry.py:1651`,
  `:1726`), the public `async_update_entity` cannot clear it, and the
  effective `entity_id` slug is byte-identical in the observed cases. It is
  excluded in `RESTORED_ENTITY_FIELDS` next to `modified_at`.
* **Q2** — the finish card is offered only after the review closed (§4).
  Open consequence, asked of the owner: a **merged** takeover's review keeps
  listing the merge-collision lines as long as the legacy entry exists, so
  its finish card never appears and removing the old entry by hand is the
  only finish route (§7).
* **Q3** — `{other_entry}` names the other entry's **title, else its id**
  (`devices.py:279`).
* **Q4** — a merged rollback keeps the pre-existing entry and restores the
  legacy `previous_disabler` (§4; record keys
  `TAKEOVER_KEY_MERGED_ENTRY`/`TAKEOVER_KEY_LEGACY_DISABLED_BY`).
* **Q5** — the replaced-same-project path removes the old entry **before**
  the new one sets up, so the copied project's entity ids and history
  continue (§4, M1).

## 6. How the `loxone` stub was built

`tests/fixtures/legacy_stub/loxone/` (test-only, copied into a temp
`custom_components` dir): `manifest.json` (domain `loxone`, version 5.0);
`config_flow.py` with `LegacyStubFlow` `VERSION = 5`, `MINOR_VERSION = 1` —
exactly the frozen fixtures' version, so `async_migrate` neither aborts on a
missing handler nor rewrites the data; `__init__.py` sets up and unloads
entries **without any network** and registers `loxone.event_websocket_command`
behind the *same* `hass.services.has_service(DOMAIN, …)` guard the legacy
integration uses — the guard is why rollback must own the namespace before the
legacy entry loads, and
`test_the_rollback_hands_the_legacy_namespace_back_before_the_legacy_entry_loads`
drives exactly that handover.

## 7. Deviations and open questions

1. **Rollback order** (entities before devices in both directions) is the
   owner ruling recorded in `rollback.py`'s module docstring and
   `docs/decisions/C.4-rollback.md`; adoption's order is the one with the
   provable deletion hazard (round 1, row 1).
2. **Merged-home finish dead-end (open, asked of the owner):** a merged
   takeover's review lists the merge-collision lines ("removed, the taken-over
   record continued in its place") as long as the legacy entry exists, so per
   Q2 the finish card never appears for that entry. Manual removal of the old
   entry is currently the only finish route. Options on the table: accept
   (finishing by hand is rare and harmless — the card retires with the
   record), or gate the finish card on review lines *other than* the
   collision lines.
3. **`async_on_create_entry` safety net on the replace flow** is not
   reachable-with-work today (the create step removes first); it is kept
   idempotent by asking the registry, and both sides of that question run on
   every replacement (`def32bb`).
4. `scripts/check-aioloxone-ref.sh` compares versions, not branches (a
   detached checkout of the tip says OK too) — noted for C.6/C.10 tooling.

## 8. Evidence tags

**[D] (core, read in 2026.11.0):** `async_get_or_create` reuses a
`(domain, platform, unique_id)` record and re-points it to the requesting
entry (`entity_registry.py:1640-1656`) — why the duplicate guard skips instead
of creating; the platform-move uniqueness check runs against the **old**
platform only (`:2147-2155`); creating an entry inside a reconfigure flow is
refused (`config_entries.py:3656-3660`) — why the replace is a nested flow;
`async_finish_flow` calls `async_on_create_entry` after `async_add`
(`:1943-1972`); `async_add` schedules the entry's setup immediately — why Q5
removes before the create; `async_clear_config_entry` deletes a removed
entry's registry records at remove time (with `async_update_entity` refusing
to link an entity to an unknown entry) — why no orphan-holder exemption
exists in `devices.py`; while a config entry is disabled core shows
`disabled_by=config_entry` on its records and the public
`async_update_entity` refuses non-derived values — the shape of the Q4
rollback onto a disabled entry; `async_set_disabled_by` awaits the (re-)setup.

**[R] (recorded decisions/spec):** alias-before-legacy-registration order and
the `has_service` guard (R8 §2.5, reproduced by the stub); replace-never-re-key
(`storage-layout.md` §4); copied-project uuid repetition (R8 §3, exercised by
the C.1 two-Miniserver fixture pair); rollback order and Q1–Q5 — this report
and the ADR.

**[O]:** every test value is read back from the fake Miniserver or the real
registries; the duplicate test's shared uuid
(`00000000-0000-0000-0000000000002001`) is a fixture constant.

**[I]:** none relied on. **Live checks:** none added — nothing here asserts
hardware behaviour; finish/rollback/replacement/guard are registry and flow
mechanics verified against core and the fake. `LIVE-CHECKS.md` gains no
`LC-C.4` entries (the claims are [D], [R] or [O] above).

For C.9 the wording hand-over is the ADR's last section. Nothing here is
pushed or merged.
