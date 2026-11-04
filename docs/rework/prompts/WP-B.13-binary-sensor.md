# WP-B.13: binary_sensor (InfoOnlyDigital, presence, smoke, window contacts, locks)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.13-binary-sensor` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.10 (merged) · **WP-B.12 merged first** — queue order per `RUN-B.13` (nothing of B.12's output is consumed; the order is the queue's, not a data dependency) |
| Runs in parallel with | all other platform WPs |
| Size | M (≈ 1.5 days) |
| Owner | none (no InfoOnlyDigital, SmokeAlarm, PresenceDetector or WindowMonitor in the house); volunteers for F#16, F#23, F#24 |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.13 -b wp/B.13-binary-sensor main
cd ~/github/wt/ha-loxone-miniserver-B.13
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §3.2 (WindowMonitor), §3.5 (SmokeAlarm,
PresenceDetector), §3.7 (InfoOnlyDigital), §4 "Locks", §5 M8, S6;
`F#16`, `F#24` and `LC-R.5a-16` (unknown until the first value, the decoding of a
window monitor, the word set a digital state can arrive in).

## Goal

1. Every `binary_sensor` record of your domain in
   `tests/snapshots/entity_names.json` reappears with identical unique ids
   and entity ids.
2. Every binary sensor is `unknown` (`is_on is None`) until its first
   value; one pure parser (A.9 `digital_value_is_on`): numbers `> 0` on;
   numeric strings as numbers (`"0"`, `"0.0"` off); `"on"`/`"off"` any
   case; anything else keeps the previous state. No override of HA's final
   `state` property.
3. InfoOnlyDigital device class from the inference in `binary_sensor.md` §3
   through the library's `infer_digital_kind` (details `text.on/off` labels,
   category; the wording table is open: `F#16` + library `LC-A.9-6`).
4. PresenceDetector → device class **`presence`**, and **no occupancy
   move** (`binary_sensor.md` §2, E-19: an occupancy class would be a
   takeover-visible class change and the migration helper is retired by the
   ids owner — do not raise the question again). The Ventilation `presence`
   **input** becomes a binary_sensor (class `presence`, "the presence input
   is active" — not a room-occupancy claim) with unique id = the `presence`
   **state uuid**, no suffix, on the ventilation device
   (`storage-layout.md` §3; take the id from
   `tests/snapshots/entity_names.json`); a legacy version put it on the fan
   platform and B.10 declares that entity id a parity exception; the new
   entity id is whatever HA derives, document it. Whether a Gen-2 block
   actually pushes it: `LC-I.F9-5`.
5. SmokeAlarm: a primary binary sensor (`smoke`, `binary_sensor.md` §1); the
   live `alarmCause` bitmask is a **translated attribute** (`smoke_causes`,
   an unreadable mask claims no cause); plus one cause sensor per cause the
   block can report (`binary_sensor.md` §3), device classes
   `smoke`/`moisture`/`heat`/`problem`, unique ids
   `<uuidAction>-cause_<name>` with `<name>` the library `SmokeCause` name
   **verbatim** (`smoke`, `water`, `temperature`, `arc_fault`) — the id
   format is **registered in `storage-layout.md` §3**, so nothing here
   touches `unique_ids.py` (B.5 owns it) and nothing invents a spelling;
   cause sensors are diagnostic and **disabled by default**; whether cause
   bits arrive while idle or several at once is `LC-I.F9-4`.
6. Window contacts (`<contact uuid>-window`, device class window, on when
   tilted or open) and lock sensors (`<contact uuid>-lock`, device class
   lock, on = unlocked): the lock entity **appears once the contact has
   pushed a lock bit at least once — or already exists in the registry**
   (takeover), as `binary_sensor.md` §4 says. Bit decoding incl. a single
   `8`/`16` value goes through the library decoder, never a local mask.
7. **No `<uuidAction>-locked` sensor anywhere** (`binary_sensor.md` §2): the
   lock fact is the shared `locked`/`locked_by`/`lock_reason` attributes
   (`foundation.md` §5), the id is **unregistered** in `storage-layout.md` §3
   and this package must not register or build it. A test asserts no
   `-locked` entity is ever created; whether a taken-over house still holds
   one is the registry question `LC-I.F7-2`.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/binary_sensor.md` — inventory, the on semantics (which shared
  decoder rule applies), device-class inference, the window-monitor contacts,
  attributes.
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

`aioloxone.controls.inputs` (InfoOnlyDigital, `infer_digital_kind`),
`.security` (PresenceDetector, `SmokeCause`, `smoke_causes`), `.shading`
(WindowMonitor, contact decoding), `.climate` (Ventilation presence state),
`aioloxone.structure` (jLocked, restrictions — attributes via B.5);
B.5 `devices.py` (window-contact device), `entity.py` (the lock trio);
`binary_sensor.py` stub; B.3 harness (`loxone_harness`).

## Deliverables

- `custom_components/loxone_miniserver/binary_sensor.py`: `SCHEMAS`,
  `PARALLEL_UPDATES = 0` (`foundation.md` §3: read-only platform).
- `strings/en/binary_sensor.json` (names: Contact, Lock, cause sensors);
  `icons/binary_sensor.json` if needed.
- `tests/platforms/test_binary_sensor.py` + snapshot; overlay
  `tests/fixtures/controls/B.13.json` (SmokeAlarm with `alarmCause`, a
  lockable control).
- Delete `tests/parity/pending/binary_sensor.txt`.

## Parity target

Every `binary_sensor` record of your domain in
`tests/snapshots/entity_names.json` (the file is the oracle): the
`<contact uuid>-window` contacts, `<uuidAction>` InfoOnlyDigital,
`<uuidAction>` SmokeAlarm, `<uuidAction>` PresenceDetector. Plus the
Ventilation presence (unique id carried over, new domain) and the new
registered `<uuidAction>-cause_<name>` ids from Goal 5. No `-locked` row
exists or is produced.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Unknown until first value; string/number parsing | [O]/[I] | `foundation.md` §7 | `digital_value_is_on` | `LC-R.5a-16` |
| InfoOnlyDigital device-class inference | [I] | `binary_sensor.md` §3 | `infer_digital_kind` | `F#16`, library `LC-A.9-6` |
| Window bits incl. lock/unlocked-only pushes | [D] | `binary_sensor.md` §4, `sensor.md` §9 | library contact decoding | `F#24` |
| Smoke cause bits and their names | [D] v17, [I] push behaviour | `binary_sensor.md` §3 | `smoke_causes`, `SmokeCause` | `LC-I.F9-4` (volunteer, test alarm) |
| PresenceDetector class `presence`, no occupancy move | [D] + owner ruling | `binary_sensor.md` §2 | — | – |
| Ventilation `presence` input actually pushed | [I] | `binary_sensor.md` §1 | `digital_value_is_on` | `LC-I.F9-5` |
| `jLocked` `{locked 0/1/2, reason}` → attributes, never a `-locked` entity | [D] v16+ | `foundation.md` §5, `binary_sensor.md` §2 | B.5 lock trio | `F#28`, registry `LC-I.F7-2` |

## Tests

- Parity: every id of your domain and its entity id; Ventilation presence
  now in `binary_sensor` with the carried state-uuid unique id.
- Unknown before first value, then on/off for numbers, `"0"`, `"1"`,
  `"On"`, `"off"`, `""` (keeps previous).
- Device class inference cases from `binary_sensor.md` §3, one per keyword table
  entry plus a labelled control that must stay classless.
- Window contact: tilted/open on, closed off; lock sensor appears only after
  a lock-bit push (or when it already exists in the registry).
- Smoke: main sensor plus each cause bit → its `…-cause_<name>` sensor with
  the verbatim name (`arc_fault` included); causes disabled by default;
  unreadable mask claims no cause.
- **No `-locked` entity is ever created**, for any lockable control; the
  lock fact appears only as the `locked`/`locked_by`/`lock_reason`
  attributes on the control's own entities.
- Snapshot.
- **Non-vacuity:** start with `off` instead of unknown; read `"0"` as on;
  create the lock sensor without a lock-bit push; create a `-locked`
  sensor; record failing tests.

## Documentation

CHANGELOG (Ventilation presence moves from `fan` to `binary_sensor`;
smoke causes; the dropped `-locked` idea explained for houses that still
hold one); `LIVE-CHECKS.md` carry F#16, F#24, F#28 and references to
`LC-I.F9-4`, `LC-I.F9-5`, `LC-I.F7-2`, library `LC-A.9-6`.

## Out of scope

Window-monitor counters and position sensors (B.11), Jalousie safety /
problem sensors (post-1.0 unless trivial: list them as follow-ups), alarm
level (B.20/B.16), Wallbox2/PowerUnit binary states (**not in 1.0**, see
`binary_sensor.md` — this package does not read B.12's outputs; it still merges after B.12 per the `RUN-B.13` queue order).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  checkout and package listed in `AGENTS.md`, and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(binary_sensor): …`; no AI attribution trailers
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

README §4.8, plus the new unique-id formats you introduced (for B.5's
`unique_ids.py` table and the takeover docs) and the new entity id of the
Ventilation presence sensor.
