# Home Assistant deprecation calendar for this integration

Collected 2026-10-28 to 2026-10-31 (research R2 §2.11, R7 §8, R8). Dates move. Before relying on a
date, confirm it on the developer blog `https://contributors.home-assistant.io/blog/` or with a
`breaks_in_ha_version` grep in the pinned HA (`uv run python -c "import homeassistant, pathlib; print(pathlib.Path(homeassistant.__file__).parent)"`
then `rg breaks_in_ha_version <path>`). The minimum HA version is the `homeassistant` key in `hacs.json`.

| HA version | Change | What this code does |
|---|---|---|
| 2026.3 (removed) | Light `color_temp` / mireds / `ATTR_KELVIN`; explicit `supported_color_modes` required | Kelvin only (`min_color_temp_kelvin`, `max_color_temp_kelvin`), explicit color modes |
| 2026.3 | Custom integrations ship their own `brand/` images | `custom_components/loxone_miniserver/brand/` |
| 2026.5 | Advanced mode in data entry flows deprecated | Do not use `show_advanced_options` |
| 2026.8 | One config entry per device; `add_/remove_config_entry_id`, `merge_*` deprecated | `new_config_entry_id`, `async_get_device_by_identifier` |
| 2026.9 | `device_registry.DEVICE_INFO_TYPES` removed; a self-referencing `via_device_id` raises | Never import it; never point a device at itself |
| 2026.9 | Child devices (`ChildDeviceInfo`) | Only for real sub-units, created after any takeover move |
| 2026.9 | Probatio replaces voluptuous (aliased, stricter) | Test every schema (`services.yaml` fields, flows) |
| 2026.10 | Central config-flow abort reasons in the `homeassistant` domain | Do not duplicate `already_configured`, `reauth_successful`, `reconfigure_successful` |
| 2026.10 | Manifest `categories` | `["hubs_protocols.building_automation"]` |
| 2026.10 | `async_prepare_to_add_to_hass` hook | Optional |
| 2026.11 | `DeviceInfo` is a dataclass (attribute access, unset = `UNDEFINED`, `as_dict()`) | Never dict access on `DeviceInfo` |
| 2026.11 | Climate and water heater `native_*` temperature properties | Use `native_*` only |
| 2026.11 | Config entry functions return `None`, raise to fail | `async_setup_entry` / `async_unload_entry` / `async_migrate_entry` return `None` |
| 2026.11 | Issues take `config_entry_id=`; `ir.async_refresh_issues` | Pass it on every issue |
| 2026.11 | `visible=` dependent form fields | Allowed in flows |
| 2026.11 | entity_id change updates the entity in place; custom integrations opt in with `async_entity_id_changed` | Implement it on `LoxoneEntity` |
| 2026.11 | Marketplace (HACS built in); `integration_owned` refusal for a second repo with the same domain | Domain `loxone_miniserver`, never `loxone` |
| 2026.12 | Update listener combined with `async_update_reload_and_abort` breaks | `OptionsFlowWithReload`, no update listener |
| 2027.5 | `step_id` mandatory on every flow result; entity_id with a mismatched domain rejected | Always pass `step_id`; never set `entity_id` |
| 2027.8 | `via_device`, `DeviceEntry.config_entries`, `primary_config_entry`, deprecated `DeviceInfo` fields removed | `via_device_id` only |
| 2027.9 | `merge_*`, `default_*`, dict access to `registry.devices`, `deleted_devices` removed | Do not use |
| 2027.11 | Old climate temperature property names removed; `async_entity_id_changed` opt-in ends | Already on `native_*`; hook implemented |

Other standing rules from 2026:

- Device automations (triggers, conditions, actions) accept no new implementations: use `event`
  entities and, if needed, integration triggers (`trigger.py` + `triggers.yaml`, KNX pattern).
- `pytest-home-assistant` (in core `packages/`) will replace `pytest-homeassistant-custom-component`;
  never install both. Switch only when it is on PyPI.
- Rule pages moved from `developers.home-assistant.io` to `contributors.home-assistant.io` on
  2026-10-16; use the new host in new links.

Gotcha that bit the fork twice: a change that passes on the local venv can fail on the HA version CI
pins (the 2026.9 `via_device_id` probe). Run the suite on min, latest and beta (the `ci.yaml` matrix)
before calling a registry change done.
