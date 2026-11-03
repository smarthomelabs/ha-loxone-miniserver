# REVIEW-G.3: merged — honest CI beta row, gitleaks history floor (J-7, J-12, J-14)

Reviewed `wp/G.3-ci-beta-and-history-floor` (`894fd6c..9c4b199`, 5 commits)
against the package `docs/rework/prompts/WP-G.3-ci-beta-row-and-history-floor.md`.
**Verdict: MERGED** — merge commit `d5ddbbf` on `main` (parent `894fd6c`, the
observed main; landed via `update-ref` CAS on that value).

## 1. Diff audit against the package

All four deliverables present and faithful to the package text:

- `G.3-ci-beta-row.patch` — specifier `homeassistant>=${FLOOR}b0`, both skip
  notices name floor + lock + PyPI offer, every row prints
  `Home Assistant <version> (pre-release: yes|no)`. Applies only after
  `F.2-ci-checkout` + `F.3-ci-matrix` (see §3). `README-G.3.md` carries the
  full order; `README-F.3.md` gained its one line.
- `scripts/gitleaks_history.sh` + `G.3-gitleaks-history-floor.patch` (hook
  entry → `bash scripts/gitleaks_history.sh`; `language: golang` and the
  pinned `additional_dependencies` untouched) +
  `tests/test_gitleaks_history_script.py` (six tests, shim-first `PATH`).
- `docs/development.md` — beta-row paragraph corrected to the PEP 440 truth;
  six-step phcc switch-over checklist exactly per package items 1–6; secrets
  job paragraph names the script floor.
- `README-G.3.md` — J-14 owner step (refresh `venv-ha202611b`, keep
  `.PATCHED` current, agents never install there) and the phcc gate.

Out of scope respected: no phcc switch-over, no `min`-row change, no WP-G.4
guard patches, no repo visibility, no secrets. Single topic; `CHANGELOG.md`
gains one `## Unreleased → Added` entry.

**Protected files: zero in-tree changes.**
`git log -p 894fd6c..9c4b199 -- uv.lock pyproject.toml .github/
.pre-commit-config.yaml` is empty — the runner's disclosed accidental
`uv.lock` touch was indeed restored before every commit (its account in
report §5 matches the tree). Diff touches 9 files, all ordinary content.
No AI trailers / no `Signed-off-by` (`git log 894fd6c..9c4b199 --format=%B |
grep -iE 'co-authored-by|assisted-by|signed-off-by'` → nothing). Secrets grep
over the diff and both patches: only prose words ("secrets job", patch names,
the report's `ghp_…`-shaped description with no literal token).

Scratch-repo isolation rule (queue-wide): `_scrubbed_env` drops every
`GIT_*` from the host and pins `GIT_CONFIG_GLOBAL`/`GIT_CONFIG_SYSTEM` to
`/dev/null` with a synthetic identity — verified present in
`tests/test_gitleaks_history_script.py`. The script itself: `set -u`,
`mktemp` + `trap` cleanup, no network, `"$@"` pass-through, ANSI-stripped
grep for `[1-9][0-9]* commits scanned`, second floor on
`git rev-list --all --count`, gitleaks' exit code passed through otherwise.
Fails loudly on every degenerate path. `bash -n` clean.

## 2. Re-runs (fresh detached worktree of 9c4b199, `uv sync --frozen` against a detached aioloxone main worktree at `df26724`)

| Step | Result |
|---|---|
| `uv run pytest -q` | **105 passed, 25 skipped** — as expected |
| `uv run prek run --all-files` | **all hooks Passed** |
| `ruff check` / `ruff format --check` / `mypy` | passed / 21 files formatted / Success (21 files) |
| Non-vacuity (§4) | reproduced exactly — see below |
| Beta-row dry runs (J-7) | `">=2026.11.0"` → unsatisfiable ("only homeassistant<=2026.11.0b4 is available"); `">=2026.11.0b0"` → `+ homeassistant==2026.11.0b4` |
| `OFFERED` one-liner from the patch | prints `2026.11.0b4` (PyPI JSON, read-only) |
| 11-patch order in a scratch clone of the tip | all 11 applied end to end; `yaml.safe_load` parses `ci.yaml` + `.pre-commit-config.yaml`; patched lines verified (`>=${FLOOR}b0`, pre-release echo, `entry: bash scripts/gitleaks_history.sh`) |
| G.3 patches out of order | `G.3-ci-beta-row` REFUSED bare and after only `F.2-ci-checkout`; `G.3-gitleaks-history-floor` REFUSED without `F.2-secrets-history`; applies with it alone (as documented) |
| `actionlint` v1.7.12 (runner's scratch-built binary, go1.27.2 darwin/arm64) | **clean** on the fully patched scratch tree (all workflows); no shellcheck integration (not installed — same caveat the report states) |
| b0 runner (`pytest-ha2026.11b`, `PYTHONPATH=<detached aioloxone main>/src:.`) | **106 passed, 24 skipped** on HA 2026.11.0b0 — as expected |
| Tree after all runs | clean; nothing touched `uv.lock`/`pyproject.toml` |

## 3. Final owner-patch apply order (README-G.3.md — verified end to end)

1. `F.2-ci-checkout.patch`
2. `F.3-ci-matrix.patch`
3. `G.3-ci-beta-row.patch` ← new (directly after F.3-ci-matrix)
4. `F.2-gitleaks-allowlist.patch`
5. `F.2-secrets-history.patch`
6. `G.3-gitleaks-history-floor.patch` ← new (after F.2-secrets-history)
7. `F.2-hacs-private.patch`
8. `F.2-release-zip.patch`
9. `F.2-codeowners.patch`
10. `F.2-dco.patch`
11. `F.2-guard-gates-comment.patch`

If WP-G.4 lands a `.pre-commit-config.yaml` hunk first, the owner re-checks
step 6's context then (the package anticipated this); steps 1–3 are
independent of G.4.

## 4. Non-vacuity (independently reproduced)

Removing the whole scan floor from `scripts/gitleaks_history.sh` (the bare
`gitleaks git` defect) → `test_zero_commits_scanned_fails_even_with_exit_zero`
and `test_repository_without_commits_fails` **both FAIL** (2 failed, 4
passed). Restoring → 6 passed; tree clean. Nuance worth recording: deleting
*only* the "N commits scanned" grep still fails exactly one of the two
(the rev-list floor catches the empty-repo case) — the two floors are
independent and each is individually non-vacuous; the report's "count check"
phrasing means the whole floor, which is what fails when it goes.

## 5. Findings

None blocking.

- **R-1 (note, docs wording):** report §3's "deleting the count check"
  reproduces 2 failed / 4 passed only when the *entire* floor (grep +
  rev-list) is deleted; deleting the grep alone gives 1 failed / 5 passed.
  Not worth a fix-forward — recorded here so a future re-runner gets the
  same numbers.
- **R-2 (note, pre-existing):** the b0 runner prints one
  `PytestAssertRewriteWarning` (anyio) from inside the prebuilt
  `venv-ha202611b`; not caused by this branch, lands under the J-14 refresh
  anyway.

## 6. Gated items (unchanged, correctly out of package)

- **J-14:** owner refreshes `venv-ha202611b` (+ runner) to the newest 2026.11
  pre-release or final, keeping `venv-ha202611b.PATCHED` current.
- **phcc switch-over:** gated on a phcc release pinning
  `homeassistant==2026.11.x` (none on PyPI 2026-11-03); now the six-step
  checklist in `docs/development.md`. The `min` row stays red by design until
  then.
- **Owner patches:** nothing is live until the owner applies the §3 order —
  the beta row and the hook floor exist only as patches + ordinary repo files.

MERGED — merge commit `d5ddbbf7cafd95766f9ffc65d82fa0cb4684d9d0` (this file's
commit is the resulting `main` tip).
