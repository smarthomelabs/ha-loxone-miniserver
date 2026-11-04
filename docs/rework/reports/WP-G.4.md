# WP-G.4 report: the push/tag hole closed over one parser in both repositories, vendored skills that match their source, the gitleaks question

Branch `wp/G.4-guards-and-agent-files-in-step` off `main` at `67863a5`
(the branch name follows the dispatch instruction; the prompt's own recipe
line still names `wp/G.4-guards-in-step`). Worktrees under the approved
temp dir (`$T/opencode/G.4/{ha-loxone-miniserver,aioloxone}`) because the
sandbox denies a command cwd under `~/github/wt`. No protected file was
modified in-tree: every `scripts/guard/` and agent-config change ships only
as an owner patch under `docs/provenance/owner-patches/`; the library was
read through `git show main:<path>` and archives in scratch — nothing was
applied, edited, committed or branched there. Nothing was pushed, tagged or
opened.

## 0. Dropped deliverables — what library WP-G.5 was verified to own

Per the consolidation note (prompt §"Scope after consolidation") these ran
under WP-G.5 and were dropped here. Each drop was verified, not assumed:

| dropped | owned by | verification |
|---|---|---|
| **2. guard sync (J-9)**, `G.4-guard-sync.patch` | library G.5's integration-side set `05`/`06`/`07i`/`08i`/`15`/`16`/`18i` | present on branch `wp/G.5-cross-repo-guard-parity` (tip `92ea77d`) **of this repository — that branch is NOT merged into main**; the 23-patch chain (F.2/F.3/G.3/G.2/G.12 list + guard chain) was replayed end-to-end in a throw-away clone: 23/23 `git apply` clean, `parity.sh` 11/11, `diff -rq` of the two chained `scripts/guard/` empty |
| **3. CODEOWNERS** | `08i` appends to `F.2-codeowners.patch`'s file instead of creating one | `08i` applied after `F.2-codeowners` in the same battery (no "already exists"), one `CODEOWNERS` in the result |
| **4 (guard half), `tests/meta/test_guard_parity.py`** | `scripts/guard/parity.sh` + `PARITY.sha256` + the `guard-parity` prek hook, carried by library patch `18` and integration `18i` | verified on library main: `git show main:docs/provenance/owner-patches/18-lib-guard-gates-comment.patch` holds those files; **flagged, not worked around:** `scripts/guard/parity.sh` is *not in the library main tree* — G.5's contract is delivered-not-applied (the directory is owner-only), so parity is enforced only once the owner applies 18/18i. Same for the hook in `.pre-commit-config.yaml`. The manifest, not a meta-test, is the drift check |
| **6. clean-room read denies (J-5)** | `07i` | the fully chained tree carries `Read(./legacy/**)`, `Read(**/legacy/**)`, `Read(~/github/PyLoxone/**)`, `Read(~/github/wt/**PyLoxone*)`, `Read(~/github/aioloxone/src/**`, `dist/**`, `.wt/main/**`, `~/github/wt/aioloxone/**` and the read-tool hook wiring. **Gap flagged** (§6) |

The dispatch asked to verify a "library patch 19" existed before mirroring.
It does not — correctly so: the queue line for G.4 says *"the library-ready
push patch this package writes is numbered `19`"*; library main carries
`01`–`18` (checked: `git ls-tree main docs/provenance/owner-patches/`), and
G.5's scope was guard parity, not the push rule. Patch `19` is therefore
**delivered here as a library-ready patch file** (`docs/provenance/
owner-patches/aioloxone/19-*.patch`), exactly as the package header
intends ("writes library-ready patch files here; the owner applies them in
aioloxone"). No deliverable was silently dropped on that point.

What stays, delivered: deliverable 1 (J-8, below), deliverable 5 + the
skills half of 4 (J-10), deliverable 7 (J-15, README-G.4.md, no change
pending the owner's choice).

### 0.1 Orchestrator cross-check (same day, after the first report commit)

The orchestrator verified library G.5 independently and asked for a scope
audit against two facts. Re-measured with its own commands:

* `git show 262d35b --stat` → exactly the four files the orchestrator
  names; the merge diff holds **zero** push/tag-rule lines
  (`grep -icE 'publish|global.option|no-pager|-P '` over the merge diff → 0).
  The gates comment, `parity.sh`, `PARITY.sha256` and the `guard-parity`
  hook exist only **inside** owner patch `18` — delivered, not applied.
* `git ls-tree --name-only main docs/provenance/owner-patches/` → `01`–`18`
  plus README and the three case scripts; **no `19-*` file exists in the
  library**, in any form. Deliverable 1's library half was therefore never
  a library-G.5 artifact to mirror: the package header ("writes
  library-ready patch files here; the owner applies them in `aioloxone`")
  and the queue line ("the library-ready push patch **this package writes**
  is numbered `19`") assign its authoring to WP-G.4, and that is how it is
  delivered — `docs/provenance/owner-patches/aioloxone/19-*.patch`, files
  for the owner to apply in the library, nothing written or branched in
  `~/github/aioloxone` by this package (`git -C ~/github/aioloxone
  branch --list '*G.4*'` shows only pre-existing branches of other slugs —
  `wp/G.4-gate-hardening`, `review/G.4-findings{,-b}` — none created here).
* G.5's own report confirms the state both ways: *"Nothing under
  `scripts/guard/`, `.pre-commit-config.yaml` or the agent configs differs
  from `main` on either branch"*. **Apply-order dependency, explicitly:
  no guard change is live in either repository today. The guards only
  become what this report tests when the owner applies, in order — library:
  `05 06 07 08 15 16 18` then `19` + `19-cases`; integration: the
  README-G.4.md list, then `05 06 07i 08i 15 16 18i` (from the **unmerged**
  branch `wp/G.5-cross-repo-guard-parity`), then
  `G.4-guard-push-global-options.patch` — with `19` and its mirror in the
  same owner session (one `PARITY.sha256`).**

Two observations from the shared checkouts, reported and not touched (this
package writes to neither):

* the library shared checkout carries an **untracked
  `scripts/guard/PARITY.sha256`** — not created by this package (no command
  here wrote to `~/github/aioloxone`; all library reads were `git show` /
  archives / temp-dir scratch copies). Its origin belongs to the owner or
  an earlier runner; it should be removed or explained before applying
  patch `18`, which creates that file (`already exists in working
  directory`).
* this repository's shared checkout and the library's are otherwise clean.

## 1. What changed on this branch

| File | Change |
|---|---|
| `docs/provenance/owner-patches/G.4-guard-push-global-options.patch` (new) | the integration mirror: `publish` mode in `_policy.py`, one-parser push/tag denial, fail-closed `_git_globals`, `_lib.sh` mode list, regenerated `PARITY.sha256`. Lands last, after `18i`. |
| `docs/provenance/owner-patches/aioloxone/19-guard-push-global-options.patch` (new) | the library twin — **diff bodies byte-identical** to the mirror (verified: `patch-19-body` vs mirror, equal from the first `diff --git`), applies after the library's `05 06 07 08 15 16 18` and also after `... 16 17 18`. |
| `docs/provenance/owner-patches/aioloxone/19-guard-push-cases.patch` (new) | the eight I-15 cases (five deny, three allow) into the library's own `guard-push-cases.sh`, plus the `PUSH_ALLOWED` probe note. |
| `docs/provenance/owner-patches/README-G.4.md` (new) | the one documented order across both repositories, the 19/mirror pairing rule, the 07i verification + gap, the J-15 options. |
| `.agents/skills/**` (11 files) | re-vendored verbatim from library main (J-10). |
| `tests/meta/test_agent_files.py` | `test_vendored_skills_match_the_library`: every file of every vendored skill byte-identical to the `../aioloxone` sibling, sha256 prefixes printed on mismatch, skip-with-reason without a sibling. |
| `CHANGELOG.md` | one `## Unreleased → Added` entry. |

### Commits (`git log --oneline main..HEAD`, before this report)

    cbc295a docs(changelog): WP-G.4 - one parser for push and tag, re-vendored skills, gitleaks decision
    4319934 docs(provenance): WP-G.4 owner patches - the push/tag rule over one parser, in both repositories
    f257720 test(meta): vendored skills must equal the library checkout byte for byte
    90347c2 docs(skills): re-vendor the five shared skills from aioloxone main

No AI attribution trailers, no agent `Signed-off-by`
(`git log main..HEAD --format=%B | grep -icE 'co-authored-by|assisted-by|signed-off-by'` → 0).

## 2. J-8: the design

The old rules were two regexes in `guard_bash.sh`: the push rule enumerated
`-C`, `-c`, `--git-dir`, `--work-tree`; the tag rule required `tag` right
after `git`. `_policy.py` already had the right machinery — `git_command()`
recognises a full path, `command `, `env `, a VAR=value prefix, and skips
globals via `_git_globals` — but only the path rules asked it. Now:

* **new `publish` mode** in `_policy.py`: per segment, ask `git_command`;
  deny any `push` subcommand; deny `tag` unless it only lists (`git tag`,
  `-l`, `--list`, `-n[<n>]`, patterns after the flag — exactly the old
  allow-regex's semantics, now per-segment, so `git tag -l ; git tag v1`
  can no longer hide the creation in the second segment).
* **`_git_globals` fails closed**: an option-shaped word it does not know
  is an option, not a subcommand (this alone closed
  `git --no-replace-objects push`, whose fake subcommand used to be
  `--no-replace-objects`). Known flags extended (`--no-replace-objects`,
  pathspec flags, `--end-of-options`, `--html/man/info-path`, `--env-option`/`-E`).
* **`git_command` recognises escaped `git`**: `\git push` tokenises to the
  word `\git` (shlex keeps `\\git` as `\git`), the first publish parser let
  it pass, `lstrip("\\")` on the program name closes it — the case script
  caught this in the first battery (recorded honestly: v1 of the patch
  failed `\\git push`, v2 passes).
* `guard_bash.sh` calls `guard_policy publish` where the two regexes were;
  the WP-R §7.2 "exactly one push" alternative is documented as living in
  the mode if ever shipped.
* **`PARITY.sha256` moves with the change** (it pins `guard_bash.sh`,
  `_policy.py`, `_lib.sh`), identically in both repositories — the 19 and
  its mirror must land in the same owner session or `guard-parity` fails
  in the other one. The documented **17 window** (R.3, library-only) keeps
  parity red on its own two files — that is REVIEW-G.5's priced G5-1 owner
  decision, unchanged here; 19 stacks inside that tree (measured).

## 3. Case battery (transcripts)

Integration chain (23 patches) in a throw-away clone, **before** the mirror:

```console
$ bash docs/provenance/owner-patches/guard-push-cases.sh
FAIL  want deny  got allow git --no-pager push origin main
FAIL  want deny  got allow git -P push
FAIL  want deny  got allow git --git-dir=.git --no-replace-objects push
FAIL  want deny  got allow git -C . tag v1
FAIL  want deny  got allow git --no-pager tag v1
5 push guard case(s) wrong
```

**after** the mirror (same tree), the library chain `05 06 07 08 15 16 18`
+ 19 + 19-cases, and the 17-window tree `05 06 07 08 15 16 17 18` + 19 +
19-cases — all three:

```console
all push guard case(s) behave → "all push guard cases behave"
```

`guard-push-cases.sh` on **unpatched main prints the same 5** (that is
where the five were recorded since WP-F.5), and the library's own script —
extended by 19-cases — prints all behave on the chained library tree.
`protected-files-cases.sh` (library tree, post-19): `all protected-file
guard cases behave`. `guard-clean-room-cases.sh`, same scratch repo at the
chained commit vs post-19: **250 rows, identical verdicts** (a normalized
diff is empty); the 8 rows that fail there fail identically both ways and
are synthetic-environment noise (the scratch repo cannot reproduce the lane
and reference setup the library README measured on a real worktree) — the
patch moves no row.

Path guard post-chain (payload fed on stdin, scratch git repo):
`uv.lock` DENY, `AGENTS.md` DENY, `.github/workflows/ci.yaml` DENY,
`scripts/guard/guard_bash.sh` DENY,
`custom_components/loxone_miniserver/entry.py` ALLOW.

## 4. Byte-identity across the two repositories (post-19 both sides)

```console
$ cd <integration scratch>/scripts/guard && for f in *; do cmp "$f" <library scratch>/scripts/guard/$f && echo "same $f"; done
same  _lib.sh
same  _policy.py
same  check_commit_msg.sh
same  check_protected.sh
same  deny_loxone_writes.sh
same  fmt_changed.sh
same  gate_stop.sh
same  guard_bash.sh
same  guard_paths.sh
same  parity.sh
same  protected-paths.txt
same  PARITY.sha256
```

`guard-parity: 11 files match PARITY.sha256` in both trees. The committed
patch files carry the hook-processed bytes (prek strips blank context
lines); their forward AND reverse re-application was re-verified from
scratch after the commit — same trees, hash for hash.

## 5. J-10: the eleven files

`loxone-protocol/SKILL.md`, `reference/{controls,framing-and-codes,transport-and-auth,verification-debt}.md`,
`live-check/SKILL.md`, `reference/worked-examples.md`, `release/SKILL.md`,
`review/SKILL.md`, `reference/checklist.md`, `untrusted-input/SKILL.md`.
Copied with `git -C ~/github/aioloxone show main:<path>`; a byte scan of
all five skills' full file sets against library main finds no difference on
the branch. `sync-agent-files.py --check` clean (no derived drift).
Non-vacuous: one flipped byte in the sibling →
`AssertionError: review/SKILL.md differs from aioloxone (sha256 7446… vs 7fe5…)`;
sibling removed → `5 skipped` with the reason.

## 6. Owner decisions raised

1. **J-15 `.gitleaks.toml`** — two options in README-G.4.md (shared file
   with a re-cut integration allowlist, or per-repository with a retitled
   copy). Nothing changed. Measured: the two pending allowlist patches
   conflict both directions (12b rejected after F.2 at `:36`, F.2 rejected
   after 12b at `:35`); the file is byte-identical in both repositories
   (sha256 `842aaa11…`).
2. **The 07i gap (J-5 half)** — `07i` carries the path read-denies but no
   `Bash(git log -p:*)`/`Bash(git blame:*)` deny, and this repository's
   `opencode.json` keeps `"git log*": "allow"`. If the B/C clean-room gate
   is meant to include history reads, extend `07i` before B.3 (or rely on
   the path guards). Flagged, not worked around.
3. **Apply pairing** — 19 (library) and `G.4-guard-push-global-options`
   (here) in the same owner session (one `PARITY.sha256`), and the G.5
   integration patch set still lives on the **unmerged branch**
   `wp/G.5-cross-repo-guard-parity` (`92ea77d`); README-G.4.md orders
   everything.
4. G5-1's 17-window close (hold 18/18i vs mirror-and-regenerate) stays the
   owner's call; 19 is compatible with either.

## 7. Verification

* `uv sync --frozen` + `uv run --frozen pytest -q` → **134 passed, 25 skipped**
  (meta tests included; the skills test passes against the sibling at
  library `a3771f9`).
* `uv run --frozen ruff check .` / `ruff format --check .` → passed;
  `uv run --frozen mypy` → clean; `uv run --frozen python scripts/sync-agent-files.py --check` → current;
  `uv run --frozen prek run --all-files` → all hooks pass at the branch tip.
* Patch battery (scratch clones only, never in the checkout): 24-patch
  documented order applies clean end to end; `git apply --check` ok for
  19 after the library chain with and without 17; 19-cases after 19; the
  committed (hook-stripped) bytes re-verified forward + reverse.
* Scratch git repositories: `GIT_*` scrubbed (`env -i`),
  `GIT_CONFIG_GLOBAL`/`GIT_CONFIG_SYSTEM` pinned to `/dev/null`, synthetic
  identity — same pattern as `tests/test_gitleaks_history_script.py`.
* `uv.lock` and `pyproject.toml`: `git diff main..HEAD` → empty. (One
  accidental re-lock by a bare `uv run` mid-work was reverted with
  `git checkout -- uv.lock` the moment it appeared; nothing entered a
  commit.)

## 8. Deviations

* Branch name per dispatch, not per prompt recipe (see header). Base
  `67863a5` (main had moved when this package started).
* Worktree location: approved temp dir (sandbox denies `~/github/wt` cwd).
* `guard-clean-room-cases.sh` "250 green" could not be reproduced on
  library patches in scratch (no lane/reference setup outside a real
  worktree, and applying anything to the library checkout is out of
  scope); the honest evidence is the **before/after identity** of all 250
  verdicts in one scratch repo (§3), which is what J-8 could influence.
* The prompt's verification block (`WP-G.4:167-177`) still spells bare
  `uv run …` — prompt files are not a G.4 deliverable (WP-G.2 owns them);
  every command here ran `--frozen`. Note it for the next prompt sweep.
