# WP-B.8: cover (Jalousie, Gate, Window)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.8-cover` off `main` |
| Depends on | WP-B.5, WP-A.10 (merged) |
| Runs in parallel with | all other platform WPs; WP-B.28 waits for this one (it registers the cover entity services) |
| Size | M (≈ 1.5 days) |
| Owner | hardware, after merge: F#34 (Gate stop) and the open cover checks `LC-R.5a-5` (gate position word and orientation), `LC-A.10-1` (library-owned: repeat-equal slat command) and `LC-A.10-2` (library-owned: Window stop) on the house; writes need the owner's explicit permission at the time |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.8 -b wp/B.8-cover main
cd ~/github/wt/ha-loxone-miniserver-B.8
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §3.2 (Jalousie, Gate, Window), and
`docs/spec/entities/cover.md` (semantics §2, commands §3, features §4, device
class §5, attributes §6).

## Goal

1. Every cover record of your domain in `tests/snapshots/entity_names.json`
   reappears with an identical unique id and entity id.
2. Jalousie: position through the library's `jalousie_open_percent`
   (Loxone 0 = up, 1 = down → HA 100 = open, inverted), tilt from
   `shadePosition`, open/close/stop, set position (`manualPosition/{100−p}`),
   set tilt through the **module-level** `lamelle_command(position, jitter=0)`
   — pass `jitter=0` for the bare `manualLamelle/{target}`; jitter is
   **banned** until library `LC-A.10-1` shows a repeat-equal slat command is
   actually ignored (`cover.md` §3, owner decision Q1) — device class from
   `details.animation` through `cover_kind(animation)`: **no "awning" class
   exists** — `cover_kind` answers no class for animation `3` (the document's
   "Not supported") and `6` (unnamed), like every unnamed value (`cover.md` §5).
3. Gate: `active` −1/0/1 → opening/closing/stopped, `open`, `close`, `stop`
   behind `gate_stop_command` (F#34 open: halt, not reverse). Position is
   **read-only until `LC-R.5a-5` passes** (`cover.md` §4): the gate's position
   *word* is undocumented, so `SET_POSITION` is not advertised and no write
   goes out before the check lands; `gate_position_command` is the single flip
   point when it does. Device class `garage`/`gate`/`door` from
   `cover_kind(animation, gate=True)`.
4. Window: `fullopen`, `fullclose`, `moveToPosition/{p}` (0 = closed),
   unconditional `stop` through `window_stop_command` (`F#34`),
   opening/closing from `direction`.
5. Entity methods `async_enable_sun_automation`,
   `async_disable_sun_automation`, `async_quick_shade` on the Jalousie
   entity, sending `jalousie_auto_command`'s `auto` / `NoAuto` / `shade`;
   the automation **state** is `autoActive` (`Jalousie.auto_state_uuid`)
   decoded by `jalousie_auto_mode` — the control's `mode` state is never
   read (`cover.md` §2/§6, G.11). WP-B.28 registers the services that call
   the methods (do not register services here).
6. Moving state and position are unknown until the Miniserver reports
   them; no optimistic position after a command.
7. Extra attributes per `cover.md` §6: Jalousie `automatic_text`,
   `is_sun_automation_enabled` (the decoded `autoActive`, frozen `is_`
   spelling), `target_position`, `safety_active`, `movement_locked` —
   **safety and locked are cover attributes here, not B.13 binary sensors**;
   the lock trio of `foundation.md` §5 rides on top of them as always.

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
builders; `cover_kind`, `jalousie_open_percent`, `lamelle_command`,
`jalousie_position_command`, `gate_stop_command`, `gate_position_command`,
`window_stop_command`, `jalousie_auto_command`, `jalousie_auto_mode`),
B.5 `registry.py`/`entity.py`/`commands.py`, the `cover.py`
stub, B.3 harness (`loxone_harness`).

## Deliverables

- `custom_components/loxone_miniserver/cover.py`: `SCHEMAS`, entity
  classes for Jalousie, Gate, Window; the three entity methods above;
  `PARALLEL_UPDATES = 1` — `foundation.md` §3 (owner decision O2): cover
  sends commands, the serialised latency is the accepted cost there.
- `strings/en/cover.json` (exceptions, e.g. `sun_automation_unsupported`),
  `icons/cover.json` only if needed.
- `tests/platforms/test_cover.py` + snapshot; delete
  `tests/parity/pending/cover.txt`.

## Parity target

Every record of your domain (`cover`) in
`tests/snapshots/entity_names.json` — the snapshot is the list, no count is
quoted here. All carry `<uuidAction>` ids; device classes come from
`cover_kind` as above (a fixture Jalousie with `animation: true` and one
with `0` land on the classes `cover.md` §5 gives them, not on a remembered
class).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Jalousie position inverted (Loxone 1.0 = closed) | [O] live-verified | `cover.md` §2 | `jalousie_open_percent` | – |
| Slat command bare: `lamelle_command(position, jitter=0)`; jitter banned until a repeat-equal command is proven ignored | — decided (Q1) | `cover.md` §3 | module-level `lamelle_command` | `LC-A.10-1` (library-owned) |
| Gate `stop` stops a moving gate | [I] | F#34 | `gate_stop_command` | F#34 |
| Gate position **write** refused until the word and orientation are confirmed (read-only position until then) | [I] | `cover.md` §3/§4 | `gate_position_command` (the single flip point) | `LC-R.5a-5` |
| Window `stop` unconditional | [I] | `cover.md` §3 | `window_stop_command` | `LC-A.10-2` (library-owned: does a Window need stop, does it work mid-move) |
| Device class from `animation`, no class for unnamed values (no "awning"; `3` and `6` give none) | [D] details / decided mapping | `cover.md` §5 | `cover_kind` | – |
| Sun automation `auto` / `NoAuto`; quick shade `shade`; the **state** is `autoActive` | [D] state source / commands R4 §3.2 | `cover.md` §2/§6, `select.md` §3 | `jalousie_auto_command`, `jalousie_auto_mode` | – |

## Tests

- Parity: every cover record of `tests/snapshots/entity_names.json` —
  unique ids, entity ids, device classes.
- Jalousie: push `position` 0.25 → `current_cover_position` 75; tilt from
  `shadePosition`; `cover.set_cover_position` 30 sends
  `manualPosition/70`; `cover.set_cover_tilt_position` sends a **bare**
  `manualLamelle/{…}` (no jitter digits in the segment); open/close/stop
  strings; position unchanged until the fake pushes a new value.
- Gate: `active` 1 → opening, −1 → closing; `stop` sends the helper's
  command; **no `SET_POSITION` feature is advertised and a position write
  raises while `LC-R.5a-5` stands open**.
- Window: open/close/set position/stop strings; direction → opening/closing.
- Entity methods: calling them on the entity (through
  `hass.services.async_call` once B.28 exists; until then via the entity
  object obtained from the platform in a test helper) sends `auto`,
  `NoAuto`, `shade`.
- Locked Jalousie refuses commands with the translated error.
- Snapshot.
- **Non-vacuity:** drop the inversion; make `stop` conditional again on
  the Window; let the gate advertise `SET_POSITION`; add jitter back to
  the slat command; record failing tests.

## Documentation

CHANGELOG; `LIVE-CHECKS.md`: carry F#34; the open questions live under
`LC-R.5a-5`, `LC-A.10-1` and `LC-A.10-2` (no new ids invented here).

## Out of scope

Service registration (B.28), the sun-automation select (B.17), problem
binary sensors (B.13 — but **safety and locked are not built there**: they
are cover attributes, `cover.md` §6), central covers, `PartiallyOpen`
button (post-1.0, R4 §3.2).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the code of
  the legacy checkout and package listed in `AGENTS.md`, and never copy from
  them or from a rewrite of them. A rule whose only witness is a legacy
  implementation is [I]: it needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(cover): …`; no AI attribution trailers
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
# HA matrix: CI runs min/latest/beta; the local floor venv is the one
# documented in docs/development.md (README §4.6).
```

## Report

README §4.8, plus the entity-method names B.28 must call and the live
checks the owner may run on the Gate and Jalousie.
