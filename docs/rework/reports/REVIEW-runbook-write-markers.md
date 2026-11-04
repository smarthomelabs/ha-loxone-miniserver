# REVIEW — docs/runbook-write-markers @ 07dd23d

**Verdict: NOT MERGED** — one P2 content-drift finding (two observation steps gained
new conditional actuation instructions beyond marking); everything else passes.
Fix path is ~4 lines; see F1.

Reviewer: reviewer subagent, 2026-11-04. Read-only work in `.wt/review-markers`
(detached from `07dd23d`, base `main` = `173f342`). No hardware contacted.

## Status block

| item | value |
|---|---|
| files changed `main..07dd23d` | `docs/live-checks/owner-runbook.md` only ✓ |
| `LIVE-CHECKS.md` diff | empty ✓ |
| check sections parsed | 65 (`##` sections, Part 1 → sweep) |
| step-level markers | **68** (67 in `**Steps:**` blocks across 65 marked steps — F#32 and LC-R.5a-13 carry two each — + 1 in F#31's `**Observe:**` fail-branch). The task's "64" is a line-based grep count; four markers wrap lines 726, 892, 1174, 1338 and are invisible to a naive line grep. |
| convention definition | 1 (ground rules, line 19) |
| sections with zero markers | 17 — F#16, F#19, F#23, LC-I.B1-1, LC-R.5a-8, LC-R.5a-11, LC-R.5a-14, LC-R.5a-16, LC-I.F7-2, LC-I.F9-3/5/6, LC-I.G10-1, #514, #501, #402, #466 — all confirmed pure observation (read dumps, read registries, watch pushes, confirm entities) ✓ |
| remaining `Read-only:` step labels | 8 (lines 443, 470, 519, 650, 1029, 1104, 1217, 1281) — none carries a marker or an actuation; the single verb hit is the accepted "write down" + watch-state exception in LC-R.5a-4 step 1 ✓ |
| markers with in-step revert/self-revert | **68/68** ✓ (two state it in the step prose, "— that is the revert": F#4 step 3, LC-R.5a-3 step 2 — satisfies the convention's "gives its exact revert") |
| marker vocabulary | 69/69 use `[WRITE ON HARDWARE — …]` em-dash form ✓ |
| redaction | no IPv4 in any added line; the file's only IPv4-shaped strings are the firmware `17.2.8.28` (lines 67, 1624), both pre-existing context ✓. No MAC/serial/token/credential text added ✓ |
| commit trailers `main..HEAD` | none (no `Co-Authored-By`/`Assisted-by`/`Signed-off-by`) ✓ |

## Trap classes — marked correctly?

- **HA "Schedule" preset** (F#32): verified against `docs/spec/entities/climate.md`
  §1 ("Returning to schedule … if overridden → `stopOverride`; if not overridden →
  `setOperatingMode/0` … from automatic-heating-only or automatic-cooling-only that
  also lifts the restriction"). Both markers match the spec exactly, including the
  restriction-lift warning and its app-side revert. ✓
- **Doorbell presses**: all six press locations marked and self-reverting
  (LC-R.5a-1 steps 2–3, F#17 intercom (b)–(c), LC-R.5a-7 steps 1–2). ✓
- **HA stop/pause** (F#14): marked, revert "press play". F#26 app pause-timer /
  device-offline marked with matching reverts. ✓
- **App-side heat sets**: F#4 step 2 (app drives HVAC), LC-I.G11-2 step 1 (heat
  from app), F#32 (app override), LC-I.G11-1 step 2 (app economy offset) — all
  marked with app-side reverts. ✓
- **Over-marking**: spot-checked 12 marked steps that read observationally
  (LC-I.F8-2, LC-I.F9-2/4, LC-R.5a-9 step 2 rocker, F#21, F#25, F#26, LC-R.5a-13
  step 1, LC-R.5a-15 setpoint attempts, F#5 step 1 [unmarked, correct],
  LC-R.5a-14 [unmarked], LC-I.G10-1 [unmarked]). Every marked step contains or
  strictly implies an actuation under the convention's general rule ("moves or
  changes a device"); LC-I.F8-2's activation is implied by "across the two
  activations" and is the point of the marker. No pure-observation marker found.

## Judgment calls (runner's four)

1. **LC-I.F8-2 marked despite "Writes: no"** — **AGREE.** The section's own
   parenthetical concedes "you mix moods in the app"; activating moods is "an action
   taken in the Loxone app", a write under the convention, and the new bullet states
   "a *Writes:* line never downgrades a marked step" — this exact case, pre-covered.
2. **LC-I.F9-2 / F9-4 marked (no variant precedent)** — **AGREE.** F9-2 disables
   the NFC part in Config and reboots the reader — that changes a device (the
   offline-bit behaviour is the probe itself); F9-4's self-test sounds a real
   detector. The convention's general clause governs regardless of the four-item
   example list, and both section headers already declared these acts owner-side.
   No precedent needed; the convention bullet defines the vocabulary in-file.
3. **#466 unmarked** — **AGREE.** Its own step commands only "confirm the full
   entity set exists" (observation); every actuation it triggers by reference lives
   in F#17 intercom (a)–(e), each individually marked. Marking #466 would
   double-mark and wrongly suggest new commands in a sweep row.
4. **#514 / LC-R.5a-12 restarts unmarked** — **AGREE.** #514 commands nothing
   ("let a token expire as it normally would" — passive). LC-R.5a-12 steps 1–2
   restart **HA** and blip the network — neither moves or changes a device (not in
   the four classes, not under the general clause); the only hardware-touching step
   (arm) is marked. Consistent with the contrast that Miniserver/reader restarts
   (#475, #486/#457/#487, F9-2) **are** marked — they take devices down. Note:
   LC-R.5a-12 step 2's bare "a restart" is ambiguous; in context it is the HA
   restart of step 1.

## Findings

- **[F1 · P2] F#17 sensor (Tracker entries) — new actuation instruction added to a
  pure-observation step.** Base text: "watch a `Tracker` control … while its
  tracked items change; compare the raw `entries` message" — observation only,
  section header "**Writes: no.**" (unchanged). The branch appends "(drive them if
  they do not change on their own — **[WRITE … arms/unarms whatever feeds the
  tracker]**)" — a *new instruction to arm/unarm an alarm system* inside a check
  whose header still says Writes: no, and it contradicts the commit's own claim
  ("relabelled, not reworded; observation branches … untouched").
  **Fix:** delete the parenthetical and leave the step unmarked (tracked items
  change on their own during a normal day; if they do not, the owner can borrow the
  already-marked F#17/intercom passes), **or** the owner explicitly accepts the
  conditional drive and the header becomes "**Writes: conditional (only if the
  tracker is quiet — arm/unarm a zone; restore afterwards)**". Owner's call; do not
  merge the current silent middle.
- **[F2 · P2] LC-R.5a-7 step 1 — same pattern, smaller.** Base: "Take the URL from
  the alert push and fetch it once in a browser". Branch adds "(no fresh push in
  the log? press the bell once — [WRITE …])" — a new conditional actuation on a
  step that base left purely observational (header "Writes: no"). The header's
  parenthetical "(press the physical bell…)" already anticipates pressing at the
  owner's discretion, so the *marker* on step 2 is right; but step 1's fallback is
  new content. **Fix:** same two options as F1; here the cheapest is rewording to a
  pointer — "(need a fresh push? use the marked bell press in step 2 first)".
- **[F3 · P3] LC-I.G11-2 step 2's revert points at the wrong step.** Marker says
  revert is "back to `auto`, which step 3 does", but step 3 runs `cool` on a
  *cooling-capable* instance and returns *that* one to `auto`; a heat-only instance
  used in step 2 is never returned (it stays on manual `heat`, code 4) unless the
  unit does both. The section rule already says "return every controller to `auto`
  when done". **Fix:** step 2 marker → "revert: return this instance to `auto`
  (the section's done-rule)".
- **[F4 · P4] Convention bullet says the step "leads with" the marker; ~13 markers
  sit mid-sentence** at the actuation clause (e.g. F#21 "…authenticate at the
  reader — [WRITE…]", F#22 "on a configured block: [WRITE…]", F#32/LC-R.5a-13
  second markers, the two parenthetical markers of F1/F2). Placing the marker where
  the write happens is arguably better UX, but the bullet's wording does not
  describe the file as used. **Fix (if F1/F2 remove the parentheticals):** amend the
  bullet to "marks the actuating clause (at its start)".
- **[F5 · P4] F#31's fail-branch write is marked inside `**Observe:**`**
  ("the Fail branch here has a second step — [WRITE …] — send a raw `/` and `#`").
  Marking that write is right (it commands a raw-command service); it contradicts
  the commit message's "observation branches … untouched" and lives outside the
  `**Steps:**` block. Harmless; mention in the accept-or-fix pass.

## What was verified clean

- Every one of the 49 diff hunks scanned: all other changes are marker insertion,
  revert clauses, `Read-only:` relabels of steps that always contained app/HA
  actuations (F#4 s2, LC-R.5a-3 s1, LC-R.5a-5 s1, LC-R.5a-6 s1, LC-R.5a-13
  controller-master s1, F#13 s1, F#12-style gate-stop lead-in), and punctuation at
  marker seams. A token-level loss check (removed-side tokens vs added-side,
  markers stripped) shows nothing dropped except the intentionally removed
  `Read-only` labels and punctuation variants.
- Section `Writes:` lines, Goals, Records and Unblocks are byte-identical except
  the marker-adjacent punctuation noted in F5.
- LC-R.5a-7 step 2, F#24 (windows end closed/locked), F#17 intercom (a)–(e)
  (strike one-pulse self-revert, "never hold it on"; mute toggle-back), F#33/#512
  alarm arming (immediate disarm + option restore, test user, no credential text),
  LC-I.F7-3 (NFC auth momentary + "switch the state change back", redaction note
  intact), F9-2 (re-enable NFC part), F#31 (original text restored; marker also
  covers the Config-edit half) — all correct trap handling.

## Non-vacuity / method

Audit was scripted (section/step parser + marker-span revert regex + token-loss
diff check), then every flagged line re-read by hand; the 17 zero-marker sections
and the four judgment calls were each confirmed against the file text and
`climate.md` §1. Parser quirks (line-wrapped markers, markers on the
`**Steps:**` line itself) were re-verified with a whole-file regex, which is the
source of the 68-marker count.
