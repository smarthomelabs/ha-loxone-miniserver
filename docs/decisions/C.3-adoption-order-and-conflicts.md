# WP-C.3 - adoption order, snapshot shape and the conflicts the engine settles

Scope: `custom_components/loxone_miniserver/takeover/{adopt,store}.py` and the
three platform paths that report their extra entities. Sources:
`docs/spec/entities/storage-layout.md` §2-§4, `foundation.md` §1/§1.4,
`services-and-events.md` §4, R8 §2.1-§2.4/§3, skill `takeover-migration`, and
the C.1 fixtures. Clean room: the legacy project was never opened; everything
about the stored shape comes from the specs and the fixtures.

## 1. Entities move before devices (deviation from R8 §2.2, evidence-backed)

R8 §2.2 lists the steps as devices first, entities after. The engine moves
**entities first** and the R8 intent (records move, the new integration
re-derives what it builds) is preserved. Measured against Home Assistant
2026.11 core, the documented order loses data:

- `er.EntityRegistry.async_device_modified` removes entities that still sit
  on the device's **old** config entry when the device moves - the
  `"config_entry_id" in changes` branch of
  `homeassistant/helpers/entity_registry.py` ("Remove entities which belong
  to the config entry the device no longer belongs to").
- So a device-first adoption deletes the owner's registry records - entity
  id, history, customisations - and the platforms recreate fresh ones: the
  exact opposite of what the takeover exists to preserve. The mechanism is
  core source, not measurement: 2026.11 `entity_registry.py:1907-1917`
  removes every entity still carrying the device's old `config_entry_id`
  when the device moves. The entity-first direction is witnessed end-to-end
  by `tests/takeover/test_adopt.py::test_the_owner_customisation_survives_the_move`
  (renames, aliases, areas, labels and option overrides all survive); the
  device-first failure itself is not kept as a test - the order is a fixed
  contract, not a behaviour under test (proof run d9 in the WP-C.3 report
  shows the customisation tests failing when the loops are swapped).
- The re-derivation R8 wanted is unaffected: `disabled_by=CONFIG_ENTRY` is
  *derived in value* from the entry's live state and rewritten into the
  storage fragment whenever that state changes
  [D core, `entity_registry._derived_disabled_by` 158-169, resync 2847-2866;
  `device_registry` 5054-5091], so a record stored enabled behaves enabled
  the moment it rides the enabled new entry.

Revisit if core ever ships a "move device with its entities" primitive.

## 2. The snapshot is the registry's save shape minus two derived values

Two core behaviours force explicit normalisation in `store.py`, both witnessed
by `test_snapshot_holds_the_pre_takeover_records_and_no_secrets` and the
crash test:

- `as_storage_fragment` hands back an **`orjson.Fragment`** - raw JSON bytes
  that core embeds verbatim into its own save envelope, never read back into
  a dict. The store round-trips it through
  `json_loads_object(json_bytes({"record": fragment}))["record"]` (the same
  encoder mechanism as core's `_data_to_save`) so the snapshot holds plain
  data: nothing serialisable-by-surprise ends up in `.storage`, and no
  secret field is added by hand.
- By the time adoption runs, the flow has **disabled the legacy entry**, and
  core materialises the derived `disabled_by="config_entry"` into the
  fragment of every not-explicitly-disabled entity *and* device under it.
  `_registry_fragment` normalises that derived value back to `None`: a
  record that was enabled before the takeover must be restored enabled by a
  rollback, and a record the owner had disabled keeps its real stored value.
  Without this the snapshot of C.6's rollback target would claim every
  record was user-disabled. (The also derived `disabled_by="device"` needs
  the same treatment if taken-over devices ever carry parents - none do
  today, I-D1; recorded in `store.py`.)

The snapshot is written **once** and never overwritten (R8 §2.3 step 2): the
first pre-takeover state is the rollback state, even after a crash mid-adoption
(`test_a_crash_between_adopt_and_finish_recovers`).

## 3. Unique ids are verbatim; the mapping function stays anyway

Owner decision D16 (R8 §3 decision A): every stored unique-id format - bare
uuidAction, sub-control form, `<state uuid>`, frozen suffixes, contact ids,
`<uuid>-<moodId>`, `<serial>-loxone_...` - moves **byte for byte**. So
`map_unique_id` is the identity for every variant and refuses an empty id.
It exists because the specs name it as the single place a future variant may
ever rewrite an id, and because the engine must decide `new_unique_id`
explicitly on every move. Consequences proven non-vacuously (the identity is
not a test-free code path): the sensor-domain merges and the `<state uuid>`
notifications id keep working *because* nothing is rewritten - the claim set
of §4 matches on stored ids.

## 4. The claim set: registry keys ∪ what the platforms built

Step 7 (reporting not-continued records) needs "every registry key the new
entry serves". Two sources, unioned:

- `plan.entities`' (domain, unique_id) keys - what the plan intends; and
- `LoxoneRuntime.built_registry_keys` - what actually got registered,
  recorded by the `platform_setup` wrapper around `async_add_entities`.
  The three platforms with custom add paths (binary_sensor, sensor, weather
  `extra_entities`) now route through `entry.runtime_data.add_entities[platform]`
  so their extras are included; without the wrapper the keep-alive, traffic
  and notifications sensors - all built as extras - would be falsely
  reported as not continued.

A moved record is kept silently when either source covers it. On the fake
house the only not-continued records are `switch.intercom_mute` (v5) and,
for v4, `switch.intercom` too: the plan models the intercom mute only for
`IntercomV2` (`switch.md` §1) and builds output buttons only where the
structure declares them, and the fixture's Intercom is a generation-1 block
declaring no output sub-control - so no plan row claims those moved records
and neither §3a "Not continued" bullet describes them either. They are
reported under the honest fallback reason `no_plan_row`: on a real house
such a reason names a gap in the plan or the §3a table, which is
``LC-C.3-2``. The review issue names both records with that reason.

## 5. Conflicts resolve in favour of the legacy record

- Entity collision (K-50): a fresh registration under (domain, `loxone_miniserver`,
  uid) is **removed** before the move; the moved record keeps the entity_id and
  history. Core only checks the move against the **old** platform, so the
  collision is pre-checked in `_adopt_entity`. A colliding record owned by a
  **third** config entry (a second Miniserver on a copied project) is a
  **blocking conflict**: verbatim ids (decision A) cannot serve two entries,
  and core's `async_get_or_create` hands the (domain, platform, uid) record
  to whichever entry registers it last [D core, `entity_registry.py:1640-1656`,
  2026.11.0], so a per-record refusal is not enough - the platform would take
  it over on the first start anyway. Adoption therefore moves nothing, raises a
  translated error and names the id on a `takeover_conflict` repair. (This was
  first mis-cited as `takeover-migration` K-17, which is the stale-cleanup
  exemption in `foundation.md` §1.3, not a third-entry rule.)
- Device collision (K-12): the fresh device's entities are re-pointed onto the
  moved legacy device and the fresh device is removed - never the reverse:
  removing the legacy device would drop device id, area, `name_by_user`,
  labels and device automations. A fresh colliding device with children is
  not removed either (core would take the children and their entities down).
- Guards that refuse a move instead of forcing it: a device with child devices
  (`async_entries_for_parent_device`), or whose target identifier is held by a
  child device of the new entry (found only via
  `async_get_child_device_by_identifier`).
- Every removal (collision) and every refusal (guard, foreign owner) is a
  `takeover_review` finding per storage-layout §4: the review issue's
  `not_moved` placeholder carries refusals and removals together; refusals
  are the current state (a later boot retries), removals are history. A
  reporting failure never costs the owner a booted entry - step 7 is
  best-effort and retries next start.

## 6. Blocked adoption aborts setup

A legacy entry that is still **LOADED** blocks adoption: running on anyway
would load a second integration over the same Miniserver websocket. The engine
raises `TakeoverBlockedError` (a translated `ConfigEntryError`, key
`takeover_blocked`), setup aborts, **no phase is stored** and nothing is
half-moved; the next boot re-runs the same guard and retries once the legacy
entry is disabled, and the successful finish deletes the stale blocked
repair. A returned "blocked" result was rejected because a loaded fresh
install beside the running legacy one immediately claims identifiers and
makes the later adoption harder.

## 7. Area seeding rule ([I], `LC-C.3-1`)

A moved device is seeded machine-placed only when
`(name_by_user or name).lower().startswith(area.name.lower() + " ")`. The
premise - that the legacy domain named control devices "control + room" - is
itself an inference from the untagged `storage-layout.md` §2 device-name row
(clean room, so never read from the legacy source): both the premise and the
prefix rule are `[I]` and hang on `LC-C.3-1` / `LC-I.F7-2`. An owner-placed
device (any area that does not open its name) is never recorded and never
touched again.
