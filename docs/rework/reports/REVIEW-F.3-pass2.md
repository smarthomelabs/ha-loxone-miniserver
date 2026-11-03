# WP-F.3 second-pass review: MERGED

Reviewer: second-pass (pass 1: `REVIEW-F.3.md` @ `145f535`, NOT MERGED).
Branch reviewed: `wp/F.3-ha-2026-11-toolchain` @ `9e21499`.
Scratch checkout: fresh `--detach` worktree of the tip, `uv sync --frozen`,
no owner patches applied, no env vars (except where a check demands one).

## Verdict: MERGED — `adac1b6` (main `1ed78b6` + `--no-ff` merge of `9e21499`)

## Pass-1 findings and what fixed them

| Pass-1 finding | Fix on the branch | Verified |
|---|---|---|
| **R1** (blocker) — `RUN-B.3.md` merge conflict with main's F.6 rewrite | Merge `89d1468` (main@`deb643b`) union-resolves the card | yes: `deb643b` is an ancestor of `9e21499`; `git merge-tree --write-tree main HEAD` clean against the **current** main `1ed78b6` (main moved by one docs-only night-log commit after dispatch — the merge carrier merges from that current main); F.6's Clean-room paragraph and its `docs/rework/research/*` glob byte-identical to main's |
| **R2** (blocker) — two competing pinning recipes in the same card | One recipe remains: `scripts/check-aioloxone-ref.sh` (step 0, pre-report, and the block that the F.6 card carried as an inline `rev-parse` pair now calls the script; the card says the script "supersedes any inline rev-parse comparison"); script exists and is executable | yes |
| **R3** (blocker, rule 12) — merged tree red unpatched; floor test failed on the 2026.10.4 lock and dragged the `pytest-fast` hook down | Polarity inverted at `3652820`: below the floor the test **skips** naming the phcc switch-over; a positive opt-in `HA_REQUIRE_FLOOR=1` turns the skip into a failure; `F.3-prek-fast-floor.patch` dropped from disk and from all apply-order tables (remaining mentions are the review/prompt history and the struck-through "dropped" notes in `WP-F.3.md`/`README-F.3.md`); `F.3-ci-matrix.patch` regenerated to set `HA_REQUIRE_FLOOR=1` on the `min` row only | yes — see re-runs |
| **R4** (minor) — `development.md` runner `PYTHONPATH` pointed at the WIP library checkout | `docs/development.md` now reads `L=~/github/wt/aioloxone-main/src` (detached worktree of aioloxone `main`) with an explicit "NOT `~/github/aioloxone/src`, whose working tree can sit on a WIP branch (finding I-5)"; no shared-WIP `PYTHONPATH` left anywhere | yes |
| **R5** (note) — report wording | `8dd8019` re-run report states the unpatched green state unqualified | yes |

## Re-runs by this review (fresh checkout of `9e21499`, `uv sync --frozen`)

| Check | Result |
|---|---|
| `git rev-parse main` | `1ed78b6` (moved after dispatch; one docs-only NIGHT-log commit on top of `deb643b`) |
| `merge-base --is-ancestor deb643b 9e21499` | ancestor (the branch merged exactly the main that existed at merge time) |
| `git merge-tree --write-tree main 9e21499` | **CLEAN** (no conflict) |
| `RUN-B.3.md` on tip | one pinning recipe (script-based); F.6 clean-room paragraph + globs intact |
| `uv run pytest -q` (no env, no patches) | **99 passed, 25 skipped** — rule 12 green; skip reason names the phcc switch-over |
| `HA_REQUIRE_FLOOR=1 uv run pytest -q` | **exactly `test_toolchain_meets_floor` fails** (1 failed, 99 passed, 24 skipped) — non-vacuity proven |
| `uv run prek run --all-files` (no patches) | **all 16 hooks Passed, zero files modified** — incl. `pytest (fast subset, no network)`, which was pass 1's failure |
| ruff check / ruff format --check / mypy --strict | green (inside the prek run) |
| `HA_BELOW_FLOOR_OK` grep repo-wide | zero hits in code, tests, patches, CHANGELOG, current docs; survives only as history in the package prompt and `REVIEW-F.3.md` (correct — those record the old polarity being rejected). No inverted-logic trap. |
| `HA_REQUIRE_FLOOR` grep | consistent in `test_bootstrap.py`, `CHANGELOG.md`, `docs/development.md`, `README-F.3.md`, `F.3-ci-matrix.patch`, `WP-F.3.md`, `B.1-ha-floor.md`, night log |
| `F.3-prek-fast-floor.patch` | gone from disk and from every live apply-order table (only struck-through/gone-mentions remain) |
| `F.3-ci-matrix.patch` alone on clean main | refuses (`patch does not apply` at `ci.yaml:149`) — by design |
| full owner-patch order on a scratch main copy (`git apply --check` then apply, in order) | **all 9 apply**: `F.2-ci-checkout` → `F.3-ci-matrix` → `F.2-gitleaks-allowlist` → `F.2-secrets-history` → `F.2-hacs-private` → `F.2-release-zip` → `F.2-codeowners` → `F.2-dco` → `F.2-guard-gates-comment` |
| patched `ci.yaml` | parses (YAML); `HA_REQUIRE_FLOOR` set on the `pytest` step as `${{ matrix.ha == 'min' && '1' || '' }}` — demands the floor on `min` only (empty elsewhere, and the test checks `== "1"`) |
| `git log d2e1232..9e21499 --format=%B` trailer grep | no `Co-authored-by` / `Assisted-by` / `Signed-off-by` |
| secrets grep on `git diff main...HEAD` | clean |
| protected files vs main (`uv.lock`, `.github/`, `.pre-commit-config.yaml`, `requirements/`) | zero in-tree changes |
| prebuilt runner: `PYTHONPATH=<throwaway detached aioloxone main 73a8774>/src:. pytest-ha2026.11b -q` | **100 passed, 24 skipped** — on 2026.11.0b0 the floor test passes, so the skip count drops by one, exactly the promised switch-over behaviour |
| merged carrier (main `1ed78b6` ⊕ branch), `uv sync --frozen`, `uv run pytest -q` | **99 passed, 25 skipped** — green |

## Owner patch apply order (final)

1. `F.2-ci-checkout.patch`
2. `F.3-ci-matrix.patch` (refuses alone — context is F.2-ci-checkout's output)
3. the seven remaining F.2 patches (gitleaks-allowlist, secrets-history,
   hacs-private, release-zip, codeowners, dco, guard-gates-comment), any order among themselves

## Gated / external

- `F.3-uv-lock.patch` — does not exist yet (correctly): no
  pytest-homeassistant-custom-component release tracks HA 2026.11. When one
  ships, follow "phcc ↔ HA version mapping" in `docs/development.md`, take
  the `uv.lock` diff as the patch. Until then the CI `min` row is red by
  design (it refuses to call 2026.10.4 "2026.11") and `beta` may fail on
  phcc's unpatched import (`continue-on-error`). Honest states, not defects.
- **B.3 stays blocked** on the switch-over (`RUN-B.3.md` prerequisite + Step 0
  `scripts/check-aioloxone-ref.sh`).

## Notes

- Main moved to `1ed78b6` (docs-only night log) after the re-run; the test
  merge is clean and the merge was made from that current main, so
  "main is an ancestor of the merged tip" holds at `adac1b6`.
- `~/github/wt/aioloxone-main` was stale (`cdcfdce` ≠ main `73a8774`) — the
  runner check used a fresh throwaway detached worktree; the shared
  `~/github/aioloxone` checkout was never touched. Owner may want to refresh
  the long-lived worktree (or re-run `development.md` "Setup", which is
  `|| true` on `worktree add`).

MERGED: `adac1b64279b52b495235ba5ce1508f9ec638f09`
