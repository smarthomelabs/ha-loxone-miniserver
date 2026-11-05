# WP-B.9: climate (IRoomControllerV2 complete, IRoomController, AcControl)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.9-climate` off `main` |
| Depends on | WP-B.5, WP-A.11 (merged) |
| Runs in parallel with | all other platform WPs (B.11 owns the IRC sub-sensors, B.14 the comfort-override switch, B.18 any config numbers) |
| Size | M (≈ 2 days) |
| Owner | none can verify: the house has no room controller. Live checks go to volunteers (F#4, F#26, F#27, F#32 and the library's `LC-A.11-1`/`LC-A.11-2`/`LC-A.11-4`/`LC-A.11-5`; the integration's own `LC-I.G11-1`/`LC-I.G11-2`). |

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

1. Every climate record of your domain in `tests/snapshots/entity_names.json`
   reappears with an identical unique id and entity id (the structure-file
   types `IRoomControllerV2`, `IRoomController` and the AC control —
   the library class names are `IRoomControllerV2`, `IRoomController`,
   `AcControl`; the AC type *string* spelling in real files is `LC-R.5a-18`).
2. Built on HA 2026.11 `native_*` temperature properties only (no
   `NativeTemperatureCompat` shim, `AGENTS.md`'s 2026.11 climate row); temperature
   unit from `msInfo.tempUnit` / whole unit tokens via A.8 units, never
   `"F" in fmt`.
3. `IRoomControllerV2` **complete**: the offered HVAC modes come from
   `details.possibleCapabilities` through the library's `capability_modes`
   (missing/unreadable bits = the safe superset); the read mode is the
   library's `OperatingMode.climate_mode`; **`TURN_ON`/`TURN_OFF` are
   aliases through the same write table**, never a second state source
   (`climate.md` §1.1). Each HVAC mode's **write** code is the table of
   `climate.md` §1.1 (`off` = `setOperatingMode/-1`, `auto` = the registered
   `climate_auto_mode` option, `heat` = `4`, `cool` = `5`, `heat_cool` =
   `3`) — the heat/cool choice is [I] and `LC-I.G11-2` gates shipping the
   heat/cool writes. Presets: **one list** — the controller's `timerModes`
   plus "Schedule" plus a **read-only `Custom`** preset that appears only
   while `activeMode` decodes to a packed custom temperature (§1.2/§1.4,
   decoded through `active_state_from_raw` / `unpack_custom_temperature` —
   never a numeric threshold). Temperature writes go through
   `set_temperature_plan`; overrides through the library's
   `override_command(packed, until=None, temp=t)` — **never hand-assembled**
   — with the documented open-end fill `OVERRIDE_UNTIL_OPEN` for a
   temperature override **without an end time**, and **preset overrides
   carry no `{until}`** (§1.3/§1.4, owner decision O6: no
   override-duration option exists). The building-protection (Eco+) targets
   are **read-only** until library `LC-A.11-7` proves the writers: show
   `frostProtectTemperature` / `heatProtectTemperature`, refuse a target
   write naming the missing evidence. The step commands (`increase/decreasetemperature`)
   and the IRCv2 fan/swing commands (`setFan`/`setAirDir`) are **not built**
   — they are not in `climate.md`. Economy-offset **writes** await
   `LC-I.G11-1` (the streamed sign of `absentMin/MaxOffset`); until it
   lands, the offsets are read-only and a write is refused naming the open
   check. Option keys are the storage-layout §1 ones created by B.4: this
   platform **reads** `climate_auto_mode` and nothing else — no
   override-duration option exists (owner decision O6, §1.4).
4. `IRoomController` (v1): the mode table of `climate.md` §2 (service-mode
   off/auto/heat/cool, no off mode), with F#4 still open on the argument
   form (library `LC-A.11-4`).
5. AcControl: on/off from `status`, modes from the control's own published
   `operatingmodes` names, fan and swing **only** from the published
   `fanspeeds` / `airflows` lists (no list, no feature — parse once per
   push), target via `setTarget/{t}`, `hvac_action` (`climate.md` §3; the
   mode-number meanings are `LC-R.5a-18`).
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

`aioloxone.controls.climate` (`IRoomControllerV2`, `IRoomController`,
`AcControl`; `capability_modes`, `set_temperature_plan`, `override_command`,
`OVERRIDE_UNTIL_OPEN`, `unpack_custom_temperature`, `active_state_from_raw`,
`schedule_preset_commands`, `override_reason`/`parse_override_entries` —
read the names at the pinned library), `aioloxone.structure` units (A.8);
B.5 modules; `climate.py` stub; B.3 harness (`loxone_harness`).

## Deliverables

- `custom_components/loxone_miniserver/climate.py`: `SCHEMAS`, three
  entity classes, `PARALLEL_UPDATES = 1` — `foundation.md` §3 (owner
  decision O2): climate sends commands; the serialised latency is the
  accepted cost stated there.
- `strings/en/climate.json`: preset translation keys (`state_attributes.preset_mode`),
  fan/swing modes, exceptions (`temperature_out_of_range`,
  `mode_not_supported`); `icons/climate.json` for presets.
- `tests/platforms/test_climate.py` + snapshot; delete
  `tests/parity/pending/climate.txt`.
- `docs/decisions/B.9-irc-override-until.md`: the **override end** decision —
  preset overrides carry no `{until}`, the temperature override uses the
  library's `OVERRIDE_UNTIL_OPEN` open-end fill, and no override-duration
  option exists (owner decision O6; if a duration is ever wanted it is an
  action parameter, not an entry option).

## Parity target

Every record of your domain (`climate`) in
`tests/snapshots/entity_names.json`, all `<uuidAction>`. The fixture's
`IRCV2Daytimer` sub-control produces no climate entity (`climate.md` §1).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| The override command is built **only** by the library (`override_command(packed, until=None, temp=t)`, open-end fill `OVERRIDE_UNTIL_OPEN`); the integration never assembles `override/…` segments | [D] v17 / [I] `{until}` fill | `climate.md` §1.3 | `override_command` | `LC-A.11-1` (library-owned) |
| Write mode table per HVAC mode (`-1` off, option `auto`, `3` heat_cool, `4` heat, `5` cool) | [D] codes / [I] heat-cool choice | `climate.md` §1.1 | `setOperatingMode` builder | `LC-I.G11-2` (gates the heat/cool writes) |
| The fan/swing mode numbers the AC control expects | [I] | `climate.md` §3 | library AC builders | `LC-A.11-2` (library-owned), `LC-R.5a-18` |
| Offered HVAC modes from `details.possibleCapabilities` | [D] | `climate.md` §1.1 | `capability_modes` | – |
| Schedule preset during an override | [I] | F#32 | `schedule_preset_commands` | F#32 (library side `LC-A.11-5`) |
| Override reasons 9–20 | [I] | F#26 | (sensor, B.11) | F#26 |
| Command casing (`setComfortTemperature` …) | [I] | F#27 | A.11 | F#27 |
| Legacy IRC (v1) mode table and argument syntax | [I] | F#4 | v1 mode helpers | F#4 (`LC-A.11-4` for the argument form) |
| Temperature unit from `msInfo.tempUnit` | [D] | R4 §2.9, `foundation.md` §6 | A.8 units | – |

## Tests

- Parity for every climate record of your domain in
  `tests/snapshots/entity_names.json`.
- IRCv2: unknown before `tempActual`; HVAC modes per `capabilities`;
  `climate.set_temperature` sends what the planner returns for each
  `operatingMode`; `climate.set_preset_mode` per preset — a preset override
  carries **no `{until}`**, and a temperature override with no end time sends
  the library's `OVERRIDE_UNTIL_OPEN` fill (`freezer` time); heat/cool writes
  are asserted behind `LC-I.G11-2` (the gate is in the test marker, not hidden);
  an Eco+ target write is refused naming `LC-A.11-7`; target temperature
  unchanged until read-back.
- `°F` installation (`msInfo.tempUnit = 1`): the entity implements
  `native_temperature_unit` (°C or °F as the Miniserver reports) and the
  `native_*` temperature properties hand the device's own unit upward; the
  test asserts the **`temperature_unit` state attribute** (set by the base
  class, never by this integration) and the converted state value — not
  `_attr_temperature_unit`, `_attr_current_temperature` or
  `_attr_target_temperature`, whose names log a warning today and are gone in
  2027.11 (`climate.md` §1.5) [D — HA
  contributors.home-assistant.io/blog/2026/10/08/climate-native-temperature/].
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
carry F#4, F#26, F#27, F#32; the live-check ids are already filed
(`LC-A.11-1`/`LC-A.11-2`/`LC-A.11-4`/`LC-A.11-5` and this package's own
`LC-I.G11-1`/`LC-I.G11-2`) — reference them, do not invent new ones; the
ADR above.

## Out of scope

IRC sub-sensors (B.11), comfort-override switch (B.14), config numbers
for comfort/eco temperatures (B.18 decides), daytimer calendar
(post-1.0), ClimateController (B.10), CO2/humidity sensors of IRCv2
(B.11 if in scope there).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  checkout and package listed in `AGENTS.md`, and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(climate): …`; no AI attribution trailers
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

README §4.8, plus each Structure File v17 fact you confirmed for IRCv2
(page/section), and which legacy behaviours changed for existing users.
