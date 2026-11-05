# WP-B.5: Control registry, generic entity, command path, parity scaffold

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.5-registry-and-entity` off `main` |
| Depends on | WP-B.3 (merged); WP-A.8 (structure model, locks, restrictions); A.9–A.12 not required (no platform is implemented here) |
| Runs in parallel with | **Not** WP-B.4 — `const.py` is split: B.4 lands first with the option/entry **keys**, B.5 appends the entity **constants** after it merges (README §2). Platform WPs run after this one |
| Size | M (≈ 2 days) |
| Owner | **D13** device model (if unanswered: one device per control with `via_device_id`, the shape a takeover finds today) — **I-D1** was **ruled by the owner on 2026-11-05**: a sub-control that rode its parent's device keeps riding it, so a `LightControllerV2` circuit gets **no device of its own**; child devices stay reserved for a part that already has its own legacy device, and `storage-layout.md` §2 lists none (`foundation.md` §1.2, `light.md` §1). If the owner later reverses that ruling the device-model change is B.5's to implement then, from the ADR the reversal must leave behind — not something this package invents — and because a device would have to be **created** for an entity that rides today, it is a device move with a tested migration, not a registration detail |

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
`docs/spec/entities/foundation.md` (the whole file — §1 identity and devices,
§3 fan-out, §5 locks, §6 units, §7 the decoder, §8 the shared attributes) and
`docs/spec/entities/storage-layout.md` §2–§4 (device identifiers, the frozen
and new id tables, what a takeover writes);
`docs/rework/research/02-ha-best-practices.md` §2.2–§2.4, §2.6, §2.7;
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
   implements `async_entity_id_changed` (2026.11 in-place id change). **On
   lifecycle hooks** (2026.10/2026.11): `async_prepare_to_add_to_hass` is the
   only sanctioned place for work that must run before an entity is added —
   "Unlike `async_added_to_hass`, the hook also runs for adds which will be
   aborted" and it "must not rely on `entity_id` or `registry_entry`", so any
   cleanup it registers goes through `async_on_remove`, which "is called both
   when an add is aborted and when a successfully added entity is removed";
   overriding `add_to_platform_start` is not allowed ("an implementation detail
   of the entity platform helper"). Neither hook is needed by a rule of
   `foundation.md` today, so implement `async_prepare_to_add_to_hass` only when
   a rule you are given actually needs it, and say which in the report — but
   `async_entity_id_changed` **is** required here: "Custom integrations which
   implement `async_prepare_to_add_to_hass`, `async_added_to_hass` or
   `async_will_remove_from_hass` need to opt in to in-place `entity_id` changes
   by implementing `async_entity_id_changed`" and the remove-and-re-add fallback
   goes in 2027.11 [D — HA
   contributors.home-assistant.io/blog/2026/10/12/new-entity-lifecycle-hooks/].
3. **Command path** (`commands.py`): one decorator/helper through which
   every write goes: awaits the library's `CommandResult`, maps
   `aioloxone` errors to translated `HomeAssistantError` /
   `ServiceValidationError`, refuses locked or read-only controls with a
   translated error, and handles read-back verification (`verified` False
   → debug log and a hook B.29 can turn into a repair). No fire-and-forget
   (R7 `action-exceptions`).
4. **Unique ids** (`unique_ids.py`): one function per frozen shape in
   `docs/spec/entities/storage-layout.md` §3, byte-for-byte (R8 §3); **no serial
   prefix** (D16). This module is **owned here alone: platform packages never
   edit `unique_ids.py`** — an id a platform needs must already be registered
   in `storage-layout.md` §3 and built here.
5. **Devices** (`devices.py`): one device per control, identifier
   `(loxone_miniserver, <uuidAction>)`, `via_device_id` to the hub, model =
   Loxone control type string, manufacturer `Loxone` (`foundation.md` §1.2);
   a **lighting-controller circuit is a control of its own** for addressing and
   unique ids (Loxone's `<controller uuid>/AI<n>` form) but gets **no device of
   its own**: its entity rides the controller's device, as it did in the legacy
   domain (owner decision **I-D1**, ruled 2026-11-05, `foundation.md` §1.2,
   `storage-layout.md` §2); window-monitor
   contacts get **one device per contact**, keyed by the contact's own uuid
   and named after the contact, unless the contact shares its uuid with a
   real control (`binary_sensor.md` §4); every other sub-entity attaches to
   its parent control's device. **No `suggested_area` anywhere** — Home
   Assistant applies it unconditionally at creation, which bypasses the
   `areas` option; the area is set only through the `foundation.md` §1.4
   rule (`async_update_device(area_id=…)` under the entry's `areas` option,
   with the last-applied record written in the same step). Name stripping
   (`foundation.md` §2).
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
(`hub_device_info`), harness (`loxone_harness` with `harness.push` /
`harness.push_text` / `harness.sent`, `loxapp3_with`).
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
  `async_write_ha_state`, `available`, and the **full shared attribute set
  of `foundation.md` §8** — `uuid`, `device_type`, `state_uuid`, `room`,
  `category` plus the lock trio `locked`, `locked_by`, `lock_reason` (every
  entity subscribes to `jLocked`): those eight, no less; only the legacy
  `platform` attribute is not reproduced, and `docs/decisions/B.5-attributes.md`
  records that. Decoding is the library's, not re-implemented here: the
  shared on/off decoder is `digital_value_is_on` (`foundation.md` §7), locks
  are `parse_lock` / `LockState` / `LockSource` with the write gate
  `is_writable`, units are `parse_format` / `clean_unit` / `temperature_unit`
  (`foundation.md` §6) — read the names at the pinned library — and
  `async_entity_id_changed`.
- `commands.py`: `async def async_send(entity, command: Command, *,
  secured_code: str | None = None, verify: bool = True) -> CommandResult`
  and a decorator `@loxone_command` for entity methods. Error translation
  matches **specific classes before the parent** (`foundation.md` §5):
  `LoxoneLockedError` → `ServiceValidationError`; every other command
  failure (`LoxoneCommandRejected`, `LoxoneSecuredCodeError`) → translated
  `HomeAssistantError`. Translation keys:
  `command_failed`, `control_locked` (placeholder `reason`),
  `control_read_only`, `not_connected`, `secured_code_wrong`,
  `command_timeout`. Hook `on_unverified(entity, command, result)`
  (no-op; B.29 may register).
- `unique_ids.py`: `primary(control)`, `sub_control(uuid)` (a sub-control's
  **own** `uuidAction` — Loxone's `<controller uuid>/AI<n>` circuit form,
  never the parent controller's uuid and never a state uuid),
  `state(uuid)`, `suffixed(uuid, suffix)` with the frozen suffix set
  (`/answer`, `/bell`, `/mute`, `/up`, `/down`, `/scene`, `/sun-auto`,
  `-code_date`, `-history_date`, `-device_state`, `-window`, `-lock`,
  `-state`, `_override`), `mood(lcv2_uuid, mood_id)`,
  `miniserver_diag(serial, kind)` with the hub diagnostics of
  `storage-layout.md` §3, and a module docstring table naming the spec
  section each shape comes from (`storage-layout.md` §3). Those shapes are
  **frozen (takeover)** and reproduced byte for byte — the separators
  (hyphen, underscore, path slash) are part of the string.
  Two ids that look like they belong to that table do **not**: the legacy
  notifications *sensor* is a `<state uuid>` id (the
  `globalStates.notifications` state uuid, on the `sensor` platform), and no
  legacy variant has a weather entity at all — so there is no frozen weather id.
  **`NEW_SUFFIXES` is the full, final list of `storage-layout.md` §3's "New
  ids" table, entered here once** (the `/access`, `/press`, `/entries`,
  `/level`, `/quit`, `/mute`, `/ack-filter-change`, `/confirm`, `/zone<id>`
  paths, the `-camera`, `-last-visitor`, `-cause_<name>`, `-scene`,
  `-server_state`, `-client_state`, `-unsupported`, `-link_<subentry-id>`,
  `-health_<key>` suffixes and the two `<serial>-` ids), keyed by
  **(suffix, control type)** because `/mute` appears twice — the frozen
  intercom-mute *switch* and the smoke-alarm siren-mute *button* — and only
  the control type keeps them apart (§3's note); the collision test is keyed
  by that same pair. Platform packages **do not extend this module**
  (Goal 4): an id not registered in `storage-layout.md` §3 is not built.
- `devices.py` (extend): `control_device_info(control, runtime)` and
  `contact_device_info(contact, runtime)`, each returning a **`DeviceInfo`
  dataclass** (2026.11: `DeviceInfo(...)`, attributes in and out, never a dict
  literal, never `info["name"]`/`.get()`/`.update()`/`.copy()`). **No per-circuit
  helper**: I-D1, as ruled, leaves a lighting-controller circuit on the
  controller's device (`foundation.md` §1.2, `light.md` §1), so nothing here
  builds a `ChildDeviceInfo` today. If a future part arrives that already has its
  own legacy device (`storage-layout.md` §2 lists none), it registers through
  `async_get_or_create_child_from_info` — never by unpacking a `ChildDeviceInfo`
  into `async_get_or_create` — with `parent_device_id` the control's
  `DeviceEntry.id`, so the control device exists first, and it carries no
  `via_device_id`, no `model`, no `manufacturer` and never a serial. The device
  `name` is the **control's own** name and a sub-entity never names the device it
  rides — `foundation.md` §1.2's one device-name rule, and what makes the
  stripping helper below compare a circuit entity name against the controller's
  name (`light.md` §1);
  name stripping helper `strip_device_prefix(name, device_name)` (`foundation.md` §2);
  `via_device_id` from `runtime.hub_device_id`; never
  `async_get_device` (deprecated), only `async_get_device_by_identifier`.
  A device's own entry is read as `DeviceEntry.config_entry_id` — never
  `DeviceEntry.config_entries`: "a custom integration keeps working with a
  logged warning until Home Assistant Core 2027.10" [D — HA
  contributors.home-assistant.io/blog/2026/09/15/device-entry-config-entries-deprecation/].
  The warning started with the enforcement that "lands in Home Assistant Core
  2026.10", so it is already in force on this package's floor venv — not a
  2026.11 problem to fix later. An
  unset field reads `UNDEFINED`, which is **truthy**: every "is this field
  unset?" test in this package is `is UNDEFINED`, and a device info handed to
  storage or diagnostics is `.as_dict()`. (`UNDEFINED` becomes `Undefined` in
  2026.12; the identity test is what matters, so the rename is one identifier,
  not a rule change.)
  Duplicate-uuid guard hook: `def claim_unique_id(hass, platform, uid,
  entry_id) -> bool` returning True today (C.4 implements the guard and
  the `duplicate_uuid_across_miniservers` issue).
- Platform modules (stubs): `light.py`, `scene.py`, `cover.py`,
  `climate.py`, `fan.py`, `sensor.py`, `energy.py`, `health.py`,
  `unsupported.py`, `value_links.py`, `media_diagnostics.py`,
  `binary_sensor.py`, `switch.py`, `button.py`, `event.py`, `select.py`,
  `number.py`, `text.py`, `alarm_control_panel.py`, `media_player.py`,
  `camera.py`, `image.py`, `weather.py`, `lock.py`, `valve.py`. Each:
  `PARALLEL_UPDATES` per `foundation.md` §3 (owner decision O2) — **`0` for
  the read-only platforms `sensor`, `binary_sensor` and `event`, `1` for
  every platform that sends commands** (the serialised-command latency is
  the accepted cost stated there; a platform prompt that wants a different
  number is wrong) — with a one-line reason citing §3,
  `SCHEMAS: tuple[ControlSchema, ...] = ()`, and
  `async_setup_entry(hass, entry: LoxoneConfigEntry, async_add_entities)`
  calling `platform_setup.async_setup_platform(...)`.
  **Pre-wire the shared-module imports now, all under the one name
  `SCHEMAS`**, so later WPs never edit another package's platform file:
  `sensor.py` aggregates `energy.SCHEMAS`, `health.SCHEMAS`,
  `unsupported.SCHEMAS`, `value_links.SCHEMAS` and
  `media_diagnostics.SCHEMAS` with its own (B.11 owns `sensor.py` itself;
  B.12 fills `energy.py`, B.29 `health.py`, B.26 `unsupported.py`, B.27
  `value_links.py`, B.21 `media_diagnostics.py`); `binary_sensor.py`
  aggregates `health.SCHEMAS` with its own. The five modules ship empty
  tuples here.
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
  (D13; for **I-D1** record the owner's ruling of 2026-11-05 — sub-controls ride
  their parent's device, no child device is created, `foundation.md` §1.2),
  `B.5-attributes.md`.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| A `Code 200` reply never proves a write; read the state back | [O] | R4 §2.8 LL algebra | `async_send(verify=True)` | – |
| `restrictions` bit 1/5 = read-only (internal/external); 0/4 = referenced only | [D] | R4 §2.9 | `writes` rule in `platform_setup`, the library's `is_writable` | `LC-I.B5-1`: none in the house carry it? owner checks the house structure for any control with restrictions 1/5 (read-only inspection of the private file) |
| `jLocked.locked` 0 none, 1 visu, 2 logic; commands to a locked control are refused | [D] v16 | R4 §2.9, `foundation.md` §5 | `control_locked` error | F#28 |
| Unique ids belong to the project, the serial to the hardware: keep them verbatim | decision | R8 §3 | `unique_ids.py` | – |
| State unknown until the Miniserver confirms | design | proposal §3 rule 3 | `LoxoneEntity` | – |
| Name stripping of a leading device name | [O] | `foundation.md` §2 | `strip_device_prefix` | – |

## Tests (real `hass`, fake Miniserver)

- Registry: a dummy schema matches by type and predicate; sub-control
  matching; `unmatched_controls` lists types without a schema.
- Entity: `unknown` before the first value, value after `harness.push()`,
  unchanged value → no state write (count `state_changed` events),
  `harness.inject(Fault.DROP_TCP)` → unavailable, reconnect → available; a
  control removed from the structure → unavailable.
- Locks: `harness.push(jLocked, '{"locked":1,"reason":"x"}')` → attributes
  set (with `locked_by` naming the holder) and a write raises
  `ServiceValidationError` with `control_locked`; no command reaches
  `harness.sent`.
- Read-only control (restrictions 1) creates no write entity.
- Command path: fake replies `Code 500` → `HomeAssistantError
  command_failed`; connection down → `not_connected`; timeout →
  `command_timeout`; success with read-back → no error, verified.
- Unique ids: one parametrised test per frozen shape against literal strings
  from `entity_names.json`, including the hyphen/underscore/slash differences
  §3's notes call out.
- Devices: control device has `via_device_id` = hub; a lighting-controller
  circuit has **no device of its own** — its entity's `device_id` **is** the
  controller's device, whose name is the controller's and never the circuit's, and
  whose area the §1.4 rule sets (`foundation.md` §1.2, `light.md` §1, I-D1 as
  ruled 2026-11-05). The test asserts the takeover creates no second device for
  the circuit; a
  device info whose field is unset is asserted `is UNDEFINED`, never `is None`;
  no device carries
  `suggested_area`, and the area appears only through the `foundation.md`
  §1.4 pass (with its last-applied record) when the `areas` option allows
  it. Name stripping cases from `foundation.md` §2: a name that starts with the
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
- The three ADRs; `LIVE-CHECKS.md` `LC-I.B5-1` (from the draft in the
  semantics table).

## Out of scope

Any production schema or platform behaviour (B.6–B.24), dynamic add/remove
(B.25), unsupported-control entities (B.26), services (B.28).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the code of
  the legacy checkout and package listed in `AGENTS.md`, and never copy from
  them or from a rewrite of them. A rule whose only witness is a legacy
  implementation is [I]: it needs its live-check id before code may rely on it.
- Do not push, tag, publish or open anything on GitHub; never contact the
  Miniserver or the owner's Home Assistant; never use `mcp__loxone__*`.
- Platforms never parse raw structure dicts; they use `aioloxone` control
  classes.
- Small commits (`feat(entity): …`, `feat(registry): …`, `test(parity):
  …`), no `Signed-off-by`; no AI attribution trailers
  (`AGENTS.md` rule 11).

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py --report
# HA matrix: CI runs min/latest/beta; the local floor venv is the one
# documented in docs/development.md (README §4.6).
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker runs
```

## Report

README §4.8, plus: the public names platform WPs will use, the pending
file sizes per platform, the D13/D16 answers used, and any unique-id shape you
needed that no spec section lists (that is a spec gap — report it, do not invent
an id in code).
