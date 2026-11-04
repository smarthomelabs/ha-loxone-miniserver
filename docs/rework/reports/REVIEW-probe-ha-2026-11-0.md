# REVIEW-probe-ha-2026-11-0 — MERGED: probe claims reproduced end to end, zero count deviations

Reviewed commit: `40c01a8` (single commit, single file
`docs/rework/reports/PROBE-ha-2026-11-0.md`, 265 insertions) on branch
`probe/ha-2026-11-0` (base `44e1899`). Reviewer: reviewer subagent, 2026-11-04.
Docs-only probe branch: the review standard is independent reproduction of
every claim. All reproduced; merged.

## Reproduced — (a) phcc stop-rule evidence (independent sources, 2026-11-04)

- PyPI JSON `pytest-homeassistant-custom-component`: latest **0.13.375**
  (uploaded 2026-10-25), `requires_dist` `homeassistant==2026.10.4`; **zero**
  releases mention 2026.11. Matches report.
- phcc git master (raw.githubusercontent): README breakage notice **verbatim
  identical** to the report's quote; HA-version badge still **2026.10.4**.
- Commits via GitHub API: `e75cc86a12f5` "Point users to new package (#261)"
  2026-11-03T12:58Z; `a5d0326f2bff` "Turn off dependabot (#262)"
  2026-11-03T15:28Z. Including the report's correction that the dependabot
  commit is #262, not #261.
- PyPI JSON `homeassistant`: **2026.11.0 final** latest, uploaded
  2026-11-04T18:00:10, `requires_python >=3.14.2`.

### PyPI name trap — reproduced

PyPI JSON `pytest-homeassistant`: releases are exactly `0.1.0-0.1.3` plus
`2026.11.0b4/b5/b6` — **no `2026.11.0` final**; `0.1.3` uploaded
**2020-08-12**, author Aaron Godfrey, homepage `boralyl/pytest-homeassistant`
(repo exists and is **archived**), `requires_python >=3.6`. The core package's
b6 wheel pins `homeassistant==2026.11.0b6` (verified in b6 `requires_dist`)
and its dependency set matches the report's environment table exactly
(pytest 9.0.3, pytest-aiohttp 1.1.1, pytest-asyncio 1.4.0, pytest-socket
0.8.1, pytest-xdist 3.8.0, pytest-freezer 0.4.9, requests-mock 1.12.1,
respx 0.23.1, syrupy 6.1.1, freezegun 1.5.5, paho-mqtt 2.1.0,
bleak-retry-connector 4.7.1; b6 uploaded 2026-11-04T16:39:32).
Nitpick (not material): "the project now lists under the `ohf` org" — the
boralyl repo does not redirect to an `ohf` GitHub org; it is archived in
place. The actionable core of the claim (never install bare
`pytest-homeassistant`, pin the calendar version) is fully verified.

## Reproduced — (b) the core-plugin run (fresh scratch venv, reviewer's own)

Scratch under the approved temp dir: `uv venv` + ensurepip + `pip`
(`uv pip` **guard-blocked** even against the external scratch venv —
independently re-confirming the report's G-12 method note), python 3.14.8;
`homeassistant==2026.11.0` + the b6 dependency set, then
`pytest-homeassistant==2026.11.0b6` `--no-deps` (same two-step workaround);
detached repo worktree at `40c01a8`; detached library worktree at
`f758428` via `PYTHONPATH` (verified ancestor of library main; shared
`~/github/aioloxone` untouched, still on its WIP branch).

| Report claim | Reviewer re-run |
|---|---|
| baseline aborts at `tests/conftest.py:31`, `ModuleNotFoundError: pytest_homeassistant_custom_component` | **identical**, same file:line |
| 5 import lines across 5 files, names exist unchanged in `pytest_homeassistant.{common,plugins}` | **5 files, 5 lines**; rename applied in scratch copy only, reverted after |
| **135 passed, 24 skipped, 0 failed** with `-p no:respx` | **135 passed, 24 skipped** (zero deviation) |
| same without `-p no:respx` | **135 passed, 24 skipped** |
| `HA_REQUIRE_FLOOR=1` on `tests/test_bootstrap.py` — **13 passed** | **13 passed** |
| 24 skips are all quality-scale ownership skips (`-> WP-B.x / WP-C.x`) | `-rs` dump confirms: all 24 from `test_quality_scale.py`, WP-B/C reasons; no toolchain skips; no agent-files skips with the sibling library worktree present |
| failure log #4 import-order landmine (`patch_recorder` assert) | **reproduced accidentally and exactly**: importing `plugins` after `common` in a standalone interpreter trips the assert |
| socket policy `socket_allow_hosts(["127.0.0.1"])` + `disable_socket(allow_unix_socket=True)`, `HASocketBlockedError` exported | grep of installed `plugins.py` lines 249-250; import; `test_harness_wiring` green |

## Reproduced — report quality

- Every failure in the failure log carries a cause; the two install-shape
  failures (collection abort, `ResolutionImpossible` vs the b6 pin) were both
  re-encountered by the reviewer through the same paths.
- Switch-over "needs" checklist is a faithful delta of the six-step
  `docs/development.md` "phcc HA version mapping" checklist on main
  (trigger, dependency swap, lock provenance, green-with-floor,
  retirements, CI matrix; incl. keeping `HA_REQUIRE_FLOOR=1` on `min` and
  the J-7 PEP 440 selector lesson), and matches the merged F.3/G.2/G.3
  gating language found on main ("the switch-over itself waits for a phcc
  release", "Path A", G.2 "gated with the phcc switch-over", G.3 "gated on a
  release") — all of which the probe correctly declares moot.
- B.3 section names concrete import paths, all verified importable against
  installed b6: `pytest_homeassistant.common` (MockConfigEntry,
  mock_config_flow, mock_platform, load_fixture, load_json_object_fixture),
  `.plugins` (hass, HASocketBlockedError), `.components.common`,
  `.syrupy.HomeAssistantSnapshotExtension`; knobs `ha_test_root`,
  `ha_test_config_dir`, `hass_tmp_config_dir` present; entry point
  `pytest11: pytest_homeassistant = pytest_homeassistant.bootstrap` verified.
- B.3 library-half claims verified against library `f758428`: `contract.py`
  has `connect()` and no `start_updates`; zero hits for `MiniserverHarness` /
  `run_harness` / `miniserver_harness` — matches `RUN-B.3.md`'s library gates
  verbatim.

## Reproduced — hygiene

- `git log main..probe/ha-2026-11-0 --format=%B` grepped for
  co-authored-by / assisted-by / signed-off-by: **empty**.
- Single commit, single file, docs-only; no secrets (only literal
  `127.0.0.1` from quoted plugin source).
- `uv run --frozen prek run --all-files` in a scratch checkout at `40c01a8`
  (with the new file): **all 18 hooks Passed**.

## Deviations

- **None material.** Counts exact (135/24/0, 13/0); wall time 5.4 s vs
  reported 7.2 s is not a claim. One wording nitpick recorded above
  (`ohf` org phrasing).
- Note for the switch-over PR: `aioloxone main` has already moved past
  `f758428` (now `70c1a4b`); the B.3 library-half claims were verified at the
  probe's commit and still hold there — re-check at switch-over time.

## Merge

- Observed main before CAS: `266a729` ("docs(rework): night log — runbook
  reported, its review dispatched") — main had moved past `463fdd9`,
  re-observed per protocol.
- Merged detached at `f9f2c42` (`--no-ff`, no conflicts; merge-base `44e1899`
  is an ancestor of observed main).
- This review commit follows, then CAS `update-ref refs/heads/main
  <new-tip> 266a7299a65a17dafdd83de89f2e6960e6d58a37` after ancestry check.

**MERGED**
