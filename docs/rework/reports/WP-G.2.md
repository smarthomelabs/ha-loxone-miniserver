# WP-G.2 run report — verification commands that run, a pin that cannot be stale

Branch `wp/G.2-verification-and-library-pin` off `main` at `b218f02`
(G.13 `6ec1102` and G.14 `a2c34e0` confirmed merged). Seven commits,
101 files, no protected file touched: `pyproject.toml`, `uv.lock`,
`AGENTS.md`, `.pre-commit-config.yaml` and the workflows are untouched in
every commit — the last two change only as owner patches under
`docs/provenance/owner-patches/`.

Layout note: the package's worktree recipe (`P=~/github/wt/G.2`) was
created first and its step 0 run there; the agent sandbox denies command
cwd under `~/github/wt` (`external_directory`), so the branch was then
checked out in the approved scratch directory per the established
fallback, with `../aioloxone` as a sibling detached worktree — the
layout itself is unchanged and is what the docs now prescribe. The
scratch worktrees (this repo's and the library's) still exist; the
`~/github/wt` ones I created were removed.

## Commits and files

```
d3f4cc9 feat(scripts): check-aioloxone-ref.sh --path checks a named checkout
        scripts/check-aioloxone-ref.sh   # --path <dir>: same output and exit codes (match 0, mismatch 1 naming both SHAs, missing/not-a-checkout 2); header usage + floor-run example
        tests/test_check_aioloxone_ref.py  # 5 tests on scratch git repos under tmp_path, GIT_* scrubbed, scratch AIOLOXONE_REPO_DIR
01d8494 feat(scripts): check_uv_sources.py guards the staged aioloxone source path
        scripts/check_uv_sources.py     # staged blob (git show :pyproject.toml): aioloxone path other than ../aioloxone -> exit 1 + restore hint; absent/unrelated -> 0
        tests/test_check_uv_sources.py  # rule on synthetic TOML + wiring in a scratch git repo under tmp_path
19c61b4 docs: one parent directory per package pins the library (J-3, J-4)
        docs/rework/prompts/README.md            # §4.1 rewritten: P=~/github/wt/<WP>, sibling detached library worktree, step 0, teardown, why --frozen
        docs/development.md                      # "Setup" rewritten to the same layout; old ~/github/wt/aioloxone* links retired as an owner step
        39 RUN cards (B.1-B.30, C.1-C.7, C.9, C.10) # setup blocks: link-and-relock recipe gone, per-package layout + step 0 + teardown; C.8 (legacy repo) untouched
        scripts/link-aioloxone.sh               # kept for other layouts; message now says uv sync --frozen and what a retarget really moves
ec1c4fb docs: uv sync --frozen and uv run --frozen on every integration line
        90 files: 30 WP-B + 8 WP-C + 11 WP-F prompts, all 39 integration RUN cards, README §4.6 integration half, docs/development.md; WP-F.6's hygiene sentence
f9b432b docs: ref-check every floor runner (--path, J-4)
        README §4.6 floor block, docs/development.md floor runners, WP-B.1, WP-B.2, RUN-B.24 (library-branch lane via AIOLOXONE_EXPECTED_REF), RUN-C.10 comment
62dec03 docs: what CI runs and which owner patches landed (J-13)
        README §4.6 matrix paragraph (min red by design, latest=lock, beta = >= <floor>b0 per WP-G.3); docs/provenance/README.md NOTICE (landed af9192f) + guard-bash-push-policy (landed 0a729d0) marked landed, kept as provenance
779e5b5 build(provenance): G.2 owner patches; F.5-agents-md retired into G.2
        + G.2-agents-md.patch, G.2-prek-uv-sources.patch, README-G.2.md
        - F.5-agents-md.patch (superseded; README-F.5.md and docs/provenance/README.md updated)
```

No `docs/spec/` change, no code beyond `scripts/` + `tests/`, no
`CHANGELOG.md` entry (nothing user-visible: this is the development
process; the integration has not shipped anything this package touches).

## Measured facts (this worktree, fresh layout, library `main` = `dce0cd0`)

| command | result |
|---|---|
| `uv sync --frozen` (fresh worktree, sibling `../aioloxone`) | succeeds; `git status --short uv.lock pyproject.toml` empty |
| `uv sync --locked` | **fails**: "The lockfile at `uv.lock` needs to be updated" (J-3 reproduced: `+4` library dev groups — hypothesis, mutmut, pytest-benchmark, types-jsonschema) |
| plain `uv sync` | rewrites `uv.lock` (+4 lines), then `git restore uv.lock` |
| plain `uv run <cmd>` | **also rewrites `uv.lock`** (the G.1 hand-off, confirmed) — the reason every `uv run` line in the integration docs carries `--frozen` |
| `uv run --frozen <cmd>`, `uv run --no-sync <cmd>` | leave `uv.lock` untouched |
| `scripts/link-aioloxone.sh /other/checkout` then `uv sync --frozen` | succeeds but **keeps importing the old editable path** — only `uv lock && uv sync` moves the import (and rewrites the protected lock); the script's message now says exactly this |
| `git apply --check` of `NOTICE-clean-room.patch` | fails forward *and* reverse — it landed amended at `af9192f` (J-13) |

## Verification (each run in the worktree, in order)

| command | result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK — venv resolves `../aioloxone` at `dce0cd0` == library `main` |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone` | OK (also exits 2 on missing dir / non-checkout, 1 naming both SHAs behind main — tested) |
| `uv sync --frozen && git status --short uv.lock pyproject.toml` | green, empty |
| `uv run --frozen pytest -q` | **129 passed, 25 skipped**; coverage 100 % (36 stmts, 4 files, all complete — the B.3 skeleton) |
| `uv run --frozen ruff check .` / `ruff format --check .` | pass / 25 files formatted |
| `uv run --frozen mypy` | Success, 25 source files |
| `uv run --frozen prek run --all-files` | all hooks Passed |
| `grep -rn "uv sync --locked" docs/rework/prompts/WP-[BCF].*.md docs/rework/queue/RUN-*.md` | one hit only: `RUN-B.24.md:103` `uv sync --locked --all-extras` — the **library**-half line, the package's stated exception; no line-initial bare `uv run` left in those files |
| `for p in docs/provenance/owner-patches/G.2-*.patch; do git apply --check "$p"; done` | both ok |
| `scripts/check-aioloxone-ref.sh --path ../aioloxone && PYTHONPATH=../aioloxone/src:. ~/Library/Caches/pyloxone/pytest-ha2026.11b -q` | **130 passed, 24 skipped** (HA 2026.11.0b0 floor venv) |
| `git log main..HEAD --format=%B \| grep -iE 'co-authored-by\|assisted-by\|signed-off-by'` | nothing |
| `uv run --frozen python scripts/build_strings.py --check` | pass (untouched area) |

The package's verification block writes bare `uv run ...` — I ran the
`--frozen` forms because the bare forms demonstrably dirty the protected
`uv.lock` (the finding this package fixes); results identical otherwise.
The citation lint is *not* in this package's verification block and I do
not claim coverage from it: like WP-G.13's report says, the tool skips
`docs/rework` (scans `docs/spec` only), so it would be vacuous for most
of this branch's paths. `gitleaks` (prek hook, all files) and the
protected-files hook passed on every commit.

## Non-vacuity proofs

* `tests/test_check_aioloxone_ref.py`: restored `scripts/check-aioloxone-ref.sh`
  to its pre-`--path` version (`git show HEAD~1:...`) → **5 failed**
  (the old script ignores the flag and compares the developer's own venv
  against the scratch `AIOLOXONE_REPO_DIR`); restored the flag → 5 passed.
* `tests/test_check_uv_sources.py`: removed the path comparison in
  `staged_problem` → **3 failed, 4 passed** (the absolute-path rule test,
  the `../wt/aioloxone-main` case — the exact stale link J-4 — and the
  staged scratch-repo refusal); restored → 7 passed.
* Lock sweep: the grep gate above *is* the falsifier for the sed pass —
  it returns the single library-only exception and nothing else.

## Evidence tags

No protocol or hardware claim is made or changed: this package is
development-process documentation and tooling. All behavioural statements
above are **[measured on this tree]** (reproducible commands, table
above) — no [D]/[O]/[R]/[X]/[I] tags needed, no `LIVE-CHECKS.md` entries
added (nothing inferred about a Miniserver).

## Owner patches (apply order, bases)

1. `G.2-agents-md.patch` — base `AGENTS.md` on `main` at `b218f02`;
   carries F.5's three changes **verbatim** (verified: diffing the two
   patches' applied results shows only the `--frozen` command lines as
   extra) + `--frozen` on every command-block line + regenerated Copilot
   copy (`render_copilot_instructions` on the patched scratch copy —
   the agent-files hook's own function; post-apply render == file,
   checked). `git apply --check` ok on `main`.
2. `G.2-prek-uv-sources.patch` — base `.pre-commit-config.yaml` on `main`
   at `b218f02` (**not stacked**: G.3's prek patch and G.4's are not
   applied to `main`); verified to apply both on plain `main` and after
   `F.2-secrets-history.patch` + `G.3-gitleaks-history-floor.patch` in the
   README-F.2/README-G.3 order, and to survive a `trailing-whitespace`
   rewrite of the patch file (blank context lines stripped of the leading
   space, per `README-F.5.md`).
Order between the two and versus other pending patches: free (disjoint).
Commands and notes: `docs/provenance/owner-patches/README-G.2.md`.

## Left for the owner (decisions)

* Apply the two `G.2-*` patches (above); `F.5-agents-md.patch` is deleted
  on this branch — apply `G.2-agents-md.patch` instead.
* **Do not apply `G.12-wp-b1-venv-line.patch`** — superseded by the
  floor-runner commit (it targeted the same WP-B.1 `L=` line, now
  `--path ../aioloxone` + `L=../aioloxone/src`). Retire at leisure —
  not mine to delete.
* Repair or delete `~/github/wt/aioloxone` and `~/github/wt/aioloxone-main`
  on the owner's machine (G-QUEUE owner step 3); nothing uses them now.
* `uv.lock` stays stale until the phcc switch-over (`F.3-uv-lock.patch`);
  everything documented now survives that (`--frozen` stops working as a
  *guard* the moment the lock is fresh, not "frozen" — it simply matches).
* Question: `check_protected.sh` does not list `uv.lock` or
  `pyproject.toml`, and guard files are owned by library WP-G.5 / this
  repo's WP-G.4 (J-3 says "nothing on main stops committing it"). Should
  G.4 add `uv.lock` (and `pyproject.toml`'s `[tool.uv.sources]` line,
  now covered by the hook) to the protected list? That question belongs
  to G.4's lane, raised here for the owner's decision list.
* For WP-B.3 (and every later B/C run): **step 0 is green on the new
  layout** — a fresh `P=~/github/wt/B.3` with a sibling detached library
  worktree passes `uv sync --frozen && scripts/check-aioloxone-ref.sh`
  with zero rewrites (measured with this package's own layout).

## Deviations from the package prompt

1. **`uv run` also carries `--frozen`** (deliverable 2 named only the sync
   lines): bare `uv run` rewrites the protected lock exactly like bare
   `uv sync` (measured; the G.1 hand-off says the docs must say
   `--frozen`). A `--frozen`-swept verification block is the only form
   that actually "runs green without touching a protected file" (Goal).
2. **`link-aioloxone.sh` message**: the package said "make its message
   say `uv sync --frozen`". It says that, *plus* the measured truth that
   after a retarget `uv sync --frozen` silently keeps the old editable
   path — moving the import needs `uv lock && uv sync`, which rewrites
   the protected `uv.lock` too, and neither rewrite may be committed.
   A bare "`uv sync --frozen` afterwards" instruction would have been
   wrong (verified with a second scratch library worktree at `main~25`).
3. **AGENTS.md patch scope**: beyond "uv sync --frozen on the commands
   line", every command-block uv line got `--frozen` (same reason as 1);
   prose in rule 12 is deliberately *not* touched and is called out in
   the patch header as the next round's job.
4. **Floor-runner form in WP-B.1/WP-B.2**: the package's `--path ... &&
   PYTHONPATH=../aioloxone/src:.` one-liner does not fit WP-B.1's three
   runner lines sharing `$L`; there the check is a guard line followed by
   `L=../aioloxone/src` (the stale `~/github/aioloxone/src` is gone
   either way). Everywhere else the one-liner is used verbatim.
5. **`uv run --frozen` in the verification table instead of bare
   `uv run`**: documented above; the bare forms were additionally run
   once each to demonstrate the lock rewrite, then `git restore uv.lock`.
6. **Worktree location** (sandbox `external_directory` under
   `~/github/wt`): scratch directory fallback, branch identical; the
   recipe in the docs is what was *not* changed by this and what B.3
   will paste.

Nothing else was left out of scope that the package assigned: J-13's two
doc truths are done (62dec03), deliverables 1-6 all landed.
