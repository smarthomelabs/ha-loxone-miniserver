# WP-B.12: sensor, energy model (Meter family, EnergyManager2, PowerUnit, Wallbox2, EnergyFlowMonitor)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.12-sensor-energy` off `main` |
| Depends on | WP-B.5, WP-A.12 (merged) |
| Runs in parallel with | all platform WPs; B.5 split the sensor records: you own `tests/parity/pending/energy.txt` (B.11 owns `sensor.txt`). You own `custom_components/loxone_miniserver/energy.py` (descriptions, imported by `sensor.py` through the line B.5 pre-wired); do not edit `sensor.py`. |
| Size | M (≈ 2 days) |
| Owner | hardware, after merge: the owner's read-only comparison of the house's legacy Meters against the Loxone app (`F#19` context, registry question `LC-I.F7-2`); EM2/PowerUnit/Wallbox2/EFM need volunteers (`LC-I.F9-3`, `LC-I.F9-6`, library `LC-A.12-1`/`LC-A.12-3`) |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.12 -b wp/B.12-sensor-energy main
cd ~/github/wt/ha-loxone-miniserver-B.12
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §1 item 5, §3.4 (energy and EV), §4 "Energy
dashboard", §5 M1/M5, R8 §2.1 (statistics residual
risk: unit and state class must not change for an existing entity id).

## Goal

1. **Meter** (live-verified on the house's meters [O]): `actual` = power,
   `measurement`; `total` = energy, `total_increasing`; `totalNeg` =
   export energy with `totalFormatNeg` → `totalFormat` → `"%.1f"`
   fallback; unit and precision from the format; per `details.type`
   (unidirectional / bidirectional / storage). Storage (`sensor.md` §2.2):
   `storage_percent(raw, storageMax)` → **`device_class battery`,
   `state_class measurement`, unit `%`, unclamped** — never energy, never
   `total_increasing`; **no or non-positive `storageMax`**: the raw value
   with its own format unit and **no device class**. This is takeover-visible
   (the taken-over `Level` held energy + `measurement`, which the platform
   refuses): needs the owner's `declared_exceptions` entry before C.7 and the
   registry record `LC-I.F7-2`; the app-side percentage is library
   `LC-A.12-1`. Period totals (`totalDay/Week/Month/Year`, `totalNegDay…`)
   created **disabled by default**. Sub-entities on the meter's device,
   unique id = the state uuid (frozen: `storage-layout.md` §3).
2. **Remove the fiction** (R4 M1/M5): the legacy loop runs the Meter register table
   (`actual/total/totalNeg/storage` → names Actual/Total/Total Neg/Level)
   over `EnergyManager`, `EnergyManager2`, `PowerUnit` and `Wallbox`
   (`sensor.md` §2 lists the family it applies to). Check each register
   against the Structure File v17 section of that type. A register that v17
   does not document for that type is not created; its id goes into
   `tests/parity/declared_exceptions/sensor_energy.yaml` with the v17
   evidence.
3. Real states, exactly as `sensor.md` §2.3–§2.5 and §2.7 tabulate them
   (read-only sensors, unique ids = the state uuid):
   * EnergyManager2 `Gpwr`, `Spwr`, `Ppwr`, `Ssoc`, `MinSoc` (diagnostic,
     disabled), `MaxSpwr` (diagnostic, disabled, hidden when `MaxSpwrLocked`);
     **EnergyManager v1 has no sensor** — its only value state is the `loads`
     text event, an attribute (§2.7).
   * PowerUnit `outputPower`, one sensor per **advertised** `CP1…CP7`,
     `batteryStateOfCharge` (battery/measurement/%), and
     `supplyTimeRemaining` as a **timestamp** sensor — the value is the end
     of backup supply, **0 means unknown**, never 1970; `fuse`/`deviceInfo`
     are bitmasks → attributes, never numbers (`device_info_flags`).
   * Wallbox2 (alias `Wallbox`): only `actual` + `total` like the Meter rows
     (no `totalNeg`, no `storage`, no period registers), `limit` (power),
     `pricePerHour`/`pricePerkWh`; **`session` is an attribute**, the parsed
     JSON document (`parse_wallbox_session`), not a sensor. **Prices**: no
     device class, no unit, `measurement`, a name that says what the number
     is — only a format whose token is a **bare currency** gets `monetary` +
     `total` (`LC-I.F9-6`); the −1337 sentinel decodes to *no value*; the
     currency is **never** taken from `msInfo.currency` (a project field the
     library forbids from ever reaching states, logs or fixtures).
   * EnergyFlowMonitor is a node **tree**: no fixed state list (`Ppwr/…/CO2`
     is not a documented EFM list), **no EFM totals or views in 1.0**, and
     per-node `actualEfmState` sensors only for root-level nodes **behind
     `LC-I.F9-3`** (node title as name, sign reported as it arrives).
   * Wallbox `connected`/`active` and PowerUnit fuse bits get **no binary
     sensors in 1.0** (`binary_sensor.md`); list the states you left in your
     report.
4. Statistics safety: for every entity id in the frozen identity list, the
   unit of measurement, device class and state class are **identical** to what
   the legacy integration stored (the energy dashboard and long-term statistics
   key on the entity id). The expected values come from
   `storage-layout.md` §3a (the takeover contract rows), with `sensor.md` §2
   for what the new integration produces — never from running
   another project's code, and never from the code you are writing, which would
   make the test vacuous (see Tests) — and assert them.
5. **Power-only meters get no invented energy sensor.** Where Loxone reports an
   energy register, publish the energy sensor (frozen id, `storage-layout.md`
   §3a). Where a meter or EFM node reports only power, publish the power sensor
   and stop: since 2026.11 "Add an individual device, a solar panel, or your
   home consumption with only a power sensor, and when you save, Home Assistant
   offers to derive the energy sensor from it, or to reuse one you derived from
   the same sensor earlier" [D — HA
   www.home-assistant.io/blog/2026/11/04/release-202611/]. No integration-side sum,
   no `total_increasing` sensor fed from a power state (`sensor.md` §2). Put one
   sentence about the Energy dashboard's own derivation into
   `docs/integration.md`'s energy section so the owner knows the option exists.

## Inputs

### Specification sources (clean room — WP-R §3)

Implement from these and nothing else; a rule you cannot point at one of them
for becomes a live-check entry, not a guess.

- `docs/spec/entities/sensor.md` §2 — meters and the energy model: which registers
  exist, their units, device classes and state-class choices, and what the spec says
  is fiction.
- `docs/spec/entities/foundation.md` §6 for format-driven units, and
  `storage-layout.md` §2 for the device a register hangs on.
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

`aioloxone.controls.energy` (A.12: `Meter`, `EnergyManager2`,
`PowerUnit`, `Wallbox2`, `EnergyFlowMonitor` typed states, format helpers,
`storage_percent`, `parse_wallbox_session`, `device_info_flags`,
`supply_time_remaining`),
`aioloxone.structure` units; B.5 description base classes; the
`energy.py` stub with `SCHEMAS = ()`; B.3 harness (`loxone_harness`).

## Deliverables

- `custom_components/loxone_miniserver/energy.py`: `SCHEMAS` for
  the energy types (descriptions only, imported by `sensor.py` through the
  line B.5 pre-wired; the entity class is B.11's generic sensor; if you need
  a hook there, ask in the report rather than editing `sensor.py`).
- `strings/en/energy.json` (sub-entity names: actual power, total energy,
  export energy, storage level, period totals, EM2/PowerUnit/EFM names);
  `icons/energy.json`.
- `tests/platforms/test_sensor_energy.py` + snapshot;
  `tests/fixtures/controls/B.12.json` with synthetic v17-shaped
  EnergyManager2, PowerUnit, Wallbox2, EnergyFlowMonitor and a
  bidirectional + a storage Meter.
- `tests/parity/energy_contract.json`: for every energy entity in the frozen
  identity list, `{unique_id, entity_id, unit_of_measurement, device_class,
  state_class}`, derived from the spec as above (method below).
- Empty and delete `tests/parity/pending/energy.txt` (every energy record of
  your domain; reproduced or declared)
- `tests/parity/declared_exceptions/sensor_energy.yaml`.
- `docs/decisions/B.12-energy-model.md`: which registers the spec calls fiction
  and what replaces them.

## Parity target

Every `sensor` energy record of your domain in
`tests/snapshots/entity_names.json` (the file is the oracle; do not copy ids
here): the Meter family's `Total`/`Total Neg`/`Level` rows keep their frozen
state-uuid ids and classes; the EnergyManager, EnergyManager2, PowerUnit and
Wallbox register-loop ids are **not continued** (`sensor.md` §2.6) — each
goes to `declared_exceptions/sensor_energy.yaml` with the per-type document
section as evidence.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Meter classes (actual=power/measurement, total=energy/total_increasing) | [O] live-verified | `sensor.md` §2.1 | A.12 | `F#19` context; baseline sweep in `LIVE-CHECKS.md` |
| `totalFormatNeg` exists since 13.01, missing for unidirectional | [D] | `sensor.md` §2.1 | A.12 `meter_format` | – |
| Storage % = `storage_percent(raw, storageMax)`, battery/measurement/%, unclamped; raw without class when `storageMax` absent | [D] formula, [I] app side | `sensor.md` §2.2 | `storage_percent` | library `LC-A.12-1`; registry `LC-I.F7-2` |
| EM2/PowerUnit/Wallbox2 state sets, diagnostic defaults | [D] v17 | `sensor.md` §2.3–§2.5 | A.12 | library `LC-A.12-3` (volunteer) |
| `supplyTimeRemaining` timestamp, 0 = unknown | [D] | `sensor.md` §2.4 | library `supply_time_remaining` (Unix seconds, `0` = unknown — on library `main`; do not re-implement the conversion) | – |
| Wire type `Wallbox2` vs alias `Wallbox` | [D] alias | `sensor.md` §2.5 | A.12 type registry | – |
| Price rows (no class/unit unless bare currency; −1337 = no value; never `msInfo.currency`) | [D] rate formats, [I] spellings | `sensor.md` §2.5 | format helpers | `LC-I.F9-6` |
| EFM: root-node `actualEfmState` sensors only, no totals in 1.0 | [D] tree, [I] nodes/unit | `sensor.md` §2.7 | node walk | `LC-I.F9-3` |

## Tests

- Parity: the reproduced ids keep entity ids; the declared ones are not
  created and are listed with evidence.
- Statistics contract: build `tests/parity/energy_contract.json` from the spec,
  not from another project's code. For each energy entity in the frozen identity
  list, read the register's unit, device class and state class from
  `storage-layout.md` §3a (with `sensor.md` §2 for the new rows and
  `foundation.md` §6 for the format tokens) and write the row. The test that
  consumes it builds the entities from `tests/fixtures/LoxAPP3.json` on the
  fake Miniserver and compares — so the expectation is independent of the
  implementation. A row the spec does not settle is a `[I]` row: give it a
  live-check id instead of guessing. Then assert equality for every
  reproduced id.
- Bidirectional meter: `Total Neg` uses `totalFormatNeg`; without it,
  `totalFormat`; without both, `%.1f` (precision in the registry options).
- Storage meter: battery/measurement/% from `storage_percent`; unclamped over
  the full value; raw with **no device class** when `storageMax` is 0 or
  missing; never `energy`/`total_increasing`.
- Period totals exist and are disabled by default.
- EM2 / PowerUnit / Wallbox2 from the overlay; `supplyTimeRemaining` 0 →
  unknown (not 1970); price with a rate format has no class and no unit, a
  bare-currency format gets `monetary`/`total`, −1337 → unknown; the wallbox
  `session` arrives as an attribute, not a sensor; no EFM sensor and no EFM
  total without `LC-I.F9-3`.
- Unknown until first value.
- Snapshot.
- **Non-vacuity:** re-enable the Meter loop for `EnergyManager2`; swap
  `totalFormatNeg` back to `totalFormat`; change a state class; render
  `supplyTimeRemaining` 0 as 1970; record failing tests (the contract test
  must catch the state-class one).

## Documentation

CHANGELOG (energy blocks now read their real states; removed fiction
listed with entity ids); `LIVE-CHECKS.md` carry F#19 (**still open** — this
model narrows it to the volunteer confirmations, it does not resolve it) and
references to `LC-I.F9-3`, `LC-I.F9-6`, `LC-I.F7-2` and library
`LC-A.12-1`/`LC-A.12-3`; the ADR.

## Out of scope

Statistics backfill (post-1.0, A.13 API), writes (EM2 `setMinSoc`,
Wallbox2 control: post-1.0, S8), SpotPriceOptimizer / PV forecast
(post-1.0), energy-dashboard preference writing, EFM totals and views
(post-1.0, `sensor.md` §2.7), binary sensors for Wallbox `connected`/`active`
and PowerUnit fuse bits (**not in 1.0** — see `binary_sensor.md`; states
listed in your report).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  checkout and package listed in `AGENTS.md`, and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`; temporary
outputs go to `/tmp` or your scratch directory.
Commits `feat(energy): …`; no AI attribution trailers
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
# HA matrix: CI runs min/latest/beta per the root CI workflow; the local venvs
# named in docs/rework/prompts/README.md run this suite on the pinned Home
# Assistant versions when they are present.
```

## Report

README §4.8, plus: reproduced vs declared energy ids with the v17
citation for each declared one, the statistics-contract result, and the
states you left without an entity in 1.0 (wallbox and PowerUnit binary
parts, EFM totals).
