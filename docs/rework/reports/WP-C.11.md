# WP-C.11 run report — final takeover follow-ups (C.4b r2, C.7 r3)

Branch `wp/C.11-final-followups`, worktree `~/github/wt/C.11/ha-loxone-miniserver`,
based on `3ce626c`. Home Assistant is the pinned **2026.11.0**, library
`aioloxone==0.0.1` editable from `../aioloxone` at
`9af5803824b05a517e0394ee613dc3a7199f0216` (equal to `~/github/aioloxone@main`,
`scripts/check-aioloxone-ref.sh`: OK). Nine review findings were taken
(C.4b review round 2: L1, L2, L3, I2; C.7 review round 3: L1–L5), one commit
each, except I2 which is an owner question (§3). Nothing was pushed, merged or
tagged; no issue or PR was opened or commented on; the owner's Miniserver and
Home Assistant were never contacted (rule 1); every `uv` command ran
`--frozen`; no library change was needed; no commit carries an AI trailer
(rule 11). `tests/snapshots/entity_names.json` and `uv.lock` were not touched.

## 1. Commits, findings, tests, non-vacuity

Each new test was written first and watched red against the unfixed tree (the
defect is the pre-existing code, reintroduced by hand where the fix had already
landed), then the fix was edited back. No `git stash`, no `--no-verify`.

| Finding | Commit | Test | Red line seen before the fix |
|---|---|---|---|
| C.4b r2 L2 — phase guard above the string: `_async_interrupted_rollback_recovery` had no docstring | `56ca11a` | none (docstring-only move; `ast.get_docstring` check during the change, suite green) | — |
| C.4b r2 L1 — H1 recovery returned "handled" when the snapshot had vanished, leaving a phase-`rollback` entry that loads with no adoption data | `06d3492` | `tests/takeover/test_rollback.py:730` `test_re_enabling_the_entry_without_the_snapshot_stays_blocked` | `FAILED tests/takeover/test_rollback.py::test_re_enabling_the_entry_without_the_snapshot_stays_blocked[legacy_v5-False] - AssertionError: assert None is not None` (entry state at test_rollback.py:766) with the defect `if snapshot is None: return True` |
| C.4b r2 L3 — the rollback H1 gate matched snapshot unique ids without their domains, so a foreign-domain registry record reusing one held the gate shut forever | `f5d5ec8` | `tests/takeover/test_rollback.py:778` `test_a_foreign_domain_record_sharing_a_snapshot_unique_id_does_not_hold_the_gate` | `AssertionError: assert <ConfigEntryState.SETUP_ERROR: 'setup_error'> is <ConfigEntryState.LOADED: 'loaded'>` (test_rollback.py:847) with a domain-blind `unique_ids` set as defect |
| C.7 r3 L1 — `platform: loxone` inside `homeassistant: packages:` never raised `yaml_config_present` | `205ae85` | `tests/takeover/test_adopt_units.py:187` (two new parametrisations) + `:241` `test_the_yaml_scan_finds_the_block_in_a_package` + `tests/takeover/test_dry_run.py:601` `test_dry_run_raises_the_repair_for_a_packaged_platform_block` | `assert False is True` (both unit cases) and, end-to-end, `AssertionError: assert 'yaml_config_present' in ' (0):'` (dry-run "other issues raised") |
| C.7 r3 L2 — a copy failure inside `_prepare_config_dir` left the half-built, unscrubbed temp copy in the temp dir | `82ec125` | `tests/takeover/test_dry_run.py:420` `test_failure_inside_the_copy_leaves_no_temp_copy` | `AssertionError: unscrubbed temp copy survived the early failure: ['loxone-dry-run-0_3ty50q']` (test_dry_run.py:414 at capture time) with the cleanup guard removed |
| C.7 r3 L3 — `--keep-temp` scrubbed four key names: `access_token`, `refresh_token`, `client_secret`, PINs and nested passwords survived | `8f464c3` | `tests/takeover/test_dry_run.py:331` `test_keep_temp_copy_is_scrubbed_and_current` (extended) | `AssertionError: tok.access survived the scrub in ['.storage/core.config_entries']` (test_dry_run.py:393 at capture time) |
| C.7 r3 L4 — "DNS lookup (by any API)" overclaims what `sys.addaudithook` sees (pycares resolves outside every audit hook) | `c2326bd` | none (docs-only rewording; the script already pins `DefaultResolver` to `ThreadedResolver`, asserted by the resolver check in the guard test) | — |
| C.7 r3 L5 — a bare `OSError(msg)` has `errno is None`, so aiohttp surfaced `… ssl:default [None]` instead of the reason | `76180cd` | `tests/takeover/test_dry_run.py:638` `test_loopback_guard_refuses_everything_off_loopback` (new aiohttp probe) | `assert 'loopback only' in 'refused: Cannot connect to host probe.invalid:80 ssl:default [None]'` before the `errno.EACCES` fix; the leak check (no unmasked host anywhere) still passes with it |

C.4b L1's test cuts the takeover at step 6 (snapshot written, entities being
moved), removes the snapshot document outright, re-enables the entry and
demands the honest outcome: entry stays, `SETUP_ERROR`, a
`takeover_blocked_<id>` repair issue, phase stays `rollback`, the registry is
untouched. C.4b L3's test runs the merged-house flow, eats the record clear on
`async_update_entry`, plants a `text`-domain record carrying a snapshot unique
id under its own entry, and demands the next enable loads (the fixed gate
matches `(domain, unique_id)` pairs, the same key `_move_entity_back` uses).

## 2. Deviations and notes

- **C.7 L1 gained a dry-run test** beyond the unit cases: it pins the
  packages copy path (`_prepare_config_dir`) and the repair wiring of the
  rehearsal end-to-end, ~3 s.
- **C.4b L3's test uses the merged house** deliberately: in the plain house
  the entry removal behind the recovery arms core's device-cleanup debouncer,
  which lingers past teardown for reasons unrelated to the gate; the merged
  twin exercises the identical gate without the teardown noise.
- **C.7 L2 shape**: the pre-existing "never operate in place" `SystemExit`
  moved before the `try` (a `raise` inside `try` trips the hook's TRY301);
  it now removes its own temp dir too, which it did not before.
- **C.7 L3 scrub is by field-name part** (`pass`, `token`, `secret`, `key`,
  `pin`, `webhook`, case-insensitive substring) over every JSON document
  under the kept `.storage`, plus `secrets.yaml` removal — and both the
  release page and a printed line now state the limit no scrub can cross:
  the owner's own YAML is kept verbatim.
- The pre-commit ruff hook caught `ASYNC240` (Path methods in an `async`
  test) that a stale local lint run had missed; the leak scan moved to the
  sync helper `_files_containing`. Same ruff version locally and in the hook
  (0.15.20) — the miss was ordering, not a version drift.
- No `LC-<n>` entry was needed: nothing here asserts hardware behaviour.

## 3. C.4b r2 I2 — owner question, no code change

The finding: after a rolled-back **merged** takeover, three entity ids in the
kept entry's registry end in `_2` (`binary_sensor.office_window_2`,
`light.living_room_dimmer_2`, `sensor.office_window_position_2`; unique ids
ending `…a611-window`, `…4002`, `…a611-state`; platform `loxone_miniserver`),
while the legacy copies hold the bare names.

Investigation with a scratch probe (deleted, not committed): those three `_2`
ids are present in the kept entry's registry list **before the takeover
already** — they are core's coexistence naming, assigned when the entry's own
entities were registered while legacy entities still held the bare ids — and
the list is byte-identical after a clean merged rollback. The rollback creates
none of them and renames none; they are the price of the owner's Q4 decision
to keep the pre-existing entry rather than recreate it. Renaming during
rollback would rewrite owner-visible entity ids (history/statistics contract,
takeover rule "entity ids must survive"), so this is **not fixable in C
scope without a new owner decision**: either accept the `_2` names, or accept
a rollback-time entity rename with `async_update_entity` (id preserved only
if the bare name is free at that moment). Recommend: accept, document in
`docs/integration.md` rollback section if the owner agrees; no code touched
in this package.

## 4. Verification (pinned HA 2026.11.0, last line of each)

- `uv run --frozen pytest -q` → `2091 passed, 4 skipped, 7 warnings in 375.01s (0:06:15)` (472 snapshots passed)
- `uv run --frozen ruff check .` → `All checks passed!`
- `uv run --frozen ruff format --check .` → `191 files already formatted`
- `uv run --frozen mypy` → `Success: no issues found in 192 source files`
- `uv run --frozen python scripts/build_strings.py --check --require-complete` → `generated translations and icons are up to date`
- `uv run --frozen python scripts/gen_entity_names.py --check` → `entity_names.json is up to date`
- `uv run --frozen python scripts/gen_supported.py --check` → `docs/supported-controls.md is up to date`
- `uv run --frozen python scripts/gen_compat.py --check` → `docs/compatibility.md is current`
- `uv run --frozen python scripts/check_coverage.py` → `Coverage gate passed for 62 modules.`
- `uv run --frozen prek run --all-files` → every hook `Passed` (gitleaks, mypy --strict, protected files, guard parity, agent files, pytest fast subset)
- floor row: `bash scripts/check-aioloxone-ref.sh --path ../aioloxone` → `OK: aioloxone resolves to … at 9af5803824b0… == …@main`, then `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q` → `2091 passed, 4 skipped, 8 warnings in 374.70s (0:06:14)` (472 snapshots passed)

Both runs are the real totals of the final tree, identical on the pinned venv
and the floor row; this package added five test functions and two
parametrisations and extended two existing tests; none was removed.

## 5. CHANGELOG

Four `### Changed` bullets in `## Unreleased` (R3-L1 packages scan — flagged
user-visible for packaged installs only; R3-L2 temp-copy cleanup; R3-L3
shape-based scrub; R3-L5 `EACCES` on the guard refusals). C.4b items are
internal takeover logic with no user-visible behaviour change beyond the
two bug fixes, covered by the existing takeover bullets.
