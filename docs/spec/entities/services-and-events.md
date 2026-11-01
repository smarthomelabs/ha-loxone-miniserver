# Services, events and internal signals

What the legacy `loxone` domain exposed to automations and YAML, and what the new
integration must either honour through a compatibility shim (C.6) or replace with a
documented better thing. Packages: B.28 (new actions), C.6 (compatibility shims).

Interface names are stated exactly, because an owner's existing automation calls them
by string. Nothing in this file is a licence to keep a bad behaviour: the shim's job is
to keep the *name* working while the new integration does the right thing underneath.

## 1. Legacy services (domain `loxone`)

| Service | Fields | What it did | What replaces it |
|---|---|---|---|
| `event_websocket_command` | `uuid` **or** `device` (an entity of integration `loxone`), `value` | sent `value` as the command path to `uuid`'s control, unauthenticated | `loxone_miniserver.send_command`: same two ways to name a target, but the command is **validated against the control's documented command list** when one exists, the reply is awaited, and a failure is an error at the caller |
| `event_secured_websocket_command` | the above plus `code` | the same for a control that needs the visualisation password | `loxone_miniserver.send_secured_command`; the code is never logged, never echoed back, never stored |
| `sync_areas` | `create_areas` (boolean, default false) | copied each control's Loxone room onto its device as a Home Assistant area, creating areas only when told to | an **options-flow step**, not a service: areas follow the rooms automatically on setup and reload; a "sync" service only exists because the automatic version did not happen |
| `reload` | `entry_id` (optional; all entries when absent) | reconnect and re-read everything | Home Assistant's own reload (a button on the integration page) — no service; a service named `reload` that does what the built-in does is one more thing to maintain and to get wrong |
| `enable_sun_automation` / `disable_sun_automation` / `quick_shade` | entity target, restricted to `cover` + `loxone` | the Jalousie sun-automation commands `auto`, `NoAuto`, `shade` | the **sun-automation select entity** (`select.md` §3) is the primary control because it has state; the entity actions stay for existing automations and go through the same command helper |

### Rules for the raw-command actions

* They are the escape hatch for a control the integration does not model, so they must
  stay usable. They are also the only way to send an arbitrary path segment, so:
  admin-only registration, the target must be a control this entry knows (an unknown
  uuid is an error, not a blind send), and the action is a **validated** call: a
  malformed value is a `ServiceValidationError`, not a request to the Miniserver.
* The reply is awaited. `Code 200` is not success; the action raises when the
  Miniserver reports a failure, so an automation can branch on it.
* Nothing about the session (token, password) appears in the action's parameters,
  result or logs.
* The legacy field names `uuid`, `device`, `value`, `code` are kept in the shim so an
  existing YAML call keeps working; the new actions use clearer names and accept the old
  ones as aliases for the deprecation period, with a repair issue pointing at the
  rename.

## 2. Legacy events (fired on the Home Assistant bus)

### `loxone_event`

The legacy behaviour: **every** state message from the Miniserver was re-published on the
bus as `loxone_event`, payload = the whole `{uuid: value}` map plus the config entry id.
Unconditionally, for every installation, including text states and the NFC keypad's
credential states.

Why it cannot stay:

* it is an unfiltered firehose — every push, several times a second in a busy house;
* the payload contains `lastcode`/`lasttag` values, which are credential material
  (`foundation.md` §10) and land in every automation trace and every `event_log`
  integration that was set up to record events;
* its "schema" is "whatever the Miniserver sent", so no automation can rely on it,
  and every consumer had to parse raw uuids.

The new integration's answer, in this order:

1. **Event entities** (`event.md`) for the things that are actually events: doorbell,
   NFC access, button press, tracker line, alarm level, notification. Automations
   trigger on a named entity with a typed payload.
2. A **diagnostic-only** subscription for debugging, off by default, whose payload is
   redacted before it leaves the integration.
3. For taken-over entries only, an **opt-in** compatibility event that keeps the name
   `loxone_event`: it is enabled by an entry option (default off), its payload is the
   message with NFC credential states stripped and the `entry_id` preserved, and the
   option's help text says it exists to buy time and will go away. New installs never
   see it.

### `loxone_nfc_auth`

Fired per keypad authentication with the control identity, the **user** (from the
keypad's `lastuser` state) and the code-change timestamp; never `lastcode`/`lasttag`
[O] `F#21`. Replaced by the NFC access **event entity** (`event.md` §3), which adds
granted/denied from the documented history-entry types. The legacy bus event stays
available under the same opt-in option for taken-over entries, with the same
credential-stripping guarantee — the strip is in one place, so the shim cannot
accidentally be less safe than the new path.

### Other bus events

None. A room controller's heating/cooling demand was never a bus event in the
legacy domain — it was an internal dispatcher signal (§3), which nothing outside
the integration could subscribe to — so there is nothing for the opt-in switch
to keep. Home Assistant already shows the same fact natively as the climate
entity's action (heating / cooling / idle, `climate.md` §1.5).

## 3. Internal signals (not an interface)

The legacy integration used internal dispatcher signals: a per-(entry, uuid) signal for
state fan-out, an entry-scoped signal carrying whole messages (for the text and weather
tables, whose values do not arrive under a single uuid), and a per-room signal for the
climate demand. They are **implementation details, not an interface**: nothing outside
the integration may subscribe to them, they are namespaced by config entry id, and the
rewrite is free to replace the mechanism (per-uuid subscriptions through
`async_on_remove`, `foundation.md` §4). They are listed here only so a reviewer does not
mistake them for compatibility surface.

## 4. Repairs

Repair issues are user-facing and only for problems the owner can fix. Legacy
translation keys the new integration keeps (with `config_entry_id=`):

| Issue | When |
|---|---|
| `yaml_config_present` | the integration is configured in YAML, which is no longer supported |
| `auth_failed` | the credentials were rejected → the reauth flow is offered |
| `unsupported_firmware` | the Miniserver's firmware is below the supported minimum |

New ones belong to B.29. A repair never contains a credential, a serial beyond what the
owner already sees on the device page, or a stack trace.

## 5. Legacy object ids that YAML may still reference

Automations and `configuration.yaml` files reference entities and groups by string. Two
families matter for a takeover:

* **Auto-created groups.** The legacy integration created Home Assistant groups from
  Loxone groups when the (pre-option) behaviour was on. Auto-created groups are
  deprecated in Home Assistant, and the rewrite creates none: the Loxone room becomes the
  device's **area**, and an owner who wants a group makes one. Taken-over entries that
  had them get a repair issue listing the affected group names and the area that replaces
  each, and nothing more — deleting an owner's automation silently is not an upgrade.
* **Shared state attributes.** Legacy entities carried `uuid`, `state_uuid`, a
  `device_type` label (`Sensor analog`, `digital_sensor`, `TimeSwitch`, `analog`,
  `RoomController`, `presence`, `smoke`, `WindowMonitor`, …, see
  `storage-layout.md` §2), `room`, `category` and `platform`. The rule lives in
  one place — `foundation.md` §8: the first five stay on every entity (the
  `device_type` labels of §9 frozen verbatim), and `platform` is the single
  attribute not reproduced, because the entity's own domain says the same
  thing. If an owner's automation reads `platform` directly, that is a report
  to handle case by case — not a reason to keep it for everyone.

## 6. Improvements

* **An opt-in instead of a firehose.** The single change most visible in the log volume
  and in the credential story: nothing is broadcast about a house by default.
* **Credential stripping in one place**, so the legacy name and the new entity share the
  same guarantee instead of each path remembering it.
* **Actions that fail loudly.** A raw command that the Miniserver rejects now raises, so
  an automation notices; the legacy version returned after firing the request away.
* **Areas over a sync service**: the mapping is derived at setup and on reload, so an
  owner never has to remember to call something after changing Loxone Config.
* **No duplicate of the built-in reload**, and no service that can only be called by
  someone who read the source to find it.
* **Every legacy name has a migration story** in this file: kept, aliased with a repair
  issue, or replaced by a named entity — never silently dropped.

## 7. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Which legacy services an installed automation actually calls | [R] | C.5's automation scanner answers this, not the Miniserver |
| Whether a raw command's failure is observable in the reply for every command family | [D] + confirm | `F#27` (the `Code 200` caveat) |
| Whether the compatibility event should default on for taken-over entries | [I] | `LC-R.5a-11` (owner decision bundle) |
