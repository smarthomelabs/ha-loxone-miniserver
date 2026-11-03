# WP-F.3 report: HA 2026.11 test toolchain, honest CI matrix, B.3 readiness

Branch `wp/F.3-ha-2026-11-toolchain` (off `main` at `381c5d7`). **Path B**
(no phcc release for 2026.11 yet): B.3 is gated, the switch-over ships as
documented commands, and the CI matrix becomes honest today through owner
patches. No protected file was modified in-tree; `uv.lock`,
`.github/workflows/` and `.pre-commit-config.yaml` changes exist only as
patches under `docs/provenance/owner-patches/`.

## 1. What changed

| File | Change |
|---|---|
| `tests/test_bootstrap.py` | new `test_toolchain_meets_floor`: **fails** (never warns) when the running HA's `year.minor` is below the `hacs.json` floor, skips only when `HA_BELOW_FLOOR_OK=1` names the exception (I-3). |
| `scripts/check-aioloxone-ref.sh` (new) | exits non-zero naming both SHAs when the `aioloxone` the tests import is not the tip of the expected ref (default `main`, override `AIOLOXONE_EXPECTED_REF`; optional `AIOLOXONE_REPO_DIR`) (I-5). |
| `docs/development.md` | Setup: WP worktrees get a **detached worktree of aioloxone `main`** at `../aioloxone`, never the shared checkout, and the note that an editable install pins its install path until `uv sync` (I-5); local venvs: real name `venv-ha202611b`, `.PATCHED` is the sidecar note (phcc **0.13.375** patched, not 0.13.364), 2026.8 row and foreign interpreter dropped (I-18); phcc mapping re-checked 2026-11-03 with the two real breakages; exact path-A switch-over commands incl. patch generation; honest CI-matrix description (I-4); `uv sync --frozen`. |
| `docs/decisions/B.1-ha-floor.md` | consequences updated: warn branch gone, floor test fails, B.3 gated (I-3). |
| `docs/rework/prompts/WP-B.3-entry-runtime-harness.md` | `ConnectionEvent` → `ConnectionChanged` (2x, matches `main:src/aioloxone/contract.py:257`); the nonexistent `docs/incidents/…401…md` replaced by `main:docs/spec/transport.md` §7.5 via `git show` (I-16); Depends line + one sentence: B.3 waits for the switch-over, do not write bool returns as a stopgap; `check-aioloxone-ref.sh` in the Verification block. `None` returns and `async_unload_platforms_or_raise` kept (path B). |
| `docs/rework/queue/RUN-B.3.md` | prerequisite "the HA 2026.11 toolchain switch-over (WP-F.3 path A) is merged" with the one-sentence I-3 reason; **step 0** `scripts/check-aioloxone-ref.sh` (also in the verification block). |
| `docs/rework/queue/QUEUE.md` | B.3's Depends column gains `F.3 path A (HA 2026.11 toolchain switch-over; I-3)`. |
| `docs/provenance/owner-patches/F.3-ci-matrix.patch` (new) | honest matrix rows (I-4) — see §3. |
| `docs/provenance/owner-patches/F.3-prek-fast-floor.patch` (new) | `pytest-fast` hook carries `HA_BELOW_FLOOR_OK=1` while the lock lags the floor — the hook runs on the locked venv everywhere, including CI's `lint` job (`prek run --all-files`), so without it every python change and the lint job go red for a lagged pin, not a defect. |
| `docs/provenance/owner-patches/README-F.3.md` (new) | the two patches, the exact apply order, expected red rows until the switch-over, what is gated on PyPI. |
| `docs/provenance/owner-patches/README-F.2.md` | pointer: insert `F.3-ci-matrix.patch` directly after `F.2-ci-checkout.patch`. |
| `CHANGELOG.md` | one `## Unreleased → Added` entry. |

### Commits (`git log --oneline main..`)

    25f750d docs: say uv sync --frozen, plain sync rewrites the protected lock
    19f078f build(provenance): owner patches for the honest CI matrix rows
    a353a2a docs(rework): gate B.3 on the toolchain switch-over and name what exists
    b18f527 docs: make the toolchain story honest about the floor lag
    c8d8307 build: add scripts/check-aioloxone-ref.sh, pinning a run to aioloxone main
    10c357c test: fail when the test toolchain runs below the hacs.json HA floor

## 2. Step 0: the PyPI evidence (path decision)

`https://pypi.org/pypi/pytest-homeassistant-custom-component/json`, fetched
2026-11-03: **582 releases; newest 0.13.375 (uploaded 2026-10-25),
`requires_dist` pins `homeassistant==2026.10.4`; zero releases mention
2026.11** (all version strings, all metadata). HA 2026.11.0 is due
2026-11-04. → **Path B**: gate B.3, prepare the switch-over, keep the honest
matrix applicable today. No phcc patch was invented for CI.

**Gated on the external release:** `F.3-uv-lock.patch` and the pyproject /
`requirements/ha-min.txt` pin bump (path A). Commands are ready in
`docs/development.md`. When the release lands: path A PR → owner applies
`F.3-uv-lock.patch` → delete both `HA_BELOW_FLOOR_OK` exceptions → B.3
unblocks.

## 3. Owner patches and exact apply order

`F.3-ci-matrix.patch` is generated **on top of `F.2-ci-checkout.patch`** (its
context is that patch's output; it refuses to apply on clean `main` —
verified). Full sequence (README-F.3.md; also verified end-to-end, §5):

1. `F.2-ci-checkout.patch`
2. **`F.3-ci-matrix.patch`** ← new, inserted here
3. `F.2-gitleaks-allowlist.patch`, `F.2-secrets-history.patch`,
   `F.2-hacs-private.patch`, `F.2-release-zip.patch`, `F.2-codeowners.patch`,
   `F.2-dco.patch`, `F.2-guard-gates-comment.patch` (unchanged order of
   README-F.2.md)
4. **`F.3-prek-fast-floor.patch`** — anytime; shares
   `.pre-commit-config.yaml` with `F.2-secrets-history.patch`, applies in
   either order (verified both ways).

HA each row runs after the patches, given the *current* lock (2026.10.4 /
phcc 0.13.375, floor 2026.11.0):

| Row | Runs | Behaviour |
|---|---|---|
| `min` | HA 2026.10.4 (phcc's max) | **red by design**: `test_toolchain_meets_floor` fails (env never set here) and the final step "The minimum ran hacs.json's floor" fails; green only via the phcc switch-over. |
| `latest` | HA 2026.10.4 (lock) | passes; floor test **skips** with the reason (`HA_BELOW_FLOOR_OK=1` set for this row only, besides beta). After the switch-over: the lock's 2026.11.x, test passes, env removed. |
| `beta` | newest `homeassistant>=2026.11` incl. pre-releases (today: 2026.11.0b0/b3), or **skips loudly** with a `::notice::` when PyPI has nothing beyond the lock | pytest behind the 2026.11b runner's import-order wrapper; still `continue-on-error` while phcc needs its local `_clear_logger_overwrites` patch (CI carries no phcc patch). |

Every row prints `Home Assistant <version>` (Select step). Skipped beta rows
skip pytest **and** the coverage gate, not just pytest.

## 4. Tests and non-vacuity

`test_toolchain_meets_floor` (new, the package's named test):

| Run | Result |
|---|---|
| lock (HA 2026.10.4), no env | **FAILED** `the test toolchain runs Home Assistant 2026.10.4, below the floor 2026.11.0 …` ✓ non-vacuous |
| lock, `HA_BELOW_FLOOR_OK=1` | 1 skipped (skip reason names the switch-over) |
| prebuilt 2026.11.0b0 runner (`pytest-ha2026.11b`) | **1 passed** |

Defect-reintroduction equivalence: the failure above *is* the defect
(below-floor toolchain) observed by the test; the warn-era behaviour cannot
be reintroduced in-tree because the warning lived in CI (protected) — its
reintroduction is `git apply -R F.3-ci-matrix.patch`, and the in-suite check
that replaced it demonstrably fails on the below-floor lock.

`scripts/check-aioloxone-ref.sh`, two live demonstrations (throwaway
worktrees under the approved temp dir; the shared checkout's branch was never
touched):

- `../aioloxone` → detached worktree of `main` (`9a9955c`):
  `OK: aioloxone resolves to … == ~/github/aioloxone@main`, **exit 0**.
- `../aioloxone` → detached worktree at `b3796a2` (`wip: partial A.2 …
  (not for merge)` — the exact commit I-5 names; the branch `wp/A.2-day-wip`
  is checked out in the shared checkout, so git forbids a second checkout of
  it and the demo uses its tip detached):
  `FAIL: aioloxone in use is … at b3796a2…, but ~/github/aioloxone@main is
  9a9955c…`, **exit 1**.
- `AIOLOXONE_EXPECTED_REF=b3796a2` on the same checkout: exit 0 (override
  works).
- Found while demonstrating: re-pointing the symlink alone does **not** move
  `import aioloxone` (the editable install keeps its install path) — `uv
  sync` is required, and the script correctly reports what the tests really
  import. Documented in `docs/development.md`.

## 5. Verification (package §Verification, run on the final tree)

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | exit 0 (§4) |
| `uv sync --frozen` | OK (plain `uv sync` was seen to rewrite `uv.lock` — now documented, `--frozen` used throughout; lock never committed dirty) |
| `uv run pytest -q` (lock) | `HA_BELOW_FLOOR_OK=1`: **99 passed, 25 skipped**; without env: exactly `test_toolchain_meets_floor` fails (path B by design) |
| `pytest-ha2026.11b -q` (HA 2026.11.0b0, aioloxone `main` sources via `PYTHONPATH`) | **100 passed, 24 skipped** (floor test passes) |
| 2026.9 runner | not run — "skipped: below floor" (floor 2026.11.0, `docs/development.md`) |
| `uv run ruff check .` / `ruff format --check .` | pass / 20 files formatted |
| `uv run mypy` | success (strict, 20 files) |
| `uv run prek run --all-files` | **16 hooks Passed, 0 failures** — with `F.3-prek-fast-floor.patch` applied temporarily; without it, `pytest-fast` fails on `test_toolchain_meets_floor` (demonstrated), which is exactly the patch's justification |
| `git apply --check` order test | `F.3-ci-matrix.patch` on clean main: refuses (by design); after `F.2-ci-checkout`: applies; all remaining F.2 patches then apply on top; `F.3-prek-fast-floor.patch` commutes with `F.2-secrets-history.patch`; YAML of the patched `ci.yaml` parses and the step order is `select → pytest → coverage-gate → upload → min-floor-assert` |
| Protected files | `git status` clean for `uv.lock`, `.github/`, `.pre-commit-config.yaml`, `requirements/` |

Patches are hook-stable: the `trailing-whitespace`/`end-of-file-fixer` hooks
trimmed them during commit, and `git apply --check` was re-verified **after**
that (§5 row above ran on the committed, trimmed bytes).

## 6. AGENTS.md CI sentence for WP-F.5

Current AGENTS.md: "CI tests the minimum HA from `hacs.json`, the latest and
the beta; a green local venv is not enough." Final wording for F.5's owner
patch (true once the F.2+F.3 patches are applied and the switch-over has
landed; until the switch-over the `min` row is honest-red, so publish this
sentence with the switch-over PR, not before):

> CI tests the minimum HA from `hacs.json` — the `min` row fails hard when
> the test toolchain cannot install the floor, so the
> pytest-homeassistant-custom-component pin must track it — the latest and
> the beta (the `beta` row runs the newest HA pre-release at or above the
> floor, or skips loudly when none exists); a green local venv is not enough.

## 7. Is B.3 unblocked?

**No — by design (path B).** B.3 is gated on: (1) a phcc release pinning
`homeassistant==2026.11.x` (external, expected within days of 2026-11-04),
then (2) the path-A switch-over PR merged (commands ready), (3) F.2 + F.3
owner patches applied. Everything B.3 needs that is *not* gated is ready:
`ConnectionChanged` naming, transport §7.5 reference, step 0 library-ref
check, the 2026.11.0b0 runner passing the whole suite today (100 passed).

## 8. Deviations, notes, owner list

- Demo B of `check-aioloxone-ref.sh` uses a detached worktree at the wip
  branch's tip (`b3796a2`), not the branch name: git forbids a second
  worktree of `wp/A.2-day-wip` while the shared checkout has it, and the
  rules forbid switching that checkout's branch.
- `F.3-prek-fast-floor.patch` was not in the deliverables list; it is the
  minimum owner-patch mechanism for the prompt's "path B uses
  `HA_BELOW_FLOOR_OK=1` locally" to hold for the `pytest-fast` hook and CI's
  `lint` job (both run the locked venv without any row context). Without it
  every python commit and the lint job fail for the lagged pin.
- The runner's phcc is **0.13.375 patched**, not 0.13.364 as
  `development.md`/`B.1-ha-floor.md` claimed (evidence: dist-info METADATA in
  `venv-ha202611b` + the `.PATCHED` note file); docs corrected.
- `~/github/wt/aioloxone-main` exists but is stale (`cdcfdce` ≠ main
  `9a9955c`); re-pointing `~/github/wt/aioloxone` at a detached `main`
  worktree is the owner's one-time step (README-F.3.md / development.md).
  This run used a throwaway detached `main` worktree in the approved temp
  dir; both throwaway worktrees were removed after the demos. *(Removal at
  the end of the run — see below.)*
- File-ownership heads-up: WP-F.5 owns AGENTS.md (CI sentence §6); if F.6
  rewrites `QUEUE.md`/RUN cards, the B.3 gates added here must survive.
- Owner actions: apply the patches in §3's order; watch PyPI for the phcc
  2026.11 release; run the switch-over (§2).
