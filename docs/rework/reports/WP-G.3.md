# WP-G.3 report: a beta row that tests a beta, a history scan that proves it read something, the phcc switch-over checklist

Branch `wp/G.3-ci-beta-and-history-floor` off `main` at `894fd6c`.
No protected file was modified in-tree: the `ci.yaml` and
`.pre-commit-config.yaml` changes ship only as owner patches under
`docs/provenance/owner-patches/`; `scripts/`, `tests/` and `docs/` are
ordinary content. Nothing was pushed.

## 1. What changed

| File | Change |
|---|---|
| `docs/provenance/owner-patches/G.3-ci-beta-row.patch` (new) | the `test` job's beta row (J-7): specifier `"homeassistant>=${FLOOR}b0"`, both skip notices name floor + lock + what PyPI offers, every row prints `Home Assistant <version> (pre-release: yes|no)`. Generated on top of `F.3-ci-matrix.patch` (whose context is `F.2-ci-checkout.patch`'s output). |
| `docs/provenance/owner-patches/G.3-gitleaks-history-floor.patch` (new) | the `gitleaks-history` hook entry becomes `bash scripts/gitleaks_history.sh` (J-12); `language: golang` and the pinned `additional_dependencies` untouched, so gitleaks stays on PATH inside the hook environment. Generated on top of `F.2-secrets-history.patch`. |
| `scripts/gitleaks_history.sh` (new) | runs `gitleaks git --config .gitleaks.toml --redact --no-banner "$@"`, prints its log, fails unless the log holds "N commits scanned" with N ≥ 1 **and** `git rev-list --all --count` ≥ 1; otherwise passes gitleaks' own exit code through. This repository's counterpart of aioloxone's owner patch 12 (finding L-15). |
| `tests/test_gitleaks_history_script.py` (new) | six tests driving the script against scratch git repos under `tmp_path` with a fake `gitleaks` shim first on `PATH`; scratch environments scrub `GIT_*` and pin `GIT_CONFIG_GLOBAL`/`GIT_CONFIG_SYSTEM` to `/dev/null` with a synthetic identity. |
| `docs/development.md` | beta-row paragraph corrected (PEP 440: `2026.11.0b4 < 2026.11.0`, so `>= <floor>` matches no beta; the row demands `>= <floor>b0` and prints the pre-release flag); `secrets` job now names the script floor; under "phcc ↔ HA version mapping" a six-step **switch-over checklist** (phcc release check → `uv add` + `ha-min.txt` mirror → `F.3-uv-lock.patch` incl. the library dev-group drift → floor test passing → retire/refresh the b0 runner + decisions/README-F.3 → owner applies the lock, `min` turns green). |
| `docs/provenance/owner-patches/README-G.3.md` (new) | both patches, the full apply order, and the owner steps (J-14 venv refresh, switch-over pointer). |
| `docs/provenance/owner-patches/README-F.3.md` | one line: `G.3-ci-beta-row.patch` goes directly after `F.3-ci-matrix.patch`; full order in README-G.3.md. |
| `CHANGELOG.md` | one `## Unreleased → Added` entry. |

### Commits (`git log --oneline main..`)

    f0925d9 build: note WP-G.3 in the unreleased changelog
    b7194a1 docs: honest beta row description, phcc switch-over checklist, README-G.3
    ed3a475 ci: owner patches for the beta row floor and the history scan floor
    d2e3d25 ci: prove the gitleaks history scan really read commits (J-12)

No AI attribution trailers, no agent `Signed-off-by` (`git log main..HEAD --format=%B | grep -iE 'co-authored-by|assisted-by|signed-off-by'` prints nothing).

## 2. J-7: the dry-run evidence (this package's venv, `homeassistant` floor 2026.11.0 from `hacs.json`)

Old specifier — unsatisfiable, exactly as the finding claims:

```console
$ uv pip install --dry-run --pre --upgrade "homeassistant>=2026.11.0"
  × No solution found when resolving dependencies:
  ╰─▶ Because only homeassistant<=2026.11.0b4 is available and you require
      homeassistant>=2026.11.0, we can conclude that your requirements are
      unsatisfiable.
```

New specifier — resolves to the newest beta:

```console
$ uv pip install --dry-run --pre --upgrade "homeassistant>=2026.11.0b0"
 - homeassistant==2026.10.4
 + homeassistant==2026.11.0b4
```

The `OFFERED` one-liner from the patch (PyPI JSON API, newest release with
pre-releases included) prints `2026.11.0b4` here; `bash -n` is clean on the
script; `actionlint` (§5) parses the patched workflow.

## 3. J-12: script tests and the non-vacuity run

`uv run pytest tests/test_gitleaks_history_script.py -q`: **6 passed** —
"0 commits scanned" + exit 0 → non-zero; "3 commits scanned" + exit 0 → 0
(log visible on stdout); exit 1 → 1; exit 2 (with work) → 2; shim claiming
3 commits over a repository with **0 commits** → non-zero (rev-list floor);
contract test pins `git --config .gitleaks.toml --redact --no-banner` +
passed-through args.

**Non-vacuity:** with the count check deleted from the script (defect
reintroduced — bare-command behaviour), the run was

    FAILED ...::test_zero_commits_scanned_fails_even_with_exit_zero
    FAILED ...::test_repository_without_commits_fails
    2 failed, 4 passed

i.e. the zero-commit scan passes when the guard is gone — the exact J-12
vacuity. Restored: 6 passed.

**Real gitleaks** (pinned v8.28.0 binary from the prek golang cache):
a scratch clone of the repository with `F.2-gitleaks-allowlist.patch`
applied → exit 0, log line **"193 commits scanned."** (`git rev-list --all
--count` = 209 over all refs); the same clone with one committed synthetic
`ghp_…`-shaped token → exit 1, **"leaks found: 1"**, "194 commits scanned."
Nothing was ever planted in this repository's history. End to end through
prek on the fully patched scratch copy (§4): `prek run gitleaks-history
--hook-stage manual --all-files` → **Passed** (exit 0).

## 4. Owner patches and the exact apply order (README-G.3.md)

```bash
git apply docs/provenance/owner-patches/F.2-ci-checkout.patch
git apply docs/provenance/owner-patches/F.3-ci-matrix.patch
git apply docs/provenance/owner-patches/G.3-ci-beta-row.patch       # <- new, after F.3-ci-matrix
git apply docs/provenance/owner-patches/F.2-gitleaks-allowlist.patch
git apply docs/provenance/owner-patches/F.2-secrets-history.patch
git apply docs/provenance/owner-patches/G.3-gitleaks-history-floor.patch  # <- new, after F.2-secrets-history
git apply docs/provenance/owner-patches/F.2-hacs-private.patch
git apply docs/provenance/owner-patches/F.2-release-zip.patch
git apply docs/provenance/owner-patches/F.2-codeowners.patch
git apply docs/provenance/owner-patches/F.2-dco.patch
git apply docs/provenance/owner-patches/F.2-guard-gates-comment.patch
```

On a scratch clone of the branch tip every `git apply --check` passed and
the eleven patches applied cleanly end to end; `yaml.safe_load` parses the
resulting `ci.yaml` and `.pre-commit-config.yaml`.

## 5. Verification

| Step | Result |
|---|---|
| `uv sync --frozen` | passed (`../aioloxone` = detached worktree of aioloxone `main` at `df26724`) |
| `uv run pytest -q` | **105 passed, 25 skipped**, coverage 100 % |
| `uv run ruff check .` / `ruff format --check .` | passed / 21 files formatted |
| `uv run mypy` | passed (21 files) |
| `uv run prek run --all-files` | all hooks passed |
| full patch order (§4) on a scratch copy of the branch | applied clean, YAML parses |
| `actionlint` v1.7.12 (built with `go install` into the scratch dir — not preinstalled) | **clean** on the fully patched tree (all workflows); without shellcheck integration — `shellcheck` is not preinstalled and has no installable Go package (Haskell project); actionlint's own expression/parser checks ran |
| `PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q` | **106 passed, 24 skipped** on HA 2026.11.0b0 (the floor test passes there, unlike on the 2026.10.4 lock — 25 skips there include it) |
| beta-row dry runs (§2), script non-vacuity (§3), real-gitleaks runs (§3) | as recorded above |

A note for the reviewer: a bare `uv run <cmd>` auto-syncs and **touches the
protected `uv.lock`** (the aioloxone dev-group drift recorded in
`docs/development.md`). It happened once during this run, was restored with
`git restore uv.lock` before any commit, and the tree was re-verified with
`uv sync --frozen` + `uv run --no-sync pytest` afterwards; no commit touches
`uv.lock` or `pyproject.toml` (`git diff main..HEAD --stat`: 8 files, none of
them protected).

## 6. Owner steps (also in README-G.3.md)

1. **J-14:** refresh `venv-ha202611b` (+ runner) to the newest 2026.11
   pre-release or final and keep `venv-ha202611b.PATCHED` current; agents
   never install into that venv.
2. Apply the patch order in §4 when applying the F.2/F.3 set.
3. The phcc switch-over itself stays gated on a phcc release pinning
   `homeassistant==2026.11.x` (none on PyPI 2026-11-03); it is now the
   six-step checklist in `docs/development.md` — out of this package by
   design.

## 7. Deviations

* **Worktree location:** the package recipe's `~/github/wt/G.3` was
  created but the agent sandbox denies command working directories outside
  the session workspace (`external_directory`), so — the sanctioned fallback
  — the branch worktree and the detached aioloxone worktree were relocated
  under the approved temp dir; `~/github/wt/G.3` was removed again. The
  branch itself lives in the shared repository as specified, off `main` at
  `894fd6c`. Nothing else deviates: no protected file touched, no
  `--no-verify`, no push, out-of-scope list respected (no phcc switch-over,
  no `min`-row change, no WP-G.4 guard patches, no repository visibility, no
  secrets).
