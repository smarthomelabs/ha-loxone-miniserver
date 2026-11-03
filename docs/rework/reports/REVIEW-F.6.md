# WP-F.6 review — queue clean-room hygiene and wave fixes (E-1..E-6, E-11, E-13, E-95)

Branch `wp/F.6-queue-clean-room` (`316b963`, `6c735db`, `65ffccf`), cut at `57901fd`,
reviewed against the **package** (`WP-F.6-queue-and-clean-room-hygiene.md`), not the report.
Merged at **`acfba34`** onto `main` `381c5d7` (test-merge in a detached scratch worktree;
file-disjoint from F.1/F.2/F.4/F.5/F.7 — no conflicts, `merge --no-ff`, no rebase needed).
Nothing pushed, no tag, no issue or PR; no live Miniserver or HA contact; no
`mcp__loxone__*` call. Review is read-only except this file and the merge commit.

## Verdict: MERGED at `acfba34`

No blocking or major findings. Two informational notes at the end.

## Deliverables checked against the package

1. **README** — clean-room paragraph replaces the porting-source paragraph
   (`:21-24` → spec/library-`main`/LIVE-CHECKS/research sources, legacy never
   opened, only WP-C.8 in the legacy repo); §2 rows for `tests/parity/pending/*`
   (spec-generated `entity_names.json`), `unique_ids.py` (`storage-layout.md` §3)
   and `LoxAPP3.json` (authored by B.3) rewritten; new `binary_sensor.py` row
   pre-wiring `health.SCHEMAS` for B.29 (E-95, README §2 half); B.25's
   `__init__.py` and B.28's `cover.py` joined "small cross-module edits"; §4.1
   library-worktree-pin; §4.2 cites spec sections/`LC-<n>`/research/HA core
   paths only; §4.4 `[O]` is this repo's `LIVE-CHECKS.md`; §4.5 drops "ported
   from", keeps `F#` as historical ids; §4.6 drops the legacy-interpreter line;
   §4.7 no longer points agents into the fork; D13/D14/D16 re-sourced to spec
   rows. Verified by diff.
2. **RUN cards** — every `RUN-B.1…B.30` and `RUN-C.1…C.9` carries the fixed
   Clean-room paragraph after the Read-first list and a "Your specification"
   line; verified mechanically: the line's file set equals the package's
   Specification-sources set for all 39 in-scope cards (the four that first
   looked over-specified — B.8, B.9, B.14, B.27 — are the WP's inline file
   mentions spelled out with sections, exactly what §3 of the report claims).
   Library-pin step with the `rev-parse` assert in every in-scope card
   (exceptions, all disclosed: B.1/B.2 outside the glob and pre-`link-aioloxone.sh`;
   C.8 runs in the legacy checkout's own virtualenv; C.10 outside every glob).
   Verification blocks equal the package's command-for-command for all in-scope
   cards (only C.10, outside the glob, differs). Headers regenerated per E-13:
   B.11 gains A.10/A.11 and the read-only-after-merge mark, B.23 gains A.3,
   B.22 the volunteer-hardware stop, B.6/B.8/B.10/B.12/B.16/B.20/B.23 the
   after-merge marks, B.1/B.2/C.10 the private-`origin` wording; no B/C card
   says "no remote" or carries the dangling `L=` line; no Read-first list is
   split (B.1 items 1–5 intact). C.8's wording variant contains "clean room"
   and states requirements come from specs, not a port.
3. **REVIEW template** — both steps added (citation lint with the library pinned
   to `main`, any new hit NOT MERGED; behaviour→spec-row/LC traceability) (E-3).
4. **QUEUE** — wave 9 split 9a/9b/9c (E-4); B.24 row `deferred` with the
   F.12 gate, out of the loop, card says "the queue does not start this card;
   run it only when the owner schedules it" (E-5); B.30 prerequisites
   "B.6–B.23, B.25–B.29 (B.24 optional)"; WP-B.26/WP-B.28 header lines
   corrected (deliverable 4 orders this despite the file-scope line; the
   report flags the tension — the deliverable wins, each edit is one cell);
   gate line "before wave 6: F.6, F.7, aioloxone F.12; before wave 8: F.8,
   F.9, F.10" added to both README §3 and QUEUE. `WP-B.2` verification: the one
   legacy-interpreter line deleted, nothing else (E-11).

## Re-ran (results)

- `grep -n -i 'port from|ported from|cite the .* file and line' README.md` → no output (rc 1). PASS.
- `grep -L -i 'clean room'` over `RUN-B.[3-9]* B.1* B.2* RUN-C.[1-9].md` → no output. PASS.
- Literal third package command (`…/aioloxone/scripts/provenance/citations.py docs/rework`):
  **exits 2** — the file does not exist on the shared checkout's branch (`wp/A.2-day-wip`),
  the report's vacuity claim #1 is true.
- Tool from library `main` (`9a9955c`; `citations.py` there skips `docs/` except `docs/spec/`):
  `docs/rework --report-only` → `0 hit(s) in 0 file(s)`. Vacuity claim #2 true.
- Re-measured with the tool's **own current-main patterns**, docs exemption lifted,
  F.6 file scope (`README.md` + `queue/*`), `git archive 381c5d7` vs `65ffccf`:
  **39 hits before → 19 after** (README alone 33→15) — reproduces the report exactly.
  All 19 remaining hits inspected and legitimate (C.8 bridge naming, the private
  research/document caches as `[D]`/`[R]` sources, "not forks", D15 collaborator name,
  C.10's cache path).
- `git diff --name-only 57901fd..main` ∩ branch files = ∅ (branch disjoint from
  F.1/F.2/F.4/F.5/F.7); test-merge on `main` `381c5d7` applied cleanly, no conflicts.
- `uv run prek run --all-files` in a clean checkout of the merged result
  (library worktree pinned to `main` `9a9955c`): **16/16 hooks pass**.
- Trailers: `git log main..branch --format=%B | grep -iE 'co-authored-by|assisted-by|signed-off-by'`
  → no output. Authors are the owner. PASS.

## Six owner decisions — each verified as genuinely evidenced

1. **Clean-room paragraph / pin absent from `RUN-C.10` and all 16 `RUN-A.*` cards** —
   mechanically confirmed (`grep -L 'clean room'` lists all 16 A cards; C.10 lacks
   paragraph, spec line and pin; all 16 A cards still say "no remote"). Both are
   outside the package's globs (deliverable 2 stops at B.3–B.30, C.1–C.9; A cards
   belong to the library lane, which keeps its own copies). Real, open, honestly flagged.
2. **B.24 scheduling** — QUEUE row is `deferred` with the aioloxone WP-F.12 gate;
   the card drops the circular "run only if the queue says so" for owner-scheduled
   language; B.30 no longer blocks on it. Needs only an owner to track it.
3. **C.8/C.10 draft-or-publish boundary** — `RUN-C.8.md:52` "prepare the tag, the
   release text and the changelog, then stop" (owner tags/publishes, on 1.0 day,
   never before); `RUN-C.10.md:19` "Prepare texts and checklists only; stop before
   anything the AI policy forbids". A genuine MANUAL boundary awaiting owner confirmation.
4. **Wave 9 serialisation (E-4)** — QUEUE 9a/9b/9c and the corrected B.26/B.28
   headers are exactly the finding's fix; the wall-clock cost is real and the
   confirmation ask is genuine.
5. **Vacuous lint + untested gate line** — reproduced above (rc 2; 0 hits by
   design). The new gate line (QUEUE:91) is prose; no loop code checks F-package
   merges. Genuine; the report's remedies (pin the command at a `main` worktree;
   term-scan or a tool flag for prose) match what I measured. Note the REVIEW
   template already embeds the *fixed* command form.
6. **Standing README §5 D-list** — README still marks only D3/D7/D19 decided;
   D1, D2, D4, D5, D6, D8–D18, D20 open; F-QUEUE's owner steps (apply the F.2/F.3/F.5
   patches, repositories public or read-only deploy key) unchanged. Correctly listed,
   not invented.

## Informational (not blocking)

- Deliverable 4 vs the package's file-scope line for WP-B.26/B.28 headers — the
  report flags it; the explicit deliverable wins. Two single-cell edits.
- `CHANGELOG.md` is outside package scope, so `## Unreleased` was not touched;
  the merge adds only docs. The report suggests a line for the release-note owner.

## Merge mechanics

- Observed `main` at start: `381c5d7`. Merge commit: `acfba34` (parent
  `381c5d7` + branch tip `65ffccf`), this review file committed on top;
  landed via CAS `update-ref refs/heads/main`. Ancestry verified with
  `merge-base --is-ancestor`. The shared checkout's working tree and index
  were never touched; the F.6 branch and its worktree remain.
