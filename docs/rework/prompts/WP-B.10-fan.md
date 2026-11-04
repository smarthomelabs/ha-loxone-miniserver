# WP-B.10: fan (Ventilation, rebuilt on `setTimer`) and ClimateController

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.10-fan` off `main` |
| Depends on | WP-B.5, WP-A.11 (merged) |
| Runs in parallel with | all other platform WPs (B.11 owns the Ventilation sub-sensors, B.13 its presence binary sensor, B.15 the filter-acknowledge button) |
| Size | M (≈ 1.5 days) |
| Owner | hardware, after merge: `LC-R.5a-3` (durable stop) and `LC-A.11-6`
(profile selection) on the house's Ventilation. These **write**; the owner runs
them with explicit permission. |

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

**Redesign, do not reproduce.** The old fan behaviour was confirmed wrong on
hardware (`F#2`: the mode command does nothing; `F#3`: speed is a
self-reverting timed override) and the corrected model is in `fan.md` §1–§4.

1. Ventilation `fan` entity per `fan.md`: `percentage` is the `speed` state
   (0–100, `ventilation_speed(raw)` → int or `None`, unknown before the first
   report); a percentage write is a **timed override**
   `Ventilation.command_timer(interval_seconds, speed_percent, mode_id, profile_index)`
   — `setTimer/{interval}/{speed}/{modeId}/-1` — where `{interval}` is the
   registered entry option `fan_override_duration` (`storage-layout.md` §1,
   default 3600 s, read from the option, no second key), and `{modeId}` is the
   block's **own current `mode` state id** — never a literal; unknown mode id →
   refuse the write and say why (§2). Presets are `details.timerProfiles`
   through `Ventilation.presets` / `ventilation_presets(details)`
   (`VentilationPreset`: `index`, `name`, `interval_seconds`, `speed_percent`,
   `speed_changeable`, `mode_ids`, `default_mode`), labelled with the
   installer's own names, plus the permanent **automatic** preset
   (`command_automatic()` → `setTimer/0`); selecting a profile goes through
   `command_preset(preset, mode_id=None)` with the profile's own interval,
   speed (when `speed_changeable`) and default mode (§3). Current preset from
   `activeTimerProfile` through `VentilationTimerState`: **−2** (no timer) →
   the automatic preset; **−3** (another operator is changing settings) → no
   preset; **−1** (a manual timer — the app's or this integration's speed
   write) → no preset, percentage only; any **index, 0 included** — index 0 is
   a real profile, no truthiness test may skip it. On/off is speed: on above
   0, off at exactly 0 (`0` and `"0"`, no truthiness), unknown before the
   first report; `TURN_ON`/`TURN_OFF` are **not advertised at all** until
   `LC-R.5a-3` shows a durable stop, and `turn_on`/`turn_off` are
   unimplemented service calls (§4). A request for **0 %** is the same timed
   override as any other level, with speed 0 — honest, but not "off forever".
   Airflow modes (`details.modes`, `ventilation_modes`/`ventilation_mode_name`)
   are configuration: never offered as presets, never commanded (`F#2`).
2. ClimateController (and ClimateControllerUS) belongs to HVAC: decide
   here whether it stays a summary **sensor** (parity, owned by
   B.11) or gets a `select` for `autoMode` (post-1.0, S14). Default: leave
   the sensor to B.11, ship nothing on the fan platform for it, record the
   decision in the ADR.
3. **Parity break to declare:** the legacy integration added a Ventilation presence
   `LoxoneDigitalSensor` through the **fan** platform, so the registry holds a
   `fan.*_ventilation_presence` entity (unique id = the `presence` state
   uuid — take it from `tests/snapshots/entity_names.json`, do not copy it
   here) that is really a binary sensor. The new integration creates it as a
   `binary_sensor` (B.13). Because the entity domain changes, the entity
   id cannot be kept: add it to `tests/parity/declared_exceptions/fan.yaml`
   (`unique_id`, `legacy_entity_id`, `reason`, `replacement`) and the
   takeover "not continued" list consumes that file (C.3/C.7). The
   humidity, air-quality and temperature readings were added the same way;
   the rule is `fan.md` §5: every ventilation reading except `speed` is one
   row of the `sensor.md` §2.8 table (owned by B.11) — the fan entity keeps
   **no** shadow attributes, and the presence input is B.13's binary_sensor.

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

`aioloxone.controls.climate` (A.11: typed states `speed`, `mode`,
`activeTimerProfile`, `ventReason`, `overwriteUntil`, `controlInfo`;
`ventilation_modes`/`ventilation_mode_name`, `ventilation_speed`,
`Ventilation.presets`/`ventilation_presets`, `VentilationTimerState`,
`VENTILATION_MANUAL_PROFILE`, builders `command_timer`/`command_preset`/
`command_automatic`, module-level twins `ventilation_timer_command`/
`ventilation_auto_command`), B.5 modules, `fan.py` stub, B.3 harness
(`loxone_harness`).

## Deliverables

- `custom_components/loxone_miniserver/fan.py`: `SCHEMAS`, entity class,
  `PARALLEL_UPDATES = 1` (`foundation.md` §3: the fan platform sends
  commands, so it updates serially).
- `strings/en/fan.json` (preset "automatic", exceptions); `icons/fan.json`.
- `tests/platforms/test_fan.py` + snapshot; `tests/fixtures/controls/B.10.json`
  with a Ventilation carrying `timerProfiles` in the v17 shape (synthetic;
  shape from the Structure File, never from the private structure file).
- `tests/parity/declared_exceptions/fan.yaml` (create the directory if
  B.5 did not; one file per platform avoids conflicts).
- Delete `tests/parity/pending/fan.txt` once the primary id is produced and
  the presence id is declared.
- `docs/decisions/B.10-ventilation-model.md`.

## Parity target

Every record of your domain in `tests/snapshots/entity_names.json`: the
Ventilation `<uuidAction>` (reproduced) and the presence state uuid
(**declared exception**, re-created as `binary_sensor` by B.13 — the file is
the oracle for both ids).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `setTimer/{interval}/{speed}/{modeId}/-1`; `setTimer/0` = back to automatic | [D] v17 | `fan.md` §2 | `command_timer`, `command_automatic` | `F#3` (confirmed: speed moves, `activeTimerProfile` −1, reverts at interval end) |
| `setMode` has no effect | [O] negative | `F#2` (CONFIRMED 2026-09-13) | removed | – |
| Presets are `timerProfiles` with the installer's names | [D] | `fan.md` §3 | `ventilation_presets`, `command_preset` | `LC-A.11-6` (speed on a `speed.enabled: false` profile, per-project `modeId`) |
| `fan_override_duration` is the override interval | [D] | `fan.md` §2, `storage-layout.md` §1 | entry option | – |
| −1 manual / −2 no timer / −3 other operator; index 0 is real | [D] v17 | `fan.md` §3 | `VentilationTimerState` | – |
| A durable stop (`TURN_ON`/`TURN_OFF`) | [I] | `fan.md` §4/§6 | not built | `LC-R.5a-3` |

## Tests

- Unknown percentage, preset and on/off before the first values.
- `fan.set_percentage` 60 sends `command_timer(fan_override_duration, 60,
  <current mode id>, -1)`; a request for 0 % sends the same override with
  speed 0; with an unknown `mode` state the write is refused naming the
  reason; state changes only when the fake pushes `speed`.
- `fan.set_preset_mode` with a profile name sends `command_preset` with the
  profile's own interval, speed and default mode; profile index 0 is offered
  and selectable; "automatic" sends `command_automatic` (`setTimer/0`).
- Preset decode: `activeTimerProfile` −2 → automatic, −3 → no preset,
  −1 → no preset with the percentage shown.
- `TURN_ON`/`TURN_OFF` are not advertised and the service calls refuse
  (`LC-R.5a-3` not yet answered).
- No `setMode` is ever sent (assert on `harness.sent`).
- Parity: primary id reproduced; presence id listed in
  `declared_exceptions/fan.yaml` and **not** created on the fan platform.
- Snapshot.
- **Non-vacuity:** reintroduce `setMode` for presets; reintroduce the binary
  sensor on the fan platform; let a truthiness test skip profile index 0;
  record failing tests.

## Documentation

CHANGELOG (ventilation works again; presence moves to `binary_sensor`,
entity id changes); `LIVE-CHECKS.md` close-out pointer for F#2/F#3 and
`LC-R.5a-3`/`LC-A.11-6`; the ADR.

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
  checkout and package listed in `AGENTS.md`, and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(fan): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

No `Signed-off-by`.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: CI runs min/latest/beta per the root CI workflow; the local venvs
# named in docs/rework/prompts/README.md run this suite on the pinned Home
# Assistant versions when they are present.
```

## Report

README §4.8, plus the exact live-check steps for the house's
Ventilation (what to set, what to read back, how long to wait for the
revert) and the declared-exception entries.
