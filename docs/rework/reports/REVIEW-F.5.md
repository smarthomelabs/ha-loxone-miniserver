# REVIEW-F.5 — docs, AGENTS.md and guard drift

Verdict: **MERGED** — merge commit `b49c12a` (`--no-ff` of
`wp/F.5-docs-and-guard-drift` @ `a4cff5d` onto `main` @ `a522ba0`).

Reviewed against the package (`docs/rework/prompts/WP-F.5-docs-and-guard-drift.md`),
not the report. Diff `main...wp/F.5-docs-and-guard-drift`: eight files, all docs /
provenance / report — no runtime file touched, no protected file edited
(`protected-files`, `agent-files`, `agent-files-test` hooks pass on the branch tip).

## Findings

1. [SUGGESTION] `CHANGELOG.md` untouched on the branch (package file scope excludes
   it; deviation 4 in the report). Merged with the report's suggested line as the
   follow-up commit below, under `## Unreleased` → `### Changed`.
2. [NIT] `docs/provenance/owner-patches/README-F.5.md` §2 states aioloxone WP-F.2 is
   unmerged and `05-guard-root-and-segments.patch` is "not there yet". True when
   WP-F.5 ran; stale at merge time (library `main` now carries patches 05–08 and
   WP-F.2 is merged). The conclusion is unchanged and still correct: the library's
   `guard_bash.sh` on `main` is **unpatched** (`5f927df8…`, byte-identical to this
   repo's copy — all seven `scripts/guard/` files verified sha256-identical), so the
   five I-15 cases keep failing until the owner applies the library patches. Fix the
   two stale sentences while regenerating the guard patch (follow-up below).
3. No other findings. Deliverables checked one by one: platform table (`docs/integration.md`,
   all 20 rows vs the `WP-B.*` prompt file names — I-14), `README.md` Apache-2.0 + zip-root
   install (I-18, README half of I-7; aioloxone `pyproject.toml` says `Apache-2.0`),
   `docs/development.md:10` hook list vs `.pre-commit-config.yaml` ids (no `build_strings`;
   `test_bootstrap.py::test_generated_files_are_current` exists — I-18), `F.5-agents-md.patch`
   (I-17: map vs WP-B.3 prompt, gate = `scripts/check_coverage.py` = CI step
   `coverage-gate` at `ci.yaml:142`, neutral CI sentence — correct, `WP-F.3.md` did not
   exist when the package ran), guard cases (I-15: rule lines cited at `guard_bash.sh:30`
   and `:42` confirmed).

## What I re-ran (2026-11-03)

- `diff` of all seven `scripts/guard/` files vs `aioloxone main` — all byte-identical (O).
- `git apply --check F.5-agents-md.patch` from the clean shared checkout on current
  `main` (`a522ba0`) — clean, worktree untouched (O). No owner patch was applied by me.
- `bash docs/provenance/owner-patches/guard-push-cases.sh` on the branch worktree —
  28 pass, **5 fail**, exit 1: exactly the I-15 cases (`--no-pager push`, `-P push`,
  `--git-dir=.git --no-replace-objects push`, `-C . tag v1`, `--no-pager tag v1`);
  all three new allow cases pass. I did **not** re-create the patched scratch guard
  (reviewers must not generate guard patterns); the report's after-half is accepted as
  recorded evidence (R).
- Branch worktree: `uv sync --frozen`; `uv run pytest -q` → **78 passed, 24 skipped**,
  100 %; `uv run prek run --all-files` → **16/16 Passed**.
- Post-merge (`-main-F.5` worktree): `uv run pytest -q` → **90 passed, 24 skipped**
  (the F.4 tests the report predicted), `scripts/check_coverage.py` → gate passed for
  4 modules, `prek run --all-files` → 16/16 Passed, guard cases → same 5 known failures.
- Trailers: `git log main..wp/F.5-docs-and-guard-drift --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` → prints nothing (exit 1).
- Skipped: the 2026.11.0b0 runner (docs-only package; the package allows "not needed:
  no code change" and the branch runner already reported it green).

## Open owner follow-up (guard, I-15) — NOT a merge blocker

This branch ships **no** guard patch, by design: the queue requires regeneration from
aioloxone WP-F.2's result, not a hand-merge. WP-F.2 has since merged on the library
side and produced guard patches **05–08**, which the owner has **not applied yet**.
Follow-up: after the owner applies the aioloxone guard patches, regenerate
`docs/provenance/owner-patches/F.5-guard-git-global-options.patch` from the library's
`scripts/guard/guard_bash.sh` (recipe in `README-F.5.md` §2), verify
`guard-push-cases.sh` goes 5-fail → 0-fail, mirror the eight cases into the library's
own case script, and fix README-F.5.md §2's two stale sentences (finding 2). Until
then the five case-script failures are the expected state on `main`.

MERGED: b49c12a

## Merge mechanics (note)

`git fetch . HEAD:refs/heads/main` refuses on this git (`refusing to fetch into
branch 'refs/heads/main' checked out at …`): `main` is checked out in the
shared checkout. Equivalent used instead: after verifying the shared checkout
clean on `main` (`status --short` empty), `git -C <shared> merge --ff-only
573b615` — a pure fast-forward `a522ba0 → 573b615` (`b49c12a` merge + `906bc8a`
review + `573b615` changelog line), no commit authored in the shared checkout,
checkout left clean. Verified: `git log --oneline -3 main`.
