# Exemplar integrations: what to copy

All in `home-assistant/core` branch `dev`, `homeassistant/components/<x>/`, tests in
`tests/components/<x>/`. Read them on GitHub; do not vendor their code without the Apache-2.0
attribution in `NOTICE`.

| Integration | Tier / IoT class | Copy this |
|---|---|---|
| `bosch_alarm` | Platinum, local_push hub | Smallest clean Platinum hub: typed entry in `types.py`; setup maps library errors to `ConfigEntryAuthFailed` / `ConfigEntryNotReady` with translation keys; `async_unload_platforms_or_raise`; sub-devices via `via_device_id` from `dr.async_get_device_id_by_identifier`; observers attached/detached in the lifecycle; `services.py` in `async_setup`; per-platform `snapshot_platform` tests; `conftest.py` with a typed client mock and `call_observable` push helper |
| `unifiprotect` | Platinum, local_push websocket hub | Entity descriptions with value and setter accessors (`ProtectEntityDescription`); `data.py` owning websocket state and per-device dispatch; changed-only state writes; loss/recovery logged once; `migrate.py`; `repairs.py`; diagnostics through a library anonymiser; `async_remove_config_entry_device` with `dr.AnyDeviceEntry` |
| `shelly` | Platinum, local_push | Description tables keyed by component with `removal_condition`; the `rpc_call` decorator mapping library errors to translated `HomeAssistantError`; firmware repair issue; event entities and logbook |
| `esphome` | Platinum, local_push, dhcp + zeroconf | Reconnect logic owned by the library (`ReconnectLogic`); entities rebuilt from a device-reported list (our structure file); dynamic add/remove on reconnect; encryption-key reauth |
| `knx` | Platinum, building-automation hub | Closest domain; `trigger.py` + `triggers.yaml`; honest, justified exemptions in `quality_scale.yaml`; project-file import (compare LoxAPP3) |
| `zwave_js`, `matter` | no tier, websocket hubs | Declarative discovery schemas (`discovery.py`, `MatterDiscoverySchema`) mapping protocol primitives to platform + entity class: the model for `registry.py`; fixture-per-device test suites |
| `hue` (v2) | no tier, SSE push | Per-resource `subscribe(cb, id, events)`; availability separate from connectivity; deletes remove entity and device |
| `home_connect` | Platinum, cloud_push | Background event-listener task with reconnect; extensive exception translations |
| `homematicip_local` (custom, HACS) with `aiohomematic` | custom | Separate library repo with its own docs site and issue tracker; thin integration; fast release cadence |

Pattern summary: the library owns transport, reconnection and models; declarative descriptions and
discovery tables; per-object subscriptions with changed-only writes; one connection-state source drives
availability; translated exceptions from one decorator; fixture dumps of real systems feed snapshot
tests; every exemption is explicit and justified.

Not for development: `homeassistant-ai/skills` (automation/dashboard advice) and small community HA
"dev skills"; they conflict with this project's test policy.
