# Owner patches from WP-G.3 (a beta row that tests a beta, a history scan that proves it read something)

Two patches for protected files (`.github/workflows/` and
`.pre-commit-config.yaml` — the owner-maintained list of
`scripts/guard/guard_paths.sh`). Everything else WP-G.3 delivered
(`scripts/gitleaks_history.sh`, `tests/test_gitleaks_history_script.py`,
`docs/development.md` corrections and the switch-over checklist) is ordinary
repo content on the branch.

## Apply order

`G.3-ci-beta-row.patch` is generated **on top of** `F.3-ci-matrix.patch`
(whose context is `F.2-ci-checkout.patch`'s output), and
`G.3-gitleaks-history-floor.patch` on top of `F.2-secrets-history.patch`.
That slots into the README-F.3.md order without touching anything else — the
one sequence that never conflicts:

```bash
git apply docs/provenance/owner-patches/F.2-ci-checkout.patch
git apply docs/provenance/owner-patches/F.3-ci-matrix.patch
git apply docs/provenance/owner-patches/G.3-ci-beta-row.patch       # <- after F.3-ci-matrix
git apply docs/provenance/owner-patches/F.2-gitleaks-allowlist.patch
git apply docs/provenance/owner-patches/F.2-secrets-history.patch
git apply docs/provenance/owner-patches/G.3-gitleaks-history-floor.patch  # <- after F.2-secrets-history
git apply docs/provenance/owner-patches/F.2-hacs-private.patch
git apply docs/provenance/owner-patches/F.2-release-zip.patch
git apply docs/provenance/owner-patches/F.2-codeowners.patch
git apply docs/provenance/owner-patches/F.2-dco.patch
git apply docs/provenance/owner-patches/F.2-guard-gates-comment.patch
```

## The patches

1. **`G.3-ci-beta-row.patch`** (`.github/workflows/ci.yaml`, `test` job,
   finding J-7) — the beta row installed `"homeassistant>=$FLOOR"`, and
   under PEP 440 a final outranks its betas (`2026.11.0b4 < 2026.11.0`), so
   no beta ever matched: the row skipped although 2026.11.0b4 was on PyPI,
   and would run the final under the name "beta" once it ships. The
   specifier becomes `"homeassistant>=${FLOOR}b0"`; both skip notices name
   the floor, the locked version and what PyPI offers; every row prints
   `Home Assistant <version> (pre-release: yes|no)`.
2. **`G.3-gitleaks-history-floor.patch`** (`.pre-commit-config.yaml`,
   finding J-12) — points the `gitleaks-history` hook entry at
   `scripts/gitleaks_history.sh`, which fails unless gitleaks' log holds
   "N commits scanned" with N ≥ 1 *and* `git rev-list --all --count` sees a
   commit (the library's patch 12 does the same, finding L-15). `language:
   golang` and the pinned `additional_dependencies` are untouched, so
   gitleaks stays on PATH inside the hook environment; the hook's own exit
   code still decides otherwise.

## Owner steps beyond the patches

* **J-14 (floor proof on a stale beta).** The only floor proof runs on
  `venv-ha202611b` (Home Assistant 2026.11.0b0); betas b1–b4 have shipped.
  Refresh that venv and its runner to the **newest 2026.11 pre-release (or
  the final when it ships)** and keep the sidecar note
  `venv-ha202611b.PATCHED` current (phcc's `_clear_logger_overwrites` patch
  may move again). Agents never install into that venv
  (`docs/development.md` "Local Home Assistant venvs").
* **The phcc switch-over** (2026.11 floor vs phcc 0.13.375 pinning
  2026.10.4) is one checklist in `docs/development.md` under
  "phcc ↔ HA version mapping"; it is gated on a phcc release that pins
  `homeassistant==2026.11.x` (none on PyPI as of 2026-11-03). The `min` row
  stays red by design until then; that is honest, not a broken patch.
