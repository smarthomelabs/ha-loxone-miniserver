"""The ``weather`` platform: the Miniserver's cloud weather service (WP-B.23, ``docs/spec/entities/weather.md``).

One entity for the whole Miniserver, on the hub device, unique id
``<serial>-loxone_weather`` (``weather.md`` §1; the new id is registered in
``storage-layout.md`` §3 and pre-registered by B.5 — no ``unique_ids.py`` edit).
It is created when the **first weather table arrives** for the entry — never by the
``weatherServer`` section alone: the section proves only that a weather service is
*configured*, and the owner's Miniserver carries it with no weather subscription, so no
table ever arrives there and an entity built from the section would sit *unknown*
forever (``LC-B.23-1``, owner 2026-11-20). ``weather.md`` §1 still assumes "section
present = subscription", which that observation shows to be false; the correction is
filed as a spec-owner question, so ``docs/spec/`` is not edited here. That holds on every
setup: a registry record from an earlier setup is kept but brings no entity back, and the
first table creates the entity under that record's entity id (WP-P.25b;
:func:`async_watch_first_table`), so a Miniserver whose tables stopped keeps no entity that
is *unknown* for good. Once the entity exists it stays for the session, *unknown* after a
reconnect until the next table (library ``LC-A.5-2``: when a Miniserver pushes one on a new
connection stays open). A structure without a ``weatherServer`` section arms no watch, and
its earlier record is removed (§1: the section "is added" only when a cloud weather is
configured [D Structure File v17 p. 12], so its absence is a normal configuration). The
entity is hub-level and therefore added after the registry rows, not through ``SCHEMAS``:
the registry plans one row per control
(``platform_setup.plan_entry``), and the weather service is a Miniserver setting with no
control and no ``uuidAction`` (§1) — the same shape the delivered notifications event
uses (WP-B.16).

**The values arrive as tables, never as states** (§2): the Miniserver pushes
an identifier-7 weather table on the ``actual`` and ``forecast`` stream uuids;
the library delivers it as the contract's ``WeatherEvent`` and decodes it
(:class:`~aioloxone.controls.weather.WeatherServer.snapshot`), so this platform
decodes nothing itself. Current conditions are **the first entry of the
``actual`` table** [O — ``LIB weather``: "the first entry of the ``actual``
table is the current situation"], never "the newest of whichever table arrived
last": a forecast delivery must not overwrite the reading for right now (§2).
Each new table replaces the previous one wholesale, and a new forecast is
pushed to Home Assistant's forecast listeners through
:meth:`~homeassistant.components.weather.WeatherEntity.async_update_listeners`
so a forecast card refreshes without a poll (§2, platform contract). The entity
subscribes to the session's event stream, keeps only the two uuids the section
names (`actual_uuid`/`forecast_uuid`, resolved back through
:meth:`~aioloxone.controls.weather.WeatherServer.stream_of`), and a table on
any other uuid changes nothing (§2).

**Values are unknown until the first table and unavailable while the
connection is down** (§2, ``foundation.md`` §3) — an entity that kept showing
yesterday's temperature through a reconnect would lie about freshness. The
tables are dropped on the drop itself: ``foundation.md`` §3 says entities
"become available again as their values are re-pushed", so after a reconnect
the entity is available and unknown until a table arrives on the new
connection (when the Miniserver sends one is open: library ``LC-A.5-2``). There is
**no command** (§2): the weather service is configured in Loxone Config and the
Miniserver pushes; nothing here polls and nothing sends.

**Units are read, never assumed** (§3): each quantity's format comes from the
section's documented ``format`` keys (``temperature``, ``windSpeed``,
``precipitation``, ``barometricPressure``, ``relativeHumidity`` [D Structure
File v17 p. 12-13, ``LIB structure`` SR-3.6]) through the shared unit rules of
:mod:`~custom_components.loxone_miniserver.units` — "Units come from the
Miniserver's own format strings and the field-type list … never assumed to be
metric because the installation is European" (§3). Home Assistant converts: the
entity reports native values, so an imperial dashboard reads sensible numbers on
a European installation [O] (§3). *Every* quantity follows one rule: a format
whose unit text carries no whole token the platform can name answers *no unit*,
and the quantity is then left unpublished rather than shown with a guessed
unit — Home Assistant would assume its dashboard default for a bare number, and
a default is a claim nobody made. Temperature is no exception: only the whole
tokens of ``foundation.md`` §6 (``°C``/``C``/``℃``, ``°F``/``F``) name a
temperature unit, and a ``K`` or other unknown token never becomes °C; the bare
``°`` is the one documented deferral, resolving to the Miniserver's own
temperature unit (``foundation.md`` §6, ``msInfo.tempUnit``). The apparent
temperature and the dew point share the temperature's unit — §3 lists the three
on one row of the same unit source, and the section documents no format key of
its own for either. The per-field ``weatherFieldTypes`` entries ride in the
library's snapshot as labelling material; the id→quantity table that would let
an explicit field unit outrank the format string is specified nowhere [O capture
2026-10-18 records 22 typed fields, not their meaning], so it is filed as an
owner question (``WP-B.23`` report §5) and asked of the owner as the
field-units step of ``LC-B.23-1`` — no name here reads a field id as a
quantity.

**Precipitation is a forecast field only** (§3, E-85): the entry value is an
intensity in l/m²·h [D CW16 p. 23] and an entry covers one hour [D p. 13], so
the hourly forecast's ``native_precipitation`` is that number read as
**millimetres for the entry's hour** with ``precipitation_unit = mm``
(1 l/m² = 1 mm of depth — the unit follows from the documented quantity and the
documented hourly period, not from an assumed-metric reading of the
``precipitation`` format token). There is **no current precipitation**: the
entry value is a rate, precipitation on a weather entity is an amount of water
in mm, and Home Assistant's weather entity has no current-conditions
precipitation field at all — in the pinned 2026.11.0 precipitation is spelled
only on the forecast entries (``Forecast`` keys,
``homeassistant/components/weather/entity.py``) — so the platform publishes no
current value and no relabelled intensity (§3).

**Condition comes from the numeric weather-type id, never the localised
text** (§3): ``weatherTypeTexts`` are in the *project's* language, so matching
them breaks on any non-English Loxone project [D p. 13]. The ids decode through
the library (:meth:`~aioloxone.controls.weather.WeatherCondition.from_type_id`,
ids 8/9 and everything outside the table → unknown); :data:`CONDITIONS` is the
single integration-side table mapping a decoded condition onto Home Assistant's
condition word — its HA-wording column is [I] and ``LC-R.5a-14`` settles it.
An unknown id publishes ``None`` (``clear-night`` is never invented) while the
raw id stays the ``weather_type`` attribute, so the table can be completed from
a real capture (§3/§4). ``windDirection`` is published as the entity's bearing
in degrees — [I] that current firmware sends degrees and not a cardinal string
is ``LC-R.5a-14``'s row; a conversion would happen in one helper, not at the
call site (§3).

**Forecast: hourly only** — the documented horizon is 96 hours [D p. 13], so
``WeatherEntityFeature.FORECAST_HOURLY`` and nothing else; no hourly entry is
aggregated into a fake day/night pair (§3). Every forecast ``datetime`` is the
library's (:class:`~aioloxone.controls.weather.ForecastEntry`, whose
``weather_entry_time`` is the one open epoch flip, library ``LC-A.12-5``): this
platform never converts a timestamp, and ``last_update`` is published as the
library delivered it (§2).

Attributes are the three §4 names — ``last_update``, ``weather_type``,
``solar_radiation`` — published as the table's own numbers. The eight
``foundation.md`` §8 shared attributes are **not** emitted: this service is no
control, so ``uuid``/``device_type``/``room``/``category`` and the lock trio
have no value here; that conflicts with §4's "apply as everywhere" and is
filed as a spec-owner question (``WP-B.23`` report §5, deviation 7), with no
code change until it is answered.
``solar_radiation`` is a bare number: the weather entity has no irradiance
field, and with no field id→column table (§3) the unit the field type may
carry cannot be bound to the table's value — "[D] the field carries W/m² when
its field type says so" is exactly the question ``LC-B.23-1`` step 4 asks the
owner to record, and until then no unit is attached (§4). No follow-up sensor:
``sensor.md`` has no weather section. The legacy ``platform``/``state_uuid``
pair is not reproduced. ``PARALLEL_UPDATES`` is 0
— read-only platform (``foundation.md`` §3, owner decision O2).
"""

from typing import TYPE_CHECKING, Final

from aioloxone import SessionEvent, WeatherEvent
from aioloxone.controls.weather import ForecastEntry, WeatherCondition, WeatherServer, WeatherSnapshot
from aioloxone.protocol.tables import WeatherTableEntry
from aioloxone.structure import clean_unit, temperature_unit
from homeassistant.components.weather import (
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_SUNNY,
    Forecast,
    WeatherEntity,
    WeatherEntityFeature,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform, UnitOfPrecipitationDepth, UnitOfPressure, UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import (
    AddConfigEntryEntitiesCallback,
    EntityPlatform,
    async_get_current_platform,
    async_get_platforms,
)

from . import extension, platform_setup, unique_ids
from .const import DOMAIN
from .runtime import signal_connection
from .units import classify_format

if TYPE_CHECKING:
    from collections.abc import Mapping
    from typing import Any

    from aioloxone.structure import MsInfo

    from .registry import ControlSchema
    from .runtime import LoxoneConfigEntry

#: read-only platform: no per-entity work to serialise (``foundation.md`` §3, owner decision O2).
PARALLEL_UPDATES = 0

#: No registry row: the weather entity is not one control's, and it is added by
#: :func:`async_watch_first_table` — on the first table, or at setup when this entry already
#: has a registry record for it. The ``weatherServer`` section is no control (``weather.md`` §1).
SCHEMAS: tuple[ControlSchema, ...] = ()

#: The two documented weather stream names (``weather.md`` §2 [D Structure File
#: v17 p. 12-13]; the library's ``STREAM_NAMES``).
STREAM_ACTUAL: Final = "actual"
STREAM_FORECAST: Final = "forecast"

#: The section's ``format`` keys Home Assistant needs a unit for, as documented
#: [D Structure File v17 p. 12-13, ``LIB structure`` SR-3.6].
FORMAT_TEMPERATURE: Final = "temperature"
FORMAT_WIND_SPEED: Final = "windSpeed"
FORMAT_BAROMETRIC_PRESSURE: Final = "barometricPressure"

#: Home Assistant's forecast-type word for ``async_update_listeners``.
FORECAST_HOURLY: Final = "hourly"

#: The §4 attributes: what the weather entity cannot express and an automation
#: plausibly wants. Nothing else is added to the shared set.
ATTR_LAST_UPDATE: Final = "last_update"
ATTR_WEATHER_TYPE: Final = "weather_type"
ATTR_SOLAR_RADIATION: Final = "solar_radiation"

#: The pressure tokens the platform can name in Home Assistant's own spelling.
#: ``hPa`` is the unit the observed weather service reports [O capture
#: 2026-10-18, R4 §2.11]; any other token is *no unit*, and a bare number would
#: silently take the dashboard's default — a unit nobody read off the section.
PRESSURE_UNITS: Final[Mapping[str, str]] = {"hpa": UnitOfPressure.HPA}

#: The whole-token temperature spellings of ``foundation.md`` §6, Fahrenheit
#: decided before Celsius exactly as the library's §5.3 split does it. A bare
#: ``°`` is not a decision of its own — it means the Miniserver's own unit —
#: and the sentinel below asks ``clean_unit`` to leave it un-substituted so the
#: token test can tell it apart from a format that spells its unit.
_TEMPERATURE_FAHRENHEIT: Final = frozenset({"°f", "f"})
_TEMPERATURE_CELSIUS: Final = frozenset({"°c", "c", "℃"})
_BARE_DEGREE: Final = "°"

#: The one integration-side condition table (``weather.md`` §3): the library's
#: decoded condition → Home Assistant's condition word (this Home Assistant
#: spells conditions as the ``ATTR_CONDITION_*`` strings). The Loxone ids
#: behind it are the library's wire fact [D + O ``LC-A.12-8``]; this HA-wording column
#: is [I] — which word the owner would choose for each id is ``LC-R.5a-14``.
#: ``UNKNOWN`` is deliberately absent: an unknown id publishes no condition
#: rather than an invented one (§3). ``clear-night`` is never emitted — the
#: Miniserver says *clear*, not whether it is night.
CONDITIONS: Final[Mapping[WeatherCondition, str]] = {
    WeatherCondition.CLEAR_SKY: ATTR_CONDITION_SUNNY,
    WeatherCondition.CLEAR: ATTR_CONDITION_SUNNY,
    WeatherCondition.PARTLY_CLOUDY: ATTR_CONDITION_PARTLYCLOUDY,
    WeatherCondition.HEAVY_CLOUD_COVER: ATTR_CONDITION_CLOUDY,
    WeatherCondition.CLOUDY: ATTR_CONDITION_CLOUDY,
    WeatherCondition.FOG: ATTR_CONDITION_FOG,
    WeatherCondition.OVERCAST: ATTR_CONDITION_CLOUDY,
    WeatherCondition.LIGHT_RAIN: ATTR_CONDITION_RAINY,
    WeatherCondition.RAIN: ATTR_CONDITION_RAINY,
    WeatherCondition.DRIZZLE: ATTR_CONDITION_RAINY,
    WeatherCondition.LIGHT_SHOWER: ATTR_CONDITION_RAINY,
    WeatherCondition.HEAVY_RAIN: ATTR_CONDITION_POURING,
    WeatherCondition.HEAVY_RAIN_SHOWERS: ATTR_CONDITION_POURING,
    WeatherCondition.HEAVY_FREEZING_RAIN: ATTR_CONDITION_POURING,
    WeatherCondition.THUNDERSTORMS: ATTR_CONDITION_LIGHTNING_RAINY,
    WeatherCondition.STRONG_THUNDERSTORMS: ATTR_CONDITION_LIGHTNING_RAINY,
    WeatherCondition.SLEET: ATTR_CONDITION_SNOWY_RAINY,
    WeatherCondition.LIGHT_SLEET: ATTR_CONDITION_SNOWY_RAINY,
    WeatherCondition.SLEET_WET: ATTR_CONDITION_SNOWY_RAINY,
    WeatherCondition.HEAVY_SLEET: ATTR_CONDITION_SNOWY_RAINY,
    WeatherCondition.LIGHT_SLEET_SHOWERS: ATTR_CONDITION_SNOWY_RAINY,
    WeatherCondition.HEAVY_SLEET_SHOWERS: ATTR_CONDITION_SNOWY_RAINY,
    WeatherCondition.LIGHT_SNOW: ATTR_CONDITION_SNOWY,
    WeatherCondition.SNOW: ATTR_CONDITION_SNOWY,
    WeatherCondition.HEAVY_SNOW: ATTR_CONDITION_SNOWY,
    WeatherCondition.LIGHT_SNOW_SHOWERS: ATTR_CONDITION_SNOWY,
    WeatherCondition.HEAVY_SNOW_SHOWERS: ATTR_CONDITION_SNOWY,
}


def weather_condition(condition: WeatherCondition) -> str | None:
    """Return Home Assistant's word for a decoded condition (``weather.md`` §3).

    One table, no branches (:data:`CONDITIONS`). The library answers *unknown*
    for ids 8/9, for ids a future firmware may invent and for values it cannot
    read as an id at all; :func:`~aioloxone.controls.weather.WeatherCondition.from_type_id`
    never guesses, and neither does this lookup — an unmapped condition
    publishes ``None`` and the raw id stays the ``weather_type`` attribute (§3).
    """
    return CONDITIONS.get(condition)


def _temperature_unit(lox_format: str | None, ms_info: MsInfo) -> str | None:
    """Home Assistant's temperature unit for the section's ``temperature`` format.

    The same rule the wind and pressure formats follow (``weather.md`` §3: "Units
    come from the Miniserver's own format strings and the field-type list …
    never assumed to be metric because the installation is European"): whole
    tokens of the unit text decide (``foundation.md`` §6), an absent format or a
    token outside §6's spellings — a ``K`` included — answers *no unit*, and the
    platform then publishes no temperature rather than a number dressed in a
    fallback °C nobody read off the section. The bare ``°`` is the one documented
    deferral: it means the Miniserver's own unit (``foundation.md`` §6,
    ``msInfo.tempUnit``, unknown = °C), decided by the library's parser.
    """
    if not lox_format:
        return None
    tokens = {token.lower() for token in clean_unit(lox_format, _BARE_DEGREE).split()}
    if _TEMPERATURE_FAHRENHEIT & tokens:
        return UnitOfTemperature.FAHRENHEIT
    if _TEMPERATURE_CELSIUS & tokens:
        return UnitOfTemperature.CELSIUS
    if _BARE_DEGREE in tokens:
        return str(temperature_unit(ms_info, lox_format))  # the §6 device deferral
    return None


def _pressure_unit(lox_format: str | None, ms_info: MsInfo) -> str | None:
    """Home Assistant's pressure unit for the section's ``barometricPressure`` format.

    The shared whole-token rule of :mod:`.units` (``sensor.md`` §1: the unit is
    the first token after the number, matched case-insensitively going in);
    a format that is absent or carries a token outside :data:`PRESSURE_UNITS`
    answers *no unit*, and the platform then publishes no pressure rather than
    a bare number Home Assistant would read in the dashboard's own unit (§3).
    """
    if not lox_format:
        return None
    tokens = clean_unit(lox_format, temperature_unit(ms_info, lox_format)).split()
    return PRESSURE_UNITS.get(tokens[0].lower()) if tokens else None


class LoxoneWeather(WeatherEntity):
    """The Miniserver's weather: current conditions and the 96-hour hourly forecast.

    Subclass note: the card names ``LoxoneEntity`` as a base, but that base
    binds an entity to one control (its ``__init__`` takes the ``Control``, the
    registry plans per control, and the weather service has neither —
    ``weather.md`` §1). Every delivered hub-level entity of this integration
    (notifications sensor and event, hub diagnostics) is built the same way:
    the hub device, the entry's one connection signal, subscriptions released
    through ``async_on_remove``. This class follows that delivered shape.
    """

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_translation_key = "weather"
    _attr_supported_features = WeatherEntityFeature.FORECAST_HOURLY
    # §3 (E-85): the forecast's hourly intensity in l/m² reads as mm for the
    # entry's hour; "mm/h" is a rate, not a depth, and Home Assistant refuses it.
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS

    def __init__(
        self,
        entry: LoxoneConfigEntry,
        unique_id: str,
        weather: WeatherServer,
        initial: WeatherSnapshot | None = None,
    ) -> None:
        """Bind the entity to the hub device and the typed ``weatherServer`` section.

        ``initial`` is the table that caused this entity to be created (:func:`async_watch_first_table`):
        storing it here means the entity that appears with a table behind it shows that reading
        instead of waiting for the next one (``weather.md`` §1/§2). Every creation path passes it
        (:func:`async_watch_first_table`); without it the entity is unknown until the next table (§2).
        """
        self._entry = entry
        self._runtime = entry.runtime_data
        self._weather = weather
        self._attr_unique_id = unique_id
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, self._runtime.serial)})
        formats = weather.formats
        ms_info = self._runtime.structure.ms_info
        # Units are decided once: they come from the section's own formats, and
        # the section does not change while the entry is loaded (§3).
        self._lox_temperature_unit = _temperature_unit(formats.get(FORMAT_TEMPERATURE), ms_info)
        if self._lox_temperature_unit is not None:
            self._attr_native_temperature_unit = self._lox_temperature_unit
        self._lox_wind_unit = classify_format(formats.get(FORMAT_WIND_SPEED), ms_info).native_unit
        if self._lox_wind_unit is not None:
            self._attr_native_wind_speed_unit = self._lox_wind_unit
        self._lox_pressure_unit = _pressure_unit(formats.get(FORMAT_BAROMETRIC_PRESSURE), ms_info)
        if self._lox_pressure_unit is not None:
            self._attr_native_pressure_unit = self._lox_pressure_unit
        self._actual: WeatherSnapshot | None = None
        self._forecast: WeatherSnapshot | None = None
        if initial is not None:
            if initial.kind == STREAM_FORECAST:
                self._store_forecast(initial)
            else:
                self._store_actual(initial)

    @property
    def available(self) -> bool:
        """The entry's one connection signal (``foundation.md`` §3)."""
        return super().available and self._runtime.connected

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        """The three §4 attributes once an ``actual`` entry has arrived; nothing before."""
        actual = self._actual
        if actual is None or (first := actual.first) is None:
            return None
        return {
            ATTR_LAST_UPDATE: actual.last_update,  # set whenever ``first`` is set
            ATTR_WEATHER_TYPE: first.raw.weather_type,  # the raw id, so an automation can key on it
            ATTR_SOLAR_RADIATION: first.raw.solar_radiation,
        }

    # --------------------------------------------------------------- lifecycle

    async def async_added_to_hass(self) -> None:
        """Subscribe to the event stream; every handle is released by ``async_on_remove``.

        There is nothing to seed from the snapshot: weather values never ride
        the state tables (``weather.md`` §2), so the entity is unknown until
        the first table arrives, and unknown is the honest state.
        """
        await super().async_added_to_hass()
        self.async_on_remove(self._runtime.session.subscribe_events(self._on_event))
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_connection(self._entry.entry_id), self._on_connection)
        )

    @callback
    def _on_connection(self, connected: bool) -> None:  # noqa: FBT001 - the dispatcher's positional payload
        """Write the new availability: the entry's connection flipped (logged once by ``entry.py``).

        Losing the connection also drops both tables: ``foundation.md`` §3 makes
        entities "become available again as their values are re-pushed", so after
        a reconnect the entity is unknown until a table arrives on the new
        connection (when the Miniserver sends one is open: library ``LC-A.5-2``).
        The forecast listeners are pushed too, so a forecast card does not keep
        the pre-drop rows.
        """
        if not connected:
            had_forecast = self._forecast is not None
            self._forget_tables()
            if had_forecast:
                self._push_forecast_listeners()
        self.async_write_ha_state()

    def _forget_tables(self) -> None:
        """Drop both tables and every value they set; a new table starts from scratch.

        The identity (unique id, device, units) survives: only the readings go
        back to the never-received state (§2), and the unchanged-table early
        returns compare against *nothing*, so a table re-pushed after the
        reconnect is applied even when it repeats the pre-drop one.
        """
        self._actual = None
        self._forecast = None
        self._attr_condition = None
        self._attr_native_temperature = None
        self._attr_native_apparent_temperature = None
        self._attr_native_dew_point = None
        self._attr_humidity = None
        self._attr_native_pressure = None
        self._attr_native_wind_speed = None
        self._attr_wind_bearing = None

    @callback
    def _on_event(self, event: SessionEvent) -> None:
        """Take the two weather streams this section names; ignore everything else (§2)."""
        if not isinstance(event, WeatherEvent):
            return
        snapshot = self._weather.snapshot(
            WeatherTableEntry(uuid=event.uuid, last_update=event.last_update, forecasts=event.entries)
        )
        if snapshot.kind == STREAM_ACTUAL:
            self._apply_actual(snapshot)
        elif snapshot.kind == STREAM_FORECAST:
            self._apply_forecast(snapshot)

    @callback
    def _apply_actual(self, snapshot: WeatherSnapshot) -> None:
        """Replace the current conditions wholesale; write only when something changed (§2)."""
        if snapshot == self._actual:
            return
        self._store_actual(snapshot)
        self.async_write_ha_state()

    def _store_actual(self, snapshot: WeatherSnapshot) -> None:
        """Take one ``actual`` table's values; no state write, so it is safe before ``add`` (§2)."""
        self._actual = snapshot
        first = snapshot.first
        raw = None if first is None else first.raw
        # The temperature trio shares the temperature format's unit (§3, one row
        # of the unit table): no named unit, no value — same rule as wind below.
        self._attr_native_temperature = None if raw is None or self._lox_temperature_unit is None else raw.temperature
        self._attr_native_apparent_temperature = (
            None if raw is None or self._lox_temperature_unit is None else raw.perceived_temperature
        )
        self._attr_native_dew_point = None if raw is None or self._lox_temperature_unit is None else raw.dew_point
        self._attr_humidity = None if raw is None else float(raw.relative_humidity)
        # §3: no current precipitation — the entry value is a rate and
        # precipitation on the entity is an amount, spelled only on forecast
        # entries; the intensity belongs to those.
        self._attr_native_pressure = None if raw is None or self._lox_pressure_unit is None else raw.barometric_pressure
        self._attr_native_wind_speed = None if raw is None or self._lox_wind_unit is None else raw.wind_speed
        # [I] degrees, not a cardinal string — ``LC-R.5a-14``; a conversion
        # would happen in one helper, and the decoder already types the field.
        self._attr_wind_bearing = None if raw is None else raw.wind_direction
        self._attr_condition = None if first is None else weather_condition(first.condition)

    @callback
    def _apply_forecast(self, snapshot: WeatherSnapshot) -> None:
        """Replace the forecast wholesale and push it to the forecast listeners (§2)."""
        if snapshot == self._forecast:
            return
        self._store_forecast(snapshot)
        self.async_write_ha_state()
        self._push_forecast_listeners()

    def _store_forecast(self, snapshot: WeatherSnapshot) -> None:
        """Take one ``forecast`` table; no state write, so it is safe before ``add`` (§2)."""
        self._forecast = snapshot

    def _push_forecast_listeners(self) -> None:
        """Push the current forecast (or its absence) to the forecast listeners (§2)."""
        # §2: the forecast rides ``async_update_listeners`` so a forecast card
        # refreshes without a poll; the call is a no-op while nothing listens.
        self._entry.async_create_background_task(
            self.hass,
            self.async_update_listeners((FORECAST_HOURLY,)),
            name=f"{DOMAIN} weather forecast push {self._attr_unique_id}",
        )

    # ---------------------------------------------------------------- reading

    async def async_forecast_hourly(self) -> list[Forecast] | None:
        """Return the 96-hour hourly forecast (§3); ``None`` until the first forecast table."""
        if self._forecast is None:
            return None
        return [self._forecast_entry(entry) for entry in self._forecast.entries]

    def _forecast_entry(self, entry: ForecastEntry) -> Forecast:
        """One decoded table entry as one hourly forecast entry (``weather.md`` §2/§3)."""
        raw = entry.raw
        # The datetime is the library's, isoformat() only — this platform never
        # converts a timestamp; the open epoch question is library ``LC-A.12-5``
        # and the flip is the library's helper alone (§2).
        forecast = Forecast(
            datetime=entry.time.isoformat(),
            condition=weather_condition(entry.condition),
            humidity=float(raw.relative_humidity),
            wind_bearing=raw.wind_direction,
            # §3 (E-85): l/m²·h read as millimetres for the entry's hour.
            native_precipitation=raw.precipitation,
        )
        # Same rule as the current conditions: a quantity without a unit the
        # section names is left out rather than shown in a default unit (§3).
        if self._lox_temperature_unit is not None:
            forecast["native_temperature"] = raw.temperature
            forecast["native_apparent_temperature"] = raw.perceived_temperature
            forecast["native_dew_point"] = raw.dew_point
        if self._lox_pressure_unit is not None:
            forecast["native_pressure"] = raw.barometric_pressure
        if self._lox_wind_unit is not None:
            forecast["native_wind_speed"] = raw.wind_speed
        return forecast


def _weather_platform_live(hass: HomeAssistant, entry: LoxoneConfigEntry, platform: EntityPlatform) -> bool:
    """Whether the weather platform that armed a watch can still receive entities.

    Two signals, both required. The entry's state alone is not enough: unloading
    one platform (``async_unload_platforms``) leaves the entry ``LOADED`` while its
    platform object is already gone — an ``async_add_entities`` on that reset
    platform registers an entity into the state machine that nothing owns any more,
    and the next setup then finds the unique id taken. So the platform object of the
    setup that armed the watch must still be registered, which also keeps a watch of
    an earlier setup from adding through a platform a later setup replaced. The state
    side covers the mirror case: a table landing while the entry is unloading as a
    whole (``UNLOAD_IN_PROGRESS``) or a failed setup tears the platforms back down.
    """
    if entry.state not in (ConfigEntryState.LOADED, ConfigEntryState.SETUP_IN_PROGRESS):
        return False  # tables may still arrive while ``entry.py`` closes the session
    return platform in async_get_platforms(hass, DOMAIN)


def _forget_record(hass: HomeAssistant, entry: LoxoneConfigEntry, unique_id: str) -> None:
    """Remove the weather record of a Miniserver whose structure has no ``weatherServer`` section.

    A missing section is the one proof that no weather service is configured (§1), so the
    record of an earlier setup is an orphan. A section without tables proves nothing: the
    record stays and reserves the entity id (review P.25 blocker). A held cleanup removes nothing.
    """
    if extension.current().cleanup_held(hass, entry):  # feature: extension
        return
    entities = er.async_get(hass)
    if (entity_id := entities.async_get_entity_id(Platform.WEATHER, DOMAIN, unique_id)) is not None:
        entities.async_remove(entity_id)


def async_watch_first_table(
    hass: HomeAssistant,
    entry: LoxoneConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    platform: EntityPlatform,
) -> None:
    """Add the weather entity when the first weather table arrives for this entry (``weather.md`` §1).

    The ``weatherServer`` section only proves a weather service is *configured*. The owner's
    Miniserver carries that section with **no** weather subscription, so no weather table ever
    arrives, and an entity created from the section alone sat *unknown* forever
    (``LC-B.23-1``, owner 2026-11-20). A table on one of the two streams the section names is the
    evidence that the service delivers, so it is the only creation trigger, on every setup: no
    entity before this session's first table.

    A registry record left by an earlier setup does not bring the entity back on its own, but it
    is **kept** (review P.25 blocker): it reserves the entity id, so the entity the first table
    creates comes back under that id and its history stays joined, even if another entity asked
    for the same name in between. Only a structure without the section proves there will be no
    weather, and only then is the record removed (:func:`_forget_record`). A Miniserver that keeps
    the section and never sends a table keeps the record without an entity; Home Assistant shows
    it as no longer provided, and the user can delete it. Once the entity exists it stays for the
    session: after a reconnect it is *unknown* until the next table (§2).

    A table that arrived on this connection before the platform was set up is not lost: the
    entry keeps the latest one on the section's two streams (``LoxoneRuntime.weather_table``,
    set in ``entry.py`` and dropped with the connection) and the watch takes it as its first
    (review P.25 major 3 and its recheck). The watch ends with the entry's unload; after
    the entity exists the callback is a no-op, because the entity owns its own subscription from
    ``async_added_to_hass`` on (§2). A table
    that lands once the weather platform that armed the watch is gone is dropped, not added to a
    dead platform (:func:`_weather_platform_live`).
    """
    runtime = entry.runtime_data
    weather = WeatherServer.from_info(runtime.structure.weather_server)
    serial = runtime.serial
    if not serial:  # the id is serial-bearing (§3)
        return
    unique_id = unique_ids.new_id(serial, "-loxone_weather", unique_ids.HUB)
    if weather is None:  # no section is no subscription (§1)
        _forget_record(hass, entry, unique_id)
        return
    added = False

    @callback
    def _on_event(event: SessionEvent) -> None:
        """One table on this section's two streams adds the entity; everything else changes nothing."""
        nonlocal added
        if added or not isinstance(event, WeatherEvent):
            return
        snapshot = weather.snapshot(
            WeatherTableEntry(uuid=event.uuid, last_update=event.last_update, forecasts=event.entries)
        )
        if snapshot.kind not in (STREAM_ACTUAL, STREAM_FORECAST):
            return  # a weather table on another uuid is not this service's (§2)
        if not _weather_platform_live(hass, entry, platform):
            return  # the platform this watch belongs to is gone; the next setup arms a fresh watch
        added = True
        async_add_entities([LoxoneWeather(entry, unique_id, weather, initial=snapshot)])

    entry.async_on_unload(runtime.session.subscribe_events(_on_event))
    if (retained := runtime.weather_table) is not None:
        _on_event(retained)


async def async_setup_entry(
    hass: HomeAssistant, entry: LoxoneConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Build this platform's entities from the registry, then watch for the first weather table."""
    await platform_setup.async_setup_platform(hass, entry, async_add_entities, Platform.WEATHER)
    async_watch_first_table(hass, entry, async_add_entities, async_get_current_platform())
