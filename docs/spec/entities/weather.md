# weather (WP-B.23)

One entity for the whole Miniserver: the cloud weather service the owner configured in
Loxone Config. The legacy fork **discarded** the weather table, so there is no legacy
behaviour to port and no parity record — everything below is new. Sources: Structure
File v17 `weatherServer` p. 12–13; Communicating with the Miniserver v16 p. 22–23
(weather event table and entry layout). Shared rules: `foundation.md`.

## 1. Entity inventory

| Source | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `weatherServer` section present | one weather entity, main entity of the weather feature | `<serial>-loxone_weather` | the Miniserver hub | enabled |

One entity per Miniserver, on the hub device — the weather service is a Miniserver
setting, not a control, so it has no `uuidAction`. No entity at all when the
`weatherServer` section is absent (no weather subscription configured) [D] p. 12: the
section "is added" only if a cloud weather is configured.

## 2. Where the numbers come from

Two documented states mark the weather data [D] p. 13:

* `actual` — "the current weather data for the moment"
* `forecast` — "the weather data for the future (for the next 96 hours)"

Those two states are markers; the **values arrive in a separate event table** (the
weather state-event table, identifier 7) [D] CW16 p. 22–23:

* the table carries its own uuid, a `lastUpdate` (unsigned 32-bit, **seconds since
  2009 UTC**) and an entry count, followed by that many entries;
* each entry carries `timestamp`, `weatherType`, `windDirection`, `solarRadiation`,
  `relativeHumidity` (integers) and `temperature`, `perceivedTemperature`, `dewPoint`,
  `precipitation`, `windSpeed`, `barometricPressure` (64-bit floats) [D] CW16 p. 23.

Rules that follow from that layout:

* **The 2009 epoch again.** `lastUpdate` is seconds since 2009-01-01 UTC, like the other
  Loxone timestamps, and is converted in the single shared helper (`foundation.md` §6).
  A weather card that says "updated in 2009" is this conversion being done in the wrong
  place.
* The first entry of the `actual` table is the current conditions; the `forecast` table's
  entries are hourly and cover 96 hours [D] p. 13 — so the entity advertises **hourly
  forecast only**. Nothing documented supports a daily forecast, so the daily feature is
  not advertised even though Home Assistant can render one.
* A new table replaces the previous one wholesale; the forecast is pushed to Home
  Assistant's forecast listeners rather than only updating the entity state, so a
  forecast card refreshes without a poll.
* Values are `None` (unknown) until the first table arrives; the entity is unavailable
  while the connection is down. A weather entity that keeps showing yesterday's 24 °C
  during a reconnect is wrong.
* There is **no command**: the weather service is configured in Loxone Config. No
  "update" action, no polling — the Miniserver pushes.

## 3. Units, precision, condition

| Field | Source of the unit |
|---|---|
| temperature, apparent temperature (`perceivedTemperature`), dew point | the service's `format` list and `weatherFieldTypes` [D] p. 13 |
| wind speed, wind direction | same |
| precipitation (`precipitation`, an intensity in l/m²·h) | same |
| pressure (`barometricPressure`) | same |
| humidity | percent |
| solar radiation | same, but see below |

* Units come from the Miniserver's own `format` strings (e.g. a degree format, a percent
  format, a km/h format, an l/m²/h format, a hPa format) and the field-type list, parsed
  by the same unit parser the sensors use (`sensor.md` §4) — never assumed to be metric
  because the installation is European [O].
* The entity reports **native** values with explicit units and lets Home Assistant
  convert; that is the platform contract and the only way an owner with an imperial
  dashboard gets sensible numbers.
* **Condition comes from the numeric weather-type id, never from the localised text.**
  The Structure File ships `weatherTypeTexts` — "the user friendly texts for each of
  these weather situations" [D] p. 13, 29 of them on a real device [O] — and those texts
  are in the *project's* language, so matching on them breaks the moment the Loxone
  project is not in English. One table maps the id to a Home Assistant condition; an
  unknown id yields **no condition** (not `clear-night`, not a guess) plus one debug
  line naming the id, which is how the table gets completed instead of quietly lying.
  The id→condition table itself is the open question: `LC-R.5a-14`.
* `windDirection` is a compass value; it is published as the entity's bearing in degrees
  and, where the value is a cardinal string on some firmware, converted once in the
  mapping helper.
* **Solar radiation has no weather-entity field.** It is documented in the entry layout
  [D] CW16 p. 23 and Home Assistant's weather entity does not carry it. It is a follow-up
  diagnostic sensor (`sensor.md`), deliberately not invented into a weather attribute
  here.

## 4. Attributes

Keep it to what the weather entity cannot express and an automation plausibly wants:
`last_update` (a proper datetime), `weather_type` (the raw id, so an owner can key an
automation on it while the condition table is incomplete), and `solar_radiation` only if
the follow-up sensor is not created. No `platform`/`state_uuid` legacy attributes
(`foundation.md` §8).

## 5. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Loxone weather-type id → Home Assistant condition table | [I] | `LC-R.5a-14` |
| Units actually reported (`°C` vs `km/h` vs `l/m²/h` vs `hPa`) on the owner's subscription | [O] | research §2.11 |
| `weatherFieldTypes` field list (22 entries, ids 1–11 and 26–36) | [O] | research §2.11 |
| Whether `windDirection` is degrees or a cardinal string on current firmware | [I] | `LC-R.5a-14` |
| Forecast entry cadence (hourly for 96 h) and whether gaps occur | [D] + confirm | `LC-R.5a-14` |

## 6. Improvements

* **The weather data is used at all.** The legacy integration received the table and
  dropped it; the owner's Loxone weather subscription was invisible in Home Assistant.
* **No localised-text matching**, so the condition survives a German or French Loxone
  project — the classic failure of text-mapped integrations.
* **Hourly forecast honestly**: 96 hours of documented data, advertised as hourly; no
  synthetic daily forecast.
* **Honest freshness**: unknown before the first table, unavailable while disconnected,
  and a real timestamp on everything, converted from the 2009 epoch in one place.
* **One place for the condition table**, in the library's weather model rather than
  scattered in the entity, so the mapping is testable without Home Assistant.
