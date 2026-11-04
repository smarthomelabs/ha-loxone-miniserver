# WP-B.27: HA → Loxone value picker (value links)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.27-value-picker` off `main` |
| Depends on | WP-B.4 (`subentry_flow.py` extension point), WP-B.5 (command path), WP-A.9 (typed Slider, Switch, Pushbutton, TextInput, UpDownAnalog controls with command builders) |
| Runs in parallel with | WP-B.26 and WP-B.28 (wave 9a; B.27 owns `subentry_flow.py` and `value_links.py`) — never with the wave-8 platform WPs |
| Size | M (≈ 2 days) |
| Owner | **D17** storage (if unanswered: one config subentry per link) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.27 -b wp/B.27-value-picker main
cd ~/github/wt/ha-loxone-miniserver-B.27
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/00-rework-proposal.md` §5.1 item 7 and §5.3 (never rewrite
the Miniserver program); `docs/rework/research/05-community-and-competitors.md`
§5.2 (differentiator 3) and the "HA to Loxone data flow" row;
`docs/rework/research/04-loxone-protocol-and-features.md`
§2.8 (Code 200 proves nothing), §3.7 (Slider, Switch, Pushbutton,
UpDownAnalog), §6.1 (smartmacherei UDP push, as a user need);
`docs/rework/research/02-ha-best-practices.md` §2.5 (subentries).
*Structure File* v17, cited **by page** (WP-R §3): the "Covered Config
Items" of `Pushbutton` ("Virtual Input (Pushbutton)"), `Slider`
("Virtual Input (Slider)"), `Switch` ("Virtual Input (Switch)"),
`TextInput` ("Virtual text input"), `UpDownLeftRight digital`/`analog`.

## Goal

Users want Home Assistant values (a temperature from a Zigbee sensor, an
electricity price, presence from a phone) in their Loxone program. Today
they write automations that call `loxone.event_websocket_command`, or
install a tool that rewrites the Miniserver program (smartmacherei). This
WP adds a supported, UI-only path that uses the documented websocket API
and never changes the customer's program:

1. A config **subentry** type `value_link` under a Miniserver entry: pick a
   source HA entity (`EntitySelector`, optional attribute), a target
   Loxone **virtual input** control from the structure (only controls whose
   type is one a virtual input visualises as: `Slider`, `Switch`,
   `Pushbutton`, `TextInput`, `UpDownAnalog`; filtered to writable ones:
   not read-only by `restrictions`, not locked), and a transform:
   numeric (scale, offset, clamp to the control's min/max, rounding to its
   step), boolean (on/off mapping, `on`/`off`/`pulse` per type), or text
   (template-free; truncation to `max_length` — the detail's
   `maxLength` spelling accepted as the alias, `text.md` §2).
2. A listener per link sends on state change through the B.5 command path,
   with a **minimum interval** (default 5 s, configurable) and
   **send-on-change only** (no resend of an equal value), plus an initial
   send when the link is created and after each reconnect.
3. Each send is read back (the target's state must reflect the value
   within the timeout); a link whose sends are not confirmed three times in
   a row is recorded (it might point at a control the program never uses,
   or the Miniserver rejects it silently). **Repair or diagnostics:**
   `value_link_unconfirmed` may become a repair issue only if it passes the
   user-fixable test (`AGENTS.md`: repairs only for user-fixable problems —
   the owner can retarget or remove the link, which arguably passes);
   if you cannot state the owner's fix in one translated sentence, put the
   unconfirmed state in the link's diagnostic sensor and the entry's
   diagnostics instead. Name the choice and the test in the report.
4. `unknown`/`unavailable` source states are never sent (configurable
   "send a fallback value" is out of scope).
5. Each link has a diagnostic sensor (disabled by default) on the target
   control's device, unique id `<uuidAction>-link_<subentry-id>`
   (`storage-layout.md` §3, pre-registered by B.5 — the config-subentry id
   is stable across reloads): last sent
   value and time, last confirmation result.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/foundation.md` §4 (commands, and why a reply is not a result)
  and §5 (a locked control does not act on commands).
- `docs/spec/entities/services-and-events.md` §1 for the raw-command action the picker
  uses, and the inventories in `number.md`, `switch.md`, `text.md`, `button.md` for the
  input controls an owner can link.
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

B.4 `subentry_flow.py` (`async_get_supported_subentry_types` returns
`{}`); B.5 `commands.async_send(…, verify=True)`, `CommandResult.verified`;
A.9 control classes and their command builders (`Slider`, `Switch`,
`Pushbutton`, `TextInput`, `UpDownAnalog` and their `command_*` builders —
e.g. `command_pulse`, plus the module function `text_input_command`; use
the names shipped in `controls/inputs.py` at library `main`); A.8
restrictions/lock flags; B.3 runtime and
reconnect events.

## Deliverables

- `subentry_flow.py`: `ValueLinkSubentryFlow(ConfigSubentryFlow)` with
  steps `user` (source entity), `target` (control picker grouped by room;
  a `SelectSelector` of eligible controls), `transform` (fields depend on
  the target type, using `visible=` conditions where helpful, 2026.11),
  and `reconfigure`; `async_get_supported_subentry_types` returns
  `{"value_link": ValueLinkSubentryFlow}`.
- `value_links.py`: `ValueLink` dataclass from subentry data,
  `transform_value(link, state) -> str | None` (pure; one function per
  kind), `async_setup_value_links(hass, entry)` (called from `entry.py`
  after the session starts: add one line through the existing post-start
  hook in `entry.py`, or ask B.3's hook if one exists; document the edit),
  `async_track_state_change_event` listeners with owned unsubscribes,
  rate limiting, reconnect resend, the unconfirmed counter and its
  chosen surface (repair or diagnostics, per Goal 3).
- `sensor.py`: **no edit** — B.5 pre-wires the one import line for
  `value_links.SCHEMAS` (the per-link diagnostic sensors); B.11 owns
  `sensor.py`.
- `strings/en/value_links.json` (your own fragment: config_subentries
  texts, the sensor name, and the issue texts only if you kept the repair),
  `icons/value_links.json`.
- `docs/decisions/B.27-value-links.md`: subentries vs options (D17), why
  only virtual-input visualised types, why no program rewrite.
- `tests/value_links/`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| A virtual input is visualised as Pushbutton (type 71), Slider, Switch, TextInput or UpDownLeftRight | [D] | Structure File v17 "Covered Config Items" | target filter `is_value_link_target(control)` | – |
| Slider/UpDownAnalog command is the value itself; Switch `on`/`off`; Pushbutton `pulse`; TextInput the text | [D] | R4 §3.7; Structure File | A.9 builders (`command_pulse`, `text_input_command`, …) | `LC-I.B27-1`: owner links an HA number helper to a virtual input Slider (if the house has none, a volunteer), sets 3 values, reads the Loxone value back in the app |
| A reply `Code 200` does not prove the value arrived | [O] | `foundation.md` §4 | read-back via `verify=True` | – |
| Rounding to the control's `step` and clamping to min/max is what the Loxone UI does | [I] | R4 §3.7 | `transform_numeric()` | covered by `LC-I.B27-1` (send 21.37 to a step-0.5 slider) |
| Text needs encoding only for `%`, `/`, `?`, `#` — the library's, entity passes raw | [I] F#31 | `text.md` §3 | A.9 `text_input_command` | F#31 (escape set: library `LC-A.9-5`) |

## Tests (real `hass`, fake Miniserver; real subentry flow through `hass.config_entries.subentries`)

- Create a link from an `input_number` helper to the fixture `Slider`:
  setting the helper sends the value (assert on `harness.sent`), equal
  value → no send, fast changes → rate limited (freezegun), clamping and
  step rounding, `unknown` source → nothing sent.
- Switch target from an `input_boolean`; Pushbutton target sends `pulse`
  on `on`; TextInput target truncates to `max_length` and passes the text
  to `text_input_command` unescaped (the library escapes).
- Reconnect (`harness.inject(Fault.DROP_TCP)` then reconnect) → one resend.
- Fake server never echoes the value → after three sends the unconfirmed
  state is where you chose it (repair issue or diagnostics — the test
  matches your documented choice); an echo clears it.
- Read-only (restrictions 1) and locked controls are not offered as
  targets.
- Subentry reconfigure and removal (listener unsubscribed: further source
  changes send nothing).
- **Non-vacuity proof:** remove the equal-value check; remove clamping;
  send `unknown`; drop the restriction filter. Each must fail a named test;
  record in commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: "Send Home Assistant values to Loxone
  virtual inputs without changing the Loxone program" in prose voice.
- `docs/integration.md`: a "Sending values to Loxone" section with a
  UI-first example (append rule: your own section only; C.9 polishes).
- `LIVE-CHECKS.md`: `LC-I.B27-1`.

## Out of scope

Writing to non-virtual-input controls, templates as transforms, UDP push,
any FTP or program change (proposal §5.3), bulk import of links.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- All writes go through `commands.async_send`; no direct library calls.
- Small commits (`feat(value_links): …`), no `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py --report     # subentry_flow.py must be 100 %
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the D17 answer used, the subentry API calls used (they
are recent; name the HA version that introduced each), and the eligible
target types found in the fixture.
