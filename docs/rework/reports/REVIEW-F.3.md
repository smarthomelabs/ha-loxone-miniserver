# WP-F.3 review: HA 2026.11 toolchain, honest CI matrix, B.3 readiness

| | |
|---|---|
| Branch | `wp/F.3-ha-2026-11-toolchain` @ `b9b2e88` (base `381c5d7`, 7 commits) |
| Main at review | `d2e1232` (F.1–F.9 merged; base is an ancestor — verified) |
| Reviewer | reviewer subagent, 2026-11-03, scratch worktrees under the approved temp dir; shared checkout never written |
| Verdict | **NOT MERGED** — the branch does not merge cleanly into `main`, and the merged tree is red out-of-the-box against AGENTS.md rule 12 without owner patches |

The package's content is strong: the two new gates are real, honestly
documented and demonstrably non-vacuous; the owner-patch discipline held
(protected files untouched in-tree); the path decision is correct and I
re-confirmed it on PyPI today. The blockers are integration-level: main moved
under the branch (WP-F.6's queue rewrite), and path B's fail-by-default floor
test makes the *repo's own* definition of done red on a fresh checkout unless
the owner exports an env var or applies an undelivered-by-the-repo patch.

## Findings (ranked)

### F3-R1 (blocker) — merge conflict: `docs/rework/queue/RUN-B.3.md` no longer merges

`git merge-tree --write-tree main b9b2e88` -> `CONFLICT (content): Merge
conflict in docs/rework/queue/RUN-B.3.md`. Verified by a real test merge in a
scratch worktree: exactly one hunk conflicts (branch `RUN-B.3.md:65-66` vs
main's rewritten fence at main `RUN-B.3.md:88-92`); the Prerequisites and
Step 0 paragraphs (branch `RUN-B.3.md:21, 23`) auto-merge.

Cause: `316b963` (WP-F.6, merged to main) rewrote RUN-B.3.md's verification
fence from ``` ```bash ``` to ``` ``` ``` and made the first lines
`uv sync --locked` / `uv run pytest -q`; the branch's diff inserts
`scripts/check-aioloxone-ref.sh` immediately after the old ``` ```bash ```
line.

**Fix:** merge `main` into the branch and resolve the one hunk as the union —
main's fence, `scripts/check-aioloxone-ref.sh` first (it is step 0 *before*
the sync), then `uv sync --locked`, `uv run pytest -q`.

### F3-R2 (blocker) — two competing library-pinning recipes land in the same RUN card

After resolving R1, `RUN-B.3.md` would contain main's new "Pin the library to
its `main`" block (main `RUN-B.3.md:32-42`: `scripts/link-aioloxone.sh` + an
inline `rev-parse` comparison) *and* the branch's Step 0
(`scripts/check-aioloxone-ref.sh`, branch `RUN-B.3.md:23`). Same problem, two
mechanisms, one card — the exact drift I-5 was about. **Fix:** keep the script
as the single check — replace main's inline
`[ "$(git … rev-parse HEAD)" = … ]` comparison (main `RUN-B.3.md:39-41`) with
`scripts/check-aioloxone-ref.sh`, or state in Step 0 that it supersedes the
inline check. Decide while resolving R1 so the merge carrier owns it.

### F3-R3 (blocker, rule 12) — the merged tree is red out-of-the-box; an owner patch cannot be a prerequisite for the repo's own definition of done

AGENTS.md rule 12: done means `uv run pytest` and `uv run prek run --all-files`
pass. On the test-merged tree, `uv sync --frozen`, **no env var, no owner
patches** (all reproduced by this review):

- `uv run pytest -q` -> `1 failed, 99 passed, 24 skipped` — `test_toolchain_meets_floor`
  fails (`tests/test_bootstrap.py:210`), because the protected lock pins HA
  2026.10.4 below the `hacs.json` floor 2026.11.0.
- `uv run prek run --all-files` -> the `pytest-fast` hook
  (`.pre-commit-config.yaml:65-69`, entry `uv run --no-sync pytest -x -q -m "not slow"`)
  fails on the same test, so the *whole* hook run is red — for every python
  file, and in CI's lint job.

The branch's remedy is `F.3-prek-fast-floor.patch` (protected file), and the
report's §5 records exactly this ("with `F.3-prek-fast-floor.patch` applied
temporarily; without it, `pytest-fast` fails"). But then the branch as merged
leaves the repo failing its own "done" gate until a human applies an out-of-band
patch — a delivered patch cannot be a prerequisite for green (the same logic
that rightly keeps `uv.lock` out of this branch keeps rule 12's commands
green-without-patches in). Red-by-design belongs to the **CI row** (protected,
owner-patched territory), not to the default local commands any fresh clone
runs. The package's own Verification block contradicts its test design: it
runs `uv run pytest -q` and `uv run prek run --all-files` bare, which cannot
pass while the lock lags the floor.

**Fix (in-tree, no protected files touched, keeps every promise):** invert the
polarity of `test_toolchain_meets_floor` (`tests/test_bootstrap.py:186-215`).
Below the floor: **skip with the switch-over reason by default** (green local
suite and `pytest-fast` hook on any clone), and **fail** when the run is
*required* to meet the floor — a positive opt-in, e.g. `HA_REQUIRE_FLOOR=1`
(set nowhere in-tree; `F.3-ci-matrix.patch` sets it on the `min` row only,
where the floor is the point). Then: the `min` row stays honest-red until the
switch-over (I-4 unchanged), `F.3-prek-fast-floor.patch` becomes unnecessary
and is dropped, and rule 12 holds on the merged tree with zero owner actions.
If the orchestrator instead rules that fail-by-default is intentional per the
package text, the only compliant alternatives are owner-side (apply the env at
the prek hook *before or with* this merge) — which is precisely the coupling
rule 12 forbids; this review does not accept that as green.

### F3-R4 (minor) — the local 2026.11b runner still reads the shared aioloxone checkout

`docs/development.md:91` keeps `L=~/github/aioloxone/src` — the *shared
checkout's working tree*, which at review time sits on `wp/A.2-day-wip`
(`b3796a2 … (not for merge)`). The same WP's Setup section forbids exactly
this for worktrees (I-5); the runner is not exempt. Pre-existing line, so not
a regression, but the fix is one line in this branch's file: point `L` at the
detached `main` worktree (`~/github/wt/aioloxone-main/src`, the Setup section's
path) and note that `pytest-ha2026.11b` then tests library `main`. (My re-run
used a throwaway detached `main` worktree and passed; with the shared
checkout's tree the "passes on 2026.11b" claim would quietly test A.2 wip code.)

### F3-R5 (note) — report wording to update at re-run

§5's prek row states "16 hooks Passed, 0 failures" next to the patch caveat;
after R3's fix state it unqualified. §6's AGENTS.md sentence for F.5 is good
as written (publish with the switch-over PR, unchanged advice).

## Re-runs by this review (scratch merged tree @ resolution of R1, `uv sync --frozen`, aioloxone detached `main` @ `9a9955c` at `../aioloxone`)

| Command | Result |
|---|---|
| test merge `main` × `b9b2e88` | **CONFLICT** in `RUN-B.3.md` (one hunk) — F3-R1 |
| `scripts/check-aioloxone-ref.sh` | exit 0, names `9a9955c == aioloxone@main` |
| same, `../aioloxone` swapped to detached `b3796a2` (wip tip) | **exit 1**, names both SHAs |
| `AIOLOXONE_EXPECTED_REF=b3796a2` | exit 0 (override); script has no secrets, no network, exit 2 on missing checkout, `set -euo pipefail` |
| `uv run pytest -q` (no env) | **1 failed, 99 passed, 24 skipped** — rule 12 red (F3-R3) |
| `HA_BELOW_FLOOR_OK=1 uv run pytest -q` | 99 passed, 25 skipped (skip reason names the switch-over); matches report |
| floor test non-vacuity | fail-without-env / skip-with-env — both demonstrated |
| `uv run prek run --all-files` (no patch) | **FAIL** at `pytest-fast` on the floor test — F3-R3 |
| `uv run ruff check .` / `ruff format --check .` | pass / 20 files formatted |
| `uv run mypy` | success, strict, 20 files |
| `pytest-ha2026.11b -q` (HA 2026.11.0b0, library `main` via `PYTHONPATH`) | **100 passed, 24 skipped**, floor test passes; matches report |
| patch order on clean `d2e1232` | `F.3-ci-matrix.patch` alone: **refuses** (by design); full order `F.2-ci-checkout -> F.3-ci-matrix -> F.2 rest -> F.3-prek-fast-floor`: applies end-to-end |
| commutation | `F.3-prek-fast-floor` x `F.2-secrets-history`: applies in **both** orders |
| patched `ci.yaml` | parses; step order checkout -> select -> pytest -> coverage-gate -> upload -> min-floor-assert; `HA_BELOW_FLOOR_OK` set on every row except `min` |
| PyPI re-check 2026-11-03 | 582 releases, newest `0.13.375` (2026-10-25) pins `homeassistant==2026.10.4`; zero releases pin 2026.11 -> **path B still correct today** |
| protected files | `uv.lock`, `.github/`, `.pre-commit-config.yaml`, `requirements/` untouched in the branch diff |
| trailers | `git log 381c5d7..b9b2e88` — no `Co-Authored-By`/`Assisted-by`/`Signed-off-by` |
| secrets | gitleaks hook passed in the hook run; grep of the branch diff and both F.3 patches: clean |

## Owner patch apply order (updated, valid once R1–R3 are fixed as proposed)

1. `F.2-ci-checkout.patch`
2. `F.3-ci-matrix.patch` (refuses on clean main — by design; with R3's fix it
   sets `HA_REQUIRE_FLOOR=1` on `min` only)
3. `F.2-gitleaks-allowlist.patch`, `F.2-secrets-history.patch`,
   `F.2-hacs-private.patch`, `F.2-release-zip.patch`, `F.2-codeowners.patch`,
   `F.2-dco.patch`, `F.2-guard-gates-comment.patch`
4. ~~`F.3-prek-fast-floor.patch`~~ — **drop with R3's fix** (hook is green
   unpatched). If R3 is overridden by the orchestrator, this step stays and
   must be applied **before** the merge for rule 12 to hold — a chicken-and-egg
   this review rejects.

## Gated / external (correctly deferred)

- `F.3-uv-lock.patch` + phcc pin bump: gated on a phcc release pinning
  `homeassistant==2026.11.x` — none exists as of this review; commands ready
  in `docs/development.md`.
- B.3 remains gated on the path-A switch-over; QUEUE.md/RUN-B.3.md gates read
  correctly (subject to R1/R2).
- Owner one-time step: re-point `~/github/wt/aioloxone` at a detached `main`
  worktree (`~/github/wt/aioloxone-main` is stale at `cdcfdce`).

## Re-run recipe

1. `git merge main` in the F.3 worktree; resolve the one `RUN-B.3.md` hunk
   (R1) and unify the pinning recipes (R2).
2. Invert the floor-test polarity (R3); drop `F.3-prek-fast-floor.patch` and
   update README-F.3.md/report §5; adjust `F.3-ci-matrix.patch` (`min` sets
   `HA_REQUIRE_FLOOR=1`).
3. One-line `docs/development.md:91` fix (R4).
4. Green bar: bare `uv run pytest -q` and `uv run prek run --all-files` on the
   merged tree with **no** env and **no** patches, plus the two floor-test
   demonstrations (skip by default; fail with `HA_REQUIRE_FLOOR=1` on the
   2026.10.4 lock — non-vacuity preserved).

NOT MERGED
