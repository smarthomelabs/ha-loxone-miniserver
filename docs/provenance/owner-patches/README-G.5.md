# Owner patches from WP-G.5 (guard parity with aioloxone)

Four patches and three copies that make the two repositories' `scripts/guard/`
byte-identical after each applies its own documented list (finding G-13 of the
library's `docs/rework/reports/REVIEW-2026-11-03-lib-guards.md`: the library's
`08` was rejected here — `.github/CODEOWNERS: already exists` — its `07` failed
on `.claude/settings.json:20` and `opencode.json:4`, and its
`F.2-guard-gates-comment.patch` edited `_lib.sh` with no library twin). The
measured transcripts, the empty `diff -rq` and the non-vacuity run are in the
library repository's `docs/rework/reports/WP-G.5.md`; this repository's short
copy is `docs/rework/reports/WP-G.5.md` here.

## The full apply order

Everything pending in this repository, one sequence (the README-F.3.md order,
then the README-G.2.md and README-G.12.md patches — any order among their own
groups — then WP-G.5's guard chain):

```bash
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
git apply docs/provenance/owner-patches/G.12-takeover-migration-skill.patch
git apply docs/provenance/owner-patches/G.12-ha-integration-dev-skill.patch
git apply docs/provenance/owner-patches/G.12-live-checks-integration-entries.patch
git apply docs/provenance/owner-patches/05-guard-root-and-segments.patch
git apply docs/provenance/owner-patches/06-guard-clean-room-derived-code.patch
git apply docs/provenance/owner-patches/07i-agent-config-read-denies.patch
git apply docs/provenance/owner-patches/08i-protected-files.patch
git apply docs/provenance/owner-patches/15-guard-clean-room-reads-v2.patch
git apply docs/provenance/owner-patches/16-protected-writes-v2.patch
git apply docs/provenance/owner-patches/18i-guard-parity.patch
```

Verified in a throw-away worktree of `main` at `5722f35`: every step applies,
`bash scripts/guard/parity.sh` ends the sequence green, and `diff -rq` of the
resulting `scripts/guard/` against the library's tree after
`05 06 07 08 15 16 18` is empty. `G.12-wp-b1-venv-line.patch` stays retired
(README-G.2.md: superseded, do not apply).

## The patches

1. **`05-guard-root-and-segments.patch`,
   `06-guard-clean-room-derived-code.patch`,
   `15-guard-clean-room-reads-v2.patch`, `16-protected-writes-v2.patch`** —
   byte-identical copies of the library's patches of the same names. They
   touch only `scripts/guard/` (and, for `15`, `.opencode/plugins/guard.ts`,
   which is the same file in both repositories), so a copy is exact.
   `protected-paths.txt` stays the library's list verbatim — that is the point
   of byte-identity — which means `.codex/` and `+tests/fixtures/recorded/`
   name paths this repository does not have (harmless), and after `16`
   `pyproject.toml` and `conftest.py` are owner-only here too, until R.4 drops
   the six window lines in both repositories at once.
2. **`07i-agent-config-read-denies.patch`** — the library's `07` for this
   repository (finding G-13): `07` is atomic and its `.claude/settings.json`
   and `opencode.json` hunks do not apply here, because this repository has no
   02b read-deny block and no `read` permission block to extend. The guard and
   plugin hunks are `07`'s verbatim; the two config blocks carry the same deny
   set, naming the library checkout paths (`~/github/aioloxone/src/**`,
   `~/github/aioloxone/dist/**`, `~/github/aioloxone/.wt/main/**`, the
   `~/github/wt/aioloxone` alias) exactly as `07` does. For the R.3 window,
   revert in R.4 — same window as the library's `07`.
3. **`08i-protected-files.patch`** — the library's `08` with one change:
   `.github/CODEOWNERS` is *appended to* (after the `* @alxzndr` rule its
   `F.2-codeowners.patch` creates) instead of created, which is what made
   `08` fail here. Everything else — the guards, `check_commit_msg.sh`,
   `protected-paths.txt`, the prek hook entries — is `08` verbatim, beyond
   index lines and hunk offsets.
4. **`18i-guard-parity.patch`** — `scripts/guard/parity.sh` +
   `scripts/guard/PARITY.sha256`, byte-identical to the library's (library
   patch `18`), and the `guard-parity` hook for this repository's
   `.pre-commit-config.yaml`. `PARITY.sha256` pins the content of the eleven
   `scripts/guard/` files both chains produce; the hook hashes the directory
   on every commit and on `uv run prek run --all-files`, so guard drift fails
   the next commit wherever it is caused. Permanent.

## `18` and `F.2-guard-gates-comment.patch` — one text, two patches

The library's patch `18` carries the corrected "which gates bind" comment of
`_lib.sh` **verbatim** — the same ten lines `F.2-guard-gates-comment.patch`
writes here (its cross-repository note about carrying one text in both
repositories is now done that way). So: apply `F.2-guard-gates-comment.patch`
here (it is in the order above) and `18` in the library, never both patches in
one repository — the second would find its own comment already in place. The
comment names this repository's `F.2-codeowners.patch`, `F.2-dco.patch` and
`docs/decisions/F.2-branch-protection.md`: the library carries that text as
the pointer, which is the cheaper half of owning a doc.

## `NOTICE-clean-room.patch` — landed, retire the file

Measured (WP-G.5): on `main` at `5722f35` the patch no longer applies forward
(`patch failed: NOTICE:2`) **and** no longer applies in reverse — NOTICE has
since been rewritten by hand to a stronger text than the patch proposed (it
now states the clean-room rule, the `[I]`-marker discipline and the
provenance gate). The patch's intent is fully in the file; nothing to apply.
The owner may delete `docs/provenance/owner-patches/NOTICE-clean-room.patch`
or leave it as the provenance of how NOTICE got its shape — a failed
`git apply -R --check` is the normal signature of a landed patch (library
README, "State, honestly").

## Verify after applying

```bash
bash scripts/guard/parity.sh          # "11 files match PARITY.sha256"
uv run prek install --hook-type commit-msg   # after 08i
uv run prek run --all-files           # guard-parity included
bash docs/provenance/owner-patches/guard-push-cases.sh   # stays green (WP-F.5)
```

A `parity.sh` failure naming files, and what to do about it (including the
documented library-only split while the library's R.3-window patch `17` is
applied), is explained in the header of `scripts/guard/parity.sh` itself.
