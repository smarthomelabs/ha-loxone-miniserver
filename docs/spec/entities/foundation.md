# Shared entity behaviour

Rules every platform inherits. Package **B.5** implements them once (entity
base, registry, devices, unique ids); platform packages only add what is
specific to their domain.

## 1. Identity

### 1.1 Unique ids — frozen (takeover)

A takeover keeps the existing entity registry entries, so every unique id
string below must be reproduced byte for byte. Nothing here is prefixed with
the Miniserver serial except the hub diagnostics, which have no control uuid to
use.

| Shape | Used by | Notes |
|---|---|---|
| `<uuidAction>` | The main entity of a control, and any entity whose value stream *is* the control address | `SF17 p. 15`: every control has one action uuid |
| `<state uuid>` | An entity whose value arrives on a named state stream (`TextState` text, notifications, room-controller and ventilation sub-readings) | The state uuid is itself a Loxone uuid |
| `<sub-control uuidAction>` | A control that is a sub-control in Loxone's own tree: a lighting-controller **circuit**, a nested tracker sensor list | The sub-control's own action uuid — Loxone spells circuits `<controller uuid>/AI<n>` — **not** the parent controller's uuid and not one of its state uuids. [D] every (sub-)control carries its own action uuid (`SF17 p. 15`) |
| `<uuidAction>/mute`, `/bell`, `/answer`, `/scene`, `/sun-auto`, `/up`, `/down` | Sub-entities of one control | Intercom mute/bell/answer, RGB scene select, sun-automation select, rocker sides |
| `<uuidAction>_override` | The room-controller comfort-override switch | Underscore, not slash: reproduce exactly |
| `<uuidAction>-code_date`, `-history_date`, `-device_state` | NFC reader diagnostics | |
| `<contact uuid>-window`, `-state`, `-lock` | Window-contact binary sensor, position sensor, lock sensor | Keyed on the **contact's** uuid, never on the reporting monitor's `uuidAction` — monitors share contacts, a monitor-keyed id would duplicate entities (`binary_sensor.md` §4); the device rule is one device per contact (§1.2) |
| `<light-controller uuid>-<mood id>` | One scene per light-controller mood | Mood id as it appears in the mood list (usually a decimal string) |
| `<serial>-loxone_keep_alive_sensor_uuid` | Hub: last state message received | |
| `<serial>-loxone_software_version_uuid` | Hub: firmware version | |
| `<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound` | Hub: message rate | the id suffix is `inbound`/`outbound`, not the display direction |

Any new entity the legacy code never had (access reads, camera, weather,
notifications, health) picks a **new** suffix and registers it in the new-id
table of `storage-layout.md` §3 before the package builds it, so it can never
collide with a frozen shape and no second spelling can appear.

### 1.2 Devices — frozen values, migrating namespace, improving content

* One device per control. The new integration always registers
  `(loxone_miniserver, <uuidAction>)`, and the hub as
  `(loxone_miniserver, <serial>)`. [D] the control uuid is the only stable
  per-control id. **The frozen part is the value, not the namespace**: the
  takeover rewrites the legacy identifier `(loxone, x)` in place to
  `(loxone_miniserver, x)` with `async_update_device(new_identifiers=…,
  new_config_entry_id=…)` — the device id, its area and its labels survive
  the rename (`storage-layout.md` §2/§4). Device automations written under
  the legacy `loxone` domain do **not** survive it: Home Assistant resolves
  them through that integration's trigger module, so they are explicit
  scanner findings (C.5), not something the rename keeps. Identifiers from
  other domains on the same device are kept: the rewritten set is the
  legacy-domain member plus every foreign one.
* **A device info is a dataclass, not a mapping** — HA 2026.11: "`DeviceInfo`
  and `ChildDeviceInfo` are no longer `TypedDict`s. They are dataclasses with
  typed fields, which are read and written as attributes."
  [D — HA `contributors.home-assistant.io/blog/2026/10/13/device-info-class/`]
  Every device info here is built as `DeviceInfo(...)` and read or written with
  attributes (`info.sw_version = …`, `name = info.name`), never as
  `DeviceInfo({...})` (raises `TypeError`) and never through `info["name"]`,
  `.get(...)`, `.update(...)` or `.copy()` — those keep working only as a
  compatibility layer on their way out, and a key that is not a field
  (`config_entry_id`, for one) raises.
* **An unset device field reads `UNDEFINED`, not `None`** — "Reading a field
  which has not been set returns `UNDEFINED`, where `.get()` returned `None`"
  and "Note that `UNDEFINED` is truthy, so test it explicitly" (same source).
  So a rule that means "this device info says nothing about X" tests
  `is UNDEFINED`, an
  assignment of `UNDEFINED` clears a field again, and a test asserts
  `is UNDEFINED` — never `is None` and never `not info.<field>`
  (`via_device_id=None` *removes* the via link; it is a value, not an absence).
  Only the set fields reach the device registry, which is what lets a sub-entity
  leave the shared device's name and model alone (§1.2's sub-entity rule).
  Wherever a device info is stored, sent in event data or put in diagnostics, it
  is serialised with `device_info.as_dict()` (set fields only). A `DeviceInfo`
  already in hand is registered with `async_get_or_create_from_info(...)` and a
  `ChildDeviceInfo` with `async_get_or_create_child_from_info(...)` — never by
  unpacking one into `async_get_or_create`. The deprecated fields (`via_device`,
  `default_manufacturer`, `default_model`, `default_name`, `created_at`,
  `modified_at`) are never used. **Heads-up for the next floor:** the
  sentinel's own name is on the move — "As of Home Assistant Core 2026.12, the
  `UNDEFINED` and `UndefinedType` helpers are deprecated in favor of just
  `Undefined`" [D — HA
  contributors.home-assistant.io/blog/2026/11/01/undefined-helper/]. The rule is
  *test identity with the undefined sentinel*, never truthiness, so that floor
  bump renames one identifier here and in the assertions and nothing else
  moves.
* The hub device is created before the platforms are set up; every control
  device links to it with `via_device_id`. A device never links to itself.
  The hub carries `serial_number` (the serial, pinned below) and
  `configuration_url` (the Miniserver's own web address) and registers
  **no MAC or IP connection** — owner decision O1 (carrying Q2's default:
  no MAC). The reason, corrected 2026-11-03 (K-18): Home Assistant never
  writes a device connection from discovery traffic — its DHCP matcher only
  *reads* the connections an integration already registered — so a
  registered MAC would be this integration's own unverifiable claim about a
  network interface, and a wrong connection merges unrelated devices while a
  missing one merges nothing. Entry matching does not need it: the entry is
  matched by serial, and DHCP discovery of the Miniserver runs through the
  config flow on the `504F94*` matcher, not through device connections. (If
  the owner reverses O1, both agent skills' connection rules must be updated
  with it — owner patches, WP-G.12.)
* Window-monitor contacts are devices in their own right: **one device per
  contact**, keyed by the contact's own uuid and named after the contact —
  unless the contact shares its uuid with a real control, whose device it
  then uses (`binary_sensor.md` §4). Every other sub-entity (meter register,
  presence sub-sensor, ventilation reading) attaches to its **parent
  control's** device and passes the parent's name and type, so a sub-sensor
  registered first cannot rename or re-model the shared device.

#### Child devices — **owner decision I-D1** (**ruled by the owner 2026-11-05**)

Home Assistant distinguishes the parts of one product from products that talk
to each other: "The two ends of a `via_device` link are **separate physical
products**, one acting as a gateway for the other" and "The parts of a
child-device relationship are **one physical product**"; a child "Is deleted
when its parent is deleted, and disabled when its parent is disabled."
[D — HA `contributors.home-assistant.io/blog/2026/10/22/child-devices/`; child
devices are available since core 2026.9 and the dataclass rule of 2026.11
applies to `ChildDeviceInfo` too]

**The ruling, and why the mechanism stays documented here.** Home Assistant has
child devices, a `LightControllerV2` circuit does pass their one-product test,
and the owner ruled on 2026-11-05 that this integration uses them **only** for
a part that already has its own legacy device, so that the conversion happens
in place with identical identifiers. Circuits and every other sub-control that
rode its parent's device keep riding it. The reason is device identity at
takeover: in both lineages of the legacy `loxone` domain a circuit's device
*was* the controller's, so the legacy `.storage` identifier under which a
taken-over circuit entity's device is keyed is the **controller's** and the
circuit's own `uuidAction` keys only its entity (`storage-layout.md` §2 and
§3). The code lines that establish it live in the audit trail rather than here
— `docs/rework/research/01-current-state-audit.md` §4.2-§4.3 and §4.2.1, whose
conclusion is that entity-name oracle only a controller-named device can
generate — with the ruling's record in `docs/rework/reports/WP-I.1.md` §12;
`docs/spec/` cites that project neither by name nor by file and line
(`docs/provenance/README.md`). The rest of this section is mechanism
documentation for the one qualifying case; the child-devices-for-parts path
survives only as a future, deliberate device move (`README.md` owner
decisions).


| Thing | Home Assistant shape |
|---|---|
| the Miniserver | the **hub** device (a main device of this config entry) |
| Extensions / Tree / Air devices | separate physical products → `via_device_id` → the hub (unchanged) |
| a Loxone control | one **main** device, `via_device_id` → the hub (unchanged from today) |
| a part of one control that **already has a device of its own in the legacy record** — **no Loxone part is in that case today** (`storage-layout.md` §2), so this row is a mechanism, not a current shape | **child device** of its control: `ChildDeviceInfo`, `parent_device_id` = the control device's `DeviceEntry.id`, adopted **in place** with identical identifiers |
| a window-monitor contact | **stays a main device**: each contact is its own physical sensor, so it is a separate product rather than a part of the monitor (the contact rule above, `binary_sensor.md` §4) |
| a sub-entity that is only a state (meter register, presence sub-sensor, ventilation reading), **and every sub-control with no device of its own in the legacy record** — the `LightControllerV2` circuit above all | no device of its own — it rides its parent control's device and takes that control's name (I-D1 ruling; unchanged from today) |

What that shape costs, and the rules that follow:

* A `ChildDeviceInfo` carries only `identifiers`, `name`, `parent_device_id`,
  `suggested_area`, `translation_key`, `translation_placeholders`; there is
  "deliberately no `via_device_id`, `connections`, `manufacturer`, `model`, or
  firmware parameter, because a child device does not carry those" — the same
  list the spec's no-serial rule already gives for a control device.
  `config_entry_id`, `identifiers` and `parent_device_id` are required, and
  `parent_device_id` is Home Assistant's own device id, **so the control device
  must already exist** when a part registers ("The parent must already exist
  (the registry never creates it for you), must be registered by the same config
  entry, and must belong to the same config subentry") — §3's setup order
  creates the hub and the control devices before entities claim them. Children
  are one level deep, so a part is never the parent of another part, and a
  part's device is disabled or removed **with** its control (§1.3's stale sweep
  never sees an orphaned child left behind by a removed control).
* **Area is inherited**: "A child with no area of its own reports its parent's
  area. Setting an area on the child overrides that." The §1.4 area pass
  therefore runs on the parent control only; a part never carries
  `suggested_area` and gets no area record of its own unless the owner places
  it. No part this integration models is a child today, so this inheritance is
  not exercised on the owner's install; `LC-I.I1-1` now asks the question that
  does apply — whether a taken-over circuit lands on the controller's device
  and takes its area from there. Until that is confirmed, the area rows of a
  taken-over house are the reference and B.5 asserts no area anywhere but the
  control device.
* **A device is adopted as a child in place, keeping its id** — "if the
  `identifiers` passed to `async_get_or_create_child` (or the `identifiers` of a
  child's `device_info`) match an existing device of the same config entry, that
  device is converted to a child device in place, keeping its ID" — which is
  what `storage-layout.md` §4's child row relies on, **for a part that already
  has a device**. For a part that never had one there is nothing to convert and
  nothing to match: creating a device for it changes what a taken-over entity is
  filed under, which the ruling refuses (`storage-layout.md` §4, "explicitly not
  taken"). The same
  source: the conversion is "rejected with `DeviceInfoError` if the same config
  entry already registered the device as a main device since the entry was set
  up", so a part is registered **only** as a child — never through a
  `DeviceInfo` left on one of its entities, and never as a main device first.
* **It cannot be undone.** Turning a child back into a main device needs the
  child removed and recreated, which drops its device id, its area placement
  and any device automation written against it. That is why the child shape is a
  deliberate device move, not a default. For a part that has no device today
  there are three shapes, not two, and only one of them is the status quo: ride
  the parent's device (ruled); **a new main device of its own,
  `via_device_id` the hub**; or a child device. The last two both create a
  device where the legacy record has none, so both change what a taken-over
  entity is filed under. The wording "keep `via_device_id` … exactly as today"
  named the second of these and called it today's shape; that mistake is what
  the round of 2026-11-05 had to undo.
* Identity does not move. A part adopted as a child keeps the device id it
  already had, the **value** of its own `uuidAction` identifier and its unique
  ids (frozen, §1.1 and `storage-layout.md` §3); only its parent link and its
  device-page grouping change. A taken-over circuit has no device record of its
  own to keep — `<circuit uuidAction>` was never a device identifier
  (`storage-layout.md` §2) — so for a circuit there is no "identity stays put"
  version of the child shape: it would mean a new device and a moved entity.
* Device `name` = the control's own name from the structure file — the one
  device-name rule: only that rule names a device, and no sub-entity,
  takeover step or repair ever rewrites a device name (the sub-entity rule
  above is its mechanical side; `storage-layout.md` §2). "The control" here is
  the control **whose device it is**, not a part riding on it: a
  `LightControllerV2` circuit shares the controller's device, so that device is
  named after the controller and the circuit's own name stays on its entities —
  which is what keeps the §2 stripping rule comparing the right pair
  (§1.2's sub-entity rule, `light.md` §1). The same holds for a child device,
  where the parent control gives the name. `model` = the
  control type string; `manufacturer` = `Loxone`. `suggested_area` is **not used**:
  Home Assistant creates an area from it unconditionally at
  device-creation time, which would create areas while the `areas` option
  is off and skip the last-applied record (§1.4). The area is set through
  §1.4's rule and nothing else.
* **Serial and firmware sources are pinned to the library probe** [D —
  library `transport.md` §2 and `structure.md` §2]:
  the serial is the probe reply's `snr`, used **verbatim** (the library
  forwards it unrewritten), and never `MsInfo.serial_nr` — the structure
  file's serial field is not an identity source. `sw_version` = the probe's
  `version`, rendered by the library's public `software_version_string`
  (dotted text; empty string when the value is not a version). `msInfo`
  carries no firmware field on current firmware [D — library
  `structure.md` §2], so the probe is the only version source. **Library
  request (K-19):** the typed probe result is specified public ("serial,
  version, https status, local, trust") but names no public type in any
  published interface file — the library should name it so the config flow
  and this rule can cite what they read.
* The hub device's `model` comes from the Miniserver type code: `0` →
  `Miniserver (Gen 1)`, `1` → `Miniserver Go (Gen 1)`, `2` → `Miniserver (Gen 2)`,
  `3` → `Miniserver Go (Gen 2)`, `4` → `Miniserver Compact`, anything else →
  the plain `Miniserver` label (never blank the model a taken-over user
  already sees). [I] the code-to-name table is not in the Structure File →
  `LC-R.5a-11` (read-only: compare `msInfo.miniserverType` with the label in the
  Loxone app). `sw_version` is the probe's version rendered by the pinned
  rule above, not a second string built here. (Legacy devices
  stored the literal `Miniserver` — `storage-layout.md` §2; a device **model**
  is free to improve in place, an identifier value is not.)
* Device identifiers and unique ids must never be empty or `None`: a device
  that cannot be identified silently detaches every entity carrying it.
* A device's own config entry is read as `DeviceEntry.config_entry_id` (and its
  subentry as `.config_subentry_id`). `DeviceEntry.config_entries`,
  `.config_entries_subentries` and `.primary_config_entry` are never read: "a
  custom integration keeps working with a logged warning until Home Assistant
  Core 2027.10" and the loop they invite does not exist here, because every
  device of this integration belongs to exactly one entry
  [D — HA `contributors.home-assistant.io/blog/2026/09/15/device-entry-config-entries-deprecation/`].
  A helper that only needs "which entry owns this device" uses
  `async_get_device_and_config_entry_for_domain()`; nothing in this integration
  may read a stored device-registry `config_entries` **list** back into those
  properties (`storage-layout.md` §2 reads the stored fields as data only).

### 1.3 Stale objects

On setup, entities and devices whose unique id / identifier begins with a Loxone
uuid that appears **nowhere** in the current structure file are removed. Ids are
compared case-insensitively, and any uuid found anywhere in the structure file
counts as present (including ids that only appear as data, such as the contacts
of a window monitor). If more than half of the judged entries would be removed,
nothing is removed and the suspicion (a structure file captured mid-upload) is
logged. [I] the half threshold is a judgement call, not a Loxone fact —
`LC-R.5a-11` covers confirming it does not fire on a rebuilt house.
**Moved entries are exempt (K-17):** registry entries relocated by a
takeover are skipped by this cleanup until that takeover's
`takeover_review` issue is resolved (`storage-layout.md` §4) — otherwise
the first setup after adoption deletes the entities of controls the owner
had already removed in Loxone Config, taking their aliases and voice
exposure with them. The order is adopt → review → cleanup.

### 1.4 Areas — the room follows, the owner wins

The Miniserver room name seeds the device's Home Assistant area, but the
mapping is not one-way forever. The area is applied **only** through this
rule — `async_update_device(area_id=…)` under the entry's `areas` option;
`suggested_area` is **not used** (§1.2), because Home Assistant would apply
it unconditionally at device-creation time. The device registry has no "the
owner set this" flag on `area_id`, so the integration **remembers the area
it last applied** per device, in its own persisted, entry-scoped record, and
writes that record in the same step that sets `area_id` — without it every
fresh device would read as owner-placed and §1.4's takeover seed would have
nothing to seed. On setup and on reload, per device:

* the device has no area → apply the room's area (creating it only when the
  entry's `areas` option allows that, `services-and-events.md` §1) and
  remember it;
* the registry still holds exactly what the integration last applied → the
  room is the truth again: move the device to the room's area and update the
  record;
* anything else in the registry → an owner placed that device: never touch
  its area again.

A taken-over device is treated as machine-placed when its area equals the
legacy integration's room-derived name (adoption seeds the record with it)
and as owner-placed otherwise. That the legacy integration's areas were
named from Loxone rooms is itself a claim about the install, not a recorded
fact [I] → `LC-I.F7-2`, whose registry dump shows the area names a real
taken-over house carries; until it lands, adoption seeds the record only
where the equality holds and otherwise leaves every area to the owner. The integration never renames and never
deletes areas; it only ever chooses which area a device sits in.

## 2. Naming

* `has_entity_name` is on for every entity. The main entity of a control carries
  **no** name of its own and takes the device name; sub-entities carry a short
  name (`Total`, `Contact`, `Doorbell`, `Sun auto`, …).
* **Names are composed at render time since Home Assistant 2026.11**: "Cards,
  badges, and rows on dashboards that don't have a name set now show the device
  name followed by the entity name, instead of the friendly name", and the main
  entity of a device is the one with "Main entity of the device" turned on — "it
  goes by the name and the area of the device"
  [D — HA `www.home-assistant.io/blog/2026/11/04/release-202611/`]. Two consequences
  for this integration, both already the shape of the rules below: entity names
  are **short** because the device name is prepended for the user, and the
  `name=None` main entity is what makes a control appear as its own name rather
  than as "<control> <control>". On a shared device (§1.2: a circuit
  rides the controller's device) the same rule gives a circuit entity with no
  name of its own the controller's device name.
* **Nothing reads or produces `friendly_name`.** "The `friendly_name` attribute
  is planned for deprecation. Use `entity_name()`, `device_name()`, and
  `area_name()` to build the name you need" [D — same source]. A name asserted
  in a test, shown in a diagnostic, written into a takeover-review finding or
  quoted in an example is built from the entity name and the device name (the
  template helpers, or the registry's `async_get(async_get_entity_id(...))` and
  device registry name in code), never from `state.attributes["friendly_name"]`.
  Entity ids and unique ids are unaffected — which is what the takeover keeps.
* A control name that already starts with its device name has that prefix
  stripped from the entity name, so the user-visible name is not repeated. A
  name equal to the whole device name is kept as it is. Frozen-adjacent: this is
  user-visible naming, not identity; it may change with a snapshot update, but
  not the unique id.
* Sub-entities of a light controller keep the circuit's own name (installers
  name circuits after the controller, which is what the stripping rule above is
  for).
* **No hard-coded English and no hard-coded icons.** Sub-entity names go through
  `translation_key`; icons go in `icons.json`. The legacy naming that a takeover
  keeps is limited to *entity ids and unique ids* — display names are free to be
  fixed. See each platform's Improvements.

## 3. State fan-out and availability

* **Setup order** (decided 2026-11-03, K-3): `await session.connect()` →
  create the hub device → forward the platforms (device and entity registry,
  platform setup) → `session.start_updates()`. That is the library's
  two-phase bootstrap: `connect()` ends after the structure phase and arms
  nothing; `start_updates()` sends `enablebinstatusupdate` and lets the
  first `CONNECTED` arrive once the initial tables are in. **The split is
  CG-F12-1, pending the contract gate — neither method exists at the pinned
  library; cite the names as pending and do not code against them yet.**
  Until the gate lands, the pinned single-phase `connect()` already arms the
  push stream, so platforms set up after it can miss the initial tables and
  a rarely-changing state would stay `unknown` forever. **Fallback until
  the gate: every entity seeds its first state from the session
  `snapshot()` on attach** — the documented value table that exists before
  any subscription — and `snapshot()` is `None` until the first
  `ConnectionChanged(CONNECTED)` of a session arrives (contract ordering
  guarantee 1, whose wording CG-F12-10 rewords: pending), which is the
  no-information branch below, not an error. Subscriptions take over from
  the seeded value; seeding is not a command and never counts as a report
  of a new state.
* The integration is push-only: `should_poll = False` in every platform.
  The one named exception is the hub health read: `/jdev/sys/info` is
  caller-initiated and **nothing in the library polls it** (library
  `transport.md` §5.7), so **B.29 owns the health poll timer** — the only
  timer this integration runs (§11).
  `PARALLEL_UPDATES` is **0 for read-only platforms and 1 for platforms
  that send commands** — owner decision O2 (carrying Q4's default: 1, with
  the latency documented), taken for this package; every platform package
  cites this rule instead of stating its own number. The reason, corrected
  2026-11-03 (K-25): Home Assistant runs entity service calls through the
  same per-platform semaphore as update calls, so `1` on a command platform
  serialises **commands** too — a scene acting on 30 lights runs 30 awaited
  command-plus-read-back exchanges (§4) one after another, and that added
  latency is the accepted cost. The choice is deliberate: `0` would burst 30
  concurrent awaited exchanges at one Miniserver socket with nothing above
  the library's command slots capping it. Read-only platforms keep `0` —
  they have no per-entity work to serialise. This is a Home Assistant
  contract number, not a Loxone claim.
* Each entity subscribes to exactly the stream uuids it reads, on attach
  (after seeding), and unsubscribes through the entity's own removal hook —
  add and remove are symmetric, so a reload cannot leak listeners.
* Subscribing is per (config entry, stream uuid); one Miniserver's states can
  never reach another entry's entities.
* **Unknown until reported.** An entity is `unavailable` (or has state
  `unknown`) until the Miniserver has reported a value for it. A command never
  sets a state. Any "we just sent on, so show on" behaviour is a defect — see
  each platform's Improvements. [D] protocol-level: a reply of code 200 does not
  prove anything (`F#27`).
* Availability is one connection signal for the whole entry: when the session
  drops, every entity of the entry goes unavailable at once; when it returns,
  entities become available again as their values are re-pushed. Losing and
  regaining the connection are each logged once at info level, never per entity.
* A value that cannot be parsed leaves the previous state untouched (and the
  entity stays unknown if it never had a value) — it never crashes the handler
  and never writes a plausible-looking zero.

## 4. Commands

* Outgoing commands are addressed to a control's action uuid with the shape
  `jdev/sps/io/<uuid>/<command>[/<argument>]`. [D] `SF17 p. 24` (control
  commands), command names per control section.
* **Command words are matched case-insensitively** by the Miniserver. [O] `F#27`
  (confirmed 2026-10-18, firmware 17.2.8.28). Use the Structure File's spelling.
* Commands wait for their reply; a failed command raises a translated
  `HomeAssistantError`. A reply of code 200 with value `0` is *not* proof that
  the command exists (`F#27`).
* Commands are sent from the event loop; a synchronous service handler must hop
  to the loop rather than touch it from a worker thread (a lost command in that
  window is silent).
* **Argument encoding belongs to the library, not here.** The command
  builders and the transport own the escaping of path arguments and the
  decimal wire form of numbers (aioloxone `docs/spec/controls/README.md`,
  "Command construction" and "Numbers on the wire", as published at the
  pinned release; the text-as-path-segment encoder carries the library's
  `LC-A.12-4`). The integration passes **raw** values into the library's
  builders — a second escape on top is a double-encode, and re-implementing
  protocol details in the integration is out of bounds (AGENTS.md rule 3).

## 5. Locked controls

A control carries a `jLocked` state: text holding `{"locked": 0|1|2,
"reason": "..."}` — 1 = locked by the visualisation, 2 = locked by logic; an
empty string means unlocked. [D] `SF17` (locking of controls).

* An unreadable value reads as **unlocked** (a parse problem must never block a
  control).
* Every entity knows its control's lock state (it subscribes to `jLocked` even
  when its platform does not otherwise read it) and refuses a command to a
  locked control with a translated error naming who holds the lock. Sending the
  command anyway would be worse than refusing it: the Miniserver ignores
  commands to a locked control, so the user would see a successful no-op.
* **Error types** (K-35, contract §Errors): the refusal raises the
  library's `LoxoneLockedError`, which the contract maps to
  `ServiceValidationError` — the caller supplied a target the control
  cannot accept right now. Every other command failure
  (`LoxoneCommandRejected`, `LoxoneSecuredCodeError`, both children of
  `LoxoneCommandError`) maps to a translated `HomeAssistantError`. Handlers
  match **specific classes first**: catching the parent `LoxoneCommandError`
  before `LoxoneLockedError` turns every locked refusal into a generic
  failure and is a defect.
* Attributes: `locked` (boolean), `locked_by` (`visualisation` / `logic`),
  `lock_reason`. When unlocked, only `locked: false` is exposed. [I] the
  attribute spellings are legacy user-visible data — `F#28`.

## 6. Units, formats and precision

* A Loxone numeric state carries a printf-style format (`%.1f °C`, `%d`, `%.0f lx`).
  The unit is the text after the conversion; `%` alone means a literal percent,
  and a bare `°` means **the Miniserver's temperature unit**, taken from
  `msInfo.tempUnit` (`0` = °C, `1` = °F; unknown = °C). [D] `SF17` (`msInfo`),
  Loxone Config's own default temperature formats.
* Value placeholders of the form `<v.1>` are not a unit and are stripped before
  looking for one.
* A format with `.0` means a display precision of **0** digits: zero is a real
  precision, not an absent one. Treat "no precision stated" as a separate case
  from "0".
* A temperature format's unit is decided by whole tokens of the unit text, never
  by a substring test: `%.1f°C Fußboden` is Celsius; `%.1f°F` and a bare `F` are
  Fahrenheit; `℃` is Celsius; a bare `°` defers to the Miniserver setting.
* Percent-like formats that end in `s` (seconds) or carry no type at all are not
  numeric formats and must not be classified by unit.
* The generic analog decoder has **no −1 marker**: the library's
  `analog_value` passes every number, negatives included — "−1 on an analog
  value is a reading, not 'no reading'" [D — library `controls/inputs.md`
  §Analog values] — and the *Structure File* reserves no number for "no
  value" on an analog information state [D — absence]. Where this protocol
  flags a bad analog reading it says so in a **second state** (the
  `UpDownLeftRight` analog state carries `error` beside its `value`),
  never through a magic number. `LOXONE_ERROR_VALUE` is **not used** anywhere here: it is a name
  the library retires from its public surface (WP-F.12 public-API row,
  pending; the published interface files still export it — exactly why
  nothing may key on it, or behaviour flips silently when the pin moves).
  The integration inherits the decoder and adds no −1 rule of its own.
  Every other numeric state uses **its own** documented sentinel or value
  table, unchanged: a timed switch's −1 is "permanently on", a cover
  direction's −1 is a direction, a −1 kW export is an export power — none
  of those may become unknown. Whether a *named* state carries its own
  no-value marker is the library's `LC-F.10-4`, which **replaces** this
  spec's earlier `LC-I.F7-1` (retired at the 2026-11-03 review, never
  filed). Consequence for a taken-over home: −1 readings now enter
  statistics where the legacy view showed "no value" — recorded as a
  takeover-visible note in `storage-layout.md` §3a.
* Two epochs coexist, and the contested member is marked as such. The
  **Loxone epoch** counts from 2009-01-01T00:00:00Z and appears as seconds in
  override timers [D] p. 74 ("Seconds since 2009"). The message centre's
  `changed` counter is the disputed one: the document calls it a
  "Unixtimestamp" [D] p. 15, the older evidence claims 2009-epoch
  milliseconds, and the check that claim traced to (`F#21`) has its date half
  **open** — so the base is [I] and the library's `LC-A.12-9` decides it
  (`LC-R.5a-10` records the raw value alongside). Until a raw sample settles
  it, nothing is "corrected" on the strength of either wording and no
  arithmetic runs on an unrecorded value. The NFC reader's
  `codeDate`/`historyDate` are **Unix milliseconds** [D] p. 90 — with their
  raw wire format (epoch number vs date string) still open on the library's
  `LC-A.10-4`. Mixing the families put a 2026 event in 2065.

## 7. 0/1 and text state decoding — the shared decoder

A state's JSON type is not predictable from the state's kind. Recorded checks
show the same kind of value arriving structured at one moment and as text at
another: a list either parsed or carried as a string (`F#17`), a date either
numeric or a date string (`F#21`), a zero delivered as the string `"0"` in a
reply (`F#27` note). No document lists the spellings a digital or flag state
can take; `LC-R.5a-16` records what real structures actually push. [I] Until
that sweep has run, every platform decodes on/off-style values through exactly
one shared helper, and no platform may pre-filter a value before the helper
sees it.

The helper answers one of three questions — *on*, *off*, *no information* —
and is explicit about zero at every step:

* a value that never arrived, and the empty string → no information;
* a boolean → itself;
* a number → on exactly when it is above zero (a smoke detector level of `0.5`
  is on; `0` is off);
* text that reads as a number → that number decides, so `"0"` and `"0.0"` are
  **off** and `"2"` is on;
* the words `on` and `off`, in any capitalisation → their plain meaning
  [I] such texts are seen on real streams but documented nowhere →
  `LC-R.5a-16`;
* every other text → no information.

"No information" is a designed answer, not a failure: the entity keeps the
state it had and stays `unknown` before its first value.

Consequences of the rule, stated positively because they are the common defect:

* Truthiness on a value is banned. An empty string, `0`, `0.0` and `"0"` all have
  a defined meaning; `value or default` and `if value:` silently replace that
  meaning with a guess.
* A fallback chain uses `is None` / `is not None` at every step, including for a
  brightness of 0, an absent temperature offset of 0, and an empty text.
* Where a value is genuinely unknown, the entity's state is `unknown`; it is not
  defaulted to off, closed, 0 or 100.

## 8. Attributes

Every entity carries:

| Attribute | Value | Recorded? |
|---|---|---|
| `uuid` | The control's action uuid | no |
| `device_type` | The control type string the entity was created for | no |
| `state_uuid` | The stream the entity reads, when it is not the control address | no |
| `room` | Resolved room name, when known | no |
| `category` | Resolved category name, when known | no |

**The citable sentence** — every platform file cites exactly this, lists
only its extras, and never restates or disputes the set (K-34): *every
entity carries `uuid`, `device_type`, `state_uuid`, `room`, `category`
(above) plus `locked`, `locked_by`, `lock_reason` (§5 — every entity
subscribes to `jLocked`, so every entity carries them): those eight, no
less.* A platform file quoting a smaller or larger shared set is wrong; the
`device_type` labels of §9 stay frozen with the set. They stay on the state because users and existing
automations filter on them and the legacy auto-groups were built from
`device_type` (§9 freezes its label values; `storage-layout.md` §2 lists the
legacy ones). They and the lock trio are noise in the *recorder* and excluded
there — excluding from the recorder is not dropping from the state. Legacy entities carried one
more shared attribute, `platform`, repeating what the entity's own domain
already says; it is the only legacy shared attribute not reproduced.
`services-and-events.md` §5 points here for compatibility reports.

## 9. Naming of the control type in `device_type` — frozen (takeover)

Where the legacy code reported a made-up lowercase label instead of the real
control type, the takeover still sees that label. Reproduce it, then fix the
**device `model`** (not the attribute) if a fix is wanted, and only in a tested
migration:

| Control type (structure file) | Legacy `device_type` value |
|---|---|
| `InfoOnlyAnalog` | `Sensor analog` |
| `InfoOnlyDigital` | `digital_sensor` (with the real type in `device_type_sub`) |
| `PresenceDetector` | `digital_sensor` / `presence` |
| `SmokeAlarm` | `digital_sensor` / `smoke` |
| `TimedSwitch` | `TimeSwitch` (missing the `d`) |
| Meter family | `analog` |
| Window monitor entities | `WindowMonitor` |
| Room controller (legacy, V1) | `RoomController` |

## 10. Improvements (shared)

* **No truthiness on states or service arguments** (§7). Every fallback is an
  explicit `None` test. This is the single most common legacy defect and is
  listed per platform below.
* **State comes from the Miniserver, never from a command.** No optimistic
  writes, no `assumed_state` on an entity that does get feedback.
* **Unknown is a real state.** Entities start unavailable/unknown instead of
  "closed", "off", "disarmed", "idle" or volume 0.
* **Translated names and icons only**: `translation_key` for every sub-entity,
  `icons.json` for every icon, translated exceptions. No `entity_id` or
  `_attr_icon` is ever set from code.
* **One decoder, one unit parser, one lock parser** shared by all platforms, so
  a fix cannot land in three places and miss the fourth.
* **Diagnostics-first**: connection state, firmware and message rate are
  diagnostic entities on the hub device, disabled by default only where the
  signal is genuinely noise.
* **No auto-created groups.** The legacy integration created and re-created
  `group.*` entities; the rewrite does not (see `services-and-events.md`).
* **Credentials are structurally invisible — and there is one list.** The
  credential-bearing states of an NFC Code Touch are **`lastcode`,
  `lasttag`, `events`, `lastid` and `nfcLearnResult`** — the library's
  SR-7.1 table is the single source of that list [D — library
  `structure.md` §7]. The contract's ordering guarantee 5 withholds three
  of the five at the pinned library; **`lastid` joins the contract list
  only when CG-F12-8 lands** (pending gate), and `nfcLearnResult` is
  redacted structurally (element-wise, per SR-7.2) because its documented
  shape carries tag ids. Until CG-F12-8 lands the compatibility shim drops
  **all five** itself at its own boundary (`services-and-events.md` §2) —
  it may not lean on the contract's three-name list. Diagnostics redact
  through the **library's redaction hook** (CG-F12-9, pending gate), never
  a hand-copied `TO_REDACT` list anywhere in this integration. The
  intercom's secured details share the rule: no code path leads from any of
  these to a state, attribute, event payload, log line or diagnostic
  (`sensor.md` §6, `storage-layout.md` §5).

## 11. Library dependencies (CG-F12)

Every gate item below is **pending the contract gate**: none is applied to
`contract.md` and none is implemented at the pinned library main as of the
2026-11-03 review (that was K-7 — "library WP-F.12 merged" is not a gate
anyone can test). A spec or prompt may cite these names **as pending**; a
package may not code against one before its item lands on library main with
its contract sentence, and a prompt's "Depends on" line names the items,
not the package. The third column states which rule **here** needs the
item.

| Gate item | Library name(s) | Rule that needs it |
|---|---|---|
| CG-F12-1 | `connect()` / `start_updates()` split | §3 setup order; until it lands, §3's `snapshot()` seeding is the only way an entity learns an initial value |
| CG-F12-2 | `secured_command` in the operations table, §Errors mapping fixed | `services-and-events.md` §1: the secured raw-command action raises the translated error for a wrong visualisation password |
| CG-F12-3 | `fetch_file(path)`, `sys_info()`, `MAX_FETCH_BYTES` | the intercom bell picture (`image.md`) and the hub health sensors (`sensor.md` §8.1); §3 names B.29 as the owner of the only timer that calls `sys_info` |
| CG-F12-4 | `token_rights` on the token data and the session | the `user_rights` repair, gated on `LC-I.G10-1` until a source is decodable (`services-and-events.md` §4) |
| CG-F12-5 | `session.https_status` | TLS availability surfaced in the config flow and reconfigure; no rule in this file keys on it yet |
| CG-F12-6 | the contract names the pre-connect minimum-firmware check | `services-and-events.md` §4's 10.2 pre-connect check and the `firmware_unsupported` repair (the merged constant is still `(7, 0, 0)` against the documented 10.2 floor) |
| CG-F12-7 | `session.structure` re-read path + `structure_store` seam | §1.3's stale sweep needs the structure after a Config deploy, and the C-packages need the cache seam at first setup |
| CG-F12-8 | `lastid` added to ordering guarantee 5 | §10's credential list: until it lands, the shim drops all five names itself (`services-and-events.md` §2) |
| CG-F12-9 | the serialisation redaction hook | §10: diagnostics redact through the library hook, never a hand list |
| CG-F12-10 | ordering guarantee 1 reworded against the transport §3.5 predicate | §3's seeding rule reads `snapshot()` under guarantee 1; the reword decides which enumeration that rule cites |
| CG-F12-11 | opt-in `structure_check_interval`, default off | only with the owner's explicit nod and only if library `LC-F.12-4` shows no structure-push on deploy; it would refresh the structure behind §1.3's sweep |

## 12. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Whether a **named** state carries its own no-value marker (the generic decoder carries none, §6) | [I] | library `LC-F.10-4` — this replaces this spec's earlier `LC-I.F7-1`, retired 2026-11-03 and never filed |
| Miniserver type-code → model table (§1.2) and the half-threshold of §1.3 | [I] | `LC-R.5a-11` (naming/model bundle) |
| Message-centre `changed` timestamp base (§6) | [I] | library `LC-A.12-9` (`F#21` date half open) |
| NFC `codeDate`/`historyDate` raw wire format (§6) | [I] | library `LC-A.10-4` |
| Whether a taken-over house's areas really carry the legacy room names (§1.4 seeding rule) | [I] | `LC-I.F7-2` (`storage-layout.md` §3a) |
| What a takeover actually produces for a `LightControllerV2` circuit on the owner's install — the circuit on the controller's device, its area from that device (§1.2 sub-entity rule, `light.md` §1) | [I] | `LC-I.I1-1` |
