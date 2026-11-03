# Owner patches from WP-F.3 (HA 2026.11 test toolchain, honest CI matrix, B.3 readiness)

One patch for `.github/workflows/` (protected files are the owner-maintained
list of `scripts/guard/guard_paths.sh`). Everything else WP-F.3 delivered
(floor test, `scripts/check-aioloxone-ref.sh`, docs, B.3 prompt and run card)
is ordinary repo content on the branch. *(Re-run per `REVIEW-F.3` R3: the
second patch, `F.3-prek-fast-floor.patch`, is gone — the floor test now skips
with the switch-over reason by default, so the `pytest-fast` hook and a fresh
clone's bare `uv run pytest -q` are green with no owner action; the hard
assertion is the positive opt-in `HA_REQUIRE_FLOOR=1`, which only the CI `min`
row gets through the patch below.)*

## Apply order

`F.3-ci-matrix.patch` is generated **on top of** `F.2-ci-checkout.patch` —
its context lines are that patch's output, so applying it on a clean `main`
fails by design. The order that never conflicts (README-F.2.md: "Apply
F.2-ci-checkout.patch first. WP-F.3's HA-matrix patch is generated on top of
it, so the order checkout → (F.3) → the rest is the one that never
conflicts"):

```bash
git apply docs/provenance/owner-patches/F.2-ci-checkout.patch
git apply docs/provenance/owner-patches/F.3-ci-matrix.patch      # <- between F.2's patches
git apply docs/provenance/owner-patches/G.3-ci-beta-row.patch    # <- WP-G.3: directly after F.3-ci-matrix; the rest of the full order (incl. G.3-gitleaks-history-floor) is README-G.3.md
git apply docs/provenance/owner-patches/F.2-gitleaks-allowlist.patch
git apply docs/provenance/owner-patches/F.2-secrets-history.patch
git apply docs/provenance/owner-patches/F.2-hacs-private.patch
git apply docs/provenance/owner-patches/F.2-release-zip.patch
git apply docs/provenance/owner-patches/F.2-codeowners.patch
git apply docs/provenance/owner-patches/F.2-dco.patch
git apply docs/provenance/owner-patches/F.2-guard-gates-comment.patch
```

## The patches

1. **`F.3-ci-matrix.patch`** (`.github/workflows/ci.yaml`, `test` job,
   finding I-4) — each row runs the version its name claims, or fails/skips
   loudly. `min`: the warn branch is gone; a final step fails the row unless
   it ran the `hacs.json` floor's minor version. `beta`: installs the newest
   `homeassistant` pre-release `>= floor` over the synced venv (phcc publishes
   no betas, its pin stays) and runs pytest behind the same import-order
   wrapper the local 2026.11b runner uses; when PyPI has nothing beyond the
   lock it prints a `::notice::` and skips pytest **and** the coverage gate
   instead of re-running `latest`. Every row prints `Home Assistant <version>`.
   The `pytest` step sets `HA_REQUIRE_FLOOR=1` for `min` only: the in-suite
   floor test (`test_toolchain_meets_floor`) skips with the switch-over
   reason by default below the floor and fails on a row that demands it.
   **Expected consequence until the switch-over:** the `min` row is red (it
   refuses to pretend 2026.10.4 is 2026.11) and the `beta` row may fail on
   phcc's unpatched `_clear_logger_overwrites` import (`continue-on-error`,
   see `docs/development.md`). Both are the honest state, not a broken patch.
## Not here because they do not exist yet

* `F.3-uv-lock.patch` — the switch to a phcc release that pins
  `homeassistant==2026.11.x`. None exists (PyPI checked 2026-11-03: newest of
  582 releases is 0.13.375, 2026-10-25, pins 2026.10.4; HA 2026.11.0 is due
  2026-11-04 and phcc usually follows within days). When one ships, run the
  exact commands in `docs/development.md` ("phcc ↔ HA version mapping",
  switch-over): bump `pyproject.toml` + `requirements/ha-min.txt`, `uv lock`,
  take the `uv.lock` diff as `F.3-uv-lock.patch`, restore `uv.lock`. The
  `min` row's `HA_REQUIRE_FLOOR=1` may stay (on a floor-satisfying lock the
  test passes with or without it) or be dropped in the same PR.
* No phcc patch for CI (the package prompt forbids inventing one); the beta
  row carries only the import-order wrapper and keeps `continue-on-error`.

## After applying

* Nothing else to create; `AIOLOXONE_READ_TOKEN` and the other F.2 owner
  steps are unchanged.
* For local runs meanwhile: nothing special — bare `uv run pytest -q` is
  green and the floor test skips with the reason (see `docs/development.md`);
  `scripts/check-aioloxone-ref.sh` needs the
  `../aioloxone` setup of `docs/development.md` "Setup" (detached worktree of
  aioloxone `main`, not the shared checkout).
