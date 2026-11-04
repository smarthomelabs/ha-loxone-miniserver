# Owner patches from WP-G.4 (the push/tag hole closed over one parser, vendored skills that match their source, the gitleaks question)

Three patch files, **none applied here**: the guard and the case script it
tests live in `scripts/guard/` and the owner-only list. What is on the
branch instead: the eleven re-vendored skill files (J-10) and the byte-for-byte
skills-parity test (`tests/meta/test_agent_files.py`) — ordinary repo content.

Scope note: the consolidation of 2026-11-03 moved the guard sync, CODEOWNERS,
the shared `_lib.sh` gates comment and `scripts/guard/parity.sh` with its
prek hook to library WP-G.5 (its `05`/`06`/`07i`/`08i`/`15`/`16`/`18i`
patches live on branch `wp/G.5-cross-repo-guard-parity` **of this repository,
not yet merged**; the library side landed as patch `18`). WP-G.4 keeps: the
push/tag rule (below), the re-vendor, and the gitleaks decision. See
`docs/rework/reports/WP-G.4.md` for the dropped deliverables and their
verification.

## Apply order

G.4's guard patch goes **last in the integration chain**, after `18i` (it
carries the `PARITY.sha256` that `18i` regenerates, and its context is
18's `_lib.sh`). One sequence that applies end to end — verified in a
throw-away clone of this branch's `main`, never in the checkout (24 `git
apply` runs, all clean):

```bash
# CI and history (README-F.3.md §4 + README-G.3.md + README-G.2.md order):
git apply docs/provenance/owner-patches/F.2-ci-checkout.patch
git apply docs/provenance/owner-patches/F.3-ci-matrix.patch
git apply docs/provenance/owner-patches/G.3-ci-beta-row.patch
git apply docs/provenance/owner-patches/F.2-gitleaks-allowlist.patch
git apply docs/provenance/owner-patches/F.2-secrets-history.patch
git apply docs/provenance/owner-patches/G.3-gitleaks-history-floor.patch
git apply docs/provenance/owner-patches/F.2-hacs-private.patch
git apply docs/provenance/owner-patches/F.2-release-zip.patch
git apply docs/provenance/owner-patches/F.2-codeowners.patch
git apply docs/provenance/owner-patches/F.2-dco.patch
git apply docs/provenance/owner-patches/F.2-guard-gates-comment.patch
git apply docs/provenance/owner-patches/G.2-agents-md.patch
git apply docs/provenance/owner-patches/G.2-prek-uv-sources.patch
# skills (README-G.12.md; G.12-wp-b1-venv-line retired):
git apply docs/provenance/owner-patches/G.12-takeover-migration-skill.patch
git apply docs/provenance/owner-patches/G.12-ha-integration-dev-skill.patch
git apply docs/provenance/owner-patches/G.12-live-checks-integration-entries.patch
# guard chain (README-G.5.md, carried by branch wp/G.5-cross-repo-guard-parity):
git apply 05-guard-root-and-segments.patch
git apply 06-guard-clean-room-derived-code.patch
git apply 07i-agent-config-read-denies.patch
git apply 08i-protected-files.patch
git apply 15-guard-clean-room-reads-v2.patch
git apply 16-protected-writes-v2.patch
git apply 18i-guard-parity.patch
# WP-G.4 (this README), last:
git apply docs/provenance/owner-patches/G.4-guard-push-global-options.patch
```

In `aioloxone`, the same guard lands as
`aioloxone/19-guard-push-global-options.patch` after its documented
`05 06 07 08 15 16 18` (measured clean there and after `... 16 17 18`
too), plus `aioloxone/19-guard-push-cases.patch` extending the library's
own case script. **Apply the 19 and the G.4 mirror in the same owner
session in both repositories**: they carry the same regenerated
`PARITY.sha256`, and the `guard-parity` hook (18/18i) fails either
repository alone. The documented 17 window (`05 … 17 18`) stays parity-red
on `_policy.py` and `guard_paths.sh` — that is REVIEW-G.5's priced G5-1
owner decision, unchanged by WP-G.4; 19 stacks inside it.

`12`/`12b` (library) and `F.2-gitleaks-allowlist` (here) touch
`.gitleaks.toml` — see the decision below before applying either allowlist.
WP-G.4's patches touch `scripts/guard/*` and the library's
`docs/provenance/owner-patches/guard-push-cases.sh` only: no file the G.2,
G.3 or G.12 owner patches touches, in either repository.

## The patches

1. **`G.4-guard-push-global-options.patch`** (here) and
   **`aioloxone/19-guard-push-global-options.patch`** (library) — the same
   hunks, byte for byte (finding J-8, the I-15 spellings). The push rule
   knew four git global options and the tag rule wanted `tag` right after
   `git`, so `git --no-pager push`, `git -P push`,
   `git --git-dir=.git --no-replace-objects push`, `git -C . tag v1` and
   `git --no-pager tag v1` walked past both. Publishing moves to a new
   `publish` mode of `_policy.py` built on `git_command` — the one parser
   the read and write rules already ask — which skips **any** run of
   global options and recognises the full path, `command `, `env `, an
   escaped `git` and a VAR=value prefix; `_git_globals` fails closed on
   options it does not know, so a new git flag cannot re-open the hole.
   Listing tags stays allowed (`git tag`, `-l`, `--list`, `-n`, patterns
   included). `PARITY.sha256` moves with the change. Proof: before, the
   integration's `guard-push-cases.sh` on the chained tree prints
   `5 push guard case(s) wrong`; after, both repositories print
   `all push guard cases behave`, `parity.sh` reports 11 files matching
   and `diff -rq` of the two `scripts/guard/` is empty.
2. **`aioloxone/19-guard-push-cases.patch`** — the eight I-15 cases (five
   deny, three allow) added to the library's own `guard-push-cases.sh`, so
   the shared fix is measured identically in both repositories, and the
   §7.2 exception probe learns the `PUSH_ALLOWED` marker shape.

## The vendored skills (J-10)

Eleven files of the five vendored skills carried pre-rewrite text; they are
re-vendored verbatim on the branch (`git -C ../aioloxone show main:<path>`):
`loxone-protocol/SKILL.md` + four `reference/*.md`, `live-check/SKILL.md` +
`reference/worked-examples.md`, `release/SKILL.md`, `review/SKILL.md` +
`reference/checklist.md`, `untrusted-input/SKILL.md`. The new
`test_vendored_skills_match_the_library` compares every file of every
vendored skill with the sibling checkout at `../aioloxone` and skips with
the reason when there is no sibling. Non-vacuous: one flipped byte in the
sibling fails it with both sha256 prefixes; removing the sibling skips it.

## J-5: the clean-room read denies — delivered by 07i, with one gap

No owner patch from WP-G.4 is needed for the queue's B/C gate: `07i` (G.5)
turns `read`/`grep`/`glob`/`list` into guarded reads and denies the legacy
and reference paths — `Read(./legacy/**)`, `Read(**/legacy/**)`,
`Read(~/github/PyLoxone/**)`, `Read(~/github/wt/**PyLoxone*)`,
`Read(~/github/aioloxone/src/**`, `dist/**`, `.wt/main/**` and the shared
`~/github/wt/aioloxone/**` — verified present in the fully chained tree.
It is permanent for the B/C phase (07's own revert is R.4's step). **Gap,
flagged not worked around:** `07i` carries no `Bash(git log -p:*)` or
`Bash(git blame:*)` deny — the library's applied `02b` has them, and this
repository's `opencode.json` still says `"git log*": "allow"`. If the queue
means those denies for the B/C window too (night log `…2026-11-02.md:79-84`),
the owner decides: extend `07i` before B.3, or rely on the path guards.

## Owner decision: `.gitleaks.toml` (J-15) — two options, no change made

`.gitleaks.toml` is byte-identical in both repositories
(sha256 `842aaa11…`) and titled `"aioloxone / ha-loxone-miniserver secrets"`.
The two pending allowlist patches conflict both ways: `12b` (library) is
rejected after `F.2-gitleaks-allowlist` at `.gitleaks.toml:36`, and `F.2` is
rejected after `12b` at `:35`. Pick one:

1. **Keep one shared file.** Regenerate the integration's allowlist entries
   in `12b`'s `[[allowlists]]` form so the two patches compose (one file,
   one drift-proof copy, every repository-specific entry names its
   repository). Until then apply neither allowlist before the other is
   re-cut.
2. **Declare it per-repository.** Retitle the copies (drop the dual
   title), accept two files and two lives, and keep `12b` for the library
   and `F.2-gitleaks-allowlist` for here as they are — they stop being the
   same patch and stop conflicting by ceasing to be one file.

Option 1 keeps the WP-G.5 drift lesson (shared bytes need one owner);
option 2 is honest about allowlists being repository-specific. WP-G.4
changes nothing until the owner chooses.

## Not applied by this branch, and why

The prompt's verification block (`WP-G.4:167-177`) still spells the checks
bare (`uv run …`); with `../aioloxone` an editable sibling, bare `uv run`
re-locks the protected `uv.lock` (WP-G.2's J-3). Prompt files are not
WP-G.4's deliverable, so it stays; run every command here as
`uv sync --frozen` / `uv run --frozen`.
