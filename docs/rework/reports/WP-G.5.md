# WP-G.5 — Guard parity with aioloxone (short report)

**The full report, with both apply transcripts, the empty `diff -rq`, both
`parity.sh` runs and the non-vacuity before/after, is the library
repository's `docs/rework/reports/WP-G.5.md`** (branch
`wp/G.5-cross-repo-guard-parity` of `aioloxone`). This file records only
what this repository shows.

Branch `wp/G.5-cross-repo-guard-parity` off `main` @ `5722f35`. Finding
G-13 measured here: the library's `08` died on `.github/CODEOWNERS: already
exists` after `F.2-codeowners.patch`, its `07` failed on
`.claude/settings.json:20` and `opencode.json:4`, and
`F.2-guard-gates-comment.patch` had no library twin. Delivered, all as owner
patches (`docs/provenance/owner-patches/README-G.5.md` is the apply order):
exact copies of the library's `05`/`06`/`15`/`16`; `07i` (`07`'s guard and
plugin hunks verbatim, its deny sets written against our agent config and
naming the library checkout paths); `08i` (CODEOWNERS **appended to**, not
created); `18i` (`parity.sh` + `PARITY.sha256`, byte-equal to the library's,
plus the `guard-parity` prek hook; deliberately no copy of `18`'s comment —
`F.2-guard-gates-comment.patch` is its landing here).

Measured (report §3–§4, throw-away worktrees of both branch tips): the whole
documented sequence applies step for step; `bash scripts/guard/parity.sh`
ends it with `11 files match PARITY.sha256`; `diff -rq` of this repository's
patched `scripts/guard/` against the library's after `05 06 07 08 15 16 18`
is **empty**. Non-vacuity: drop `F.2-guard-gates-comment.patch` from the
sequence and `parity.sh` fails naming `scripts/guard/_lib.sh` (exit 1); with
it, exit 0. `NOTICE-clean-room.patch` is recorded as landed — neither
direction applies on `5722f35` (§README-G.5).

Gates: `uv run --no-sync prek run --all-files` passes every hook;
`uv run --no-sync pytest -x -q -m "not slow" --no-cov` → 129 passed, 25
skipped. No shipped file changes — docs and pending owner patches only — so
the full `hass` suite is not the proportionate gate here; nothing it covers
moved.
