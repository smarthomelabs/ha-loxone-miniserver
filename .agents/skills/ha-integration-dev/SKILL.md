---
name: ha-integration-dev
description: "How the Loxone Miniserver custom integration (custom_components/loxone_miniserver) is built: thin wrapper over aioloxone, typed runtime_data, declarative entity descriptions, has_entity_name with translation keys, symmetric entity lifecycle, translated exceptions, config/reauth/reconfigure/options flows, services, devices in the 2026 registry model, diagnostics and repairs. Use whenever you write, change or review code under custom_components/loxone_miniserver/ or its tests."
license: Apache-2.0
metadata:
  version: "1"
  owner: ha-loxone-miniserver maintainers
  upstream: "home-assistant/core@e352a161d42f8c5eaddba73610763d049fe2e6fb .claude/skills/ha-integration-knowledge (Apache-2.0)"
---

# Building the Loxone Miniserver integration

## File locations

- Integration: `custom_components/loxone_miniserver/` (domain `loxone_miniserver`; the legacy domain `LEGACY_DOMAIN = "loxone"` lives in `takeover/legacy.py`) is **generated** since WP-P.19: edit the core-bound source in `integration/loxone_miniserver/` or the custom-only source in `custom/overlay/` (`takeover/`, `translations/`, `brand/`, custom manifest keys), then run `uv run --frozen python scripts/build_custom.py`. A core-bound file never imports `takeover`/`compat` (`tests/test_core_boundary.py`); the layout is in `docs/development.md`.
- Tests: `tests/` (see the `ha-testing` skill). Quality-scale proof: `tests/test_quality_scale.py` (see `ha-quality-scale`).
- Protocol code lives in the `aioloxone` library, never here.

| Module | Holds |
|---|---|
| `__init__.py` | `async_setup` (registers services), `async_setup_entry` / `async_unload_entry` / `async_migrate_entry`; return `None`, raise to fail |
| `config_flow.py` | user menu, `dhcp` + `discovery_confirm`, `reauth`/`reauth_confirm`, `reconfigure`, `OptionsFlowWithReload`, `takeover_select`/`takeover_confirm`, `integration_discovery` |
| `coordinator.py` | connection and availability state only; no data fan-out |
| `entity.py` | the one generic `LoxoneEntity` |
| `registry.py` | declarative `ControlType -> [EntityDescription]` table (Z-Wave JS / Matter discovery-schema pattern) |
| `services.py`, `diagnostics.py`, `repairs.py` | actions, redacted diagnostics, actionable issues |
| `takeover/` | legacy `loxone` takeover (see `takeover-migration`) |
| `strings.json`, `translations/en.json`, `icons.json`, `services.yaml`, `quality_scale.yaml`, `brand/`, `manifest.json` | metadata |

## Hard rules

1. **Thin wrapper.** Parsing, framing, auth, command grammar and state machines belong in `aioloxone`. Do not work around a library bug here; fix the library and bump the exact pin `aioloxone==x.y.z` in `manifest.json` in its own PR. If unsure whether code is protocol logic, ask.
2. **Typed entry.** `type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]`; `entry.runtime_data` only, never `hass.data[DOMAIN]`, never ad-hoc attributes on `ConfigEntry`. Annotate every entry point, platform `async_setup_entry`, diagnostics and the options flow with `LoxoneConfigEntry`.
3. **Names and icons.** `_attr_has_entity_name = True`. The main entity of a control has `name=None` (takes the device name); every other entity uses `translation_key` with text under `entity.<platform>.<key>.name` in `strings.json`. Never hard-code English, never set `entity_id`, never set `_attr_icon` (use `icons.json`). Names a user typed in Loxone Config are data, not translations.
4. **Lifecycle symmetry.** What `async_added_to_hass` subscribes, `async_on_remove` or `async_will_remove_from_hass` releases, and vice versa. Subscribe per state UUID through `aioloxone` `subscribe(uuid, cb) -> unsubscribe`; no coordinator fan-out of all values to all entities.
5. **State is unknown until the Miniserver confirms it.** No optimistic state after a command, no "on" flash during a restart. A `Code 200` reply proves nothing; the entity changes only when the state arrives on the event stream.
6. **Commands fail loudly.** Await the library's command call (it awaits the `LL` reply); map `LoxoneCommandError`/`LoxoneConnectionError` to a translated `HomeAssistantError` through one decorator. No fire-and-forget tasks, no bus fallback when disconnected.
7. **Respect Loxone restrictions.** `restrictions` bit 1/5 (read-only) means no command entities; `jLocked.locked > 0` means commands raise a translated error naming the lock reason.
8. **Secrets stay out.** Tokens, hashes, visualisation passwords and the **five** NFC credential states (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult` — the library's SR-7.1 table, not a hand list) never reach state attributes, the event bus, logs or diagnostics.

## Entities

- Frozen, `kw_only=True` `EntityDescription` subclasses carry `state_key`, `value_fn`, `available_fn`, `supported_fn`. New control types are rows in `registry.py`, not subclasses.
- Use `_attr_*` for values that never change; class attributes only when shared by every instance.
- Override `available` as `return super().available and <own condition>`; availability = connection up AND control present in the structure.
- Write state only when it changed (compare before/after, then `async_write_ha_state()`), because energy meters push often.
- Callbacks run in the event loop: mark them `@callback`, never block.
- Do not redeclare what the base class (`SensorEntity`, `ClimateEntity` ...) already provides.
- Climate uses `native_*` temperature properties; lights use kelvin and explicit `supported_color_modes`.
- Push buttons, doorbells, NFC access: `event` entities with standard event types. Never write device triggers.
- Unsupported control types become disabled diagnostic entities plus a repair; unknown types log once at DEBUG.

## Config flow

- `step_id` on every `async_show_form` / result; `data_description` for every field in `strings.json`; selectors.
- Unique id = Miniserver serial: `await self.async_set_unique_id(serial)` then `self._abort_if_unique_id_configured()`; abort when no serial can be read.
- Map known failures to `cannot_connect` / `invalid_auth` without logging; catch unexpected ones, `_LOGGER.exception(...)`, map to `unknown`.
- Reauth: `reauth_confirm` asks for the password only, uses `self._get_reauth_entry()`, `_abort_if_unique_id_mismatch()`, ends with `async_update_reload_and_abort`.
- Reconfigure: `_get_reconfigure_entry()` + `_abort_if_unique_id_mismatch()` (host, port, TLS). The **one** exception is the takeover path: `storage-layout.md` §4 owns the list of serial-bearing ids and the decision — replace the entry, never re-key an id — and this skill adds no rule of its own; do not abort that path.
- Options: `OptionsFlowWithReload`; never an update listener (breaks in 2026.12). Keep options few; prefer entities. Never a polling interval option, never a user-chosen entry title.
- DHCP: matcher `504F94*` (plus `EEE000*` [I]); probe `/jdev/cfg/apiKey` through the library, abort `not_loxone_miniserver` on failure, `_abort_if_unique_id_configured(updates={CONF_HOST: ip})`.
- Do not duplicate central abort reasons (`already_configured`, `reauth_successful`, ...) in `strings.json`.

## Actions (services)

- Register in `async_setup` via `services.py` (`async_setup_services(hass)`), never removed on unload. Entity services via `service.async_register_platform_entity_service`.
- Inside the handler resolve and validate the target entry (`service.async_get_config_entry` or equivalent) and raise translated `ServiceValidationError` when it is not loaded.
- Names and fields as `LoxoneService` / `LoxoneServiceArgument` `StrEnum`s; each action has `services.yaml` fields and an icon in `icons.json`.
- Raw command / secured command actions are sensitive: `async_register_admin_service`.

## Devices, diagnostics, repairs

- 2026 registry model: one config entry per device. Look up with `dr.async_get_device_by_identifier((DOMAIN, id), entry.entry_id)`; parent ids with `dr.async_get_device_id_by_identifier(...)` into `via_device_id`. Never `async_get_device()`, `via_device`, `DeviceEntry.config_entries`, `merge_*`.
- `DeviceInfo` is a dataclass (2026.11): attribute access, `as_dict()` for storage. Hub device: identifiers `(DOMAIN, serial)`, **no MAC or IP connection** (owner decision Q2, `docs/spec/entities/foundation.md` §1.2 — a LAN client behind a router can only ever see the router's MAC, and a wrong connection merges unrelated devices), model, `model_id`, sw/hw version, `serial_number`, `configuration_url` from `entry.data`. Controls: identifiers `(DOMAIN, uuidAction)`, `suggested_area` from the Loxone room.
- `ChildDeviceInfo` only for real sub-units, and only created after a takeover move (devices with children cannot be moved).
- Diagnostics: entry and device level, `async_redact_data` over **the library's own redacted output** — never a hand-built name list (finding K-20). The library's credential table (SR-7.1 in its `docs/spec/structure.md`) carries **five** NFC states (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult`) and grows data-side without code changes; the shared redaction helper is gate CG-F12-9 (`aioloxone.redaction`) — until it is on library `main`, pass the library's already-redacted summary through `async_redact_data` and keep a test asserting every SR-7.1 name is absent. Still redact: credentials, token, user names, cloud/remote URLs, serial. Snapshot-tested.
- Repairs only for problems the user can fix; pass `config_entry_id=`; text says what, why, numbered steps, expected result.

## Async, logging, typing

- No blocking I/O in the loop; SSL context from `homeassistant.util.ssl` (`get_default_context()` / `client_context_no_verify()`), passed to the library. Background work via `entry.async_create_background_task`.
- `_LOGGER = logging.getLogger(__name__)`; no f-strings in log calls, no log-and-raise, connection loss and recovery logged once each at INFO.
- Small `try` blocks; no bare `except`. Ruff target `py314`: `except A, B:` (PEP 758) is valid here; do not flag or rewrite it.
- `uv run mypy` (strict) and `uv run ruff check --fix .` / `uv run ruff format .` before you finish.

## Deeper material

- [reference/patterns.md](reference/patterns.md): code shapes for runtime data, descriptions, the generic entity, the command decorator, flows, services.
- [reference/deprecations.md](reference/deprecations.md): the HA deprecation calendar this code must meet.
- [reference/exemplars.md](reference/exemplars.md): which core integrations to copy for what.
- Current HA developer docs: Context7 library `home-assistant/developers.home-assistant`; rule pages `https://contributors.home-assistant.io/core/quality-scale/<rule-id>/`. Check Platinum/Gold integrations first when looking for examples.

---
Adapted from Home Assistant core `.claude/skills/ha-integration-knowledge` (commit e352a161), Apache License 2.0; changes: paths, custom-integration substitutes, Loxone rules.
