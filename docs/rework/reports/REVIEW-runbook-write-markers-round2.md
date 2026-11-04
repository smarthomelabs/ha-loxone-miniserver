# REVIEW round 2 — docs/runbook-write-markers @ 4c9868f

**Verdict: MERGE-CANDIDATE** — all five round-1 findings are closed; the fix
commit is scope-clean (runbook only), the two reverted steps are byte-identical
to `main`, and a full marker-aware re-audit plus token-level diff scan found no
residual content drift beyond marker-scope punctuation.

Reviewer: reviewer subagent, 2026-11-04. Read-only work in `.wt/review-markersb`
(detached from `4c9868f`, base `main` = `173f342`). No hardware contacted, no
push, no merge. Round-1 report: `docs/rework/reports/REVIEW-runbook-write-markers.md`.

## Status block

| item | value |
|---|---|
| `git show 4c9868f` scope | `docs/live-checks/owner-runbook.md` only (9+/13−) ✓ |
| diff `main..HEAD` files | runbook + round-1 report file (exempt) ✓ |
| check sections parsed | 65 (`##` sections, Part 1 → sweep) |
| markers total | **67** = **66 step/observe** (65 in `**Steps:**` blocks across 63 marked steps — F#32 and LC-R.5a-13 carry two each — + 1 in F#31's `**Observe:**` fail-branch) + **1 definition** (ground rules, line 19) — matches the commit's claimed "66 step/observe + 1 def" exactly ✓ |
| marker vocabulary | 67/67 canonical `[WRITE ON HARDWARE — …]` em-dash form ✓ |
| line-wrapped labels | 4: lines **724, 890, 1170, 1334** (exact lines quoted below) — invisible to naive line-grep, caught by the full-text regex with newlines allowed inside the label phrase |
| markers with in-step revert/self-revert | **66/66** ✓ (64 state it inside the marker; 2 in the step prose, "— that is the revert": F#4 step 3 line 218, LC-R.5a-3 step 2 line 368) |
| steps/sub-steps | 100 total; 63 carry ≥1 marker; **37 unmarked — every one pure observation** (dump/read/watch/confirm; the two verb hits are "a name you would not write yourself" at 1126 and the Config-derived rights comparison at 1458, both pen-and-paper/observation) |
| non-Steps blocks | 260 Observe/Record/Goal/Unblocks blocks scanned; the only *directive* actuation outside Steps is F#31's fail-branch (line 920) — **marked**; all other verb hits are descriptive outcomes |
| `Read-only:` step labels | 8 (lines 444, 471, 520, 648, 1027, 1100, 1213, 1277) — none carries a marker or an actuation; the single verb hit is the accepted "write down" + watch-stream step in LC-R.5a-4 step 1 ✓ |
| `**Writes:**` headers | 56 (context labels; unchanged behaviour — a `Writes:` line never downgrades a marked step) |
| redaction | added lines contain no IPv4/MAC/serial/credential text; the only IPv4-shaped string added anywhere in `main..HEAD` is the firmware `17.2.8.28` quoted *inside the round-1 report's own redaction row* (exempt file, firmware version not an address) ✓ |
| `LIVE-CHECKS.md` diff `main..HEAD` | empty ✓ |
| commit trailers `main..HEAD` | none (`^Co-Authored-By:` / `^Assisted-by:` / `^Signed-off-by:` grep empty) ✓ |

## Fix-commit claims, verified

1. **F1 (P2) — CLOSED.** F#17 sensor step extracted byte-for-byte from
   `git show main:docs/live-checks/owner-runbook.md` and compared to HEAD:
   `F#17 steps block byte-identical to main: True` (the whole "- **Steps:**
   debug logging on; watch a `Tracker` control … `entries` attribute." block;
   the added drive/arm/unarm clause and its marker are gone). Section header
   stays **Writes: no.**
2. **F2 (P2) — CLOSED.** LC-R.5a-7 step 1 restored byte-identically
   ("Take the URL from the alert push and fetch it once in a browser on the
   LAN, …") — the fallback bell press and its marker are gone. Step 2 keeps
   the base actuation text verbatim ("Press the doorbell, then open the
   camera and the image entity in the HA dashboard.") with only the marker
   inserted ahead of it, and its self-revert text is now self-contained
   ("self-reverting: the bell stops; answer or let it time out") — no
   cross-reference to step 1 remains.
3. **F3 (P3) — CLOSED.** LC-I.G11-2 step 2's revert now reads "revert: return
   this instance to `auto` (the section's done-rule)". Correct against the
   section's own header — "**Writes: yes (HVAC mode writes; return every
   controller to `auto` when done).**" — and against the ground-rules safety
   bullet. The old "which step 3 does" was indeed wrong: step 3 runs `cool`
   on a cooling-capable instance and never touches the heating-capable
   instance of step 2.
4. **F4 (P4) — CLOSED.** Convention bullet reworded to "the actuating clause
   carries **[WRITE ON HARDWARE — what it does]** at the point of actuation"
   — "lead with" is gone. Measured placement: 53 markers lead their step,
   **13 sit mid-clause** (lines 576, 650, 655, 660, 662, 724, 750, 870, 890,
   988, 1170, 1334, 1407) — the new wording describes both, as claimed.
5. **F5 (P4) — CLOSED (declared).** The commit body carries the exception
   paragraph ("Exception recorded: F#31's Observe fail-branch keeps its
   marker … it is the only marker outside a **Steps:** block."). Both halves
   check out: a full-file scan confirms line 922 (F#31 Observe) is the only
   marker token not inside a `**Steps:**` block (LC-I.F9-4's line 1407 sits
   inside its Steps block), and the actuation text it marks — "send a raw `/`
   and `#` through the raw-command service and read back" — is verbatim in
   `main`'s F#31 Observe block; the only base-text change is the colon
   "second step:" → "second step —" as the marker parenthetical's joint.

## Whole-file scripted audit (marker-aware parser, run on HEAD)

- Full-text regex `\*\*\[WRITE\s+ON\s+HARDWARE(?:\s*—.*?)?\]\*\*` with
  newlines permitted inside the label — the four wrapped labels below are
  matched; a naive line grep sees only 63 of the 67 tokens.
- Every actuating step (100 steps/sub-steps, plus the Observe-block scan) is
  marked; every unmarked step is pure observation under the convention's own
  definition; every marker carries or the step prose carries a revert.
- No `Read-only:` label carries an actuation or a marker.

Exact lines of the four wrapped labels (open line and label continuation):

```
724:  - **Steps:** debug logging on; authenticate at the reader — **[WRITE ON
725:      HARDWARE — access is granted at the real reader; …
890:  - **Steps:** on the maintainer's house (sub-control lights enabled): **[WRITE
891:      ON HARDWARE — a lamp changes colour; …
1170:   … automation state before, during and after the move. **[WRITE ON
1171:     HARDWARE — the HA `Shade` one-shot moves the blind again; …
1334: - **Steps:** on an install running the legacy integration, **[WRITE ON
1335:   HARDWARE — a state change is fired physically/legacy-side …
```

## Token-level scan `main..HEAD` (check 3)

48 hunks in the runbook. Each hunk's −/+ sides were normalized (marker spans
stripped, "— that is the revert." stripped, `Read-only:`/`read-only first`
labels stripped, casefolded) and compared token-wise; 41 hunks are pure
marker/label edits. The 7 residual hunks are all marker-scope:

| hunk | residual | class |
|---|---|---|
| @@ -13,6 +13,13 | the new convention bullet (F4 reword lives here) | convention bullet ✓ |
| @@ -204 (F#4) | prose "First" replacing stripped label "Read-only first:"; trailing "." absorbed by "— that is the revert." | relabel + revert ✓ |
| @@ -340 (LC-R.5a-3) | trailing "." absorbed by "— that is the revert." | revert ✓ |
| @@ -534 (F#13) | "picker," → "picker —" (mid-clause marker joint) | marker joint ✓ |
| @@ -673 (F#21) | "reader;" → "reader —" (mid-clause marker joint) | marker joint ✓ |
| @@ -910 (F#34) | prose "First" replacing stripped label "read-only first:" | relabel ✓ |
| @@ -1306 (F9-4) | "( … )" added around the mid-sentence marker | marker joint ✓ |

No residual content drift. The F3 fix and LC-R.5a-7 step-2 revert rewording sit
inside marker spans; F1/F2's reverted regions generate no diff at all (byte-
identical restoration removes their hunks).

## Notes (not findings)

- The convention bullet's line-wrap now leaves "Pure observation keeps its" on
  its own source line — pure cosmetics, renders identically.
- LC-R.5a-12 step 2 ("Watch the entity through a restart and a network blip")
  stays unmarked — round-1 judgment call #4 (HA restart / network blip is not a
  device actuation) holds and is untouched by this commit.
- LC-R.5a-1 step 3's marker says "self-reverting as in step 2" — a forward-
  adjacent reference *within* the same marked section pattern round 1 already
  accepted (all six doorbell locations); unlike the withdrawn LC-R.5a-7 step-1
  case it references a marked step's own marker, so the revert text is reachable.

## Verdict

**MERGE-CANDIDATE.** All five findings CLOSED; no new findings; fix commit
scope-clean; audit counts reproduced independently (67 markers = 66 + 1 def,
66/66 reverts, 8 clean Read-only labels, 4 wrapped labels at 724/890/1170/1334).
