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

---

# WP P.22a2 (fix round 1 of P.22a)

Branch `wp/P.22a-core-tests-flow` in `wt/P.22a2/ha-loxone-miniserver`, on top
of `eff1988`. Review answered: `P.0/reports/P.22a-review.md` (FIX FIRST).
Fix commit: `dddb534` (`tests: fix the P.22a review findings in the
core-layout suite`); this section rides as a docs commit on top.
`pyproject.toml` and every other protected path were not touched.

## Blocker 1 — the DHCP test is no longer in PR 1's file

`test_a_pending_discovery_does_not_end_a_manual_add` moved, verbatim apart
from the lazy `flow_module()` patch seam, into
`tests_core/loxone_miniserver/test_dhcp.py`, listed on the PR 2 row of
`docs/core/export-map.yaml` (`tests: [test_dhcp.py]`) — the row whose
`members_from` schedules `async_step_dhcp` and `async_step_discovery_confirm`.
The export map supports per-row `tests`, so no marking hack was needed.

Proofs (stub core trees as the reviewer built: `homeassistant/components` +
`script/hassfest` dirs, exported component appended to
`homeassistant.components.__path__` via a `-p` plugin, run from the tree's
cwd so the pytest-homeassistant plugin loads no `custom_components`):

- `uv run --frozen python scripts/export_core.py --pr 1 --dest /tmp/p22a2-exp`
  → exported `tests/components/loxone_miniserver/{__init__,conftest,test_config_flow}.py`;
  run: **19 passed**, `config_flow.__file__` = the exported file,
  `custom_components` not in `sys.modules`.
- same for `--pr 2 --dest /tmp/p22a2-exp2` → **20 passed** (the moved DHCP
  test green against the export that carries the step).

## Major 1 — the token assertion is back and non-vacuous

`test_user_step_creates_the_entry_after_a_login` answers `FakeClient.token`
with `TokenData(token=SYNTHETIC_TOKEN, valid_until=1, hash_alg="SHA256")`
(`PropertyMock` on the class, so the fresh per-attempt client sees it) and
asserts `entry.data[CONF_TOKEN] == SYNTHETIC_TOKEN` plus the token-key
subset check. Perturbation (copy in `/tmp/p22a2-perturb`,
`mapping = token.to_mapping() if token is not None else {}` →
`mapping = {}` in the running `_core/config_flow.py`):

```
FAILED tests_core/loxone_miniserver/test_config_flow.py::test_user_step_creates_the_entry_after_a_login - KeyError: 'token'
1 failed, 19 passed
```

The changelog and this report's earlier token sentence are corrected
(minor 7's second half).

## Major 2 — the two coverage rules are `todo` again

`docs/core/export-map.yaml` PR 1 no longer claims `config-flow` /
`config-flow-test-coverage` (comment says why: the cut leaves the
options-flow and subentry hooks and `_without_token` unreached → 94 %);
`tests/test_export_core.py::test_real_pr1_claims_only_what_it_can_back`
asserts `todo` again and its docstring states the measured reason instead
of pointing at the exporter. The real `--pr 1` export now writes both rules
as `todo` (seen in the export output). I left `test-before-configure`,
`test-before-setup` and `unique-config-entry` as the review left them: the
review only challenged the two coverage rules, and those claims name tests
that are in the export. Getting to `done` needs the reviewer's own recipe
(hook tests + an exporter cut of `_without_token` with the reauth row),
which is exporter follow-up, not this WP's code.

## Minors

1. **Fixed, not just documented.** Root cause (probed in-process): while the
   `tests/` suites run, the integration is (re)imported, which rebinds the
   package attribute `homeassistant.components.loxone_miniserver.config_flow`
   to the takeover wrapper; only that attribute drifted — the `sys.modules`
   alias entry stays `_core.config_flow`. The exported conftest now exposes
   `flow_module()`, which resolves via `importlib.import_module` (i.e. the
   `sys.modules` key) **when called**; the fixtures and the four patching
   tests use it. `pytest tests/config_flow tests_core` and the reverse order
   both give **82 passed** (was 17 errors / 82 passed).
2. Dead second probe answer removed: the seam now returns one identity
   `ApiKeyInfo` and the comment moved to the `miniserver.serial = stored`
   line, matching what the flow does (one probe, before the login).
3. Disclosed: in-code comment on the `cannot_connect` breaker (fault now
   fires inside `connect()`, after the serial claim, same error key) and a
   sentence in the file docstring area; also this report.
4. The no-serial seam raises with the library's literal
   `reason="probe-reply-unparsable"` (module constant, comment cites
   transport §2.7), not `config_flow.PROBE_UNPARSABLE`.
5. **Out of scope, agreed note**: the UDP-import scan and the log filter
   still cover only the `_core/` tree locally (the source suite covers the
   takeover wrapper and overlay files, and in core those files are the whole
   package). Narrowing only exists in the local alias run; porting that
   scope would mean the exported test reading custom-build-only paths, which
   core cannot run.
6. `check_firmware_floor` is not imported any more. The seam repeats its
   refusal with the public `aioloxone.structure.meets_minimum_firmware` (in
   that module's `__all__`, the same module the flow itself imports from)
   and the literal reason `"firmware-below-floor"`; the `firmware_unsupported`
   parametrization still passes.
7. The changelog entry leads with "no user-visible change", tells what
   travels to core, and states the token sentence truthfully.

## Gates (all `uv run --frozen`, all run in this session)

- `pytest -q -p no:cacheprovider tests_core` → **20 passed**
- `pytest -q -p no:cacheprovider tests/config_flow` → **62 passed**
- `pytest -q -p no:cacheprovider tests/test_export_core.py` → **111 passed**
  (added to the brief's list: the file this round changed)
- `pytest` (full, regenerates `coverage.json`) → **2431 passed, 7 skipped**
- `python scripts/check_coverage.py` → **Coverage gate passed for 71 modules**
- `mypy` → **Success: no issues found in 229 source files**
- `ruff check` → **All checks passed!**; `ruff format --check` → **299 files
  already formatted**
- `python scripts/build_custom.py --check` → **current**
- `python scripts/export_core.py --pr 1` → exit 0, "20 component files,
  3 test files", `config-flow`/`config-flow-test-coverage` among the
  rules written `todo`; submission NOT READY (expected, P.22b+ tests pending)
- Combined-order runs: both directions **82 passed** (minor 1 proof)
- prek hooks ran on the fix commit and passed (fast pytest subset, mypy,
  ruff, gitleaks, protected files, trailer check). `prek run --all-files`
  was not run separately: it is not in this brief's gate list and every
  hook it would run here ran on the commit.

## Left out

- Minor 5 (stated above), the exporter follow-up from M2's alternative
  (cutting `_without_token`), and the owner-suggested export-and-run CI check
  from the review's summary (needs the protected `ci.yaml`; an owner patch
  candidate with the P.26+ rounds).
