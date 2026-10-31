# Gold (21 rules)

Conventions as in [bronze.md](bronze.md).

| Rule | Requirement | How this project meets it | Check |
|---|---|---|---|
| `devices` | Full `DeviceInfo` set from a shared base; hub children via `via_device_id` | Hub: identifiers `(DOMAIN, serial)`, MAC `connections`, manufacturer, model, `model_id` (`msInfo.miniserverType`), sw/hw version, `serial_number`, `configuration_url` from `entry.data`. Controls: `(DOMAIN, uuidAction)`, `via_device_id`, `suggested_area` | device-registry snapshot `tests/snapshots/__snapshots__/test_init.ambr` |
| `diagnostics` | Entry (and device) diagnostics, redacted | `async_get_config_entry_diagnostics` + `async_get_device_diagnostics`; `async_redact_data` + library redaction | `tests/test_diagnostics.py` snapshot; assert no `lastcode`, `lasttag`, token, password, serial value appears in the serialised output |
| `discovery` | Discovery through an HA mechanism | `manifest.json` `dhcp: [{"macaddress": "504F94*"}]` (+ `EEE000*` [I]); `async_step_dhcp` probes `/jdev/cfg/apiKey`, aborts `not_loxone_miniserver`; `discovery_confirm` asks credentials only | QS `test_manifest_config_flow_and_dhcp`, `test_config_flow_steps_exist`; flow tests |
| `discovery-update-info` | Discovery updates the host of a known device | `_abort_if_unique_id_configured(updates={CONF_HOST: ip})`; `registered_devices: true` in the matcher; MAC in `connections` | `tests/test_config_flow.py::test_dhcp_updates_host` |
| `docs-data-update` | How data is updated | "Data updates": push, keepalive, reconnect with backoff, token refresh, structure reload on `lastModified` | QS `test_docs_sections` |
| `docs-examples` | Automation examples | "Examples": UI-first automations, YAML collapsible or blueprints | QS `test_docs_sections` |
| `docs-known-limitations` | Limitations listed | "Known limitations" | QS `test_docs_sections` |
| `docs-supported-devices` | Supported and unsupported devices | "Supported devices" (Gen 1, Gen 2, Go, Compact; firmware) + "Unsupported devices" + link to the compatibility matrix | QS `test_docs_sections` |
| `docs-supported-functions` | What each platform/control provides | Generated from `registry.py` into "Supported functionality" | QS `test_docs_supported_functions_generated` (regenerate, diff is empty) |
| `docs-troubleshooting` | Symptom → description → resolution | "Troubleshooting" with diagnostics download and debug logging (`custom_components.loxone_miniserver`, `aioloxone`) | QS `test_docs_sections` |
| `docs-use-cases` | Use cases | intro or "Use cases" section | QS `test_docs_sections` |
| `dynamic-devices` | New devices appear without a reload | Library `subscribe_structure_changed`; diff the structure on `lastModified` / `modifications`; add entities live | `tests/test_dynamic.py`: FakeMiniserver serves a changed `LoxAPP3.json`, new entity appears, no reload |
| `entity-category` | `CONFIG` / `DIAGNOSTIC` where it fits | Set in descriptions (keepalive, firmware, lock state = diagnostic) | platform snapshots |
| `entity-device-class` | Device classes wherever possible | Descriptions; meter `actual` = power/measurement, `total` = energy/total_increasing (live-verified) | platform snapshots |
| `entity-disabled-by-default` | Noisy or rare entities disabled | `entity_registry_enabled_default=False` in descriptions (period totals, diagnostics, unsupported types) | platform snapshots |
| `entity-translations` | Names from `strings.json` via `translation_key` | Main entity `name=None`; all others `translation_key` | QS `test_translation_keys_exist_with_placeholders`, `test_no_hardcoded_entity_names` |
| `exception-translations` | User-facing exceptions translated | Every `HomeAssistantError` / `ServiceValidationError` / `ConfigEntry*` raise has `translation_domain` + `translation_key`, no message string | QS `test_exceptions_translated` |
| `icon-translations` | `icons.json` incl. state/range icons and service icons | No `_attr_icon` in Python | QS `test_no_attr_icon_and_mdi_icons_exist`; hassfest |
| `reconfiguration-flow` | `async_step_reconfigure` with `_get_reconfigure_entry()` + `_abort_if_unique_id_mismatch()` | host, port, TLS; plus the "Miniserver replaced" re-key path (see `takeover-migration`) | QS `test_config_flow_steps_exist`; flow tests end in `reconfigure_successful` |
| `repair-issues` | Issues only for user-fixable problems, actionable text | firmware too old, missing user rights, `takeover_review`, `takeover_finish`, `duplicate_uuid_across_miniservers`, unsupported block; all with `config_entry_id=` | `tests/test_repairs.py`; review `strings.json` issue texts (what, why, numbered steps, expected result) |
| `stale-devices` | Remove gone devices automatically; else `async_remove_config_entry_device` | Structure diff removes devices whose control vanished; `async_remove_config_entry_device` allows manual removal only when the control is gone | `tests/test_dynamic.py` removal case |

## `docs/integration.md` section order (HA integration page template, R7 §3)

1. Introduction (no heading) with manufacturer link — `docs-high-level-description`, `docs-use-cases`
2. Supported devices — `docs-supported-devices`
3. Unsupported devices — `docs-supported-devices`
4. Prerequisites (numbered) — `docs-installation-instructions`
5. Configuration — `docs-installation-instructions`, `docs-installation-parameters`
6. Configuration options — `docs-configuration-parameters`
7. Supported functionality — `docs-supported-functions`
8. Actions (and Triggers if shipped) — `docs-actions`, `docs-triggers`
9. Examples — `docs-examples`
10. Data updates — `docs-data-update`
11. Known limitations — `docs-known-limitations`
12. Troubleshooting — `docs-troubleshooting`
13. Community notes (optional)
14. Removing the integration — `docs-removal-instructions`

`manifest.json` `documentation` points at the published page; `test_docs_sections` checks the headings
exist in this order.
