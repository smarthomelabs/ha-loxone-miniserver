# WP-B.2 review — quality-scale file and self-check suite

Branch `wp/B.2-quality-scale-suite` (`41e09d3`..`473586d`, 9 commits on
`3c6c008`), reviewed against the package
(`docs/rework/prompts/WP-B.2-quality-scale-suite.md`), not the report.
Review worktree `~/github/wt/ha-loxone-miniserver-review-B.2` (detached at
`473586d`; the branch name itself was still held by the runner's worktree,
untouched). No live Miniserver, no HA instance, no `mcp__loxone__*`,
nothing pushed to a remote (there is none). No secret, no AI attribution
trailer, no rewritten agent commit found.

## Findings

1. [PROBLEM] `tests/quality_scale/rulefile.py:91` — `load_mdi_names`
   drops every name of 3 characters or fewer (`len(line) > 3`), silently
   discarding 77 real `@mdi/svg` 7.4.47 names (`fan`, `nfc`, `api`, `usb`,
   `tag`, `pin`, `key`, …). Once WP-B.30 flips `icon-translations`, a
   legitimate `icons.json` using e.g. `mdi:fan` (ventilation) or `mdi:nfc`
   (NfcCodeTouch) would fail as "not a name of the vendored MDI list".
   Latent today — `icons.json` is `{}` and the rule is `todo`, so the check
   skips — which is why this does not block the merge. Fix: keep lines of
   any length; skip only comment lines, blank lines and the version line
   (the first non-comment line, or simply any line containing a space or
   `/`). Add a selftest case pinning a short name
   (`test_vendored_mdi_list_is_complete_and_versioned`,
   `tests/quality_scale/test_selftest.py:373`, probes only `bell`,
   `notifications`, `dashboard`). Owner fix, or folded into WP-B.30.
2. [SUGGESTION] `tests/quality_scale/checks.py:650` — the action-setup
   removal scan flags any `self.async_remove()` / `hass…async_remove`
   call; `Entity.async_remove()` is legitimate API, so when WP-B.28 flips
   `action-setup` while an entity calls `self.async_remove()` the check
   could false-positive. No such call exists in the tree today; scope the
   match to the `hass.services` domain (and its aliases) when flipping.
3. [SUGGESTION] No test pins the docs ownership table against
   `ownership.json` (`docs/quality-scale.md` "mirrored by the docs table")
   nor the tiers of `tiers.json` against upstream — a flip can drift the
   markdown silently. I verified all 54 rows match today (script-diffed
   doc table vs `ownership.json`: no mismatch). A ~10-line test over
   `load_ownership()` vs the parsed table closes it.
4. [NIT] `tests/quality_scale/ast_helpers.py:211` — `decorator_names` is
   provided (the package lists decorated-function lookup) but no check
   uses it yet; fine to keep, drop if a later WP never needs it.
5. [NIT][PRE-EXISTING] Any `uv run`/`uv sync --frozen` in a worktree
   rewrites `uv.lock` (one line: `jsonschema[format]` dev metadata of the
   `../aioloxone` path source, WIP library). Known REVIEW-B.1 finding 5
   environment issue, not caused by this branch; do not commit it.
   Likewise `trailing-whitespace` still flags
   `docs/rework/prompts/WP-A.1-repo-bootstrap.md` and `WP-B.15-button.md`
   (owner files, pre-existing on main, left untouched here and by the WP).

Overall assessment: **approve**.

## Disclosed extras — judgment

- Two checks beyond the package table (`test_py_typed_in_aioloxone`,
  `test_session_injected`): both are named verbatim in the
  `ha-quality-scale` skill's `reference/custom-substitutes.md`, which the
  review skill requires rule changes to be verified against; both gate on
  their rules and skip today. In scope, keep.
- `.github/workflows/core-checks.yml`: the package's optional manual
  `workflow_dispatch` job (R7 §7.3 last paragraph), advisory
  (`continue-on-error`), never per-push. In scope.
- `pyproject.toml` mypy override `ignore_missing_imports` for `yaml`:
  avoids an unapproved dependency (`types-PyYAML`); narrowly scoped,
  commented; PyYAML ships with HA. Accept.
- Untracking `scripts/__pycache__/sync-agent-files.cpython-314.pyc`
  (`5d28d46`, own commit): file was tracked (B.1 seed), rewritten by every
  pytest run, and blocked prek's auto-stash in fresh worktrees
  (REVIEW-B.1 follow-up 3). `.gitignore` already covers `__pycache__/`;
  nothing references the file. Accept.
- CI heredoc → `uv run --no-sync python scripts/check_coverage.py`: the
  package prescribes status-conditional gating ("until then it prints and
  exits 0"), which the unconditional B.1 heredoc contradicted; replacing
  it is the only consistent reading, now lives in one tested script with
  threshold tests. Note for the record: between now and the flips, CI no
  longer fails on a flow file below 100 % or a module at/below 95 % — the
  print stays visible in the job log. Accept.

## Deliverable and scope check

All package deliverables present and matching: rule file (54 ids, core
scaffold shape, `done` only `brands` + `integration-owner`, the two
exemptions with the prescribed comments, everything else `todo`);
`tiers.json` / `mdi_icons.txt` (7447 names, `@mdi/svg 7.4.47`, version
line) / `ast_helpers.py`; the gated suite (skip reasons name the owning
WP; every package-table check row mapped — incl. the real-flow-manager
`data_description` test on the `hass` fixture); `scripts/check_coverage.py`
(strictly > 95.0 % per module, not rounded; 100 % files per rule; empty
report fails; `--report` never fails) + threshold tests; CI wiring;
`docs/quality-scale.md` (gating, flip procedure, coverage gate, 54-row
ownership table). Out-of-scope scan: nothing beyond the rule file is
touched in `custom_components/`; `tests/conftest.py` untouched (B.3 owns
it); no rule flipped beyond the two + two exemptions; fixtures untouched.

## Protocol/evidence claims — verified

- 54 ids and tiers: internal consistency re-checked mechanically
  (`quality_scale.yaml` sections ↔ `tiers.json` ↔ `ownership.json`:
  identical id sets, 20/10/21/3, no tier mismatch). External claim
  re-verified independently: fetched core
  `script/hassfest/quality_scale.py` at the cited commit
  `56d268c2a67…` and diffed `ALL_RULES` against `tiers.json` — identical,
  54 ids, zero tier differences.
- hassfest early-return [O]: confirmed in the fetched core file
  (`validate_iqs_file`, `if not integration.core:` — line 2037 at that
  commit).
- per-module > 95 % not-rounded [D]: implemented as `percent <= 95.0`
  failing, pinned by tests at 94.96 / 95.00 / 95.01.
- No Loxone protocol or hardware-semantics claim is introduced: every new
  statement is about HA core behaviour tagged [O]/[D]; `LIVE-CHECKS.md`
  correctly untouched (no [I]/[X]/[R] → no `LC-` entry needed). The
  report's "no new inferred semantics" claim holds.

## Re-ran (all in the review worktree and in the merge result)

- `uv sync --frozen` (not `--locked`, per the orchestrator), then:
  `uv run pytest -q` → 78 passed, 24 skipped; `ruff check` + `format
  --check` → pass; `uv run mypy` → clean (18 files);
  `scripts/build_strings.py --check` → up to date;
  `scripts/check_coverage.py` → exit 0, gate printed as gated off;
  floor row `PYTHONPATH=~/github/aioloxone/src:. pytest-ha2026.11b -q` →
  78 passed, 24 skipped, 1 warning (the known venv `anyio`
  assert-rewrite warning); `uv run prek run --all-files` → 15/16, only
  the two pre-existing prompt files fail `trailing-whitespace`.
- `pytest-ha2026.9` and PyLoxone `.venv` (2026.8.1): skipped, below the
  2026.11 floor. Docker not running: hassfest/HACS skipped, CI-only.
- Non-vacuity, both end-to-end proofs reproduced here: flip
  `parallel-updates` + scratch `light.py` without `PARALLEL_UPDATES` →
  `test_parallel_updates_every_platform` failed with
  `light.py: platform module without a module-level PARALLEL_UPDATES`
  (restored → skips again); delete the `entity-category` row →
  `test_rule_file_lists_all_rules` failed with
  `rule 'entity-category' is missing from quality_scale.yaml` (restored).
- Secrets: gitleaks hook passes; manual scan of every added diff line for
  passwords/tokens/hashes/IPs/MACs/serials found only synthetic test
  fields and the documented `504F94*` OUI prefix. Trailers:
  `git log main..HEAD --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → empty.
- Confirmed the `prek` fast-subset hook runs `pytest -m "not slow"`, so a
  premature flip fails at the flipping WP's own commit (report claim
  holds).

## Merge

The shared-checkout path was unavailable (on `wp/B.1-repo-bootstrap` with
the owner's uncommitted files), so, as instructed, main was merged in a
detached worktree `~/github/wt/ha-loxone-miniserver-main` and advanced
with `git push . HEAD:main` (no remote exists):

- merge commit: `68e6d4a` (`merge --no-ff wp/B.2-quality-scale-suite`
  onto `50ca804`, no conflicts — main had advanced by one night-log
  commit touching a different file);
- the FULL verification above was re-run in the merged result before
  advancing main;
- this report is the commit on top of the merge; main's tip is the report
  commit, parent `68e6d4a`. The runner's nine commits are unchanged.

Follow-ups recorded (non-blocking): finding 1 before WP-B.30 flips
`icon-translations`; findings 2–3 when WP-B.28 flips `action-setup` / as
owner tidy-up; the `ha-quality-scale` skill path text
(`tests/fixtures/quality_scale/` → `tests/quality_scale/`) stays an
agent-files catch-up the WP disclosed.

Verdict: MERGED 68e6d4a
