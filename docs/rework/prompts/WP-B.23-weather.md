# WP-B.23: weather platform

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.23-weather` off `main` |
| Depends on | WP-B.5, WP-A.12 (weather model), WP-A.3 (weather table decoder) (merged) |
| Runs in parallel with | every other platform WP; must not run with B.3/B.4/B.5. Run bundle with B.7 is fine |
| Size | S–M (≈ 1–1.5 days) |
| Owner | hardware, after merge, read-only: the owner's Miniserver publishes a `weatherServer` with 22 typed fields [O]; `LC-R.5a-14` (condition table + cadence; epoch question is library `LC-A.12-5`) |

You work in a git worktree of `ha-loxone-miniserver`:

```
git -C ~/github/ha-loxone-miniserver fetch --all --prune
git -C ~/github/ha-loxone-miniserver worktree add ~/github/wt/ha-loxone-miniserver-B.23 -b wp/B.23-weather main
cd ~/github/wt/ha-loxone-miniserver-B.23
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`;
in this repository:
`docs/rework/research/04-loxone-protocol-and-features.md` §1 finding 3,
§2.7 (weather table layout), §2.11 (weather structure), §4 row "Weather",
§5 M4 — the *Structure File* v17 and *Communicating with the Miniserver* v16
sections cited there, cited **by page** (WP-R §3).

## Goal

1. One `weather` entity per Miniserver with a `weatherServer` section, on
   the hub device, unique id `<serial>-loxone_weather` — a **new** id,
   already registered in `storage-layout.md` §3 and pre-registered by B.5:
   **no `unique_ids.py` / `NEW_SUFFIXES` edit** (B.5 is the sole owner; a
   missing suffix is a spec finding, not a line you add).
2. Current conditions are **the first entry of the `actual` table** (never
   "newest of whichever table arrived last"): temperature, apparent
   temperature, dew point, humidity, pressure, wind speed and bearing,
   condition. **No precipitation in current conditions** — the entity field
   is a depth in mm, not a rate; the intensity belongs to the forecast
   (`weather.md` §3). Units from `weatherFieldTypes` / `format` through the
   shared rules, mapped to HA `UnitOf*` (native units, HA converts).
3. `WeatherEntityFeature.FORECAST_HOURLY` only (96 h table). Forecast
   entries carry **library-built `datetime`s** (`ForecastEntry` — the epoch
   question is library `LC-A.12-5`, the entity never converts);
   `native_precipitation` is the entry's l/m²·h intensity read as **mm for
   the entry's hour** with `precipitation_unit = mm` (1 l/m² = 1 mm —
   `weather.md` §3). Push updates through `async_update_listeners`.
4. Condition from the Loxone **weather type id** (never the localised
   `weatherTypeTexts`), through the library's `WeatherCondition.from_type_id`
   (ids outside the table → unknown; the entity publishes `None` and keeps
   the raw id as an attribute).
5. Values `None` until the first table; unavailable when disconnected.
6. Attributes per `weather.md` §4: `last_update`, `weather_type`,
   `solar_radiation` (the weather entity has no such field — attribute,
   **not** a follow-up sensor; no weather sensor exists).
7. No parity records (the previous integration read the weather table and
   dropped it); no pending file.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/weather.md` — inventory, where the numbers come from, units and
  condition mapping, attributes; its condition table is the spec's judgement and
  `LC-R.5a-14` is the row that settles it.
- `docs/spec/entities/foundation.md` — what every entity shares: identity and the hub
  device (§1), naming (§2), state fan-out and availability (§3), the command path (§4),
  locked controls (§5), units and formats (§6), the shared on/off decoder (§7),
  attributes (§8), the frozen `device_type` labels (§9).
- The library, read-only: `git -C ~/github/aioloxone show main:<path>` for
  `docs/contract.md` and the library's `docs/spec/` — what `aioloxone` exposes and
  promises, so the platform stays thin.
- `LIVE-CHECKS.md` — recorded results (`F#<n>`, `LC-<WP>-<n>`). A result is a fact; an
  `[I]` rule waits for its row.
- Home Assistant's own developer documentation, and `AGENTS.md`'s deprecation calendar
  for which API is current.
- The Loxone documents — *Structure File* v17 and *Communicating with the Miniserver*
  v16, cited by page — and the research copies in this repository
  (`docs/rework/research/01…09`) for the Home Assistant findings. Where a research copy
  cites another project's files, read that as provenance only: the spec owns the
  behaviour.
- Test cases come from the spec's rules, its "Needs evidence" rows and the live-check
  rows this package owns — never from another project's test suite.

Where the spec marks a shape **frozen (takeover)** — unique ids, device identifiers,
legacy names — reproduce it byte for byte. Where it leaves naming, icons or
enabled-by-default free, improve it and say so in the report.
### Code from earlier WPs

`aioloxone.controls.weather` (A.12: `WeatherServer` model, field types,
condition map, forecast entries with aware datetimes), the weather event
from the client's event stream (A.2 `WeatherEvent`), A.3 table decoder,
`aioloxone.testing` (the fake can push a weather table); B.5's entity base.

## Deliverables

- `custom_components/loxone_miniserver/weather.py`: `SCHEMAS` (hub-level
  schema keyed on the presence of `weatherServer`),
  `LoxoneWeather(LoxoneEntity, WeatherEntity)`; `PARALLEL_UPDATES = 0`
  (read-only platform value — `foundation.md` §3).
- `strings/en/weather.json`, `icons/weather.json` only if needed.
- `tests/fixtures/controls/B.23.json`: a synthetic `weatherServer` section
  (shape from the Structure File, field ids 1–11 and 26–36 as R4 §2.11
  lists; no values from the owner's file).
- `tests/platforms/test_weather.py` + snapshot.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Table layout: uuid, uint32 lastUpdate, int32 n, n × {int32 timestamp, weatherType, windDirection, solarRadiation, relativeHumidity; float64 temperature, perceivedTemperature, dewPoint, precipitation, windSpeed, barometricPressure} | D | `weather.md` §2 | A.3 `decode_weather_table` / A.12 | – |
| Entry `timestamp` epoch (Unix vs Loxone-2009) — library-side, `ForecastEntry` carries aware datetimes | I | `weather.md` §2/§5 | `WeatherServer` / `ForecastEntry` (A.12) | library `LC-A.12-5` (with `LC-A.3-3`); `LC-R.5a-14` cross-reads the first forecast hour against the Loxone app (house, read-only) |
| Condition map by type id (`WeatherCondition.from_type_id`; ids 8/9 unused; outside the table → unknown) | D (ids) / I (HA-condition wording) | `weather.md` §3 | `WeatherCondition.from_type_id` | part of `LC-R.5a-14` (owner notes a few days of conditions vs the app); library `LC-A.12-8` |
| Precipitation: intensity l/m²·h in the entry → forecast `native_precipitation` in **mm per entry hour**; never in current conditions | D/I | `weather.md` §3 | `ForecastEntry` | cadence row of `LC-R.5a-14` |
| Forecast covers 96 h, hourly only | D | `weather.md` §3 | – | `LC-R.5a-14` |

## Tests (real `hass` + fake Miniserver)

- No `weatherServer` → no weather entity.
- With the overlay: `unknown`/`None` attributes until the fake pushes a
  table; then current values and condition; `weather.get_forecasts` with
  `type: hourly` via `hass.services.async_call(..., blocking=True,
  return_response=True)` returns 96 entries with aware datetimes in order.
- A second table updates the forecast subscribers.
- Unknown weather type → condition `None`.
- `snapshot_platform`.
- **Non-vacuity proof:** map by the localised text instead of the id; take
  current conditions from "newest of whichever table arrived" instead of the
  `actual` table's first entry; re-convert the library's `datetime` entity-side
  (a **double conversion** — shifting an already-aware timestamp); put the
  intensity into current `precipitation` as a rate. Each must fail a named
  test.

## Documentation

`CHANGELOG.md` (new weather entity); `LIVE-CHECKS.md` `LC-R.5a-14`
reference (library `LC-A.12-5` for the epoch); `docs/integration.md`
weather section (append rule: your own section only — needs a Loxone
weather service subscription).

## Out of scope

Daily/twice-daily forecasts (only if the table supports them without
inference), weather sensors beyond the entity, the weather service
subscription itself.

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — the legacy checkout and package listed in
  `AGENTS.md`, and their web pages — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
- Do not push, tag, publish, open PRs or issues, or comment on GitHub.
  Never contact the Miniserver or the owner's Home Assistant; never call
  `mcp__loxone__*` tools. Never copy the owner's `weatherServer` content.
- Conventional commits (`feat(weather): …`); no AI attribution trailers
  (`AGENTS.md` rule 11).
  No `Signed-off-by`.

## Verification

```
uv sync --frozen
uv run --frozen pytest -q
uv run --frozen ruff check . && uv run --frozen ruff format --check .
uv run --frozen mypy
uv run --frozen python scripts/build_strings.py --check
uv run --frozen python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
docker run --rm -v "$PWD:/github/workspace" ghcr.io/home-assistant/hassfest   # if Docker is up
```

## Report

README §4.8, plus: the condition table (type id → HA condition) with the
evidence tag of each row, and the epoch assumption.
