# WP-F.2: CI that runs, a release zip HACS can install, gates that exist

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/F.2-ci-release-governance` off `main` |
| Depends on | – |
| Runs in parallel with | WP-F.1, WP-F.4, WP-F.5. WP-F.3 builds its `ci.yaml` patch on top of this package's patch |
| Size | M (≈ 1 day) |
| Must merge before WP-B.3 | **yes** (I-1: without it no CI job that needs the library ever runs) |
| Owner | none (the owner applies the patches this package writes) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.2 -b wp/F.2-ci-release-governance main
cd ~/github/wt/ha-loxone-miniserver-F.2
```

Read first: `AGENTS.md`, `docs/development.md` ("CI matrix", "aioloxone in CI"),
`docs/provenance/README.md`, `docs/provenance/owner-patches/` (the existing
patch format), `.github/workflows/ci.yaml`, `.github/workflows/release.yml`,
`.pre-commit-config.yaml`, `scripts/guard/_lib.sh`, `scripts/guard/guard_paths.sh`.

**Every file under `.github/workflows/`, `.pre-commit-config.yaml` and
`.github/CODEOWNERS` is protected.** You do not edit them. You write each change
as a `git diff` patch under `docs/provenance/owner-patches/` that applies with
`git apply --check` on `main`, plus a short `README` paragraph per patch in
`docs/provenance/owner-patches/README-F.2.md` saying what it does and what the
owner must set up (secrets, topics). Non-protected files (scripts, tests, docs)
you change directly.

## Goal

The CI on `main` turns green for the right reasons. Every job runs what it
claims to run, the release asset installs where HACS puts it, and the gates the
guard scripts call "binding" exist.

## Findings

- **I-1** (blocking-for-B.3). `ci.yaml:41-46, 65-70, 93-98, 208-213, 238-243, 290-295`
  check the library out to `path: ../aioloxone`. Run `41356865129` (and scheduled
  `41445356815`): lint, typing, test min/latest/beta, agent-files, secrets and
  provenance all fail with
  `Repository path '/home/runner/work/ha-loxone-miniserver/aioloxone' is not under '/home/runner/work/ha-loxone-miniserver/ha-loxone-miniserver'`.
  `smarthomelabs/aioloxone` is `PRIVATE`; the default `GITHUB_TOKEN` cannot read it.
  The env var is misspelt `AILOXONE_*`.
- **I-7** (major). `release.yml:36-46` writes zip entries
  `path.relative_to("custom_components")` → `loxone_miniserver/manifest.json`.
  HACS extracts the asset with `zipfile.extractall(<config>/custom_components/<domain>)`
  (`hacs/integration` `repositories/base.py` `async_download_zip_file`,
  `repositories/integration.py` `localpath`), giving
  `custom_components/loxone_miniserver/loxone_miniserver/manifest.json`: the integration is not found.
- **I-8** (major). `ci.yaml:232-249` "gitleaks over the whole history" runs
  `prek run gitleaks --all-files`. The hook entry is
  `gitleaks git --pre-commit --redact --staged --verbose`, so with nothing staged it
  checks nothing. Reproduced: a planted `ghp_…` token, unstaged → `Passed`; staged → `leaks found: 1`.
- **I-9** (major). `ci.yaml:192-199`: `smarthomelabs/ha-loxone-miniserver is private,
  the HACS action can only validate public repositories.` After going public the
  `topics` check fails next (`repositoryTopics: null`; HACS `validate/topics.py`).
- **I-10** (major). `scripts/guard/_lib.sh:10-11` names "branch protection,
  CODEOWNERS and the DCO check" as the binding gates. There is no `CODEOWNERS`
  and no DCO workflow, and branch protection/rulesets return HTTP 403 ("Upgrade to
  GitHub Pro or make this repository public").

## Deliverables

1. `docs/provenance/owner-patches/F.2-ci-checkout.patch` (`ci.yaml`), for every job that
   runs `uv`:
   - `actions/checkout` of this repository with `path: ha-loxone-miniserver`; of
     the library with `repository: ${{ env.AIOLOXONE_REPO }}`, `ref: ${{ env.AIOLOXONE_REF }}`,
     `path: aioloxone`, and a read-only credential (`ssh-key: ${{ secrets.AIOLOXONE_DEPLOY_KEY }}`
     or `token: ${{ secrets.AIOLOXONE_READ_TOKEN }}`; pick one and document it). An
     empty secret must fall back to `github.token`, so the job keeps working once the
     library is public. Add a first step that prints a `::error::` naming the missing
     secret when the library checkout fails, instead of the bare checkout error.
   - `defaults.run.working-directory: ha-loxone-miniserver` per job; `setup-uv`
     pointed at it; artifact paths (`coverage.json`, `provenance/`) adjusted.
   - Rename `AILOXONE_*` → `AIOLOXONE_*`.
   - Jobs that do not need the library (`hassfest`, `hacs`, `translations`,
     `manifest`) keep their single checkout.
2. `docs/provenance/owner-patches/F.2-secrets-history.patch`: the `secrets` job scans
   history for real. Use `gitleaks git` (history mode) with `.gitleaks.toml` through
   one of: (a) a pinned release binary verified by SHA-256; (b) the pinned container
   image `zricethezav/gitleaks:v8.28.0` (mind git's `safe.directory` inside the
   container); (c) a `repo: local` prek hook `gitleaks-history`, `stages: [manual]`,
   then `prek run gitleaks-history --hook-stage manual`. This option also touches
   `.pre-commit-config.yaml`, so it is a second hunk in the same patch. Do not use
   `gitleaks/gitleaks-action` (it needs a licence key for organisation accounts).
   Keep the pin equal to `.pre-commit-config.yaml`.
3. `docs/provenance/owner-patches/F.2-hacs-private.patch`: the `hacs` job's first step
   reads `gh api repos/$GITHUB_REPOSITORY --jq .private` (with `GH_TOKEN: ${{ github.token }}`).
   When the repository is private it prints `::notice::HACS validation skipped: repository is private`
   and skips the action; otherwise it runs `hacs/action`. In `README-F.2.md`, the
   owner checklist line: add repository topics (e.g. `home-assistant`, `hacs`,
   `loxone`, `homeassistant-integration`) before going public.
4. `scripts/build_release_zip.py` (new, not protected): builds `loxone_miniserver.zip`
   with entries **relative to `custom_components/loxone_miniserver/`** (so
   `manifest.json` at the zip root), skips caches, writes deterministically (sorted
   entries, fixed timestamps), and takes an output path. `--check-version <tag>` asserts
   the tag equals the manifest `version`. Then
   `docs/provenance/owner-patches/F.2-release-zip.patch` makes `release.yml` call it
   instead of the inline Python.
5. `tests/test_release_zip.py`: builds the zip into `tmp_path`, extracts it the way
   HACS does (`extractall(tmp/custom_components/loxone_miniserver)`), and asserts
   `tmp/custom_components/loxone_miniserver/manifest.json` exists and that no
   `loxone_miniserver/loxone_miniserver` path exists. Also: no `__pycache__` entries;
   the tag check rejects `v0.1.1` against manifest `0.1.0`. On the real `hass` fixture,
   load the extracted copy as a custom integration (`hass.config.config_dir` pointed at
   `tmp`, then `homeassistant.loader.async_get_integration(hass, DOMAIN)` succeeds and
   returns the extracted path). If phcc's loader fixtures make that impractical, say why
   in the report and keep the file-level assertions.
6. Governance owner patches: `F.2-codeowners.patch` (new `.github/CODEOWNERS`,
   `* @alxzndr`, matching `manifest.json` `codeowners`) and `F.2-dco.patch` (a
   workflow that fails a pull request whose commits lack a `Signed-off-by:` matching
   the author; push to `main` is out of its scope). New
   `docs/decisions/F.2-branch-protection.md`: branch protection and rulesets are
   unavailable while the repository is private on the free plan (HTTP 403, quoted).
   The owner chooses: go public, upgrade, or accept local-only gates until then.
   Patch `scripts/guard/_lib.sh:10-11` (guard dir, protected) so the comment states
   what is in force today.

## Tests and non-vacuity

- `tests/test_release_zip.py`: prove non-vacuous by building with the old
  `relative_to("custom_components")` layout (a defect patch to
  `scripts/build_release_zip.py`). The HACS-extract assertion must fail. Record it in the commit body.
- The gitleaks change: in a scratch clone under `/tmp` (never this repository's
  history), commit a planted fake token and run the exact command from the patch.
  It must report the leak and exit non-zero. On a clean clone of `main` it must
  pass with the repository's `.gitleaks.toml`. Paste both summaries (redacted) into
  the report.
- The checkout patch: `git apply --check` on `main`, then `actionlint` (if
  installed; `uvx actionlint-py` or the binary) on the patched copy in a scratch
  directory. The real run happens when the owner applies the patch; you never push.

## Out of scope

Any change to the HA version matrix rows (`min`/`latest`/`beta` logic, WP-F.3);
hassfest content fixes (WP-F.1); README text (WP-F.5); making repositories public;
creating secrets.

## Rules

- Protected files only as patches under `docs/provenance/owner-patches/`; never
  `ALLOW_PROTECTED_EDIT`, never `--no-verify`.
- Do not push, tag, publish or open anything on GitHub. Read-only `gh api` GETs
  are fine; no write calls. Never contact a Miniserver or a live Home Assistant;
  never use `mcp__loxone__*`.
- No real secrets anywhere: the planted token is fake and lives only in a scratch clone.
- Small conventional commits (`ci: …` for patch files, `build(release): …`,
  `test(release): …`). No AI attribution trailers, no agent `Signed-off-by`.
  Never push.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen prek run --all-files
for p in docs/provenance/owner-patches/F.2-*.patch; do git apply --check "$p" && echo "ok $p"; done
# HA matrix: lock (2026.10.4) above; the prebuilt 2026.11.0b0 runner `pytest-ha2026.11b`
# from docs/development.md "Local Home Assistant venvs":
PYTHONPATH=<aioloxone src>:. <runner dir>/pytest-ha2026.11b -q
# 2026.9 runner: "skipped: below floor".
```

## Report

README §4.8, plus: the list of patch files with one line each, the secrets and
topics the owner must add, the gitleaks proof (both runs), the release-zip proof,
the actionlint output, and the order in which the owner should apply the patches
(the checkout patch first; WP-F.3's matrix patch is generated on top of it).
