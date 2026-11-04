# WP-B.19: text platform (TextInput)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.19-text` off `main` |
| Depends on | WP-B.5, WP-A.9 (merged) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | S (≈ 0.5 day); run bundle with B.14 and B.15 is fine |
| Owner | none |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.19 -b wp/B.19-text main
cd ~/github/wt/ha-loxone-miniserver-B.19
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`; in this repository:
`LIVE-CHECKS.md` F#31 (TextInput value state and command encoding, including the
relaxed encoding), `docs/spec/entities/text.md`, and the Structure File v17
TextInput section (p.132).

## Goal

1. Parity: one writable `text` entity per `TextInput`, unique id
   `<uuidAction>`. A `TextInput` produces **exactly one** entity — there is
   **no** read-only TextInput sensor in the `sensor` domain or anywhere else
   (`text.md` §1: the text entity's own state is the value; no shadow
   sensor exists to coordinate with).
2. The value comes from the `text` state's own uuid (never the control
   address); `None` until reported. A control without a `text` state uuid
   falls back to the control address and is reported in the log (§2).
3. `max_length` from the control's details — spelling `max_length`, with
   `maxLength` accepted as the alias — capped at 255; only a positive
   integer detail is a limit, anything else falls back to the platform
   maximum; incoming values longer than the entity's limit are cut to it
   (`text.md` §2).
4. Writes pass the **raw** text to A.9's `text_input_command` (or the typed
   control's `command_set_text`); **the library escapes, the entity never
   does** (`text.md` §3, library `LC-A.9-5`), and the B.5 command decorator
   sends it.
5. `tests/parity/pending/text.txt` is empty and deleted — the oracle is
   every text record in `tests/snapshots/entity_names.json`.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/text.md` — inventory, value/commands/limits, what gets escaped
  on the way out (and why), mode.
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

`aioloxone.controls.inputs.TextInput` and `text_input_command` (A.9);
B.5's registry, entity and command decorator.

## Deliverables

- `custom_components/loxone_miniserver/text.py`: `SCHEMAS`,
  `LoxoneTextEntity`; `PARALLEL_UPDATES = 1`.
- `strings/en/text.json` only if a translated name is needed (the main
  entity is named by the device, `name=None`).
- `tests/platforms/test_text.py` + snapshot; delete
  `tests/parity/pending/text.txt`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| State on the `text` state's own uuid; command is the text itself; details `max_length` (alias `maxLength`, cap 255) | D/O | `text.md` §2 | A.9 | `F#31`, `LC-R.5a-11` (spelling sweep) |
| The entity sends raw text; the library builder escapes exactly `% / ? #` (`%` first) — never a second escaper here | I | `text.md` §3 | `text_input_command` / `command_set_text` (A.9) | `F#31` carried; escape set is library `LC-A.9-5` |
| A write is confirmed by the next `text` value | O | `text.md` §3 | entity base | – |

The owner's house has no TextInput (F#31 needs a volunteer).

## Tests (real `hass` + fake Miniserver)

- After setup the entity is `unknown`; pushing the `text` uuid's state sets
  it; pushing under `uuidAction` does not; a control without a `text` state
  falls back to `uuidAction` and logs once.
- `hass.services.async_call("text", "set_value", {"entity_id": …, "value":
  "SET(Ap;Fav;4)"}, blocking=True)` sends it unchanged (the library builder
  is the only escaper); `"a/b%c"` goes out as the builder's output —
  assert the command equals `text_input_command(value)`'s result, never a
  locally escaped copy.
- A value longer than `max_length` (fixture TextInput has 20) is stored cut
  to the entity's limit with no error logged; a `0`/string/missing detail
  falls back to 255.
- `snapshot_platform`.
- **Non-vacuity proof:** subscribe to `uuidAction` for a control that has a
  `text` state, escape entity-side with `quote(value, safe="")` (double
  escaping), cap at the constant 255 instead of the entity's `max_length`,
  or build a TextInput sensor duplicate. Each must fail a named test.

## Documentation

`CHANGELOG.md` one line; `F#31` and `LC-A.9-5` references kept in
`LIVE-CHECKS.md`.

## Out of scope

Information-only text sensors (`InfoOnlyText`, `TextState` — B.11's, and the
only text sensors that exist), the value picker (B.27).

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
- Conventional commits (`feat(text): …`); no AI attribution trailers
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

README §4.8.
