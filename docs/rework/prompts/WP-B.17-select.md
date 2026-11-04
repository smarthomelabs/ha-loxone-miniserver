# WP-B.17: select platform

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.17-select` off `main` |
| Depends on | WP-B.5, WP-A.9, WP-A.10 (merged) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5 |
| Size | S (≈ 1 day); run bundle with B.18 is fine |
| Owner | none (the sun-automation option rename is a user-visible change; the report must flag it) |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.17 -b wp/B.17-select main
cd ~/github/wt/ha-loxone-miniserver-B.17
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/research/04-loxone-protocol-and-features.md` §3.1
(LightsceneRGB), §3.2 (Jalousie), §3.7 (Radio).

## Goal

1. Parity: `Radio` as a select (unique id `<uuidAction>`) and the Jalousie
   sun-automation select (`<uuidAction>/sun-auto`).
2. The LightsceneRGB scene select (`<uuidAction>/scene`) only when the
   control has a non-empty `sceneList` (the fixture's two have none, as
   on the owner's house; so it is not in the parity snapshot). It is
   **read-only** (`select.md` §4): options shown, selection refused with a
   clear message until `LC-R.5a-6`/`F#22` runs; the scene is never selected
   by name.
3. Options are translation keys where the text is ours (`off`, `auto`,
   `shade`) and Loxone's own text where the user named it (Radio outputs,
   scene names). The current option is `None` until the Miniserver reports
   it.
4. `tests/parity/pending/select.txt` is empty and deleted — the oracle is
   every select record in `tests/snapshots/entity_names.json`.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/select.md` — inventory, the radio block, sun automation, the
  scene-light scene list, attributes.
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

`aioloxone.controls.inputs` (Radio: `radio_options` and the option builder),
`aioloxone.controls.lighting` (LightsceneRGB), `aioloxone.controls.shading`
(`Jalousie.auto_state_uuid`, `jalousie_auto_mode`, `jalousie_auto_command`);
B.5's registry and entity.

## Deliverables

- `custom_components/loxone_miniserver/select.py`: `SCHEMAS`, one
  `LoxoneSelectEntity` with `options_fn`, `current_fn`, `select_cmd`;
  `PARALLEL_UPDATES = 1` (the command platform value — `foundation.md` §3).
- `strings/en/select.json` (entity `sun_automation` with state keys `off`,
  `auto`, `shade`; `all_off`), `icons/select.json`.
- `tests/platforms/test_select.py` + snapshot; delete
  `tests/parity/pending/select.txt`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Radio: options ordered by numeric output ID ascending; "all off" is an option **only** when the block carries a non-empty `allOff` name (no fallback label is invented); choosing it sends `reset`, a named output sends its bare ID; state `activeOutput` (`0` = all-off option, or `unknown` when that option does not exist) | D | `select.md` §2 | `Radio`, `radio_options` in A.9 | – |
| Jalousie sun automation: options `off`/`auto`/`shade`, commands `NoAuto`/`auto`/`shade`; **no optimistic Shade** — the current option follows only the reported `off`/`auto` value, never the action just chosen | D | `select.md` §3 | `jalousie_auto_mode` decode of the `autoActive` state; `jalousie_auto_command` | – |
| What the control pushes around a `shade` move (nothing / same value / transient) | I | `select.md` §3 | entity base | `LC-R.5a-13`: on the house Jalousie, read `autoActive` before and after `shade` (owner present; it moves the blind) — the package's **one** live check |
| LightsceneRGB scene select is **read-only** (options shown, selection refused with a clear message) until the write path is confirmed; the scene is never addressed by name | I (inconclusive live, F#22) | `select.md` §4 | A.9 `lightscene_scene_command` stays unused until the gate | `F#22` and `LC-R.5a-6` carried |
| Read-back: the option changes only on the reported state | O | `select.md` §2/§3 | entity base | – |

## Tests (real `hass` + fake Miniserver)

- Radio: options in numeric-ID order; the all-off entry appears only when
  the `allOff` detail carries a non-empty name (first option, translated
  label never invented for an empty one), `select_option` via
  `hass.services.async_call("select", "select_option", {...},
  blocking=True)` sends the bare `{id}` or `reset`; current option follows
  `activeOutput` (`0` reads as the all-off option, or `unknown` without
  one); an empty option list produces no entity and one debug log.
- Sun automation: options `off/auto/shade`, commands `NoAuto`/`auto`/`shade`
  through `jalousie_auto_command`; state from `autoActive` decoded by
  `jalousie_auto_mode`; after choosing `shade` the shown option is still
  what the control reports, never `shade`; no entity for a Jalousie
  without the auto state (overlay `tests/fixtures/controls/B.17.json`).
- LightsceneRGB with a populated `sceneList` (overlay) gets a **read-only**
  select: `select_option` raises a translated refusal and sends nothing;
  the fixture ones do not exist.
- `snapshot_platform`.
- **Non-vacuity proof:** invent an all-off fallback label for an empty
  `allOff`, send `0` instead of `reset`, echo `shade` as the current option
  after the command, make the scene select writable, create a zero-option
  Radio. Each must fail a named test.

## Documentation

- `CHANGELOG.md`, in a "Changed" line: the sun-automation select's options
  are now the translated keys `off`/`auto`/`shade` (the stored values were `Off`,
  `Auto`, `Shade`), so automations calling `select.select_option` with the
  old values must change. C.5's scanner should list them: add the pattern
  to the report for C.5.
- `LIVE-CHECKS.md`: `LC-R.5a-13` reference (the package's one live check);
  F#22 reference.

## Out of scope

The Jalousie cover entity and its entity services (B.8, B.28), ClimateController
mode select (post-1.0, R4 S14), LCV2 "active mood" select (moods are scenes and
light effects).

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
- Conventional commits (`feat(select): …`); no AI attribution trailers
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

README §4.8, plus: the option-value change for existing users (exact old
and new values).
