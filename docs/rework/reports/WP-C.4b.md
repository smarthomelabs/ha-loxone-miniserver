# WP-C.4b — takeover follow-ups: N2–N5, the C.9 scanner note, L7 docs

Branch `wp/C.4b-takeover-followups` (no pushes, no merges), worktree
`~/github/wt/C.4b/ha-loxone-miniserver`. Home Assistant **2026.11.0** (local
venv; test plugin `pytest-homeassistant` 2026.11.0 — the plugin version is the
HA it pins), `aioloxone==0.0.1` pinned in `manifest.json`, resolved from the
sibling checkout `../aioloxone` (floor row below). Date 2026-11-24. Sources:
WP-C.4 review round 2 (findings N2, N3, N4, N5, L7) and the WP-C.9 review
(scanner note, C.9). WP-C.7 reviews ran on another branch meanwhile, so
shared-file edits stayed small.

## 1. What changed

| Item | Change | Commit | Tests (path:line in the final tree) |
|---|---|---|---|
| C.9 | `_live_not_moved_lines` empties the stored collision list once the legacy entry is gone — the review's own text promises it closes itself, and per Q2 stored collisions past the entry they refer to kept the review open and the finish card away **for good**; while the legacy entry stands the lines stay and keep the review open (the merged-house pin at `tests/takeover/test_rollback.py:646-647` is deliberately unchanged) | `fcf413e` | `tests/takeover/test_scanner.py::test_collisions_leave_the_review_when_the_owner_removes_the_legacy_entry` (`:1330`) |
| N2 | a restart that stopped a rollback between step 5 and the removal: re-enabling the entry now **finishes step 6** instead of raising `takeover_blocked` — `async_finish_interrupted_rollback` (`takeover/rollback.py:432`) reached from the phase-`rollback` branch of `async_adopt_if_needed` (`takeover/adopt.py:704-716`); the removal cannot run under core's setup lock, so a plain entry unwinds the setup with the new translated `RollbackFinishingError` and the removal runs as a background task; a merged entry just loses its record and continues as a plain entry; `migration.md` §6 gained the recovery sentence (`docs/migration.md:184-186`) | `a7d6102` | `tests/takeover/test_rollback.py::test_re_enabling_the_entry_after_a_stop_at_step_five_finishes_the_rollback` (`:674`), `::test_re_enabling_a_merged_entry_after_a_stop_finishes_its_rollback_cleanup` (`:728`) |
| N3 | the replacement carries the area bookkeeping: `async_step_replace` reads the old entry's area store **before** the removal (`config_flow.py:476-478`) and `async_on_create_entry` saves it under the new entry id, so restored devices keep following Loxone room changes instead of reading as owner-placed | `f7dc539` | `tests/config_flow/test_reconfigure.py::test_reconfigure_replacement_carries_the_area_bookkeeping` (`:416`) |
| N4 | the decision for N4 is **naming, not carrying**: subentries would silently re-point value links at a box whose program may not have the same virtual inputs, so the fresh start stays — but `replaced_confirm` (en/de/nl/cs) and the migration guide now say outright that value links do not carry over and must be added again **(superseded by the owner's round-2 decision — the links are carried, §6)** | `6b01f6c` | `tests/config_flow/test_reconfigure.py::test_the_replacement_confirm_names_the_value_link_loss` (`:117`) |
| N5 | (a) `SOURCE_REPLACE` joins `_SOURCES_WINNING_OVER_PROGRESS`: the confirmed replacement wins over the new box's own pending `discovery_confirm` card (the usual state right after a hardware swap) and the create ends the card, instead of the nested flow dying `already_in_progress` **after** the confirm had logged in; (b) a serial another configured entry owns aborts `already_configured` in `_async_reconfigure_serial_changed`, **before** the confirm screen — no login, so no token orphaned on a box the owner did not adopt; the nested create's serial claim stays as the backstop for a serial claimed while the confirm page stands | `c5c16d5` | new: `test_reconfigure_replacement_wins_over_the_new_boxes_discovery_card` (`:207`), `test_reconfigure_replacement_aborts_when_the_serial_is_claimed_while_the_confirm_stands` (`:255`); retargeted (tightened): `test_reconfigure_replacement_aborts_when_the_new_serial_is_taken` (`:175`) now asserts the pre-confirm abort and `issued_tokens == ()` |
| L7 | `docs/rework/reports/WP-C.4.md`: dropped the nonexistent `entry_is_finished()`, dropped the repeated refuse-reason claim, fixed the inverted "stale sweep and scanner stay silent for finished entries" line (finished closes only the gate's phase arm; the issue arm and the scanner's review ownership stay live), fixed the repairs-registration line (lazy import on the first fix-flow request), and gave the M4 row its own change — the two `GATE_CLOSED_PHASES` gate edits (`32b5201`) — where it had described M5's. `docs/decisions/C.4-rollback.md`: records Q1–Q5; replaces the pre-Q5 replace order and the different-project premise with what ships (remove-before-create, the documented neither-entry window, N3/N4/N5 rulings); drops the round-1-refuted adoption-path seam for the C.3 step-1b rule that closes it; states the Q2 finish rule; adds the N2 recovery; refreshes the C.9 wording hand-over | `5d2b878`, `ba87801` | — (docs only; no code change per L7) |

User-visible follow-through in the same commits: `CHANGELOG.md` "Takeover
follow-ups (WP-C.4b…)" bullet (`:818`), `docs/migration.md` §6 recovery
sentence and the replacement table line, `docs/integration.md` reconfigure
paragraph (`:84`). **New text key:** `rollback_finishing` (the translated
exception behind `RollbackFinishingError`) in
`strings/{en,de,nl,cs}/exceptions.json` and the generated
`strings.json`/`translations/`.

Commits (`git log --oneline main..HEAD`):

```
ba87801 docs(takeover): record Q1-Q5 and the round-2 rulings in the C.4 ADR
5d2b878 docs(rework): correct the WP-C.4 report against the tree (L7)
c5c16d5 fix(config-flow): settle the replacement against the new box's own flows
6b01f6c fix(config-flow): name the value-link loss in the replacement confirmation
f7dc539 fix(config-flow): carry the area bookkeeping over a Miniserver replacement
a7d6102 fix(takeover): finish a stopped rollback when the owner re-enables the entry
fcf413e fix(takeover): drop stored collisions once the legacy entry is gone
```

## 2. Verification (each command, last lines)

Run on the final tree (all seven commits in):

```
$ uv run --frozen pytest -q
472 snapshots passed.
2031 passed, 4 skipped, 7 warnings in 324.57s (0:05:24)

$ uv run --frozen python scripts/check_coverage.py
100 % file diagnostics.py: enforced
Coverage gate passed for 62 modules.
(config_flow.py too: 100 %, no missing lines, no partial branches —
checked in coverage.json after the N5 edits)

$ uv run --frozen ruff check . && uv run --frozen ruff format --check .
All checks passed!
186 files already formatted

$ uv run --frozen mypy
Success: no issues found in 187 source files

$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current

$ uv run --frozen prek run --all-files
(all hooks Passed or Skipped; last ones:)
protected files (owner-only list, licence, policy, released CHANGELOG).......Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).........Passed
guard parity (scripts/guard/* against PARITY.sha256)........................Passed
agent files in sync with AGENTS.md..........................................Passed
agent files meta test.......................................................Passed
pytest (fast subset, no network)............................................Passed

# HA matrix (README §4.6): the local venv for the floor, HA 2026.11 = the
# hacs.json floor itself, so the floor row is the whole local matrix.
$ scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q
OK: aioloxone resolves to ~/github/wt/C.4b/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == ~/github/aioloxone@main
   (the script prints absolute paths; shortened to ~ here and in §6 — round-1 finding L4)
472 snapshots passed.
2031 passed, 4 skipped, 8 warnings in 329.49s (0:05:29)
```

## 3. Non-vacuity proofs (defect back in → observed red → edited out by hand)

Each defect was reintroduced in the working tree, the named test watched red
(line pasted), and the fix edited back in place (no `git checkout`/`git
restore`); the tree returned byte-identical (`git status` empty at the end of
each round). `-False` is the plugin's dev-mode param.

| Item | Defect reintroduced | Failing test — observed line |
|---|---|---|
| C.9 | `if legacy is None: return collisions` (stored collisions pass through unconditionally — the WP-C.9 note) | `test_collisions_leave_the_review_when_the_owner_removes_the_legacy_entry` — `AssertionError: assert 'light.fresh_... in its place' == 'none'` (`+ light.fresh_dimmer: removed, the taken-over record continued in its place`) |
| N2 | phase-`rollback` recovery branch removed from `async_adopt_if_needed` | `test_re_enabling_the_entry_after_a_stop_at_step_five_finishes_the_rollback[legacy_v5-False]` — `test_rollback.py:713: AssertionError: assert <ConfigEntry entry_id=01M87… version=1 domain=loxone_miniserver title=Test Miniserver state=ConfigEntryState.SETUP_ERROR unique_id=504F94000001> is None` (setup raised `TakeoverBlockedError` instead); `test_re_enabling_a_merged_entry_after_a_stop_finishes_its_rollback_cleanup[legacy_v5-False]` — `test_rollback.py:787: AssertionError: assert <ConfigEntryState.SETUP_ERROR: 'setup_error'> is <ConfigEntryState.LOADED: 'loaded'>` |
| N3 | the carry-over read neutralised (`self._carried_areas = None`) | `test_reconfigure_replacement_carries_the_area_bookkeeping` — `AssertionError: assert None == {'applied': {'12b6cd45a835652018ad4635335d1429': 'hallway'}}` (the new entry's store empty, probe P15's 6→0 again) |
| N4 | the sentence deleted from `strings/en/config_reconfigure.json` | `test_the_replacement_confirm_names_the_value_link_loss` — `AssertionError: assert 'value links do not carry over' in 'A different Miniserver answered at the new address: …'` |
| N5a | `SOURCE_REPLACE` removed from `_SOURCES_WINNING_OVER_PROGRESS` | `test_reconfigure_replacement_wins_over_the_new_boxes_discovery_card` — `assert 'already_in_progress' == 'replaced'` |
| N5b | the pre-confirm serial check deleted from `_async_reconfigure_serial_changed` | `test_reconfigure_replacement_aborts_when_the_new_serial_is_taken` — `assert <FlowResultType.FORM: 'form'> is <FlowResultType.ABORT: 'abort'>` (the confirm screen shown for a serial already owned) |

No existing test was loosened. The only retargeted test is
`test_reconfigure_replacement_aborts_when_the_new_serial_is_taken`, which
moved from asserting the post-login abort to the stricter pre-confirm abort
plus "no token was issued" — a tightening (finding N5b).

## 4. Evidence

**[D] (core, read in 2026.11.0):** setup holds the entry's setup lock and
`async_remove` waits for exactly that lock (`config_entries.py`
`async_setup_locked` `:1085-1102`, `_async_remove` `:2405-2419`) — why N2
unwinds the setup and removes via a background task; `async_unload` cancels
the scheduled retry before `async_remove` clears the entry (`:1129-1139`) —
why the retry can never race it; creating an entry inside a reconfigure flow
is refused (`:3656-3660`) — the nested `replace` flow (unchanged, cited for
the N5 edits' context); discovery flows de-duplicate per unique id
(`helpers/discovery_flow.py:38-82`) — the only card kinds N5a lets win.

**[R]:** owner decisions Q1–Q5 (`docs/decisions/C.4-rollback.md`, recorded
there in this WP); the N4 "name, do not carry" ruling (this report §1); the
merged-review collision pin while the legacy entry stands (WP-C.4 review r2,
P11 semantics).

**[O]:** every asserted value is read back from the fake Miniserver, the real
registries or the flow results; fixture serials only (`504F940000xx`).

**[I]:** none relied on. **Live checks:** none added and none needed — every
claim here is flow, registry or text mechanics verified against core and the
fake; no hardware behaviour is asserted.

## 5. Deviations and notes

1. **N4 resolved by wording** (owner call, §1): carrying subentries was the
   alternative in the review; rejected because it re-pointes links blindly.
   **Round 2 reversed this ruling** — the owner decided the links are carried
   (§6); the blind-repoint concern is answered by the dead-link behaviour
   (a link the new box does not report sends nothing and stays editable).
2. **N2 removal via background task**: a visible consequence is one warning
   that setup ended with `RollbackFinishingError` (translated,
   `rollback_finishing`) while the removal completes outside the lock; the
   merged case never unloads at all.
3. **C.9 keeps the merged-house behaviour on purpose**: while the legacy
   entry stands the collisions still hold the review open (Q2's documented
   consequence, `docs/decisions/C.4-rollback.md` Open edges); only the
   after-removal dead end is fixed.
4. The floor row is the whole local matrix (HA 2026.11 = the `hacs.json`
   floor); CI runs the rows in `docs/development.md`.

## 6. Review round 2 — fix round (H1, M1, N4-owner, L2–L5)

Round-1 review of this branch (`C.4b-review.md`, outside the repo) plus the
owner's decision on N4. Date 2026-11-25, HA 2026.11.0, same worktree. Every
item: defect hand-edited in → named test watched red (real line below) → fix
edited back; no existing test loosened; one small commit per item.

| Finding | Fix | Commit | New/pinned tests |
|---|---|---|---|
| **H1** (HIGH) an interrupted rollback (crash mid moves-back) was silently *finished* on the next boot — records under the entry deleted-ish paths, review card back as if done | new predicate `async_rollback_moves_back_complete` (`takeover/rollback.py`, checks every snapshot entity by registry id/unique id and every snapshot device against the entry, and needs the snapshot); one gate `_async_interrupted_rollback_recovery` in `takeover/adopt.py` covers both the plain and the merged finish; an unfinished moves-back keeps `takeover_blocked` + `SETUP_ERROR` and **touches nothing**; strings/`migration.md` §6/CHANGELOG reworded: recovery = re-enable **this** entry and reload, never the old one | `9a00c9d` | `test_a_cut_rollback_never_deletes_the_records_still_under_the_entry` (cuts P17 `after_step_two`/`mid_entities`/`after_entities`, plain house: all records alive incl. `deleted_entities`, phase stays `rollback`, forward recovery via reload → LOADED + rollback card), `test_a_cut_merged_rollback_keeps_its_record_while_records_stay_under_the_entry` (P18 twin), `test_the_rollback_abort_sends_the_owner_to_this_entry_not_the_old_one` |
| **M1** the restart-recovery sentence only sat in the abort text, not on the card the owner actually reads | added to the `takeover_rollback` issue **description** (en/de/nl/cs), regenerated translations | `3ef406a` | `test_the_rollback_card_itself_carries_the_restart_recovery` (pins "enable this entry again, never the old one" in the description) |
| **N4** owner decision: value links **do** carry across a replacement, reversing round 1's "name, do not carry" | `_ReplacePlan` gained `subentries`; the confirm step copies them verbatim **including `subentry_id`** (core keeps a passed id [D 2026.11.0, `config_entries.py:527-531`]), so link sensors keep their unique ids `<uuid>-link_<subentry_id>`; a link whose virtual input the new box does not report sends nothing and stays on the entry for reconfigure (`value_links.async_setup_value_links` already skips dead targets); `replaced_confirm` text (en/de/nl/cs), `migration.md`, `integration.md`, CHANGELOG, ADR updated | `215d9af` | `test_reconfigure_replacement_carries_the_value_links` (real `ConfigSubentry` over a real replace: same subentry id + data under the new entry, link sensor keeps its entity id and `config_subentry_id`, survives registry cleanup); wording test **retargeted by the owner's decision** (not loosened): `test_the_replacement_confirm_says_what_becomes_of_a_carried_value_link` |
| **L5** the confirm step logged into a box whose serial got claimed while the page stood, and only then aborted — a token orphaned on a box the owner did not adopt | re-check `_entry_with_serial(self._replacement_serial)` **before** `_async_validate` in `async_step_replaced_confirm`; the create's claim stays the backstop | `570ed1f`, `d17bfbc` | tightened (not loosened): `test_reconfigure_replacement_aborts_when_the_serial_is_claimed_while_the_confirm_stands` now also asserts `other.fake.issued_tokens == ()`; new: `test_reconfigure_replacement_aborts_when_the_serial_is_claimed_during_the_confirm_login` (competing entry lands one loop iteration into the login's socket I/O — deterministic, stable over ten runs — the backstop claim catches it and the confirm **relays** `already_configured`) |
| **L2** the N3 docstring claimed "nothing races this write" — no ordering is guaranteed (core schedules the created entry's setup without awaiting it before the hook) | claim withdrawn; the real safety noted (the area pass persists only when it moved a device; devices back carrying an area read owner-placed against an empty record); observable contract pinned: the carry is a snapshot, **a pending room change applies from the next structure-change or reload pass**; `integration.md` + ADR say the same | `33e42f0` | `test_reconfigure_replacement_applies_a_pending_room_change_on_the_next_reload` (record says machine-placed in "Old Room", Loxone room differs: right after the replace the area and the carried record still say Old Room; after reload §1.4 ran and the room won, record updated) |
| **L3** the ADR called the neither-entry window "accepted by the owner" — it was the reviewer's round-2 judgement | ADR re-attributed | `678f282` | docs only |
| **L4** this report's floor row printed absolute home-directory paths | scrubbed to `~` (above and below) | this commit | — |

**H1 safety choice:** the gate keeps `takeover_blocked` rather than re-running
adoption steps 3–4 from setup — the rollback is the owner's confirmed act, so
finishing it is not a setup side effect; the blocked path touches nothing and
the documented recovery (enable this entry, reload) re-arms the rollback card.

Non-vacuity — the observed red lines (defect in, everything else unchanged):

```
# H1: predicate bypassed (`if True:` where the completeness check runs)
FAILED tests/takeover/test_rollback.py::test_a_cut_rollback_never_deletes_the_records_still_under_the_entry[legacy_v5-after_step_two-False] - AssertionError: assert None is not None
FAILED tests/takeover/test_rollback.py::test_a_cut_merged_rollback_keeps_its_record_while_records_stay_under_the_entry[legacy_v5-False] - AssertionError: assert <ConfigEntryState.LOADED: 'loaded'> is <ConfigEntryState.SETUP_ERROR: 'setup_error'>
# N4: plan built with subentries=()
FAILED tests/config_flow/test_reconfigure.py::test_reconfigure_replacement_carries_the_value_links - assert 0 == 1
 +  where 0 = len([])
# L5: pre-login check removed
FAILED tests/config_flow/test_reconfigure.py::test_reconfigure_replacement_aborts_when_the_serial_is_claimed_while_the_confirm_stands
 -  assert () != (<token elided here on purpose — the fake's issued token appears in the real traceback>,) [1 failed]
# L5 backstop: relay replaced by an unconditional `replaced`
FAILED tests/config_flow/test_reconfigure.py::test_reconfigure_replacement_aborts_when_the_serial_is_claimed_during_the_confirm_login
 -  already_configured
 +  replaced
# L2: N3/L2 carry neutralised (`self._carried_areas = None`)
FAILED tests/config_flow/test_reconfigure.py::test_reconfigure_replacement_applies_a_pending_room_change_on_the_next_reload - assert None is not None
FAILED tests/config_flow/test_reconfigure.py::test_reconfigure_replacement_carries_the_area_bookkeeping - AssertionError: assert None == {'applied': {'…': 'hallway'}}
```

Verification on the final tree (all round-2 commits in; round-1 §2 stays valid
history — test counts grew 2031 → 2040):

```
$ uv run --frozen pytest -q
472 snapshots passed.
2040 passed, 4 skipped, 7 warnings in 340.63s (0:05:40)

$ uv run --frozen python scripts/check_coverage.py
Coverage gate passed for 62 modules.
(config_flow.py back to 100 %, no missing lines or partial branches — the
L5 relay line lost its only cover and got a real one, see the backstop test)

$ uv run --frozen ruff check . && uv run --frozen ruff format --check .
All checks passed!
186 files already formatted

$ uv run --frozen mypy
Success: no issues found in 187 source files

$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date
$ uv run --frozen python scripts/gen_entity_names.py --check
entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check
docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check
docs/compatibility.md is current

$ uv run --frozen prek run --all-files
check for added large files..................................................................Passed
detect private key...........................................................................Passed
fix end of files / trim trailing whitespace.................................................Passed
ruff check / ruff format......................................................................Passed
Detect hardcoded secrets.....................................................................Passed
mypy --strict................................................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).......................Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).........................Passed
guard parity (scripts/guard/* against PARITY.sha256).........................................Passed
agent files in sync with AGENTS.md / agent files meta test..................................Passed
pytest (fast subset, no network).............................................................Passed
(all hooks Passed or Skipped; check yaml/json/toml and the discovery hooks skipped — no
matching files changed in round 2)

$ scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q
OK: aioloxone resolves to ~/github/wt/C.4b/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == ~/github/aioloxone@main
472 snapshots passed.
2040 passed, 4 skipped, 8 warnings in 342.85s (0:05:42)
```

Commits (new on top of §1's):

```
d17bfbc test(config-flow): pin the create-claim backstop the confirm step relays
678f282 docs(decisions): attribute the replaced-entry window to review r2, not the owner
33e42f0 docs(config-flow): state the area-carry timing contract instead of a no-race claim
570ed1f fix(config-flow): settle a claimed serial before the confirm step logs in
215d9af feat(config-flow): carry the owner's value links across a Miniserver replacement
3ef406a fix(takeover): put the rollback restart recovery where the owner can read it
9a00c9d fix(takeover): finish an interrupted rollback only when the moves back ran to the end
(+ this docs commit)
```


Nothing here is pushed or merged.
