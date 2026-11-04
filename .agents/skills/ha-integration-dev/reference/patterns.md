# Code patterns for `custom_components/loxone_miniserver`

Illustrative shapes. Names follow the planned layout; adjust to the code as it exists, and keep the
rules. Verify any HA API against the pinned HA version (`uv run python -c "import homeassistant.const as c; print(c.__version__)"`).

## Typed runtime data (`__init__.py`, `types.py` or `const.py`)

```python
@dataclass(slots=True)
class LoxoneRuntime:
    session: MiniserverSession  # aioloxone.contract - the only session type; no MiniserverClient/Miniserver export exists
    structure: Structure
    connection: LoxoneConnectionState  # coordinator.py: availability only

type LoxoneConfigEntry = ConfigEntry[LoxoneRuntime]


async def async_setup_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    await async_adopt_legacy_install(hass, entry)  # takeover/adopt.py, before platforms
    aiohttp_session = async_get_clientsession(hass, verify_ssl=entry.data[CONF_VERIFY_SSL])
    # Construction is the library's to name (contract "Lifecycle": defined by A.6; the exact
    # constructor is a pending gate - finding K-6). Do not invent one; use what contract names.
    session = build_miniserver_session(aiohttp_session, host=..., username=..., password=...)
    try:
        await session.connect()
    except aioloxone.LoxoneAuthError as err:
        raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="invalid_auth") from err
    except aioloxone.LoxoneConnectionError as err:
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="cannot_connect") from err
    entry.runtime_data = LoxoneRuntime(session=session, structure=session.structure, connection=...)
    async_register_hub_device(hass, entry)  # hub device before platforms (foundation.md §1.2)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Two-phase bootstrap (foundation.md §3, depends on CG-F12-1):
    #   await session.start_updates()   # AFTER platforms attached - connect() already enabled the
    #                                   # status update, so late subscribers would miss the tables.
    # Until CG-F12-1 is applied to contract.md and implemented on library main, entities seed
    # themselves on attach from session.snapshot() instead.


async def async_unload_entry(hass: HomeAssistant, entry: LoxoneConfigEntry) -> None:
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)  # verify name on pinned HA
    await entry.runtime_data.session.close()
```

No logging before `raise ConfigEntryNotReady`: HA logs retries itself (pylint `log-and-raise`).

## Declarative descriptions (`registry.py`)

```python
@dataclass(frozen=True, kw_only=True)
class LoxoneSensorDescription(SensorEntityDescription):
    state_key: str
    value_fn: Callable[[aioloxone.Control], StateType]
    available_fn: Callable[[aioloxone.Control], bool] = lambda _: True
    supported_fn: Callable[[aioloxone.Control], bool] = lambda _: True

CONTROL_SCHEMAS: Final[dict[str, list[PlatformDescription]]] = {
    "Meter": [
        PlatformDescription(Platform.SENSOR, LoxoneSensorDescription(
            key="actual", state_key="actual", device_class=SensorDeviceClass.POWER,
            state_class=SensorStateClass.MEASUREMENT, value_fn=...)),
        ...
    ],
}
```

- One row per control type (with `details` predicates where the type is ambiguous). The supported-controls
  documentation is generated from this table, so keep it the single source.
- Semantics that are inferred, not observed, call a named helper (e.g. `alarm_arm_value`) that has a
  `LIVE-CHECKS.md` entry. Never inline the guess in a lambda.

## Generic entity (`entity.py`)

```python
class LoxoneEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        for state_uuid in self._state_uuids:
            self.async_on_remove(self._client.subscribe(state_uuid, self._on_state))
        self.async_on_remove(self._runtime.connection.subscribe(self._on_connection))

    @callback
    def _on_state(self, value: StateValue) -> None:  # contract subscribe(uuid, cb): the uuid is bound
        before = self._snapshot()                     # by the subscription; the callback gets ONE
        self._apply(value)                            # StateValue (value.value + aware-UTC value.ts)
        if self._snapshot() != before:
            self.async_write_ha_state()

    @property
    def available(self) -> bool:
        return super().available and self._runtime.connection.is_connected and self._control_present
```

Every subscription goes through `async_on_remove`, so removal is symmetric by construction. If you
add teardown to `async_will_remove_from_hass`, add the matching setup to `async_added_to_hass`.

## Command decorator

```python
def loxone_command[**P, R](func: Callable[P, Awaitable[R]]) -> Callable[P, Coroutine[Any, Any, R]]:
    @wraps(func)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return await func(*args, **kwargs)
        except aioloxone.LoxoneLockedError as err:  # most specific first: locked derives from CommandError
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="control_locked",
                                         translation_placeholders={"name": self.name}) from err
        except aioloxone.LoxoneCommandError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="command_failed",
                                     translation_placeholders={"error": str(err)}) from err
        except aioloxone.LoxoneConnectionError as err:  # includes LoxoneTimeoutError
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected") from err
    return wrapper
```

The hierarchy (library `errors.py`, finding K-45): `LoxoneCommandError` covers an `LL` code other than
200 (`LoxoneCommandRejected`, `LoxoneSecuredCodeError`, `LoxoneLockedError` derive from it); **a timeout
or a lost socket is a `LoxoneConnectionError`** (`LoxoneTimeoutError` derives from it, never from
`LoxoneCommandError`). A locked control (`jLocked`) raises `LoxoneLockedError`, which `contract.md`
maps to `ServiceValidationError` — hence the locked → command → connection order above. Never `async_create_background_task` a command from an entity method: a sync service handler
runs in the executor thread, and the error would never reach the caller.

## Config flow error mapping

```python
try:
    info = await validate_input(self.hass, user_input)
except aioloxone.LoxoneConnectionError:
    errors["base"] = "cannot_connect"
except aioloxone.LoxoneAuthError:
    errors["base"] = "invalid_auth"
except Exception:
    _LOGGER.exception("Unexpected error validating Miniserver")
    errors["base"] = "unknown"
else:
    await self.async_set_unique_id(info.serial)
    self._abort_if_unique_id_configured()
    return self.async_create_entry(title=info.name, data=user_input)
return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)
```

Note the `getkey2` pitfall [O]: an unknown or mis-cased username does not fail at the challenge; it
shows up later as `invalid_auth`. The library exposes the discriminator; the flow only maps errors.

## Services (`services.py`)

```python
class LoxoneService(StrEnum):
    SEND_COMMAND = "send_command"

@callback
def async_setup_services(hass: HomeAssistant) -> None:
    service.async_register_admin_service(hass, DOMAIN, LoxoneService.SEND_COMMAND,
                                         _async_send_command, schema=SEND_COMMAND_SCHEMA)

async def _async_send_command(call: ServiceCall) -> None:
    entry: LoxoneConfigEntry = service.async_get_config_entry(call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID])
    ...
```

Verify the exact helper names (`async_get_config_entry`, `async_register_platform_entity_service`)
against the pinned HA before use.

## Devices

```python
DeviceInfo(
    identifiers={(DOMAIN, control.uuid_action)},
    name=control.name,
    manufacturer="Loxone",
    model=control.type,
    suggested_area=control.room_name,
    via_device_id=dr.async_get_device_id_by_identifier(hass, (DOMAIN, serial), config_entry_id=entry.entry_id),
)
```

Unique ids are `uuidAction` and the formats in the `takeover-migration` skill's
`reference/unique-id-map.md`. Do not invent a new format for an existing entity kind.

## Diagnostics

```python
async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: LoxoneConfigEntry) -> dict[str, Any]:
    # Library-side redacted pieces only: session.stats (SessionStats docstring in contract.py:
    # public session counters, safe for diagnostics)
    # and the library's redacted structure summary. There is NO client.diagnostics() and no top-level
    # aioloxone.Miniserver - do not call or import them (finding K-45).
    summary = redacted_structure_summary(entry.runtime_data.session)  # library-side, SR-7.x rules
    return async_redact_data({"entry": entry.as_dict(), "summary": summary})
```

Redaction happens twice on purpose, but the **name list is never ours** (finding K-20): the credential
table is SR-7.1 in the library's structure spec — `lastcode`, `lasttag`, `events`, `lastid`,
`nfcLearnResult` today — and it grows data-side without code. The shared redaction helper is gate
CG-F12-9 (`aioloxone.redaction`); until it is on library `main`, wrap the library's redacted output in
`async_redact_data` and keep a test asserting every SR-7.1 name is absent. The hand-maintained
`TO_REDACT` set is exactly how `lastid` and `nfcLearnResult` went missing.
