# B.12 — The energy model: registers only on a meter, a level is a level, prices carry nothing

Status: **decided** in WP-B.12 inside the room `sensor.md` §2 leaves. Four
questions stay open and are not this platform's to answer: `LC-I.F7-2` (what an
installed legacy energy entity really carries, including the phantom ids),
`LC-I.F9-3` (which `EnergyFlowMonitor` nodes carry `actualEfmState`),
`LC-I.F9-6` (what a real price format carries) and the library's `LC-A.12-1`
(whether the app renders the same storage percentage). **`F#19` stays open**,
narrowed to the volunteer capture (`LIVE-CHECKS.md` §WP-B.12).

## Context

The legacy integration ran one register loop — `actual` / `total` / `totalNeg` /
`storage`, named Actual / Total / Total Neg / Level — over every energy block,
because the catalogue of 2026-09 assumed the four non-meter blocks advertise the
same registers (`F#19`). They do not. Structure File v17 names the states per
type: `EnergyManager` p. 60 (its only value state is the `loads` text),
`EnergyManager2` p. 61 (`Gpwr`, `Spwr`, `Ppwr`, `Ssoc`, `MinSoc`, `MaxSpwr`),
`PowerUnit` p. 143 (`outputPower`, `CP1`…`CP7`, `batteryStateOfCharge`,
`supplyTimeRemaining`, two bitmasks) and `Wallbox2` p. 41 (`actual` and `total`
"see Meter", `limit`, two prices, a `session` document). Where a block listed no
such state, the loop still created an entity — on the *state uuid* it did not
have, or on nothing at all — and that entity could never receive a value:
permanently unknown cards, R4 M1/M5.

At the same time the energy dashboard and long-term statistics key on the
**entity id** (R8 §2.1), so for a taken-over id the unit, device class and state
class are not free to improve. `storage-layout.md` §3a freezes them; one row is
deliberately wrong on the legacy side (`energy` + `measurement`, a combination
Home Assistant refuses).

## Decision

1. **One register table, one control type.** `Meter` is the only type with
   register rows (§2.1): `actual` power/`measurement`, `total` energy/`total_increasing`,
   `totalNeg` export energy with the `totalFormatNeg` → `totalFormat` → `"%.1f"`
   chain, `storage` per §2.2, and the eight period totals, **disabled by
   default**. No other control type gets a register row. Nothing in
   `energy.py` keys off the control's *name* for a class: the class comes from
   the register's role, so a meter called "Meter" still reports power on `actual`.
2. **A storage register is a state of charge.** `storage_percent(raw,
   storageMax)` → `battery` + `measurement` + `%`, unclamped; missing or
   non-positive `storageMax` → the raw value with its own format unit and **no
   device class**. Never `energy`, never `total_increasing`. This is the one
   **takeover-visible** change of the package and it needs the owner's
   `declared_exceptions` entry `sensor.storage_level_model` before C.7 accepts
   it; the registry record `LC-I.F7-2` says what the install really holds.
   `tests/parity/energy_contract.json` carries both triples for that id, so the
   difference is asserted, not hidden.
3. **The four blocks read their own states** (§2.3–§2.5), each with the
   `<state uuid>` id of the state it reads: EnergyManager2 `Gpwr`/`Spwr`/`Ppwr`
   (power, kW), `Ssoc` (battery), `MinSoc` and `MaxSpwr` (diagnostic, disabled;
   `MaxSpwr` **not offered at all** when `details.MaxSpwrLocked` says the block
   will not take it); PowerUnit `outputPower`, one card per **advertised** `CP`
   state, `batteryStateOfCharge`, and `supplyTimeRemaining` as a **timestamp** —
   the value is the end of the backup supply, `0` is unknown, never 1970
   (library `supply_time_remaining`); Wallbox2 and its alias `Wallbox` keep the
   two meter-form rows (`actual`, `total` — frozen ids) plus `limit` and the two
   price rows. `EnergyManager` v1 gets **no sensor**: `loads` is an attribute
   (§2.7).
4. **Prices carry no class and no unit unless the format is a bare currency.**
   A Loxone price format is normally a rate (`%.3f€/kWh`), so the honest row is
   a name that says what the number is, `measurement`, no unit, no class. Only a
   bare-currency token gives `monetary` + `total`. The sentinel −1337 is *no
   value*. The currency is never taken from `msInfo.currency` — a project field
   the library keeps out of states, logs and fixtures (`LIB structure` SR-7.5).
5. **Fiction goes to the declared-exception list, not to a replacement entity.**
   The twelve ids the legacy loop left on blocks that never push them are
   listed in `tests/parity/declared_exceptions/sensor_energy.yaml` — four each on
   `EnergyManager` and `EnergyManager2`, two on `PowerUnit`, two on `Wallbox`
   (`totalNeg`, `storage`: `actual` and `total` are the wallbox's only registers)
   — each with its per-type document section as evidence. Nothing replaces them:
   the value they claimed does not exist. Their states are listed in
   `docs/integration.md` so the owner is not hunting for a missing card, and
   C.7's "not continued" list must equal this file plus `sensor.yaml`.
   The `Meter` rows themselves are **not** exceptions.
6. **Bitmasks, documents and lists are attributes, never numbers.** `fuse` and
   `deviceInfo` ride the PowerUnit output card (decoded: `fuse_outputs`,
   `device_info_flags`), the wallbox `session` document rides its power card as
   one parsed attribute (a payload that is not the documented object sets
   nothing), and a load list stays out of the entity model entirely (§2.7).
7. **`EnergyFlowMonitor` ships no sensor in 1.0.** It is a node tree, only
   root-level nodes carry `actualEfmState`, which nodes do and in what unit is
   `LC-I.F9-3`, and totals/views arrive as command replies, which this file has
   no fetch rule for. `Ppwr`/`Gpwr`/`Spwr`/`Pre`/`Pri`/`CO2` is **not** an EFM
   state list and is not built.
8. **A power-only meter gets no invented energy sensor.** Where Loxone meters,
   its counter is published (frozen id). Where it only reports power, the power
   sensor is published and the integration stops: Home Assistant 2026.11 offers
   to derive the energy sensor itself. No `RiemannSumHelper`, no
   `total_increasing` sensor fed from a power state — a total computed here is a
   claim about metered energy that only the Miniserver may make.
9. **Unknown until the Miniserver says otherwise.** No energy entity starts at
   0; the fake serves the overlay states empty and every test pushes what it
   asserts (`foundation.md` §3).
10. **Two spellings, one row group, one list.** `Wallbox2` and its alias
    `Wallbox` share the rows (§2.5): the integration lists both type strings on
    the same rows, and the oracle writes that group once
    (`scripts/gen_entity_names.py`, `ENERGY_FAMILIES`). The declared
    list is `sensor_energy.yaml` because `sensor.md` §2.6 names it, so
    `checks.list_file` returns that stem for the energy split and
    `tests/parity/README.md` says so.

## Consequences

* `tests/parity/pending/energy.txt` is gone: its two records (`Total`, `Actual`
  of the parity house's Heat Pump Meter) are delivered, the rest of the energy
  records are either delivered or declared.
* `tests/parity/energy_contract.json` and its test are the statistics guard: a
  state-class or unit change on a frozen id fails there even when every unit
  test still passes — the non-vacuity proof of this package says which one was
  mutated to show it.
* `LIVE-CHECKS.md` carries `F#19` open with a narrowed doubt and adds
  `LC-B.12-1` (does any real meter omit a format detail).
* A device that "lost" an energy card after an upgrade is the *owner-visible*
  cost of removing fiction: the card was never able to show a value. The removed
  ids are named in `CHANGELOG.md` and `docs/integration.md`.
