# valve (WP-B.24)

One control: the irrigation controller, which opens one zone at a time. Sources:
Structure File v17 `Irrigation` p. 85–87. The previously installed integration had
no valve platform. Shared rules: `foundation.md`.

> **Library dependency.** The zone decode and every command builder live in
> aioloxone's irrigation family, whose behaviour spec is
> `docs/spec/controls/irrigation.md` at library `main` (WP-F.12 wrote it before
> any implementation, precisely so this file could not invent the family's
> rules). Every library name below is that file's frozen public name:
> decoders `irrigation_active_zone`, `irrigation_is_running`,
> `irrigation_zone_records` (records of type `IrrigationZone`); constants
> `IRRIGATION_IDLE_ZONE`, `IRRIGATION_ALL_ZONES`, `IRRIGATION_MAX_ZONES`,
> `IRRIGATION_SELECT_OFF`, `IRRIGATION_SELECT_ALL`; builders `command_start`,
> `command_start_force`, `command_stop`, `command_select`,
> `command_select_all`, `command_select_off`, `command_set_duration`,
> `command_set_durations`; and the single flip helper
> `irrigation_select_segment`. They are **pending lane**: the interface
> snapshot has no `controls/irrigation.pyi` yet and no wave-2 row owns
> `src/aioloxone/controls/irrigation.py` (WP-F.12's report files that missing
> lane row as an owner/queue item). B.24 starts when that module lands under
> these names. This file defines the *entity behaviour*; the library owns the
> builders and the `select` id base.

## 1. Entity inventory and zone numbering

| Control | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `Irrigation`, one per configured zone | one valve, name = the zone's own name | `<uuidAction>/zone<id>` | the irrigation control | enabled |

**Zone id**, written *z* in this file, is the zero-based `id` from the control's
`zones` state: a JSON array of objects with `id` (starting at zero), `name`,
`duration` in seconds, and `setByLogic` when the duration is driven by logic
[D] p. 86, decoded by the library's `irrigation_zone_records`. That zero-based
id is the integration's **only** zone numbering: it names the unique id
(`zone0` is the first zone), it is what `irrigation_active_zone` reports, and
every other zone number is derived from it. **Zone ids run 0 to
7**: `currentZone` value `8` means "all zones together" — the library's
`IRRIGATION_ALL_ZONES`, next to `IRRIGATION_IDLE_ZONE` (−1, not running) and
`IRRIGATION_MAX_ZONES` (the number of zone slots the state can name) — not a
ninth zone [D] p. 86, so a `zones` entry with id 8 or above is skipped with
one log line rather than turned into a valve that can never be the active
zone. Zone ids are an **enumeration**: the builders refuse an id outside
`0 … IRRIGATION_MAX_ZONES - 1` (and, once the `zones` state has arrived, an id
it does not name) before anything reaches the wire (aioloxone
`controls/irrigation.md` §Argument classes). The unique
id suffix `/zone<id>` is a **new** id (the legacy had no valve entity at all)
for the new-id table of `storage-layout.md` §3 — registered verbatim by the
ids owner (WP-F.7). The zone list is parsed once per push; a zone that
disappears from the list has its entity removed by the dynamic-entity rules
`foundation.md` §1.3 and the stale-device behaviour B.25 implement, not left
as a dead card.

Three numberings exist around this control and implementers must not mix them
up: the Structure File names zones for people one-based ("Zone 1" is what the
first entry of `zones` will be called in the app), `zones[].id` and
`currentZone` are zero-based, and the `select` command takes its own argument
list (§2). Only *z* is used in entity ids, states and code, and the entity
layer never learns the third numbering: it calls `command_select(z)` and the
shift lives in `irrigation_select_segment`, the library's single flip point
(aioloxone `controls/irrigation.md` §The `select` base).

One valve per **zone**, not one per controller: the controller's own state ("which zone
is open") is not something a Home Assistant user wants to open and close.

## 2. Open, closed, opening

`currentZone` names the active zone in the same zero-based numbering as
`zones[].id`: `-1` means none, `0` is the first zone (the document labels it
"Zone 1"), `1` the second, …, `8` means all zones are active together
[D] p. 86. "Irrigation is running when `currentZone` is not -1" [D] p. 86 —
that sentence is the definition of *open* for every zone entity.

The `select` command does **not** take *z* directly. Its documented argument
list is `0 - Deactivate all`, then the individual zones, then
`9 - Activate all` [D] p. 86: an argument space in which `0` is already taken
by a whole-system action while `currentZone` counts zones from 0, so the
section is internally inconsistent about the id base. The library's adopted
reading is that `select` runs **one ahead** of the `currentZone` numbering:
opening the zone with id *z* sends **`select/{z+1}`** through
`command_select(z)` [I], and the +1 exists in exactly one place,
`irrigation_select_segment`, with the two specials held by the constants
`IRRIGATION_SELECT_OFF` (0) and `IRRIGATION_SELECT_ALL` (9) (aioloxone
`controls/irrigation.md` §The `select` base).

**One id for this question, and it is the library's.** `LC-F.12-1` (aioloxone
`LIVE-CHECKS.md`) settles the base on hardware — "which `select` argument opens
zone 1", and with it whether `setDuration` shares the `zones` id base — because
the rule lives in the library file, not here. This repository's earlier draft
carried the same question as `LC-R.5a-17`; that entry is **retired in favour
of `LC-F.12-1`**, and no rule, test or report cites the old id or mints a third
one. The ventilation stop check `LC-R.5a-3` is a different control and cannot
answer it.

| Question | Rule (*z* = the zone's zero-based id) | Evidence |
|---|---|---|
| Is this zone open? | `irrigation_active_zone(currentZone)` equals *z*, or is `IRRIGATION_ALL_ZONES` (all at once); a **missing** `currentZone` is unknown, never "stopped" (`irrigation_is_running` says the same) | [D] p. 86 |
| Open this zone | `command_select(z)` → `select/{z+1}` | [D] p. 86: "Activate a zone manually … Activates the zone until stopped"; the id→argument mapping [I] → `LC-F.12-1` |
| Close this zone | `command_stop()` → `stop` — **and only when this zone is the active one** | [D] p. 86: "Stops running irrigation" |
| Close everything | `stop`; `command_select_off()` → `select/0` (deactivate all) is an explicit whole-system action — **deferred**: no irrigation action is registered in 1.0 (B.28 owns actions; if these are ever added they are specified in `services-and-events.md` then) — and never a valve command. Its counterpart `command_select_all()` → `select/9` is deferred the same way | [D] p. 86 |
| Position | none — `reports_position` is false | the control reports a zone index, not a percentage |
| Device class | water | — |

* `select/0` (`command_select_off()`) is **never** "close the first zone": it
  deactivates every zone. A per-zone valve only ever sends `command_select(z)`
  and `command_stop()`, so the first zone's id (`0`) cannot collide with it.
* Closing a zone that is not the active one is a **no-op with an explanation**, not a
  `stop`: sending `stop` while zone 3 is running because the owner pressed "close" on
  zone 1 shuts off the irrigation the owner did not touch. The error text names the
  zone that is actually running.
* **All zones running (`currentZone` = 8):** every zone reads open, and "close" on
  any one of them is **refused with an explanation** — `stop` stops the whole
  controller, which would close seven zones the tap did not name. The error
  names the all-zones run and points at the explicit whole-system stop action;
  it never sends.
* `select/<n>` runs **until stopped**, so this entity is not the timer. The configured
  per-zone duration (`duration`, seconds, from `zones` [D] p. 86) is an attribute;
  changing it would be `command_set_duration(z, seconds)` →
  `setDuration/{id}={seconds}`, on the zero-based `zones` id space (the id base
  `LC-F.12-1` settles together with `select`) — deferred
  with the other whole-system actions above, and in any case an action, not a
  valve feature: the valve domain has no "set how long" concept.
* Device class `water` and a `mdi:water` icon come from the platform's own defaults and
  `icons.json`; nothing hard-codes an icon on the entity.

## 3. Rain awareness

The control reports why it may refuse to start [D] p. 85–86: `rainActive`,
`expectedPrecipitation`, `maxExpectedPrecipitation` ("when expected precipitation
exceeds this value irrigation will not start when triggered by automatic rule or
logic") and `rainTime` ("total seconds it was raining in the last 24 hours").

* `rainActive` (decoded by the shared `digital_value_is_on`, no irrigation-specific
  rule) is an attribute on every zone entity — the owner's first question when a
  zone refuses to start.
* Starting "normally" (`command_start()` → `start`) obeys the rain rules;
  `command_start_force()` → `startForce` ignores them [D] p. 86. **The valve's open
  action uses `command_select(z)`** (a manual zone selection), so the rain logic for
  automatic starts is not bypassed by a dashboard tap. The two whole-system commands
  are deferred like the rest (§2) — and `startForce` is the kind of command that
  would belong behind an explicit admin call, never a button next to "open".
* The rain states are attributes, not extra sensor entities on the same device, unless
  the owner asks: the same number twice on one device is a smell (see `sensor.md` §6).
  Whether they deserve their own sensors is a naming decision the owner makes once
  (`LC-R.5a-11`).

## 4. State, not assumption

* Opening a zone does not paint the valve as open. The state changes when `currentZone`
  says so, and the command's reply is awaited; a rejected command is a translated error
  at the caller.
* The Miniserver pushes `currentZone` again when the run ends, so a valve that stopped
  by itself becomes closed without a timer in the integration.
* A control whose `zones` state has not arrived yet makes its zone entities unavailable:
  without the zone list there is no id to select, and a guessed `select/0` would
  deactivate everything.

## 5. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| The `select/{z+1}` id→argument mapping, per-zone activation, `stop` semantics and the `setDuration` id base on hardware | [D] + confirm | `LC-F.12-1` — the **one** id for this question (library-owned: aioloxone `controls/irrigation.md` §The `select` base, flip helper `irrigation_select_segment`; only hardware lines up the zone ids, `currentZone` and the `select` argument list). This repository's `LC-R.5a-17` is retired in its favour; `LC-R.5a-3` is the ventilation `stop` check and cannot answer it |
| Whether `currentZone` 8 ("all active") is reachable on the owner's controller | [I] | `LC-R.5a-10` |
| Whether a zone valve should also expose the duration as a number entity (deferred with the actions) | [I] | `LC-R.5a-11` |

## 6. Improvements

* **Per-zone valves instead of one opaque "irrigation" switch.** The previously
  installed integration exposed irrigation as nothing at all; a switch-shaped version would have hidden which zone is
  running and would have allowed "off" to mean "stop the zone someone else started".
* **Close is guarded** by the active-zone check, so one owner action cannot stop a zone
  the action did not name.
* **Rain logic respected by default**: the dashboard path uses the documented manual
  selection, and the force command stays an explicit action.
* **Zone names from the control** (`zones[].name`), not "Zone 1"/"Zone 2" invented by the
  integration — and they are entity names, so the owner can rename them in the registry.
* **Dynamic zone list**: adding a zone in Loxone Config adds an entity after a reload;
  removing one removes the entity, instead of leaving an orphan that errors forever.
