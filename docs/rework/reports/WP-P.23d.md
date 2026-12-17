# WP P.23d — Core PR 1 final fixes

Work package `wt/opencode/P.23d-codex-prompt.md`, based on `3c88fd2`.

## Step 1 — Reauthentication translation ownership

The exporter leaves `config.abort.reauth_successful` to the `homeassistant`
domain. Home Assistant 2026.11.0 also supplies that domain for the default
reauth success result. The custom build keeps its existing translation
sources and generated files. `already_configured` still resolves to “Device
is already configured” through the common key because the duplicate-entry
helper uses the integration's translation domain. The compiled PR 1 config
abort keys have no overlap with the compiled `homeassistant` config abort
keys. The distinct reconfigure text still ships from row 3.

Core verification used a copy of the existing core checkout under `/tmp`
and the checkout's existing `.venv`. These commands ran from the integration
worktree with `CORE_COPY` pointing to that copy and `CORE_PYTHON` to the venv
interpreter.

```bash
UV_OFFLINE=1 uv run --frozen python scripts/export_core.py --pr 1 --dest "$CORE_COPY"
cd "$CORE_COPY"
"$CORE_PYTHON" -m script.translations develop --all
"$CORE_PYTHON" -m pytest -q -p no:cacheprovider tests/components/loxone_miniserver
```

The baseline reported `77 passed, 3 errors in 1.84s`. Each error came from
Core's teardown check for the duplicate reauth success translation. The fixed
export compiled all translations and reported `77 passed in 1.83s`.

Both exporter regressions were proved non-vacuous with `prove_nonvacuous.sh`
and a reverse patch that restored the reauth translation. Each reported one
failure with the patch and one pass after its removal.

- `tests/test_export_core.py::test_real_pr1_drops_the_strings_no_exported_step_reaches`
- `tests/test_export_core.py::test_reload_and_abort_reasons_follow_the_steps_the_flow_spells`

| Gate | Result |
| --- | --- |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests_core` | 87 passed, four snapshots passed |
| `uv run --frozen pytest -q -p no:cacheprovider --no-cov tests/test_export_core.py tests/test_core_pr1.py` | 166 passed. The PR 1 subprocess smoke test failed because the sandbox denied the fake server's loopback bind. |
| `uv run --frozen mypy` | No issues in 236 source files |
| `uv run --frozen ruff check` | All checks passed |
| `uv run --frozen ruff format --check` | 306 files already formatted |
| `uv run --frozen python scripts/build_custom.py --check` | Custom component current |
| `uv run --frozen python scripts/build_strings.py --check --require-complete` | Translations and icons current |
| `uv run --frozen python scripts/gen_supported.py --check` | Supported controls current |
| Frozen full suite with `-p no:cacheprovider --maxfail=1` | The sandbox denied the fake server's loopback bind during DHCP fixture setup |
| `uv run --frozen python scripts/check_coverage.py "$COVERAGE_JSON"` | No report was produced by the stopped full-suite run |

STEP 1 READY: strings: use the shared reauthentication success text in core exports

Home Assistant's default reauthentication abort already selects the shared
translation domain. Omit the duplicate from core exports so the reauth tests
pass Core's translation check, and retain the translations the custom build
and later export rows carry.

WP P.23d STATUS: BLOCKED | head pending integrator commit | Waiting for `committed 1` before step 2.
