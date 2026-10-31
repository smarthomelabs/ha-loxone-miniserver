# Silver (10 rules)

Conventions as in [bronze.md](bronze.md).

| Rule | Requirement | How this project meets it | Check |
|---|---|---|---|
| `action-exceptions` | `ServiceValidationError` for bad input; translated `HomeAssistantError` for device/connection failures; nothing swallowed | Entity commands await the library call (which awaits the `LL` reply) inside the `loxone_command` decorator; locked (`jLocked`) and read-only (`restrictions`) controls raise before sending; no fire-and-forget task, no bus fallback | `tests/test_entity_commands.py`: FakeMiniserver answers an error code / drops the socket, `hass.services.async_call(..., blocking=True)` raises `HomeAssistantError` with the translation key; QS `test_exceptions_translated` |
| `config-entry-unloading` | `async_unload_entry` releases everything | `async_unload_platforms_or_raise`, then `client.close()`; background tasks owned by the entry | `tests/test_init.py` unload test asserts the FakeMiniserver saw the socket close and no task is pending |
| `docs-configuration-parameters` | Every option documented | "Configuration options" section lists every options-flow field | QS `test_docs_options_complete` (keys of `options.step.init.data` appear in the section) |
| `docs-installation-parameters` | Every setup field documented | "Configuration" section lists every user-step field with its `data_description` meaning | QS `test_docs_setup_fields_complete` |
| `entity-unavailable` | Entities go unavailable when the device is unreachable | `available = super().available and connection.is_connected and control_present` | `tests/test_availability.py`: FakeMiniserver drops, entities `unavailable`, reconnect restores the true state (never a wrong intermediate state, upstream #475) |
| `integration-owner` | `codeowners` set | `"codeowners": ["@<owner>"]` in `manifest.json` | QS `test_manifest_fields`; hassfest |
| `log-when-unavailable` | Log once at INFO on loss and once on recovery | `coordinator.py` connection-state object logs on transitions only | `tests/test_availability.py` asserts exactly one INFO record per transition with `caplog` |
| `parallel-updates` | `PARALLEL_UPDATES` in every platform module | read-only platforms `0`; command platforms `0` when the library serialises commands, else `1` (decide once, document in `const.py`) | QS `test_parallel_updates_every_platform` |
| `reauthentication-flow` | `reauth` / `reauth_confirm` with `_get_reauth_entry()`; `_abort_if_unique_id_mismatch`; reload | password-only form; `async_update_reload_and_abort`; no update listener | `tests/test_config_flow.py` reauth success, `invalid_auth` recovery, wrong-Miniserver abort `unique_id_mismatch` |
| `test-coverage` | **Above 95 % in every module** (a rounded 95 % can be 94.7 %) | Fake Miniserver tests reach reconnect, close-code and token paths | CI `coverage-gate` step (reads `coverage.json`); report exact covered/total per failing module |
