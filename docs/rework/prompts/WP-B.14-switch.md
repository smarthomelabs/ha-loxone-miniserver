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
and in this repository:
`docs/rework/research/01-current-state-audit.md` §1.3 and §4.3,
`docs/rework/research/04-loxone-protocol-and-features.md` §3.7 (Switch,
TimedSwitch) and §3.6 (IntercomV2).

## Goal

1. Every Loxone control `switch.md` §1 lists becomes a `switch`, with the same
   unique id and entity id: `Switch`, `TimedSwitch`,
   the IntercomV2 mute, the IRoomControllerV2 comfort override and the
   LightControllerV2 presence switch.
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

- R1 §4.3 (unique-id formats), R8 §3 (keep them verbatim, D16).
- R4 §3.7: TimedSwitch `isStairwayLs`; a remaining-time sensor is a
  sensor (B.11), not part of this WP.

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
  `PARALLEL_UPDATES = 1`.
- `strings/en/switch.json` (translation keys `comfort_override`,
  `presence_detection`, `mute`), `icons/switch.json`; run
  `scripts/build_strings.py`.
- `tests/platforms/test_switch.py` + `tests/platforms/snapshots/test_switch.ambr`.
- Delete `tests/parity/pending/switch.txt`.
- `quality_scale.yaml`: only the lines B.2 assigns to B.14 (none expected).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Switch on/off by `on`/`off`, state `active` | D | Structure File v17, Switch | `aioloxone.controls.inputs.Switch` | – |
| TimedSwitch: `on` = permanently on (`deactivationDelay` −1), `pulse` = start the countdown, `off` = off; state on iff `deactivationDelay != 0`. `turn_on` sends `pulse` (`switch.md` §2 keeps it for parity) and a stairwell switch (`isStairwayLs`) ignores `pulse` while permanently on — document that | D | Structure File v17 p.133 (TimedSwitch); `switch.md` §2 | `TimedSwitch` builder in A.9 | – (`LC-B.14-1` only if you deviate from `pulse`) |
| IntercomV2 mute `mute/1` / `mute/0`, state `muted` | D | Structure File v17, IntercomV2 (R4 §2.13) | `IntercomV2` builder | `F#17` (intercom row) carried over |
| Comfort override switch semantics | I | `switch.md` §2 is the only witness; no room controller in the house | `aioloxone.controls.climate` helper named in A.11 | carry the `F#26`/`F#27` reference |
| LCV2 `presence/on`/`presence/off` | D | R4 §3.1 | `LightControllerV2` builder | – |
| A command reply never proves the switch moved | O | R4 §2.8 | B.5 read-back | – |

## Tests (real `hass` + fake Miniserver)

Use the B.3 fixtures (`setup_integration`, `feed`, `sent_commands`) and the
frozen fixture `tests/fixtures/LoxAPP3.json`.

- Each of the five fixture switches: `unknown` after setup; `feed` its state
  uuid → `on`/`off`; `hass.services.async_call("switch", "turn_on", {...},
  blocking=True)` sends the exact wire command; the state stays as it was
  until a fed value changes it.
- A locked control (`jLocked` with `locked: 1`, via an overlay
  `tests/fixtures/controls/B.14.json`) raises the translated
  `ServiceValidationError` and sends nothing.
- A command the fake rejects raises `HomeAssistantError` with
  `translation_key`.
- `snapshot_platform` for the switch platform alone.
- Parity: `tests/parity/test_parity.py` passes with the pending file gone.
- **Non-vacuity proof:** set the state optimistically in `turn_on`, swap
  `mute/1` and `mute/0`, and change the override unique-id suffix to
  `-override`; each must fail a named test. Record commands and failures
  in the commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: one prose line.
- `LIVE-CHECKS.md`: `LC-B.14-1` only if you change the TimedSwitch turn-on
  command from `pulse`. Note: the legacy integration sent `On`/`Off`
  capitalised for `Switch`; commands are
  case-insensitive [O] (R4 §2.1), so lower case is fine.

## Out of scope

The TimedSwitch remaining-time sensor (B.11), the alarm motion switch
(`dismv`, follow-up after B.20), Jalousie sun automation (B.17), any new
switch beyond parity.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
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
# below the recommended floor; only if D2 allows, else report "skipped: below floor"
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: the five parity unique ids and their entity ids as
produced. Note: the legacy integration sent the override as `override/1` /
`stopOverride` and LCV2 presence to
`<uuid>/presence` (`:411-415`); say which library builders replaced them.
