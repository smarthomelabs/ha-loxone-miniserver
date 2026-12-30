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
| `event_websocket_command` | `uuid` **or** `device` (an entity of integration `loxone`), `value` | sent `value` as the command path to `uuid`'s control, unauthenticated | `loxone_miniserver.send_command`: same two ways to name a target, validation per the rules below (uuid exists + value validated — **not** a command allow-list, which no library API provides, K-48), the reply is awaited, and a failure is an error at the caller |
| `event_secured_websocket_command` | the above plus `code` | the same for a control that needs the visualisation password | `loxone_miniserver.send_secured_command`; the code is never logged, never echoed back, never stored |
| `sync_areas` | `create_areas` (boolean, default false) | copied each control's Loxone room onto its device as a Home Assistant area, creating areas only when told to | an **options step**, not a service: `areas` ("create areas for rooms that have none", yes/no, default yes; the step belongs to **B.4**), read by the area rule in `foundation.md` §1.4, which follows the rooms on setup and reload without anyone calling anything. The C.6 compatibility **alias** `loxone.sync_areas` (K-23) runs that same area-sync pass **once**, honouring the call's own `create_areas` field for that run (the entry's `areas` option governs the automatic pass; a call may pass the opposite for its single run — that field is an interface string automations set). The alias owns no logic beyond invoking the `foundation.md` §1.4 pass and reports what it applied; it carries the D11 deprecation like every other alias |
| `reload` | `entry_id` (optional; all entries when absent) | reconnect and re-read everything | **C.6 alias only** (K-23): `loxone.reload` reloads the addressed config entry and owns no logic of its own — `entry_id` names the **legacy** entry id while `legacy_compat` is on (§2: same resolution as the compat events), otherwise a `loxone_miniserver` entry; absent means every entry of the domain. The alias forwards to Home Assistant's own entry reload (the button on the integration page). The new domain has **no service named `reload`** of its own: a service that duplicates the built-in is one more thing to maintain and to get wrong |
| `refresh_token` | none (as installed; C.5's scanner records what real calls pass) | asked the legacy integration to renew its session token | **C.6 alias only** (K-23, owner decision O5 default): `loxone.refresh_token` is a **no-op that returns success**, and the C.5 automation scanner emits a finding pointing the owner at the real story — the new session's supervisor refreshes its own token (library contract, §Lifecycle), so there is nothing left to call. The name leaves with the D11 window like every other alias; no new-domain service by that name exists |
| `enable_sun_automation` / `disable_sun_automation` / `quick_shade` | entity target, restricted to `cover` + `loxone` | the Jalousie sun-automation commands `auto`, `NoAuto`, `shade` | the **sun-automation select entity** (`select.md` §3) is the primary control because it has state; the entity actions stay for existing automations and go through the same command helper |

### Rules for the raw-command actions

* They are the escape hatch for a control the integration does not model, so they must
  stay usable. They are also the only way to send an arbitrary path segment, so:
  admin-only registration, the target must be a control this entry knows (an unknown
  uuid is an error, not a blind send), and the action is a **validated** call: a
  malformed value is a `ServiceValidationError`, not a request to the Miniserver.
* **What "validated" means today (K-48, owner decision O7):** no library
  API exposes a control's command list — neither the contract nor any
  controls module — so the rule reads: **until the library names a list**,
  validation is (a) the uuid exists on this entry and (b) the value is
  validated: path segments well-formed, no credential material, and the
  arguments of the named command parse. A per-control command allow-list
  may replace (b) when the library publishes a list to read; inventing one
  in the integration is forbidden (it would be a protocol table in the
  wrong repository).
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
   takeover data. **Timing, one rule (K-49): the shim lives for one Home
   Assistant minor release after the owner's takeover, then a deprecation
   issue and removal — there is no day-count variant of this rule
   anywhere.** Its payload follows the table below, with NFC credential
   states stripped in one shared place, and the option's help text says it
   exists to buy time and will go away. Fresh entries never see the option
   or the event.

### The compatibility payload contract (E-25)

C.6 must reproduce these shapes because automations read them by key. The
library delivers **one value per uuid** (`subscribe(uuid, …)`, contract v1),
not whole push messages, which is what the legacy map-per-message payload was
built from — hence the per-value rule below.

The key names below are the interface strings C.6 reproduces verbatim; that
they are the strings an install's automations actually read is [I] →
`LC-I.F7-3`, which records one real payload from a running legacy install
(read-only, credential states redacted after capture). Where the record
disagrees, the record wins and this table is corrected; C.6's tests use the
recorded payload.

`loxone_event`, fired only by the shim for a taken-over entry with
`legacy_compat` on:

| Payload key | Type | Value |
|---|---|---|
| `<uuid>` | the value as delivered by Loxone (number, string or JSON value) | **exactly one** key per event, named by the state uuid that carried this value |
| `entry_id` | string | **the legacy entry's id** while `legacy_compat` is on (K-14): the id recorded in the takeover data, **not** the new entry's. The shim fires from the new entry, so sending the new id would silently stop every legacy automation that filters on `entry_id`. `LC-I.F7-3` records, alongside the payload keys, that a real install's triggers really do filter on it |

* One push that carried *n* values arrives as *n* events; an automation
  trigger keyed on one uuid sees exactly what it saw before for that uuid.
* NFC credential state uuids are dropped before any payload is built — the
  **five names of `foundation.md` §10** (`lastcode`, `lasttag`, `events`,
  `lastid`, `nfcLearnResult`, the library's SR-7.1 list). The contract's
  ordering guarantee 5 withholds only three of them at the pinned library,
  and `lastid` joins the contract's own withholding only when **CG-F12-8**
  lands (pending gate), so the shim may not lean on the contract's
  three-name list: **it drops all five at its own boundary**.
* When `show_nfc_user_names` is off, exclude every reader's `lastuser` UUID
  before subscription, case-insensitively, including readers without
  `historyDate`. Do not seed or track the name for `loxone_nfc_auth` either.
* Text-state values are ordinary value streams, so they fire like any other
  uuid — the legacy map carried them too (above). The whole-table pushes are
  the exception: the library delivers a weather or daytimer table as one
  event with its own uuid and entries, not as per-uuid values, so there is no
  single value to name a key after and no `loxone_event` for them. Whether an
  install's automations really read those pushes today is [I] → `LC-I.F7-3`.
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
| `user` | string or null | the `lastuser` text when names are enabled, otherwise null. Also null before a name arrives |
| `code_date` | string | the access/code-change instant as ISO-8601 UTC, falling back to the raw string when unparseable (epoch question open on the library's `LC-A.10-4`) |
| `entry_id` | string | the **legacy** entry's id while `legacy_compat` is on, per the `loxone_event` row above (K-14); present when the firing entity has one |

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

The two outgoing events and both caller-fired events reach the Home Assistant
bus and can be recorded. A caller has already put the code on the bus before
the listener runs. On a secured event with string fields routed to one entry,
raise the entry-scoped warning `legacy_send_secured` before dispatch. Include
no event data or placeholders. Direct the user to the admin action
`loxone_miniserver.send_secured_command`, whose `call_service` event can also
be recorded. Clear the warning on bridge teardown, including entry unload.

**Gate, routing, validation (K-13):** the listeners exist **only while the
entry's `legacy_compat` option is on** — the same switch that fires the
compat events, so a fresh entry never registers them and an entry whose
option is off never hears the bus. (The old wording, "only while no
`loxone` config entry is loaded", contradicted §2's "fresh entries never
see the shim" and left the door open on every entry of every house.) An
inbound `uuid` resolves to **one entry**: a uuid present in two
Miniservers' structures is refused with a logged ambiguity error, never
sent to both. What the listener then does is validated **exactly as §1's
raw-command actions are** — uuid exists on this entry, value per the O7
rule, admin-grade scrutiny despite the unauthenticated bus origin — and it
inherits §1's awaited-reply rule (a reply reporting failure raises into the
firing automation's context, logged). Registered per entry while the option
is on, unsubscribed on unload. Nothing else is on the bus in either direction: a room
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
`async_on_remove`, `foundation.md` §3). They are listed here only so a reviewer does not
mistake them for compatibility surface.

## 4. Repairs

Repair issues are user-facing and only for problems the owner can fix, with
`config_entry_id=entry.entry_id` on every one (2026.11 rule). **Testability
floor (K-58): `ir.async_create_issue` grew the `config_entry_id` parameter in
Home Assistant 2026.11 — the 2026.10 test bed cannot assert it — so every
package that raises or adopts an issue (B.29, the takeover packages) runs
its issue tests against the 2026.11 floor venv (the F.3 switch-over).** The
following five rules are the whole 2026.11 issue contract, quoted from
[D — HA contributors.home-assistant.io/blog/2026/10/28/issue-registry-refresh/]:

* **An entry-scoped issue belongs to its entry.** "You can now link a repair
  issue to the config entry it belongs to, by passing the new `config_entry_id`
  argument … Home Assistant deletes the issue when the config entry is removed,
  just like it does with the devices and entities of the entry." So
  `async_remove_entry` carries **no issue cleanup** for this integration's own
  issues — a package that deletes them there is doing work Home Assistant now
  does, and the takeover's `async_remove_entry` stays token-only. The page's
  one exception does not reach this integration: "a persistent issue that is
  never created again may still need to be deleted in `async_remove_entry` for
  a while" is about an issue "created before that belongs to no entry", and
  every issue here is created with `config_entry_id` from its first commit
  (B.29, C.4), so no unbound issue can exist to hunt down. Three
  consequences the same page spells out: "The config entry must exist.
  Passing an unknown ID raises `HomeAssistantError`" (raise an
  issue only while the entry is in the registry, so a pre-setup failure is a
  `ConfigEntryError`, never an issue for an entry that does not exist yet);
  "Creating an issue that already exists replaces its `config_entry_id`, also
  when you leave `config_entry_id` out" (no code may create one of our keys
  without the argument and thereby unbind it); and "While the config entry is
  disabled, its issues are hidden from **Repairs**" — which is why the takeover
  issues of §4 are raised against the **new** entry, not the disabled legacy
  one.
* **The issue id still has to be unique in the domain.** "When several config
  entries can raise the same kind of issue, put the entry ID in the
  `issue_id`." Every key of the list below is therefore a **prefix** built as
  `<key>_<entry_id>` whenever more than one Miniserver can raise it (more than
  one is supported — C.4's `duplicate_uuid_across_miniservers` issue exists for
  exactly that case). Keys that are structurally hub-bound (`firmware_unsupported`)
  keep the bare spelling only if B.29 proves a second entry cannot collide —
  otherwise suffix the entry id and say so in the translation placeholder, not
  in the key text.
* **Re-checks refresh, they do not delete-and-recreate.** "The new
  `ir.async_refresh_issues` deletes only the stale issues"; wrap the check, not
  the setup — "don't wrap `async_forward_entry_setups`: it does not raise when a
  platform fails or is retried later, so the refresh would delete issues that
  were never checked". B.29's health pass runs inside
  `ir.async_refresh_issues(hass, DOMAIN, issue_id_pattern=…, config_entry_id=…)`
  with a pattern that matches the keys it owns, and the pattern is a constant in
  the issue module so a refresh can never reach another package's keys.
* **What could not be checked is kept, not deleted.**
  "`ir.async_keep_issue(hass, domain, issue_id)` and `IssuesRefresh.async_keep`
  keep issues that you could not check, like those of a device that did not
  answer." A Miniserver that is offline at check time therefore keeps its
  standing issues (certificate, firmware, message-centre) instead of making them
  blink; an issue deferred for an entity that is going away uses
  `ir.async_delete_issue(..., defer_to_refresh=True)`.
* **The refresh runs in the event loop only** ("The refresh API only works in
  the event loop"), which fits §1's rule that the health check is B.29's single
  timer; nothing in a worker thread may refresh.

Legacy-domain issues (an issue whose domain is `loxone`) are **not** covered by
any of this: they belong to another integration's namespace and to the legacy
config entry, so C.3 still clears the dropped `auth_failed` by name — that one
delete is not "manual issue cleanup" of our own issues (the `auth_failed`
ruling above, C.3's adoption step).

The
settled key list for issues this integration raises of its own (E-37):

| Issue | When | Raised by |
|---|---|---|
| `firmware_unsupported` | the Miniserver's firmware is below the supported minimum | B.29. This is the one spelling (the implementing package's); `unsupported_firmware` is retired. **Until CG-F12-6 lands (pending gate), do not wait for the library signal:** the merged `MINIMUM_SUPPORTED_FIRMWARE` is `(7, 0, 0)` at the pinned library while the documented floor is **10.2** [D — library `auth.md` §4.9 / SR-2.3], and the contract names no pre-connect check. The config flow and setup therefore run their **own pre-connect check** through the library's public `meets_minimum_firmware` against a 10.2 floor written in the integration, and raise this repair from it — firmware 7.0–10.1 must land on this repair, not in a reauth loop. When CG-F12-6 lands with the corrected constant, the local floor is deleted in the same change that consumes the library signal |
| `yaml_config_present` | the takeover scan still finds `loxone` platform configuration in `configuration.yaml`; the new domain has no YAML mode | C.3 during adoption — it is the only party that can see a taken-over install's YAML. Never raised for **this** domain on its own: a schema-less integration cannot be YAML-configured and core itself refuses any attempt |

`auth_failed` is **dropped** (E-37). Home Assistant's mechanism for rejected
credentials is the reauth flow, **split by where the failure arrives**
(K-15): during **setup** the integration raises `ConfigEntryAuthFailed`,
which Home Assistant acts on. **At runtime it must not raise** — an
`AuthRequired` event or `ConnectionChanged(AUTH_REQUIRED)` arrives inside a
session callback, and a setup exception raised there does nothing. The
runtime path calls `entry.async_start_reauth(hass)`, which is what
surfaces the reauth flow from a callback, and marks the entry's entities
unavailable until reauthentication finishes. A parallel repair issue would
be a second notification of a thing the UI already forces on the owner; the
legacy `auth_failed` issue id is deleted at adoption like every other legacy
issue.

Problems that are **not** repairs — the owner cannot act on them from the
Issues page, so they are a log line or diagnostics content instead: an
unsupported control type (B.26 lists it in diagnostics), a per-control
unconfirmed-command counter (B.29), and a skipped stale-entry cleanup after a
suspicious structure file (B.25, `foundation.md` §1.3).

New keys from the B/C packages (for example `user_rights`,
`value_link_unconfirmed`, `duplicate_uuid_across_miniservers`,
`takeover_blocked`, `takeover_review`, `takeover_finish`) belong to those
packages and must pass the same user-fixable test. **`user_rights` is
additionally gated on `LC-I.G10-1` (K-47):** a repair claiming insufficient
rights may only be raised once that live check records a *decodable* source
— the library's raw `token_rights` (CG-F12-4, pending gate) with a named
meaning for each part, because the structure file's own `currentUser.userRights`
field is contradictory on real captures. Until the check passes, the rights
picture is diagnostics content, never an issue; if `LC-I.G10-1` comes back
undecodable, the key is dropped rather than guessed at. The message-centre mirror's
issue ids come from the library's own helper (`message_center_issue_id`,
aioloxone, a frozen public name at its main) — this integration does not
invent an id format for message entries. A repair never contains a credential
or a stack trace.

**Who reads a repair.** Every signed-in user can list the active issues with
their placeholders and can read an issue's `data`; only the fix flow needs an
administrator [D core, `components/repairs/websocket_api.py` (2026.11.0)]. And
core adds every issue **id** of the domain to every diagnostics download [D
core, `components/diagnostics/__init__.py` (2026.11.0)]. So an id, a
placeholder and `data` carry no serial, no hardware address inside a uuid
(`hardware_ids.py`) and no list of the owner's automations, entities or groups;
the fix flow's form shows those. The `duplicate_uuid_across_miniservers` id ends
in a keyed digest of the uuid (`duplicate_ids.py`); the key is random per install
and stays in `.storage`, and the ids of 0.3.0 are retired for the whole domain in
`async_setup`, before any entry can offer a download. Its listing carries the
masked uuid only: the control's name and the other entry's title, which can be a
host, are in the form. Open exception: the Message Center mirror's id
is the library's and ends in the entry uuid, which can end in the serial; it
changes with a library release.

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
| Which payload keys a real install's automations see on `loxone_event` and `loxone_nfc_auth` (including `entry_id`), and whether table pushes appear there (§2) | [I] | `LC-I.F7-3` |
| Whether the compatibility event defaults on for taken-over entries | — **decided**: owner decision D11, default on, one minor release then removal (§2) | – |
