# Takeover algorithm and core API behaviour

Checked against HA core `dev` and `2026.11.0b2` on 2026-10-30 (R8 §2). Re-check the cited behaviour on
the pinned HA versions when changing this code; the registry is under active change until 2027.9.

## Core APIs and sharp edges

`EntityRegistry.async_update_entity_platform(entity_id, new_platform, *, new_config_entry_id, new_config_subentry_id, new_unique_id, new_device_id)`

- The entity must **not be loaded** (`entity_id in entity_sources(hass)` raises `ValueError`): the legacy
  entry must be unloaded (disabled) or its code absent.
- `new_config_entry_id` is mandatory when the entity has a config entry.
- Survives: entity_id, registry `id`, area, name, icon, aliases, labels, categories, options,
  hidden_by, created_at.
- `disabled_by` is **re-derived** when the config entry changes and the old value is `CONFIG_ENTRY`,
  `DEVICE` or `None`; `USER` and `INTEGRATION` are kept.
- **No collision check under the new platform.** Before every move:
  `ent_reg.async_get_entity_id(entry.domain, DOMAIN, uid_new)`.

`DeviceRegistry.async_update_device(device_id, *, new_config_entry_id, new_identifiers, ...)`

- One config entry per device; `new_config_entry_id` moves it. `add_config_entry_id`,
  `remove_config_entry_id`, `merge_identifiers`, `merge_connections` are deprecated (warn for custom,
  break 2027.8/2027.9): do not use.
- `new_identifiers` replaces the whole set; validated per target entry, raises
  `DeviceIdentifierCollisionError` on a clash.
- Moving into an enabled entry turns `disabled_by=CONFIG_ENTRY` into `None`.
- A device **with child devices cannot be moved**. Create `ChildDeviceInfo` devices only after the move
  (`async_get_or_create_child` converts an existing device and keeps its id).
- Look up with `async_get_device_by_identifier(identifier, config_entry_id)`; `async_get_device()`
  reports an error.

Old entries with no code installed still appear in `async_entries("loxone")` as `NOT_LOADED`. A
**disabled** one is silent at boot; an **enabled** one raises `homeassistant.integration_not_found.loxone`,
whose "Remove previous configurations" button deletes every registry entry still linked to it. That is
how users lose customisations if they uninstall before taking over; the guide orders the steps.

Statistics and history follow entity_id only; a platform move touches neither.

## Adoption (`takeover/adopt.py`), first thing in `async_setup_entry`

1. **Guard.** Return if `data["takeover"]` is missing or `phase == "done"`. If the legacy entry no
   longer exists: set phase done, return. If the legacy entry is `LOADED` (user re-enabled it): do not
   adopt, raise issue `takeover_blocked`, continue setup.
2. **Snapshot.** Unless `.storage/loxone_miniserver.takeover.<old_id>` exists, write it with
   `Store(hass, 1, key)`: every entity and device record linked to `old_id` (as-partial-dict style) plus
   the legacy issue ids. No secrets. Never overwrite it.
3. **Entities first.** For each `er.async_entries_for_config_entry(ent_reg, old_id)` with
   `platform == LEGACY_DOMAIN`: `uid_new = map_unique_id(variant, uid)` (identity). If
   `async_get_entity_id(e.domain, DOMAIN, uid_new)` exists, apply the **conflict rule: the legacy record
   wins** (it carries history and customisations): remove the fresh duplicate (typically `..._2`), then
   move. Else `async_update_entity_platform(e.entity_id, DOMAIN, new_config_entry_id=new_entry_id)`
   (pass `new_unique_id` only if it differs).
   Entities move **before** their devices: when `async_update_device` changes a device's config entry,
   core's `EntityRegistry.async_device_modified` removes every entity still on the old entry
   (`helpers/entity_registry.py`, the `"config_entry_id" in changes` branch, HA 2026.11) — moving
   devices first deletes the very records the takeover exists to keep (decision C.3 §1).
4. **Devices.** For each `dr.async_entries_for_config_entry(dev_reg, old_id)`:
   `new_ids = {(DOMAIN, x) for (LEGACY_DOMAIN, x) in ids} | foreign_ids`. If any `new_ids` member already
   exists via `async_get_device_by_identifier(i, new_entry_id)` (a fresh device already under the new
   entry): **the legacy device wins** — it carries the device id, area, `name_by_user`, labels and every
   device trigger or condition, exactly as the entity conflict rule above. Move the **fresh** device's
   entities onto the legacy device (`async_update_entity(..., device_id=legacy.id)`), remove the fresh
   device, then rewrite the legacy device in place as in the non-colliding branch. Removing the legacy
   device instead is a data-loss defect (finding K-12). The snapshot records each device's **full
   identifier set** so rollback restores it verbatim. Else
   `async_update_device(dev.id, new_config_entry_id=new_entry_id, new_identifiers=new_ids)`.
5. **Legacy issues.** `ir.async_delete_issue(hass, LEGACY_DOMAIN, issue_id)` for every legacy issue whose
   id embeds `old_id`, plus `yaml_config_present`.
6. **Persist.** `hass.config_entries.async_update_entry(entry, data={..., "takeover": {..., "phase": "adopted"}})`;
   create issues `takeover_review` and `takeover_finish`.
7. **After platforms are forwarded:** moved entities that no loaded entity claims are listed as
   "not continued" in `takeover_review` (not deleted; the user decides). Set `phase = "done"`.

A crash between steps is repaired by the next boot (delayed registry writes may leave the pre-move state
on disk; the next setup moves again).

Not carried over, listed in `takeover_review`: YAML `platform: loxone` sensors (no config entry),
old auto-groups, smartmacherei UDP/hardware entities, `logger:` keys.

## Finish (`takeover_finish`, fixable issue, when phase is done and the legacy entry exists)

Remove the disabled legacy entry with `hass.config_entries.async_remove(old_id)` (safe: nothing is linked
any more), delete the snapshot after a second confirmation, tell the user to uninstall the old
integration in the Marketplace.

## Rollback (`takeover/rollback.py`, fix flow while the legacy entry exists AND `loader.async_get_integration(hass, "loxone")` succeeds)

1. Remove the `loxone.*` service aliases and legacy event listeners (otherwise the old integration's
   `has_service` guard keeps our aliases).
2. `async_set_disabled_by(new_id, ConfigEntryDisabler.USER)`: unloads the new entry.
3. From the snapshot, move devices back: `new_identifiers={(LEGACY_DOMAIN, x)}`, `new_config_entry_id=old_id`.
4. Move entities back: `async_update_entity_platform(eid, LEGACY_DOMAIN, new_config_entry_id=old_id)`
   (`new_unique_id=snapshot_uid` only if it changed).
5. `async_set_disabled_by(old_id, None)`: the old entry loads and re-derives `disabled_by`.
6. `async_remove(new_id)`: removes only entities created since the takeover.

After the legacy entry is removed, the only way back is an HA backup.

## Shims (`takeover/shims.py`)

- **Service aliases** (opt-in, taken-over entries, one minor release, then a deprecation issue and
  removal): `event_websocket_command`, `event_secured_websocket_command`, `sync_areas`, `reload`
  (domain services) and `enable_sun_automation`, `disable_sun_automation`, `quick_shade` (cover entity
  services). Register under `loxone` only when no `loxone` entry is loaded
  (`hass.config_entries.async_loaded_entries("loxone")`) and the service does not exist
  (`hass.services.has_service`). Forward with `hass.services.async_call(DOMAIN, svc, dict(call.data), blocking=True, context=call.context)`;
  set descriptions with `service.async_set_service_schema`. **Every alias needs a defined target** —
  forwarding to a `loxone_miniserver.<svc>` that does not exist is a defect (finding K-23):
  `event_websocket_command` and `event_secured_websocket_command` → the same-named
  `loxone_miniserver` actions (B.28); the three cover services → the same-named cover entity services
  where B.28 registers them; `reload` → reload **this** config entry
  (`hass.config_entries.async_reload(entry.entry_id)`), not a service call; `sync_areas` → run the
  area pass, honouring the legacy `create_areas` field through the `areas` option; `refresh_token` →
  **no-op that returns success and records a `takeover_review` finding** (owner decision O5 default).
  `services-and-events.md` §1 (final table owned by G.10) is the source of truth; when it differs,
  the spec wins.
- **Legacy events** (option "Also fire legacy Loxone events", default on for taken-over entries,
  unavailable for fresh ones): reuse the event types `loxone_event` and `loxone_nfc_auth` so existing
  recorder exclusions keep working. **Strip all five credential states before firing**: `lastcode`,
  `lasttag`, `events`, `lastid` and `nfcLearnResult` — the table is SR-7.1 in the library's
  `docs/spec/structure.md`. `lastid` is the raw tag id the reader streams; `nfcLearnResult` is a JSON
  array whose `id` is the tag id and whose `name` is personal data, so the shim drops the whole state
  (finding K-20). Three names are not the list anymore.
- **`loxone_send` / `loxone_send_secured`** listener (`hass.bus.async_listen`) only while no `loxone`
  entry is loaded; accept only uuids present in this Miniserver's structure.

## Automation scan (`takeover/scan.py`, issue `takeover_review`)

Read the loaded components, not files: `hass.data[automation.DATA_COMPONENT].entities` and the script
component's entities, each with `raw_config` (substituted for blueprints; `referenced_blueprint` names
it; failed automations still have `raw_config`). Run with `async_at_started` and again after
`automation_reloaded` / `script_reloaded`. Walk `raw_config` recursively and report:

| Pattern | Detection |
|---|---|
| Service call | `action` / `service` value starting with `loxone.` (templated: template text contains `loxone.`) |
| Event trigger | event trigger with `event_type` in `loxone_event`, `loxone_nfc_auth`, `loxone_send`, `loxone_send_secured` |
| Fired event | action `event: loxone_send` / `loxone_send_secured` |
| Device automation | any `domain: loxone` key |
| Templates | `integration_entities('loxone')` / `("loxone")`, reads of the `platform` attribute |
| Auto-groups | references to `group.loxone_*` (only if dropped) |
| YAML sensors | registry entries `platform == "loxone"` with `config_entry_id is None` |

Output: one fixable issue listing findings with links (`/config/automation/edit/<id>` for UI automations,
alias and file for YAML; `/config/script/edit/<object_id>`). The fix flow re-scans and closes the issue
when nothing remains. Entity ids and device ids are not findings: they survive.
