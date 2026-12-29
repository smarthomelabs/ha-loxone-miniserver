# WP-REL-030 round 1 — integration 0.3.0 release preparation (release engineer)

Branch `wp/REL-030` (round-0 head `bde8cc9`; three commits added this round).
Owner-approved fix round of 2026-12-29 against review WP-REL-r1 (blocker 1,
majors 2-3, minors 4-5) with the owner's answers to Q1 and Q2. The CHANGELOG
rename stays an owner patch — the `protected-files` hook refuses an agent
commit (round-0 verdict, exit 1) — delivered as
`docs/provenance/proposed-patches/REL-030-changelog-0.3.0.patch`.

## Review findings fixed

1. **Blocker 1 — `tests/docs/test_p20_docs.py`.** The helper now selects the
   section containing the compat-move marker
   (`moved to\n  `custom/overlay/compat/``), not the first non-empty one; all
   assertions kept. Proven by running the real test function against scratch
   changelog variants (harness in the session scratch area; nothing written to
   the worktree): A today's file (marker in `## Unreleased`) PASS; B patched
   file (marker in `## 0.3.0`, fresh empty Unreleased) PASS; C = B plus one
   unrelated bullet in the fresh Unreleased PASS; D = B with the
   `compat.takeover.<module>` spelling deleted FAIL (assertions still bite).
   Non-vacuity: the round-0 defect (first non-empty section) reintroduced into
   the real test passes A and B and fails C on the entry-marker assertion — the
   breakage the review predicted.
2. **Major 2 + Q1 + Q2 — owner patch re-cut** (below): opening sentences lead
   with one concrete user-visible change and claim nothing the entries do not
   say (ventilation overpromise gone; only a NEW indoor sensor waits for a real
   reading); one new `### Changed` entry states the aioloxone 0.3.0 requirement,
   user impact first, old WP-I.6 text untouched; the two `### Fixed` groups
   merged, groups ordered Added, Changed, Fixed.
3. **Major 3 — `README.md`:** the "`0.3.0` is a beta release" sentence replaced
   by "> 0.x releases are early work, so expect rough edges."; the release is
   published as a pre-release (commands below).
4. **Minors 4-5:** scanned range endpoint named below; narrative dropped.

## The owner patch (re-cut)

- `docs/provenance/proposed-patches/REL-030-changelog-0.3.0.patch` — 193 lines,
  3 hunks, CHANGELOG.md only; sha256
  `8327f2999f970a7351ba2240d6c4c5a6ea2e1ef8a3313d19265f6534efde71e4` (row
  refreshed in `docs/provenance/proposed-patches/README.md`). Base: CHANGELOG.md
  blob `f274241`, unchanged since `a0a6e8f`, so it applies at any head. The
  committed file is the form the prek trailing-whitespace hook leaves (bare-space
  diff context lines trimmed to empty lines, as in round 0); verified to apply
  byte-identically.
- Does: renames `## Unreleased` to `## 0.3.0 - 2026-12-29` under a fresh empty
  `## Unreleased`; inserts three opening sentences; adds the new Changed entry
  first in `### Changed`; reorders groups to Added, Changed, Fixed with the two
  Fixed groups merged. No existing entry text changes — verified by comparing
  the entry multiset before and after (identical plus the one new entry).
- Proven: `git apply --check` exit 0 against the clean head; applied in a
  scratch directory the result is byte-identical to the intended file (new blob
  `6cae01f`).
- Release notes file: `docs/rework/reports/REL-030-release-notes-0.3.0.md` — the
  exact `## 0.3.0 - 2026-12-29` section the patch writes (525 lines; only the
  trailing separator blank line is stripped). The owner re-extracts the notes
  from the COMMITTED changelog (command 3) so any edit made at apply time
  survives into the published notes.

## Commit range scan (minor 4)

Round 0 scanned `v0.1.0-beta.1..9907c8e` without naming the endpoint. Named:
re-checked over `v0.1.0-beta.1..bde8cc9` — 329 commits, endpoint `bde8cc9`.
Every user-visible commit maps to an entry in the 0.3.0 section; the round-0
commits (`9907c8e`, `bde8cc9`) and this round's commits are test/docs-only and
need no entry. One spot check is disputed (open question 1).

## Gates (real output, this session)

Targeted tests (the brief's gate; the full suite was not re-run this round —
round 0 ran it green at `9907c8e`, 2594 passed; this round touches no runtime
code):

```
$ uv run --frozen pytest -q -p no:cacheprovider tests/docs tests/test_bootstrap.py
24 passed, 5 warnings in 2.94s
```

Full prek, all files (fast-pytest hook took ~13 min under machine load from a
sibling worktree's suite):

```
$ uv run --frozen prek run --all-files
check yaml...................................................................................Passed
check json...................................................................................Passed
check toml...................................................................................Passed
... 13 further hooks elided for length (broken symlinks through agent files meta test);
... all Passed, verbatim list in the session log ...
custom build generated from integration/ + custom/overlay/...................................Passed
pytest (fast subset, no network).............................................................Passed
PREK_EXIT=0
```

Patch application check against the branch's CHANGELOG.md:

```
$ git apply --check docs/provenance/proposed-patches/REL-030-changelog-0.3.0.patch
APPLY-CHECK-OK exit=0
```

## Owner commands

1. Apply the patch and commit it (the guard's documented owner flow; an agent
   must not run this):

   ```bash
   git apply docs/provenance/proposed-patches/REL-030-changelog-0.3.0.patch
   git add CHANGELOG.md
   ALLOW_PROTECTED_EDIT=1 git commit -m "changelog: release 0.3.0"
   ```

2. Tag and push: `git tag -s v0.3.0` then `git push origin main v0.3.0`.
3. Extract the COMMITTED 0.3.0 section as the release notes:

   ```bash
   awk '/^## 0\.3\.0 - 2026-12-29$/{f=1} /^## 0\.1\.0-beta\.1/{f=0} f' CHANGELOG.md \
     > /tmp/ha-loxone-miniserver-0.3.0.md
   ```

4. Publish as a full release (the HA Marketplace catalog needs one; owner decision 2026-12-29):

   ```bash
   gh release create v0.3.0 --verify-tag \
     --title "Loxone Miniserver 0.3.0" \
     --notes-file /tmp/ha-loxone-miniserver-0.3.0.md
   ```

   Publishing triggers `.github/workflows/release.yml`, which checks the tag
   against the manifest version and attaches `loxone_miniserver.zip`.

## Open questions

1. `c4184d6` (config flow: close the login session only once it exists): round
   0's spot check repeated its commit message ("removes a dead branch"); review
   WP-REL-r1 minor 4 says the condition was reachable when probing failed. If it
   was a behaviour fix it may need a changelog entry before the release — owner
   call; not changed this round.
2. The `README.md` badge row still reads version `0.1.0-beta.1` and
   `status-beta` while the note now says 0.x early work and the release goes out
   as a pre-release. Update the badges at publication time? Not touched this
   round (owner call).
3. Owner checks I cannot see and did not claim: aioloxone 0.3.0 on PyPI (the
   brief states it is published), the CI matrix green on the release branch, and
   the release workflow run attaching the zip.

No network was used, no Miniserver or Home Assistant was contacted, no MCP tool
was called, no live check was run or drafted, no protected file was edited, and
no push, tag, merge, rebase, stash, `--no-verify`, `SKIP=` or
`ALLOW_PROTECTED_EDIT` was used.
