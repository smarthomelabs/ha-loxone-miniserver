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
