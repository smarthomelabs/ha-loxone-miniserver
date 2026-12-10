# WP-P.22f — core-layout tests for `devices` and `log-when-unavailable`; claim both

Branch `wp/P.22f-pr1-devices-log`, worktree `wt/P.22f/ha-loxone-miniserver`,
on the P.22e branch head `6210a20` (`wp/P.22e-pr1-flow-coverage`; main does
not have P.22e).

Note (integrator, after the rebase onto main `162bf45`): the P.22f commits
named below as `b0168ee`, `62f69ca` and `283cf4b` are now `1a25c0d`,
`d77d8d7` and `0fc5dbd`.

## What was built

- `tests_core/loxone_miniserver/test_init.py` — three tests (commits
  `b0168ee` two, `62f69ca` one); no new file, so PR 1's `tests:` row already
  carried `test_init.py` and needed no change:
  - `test_the_hub_device_is_registered_in_full` (rule `devices`): sets up the
    fake house and reads the hub back from the device registry twice — by
    `runtime_data.hub_device_id` and by
    `async_get_device_by_identifier((DOMAIN, serial), entry.entry_id)` — and
    asserts the same `DeviceEntry`: identifiers `{(loxone_miniserver,
    504F94000001)}` (probe serial verbatim), connections
    `{(network_mac, "50:4f:94:00:00:01")}` [O R4 §2.2, owner decision D-2],
    `manufacturer "Loxone"`, `model "Miniserver (Gen 1)"` (structure code 0),
    `name "Synthetic Miniserver"` (`msInfo.msName`), `serial_number`,
    `sw_version "17.0.0.0"` (the probe), `configuration_url
    "http://127.0.0.1"` (yarl drops the default port) and
    `via_device_id is None`. `async_get_device_by_identifier` is the
    2026.10 call — plain `async_get_device` raises the deprecation error in
    the pinned Home Assistant, so the registry lookup is per-entry.
  - `test_two_hubs_keep_distinct_devices` (rule `devices`): two fakes with
    disjoint structures (`504F94000001`, `504F94000002`) register two devices;
    each hub is found by its own identifier under its own entry, each id
    matches `hub_device_id`, and the identifier sets are disjoint — the
    assertion the fake's per-serial MAC connection cannot carry.
  - `test_connection_loss_and_recovery_log_once_each_at_info` (rule
    `log-when-unavailable`, ported from `tests/test_runtime.py`'s availability
    oracle): `caplog.set_level(logging.INFO)` then two real drops of the open
    pass (`Fault.DROP_TCP`). The in-memory fake ends the pass and comes back
    in one tick (§4.2, no back-off), so each down period is one flip pair; the
    dispatcher signal records `[False, True, False, True]`, the entity's bus
    writes `[unavailable, off]` per period, and the four INFO records are
    exactly `Lost the connection … / … is back` twice — the `_loss_logged`
    guard resets between periods. Caplog pinned to
    INFO is what makes P4 red.
- `docs/core/export-map.yaml` (commit `283cf4b`) — PR 1 `quality_scale:`
  replaces the two P.22c-audit comments with
  `devices: {status: done, files: [devices.py], tests: [test_init.py]}` and
  `log-when-unavailable: {status: done, files: [entry.py], tests: [test_init.py]}`;
  as written this was false — the hunk replaced
  `docs-installation-parameters: done` instead of adding beside it; the fix
  round (P.22f2, below) restored it.
  `tests/test_export_core.py` needed no flip: `test_real_pr1_claims_only_what_it_can_back`
  pins the config-flow rules and the exemptions only, and
  `test_map_code_claims_name_their_tests` accepts the new claims as they name
  `test_init.py`, which is on the row. Suite green: 112 passed.
- `CHANGELOG.md` untouched, deliberately, as in WP-P.22c: a test-only change
  ships with its core PR; the changelog entry belongs to that PR's text.

## Non-vacuity (perturbations, applied uncommitted to `integration/`,
regenerated with `build_custom.py`, reverted; `git status` clean after each)

| # | Defect | Command | Failing assertion |
|---|--------|---------|-------------------|
| P5 | delete `identifiers={(DOMAIN, probe.serial)},` from `hub_device_info` (`devices.py`) | `uv run --frozen pytest -q tests_core/loxone_miniserver/test_init.py -p no:cacheprovider --no-cov -k "hub_device or distinct"` → 2 failed | `test_the_hub_device_is_registered_in_full`: `assert hub is by_id` — `AssertionError: assert DeviceEntry(…identifiers=False, serial_number=None, sw_version=None…) is DeviceEntry(…serial_number='504F94000001', sw_version='17.0.0.0'…)` (the by-identifier lookup finds a different, identifier-less device) |
| P5b | `identifiers={(DOMAIN, "shared-hub-fault")}` (every hub one identifier) | `… -k "distinct"` → failed | `test_two_hubs_keep_distinct_devices`: `assert hub_one.id == entry_one.runtime_data.hub_device_id` — `AssertionError: assert '3a9795f5fd4d…a30f91c3d7ac3' == '0ba4a8d1d965…cecbc20c88234'` |
| P5c | delete `sw_version=software_version_string(probe.version),` | `… -k "hub_device"` → failed | `test_the_hub_device_is_registered_in_full`: `assert hub.sw_version == "17.0.0.0"` — `AssertionError: assert None == '17.0.0.0'` |
| P4 | `_LOGGER.info` → `_LOGGER.debug` on `entry.py:247` and `:250` (both availability lines) | `… -k "log_once"` → failed | `test_connection_loss_and_recovery_log_once_each_at_info`: `assert [r.levelno for r in ours] == [logging.INFO] * 4` — `assert [] == [20, 20, 20, 20]` |

After each revert + `build_custom.py`, the whole file passed again (14
passed).

## Proofs

- `uv run --frozen python scripts/export_core.py --pr 1` (list mode): both
  rules render `done` in the generated `quality_scale.yaml`; the warning is
  unchanged from the pre-WP baseline —
  `warning: quality_scale: tier bronze declared but these rules are todo
  (hassfest rejects that): brands, dependency-transparency` /
  `submission: NOT READY - 2 rules of the declared tier are not met`.
- Stub core tree (P.22a2 recipe): `homeassistant/components` +
  `script/hassfest` dirs, root `conftest.py` appending the exported component
  dir to `homeassistant.components.__path__`, `translations/en.json` = the
  exported `strings.json` (WP-P.22c harness note), run from the tree cwd:

  ```text
  uv run --frozen python scripts/export_core.py --pr 1 --dest /tmp/p22f-stub
  cd /tmp/p22f-stub && python -m pytest -q tests/components/loxone_miniserver
  → 46 passed, 5 warnings in 0.65s (4 snapshots passed)
  ```

  The three new tests are among the 46 (verified with `-k "hub_device or
  distinct or log_once"` → 3 passed).

## Gates (all `--frozen`)

```text
uv run --frozen pytest -q tests_core -p no:cacheprovider  → 51 passed, 5 warnings
uv run --frozen pytest -q -p no:cacheprovider             → 2432 passed, 7 skipped (472 snapshots)
uv run --frozen pytest -q tests/test_export_core.py -p no:cacheprovider → 112 passed
uv run --frozen python scripts/check_coverage.py          → Coverage gate passed for 71 modules
uv run --frozen mypy                                      → Success: no issues found in 232 source files
uv run --frozen ruff check .                              → All checks passed!
uv run --frozen ruff format --check .                     → 302 files already formatted
uv run --frozen python scripts/build_custom.py --check    → custom_components/loxone_miniserver is current
```

`uv run --frozen prek run --all-files` was not run as one command: the three
commits ran the full hook stack (ruff, mypy --strict, gitleaks, protected
files, guard parity, commit-trailer check, fast pytest) on every commit and
all passed; the standalone gates above cover the rest.

## Notes

- The first commit's hook run rebuilt the prek environments (`prek install`
  was needed: the inherited hook pointed at the removed P.22a worktree's
  venv); the hooks themselves changed nothing.
- The log test drives two down periods because the in-memory fake reconnects
  within the same tick (§4.2) — a "stays down" state cannot be held with the
  in-memory fake (`REFUSE_CONNECTIONS` is never met by the fake's reconnect,
  which is not a `connect()` call). What the two periods pin is one loss
  line and one return line per flip, at info, across two separate flips;
  "no repeat while down" is not covered (see P.22f2 below).

WP P.22f int-builder STATUS: DONE | head 283cf4b | report docs/rework/reports/WP-P.22f.md | devices and log-when-unavailable tested (P4/P5/P5b/P5c red) and claimed for PR 1; all gates green. (Superseded below by P.22f2: the log-when-unavailable claim was withdrawn.)

## P.22f2 (fix round)

Review: `P.0/reports/P.22f-review.md` (FIX FIRST). One commit per finding;
the integrator rebased the branch onto the P.22e2 head `162bf45` before this
round, so the commits below sit on the four P.22f commits.

### M1 — `283cf4b` deleted PR 1's `docs-installation-parameters` claim (commit `1cde50a`)

`docs/core/export-map.yaml` gets `docs-installation-parameters: done` back
beside the new `devices:` line, and
`tests/test_export_core.py::test_real_pr1_claims_only_what_it_can_back` now
pins `docs-installation-parameters` and `devices` as `done` for PR 1 — the
pin that would have caught the overwrite.

Proof (fresh PR 1 exports, base = `git archive 162bf45` in `/tmp/p22f2-base`
with `--repo-root`, head = the worktree, both into stub-core dirs): after
this fix round the generated `quality_scale.yaml` differs from the P.22e
head by one line only (before M2 it was `devices` + `log-when-unavailable`,
before this round `docs-installation-parameters` had also flipped to todo):

```text
$ diff /tmp/p22f2-stubbase/…/quality_scale.yaml /tmp/p22f2-stubhead/…/quality_scale.yaml
47c47
<   devices: todo
---
>   devices: done
```

### M2 — `log-when-unavailable` goes back to not claimed (commit `a15118e`)

Integrator decision: review option (c), without the claim. The FakeClient
cannot hold a connection down, so "no repeat while down" is untested (PL1 and
PL2 stay green per the review). The export map carries a "Not claimed yet"
comment in the existing style: the core-layout test proves one info line on
loss and one on recovery per flip (P4 red) but cannot hold the link down
across a second failed attempt until aioloxone's FakeClient can refuse
reconnects (library follow-up), and PRs 19 (media_player), 23 (camera) and
26 (coordinator) must add their own log tests when the rule is claimed
(review minor 3, noted in the same comment). The test stays; its docstring
now says exactly that (two separate flips, one loss and one recovery line
each; no "never a repeat"), and the two sentences above about "never
repeats" are corrected. `tests/test_export_core.py` had no
`log-when-unavailable` pin to flip (`git grep` finds none), so nothing was
changed there beyond M1's pins.

### Minors

- Minor 4 (`70e5dd6`): `test_the_hub_device_is_registered_in_full` asserts
  `hub.manufacturer == "Loxone"`; the `MANUFACTURER` import is gone.
- Minor 5 (`802165b`): line 4 names the P.22e branch head, and the "every
  other rule untouched" sentence is corrected (this section's M1).
- This section.

### Gates (all `--frozen`, `-p no:cacheprovider`, worktree head `802165b` + this commit)

```text
uv run --frozen pytest -q tests_core            → 51 passed, 5 warnings (4 snapshots)
uv run --frozen pytest -q tests/test_export_core.py → 113 passed, 5 warnings
uv run --frozen pytest -q                       → 2433 passed, 7 skipped (472 snapshots)
uv run --frozen python scripts/check_coverage.py → Coverage gate passed for 71 modules
uv run --frozen mypy                            → Success: no issues found in 232 source files
uv run --frozen ruff check .                    → All checks passed!
uv run --frozen ruff format --check .           → 302 files already formatted
uv run --frozen python scripts/build_custom.py --check → custom_components/loxone_miniserver is current
```

The coverage gate ran on the `coverage.json` the full suite had just written.
The prek hook stack ran on every commit of this round and passed.

## P.22g (dependency-transparency)

Claimed Bronze `dependency-transparency` (owner decision 2026-12-07 satisfied;
facts verified by the integrator 2026-12-10, not re-fetched here — no network):
aioloxone 0.2.0 is on PyPI; the wheel and the sdist carry PyPI provenance
attestations from the GitHub trusted publisher smarthomelabs/aioloxone,
workflow release.yaml, tag v0.2.0; the manifest pins `aioloxone==0.2.0`.

- Commit `58b4aec quality-scale: claim dependency-transparency done`:
  `integration/loxone_miniserver/quality_scale.yaml` line 46 `todo` → `done`;
  regenerated `custom_components/loxone_miniserver/quality_scale.yaml` with
  `scripts/build_custom.py`, then `--check` passes. `tests/test_quality_scale.py::test_dependency_pinned_exactly`
  (`require(...)` now passes; the exact-pin check ran green in the full suite).
- Commit `f201e3c export: claim dependency-transparency done on PR 1`:
  `docs/core/export-map.yaml` row 1 claims `dependency-transparency: done` with
  the attestation/pin comment; header lines 24-26 now describe only `brands` as
  pending plus the satisfied decision. `tests/test_export_core.py::test_real_pr1_claims_only_what_it_can_back`
  pins `rules["dependency-transparency"]["status"] == "done"` and its docstring
  no longer expects it todo. The claim needs no `files`/`tests` evidence (the
  rule sits in the exporter's NO_TEST_RULES).
- `uv run --frozen python scripts/export_core.py --pr 1` (list only) now ends:
  `warning: quality_scale: tier bronze declared but these rules are todo (hassfest rejects that): brands`
  `submission: NOT READY - 1 rules of the declared tier are not met`
  (was: brands, dependency-transparency / 2 rules).

No new tests written (status flip only); non-vacuity is the pinned test itself —
reverting the row-1 claim to `todo` makes it fail with
`AssertionError: assert 'todo' == 'done'` on the `dependency-transparency`
line (the exporter keeps the claim's comment, so the rule stays a dict).
Observed by hand 2026-12-10, then restored (`git checkout`); map unchanged.

Gates (all `--frozen`, this session):

```
uv run --frozen pytest -q -p no:cacheprovider tests_core   → 51 passed, 4 snapshots passed
uv run --frozen pytest -q -p no:cacheprovider tests/test_export_core.py → 113 passed
uv run --frozen pytest -q -p no:cacheprovider              → 2435 passed, 5 skipped, 472 snapshots passed (7:48)
uv run --frozen python scripts/check_coverage.py           → Coverage gate passed for 71 modules.
uv run --frozen mypy                                      → Success: no issues found in 232 source files
uv run --frozen ruff check                                → All checks passed!
uv run --frozen ruff format --check                       → 302 files already formatted
uv run --frozen python scripts/build_custom.py --check    → custom_components/loxone_miniserver is current
uv run --frozen python scripts/build_strings.py --check --require-complete → generated translations and icons are up to date
```

The prek hook stack ran on both commits and passed (first attempt at the second
commit hit my command timeout inside the fast-test hook; I re-ran the identical
commit without skipping hooks — nothing was bypassed). No protected paths
touched; no network; no new English strings; CHANGELOG untouched (test and
metadata only; no user-visible behaviour change).
