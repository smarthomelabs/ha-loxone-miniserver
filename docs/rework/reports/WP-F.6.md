# WP-F.6 run report — queue, RUN cards and README: clean-room hygiene and wave fixes

Branch `wp/F.6-queue-clean-room`, 2 commits on `57901fd`, worktree
`~/github/wt/ha-loxone-miniserver-F.6`. Nothing pushed, nothing merged, no tag,
no issue or PR; no `mcp__loxone__*` call; the live Miniserver and the owner's
Home Assistant were never contacted. No secret in code, fixture, log or this
report — this package touched prose only.

**This package ran in three sessions.** The first committed `316b963`
(README rewrite, RUN cards, QUEUE waves, REVIEW template) and died before
writing a report. The second reviewed it against E-1…E-6, E-11, E-13 and E-95,
committed the completion `6c735db`, and drafted this report, but was cancelled
before committing it. The third re-verified every deliverable and every claim
below against the branch, re-measured the citation lint against the library's
*current* `main`, ran the package's verification and committed this report.

## 1. What changed — non-card files (one line each)

| File | Change |
|---|---|
| `docs/rework/prompts/README.md` | Header paragraph after the repository table is a clean-room paragraph (E-1); §2 rows for `tests/parity/pending/*`, `unique_ids.py` and `tests/fixtures/LoxAPP3.json` now come from B.5's spec-generated `entity_names.json`, from `storage-layout.md` §3 and are *authored* by B.3; new `binary_sensor.py` row (B.5 pre-wires `health.SCHEMAS`, E-95); B.25's `__init__.py` and B.28's `cover.py` edits joined "small cross-module edits"; §4.1 builds every B worktree against a library worktree pinned to `main`; §4.2 cites spec sections, `LC-<n>` ids, research sections and HA core paths, never another project's file; §4.4 `[O]` is this repository's `LIVE-CHECKS.md`; §4.5 drops "ported from" and keeps `F#` as historical ids; §4.6 drops the HA 2026.8 run that used an interpreter inside the legacy checkout (E-11); §4.7 stopped sending agents to the legacy checkout for `AGENTS.md` and the skills; D13/D14/D16 justified from spec rows instead of the legacy project. |
| `docs/rework/prompts/WP-B.2-quality-scale-suite.md` | Verification: the one HA 2026.8 line that ran an interpreter inside the legacy checkout is deleted (E-11). Nothing else in the file touched. |
| `docs/rework/prompts/WP-B.26-…md`, `WP-B.28-…md` | `Runs in parallel with` header line only (deliverable 4): waves 9a, and C.2/C.3 explicitly "not with this WP" (E-4). |
| `docs/rework/queue/QUEUE.md` | Wave 9 split into 9a (B.26, B.27, B.28) / 9b (C.2) / 9c (C.3) so the flow modules never run together (E-4); B.24 moved to a `deferred` row — post-1.0, needs the aioloxone WP-F.12 irrigation spec — and so out of the loop (E-5); B.30 depends on "B.6–B.23, B.25–B.29 (B.24 optional)"; new gate line (F.6/F.7/aioloxone-F.12 before wave 6, F.8/F.9/F.10 before wave 8); headers of 13 rows regenerated from their WP tables. |
| `docs/rework/queue/REVIEW-template.md` | Two new review steps (E-3): the provenance citation lint over the changed paths with the library pinned to `main` — **any new hit means NOT MERGED** — and a check that every behaviour the diff adds traces to a `docs/spec/` row or an `LC-<n>` id. |

## 2. What changed — the B/C RUN cards

`RUN-B.1`–`RUN-B.30` and `RUN-C.1`–`RUN-C.9` all received the fixed **Clean
room (WP-R §3)** paragraph immediately after the Read-first list, a **Your
specification** line naming the spec files their package lists, the
**library-pin step**, and a verification block equal to their package's (E-2,
E-6, E-12's card-side half). Deliberate exceptions, all in or around the
package's own globs (`RUN-B.3…B.30`, `RUN-C.1…C.9`):

- `RUN-C.8` is a wording variant, not an omission: it is the only package that
  works in the legacy repository, and its paragraph says requirements still
  come from the specifications, not from a port. It carries no library pin —
  it runs in that checkout's own virtualenv, never against `aioloxone`.
- `RUN-B.1` and `RUN-B.2` got the paragraph and spec line but no pin step:
  they are outside deliverable 2's glob (B.1 *creates* `link-aioloxone.sh`
  that every later card then uses).
- `RUN-C.10` has **neither** paragraph nor pin — outside every glob of the
  package. See open owner decision 1.

Headers regenerated from their WP tables (E-13): **B.11** gains the missing
A.10/A.11 dependencies and its read-only-after-merge hardware mark; **B.23**
gains the missing A.3; **B.22** gains its hardware stop ("no intercom in the
house; volunteer needed — prepare, then stop"); **B.6/B.8/B.10/B.12/B.16/B.20/B.23**
now say *after merge* where the package says the live check does not block the
merge; **B.9/B.13** carry their volunteer notes; **B.1** no longer claims the
repositories have no remote; **B.24** reads *deferred, post-1.0* and — replacing
the circular "run only if the queue says so" — "the queue does not start this
card; run it only when the owner schedules it"; **B.30**'s prerequisites drop
B.24.

## 3. What the first session left undone (fixed in `6c735db`)

| Gap | Fix |
|---|---|
| `RUN-B.8` omitted `binary_sensor.md` §4, `RUN-B.9` omitted `switch.md` §2, `RUN-B.14` omitted `event.md` §4, `RUN-B.27` omitted the `number.md`/`switch.md`/`text.md`/`button.md` inventories — all four **are** in their package's "Specification sources", so an agent on the card never opened a spec its package requires. | Each card names every listed file, with the section its package points at. |
| `RUN-B.1`'s Clean-room block and spec line were inserted *inside* the numbered Read-first list, orphaning item 5. | Item 5 restored after item 4; the block follows the list, as in every other card. |
| `RUN-B.1` and `RUN-B.2` still carried the pre-review verification block: no `uv sync --locked`, no `build_strings.py --check` — the exact two commands E-12 names, and the only ones that catch a stale lockfile or stale generated translations. | Blocks now equal their package's, matching the other 37 cards (this also drops a `prek` line no B/C package asks for; AGENTS.md rule 12 still binds, and README §4.6 omits it too). |
| `RUN-B.2` and `RUN-C.10` still said "both are local git repositories with no remote", contradicting the merge rule a few lines below (both repositories have had a private `origin` since the organisation existed). | Both now say the remote is the owner's, not yours, and name the no-push/no-PR rule. |
| README §4.7 told every agent that the rule files are "being written … **in the fork**" — a pointer into the legacy checkout, directly above the paragraph that forbids opening it. | The rule files are installed in each repository by A.1/B.1 and read from the repository you are working in and nowhere else. Verified: `.agents/skills/` is present in both. |
| README §5 justified **D13** "(fork parity)", **D14** "(fork 1.1)" and **D16** "verbatim fork formats (R8 §3)" from the legacy project; D16 flatly contradicted §2 as rewritten for E-1. | D13 → `foundation.md` §1, D14 → `storage-layout.md` §1, D16 → `storage-layout.md` §3. No decision's substance changed, only the source that owns the fact (E-7's remedy). |
| Two markdown spacing slips (a missing blank line before `RUN-B.1`'s spec line, a doubled one after it). | Normalised; every card now has a blank line before and after its spec line and no 4-blank runs. |

## 4. Verification (re-run by the final session on the committed branch)

| Command | Result |
|---|---|
| `grep -n -i 'port from\|ported from\|cite the .* file and line' docs/rework/prompts/README.md` | **no output** (rc 1) — pass |
| `grep -L -i 'clean room' docs/rework/queue/RUN-B.[3-9]*.md docs/rework/queue/RUN-B.1*.md docs/rework/queue/RUN-B.2*.md docs/rework/queue/RUN-C.[1-9].md` | **no output** — every listed card contains it |
| `uv run prek run --all-files` | **16/16 hooks pass** |
| `uv run pytest -q` | **78 passed, 24 skipped** (identical to the `57901fd` baseline: prose-only package, no test change; the 24 skips are the baseline's gated checks) |
| `citations.py docs/rework --report-only` | see §5 — **vacuous as written**, measured both ways |

No new test, so no non-vacuity proof: the package's out-of-scope list forbids
code and tests, and `git diff --name-only 57901fd..HEAD` is 46 files, all under
`docs/rework/`.

## 5. Citation lint — before and after, and why the stated command proves nothing

The literal verification line cannot do what it asks, in two independent ways,
and both are worth the reviewer's attention:

1. `~/github/aioloxone/scripts/provenance/citations.py` **does not exist** — the
   shared library checkout is on `wp/A.2-day-wip`, which is E-6's very defect.
   The command exits 2 ("can't open file"). The tool exists only on the
   library's `main`; running it from a library worktree pinned to `main` — the
   same path this package put into `REVIEW-template.md` — is what works. (The
   `~/github/wt/aioloxone-main` worktree the previous session created has since
   drifted to `cdcfdce` behind `main` `aeeb121` — exactly what the cards'
   `rev-parse` assert exists to catch.)
2. Even from `main`, it reports **`0 hit(s) in 0 file(s)`** for `docs/rework`.
   `citations.py` deliberately skips `docs/` prose and scans only `docs/spec/`
   ("prose history under `docs/` keeps its citations"), so *any* `docs/rework`
   run is 0 before and 0 after. "Fewer hits than main" is unfalsifiable here.

Measured instead with the tool's **own** current `main` patterns (including the
post-L-8 tightening, commit `403a6e9`, which counts *more* hits elsewhere, not
fewer), with that docs exemption lifted, so the number means something:

| Scope | BEFORE (`main`) | AFTER (branch) | Δ |
|---|---|---|---|
| **F.6 file scope** — `prompts/README.md` + `queue/*` | 39 hits | **19** | **−20** |
| `README.md` alone | 33 | 15 | −18 |
| `RUN-B.1`, `RUN-B.2` | 2 | **0** | −2 |
| whole `docs/rework/{queue,prompts}` (incl. WP files another runner owns) | 616 | 595 | −21 |

The F.6-scope numbers reproduce exactly on both tool versions (the older
looser tool also gives 39→19; the difference shows up only in the WP files
this package does not own).

**The 19 remaining hits, all legitimate** (none tells an agent to open, cite or
port the replaced code): `README.md` :19/:105/:107/:147/:238/:375/:458 name the
old fork as the repository WP-C.8 releases from and as the thing archived after
1.0 — WP-C.8 is exactly the exception the clean-room paragraph already carves
out; :407 says the new repositories are **not** forks; :412/:436 are owner
actions and decision D15 naming a collaborator; :280/:315/:317 are the *private
research* tree and Loxone-document cache used as `[D]`/`[R]` evidence sources
and as the "never copy this" rule; `QUEUE.md` :81 is the C.8 row;
`RUN-C.8.md` :51 is the filename of its own package; `RUN-C.10.md` :69 is
`D=~/Library/Caches/pyloxone`, the same research-document cache as README :360.

## 6. Findings: closed here, and deliberately not

Closed: **E-1, E-2, E-3, E-4, E-5, E-6, E-11, E-13, E-95** (README §2 half).
E-12's card-side half is done (RUN cards now match their packages); its WP-side
half is F.10's, see below.

Not touched, because the package's file scope and the concurrent runners own it:

- **E-7, E-8, E-9, E-20…E-49 and E-12's other half belong to WP-F.10**, which
  rewrites the B/C prompts. Concrete leftovers I confirmed still stand: the
  dangling `L=~/github/aioloxone/src` line is in 36 of the 40 B/C WP
  verification blocks (all but deferred B.24, legacy-repo C.8, docs-only C.9
  and C.10); **`WP-B.1` line 264 still runs the legacy checkout's interpreter**
  (`…/PyLoxone/.venv/bin/python`) — the identical E-11 defect, one file away
  from the one F.6 was allowed to edit — and `WP-A.4` names the legacy `.venv`
  outright.
- **E-10** (`PARALLEL_UPDATES`) is F.7's decision to make and F.10's to align.
- **`WP-B.26`/`WP-B.28`**: the package's own table row says F.6 touches only
  README + `queue/*` + the WP-B.2 line, yet deliverable 4 explicitly orders
  those two header lines corrected. The package wins; each is a single
  table-cell edit, marked "header only". Flagged for the reviewer as the one
  apparent scope tension in this branch.

## 7. Open owner decisions found

1. **`RUN-C.10` has no Clean-room paragraph and no library pin, and the
   sixteen `RUN-A.*` cards have neither** (they also still claim "local git
   repositories with no remote" and would fail the package's grep if their
   globs reached them). Neither omission is in scope here: deliverable 2 stops
   at `RUN-B.3…B.30` and `RUN-C.1…C.9`, and the A cards belong to the library
   lane (`aioloxone/docs/rework/queue/` holds its own copies). But C.10 writes
   the *public* announcements and releases both repositories, so it is
   arguably where clean-room wording matters most. Decide: extend the card set
   (and forward the A-card fixes to the library lane), or record the exemption.
2. **B.24's deferral now rests with the owner.** The queue will not start it;
   the card says run it "only when the owner schedules it", post-1.0, gated on
   the aioloxone WP-F.12 irrigation spec and a volunteer with an irrigation
   block. Decide who tracks that, or the lock/valve platforms silently fall
   out of scope.
3. **C.8/C.10 draft-or-publish split.** Both cards now stop the agent at
   "prepare the tag, the release text and the changelog — then stop"; the
   owner supplies the legacy checkout path, tags and publishes the 1.2.0
   bridge on 1.0 day, and sends the private note to the upstream author
   (drafted by C.10) before anything public. Confirm this MANUAL boundary is
   what the owner wants executed, not merely drafted.
4. **E-4 serialises the takeover chain**: waves 9b and 9c mean C.2 and C.3 can
   never be parallel, so the takeover path grows by a full wave of wall-clock
   time. Correct per C.2's own conflict list; confirm the schedule accepts it.
5. **The package's third verification command needs fixing, and the new gate
   line needs an owner.** Point it at a library worktree pinned to `main`, and
   either accept that the lint exempts `docs/` prose — then replace this check
   with a term scan — or have the library grow a flag to scan an explicit
   prose path. Related: "before wave 6: F.6, F.7, aioloxone F.12 merged" is
   prose in the gate list; nothing in the loop mechanically checks a merged
   F-package. Decide whether the loop grows that check.
6. **Unchanged from `F-QUEUE.md` and README §5, still unanswered**: D1, D2, D4, D5, D6, D8–D18, D20 (D3, D7 and D19 are marked decided; D16's *substance* —
   the device-identifier namespace, E-14 — is F.7's to settle), plus the
   F-QUEUE owner steps: apply the F.2/F.3/F.5 patches, make both repositories
   public or give CI a read-only library deploy key, and the standing set
   (hub MAC connection, D11 legacy-event default, `PARALLEL_UPDATES`,
   statistics-visible improvements, slat jitter, the `auth_failed` repair key).

## 8. Notes for the reviewer

- **Base**: branch is on `57901fd`; `main` has moved to `2e39631` (WP-F.2
  merge, owner patches, WP-F.5/F.8 records). `git diff 57901fd..main` and
  `git diff 57901fd..HEAD` share **no path** (main's new commits touch code,
  CHANGELOG, docs/provenance and report files; this branch touches only
  `docs/rework/prompts/` and `docs/rework/queue/`), so the merge needs no
  rebase work.
- `CHANGELOG.md` is **outside this package's file scope**, so `## Unreleased`
  was not touched here; suggested line for whoever merges: *"the night queue and
  its RUN cards are clean-room: every agent now reads the specification first,
  and nothing it reads points at the code the integration replaces."*
- Beyond the package's four commands, the final session checked mechanically:
  all cards in scope contain the clean-room paragraph and a spec line; every
  card's verification block equals its package's command-for-command; no card
  carries the dangling `L=` line; no card under `RUN-B.*`/`RUN-C.*` still says
  "no remote"; no numbered Read-first list is split by an inserted block.
- No AI attribution trailer and no `Signed-off-by` in either commit
  (`git log 57901fd..HEAD --format=%B`).
