# WP-B.10: fan (Ventilation, rebuilt on `setTimer`) and ClimateController

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.10-fan` off `main` |
| Depends on | WP-B.5, WP-A.11 (merged) |
| Runs in parallel with | all other platform WPs (B.11 owns the Ventilation sub-sensors, B.13 its presence binary sensor, B.15 the filter-acknowledge button) |
| Size | M (≈ 1.5 days) |
| Owner | hardware, after merge: `LC-B.10-1..3` on the house's Ventilation. These **write**; the owner runs them with explicit permission. |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.10 -b wp/B.10-fan main
cd ~/github/wt/ha-loxone-miniserver-B.10
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §1 item 1, §3.3 (Ventilation,
ClimateController), §5 M1, M2; `LIVE-CHECKS.md` rows
"CONFIRMED 2026-09-13: ventilation preset/speed model … is wrong on
hardware" and #2, #3.

## Goal

**Redesign, do not reproduce.** The legacy fan entity was verified broken on
hardware: `setMode` does nothing; speed is a self-reverting `setTimer`
override; presets are `timerProfiles` (R1 §3.2).

1. Ventilation `fan` entity: `percentage` from `speed`; setting a
   percentage sends `setTimer/{interval}/{speed}/{modeId}/{profileIdx}`
   (interval from an option or a documented default; write the choice in
   an ADR); preset modes = the names of `details.timerProfiles` plus
   "automatic" (= `setTimer/0`); current preset from `activeTimerProfile`;
   `ventReason` and `overwriteUntil` as attributes (or leave them to
   B.11 as sensors and say so); off only if the control documents it,
   otherwise no `TURN_OFF` feature.
2. ClimateController (and ClimateControllerUS) belongs to HVAC: decide
   here whether it stays a summary **sensor** (parity, owned by
   B.11) or gets a `select` for `autoMode` (post-1.0, S14). Default: leave
   the sensor to B.11, ship nothing on the fan platform for it, record the
   decision in the ADR.
3. **Parity break to declare:** the legacy integration added a Ventilation presence
   `LoxoneDigitalSensor` through the **fan** platform's
   `async_add_entities` (`fan.py:137-150`), so the registry holds a
   `fan.kitchen_kitchen_ventilation_presence` entity (unique id = the
   `presence` state uuid `2d646464-7265-9c005-4cff-0526a55d76f4`) that is
   really a binary sensor. The new integration creates it as a
   `binary_sensor` (B.13). Because the entity domain changes, the entity
   id cannot be kept: add it to `tests/parity/declared_exceptions/fan.yaml`
   (`unique_id`, `legacy_entity_id`, `reason`, `replacement`) and the
   takeover "not continued" list consumes that file (C.3/C.7). Sub-sensors
   for humidity, air quality and temperature (`fan.py:151-194`) were added
   the same way; they are not in the fixture snapshot, but list the rule.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/fan.md` — what a ventilation control actually is, speed,
  presets, on and off, the diagnostics attributes. The spec already records the two
  live-check results that made the old design wrong (`F#2`, `F#3`), and
  `LC-R.5a-3` is blocking for the off/stop commands.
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

`aioloxone.controls.climate.Ventilation` (A.11: typed states `speed`,
`mode`, `activeTimerProfile`, `ventReason`, `overwriteUntil`, timer
profiles, `command_timer` / `command_preset` / `command_automatic`), B.5 modules,
`fan.py` stub, B.3 harness.

## Deliverables

- `custom_components/loxone_miniserver/fan.py`: `SCHEMAS`, entity class,
  `PARALLEL_UPDATES = 1` (or `0` per B.5).
- `strings/en/fan.json` (preset "automatic", exceptions); `icons/fan.json`.
- `tests/platforms/test_fan.py` + snapshot; `tests/fixtures/controls/B.10.json`
  with a Ventilation carrying `timerProfiles` in the v17 shape (synthetic;
  shape from the Structure File, never from the private structure file).
- `tests/parity/declared_exceptions/fan.yaml` (create the directory if
  B.5 did not; one file per platform avoids conflicts).
- Delete `tests/parity/pending/fan.txt` once the primary id is produced and
  the presence id is declared.
- `docs/decisions/B.10-ventilation-model.md`.

## Parity target (domain `fan`: 2)

`63746c3a-01ac-9746-ffff-8656e2056656000172` (Ventilation, `<uuidAction>`,
reproduced) and `2d646464-7265-9c005-4cff-0526a55d76f4` (presence state
uuid, **declared exception**, re-created as `binary_sensor` by B.13).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `setTimer/{interval}/{speed}/{modeId}/{profileIdx}`; `setTimer/0` = back to automatic | [D] v17 | R4 §1 item 1, §3.3 | A.11 builders | LC-B.10-1 (speed via timer, read back `speed`, reverts after interval) |
| `setMode` has no effect | [O] negative | `F#2` (CONFIRMED 2026-09-13) | removed | – |
| Presets are `timerProfiles` | [D] | R4 §3.3 | A.11 | LC-B.10-2 (preset → `activeTimerProfile`) |
| Default interval for a percentage change | [I] | `fan.md` §2 (an hour is a guess) | named constant + ADR | LC-B.10-3 |

## Tests

- Unknown percentage and preset before the first values.
- `fan.set_percentage` 60 sends the `setTimer` string from the helper;
  state changes only when the fake pushes `speed`.
- `fan.set_preset_mode` with a profile name sends its index; "automatic"
  sends `setTimer/0`.
- No `setMode` is ever sent (assert on `sent_commands`).
- Parity: primary id reproduced; presence id listed in
  `declared_exceptions/fan.yaml` and **not** created on the fan platform.
- Snapshot.
- **Non-vacuity:** reintroduce `ventilation_set_mode_command` for presets;
  reintroduce the binary sensor on the fan platform; record failing tests.

## Documentation

CHANGELOG (ventilation works again; presence moves to `binary_sensor`,
entity id changes); `LIVE-CHECKS.md` close-out pointer for F#2/F#3 and
LC-B.10-1..3; the ADR.

## Out of scope

Ventilation sub-sensors (B.11), presence binary sensor (B.13), filter
acknowledge button (B.15), presence/absence min/max numbers (B.18 or
post-1.0), ClimateController controls (post-1.0).

## Rules

- **Use the names the library ships** (night-report N6): the ventilation command
  builders are `command_timer` and `command_automatic` — there is no
  `set_timer()` or `automatic()`, and no `ventilation_set_timer_command` either.
  Check the shipped exports (`git -C ~/github/aioloxone show main:src/aioloxone/controls/climate.py`
  and its `docs/spec/`) rather than a name from an older prompt; if a builder this
  package needs is missing, report the gap instead of inventing a call.
- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(fan): …`; no AI attribution trailers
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

README §4.8, plus the exact live-check steps for the house's
Ventilation (what to set, what to read back, how long to wait for the
revert) and the declared-exception entries.
