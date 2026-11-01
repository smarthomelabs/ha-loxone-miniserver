# WP-B.13: binary_sensor (InfoOnlyDigital, presence, smoke, window contacts, locks)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.13-binary-sensor` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.10 (merged); reads B.12's report for Wallbox2/PowerUnit binary states if B.12 merged first |
| Runs in parallel with | all other platform WPs |
| Size | M (≈ 1.5 days) |
| Owner | none (no InfoOnlyDigital, SmokeAlarm, PresenceDetector or WindowMonitor in the house); volunteers for F#16, F#23, F#24 |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.13 -b wp/B.13-binary-sensor main
cd ~/github/wt/ha-loxone-miniserver-B.13
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §3.2 (WindowMonitor), §3.5 (SmokeAlarm,
PresenceDetector), §3.7 (InfoOnlyDigital), §4 "Locks", §5 M8, S6;
`F#16`, `F#24` and `LC-R.5a-16` (unknown until the first value, the decoding of a
window monitor, the word set a digital state can arrive in).

## Goal

1. The 8 binary sensors in the frozen identity list reappear with identical
   unique ids and entity ids.
2. Every binary sensor is `unknown` (`is_on is None`) until its first
   value; one pure parser (A.9 `digital_value_is_on`): numbers `> 0` on;
   numeric strings as numbers (`"0"`, `"0.0"` off); `"on"`/`"off"` any
   case; anything else keeps the previous state. No override of HA's final
   `state` property.
3. InfoOnlyDigital device class from the inference table in `binary_sensor.md` §3
   (details `text.on/off` labels, category; `F#16` open).
4. PresenceDetector occupancy (`active`); the Ventilation presence state
   becomes a **binary_sensor** with unique id
   `2d646464-7265-9c005-4cff-0526a55d76f4` on the Ventilation's device
   (a legacy version put it on the fan platform; B.10 declares the old
   `fan.…_presence` entity id as a parity exception; the new entity id is
   whatever HA derives, document it).
5. SmokeAlarm: a primary binary sensor (`smoke`, `binary_sensor.md` §1) plus, new,
   cause-specific sensors from `alarmCause` bits (smoke / water /
   temperature / arc) as `smoke`, `moisture`, `heat`, `problem` device
   classes, unique ids `<uuidAction>-cause_<name>` (new format; add the
   builder to `unique_ids.py` only if B.5 left an extension point, else
   put it in this module and say so).
6. Window contacts (`<contact uuid>-window`, device class window, on when
   tilted or open) and lock sensors (`<contact uuid>-lock`, device class
   lock, on = unlocked, only when the monitor reports lock bits), as
   `binary_sensor.md` §4 says.
7. A diagnostic, disabled-by-default "locked" binary sensor per lockable
   control (`details.jLockable`), reason as attribute (R4 §4 "Locks"); new
   id `<uuidAction>-locked`. Decide with B.5's lock handling; if B.5
   already exposes locks as attributes only, ship the sensor and say so.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/binary_sensor.md` — inventory, the on semantics (which shared
  decoder rule applies), device-class inference, the window-monitor contacts,
  attributes.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.
### Code from earlier WPs

`aioloxone.controls.inputs` (InfoOnlyDigital), `.security`
(PresenceDetector, SmokeAlarm cause bits), `.shading` (WindowMonitor
bitmask, contacts), `.climate` (Ventilation presence state),
`aioloxone.structure` (jLocked, restrictions); B.5 `devices.py`
(window-contact device), `entity.py`; `binary_sensor.py` stub; B.3 harness.

## Deliverables

- `custom_components/loxone_miniserver/binary_sensor.py`: `SCHEMAS`,
  `PARALLEL_UPDATES = 0`.
- `strings/en/binary_sensor.json` (names: Contact, Lock, cause sensors,
  Locked), `icons/binary_sensor.json` if needed.
- `tests/platforms/test_binary_sensor.py` + snapshot; overlay
  `tests/fixtures/controls/B.13.json` (SmokeAlarm with `alarmCause`, a
  lockable control).
- Delete `tests/parity/pending/binary_sensor.txt`.

## Parity target (domain `binary_sensor`: 8)

| Pattern | Count |
|---|---|
| `<contact uuid>-window` (3 Window-contact devices + 1 InfoOnlyDigital `Main Door` "Contact") | 4 |
| `<uuidAction>` InfoOnlyDigital (`Breaker 1`, `Main Door`) | 2 |
| `<uuidAction>` SmokeAlarm | 1 |
| `<uuidAction>` PresenceDetector | 1 |

Plus the Ventilation presence (unique id carried over, new domain) and the
new ids from Goal 5 and 7.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Unknown until first value; string/number parsing | [O]/[I] | `foundation.md` §7, upstream `127f42a` | A.9 `digital_value_is_on` | `LC-R.5a-16` |
| InfoOnlyDigital device-class inference | [I] | `binary_sensor.md` §3, upstream #402 | A.9 `infer_digital_device_class` | F#16 |
| Window bitmask, lock only with lock bits | [D] | R4 §3.2, F#24 | A.10 | F#24 |
| SmokeAlarm `alarmCause` bits | [D] v17 | R4 §3.5 | A.10 `smoke_causes` | LC-B.13-1 (volunteer, test alarm) |
| PresenceDetector `active` | [D] | R4 §3.5 | A.10 | – |
| `jLocked` `{locked 0/1/2, reason}` | [D] v16+ | R4 §2.9 | A.8 | F#28 |

## Tests

- Parity: 8 ids and entity ids; Ventilation presence now in
  `binary_sensor` with the carried unique id.
- Unknown before first value, then on/off for numbers, `"0"`, `"1"`,
  `"On"`, `"off"`, `""` (keeps previous).
- Device class inference cases from `binary_sensor.md` §3, one per keyword table
  entry plus a labelled control that must stay classless.
- Window contact: tilted/open on, closed off; lock sensor only when lock
  bits are present.
- Smoke causes: each bit sets its sensor.
- Locked sensor: `jLocked` JSON with reason → on, attribute reason.
- Snapshot.
- **Non-vacuity:** start with `off` instead of unknown; read `"0"` as on;
  create the lock sensor without lock bits; record failing tests.

## Documentation

CHANGELOG (Ventilation presence moves from `fan` to `binary_sensor`;
smoke causes); `LIVE-CHECKS.md` carry F#16, F#24, F#28; add LC-B.13-1.

## Out of scope

Window-monitor counters and position sensors (B.11), Jalousie safety /
problem sensors (post-1.0 unless trivial: list them as follow-ups), alarm
level (B.20/B.16), Wallbox2/PowerUnit binary states unless B.12 already
merged and listed them (then add them here with evidence).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(binary_sensor): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

No `Signed-off-by`.

## Verification

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
```

## Report

README §4.8, plus the new unique-id formats you introduced (for B.5's
`unique_ids.py` table and the takeover docs) and the new entity id of the
Ventilation presence sensor.
