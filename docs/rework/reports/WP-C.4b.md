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
| N4 | the decision for N4 is **naming, not carrying**: subentries would silently re-point value links at a box whose program may not have the same virtual inputs, so the fresh start stays — but `replaced_confirm` (en/de/nl/cs) and the migration guide now say outright that value links do not carry over and must be added again | `6b01f6c` | `tests/config_flow/test_reconfigure.py::test_the_replacement_confirm_names_the_value_link_loss` (`:117`) |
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
OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/C.4b/aioloxone at a6c021f2a6afff9303f864f77782b7f6ca0bf959 == /Users/alexandergeeraerts/github/aioloxone@main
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

Nothing here is pushed or merged.
