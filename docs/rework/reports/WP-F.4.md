# WP-F.4 run report — quality-scale suite: no false failures, no silent gaps

Branch `wp/F.4-quality-suite-hardening` (5 commits on `57901fd`), worktree
`~/github/wt/ha-loxone-miniserver-F.4`. Nothing pushed, nothing merged; no
`mcp__loxone__*` call; the live Miniserver and the owner's Home Assistant
were never contacted. No secret left code, fixture, log or this report —
all synthetic (`127.0.0.1`, `504f94000001`, `loxone-test`).

## 1. What changed and the commits

| File | Change |
|---|---|
| `tests/quality_scale/checks.py` | new `entry_setup_functions(tree, platform_names)`: the entry setup is the module-level `async_setup_entry` of `__init__.py`; a re-export (`from .entry import async_setup_entry`) or a pure wrapper (body only awaits/returns `x.async_setup_entry(...)` / an aliased import call, trailing `return None` tolerated) is followed to the defining module; platform modules are never entry setups; missing `__init__.py`, delegation holes and cycles are problems — never a silent pass. `check_runtime_data_assigned` / `check_test_before_setup_raises` use it; the former accepts `Assign` **and** `AnnAssign` to `*.runtime_data` (I-6). `check_config_entry_unloading` **unchanged** (the bool-returning variant stays gated on WP-F.3 reporting path B with the owner's go). |
| `tests/test_quality_scale.py` | `_flow_form_fields(hass, domain)` → `(fields, skipped, start_problems)`: reauth/reconfigure start from a `MockConfigEntry` of the domain (`entry.start_reauth_flow(hass)` / `entry.start_reconfigure_flow(hass)` — phcc's `MockConfigEntry` carries both; HA core `ConfigEntry` does **not**, in 2026.10.4 nor in 2026.11.0b0), dhcp carries a synthetic `DhcpServiceInfo(ip="127.0.0.1", hostname="loxone-test", macaddress="504f94000001")`. A defined source that cannot be started is a **problem**; `data_entry_flow.UnknownStep` (handler lacks `async_step_<source>`) is skipped and listed in the assertion message (I-11). New `test_every_done_rule_is_enforced`: every `done` rule needs a gated check (collected by AST from this module's `require(...)`/`_skip_while_todo(...)`, plus the coverage-gated rules and `docs-*`) **or** an `ownership.json` `"evidence"` list whose `tests/<file>.py::<test>` node ids all resolve to a real test function (I-12). |
| `tests/quality_scale/rulefile.py` | `load_mdi_names` skips `#` lines and the version line only; every other line must match `^[a-z0-9]+(-[a-z0-9]+)*$` or a `ValueError` names the line (I-13). `load_ownership` returns `dict[str, dict[str, Any]]` for the new evidence list. |
| `tests/quality_scale/ownership.json` | `"evidence": []` rows for the 15 rules without a gated check + metadata text in `_source` (I-12). |
| `tests/quality_scale/test_selftest.py` | entry-setup resolution: wrapper→resolved+clean (incl. aliased `from .entry import … as _setup`), re-export→clean, platform setups ignored, no-entry-setup→problem, delegation hole→problem, cycle→problem, `AnnAssign`→clean; MDI: `len(load_mdi_names()) ==` count parsed from the header comment, `fan`/`key`/`lan`/`hub` present, corrupt line → `ValueError`; flow extractor on a test domain via phcc `mock_platform` + `mock_config_flow` (no such export exists in `pytest_homeassistant_custom_component.__init__`; it is in its `common`): a `reauth_confirm` field without `data_description` **is reported**, a clean form is not, an unstartable defined source **is a problem**, undefined sources are skips. |
| `docs/quality-scale.md` | "no WP can mark a rule `done` without its check passing" replaced by the real rule (gated check **or** named evidence tests, enforced by `test_every_done_rule_is_enforced`); new step 4 in "To flip a rule" documents the `evidence` field and lists the 15 evidence-only rules; parts-table row for `ownership.json` mentions evidence. |

```
3bf3c89 2026-11-03 00:43 docs(quality-scale): the real enforcement rule and the evidence field
9be292f 2026-11-03 00:43 test(quality-scale): every done rule needs a gated check or evidence
1d4b645 2026-11-03 00:17 test(quality-scale): start every flow source with the data it demands
d13061c 2026-11-03 00:13 test(quality-scale): resolve the entry setup instead of any module's
fd82f65 2026-11-03 00:06 test(quality-scale): load every MDI name and reject corrupt list lines
```

No rule flipped; no `tests/conftest.py`, workflow, hassfest or production
code touched. Out-of-scope items left alone by design: the 15 rules stay
`todo`; `check_config_entry_unloading` unchanged; `CHANGELOG.md` is outside
this package's file scope — the merger/owner adds the `## Unreleased` line
(one sentence: the quality-suite hardening), since WP-F.4 may not edit it.

## 2. Verification (all run in the worktree, 2026-11-02/03)

| Command | Result |
|---|---|
| `uv sync --frozen` | pass (per the orchestrator: never `--locked`, no `uv.lock` committed) |
| `uv run pytest -q` (HA 2026.10.4) | **90 passed, 24 skipped** (baseline `57901fd`: 78/24 → +12 tests, skip count unchanged) |
| `uv run pytest tests/test_quality_scale.py tests/quality_scale -q` | **54 passed, 24 skipped** (baseline 42/24) |
| `uv run ruff check .` / `ruff format --check .` | pass, 18 files |
| `uv run mypy` | success, 18 source files (strict) |
| `uv run python scripts/check_coverage.py` | "Coverage gate passed for 4 modules" |
| `uv run prek run --all-files` | **16/16 hooks pass** |
| `PYTHONPATH=~/github/aioloxone/src:. …/pytest-ha2026.11b -q` | **90 passed, 24 skipped, 1 warning** (the preexisting venv `PytestAssertRewriteWarning: anyio`); quality subset 54/24 |
| 2026.9 runner | **skipped: below floor** (D2 floor is 2026.11.0; per package) |

The 24 skips are exactly the gated checks from the baseline (same reasons,
owning WP named); `test_every_done_rule_is_enforced` runs and passes today
(the two `done` rules, `brands` and `integration-owner`, are gated via
`require(...)`).

## 3. Non-vacuity evidence (four runs, each defect restored after)

Defect patches touch `tests/quality_scale/**`, so `prove_nonvacuous.sh`
(production code only) does not apply; each was done by hand and is recorded
in the commit body of the matching commit.

1. **I-6 resolver** — reverted `entry_setup_functions` to "every module-level
   `async_setup_entry`": `test_selftest.py` → **6 failed, 33 passed**
   (`…_wrapper_delegates_to_module_and_is_clean`, `…_alias_wrapper_is_clean`,
   **`…_platform_setups_are_ignored`**, `…_missing_is_reported_not_vacuous`,
   `…_delegation_to_missing_module_is_reported`, `…_delegation_cycle_is_reported`);
   restored → 39 passed.
2. **I-13 MDI** — restored `len(line) > 3`: **2 failed** —
   `AssertionError: 7370 loaded, 7447 declared in the header comment` —
   (`test_vendored_mdi_list_is_complete_and_versioned`,
   `test_mdi_loader_accepts_short_names_and_rejects_corruption`);
   restored → 39 passed.
3. **I-11 extractor** — restored bare `async_init` + bare `except Exception:
   continue`: **2 failed**
   (`test_flow_extractor_reports_reauth_field_without_description`,
   `test_flow_extractor_reports_unstartable_source_as_problem`);
   restored → 39 passed.
4. **I-12 enforcement** — flipped `log-when-unavailable: done` with the empty
   `evidence` list: `test_every_done_rule_is_enforced` **failed** with
   `log-when-unavailable: done without a gated check and without evidence in
   ownership.json`; restored → 1 passed.

## 4. What the flow extractor reaches today

* **Stub flow (the real DOMAIN, probed with `config-flow` flipped to `done`
  locally and reverted; the flip is *not* on the branch):** `user`, `dhcp`
  and `integration_discovery` start and abort without a form (stub user step
  + the `ConfigFlow` base's discovery steps) → `steps` empty, as expected
  until WP-B.4 builds real forms; `reauth` and `reconfigure` are skipped and
  listed (`UnknownStep` — the stub defines neither, and the base class has no
  reauth/reconfigure step). No source was "defined but unstartable".
* **Test domain (`quality_scale_probe` in `test_selftest.py`):**
  `reauth` reaches the `reauth_confirm` form and a field without
  `data_description` is reported; a clean form gives nothing; a defined step
  that raises on start is a problem; `reconfigure` is the only skip
  (user/dhcp/integration_discovery again come from the base and abort).
  Note for B.4: because the `ConfigFlow` base implements `async_step_user`,
  `async_step_dhcp` and `async_step_integration_discovery`, "source not
  defined" can only realistically happen for `reauth`/`reconfigure` — every
  other source must at least be *startable*; `integration_discovery` is
  started bare (`data=None`), the shape B.4's own flow tests already use.

## 5. MDI loader

`load_mdi_names()` now returns **7447** names — equal to the count declared
in the vendored header (`@mdi/svg 7.4.47 … 7447 names`), vs 7370 before
(the old `len(line) > 3` filter dropped 77 real names incl. `fan`, `key`,
`lan`, `hub`). The selftest pins the count against the header comment and
the presence of those four; a line not matching `^[a-z0-9]+(-[a-z0-9]+)*$`
now raises `ValueError` naming the line.

## 6. Evidence-only rules B.3 must fill when flipping

The 15 rows with `"evidence": []`: `action-exceptions`, `async-dependency`,
`devices`, `discovery-update-info`, `dynamic-devices`, `entity-category`,
`entity-device-class`, `entity-disabled-by-default`, `entity-event-setup`,
`entity-unavailable`, `log-when-unavailable`, `reauthentication-flow`,
`repair-issues`, `stale-devices`, `test-before-configure`. **WP-B.3 flips
two of them** — `async-dependency` and `log-when-unavailable` — and must
replace each empty list with node ids of tests that prove the rule (node
ids that do not exist fail the suite exactly like an empty one).

## 7. Deviations and notes for the reviewer

* `entry_setup_functions` and the two entry checks take
  `platform_names: frozenset[str]` (the package sketch showed `entry_setup_functions(tree)`):
  `checks.py` is deliberately HA-independent (no `homeassistant` import —
  its docstring and `ast_helpers` policy), so the `Platform` names come in
  as data, exactly like `check_parallel_updates`/`check_entity_translations`
  already do.
* `entry.start_reauth_flow(hass)` / `entry.start_reconfigure_flow(hass)` are
  phcc `MockConfigEntry` methods (verified present in both matrix venvs);
  HA core `ConfigEntry` gained no such methods through 2026.11.0b0, so the
  package text is satisfied through the mock class only.
* Menu-option walk in `_collect_forms` keeps its tolerant `except Exception`
  (an option needing more data stays unshown) — the package's "problem, not
  a continue" rule is about *sources*; unchanged on purpose.
* The re-export shape `from .entry import async_setup_entry` was accepted by
  the OLD checks only incidentally (it happened to find the def in
  `entry.py`); it is now accepted by resolution, and an *aliased* bare
  re-export without a wrapper (`import … as _setup`, no `async_setup_entry`
  binding in `__init__.py`) is correctly "no resolvable entry setup" — an
  alias is not an entry point.
