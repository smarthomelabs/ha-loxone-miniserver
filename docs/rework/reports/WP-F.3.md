# WP-F.3 report: HA 2026.11 test toolchain, honest CI matrix, B.3 readiness

Branch `wp/F.3-ha-2026-11-toolchain` (off `main` at `381c5d7`). **Path B**
(no phcc release for 2026.11 yet): B.3 is gated, the switch-over ships as
documented commands, and the CI matrix becomes honest today through owner
patches. No protected file was modified in-tree; `uv.lock`,
`.github/workflows/` and `.pre-commit-config.yaml` changes exist only as
patches under `docs/provenance/owner-patches/`.

> **Re-run 2026-11-03 (`REVIEW-F.3` NOT MERGED → fixed):** the branch merged
> `main`, the floor test's polarity inverted (skip by default, fail on
> `HA_REQUIRE_FLOOR=1`), `F.3-prek-fast-floor.patch` was dropped and the
> local-runner `PYTHONPATH` was re-pointed. §9 carries the re-run evidence
> and supersedes the affected rows below; the first-pass text stays as the
> record of what pass 1 did.

## 1. What changed

| File | Change |
|---|---|
| `tests/test_bootstrap.py` | new `test_toolchain_meets_floor`: below the `hacs.json` floor it **skips with the switch-over reason** by default and **fails** (never warns) when the positive opt-in `HA_REQUIRE_FLOOR=1` demands the floor (I-3; polarity per REVIEW-F.3 R3 — rule 12's bare commands stay green on a fresh clone, the hard assertion lives in the CI `min` row). |
| `scripts/check-aioloxone-ref.sh` (new) | exits non-zero naming both SHAs when the `aioloxone` the tests import is not the tip of the expected ref (default `main`, override `AIOLOXONE_EXPECTED_REF`; optional `AIOLOXONE_REPO_DIR`) (I-5). |
| `docs/development.md` | Setup: WP worktrees get a **detached worktree of aioloxone `main`** at `../aioloxone`, never the shared checkout, and the note that an editable install pins its install path until `uv sync` (I-5); local venvs: real name `venv-ha202611b`, `.PATCHED` is the sidecar note (phcc **0.13.375** patched, not 0.13.364), 2026.8 row and foreign interpreter dropped (I-18); phcc mapping re-checked 2026-11-03 with the two real breakages; exact path-A switch-over commands incl. patch generation; honest CI-matrix description (I-4); `uv sync --frozen`. |
| `docs/decisions/B.1-ha-floor.md` | consequences updated: warn branch gone, floor test fails, B.3 gated (I-3). |
| `docs/rework/prompts/WP-B.3-entry-runtime-harness.md` | `ConnectionEvent` → `ConnectionChanged` (2x, matches `main:src/aioloxone/contract.py:257`); the nonexistent `docs/incidents/…401…md` replaced by `main:docs/spec/transport.md` §7.5 via `git show` (I-16); Depends line + one sentence: B.3 waits for the switch-over, do not write bool returns as a stopgap; `check-aioloxone-ref.sh` in the Verification block. `None` returns and `async_unload_platforms_or_raise` kept (path B). |
| `docs/rework/queue/RUN-B.3.md` | prerequisite "the HA 2026.11 toolchain switch-over (WP-F.3 path A) is merged" with the one-sentence I-3 reason; **step 0** `scripts/check-aioloxone-ref.sh` (also in the verification block). |
| `docs/rework/queue/QUEUE.md` | B.3's Depends column gains `F.3 path A (HA 2026.11 toolchain switch-over; I-3)`. |
| `docs/provenance/owner-patches/F.3-ci-matrix.patch` (new) | honest matrix rows (I-4), with `HA_REQUIRE_FLOOR=1` on the `min` row only (R3) — see §3. |
| ~~`docs/provenance/owner-patches/F.3-prek-fast-floor.patch`~~ | **dropped at re-run** (REVIEW-F.3 R3): with the skip-by-default floor test the `pytest-fast` hook is green on the lagged lock without any patch. |
| `docs/provenance/owner-patches/README-F.3.md` (new) | the patch, the exact apply order, expected red rows until the switch-over, what is gated on PyPI. |
| `docs/provenance/owner-patches/README-F.2.md` | pointer: insert `F.3-ci-matrix.patch` directly after `F.2-ci-checkout.patch`. |
| `CHANGELOG.md` | one `## Unreleased → Added` entry. |

### Commits (`git log --oneline main..`, first pass; the merge and re-run
commits are listed in §9)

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
`F.3-uv-lock.patch` → the `min` row's `HA_REQUIRE_FLOOR=1` may stay or go
(the test passes on a floor-satisfying lock either way) → B.3 unblocks.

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

HA each row runs after the patches, given the *current* lock (2026.10.4 /
phcc 0.13.375, floor 2026.11.0):

| Row | Runs | Behaviour |
|---|---|---|
| `min` | HA 2026.10.4 (phcc's max) | **red by design**: `test_toolchain_meets_floor` fails (this row sets `HA_REQUIRE_FLOOR=1`) and the final step "The minimum ran hacs.json's floor" fails; green only via the phcc switch-over. |
| `latest` | HA 2026.10.4 (lock) | passes; floor test **skips** with the switch-over reason (no env needed anywhere). After the switch-over: the lock's 2026.11.x, test passes. |
| `beta` | newest `homeassistant>=2026.11` incl. pre-releases (today: 2026.11.0b0/b3), or **skips loudly** with a `::notice::` when PyPI has nothing beyond the lock | pytest behind the 2026.11b runner's import-order wrapper; still `continue-on-error` while phcc needs its local `_clear_logger_overwrites` patch (CI carries no phcc patch). |

Every row prints `Home Assistant <version>` (Select step). Skipped beta rows
skip pytest **and** the coverage gate, not just pytest.

## 4. Tests and non-vacuity

`test_toolchain_meets_floor` (new, the package's named test):

| Run | Result (polarity after the re-run, R3) |
|---|---|
| lock (HA 2026.10.4), no env | 1 skipped — the skip reason names the switch-over and points at `HA_REQUIRE_FLOOR=1` |
| lock, `HA_REQUIRE_FLOOR=1` | **FAILED** `the test toolchain runs Home Assistant 2026.10.4, below the floor 2026.11.0 … HA_REQUIRE_FLOOR=1 demands the floor` ✓ non-vacuous |
| prebuilt 2026.11.0b0 runner (`pytest-ha2026.11b`) | **1 passed** (with or without the env) |

Defect-reintroduction equivalence: the failure above *is* the defect
(below-floor toolchain) observed by the test; the warn-era behaviour cannot
be reintroduced in-tree because the warning lived in CI (protected) — its
reintroduction is `git apply -R F.3-ci-matrix.patch`, and the in-suite check
that replaced it demonstrably fails on the below-floor lock once
`HA_REQUIRE_FLOOR=1` demands the floor (§9).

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
| `uv run pytest -q` (lock) | no env, no patches: **99 passed, 25 skipped** — the floor test skips with the reason; rule 12 green on a fresh clone (updated at re-run per R3) |
| `pytest-ha2026.11b -q` (HA 2026.11.0b0, aioloxone sources via `PYTHONPATH`) | **100 passed, 24 skipped** (floor test passes) — the documented `PYTHONPATH` now names the detached `main` worktree, not the shared checkout (§9, R4) |
| 2026.9 runner | not run — "skipped: below floor" (floor 2026.11.0, `docs/development.md`) |
| `uv run ruff check .` / `ruff format --check .` | pass / 20 files formatted |
| `uv run mypy` | success (strict, 20 files) |
| `uv run prek run --all-files` | **16 hooks Passed, 0 failures**, with no env var and no owner patch applied (unqualified per R5; the polarity inversion of R3 removed the patch dependency) |
| `git apply --check` order test | `F.3-ci-matrix.patch` on clean main: refuses (by design); after `F.2-ci-checkout`: applies; all remaining F.2 patches then apply on top; YAML of the patched `ci.yaml` parses, `HA_REQUIRE_FLOOR` appears on the `min` row only, and the step order is `select → pytest → coverage-gate → upload → min-floor-assert` (§9) |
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
- `F.3-prek-fast-floor.patch` was not in the deliverables list; the review
  (R3) rejected making an owner patch a prerequisite for rule 12's green
  commands. The polarity inversion removed the need for it: the patch is
  dropped and rule 12 holds on the merged tree with zero owner actions.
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

## 9. Re-run (REVIEW-F.3 NOT MERGED → findings fixed, 2026-11-03)

Fix lane for the review's blockers R1–R3 and minor R4; nothing else touched,
`REVIEW-F.3.md` untouched. **Path B stands unchanged** — the PyPI evidence
was re-confirmed by the review itself and no phcc 2026.11 release exists.

### What changed

- **R1 + R2** — `git merge main` (`main` at `deb643b`): the one conflicting
  hunk in `docs/rework/queue/RUN-B.3.md` resolved as the union — main's
  F.6 verification fence (plain ` ``` `, `uv sync --locked` /
  `uv run pytest -q`) kept verbatim with `scripts/check-aioloxone-ref.sh` as
  its first line (it is step 0 *before* the sync); the branch's
  Prerequisites sentence and Step 0 paragraph auto-merged. The card now
  carries **one** library-pinning recipe: main's "Pin the library to its
  `main`" block keeps its wording and its `worktree add` /
  `link-aioloxone.sh` / `uv lock && uv sync` lines, but its inline
  `rev-parse` comparison is replaced by `scripts/check-aioloxone-ref.sh`
  (the same script as Step 0 and the fence — no second mechanism). The
  clean-room paragraph is untouched.
- **R3** — `test_toolchain_meets_floor` polarity inverted: below the floor it
  **skips with the switch-over reason by default** and **fails** only under
  the positive opt-in `HA_REQUIRE_FLOOR=1` (set nowhere in-tree).
  `F.3-ci-matrix.patch` regenerated: the `pytest` step's env becomes
  `HA_REQUIRE_FLOOR: ${{ matrix.ha == 'min' && '1' || '' }}` — the `min` row
  stays red-by-design in CI until the switch-over. `F.3-prek-fast-floor.patch`
  dropped (hook green unpatched); `README-F.3.md`, `docs/development.md`,
  `docs/decisions/B.1-ha-floor.md` and the `CHANGELOG.md` entry follow the
  new polarity; `README-F.2.md`'s pointer is unaffected.
- **R4** — `docs/development.md` "Local Home Assistant venvs": `L=` now
  `~/github/wt/aioloxone-main/src` (the Setup section's detached `main`
  worktree), no longer the shared `~/github/aioloxone/src` working tree, and
  the runner line notes it then tests the library's `main`.

### Commits (this re-run, on top of `145f535`)

    89d1468 Merge branch 'main' into wp/F.3-ha-2026-11-toolchain   # R1 + R2
    eb6118f docs: read the local HA venv runners from the detached aioloxone worktree  # R4
    3652820 test: skip the below-floor toolchain by default, fail on HA_REQUIRE_FLOOR  # R3
    8dd8019 docs(rework): WP-F.3 re-run - merged tree green unpatched, floor test bites on opt-in  # this report
    57d9457 build(provenance): keep the F.3 matrix patch's hunk line counts exact  # re-verified after

### Evidence (merged tree, `uv sync --frozen`; aioloxone detached `main` @
`73a8774` via a throwaway temp worktree, removed after; no env var and no
owner patch anywhere in these runs)

| Command | Result |
|---|---|
| `uv run pytest -q` (no env) | **99 passed, 25 skipped** — floor test skips, reason names the switch-over and the opt-in; rule 12 green on a fresh clone |
| `HA_REQUIRE_FLOOR=1 uv run pytest -q` | **1 failed** (`test_toolchain_meets_floor`: "…below the floor 2026.11.0 … HA_REQUIRE_FLOOR=1 demands the floor"), 99 passed, 24 skipped — non-vacuity preserved |
| `uv run prek run --all-files` (no patch) | **16 hooks Passed, 0 failures**, `pytest-fast` included |
| `uv run ruff check .` / `ruff format --check .` | pass / 20 files formatted |
| `uv run mypy` | success, strict, 20 files |
| patch set on a clean `main` scratch worktree | `F.3-ci-matrix.patch` alone: **refuses** (context refusal, by design); `F.2-ci-checkout → F.3-ci-matrix → F.2 rest` (all seven, README-F.2 order): `git apply --check` + apply end-to-end; patched `ci.yaml` parses; `HA_REQUIRE_FLOOR` on the `min` row only |
| `PYTHONPATH=<detached main>/src:. pytest-ha2026.11b -q` | **100 passed, 24 skipped**; the floor test alone: **1 passed** on HA 2026.11.0b0 |
| trailers, new commits | `git log 145f535..HEAD` — no `Co-Authored-By`/`Assisted-by`/`Signed-off-by` |
| protected files | `uv.lock`, `.github/`, `.pre-commit-config.yaml`, `requirements/` untouched in-tree (the two F.3 protected-file changes exist only as the owner patch / its drop) |

### Final owner-patch list and apply order

1. `F.2-ci-checkout.patch`
2. `F.3-ci-matrix.patch` (refuses on clean main — by design; sets
   `HA_REQUIRE_FLOOR=1` on `min` only)
3. `F.2-gitleaks-allowlist.patch`, `F.2-secrets-history.patch`,
   `F.2-hacs-private.patch`, `F.2-release-zip.patch`, `F.2-codeowners.patch`,
   `F.2-dco.patch`, `F.2-guard-gates-comment.patch`

`F.3-prek-fast-floor.patch` is gone (no longer needed for the `pytest-fast`
hook or CI's `lint` job). `F.3-uv-lock.patch` remains gated on a phcc release
pinning `homeassistant==2026.11.x`; at that switch-over the floor test passes
everywhere and the `min` row's `HA_REQUIRE_FLOOR=1` may stay or be dropped.
B.3's gate (this package §7) is unchanged.
