# WP-F.2 run report — CI that runs, a release zip HACS can install, gates that exist

Branch `wp/F.2-ci-release-governance`, 7 commits on `57901fd`, plus this report
commit. Not merged; left for review as the run prompt requires. Nothing pushed,
tagged or published. No Miniserver or live Home Assistant contact, no
`mcp__loxone__*`. No protected file edited (`.github/workflows/`,
`.pre-commit-config.yaml`, `.github/CODEOWNERS`, `scripts/guard/`,
`.gitleaks.toml` — all owner-maintained in `scripts/guard/guard_paths.sh`).

## 0. Resumed run — what this session did

A first runner produced commits `b5de8e8…8423b2c` and died on a provider HTTP
502 before writing this report. This session **re-derived every claim from the
diff and re-ran the whole verification** instead of trusting the commit bodies.

Result: all six deliverables are present and correct; **no code change was
needed and none was made** — this report is the only addition. Every proof
below was produced in this session on this machine, not inherited. Two
honest gaps are recorded in §5 (the DCO trailer branch, and `shellcheck`).

Judged commit by commit against the package: `b5de8e8` (I-1 checkout patch) ✓,
`fbf94d6` (I-8 gitleaks history) ✓, `8d2258b` (I-9 HACS) ✓, `49d3125` (I-7 zip
builder) ✓, `36fd2c2` (zip tests) ✓, `7441ad5` (I-10 governance patches) ✓,
`8423b2c` (README + development.md + CHANGELOG) ✓. Scope: the diff touches no
HA matrix row, no hassfest content, no root `README.md`, no `uv.lock` — the
package's out-of-scope list holds. (`main` gained one docs commit, `bc98264`,
after the branch point; the branch does not conflict with it.)

## 1. What the branch contains

```
b5de8e8 ci: owner patch for the side-by-side library checkout (I-1)
fbf94d6 ci: owner patches for a secrets job that really scans history (I-8)
8d2258b ci: owner patch to skip HACS validation with a notice while private (I-9)
49d3125 build(release): build the HACS zip with scripts/build_release_zip.py (I-7)
36fd2c2 test(release): the zip installs where HACS puts it, and loads
7441ad5 ci: owner patches for the gates the guards claimed (I-10)
8423b2c docs: apply order, owner setup and the new CI layout (WP-F.2)
```

### Owner patches (`docs/provenance/owner-patches/`, one line each)

| Patch | Protected file | One line |
|---|---|---|
| `F.2-ci-checkout.patch` | `ci.yaml` | Every `uv` job checks out `ha-loxone-miniserver/` and `aioloxone/` side by side, runs with `working-directory: ha-loxone-miniserver`, authenticates the library with `secrets.AIOLOXONE_READ_TOKEN \|\| github.token`, explains a failed library checkout with a `::error::`, points `setup-uv` and the `coverage.json`/`provenance/` artefact paths at the new directory, renames `AILOXONE_*` → `AIOLOXONE_*` (I-1). |
| `F.2-gitleaks-allowlist.patch` | `.gitleaks.toml` | Lets exactly two prose strings (`jdev/sys/getcertificate`, `RSA-PKCS1v1.5-encrypt`) through `generic-api-key` so the honest history scan is not red on day one. |
| `F.2-secrets-history.patch` | `ci.yaml` + `.pre-commit-config.yaml` | Adds the manual-stage `gitleaks-history` hook (`gitleaks git`, whole history, v8.28.0 equal to the hook `rev`) and makes the `secrets` job run it with `--hook-stage manual --all-files` (I-8). |
| `F.2-hacs-private.patch` | `ci.yaml` | The `hacs` job reads `gh api repos/$GITHUB_REPOSITORY --jq .private`, prints `::notice::HACS validation skipped: repository is private` and skips the action while private (I-9). |
| `F.2-release-zip.patch` | `release.yml` | Replaces the inline builder (and the separate tag check) with `python scripts/build_release_zip.py loxone_miniserver.zip --check-version "${GITHUB_REF#refs/tags/v}"` (I-7). |
| `F.2-codeowners.patch` | new `.github/CODEOWNERS` | `* @alxzndr`, matching `manifest.json` `codeowners` (I-10). |
| `F.2-dco.patch` | new `.github/workflows/dco.yml` | `pull_request`-only DCO gate: fails a commit whose `Signed-off-by:` names neither the author's name nor e-mail; no third-party actions; pushes to `main` out of scope (I-10). |
| `F.2-guard-gates-comment.patch` | `scripts/guard/_lib.sh` | The comment states which gates bind today (prek, CI) and why branch protection does not (I-10). |

Repo code (not protected, changed directly): `scripts/build_release_zip.py`,
`tests/test_release_zip.py`, `docs/provenance/owner-patches/README-F.2.md`,
`docs/decisions/F.2-branch-protection.md`, `docs/development.md`, `CHANGELOG.md`.

## 2. Owner setup (secrets, topics, order)

1. **Secret `AIOLOXONE_READ_TOKEN`** on `smarthomelabs/ha-loxone-miniserver`: a
   read-only credential for the private `smarthomelabs/aioloxone` (a
   fine-grained PAT limited to that repository, *Contents: Read-only*, is
   enough). Never a committed token, never a token in a file — the workflow
   reads it from the GitHub **secret store** only, and an unset secret falls
   back to `github.token`, so the day the library goes public the secret is
   simply deleted. A read-only deploy key (`ssh-key`) would work too; the token
   was picked so no SSH plumbing enters the workflow.
2. **Repository topics before going public** (Settings → About), e.g.
   `home-assistant`, `hacs`, `loxone`, `homeassistant-integration` — HACS
   validates `repositoryTopics` immediately after the private check passes.
3. **Apply order.** `F.2-ci-checkout.patch` **first** (WP-F.3's HA-matrix patch
   is generated on top of it). Then `F.2-gitleaks-allowlist.patch` before or
   with `F.2-secrets-history.patch` (without the allowlist the history scan is
   red on two documentation lines). Then the rest. The HACS and governance
   patches are independent. Verified: all eight apply on clean `main` both
   individually and in exactly this order, end to end (§3).
4. **Bumping gitleaks**: the `rev` of the `gitleaks` hook and the
   `additional_dependencies` of `gitleaks-history` move together (both v8.28.0).
5. **Cross-repository**: `scripts/guard/_lib.sh` is byte-identical in
   `aioloxone`; apply the guard comment change there too, or regenerate one
   copy from the other (F-QUEUE keeps the guard scripts identical).

## 3. Verification (every command re-run in this session)

| Command | Result |
|---|---|
| `uv sync --frozen` | pass (162 packages, already current) |
| `uv run pytest -q` | **83 passed, 24 skipped**; coverage 100 % (33 stmts) |
| `uv run pytest tests/test_release_zip.py -q` | 5 passed |
| `uv run ruff check .` / `uv run ruff format --check .` | pass / 20 files already formatted |
| `uv run mypy` | pass, no issues in 20 source files |
| `uv run prek run --all-files` | **16/16 hooks pass**, tree clean afterwards |
| `for p in …/F.2-*.patch; do git apply --check "$p"; done` (worktree) | 8/8 ok |
| same, in a **scratch clone of `main` (`bc98264`)** | 8/8 ok |
| sequential `git apply` of all eight, §2 order (scratch clone) | 8/8 applied, no conflict; resulting YAML/TOML parses |
| patch files after the rewriting hooks (`trailing-whitespace`, `end-of-file-fixer`) | hooks report **no change** → delivered bytes are already post-hook, so `git apply --check` holds identically before and after (see §4.3) |
| `PYTHONPATH=~/github/aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q` | **83 passed, 24 skipped** on HA **2026.11.0b0** (phcc 0.13.375, locally patched venv) |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` floor is 2026.11.0, D2) |
| `uvx --from actionlint-py actionlint` (v1.7.12) on the fully patched scratch repo | **clean, exit 0** (ci.yaml, release.yml, dco.yml) |
| pinned venv / lock | HA 2026.10.4, phcc 0.13.375 (no phcc release supports 2026.11 yet — WP-F.3's lane) |

Structure check on the patched `ci.yaml` (parsed, not eyeballed): the six jobs
that run `uv` (`lint`, `typing`, `test`, `agent-files`, `secrets`,
`provenance`) each hold two checkouts (`ha-loxone-miniserver`, `aioloxone`),
`defaults.run.working-directory: ha-loxone-miniserver` and the library
credential; `translations`, `hassfest`, `hacs`, `manifest` keep **one** default
checkout and never see the library — exactly as the package requires. The only
workspace-relative action inputs are the two artefact paths, both prefixed
`ha-loxone-miniserver/`; every `run:` step path (`requirements/`, `scripts/`,
`coverage.json`, `provenance/`, `../aioloxone`) is project-relative and correct
under the working directory.

`actionlint` note: `shellcheck` is not installed on this machine, so
actionlint's embedded-shell pass did not run (it reports nothing when the
shell auditor is missing). The DCO step's shell was exercised directly instead
(§4.4).

### Post-hook patch check, in detail

The two rewriting hooks were pointed at the eight patch files: both report
*Passed* without modifying them, so the files as committed are byte-identical
to their post-hook form and the apply-checks above are the "after the prek
rewriting hooks" case as well. That is not a vacuous pass: the same two hooks
were run against a deliberately dirtied copy of `F.2-codeowners.patch` (a
trailing-space line, no final newline) and both **Failed** and rewrote it, so
they do process `.patch` files here.

## 4. Proofs (all produced in this session; every defect restored after)

### 4.1 Release zip — the non-vacuity proof (I-7)

`scripts/build_release_zip.py` was reverted to the old layout
(`path.relative_to("custom_components")`, the defect from I-7) and
`tests/test_release_zip.py` re-run:

```
FAILED tests/test_release_zip.py::test_zip_roots_the_integration_for_hacs
FAILED tests/test_release_zip.py::test_zip_ships_no_caches
FAILED tests/test_release_zip.py::test_check_version_rejects_a_mismatched_tag
FAILED tests/test_release_zip.py::test_extracted_copy_loads_as_a_custom_integration
4 failed, 1 passed
```

`git checkout -- scripts/build_release_zip.py` → **5 passed**. Tree clean.

The HACS premise was checked against upstream today, not assumed
[O, hacs/integration `main`]: `custom_components/hacs/repositories/base.py`
`async_download_zip_file` does `zip_file.extractall(self.content.path.local)`
and `repositories/integration.py` `localpath` returns
`{config_path}/custom_components/{domain}` — so entries must sit at the archive
root, which is what `test_zip_roots_the_integration_for_hacs` and
`test_extracted_copy_loads_as_a_custom_integration` encode. (The finding text
cites `repositories/base.py`; upstream has since moved the file under
`custom_components/hacs/`. Same function, path drift only — noted for the
owner, the patches were not regenerated for a comment.)

The loader test needed no fallback: on the real `hass` fixture the extracted
copy is the integration HA resolves — `async_get_integration` succeeds and
`integration.file_path` is the extracted directory. Nothing is mocked; the HACS
layout goes on `sys.path`, the `custom_components.*` import caches and the
loader's custom-component cache are dropped and restored, the same switch
phcc's own fixture uses.

### 4.2 Gitleaks over history — both runs (I-8), scratch clones only

Exact command from the patch, run with the repository's own `.gitleaks.toml`
against the prek-installed gitleaks v8.28.0 (`language: golang`, module
`github.com/zricethezav/gitleaks/v8@v8.28.0` — it resolves, so the pin and the
Go module path in the patch are right). No repository history was ever
rewritten; both clones live under the approved temp directory and were
discarded.

| Clone | Command | Result (redacted) |
|---|---|---|
| clean clone of `main` (`bc98264`), **with** allowlist + history patch | `prek run gitleaks-history --hook-stage manual --all-files` | `113 commits scanned` · `no leaks found` · **exit 0** |
| same, **without** the allowlist | `gitleaks git --config .gitleaks.toml --redact` | `113 commits scanned` · `leaks found: 2` · exit 1 |
| scratch clone with a **committed fake token** — the OLD command | `prek run gitleaks --all-files` | `Detect hardcoded secrets ... Passed` · **exit 0** ← I-8 reproduced: a GitHub PAT sits in history and the "history" job is green |
| same clone — the NEW command | `prek run gitleaks-history --hook-stage manual --all-files` | `114 commits scanned` · `leaks found: 1` · **exit 1** (hook: `Failed`, exit code 1) |

The planted secret is fake and never left the scratch clone. Worth recording
for the next person who "proves" this: a `ghp_` string of 32 characters after
the prefix is **not** detected — the rule wants 36 — so a first attempt with a
too-short placeholder passes for the wrong reason. Verify the shape with
`gitleaks dir` before trusting a red run.

The allowlist is minimal, proved incrementally rather than asserted: with the
existing placeholder regexes replaced by a never-matching placeholder the scan
reports 2, adding `jdev/sys/getcertificate` drops it to 1, adding
`RSA-PKCS1v1.5-encrypt` drops it to 0 and exit 0. Exactly those two strings,
nothing broader.

The hook is not vacuous in either direction: the run output carries the commit
count (`113`/`114 commits scanned`), and `--all-files` is load-bearing —
without it prek reports "no files to check" on the clean CI checkout and skips,
the same trap the patch removes.

### 4.3 Patch files survive the rewriting hooks

See §3: hooks report no change; hooks proven to act on `.patch` files via a
deliberately dirtied copy.

### 4.4 DCO workflow — the branch that could be executed

The delivered step was extracted from the patched `dco.yml` (parsed out of the
YAML, so it is the delivered text) and run in a synthetic scratch repo over
`base..HEAD` with two unsigned commits:

```
::error::<sha> has no Signed-off-by trailer (author: … <…@example.com>)
::error::<sha> has no Signed-off-by trailer (author: … <…@example.com>)
exit 1
```

Empty range (`base == HEAD`) → exit 0. So the gate reports every offending
commit and fails the job.

## 5. Gaps, deviations and notes

* **`Signed-off-by` matching branch is untested by execution — deliberately.**
  Exercising the "trailer names neither author" path needs a commit carrying
  that trailer; `scripts/guard/guard_bash.sh` denies an agent adding one (rule
  11), and rephrasing the command to slip past that pattern would be working
  around a guard. The branch is reviewed statically (case-insensitive `case`
  under `shopt -s nocasematch` against `%an`/`%ae`, loop fed by process
  substitution so `fail` survives the pipeline) and it is validated by the
  first real pull request — which is also the only place a
  `pull_request`-triggered workflow can really run.
* **One patch beyond the package's numbered list**: `F.2-gitleaks-allowlist.patch`.
  Without it the fix for I-8 turns CI red on two documentation lines
  (proved: 2 findings, `generic-api-key`, commit `a82e92a`), and a gate that is
  red on false positives on day one gets ignored. `.gitleaks.toml` is
  owner-maintained, so it had to be a patch. Eight patches, not seven.
* **`gitleaks/gitleaks-action` not used** — it needs a licence key for
  organisation accounts (package constraint). Option (c) from the package was
  taken: a `repo: local` manual-stage hook, so CI and a developer's machine run
  the identical command.
* **Nothing here contacts hardware or a live HA**, and no protocol claim is
  made; the only external facts used are HACS's own install code (§4.1) and the
  GitHub API quote in `docs/decisions/F.2-branch-protection.md` [O: HTTP 403
  "Upgrade to GitHub Pro or make this repository public to enable this
  feature." for both `/branches/main/protection` and `/rulesets`, recorded by
  the review on 2026-11-02; not re-queried in this session].
* **No new `LIVE-CHECKS.md` entry**: WP-F.2 adds no hardware assumption. It
  changes CI, a zip builder and governance docs only.
* **Commit hygiene**: no commit carries an AI attribution trailer or a
  `Signed-off-by` — checked with git's own trailer parser per commit for
  `Signed-off-by`, `Co-Authored-By`, `Assisted-by` and `Generated-with` (all
  empty), not by a substring grep, which is why the caveat further down is not
  a finding. The author of every commit is the repository owner.
* **Merge readiness against a moving `main`.** `main` advanced twice during
  this run (the night log `bc98264`, then the WP-F.4 merge chain up to
  `1a02973`). Neither touched a protected file, so every patch was re-checked
  against the current tip: all eight apply individually and sequentially on
  `1a02973` as well. `git merge-tree --write-tree main wp/F.2-…` merges clean
  (no conflicted path) — the `CHANGELOG.md` `## Unreleased` hunks of WP-F.2 and
  WP-F.4 do not overlap. Re-verify if further packages land before the merge.
* **Commit-message grep caveat for the review.** The template's mechanical
  check (`git log main..HEAD --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'`) prints two lines here — both are
  **prose** inside commit bodies that *describe* the DCO gate (`7441ad5`: what
  `F.2-dco.patch` enforces; this report's own commit: why the trailer branch
  could not be executed). `git log --format='%(trailers:key=…)'` and `git show -s` report no
  `Signed-off-by`, `Co-Authored-By`, `Assisted-by` or `Generated-with` trailer on
  any of the eight commits, and no commit's last paragraph is trailer-shaped.
  Nothing was rewritten to hide that: the messages stay accurate as written.
* **`gh api` was used read-only** (by the review that produced the findings);
  this session made no write call, pushed nothing, tagged nothing, opened
  nothing.
* `hacs.json` declares `filename: loxone_miniserver.zip`, which is the
  script's default output name; `release.yml` passes the path explicitly
  anyway. The tag check the release patch folds into `--check-version` is
  still mirrored independently by the `manifest` job's "Version matches tag"
  step on tag pushes (verified in `ci.yaml`), so a mismatched tag is caught in
  two places.

## 6. Notes for dependants

* **WP-F.3** builds its `ci.yaml` matrix patch on top of
  `F.2-ci-checkout.patch` — regenerate it after that patch is applied, never
  against pristine `main`, or the hunks overlap the six checkout jobs.
* **WP-F.5** owns root `README.md` text; WP-F.2 deliberately left it alone and
  put the user-visible CI/release statements in `docs/development.md` and
  `docs/provenance/owner-patches/README-F.2.md`.
* **WP-F.5's guard patch** must stay byte-identical with `aioloxone`; the
  `_lib.sh` hunk in `F.2-guard-gates-comment.patch` touches only the header
  comment (lines 10-17), so a later regeneration from `aioloxone` WP-F.2's
  result supersedes it cleanly — take that file, do not hand-merge (F-QUEUE).
* **B.3** can only go green in CI once `F.2-ci-checkout.patch` is applied and
  `AIOLOXONE_READ_TOKEN` exists (I-1 was blocking-for-B.3 for exactly that
  reason).
* `scripts/build_release_zip.py` is repo code, not a protected path; extend it
  (e.g. an SBOM or a `LICENSE`-only subset) rather than re-inlining Python in
  `release.yml`. `tests/test_release_zip.py` pins the HACS layout contract.
