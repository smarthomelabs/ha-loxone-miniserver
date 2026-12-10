# WP P.22d — run the core-layout tests in CI (owner patch)

Branch `wp/P.22d-tests-core-ci`, base head `272bc6d` (P.22b head), delivered as
commit `308960e` (`ci: propose running the core-layout tests in the default
pytest run`). No protected path was edited in the worktree; `pyproject.toml`
changes only through the proposed patch.

## Change

`docs/provenance/proposed-patches/P.22d-tests-core-in-ci.patch` — one line:
`[tool.pytest.ini_options] testpaths = ["tests"]` -> `["tests", "tests_core"]`.

- SHA-256: `4a3a6f37797d7d1ebc01dbce539940b5fe7087a441822e8b288dcdf43846916d`
- Base commit the diff was generated against: `272bc6d`.
- The commit hooks trimmed trailing whitespace in the `.patch` (the blank
  context line `" "` in the hunk); `git apply --check` on the **committed**
  copy in a clean tree passes (`APPLY-CHECK-OK`), and the diff still ends on
  the unchanged non-blank context line
  `# Bare \`async def test_*\` runs without an explicit marker (fork pytest.ini).`
- Apply: `git apply docs/provenance/proposed-patches/P.22d-tests-core-in-ci.patch`
  from the repository root; owner commits with `ALLOW_PROTECTED_EDIT=1`.
  No other proposed patch needs to land first — the `I.2-*` switch-over, the
  only earlier one editing `pyproject.toml`, is already applied in the tree
  (verified: `git apply --check` on `I.2-uv-lock-switch.patch` fails as
  already-applied, and `pyproject.toml` carries `pytest-homeassistant==2026.11.0`).

## Combined-run verification (step 1)

Done in a `/tmp/p22d` copy of the worktree (`cp -R`) with only the testpaths
line changed, `uv run --frozen ... -p no:cacheprovider`:

| order | command | result |
|---|---|---|
| default (testpaths) | `pytest` | **2458 passed, 7 skipped**, 476 snapshots passed, 7 warnings, 476.03s |
| reverse | `pytest tests_core tests` | **2458 passed, 7 skipped**, 476 snapshots passed, 7 warnings, 507.62s |
| forward explicit | `pytest tests tests_core` | **2458 passed, 7 skipped**, 476 snapshots passed, 7 warnings, 500.65s |

Both trees run in one process in all three orders; the
`tests_core/conftest.py` `homeassistant.components.loxone_miniserver`
`sys.modules` alias produced no collection or import errors in either order,
so **no tests_core fix was needed** and none was committed. For scale:
`pytest -q tests_core` alone is 27 passed in 2.27s (4 snapshots), i.e. the
combined suites add ~1 % runtime.

## Coverage (step 2)

`uv run --frozen python scripts/check_coverage.py` on the combined run
(the `pytest tests tests_core` coverage.json): every module stays above the
bar (lowest shown: `unsupported.py` 97.33 %, `value_links.py` 98.62 %,
`weather.py` 98.81 %; many at 100 %), all seven 100 % files enforced
(`config_flow.py`, `options_flow.py`, `subentry_flow.py`, `_core/config_flow.py`,
`_core/options_flow.py`, `compat/takeover/flow.py`, `diagnostics.py`):

```
Coverage gate passed for 71 modules.
```

## CI check (step 3)

`grep -n "pytest" .github/workflows/ci.yaml`: the `test` job runs
`uv run --no-sync pytest $ARGS` where `$ARGS` is coverage/plugin flags only
(no path), so `testpaths` drives collection — the patch alone makes CI run
`tests_core/`. The only explicit-path run is `pytest tests/meta` (ci.yaml
line 381, plus the same command in the `agent-files` prek hook): a deliberate
meta-test job that must not gain `tests_core`. No workflow change; the patch
does not touch `.github/workflows/`.

Side effect noted in the patch header: the `pytest-fast` prek hook
(`.pre-commit-config.yaml`, `pass_filenames: false`, no path) also relies on
`testpaths`, so the fast pre-commit subset gains the 27 core-layout tests
(2.3 s, none marked `slow`).

## Gates (in the worktree, all `--frozen`)

```
uv run --frozen pytest -q tests_core -p no:cacheprovider  -> 27 passed, 5 warnings in 2.27s; 4 snapshots passed
uv run --frozen ruff check                                -> All checks passed!
uv run --frozen ruff format --check                       -> 300 files already formatted
uv run --frozen mypy                                      -> Success: no issues found in 230 source files
```

## Not run, why

The role skill's full gate list (`check_coverage.py` on the worktree tree,
`build_strings.py --check`, `gen_*` checks, `check-aioloxone-ref.sh`,
`prek run --all-files`, full `pytest`) was not re-run: the brief names exactly
the four gates above; the branch adds one `.patch` and this report, no code,
and the combined suite plus coverage gate were measured on the /tmp copy with
this diff applied, which is what CI would run. The commit hooks (gitleaks,
protected-files, guard parity, trailer check) ran and passed on `308960e`.

## Questions

None.
