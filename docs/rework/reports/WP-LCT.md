# WP-LCT — owner session plan for the open live checks (docs only)

Role: docs-writer. Branch `wp/LC-triage`, base `03a6424`. Date: 2026-12-29.

## What was written

- `docs/live-checks/session-plan.md` (new): the open checks of the brief's named
  groups — the open `F#4`–`F#34` rows, `LC-I.B1-1`, and the WP-R.5a sweep —
  sorted into 14 sessions of about 20 minutes. Every check gets one table row:
  id, what it verifies, kind (OBSERVE / COMMAND), hardware needed (control
  type only), the exact steps, what confirms / refutes, and the core PR or
  platform it unblocks (mapped from `docs/core/export-map.yaml` PR titles via
  each check's owning platform; where the map says nothing, the platform is
  named). Sessions run OBSERVE first, then COMMAND grouped by control type,
  safest first (lights, then switches/status/text, presence/message centre,
  media, buttons, climate, ventilation, intercom, windows/blinds, gate,
  alarm/access last). Rows needing hardware the house may not have are marked
  "skip if absent".
- `LIVE-CHECKS.md`: one line added to the intro pointing to the plan. The
  `git diff` shows only that added line — no existing check text or id was
  changed.
- Every step in the plan follows from the check text in `LIVE-CHECKS.md` or
  `docs/live-checks/owner-runbook.md`; no behaviour was invented. Unclear
  points are listed under Questions below instead of guessed.

## Counts

42 rows total. Per kind: **9 OBSERVE** (sessions 1–2), **33 COMMAND**
(sessions 3–14).

Per session:

| Session | Rows | Kind |
|---|---|---|
| 1 — Observe: quick looks in Home Assistant | 5 | all OBSERVE |
| 2 — Observe: structure and naming review | 4 | all OBSERVE |
| 3 — Command: light pickers | 2 | COMMAND |
| 4 — Command: light controllers and scenes | 3 | COMMAND |
| 5 — Command: switches, status, text | 3 | COMMAND |
| 6 — Command: presence and message centre | 2 | COMMAND |
| 7 — Command: media player | 5 | COMMAND (all skip if absent) |
| 8 — Command: buttons and rockers | 2 | COMMAND |
| 9 — Command: climate | 5 | COMMAND (mostly skip if absent) |
| 10 — Command: ventilation | 1 | COMMAND |
| 11 — Command: intercom | 3 | COMMAND (all skip if absent) |
| 12 — Command: windows and blinds | 2 | COMMAND |
| 13 — Command: gate | 2 | COMMAND |
| 14 — Command: alarm and access | 3 | COMMAND |

## Classification

Rule used, from the brief's definitions: OBSERVE means the owner only looks at
states, attributes, logs, dumps or registries; COMMAND means a step changes
hardware state — a Home Assistant action, a Loxone app action, or a physical
actuation (pressing the bell, tapping a tag, operating a window).

No check was left unclassified. Borderline calls, disclosed here so they can
be overruled:

- `F#21`, `LC-R.5a-1`, `LC-R.5a-7` — classified COMMAND because the owner
  physically presses the bell / authenticates at the reader (the runbook's own
  ground rules call a physical press at the doorbell or a reader a write),
  although the runbook section headers say "Writes: no" for the HA side.
- `F#24` — COMMAND: the owner physically opens/tilts/closes a window and
  operates a lockable door.
- `F#25`, `F#26`, `LC-R.5a-10` — COMMAND: the steps require app-side actions
  (change a status, force an override reason, trigger message-centre entries).
- `LC-R.5a-12` — COMMAND: the steps include arming an alarm.
- `F#17` (sensor) — kept OBSERVE: the tracked items change on their own; the
  owner only compares the raw payload with the sensor attribute.

## Scope notes

- `LC-R.5a-17` is retired (the library's `LC-F.12-1` carries the question) —
  excluded.
- The regression-sweep rows (#475, #491, #514, #486/#457/#487, #413, #501,
  #512, #402, #466) are release-candidate confirmations, not open check
  entries — not in the plan.
- Partly-open rows carry only their remaining halves in the plan: `F#22` /
  `LC-R.5a-6` (a populated `sceneList`), `F#29` (mood 777 "bright" on one
  controller), `LC-R.5a-3` (the physical stop and the app-stop step), `LC-R.5a-8`
  (the raw id spelling), `F#19` (the four non-meter types), `F#30` (the
  TunableWhite half), `LC-R.5a-5` (the HA position write stays gated on the
  verified flag; the observation runs today).
- Bundles kept together as the entries ask: `F#22` with `LC-R.5a-6`
  (session 4), `F#18` with `LC-R.5a-9` (session 8).

## Gates

Run in this session, real output:

```
$ uv run --frozen pytest -q -p no:cacheprovider tests/docs
14 passed, 5 warnings in 3.26s

$ uv run --frozen prek run --all-files
check yaml ... Passed
check json ... Passed
check toml ... Passed
check for broken symlinks ... Passed
check for added large files ... Passed
detect private key ... Passed
fix end of files ... Passed
trim trailing whitespace ... Passed
ruff check ... Passed
ruff format ... Passed
Detect hardcoded secrets ... Passed
mypy --strict ... Passed
protected files (owner-only list, licence, policy, released CHANGELOG) ... Passed
aioloxone uv source stays ../aioloxone ... Passed
guard parity (scripts/guard/* against PARITY.sha256) ... Passed
agent files in sync with AGENTS.md ... Passed
agent files meta test ... Passed
custom build generated from integration/ + custom/overlay/ ... Passed
pytest (fast subset, no network) ... Passed
PREK_EXIT=0
```

`git status` after the gates shows only the intended changes (`M
LIVE-CHECKS.md`, `?? docs/live-checks/session-plan.md`, plus this report); no
hook modified any file. The full `uv run --frozen pytest` suite was not run:
the brief names the two gates above for this docs-only work package, and the
change touches no Python.

## Questions

**Q1 — scope.** The brief names "all open checks, F#4 to F#34, LC-I.B1-1 and
the WP-R.5a sweep" (42 open rows; the plan covers exactly these).
`LIVE-CHECKS.md` also carries further open entries outside those groups:
`LC-I.B4-1`, `LC-I.F7-2`, `LC-I.F7-3`, `LC-I.F8-3`, `LC-I.F9-1`…`F9-6`,
`LC-I.G10-1`, `LC-I.G11-1`, `LC-I.G11-2`, `LC-I.I1-1`, `LC-I.I1-2`,
`LC-I.B29-1`, `LC-I.B29-2`, `LC-B.7-1`, `LC-B.13-1/2/3`, `LC-B.14-1`,
`LC-B.15-1`, `LC-B.16-1/2`, `LC-B.18-1`, `LC-B.19-1`, `LC-B.20-1`,
`LC-B.21-1/2/3`, `LC-B.22-1/2/3`, `LC-B.23-1`, `LC-B.25-1/2`, `LC-B.27-1`,
`LC-C.1-1`, `LC-C.3-1`, `LC-C.3-2`, `LC-C.6-1`, plus the WP-B.10 `LC-A.11-6`
integration-side steps. Most are volunteer-only (another house), gated on
library work, or post-takeover, so they cannot run in an owner session at the
house. Options: (a) keep this plan to the named groups — what was done;
(b) a follow-up work package adds a second plan part for the remaining open
entries. Cost of (b): many rows the owner cannot run in person, and the
"skip if absent" mechanism does not fit volunteer-only checks. Recommendation:
(a) now; (b) only if the owner wants volunteer-check tracking in the same
document.

**Q2 — kind rule.** If COMMAND was meant as Home-Assistant-commands-only
(app-side and physical actuations counting as OBSERVE), the borderline rows
listed under Classification move sessions. Recommendation: keep the actuation
rule — it matches the brief's "only look at states/attributes/logs"
definition and the runbook's ground rules.

## Round 2

Role: docs-writer. Fix round for review r1 (verdict FIX FIRST), findings 1-11,
approved by the owner on 2026-12-29 with the Q1 answer (list the unplanned
open entries with reasons; state the exact coverage). Head before this round:
3e53ab8.

### What changed

- `docs/live-checks/session-plan.md`: findings 1-11 fixed (table below).
  Sessions renumbered so every row that moves a cover, blind or gate, or
  unlocks or arms a door, intercom, alarm or secured control, sits in the last
  sessions (10-14) and carries a bold first-line warning of what physically
  happens. Ground rules now state what the debug log really holds (outgoing
  commands only) and name `aioloxone raw` as the read-only way to watch pushed
  states; the **gated on …** and **ask before running** row markers are defined
  there. A final "Not yet planned" section lists the other 41 open entries by
  id with one reason each; the first line states the exact coverage.
- `LIVE-CHECKS.md`: the pointer line now states the exact coverage ("42 of the
  83 open checks … the other 41 are listed at the end of that plan"). No check
  text or id was changed.

### Finding → what changed (rows)

| # | Finding (review r1) | What changed |
|---|---|---|
| 1 | LC-R.5a-12 did not name the arm and dropped LC-B.20-1's precautions | Session 14 header now carries the LC-B.20-1 precautions (app open and logged in as the abort path, household and neighbour warning, alarm-receiving centre pre-notified or disconnected, disarm before finishing). LC-R.5a-12 row names **Arm home**, never Arm away, and adds the `arming` / `armed_at` observation with the during-exit-delay disarm. F#33 keeps Arm away (its entry requires it) and carries the motion warning itself |
| 2 | Rows told the owner to do things the shipped integration cannot do | F#4: read side kept, HA write half marked gated on `LEGACY_ROOM_CONTROLLER_VERIFIED` (`climate.py:100`). F#5, F#6, F#7: app-side halves kept, HA halves marked ask-before-running (no `TURN_ON`/`TURN_OFF`, `VOLUME_MUTE`, `SELECT_SOURCE` — `media_player.py`). LC-R.5a-4: observe half kept; `tts` and external-volume halves ask-before-running (action not registered until the check passes; `VOLUME_SET` withheld — `media_player.py`). F#22: rewritten to the shipped on/off authority observation; no colour-write or Scene-select step (`light.py` on/off only; `select.py` read-only). LC-R.5a-6: observe half kept, write half ask-before-running (no entity sends either write; `red/50` was a no-op). LC-R.5a-2: app override is the usable path; the entry's presence action does not exist — ask-before-running. LC-R.5a-7: URL-fetch and camera halves kept; image half gated on LC-B.22-3 (blocked, no image platform) and ask-before-running. LC-R.5a-18: the "needs a climate build" caveat removed — `climate.py` ships AC mode writes (`LoxoneAcControl`) |
| 3 | The debug log does not show pushed values | Ground rules state the log records outgoing commands only (§WP-B.21) and name `aioloxone raw` for raw pushed states. Rows fixed: F#17 (sensor), LC-R.5a-16, LC-R.5a-14, F#5, F#21. The original entries share this error — flagged under Questions, not edited here |
| 4 | F#21 tested the superseded trigger | Row rewritten per the entry's WP-B.11 / WP-B.16 notes: "Last access" (`historyDate`) marks the tap, "Codes last changed" (`codeDate`) must not move, the first value after connecting fires nothing; the owner steps are the WP-B.16 ones (one event per tap with at most a `user` attribute, code edits fire nothing, a restart fires nothing, the first tap after a restart fires exactly one). No sensor is called "Code Date" — the row names the two real sensors |
| 5 | LC-R.5a-3 left out its open question | Row leads with "stand at the unit and note whether the fans physically stop", adds `mode` to the read-back and the `activeTimerProfile` −2 precondition with the running-profile restore note; the 2026-11-20 read-backs are named as settled |
| 6 | LC-R.5a-5 named a state the Gate does not have | Row uses `position` (0 = closed, 1 = open; `actualPosition` is not a Gate state per the WP-B.8 note) and ends with the gate closed |
| 7 | F#18 / LC-R.5a-9 could move a blind, four sessions before covers, with no warning | The buttons-and-rockers session moved next to windows and blinds (now session 11); both rows carry a bold first-line warning, what to watch (the target keeps moving after the press) and how to stop it (Loxone app stop or the opposite direction); the session header says to prefer a lamp or scene output |
| 8 | F#17 (intercom) risk marks | Step (a) (door strike) moved to session 14 as its own row with a bold warning and "stand at the door, check that it re-locks"; step (b) now offers the reconnect and flags that a Miniserver reboot interrupts the whole house; step (e) is disclosed in the row as takeover work, not run in this plan |
| 9 | F#19 had a superseded pass result | Row replaced with the remaining question — real `states`/`details` against the v17 per-type lists, format keys included — marked volunteer-only, noting WP-B.12 settled the no-registers half |
| 10 | F#29 repeated the whole check | Row reduced to the one open half: a plain turn-on lights the room bright on the one controller whose circuit stayed dark under 777; the confirmed halves (off mood 778, `changeTo/777`, manual mode) are named as confirmed, not re-run |
| 11 | Pointer and first line overstated coverage | First line and the `LIVE-CHECKS.md` pointer now state "42 of the 83 open entries"; the final "Not yet planned" section lists the other 41 by id, grouped by reason (owner-runnable, left for a follow-up plan; volunteer-only; post-takeover; gated on library work; blocked on this house's Miniserver), with notes on LC-B.25-2 (partly run) and the library's LC-A.11-6 integration steps |

### Counts after the fix

42 checks, 43 rows (F#17 intercom is split across sessions 10 and 14 per
finding 8). Sessions: 1-2 OBSERVE; 3-7 command (light pickers, light
controllers and scenes, switches/status/text, presence and message centre,
media player); 8 climate; 9 ventilation; 10 intercom; 11 buttons and rockers;
12 windows and blinds; 13 gate; 14 alarm and access. Every row that moves a
cover, blind or gate, or unlocks or arms a door, intercom, alarm or secured
control, sits in sessions 10-14 and carries a bold first-line warning.

### Gates

Run in this session, real output:

```
$ uv run --frozen pytest -q -p no:cacheprovider tests/docs
14 passed, 5 warnings in 2.70s

$ uv run --frozen prek run --all-files
check yaml ... Passed
check json ... Passed
check toml ... Passed
check for broken symlinks ... Passed
check for added large files ... Passed
detect private key ... Passed
fix end of files ... Passed
trim trailing whitespace ... Passed
ruff check ... Passed
ruff format ... Passed
Detect hardcoded secrets ... Passed
mypy --strict ... Passed
protected files (owner-only list, licence, policy, released CHANGELOG) ... Passed
aioloxone uv source stays ../aioloxone ... Passed
guard parity (scripts/guard/* against PARITY.sha256) ... Passed
agent files in sync with AGENTS.md ... Passed
agent files meta test ... Passed
custom build generated from integration/ + custom/overlay/ ... Passed
pytest (fast subset, no network) ... Passed
PREK_EXIT=0
```

`git status` after the gates shows only the intended changes (`M
LIVE-CHECKS.md`, `M docs/live-checks/session-plan.md`, plus this report); no
hook modified any file. The full `uv run --frozen pytest` suite was not run:
the brief names the two gates above for this docs-only round, and the change
touches no Python.

### Questions for the orchestrator

1. **Raw-command probing.** The HA halves of F#5, F#6, F#7 and LC-R.5a-4
   cannot run as the entries write them (features not advertised, action not
   registered). The raw `send_command` action exists in `services.yaml` and
   could probe candidate command words on hardware — but which word to probe
   is exactly what those checks ask, so no row names it. A ruling is needed
   before any row cites it.
2. **The original entries share the debug-log error** (finding 3): several
   entries in `LIVE-CHECKS.md` still say "watch the debug log" for pushed
   values. Per the review they are not edited in this package; flagging here.
3. **Minor findings 12-19 of review r1 are not addressed** — the brief scoped
   this round to findings 1-11. They remain open for a later round: F#30
   prerequisite and restore step, F#32 split result, F#33 restore steps,
   F#17 (sensor) event half, LC-R.5a-11 enabled-by-default step, LC-R.5a-10
   `changed`-epoch decision, LC-R.5a-14 background marking, LC-R.5a-15
   immediate restore, "action" wording and cell style. Finding 19 is noted
   here: LC-B.25-2 is **partly run** (restart step PASS on 2026-11-20; the
   deploy and overnight steps were not run), not open — the round-1 Q1 above
   listed it as open.
