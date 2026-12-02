# WP-CI.5 — the two red CI rows: beta exit 1 over a non-snapshot file, and the e2e health-sensor race (report)

Date 2026-12-02, branch `wp/CI.5-ci-green` (from `88d5de2`). Task: two red rows
in CI run 46868983389. **(F1)** the `beta` row exited 1 with *all tests green*:
`472 snapshots passed. 1 snapshot unused.` — the beta rows' syrupy 7 counts the
takeover oracle `tests/snapshots/entity_names.json` as an unused
`unknown snapshot collection`. **(F2)** the `latest` row failed
`tests/takeover/test_e2e.py::test_end_to_end_per_variant[two_miniservers-plain-False]`
(line 377 at that revision) with exactly two extra entity ids,
`sensor.test_miniserver_watchdog_warnings` and
`sensor.test_miniserver_authentication_errors`. Both fixes are test code; no
product code, no `.ambr` file, no protected file changed, so no CHANGELOG
entry.

## F1 — versions [D], and a correction to WP-CI.4

| venv | homeassistant | pytest-homeassistant | syrupy | pytest |
|---|---|---|---|---|
| repo (min/latest, `uv.lock`) | 2026.11.0 | 2026.11.0 | **6.1.1** | 9.0.3 |
| `~/Library/Caches/pyloxone/venv-ha202612b3` | 2026.12.0b3 | 2026.12.0b3 | **7.0.2** | 9.2.0 |
| `~/Library/Caches/pyloxone/venv-ha202612b5` | 2026.12.0b5 | 2026.12.0b5 | **7.0.2** | 9.2.0 |

`scripts/beta_pair.py --locked 2026.11.0 --floor 2026.11.0` resolves to
**2026.12.0b5** today; every plugin beta b1–b5 pins `syrupy==7.0.2`. There is
therefore no b3→b5 behaviour delta: a full b3 run with the CI ARGS fails the
same way (`B3_EXIT=1`, `1 snapshot unused`). **WP-CI.4's "the phantom does not
fail the session (exit 0)" was wrong** — syrupy 7.0.2 `session.py:442-443`
(`elif not self.update_snapshots and not self.warn_unused_snapshots: exitstatus
|= EXIT_STATUS_FAIL_UNUSED`) fails an unused collection exactly like 6.1.1
`session.py:412`; WP-CI.4 never observed exit 0 for a reason of its own.

Why only beta sees the file at all [D]:

- syrupy 6.1.1 `report.py:135-144` runs discovery only `for assertion in
  self.assertions` — it scans only directories of test modules that actually
  asserted. No test asserts into `tests/snapshots`, so the oracle is never
  seen; min/latest report 0 unused.
- syrupy 7.0.2 `report.py:206-220` added: "Scan the site of every collected
  test file as well … (see #1250)". The `tests/` modules' discovery dir *is*
  `tests/snapshots`, and `walk_snapshot_dir` yields every file in it; a file no
  extension owns becomes `SnapshotUnknownCollection`
  (`snapshots=['unknown snapshot collection']`) → unused → exit 1.
  Reproduced with the CI ARGS before the fix: `B5_EXIT=1` (and `B3_EXIT=1`),
  with the finish-dump naming the file.

## F1 fix: `pytest_configure` in `tests/conftest.py`

`tests/conftest.py` gained `SNAPSHOT_DISCOVERY_IGNORED_SUFFIXES` and a
`pytest_configure` hook (`:151`) that adds `"json"` to
`config.option.ignore_file_extensions` — the value both versions feed into
discovery (`session.ignore_file_extensions` at session start, which happens
after conftest `pytest_configure`; the report reads the same `config.option`
namespace). `walk_snapshot_dir` skips a file whose last suffix is listed. The
option `--snapshot-ignore-file-extensions` exists with identical semantics in
6.1.1 and 7.0.2, so one line covers all rows; setting it in test code rather
than `pyproject.toml` addopts keeps the protected files untouched and is
visible where the oracle is explained. `--snapshot-warn-unused` was rejected:
it would also mute genuine unused `.ambr` entries.

Rejected first attempt (recorded because it looks right and is not): filtering
`discover_snapshots` in `CapabilityNeutralSnapshotExtension` only. The session's
assertion set contains, besides our subclass, plain
`syrupy.extensions.amber.AmberSnapshotExtension` and the plugin's
`pytest_homeassistant.syrupy.HomeAssistantSnapshotExtension` instances (the
fixture layers: syrupy default → plugin override → our `use_extension`), and
the collected-items loop discovers through those too — a full b5 run still
reported the phantom. The conftest-level option covers every extension.

Side effects, both wanted: `--snapshot-update` can no longer delete the oracle
as an "unused collection", and no real snapshot of this suite has a suffix
other than `.ambr`, so nothing real becomes invisible (proven below).

## F2 — root cause: the baseline was captured while a health pass was in flight

The two sensors are grown lazily and legitimately: `health.py` creates a
sensor only for keys the device reports (`_apply_sys_info` `:422` →
`_async_create_sensor` `:440`), and the fake Miniserver's `/jdev/sys/info`
carries exactly `WatchdogWarnings` and `AuthErrors`
(`aioloxone/src/aioloxone/testing/server.py:197`). The pass is a
fire-and-forget `entry.async_create_background_task`, and
`hass.async_block_till_done()` does **not** await background tasks — so after
setup, or after any reconnect (`runtime.connected` loss → backoff
`min(300, 1·2ⁿ)` scaled by jitter in [0.5, 1.0]), the sensors may not exist
yet. `_assert_reload_and_saved_storage` captured `entities_before` at exactly
such a moment on the loaded CI runner (its job log carries `Miniserver pass
ended (… watchdog: LoxoneConnectionError, close code 1006); reconnecting`
minutes before the failure), and the reconnect's pass added the two rows
*inside* the reload window: `set(entities_after) != set(entities_before)`.

The product behaviour is by design (a key the device does not report grows no
entity; nothing may assume state from a command), so the fix is the missing
quiescence wait in the test: `_await_health_sensors` (`test_e2e.py:352`),
called before the baseline (`:399`), polls until the live monitor has parsed
`sys_info` and every key it reports has its registry row
(`async_get_entity_id(Platform.SENSOR, DOMAIN, health_unique_id(serial, key))`),
bounded by `wait_until(…, within=15.0)`. It terminates on every row: the fake
always reports its two counters and every session completes a pass after
setup.

## Non-vacuity proof (rule 5)

**F2.** A throwaway probe (`tests/takeover/test_wp_ci5_repro.py`, deleted
after the proof) forced the CI ordering against the real flow and the real
helper: one-shot `Fault.HTTP_STATUS(401, path="/jdev/sys/info")` before the
takeover finish (the setup-era pass eats it — proven by the monitor's error
row appearing), then `Fault.CLOSE_CODE(1006)` (the fake's route-less socket
fault acts on every open socket at inject — the CI drop), then a
`hass.async_block_till_done` wrapper adding `asyncio.sleep(1.5)` as the
slow-runner stand-in. With the `_await_health_sensors` call cut out of the
helper it fails **5/5**, with exactly the CI signature; with the fix restored
it passes **5/5**, the real parametrized e2e test passes **6/6** and the
variant **30/30** times in a loop on latest:

```
PRE_FIX_FAILURES=5/5
E       AssertionError: assert {'binary_sens..._button', ...} == {'binary_sens..._button', ...}
E         'sensor.test_miniserver_authentication_errors'
E         'sensor.test_miniserver_watchdog_warnings'
tests/takeover/test_e2e.py:408: AssertionError   (the same assert CI reported at :377)
POST_FIX_PASSES=5/5
E2E_30=30/30
```

(The wait is non-vacuous by construction: it is precisely that call flipping
which turns the 5/5 failure into 5/5 under identical fault injection.)

**F1.** After the fix, a full b5 (and b3) run with the CI ARGS exits **0**
with `472 snapshots passed.` and no unused line (before: exit 1, 1 unused).
That the fix hides *nothing real*: appending an orphan entry to
`tests/platforms/snapshots/test_weather.ambr` (`# name:
test_wp_ci5_probe_orphan` / `'wp-ci-5-probe'` / `# ---`) still fails both
rows, then the probe was removed and the file verified byte-identical:

```
ORPHAN_LATEST_EXIT=1        2 snapshots passed. 1 snapshot unused.
ORPHAN_B5_EXIT=1            2 snapshots passed. 1 snapshot unused.
```

## Decisions

- No CHANGELOG entry, no `docs/integration.md` change: `git diff` touches
  `tests/conftest.py`, `tests/takeover/test_e2e.py` and this report only.
- `pyproject.toml`, `uv.lock`, workflows, `entity_names.json` and the library
  untouched (protected); no global `--snapshot-warn-unused`.
- The e2e wait lives in the shared helper (every caller of
  `_assert_reload_and_saved_storage` gets quiescence), not in a sleep: fixed
  sleeps would re-flake under different runner load.

## Verification (final tree, last line of each)

| check | result |
|---|---|
| `uv run --frozen pytest --cov=custom_components/loxone_miniserver --cov-branch --cov-report=term-missing:skip-covered --cov-report=json:coverage.json -p no:cacheprovider` (latest) | exit 0; `472 snapshots passed.` / `2119 passed, 7 skipped, 7 warnings in 395.24s (0:6:35)` |
| beta b5 venv, same ARGS (`PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202612b5 …`) | exit 0; `472 snapshots passed.` / `2119 passed, 7 skipped, 373 warnings in 391.15s (0:6:31)` |
| beta b3 venv, same ARGS | exit 0; `2119 passed, 7 skipped, 373 warnings in 392.68s (0:6:32)` |
| floor row (`scripts/check-aioloxone-ref.sh --path ../aioloxone` then `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha202611 -q`) | ref `e4ecd1f0…` OK; exit 0; `472 snapshots passed.` / `2119 passed, 7 skipped, 8 warnings in 387.14s (0:6:27)` |
| `tests/takeover/test_e2e.py::test_end_to_end_per_variant` × 30 (latest) | `E2E_30=30/30` |
| orphan-`.ambr` probe, latest and b5 | exit 1 both; `2 snapshots passed. 1 snapshot unused.` |
| `uv run --frozen ruff check .` / `ruff format --check .` | `All checks passed!` / `193 files already formatted` |
| `uv run --frozen mypy` | `Success: no issues found in 194 source files` |
| `build_strings.py --check --require-complete` / `gen_entity_names.py --check` / `gen_supported.py --check` / `gen_compat.py --check` | all up to date |
| `uv run --frozen python scripts/check_coverage.py coverage.json` | `Coverage gate passed for 62 modules.` |
| `uv run --frozen prek run --all-files` | every hook `Passed` |

## Review fixes (integrator, after the Opus review)

- The same baseline race was in `tests/takeover/test_adopt.py::test_second_boot_changes_nothing`
  (baseline straight after `_load`, then a reload). `_await_health_sensors` moved to
  `test_adopt.py` (next to `_entity_fragments`, which `test_e2e.py` already imports) and runs
  before that baseline too.
- The wait can no longer pass on nothing: after it, the helper asserts the reply reported at
  least one health counter.
- Backlog (product, not this package): after a restart the health sensors are only re-added
  once a sys_info pass succeeds; a refused read leaves their registry rows orphaned.
- `tests/takeover/test_e2e.py` + `test_adopt.py`: 45 passed, 4 runs.
