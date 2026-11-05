# WP-C.3: Adoption engine

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/C.3-adoption-engine` off `main` |
| Depends on | WP-C.2 merged (and therefore C.1, B.3, B.4), WP-B.11 (the notifications sensor), WP-B.25 (the area record store and its seeding API) and the wave-8 platforms, all merged |
| Runs in parallel with | none (wave 9c alone); must not run with C.2, C.4–C.6 |
| Size | M (≈ 2–2.5 days; R8 §7.1 step 4 is on the critical path) |
| Owner | none |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-C.3 -b wp/C.3-adoption-engine main
cd ~/github/wt/ha-loxone-miniserver-C.3
```

Read first: `AGENTS.md`, `.agents/skills/takeover-migration/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, and in this repository
`docs/rework/research/08-domain-switch-workplan.md` §2.1 (all four sharp
edges), §2.2 (Marketplace pattern), §2.3 "Adoption" steps 1–7 and
"Idempotency", §2.4, §3 (decision A: verbatim ids).

## Goal

When a taken-over `loxone_miniserver` entry sets up, **before** its
platforms are forwarded, every device and entity registry record of the
legacy entry is moved to the new entry and platform, keeping entity_id,
registry id, area, name, icon, labels, aliases, categories, options,
hidden state, user-disabled state, device id, device area, `name_by_user`
and device labels. History and statistics are untouched because entity_ids
do not change. The engine is idempotent and survives a crash at any step.

## Inputs
### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/storage-layout.md` §2, §3 and §4 — the device identifiers, the
  frozen unique ids (verbatim, including the hyphen/underscore/slash differences), the
  legacy notifications sensor the engine must decide about, and exactly what a takeover
  writes.
- `docs/spec/entities/foundation.md` §1 — the identity the moved entities get here.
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


### Research (R8; core paths are `home-assistant/core` at 2026.11.0b2 = dev `6c90c2b`)

- `EntityRegistry.async_update_entity_platform(entity_id, new_platform, *,
  new_config_entry_id, new_config_subentry_id, new_unique_id, new_device_id)`
  (`core:homeassistant/helpers/entity_registry.py:2309-2340`): entity must
  not be in `entity_sources` (`ValueError`); `new_config_entry_id` mandatory;
  `attr.evolve` keeps every other field (`:2163`); `disabled_by` re-derived
  for `CONFIG_ENTRY`/`DEVICE`/`None` (`_DERIVED_DISABLED_BY`, `:151-169`,
  applied `:2060-2080`), `USER`/`INTEGRATION` kept; **no collision check
  under the new platform** (`:2146-2153`), so pre-check with
  `async_get_entity_id(domain, DOMAIN, uid)` as Marketplace does
  (`core:homeassistant/components/marketplace/migration.py:131-141`).
- `DeviceRegistry.async_update_device(device_id, *, new_config_entry_id,
  new_identifiers, …)` (`core:homeassistant/helpers/device_registry.py:3949-4130`):
  one entry per device; `new_identifiers` replaces the set and raises
  `DeviceIdentifierCollisionError` (`_validate_identifiers`, `:4284`);
  `disabled_by` `CONFIG_ENTRY` → `None` when the target entry is enabled
  (`:3684-3692`); "Can't move device …: it has child devices" (`:3508`,
  `:3577`); use `async_get_device_by_identifier(identifier, config_entry_id)`
  (`:2237`), never `async_get_device` (`:2206-2214`) or the
  `add_/remove_config_entry_id`/`merge_*` arguments (deprecated, 2027.8/9).
- `Store(hass, 1, key)` for the snapshot; registry saves are delayed writes
  (R8 §2.3 "Idempotency").
- Marketplace adoption, `core:homeassistant/components/marketplace/migration.py`
  (`async_adopt_legacy_install`, called first in `async_setup_entry`,
  `marketplace/__init__.py:180`), and its double-boot test
  `core:tests/components/marketplace/test_takeover.py:198-271`.
- TrueNAS CE scaffolding to reuse (snapshot before mutation, reverse map on
  the entry, rollback gate) but **not** its delete-and-recreate core (R8 §2.2).

### Code from earlier WPs

- `takeover/__init__.py` stub `async_adopt_if_needed(hass, entry)` called by
  `entry.py` before `async_forward_entry_setups` (B.3); `takeover/legacy.py`
  (C.1); `data.takeover` written by C.2; `unique_ids.py` (B.5) for the id
  formats; C.1 fixtures and `tests/takeover/conftest.py`.

## Deliverables

 1. `takeover/store.py`: `snapshot_key(old_id) =
    f"{DOMAIN}.takeover.{old_id}"`; `async_write_snapshot_once(hass, old_id,
    records)` never overwrites an existing snapshot (R8 §2.3 step 2);
    `async_load_snapshot`. Records are `as_partial_dict`-style dicts of every
    entity and device linked to `old_id` — for each device the **full
    identifier set** (not just the primary one) plus areas, `name_by_user`
    and labels, so C.4's rollback can restore the pre-takeover shape
    verbatim (`storage-layout.md` §4) — **no secrets** (no config-entry
    data) and no legacy repair-issue ids.
2. `takeover/adopt.py`:
   - `map_unique_id(variant, uid) -> str`: identity (R8 §3 decision A),
     with a test table over every format in R8 §3.
   - `async_adopt_if_needed(hass, entry) -> AdoptionResult` (replace the
     B.3 stub's body; keep the signature):
     1. **Guard**: no `takeover` or `phase == "done"` → return; legacy entry
        gone → phase done; legacy entry `LOADED` → create issue
        `takeover_blocked` (config_entry_id=new entry) and return without
        adopting.
     2. **Snapshot** (once).
     3. **Devices first**: for each `dr.async_entries_for_config_entry(dev_reg,
        old_id)`: `new_ids = {(DOMAIN, x) for (LEGACY_DOMAIN, x)} | foreign`;
        if a `new_id` is already claimed by a fresh device of the new entry,
        the **legacy device wins** (`storage-layout.md` §4, K-12):
        re-point the fresh device's entities onto the legacy device
        (`async_update_entity(device_id=…)`), remove the **fresh** device,
        and only then rewrite the legacy record. Removing the legacy device
        instead would drop its device id, area, `name_by_user`, labels and
        device automations — the branch this rule exists to prevent.
        Otherwise `async_update_device(dev.id, new_config_entry_id=…,
        new_identifiers=new_ids)`. A device with child devices is reported
        in the result, not moved.
     3b. **Child devices after the parents** (owner decision I-D1, **ruled
        2026-11-05**: `foundation.md` §1.2 and `storage-layout.md` §4) — the
        general rule is that adoption converts a part into a **child** **only
        where the identifiers stay identical**: the part must already have its
        own legacy device, so `ChildDeviceInfo`/`async_get_or_create_child`
        converts that device in place and keeps its id. **No Loxone part is in
        that case today** — `storage-layout.md` §2 lists no part device at all,
        and a `LightControllerV2` circuit's entity rides the controller's device
        (`light.md` §1) — so on every known house 3b does nothing, and it must
        **not** create a device for a part: creating one and re-homing the entity
        would change a taken-over entity's device, which the ruling and
        `foundation.md` §1.2's identity rule forbid. A part's entity is moved by
        step 4 like any other entity. B.5 registers no part device today. Two
        order facts from the child-devices post behind `foundation.md` §1.2
        (cited there by URL) decide the sequence for the qualifying case, and the
        third rule in the list is core's own guard rather than that post's: the
        parent "must already exist (the registry never creates it for you), must
        be registered by the same config entry, and must belong to the same
        config subentry" (so 3 runs before 3b, and the parent's move is what
        makes the child eligible); "the same config entry already registered the
        device as a main device since the entry was set up" makes the conversion
        raise `DeviceInfoError` (so a qualifying part is registered **only** as a
        child — never through a `DeviceInfo` on one of its entities); and a
        re-run after a partial adoption hits core's own move guard, "Can't move
        device …: it has child devices" (`device_registry.py:3508`, the string
        cited in the tool list above — it is a core error string, not a sentence
        of the post), on the parent (step 3's reported-not-moved case), which is
        normal on a re-run and must not be treated as a failure. A part whose
        identifiers would not survive the rewrite is **not** adopted as a child
        and gets no new device either — it keeps riding whatever it rode before;
        only a genuine identifier collision is a `takeover_review` finding
        (step 3's collision rule).
     4. **Entities**: for each `er.async_entries_for_config_entry(ent_reg,
        old_id)` with `platform == LEGACY_DOMAIN`: pre-check
        `async_get_entity_id(e.domain, DOMAIN, uid_new)`; on a hit apply the
        **conflict rule: the legacy record wins** (remove the fresh
        new-platform duplicate first, typically a `…_2`); then
        `async_update_entity_platform(e.entity_id, DOMAIN,
        new_config_entry_id=…, new_unique_id=uid_new if uid_new != uid else UNDEFINED)`.
     5. **Areas**: seed the areas of the moved devices (device area ids and
        the legacy room names) into B.25's area record store through its
        seeding API, so area creation, stale bookkeeping and the
        `areas` option see the rooms a takeover brought in.
     6. **YAML configuration**: if the scan still finds `platform: loxone`
        configuration in `configuration.yaml`, raise the repair
        `yaml_config_present` (`services-and-events.md` §4, with
        `config_entry_id=` of the new entry) — adoption is the only
        party that can see a taken-over install's YAML. Never **raise** a
        repair under a legacy-domain issue id — every repair this
        integration creates uses a `services-and-events.md` §4 key. The one
        legacy repair adoption clears is the dropped `auth_failed` (§4: it
        goes away at adoption like every other legacy issue) and it is
        cleared by that name, never by sweeping the legacy domain's issue
        list.
     7. **Persist**: `phase = "adopted"` and `adopted_at` (UTC timestamp, the
    takeover moment C.6's deprecation timing reads) via `async_update_entry`;
    create the
        `takeover_review` issue (C.5 fills its content; here create it with
        placeholders from a `scanner` stub) and `takeover_finish` (C.4 owns the
        fix flow; here only the issue). Both carry
        `config_entry_id=entry.entry_id` of the **new** entry — Home Assistant
        deletes them with it, and an issue bound to a disabled entry is hidden
        from Repairs, which is why neither is ever raised against the disabled
        legacy entry. The review's initial content names
        the **dropped options** not carried by C.2 (`generate_groups` with
        its affected group names, `generate_scenes_delay`, `hvac_auto_mode`,
        `verify_ssl`-as-option — `storage-layout.md` §1).
   - `async_finish_after_platforms(hass, entry)` (called by `entry.py` after
     forwarding; add the one-line call): moved entities that no loaded entity
     claims are recorded as **not continued** in the entry data and listed in
     `takeover_review` (R8 §2.3 step 7; examples: the legacy intercom
     `switch` records the new code creates as `button`, duplicate
     `TextInput` sensors, meter registers that never push); they are **not**
     deleted. Each not-continued reason must match a row of the
     integration's `declared_exceptions` table — one that does not is a
     bug, not a finding. The legacy **notifications sensor is adopted
     verbatim** (`storage-layout.md` §3): it is never on the
     not-continued list. Then `phase = "done"`.
3. `strings/en/takeover.json`: issue texts `takeover_blocked`,
   `takeover_review`, `takeover_finish` (title + description with
   placeholders).
4. `takeover/adopt.py` logs at info once per adoption (counts only, no ids of
   people, no credentials).

## Semantics and evidence

| Rule | Tag | Source | Helper |
|---|---|---|---|
| Entity must be unloaded before a platform move | [D] core | `entity_registry.py:2309-2340` | guard + C.2 order |
| No collision check under the new platform → mandatory pre-check | [D] core | `entity_registry.py:2146-2153`; Marketplace `migration.py:131-141` | step 4 |
| Devices before entities so `disabled_by` derives `None` | [D] core | `device_registry.py:3684-3692`; `entity_registry.py:2060-2080` | order |
| Legacy record wins a collision, entity and device (opposite of Marketplace) | decision K-12/K-50 | `storage-layout.md` §4 | steps 3–4 |
| Unique ids verbatim | decision D16 | R8 §3 | `map_unique_id` |
| Child devices cannot be moved; create children only after the move | [D] core | `device_registry.py:3508, 3577, 2910` | step 3 |

## Tests (real `hass`, `hass_storage` + `load_registries=False`)

Per variant (`legacy_v5`, `upstream_v4`, `two_miniservers`, each also with
`customise`): boot with the C.1 storage, create the taken-over entry as C.2
would (call the flow, not a hand-made entry, for at least one variant), set
up against the `harness` fake serving the same `LoxAPP3.json`, then assert:

- every field of R8 §6's entity and device tables unchanged except
  `platform`, `config_entry_id`, identifiers (and `modified_at`);
- user-disabled stays `user`; `config_entry`-derived becomes `None`;
- device ids unchanged; legacy entry disabled; no repair raised under a
  legacy-domain issue id;
- snapshot written once with the pre-takeover content;
- **second boot changes nothing** (compare registries before/after);
- a fresh `…_2` duplicate created before the takeover is removed and the
  legacy entity_id survives;
- a device identifier already claimed → the **legacy device wins**: the
  fresh device is removed, the legacy device keeps its id, area,
  `name_by_user` and labels, and the fresh entities ride along on it;
- legacy entry `LOADED` (re-enabled by hand) → no adoption,
  `takeover_blocked` raised;
- "not continued": a legacy intercom `switch` record is listed and kept, and
  each listed reason matches a `declared_exceptions` row; the notifications
  sensor adopted verbatim under its frozen unique id is **not** listed;
- the `customise` YAML record → `yaml_config_present` raised once for the
  new entry, the pre-existing legacy `auth_failed` repair (if the fixture
  carries one) is gone, and no other legacy-domain issue is touched;
- dropped options appear in `takeover_review`'s initial content; the moved
  devices' rooms appear in the B.25 area record store after adoption.
- **Crash test**: patch `er.EntityRegistry.async_update_entity_platform` to
  raise after N calls (the one permitted patch, to simulate a crash), restart
  (new `hass` from the flushed `hass_storage`), assert completion and an
  unchanged snapshot.
- **Non-vacuity proof:** move entities before devices (expect
  `disabled_by=DEVICE` failures), drop the pre-check (expect a duplicate
  index entry test to fail), overwrite the snapshot on re-run, let the fresh
  duplicate win; let the fresh device win a device collision. Record each in
  the commit bodies.

## Documentation

- `CHANGELOG.md` `## Unreleased`: what moves and what stays, prose.
- `docs/decisions/C.3-adoption-order-and-conflicts.md`: device-first order,
  legacy-wins rule, verbatim ids, crash model.

## Out of scope

Finish and rollback flows (C.4), scanner content (C.5), shims (C.6), the
1:1 parity suite (C.7), smartmacherei best effort (1.1).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, open PRs or post. No contact with the live Miniserver
  or the owner's HA.
- Only public registry APIs; no writes to `.storage` files directly except
  through `Store`.
- Commits `feat(takeover): …`, `test(takeover): …`, bodies cite R8 and core
  paths; no AI attribution trailers
  (`AGENTS.md` rule 11).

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
```

## Report

README §4.8, plus: counts moved per variant, any core behaviour that
differed from R8 §2.1 (with the exact log line), the "not continued" list
per variant, and whether the 2026.10-format fixture adopted cleanly.
