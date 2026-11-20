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
  exact opposite of what the takeover exists to preserve. This was verified
  end-to-end on the fake house with `customise.py` customisations attached:
  device-first loses the rename, alias, area, labels and option overrides;
  entity-first keeps all of them (witness:
  `tests/takeover/test_adopt.py::test_the_owner_customisation_survives_the_move`).
- The re-derivation R8 wanted is unaffected: `disabled_by=CONFIG_ENTRY` is a
  **derived** property read from the entry's live state, never a stored flag,
  so a moved record behaves enabled the moment it rides the enabled new
  entry.

Revisit if core ever ships a "move device with its entities" primitive.

## 2. The snapshot is the registry's save shape minus two derived values

Two core behaviours force explicit normalisation in `store.py`, both witnessed
by `test_snapshot_holds_the_pre_takeover_records_and_no_secrets` and the
crash test:

- `as_storage_fragment` hands back an **`orjson.Fragment`**, not a JSON value.
  The store unwraps it the way `Store` itself does - through
  `json_loads_object(json_bytes({"record": fragment}))["record"]` - so the
  snapshot holds plain data (nothing serialisable-by-surprise ends up in
  `.storage`, and no secret field is added by hand).
- By the time adoption runs, the flow has **disabled the legacy entry**, and
  core then reports the derived `disabled_by="config_entry"` on every entity
  *and* device under it. `_registry_fragment` normalises that derived value
  back to `None`: a record that was enabled before the takeover must be
  restored enabled by a rollback, and a record the owner had disabled keeps
  its real stored value. Without this the snapshot of C.6's rollback target
  would claim every record was user-disabled.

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
house the only not-continued record for v5 is `switch.intercom_mute` (the
fake's Intercom is a V1, whose mute the plan does not continue), plus
`switch.intercom` for v4 - the review issue names both with their reasons.

## 5. Conflicts resolve in favour of the legacy record

- Entity collision (K-50): a fresh registration under (domain, `loxone_miniserver`,
  uid) is **removed** before the move; the moved record keeps the entity_id and
  history. Core only checks the move against the **old** platform, so the
  collision is pre-checked in `_adopt_entity`.
- Device collision (K-12): the fresh device's entities are re-pointed onto the
  moved legacy device and the fresh device is removed - never the reverse:
  removing the legacy device would drop device id, area, `name_by_user`,
  labels and device automations.
- Guards that refuse a move instead of forcing it: a device with child devices
  (`async_entries_for_parent_device`), or whose target identifier is held by a
  child device of the new entry (found only via
  `async_get_child_device_by_identifier`). Both are reported through the
  review, not silently skipped.

## 6. Blocked adoption aborts setup

A legacy entry that is still **LOADED** blocks adoption: running on anyway
would load a second integration over the same Miniserver websocket. The engine
raises `ConfigEntryError` (translated `takeover_blocked`), setup aborts, **no
phase is stored** and nothing is half-moved; the next boot re-runs the same
guard and retries once the legacy entry is disabled. A returned "blocked"
result was rejected because a loaded fresh install beside the running legacy
one immediately claims identifiers and makes the later adoption harder.

## 7. Area seeding rule ([I], `LC-C.3-1`)

A moved device is seeded machine-placed only when
`(name_by_user or name).lower().startswith(area.name.lower() + " ")` - the
inference that the legacy domain named devices "control + room". An owner-placed
device (any area that does not open its name) is never recorded and never
touched again. Open live question: `LC-C.3-1`.
