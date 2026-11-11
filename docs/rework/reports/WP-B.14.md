# WP-B.14 report: the switch platform

Branch `wp/B.14-switch` off `main` `b023332`, worktree
`~/github/wt/B.14/ha-loxone-miniserver`, library pinned to the detached worktree
`~/github/wt/B.14/aioloxone`. Not pushed, not merged.

Library pin: step 0 was green at the start on library `main` `ee37853`. Library
`main` moved to `4c2478b` (WP-A.15: CLI, recorder, LoxLIVE discovery; no control
module changed) while the package ran, so the detached worktree was moved to
`4c2478b` and the whole verification was re-run there (section 3). Step 0 is green
at `4c2478b`.

Prerequisites confirmed on `main`: B.5's `registry.py`, `entity.py`, `commands.py`,
`unique_ids.py`, `devices.py`, `platform_setup.py`, the `switch.py` stub and
`tests/parity/pending/switch.txt`; in the library, A.9's `controls.inputs`
(`Switch`, `TimedSwitch`, `timed_switch_is_on`, `digital_value_is_on`) and
`controls.lighting` (`LightControllerV2.decode("presence")`, `command_presence`),
A.10's `controls.intercom` (`IntercomV2.muted`, `mute_command`), A.11's
`controls.climate` (`IRoomControllerV2.override_command`, `command_stop_override`,
`parse_override_entries`, `ActiveMode`), and `controls.media`
(`AudioZoneV2.presence_allowed`, `presence_command`).

## 1. What changed

| File | What |
|---|---|
| `custom_components/loxone_miniserver/switch.py` | `LoxoneSwitchDescription` (`is_on_fn`, `turn_on_cmd`, `turn_off_cmd`), one `LoxoneSwitchEntity(LoxoneEntity, SwitchEntity)` with `@loxone_command` on both writes, six `SCHEMAS` rows, a named helper per read and write, `PARALLEL_UPDATES = 1` |
| `strings/en/switch.json`, `icons/switch.json` (+ generated `strings.json`, `translations/en.json`, `icons.json`) | names `comfort_override`, `mute`, `presence_detection`, `presence_simulation`; exception `timed_switch_kind_unknown`; state icons |
| `tests/platforms/test_switch.py`, `tests/platforms/snapshots/test_switch.ambr` | 26 tests on the fake, one `snapshot_platform` (20 snapshots) |
| `tests/fixtures/controls/B.14.json` | synthetic overlay (`00000000-…d4xx` family), described in the test module docstring |
| `tests/parity/pending/switch.txt` | deleted: every switch record is produced |
| `tests/fixtures/controls/parity.json` | the parity house's audio zone (`…ae01`) gains `details.presence: 3`, so its presence switch exists; the snapshot is unchanged (`gen_entity_names.py --check` passes) |
| `tests/parity/test_parity.py` | `test_the_scaffold_catches_a_produced_but_pending_id` relied on `pending/switch.txt`; it now restores the switch records as pending in a temporary copy of the lists |
| `tests/registry/test_registry.py` | `test_production_registers_the_delivered_platforms_only` names `light` **and** `switch` and the house's four `Switch` controls |
| `CHANGELOG.md`, `docs/integration.md` | Unreleased entry; the switch row of "Supported functionality" |
| `LIVE-CHECKS.md` | WP-B.14 notes on `LC-I.F8-3` and the intercom `F#17`; new `LC-B.14-1` |

Commits (`git log --oneline main..`):

```
<this>  docs(report): WP-B.14 report
d4ee460 docs(switch): changelog, user docs and live-check notes
a9e82c9 test(switch): every switch row on the fake Miniserver, plus the snapshot
1765d62 feat(switch): Switch, TimedSwitch, intercom mute, comfort override and presence switches
```

No AI attribution trailer, no `Signed-off-by`. No protected file touched; **no
owner patch**.

## 2. Parity

`tests/parity/pending/switch.txt` is gone and
`test_the_integration_matches_the_frozen_identity_list` passes: all 6 `switch`
records are produced with the frozen unique id, entity id, `has_entity_name`,
`original_name` and `disabled_by_default`.

| Unique id (frozen) | Entity id produced | Name | Turn on / off — library builder |
|---|---|---|---|
| `…1001` | `switch.hallway_hall_light` | — (main) | `on` / `off` — `Switch.command_on` / `command_off` |
| `…a001/mute` | `switch.hallway_front_door_intercom_mute` | Mute | `mute/1` / `mute/0` — `IntercomV2.mute_command(muted=…)` |
| `…a401_override` | `switch.living_room_office_climate_comfort_override` | Comfort override | `override/{comfortId}` — `IRoomControllerV2.override_command(comfort_mode_id(...))`; `stopOverride` — `IRoomControllerV2.command_stop_override` |
| `…a801` | `switch.hallway_stair_timer` | — (main) | `pulse` (`isStairwayLs` true) — `TimedSwitch.command_pulse`; `on` (false) — `TimedSwitch.command_on`; refusal when missing (the parity house's case); `off` — `TimedSwitch.command_off` |
| `…ac04` (presence state uuid) | `switch.living_room_kitchen_presence` | Presence | `presence/on` / `presence/off` — `LightControllerV2.command_presence(enabled=…)` |
| `…ae05` (presence state uuid) | `switch.living_room_kitchen_speaker_presence` | Presence | `presence/on` / `presence/off` — `aioloxone.controls.media.presence_command(enabled=…)` |

Every write is `Command(uuid=<control uuidAction>, action=<segment>)` through
`commands.async_send`, so it lands at `jdev/sps/io/<uuidAction>/<segment>` — the
control address, never a child address.

## 3. Verification

| Command | Result |
|---|---|
| `scripts/check-aioloxone-ref.sh` | OK at start (`ee37853`) and at the end (`4c2478b` == library `main`) |
| `uv sync --frozen` | OK |
| `uv run --frozen pytest -q` | **472 passed, 11 skipped** (50 snapshots) |
| `uv run --frozen ruff check .` / `ruff format --check .` | clean |
| `uv run --frozen mypy` | no issues in 95 files |
| `uv run --frozen python scripts/build_strings.py --check` | up to date |
| `uv run --frozen python scripts/check_coverage.py` | gate passed (44 modules); **`switch.py` 100 %** |
| `uv run --frozen python scripts/gen_entity_names.py --check` | up to date |
| `uv run --frozen prek run --all-files` | all hooks pass |
| floor `pytest-ha202611` (HA 2026.11.0), ref-checked `--path ../aioloxone` | **472 passed, 11 skipped** |
| `pytest-ha2026.9` | skipped: below floor (`hacs.json` 2026.11.0) |
| `docker run … hassfest` | not run: Docker is not running |

## 4. Non-vacuity

Each run with `.agents/skills/ha-testing/scripts/prove_nonvacuous.sh <patch> <node>`
(with `UV_FROZEN=1`) on the committed `switch.py`: the test failed with the defect
and passed without it. Listed in the body of `a9e82c9`. Rows a–e are the five the
prompt requires.

| # | Defect reintroduced in `switch.py` | Test that failed |
|---|---|---|
| a | optimistic `is_on` set in `turn_on` | `test_a_switch_reads_back_and_never_assumes` |
| b | `mute/1` and `mute/0` swapped | `test_a_switch_reads_back_and_never_assumes[mute]` |
| c | `pulse` regardless of `isStairwayLs` | `test_a_switch_reads_back_and_never_assumes[comfort-timer]` |
| d | override on for any non-empty entry list | `test_the_override_switch_reads_only_the_comfort_reason` |
| e | override suffix `-override` | `test_the_switch_inventory` and `tests/parity/test_parity.py::test_the_integration_matches_the_frozen_identity_list` |
| f | no refusal when `isStairwayLs` is missing | `test_a_timed_switch_without_its_kind_refuses_turn_on` |
| g | LCV2 presence read as one bit | `test_lcv2_presence_needs_both_bits` |
| h | zone presence switch built without the permission | `test_the_switch_inventory` |
| i | remaining delay kept while off | `test_a_timed_switch_shows_its_countdown` |
| j | a missing `active` read as 0 (off, not unknown) | `test_a_switch_reads_back_and_never_assumes[switch]` |

## 5. Evidence

- [D] Structure File v17: `Switch` `on`/`off` and `active` (p. 131), `TimedSwitch`
  countdown and `on`/`off`/`pulse` (p. 133), `IntercomV2` `mute/1`/`mute/0` and
  `muted` (p. 83), `IRoomControllerV2` override reasons (p. 74-76),
  `override/{modeId}` and `stopOverride` (p. 77), `LightControllerV2` presence
  bitmask and `presence/on`/`off` (p. 97-98), audio-zone presence permission
  (library `controls/audio.md`). Every segment comes from the library's builders;
  the integration writes lowercase only (`F#27`: the Miniserver matches
  case-insensitively).
- [I], behind named helpers:
  - `timed_switch_turn_on` refusal branch → `LC-I.F8-3` (existing; the prompt
    spells it `LC-F.8-3`).
  - `comfort_override_is_on` reason-3 filter → library `LC-A.11-1` /
    `LC-A.11-5`, `F#26` (existing).
  - `zone_presence_is_on` → **new `LC-B.14-1`**: the zone's `presence` *state* is
    named by `switch.md` §2 but documented nowhere in the library, so it goes
    through the shared on/off decoder until the owner records what it carries.

## 6. Decisions, deviations and findings

Decisions taken here (each in the code docstrings):

1. **Translation keys**: the prompt's three (`comfort_override`,
   `presence_detection`, `mute`) plus `presence_simulation` for the audio-zone
   switch, so the two presence switches stay distinguishable to translators. Both
   presence switches keep the snapshot's name "Presence" (the B.5 placeholder), so
   the frozen entity ids are unchanged.
2. **Categories**: override and both presence switches are `config`
   (`switch.md` §1); mute and the main switches have none.
3. **Countdown attributes** `deactivation_delay` (remaining, only while the value
   is above 0 — absent when off **and** while permanently on, where `-1` is a mode,
   not a remaining time) and `deactivation_delay_total`. Both are excluded from the
   recorder: the remaining time changes every second.
4. **Comfort id**: the `details.timerModes` entry whose id is the documented
   comfort mode (`ActiveMode.COMFORT`), as the block spells it; no list, or a list
   without it, gets `1` (manual mode 3 is also not listed, library climate timers
   row). With the [D] code table the listed id can only ever equal `1`, so the
   lookup and the fallback produce the same wire text today.
5. **Presence switches need their state**: the LCV2 row matches only a controller
   with a `presence` state (its unique id *is* that state uuid; without it there is
   no id to build). The zone row additionally requires `presence_allowed`.
6. **Unknown before the first report** for every row: the reads return `None`
   while their state is absent (the LCV2 library decoder would answer `False` for
   a missing mask; the entity does not ask it until a value arrived).
7. Commands carry no `VerifySpec` (the library builders return segments only), so
   results are honestly `verified=None`.

Out-of-scope findings (not in the diff):

- **Spec vs library**: `switch.md` §2 says the mute is on when `muted` ≥ 0.5; the
  library's `IntercomV2.muted` uses the shared "above 0" digital rule. The library
  was followed (`foundation.md` §7: one decoder).
- **Library**: no decoder (or documentation) for an `AudioZoneV2` `presence` state;
  `LC-B.14-1` asks the hardware, and the library should own the decoder once it is
  known.
- **Library**: `parse_override_entries` returns `()` for an unreadable payload, so
  junk in `overrideEntries` reads *off* rather than "no information";
  `LightControllerV2.decode("presence", junk)` likewise answers `False`. Neither is
  worked around here (AGENTS.md rule 3).
- **Spec**: `event.md` §4 says the `IntercomV2` `deviceState` is "an attribute on
  the intercom's entities"; the mute switch does not carry it (no attribute name is
  specified and `switch.md` §3 does not list it). B.16 / the spec owner should say
  which entities carry it.
- **Parity house**: the audio zone needed `details.presence` for the spec's
  creation rule; B.21 (media_player) builds on the same control.

## 7. Shared-file edits (for the orchestrator's merge)

- `CHANGELOG.md` — one Unreleased bullet after the WP-B.6 lights bullet.
- `LIVE-CHECKS.md` — a WP-B.14 bullet inside `LC-I.F8-3` and inside the intercom
  `F#17`; a new `## WP-B.14 — switch` section with `LC-B.14-1` appended at the end
  of the file.
- `docs/integration.md` — the `switch` row of "Supported functionality".
- `tests/fixtures/controls/parity.json` — `…ae01.details.presence = 3`.
- `tests/parity/test_parity.py` — the scaffold test (imports `shutil`, `Path`).
- `tests/registry/test_registry.py` — the delivered-platforms test (B.8, B.11 will
  each add their module to the same assertion).
- Generated: `strings.json`, `translations/en.json`, `icons.json` (from this
  package's own fragments; re-run `scripts/build_strings.py` after merging).
- **Not touched**: `const.py`, `quality_scale.yaml` (nothing assigned to B.14),
  `tests/quality_scale/ownership.json`.

## 8. Notes for dependent packages

- Every platform package adds its module to
  `tests/registry/test_registry.py::test_production_registers_the_delivered_platforms_only`.
- A package that monkeypatches `switch.SCHEMAS` with the B.5 dummy row must treat
  the switch records as pending itself (see the parity scaffold test); the switch
  pending file no longer exists.
- B.20 (alarm motion switch `dismv`) adds a row to `switch.SCHEMAS` with its own
  description; `LoxoneSwitchDescription` defaults `writes=True`.

**BLOCKED:** nothing.

## 9. Owner live checks (after merge, not blocking)

1. **`LC-I.F8-3`** — read-only first: note `deactivationDelay`,
   `deactivationDelayTotal` and `isStairwayLs` of one stairwell and one comfort
   timer. Then turn each on from Home Assistant: the stairwell countdown starts or
   restarts (`pulse`), the comfort timer goes to `-1` (`on`). If a timer lacks
   `isStairwayLs`, HA must refuse and the debug log must show no command.
2. **Intercom `F#17` step (d)** — toggle `Mute` on an `IntercomV2`: the block's Qb
   output follows and the switch reflects `muted` only after the Miniserver reports
   it.
3. **`LC-A.11-1` / `LC-A.11-5` / `F#26`** — start a comfort override in the app
   while a presence or window override is active: the `Comfort override` switch is
   on only while the comfort entry is listed; turning it off sends `stopOverride`.
4. **`LC-B.14-1`** — on a zone with both presence bits, watch the zone's
   `presence` state while toggling the simulation in the app and from HA.
5. **`LC-R.5a-2`** (presence bits) — on a lighting controller, compare the
   `Presence` switch with the app's presence setting (values 1/2 alone must read
   off).
