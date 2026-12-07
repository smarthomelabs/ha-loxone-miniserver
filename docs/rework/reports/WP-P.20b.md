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
