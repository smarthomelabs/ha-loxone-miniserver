# valve (WP-B.24)

One control: the irrigation controller, which opens one zone at a time. Sources:
Structure File v17 `Irrigation` p. 85–87. The legacy fork had no valve platform.
Shared rules: `foundation.md`.

## 1. Entity inventory

| Control | Entity | Unique id | Device | Default |
|---|---|---|---|---|
| `Irrigation`, one per configured zone | one valve, name = the zone's own name | `<uuidAction>/zone<id>` | the irrigation control | enabled |

Zone names and durations come from the control's `zones` state: a JSON array of objects
with `id` (starting at zero), `name`, `duration` in seconds, and `setByLogic` when the
duration is driven by logic [D] p. 86. The zone list is parsed once per push; a zone
that disappears from the list has its entity removed by the dynamic-device rules
(`foundation.md` §11), not left as a dead card.

One valve per **zone**, not one per controller: the controller's own state ("which zone
is open") is not something a Home Assistant user wants to open and close.

## 2. Open, closed, opening

The control reports which zone is active [D] p. 86: `currentZone` is `-1` off, `0` =
zone 1, `1` = zone 2, …, `8` = all active. "Irrigation is running when `currentZone` is
not -1" [D] p. 86 — that sentence is the definition of *open* for every zone entity.

| Question | Rule | Evidence |
|---|---|---|
| Is zone *n* open? | `currentZone` equals *n*, or `currentZone` is `8` (all zones) | [D] p. 86 |
| Open zone *n* | `select/<n>` | [D] p. 86: "Activate a zone manually … Activates the zone until stopped" |
| Close zone *n* | `stop` — **and only when this zone is the active one** | [D] p. 86: "Stops running irrigation" |
| Close everything | `select/0` deactivates all (the documented argument `0` in the `select` list) or `stop` | [D] p. 86 |
| Position | none — `reports_position` is false | the control reports a zone index, not a percentage |
| Device class | water | — |

* Closing a zone that is not the active one is a **no-op with an explanation**, not a
  `stop`: sending `stop` while zone 3 is running because the owner pressed "close" on
  zone 1 shuts off the irrigation the owner did not touch. The error text names the
  zone that is actually running.
* `select/<n>` runs **until stopped**, so this entity is not the timer. The configured
  per-zone duration (`duration`, seconds, from `zones` [D] p. 86) is an attribute;
  changing it is the `setDuration/<zone ID>=<seconds>` command, which is an
  **action** (`services-and-events.md`), not a valve feature — the valve domain has no
  "set how long" concept.
* Device class `water` and a `mdi:water` icon come from the platform's own defaults and
  `icons.json`; nothing hard-codes an icon on the entity.

## 3. Rain awareness

The control reports why it may refuse to start [D] p. 85–86: `rainActive`,
`expectedPrecipitation`, `maxExpectedPrecipitation` ("when expected precipitation
exceeds this value irrigation will not start when triggered by automatic rule or
logic") and `rainTime` ("total seconds it was raining in the last 24 hours").

* `rainActive` is an attribute on every zone entity — the owner's first question when a
  zone refuses to start.
* Starting "normally" (`start`) obeys the rain rules; `startForce` ignores them
  [D] p. 86. **The valve's open action uses `select/<zone>`** (a manual zone selection),
  so the rain logic for automatic starts is not bypassed by a dashboard tap. The two
  whole-system commands (`start`, `startForce`) are actions
  (`services-and-events.md`), and `startForce` is the kind of command that belongs
  behind an explicit call, not a button next to "open".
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
| `select/<n>` per-zone activation and `stop` semantics on hardware | [D] + confirm | `LC-R.5a-3` (same irrigation/valve command family as ventilation stop: both are "does this documented word behave as documented") |
| Whether `currentZone` 8 ("all active") is reachable on the owner's controller | [I] | `LC-R.5a-10` |
| Whether a zone valve should also expose the duration as a number entity | [I] | `LC-R.5a-11` |

## 6. Improvements

* **Per-zone valves instead of one opaque "irrigation" switch.** The legacy fork exposed
  irrigation as nothing at all; a switch-shaped version would have hidden which zone is
  running and would have allowed "off" to mean "stop the zone someone else started".
* **Close is guarded** by the active-zone check, so one owner action cannot stop a zone
  the action did not name.
* **Rain logic respected by default**: the dashboard path uses the documented manual
  selection, and the force command stays an explicit action.
* **Zone names from the control** (`zones[].name`), not "Zone 1"/"Zone 2" invented by the
  integration — and they are entity names, so the owner can rename them in the registry.
* **Dynamic zone list**: adding a zone in Loxone Config adds an entity after a reload;
  removing one removes the entity, instead of leaving an orphan that errors forever.
