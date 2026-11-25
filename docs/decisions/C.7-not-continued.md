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
behind those state uuids. The legacy sensor for such a
register could never receive a value: a permanently unavailable card. The
release-gate card's words, quoted under Q2 in `tests/parity/not_continued.yaml`
(the card's wording, not Q2's own text), call them "removals, not exceptions".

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
| `…f148` | `Wallbox` (`f141`, per the owner decision below) | a wallbox has exactly `actual` + `total` (§2.5) |
| `…f149` | `Wallbox` (`f141`, per the owner decision below) | a wallbox has exactly `actual` + `total` (§2.5) |

A `Meter`'s own registers are **not** here: they keep their frozen ids, units
and classes (`sensor.md` §2.6). Whether a real install still holds rows for
the twelve is the entity-registry question `LC-I.F7-2`; each yaml row carries
that `[I]` tag.

**What the takeover does with the twelve (owner decision, 2026-11-24).** In the
parity house these twelve uuids are the phantom `actual` / `total` /
`totalNeg` / `storage` register states of the energy blocks themselves
(`f151` EnergyManager, `f121` EnergyManager2, `f131` PowerUnit, `f141` Wallbox)
— not the separate fixture phantoms (EAS states, Jalousie mode, tree sensors,
push counters) that the `legacy_v5` house carries elsewhere and that the C.3
tests pin for that house. The owner decided they **keep being MOVED**: each
registry record moves to the new entry verbatim (registry id, entity id,
history and disabled state intact), stays permanently unavailable because no
platform serves it, and the review lists it as `<entity_id>: no_plan_row`.
"Not continued" means "no platform serves it", never "not moved" and never
"deleted" — history survives until the owner deletes the record themselves.

This deviates from the wording of `sensor.md` §2.6 ("They are **not**
adopted") and `storage-layout.md` §3a ("an entity whose value can never arrive
is not adopted"), which reads as if the record were left on the old entry. The
owner decision is that the **move stands and the spec wording changes**: the
proposed replacement sentences are recorded, owner-approved, in the WP-C.7 run
report under "Review round 2" (the spec itself is the owner's to edit). §2.6
also asked that each line carry "the register name and the control type";
under the owner decision above, that requirement goes with the replaced
sentence. The table above stands regardless as the register-and-block naming.

## The two taken-over-only records (asserted in `test_mapping.py`)

Neither can appear in the oracle, because a fresh install never builds them;
both come from shapes the legacy integration left in real registries
(`storage-layout.md` §3a "Not continued"):

- `switch.hallway_old_intercom_mute` (unique id `…b501/mute`) — the legacy
  intercom `switch` exposed a mute entity. What this row rests on is
  **inferred and open `[I]`**: the fixture's Intercom is a V1 (the fake builds
  no output entity and no mute row at all, so the moved record is never served
  and reports `no_plan_row`), and the open question `LC-C.3-2` is exactly
  whether real installs hold such records and whether they are generation
  gaps. C.3's own decision says neither §3a "Not continued" bullet describes
  them, so this class is **not** a §3a class — it is the honest fallback
  reason until `LC-C.3-2` is recorded on real hardware. The `upstream_v4`
  fixture's intercom row is the same case, named in the C.3 review test.
- `sensor.hallway_display_text_legacy_copy` (unique id `…b201`) — the legacy
  `TextInput` **sensor** duplicate of the same uuid. That uuid is served from
  now on by the `text` entity `text.hallway_display_text`; two entities on one
  uuid would fight, so the old sensor record is reported as
  `text_sensor_duplicate` (the one class §3a's first bullet does describe) and
  stays exactly where it is — automations on `sensor.hallway_display_text_legacy_copy`
  must be pointed at `text.hallway_display_text`, and the owner can delete the
  old record after the review.

## The other reasons the review can print

The two rows above are what the frozen list holds. The adoption
(`takeover/adopt.py`) can report two further reasons, and neither is part of
the frozen list because neither appears in the parity house:

- `domain_change` — the plan claims the **same unique id under another
  domain**, so the moved legacy record is never served again; the review line
  names the serving entity (e.g. `light.dimmer_1: domain_change (served by
  binary_sensor.hallway_front_door_contact from now on; history and statistics
  do not continue there)`). History does not follow across the domain, which
  is why the line says so.
- `option_disabled` — the entry's options switched that row's entity off (an
  absent option key reads as off, `storage-layout.md` §1), so the record
  survives only while the review is open; the owner decides between the option
  and the record. §3a has **no row** for this reason — it is an open owner
  question of report WP-C.3, and it is never dressed up as `no_plan_row`.

One deliberate omission: a **record the owner had disabled themselves** and no
plan row serves is a standing opt-out, and the review does **not** list it
(`test_e2e.py`'s customised cases lose the intercom-mute row exactly this way,
WP-C.3 review r2 findings 2/3). Nothing is lost — the record is moved and stays
disabled like every other — it is simply not noise the owner already decided.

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

"Not continued" is not a deletion and not a refusal to move: each reported
record is moved to the new entry and stays a registry record there, untouched,
disabled exactly as it was, with its history — the test asserts the record
still exists, on the new entry, after the review names it. Deleting dead
records is the owner's call in the review, never the takeover's.

Other fixture houses carry their own unserved rows (the `legacy_v5` fixture's
EAS, tree and push-counter phantoms, the `upstream_v4` fixture's V1 intercom
output): the C.3 tests pin those lists for their houses. They are the same
`no_plan_row` mechanism, and none of them joins the frozen list — the frozen
list is what the parity house, the one house built from the oracle itself,
must never continue.
