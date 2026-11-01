# WP-B.8: cover (Jalousie, Gate, Window)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.8-cover` off `main` |
| Depends on | WP-B.5, WP-A.10 (merged) |
| Runs in parallel with | all other platform WPs; WP-B.28 waits for this one (it registers the cover entity services) |
| Size | M (≈ 1.5 days) |
| Owner | hardware, after merge: F#34 (Gate stop) and `LC-B.8-*` on the house (one Gate, one Jalousie); writes need the owner's explicit permission at the time |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.8 -b wp/B.8-cover main
cd ~/github/wt/ha-loxone-miniserver-B.8
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §3.2 (Jalousie, Gate, Window), R1 §3.2 rows
"Jalousie position inversion" and "Window stop".

## Goal

1. The 4 covers in the frozen identity list reappear with identical unique ids and
   entity ids.
2. Jalousie: position (Loxone 0 = up, 1 = down → HA 100 = open,
   inverted, live-verified), tilt from `shadePosition`, open/close/stop,
   set position (`manualPosition`), set tilt (`manualLamelle`, with the
   jitter workaround behind the A.10 helper), device class from
   `details.animation` (blind/shutter/awning/curtain).
3. Gate: position 1 = open, `active` −1/0/1 → opening/closing, `open`,
   `close`, `stop` behind `gate_stop_command` (F#34 open), set position
   only where `cover.md` §4 gives the feature, device class garage/gate from
   `animation`.
4. Window: `fullopen`, `fullclose`, `moveToPosition/…`, unconditional
   `stop` (`F#34`), opening/closing from `direction`.
5. Entity methods `async_enable_sun_automation`,
   `async_disable_sun_automation`, `async_quick_shade` on the Jalousie
   entity; WP-B.28 registers the services that call them (do not register
   services here).
6. Moving state and position are unknown until the Miniserver reports
   them; no optimistic position after a command.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/cover.md` — inventory, position and tilt semantics, commands,
  features, device class, the frozen extra attributes.
- `docs/spec/entities/select.md` §3 (sun automation) and `binary_sensor.md` §4
  (window-monitor contacts) for the neighbours of a cover.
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

`aioloxone.controls.shading` (`Jalousie`, `Gate`, `Window` and their
builders), B.5 `registry.py`/`entity.py`/`commands.py`, the `cover.py`
stub, B.3 harness.

## Deliverables

- `custom_components/loxone_miniserver/cover.py`: `SCHEMAS`, entity
  classes for Jalousie, Gate, Window; the three entity methods above;
  `PARALLEL_UPDATES = 1` (or `0` per B.5).
- `strings/en/cover.json` (exceptions, e.g. `sun_automation_unsupported`),
  `icons/cover.json` only if needed.
- `tests/platforms/test_cover.py` + snapshot; delete
  `tests/parity/pending/cover.txt`.

## Parity target (domain `cover`: 4)

All `<uuidAction>`: Gate `63746c3a-017f-…`, Window `63746c3a-017b-…`,
Jalousie `63746c3a-0172-…` and `63746c3a-019b-…` (one fixture Jalousie
has `animation: true`, the other `0`; keep the device class each one had
in the legacy behaviour).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Jalousie position inverted (Loxone 1.0 = closed) | [O] live-verified | R1 §3.2 | A.10 `jalousie_position_to_percent` (or the name A.10 chose) | – |
| Lamelle command with jitter | [O] observed workaround | `cover.md` §3 (why the jitter is there) | `_lamelle_command` (A.10) | – |
| Gate `stop` stops a moving gate | [I] | F#34, upstream `a802e1b` | `gate_stop_command` | F#34 |
| Gate position command | [I] | `cover.md` §3 | `gate_set_position_command` | LC-B.8-1 |
| Window `stop` unconditional | [I] | `cover.md` §3 | A.10 window builder | LC-B.8-2 (volunteer with a Window) |
| Device class from `animation` | [D] details, [I] mapping | `cover.md` §5 | A.10 | – |
| Sun automation via `auto` / `NoAuto`; quick shade via `shade` | [D] | R4 §3.2 Jalousie commands | A.10 builders | LC-B.8-3 |

## Tests

- Parity: 4 unique ids, entity ids, device classes.
- Jalousie: feed `position` 0.25 → `current_cover_position` 75; tilt from
  `shadePosition`; `cover.set_cover_position` 30 sends
  `manualPosition/70`; open/close/stop strings; position unchanged until
  the fake pushes a new value.
- Gate: `active` 1 → opening, −1 → closing; `stop` sends the helper's
  command.
- Window: open/close/set position/stop strings; direction → opening/closing.
- Entity methods: calling them on the entity (through
  `hass.services.async_call` once B.28 exists; until then via the entity
  object obtained from the platform in a test helper) sends `auto`,
  `NoAuto`, `shade`.
- Locked Jalousie refuses commands with the translated error.
- Snapshot.
- **Non-vacuity:** drop the inversion; make `stop` conditional again on
  the Window; record failing tests.

## Documentation

CHANGELOG; `LIVE-CHECKS.md`: carry F#34, add LC-B.8-1..3.

## Out of scope

Service registration (B.28), the sun-automation select (B.17), safety /
locked / problem binary sensors (B.13), central covers, `PartiallyOpen`
button (post-1.0, R4 §3.2).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(cover): …`; no AI attribution trailers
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

README §4.8, plus the entity-method names B.28 must call and the live
checks the owner may run on the Gate and Jalousie.
