# weather (WP-B.23)

One entity for the whole Miniserver: the cloud weather service the owner
configured in Loxone Config. The previously installed integration **discarded**
the weather table, so there is no legacy behaviour to port and no parity record
— everything below is new. Sources: Structure File v17 `weatherServer` p. 12–13;
Communicating with the Miniserver v16 p. 22–23 (weather event table and entry
layout). Library side: aioloxone `docs/spec/controls/weather.md` (`LIB
weather`: `WeatherServer` — with `actual_uuid`, `forecast_uuid` and
`state_name(uuid)` for the two stream markers — `WeatherField`,
`WeatherCondition`, `WeatherSnapshot`, `ForecastEntry`,
`decode_weather_table`) and
`docs/contract.md` (`WeatherEvent(uuid, last_update, entries)`), read at library
`main`. Shared rules: `foundation.md`.

## 1. Entity inventory

| Source | Entity | Unique id | Device | Name | Default |
|---|---|---|---|---|---|
| `weatherServer` section present | one weather entity | `<serial>-loxone_weather` (new id, `storage-layout.md` §3) | the Miniserver hub | `translation_key: weather` | enabled |

One entity per Miniserver, on the hub device — the weather service is a
Miniserver setting, not a control, so it has no `uuidAction`. No entity at all
when the `weatherServer` section is absent (no weather subscription configured)
[D] p. 12: the section "is added" only if a cloud weather is configured; a
missing section is a normal configuration, not an error [D] (`LIB weather`).

The hub device already carries the connection diagnostics, so this entity is
**not** the hub's main entity and carries its own name: a `translation_key`
(`weather`), not a hard-coded "Weather", and no `_attr_icon` (`foundation.md`
§2). An unnamed entity on a device that has siblings gets a nameless card.

## 2. Where the numbers come from

Two documented states mark the weather data [D] p. 13:

* `actual` — "the current weather data for the moment"
* `forecast` — "the weather data for the future (for the next 96 hours)"

Those two states are markers; the **values arrive in a separate table** (the
weather state-event table, identifier 7) [D] CW16 p. 22–23, delivered as the
contract's `WeatherEvent(uuid, last_update, entries)` and decoded by the
library's `decode_weather_table` [contract]:

* the table carries its own uuid, a `last_update`, and an entry count followed
  by that many entries;
* each entry carries `timestamp`, `weatherType`, `windDirection`,
  `solarRadiation`, `relativeHumidity` (integers) and `temperature`,
  `perceivedTemperature`, `dewPoint`, `precipitation`, `windSpeed`,
  `barometricPressure` (64-bit floats) [D] CW16 p. 23 (`LIB weather`).

Rules that follow from that layout:

* **Current conditions are the first entry of the `actual` table** [O] (`LIB
  weather`: "the first entry of the `actual` table is the current situation").
  Not "the newest entry of whichever table arrived last": a forecast delivery
  must not overwrite the reading for right now, and the two stream uuids are
  distinguished by `WeatherServer.state_name(uuid)`, which inverts the
  section's name→uuid map (`None` for an unknown uuid), with `actual_uuid` and
  `forecast_uuid` naming the two the entity subscribes to [D]
  (`LIB weather` §Section decoding). There is no stream-name constant to
  import: the names are the section's keys and `state_name` is the one accessor.
* **`last_update` is used as given.** The library's `WeatherEvent.last_update`
  is already the converted table timestamp [contract]; the entity publishes it.
  Converting a value that arrived converted is what makes a card say "updated in
  2009" — the bug the epoch note below warns about, and it is a *double*
  conversion here.
* **The per-entry epoch is the library's open question, not this file's.**
  Entry `timestamp` values ride on one named library helper whose base (Unix vs
  Loxone-2009 seconds) is unverified [I] → library `LC-A.12-5` (with
  `LC-A.3-3`); the raw value stays available next to the converted one, so the
  flip is that helper plus nothing. `foundation.md` §6 keeps the general rule
  that the two epoch families are not interchangeable; this platform never
  converts an entry timestamp itself.
* A new table replaces the previous one wholesale; the forecast is pushed to
  Home Assistant's forecast listeners (`async_update_listeners`) rather than
  only updating the entity state, so a forecast card refreshes without a
  poll [platform contract].
* Values are `None` (unknown) until the first table arrives; the entity is
  unavailable while the connection is down (`foundation.md` §3). A weather
  entity that keeps showing yesterday's 24 °C during a reconnect is wrong.
* There is **no command**: the weather service is configured in Loxone Config.
  No "update" action, no polling — the Miniserver pushes.

## 3. Units, forecast, condition

| Field | Source of the unit |
|---|---|
| temperature, apparent temperature (`perceivedTemperature`), dew point | the service's `format` list and `weatherFieldTypes`, where an explicit field `unit` outranks its format string [D] p. 13 (`LIB structure` SR-3.6) |
| wind speed, wind direction | same |
| precipitation (`precipitation`, an intensity in l/m²·h) | same, see the precipitation rule below |
| pressure (`barometricPressure`) | same |
| humidity | percent |
| solar radiation | same; not expressible on a weather entity (§4) |

* Units come from the Miniserver's own `format` strings and the field-type list,
  parsed by the shared unit rules of `foundation.md` §6 and the library's
  unit-category table (`LIB structure` §5.4, which `sensor.md` §1.1 normalises
  into Home Assistant units) — never assumed to be metric because the
  installation is European [O].
* The entity reports **native** values with explicit native units and lets Home
  Assistant convert; that is the platform contract and the only way an owner
  with an imperial dashboard gets sensible numbers.
* **Forecast: hourly only.** The documented horizon is 96 h [D] p. 13, so
  `WeatherEntityFeature.FORECAST_HOURLY` and nothing else. Nothing documented
  supports a daily forecast, so no daily forecast is advertised even though Home
  Assistant can render one, and no hourly entry is aggregated into a fake
  day/night pair.
* **Precipitation is a forecast field, in mm per entry** (E-85). The entry value
  is an *intensity* in l/m²·h [D] CW16 p. 23 and a forecast entry covers one
  hour [D] p. 13, and 1 l/m² is 1 mm of depth — so the hourly forecast's
  `native_precipitation` is that number, read as **millimetres for the entry's
  hour**, with `precipitation_unit = mm` (`UnitOfPrecipitationDepth`) on the
  entity. "mm/h" is not a precipitation-depth unit and Home Assistant does not
  accept it as one; a rate is not a depth.
  * **No precipitation in the current conditions.** Home Assistant's weather
    entity `precipitation` is an *amount of water in mm*, not a rate
    [platform contract], and there is no rain-rate field on the entity, so the
    current-conditions value is left unset rather than relabelled. The intensity
    is visible where it belongs: the forecast entries.
  * [I] that the entries are exactly one hour apart (and never gapped) is the
    documented cadence, not a captured fact → `LC-R.5a-14`. If a capture shows a
    different spacing, the multiplier in the sentence above is the one line that
    changes.
* **Condition comes from the numeric weather-type id, never from the localised
  text** [D] p. 13. The Structure File ships `weatherTypeTexts` — the user
  friendly texts for each situation, 29 of them on a real device [O] — and those
  texts are in the *project's* language, so matching on them breaks the moment
  the Loxone project is not in English. The id → condition table lives in the
  library's weather model (`WeatherCondition`, `LIB weather`): ids 0–7 and
  10–29 name conditions, **8 and 9 are documented as not in use**, and every id
  outside the table decodes as *unknown* — "never guess a condition for a future
  firmware" is the library's rule and this platform's too [S]. The entity
  publishes `None` for unknown rather than inventing `clear-night`, and the
  raw id stays an attribute so the table can be completed from a real capture.
  Which condition each id means on a given firmware is `LC-R.5a-14` (library
  `LC-A.12-8` covers the wording of ids 4–7).
* `windDirection` is a compass value: the entity's bearing in degrees. Where a
  firmware delivers a cardinal string, it is converted once in the mapping
  helper, not by string tests at the call site [I] → `LC-R.5a-14`.
* **Solar radiation has no weather-entity field.** It is documented in the entry
  layout [D] CW16 p. 23 and Home Assistant's weather entity does not carry it, so
  it is an attribute here and nowhere else (§4) — no invented weather attribute,
  and no follow-up sensor promised by this file (`sensor.md` has no weather
  section; if a solar-radiation sensor is ever wanted, it needs a new id in
  `storage-layout.md` §3 first).

## 4. Attributes

Keep it to what the weather entity cannot express and an automation plausibly
wants: `last_update` (the value the library delivered, §2), `weather_type` (the
raw id, so an owner can key an automation on it while the condition table is
incomplete), `solar_radiation` (with the unit its field carries, W/m² when the
field says so [D]). The eight shared attributes of `foundation.md` §8 apply as
everywhere, and the legacy `platform`/`state_uuid` pair is not reproduced beyond
that set.

## 5. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Loxone weather-type id → Home Assistant condition table, and the wording of ids 4–7 | [I] | `LC-R.5a-14`, library `LC-A.12-8` |
| Per-entry epoch (Unix vs Loxone-2009) — decides every forecast `datetime` | [I] | library `LC-A.12-5` (with `LC-A.3-3`) |
| Forecast entry cadence (hourly for 96 h), gaps, and therefore the mm-per-entry multiplier | [D] + confirm | `LC-R.5a-14` |
| Units actually reported (`°C` vs `km/h` vs `l/m²/h` vs `hPa`) on the owner's subscription, and the `weatherFieldTypes` field list (22 entries, explicit units) | [O] | the 2026-10-18 capture, recorded in `LIB structure` SR-3.6 |
| Whether `windDirection` is degrees or a cardinal string on current firmware | [I] | `LC-R.5a-14` |
| Whether an irradiance format spelling ever appears (`W/m²` is in the library's table, unobserved on a sensor format) | [I] | library `LC-R.2b-3` |

## 6. Improvements

* **The weather data is used at all.** The previous integration received the
  table and dropped it; the owner's Loxone weather subscription was invisible in
  Home Assistant.
* **No localised-text matching**, so the condition survives a German or French
  Loxone project — the classic failure of text-mapped integrations.
* **Units that exist**: mm per forecast entry, not "mm/h" as a depth; and no
  current-conditions precipitation at all rather than a rate in an amount field.
* **Right table, right entry**: current conditions come from the first `actual`
  entry, not from whichever table last arrived.
* **One conversion per timestamp**: the library's `last_update` is used as
  delivered, and entry timestamps go through the library's one helper.
* **Honest freshness**: unknown before the first table, unavailable while
  disconnected, and a real timestamp on everything.
* **Hourly forecast honestly**: 96 hours of documented data, advertised as
  hourly; no synthetic daily forecast.
* **One place for the condition table**, in the library's weather model rather
  than scattered in the entity, so the mapping is testable without Home
  Assistant.
