# REVIEW-G.4: WP-G.4 reviewed and merged — both chains replayed in scratch, 19 authorship adjudicated

Reviewer: @reviewer, 2026-11-04. Branch `wp/G.4-guards-and-agent-files-in-step`
at `4567154` (6 commits off `main` at `67863a5`; `git merge-base main 4567154`
→ `67863a5`, verified). `main` had moved to `e1dc77b` (docs night log only,
touching one file the branch does not) at review time; the test merge ran
against `e1dc77b`. Merged as `75cbdd4`. Everything below was re-measured in
throw-away trees; nothing was applied to the shared checkouts or the library,
nothing was pushed or tagged.

## Verdict: MERGED — `75cbdd4` (merge of `4567154` into `e1dc77b`, `--no-ff`)

## 1. Dropped-deliverables / duplicate check

`git diff --name-only $(git merge-base main 4567154)...4567154 | grep -E
'07i|08i|18i|05-guard|06-guard|15-guard|16-protected|parity'` → **empty**.
The branch touches 18 files: the 11 skill files, `CHANGELOG.md`,
`tests/meta/test_agent_files.py`, `docs/rework/reports/WP-G.4.md`, and four
new provenance files — `G.4-guard-push-global-options.patch`,
`aioloxone/19-guard-push-global-options.patch`,
`aioloxone/19-guard-push-cases.patch`, `README-G.4.md`. Zero duplicates of
library-G.5-owned artifacts (`05`/`06`/`07i`/`08i`/`15`/`16`/`18i`,
CODEOWNERS, `parity.sh`+hook, `test_guard_parity.py`, clean-room read denies).
Report §0/§0.1 state each dropped deliverable, its owner and the
verification, and state the apply-order dependency explicitly ("no guard
change is live in either repository today…"). Confirmed against library
main: `scripts/guard/parity.sh` and `PARITY.sha256` exist **only inside**
patch `18` (`git ls-tree main scripts/guard/` lists neither).

## 2. Patch 19 authorship — adjudicated for WP-G.4

* The package prompt assigns it, verbatim. Header row (table row 1):
  *"`ha-loxone-miniserver` (writes library-ready patch files here; the owner
  applies them in `aioloxone`)"*; queue line (Depends on): *"The library-ready
  push patch this package writes is numbered `19`"*.
* Library main has no 19 in any form: `git ls-tree -r main
  docs/provenance/owner-patches/` → `01`–`18` + README + case scripts, no
  `19-*`. The library G.5 merge `262d35b` carries exactly four files
  (CHANGELOG, patch `18`, README, `WP-G.5.md`) and its diff has **zero**
  push-rule lines (re-ran the report's grep: 0). Library main tip is
  `a3771f9` (owner patch `09` applied to the library itself) — `262d35b`
  is an ancestor.
* Delivered as files in the integration repo only. The two 19s' **diff bodies
  are byte-identical** to the integration mirror from the first `diff --git`
  (`cmp` clean); only the commit-message headers differ, per repository, by
  design — the report's identity table is accurate.
* Apply proofs re-run in a scratch archive of library main
  (`git archive main | tar -x`), never in the library checkout:
  `05 06 07 08 15 16 18` + `19` + `19-cases` clean, and
  `05 06 07 08 15 16 17 18` + `19` + `19-cases` clean. Post-19 the library's
  own `guard-push-cases.sh` → "all push guard cases behave",
  `protected-files-cases.sh` → "all protected-file guard cases behave",
  `parity.sh` → 11 files matching; with `17` in the chain parity is red on
  exactly `_policy.py` and `guard_paths.sh` — the documented, priced G5-1
  17-window state, unchanged by this branch. Reverse `git apply -R --check`
  clean for 19 and for the mirror on the applied trees.
* Non-vacuity re-run (one claimed proof): integration chain, **before** the
  mirror, `guard-push-cases.sh` fails exactly the five I-15 spellings
  (`--no-pager push`, `-P push`, `--git-dir=.git --no-replace-objects push`,
  `-C . tag v1`, `--no-pager tag v1`) — same five as the report's transcript;
  **after** the mirror: "all push guard cases behave", tag listing still
  allowed.
* Nothing in the library was written, branched or applied by this package;
  this review also wrote nothing there (all library reads via
  `--git-dir`/archives).

## 3. Full owner-patch apply order — replayed end to end in scratch

Scratch clone of **current** main (`e1dc77b`), the README-G.4 list, 24
sequential `git apply --check` + `git apply`, **24/24 clean**:

1. `F.2-ci-checkout` → `F.3-ci-matrix` → `G.3-ci-beta-row` →
   `F.2-gitleaks-allowlist` → `F.2-secrets-history` →
   `G.3-gitleaks-history-floor` → `F.2-hacs-private` → `F.2-release-zip` →
   `F.2-codeowners` → `F.2-dco` → `F.2-guard-gates-comment` → `G.2-agents-md`
   → `G.2-prek-uv-sources` (README-F.3 §4 / G.3 / G.2 order)
2. `G.12-takeover-migration-skill`, `G.12-ha-integration-dev-skill`,
   `G.12-live-checks-integration-entries`
3. guard chain `05` `06` `07i` `08i` `15` `16` `18i` — **from branch
   `wp/G.5-cross-repo-guard-parity` (`92ea77d`) of this repository, which is
   NOT merged into main**: the owner must take them from that branch (or
   merge it first); they are not on main.
4. last: `G.4-guard-push-global-options.patch`.

Post-chain here: case script green, `parity.sh` 11/11, path guard denies
`uv.lock`/`AGENTS.md`/`.github/...`/guard files, allows `entry.py`. Post-19
in both repositories, `cmp` of all twelve `scripts/guard/` files is clean
(same 12 rows as report §4). Library side: `05 06 07 08 15 16 18` (+ `17`
optional, window state above) then `19` + `19-cases`. **Apply 19 and the G.4
mirror in the same owner session** — one `PARITY.sha256`, `guard-parity`
fails either repository alone. YAML/JSON of the chained tree parses
(`check yaml`/`json`/`toml` pass in prek runs over patched content via the
hook battery; case scripts exercise the JSON configs).

## 4. Findings

1. **[carry, owner] Stray `scripts/guard/PARITY.sha256` in the library shared
   checkout** — re-confirmed read-only (`git status --porcelain` →
   `?? scripts/guard/PARITY.sha256`). It makes library patch `18` fail with
   "already exists in working directory". Remove or explain it before the
   apply session. The report flags it and its origin is honestly left to the
   owner.
2. **[carry, owner] Guard-chain location caveat** — `05`/`06`/`07i`/`08i`/
   `15`/`16`/`18i` live on the **unmerged** branch `92ea77d`; README-G.4 says
   so, but an owner following only the block's bare `git apply 05-...` lines
   could miss it. Consider merging the G.5 branch first, or prefixing the
   block with the branch name in a later docs pass.
3. **[carry, owner] 07i read-deny gap (J-5 half)** — no `Bash(git log -p:*)`
   / `Bash(git blame:*)` deny and `opencode.json` keeps `"git log*": "allow"`;
   `07i` carries the path denies. Owner decides before B.3; correctly flagged,
   not worked around.
4. **[info] Gitleaks (J-15)** — no change made, per the prompt; the two
   options in README-G.4 are accurate (conflict both directions verified
   earlier by WP-G.4; the file is untouched on this branch).
5. **[info] Prompt hygiene** — `WP-G.4:167-177` still spells bare `uv run`;
   README-G.4 documents the `--frozen` requirement. WP-G.2's next prompt
   sweep should fix it (already noted there, no action in this merge).
6. Nothing else: no protected file touched in-tree (`git log -p` per file
   empty for `AGENTS.md`, `.pre-commit-config.yaml`, `uv.lock`,
   `pyproject.toml`, `.github/`); in-tree `scripts/guard/` byte-identical to
   library main and byte-identical to integration main (branch changes zero
   guard files); the new test creates no git repo (no scratch-repo GIT-scrub
   needed — pure file reads); trailers absent; no secrets in the diff (the
   only hash/IP-shaped hits are protocol-doc prose and the broadcast
   constant).

## 5. Battery on the branch tip (fresh checkout)

* `uv sync --frozen` + `uv run --frozen pytest -q` → **134 passed, 25
  skipped** — exact match (sibling `../aioloxone` placed per recipe; note uv
  needs the sibling as its lock's distribution source).
* `uv run --frozen prek run --all-files` → all hooks Passed (yaml/json/toml,
  gitleaks, ruff, ruff format, mypy --strict, protected files, agent files,
  meta test, fast pytest).
* `ruff check` / `ruff format --check` / `mypy` / `sync-agent-files.py
  --check` → clean.
* Skills parity test re-proved non-vacuous here: flipped byte in a scratch
  sibling copy → `review/SKILL.md differs from aioloxone (sha256 7446… vs
  2b83…)` fail; sibling without `.agents/skills` → 5 skipped with the path in
  the reason; sibling restored → 30 passed.
* Merge tree: main's extra commit touches only
  `docs/rework/reports/NIGHT-ha-loxone-miniserver-2026-11-03.md` — no overlap
  with the branch's 18 files; merge clean under `ort`.

MERGED
