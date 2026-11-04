# WP-F.4: quality-scale suite — no false failures, no silent gaps

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/F.4-quality-suite-hardening` off `main` |
| Depends on | – |
| Runs in parallel with | WP-F.1, WP-F.2, WP-F.3, WP-F.5 (files: `tests/quality_scale/**`, `tests/test_quality_scale.py`, `docs/quality-scale.md` only) |
| Size | M (≈ 1–1.5 days) |
| Must merge before WP-B.3 | **yes** (I-6: B.3 flips `runtime-data`/`test-before-setup` and a delegating `__init__.py` fails them). I-11 must land before WP-B.4; I-13 before WP-B.10 |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.4 -b wp/F.4-quality-suite-hardening main
cd ~/github/wt/ha-loxone-miniserver-F.4
```

Read first: `AGENTS.md`, `.agents/skills/ha-quality-scale/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `docs/quality-scale.md`,
`docs/rework/prompts/WP-B.2-quality-scale-suite.md` (the check table),
`tests/test_quality_scale.py`, `tests/quality_scale/{checks,ast_helpers,rulefile}.py`,
`tests/quality_scale/test_selftest.py`, `tests/quality_scale/ownership.json`,
`docs/rework/prompts/WP-B.3-entry-runtime-harness.md` (Deliverables: `entry.py`, thin `__init__.py`).

## Goal

Every gated check fails only on real defects, reaches every case it claims to
check, and every rule a WP can flip has something that enforces it.

## Findings

- **I-6** (blocking-for-B.3). `checks.py:216-230` (`check_runtime_data_assigned`)
  and `:299-313` (`check_test_before_setup_raises`) treat **every** module-level
  `async_setup_entry` as the entry setup. Probe on synthetic trees:
  - `__init__.py` delegating by wrapper (`async def async_setup_entry(hass, entry): await _e.async_setup_entry(hass, entry)`)
    with the real setup in `entry.py` →
    `['__init__.py: async_setup_entry does not assign entry.runtime_data']`,
    `['__init__.py: async_setup_entry never raises a ConfigEntry* error']`
    (a re-export `from .entry import async_setup_entry` passes);
  - adding `light.py` with a platform `async_setup_entry` →
    `['light.py: async_setup_entry does not assign entry.runtime_data']`,
    `['light.py: async_setup_entry never raises a ConfigEntry* error']`.
  - `entry.runtime_data: T = …` (`ast.AnnAssign`) is not recognised.
- **I-11** (major). `tests/test_quality_scale.py:160-170`: `async_init` with source
  `reauth`/`reconfigure` always raises `HomeAssistantError("Cannot initialize a reauth flow
  without a link to the config entry")` (`homeassistant/config_entries.py:1601-1608`), and
  `dhcp` is started without discovery data. The `except Exception: continue` swallows all
  three, so the `data_description` check never sees those forms.
- **I-12** (major). `docs/quality-scale.md:37-41` says no WP can mark a rule `done` without
  its check passing. Fifteen rules have no gated check and no coverage gate:
  `action-exceptions`, `async-dependency`, `devices`, `discovery-update-info`,
  `dynamic-devices`, `entity-category`, `entity-device-class`, `entity-disabled-by-default`,
  `entity-event-setup`, `entity-unavailable`, `log-when-unavailable`,
  `reauthentication-flow`, `repair-issues`, `stale-devices`, `test-before-configure`.
  B.3 flips `async-dependency` and `log-when-unavailable`.
- **I-13** (minor). `rulefile.py:91` keeps only names longer than 3 characters.
  `load_mdi_names()` returns 7370 of the 7447 names in the header, dropping 77 real icons
  (`fan`, `key`, `lan`, `hub`, `cog`, `map`, `pin`, `tag`, `web`, …).
  `check_icons(..., {'entity': {'fan': {'x': {'default': 'mdi:fan'}}}}, names)` →
  `['icons.json uses mdi:fan, not a name of the vendored MDI list']`.
  `test_selftest.py:373-378` never checks the count.

## Deliverables

- `tests/quality_scale/checks.py`:
  - a helper `entry_setup_functions(tree)` that returns the integration's entry setup:
    the `async_setup_entry` defined in `__init__.py`; if `__init__.py` re-exports it
    (`from .x import async_setup_entry`) or its body only awaits/returns a call to an
    `async_setup_entry` of another package module (`x.async_setup_entry(...)` /
    `from .x import async_setup_entry as …`), follow it to that module's definition.
    Platform modules (stem in `Platform`) are never entry setups.
    `check_runtime_data_assigned` and `check_test_before_setup_raises` use it.
    Without any resolvable entry setup they report it as a problem; they do not pass vacuously.
  - `check_runtime_data_assigned` accepts `Assign` and `AnnAssign` to `*.runtime_data`.
  - `check_config_entry_unloading`: unchanged unless WP-F.3 reports path B with the
    owner's go for bool-returning B.3. In that case also accept
    `async_unload_platforms` whose falsy result leads to a raise of a translated
    `ConfigEntryError` in the same function, and add a self-test for both forms.
- `tests/test_quality_scale.py`:
  - `_flow_form_fields(hass, domain)` takes the domain. It starts `reauth` and
    `reconfigure` from a `MockConfigEntry` of that domain (`entry.start_reauth_flow(hass)`,
    `entry.start_reconfigure_flow(hass)`), and `dhcp` with a synthetic
    `DhcpServiceInfo(ip="127.0.0.1", hostname="loxone-test", macaddress="504f94000001")`
    (synthetic values only). A source whose `async_step_<source>` the handler defines
    but that cannot be started is a **problem**, not a `continue`. Sources the handler
    does not define are skipped and listed in the assertion message.
  - `test_every_done_rule_is_enforced`: for each rule with status `done`, either a gated
    test references it (collect from this module's `require(...)` and `_skip_while_todo(...)`
    calls by AST, plus the coverage-gated rules and `docs-*`), or `ownership.json` lists
    `"evidence": ["tests/<file>.py::<test>", …]` and every node id exists (file present,
    function defined at module level or in a class, checked by AST). Today's two `done`
    rules must pass.
- `tests/quality_scale/ownership.json`: an `"evidence": []` field for the 15 rules above,
  with `_doc` text saying the flipping WP fills it with the tests that prove the rule.
- `tests/quality_scale/rulefile.py`: `load_mdi_names` skips `#` lines and the version line
  (the first non-comment line) only. Every other line must match
  `^[a-z0-9]+(-[a-z0-9]+)*$`; anything else raises `ValueError` naming the line.
- `tests/quality_scale/test_selftest.py`:
  - entry-setup resolution: wrapper → resolved and clean; re-export → clean; platform
    `async_setup_entry` present → ignored; no entry setup at all → problem; `AnnAssign` → clean;
  - MDI: `len(load_mdi_names()) == <count parsed from the header comment>`, and `fan`,
    `key`, `lan`, `hub` present;
  - the flow extractor on a test domain: register a flow handler with phcc's
    `mock_config_flow` (plus `mock_integration`/`mock_platform` as needed) whose
    `reauth_confirm` form has a field without `data_description` in its translations. The
    extractor must report it. A handler with a clean reauth form gives no problem.
- `docs/quality-scale.md`: replace the "no WP can mark a rule done without its check passing"
  sentence with the actual rule (gated check **or** named evidence tests, enforced by
  `test_every_done_rule_is_enforced`). Document the evidence field in "To flip a rule".

## Tests (real `hass` fixture) and non-vacuity

Every new or changed check is shown to bite. Defect patches go in `tests/quality_scale/`,
so `prove_nonvacuous.sh` (production code only) does not apply. Do the
reintroduce-fail-restore by hand and record each in a commit body:
1. revert the entry-setup resolver to "every module-level `async_setup_entry`" → the platform
   self-test fails;
2. restore `len(line) > 3` → the MDI count self-test fails;
3. restore the bare `continue` in `_flow_form_fields` → the reauth extractor self-test fails;
4. flip `log-when-unavailable` to `done` with an empty `evidence` → `test_every_done_rule_is_enforced`
   fails; restore.

## Out of scope

Flipping any rule; new checks for rules beyond the evidence mechanism; `tests/conftest.py`
(B.3 owns it); workflows; hassfest content (WP-F.1).

## Rules

- Synthetic data only (`504F94000001`-style serials, `127.0.0.1`). No secrets, no real house data.
- Clean room: Home Assistant's public developer docs and core code are the sources.
- Do not push, tag, publish or open anything on GitHub; never contact a Miniserver or a
  live Home Assistant; never use `mcp__loxone__*`.
- Small conventional commits (`test(quality-scale): …`, `docs: …`). No AI attribution
  trailers, no agent `Signed-off-by`. Never push.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen pytest tests/test_quality_scale.py tests/quality_scale -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/check_coverage.py --report
uv run --frozen prek run --all-files
# HA matrix: lock (2026.10.4) above; the prebuilt 2026.11.0b0 runner `pytest-ha2026.11b`
# from docs/development.md "Local Home Assistant venvs":
PYTHONPATH=<aioloxone src>:. <runner dir>/pytest-ha2026.11b -q
# 2026.9 runner: "skipped: below floor".
```

## Report

README §4.8, plus: the four non-vacuity runs, the new MDI count, which flow sources the
extractor reaches today on the stub flow and on the test domain, and the list of
evidence-only rules that B.3 must fill when it flips `async-dependency` and
`log-when-unavailable`.
