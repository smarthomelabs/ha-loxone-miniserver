# WP-B.6: light (LightControllerV2, Dimmer, ColorPickerV2, circuits, LightsceneRGB)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.6-light` off `main` |
| Depends on | WP-B.5 (registry, entity, parity scaffold), WP-A.9 (lighting controls), both merged; `~/github/aioloxone` at a `main` that contains A.9 |
| Runs in parallel with | every other platform WP (B.7–B.24), B.25, B.29, C.1; must not run with another WP that edits `light.py` |
| Size | M (≈ 2 days) |
| Owner | hardware, after merge: live checks `F#29`, `F#30` and the `light.md` checks `LC-F.8-1`/`LC-F.8-2` on the house. Not blocking the merge. |

You work in a git worktree of `ha-loxone-miniserver`:

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.6 -b wp/B.6-light main
cd ~/github/wt/ha-loxone-miniserver-B.6
```

Read first: `AGENTS.md`, `custom_components/loxone_miniserver/AGENTS.md`,
`.agents/skills/ha-integration-dev/SKILL.md`, `.agents/skills/ha-testing/SKILL.md`,
`.agents/skills/loxone-protocol/SKILL.md`; the prompts README
(`docs/rework/prompts/README.md`
§2 file ownership, §4 conventions); research
`docs/rework/research/04-loxone-protocol-and-features.md`
§3.1 (lighting) and the spec that owns this platform:
`docs/spec/entities/light.md` (inventory §1, on/off §2, brightness §3,
pickers §4, LightsceneRGB §5, moods §6, attributes §7).

## Goal

1. Every light the specs list is created with the same unique id and entity id:
   every record of your domain in the frozen identity list
   `tests/snapshots/entity_names.json`.
2. LightControllerV2 (LCV2): on/off is the library's
   `lcv2_is_on(active_moods, master_position, circuit_levels)` — an empty
   mood list and "never arrived" are the same thing, then the circuits,
   then the master, then unknown (`light.md` §2); mood ids are the library's
   normalised tokens (`lcv2_mood_id`, `OFF_MOOD_IDS`, `ALL_ON_MOOD_ID` —
   `"0"` off, `"777"` all on), never integers parsed ad hoc. Plain turn-on
   is `lcv2_plain_turn_on_command` per §6. Moods exposed as `effect` list;
   `effect` selects a mood (`changeTo/{id}`); turn-off `changeTo/0`. The
   controller light is **`ONOFF` until `LC-F.8-1` passes** — `BRIGHTNESS`
   opens only then and only when `masterValue` names a sub-control
   (`light.md` §1.1).
3. LCV2 circuits (sub-controls `<uuid>/AI<n>`, `masterValue`,
   `masterColor`) as their own lights, **disabled by default** (`light.md` §1 —
   the circuit records in `entity_names.json` carry `disabled: true`); the
   option
   `generate_lightcontroller_subcontrols` from B.4 keeps its stored meaning
   (`storage-layout.md` §1: off for new entries and when the key is absent, true
   only on entries migrated from version 1).
4. Dimmer / EIBDimmer: brightness rescaled to the control's `min`/`max`
   both ways; brightness 1–2 never rounds to off (live-verified).
5. ColorPickerV2 (`picker_class_for` is the library's `PickerType`):
   `Rgb` and `Lumitech` → `supported_color_modes = {COLOR_TEMP, HS}` +
   brightness, `TunableWhite` → `{COLOR_TEMP}` only — Home Assistant colour
   modes throughout, never a pseudo mode named after the control type
   (Kelvin range from `TWMin`/`TWMax` via `color_temp_range`); explicit
   `supported_color_modes`; no mireds; turn-on planning is the library's
   `plan_turn_on` / `plan_temp_turn_on`.
6. LightsceneRGB as a light with **on/off only** (`light.md` §5): colour
   writes are not implemented until `F#22` settles; the scene select stays
   B.17's (F#22).
7. Every write is sent through the B.5 command decorator; the state
   changes only when the Miniserver confirms it.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/light.md` — entity inventory and identity, on/off semantics,
  brightness, colour pickers, LightsceneRGB, controller moods, attributes, and its
  "Needs evidence"/"Improvements" rows.
- `docs/spec/entities/scene.md` §1 for the moods a controller exposes.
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
### Research

- R4 §3.1: LCV2 states/commands, ColorPickerV2 `hsv()` / `temp()`, Dimmer
  `min`/`max`/`step`, LightsceneRGB "no colour-set command is documented".
- `light.md` §2/§3 for the LCV2 and Dimmer rules; R2 §2.11 (light kelvin,
  explicit color modes).
- `LIVE-CHECKS.md` rows `F#13`, `F#22`, `F#29`, `F#30` (and `LC-R.5a-6`).

### Code from earlier WPs

- `aioloxone.controls.lighting` (A.9): `LightControllerV2`, `Dimmer`,
  `EIBDimmer`, `ColorPickerV2`, `LightsceneRGB`, `LightControllerSwitch`,
  `PickerType`, their typed states and command builders, and the module
  helpers `lcv2_is_on`, `lcv2_mood_id`, `lcv2_mood_is_off`,
  `lcv2_plain_turn_on_command`, `parse_mood_list`, `percent_to_position`,
  `color_temp_range`, `plan_turn_on` (read the names at the pinned library).
  The circuit switch type is `LightControllerSwitch`; plain `Switch` comes
  from `aioloxone.controls.inputs`.
- `custom_components/loxone_miniserver/registry.py`, `entity.py`,
  `commands.py`, `unique_ids.py`, `devices.py` (B.5); `light.py` stub
  with `PARALLEL_UPDATES` and empty `SCHEMAS`. **`unique_ids.py` is not
  edited here** — every id this platform needs is registered
  (`storage-layout.md` §3).
- `tests/conftest.py` (B.3): `loxone_harness` (over the kit's
  `miniserver_harness`), `setup_integration`, `harness.push`,
  `harness.sent`, `loxapp3_with(*overlays)`.

## Deliverables

- `custom_components/loxone_miniserver/light.py`: `SCHEMAS` for
  `LightControllerV2`, LCV2 sub-controls (`Dimmer`, `EIBDimmer`, `Switch`,
  `ColorPickerV2`), standalone `Dimmer`, `EIBDimmer`, `ColorPickerV2`,
  `LightsceneRGB`; one entity class per behaviour family (controller,
  dimmer, picker, switch circuit, lightscene), all subclasses of
  `LoxoneEntity`, no kwargs copying, no raw dict access. Attributes per
  `light.md` §7 on top of the `foundation.md` §8 shared set: circuits carry
  `light_controller` (the controller's name).
  `PARALLEL_UPDATES = 1` — `foundation.md` §3 (owner decision O2): light
  sends commands, so the platform semaphore serialises them and the added
  latency is the accepted cost; the read-only platforms keep `0`.
- `strings/en/light.json`: exception keys and any non-mood sub-entity name —
  **effects are the Miniserver's own mood strings verbatim** (`moodList`
  names, project text the owner typed in Loxone Config), never translated
  and never invented (no "Manual", no made-up mood ids); `icons/light.json`
  if any icon differs from the default (no `_attr_icon`).
- `tests/platforms/test_light.py` and its syrupy snapshot
  (`snapshot_platform`, PLATFORMS patched to `[Platform.LIGHT]`).
- Delete `tests/parity/pending/light.txt` after every id in it is produced.
- `LIVE-CHECKS.md` entries, `CHANGELOG.md` `## Unreleased`.

## Parity target

Every record of your domain (`light`) in `tests/snapshots/entity_names.json`
— no count is quoted here on purpose; the snapshot is the list. The parity
matrix follows the frozen shapes: `<uuidAction>` primaries, `<sub-control
uuidAction>` circuits (disabled), per `storage-layout.md` §3 and
`light.md` §1. The circuit entities carry `original_name` (the circuit
name); the primary entities have `name None`. Keep `disabled` exactly as
`light.md` §1 says.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Off mood tokens, all-on token, the on/off order moods → circuits → master → unknown; `[]` equals "never arrived" | [O] shape / [I] token reading on other firmware | `light.md` §2, F#29 | `aioloxone.controls.lighting.lcv2_is_on` / `OFF_MOOD_IDS` / `ALL_ON_MOOD_ID` | F#29 (keep open) |
| Plain turn-on: all-on mood, else first non-off mood of `moodList`, else `plus` | [I] | `light.md` §6, F#29 | `lcv2_plain_turn_on_command` | F#29 |
| `changeTo/{moodId}` plays a mood, `changeTo/0` off | [D] | Structure File v17, LightControllerV2 | A.9 builder | – |
| Dimmer HA↔Loxone rescale over `min..max`; 1–2 not off | [O] live-verified | `light.md` §3, the 2026-09-10 baseline sweep | `percent_to_position` / `position_to_percent` | – |
| ColorPickerV2 Kelvin range from `TWMin`/`TWMax`, default 2700–6500, TunableWhite plain turn-on | [D] details / [I] default | `light.md` §4, F#30 | `color_temp_range`, `plan_turn_on` / `plan_temp_turn_on` | F#30 |
| Picker type mapping and default Kelvin | [I] | F#13 | `PickerType` | F#13 |
| LightsceneRGB writes (`on`, `off` only until the check settles) | [I] inconclusive | F#22 | A.9 lightscene builders | F#22 |
| Moods as `effect` list from `moodList` (names are project text) | [D] | R4 §3.1, `light.md` §6 | entity | `LC-F.8-2`: which of two simultaneously-active moods the effect shows |

Fiction removed: none known for lights. Do not invent mood ids (no `99`).

## Tests (real `hass`, fake Miniserver)

- All through `setup_integration` and `hass.services.async_call("light", …, blocking=True)`;
  assert on `hass.states.get(...)` and `harness.sent`.

- Parity: every `light` record of `tests/snapshots/entity_names.json`
  exists with the entity ids the spec freezes; the circuit records are
  disabled by default; `tests/parity/pending/light.txt` gone.
- LCV2 state: unknown before `activeMoods`; `[0]`, `[778]`, `[0, 778]`
  off; `[3]`, `[0, 3]` on; `[]` with master 0 / 57; masterless controller
  with circuits 0, then a dimmer circuit at 40, then a switch circuit on.
- LCV2 turn-on: plain turn-on sends the all-on mood when the list carries
  it, else the first non-off mood; `plus` when only off moods; `effect`
  sends `changeTo/<id>`; turn-off sends `changeTo/0`.
- Dimmer: brightness 128 on a 50–100 circuit sends 75; Loxone 50 reads as
  brightness 1, not off; state stays unchanged until the fake echoes the
  position.
- ColorPickerV2: `hsv(…)` and `temp(…)` values parse into HS / Kelvin;
  Kelvin outside `TWMin..TWMax` is clamped; color modes per picker type.
- LightsceneRGB: on/off command strings exactly as `light.md` §5 states
  them; **no colour write is asserted or sent** (`F#22`/`LC-R.5a-6` decide
  whether colour ships at all).
- Attributes: `light.md` §7 — circuits carry `light_controller` (the
  controller's name) on top of the shared set of `foundation.md` §8.
- Locked control (`jLocked.locked = 1`) refuses `turn_on` with the
  translated `ServiceValidationError`; read-only `restrictions` creates
  no writable light (B.5 rule, asserted here for one light).
- A failed command (fake answers `Code 500`) raises translated
  `HomeAssistantError` from the service call.
- Snapshot of every light entity (registry + state).
- **Non-vacuity proof:** reintroduce in turn (a) `ON_MOOD_ID = "99"`,
  (b) `master or 0` for a masterless controller, (c) the HA→Loxone
  rescale without `min`/`max`, (d) optimistic state after a command;
  run the new tests, record the failing names in the commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: lights ported; moods as effects.
- `LIVE-CHECKS.md`: carry F#29, F#30, F#13, F#22 (status unchanged) and the
  platform's open checks `LC-F.8-1`/`LC-F.8-2` (already filed) — no new
  live-check id is invented here.
- If you decide the LCV2 effect naming, write
  `docs/decisions/B.6-lcv2-effects.md`.

## Out of scope

Mood scenes (B.7), the LightsceneRGB scene select (B.17), LCV2 presence
switch (B.14), central lighting controllers, colour sequences / daylight
effects, `addMood` / `removeMood`, and all device registration (B.5). Device
shape, stated here so B.6 does not guess: a circuit has **no device of its own**
— its entity rides the **controller's** device (`foundation.md` §1.2's
sub-entity rule, `light.md` §1, owner decision I-D1 as ruled 2026-11-05). Never
register a device, and never build a `DeviceInfo` or `ChildDeviceInfo`, for a
circuit here.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the code of
  the legacy checkout and package listed in `AGENTS.md`, and never copy from
  them or from a rewrite of them. A rule whose only witness is a legacy
  implementation is [I]: it needs its live-check id before code may rely on it.
- Do not push, tag, open PRs or post on GitHub. Do not contact the live
  Miniserver or Home Assistant; never call `mcp__loxone__*` tools.
- No raw structure dicts in the entity; no hard-coded English names; no
  `_attr_icon`; never set `entity_id`.
- Small commits (`feat(light): …`, `test(light): …`), bodies citing the spec
  paths and lines, live-check numbers and the non-vacuity evidence; no AI attribution trailers
  (`AGENTS.md` rule 11).
  No `Signed-off-by`.
- Ruff targets py314 in this repo; leave it.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: CI runs min/latest/beta; the local floor venv is the one
# documented in docs/development.md (README §4.6).
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the parity table above ticked off, which
behaviours you changed on purpose (and why), and the live checks the owner
should run on the house first (F#29 on one controller with and one
without master).
