# WP-P.20b — the bridge repair issue (core plan §1.4 item 4)

Brief: `~/github/wt/opencode/P.20b-prompt.md`. Branch `wp/P.20b-bridge-repair`
from `main` `92e0530` (P.20a merged). Library `../aioloxone` at `v0.1.0`
(`e4ecd1f`), read-only, untouched. Commits:

| Commit | Topic |
|---|---|
| `cdd9d4e` | overlay: raise the bridge repair issue for legacy_compat entries |
| `51eaa73` | tests: cover the bridge repair issue lifecycle |
| `6d62324` | docs: tell bridge users the compatibility ends with the custom folder |
| (this file) | the report |

## 1. What was built, and where

Everything is custom-overlay only; `integration/` (the core-bound tree) is
byte-identical to `main`.

* `custom/overlay/compat/bridge_issue.py` (new):
  `async_refresh_bridge_issue(hass, entry)` — while
  `legacy_compat_enabled(entry)` (the existing D11 predicate: takeover record
  **and** the option) it creates issue `legacy_compat_ends_<entry_id>`,
  `translation_key="legacy_compat_ends"`, `severity=WARNING`,
  `is_fixable=False` (an informational card: no flow fixes "the bridge ends"),
  `is_persistent=False`, `config_entry_id=entry.entry_id`, and
  `learn_more_url=MIGRATION_URL` — the migration guide the K-49 deprecation
  card already links (`docs/integration.md#legacy-compatibility`); no new URL
  was added. Otherwise it calls `ir.async_delete_issue` for the same id.
* Wiring: one call at the end of `_async_start_compat` in
  `custom/overlay/__init__.py` (the core `after_start` step). It therefore
  runs on every entry setup: raised while compat is on, retired by the same
  pass when the switch goes off (the options flow is an
  `OptionsFlowWithReload`, so saving turns the switch off reloads the entry),
  and a fresh or compat-off entry only ever meets the delete branch.
* Removal: no code. The card is entry-bound and non-persistent, and Home
  Assistant clears those with the entry — verified against the pinned
  install: `config_entries.ConfigEntries._async_clean_up` calls
  `ir.async_get(hass).async_clear_config_entry(entry_id)`
  (`homeassistant/helpers/issue_registry.py`).
* One issue per **entry**: the id is entry-suffixed like every other
  entry-scoped key here, and it lies outside every refresh pattern
  (`compat/takeover/issues.ISSUE_ID_PATTERN` matches only
  `takeover_finish_`/`takeover_rollback_`; the core-bound
  `issues.ISSUE_ID_PATTERN` matches its own prefixes), so no re-check pass can
  retire it and it retires none of theirs.
* Strings: new fragments `custom/strings/{en,nl,de,cs}/p20b_bridge_issue.json`
  (one `issues.legacy_compat_ends` title + description per language, built by
  `scripts/build_strings.py`; backticks around identifiers, no quotes around
  placeholders, wording follows the `compat` options step's established
  terminology — "legacy compatibility / terugwaartse compatibiliteit /
  Kompatibilität mit der alten Integration / zpětná kompatibilita").
* Docs: `docs/integration.md`, *Legacy compatibility* section, new closing
  paragraph naming the card and what makes it go away; `CHANGELOG.md`
  `## Unreleased` → `### Added` bullet.
* Regenerated and committed: `custom/overlay/strings.json`,
  `custom/overlay/translations/{en,nl,de,cs}.json`,
  `custom_components/loxone_miniserver/{__init__.py,compat/bridge_issue.py,strings.json,translations/*}`.

## 2. Tests (`tests/takeover/test_bridge_issue.py`)

Real `hass` from `pytest-homeassistant`, real options flow (`compat` step),
real `hass.config_entries.async_remove`, the fake Miniserver at the library
boundary; nothing of Home Assistant is mocked. The issue key and id are
asserted as literals, not imported constants.

| Test | Covers |
|---|---|
| `test_a_compat_entry_gets_one_informational_bridge_issue` | raised for a `legacy_compat` entry; warning, not fixable, entry-bound, non-persistent, migration URL |
| `test_a_fresh_entry_never_gets_the_bridge_issue` | never raised without compat (fresh entry) |
| `test_a_compat_off_entry_never_gets_the_bridge_issue` | never raised without compat (taken-over, switch off) |
| `test_switching_compat_off_removes_the_bridge_issue` | removed when the option is turned off (real flow + reload) |
| `test_removing_the_entry_removes_the_bridge_issue` | removed on entry removal |
| `test_two_taken_over_entries_get_one_issue_each` | one issue per entry with two entries (second synthetic Miniserver) |

Non-vacuity (`prove_nonvacuous.sh`; defects re-introduced in the **shipped**
generated tree, which is the import path of the suite — `build_custom.py
--check` keeps it a byte mirror of the overlay sources, so each defect is
exactly the overlay defect):

* `ship_no_card.patch` — deletes the `async_refresh_bridge_issue(hass, entry)`
  call from `_async_start_compat`:

```
Non-vacuous: tests/takeover/test_bridge_issue.py::test_a_compat_entry_gets_one_informational_bridge_issue fails with ship_no_card.patch applied (1 failed, 5 warnings in 0.35s), passes without it (1 passed, 5 warnings in 0.26s).
Non-vacuous: tests/takeover/test_bridge_issue.py::test_switching_compat_off_removes_the_bridge_issue fails with ship_no_card.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.40s).
Non-vacuous: tests/takeover/test_bridge_issue.py::test_removing_the_entry_removes_the_bridge_issue fails with ship_no_card.patch applied (1 failed, 5 warnings in 0.31s), passes without it (1 passed, 5 warnings in 0.28s).
Non-vacuous: tests/takeover/test_bridge_issue.py::test_two_taken_over_entries_get_one_issue_each fails with ship_no_card.patch applied (1 failed, 5 warnings in 0.53s), passes without it (1 passed, 5 warnings in 0.47s).
```

* `ship_always.patch` — `if legacy_compat_enabled(entry):` → `if True:` (the
  card ignores the switch):

```
Non-vacuous: tests/takeover/test_bridge_issue.py::test_a_fresh_entry_never_gets_the_bridge_issue fails with ship_always.patch applied (1 failed, 5 warnings in 0.36s), passes without it (1 passed, 5 warnings in 0.26s).
Non-vacuous: tests/takeover/test_bridge_issue.py::test_a_compat_off_entry_never_gets_the_bridge_issue fails with ship_always.patch applied (1 failed, 5 warnings in 0.42s), passes without it (1 passed, 5 warnings in 0.28s).
```

(A first round of proofs patched the `custom/overlay/` sources instead; the
suite imports the generated `custom_components/` tree, so those defect copies
were never executed and the script correctly called the runs VACUOUS — the
proofs above, targeting the generated mirror, are the real ones.)

TDD record: before the module existed the suite ran red exactly where expected
— `4 failed, 2 passed` (the four raise/flow tests failed on `assert 0 == 1`;
the two absence tests could not fail before the feature).

## 3. The core boundary stays intact

`tests/test_core_boundary.py` and `tests/test_core_standalone.py` pass
unchanged (they are green in every full run as well):

```
uv run --frozen pytest tests/test_core_boundary.py tests/test_core_standalone.py -q -p no:cacheprovider
19 passed, 5 warnings in 5.27s
```

The core-bound `integration/` tree gained no import, no key and no knowledge
of the issue; the strings fragments live under `custom/strings/`, which
`build_strings.py` keeps out of the core-bound `strings.json` entirely.

## 4. Gates (this session, real output)

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2261 passed, 7 skipped, 7 warnings in 431.28s (0:07:11)

$ uv run --frozen python scripts/check_coverage.py
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 70 modules.
# custom_components/loxone_miniserver/compat/bridge_issue.py: 100 % in coverage.json

$ uv run --frozen mypy
Success: no issues found in 214 source files

$ uv run --frozen ruff check
All checks passed!

$ uv run --frozen ruff format --check
283 files already formatted

$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date

$ uv run --frozen prek run --all-files
check yaml...............................................................Passed
check json...............................................................Passed
check toml...............................................................Passed
check for broken symlinks................................................Passed
check for added large files..............................................Passed
detect private key.......................................................Passed
fix end of files.........................................................Passed
trim trailing whitespace.................................................Passed
ruff check...............................................................Passed
ruff format..............................................................Passed
Detect hardcoded secrets..................................................Passed
mypy --strict............................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG)....Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4).......Passed
guard parity (scripts/guard/* against PARITY.sha256)......................Passed
agent files in sync with AGENTS.md........................................Passed
agent files meta test....................................................Passed
pytest (fast subset, no network)..........................................Passed

$ uv run --frozen python scripts/gen_entity_names.py --check   # entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check      # docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check         # docs/compatibility.md is current
```

`scripts/check-aioloxone-ref.sh` **fails environmentally, not for this
package**: it demands the sibling `../aioloxone` equal `main`
(`faaff8b6`), while the brief pins the library for this package to `v0.1.0`
(`e4ecd1f`) — exactly what `wt/P.20b/aioloxone` holds and what `uv.lock`
protects (the prek protected-files hook passed). Nothing here touches the
library or the pin.

## 5. New strings needing nl/de/cs review

One new key, in all four languages at once (the brief asked for all four;
`--require-complete` passes): `issues.legacy_compat_ends.{title,description}`
in `custom/strings/{en,nl,de,cs}/p20b_bridge_issue.json`. The translations
reuse the established terminology of the `compat` options step and the K-49
deprecation card; wording review is the docs-writer's/owner's call as always.

## 6. Questions, patches, leftovers

* No questions. No owner patch: no protected path needed a change.
* Nothing left out of the brief.
* Housekeeping note: the git hooks in the shared `.git/hooks` still pointed at
  the removed `wt/C.11` worktree's venv (`prek: not found`); rerunning the
  AGENTS.md setup step `uv run --frozen prek install` repaired them.
  Informational only.

# P.20b2 — fix round for the P.20b review

Brief: `~/github/wt/opencode/P.20b2-prompt.md` against
`~/github/wt/P.0/reports/P.20b-review.md` (FIX FIRST at `ae971b7`). Same
overlay-only scope, same rules. Commits added by this round:

| Commit | Review item | Topic |
|---|---|---|
| `d6bd48c` | 1 | overlay: reconcile the bridge card before the connection is attempted |
| `5cf067b` | 2, 4 | overlay: match the bridge card notice to the migration guide |
| `046eb64` | 2 | docs: carry the corrected bridge card wording through docs and changelog |
| `ca01ed7` | 5 | quality_scale: describe the repair cleanup patterns instead of a fixed count |
| `292c214` | 3 | tests: keep the entry binding assertion on the two-entry bridge test |
| (this section) | 3 | the report |

## P.20b2.1 — Item 1: Off must clear the card even when the reload cannot connect

* Change (`custom/overlay/__init__.py`, `custom/overlay/compat/bridge_issue.py`):
  `async_setup_entry` now calls `async_refresh_bridge_issue(hass, entry)`
  right after the takeover adoption — from the saved options, before
  `_core_async_setup_entry` reaches `session.connect()` — and keeps the
  `after_start` refresh. Home Assistant saves the options before scheduling
  the reload, so a reload that stops at `ConfigEntryNotReady` still sees the
  delete branch; a compat entry whose first setup retries gets its card on
  the first pass too. Docstrings state the two-pass lifecycle.
* Test (non-vacuous per P.20b review blocker; real `hass`, real options
  flow, fake stopped at the library boundary — nothing of Home Assistant
  mocked): `tests/takeover/test_bridge_issue.py::test_turning_compat_off_clears_the_issue_while_the_miniserver_is_down`
  — compat entry up, card asserted, `loxone_harness.fake.stop()`, Off saved
  through the `compat` options step, reload lands in `SETUP_RETRY`
  (`cannot_connect`) and `bridge_issues(hass) == []`.
* TDD: red on `ae971b7` before the fix — the card is still in the registry
  (`Left contains one more item: IssueEntry(... translation_key='legacy_compat_ends')`,
  `1 failed, 6 passed`); green with the fix (`7 passed`).
* Non-vacuity (`prove_nonvacuous.sh`, defect patched into the shipped
  generated tree):

```
Non-vacuous: tests/takeover/test_bridge_issue.py::test_switching_compat_off_removes_the_bridge_issue fails with defect_skip_off_retirement.patch applied (1 failed, 5 warnings in 0.43s), passes without it (1 passed, 5 warnings in 0.25s).
Non-vacuous: tests/takeover/test_bridge_issue.py::test_turning_compat_off_clears_the_issue_while_the_miniserver_is_down fails with defect_skip_off_retirement.patch applied (1 failed, 5 warnings in 3.31s), passes without it (1 passed, 5 warnings in 3.40s).
```

## P.20b2.2 — Items 2 and 4: the notice now matches the migration guide

* `custom/strings/{en,nl,de,cs}/p20b_bridge_issue.json` rewritten (`5cf067b`,
  regenerated via `build_strings.py` + `build_custom.py`):
  * names all four event directions that end: outbound `loxone_event` and
    `loxone_nfc_auth`, inbound `loxone_send` and `loxone_send_secured`, plus
    the static attributes;
  * replaces "rename every `loxone.*` action to its `loxone_miniserver`
    replacement" with what the linked guide actually says: follow the guide —
    some actions have a `loxone_miniserver` replacement, `loxone.reload`
    becomes reloading this entry, `loxone.sync_areas` an integration option
    and `loxone.refresh_token` is no longer needed;
  * tells users to update automations that listen for **or fire** the legacy
    events or read the static attributes;
  * per-language wording from the review (item 4), carried in all four:
    English title "Legacy Loxone compatibility ends when the built-in
    integration takes over" with the description singular for this entry
    ("takes this entry over"); Dutch opens "Voor dit configuratie-item is
    terugwaartse compatibiliteit ingeschakeld" (and no "staten" remains —
    the rewritten middle reads "de statische kenmerken lezen"); German uses
    "benutzerdefinierte Integration" for what is removed and "Sie entfallen
    alle" for what happens to actions, events and attributes; Czech opens
    "Tato položka má zapnutou zpětnou kompatibilitu" and uses nahradit for
    every replacement ("`loxone.reload` nahradí opětovné načtení…"), no
    "přejmenujte … za" remains.
* Same wording carried (`046eb64`) through the *Legacy compatibility*
  closing paragraph of `docs/integration.md` and the `## Unreleased`
  `### Added` bullet of `CHANGELOG.md` (which also quotes the new English
  title and notes the unreachable-reload cleanup).

## P.20b2.3 — Item 3: scenario-specific mutations with real output

Three defects, each leaving card creation intact, applied to the shipped
`custom_components/loxone_miniserver/compat/bridge_issue.py` and run against
the whole file (creation assertions such as `assert len(bridge_issues(hass))
== 1` pass in every run; only the listed assertions fail):

* `defect_skip_off_retirement.patch` — the Off retirement is skipped
  (`ir.async_delete_issue(hass, DOMAIN, issue_id(entry))` → `return`). Fails
  exactly the two switch-off scenario tests at their retirement assertions:

```
FAILED tests/takeover/test_bridge_issue.py::test_switching_compat_off_removes_the_bridge_issue
FAILED tests/takeover/test_bridge_issue.py::test_turning_compat_off_clears_the_issue_while_the_miniserver_is_down
2 failed, 5 passed, 5 warnings in 4.74s

test_bridge_issue.py:133: AssertionError: assert [IssueEntry(a...holders=None)] == []
test_bridge_issue.py:158: AssertionError: assert [IssueEntry(a...holders=None)] == []
```

* `defect_no_entry_binding.patch` — the card is created without its entry
  binding (drop `config_entry_id=entry.entry_id`), which is exactly what
  Home Assistant's `async_clear_config_entry` keys on at removal. The
  removal scenario fails its own assertion with creation intact
  (`test_bridge_issue.py:172: AssertionError: assert [IssueEntry(a...holders=None)] == []`,
  `FAILED …test_removing_the_entry_removes_the_bridge_issue`). Two
  collateral failures, both the same binding contract asserted elsewhere —
  there is no production change that weakens removal cleanup without also
  weakening the binding the shape test and the two-entry test pin
  (`:92: assert None == '01M97W…'`, `:203: assert {None} == {'01M97W…'}`):

```
FAILED tests/takeover/test_bridge_issue.py::test_a_compat_entry_gets_one_informational_bridge_issue
FAILED tests/takeover/test_bridge_issue.py::test_removing_the_entry_removes_the_bridge_issue
FAILED tests/takeover/test_bridge_issue.py::test_two_taken_over_entries_get_one_issue_each
3 failed, 4 passed, 5 warnings in 4.37s
```

* `defect_global_issue_id.patch` — one global issue id
  (`issue_id()` returns `ISSUE_KEY_COMPAT_ENDS`), collapsing the second
  entry's card onto the first. Fails only the two-entry scenario test:

```
FAILED tests/takeover/test_bridge_issue.py::test_two_taken_over_entries_get_one_issue_each
1 failed, 6 passed, 5 warnings in 4.63s

test_bridge_issue.py:199: AssertionError: assert 1 == 2
```

* Correction completing the review's item 3 second half: §2 above claimed
  "the issue key **and id** are asserted as literals". The tests filtered on
  the literal translation key and checked `config_entry_id`; the registry id
  was not asserted. Fixed by adding the assertion rather than only the
  wording: `d6bd48c` adds
  `assert {issue.issue_id for issue in issues} == {f"{BRIDGE_KEY}_{first.entry_id}", f"{BRIDGE_KEY}_{second.entry_id}"}`
  to the two-entry test (literal `BRIDGE_KEY` plus entry ids, no imported
  constant — the `defect_global_issue_id.patch` run above also trips it via
  the length assertion), and `292c214` restores the `config_entry_id` set
  assertion the adding edit had accidentally replaced.

## P.20b2.4 — Item 5: the repair-issues comment states patterns

`integration/loxone_miniserver/quality_scale.yaml` (`ca01ed7`, regenerated
into `custom_components/`): the comment no longer claims an exhaustive count
of direct `ir.async_delete_issue` calls (the base already had more and P.20b
added another). It describes the two patterns that hold — refresh families
behind each module's own id pattern, and single cards retired by their
owning check by exact id (with examples) — and says no call sweeps a list by
hand. The `repair-issues` status stays `done`; the quality-scale tests pass
unchanged.

## P.20b2.5 — Gates (this session, real output)

```
$ uv run --frozen pytest -q -p no:cacheprovider
472 snapshots passed.
2262 passed, 7 skipped, 7 warnings in 436.96s (0:07:16)

$ uv run --frozen python scripts/check_coverage.py
100 % file compat/takeover/flow.py: enforced
100 % file diagnostics.py: enforced
Coverage gate passed for 70 modules.

$ uv run --frozen mypy
Success: no issues found in 214 source files

$ uv run --frozen ruff check
All checks passed!

$ uv run --frozen ruff format --check
283 files already formatted

$ uv run --frozen python scripts/build_custom.py --check
custom_components/loxone_miniserver is current with integration/loxone_miniserver + custom/overlay

$ uv run --frozen python scripts/build_strings.py --check --require-complete
generated translations and icons are up to date

$ uv run --frozen python scripts/gen_entity_names.py --check   # entity_names.json is up to date
$ uv run --frozen python scripts/gen_supported.py --check      # docs/supported-controls.md is up to date
$ uv run --frozen python scripts/gen_compat.py --check         # docs/compatibility.md is current

$ uv run --frozen prek run --all-files
check yaml.......................................................Passed
check json.......................................................Passed
check toml.......................................................Passed
check for broken symlinks........................................Passed
check for added large files......................................Passed
detect private key.................................................Passed
fix end of files...................................................Passed
trim trailing whitespace...........................................Passed
ruff check.........................................................Passed
ruff format........................................................Passed
Detect hardcoded secrets...........................................Passed
mypy --strict......................................................Passed
protected files (owner-only list, licence, policy, released CHANGELOG).Passed
aioloxone uv source stays ../aioloxone (no committed retargets, J-4)..Passed
guard parity (scripts/guard/* against PARITY.sha256)...............Passed
agent files in sync with AGENTS.md..................................Passed
agent files meta test..............................................Passed
pytest (fast subset, no network)....................................Passed
```

`scripts/check-aioloxone-ref.sh` fails on its default `main` comparison for
the same environmental reason recorded in §4 (this package is pinned to
library `v0.1.0` = `e4ecd1f`); with the documented override it passes:

```
$ AIOLOXONE_EXPECTED_REF=v0.1.0 bash scripts/check-aioloxone-ref.sh
OK: aioloxone resolves to /Users/alexandergeeraerts/github/wt/P.20b/aioloxone at e4ecd1f02160f0cd9a4196d3648641304d01b289 == /Users/alexandergeeraerts/github/aioloxone@v0.1.0
```

Snapshots: no `.ambr` or `entity_names.json` changes in this round.

## P.20b2.6 — New string text needing nl/de/cs review

No new keys; `issues.legacy_compat_ends.{title,description}` rewritten in
all four languages (the English title changed). The German and Dutch texts
introduce "Migrationsleitfaden"/"migratiegids" and the Czech "návod k
migraci" for the guide; review is the docs-writer's/owner's call as always.

## P.20b2.7 — Questions, patches, leftovers

* No questions. No owner patch: no protected path changed.
* Nothing left out: review items 1–5 are all covered above.

## P.20b3 — orchestrator corrections after the P.20b2 review

Review: `P.0/reports/P.20b2-review.md` (FIX FIRST, two items).

1. **The `quality_scale.yaml` comment in the core-bound tree (`ca01ed7`).** The
   orchestrator's brief for P.20b2 (item 5) asked for this comment fix. It is
   comment-only, `status: done` is unchanged, and `quality_scale.yaml` ships to
   core anyway, so a false "three direct deletes" comment there is a core
   defect. Explicit exception by the orchestrator: the change stays; the
   overlay-only rule for the feature itself is unaffected (the generator copies
   this file from `integration/` and refuses a same-name overlay).
2. **The mutation proofs in P.20b2.3 overstate isolation.** Skipping the Off
   deletion fails both switch-off tests, because they share one delete path, and
   dropping the entry binding at creation fails three tests. The isolating runs
   below were made and logged by the reviewer (not rerun by the orchestrator);
   each fails exactly one scenario assertion while creation stays intact:

| Mutation | Fails | Summary |
|---|---|---|
| Keep only the post-start refresh | line 158, the outage switch-off test (card left after `SETUP_RETRY`) | 1 failed, 6 passed |
| Restore the warning after a successful Off reload | line 133, the connected switch-off test | 1 failed, 6 passed |
| Drop the entry binding only in the removal hook | line 172, the removal test | 1 failed, 6 passed |
| Use one global issue id | line 199, the two-entry count (`1 == 2`) | 1 failed, 6 passed |
| Wrong prefix, ids kept distinct | line 202, the two-entry id equality | 1 failed, 6 passed |

The P.20b2.3 claim that each listed defect fails "exactly" its own scenario is
superseded by this table.
