# WP-B.9: climate (IRoomControllerV2 complete, IRoomController, AcControl)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.9-climate` off `main` |
| Depends on | WP-B.5, WP-A.11 (merged) |
| Runs in parallel with | all other platform WPs (B.11 owns the IRC sub-sensors, B.14 the comfort-override switch, B.18 any config numbers) |
| Size | M (≈ 2 days) |
| Owner | none can verify: the house has no room controller. Live checks go to volunteers (F#4, F#26, F#27, F#32, `LC-B.9-*`). |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.9 -b wp/B.9-climate main
cd ~/github/wt/ha-loxone-miniserver-B.9
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §1 items 1–2, §3.3 (IRoomControllerV2,
IRoomController, AcControl), §5 S4, R2 §0 item 4 (climate `native_*`),
§2.11.

## Goal

1. The 3 climate entities in the frozen identity list reappear with identical unique ids and
   entity ids (RoomControllerV2, RoomController, AcControl).
2. Built on HA 2026.11 `native_*` temperature properties only (no
   `NativeTemperatureCompat` shim, `AGENTS.md`'s 2026.11 climate row); temperature
   unit from `msInfo.tempUnit` / whole unit tokens via A.8 units, never
   `"F" in fmt`.
3. IRCv2 **complete** (R4 S4): HVAC modes from `capabilities` and
   `operatingMode`; presets (comfort, eco, building protection = away,
   manual, schedule) with the schedule-preset behaviour of `F#32`;
   `set_temperature` through the A.11 planner; override **with the
   documented `{until}`** argument (seconds since 2009 UTC) behind the A.11
   helper, so a temporary override ends; `increasetemperature` /
   `decreasetemperature` for target steps where the Miniserver offers them;
   `setFan` / `setAirDir` as fan/swing modes **only** when the controller
   has linked AC / fancoil controls ([D] v17).
4. IRoomController (v1): the legacy mode table as `climate.md` §2 states it, kept behind the A.11
   helper with F#4 still open.
5. AcControl: mode, fan, swing (`ventMode`), target temperature,
   `hvac_action` from `status`/`mode` (`climate.md` §3).
6. Every attribute is unknown until its state arrives; target temperature
   changes only on read-back.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/climate.md` — room controller V2, the legacy room controller,
  the air-conditioning control, attributes; note its type-name caution section.
- `docs/spec/entities/sensor.md` §5 and `switch.md` §2 for the sub-entities a
  controller brings.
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

`aioloxone.controls.climate` (`RoomControllerV2`, `RoomController`,
`AcControl`, planners, override packing `{temp*10 << 8 | flags}` and the
`{until}` helper, mode enums), `aioloxone.structure` units (A.8); B.5
modules; `climate.py` stub; B.3 harness.

## Deliverables

- `custom_components/loxone_miniserver/climate.py`: `SCHEMAS`, three
  entity classes, `PARALLEL_UPDATES = 1` (or `0` per B.5).
- `strings/en/climate.json`: preset translation keys (`state_attributes.preset_mode`),
  fan/swing modes, exceptions (`temperature_out_of_range`,
  `mode_not_supported`); `icons/climate.json` for presets.
- `tests/platforms/test_climate.py` + snapshot; delete
  `tests/parity/pending/climate.txt`.
- `docs/decisions/B.9-irc-override-until.md`: how the override duration is
  chosen (default from the documented behaviour or an option) and why the
  argument order was wrong.

## Parity target (domain `climate`: 3)

`63746c3a-0126-…` (RoomControllerV2), `63746c3a-013e-…` (RoomController),
`63746c3a-0145-…` (AcControl), all `<uuidAction>`. The fixture's
`IRCV2Daytimer` sub-control produces no climate entity (`climate.md` §1).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `override/{modeId}/{until}/{temp}`; modeId low byte flags 0x10/0x20/0x40, temp×10 in the next 16 bits (×2560 + 112) | [D] v17 | R4 §1 item 2 | A.11 override builder | LC-B.9-1 (override ends at `{until}`) |
| The legacy project sent the temperature as the second argument | [I] wrong argument | R4 §1 item 2 | replaced: the documented argument order | LC-B.9-1 |
| `increase/decreasetemperature/{amount}`, `setFan`, `setAirDir` | [D] v17 | R4 §1 item 1 | A.11 | LC-B.9-2 |
| HVAC modes from `capabilities` bits | [D] | `climate.md` §1 | `capabilities_to_hvac_modes` | – |
| Schedule preset during an override | [I] | F#32 | `schedule_preset_commands` | F#32 |
| Override reasons 9–20 | [I] | F#26 | (sensor, B.11) | F#26 |
| Command casing (`setComfortTemperature` …) | [I] | F#27 | A.11 | F#27 |
| Legacy IRC mode table | [I] fixture fiction | F#4 | `legacy_mode_to_hvac` | F#4 |
| Temperature unit from `msInfo.tempUnit` | [D] | R4 §2.9, `foundation.md` §6 | A.8 units | – |

## Tests

- Parity for the 3 unique ids.
- IRCv2: unknown before `tempActual`; HVAC modes per `capabilities`;
  `climate.set_temperature` sends what the planner returns for each
  `operatingMode`; `climate.set_preset_mode` per preset; an override
  carries `{until}` as seconds since 2009 for "now + duration"
  (`freezer` time); target temperature unchanged until read-back.
- `°F` installation (`msInfo.tempUnit = 1`) → `temperature_unit` °F.
- IRC v1: mode table round trip.
- AcControl: mode, fan, swing, hvac_action, target.
- Fan/swing only appear on an IRCv2 with linked AC controls (fixture
  overlay `tests/fixtures/controls/B.9.json`).
- Locked controller refuses with the translated error.
- Snapshot.
- **Non-vacuity:** restore the wrong argument order for the temperature command; restore
  `"F" in fmt`; make the target optimistic; record failing tests.

## Documentation

CHANGELOG (override now ends on its own; `native_*`); `LIVE-CHECKS.md`:
carry F#4, F#26, F#27, F#32; add LC-B.9-1, LC-B.9-2; the ADR above.

## Out of scope

IRC sub-sensors (B.11), comfort-override switch (B.14), config numbers
for comfort/eco temperatures (B.18 decides), daytimer calendar
(post-1.0), ClimateController (B.10), CO2/humidity sensors of IRCv2
(B.11 if in scope there).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(climate): …`; no AI attribution trailers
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

README §4.8, plus each Structure File v17 fact you confirmed for IRCv2
(page/section), and which legacy behaviours changed for existing users.
