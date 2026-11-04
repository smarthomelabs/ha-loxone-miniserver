# WP-F.6: Queue, RUN cards and README — clean-room hygiene and wave fixes

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/F.6-queue-clean-room` off `main` |
| Depends on | – |
| Must merge before | the next RUN of any B or C package (B.3 onwards) |
| Runs in parallel with | WP-F.7, F.8, F.9, aioloxone F.12 (file-disjoint: this WP touches only `docs/rework/prompts/README.md`, `docs/rework/queue/*`, and the verification line in `WP-B.2`) |
| Size | S–M (≈ 1 day) |
| Owner | none; reports the open owner decisions it finds |

    R=~/github/ha-loxone-miniserver
    git -C $R worktree add ~/github/wt/ha-loxone-miniserver-F.6 -b wp/F.6-queue-clean-room main
    cd ~/github/wt/ha-loxone-miniserver-F.6

Read first: `AGENTS.md`; the library's WP-R §3 and §4 R.5
(`git -C ~/github/aioloxone show main:docs/rework/prompts/WP-R-clean-room-rewrite.md`);
`docs/provenance/README.md`; this folder's `FINDINGS.md`, entries E-1 to E-6, E-11, E-13 and E-95.

## Goal

Every agent the queue starts reads clean-room rules first, and nothing it reads
tells it to open, cite or port the legacy code. The queue runs only what can run.

## Deliverables

1. **README** (`docs/rework/prompts/README.md`):
   - Replace the header paragraph after the repository table (:21-24) with
     a clean-room paragraph:
     - implementers build from `docs/spec/entities/*.md`, the library's
       `docs/contract.md` and `docs/spec/` (`git show main:`), `LIVE-CHECKS.md`,
       the Loxone documents and `docs/rework/research/*` (HA findings only);
     - the legacy checkout, installed legacy packages and their web pages are
       never opened;
     - only WP-C.8 works in the legacy repository.
   - §2 table rows :173, :175 and :177:
     - the pending lists come from B.5's spec-generated `tests/snapshots/entity_names.json`;
     - the unique-id formats are those of `storage-layout.md` §3;
     - the fixture is authored by B.3;
     - add the E-95 row: B.5 pre-wires `health.SCHEMAS` in `binary_sensor.py` too;
     - add B.25's `__init__.py` edits and B.28's `cover.py` edit to "small cross-module edits".
   - §4.2 commit bodies cite spec sections, LC ids, research sections and HA
     core paths, never another project's file or commit.
   - §4.4 [O] = this repository's `LIVE-CHECKS.md`.
   - §4.5: drop "ported from", and keep the `F#` numbering as historical ids.
   - §4.6: delete the HA 2026.8 line, which uses an interpreter inside the
     legacy checkout. Do the same in `WP-B.2` Verification.
   - §4.1: B worktrees build against a library worktree on `main` (see 3).
2. **RUN cards** (`docs/rework/queue/RUN-B.3…B.30.md`, `RUN-C.1…C.9.md`):
   - Add one fixed "Clean room" paragraph (wording from 1) right after
     "Read first", and a line "Your specification: `docs/spec/entities/<file>`"
     naming the spec files the WP lists under "Specification sources".
   - Regenerate the header lines from each WP's table (E-13: RUN-B.11, RUN-B.23,
     RUN-B.22 hardware step, RUN-B.6 post-merge hardware, RUN-B.1 remote).
   - Make the verification block equal to the WP's, including `uv sync --frozen` and
     `build_strings.py --check`.
   - Add a library-pin step:

         git -C ~/github/aioloxone worktree add ~/github/wt/aioloxone-main main 2>/dev/null || true
         scripts/link-aioloxone.sh ~/github/wt/aioloxone-main

     (or the equivalent `[tool.uv.sources]` override), then assert
     `git -C ~/github/wt/aioloxone-main rev-parse HEAD` equals
     `git -C ~/github/aioloxone rev-parse main`.
     If `link-aioloxone.sh` cannot take a path, describe the uv override instead.
3. **REVIEW template**:
   - Add a step that runs
     `uv run --no-sync python ~/github/wt/aioloxone-main/scripts/provenance/citations.py <changed paths>`.
     Any new hit means `NOT MERGED`.
   - Add a step that checks every behaviour the diff adds traces to a spec row or an LC id.
4. **QUEUE**:
   - Split wave 9 into 9a (B.26, B.27, B.28), 9b (C.2) and 9c (C.3).
   - Mark B.24 `deferred (post-1.0, needs aioloxone WP-F.12 irrigation spec)` and exclude it from the loop.
   - RUN-B.30 prerequisites: "B.6–B.23, B.25–B.29 (B.24 optional)".
   - Correct the `Runs in parallel with` lines of WP-B.26 and WP-B.28 (header only)
     to match the new waves.
   - Add one line to the gate list: "before wave 6: WP-F.6, F.7, aioloxone F.12 merged; before wave 8: F.8, F.9, F.10 merged".

## Rules

- Clean room: never open, grep or `git show` the legacy project or `legacy/`.
  Do not reproduce legacy file paths, line numbers or commit hashes in any text.
  When you remove one, do not restate it.
- Edit only the files named above. No code, no spec files.
- Never push, tag or open PRs. No AI attribution trailers, no `Signed-off-by` (AGENTS.md rule 11).

## Verification

    grep -n -i 'port from\|ported from\|cite the .* file and line' docs/rework/prompts/README.md   # nothing
    grep -L -i 'clean room' docs/rework/queue/RUN-B.[3-9]*.md docs/rework/queue/RUN-B.[12]*.md docs/rework/queue/RUN-C.[1-9].md   # nothing
    uv run --no-sync python ~/github/aioloxone/scripts/provenance/citations.py docs/rework --report-only   # fewer hits than main; list the remainder
    uv run --frozen prek run --all-files

## Report

What changed (one line per file), the citation-lint counts before and after, any
RUN card whose WP header was ambiguous, and the open owner decisions found.
