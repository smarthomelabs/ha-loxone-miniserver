# WP-B.16: event platform (pushbuttons, doorbell, NFC accesses, Tracker, notifications)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.16-event` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.10, WP-A.12 (merged) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | M (≈ 1.5–2 days) |
| Owner | hardware, after merge: NFC Code Touch and Tracker in the owner's house (read-only observation, `LC-B.16-1`, `LC-B.16-2`) |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.16 -b wp/B.16-event main
cd ~/github/wt/ha-loxone-miniserver-B.16
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/research/02-ha-best-practices.md` §2.7 (event entities,
`ButtonEventType`, no device triggers),
`docs/rework/research/04-loxone-protocol-and-features.md` §3.2 (NfcCodeTouch),
§3.6 (Intercom, Tracker), §2.9 (`globalStates.notifications`), §4 rows
"Alarms with history" and "Notifications", and proposal §5.1 row 5.

## Goal

Event entities replace the legacy bus events and device-trigger wishes
(R2 §0.3): automations trigger on entity state, not on `loxone_event`.

1. **Doorbell** (parity): `Intercom`/`IntercomV2` `<uuid>/bell`,
   `EventDeviceClass.DOORBELL`, event type `ring`, fired on a rising `bell`
   edge only.
2. **NFC access** (replaces the legacy `loxone_nfc_auth` bus event): one
   event entity per NfcCodeTouch; event types for granted / denied (from
   the history entry type, if A.10 decodes it; otherwise one type
   `access`); attributes `user` and the access type; **never** `lastcode`,
   `lasttag` or `lastid`.
3. **Pushbutton presses**: `EventDeviceClass.BUTTON`, standard
   `ButtonEventType` types derived from `active` edges (`press` on 0→1;
   add `release` only if the edge model justifies it). Disabled by default
   (noisy).
4. **Tracker**: one event per new entry line (the legacy integration kept a
   255-character sensor; that sensor stays in B.11 for parity).
5. **Notifications**: one event entity on the hub device for
   `globalStates.notifications` (title, message, level, uuid).
6. **Alarm level change**: event on the Alarm device when `level` changes
   (types `alarm`, `cleared`).
7. A start, a reconnect or a structure reload is a **baseline**, never an
   event (`event.md` §2).
8. `tests/parity/pending/event.txt` (2 records: the two `/bell` doorbells)
   is empty and deleted.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/event.md` — inventory, edges not levels, the NFC access detail
  and what must never appear, intercom extras, naming.
- `docs/spec/entities/services-and-events.md` §2 for what replaces the old bus
  events, so the event entities carry the use cases they carried.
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

`aioloxone.controls.intercom` (bell), `aioloxone.controls.security`
(NfcCodeTouch, Alarm level, Tracker; the credential state list from
`aioloxone.structure`, A.8), `aioloxone.controls.inputs` (Pushbutton),
`aioloxone.controls.system` (notifications); B.5's registry and entity.

## Deliverables

- `custom_components/loxone_miniserver/event.py`: `SCHEMAS`, one
  `LoxoneEventEntity` with an `edge_fn(previous, current) -> list[(type,
  attrs)]` in the description, baseline handling on (re)connect;
  `PARALLEL_UPDATES = 0`.
- Unique ids: parity `<uuid>/bell`; new: `<uuid>/access` (NFC),
  `<uuid>/press` (Pushbutton), `<uuid>/entries` (Tracker),
  `<uuid>/level` (Alarm), `<serial>-loxone_notifications` (hub). Add them
  to `unique_ids.py` with tests.
- `strings/en/event.json` (entity names and every `event_type` state
  translation), `icons/event.json`.
- `tests/platforms/test_event.py` + snapshot; delete
  `tests/parity/pending/event.txt`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `bell` is 1 while ringing; a ring = rising edge | D / O | Structure File v17 Intercom; `event.md` §2 | `doorbell_rang(prev, cur)` | `F#17` (intercom) and `LC-R.5a-1` |
| An NFC access is a change of `historyDate` (ms timestamp); `codeDate` changes when a code is edited | D / O partial | Structure File v17 NfcCodeTouch; `event.md` §3; `F#21` partially confirmed | `nfc_access_occurred(prev, cur)` | `LC-B.16-1`: tap a tag on the house reader, observe exactly one event, no credential in the attributes |
| Granted vs denied from the `history` entry `type 0–13` | D (types) / I (mapping) | R4 §2.13 | `nfc_access_kind(type)` in A.10 | part of `LC-B.16-1` |
| Credential states (`lastcode`, `lasttag`, `lastid`) never leave the library | project rule | proposal §3 rule 5, `foundation.md` §10, `F#21` | A.8 credential list | test |
| Pushbutton `active` 0→1 is a press | D | Structure File v17 p.110 | `pushbutton_edges` | volunteer |
| Tracker `entries`: `|`-separated, `\x14` newline, at most `maxEntries` | D | Structure File v17 p.134 | `tracker_new_entries(prev, cur)` (diff, not re-emit) | `LC-B.16-2` (house Tracker: arm/disarm alarm logs an entry; one event per new line) |
| Notification push shape `{uid, ts, type 10, title, message, data{lvl, uuid}}` | D | R4 §2.9 | A.12 | volunteer |
| Alarm `level > 0` = alarm, back to 0 = cleared | D | R4 §3.5 | A.10 | – |
| Baseline after start/reconnect never fires | design | `event.md` §2 | entity base | test |

## Tests (real `hass` + fake Miniserver)

- Doorbell: `feed(bell, 1)` → one `ring` event (state = timestamp,
  attribute `event_type == "ring"`); `1` again → no new event; `0` then `1`
  → second event. Reconnect while `bell == 1` → no event.
- NFC: first `historyDate` value after setup → no event; a new value →
  one event with `user` from `lastuser`; feed `lastcode`/`lasttag` values
  and assert they appear in no state, no attribute, no bus event, no log
  record (caplog at DEBUG).
- Pushbutton, Tracker (two new lines in one update → two events, in
  order), notifications, alarm level, each with a baseline test.
- `snapshot_platform` for the event platform (enabled and
  disabled-by-default entities).
- **Non-vacuity proof:** fire on every `bell` value instead of the rising
  edge; trigger NFC on `codeDate`; remove the baseline; let `lastcode` into
  the attributes. Each must fail a named test.

## Documentation

- `CHANGELOG.md`: the new event entities; `loxone_nfc_auth` is replaced by
  the NFC event entity (C.6 provides the opt-in legacy bus event).
- `LIVE-CHECKS.md`: `LC-B.16-1`, `LC-B.16-2`; F#21 updated.
- `docs/integration.md` "Supported functionality": events section (one
  automation example per event entity, UI first).

## Out of scope

Legacy bus events and `loxone_send` (C.6), integration triggers
(`triggers.yaml`; only if docs-triggers needs them later), control history
(`gethistory`, post-1.0), NFC history polling beyond what the state stream
gives.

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
- Never log, fire or expose NFC codes, tags or ids; the test above must
  pin it.
- Conventional commits (`feat(event): …`); no AI attribution trailers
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

README §4.8, plus: the event types per entity, the new unique-id keys, and
the exact owner steps for `LC-B.16-1` and `LC-B.16-2`.
