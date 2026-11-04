# WP-B.15: button platform

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.15-button` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.10, WP-A.11 (merged) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | S (≈ 1 day); may run as a bundle with B.14 and B.19 |
| Owner | none |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.15 -b wp/B.15-button main
cd ~/github/wt/ha-loxone-miniserver-B.15
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository: `docs/spec/entities/button.md`, `docs/spec/entities/storage-layout.md` §3, and
`docs/rework/research/04-loxone-protocol-and-features.md` §3.5–§3.7.

## Goal

The `button` platform owns **every** press-only action, whatever feature it
belongs to, so that feature WPs never edit `button.py`:

1. Parity: `Pushbutton`, the two `UpDownDigital` sides (`/up`, `/down`),
   intercom outputs (one per output sub-control, named by Loxone) and the
   intercom `Answer` button (`/answer`), for `Intercom` and `IntercomV2`.
   A `Pushbutton` of **type 511 is a scene, not a button** — B.7 builds it
   (`scene.md` §1); type 71 is a virtual input shown as a button and behaves
   exactly like a push button (`pulse`); a missing or other type is a plain
   push button (`button.md` §2).
2. New, from documented commands: Alarm acknowledge (`quit`, builder
   `Alarm.acknowledge` / `alarm_ack_command`), SmokeAlarm `mute_command` and
   `confirm_command` — **created only for a block whose
   `details.availableAlarms` advertises the capability** (static detail, read
   at creation) — and Ventilation filter acknowledge
   (`command_ack_filter_change`, clearing the `controlInfo` message that
   `fan.md` §5 surfaces). The new unique ids are **registered in
   `storage-layout.md` §3** and used verbatim: `<uuidAction>/quit`,
   `<uuidAction>/mute`, `<uuidAction>/confirm`,
   `<uuidAction>/ack-filter-change` (`/mute` cannot collide with the frozen
   intercom mute switch: a distinct `uuidAction` per control).
3. A press awaits the Miniserver reply through the B.5 decorator and raises
   a translated error on failure; a locked or read-only control offers no
   button (or refuses, per B.5's rule).
4. `tests/parity/pending/button.txt` is empty and deleted.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/button.md` — inventory, commands, the press echo, attributes.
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
### Parity records

Every `button` record in `tests/snapshots/entity_names.json` (the file is
the oracle): Pushbutton `<uuidAction>` (name `None`), UpDownDigital
`<uuid>/up` and `<uuid>/down`, Intercom and IntercomV2 `<uuid>/answer`, and
one output each with the output sub-control's own `uuidAction` (names taken
from Loxone, so not translated).

### Code from earlier WPs

`aioloxone.controls.inputs` (Pushbutton `command_pulse`, UpDownDigital with
`command_pulse(direction)` / `updown_pulse_command(UpDownDirection)` and
`updown_hold_command`), `aioloxone.controls.intercom` (outputs, answer),
`aioloxone.controls.security` (Alarm `acknowledge`/`alarm_ack_command`,
SmokeAlarm `mute_command`/`confirm_command`),
`aioloxone.controls.climate` (Ventilation `command_ack_filter_change`);
B.5's `registry.py`, `entity.py`, `commands.py`, `unique_ids.py`,
`devices.py`.

## Deliverables

- `custom_components/loxone_miniserver/button.py`: `SCHEMAS` and one
  `LoxoneButtonEntity` with `press_cmd` in the description;
  `PARALLEL_UPDATES = 1` (`foundation.md` §3: the button platform sends
  commands, so it updates serially).
- Unique-id builders live in `unique_ids.py` (B.5 owns that module — this
  platform **never edits it**); the §3 keys are registered, so if a builder
  for one of them is missing, report the gap rather than adding one here.
- `strings/en/button.json` (`answer`, `up`, `down`, `acknowledge_alarm`,
  `mute_smoke_alarm`, `confirm_smoke_alarm`, `acknowledge_filter`),
  `icons/button.json`.
- `tests/platforms/test_button.py` + snapshot; delete
  `tests/parity/pending/button.txt`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Pushbutton press = `pulse` ("if the button was only tapped"); type 511 is a scene (B.7), type 71 behaves as a push button | D | Structure File v17 p.110; `button.md` §2 | `Pushbutton.command_pulse` | – |
| Virtual rocker: impulse verbs `PulseUp`/`PulseDown` (since Config 8.0); the hold verbs activate a side and are the wrong verb for a press | D + [I] firmware spread, real type string | Structure File v17 p.134–135 (`UpDownLeftRight digital`); `F#18` | `updown_pulse_command`, `UpDownDirection` | `LC-R.5a-9` (+ `LC-A.9-4`) — the type filter may not match until this lands |
| Intercom outputs are Pushbutton sub-controls: press = `pulse` on the output's uuid | D / O | `button.md` §2 | A.10 | `F#17` carried |
| Intercom answer = `answer`, stops the bell | D | Structure File v17 p. 81/83 | A.10 | `F#17` |
| Alarm acknowledge `quit` acknowledges an active alarm, never arms or disarms | D | `button.md` §2 | `alarm_ack_command` | house alarm: press only with the owner present, read `level` back; the **secured-alarm question is open** — see Tests |
| SmokeAlarm `mute` / `confirm`, created only when `details.availableAlarms` advertises | D | `button.md` §2 | `mute_command`, `confirm_command` | volunteer hardware |
| Ventilation `ackFilterChange` clears `controlInfo` | D | `button.md` §2 | `command_ack_filter_change` | read-only first: does the house's Ventilation carry a filter-change message? |
| A `Code 200` reply does not prove the press happened; buttons have no state to read back | O | `foundation.md` §4 | – | – |

Buttons have no state to read back; do not invent one.

## Tests (real `hass` + fake Miniserver)

- Each parity button exists with the snapshot's entity id; `button.press`
  via `hass.services.async_call("button", "press", {...}, blocking=True)`
  sends the exact wire command to the exact uuid (output sub-control uuid,
  not the intercom's).
- New buttons appear only for controls that have the command (overlay
  `tests/fixtures/controls/B.15.json` with a SmokeAlarm, an Alarm and a
  Ventilation if the frozen fixture lacks what you need); a SmokeAlarm
  **without** `availableAlarms` gets no mute/confirm button; a **type-511
  Pushbutton creates no button here** (its scene belongs to B.7).
- A rejected command raises translated `HomeAssistantError`; a locked
  control raises translated `ServiceValidationError`.
- A secured Alarm `quit`: the Structure File does not settle whether `quit`
  works while the alarm is secured or needs a code first — **report that
  gap**; if your reading says a code is required, the button is not created
  for such a block (no code UI on a button) and the report says so.
- `snapshot_platform` for the button platform alone.
- **Non-vacuity proof:** send `on` instead of `pulse`, send to the intercom
  uuid instead of the output uuid, drop the `/answer` suffix. Each must
  fail a named test.

## Documentation

`CHANGELOG.md` (new acknowledge/mute buttons); `LIVE-CHECKS.md`
carry `F#17`, `F#18` (updated with the chosen command) and references to
`LC-R.5a-9`/`LC-A.9-4`; the secured-`quit` gap goes into your report.

## Out of scope

NfcCodeTouch output buttons (secured, post-1.0, R4 S11), central-object
buttons (post-1.0), event entities for pushbutton presses (B.16),
LightsceneRGB scenes (B.17), ClimateController `resetMaintenance`.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  checkout and package listed in `AGENTS.md`, and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools.
- Parity unique ids byte-for-byte; never set `entity_id`; no `_attr_icon`.
- Conventional commits (`feat(button): …`); no AI attribution trailers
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

README §4.8, plus: the UpDownDigital command used and why, the secured
`quit` gap, and the list of new unique-id keys with their §3 rows.
