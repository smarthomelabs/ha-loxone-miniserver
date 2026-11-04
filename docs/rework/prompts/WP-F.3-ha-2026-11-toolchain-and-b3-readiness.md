# WP-F.3: Home Assistant 2026.11 test toolchain, an honest CI matrix, B.3 readiness

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/F.3-ha-2026-11-toolchain` off `main` |
| Depends on | WP-F.2's `F.2-ci-checkout.patch` (generate this package's `ci.yaml` patch on top of it) |
| Runs in parallel with | WP-F.1, WP-F.4, WP-F.5 |
| Size | M (≈ 1 day; the switch-over itself waits for a phcc release, see Goal) |
| Must merge before WP-B.3 | **yes** (I-3, I-5; I-16 is a prompt fix B.3 reads) |
| Owner | none (owner applies the `uv.lock` and `ci.yaml` patches) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.3 -b wp/F.3-ha-2026-11-toolchain main
cd ~/github/wt/ha-loxone-miniserver-F.3
```

Read first: `AGENTS.md`, `docs/development.md` (all), `docs/decisions/B.1-ha-floor.md`,
`pyproject.toml`, `requirements/ha-min.txt`, `.github/workflows/ci.yaml` (`test` job),
`docs/rework/prompts/WP-B.3-entry-runtime-harness.md`, `docs/rework/queue/RUN-B.3.md`,
`docs/rework/queue/QUEUE.md`. In aioloxone, read-only: `git -C ~/github/aioloxone show main:src/aioloxone/contract.py`
and `main:docs/spec/transport.md` (§7.5).

## Goal

1. The test toolchain runs the Home Assistant version the integration targets
   (floor 2026.11.0), so B.3 can write the 2026.11 API it is told to write.
2. Each CI matrix row runs the version its name claims, or fails or skips loudly.
3. A B.3 run tests against aioloxone `main`, not against whatever branch the
   shared library checkout happens to be on.
4. The B.3 prompt names only things that exist.

Home Assistant 2026.11.0 is due on Wednesday 2026-11-04. phcc usually follows
within days. **Step 0:** check PyPI
(`https://pypi.org/pypi/pytest-homeassistant-custom-component/json`) for a release
whose `requires_dist` pins `homeassistant==2026.11.x`.
- **Found → path A (preferred):** the switch-over.
- **Not found → path B:** gate B.3 and prepare the switch-over as a ready patch.
  Do not invent a phcc patch for CI.

## Findings

- **I-3** (blocking-for-B.3). The lock resolves `homeassistant==2026.10.4`
  (phcc `0.13.375`, `pyproject.toml:27`). On 2026.10.4:
  - a `None` return from `async_setup_entry` is logged as
    `did not return boolean` and the entry ends in `SETUP_ERROR`
    (`config_entries.py:987-991`; reproduced with a probe, while the same probe on
    the 2026.11.0b0 runner ends `LOADED`);
  - `async_unload_entry` must return a bool (`assert isinstance(result, bool)`, `:1132`);
  - `ConfigEntries.async_unload_platforms_or_raise` does not exist (it does exist in core
    `2026.11.0b0`/`b3`, `config_entries.py:3077`).

  `WP-B.3…md:113-116` mandates `None` returns, `:133` mandates
  `async_unload_platforms_or_raise`, and the `config-entry-unloading` check
  (`tests/quality_scale/checks.py:758-767`) accepts only that call. 2026.11 still accepts
  bool returns from custom integrations (`_async_process_entry_method_result`,
  `custom_integration_behavior=ReportBehavior.IGNORE`), so the problem is the toolchain,
  not the floor.
- **I-4** (major). `ci.yaml:90-133`: `min` installs `requirements/ha-min.txt`
  (phcc `0.13.375`), `latest` uses the lock (same), and `beta` runs
  `uv pip install --pre --upgrade pytest-homeassistant-custom-component` → `0.13.375`
  again (phcc publishes no betas; its only pre-release on PyPI is `0.0.2a0`). All three
  rows run 2026.10.4; the floor and the beta are never tested in CI. The floor check
  only warns (`:126-132`). `AGENTS.md:59-60` and `docs/development.md:101-103` claim otherwise.
- **I-5** (blocking-for-B.3). `pyproject.toml:53` installs `../aioloxone` editable. For a
  worktree under `~/github/wt/`, that is `~/github/wt/aioloxone`, a symlink to the
  shared checkout `~/github/aioloxone`, which is on `wp/A.2-day-wip` (`b3796a2 wip: …
  (not for merge)`) at review time. `aioloxone.__file__` resolves into that tree. B.3
  depends on A.7/A.8 *merged on main*; CI uses `AIOLOXONE_REF: main`.
- **I-16** (minor). `WP-B.3…md:93, 126` say `ConnectionEvent`; aioloxone `main`
  exports `ConnectionChanged` (`src/aioloxone/contract.py:257`). `:27` lists
  `docs/incidents/2026-09-02-401-during-miniserver-reboot.md`, which exists in neither
  repository. The behaviour is restated in aioloxone `docs/spec/transport.md` §7.5.
- **I-18 (part)** (minor). `docs/development.md:67` names `venv-ha202611b.PATCHED`
  (the directory is `venv-ha202611b`). `:69` runs the 2026.8 row with an interpreter
  from another project's checkout outside this repository. The row is below the floor; drop it.

## Deliverables

### Path A (a phcc release for 2026.11 exists)
- `pyproject.toml` and `requirements/ha-min.txt`: the new phcc pin. Update
  the comments, `docs/development.md` ("phcc ↔ HA version mapping"),
  and `docs/decisions/B.1-ha-floor.md` (status line).
- `docs/provenance/owner-patches/F.3-uv-lock.patch`: the `uv lock` result. Generate it
  in your worktree, take the diff of `uv.lock`, then restore the file, because
  `uv.lock` is protected. Run the verification on the locked versions *before* you
  restore the file, and record them.
- `docs/provenance/owner-patches/F.3-ci-matrix.patch` on top of WP-F.2's checkout patch:
  - delete the warn branch of the min row; the floor check fails hard;
  - `beta`: install the newest `homeassistant` pre-release over the synced venv
    (`uv pip install --pre --upgrade "homeassistant>=<floor>"`), with the import-order
    wrapper the local 2026.11b runner uses if phcc needs it. If no pre-release newer
    than the lock exists, the row prints a `::notice::` and **skips its tests**
    instead of re-running `latest`;
  - every row prints `Home Assistant <version>`, and a final step asserts
    `min` ran the `hacs.json` floor's minor version.
- `AGENTS.md`'s CI sentence is WP-F.5's owner patch. Tell F.5 the final wording in
  your report.

### Path B (no phcc release yet)
- `docs/rework/queue/QUEUE.md` and `docs/rework/queue/RUN-B.3.md`: B.3's prerequisites
  gain "the HA 2026.11 toolchain switch-over (WP-F.3 path A) is merged", with the
  reason (I-3) in one sentence.
- The ready switch-over: a short `docs/development.md` subsection with the exact commands
  (`uv add --group test pytest-homeassistant-custom-component==<v>`, `uv lock`, patch
  generation). Also write the `F.3-ci-matrix.patch` above, which is valid today
  (the beta and min rows become honest even before the switch).
- Do **not** amend B.3 to bool returns unless the owner asked for B.3 to run before
  the switch-over. If they did: B.3 returns `True` from `async_setup_entry`/`async_unload_entry`,
  unloads with `async_unload_platforms` and raises a translated `ConfigEntryError` when it
  returns `False`. Hand the check change to WP-F.4 (accept either form) and note the
  revert at the switch-over.

### Both paths
- **Library checkout (I-5):** `docs/development.md` "Setup" says how `../aioloxone`
  must be set up for a WP worktree: a **detached worktree of aioloxone `main`**
  (`git -C ~/github/aioloxone worktree add --detach ~/github/wt/aioloxone-main main`,
  and `~/github/wt/aioloxone` pointing at it), never the shared checkout. Add
  `scripts/check-aioloxone-ref.sh` (non-protected): it exits non-zero, naming both SHAs, when
  `git -C "$(uv run --no-sync python -c 'import aioloxone,pathlib;print(pathlib.Path(aioloxone.__file__).parents[2])')" rev-parse HEAD`
  differs from `git -C ~/github/aioloxone rev-parse main` (override the ref with
  `AIOLOXONE_EXPECTED_REF`). Make it step 0 of `RUN-B.3.md` and the B.3 prompt's
  Verification block. Changing the symlink on the owner's machine is the owner's
  call: describe it, do not do it.
- **B.3 prompt (I-16):** `ConnectionEvent` → `ConnectionChanged`. Replace the missing
  incident file with aioloxone `docs/spec/transport.md` §7.5 (via
  `git -C ~/github/aioloxone show main:docs/spec/transport.md`). Under path A, keep
  `async_unload_platforms_or_raise` and `None` returns. Under path B, add one sentence
  that B.3 waits for the switch-over.
- `docs/development.md` "Local Home Assistant venvs": fix the 2026.11b venv name;
  drop the 2026.8 row and its interpreter path.

## Tests and non-vacuity

- `tests/test_bootstrap.py::test_toolchain_meets_floor` (new): reads `hacs.json` and
  `homeassistant.const.__version__`. It **fails** when the running HA's `year.minor` is
  below the floor's, unless the env var `HA_BELOW_FLOOR_OK=1` is set (path B uses it
  locally and in the latest row until the switch-over; the min row never sets it).
  Non-vacuity: run it on the lock (2026.10.4) without the env var → fails; on the
  2026.11.0b0 runner → passes. Record both.
- `scripts/check-aioloxone-ref.sh`: demonstrate one run where `../aioloxone` is on a
  non-main branch (exit ≠ 0) and one on a detached `main` worktree (exit 0). Use
  throwaway worktrees under `/tmp`; never switch branches in a shared checkout.
- Path A only: `uv run pytest -q` on the new lock, plus a probe that a `None` return
  from a scratch `async_setup_entry` reaches `LOADED` (not committed; record the output).

## Out of scope

Writing B.3 itself; changing the floor (decision D2); the checkout/secrets/hacs jobs
(WP-F.2); the quality checks (WP-F.4); AGENTS.md (WP-F.5).

## Rules

- `uv.lock`, `.github/workflows/`, `AGENTS.md` are protected: patches only, under
  `docs/provenance/owner-patches/`.
- Never switch the branch of `~/github/aioloxone` or any shared checkout. Use
  throwaway detached worktrees under `/tmp` and remove them.
- Do not push, tag, publish or open anything on GitHub; read-only PyPI and `gh api`
  GETs only. Never contact a Miniserver or a live Home Assistant; never use `mcp__loxone__*`.
- Clean room: in aioloxone, read `main:` paths through `git show` only, never `legacy/`.
- Small conventional commits (`build: …`, `docs(rework): …`, `test: …`). No AI
  attribution trailers, no agent `Signed-off-by`. Never push.

## Verification

```
scripts/check-aioloxone-ref.sh
uv sync --frozen          # path A: after applying your uv.lock patch locally, before restoring it
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen prek run --all-files
for p in docs/provenance/owner-patches/F.3-*.patch; do git apply --check "$p" && echo "ok $p"; done
# HA matrix: lock row above; the prebuilt 2026.11.0b0 runner `pytest-ha2026.11b`
# from docs/development.md "Local Home Assistant venvs":
PYTHONPATH=<aioloxone src>:. <runner dir>/pytest-ha2026.11b -q
# 2026.9 runner: "skipped: below floor".
```

## Report

README §4.8, plus: which path (A/B) and the PyPI evidence (version, `requires_dist`,
date), the HA versions each matrix row runs after the patch, the two
`test_toolchain_meets_floor` runs, the `check-aioloxone-ref.sh` demonstration, the
exact AGENTS.md CI sentence for WP-F.5, and whether B.3 is unblocked.
