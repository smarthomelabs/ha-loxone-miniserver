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
in this repository:
`docs/rework/research/04-loxone-protocol-and-features.md` §3.5–§3.7,
`docs/rework/research/01-current-state-audit.md` §4.3.

## Goal

The `button` platform owns **every** press-only action, whatever feature it
belongs to, so that feature WPs never edit `button.py`:

1. Parity: `Pushbutton`, the two `UpDownDigital` sides (`/up`, `/down`),
   intercom outputs (one per output sub-control, named by Loxone) and the
   intercom `Answer` button (`/answer`), for `Intercom` and `IntercomV2`.
2. New, from documented commands: Alarm acknowledge (`quit`), SmokeAlarm
   mute and confirm, Ventilation filter acknowledge (`ackFilterChange`).
   New unique ids follow the `<uuidAction>/<key>` convention the specs use
   (`storage-layout.md` §3: the frozen shapes and the new ids).
3. A press awaits the Miniserver reply through the B.5 decorator and raises
   a translated error on failure; a locked or read-only control offers no
   button (or refuses, per B.5's rule).
4. `tests/parity/pending/button.txt` (7 records) is empty and deleted.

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
### Parity records (`tests/snapshots/entity_names.json`, domain `button`)

7 buttons: Pushbutton `<uuidAction>` (name `None`), UpDownDigital
`<uuid>/up` and `<uuid>/down` (names "Up"/"Down"), Intercom and IntercomV2
`<uuid>/answer` ("Answer"), and one output each with the output
sub-control's own `uuidAction` (names "Door Lock", "Door Opener", taken
from Loxone, so not translated).

### Code from earlier WPs

`aioloxone.controls.inputs` (Pushbutton, UpDownDigital),
`aioloxone.controls.intercom` (outputs, answer),
`aioloxone.controls.security` (Alarm `quit`, SmokeAlarm `mute`/`confirm`),
`aioloxone.controls.climate` (Ventilation `ackFilterChange`); B.5's
`registry.py`, `entity.py`, `commands.py`, `unique_ids.py`, `devices.py`.

## Deliverables

- `custom_components/loxone_miniserver/button.py`: `SCHEMAS` and one
  `LoxoneButtonEntity` with `press_cmd` in the description;
  `PARALLEL_UPDATES = 1`.
- Unique-id builders for the new keys in `unique_ids.py` only if B.5 did
  not provide a generic `sub_uid(uuid, key)`; otherwise use it.
- `strings/en/button.json` (`answer`, `up`, `down`, `acknowledge_alarm`,
  `mute_smoke_alarm`, `confirm_smoke_alarm`, `acknowledge_filter`),
  `icons/button.json`.
- `tests/platforms/test_button.py` + snapshot; delete
  `tests/parity/pending/button.txt`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Pushbutton press = `pulse` ("if the button was only tapped") | D | Structure File v17 p.110 | `Pushbutton` builder | – |
| UpDownDigital: `PulseUp`/`PulseDown` exist since Config 8.0; the legacy integration sent `UpOn`/`DownOn` and never `…Off` | D / O | Structure File v17 p.134 (`UpDownLeftRight digital`); `F#18` | `updown_press_command(side)` in A.9 | Carry `F#18`. Recommended: `PulseUp`/`PulseDown` (a held `UpOn` never releases). If A.9 chose otherwise, follow A.9 and say so; the real type string is `LC-R.5a-9` |
| Intercom outputs are Pushbutton sub-controls: press = `pulse` on the output's uuid | D / O | `button.md` §2, R4 §3.6 | A.10 | `F#17` carried |
| Intercom answer = `answer` | D | R4 §2.13 | A.10 | F#17 |
| Alarm `quit` acknowledges | D | R4 §3.5 | A.10 | `LC-B.15-1` (unsecured alarm in the house: press after a test alarm only with the owner present; read `level` back) |
| SmokeAlarm `mute`, `confirm` | D | R4 §3.5 | A.10 | volunteer hardware |
| Ventilation `ackFilterChange` | D | R4 §3.3 | A.11 | `LC-B.15-2` (read-only first: is there a filter-change state on the house's Ventilation?) |
| A `Code 200` reply does not prove the press happened | O | R4 §2.8 | – | – |

Buttons have no state to read back; do not invent one.

## Tests (real `hass` + fake Miniserver)

- Each parity button exists with the snapshot's entity id; `button.press`
  via `hass.services.async_call("button", "press", {...}, blocking=True)`
  sends the exact wire command to the exact uuid (output sub-control uuid,
  not the intercom's).
- New buttons appear only for controls that have the command (overlay
  `tests/fixtures/controls/B.15.json` with a SmokeAlarm, an Alarm and a
  Ventilation if the frozen fixture lacks what you need).
- A rejected command raises translated `HomeAssistantError`; a locked
  control raises translated `ServiceValidationError`.
- A secured Alarm `quit`: decide from the Structure File whether it needs
  the code; if it does, the button is not created (no code UI on a button)
  and the report says so.
- `snapshot_platform` for the button platform alone.
- **Non-vacuity proof:** send `on` instead of `pulse`, send to the intercom
  uuid instead of the output uuid, drop the `/answer` suffix. Each must
  fail a named test.

## Documentation

`CHANGELOG.md` (new acknowledge/mute buttons); `LIVE-CHECKS.md`
`LC-B.15-1`, `LC-B.15-2`, and F#18 updated with the chosen command.

## Out of scope

NfcCodeTouch output buttons (secured, post-1.0, R4 S11), central-object
buttons (post-1.0), event entities for pushbutton presses (B.16),
LightsceneRGB scenes (B.17), ClimateController `resetMaintenance`.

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
- Parity unique ids byte-for-byte; never set `entity_id`; no `_attr_icon`.
- Conventional commits (`feat(button): …`); no AI attribution trailers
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

README §4.8, plus: the UpDownDigital command used and why, the secured
`quit` decision, and the list of new unique-id keys.
