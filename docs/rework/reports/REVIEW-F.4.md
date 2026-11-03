# WP-F.4 review — quality-scale suite: no false failures, no silent gaps

Branch `wp/F.4-quality-suite-hardening` (`fd82f65`..`2020076`, 6 commits on
`57901fd`), reviewed against the package
(`docs/rework/prompts/WP-F.4-quality-suite-hardening.md`), not the report.
Review worktree `~/github/wt/ha-loxone-miniserver-review-F.4` (detached at
`2020076`; the branch name itself is still held by the runner's worktree,
untouched). Full `main...HEAD` diff read line by line, plus the producing side
of every value the new code consumes (`ast_helpers`, `rulefile`, HA core's
`data_entry_flow`/`config_entries` in the locked 2026.10.4 and the floor venv).
No live Miniserver, no owner HA instance, no `mcp__loxone__*`, nothing pushed.
`~/github/aioloxone` untouched (read-only). No secret in the added lines
(only the package's synthetic `127.0.0.1` / `loxone-test` / `504f94000001`;
`password` appears only as a field name and a label). No `Co-Authored-By`/
`Assisted-by`/agent `Signed-off-by` in any commit message
(`git log main..HEAD --format=%B | grep -iE …` empty). No agent commit
rewritten; nothing fixed by me beyond the review file and the agreed
CHANGELOG line.

## Verdicts against the package

| deliverable | verdict |
|---|---|
| I-6 `entry_setup_functions` (`checks.py:362`) + both entry checks use it | **done**. Reproduced all four probes of the finding report against the merged code: wrapper-by-`_e.async_setup_entry` → `[]`/`[]`; `from .entry import async_setup_entry` → `[]`/`[]`; `light.py` platform setup present → `[]`/`[]`; `entry.runtime_data: T = …` (`AnnAssign`) → `[]`. Every unresolvable shape is a problem, never a silent pass — verified beyond the selftests: delegation to a module outside the tree (`…delegates to entry.py, which is not in the tree`), delegation hole (target exists but holds no setup), a cycle (`entry-setup delegation cycle through __init__.py`), several delegation targets, a missing `__init__.py`, and `from . import *` style re-exports (skipped by `_module_bindings`, so "no resolvable entry setup"). `platform_names` as a parameter (package sketch showed one argument) is the right call: `checks.py` keeps its no-`homeassistant`-import policy, matching `check_parallel_updates`/`check_entity_translations`. All call sites updated; no other caller in the tree. |
| I-11 `_flow_form_fields(hass, domain)` | **done**. reauth/reconfigure start from a `MockConfigEntry` of the domain, dhcp carries the synthetic `DhcpServiceInfo`. Verified in the locked HA that `data_entry_flow.UnknownStep` is raised *only* by the `hasattr(flow, "async_step_<step>")` guard (`homeassistant/data_entry_flow.py:579-585`) — so "skipped" really does mean "the handler defines no such step"; that version has no source-allow-list gate to hide behind. Base `ConfigFlow` does define `async_step_user`/`_dhcp`/`_integration_discovery` (`config_entries.py:3421,3474,3486`) and no reauth/reconfigure, which is exactly what the report's §4 note to WP-B.4 claims. |
| I-12 `test_every_done_rule_is_enforced` + `evidence` rows | **done**. Exactly the 15 rules named in the package got `"evidence": []` (counted: 15 rows, all empty, none extra); the two `done` rules (`brands`, `integration-owner`) pass through the AST-collected `require(...)` set, and the test itself is ungated, so it runs on every suite. Node ids must resolve to a real function by AST. |
| I-13 `load_mdi_names` | **done**. 7447 names, equal to the header's declared count; `fan`/`key`/`lan`/`hub` present; `check_icons` now accepts `mdi:fan` (the I-13 probe returns `[]`); a corrupt line raises `ValueError` naming it. |
| `check_config_entry_unloading` | **correctly unchanged** — the bool-returning variant stays gated on WP-F.3 path B with the owner's go, as the package requires. |
| `docs/quality-scale.md` | **done** — the false "no WP can mark a rule done without its check passing" sentence is gone; the two enforcement kinds and the evidence step (new step 4, renumbered) are documented and match the code. |
| out of scope | **clean** — no rule flipped, `quality_scale.yaml` untouched (verified by re-flipping locally, see below), no `tests/conftest.py`, no workflow, no hassfest content, no production code, no `uv.lock`, no `CHANGELOG.md` (merger line below). One `noqa: BLE001`, no debug/`xfail`/extra skips added. |

## Findings

None blocking; all three severities below are latent or cosmetic, and each
fails loudly rather than silently where it matters.

1. [SUGGESTION] `tests/test_quality_scale.py:108` — `_enforced_rule_ids()`
   counts *every* `docs-*` rule as enforced, but the docs check enforces only
   rules that appear in `DOCS_SECTIONS` (`checks.py:82-96`, guard at
   `checks.py:882`). `docs-conditions` and `docs-triggers` are in neither;
   both are `exempt` today, so nothing is hidden now, but a future flip of
   either to `done` would satisfy `test_every_done_rule_is_enforced` with
   nothing behind it. Fix: build the set from the mapped rules —
   `rules = {rule for rule in STATUS if rule in DOCS_SECTIONS} | set(_COVERAGE_GATED_RULES)`
   (import `DOCS_SECTIONS` from `.checks`) — so "the docs check enforces it"
   is true by construction.
2. [SUGGESTION] `tests/test_quality_scale.py:120-141` — `_evidence_node_exists`
   accepts any module-level or class-level *function*, so an evidence id can
   resolve to something pytest never collects. Confirmed on the merged tree:
   `tests/test_quality_scale.py::require` → `True`. A WP that names a helper
   or fixture instead of a test would then mark its rule `done` behind an
   unenforced "evidence". Fix: require the last segment to start with `test`
   (`return any(fn.name.startswith("test") for fn in defined)`) and reject
   `parts[0] == "tests/conftest.py"`; the same line is where a real pytest
   node id for a class method (`tests/x.py::TestY::test_z`) is rejected by
   `len(parts) != 2` (loud, not silent — accept 3-part ids or keep the
   documented 2-part form, which the docs and `_source` do state).
3. [NIT] `tests/quality_scale/checks.py:337` — the "no resolvable entry setup"
   message hard-codes `__init__.py` even when the failure is in the module the
   wrapper delegated to; observed on the merged code: `entry.py: no resolvable
   entry setup (__init__.py defines no async_setup_entry and neither
   re-exports nor delegates to one)`. Fix: phrase it from `module_key`, e.g.
   `f"{module_key}: no entry setup — it defines no async_setup_entry and
   neither re-exports nor delegates to one"`.
4. [NIT] `tests/quality_scale/checks.py:278-317` — a thin `__init__.py` whose
   body delegates *and* does anything else (e.g. also
   `async_forward_entry_setups`) is no longer a pure delegator, so the check
   treats `__init__.py` as the real setup and reports
   `__init__.py: async_setup_entry does not assign entry.runtime_data`
   (reproduced). That is the package's definition of the wrapper and matches
   WP-B.3's "thin; delegates to `entry.py`", so it is not a defect today — but
   it is the one shape that could surprise B.3, so consider widening the
   delegation rule (allow other statements if one is a bare
   `await x.async_setup_entry(…)`) or naming the two accepted shapes in the
   message.
5. [NIT] `tests/quality_scale/ownership.json:2` — the new `_source` text says
   rows carry an "`_evidence` list"; the key is `evidence`. One character.

Overall assessment: **approve** (comment-level notes only).

## What I re-ran myself

All in `~/github/wt/ha-loxone-miniserver-review-F.4` unless stated.

| check | result |
|---|---|
| `uv sync --frozen` | pass; `uv.lock` not modified (the REVIEW-B.2 finding-5 rewrite did not recur) |
| `uv run pytest -q` | **90 passed, 24 skipped** (report claim confirmed) |
| baseline `57901fd` in a throwaway worktree | **78 passed, 24 skipped**; normalised the `-rs` skip lines (stripped line numbers) and diffed: **skip sets identical** — same 20 skip reasons, same owning WPs, only the passed count moved (+12) |
| `uv run pytest tests/test_quality_scale.py tests/quality_scale -q` | **54 passed, 24 skipped** (report claim confirmed); `test_every_done_rule_is_enforced` runs and passes (not skipped) |
| `uv run ruff check .` / `ruff format --check .` | pass, 18 files |
| `uv run mypy` | success, 18 source files |
| `uv run python scripts/check_coverage.py` | "Coverage gate passed for 4 modules" |
| `uv run prek run --all-files` | **16 hooks, 16 passed** |
| floor row `PYTHONPATH=~/github/aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q` | **90 passed, 24 skipped, 1 warning** — the known pre-existing `PytestAssertRewriteWarning: anyio` |
| `pytest-ha2026.9` | **skipped: below floor** (D2 floor is 2026.11.0; `docs/development.md` §"Local Home Assistant venvs") |
| non-vacuity proof I re-ran (the MDI one) | restored `len(line) > 3` in `rulefile.py` by hand → `2 failed, 37 passed`, `AssertionError: 7370 loaded, 7447 declared in the header comment`, the same two tests the report names; restored from backup, `git status --short` empty, 39 passed |
| report §4 flow probe (my own re-run) | flipped `config-flow: todo → done` locally and reverted: `test_config_flow_fields_translated` fails with `the flow manager showed no forms at all (sources skipped as not defined: reauth, reconfigure)` — i.e. no false pass, no defined-but-unstartable source, and the assertion message names the skips, exactly as the report states; **the flip is not on the branch** (tree verified clean after) |
| findings-report probes | the four I-6 shapes and the `mdi:fan` `check_icons` probe, all clean on the merged code (see the verdict table) |

## Notes for the next packages

- **WP-B.3**: the resolver accepts exactly two thin-`__init__.py` shapes (a
  re-export of `async_setup_entry`, or a body that only awaits/returns the
  delegated call, an optional trailing `return None` tolerated); findings 3
  and 4 above are the two messages worth reading before B.3 is written.
  `async-dependency` and `log-when-unavailable` must arrive with non-empty
  `evidence` node ids — an empty or non-existent id fails the suite like an
  empty one.
- **WP-B.4**: `user`, `dhcp` and `integration_discovery` are always at least
  startable (the `ConfigFlow` base implements them and aborts), so
  "source not defined" can realistically only be `reauth`/`reconfigure`;
  `dhcp` is started with a `DhcpServiceInfo` and `integration_discovery` bare
  (`data=None`). Until B.4 shows a real form, `config-flow` cannot go `done`
  honestly — `assert steps` is the guard.
- **WP-B.10** gets a working `mdi:fan` (and the other 76 short names) from
  I-13.

## Merge

Shared checkout verified before merging: `branch --show-current` = `main`,
`status --short` empty. In-place path:

- `e0b3dc1` — `git merge --no-ff wp/F.4-quality-suite-hardening`
  (`Merge branch 'wp/F.4-quality-suite-hardening': quality-suite hardening
  (I-6, I-11-I-13)`), no conflicts (main's only commit past the base touches
  the night log).
- `7ccacc8` — `docs(changelog): record the WP-F.4 quality-suite hardening`:
  the one-sentence `## Unreleased` → `### Changed` line WP-F.4 could not add
  (out of its file scope), as the run report asks the merger to do.
- Merged result re-verified in a separate worktree at `7ccacc8` (the shared
  checkout's working tree was left to the merge alone):
  `uv run pytest -q` → **90 passed, 24 skipped**;
  `uv run prek run --all-files` → **16 hooks, 16 passed**.
- Nothing pushed; the remote was never addressed. Review worktrees removed;
  the runner's `ha-loxone-miniserver-F.4` left in place.
