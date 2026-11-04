# WP-B.18: number platform

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.18-number` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.11 (merged) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | S (≈ 1 day); run bundle with B.17 is fine |
| Owner | none |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.18 -b wp/B.18-number main
cd ~/github/wt/ha-loxone-miniserver-B.18
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/research/04-loxone-protocol-and-features.md` §3.7 (Slider,
UpDownAnalog, ValueSelector), citing the *Structure File* v17 document **by
page** (WP-R §3): Slider p.120, "UpDownLeftRight analog" p.128–129,
ValueSelector p.135–136.

## Goal

1. Parity: `Slider` and `ValueSelector` as number entities with unique id
   `<uuidAction>` and the snapshot's entity ids.
2. New: the analog up/down and left/right virtual inputs
   (`UpDownAnalog`, `number.md` §1) as numbers. The Structure File heads
   the section `UpDownLeftRight analog` while the wire `type` string is
   `UpDownAnalog` — confirm the spelling in the Structure File and register
   every spelling it lists (a filter that never matches is silent feature
   loss, `LC-R.5a-9`).
3. Range and step: Slider and the analog inputs from `details.min/max/step`
   (static); ValueSelector from its **states** `min`/`max`/`step` (dynamic,
   they can change at runtime); the ValueSelector 0–100 step-1 placeholder
   applies only until those states arrive and is never actionable (the
   entity is unavailable until its value has been seen). A control whose
   min or max is missing is **skipped with one log line** — never a guessed
   range. Unit from `details.format` through the A.8 parser (`parse_format`
   / `clean_unit`, `sensor.md` §1). Value `None` until the Miniserver
   reports it.
4. **Rejected, not clamped** (`number.md` §3): a value outside the entity's
   known range is refused by Home Assistant's own validation with a
   translated error, nothing is sent, and the integration adds no second
   clamp and never rewrites a rejected number into a legal one.
5. `error` state → the entity is unavailable while it is set, on **both**
   input kinds that publish it (Slider and the analog rocker; documented,
   tested).
6. `tests/parity/pending/number.txt` is empty and deleted — the oracle is
   every number record in `tests/snapshots/entity_names.json`.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/number.md` — inventory, range/step/unit (including the rule
  that a maximum is never repurposed as a step), commands and state, which control
  becomes what.
- `docs/spec/entities/sensor.md` §1 for the same format rules on the read side.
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

`aioloxone.controls.inputs` (Slider, ValueSelector, UpDownAnalog: `command_set_value`,
`analog_value` — no marker, every number is a reading — and the `increase_only`
detail), `aioloxone.structure` units (A.8: `parse_format`, `clean_unit`);
B.5's registry, entity and command decorator.

## Deliverables

- `custom_components/loxone_miniserver/number.py`: `SCHEMAS`, one
  `LoxoneNumberEntity` with `range_fn`, `value_fn`, `set_cmd`;
  `NumberMode.SLIDER` for Slider, `BOX` otherwise (document why);
  `PARALLEL_UPDATES = 1` (the command platform value — `foundation.md` §3).
- `strings/en/number.json` (own fragment; `build_strings.py` regenerates the
  translations), `icons/number.json` (only if a non-default icon is
  justified).
- `tests/platforms/test_number.py` + snapshot; delete
  `tests/parity/pending/number.txt`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Slider: state `value`, details `min/max/step/format`, command `{value}` | D | `number.md` §2/§3 | A.9 | – |
| ValueSelector: range in **states** `min/max/step`, `increaseOnly` detail exposed as `increase_only` attribute | D | `number.md` §2/§3 | A.9 | – |
| Analog virtual input (`UpDownAnalog`): `value`, `error`, `{value}` between min and max; wire type string vs the `UpDownLeftRight analog` section heading | D | `number.md` §1/§2 | A.9 | `LC-R.5a-9` (type-string sweep, shared with the digital rocker) |
| Set value via the library builder `command_set_value(value)` on the typed control; value read through `analog_value` (no marker) | D | `number.md` §3 | A.9 | – |
| Out-of-range write: **rejected, not clamped** — HA validation refuses before anything is sent; the library's clamp rule is the complement for direct setter calls and never runs here (`number.md` §3 quotes both) | D | `number.md` §3 | entity base | `LC-R.5a-10`: does an out-of-range command reach a Miniserver error reply (volunteer house; the owner's house has none of these blocks — say so in the entry) |
| A write is confirmed only by the next `value` | O | `number.md` §3 | entity base | – |

The owner's house has none of these blocks: everything here is fixture
fiction until a volunteer checks it; say so in the live-check entry.

## Tests (real `hass` + fake Miniserver)

- Slider and ValueSelector from the frozen fixture `tests/fixtures/LoxAPP3.json`:
  `unknown` after setup;
  `harness.push` → value; `hass.services.async_call("number", "set_value", {...},
  blocking=True)` sends the bare formatted value; state unchanged until the
  push arrives.
- ValueSelector range follows pushed `min`/`max`/`step` states; before they
  arrive the placeholder 0–100 range is present but the entity is
  unavailable.
- Out-of-range write → translated refusal, **nothing sent** (no `sent`
  entry on the harness), value not rewritten.
- A control with a missing `max` detail yields no entity and one log line.
- Analog input (overlay `tests/fixtures/controls/B.18.json`): created,
  `error = 1` → unavailable, `0` → available; same on a Slider with `error`
  set.
- `snapshot_platform`.
- **Non-vacuity proof:** take the ValueSelector range from `details`
  instead of states; clamp an out-of-range write instead of refusing it;
  build an entity with a guessed range; ignore `error`. Each must fail a
  named test.

## Documentation

`CHANGELOG.md` (analog virtual inputs are new); `LIVE-CHECKS.md`
`LC-R.5a-9` and `LC-R.5a-10` references; `docs/integration.md`
supported-functions row (append rule: your own rows only).

## Out of scope

Configuration numbers for climate or ventilation (comfort temperatures,
presence min/max; post-1.0 or their own platform WPs), EnergyManager2
`MinSoc`/`MaxSpwr` writes (post-1.0), the value picker (B.27).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools.
- Parity unique ids byte-for-byte; no `_attr_icon`; no hard-coded English.
- Conventional commits (`feat(number): …`); no AI attribution trailers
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
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: the exact type strings registered for the analog inputs
and where they were confirmed.
