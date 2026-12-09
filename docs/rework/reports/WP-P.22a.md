# WP-P.22a — user config-flow tests ported to the core layout

Branch `wp/P.22a-core-tests-flow` from I.7 (`f983399`). One commit:
`tests: port user config-flow tests to the core layout`. Scope per the brief:
only `tests/config_flow/test_user.py` ported; no other suite, no core checkout.

## Delivered

| File | Role |
| --- | --- |
| `tests_core/loxone_miniserver/test_config_flow.py` | the ported 13 tests (20 cases with the two parametrizations) |
| `tests_core/loxone_miniserver/conftest.py` | fixtures and helpers: `miniserver` (seams), `mock_setup_entry`, `address`/`user_input`/`start_user`/`submit`/`marker` |
| `tests_core/loxone_miniserver/__init__.py` | package marker, core test-dir style |
| `tests_core/conftest.py` | local-only alias (NOT exported; the exporter copies only PR 1's `tests:` list from `tests_core/loxone_miniserver/`) |
| `docs/core/export-map.yaml` | row `prs: 1: tests:` now lists the three files |
| `pyproject.toml` | `tests_core` in ruff `src` + per-file-ignores, mypy `files` + an `ignore_missing_imports` override for the aliased import. Owner-protected file: committed with `ALLOW_PROTECTED_EDIT=1` per the hook; flag it to the owner. |
| `tests/test_export_core.py` | `_real_copy` copies `tests_core/`; `test_real_pr1_claims_only_what_it_can_back` now expects `config-flow` and `config-flow-test-coverage` `done` (the exported tests back them) |
| `CHANGELOG.md` | `## Unreleased` entry |

## How the port runs in both trees

The exported file imports only `homeassistant.components.loxone_miniserver.*`,
`aioloxone`, `pytest_homeassistant.common` and stdlib (the exporter's
import guard passes). Locally `tests_core/conftest.py` points
`homeassistant.components.loxone_miniserver[.config_flow|.const]` at the
modules that actually run: the package object, `_core.config_flow` (where the
flow's globals live — the I.7 lesson, patch bindings where used) and `const`,
in `sys.modules` **and** as parent/package attributes (the custom package
imports its takeover `config_flow` at import time, so the attribute alone
would resolve to the subclass module without `probe`). The registered handler
stays the takeover subclass; its user step delegates into `_core.config_flow`,
so patches on the aliased module steer the running code.

The fake is `aioloxone.testing.FakeClient` — never sockets. Seams patched on
the flow module: `probe` (identity answer + the library's own
`check_firmware_floor`), `MiniserverClient` (credential check against the
library's synthetic `FAKE_PASSWORD`, records the `(user, password)` each login
was handed, builds a **fresh** `FakeClient` per attempt — a client whose
connect failed, ended fatally or was closed is not reconnectable, matching the
wire fake's fresh-connection-per-attempt semantics) and, in the DHCP test,
`HttpApi` (the one-shot probe client; the in-memory fake listens nowhere).
Faults (`Fault.CLOSE_4003/4006`, `HTTP_STATUS code=500 path=/jdev/cfg/apiKey`)
are stored on the device and re-armed on each attempt's client, so
`clear_faults()` + resubmit recovers exactly like the wire suite.

## Divergences from the source suite (all deliberate)

1. **Token.** `FakeClient.token` is always `None` (the library fake issues no
   token), so the entry has no `CONF_TOKEN` key. `entry.data[CONF_TOKEN]` and
   the two `fake.issued_tokens == ()` assertions become `miniserver.logins`:
   the refused-login test asserts `logins == [(FAKE_USER, "wrong")]` (probe
   ran first, one rejected login), the configured-serial abort asserts
   `logins == []` (identified before any login). The wire-fake suite keeps the
   original token assertions.
2. **DHCP.** The source pointed the flow's probe at the wire fake's port
   (`DHCP_PROBE_PORT`); the port patch becomes an `HttpApi` class patch.
3. **No serial.** The seam raises the library's own
   `LoxoneConnectionError(reason=config_flow.PROBE_UNPARSABLE)` — the error
   the library `probe()` raises for a reply without `snr`.
4. **UDP-discovery scan** runs over the aliased package: locally `_core/`,
   in core the shipped component — in both cases exactly what PR 1 ships.
5. Title/credential constants come from `aioloxone.testing.device`
   (`FAKE_DEVICE_NAME`, `FAKE_USER`, `FAKE_PASSWORD`); serial is the source
   suite's synthetic `504F94000001`.

## Non-vacuity (hard rule 5)

Flipping `_AUTH_ERROR_KEYS`' `invalid_auth` mapping in
`custom_components/loxone_miniserver/_core/config_flow.py` to
`cannot_connect` makes the ported suite fail: `2 failed, 18 passed`
(`test_each_error_shows_and_then_recovers[invalid_auth]`,
`test_the_probe_answer_identifies_the_box_before_the_login`). Reverted;
`20 passed` again. The tests therefore run the real flow code through the
alias, not a stub.

## Gates (all `uv run --frozen`)

- `pytest -q tests_core` → **20 passed**
- `pytest -q tests/config_flow/test_user.py` → **20 passed** (source suite intact)
- `pytest -q` (full) → **2431 passed, 7 skipped**
- `python scripts/check_coverage.py` → **passed for 71 modules**
- `mypy` → **clean, 228 files** (now includes `tests_core`)
- `ruff check` / `ruff format --check` → **clean**
- `python scripts/build_custom.py --check` → **current**
- `python scripts/export_core.py --pr 1` → **exit 0**, `PR 1: 20 component
  files, 3 test files`, lists `tests/components/loxone_miniserver/
  {__init__,conftest,test_config_flow}.py`; remaining warnings name only
  `test_init.py`/`test_switch.py` rules of later packages (expected until
  P.22b+); the "no core tests for PR 1" warning is gone. List-only mode runs
  the full validation (import guard, map, claims); no core checkout exists in
  this worktree group, so `--dest` was not run.
- prek hooks ran on the commit and passed (fast pytest subset, mypy, ruff,
  gitleaks, protected-files with the owner flag, trailer check).

## Notes for the orchestrator

- `testpaths` stays `["tests"]`: the repo-wide `pytest` does not collect
  `tests_core` yet. Wiring it into CI (or running it as its own step) is the
  owner's call, presumably with the P.26+ core PRs.
- The `pyproject.toml` edit needed `ALLOW_PROTECTED_EDIT=1`; every other file
  is normally writable.
- No live checks: nothing here asserts hardware semantics.
