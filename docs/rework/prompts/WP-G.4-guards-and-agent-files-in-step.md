# WP-G.4: Guards byte-identical with the library, the push/tag hole closed in both, vendored skills that match their source, the clean-room read denies

| | |
|---|---|
| Repository | `ha-loxone-miniserver` (writes library-ready patch files here; the owner applies them in `aioloxone`) |
| Branch | `wp/G.4-guards-in-step` off `main` |
| Depends on | library WP-G.1, G.2, G.3 merged (their owner patches 15–17 define the library guard): generate every guard patch on top of library `05`–`08` + `15`–`17`. The library-ready push patch this package writes is numbered `19` |
| Runs in parallel with | WP-G.1; patch order before WP-G.3 and WP-G.2 for `.pre-commit-config.yaml` |
| Size | M (≈ 1–1½ days) |
| Must merge before WP-B.3 | **yes** (J-5; J-10 because B.3 reads loxone-protocol first) |
| Owner | none (the owner applies the patches this package writes, in both repositories) |

```
P=~/github/wt/G.4
mkdir -p "$P"
git -C ~/github/ha-loxone-miniserver worktree add "$P/ha-loxone-miniserver" -b wp/G.4-guards-in-step main
git -C ~/github/aioloxone worktree add --detach "$P/aioloxone" main
cd "$P/ha-loxone-miniserver"
uv sync --frozen
```

Read first: `AGENTS.md`; `docs/rework/queue/F-QUEUE.md:23` (guards stay
byte-identical; take the library's file); `docs/provenance/owner-patches/README-F.2.md`
(item 8), `README-F.5.md` §2, `guard-push-cases.sh`; the library's
`docs/provenance/owner-patches/README.md` and patches `02b`, `05`–`08`, its
`guard-push-cases.sh`, `scripts/guard/`, `.agents/skills/`; `tests/meta/test_agent_files.py`.


> **Scope after consolidation (2026-11-03).** The library review produced
> library WP-G.5 (cross-repo guard parity), which owns: the guard-sync patches for
> this repository (`07i`, `08i`, copies of 05/06/15/16), CODEOWNERS appended
> rather than created, the shared `_lib.sh` gates comment (library patch `18`), and
> `scripts/guard/parity.sh` with its prek hook. **Run this package after library
> WP-G.5 is merged** and drop every deliverable it already covers (deliverables 2,
> 3, the guard half of 4, and 6 if `07i` carries the read denies). What stays here:
> deliverable 1 (J-8, the push/tag global-options rule, as library patch `19` plus
> this repository's mirror), deliverable 5 and the skills half of 4 (J-10), and
> deliverable 7 (J-15). Say in the report which deliverables were dropped and why.

## Goal

After the owner applies the documented patches in both repositories, every file
in `scripts/guard/` is byte-identical across the two. The I-15 spellings are
denied in both. The vendored skills equal their library source, and a test says so
forever. The integration's agent configuration carries the clean-room read denies
B.3 is gated on.

## Findings

- **J-8** (major). The library's guard after `05`–`08` still allows
  `git --no-pager push origin main`, `git -P push`,
  `git --git-dir=.git --no-replace-objects push`, `git -C . tag v1` and
  `git --no-pager tag v1`. `_policy.py`'s `_git_globals` serves path rules only;
  the push and tag rules (`guard_bash.sh:30,42`) are the old regexes. The library's
  case script lacks these cases, and README-F.5's regeneration plan rests on the
  opposite assumption.
- **J-9** (major). Apply library `05`, `06`, `07` (restricted to
  `scripts/guard/*`) and `08` (excluding `.github/CODEOWNERS`) to the integration,
  and 10 of 11 guard files are identical. `_lib.sh` differs by the 9 lines of
  `F.2-guard-gates-comment.patch`, which name integration-only paths. As written:
  `07` is rejected (`.claude/settings.json:20`, `opencode.json:4`), and `08` and
  `F.2-codeowners.patch` both create `.github/CODEOWNERS`.
- **J-10** (major). 11 files of the 5 vendored skills differ from library main.
  The library's 2026-11-03 rewrite removed legacy-implementation evidence that the
  integration copies still carry. `test_vendored_skills_declare_their_source`
  checks only the frontmatter.
- **J-5** (blocking-for-B.3). The queue gates B/C dispatch on the clean-room read
  denies in this repository's agent config. No owner patch delivers them, and
  `.claude/settings.json`/`opencode.json` carry none.
- **J-15** (minor). `.gitleaks.toml` is identical in both repositories and titled
  for both. The two pending allowlist patches conflict (`12b` rejected after
  `F.2-gitleaks-allowlist` at `.gitleaks.toml:36`).

## Deliverables

1. **Shared push/tag rule (J-8).** One deny rule that skips any run of git global
   options (`-C <dir>`, `-c <k=v>`, `--git-dir[=]…`, `--work-tree[=]…`,
   `--namespace[=]…`, `--no-pager`, `-P`, `-p`, `--paginate`,
   `--no-replace-objects`, `--literal-pathspecs`, `--bare`, …) before `push` and
   before a tag-creating `tag`, keeping `tag -l/--list/-n` allowed. Preferably
   reuse `_policy.py`'s `_git_globals` so there is one parser. Deliver it twice
   from the same text:
   - `docs/provenance/owner-patches/G.4-guard-push-global-options.patch` for this
     repository, on top of the guard-sync patch below;
   - `docs/provenance/owner-patches/aioloxone/19-guard-push-global-options.patch`,
     ready for `git -C ~/github/aioloxone apply` after its `05`–`08`, plus
     `aioloxone/19-guard-push-cases.patch` adding the 8 I-15 cases (5 deny,
     3 allow) to the library's own `guard-push-cases.sh`.
2. **Guard sync (J-9).** `docs/provenance/owner-patches/G.4-guard-sync.patch`: the diff
   from integration `main` to the library's `scripts/guard/` after `05`–`08`, `15`–`17` and
   `18`, for `scripts/guard/*` only, plus `08`'s `.pre-commit-config.yaml` hunk
   (commit-msg hook) as `G.4-prek-commit-msg.patch`. Generate it on top of
   `F.2-secrets-history.patch` and say so. Retire `F.2-guard-gates-comment.patch`.
   Instead, write one neutral `_lib.sh` comment that is true in both repositories
   ("binding today: prek and CI; CODEOWNERS and a DCO check bind where a
   repository has them; branch protection is unavailable while private") and
   deliver it as library patch `18-lib-guard-gates-comment.patch` (library WP-G.5), already contained in
   the integration's sync patch.
3. **CODEOWNERS.** Keep `F.2-codeowners.patch` (`* @alxzndr`, which matches
   `manifest.json` `codeowners`). Document in `README-G.4.md` that in this
   repository `08`'s `CODEOWNERS` hunk is replaced by it, and why the library's
   placeholder policy does not apply to a file whose handle HA already publishes.
4. **Parity tests.** `tests/meta/test_guard_parity.py`: when `../aioloxone/scripts/guard`
   exists, every file in either `scripts/guard/` is byte-identical in the other
   (sha256 printed on mismatch). Otherwise skip with the reason. CI's `agent-files`
   job has the sibling, so the test runs there. Extend
   `tests/meta/test_agent_files.py` the same way for `VENDORED_SKILLS`: every file
   under `.agents/skills/<skill>/` equals `../aioloxone/.agents/skills/<skill>/`.
5. **Re-vendor (J-10).** Copy the 5 vendored skills' 11 differing files from library
   main verbatim (`git -C ../aioloxone show HEAD:<path>`). Run
   `uv run python scripts/sync-agent-files.py` and commit the regenerated
   outputs.
6. **Clean-room read denies (J-5).**
   `docs/provenance/owner-patches/G.4-agent-config-clean-room-denies.patch` for
   `.claude/settings.json` and `opencode.json`. Copy the read-deny lines of the
   library's `02b-agent-config-clean-room-denies.patch` verbatim (the legacy
   checkout paths, its `legacy/**` path, the `git log -p`/`git blame` denies),
   adapted only for paths that do not exist here. State in the README that it is
   permanent for the B/C phase. Name the queue line it unblocks
   (`NIGHT-integration-2026-11-02.md:79-84`).
7. **`.gitleaks.toml` (J-15).** In `README-G.4.md`, give the owner the two options:
   keep one shared file (then regenerate the integration allowlist in `12b`'s
   `[[allowlists]]` form so both patches compose), or declare it per-repository
   (retitle it). Make no change until the owner chooses.

## Tests and non-vacuity

- On a scratch copy of `main` with the full documented order applied:
  - `bash docs/provenance/owner-patches/guard-push-cases.sh` → "all push guard
    cases behave";
  - before `G.4-guard-push-global-options.patch` → "5 push guard case(s) wrong"
    (record both).
- On a scratch archive of library main (`git -C ~/github/aioloxone archive main | tar -x -C <scratch>`),
  apply `05`–`08`, `15`–`17` and `aioloxone/19`. Its own `guard-push-cases.sh`,
  `guard-clean-room-cases.sh` and `protected-files-cases.sh` all pass, and
  `cmp` of every `scripts/guard/*` against the integration result is clean.
  Paste the `cmp` loop output.
- `test_guard_parity.py` and the skills parity test:
  - change one byte in a scratch copy → fail (record);
  - remove the sibling → skip with the reason.
- The path guard after sync: an `Edit` payload for `uv.lock`,
  `.github/workflows/ci.yaml` and `AGENTS.md` is denied, and one for
  `custom_components/loxone_miniserver/entry.py` is allowed (payload fed on stdin
  as a hook would).

## Out of scope

Editing `scripts/guard/` or agent configuration directly (protected); applying
anything in `~/github/aioloxone` (owner); library `07`'s R.3-window config hunks
for this repository; `.gitleaks.toml` content changes before the owner decides.

## Rules

- Protected files only as owner patches; never `ALLOW_PROTECTED_EDIT`, never
  `--no-verify`.
- Read the library only through `git -C ../aioloxone show HEAD:<path>` or an
  archive in your scratch folder. Never edit, commit, branch or stash there.
- Clean room: never open the legacy checkout or its installed package. Copy deny
  *paths* from the library's patch text, never by browsing what they protect.
- Never push, tag or open anything on GitHub; no Miniserver or live Home Assistant
  contact; no `mcp__loxone__*`.
- Small conventional commits (`build(provenance): …`, `test(meta): …`,
  `docs(skills): …`). No AI attribution trailers, no agent `Signed-off-by`. Never push.

## Verification

```
uv sync --frozen
uv run pytest -q                       # parity tests run (sibling present) and pass on this branch's tree
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run prek run --all-files
uv run python scripts/sync-agent-files.py --check
for p in docs/provenance/owner-patches/G.4-*.patch; do git apply --check "$p" && echo "ok $p"; done   # in the documented order
bash docs/provenance/owner-patches/guard-push-cases.sh   # on the scratch copy with all patches: all behave
git -C ~/github/aioloxone worktree remove "$P/aioloxone"
```

## Report

README §4.8, plus:
- the one documented order across both repositories (integration:
  `F.2-ci-checkout` → `F.3-ci-matrix` → F.2 rest without `guard-gates-comment` →
  `G.4-guard-sync` → `G.4-guard-push-global-options` → `G.4-prek-commit-msg` →
  `G.4-agent-config-clean-room-denies` → then WP-G.3, WP-G.2; library: `05`–`08`, `15`–`17`, `18` (library WP-G.5), `19`);
- the `cmp` table;
- the case-script runs before and after;
- the 11 re-vendored files;
- the owner's `.gitleaks.toml` question.
