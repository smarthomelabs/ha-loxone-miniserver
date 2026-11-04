# REVIEW-G.2 — verification commands, fail-loud library pin (J-3, J-4)

Branch `wp/G.2-verification-and-library-pin` at `ea62b4c`, base `main` at
`b218f02`, 8 commits, 102 files in `git diff b218f02...ea62b4c`. Reviewed
2026-11-04 against the package prompt
(`docs/rework/prompts/WP-G.2-verification-commands-and-library-pin.md`),
the run report (`docs/rework/reports/WP-G.2.md`) and findings J-3, J-4,
J-13. Reviewer: fixer-subagent per `.agents/skills/review/`.

## Verdict: MERGED

Merged `--no-ff` into `main` at `7b23645`; test-merge was conflict-free.

## Scope and protected files

- `git log -p b218f02..ea62b4c -- uv.lock pyproject.toml AGENTS.md
  .pre-commit-config.yaml` → **empty**: protected files untouched in every
  commit, changes only as owner patches. Workflows untouched.
- File scope matches the prompt: `scripts/` (2 scripts + `link-aioloxone.sh`
  message), `tests/` (2 new files), prompts README §4.1/§4.6,
  `docs/development.md`, 39 RUN cards, 49 WP-B/C/F prompts, provenance
  docs, the run report. Zero hits on `WP-A*`/`RUN-A*` (library lane — the
  prompt's "library half is the library's" boundary is honoured).
- `RUN-C.8.md` (legacy repository) untouched, its §4.6 paragraph intact.

## Re-runs (fresh checkout of `ea62b4c`, sibling detached library worktree
at `dce0cd0` == library `main` — the layout this branch prescribes)

| command | result |
|---|---|
| `uv sync --frozen` | succeeds; `git status --short uv.lock pyproject.toml` empty |
| `uv run --frozen pytest -q` | **129 passed, 25 skipped** (as expected) |
| `uv run --frozen prek run --all-files` | **16/16 Passed** |
| new `uv-sources` hook vs the branch's own staged pyproject | `scripts/check_uv_sources.py` exit 0; hook is correctly NOT in the branch's config (it exists only in the owner patch of the protected `.pre-commit-config.yaml`) |
| `ruff check` / `ruff format --check` / `mypy` | pass / 25 files / Success |
| `scripts/check-aioloxone-ref.sh` and `--path ../aioloxone` | both OK at `dce0cd0` |
| `PYTHONPATH=../aioloxone/src:. pytest-ha2026.11b -q` (b0 floor, after `--path` ref-check) | **130 passed, 24 skipped** (as expected) |
| trailers `git log b218f02..ea62b4c --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` | nothing |
| secrets grep over the 102-file diff | only patch names / doc prose; no credentials, serials, MACs, IPs or house names; gitleaks hook green on all files; no new absolute user paths added |

### Non-vacuity, independently reproduced

- `scripts/check-aioloxone-ref.sh` reverted to the pre-`--path` version →
  `tests/test_check_aioloxone_ref.py`: **5 failed**; restored → 5 passed.
- Path comparison neutered in `check_uv_sources.staged_problem` →
  `tests/test_check_uv_sources.py`: **3 failed, 4 passed** (the absolute-path
  rule, the `../wt/aioloxone-main` J-4 case, the staged scratch-repo refusal);
  restored → 7 passed. Matches the report exactly.
- Tests drive scratch git repos under `tmp_path` with `GIT_*` scrubbed and a
  scratch `AIOLOXONE_REPO_DIR` — never the real checkouts (hard-rule-clean).

### The 90-file sweep

Sampled `RUN-B.3`, `RUN-B.24`, `RUN-C.9`, `RUN-C.10`, `WP-B.1`, `WP-B.2`,
`WP-B.3`, `WP-B.30`, `WP-F.6`, prompts README §4.1/§4.6,
`docs/development.md` (Setup, floor runners, switch-over), README §4.6
library half. Confirmed: no line-initial bare `uv run` remains in
`WP-[BCF]*` prompts or `RUN-B*/RUN-C*` cards; the only `uv sync --locked`
left there is `RUN-B.24.md:103` (`--all-extras`, the library-lane block —
the stated exception). Library-side instructions intact: README §4.6
library half still `uv sync --locked --all-extras` + bare `uv run`; WP-A
and RUN-A files not touched at all; RUN-C.10's floor comment correctly
rewritten to `--path ../aioloxone`. Stated exceptions verified: `--no-sync`
hook lines, the phcc switch-over section (`development.md` ~178), the
`RUN-B.24` `AIOLOXONE_EXPECTED_REF` lane note.

## Patch-substitution adjudication

**Authorised.** Package prompt deliverable 5 names it explicitly: "**supersedes**
`F.5-agents-md.patch` … Delete `F.5-agents-md.patch` in the same commit and say
so in `README-F.5.md` and the new `README-G.2.md`" — done in `779e5b5`
with all three pointers updated. `docs/provenance/README.md` F.5 bullet
rewritten; `README-F.5.md` records the retirement and keeps the still-valid
guard-case half.

**Equivalence claim verified independently.** Applied `F.5-agents-md.patch`
(from `main`) and `G.2-agents-md.patch` to pristine copies of `main`'s
`AGENTS.md` and `.github/copilot-instructions.md`: the diff of the two
results contains **only** the eight `--frozen` command-block lines, in both
files — nothing else. The Copilot copy in the patch is the true render:
`scripts/sync-agent-files.py --check` exits 0 on a full scratch clone with
`G.2-agents-md.patch` applied (the agent-files hook's own function agrees).
The deviations (every `uv run` line swept, not just the sync line; rule-12
prose left for the next AGENTS.md round) are declared in the report and the
patch header, and serve the package's stated Goal; accepted.

**`G.12-wp-b1-venv-line.patch`: declared superseded, NOT deleted** — correct
restraint (it is another package's deliverable; only G.12's owner note may
delete it). Verified it now **refuses to apply** to the branch
(`git apply --check` fails: the WP-B.1 floor block it targets was rewritten
to `--path ../aioloxone` + `L=../aioloxone/src`), so the "do not apply"
instruction is enforced by git itself, not just by prose.

## Owner patches — apply check results

- `git apply --check` of both `G.2-*.patch` on **current main** (`7b23645`):
  ok (nothing in `b218f02..7b23645` touched their bases).
- Full sequential owner-patch order per README-G.3 §4 —
  `F.2-ci-checkout`, `F.3-ci-matrix`, `G.3-ci-beta-row`,
  `F.2-gitleaks-allowlist`, `F.2-secrets-history`,
  `G.3-gitleaks-history-floor`, `F.2-hacs-private`, `F.2-release-zip`,
  `F.2-codeowners`, `F.2-dco`, `F.2-guard-gates-comment` — then
  `G.2-prek-uv-sources.patch`: **all apply cleanly** in a scratch clone;
  resulting `.pre-commit-config.yaml` is valid YAML. (Never applied to the
  real repo.)
- The patch file itself survives the `trailing-whitespace` format (blank
  context lines carry no leading space), per README-F.5's lesson.

### Final owner-patch inventory (as of this merge)

Apply (README-G.3 §4 order, unchanged; both G.2 patches are disjoint and fit
anywhere in it — the prek one shown last):

1. `F.2-ci-checkout.patch`
2. `F.3-ci-matrix.patch`
3. `G.3-ci-beta-row.patch`
4. `F.2-gitleaks-allowlist.patch`
5. `F.2-secrets-history.patch`
6. `G.3-gitleaks-history-floor.patch`
7. `F.2-hacs-private.patch`
8. `F.2-release-zip.patch`
9. `F.2-codeowners.patch`
10. `F.2-dco.patch`
11. `F.2-guard-gates-comment.patch`
12. `G.2-agents-md.patch` — replaces `F.5-agents-md.patch` entirely
13. `G.2-prek-uv-sources.patch`
plus the three still-live G.12 patches (`G.12-ha-integration-dev-skill`,
`G.12-takeover-migration-skill`, `G.12-live-checks-integration-entries` —
its README notes apply the live-checks one after G.10 merged, which it has).

**Do NOT apply:**

- `F.5-agents-md.patch` — deleted on main; apply `G.2-agents-md.patch` instead.
- `G.12-wp-b1-venv-line.patch` — superseded by this merge (WP-B.1 floor block
  rewritten); git will now refuse it anyway. Retire with README-G.12 §4.
- `NOTICE-clean-room.patch` (landed amended at `af9192f`) and
  `guard-bash-push-policy.patch` (landed at `0a729d0`) — provenance only;
  this merge marks them landed (J-13).
- `F.3-uv-lock.patch` — gated on the phcc switch-over; until then keep every
  `uv` command `--frozen`.

Owner machine steps (README-G.2.md): repair or delete
`~/github/wt/aioloxone*` links; optionally feed the report's G.4 question
(`uv.lock` / `pyproject.toml` missing from `check_protected.sh`) into WP-G.4.

## Findings (none blocking)

1. [SUGGESTION] `docs/rework/prompts/WP-G.3-ci-beta-row-and-history-floor.md:111-114`
   and `WP-G.4-guards-and-agent-files-in-step.md:169-173` (and `WP-G.1:126-129`)
   still carry bare `uv run` verification blocks. The sweep excluded WP-G.*
   by the package's explicit scope (deliverable 2 lists only WP-B/C/F), and
   `f9b432b`'s rationale calls them "historical records" — true for G.1, but
   G.3/G.4 are pending and their runners follow README §4.6 anyway. Fix:
   sweep or annotate the WP-G.* prompts in the next docs round (G.4's lane
   or a follow-up card).
2. [NIT] `docs/development.md:125` — inline prose still says
   `uv run python scripts/build_strings.py` (the command block at :74 carries
   `--frozen`). Same declared "prose next round" remainder as AGENTS.md rule
   12; fold into that round.
3. [NIT] `scripts/check-aioloxone-ref.sh:37` — `--path ""` falls through to
   the venv mode instead of a usage error (empty `TARGET`). Harmless with the
   documented invocations; guard `[ -n "$TARGET" ]` after the shift if ever
   touched.
4. [NIT][PRE-EXISTING pattern] `docs/provenance/owner-patches/README-G.12.md:88`
   still describes `G.12-wp-b1-venv-line.patch` without a superseded pointer;
   the exclusion lives only in `README-G.2.md` (and git now enforces it).
   Cross-package file — G.12's owner note may add one line at leisure.

Overall assessment: **approve**. Deliverables 1-6 all landed as specified;
deviations declared, measured and honest; J-3/J-4 are closed at the tooling
level and J-13's two doc truths are corrected with verified commit ids
(`af9192f`, `0a729d0`).

MERGED as `main` tip after this report; see `git log --oneline -3 main`.
