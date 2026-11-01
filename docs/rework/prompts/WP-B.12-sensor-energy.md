# WP-B.12: sensor, energy model (Meter family, EnergyManager2, PowerUnit, Wallbox2, EnergyFlowMonitor)

| | |
|---|---|
| Repository | `ha-loxone-miniserver` |
| Branch | `wp/B.12-sensor-energy` off `main` |
| Depends on | WP-B.5, WP-A.12 (merged) |
| Runs in parallel with | all platform WPs; B.5 split the sensor records: you own `tests/parity/pending/energy.txt` (B.11 owns `sensor.txt`). You own `custom_components/loxone_miniserver/energy.py` (descriptions, imported by `sensor.py` through the line B.5 pre-wired); do not edit `sensor.py`. |
| Size | M (≈ 2 days) |
| Owner | hardware, after merge: `LC-B.12-1` read-only on the house's 7 legacy Meters (compare HA values with the Loxone app); EM2/PowerUnit/Wallbox2/EFM need volunteers |

```
R=~/github/ha-loxone-miniserver
git -C $R fetch --all --prune
git -C $R worktree add ~/github/wt/ha-loxone-miniserver-B.12 -b wp/B.12-sensor-energy main
cd ~/github/wt/ha-loxone-miniserver-B.12
```

Read first: `AGENTS.md`, `.agents/skills/ha-integration-dev/SKILL.md`,
`.agents/skills/ha-testing/SKILL.md`, `.agents/skills/loxone-protocol/SKILL.md`,
the prompts README §2/§4, R4 §1 item 5, §3.4 (energy and EV), §4 "Energy
dashboard", §5 M1/M5, R1 §3.2 (Meter row), R8 §2.1 (statistics residual
risk: unit and state class must not change for an existing entity id).

## Goal

1. **Meter** (live-verified on 7 meters [O]): `actual` = power,
   `measurement`; `total` = energy, `total_increasing`; `totalNeg` =
   export energy with `totalFormatNeg` → `totalFormat` → `"%.1f"`
   fallback; unit and precision from the format; per `details.type`
   (unidirectional / bidirectional / storage): storage state of charge
   from `storage` / `storageMax` as battery %; period totals
   (`totalDay/Week/Month/Year`, `totalNegDay…`) created **disabled by
   default**. Sub-entities on the meter's device, unique id = the state
   uuid (frozen: `storage-layout.md` §3).
2. **Remove the fiction** (R4 M1/M5): the legacy loop runs the Meter register table
   (`actual/total/totalNeg/storage` → names Actual/Total/Total Neg/Level)
   over `EnergyManager`, `EnergyManager2`, `PowerUnit` and `Wallbox`
   (`sensor.md` §2 lists the family it applies to). Check each register
   against the Structure File v17 section of that type. A register that v17
   does not document for that type is not created; its id goes into
   `tests/parity/declared_exceptions/sensor_energy.yaml` with the v17
   evidence.
3. Real states from v17 (read-only sensors, new unique ids = the state
   uuid): EnergyManager2 `Gpwr`, `Spwr`, `Ppwr`, `Ssoc`, `MinSoc`,
   `MaxSpwr`; PowerUnit `outputPower`, `CP1…CP7`, `batteryStateOfCharge`,
   `supplyTimeRemaining`; Wallbox2 power/energy plus session energy and
   `connected`/`active` (binary parts are B.13's; list them in your report);
   EnergyFlowMonitor `Ppwr`, `Gpwr`, `Spwr`, `Pre`, `Pri`, `CO2`.
   Price sensors use `msInfo.currency` per kWh.
4. Statistics safety: for every entity id in the frozen identity list, the
   unit of measurement, device class and state class are **identical** to what
   the legacy integration stored (the energy dashboard and long-term statistics
   key on the entity id). The expected values come from
   `docs/spec/entities/sensor.md` §2 applied to that list — never from running
   another project's code, and never from the code you are writing, which would
   make the test vacuous (see Tests) — and assert them.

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
`PowerUnit`, `Wallbox2`, `EnergyFlowMonitor` typed states, format helpers),
`aioloxone.structure` units; B.5 description base classes; the
`energy.py` stub with `SENSOR_SCHEMAS = ()`; B.3 harness.

## Deliverables

- `custom_components/loxone_miniserver/energy.py`: `SENSOR_SCHEMAS` for
  the energy types (descriptions only; the entity class is B.11's generic
  sensor; if you need a hook there, ask in the report rather than editing
  `sensor.py`).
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
- Empty and delete `tests/parity/pending/energy.txt` (the 15 energy records)
  (reproduced or declared).
- `tests/parity/declared_exceptions/sensor_energy.yaml`.
- `docs/decisions/B.12-energy-model.md`: which registers the spec calls fiction
  and what replaces them.

## Parity target (domain `sensor`, energy: 15)

| Control (fixture) | Records (`original_name`) |
|---|---|
| Meter `36333734-011c…011e` | Total, Total Neg, Level |
| EnergyManager `…01e1…01e4` | Actual, Total, Total Neg, Level |
| EnergyManager2 `…01e9…01eb` | Total, Total Neg, Level |
| PowerUnit `…01f1…01f3` | Actual, Total, Level |
| Wallbox `…01f9…01fa` | Actual, Total |

All unique ids are state uuids. Expect most non-Meter records to become
declared exceptions; each needs the v17 citation.

## Semantics and evidence

| Rule | Tag | Source | Helper | Live check |
|---|---|---|---|---|
| Meter classes (actual=power/measurement, total=energy/total_increasing) | [O] live-verified | R1 §3.2 | A.12 | – |
| `totalFormatNeg` exists since 13.01, missing for unidirectional | [D] | `sensor.md` §2, upstream `6441290` | A.12 `meter_format` | – |
| Storage % = `storage / storageMax` | [D] details, [I] formula | R4 §3.4 | A.12 `storage_percent` | LC-B.12-2 (volunteer with a storage meter) |
| EM2/PowerUnit/Wallbox2/EFM state sets | [D] v17 | R4 §3.4 | A.12 | LC-B.12-3 (volunteer) |
| Wire type `Wallbox2` vs `Wallbox` | [I] | R4 §5 verification debt | A.12 type registry | LC-B.12-4 |
| House meters unchanged (7 legacy meters, only `actual`/`total`) | [O] | the 2026-09-10 baseline sweep in `LIVE-CHECKS.md` | – | LC-B.12-1 (read-only) |

## Tests

- Parity: the reproduced ids keep entity ids; the declared ones are not
  created and are listed with evidence.
- Statistics contract: build `tests/parity/energy_contract.json` from the spec,
  not from another project's code. For each energy entity in the frozen identity
  list, read the register's unit, device class and state class from
  `docs/spec/entities/sensor.md` §2 (and `foundation.md` §6 for the format
  tokens) and write the row. The test that consumes it builds the entities from
  `tests/fixtures/LoxAPP3.json` on the fake Miniserver and compares — so the
  expectation is independent of the implementation. A row the spec does not
  settle is a `[I]` row: give it a live-check id instead of guessing.
  JSON into this repo. Then assert equality for every reproduced id.
- Bidirectional meter: `Total Neg` uses `totalFormatNeg`; without it,
  `totalFormat`; without both, `%.1f` (precision in the registry options).
- Storage meter: battery % from storage/storageMax; unknown when
  `storageMax` is 0 or missing.
- Period totals exist and are disabled by default.
- EM2 / PowerUnit / Wallbox2 / EFM sensors from the overlay.
- Unknown until first value.
- Snapshot.
- **Non-vacuity:** re-enable the Meter loop for `EnergyManager2`; swap
  `totalFormatNeg` back to `totalFormat`; change a state class; record
  failing tests (the contract test must catch the last one).

## Documentation

CHANGELOG (energy blocks now read their real states; removed fiction
listed with entity ids); `LIVE-CHECKS.md` LC-B.12-1..4, F#19 resolved by
this model; the ADR.

## Out of scope

Statistics backfill (post-1.0, A.13 API), writes (EM2 `setMinSoc`,
Wallbox2 control: post-1.0, S8), SpotPriceOptimizer / PV forecast
(post-1.0), energy-dashboard preference writing, binary sensors for
Wallbox `connected`/`active` and PowerUnit fuse bits (B.13).

## Rules

- Clean room (WP-R §3): implement from `docs/spec/`, the Loxone documents and
  live-check results. Never open, grep, `git show` or `git log -p` the legacy
  project's code — not its checkout (`~/github/PyLoxone`), not an installed
  `pyloxone*` package, not its page on GitHub — and never copy from it or from a
  rewrite of it. A rule whose only witness is a legacy implementation is [I]: it
  needs its live-check id before code may rely on it.
No push/PR/tag/posting; no device contact; no `mcp__loxone__*`; temporary
outputs go to `/tmp` or your scratch directory.
Commits `feat(energy): …`; no AI attribution trailers
  (`AGENTS.md` rule 11).

No `Signed-off-by`.

## Verification

```
uv sync --locked
uv run pytest -q
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run python scripts/build_strings.py --check
uv run python scripts/check_coverage.py
# HA matrix: the local venvs named in docs/rework/prompts/README.md §4.6 run this
# suite on the pinned Home Assistant versions when they are present; anything below
# the hacs.json floor is reported as "skipped: below floor". CI runs min/latest/beta.
L=~/github/aioloxone/src
```

## Report

README §4.8, plus: reproduced vs declared energy ids with the v17
citation for each declared one, the statistics-contract result, and the
binary-sensor states you left for B.13.
