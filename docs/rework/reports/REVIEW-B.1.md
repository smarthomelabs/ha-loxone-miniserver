# REVIEW-B.1 — WP-B.1 repository bootstrap

Branch `wp/B.1-repo-bootstrap` (12 commits on `a82e92a`) reviewed against
`docs/rework/prompts/WP-B.1-repo-bootstrap.md`, not against the run report.
Merged as **`077ee9b`** (`--no-ff` into `main`, no conflicts) in
`~/github/wt/ha-loxone-miniserver-main`; this file is committed on `main`
right after it. The shared checkout stays on
`wp/B.1-repo-bootstrap` at `420ef13` with the owner's uncommitted files
untouched; nothing was pushed, no `mcp__loxone__*` call, no live hardware.

Read: `AGENTS.md`, skill `review` (`SKILL.md`, `reference/checklist.md`),
`docs/rework/prompts/WP-B.1-repo-bootstrap.md`,
`docs/rework/prompts/README.md` §2/§4/§5, `docs/rework/queue/QUEUE.md` and
`REVIEW-template.md`, the package docs (`00-rework-proposal.md` §8,
`research/07-platinum-gap-audit.md` §3/§4), the runner's
`docs/rework/reports/WP-B.1.md`, and the full `main...HEAD` diff
(207 files, 6524 insertions).

## Verdict

`MERGED 077ee9b`. Nothing red: no secret, no attribution trailer, no scope
violation, no unverified protocol claim. The findings below are follow-ups
(none blocks wave 2), ranked; per `queue/REVIEW-template.md` I fixed nothing
myself beyond this file.

## Verification re-run in the merged result

| Command | Result |
|---|---|
| `uv sync --locked` | **fails, not caused by this branch** — see finding 5; `uv lock` differs by exactly one line (`jsonschema`, from `aioloxone`'s own dev group as WP-A.2 left it in `~/github/aioloxone`) |
| `uv sync --frozen` (committed lock) | pass, 175 packages |
| `uv run pytest -q` | 36 passed, coverage 100 % (33 statements, 4 modules skipped as complete) |
| `uv run prek run --all-files` | 15/16 hooks pass; `trailing-whitespace` fails only on `docs/rework/prompts/WP-A.1-repo-bootstrap.md` and `WP-B.15-button.md` — both untouched by this branch and already trailing-whitespace-dirty on `main` (finding 7) |
| `uv run python scripts/build_strings.py --check` | "generated translations and icons are up to date" |
| `uv run ruff check .` / `ruff format --check .` | pass, 11 files |
| `uv run mypy` | success, 11 files |
| hassfest / HACS action | not run here (no Docker); CI-only, as the runner reported |
| `uv run python scripts/make_placeholder_brand.py` | regenerates all four PNGs byte-identical to the committed ones (art is generated, not pasted) |

In the review worktree the same set passed the same way (`36 passed`,
`mypy` clean, `ruff` clean). `pytest-ha2026.9`, the 2026.8 venv and Docker
hassfest skipped exactly as the runner reported (below the D2 floor / no
Docker).

## Non-vacuity proofs re-run (both reproduce as claimed)

1. `tests/test_bootstrap.py::test_brand_png_sizes` — baseline pass; a
   resampled 255×255 `brand/icon.png` →
   `FAILED ... assert (255, 255) == (256, 256)`; restored.
2. Duplicate translation key — wrote `config.abort.not_implemented.reason`
   a second time into `strings/en/entry.json` →
   `python scripts/build_strings.py --check` exit **2** with
   `error: config.abort.not_implemented.reason is defined in two fragments
   (second: entry.json)` and
   `tests/test_bootstrap.py::test_generated_files_are_current` failed;
   restored. (`git status` clean after each restore.)

The third claimed proof (hand-edited `translations/en.json` → `--check`
exit 1) is covered by `tests/test_build_strings.py::test_check_detects_drift`,
which passes, and by the same bootstrap test.

## Deliverables against the package

Met: manifest (all required keys, `dhcp 504F94*`, exact `aioloxone==0.0.1`,
no `dependencies`, no `quality_scale`), skeleton `__init__.py` / `const.py` /
`config_flow.py` (`VERSION 1`, `MINOR_VERSION 1`, abort `not_implemented`) +
translated `exceptions.py`, `hacs.json` (4 keys, no `country`), brand PNGs
(verified myself: 256², 512², 320×160, 640×320, RGBA, transparent, slate
only — no green), fragment build with duplicate-key refusal and `--check`,
`pyproject.toml` + `uv.lock`, `tests/conftest.py`, `tests/test_bootstrap.py`,
`tests/test_build_strings.py`, CI (lint/typing/test `min|latest|beta`/
translations/hassfest/hacs without `ignore`/coverage artifact/manifest pin)
and `release.yml` (tag == manifest version, zip at zip root), README with the
proposal §8 disclaimer verbatim, LICENSE/NOTICE/SECURITY/CONTRIBUTING/
CHANGELOG `## Unreleased`, `LIVE-CHECKS.md` (fork `#1-#7`, `#13`, `#14`,
`#16-#19`, `#21-#34` + the 2026-09 resolved sections, protocol entries left
to the library, `LC-B.1-1` open), `docs/integration.md` in the template's
section order, `docs/development.md`, `docs/brand.md`, the three ADRs,
`.gitignore`, agent files (already seeded on `main`, symlink intact —
`check-symlinks` passes).

Not met / diverging: findings 1-4 and 6 below.

Out-of-scope lines checked: the three `scripts/guard/*.sh` edits and the
`tests/meta/test_agent_files.py` reformat (both justified — see deviations),
the `.pyc` removal (finding 4), nothing else outside the package. No entity,
no connection, no config flow, no `quality_scale.yaml`: out-of-scope items
stay untouched.

## Disclosed deviations, judged

- **Seeded `.github/workflows/ci.yaml` edited instead of a new `ci.yml`** —
  accepted, and the better call. The seeded file already implements the
  package's job set; adding `ci.yml` would have run two workflows with
  duplicated jobs. The edit is minimal and needed: the five jobs that run
  `uv sync` now check `<org>/aioloxone` out to `../aioloxone` (uv's
  `[tool.uv.sources]` path — without it CI cannot resolve `aioloxone` at
  all), and the "min matches `hacs.json`" step warns instead of failing
  while phcc cannot install the 2026.11 floor, with a named
  remove-at-switch-over branch (`ci.yaml:126-132`, `docs/development.md:94-97`).
  Two notes for the owner: `.github/workflows/` is owner-maintained
  (`scripts/guard/guard_paths.sh:53`, advisory only — the binding
  `protected-files` hook does not list it), and an out-of-workspace checkout
  `path: ../aioloxone` cannot be verified without a runner; the fallback is
  already documented in `docs/development.md:119-121`.
- **`5120e78` commits the owner's pending guard edits** — accepted with a
  note. Without them the bootstrap cannot create `LICENSE`/`NOTICE` at all
  (`check_protected.sh` refused the add), and the three hunks are
  byte-identical to what the owner committed on `main` in `bcc39ae`
  (`9df9a2c`, `30d4ed0`, `3d76eb0`), so the merge produced no conflict and no
  behavioural drift. Committing another party's working-tree edits is
  normally a process smell (the change reads as the agent's); moot now, since
  both sides are identical.
- Other report §5 deviations (D2/D3/D9/D10 defaults, `requires-python
  >=3.14.2`, phcc 0.13.375 → HA 2026.10.4 with the floor exercised on the
  patched venv, gate inline until B.2): each is disclosed in the report, an
  ADR and the commit body, and matches the package's "defaults if unanswered"
  instruction. `<org>` remains in the 8 places the report lists (verified:
  `ci.yaml:30`, README ×2, SECURITY ×2, `manifest.json` documentation +
  issue_tracker, `pyproject.toml` comment, `docs/development.md`).

## Findings (follow-ups, ranked)

1. `[PROBLEM]` **`docs/integration.md:47-66`** — the "Supported
   functionality" table names the wrong owner WP for 19 of 20 platforms: it
   runs one WP behind (`| light | TODO (WP-B.5) |` … `| weather | TODO
   (WP-B.22) |`); per `prompts/README.md` §1 and `queue/QUEUE.md` it is
   light **B.6**, scene B.7, cover B.8, climate B.9, fan B.10, sensor B.11
   (+B.12 energy), binary_sensor B.13, switch B.14, button B.15, event B.16,
   select B.17, number B.18, text B.19, alarm_control_panel B.20,
   media_player B.21, camera and image B.22, weather B.23, lock and valve
   B.24 (only `valve` is right by accident). The package requires each
   section to name the WP that fills it. Fix: rewrite those rows from the
   index; `LIVE-CHECKS.md`'s "Owned by" pointers already use the correct
   numbers and can be copied.
2. `[SUGGESTION]` **`scripts/build_strings.py:33-66`, `strings/<lang>/`,
   `icons/`** — the package's area list (package line 126) has 33 areas and
   includes `dynamic` (WP-B.25); only 32 exist, so
   `strings/{en,de,nl,cs}/dynamic.json` and `icons/dynamic.json` are missing.
   Fix: add `dynamic` to `AREAS` and the five `{}` fragments (generated files
   do not change, so no `--check` churn).
3. `[SUGGESTION]` **`docs/development.md:10`** (and commit `eb01b42`'s body)
   claim a `build_strings` prek hook; `.pre-commit-config.yaml` has none —
   the package lists `build_strings --check` among the hooks, but that file is
   owner-seeded and owner-only per `guard_paths.sh:52`. Enforcement is real
   anyway (`.pre-commit-config.yaml:65-67` runs the fast pytest subset, which
   includes `tests/test_bootstrap.py:106`, and CI's lint job runs
   `prek --all-files`). Fix: owner adds the local hook (preferred, it is what
   the package asked for) or the doc line drops the word `build_strings`.
4. `[SUGGESTION]` **`scripts/__pycache__/sync-agent-files.cpython-314.pyc`
   still tracked** although `50199a7` set out to "drop committed bytecode
   cache" and `.gitignore` now ignores `__pycache__/`; it shows up as modified
   after every `pytest tests/meta` / `prek run` (seen twice during this
   review), which is the exact cross-WP churn that commit's body objects to.
   Fix: `git rm --cached scripts/__pycache__/sync-agent-files.cpython-314.pyc`.
5. `[SUGGESTION]` **`uv.lock` freshness vs the path source** — `uv` records
   the *dev* group of the `../aioloxone` path dependency, so while
   `~/github/aioloxone` carries WP-A.2's `jsonschema[format]` the committed
   lock is stale and `uv sync --locked` fails in every worktree (proof: a
   re-lock differs by that single line). Same for CI: `UV_FROZEN=1`
   (`ci.yaml:22`) plus `AILOXONE_REF: main` (`ci.yaml:31`) turns the
   integration's CI red the day WP-A.2 merges. Not a defect of this branch.
   Fix: add the failure mode to `docs/development.md` "aioloxone in CI" and
   re-run `uv lock` in the PR that takes the library change (or pin
   `AILOXONE_REF` to a tag now that `0.0.1` exists).
6. `[NIT]` **`docs/development.md:101-103`** describes the `beta` row as
   running on "weekly schedule or manual dispatch"; `ci.yaml:86-90` runs it on
   every push/PR as well (`continue-on-error`). Make the text match the file.
7. `[NIT][PRE-EXISTING]` `uv run prek run --all-files` is red on `main`
   independently of this package: `docs/rework/prompts/WP-A.1-repo-bootstrap.md`
   and `WP-B.15-button.md` carry trailing whitespace (`main` blobs, untouched
   here; the owner has both modified locally). Until that lands, AGENTS rule
   12's "prek green" cannot be literally true for any branch.
8. `[NIT]` `brand/logo.png` and `logo@2x.png` keep ~7 % horizontal
   transparent padding (alpha bbox `8..296` of 320 px) while `docs/brand.md`
   states "trimmed with no padding"; moot once D10 replaces the placeholder.

## Secrets, trailers, evidence

- `git log main..HEAD --format=%B | grep -iE
  'co-authored-by|assisted-by|signed-off-by'` prints one prose line only
  (`5120e78`: "Signed-off-by stays banned, disclosure moves to the PR
  text"); no trailer of any kind in any of the 12 commits, author and
  committer are the owner.
- Secret scan over every added line (MAC/IP/password/token/hash/serial/
  `lastcode`/`lasttag`/visu): only the public OUI `504F94*`, `127.0.0.1` and
  `"test-password-placeholder"` in `tests/conftest.py:33`; `LIVE-CHECKS.md`
  ported entries are redacted (firmware and issue numbers only). gitleaks
  passes.
- Protocol claims: `50:4F:94` [O, R4 §2.2], Gen 1 `EEE000*` [I] kept as a
  comment behind `LC-B.1-1` (`docs/decisions/B.1-dhcp-matchers.md`),
  `quality_scale` omission [O, R7 §1], brand sizes [D, R7 §4] — each checked
  against the research file it cites. Nothing new is asserted about hardware
  behaviour in this package.
- Decisions used: D2 → floor 2026.11.0 (ADR + CI warn), D3 → `<org>`
  placeholder, D9 → SemVer 0.1.0 with the tag check, D10 → generated
  placeholder art. All four stay open for the owner, as the report states.
