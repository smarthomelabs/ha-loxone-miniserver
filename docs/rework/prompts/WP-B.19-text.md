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
   `<uuidAction>` (the read-only sensor with the **same** unique id in the
   `sensor` domain is B.11's; the registry key differs by domain).
2. The value comes from the `text` state uuid (fallback `uuidAction` only
   when the control has no `text` state); `None` until reported.
3. `native_max` from `details.maxLength` when it is a positive int, capped
   at 255; incoming values are truncated to `native_max` (HA raises on a
   longer state, `text.md` §2).
4. Writes go through A.9's `text_input_command`, which encodes only the
   characters that break the command path (`%`, `/`, `?`, `#`; `text.md` §3), and
   through the B.5 command decorator.
5. `tests/parity/pending/text.txt` (1 record) is empty and deleted.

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
| State `text`; command is the text itself; details `maxLength` | D | Structure File v17 p.132 | A.9 | – |
| Encode only `% / ? #` | I | `text.md` §3 (no "uriEncoded" in the TextInput section) | `text_input_command` (A.9) | F#31 carried |
| A write is confirmed by the next `text` value | O | R4 §2.8 | entity base | – |

The owner's house has no TextInput (F#31 needs a volunteer).

## Tests (real `hass` + fake Miniserver)

- After setup the entity is `unknown`; feeding the `text` uuid sets it;
  feeding `uuidAction` does not.
- `hass.services.async_call("text", "set_value", {"entity_id": …, "value":
  "SET(Ap;Fav;4)"}, blocking=True)` sends it unchanged; `"a/b%c"` goes out
  encoded.
- A value longer than `maxLength` (fixture TextInput has 20) is stored
  truncated with no error logged.
- `snapshot_platform`.
- **Non-vacuity proof:** subscribe to `uuidAction`, encode with
  `quote(value, safe="")`, truncate at 255 instead of `maxLength`. Each must
  fail a named test.

## Documentation

`CHANGELOG.md` one line; F#31 reference kept in `LIVE-CHECKS.md`.

## Out of scope

The read-only TextInput sensor (B.11), `TextState` (B.11), the value picker
(B.27).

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
- Conventional commits (`feat(text): …`); no AI attribution trailers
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

README §4.8.
