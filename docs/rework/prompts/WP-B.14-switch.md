# WP-B.14: switch platform

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.14-switch` off `main` |
| Depends on | WP-B.5 (registry, entity, parity scaffold), WP-A.9, WP-A.10, WP-A.11 (merged in `~/github/aioloxone`) |
| Runs in parallel with | every other platform WP (B.6–B.24); must not run with B.3/B.4/B.5 |
| Size | S (≈ 1 day); run bundle with B.15 and B.19 is fine |
| Owner | none |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.14 -b wp/B.14-switch main
cd ~/github/wt/ha-loxone-miniserver-B.14
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
and in this repository: `docs/spec/entities/switch.md`, and
`docs/rework/research/04-loxone-protocol-and-features.md` §3.7 (Switch,
TimedSwitch) and §3.6 (IntercomV2).

## Goal

1. Every Loxone control `switch.md` §1 lists becomes a `switch`, with the same
   unique id and entity id: `Switch`, `TimedSwitch`,
   the IntercomV2 mute, the IRoomControllerV2 comfort override, the
   LightControllerV2 presence switch and the audio-zone presence-simulation
   switch (created only when the zone's presence permission allows it —
   `switch.md` §2, `media_player.md` §3).
2. State is `unknown` until the Miniserver reports it; a turn-on or
   turn-off never sets the state optimistically.
3. Commands go through the B.5 command decorator: a refused, locked or
   failed command raises a translated error to the caller.
4. `tests/parity/pending/switch.txt` is empty and deleted.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/switch.md` — inventory, on semantics and commands, attributes.
- `docs/spec/entities/climate.md` §1 and `event.md` §4 for the override switches and
  the intercom mute.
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

- `storage-layout.md` §3 (unique-id formats — keep them verbatim; R8 §3).
- R4 §3.7: TimedSwitch `isStairwayLs`. The countdown values are **switch
  attributes** here (remaining `deactivationDelay` + configured total
  `deactivationDelayTotal`, remaining absent when off) — **not** B.11 sensors
  (`switch.md` §2/§3); B.11 has no such row.

### Code from earlier WPs

- `aioloxone.controls.inputs` (A.9: `Switch`, `TimedSwitch`),
  `aioloxone.controls.lighting` (A.9: `LightControllerV2` presence state),
  `aioloxone.controls.intercom` (A.10: `IntercomV2` `muted`, mute command),
  `aioloxone.controls.climate` (A.11: `IRoomControllerV2` override
  commands).
- `custom_components/loxone_miniserver/registry.py`, `entity.py`,
  `commands.py`, `unique_ids.py`, `devices.py` (B.5).

## Deliverables

- `custom_components/loxone_miniserver/switch.py`: `SCHEMAS` entries and
  one `LoxoneSwitchEntity(LoxoneEntity, SwitchEntity)` driven by
  descriptions with `is_on_fn`, `turn_on_cmd`, `turn_off_cmd`;
  `PARALLEL_UPDATES = 1` (`foundation.md` §3: the switch platform sends
  commands, so it updates serially).
- `strings/en/switch.json` (translation keys `comfort_override`,
  `presence_detection`, `mute`), `icons/switch.json`; run
  `scripts/build_strings.py`.
- `tests/platforms/test_switch.py` + `tests/platforms/snapshots/test_switch.ambr`.
- Delete `tests/parity/pending/switch.txt`.
- `quality_scale.yaml`: only the lines B.2 assigns to B.14 (none expected).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Wire commands and states are lowercase `on`/`off`; the Miniserver matches case-insensitively | [D]/[O] | `switch.md` §2 | – | – |
| Switch state `active`, commands `on`/`off` | D | Structure File v17; `switch.md` §1/§2 | `aioloxone.controls.inputs.Switch` | – |
| TimedSwitch: state from the countdown via `timed_switch_is_on` (`0` off, `−1` permanently on — a real value, not "no value", anything else running); **turn-on per `isStairwayLs`**: true → `pulse`, false → `on` (`pulse` on such a block **turns it off**), detail missing → **refuse** with a translated error naming the detail; turn-off `off` in every branch | D + [I] refusal branch | Structure File v17 p.133; `switch.md` §2 | A.9 `TimedSwitch` builders | `LC-F.8-3` |
| TimedSwitch countdown: remaining + total are **attributes**, remaining absent when off | D | `switch.md` §2/§3 | states | – |
| Comfort override: on **only** when an `overrideEntries` entry carries the comfort reason (**3**) — a non-empty list is not enough; turn-on `override/{comfortId}` (comfort id from `details.timerModes`, documented comfort id `1` when there is no list), turn-off `stopOverride` | D + [I] reason filter | `switch.md` §2 | A.11 override helpers | `LC-A.11-1`/`LC-A.11-5`, carry `F#26` |
| LCV2 presence: on when **bits 0 and 1** of the permission bitmask are set (not bit 1 alone); write `presence/on`/`presence/off` at the **control** address | D | Structure File v17 p. 97; `switch.md` §2 | lighting presence decoder | – |
| Zone presence-simulation switch only when `AudioZoneV2.presence_allowed` (same both-bits rule) | D | `switch.md` §2 | `presence_command(enabled=…)` | – |
| IntercomV2 mute `mute/1` / `mute/0` at the control address, state `muted` | D | Structure File v17; `switch.md` §2 | `IntercomV2` builder | `F#17` (intercom row) carried over |
| A command reply never proves the switch moved | O | `foundation.md` §4 | B.5 read-back | – |

## Tests (real `hass` + fake Miniserver)

Use the B.3 fixtures (`setup_integration`, `loxone_harness` with
`harness.push`/`harness.sent`) and the frozen fixture
`tests/fixtures/LoxAPP3.json`.

- Each fixture switch: `unknown` after setup; `harness.push` its state
  uuid → `on`/`off`; `hass.services.async_call("switch", "turn_on", {...},
  blocking=True)` sends the exact **lowercase** wire command; the state
  stays as it was until a pushed value changes it.
- TimedSwitch all three branches: `isStairwayLs` true → `pulse`; false →
  `on` (never `pulse`); detail missing → refusal naming the detail. A
  `−1` reading is on. Remaining/total attributes present while running,
  remaining absent when off.
- Comfort override: entries with only reason 1 → off; an entry with
  reason 3 → on; turn-on sends `override/{comfortId}` with the id from
  `timerModes` (or `1` when there is no list); turn-off `stopOverride`.
- LCV2 presence: only bit 1 → off; bits 0+1 → on.
- A locked control (`jLocked` with `locked: 1`, via an overlay
  `tests/fixtures/controls/B.14.json`) raises the translated
  `ServiceValidationError` and sends nothing.
- A command the fake rejects raises `HomeAssistantError` with
  `translation_key`.
- `snapshot_platform` for the switch platform alone.
- Parity: `tests/parity/test_parity.py` passes with the pending file gone.
- **Non-vacuity proof:** set the state optimistically in `turn_on`, swap
  `mute/1` and `mute/0`, send `pulse` regardless of `isStairwayLs`, read
  the override switch on for any non-empty entry list, and change the
  override unique-id suffix to `-override`; each must fail a named test.
  Record commands and failures in the commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: one prose line.
- `LIVE-CHECKS.md`: `LC-F.8-3` already carries the open TimedSwitch
  questions — reference it, do not file a new one. Commands are lowercase
  `on`/`off`; the Miniserver matches them case-insensitively [O], so
  lowercase is the only spelling this platform writes.

## Out of scope

The alarm motion switch (`dismv`, follow-up after B.20), Jalousie sun
automation (B.17), any new switch beyond parity. (The TimedSwitch
countdown lives **here** as attributes — there is no B.11 sensor for it.)

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  checkout and package listed in `AGENTS.md`, and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools.
- Unique ids byte-for-byte as `storage-layout.md` §3 freezes them; never set
  `entity_id`.
- No `_attr_icon`, no hard-coded English names.
- Conventional commits (`feat(switch): …`), bodies citing the spec section and
  the non-vacuity evidence; no AI attribution trailers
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
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: every parity unique id and its entity id as produced,
and which library builder writes each command (`pulse`/`on`/`off`,
`override/{comfortId}`, `stopOverride`, `mute/1`/`mute/0`,
`presence/on`/`presence/off`).
