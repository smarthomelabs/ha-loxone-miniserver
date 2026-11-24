# C.7: what the takeover suite reports as "not continued", and why

Status: accepted. Owners: WP-C.7 (the suite), WP-B.30 (the exception files),
WP-B.12 (the energy removals). Card: `docs/rework/prompts/WP-C.7-takeover-e2e.md`
(R8 §6 test 7: "the 'not continued' list equals the single `declared_exceptions`
table exactly").

The suite (`tests/takeover/test_mapping.py`) seeds all 143 records of
`tests/snapshots/entity_names.json` plus two records a fresh install never
builds, and demands that the takeover review's `not_continued` list equals the
frozen list below — **exactly**, no more and no less. This page records why
each entry cannot be continued. The machine-readable owner of the list is
`tests/parity/not_continued.yaml` (the twelve uuids) plus the two fabrication
rows asserted in the test; there is no second allowlist (AGENTS.md, card).

## The twelve never-pushed energy registers (`tests/parity/not_continued.yaml`)

The legacy integration ran its `Meter` register loop (`actual` / `total` /
`totalNeg` / `storage`) over every energy block, not only over `Meter`
(`sensor.md` §2.1, §2.6). The Structure File v17 state lists name what those
blocks actually push — `EnergyManager` p. 60, `EnergyManager2` p. 61,
`PowerUnit` p. 143, `Wallbox2` p. 41 — and none of them names a meter register
behind those state uuids. The legacy sensor for such a register could never
receive a value: a permanently unavailable card, so the entity is **not
continued** (owner decision Q2: "those are removals, not exceptions").

| uuid | block | why nothing is served |
|---|---|---|
| `…f153` | `EnergyManager` | only value state is the `loads` text (§2.7) — an attribute, not a sensor |
| `…f154` | `EnergyManager` | no `total` register exists on the block |
| `…f155` | `EnergyManager` | no `totalNeg` register exists on the block |
| `…f156` | `EnergyManager` | no `storage` register exists on the block |
| `…f128` | `EnergyManager2` | grid power is `Gpwr` (§2.3); no meter register |
| `…f129` | `EnergyManager2` | it meters nothing (§2.3) |
| `…f12a` | `EnergyManager2` | it meters nothing (§2.3) |
| `…f12b` | `EnergyManager2` | state of charge is `Ssoc` (§2.3); no register |
| `…f139` | `PowerUnit` | output is `outputPower` (§2.4); no register |
| `…f13a` | `PowerUnit` | it meters nothing (§2.4) |
| `…f148` | `Wallbox2` | a wallbox has exactly `actual` + `total` (§2.5) |
| `…f149` | `Wallbox2` | a wallbox has exactly `actual` + `total` (§2.5) |

A `Meter`'s own registers are **not** here: they keep their frozen ids, units
and classes (`sensor.md` §2.6). Whether a real install still holds rows for
the twelve is the entity-registry question `LC-I.F7-2`; each yaml row carries
that `[I]` tag. In the mapping run these uuids sit behind the phantom device
rows (EAS states, Jalousie mode, tree sensors, push counters) whose records
the takeover moves like every other record and then reports, because no plan
row serves them — moved, reviewed, never silently deleted.

## The two taken-over-only records (asserted in `test_mapping.py`)

Neither can appear in the oracle, because a fresh install never builds them;
both come from shapes the legacy integration left in real registries
(`storage-layout.md` §3a "Not continued"):

- `switch.hallway_old_intercom_mute` (unique id `…b501/mute`) — the legacy
  intercom `switch` exposed a mute entity. The fake's Intercom is a V1, which
  builds no output entity and no mute row at all, so the moved record is never
  served by a platform: reported as `no_plan_row`. The same shape covers the
  card's "intercom `switch` records" class; the `upstream_v4` fixture's
  intercom row is the same case and is named in the C.3 review test.
- `sensor.hallway_display_text_legacy_copy` (unique id `…b201`) — the legacy
  `TextInput` **sensor** duplicate of the same uuid. We serve that uuid as a
  `text` entity; two entities on one uuid would fight, so the old sensor
  record is reported as `text_sensor_duplicate` and stays exactly where it is
  (registry record intact, owner can delete it after the review).

## The three named exceptions (attribute claims, not records)

The card's `declared_exceptions` names excuse an **attribute claim** of
`tests/parity/entity_contract.json`; none of them removes an entity, so none
appears in the `not_continued` list. They are listed here because the card
names them alongside the list:

- `binary_sensor.info_only_inference` (`declared_exceptions/binary_sensor.yaml`)
  — the device class of an InfoOnlyDigital is inferred (F#16, `[I]`); a wrong
  class on a taken-over entity would silently rewrite the card, so no class is
  claimed.
- `sensor.reset_counter_state_class` (`declared_exceptions/sensor.yaml`) — the
  state class of kWh/l values whose name carries no metering word; the two
  keyword lists may decide a real name differently (`LC-I.F7-2`).
- `sensor.storage_level_model` (`declared_exceptions/sensor.yaml`) — the
  device-class/state-class pair of a tank level depends on whether the
  installation models the tank as contents or level; `[I]` until `LC-I.F7-2`.

## How the list is asserted, and what "not continued" is not

The suite seeds all 143 oracle records plus the two fabrications; the takeover
moves every one of them, and the review's `not_continued` list must equal the
table above **exactly** — the twelve uuids of `not_continued.yaml` (they are
oracle records: `sensor.hallway_old_energy_manager_actual` for `…f153`,
`sensor.living_room_house_manager_actual` for `…f128`, and so on), plus the two
fabrications. A thirteenth row appearing is a regression in the plan table;
one disappearing is a silent deletion; both fail the test.

"Not continued" is not a deletion: each reported record stays a registry
record on the new entry, untouched, disabled exactly as it was — the test
asserts the record still exists after the review names it. Deleting dead
records is the owner's call in the review, never the takeover's.

Other fixture houses carry their own unserved rows (the `legacy_v5` fixture's
EAS, tree and push-counter phantoms, the `upstream_v4` fixture's V1 intercom
output): the C.3 tests pin those lists for their houses. They are the same
`no_plan_row` mechanism, and none of them joins the frozen list — the frozen
list is what the parity house, the one house built from the oracle itself,
must never continue.
