# WP-B.7: scene (LightControllerV2 moods, scene pushbuttons)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.7-scene` off `main` |
| Depends on | WP-B.5, WP-A.9 (merged) |
| Runs in parallel with | all other platform WPs; bundle candidate with B.23 |
| Size | S (≈ 1 day) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.7 -b wp/B.7-scene main
cd ~/github/wt/ha-loxone-miniserver-B.7
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, the prompts README §2/§4, R4 §3.1
(LightControllerV2) and §3.7 (Pushbutton `type 511`), and
`docs/spec/entities/scene.md` — its §1 (what becomes a scene, the
`generate_scenes` gate, live sync), §2 (frozen identity, the registered
type-511 id) and §3 (activation, no delay).

## Goal

1. One `scene` entity per LCV2 mood, unique id `<lcv2 uuidAction>-<mood>`
    with the **library's normalised mood token** (`lcv2_mood_id` — text
    tokens stay text; frozen: `scene.md` §2, the id spelling is
    `LC-R.5a-8`), on the LCV2's device. Activating it sends
    `changeTo/<moodId>` to the controller through the B.5 command path —
    **command only, nothing published on the bus** (`scene.md` §3).
   **Every mood becomes a scene, including the special ids**: off moods
   (`"0"`, and `"778"` where a project carries it) and the all-on mood
   (`"777"`) are entries like any other (`scene.md` §1) — their special
   meaning belongs to `light.md` §2's on-state rule, never to scene
   creation; silently dropping id `0` is the defect the spec forbids.
2. The mood list comes from the LCV2's `moodList` **state** (runtime text
   state, parsed by `parse_mood_list`), not the structure file. Diff each
   parsed list against the current one: an added mood adds its scene live, a
   removed mood removes its scene, a renamed mood updates the name; an
   identical re-push does nothing; **a mood that disappears and returns
   re-registers under its frozen id, keeping history** (`scene.md` §1).
   Creation happens as soon as the list is pushed — no timer, no delay.
3. Pushbuttons with `details.type == 511` additionally get a `scene`
   entity (`pulse`) [D] (`scene.md` §1/§3, R4 §3.7). Unique id
   `<uuidAction>-scene` — **registered in `storage-layout.md` §3 "New ids"
   and owned by B.5's `unique_ids.py`** (the hyphen keeps it apart from the
   frozen `<uuidAction>/scene` RGB-scene select; the separator is part of
   the string). One scene per such block, on the block's own device and
   name; activation fires `pulse` and reads nothing back.
4. The option `generate_scenes` (default True, `storage-layout.md` §1, key
   owned by B.4) gates **all** scene creation — mood scenes *and* type-511
   scenes (`scene.md` §1, K-53): an entry with the option off creates no
   scene entity at all. Flipping the option reloads, and the reload adds or
   removes the scenes under their frozen ids.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/scene.md` — what becomes a scene, the frozen identity, how a
  scene activates, and what this rewrite does differently.
- `docs/spec/entities/light.md` §6 for the moods themselves.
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

`aioloxone.controls.lighting.LightControllerV2` (mood list, off ids),
`Pushbutton` (type), B.5 `registry.py`, `entity.py`, `commands.py`,
`unique_ids.py`; `scene.py` stub; B.3 harness. The runtime "add entities
later" callback: if B.25 has merged, use its API; otherwise keep the
`async_add_entities` callback in the platform module and add a TODO naming
B.25.

## Deliverables

- `custom_components/loxone_miniserver/scene.py`: `SCHEMAS`, mood scene
  entity, scene-pushbutton entity, live add/remove/rename on `moodList`
  change. `PARALLEL_UPDATES = 1` — `foundation.md` §3 (owner decision O2):
  scene activation sends commands through the platform semaphore; the
  serialised latency is the accepted cost stated there.
- `strings/en/scene.json` (exceptions only; scene names are project
  text: moods use the mood name with `has_entity_name` and
  `name=<mood name>` taken from the Miniserver, not translated).
- `tests/platforms/test_scene.py` + snapshot.
- `tests/parity/pending/scene.txt` deleted if B.5 created it (the frozen
  identity list carries scene records only where its fixture control has a
  `moodList` state; parity here is the unique-id format, asserted by a unit
  test of the B.5 builder).

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| `moodList` is a runtime text state (JSON list of `{id, name, …}`) | [O] shape | R4 §3.1, `scene.md` §1 | `parse_mood_list` (A.9) | – |
| **Every** mood entry is a scene — off moods (`"0"`, `"778"`) and all-on (`"777"`) included | — decided | `scene.md` §1 (owner: id `0` is a legitimate scene, documented as always existing [D] p. 97) | `OFF_MOOD_IDS` / `ALL_ON_MOOD_ID` used only for on/off, never for filtering scenes | – |
| Pushbutton `type 511` is a scene, id `<uuidAction>-scene` | [D] | Structure File v17 Pushbutton details, `scene.md` §1/§2 | A.9 `Pushbutton.is_scene` | `LC-I.B7-1` (volunteer with a scene pushbutton) |

## Tests

- Push a `moodList` text state → one scene per mood **including id `0` and
  the special tokens**, unique id `<uuid>-<token>`, on the LCV2 device; a
  second `moodList` without a mood removes that entity and its registry
  entry; a renamed mood updates the name; a mood that leaves and returns
  comes back under the same unique id.
- `hass.services.async_call("scene", "turn_on", {"entity_id": …}, blocking=True)`
  sends `changeTo/<id>` to the controller uuid; no event fired on the bus
  (assert with a bus listener that stays silent).
- Option `generate_scenes = False` → no scene entities at all — neither
  moods nor the type-511 pushbutton scene.
- Scene pushbutton: `scene.turn_on` sends `pulse`; unique id
  `<uuidAction>-scene`.
- Snapshot.
- **Non-vacuity:** reintroduce (a) firing a bus event instead of the
  command path, (b) an off-mood **filter** (skipping `0`/`778` at creation)
  — the test asserting the off-mood scene exists must fail; record the
  failing names.

## Documentation

CHANGELOG (scenes are commands, not bus traffic); `LIVE-CHECKS.md`
`LC-I.B7-1` (from the draft in the semantics table).

## Out of scope

The LCV2 `effect` list (B.6), LightsceneRGB scene select (B.17), central
`setMoods`, autopilot scenes, `addMood`/`removeMood`.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the code of
  the legacy checkout and package listed in `AGENTS.md`, and never copy from
  them or from a rewrite of them. A rule whose only witness is a legacy
  implementation is [I]: it needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`. Commits
`feat(scene): …`; no AI attribution trailers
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

README §4.8, plus the unique id chosen for scene pushbuttons and how
runtime add/remove is wired (own callback or B.25 API).
