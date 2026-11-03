# WP-G.1 run report — the library's fake Miniserver runs under the real `hass` fixture

Branch `wp/G.1-b3-harness-wiring` (4 commits on `894fd6c`). Nothing pushed,
nothing merged, no PR or issue touched; no `mcp__loxone__*` call; the live
Miniserver and the owner's Home Assistant were never contacted. No secret left
code, test, log or this report — everything is loopback (`127.0.0.1`),
TEST-NET-1 (`192.0.2.1`) or the fake's synthetic data.

Worktree: `/private/var/folders/.../opencode/G.1/ha-loxone-miniserver` with
`../aioloxone` a detached worktree of library `main` (`df26724`). The package's
recipe asked for `~/github/wt/G.1`; this agent's sandbox denies a command
`cwd` outside the repository (`permission denied: external_directory`), so the
worktrees were created with `git -C` from the two repos into the approved temp
dir and the branch lives in `ha-loxone-miniserver` as intended (the
orchestrator pre-approved that fallback).

## 1. What changed and the commits

| File | Change |
|---|---|
| `pyproject.toml` | pytest addopts gain `-p no:aioloxone` with the reason (J-2): aioloxone ships `aioloxone.testing.pytest_plugin` as a `pytest11` entry point, so an installed library plus a conftest registration is "Plugin already registered under a different name". Same switch the library uses in its own `pyproject.toml`. No dependency, no lock change. |
| `tests/conftest.py` | `pytest_plugins = ["aioloxone.testing.pytest_plugin"]` at module level (the single registration on both toolchains, J-2) and `pytest_collection_modifyitems`, which splices pytest-socket's `socket_enabled` into `item.fixturenames` **before** `fake_miniserver` / `fake_miniserver_factory`, for tests that request one and for no other test (J-1). Docstring says why that does not reopen the network. |
| `tests/test_harness_wiring.py` | new (4 tests, real `hass`, no mocks): HA's own `async_get_clientsession(hass)` GETs `{fake.url}/jdev/cfg/apiKey` → 200 and opens/closes `fake.ws_url`; the factory fixture starts a second fake; a test **without** the fake still gets phcc's blocked-socket error on `socket.socket()`; a test **with** the fake gets `SocketConnectBlockedError` on a `connect` to `192.0.2.1:80` — the deliverable-2 "verify, don't assume" check. |
| `tests/quality_scale/checks.py` | the entry-setup resolver becomes `entry_functions(tree, platform_names, want)` over a small `_EntryResolver` (name + noun): definition in `__init__.py`, re-export (aliased or not) or pure wrapper, followed to the defining module; platform modules ignored; missing `__init__.py`, missing hook, delegation hole and cycle stay problems. `entry_setup_functions` / `entry_unload_functions` name the two hooks. `check_config_entry_unloading(tree, platform_names)` (J-6) now resolves the entry unload the same way and checks **only** the resolved function; message shapes kept. |
| `tests/test_quality_scale.py` | caller of the reworked check passes `PLATFORM_NAMES` (like every other entry-rule call). |
| `tests/quality_scale/test_selftest.py` | unload cases next to the setup cases: wrapper-clean, re-export-clean, aliased-wrapper-clean, wrapper→`entry.py` **without** `or_raise` → problem naming `entry.py`, no unload → problem (and missing `__init__.py` → problem), platform unloads ignored, delegation to a missing `entry.py` → problem, delegation cycle → problem. |
| `docs/development.md`, `CHANGELOG.md` | "Fake Miniserver in tests" (plugin wiring, sockets, six-line example) under "Everyday commands"; one `## Unreleased` entry. |

```
96af677 2026-11-03 docs(development): how the fake Miniserver reaches the suite
45baa4e 2026-11-03 test(quality-scale): resolve the entry unload like the entry setup
809a2c8 2026-11-03 test(harness): run the library's fake Miniserver under the real hass fixture
```

plus this report. No rule flipped; nothing under `custom_components/` touched;
no prompt file touched; no owner patch written (none needed —
`scripts/guard/check_protected.sh` does not list `pyproject.toml`).

## 2. Verification (all in the worktree, 2026-11-03)

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | `OK: aioloxone resolves to …/G.1/aioloxone at df26724 == ~/github/aioloxone@main` |
| `uv sync --frozen` | pass, `Checked 162 packages` (nothing added; `uv.lock` unchanged) |
| `uv run pytest -q` (uv venv, HA 2026.10.4) | **111 passed, 25 skipped** (baseline `894fd6c`: 99/25 → +12 tests, skip set identical) |
| quality subset `tests/test_quality_scale.py tests/quality_scale` | **62 passed, 24 skipped** (baseline 54/24) |
| `uv run ruff check .` / `ruff format --check .` | pass, 21 files |
| `uv run mypy` | success, 21 source files (strict) |
| `uv run prek run --all-files` | **16/16 hooks pass** (gitleaks, protected files, agent files, fast pytest included) |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q` | **112 passed, 24 skipped, 3 warnings** (baseline `894fd6c` on the same runner: 100 passed, 24 skipped → +12, skip set identical) |
| `uv run pytest --snapshot-update` | not needed: no snapshot changed (`tests/snapshots/` untouched) |

Same pass/skip set on both toolchains plus the twelve new tests: the only
difference between the two skip lists is the pre-existing
`tests/test_bootstrap.py::test_toolchain_meets_floor` skip, which the uv venv
(2026.10.4) takes and the floor runner (2026.11.0b0) does not. Commands ran
with `--frozen`/`--no-sync`: bare `uv run` re-locks `uv.lock` in a worktree
(§6).

## 3. Non-vacuity — the harness wiring (each defect restored afterwards)

Runs on the final tree; `uv` = `uv run pytest tests/test_harness_wiring.py`,
floor = the same file on `pytest-ha2026.11b`.

1. **splice removed** (`requested = set()`): `1 failed, 1 passed, 5 errors` —
   both `fake_miniserver` tests `ERROR` at setup with
   `pytest_homeassistant_custom_component.plugins.HASocketBlockedError: A test
   tried to use socket.socket.` (raised from the fake's `asyncio.start_server`)
   and the factory test fails at `factory.create()`. Restored → `4 passed`.
2. **`socket_enabled` appended *after* the fake** instead of spliced before
   it: `2 passed, 4 errors` — the same two setup errors, so *position*, not
   the mere presence of the fixture, is what makes the fake start. (The
   factory test survives that defect because that fixture binds nothing
   itself, the test does — it still needs the splice: see 5.)
3. **splice applied to every test** instead of only to tests requesting a
   fake: `test_sockets_stay_blocked_without_a_fake` **fails** (`1 failed,
   3 passed`) — the scoping is enforced and phcc's default stays in force for
   every other test.
4. **`-p no:aioloxone` dropped from the addopts** (uv venv): collection aborts —
   `ValueError: Plugin already registered under a different name:
   aioloxone.testing.pytest_plugin=<module 'aioloxone.testing.pytest_plugin' …>`.
   Restored → `4 passed`.
5. **`pytest_plugins` removed**: on the floor runner
   `E fixture 'fake_miniserver' not found` and
   `E fixture 'fake_miniserver_factory' not found`, `1 passed, 3 errors`;
   **and the same in the uv venv** (`1 passed, 3 errors`), because
   `-p no:aioloxone` is what stops the entry point from being a silent
   fallback — the pair is load-bearing on both toolchains. Restored →
   `4 passed` on the uv venv and `4 passed, 3 warnings` on the floor runner.
6. **the loopback-only assertion itself**: probe pointed at an *allowed* host
   (`127.0.0.1:9`) instead of TEST-NET-1 →
   `test_the_running_fake_still_reaches_nothing_but_loopback` fails with
   `ConnectionRefusedError`, so its `SocketConnectBlockedError` is pytest-socket
   refusing a non-loopback destination and not just any failed `connect`.

## 4. Non-vacuity — the unloading check (two runs)

1. **old check body restored** ("every module-level `async_unload_entry`, no
   resolution"): **7 selftests fail** —
   `test_entry_unload_wrapper_delegates_to_module_and_is_clean`,
   `test_entry_unload_alias_wrapper_is_clean`,
   `test_entry_unload_wrapper_to_module_without_or_raise_is_a_problem`,
   `test_entry_unload_missing_is_reported_not_vacuous`,
   `test_entry_unload_platform_unloads_are_ignored`,
   `test_entry_unload_delegation_to_missing_module_is_reported`,
   `test_entry_unload_delegation_cycle_is_reported`; restored → **47 passed**.
   `test_entry_unload_reexport_is_clean` passed under the old body too (it
   happened to find the definition in `entry.py`), which is why that shape is
   asserted through `entry_unload_functions` as well — that is what makes it a
   statement instead of a pass.
2. **synthetic `entry.py` stripped of `async_unload_platforms_or_raise`** (new
   body in place): the four *clean* unload selftests go red (wrapper,
   re-export, alias, platform-ignored) while the problem selftests stay red on
   their problem — the green a delegating `__init__.py` gets under the new
   body means the guarded helper is in the resolved function.

## 5. Hand-off for WP-G.13 (B.3's harness section)

> The `fake_miniserver` and `fake_miniserver_factory` fixtures come from
> `aioloxone.testing` via `tests/conftest.py` (registered once there, with
> `-p no:aioloxone` in the pytest addopts); never add a second registration —
> no `-p aioloxone…` on a command line and no copy of the fixtures into this
> repository — and never re-declare them in a platform test file.

For B.3's own `__init__.py`: `config-entry-unloading` now follows a wrapper
(`await _entry.async_unload_entry(hass, entry)`) or a re-export into `entry.py`
and checks that function, so the thin init it is told to write is clean;
`async_unload_platforms_or_raise` must be called in the module that really
unloads the platforms. `check_config_entry_unloading` takes `platform_names`
now, like the other entry-rule checks.

## 6. Notes, deviations and owner items

* **Worktree location** (deviation, pre-approved): `~/github/wt/G.1` was
  unusable for this agent's sandbox (no command `cwd` outside the repository);
  the worktrees live under the approved temp dir, created with `git -C` from
  both repos. `wp/G.1-b3-harness-wiring` is a branch of `ha-loxone-miniserver`
  (tip = this report's commit); the three scratch worktrees (package, library
  `main`, `main` baseline) are removed once verification has run, so the
  reviewer's own
  `git worktree add ~/github/wt/ha-loxone-miniserver-review-G.1 wp/G.1-b3-harness-wiring`
  is the checkout to work in.
* **Files beyond the deliverable list**: `tests/test_quality_scale.py` (the one
  call site of the reworked check), `CHANGELOG.md` `## Unreleased` (hard rule
  12) and the extra `fake_miniserver_factory` test. Nothing else.
* **`uv run` re-locks `uv.lock` in a worktree.** With `../aioloxone` at `main`,
  bare `uv run <cmd>` rewrote the lock's `[package.metadata.requires-dev]`
  section for the editable library (its dev group gained `hypothesis`,
  `mutmut`, `pytest-benchmark`, `types-jsonschema`). The change was reverted
  and every command here runs with `--frozen`/`--no-sync`; rule 12's bare
  `uv run pytest` still invites the churn. **For WP-G.2** (J-3/J-4): either the
  docs and hooks say `uv run --frozen`, or the lock has to be regenerated
  against a library ref that carries those dev groups — as it stands a worktree
  that follows the documented setup dirties a file it is told never to touch.
* **phcc's `verify_cleanup` counts blocked-socket errors.** A test that
  deliberately trips the socket block must clear
  `HASocketBlockedError.instances`, or it fails in teardown with "the test
  opens sockets"; `test_sockets_stay_blocked_without_a_fake` does exactly that,
  with the reason in its docstring. B.3 hits the same thing if it probes the
  guard.
* **Library doc nit (owner item, not touched here):** the
  `fake_miniserver_factory` fixture docstring in `aioloxone` says
  `fake = await fake_miniserver_factory(config)`, but `FakeMiniserverFactory`
  is not callable — the API is `await factory.create(config)` plus `stop()` and
  `aclose()`. This suite uses `create()`. A one-line library doc fix; nothing
  outside this repository was modified.
* `tests/quality_scale/checks.py` keeps its no-`homeassistant`-import rule, so
  `platform_names` still arrives as data — the reason
  `check_config_entry_unloading` grew the argument instead of deriving it.
