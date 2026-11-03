# REVIEW-F.2 — CI, release governance (I-1, I-7..I-10)

**Verdict: MERGED.** Merge commit `0eb12e3` (`--no-ff` into `main` at
`767246e`), review file committed on top, `main` updated with the
recreate-retry flow. Branch `wp/F.2-ci-release-governance` (tip `cbfd843`,
8 commits) reviewed against the package `docs/rework/prompts/WP-F.2.md`, not
the report.

Recreate-retry: the first merge landed on `a522ba0` (`ee83efb`); the ref
update detected a concurrent WP-F.5 merge (`767246e`), so the worktree was
removed and recreated from the new `main` and the branch re-merged cleanly
(no conflict; both `## Unreleased` blocks survive). All eight owner patches
were re-checked with `git apply --check` against the final merged tree — 8/8
ok — including `F.2-guard-gates-comment.patch` against WP-F.5's guard
alignment.

## Where the review ran (deviation, no impact)

The reviewer session is sandboxed to the repository and the session temp
directory; `~/github/wt/...` was denied (external_directory), so per the
environment's approved-temp guidance the review used its own detached
worktrees under the session temp directory — one at `cbfd843` (verification,
fresh `uv sync`), one at `main` (patch apply-checks, then the merge and the
recreate-retry). The trees are byte-identical to a clean `~/github/wt` copy;
the shared checkout and the F.2 worktree were never written to.

## Re-ran independently (all on `cbfd843` / `main`)

| Check | Result |
|---|---|
| `uv sync --frozen` (fresh worktree at `cbfd843`) | pass |
| `uv run pytest -q` | **83 passed, 24 skipped**, coverage 100 % — matches report |
| `uv run ruff check .` / `ruff format --check .` / `mypy` | pass / 20 files formatted / no issues, 20 files |
| `uv run prek run --all-files` | **16/16 hooks pass**, tree clean after |
| `git apply --check` × 8 patches on detached `main` | 8/8 ok, `git status` clean afterwards (tree untouched) |
| Sequential `git apply` of all 8 in the README order on a fresh scratch clone of `main` | 8/8 applied; patched YAML/TOML all parse |
| `uvx --from actionlint-py actionlint` on the fully patched scratch clone | clean, exit 0 |
| Patched `ci.yaml` structure (parsed) | lint/typing/test/agent-files/secrets/provenance: 2 checkouts, `working-directory: ha-loxone-miniserver`, `AIOLOXONE_READ_TOKEN \|\| github.token`; translations/hassfest/hacs/manifest: 1 checkout, no library; env fully renamed `AIOLOXONE_*`; artefact paths prefixed |
| `python scripts/build_release_zip.py out.zip --check-version 0.1.0` | 16 entries, `manifest.json` at the zip root, no `loxone_miniserver/loxone_miniserver`, no caches |
| Non-vacuity (I-7): reverted the arcname to the old `relative_to("custom_components")` in the throwaway copy | **4 failed, 1 passed** — exactly the four the report lists; restored → 5 passed |
| Gitleaks history (I-8), scratch clone of `main` with all patches applied: `prek run gitleaks-history --hook-stage manual --all-files` | **exit 0 on real history** (proves hook runs AND the allowlist patch is required and sufficient) |
| same, after committing a correctly-shaped planted fake `ghp_` token | **Failed — `leaks found: 1`**; the OLD command `prek run gitleaks --all-files` on the same commit: **Passed, exit 0** (I-8 reproduced both directions) |
| DCO step (I-10), extracted from the delivered `dco.yml`, run on synthetic scratch repos | no trailer → exit 1 with `::error::`; correct `Signed-off-by` → exit 0; **wrong signer → exit 1** (the branch the report left statically reviewed passes under execution) |
| Secrets grep over the full diff (PAT shapes, PEM, JWT, AWS, passwords) | nothing; `AIOLOXONE_READ_TOKEN` appears only as a *name*, never a value |
| Trailers: `git show -s --format='%(trailers:...)'` per commit for `Signed-off-by`/`Co-authored-by`/`Assisted-by` | **no trailer on any of the 8 commits**; authors all the owner |

Note on honesty: the reviewer's first planted token (34 chars after `ghp_`)
passed the new hook — the exact length trap §4.2 of the report warns about.
Independently confirming that trap is strong evidence the report's gitleaks
proofs were really run.

## Findings

None blocking. Non-blocking notes:

1. **Mechanical trailer grep prints two lines** (`7441ad5`, `cbfd843`):
   prose *describing* the DCO gate, not trailers — `git`'s trailer parser
   reports none on any commit, and the report discloses this (§5). Compliant
   with rule 11; future packages can avoid the noise by not quoting trailer
   names in commit bodies.
2. **actionlint's embedded-shell pass did not run** (no `shellcheck` on this
   machine) — disclosed in report §3. Mitigated: the DCO step was executed
   directly (above) and actionlint itself is clean on all three workflows.
3. **HACS upstream path drift** (`repositories/base.py` →
   `custom_components/hacs/repositories/base.py`): correctly re-marked [O] in
   the report; the test encodes the behaviour, not the citation.
4. **One patch beyond the package list** (`F.2-gitleaks-allowlist.patch`):
   justified (the honest scan is red on day one on two lines of prose),
   minimal (two exact strings), disclosed. Accepted.

## Owner patches waiting to be applied (NOT applied by anyone but the owner)

All under `docs/provenance/owner-patches/`; all apply cleanly on the merged
`main`; apply order and owner setup (secret `AIOLOXONE_READ_TOKEN`, repo
topics) in `README-F.2.md`. **`F.2-ci-checkout.patch` first — WP-F.3's
`ci.yaml` matrix patch must be generated on top of it (I-1 dependency).**

1. `F.2-ci-checkout.patch` (`.github/workflows/ci.yaml`, I-1) — **needed by F.3**
2. `F.2-gitleaks-allowlist.patch` (`.gitleaks.toml`) — before/with no. 3
3. `F.2-secrets-history.patch` (`ci.yaml` + `.pre-commit-config.yaml`, I-8)
4. `F.2-hacs-private.patch` (`ci.yaml`, I-9)
5. `F.2-release-zip.patch` (`.github/workflows/release.yml`, I-7)
6. `F.2-codeowners.patch` (new `.github/CODEOWNERS`, I-10)
7. `F.2-dco.patch` (new `.github/workflows/dco.yml`, I-10)
8. `F.2-guard-gates-comment.patch` (`scripts/guard/_lib.sh`, I-10) — keep
   byte-identical with `aioloxone` (cross-repo note in README-F.2.md)

Scope check: the branch touches no protected file (patch files only), no HA
matrix row, no hassfest content, no root `README.md`, no `uv.lock`;
`CHANGELOG.md` `## Unreleased` and `docs/development.md` updated; no
hardware assumption, so no `LIVE-CHECKS.md` entry is due.

MERGED
