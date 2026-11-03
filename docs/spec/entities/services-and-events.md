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
| `sync_areas` | `create_areas` (boolean, default false) | copied each control's Loxone room onto its device as a Home Assistant area, creating areas only when told to | an **options step**, not a service: `areas` ("create areas for rooms that have none", yes/no, default yes; the step belongs to **B.4**), read by the area rule in `foundation.md` §1.4, which follows the rooms on setup and reload without anyone calling anything. The C.6 compatibility **alias** `loxone.sync_areas` runs that same sync honouring the option — it owns no service and no logic of its own — and carries the D11 deprecation like every other alias |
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
3. For taken-over entries only, a compatibility event that keeps the name
   `loxone_event`. **Default: on** — owner decision D11 (E-24): taken over with
   the option `legacy_compat` set to on, available only on entries that carry
   takeover data, one minor release, then a deprecation issue and removal. Its
   payload follows the table below, with NFC credential states stripped in one
   shared place, and the option's help text says it exists to buy time and
   will go away. Fresh entries never see the option or the event.

### The compatibility payload contract (E-25)

C.6 must reproduce these shapes because automations read them by key. The
library delivers **one value per uuid** (`subscribe(uuid, …)`, contract v1),
not whole push messages, which is what the legacy map-per-message payload was
built from — hence the per-value rule below.

The key names below are the interface strings C.6 reproduces verbatim; that
they are the strings an install's automations actually read is [I] →
`LC-F.7-3`, which records one real payload from a running legacy install
(read-only, credential states redacted after capture). Where the record
disagrees, the record wins and this table is corrected; C.6's tests use the
recorded payload.

`loxone_event`, fired only by the shim for a taken-over entry with
`legacy_compat` on:

| Payload key | Type | Value |
|---|---|---|
| `<uuid>` | the value as delivered by Loxone (number, string or JSON value) | **exactly one** key per event, named by the state uuid that carried this value |
| `entry_id` | string | the config entry owning the connection (legacy automations filter on it) |

* One push that carried *n* values arrives as *n* events; an automation
  trigger keyed on one uuid sees exactly what it saw before for that uuid.
* NFC credential state uuids (`lastcode`, `lasttag`, `events`) are dropped at
  the library boundary and cannot enter this payload (the library's contract
  guarantee 5, and its `CREDENTIAL_STATES` list, as published at its main);
  the legacy payload did carry them, so this is the one place where the shim
  is deliberately **not** faithful, and it is the reason the option exists at
  all rather than as a permanent shim.
* Text-state values are ordinary value streams, so they fire like any other
  uuid — the legacy map carried them too (above). The whole-table pushes are
  the exception: the library delivers a weather or daytimer table as one
  event with its own uuid and entries, not as per-uuid values, so there is no
  single value to name a key after and no `loxone_event` for them. Whether an
  install's automations really read those pushes today is [I] → `LC-F.7-3`.
* No envelope keys: the transport keepalive is a bare binary header the
  library never surfaces as a value [D] (contract: identifiers 0, 1 and 6 are
  transport-level), so it fires nothing. The keepalive **state** uuid is a
  value stream and fires like any other uuid, which is what an automation
  keyed on it saw. The shim adds no key the library did not deliver.

`loxone_nfc_auth`, fired per authentication on a reader (never for the
baseline value seen right after (re)connecting):

| Payload key | Type | Value |
|---|---|---|
| `uuid` | string | the reader's action uuid |
| `name` | string | the reader's control name |
| `user` | string or null | the `lastuser` text (the who); null when no user was received yet |
| `code_date` | string | the access/code-change instant as ISO-8601 UTC, falling back to the raw string when unparseable (epoch question open on the library's `LC-A.10-4`) |
| `entry_id` | string | owning config entry (present when the firing entity has one) |

Never `lastcode`, `lasttag` or `events` [O] `F#21` (credential half; the date
format question is open on the library's `LC-A.10-4`) — the stripping lives in
one function that backs this event and the NFC event entity alike, so the shim
cannot be less safe than the new path. The bus event is superseded by the NFC
access **event entity** (`event.md` §3), which adds granted/denied from the
documented history-entry types; for taken-over entries it stays available
under `legacy_compat` (default on, D11) with exactly the payload table above.

### Inbound events the shim listens for

These are events **owners fire** (YAML, automations) that the legacy
integration listened to — they belong to the interface, unlike §3:

| Event type | Payload keys | What the shim does |
|---|---|---|
| `loxone_send` | `uuid` (string), `value` (string) | sends `value` as the command path to `uuid` through the normal command path; uuids not present in this Miniserver's structure are refused; no read-back is requested, so the result is honestly unverified — but a reply that reports failure raises, which the legacy fire-and-forget never did |
| `loxone_send_secured` | `uuid`, `value`, `code` (string — the visualisation password: never logged, never echoed, never stored) | the same through the secured path |

Listened to only while no `loxone` config entry is loaded (the legacy
integration's own listeners win otherwise), registered per entry, unsubscribed
on unload. Nothing else is on the bus in either direction: a room
controller's heating/cooling demand was never a bus event in the legacy
domain — it was an internal dispatcher signal (§3), which nothing outside
the integration could subscribe to — so there is nothing for the option to
keep. Home Assistant already shows the same fact natively as the climate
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

Repair issues are user-facing and only for problems the owner can fix, with
`config_entry_id=` on every one (2026.11 rule). The settled key list for
issues this integration raises of its own (E-37):

| Issue | When | Raised by |
|---|---|---|
| `firmware_unsupported` | the Miniserver's firmware is below the supported minimum | B.29, from the library's firmware/`LoxoneUnsupportedError` signal. This is the one spelling (the implementing package's); `unsupported_firmware` is retired |
| `yaml_config_present` | the takeover scan still finds `loxone` platform configuration in `configuration.yaml`; the new domain has no YAML mode | C.3 during adoption — it is the only party that can see a taken-over install's YAML. Never raised for **this** domain on its own: a schema-less integration cannot be YAML-configured and core itself refuses any attempt |

`auth_failed` is **dropped** (E-37). Home Assistant's mechanism for rejected
credentials is the reauth flow: the library reports the auth failure
(`AUTH_REQUIRED` / `LoxoneAuthError`), the integration raises
`ConfigEntryAuthFailed`, the UI offers reauthentication. A parallel repair
issue would be a second notification of a thing the UI already forces on the
owner; the legacy `auth_failed` issue id is deleted at adoption like every
other legacy issue.

Problems that are **not** repairs — the owner cannot act on them from the
Issues page, so they are a log line or diagnostics content instead: an
unsupported control type (B.26 lists it in diagnostics), a per-control
unconfirmed-command counter (B.29), and a skipped stale-entry cleanup after a
suspicious structure file (B.25, `foundation.md` §1.3).

New keys from the B/C packages (for example `user_rights`,
`value_link_unconfirmed`, `duplicate_uuid_across_miniservers`,
`takeover_blocked`, `takeover_review`, `takeover_finish`) belong to those
packages and must pass the same user-fixable test. The message-centre mirror's
issue ids come from the library's own helper (`message_center_issue_id`,
aioloxone, a frozen public name at its main) — this integration does not
invent an id format for message entries. A repair never contains a credential,
a serial beyond what the owner already sees on the device page, or a stack
trace.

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
| Which payload keys a real install's automations see on `loxone_event` and `loxone_nfc_auth`, and whether table pushes appear there (§2) | [I] | `LC-F.7-3` |
| Whether the compatibility event defaults on for taken-over entries | — **decided**: owner decision D11, default on, one minor release then removal (§2) | – |
