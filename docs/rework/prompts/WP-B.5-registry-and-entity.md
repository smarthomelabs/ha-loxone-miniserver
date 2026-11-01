# WP-B.5: Control registry, generic entity, command path, parity scaffold

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.5-registry-and-entity` off `main` |
| Depends on | WP-B.3 (merged); WP-A.8 (structure model, locks, restrictions); A.9–A.12 not required (no platform is implemented here) |
| Runs in parallel with | WP-B.4 (file-disjoint: this WP never touches the flow modules or `strings/*/config.json`/`options.json`) |
| Size | M (≈ 2 days) |
| Owner | **D13** device model (if unanswered: one device per control with `via_device_id`, the shape a takeover finds today), **D16** unique ids (if unanswered: the verbatim formats frozen in `docs/spec/entities/storage-layout.md` §3) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.5 -b wp/B.5-registry-and-entity main
cd ~/github/wt/ha-loxone-miniserver-B.5
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/00-rework-proposal.md` §3 (design rules 1–6);
`docs/rework/research/01-current-state-audit.md` §1.3, §2.2, §2.3, §4.2–§4.4,
§6.2; `docs/rework/research/02-ha-best-practices.md` §2.2–§2.4, §2.6, §2.7;
`docs/rework/research/08-domain-switch-workplan.md` §3 (unique-id decision
and its two guards); `docs/rework/research/04-loxone-protocol-and-features.md`
§2.8 (Code 200 proves nothing), §2.9 (restrictions, jLocked).

## Goal

The one place where Loxone controls become Home Assistant entities, so
that every platform WP is "data plus a thin entity class":

1. **Registry** (`registry.py`): a declarative table of `ControlSchema`
   entries (Z-Wave JS / Matter discovery-schema pattern, R2 §2.3) mapping
   a Loxone control type (plus optional predicate on details/states) to
   one or more `(platform, EntityDescription, entity class)`. Each
   platform module owns its schemas; the registry collects them.
2. **Generic entity** (`entity.py`): `LoxoneEntity` subscribes to the
   state uuids its description declares through the library's per-uuid
   callbacks, writes state only when a value changed, is unavailable while
   the connection is down or the control has left the structure, shows
   `unknown` until the Miniserver has sent a value (design rule 3), and
   implements `async_entity_id_changed` (2026.11 in-place id change).
3. **Command path** (`commands.py`): one decorator/helper through which
   every write goes: awaits the library's `CommandResult`, maps
   `aioloxone` errors to translated `HomeAssistantError` /
   `ServiceValidationError`, refuses locked or read-only controls with a
   translated error, and handles read-back verification (`verified` False
   → debug log and a hook B.29 can turn into a repair). No fire-and-forget
   (R7 `action-exceptions`).
4. **Unique ids** (`unique_ids.py`): one function per frozen shape in
   `docs/spec/entities/storage-layout.md` §3, byte-for-byte (R8 §3); **no serial
   prefix** (D16).
5. **Devices** (`devices.py`): one device per control
   `(DOMAIN, uuidAction)`, `via_device_id` to the hub, `suggested_area`
   from the Loxone room, model = Loxone type; window-monitor contacts get
   their own device; the name-stripping rule (`foundation.md` §2).
6. **Platform stubs** for every platform (README §2), each with
   `PARALLEL_UPDATES` and an empty `SCHEMAS` tuple, and generic platform
   setup that instantiates entities from the registry.
7. **Parity scaffold**: the frozen identity list — every unique id and entity id
   the specs freeze (`storage-layout.md` §3 plus each platform file's identity
   section), materialised as `tests/snapshots/entity_names.json` — with
   per-platform pending lists that only shrink.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/foundation.md` **in full** — it is this package's
  specification: identity (§1), naming (§2), state fan-out and availability (§3),
  commands (§4), locked controls (§5), units (§6), the shared decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- `docs/spec/entities/storage-layout.md` §3 — the frozen unique-id shapes and the
  ids that are explicitly **new**, plus the note on the legacy notifications sensor.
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

B.3 `runtime.py` (`LoxoneRuntime`, `add_entities`), `devices.py`
(`hub_device_info`), harness (`feed`, `sent_commands`, `loxapp3_with`).
A.8 `aioloxone.structure` (`Control`, `restrictions` read-only bit,
`jLocked` parse, rooms, categories), A.2 `StateValue(value, ts,
confirmed)`, `Command`, `CommandResult`, errors (`LoxoneLockedError`,
`LoxoneCommandError`, `LoxoneConnectionError`).

## Deliverables

- `registry.py`:
  ```python
  @dataclass(frozen=True, kw_only=True)
  class ControlSchema:
      control_types: frozenset[str]
      platform: Platform
      description: LoxoneEntityDescription
      entity_cls: type[LoxoneEntity]
      predicate: Callable[[Control], bool] | None = None
      sub_controls: bool = False          # match sub-controls too
  def schemas_for(control: Control) -> list[ControlSchema]
  def all_schemas() -> tuple[ControlSchema, ...]   # from every platform module's SCHEMAS
  def unmatched_controls(structure) -> list[Control]  # B.26 uses it
  ```
- `entity.py`: `@dataclass(frozen=True, kw_only=True) class
  LoxoneEntityDescription(EntityDescription)` with `state_keys:
  tuple[str, ...]` (Loxone state names), `unique_id_fn`, `value_fn`,
  `available_fn`, `attrs_fn`, `writes: bool` (False → never offered for a
  read-only control), `primary: bool` (name `None`, takes the device
  name); `class LoxoneEntity(Entity)` with `_attr_has_entity_name = True`,
  `_attr_should_poll = False`, the subscription lifecycle
  (`async_added_to_hass` + `async_on_remove`), changed-only
  `async_write_ha_state`, `available`, extra attributes `uuid`, `room`,
  `category` (R1 §4.4 lists them as de facto API; drop `platform` and
  `device_type`, and record that in `docs/decisions/B.5-attributes.md`),
  lock attributes (`locked`, `lock_reason`) from `jLocked`,
  `async_entity_id_changed`.
- `commands.py`: `async def async_send(entity, command: Command, *,
  secured_code: str | None = None, verify: bool = True) -> CommandResult`
  and a decorator `@loxone_command` for entity methods. Translation keys:
  `command_failed`, `control_locked` (placeholder `reason`),
  `control_read_only`, `not_connected`, `secured_code_wrong`,
  `command_timeout`. Hook `on_unverified(entity, command, result)`
  (no-op; B.29 may register).
- `unique_ids.py`: `primary(control)`, `sub_control(uuid)`,
  `state(uuid)`, `suffixed(uuid, suffix)` with the allowed suffix set
  (`/answer`, `/bell`, `/mute`, `/up`, `/down`, `/scene`, `/sun-auto`,
  `-code_date`, `-history_date`, `-device_state`, `-window`, `-lock`,
  `-state`, `_override`), `mood(lcv2_uuid, mood_id)`,
  `miniserver_diag(serial, kind)` with the four hub diagnostics —
  `<serial>-loxone_keep_alive_sensor_uuid`, `<serial>-loxone_software_version_uuid`,
  `<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound` — and a
  module docstring table naming the spec section each shape comes from
  (`storage-layout.md` §3). Those shapes are **frozen (takeover)**.
  Two ids that look like they belong to that table do **not**: the legacy
  notifications *sensor* is a `<state uuid>` id (the
  `globalStates.notifications` state uuid, on the `sensor` platform), and no
  legacy variant has a weather entity at all — so there is no frozen weather id.
  Platform WPs add **new** formats for entities no legacy version had
  (e.g. `/access`, `/press`, `/entries`, `/level`, `/camera`,
  `/last_bell`, `/zone<id>`, `-cause_<name>`, `-locked`,
  `<serial>-loxone_notifications`, `<serial>-loxone_weather` — the two serial
  ones are new ids with no history, see §3's "New ids"): provide
  `NEW_SUFFIXES: dict[str, str]` (suffix → owning WP) that they extend
  one line each, and a test that no new suffix collides with a frozen one.
- `devices.py` (extend): `control_device_info(control, runtime)` and
  `contact_device_info(contact, runtime)`; device name = control name;
  name stripping helper `strip_device_prefix(name, device_name)` (`foundation.md` §2);
  `via_device_id` from `runtime.hub_device_id`; never
  `async_get_device` (deprecated), only `async_get_device_by_identifier`.
  Duplicate-uuid guard hook: `def claim_unique_id(hass, platform, uid,
  entry_id) -> bool` returning True today (C.4 implements the guard and
  the `duplicate_uuid_across_miniservers` issue).
- Platform modules (stubs): `light.py`, `scene.py`, `cover.py`,
  `climate.py`, `fan.py`, `sensor.py` (also imports `energy.SCHEMAS` and
  `health.SCHEMAS`), `energy.py`, `health.py`, `binary_sensor.py`,
  `switch.py`, `button.py`, `event.py`, `select.py`, `number.py`,
  `text.py`, `alarm_control_panel.py`, `media_player.py`, `camera.py`,
  `image.py`, `weather.py`, `lock.py`, `valve.py`. Each: `PARALLEL_UPDATES
  = 0` (read-only) or `1` (command platforms) with a one-line reason,
  `SCHEMAS: tuple[ControlSchema, ...] = ()`, and
  `async_setup_entry(hass, entry: LoxoneConfigEntry, async_add_entities)`
  calling `platform_setup.async_setup_platform(...)`.
  `platform_setup.py`: builds entities for every control and schema of
  that platform, stores `async_add_entities` in
  `runtime.add_entities[platform]` for B.25, applies the
  `writes`/read-only rule and the `claim_unique_id` hook, catches **no**
  broad exceptions (the legacy entity base swallowed them by the dozen).
  `const.py`: `PLATFORMS` with all of the above (lock/valve included with
  empty schemas; B.24 decides).
- `tests/snapshots/entity_names.json` — the frozen identity list, generated by a
  small script from `docs/spec/entities/storage-layout.md` §3 and the platform
  specs' identity sections (interface data a takeover must reproduce verbatim;
  the spec is its source, and the script is reviewed against the spec rows), and
  `tests/parity/pending/<platform>.txt` generated by
  `scripts/gen_parity_pending.py` (one unique id per line, sorted), and
  `tests/parity/test_parity.py`: sets up the integration against the
  fixture structure on the fake Miniserver, then for every snapshot record
  whose unique id is **not** pending asserts an entity exists with the same
  domain, entity_id, unique_id, `has_entity_name`, original name and
  disabled-by-default; asserts every pending id is still absent (a WP that
  produces an id must also remove it from pending) and that pending files
  only contain ids from the snapshot. Records that a platform WP decides
  not to reproduce (an artefact the spec calls fiction, or a deliberate domain change) move to
  `tests/parity/declared_exceptions/<platform>.yaml` (one entry per unique
  id: `reason`, evidence tag and source, owning WP, decision record);
  `test_parity.py` asserts each declared id is absent and appears in no
  pending file. Create the empty directory with a README. Pending file split: `sensor.txt` for
  core sensors, `energy.txt` for records whose `device_model` is `Meter`,
  `EnergyManager`, `EnergyManager2`, `PowerUnit` or `Wallbox`; one file
  per other domain.
- A test-only dummy schema in `tests/registry/` proving the machinery end
  to end (no production schema in this WP).
- `strings/en/entry.json` + `strings/en/exceptions.json`: the command
  error keys above.
- `quality_scale.yaml`: flip `common-modules`, `entity-event-setup`,
  `entity-unique-id`, `has-entity-name`, `entity-unavailable`,
  `parallel-updates`, `devices`.
- `docs/decisions/B.5-unique-ids.md` (D16; R8 §3 table), `B.5-device-model.md`
  (D13), `B.5-attributes.md`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| A `Code 200` reply never proves a write; read the state back | [O] | R4 §2.8 LL algebra | `async_send(verify=True)` | – |
| `restrictions` bit 1/5 = read-only (internal/external); 0/4 = referenced only | [D] | R4 §2.9 | `writes` rule in `platform_setup` | `LC-B.5-1`: none in the house carry it? owner checks the house structure for any control with restrictions 1/5 (read-only inspection of the private file) |
| `jLocked.locked` 0 none, 1 visu, 2 logic; commands to a locked control are refused | [D] v16 | R4 §2.9, `foundation.md` §5 | `control_locked` error | F#28 |
| Unique ids belong to the project, the serial to the hardware: keep them verbatim | decision | R8 §3 | `unique_ids.py` | – |
| State unknown until the Miniserver confirms | design | proposal §3 rule 3 | `LoxoneEntity` | – |
| Name stripping of a leading device name | [O] | `foundation.md` §2 | `strip_device_prefix` | – |

## Tests (real `hass`, fake Miniserver)

- Registry: a dummy schema matches by type and predicate; sub-control
  matching; `unmatched_controls` lists types without a schema.
- Entity: `unknown` before the first value, value after `feed()`,
  unchanged value → no state write (count `state_changed` events),
  `drop_connection()` → unavailable, reconnect → available; a control
  removed from the structure → unavailable.
- Locks: `feed(jLocked, '{"locked":1,"reason":"x"}')` → attributes set and
  a write raises `ServiceValidationError` with `control_locked`; no
  command reaches `sent_commands()`.
- Read-only control (restrictions 1) creates no write entity.
- Command path: fake replies `Code 500` → `HomeAssistantError
  command_failed`; connection down → `not_connected`; timeout →
  `command_timeout`; success with read-back → no error, verified.
- Unique ids: one parametrised test per frozen shape against literal strings
  from `entity_names.json`, including the hyphen/underscore/slash differences
  §3's notes call out.
- Devices: control device has `via_device_id` = hub, area from the room;
  name stripping cases from `foundation.md` §2: a name that starts with the
  device name, one that is only the device name, one that merely contains it.
- Parity: `test_parity.py` passes with every record pending (B.5 produces
  none) and the scaffold detects a produced-but-pending id (test with the
  dummy schema).
- **Non-vacuity proof:** make the command path fire-and-forget again
  (`hass.async_create_background_task`), always write state, ignore
  `jLocked`, prefix a unique id with the serial. Each must fail a named
  test; record in commit bodies.

## Documentation

- `docs/development.md`: "Adding a control type" (a schema, a
  description, strings and icons fragments, parity pending file, LIVE
  check if inferred) with a complete small example. Every platform prompt
  points to this section.
- `CHANGELOG.md` `## Unreleased` (developer-facing line).
- The three ADRs; `LIVE-CHECKS.md` `LC-B.5-1`.

## Out of scope

Any production schema or platform behaviour (B.6–B.24), dynamic add/remove
(B.25), unsupported-control entities (B.26), services (B.28).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- Platforms never parse raw structure dicts; they use `aioloxone` control
  classes.
- Small commits (`feat(entity): …`, `feat(registry): …`, `test(parity):
  …`), no `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py --report
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the public names platform WPs will use, the pending
file sizes per platform, the D13/D16 answers used, and any unique-id shape you
needed that no spec section lists (that is a spec gap — report it, do not invent
an id in code).
