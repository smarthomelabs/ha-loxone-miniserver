# WP P.23b — shrink the core pull request 1 export (brief: `wt/opencode/P.23b-prompt.md`)

Branch `wp/P.23b-core-scope`, base `5133a1a` (after WP-P.23a), head `940240f`.
Goal: PR 1 = setup + hub + Switch/TimedSwitch with reauth, one commit per
step, and the exported tests alone at Home Assistant's coverage bar.

## Commits (6 steps)

|Step|Commit|Cut|
|---|---|---|
|1|`6274cd3` `config flow: answer reauth in core PR 1`|B3: `async_step_reauth`, `async_step_reauth_confirm`, `_without_token` scheduled onto row 1; 4 reauth tests ported; `_async_claim_serial` branch marks itself `# feature: async_step_reauth`; `strings_overrides` block added (PRs 1–24 ship a `miniserver_replaced` message without the row-25 pointer).|
|2|`129ba99` `devices: suggest the room area in core PR 1`|M3: `control_device_info` sets `suggested_area` through the `USE_ROOM_AREA` flag; the §1.4 area pass (`async_apply_room_areas`, `async_seed_room_areas`, `_async_apply_area_pass`) moves to its row.|
|3|`8626acf` `switch: ship only Switch and TimedSwitch rows in core PR 1`|M2 #4, M5, M4: only the two rows, `_unknown`/`_no_command` defaults, empty `SHARED_ATTRIBUTES`, countdown attrs + lock attrs leave with the diagnostics row.|
|4|`ceb765c` `platform setup: keep later-row machinery out of core PR 1`|M2 #5–12: takeover review plumbing, unplanned reasons past NOT_WANTED, duplicate-uuid hook branches and the rest marked to their rows.|
|5|`c7beab8` `export: prune the strings core pull request 1 never reaches`|Minor 3/6: `config.flow_title` and nested `issues.<key>.fix_flow` children keyed against identifiers the exported code spells (144 → 131 `strings.json` lines, `icons.json` `{}`); firmware message fills `{minimum_firmware}` at the raise; quality-scale raise check recognises the `exceptions.py` pattern.|
|6|`940240f` `tests: bring core pull request 1's exports to Home Assistant's bar`|Synthetic options flow ends with a created entry (the core harness refuses the invented `options.abort.synthetic`); step-6 tests below; CHANGELOG step-6 bullets.|

## Size of the PR 1 export (component `.py`, `wc -l`)

`3748` (P.23a) → `3443` (steps 1–2) → `2752` (step 4) → **`2756`** (HEAD; +4
for the floor join). Code-only (no docstrings, comments or blanks, tokenised):
**1307** — under the brief's 1,500–1,800 estimate because that range counted
docstrings as code; P.23c trims comment prose further. `strings.json` 131
lines / 58 messages, `icons.json` `{}`.

## Coverage of the export, by the exported tests alone (stub core tree)

Before (P.23 dry-run, `wt/P.0/reports/P.23-core-dryrun.md` — that export
still shipped the later-row modules, 1279 statements): **TOTAL 76 %**.
After (HEAD export, 787 statements, 75 tests, all ≥95 %):

```
file                 stmts  miss   cov  missing
__init__.py             78     0 100.0%  -
commands.py             61     3  95.1%  179, 209, 210
config_flow.py         131     0 100.0%  -
const.py                25     0 100.0%  -
devices.py              45     0 100.0%  -
entity.py              132     6  95.5%  202, 219, 229, 285, 299, 320
entry.py                82     0 100.0%  -
exceptions.py           15     0 100.0%  -
platform_setup.py       63     0 100.0%  -
registry.py             46     0 100.0%  -
runtime.py              29     0 100.0%  -
serial.py                7     0 100.0%  -
switch.py               63     3  95.2%  146, 151, 152
unique_ids.py           10     0 100.0%  -
TOTAL                  787    12  98.5%
```

New tests (all in the row-1 files `test_switch.py`, `test_init.py`):

- `test_switch.py` — timed-switch rows (countdown-only read incl. −1,
  per-kind turn-on verbs `pulse`/`on`, unknown-kind refusal naming
  `isStairwayLs`), the confirmed-state seed, and the command-error
  translations through a device that fails every command
  (`control_locked`, `control_read_only`, `command_argument_invalid`,
  `not_connected`, `command_failed`, and `command_timeout` through a fake
  with a 0.1 s watchdog and `Fault.NO_REPLIES`; no state moves on a missing
  reply).
- `test_init.py` — replaced card (`miniserver_replaced`) and firmware floor
  (`firmware_unsupported` + `minimum_firmware` "10.2.0") setup failures; the
  three removal paths (no token → no second session, stored token → its
  kill-token session, refusing device → debug + ledger drop); the
  unreadable stored token (debug, password login); `TokenChanged` →
  `entry.data`; `set_last_modified` → `StructureChanged` → adopted
  structure; the quiet session end; direct tests of the public plan and
  identity primitives (`primary`, `PlannedEntity`, `plan_entities`,
  `plan_entry`, `ControlSchema` gates incl. sub-control refusal,
  `is_unmatched`, `device_control` parent ride, `strip_device_prefix`,
  `same_serial`, empty runtime plan).

## Lines still open, with the reason (not contortions)

- `commands.py:179` — `verify=False` rewrite; PR 1 has no `verify=False`
  caller (read-back verify is always on for the two rows).
- `commands.py:209-210` — the `loxone_command` decorator's `except` clause;
  every PR 1 turn-on/turn-off builder is a constant verb
  (`command_on`/`command_off`/`pulse`), so nothing between the decorator and
  `async_send` can raise a `LoxoneError` (the builder-raised case needs a
  platform whose builder validates — a later row).
- `entity.py:202/219/229` — sub-control name strip, `entry` property and
  `described_value`: no PR 1 caller (both rows read `is_on_fn`/`values`).
- `entity.py:285` — snapshot seed at add: entities are added during the
  platform forward, before `start_updates()` sets the first `CONNECTED`, so
  `snapshot()` is `None` at add on this HA/library pairing; the observed
  seed comes from the fake's first delivery (covered).
- `entity.py:299` — `async_entity_id_changed`: the entity registry of this
  HA version never calls it (string absent from `entity_registry.py`
  source); dead until 2027.11.
- `entity.py:320` — lock push with no state change: HA suppresses identical
  state writes and the lock is not a PR 1 attribute, so no bus oracle
  exists — a test here would be vacuous (rule 5).
- `switch.py:146/151-152` — `_unknown`/`_no_command` sentinels; the twin
  test lives in `tests/platforms` (custom suite): PR 1's two rows always
  override both.

## Non-vacuity proofs (rule 5)

Step 6 flips, each in `integration/`, rebuilt with `scripts/build_custom.py`,
targeted `tests_core` run, then restored (tree verified clean via
`git status` + the prek generated-build check):

- `if not same_serial(...)` disabled → `test_a_replaced_miniserver_fails_setup_under_its_own_key` FAILS.
- `async_remove_entry` no-token early return disabled → `test_removal_without_a_token_builds_no_session` FAILS (`calls == 2`).
- `timed_switch_turn_on` unknown-kind refusal disabled → `test_a_timed_switch_of_unknown_kind_refuses_turn_on` FAILS (DID NOT RAISE).

Step 5 proofs are named in its CHANGELOG bullet
(`test_real_pr1_drops_the_strings_no_exported_step_reaches`,
`test_strings_subset_keeps_exactly_what_pr1_uses`,
`test_title_placeholders_imply_flow_title`). The synthetic-flow fix is
verified by the row-1 options-hook test passing 4/4 in the stub core tree
(it was the dry-run's single error).

## 29-row export sweep (HEAD, `--with-closure`)

Rows 1–3, 5–29 export (exit 0); every "submission: NOT READY - N rules" line
is the `brands` todo (row ≥ 20 adds the other declared-tier todos as their
rows' rules are still `todo` at export time) — expected, unchanged from
base. **Row 4 fails with the pre-existing `ExportError`**
(`health.py:150: translation_key 'auth_errors' is not in strings.json
entity.sensor`), proven at base in the P.23a report; not this WP's to fix.
P.23b changed every exportable row, 1–3 and 5–29. All inherit the PR 1 reauth
flow, its tests and the `reauthentication-flow: done` claim. The firmware
wording follows its exception and issue keys. Row 21 and later also carry
the switch attributes snapshot split. Row 4 still fails to export.

## Gates (pinned HA versions, `--frozen`)

- `uv run --frozen pytest -q` → 2478 passed, 5 skipped (472 snapshots).
- `scripts/check_coverage.py` → gate passed for 71 modules.
- `uv run --frozen mypy` → clean, 236 files; `prek run --all-files` → all hooks pass.
- Stub core tree (`scripts/export_core.py --pr 1` + translations/en.json):
  75 passed, coverage table above.

## Notes for P.23c / the owner

- The ported-docs line `docs` says firmware "10.2" where the constant joins
  "10.2.0"; wording belongs to the docs pass.
- `docs/core/export-map.yaml` row 4's `health.py` strings key still needs
  its owner fix before row 4 is submittable.
- The three flips above are the named proofs for the PR text of this commit.

WP P.23b STATUS: DONE | head 940240f | report docs/rework/reports/WP-P.23b.md | PR 1 export 2756 lines (1307 code-only), exported tests alone at 98.5 % with every file ≥95 %; all gates green.

## Fix round P.23b2

| Review item | Commit | Work |
|---|---|---|
| Major 1 | `5a1a4a7` and `3ae3926` | Prune issues by create sites and entity strings by translation sites. The reload aborts follow exported step definitions. Secured keys follow their command rows, and PR 1 contains no repair strings. |
| Major 2 | `4ec38cb` and `3ae3926` | Cut secured dispatch branches, the structure store, and area-sync setup. The shared recorder exclusions now start at row 21, including their unions in the earlier platform classes. |
| Major 3 | `3ae3926` | A scanner connection error from `after_start` triggers a translated setup retry. Integration discovery returns at row 18, and the planner records only read-only refusals in PR 1. Forms and the replacement repair share the firmware placeholder. |
| Minor 1 | `3ae3926` | The registry test now checks the control's room area and the hub's lack of one. |
| Minor 2 | `3ae3926` | Both successful reauth tests preserve the entry's unique ID, including an entry with a lowercase serial. |
| Minor 3 | `3ae3926` | Cleaned up the touched switch, entity and device prose, including the TimedSwitch command comment. |
| Minor 4 | `3ae3926` | Core strings use the common abort keys. Both custom English artifacts resolve them to Home Assistant's English text. |
| Minor 5 | `5a1a4a7` | Removed the duplicate through-row-29 string override. The early overrides end before the row 25 repair. |
| Minor 6 | `3ae3926` | Corrected the original changed-rows list and compared every row with `6b0431f`. |

The builder's sandbox could not write the linked worktree's git index, so the
integrator committed the remaining fix-round work as `3ae3926` with the full
hooks. A slow-test marker an earlier run had staged in
`tests/dynamic/test_dynamic_full_platforms.py` was dropped, not committed.

### Non-vacuity

- Restoring literal-based issue or entity keys, treating a form's step literal
  as a reload-abort source, removing the early mismatch override, or exposing a
  secured code key each failed its export regression test. Restoring the fix
  made each test pass.
- Removing the recorder exclusion marker, the integration discovery marker or
  the planner exclusion marker each failed its PR 1 scope assertion.
- Moving `after_start` below the mapping `except` failed the setup-retry test.
  The original placement passed with the real Home Assistant fixture and
  the library's in-memory fake.
- In the isolated export, returning `None` from `_suggested_area` failed the
  control area assertion. Forcing a replacement unique ID failed both reauth
  success tests. All three passed after restoring the exported files.
- Suppressing resolution of common abort references failed the custom build
  test. Making the incomplete switch description silently return an empty
  command failed the ported guard test. Both passed after restoration.

### Stub-core exports

PRs 1, 2 and 3 passed with 76, 77 and 77 tests respectively. All 76 PR 1
tests also passed in individual invocations. The PR 1 component shrank from
2,756 to 2,635 Python lines by `wc -l`, with 1,278 tokenized code lines after
the fix round.
The placeholder scan found no matches for the cut structure store, room flag,
planner assignments, recorder exclusions, countdown, discovery source,
secured parameters or general form-placeholder helper.

| PR 1 exported module | Statements | Missed | Coverage |
|---|---:|---:|---:|
| `__init__.py` | 77 | 0 | 100% |
| `commands.py` | 60 | 3 | 95.00% |
| `config_flow.py` | 130 | 0 | 100% |
| `const.py` | 25 | 0 | 100% |
| `devices.py` | 42 | 0 | 100% |
| `entity.py` | 129 | 6 | 95.35% |
| `entry.py` | 82 | 0 | 100% |
| `exceptions.py` | 15 | 0 | 100% |
| `platform_setup.py` | 62 | 0 | 100% |
| `registry.py` | 46 | 0 | 100% |
| `runtime.py` | 29 | 0 | 100% |
| `serial.py` | 7 | 0 | 100% |
| `switch.py` | 59 | 0 | 100% |
| `unique_ids.py` | 10 | 0 | 100% |
| **Total** | **773** | **9** | **98.84%** |

### Export sweep versus `6b0431f`

- Rows 1–3, 5–29 have changes. All inherit the setup, planner, switch and
  translation changes plus the registry, reauth and switch-description tests.
- Rows 5–9 lose the premature comfort override name and icon. The switch
  translation appears with the climate row at 10.
- Later rows gain their platform-specific changes as the modules enter the
  export. Integration-discovery precedence returns at row 18, option
  exclusions at 20, shared recorder attributes at 21, area sync at 24, and
  duplicate UUID handling, repair wording and the replacement flow at 25.
- Rows 1–3 and 28–29 export strictly. Rows 5–27 export with closure.
  Row 4 reports the same missing `health.py` sensor strings as the baseline.
  That pre-existing row dependency is outside this fix round.

### Gates

- The pinned local Home Assistant and pytest plugin were both 2026.11.0.
  `pytest -q tests_core` passed all 86 tests and four snapshots.
- `pytest -q tests/test_export_core.py tests/test_core_pr1.py` passed 163
  tests. Its wire-level smoke test failed because the sandbox denied the
  fake Miniserver's loopback bind. The isolated child reproduced the bind
  error.
- The full `pytest -q` run reported 1,142 passed, 5 skipped, 66 failed and
  1,279 errors. The sandbox denied fake Miniserver loopback binds and socket
  creation in the takeover guard tests. The standalone core test also
  reported a missing turbojpeg library. The repository coverage gate failed
  on the resulting incomplete run.
- mypy checked 236 files. Ruff lint and formatting, both build checks,
  the supported-controls, entity-name and compatibility generators, and
  the aioloxone ref check passed. The pinned HA matrix could not be verified
  from this offline checkout.
- `prek run --all-files` could not write to its default cache. With the
  existing cache copied into a writable directory and network access disabled,
  the end-of-file hook could not open the read-only file
  `.agents/skills/ha-quality-scale/SKILL.md`.

WP P.23b2 STATUS: DONE | head 3ae3926 | integrator committed the builder's work; recheck P.0/reports/P.23b2-recheck.md says MERGE (tests_core 86, exporter 164, full suite 2482 passed).
