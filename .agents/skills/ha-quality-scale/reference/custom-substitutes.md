# Custom substitutes for core-only checks

Hassfest does not validate `quality_scale.yaml` or its rules for custom integrations, and the core pylint
plugin does not run outside core (R7 §1). `tests/test_quality_scale.py` re-implements them. Keep it
pure-file/AST based (no `hass` fixture needed) so it runs in the fast `prek` subset.

Inputs it reads: `custom_components/loxone_miniserver/**`, `tests/fixtures/quality_scale/tiers.json`
(vendored copy of the 54 rule ids per tier; refresh when HA adds a rule), `docs/integration.md`,
an MDI icon-name list vendored under `tests/fixtures/quality_scale/mdi_icons.txt`.

| Core check | Test in `tests/test_quality_scale.py` |
|---|---|
| hassfest: all rules listed, valid statuses, `exempt` has a comment, target tier complete | `test_quality_scale_yaml_lists_all_rules`, `test_exempt_rules_have_comment`, `test_target_tier_rules_done_or_exempt` (target = `platinum`) |
| hassfest `config-flow`, `discovery`, `reconfiguration-flow`, `unique-config-entry` | `test_manifest_config_flow_and_dhcp` (`config_flow: true`, `dhcp` key); `test_config_flow_steps_exist` (AST: `async_step_user`, `async_step_dhcp`, `async_step_reauth`, `async_step_reconfigure`, `async_set_unique_id` followed by `_abort_if_unique_id_configured`) |
| hassfest `runtime-data` + typed entry | `test_runtime_data_assigned_and_typed` (AST: `async_setup_entry` assigns `entry.runtime_data`); `test_entry_points_annotated` (every entry function, platform `async_setup_entry`, diagnostics and options flow annotate `LoxoneConfigEntry`) |
| hassfest `strict-typing` (`py.typed` of requirements) | `test_py_typed_in_aioloxone` (`importlib.resources.files("aioloxone") / "py.typed"` exists); CI job `mypy --strict` |
| hassfest `test-before-setup` | `test_test_before_setup_raises` (AST: setup raises a `ConfigEntry*` exception on library errors); behaviour tests in `tests/test_init.py` |
| pylint `missing-parallel-updates` | `test_parallel_updates_every_platform` (every module named after a `Platform` defines `PARALLEL_UPDATES`) |
| pylint `exception-not-translated`, `...-translation-key-missing`, `...-placeholder-mismatch` | `test_exceptions_translated` (every raise of `HomeAssistantError`, `ServiceValidationError`, `ConfigEntry*` has `translation_domain` + `translation_key`, no positional message); `test_translation_keys_exist_with_placeholders` (key in `strings.json` and `translations/en.json`, placeholders match) |
| pylint `mdi-icon-not-found`; hassfest icons | `test_no_attr_icon_and_mdi_icons_exist` (no `_attr_icon` / `icon=` in Python; every `mdi:` in `icons.json` is in the vendored list) |
| pylint `log-and-raise` | `test_no_log_and_raise` (AST: no `_LOGGER.*` call immediately before a `raise` in the same block) |
| pylint `use-runtime-data` | `test_no_hass_data_domain` (no `hass.data[DOMAIN]` / `hass.data.setdefault(DOMAIN`) |
| pylint `missing-has-entity-name` | `test_has_entity_name_on_base_entity` |
| pylint `missing-entity-unique-id` | `test_unique_id_set` (every entity class reaches `_attr_unique_id` via the base) |
| pylint `config-flow-field-not-translated` | `test_config_flow_fields_translated` (every schema key of every step has `data` and `data_description` in `strings.json`) |
| pylint `tests-config-flow-unique-id`, `...-error-recovery` | review `tests/test_config_flow.py` (judgment; not automated) |
| Codecov 100 % on `config_flow.py`, `diagnostics.py`; > 95 % per module | CI step `coverage-gate` after `pytest --cov-report=json:coverage.json`: fail if any module ≤ 95.0 % or either file < 100 % |
| `action-setup` (review) | `test_services_registered_in_async_setup` (AST: `async_setup_services` called from `async_setup`, never from `async_setup_entry`/`async_unload_entry`) |
| `dependency-transparency` (hassfest `==` in core) | `test_dependency_pinned_exactly` (every `requirements` entry uses `==`) |
| `integration-owner` | `test_manifest_fields` (`codeowners` non-empty, `categories`, `integration_type: hub`, `iot_class: local_push`, `loggers` include `aioloxone`) |
| `inject-websession` (review) | `test_session_injected` (AST: no `aiohttp.ClientSession(` in the integration) |
| `docs-*` (review) | `test_docs_sections` (headings in template order, see [gold.md](gold.md)); `test_docs_actions_complete`; `test_docs_options_complete`; `test_docs_setup_fields_complete`; `test_docs_supported_functions_generated` |
| `brands` (review) | `test_brand_icon` (PNG IHDR width/height 256; `icon@2x.png` 512 if present; no symlinks in `brand/`) |
| hassfest manifest / translations / services, HACS validation | keep CI jobs `hassfest` (`home-assistant/actions/hassfest`) and `hacs` (`hacs/action`) |

Optional before a core submission (not per push): a CI job that copies the integration into a core
checkout under `homeassistant/components/loxone_miniserver/` and runs
`python -m script.hassfest --integration-path homeassistant/components/loxone_miniserver` plus pylint
with the core plugin.

## Coverage gate

```bash
uv run pytest --cov=custom_components/loxone_miniserver --cov-report=json:coverage.json -q
```

Then the `coverage-gate` CI step: for each file in `coverage.json`, `percent_covered` must be > 95.0;
`config_flow.py` and `diagnostics.py` must be 100.0. Report failures as `path covered/total (pct) missing: lines`.
