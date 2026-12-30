# Storage layout of the legacy `loxone` domain

What a takeover has to read, keep and (never) touch. This is the *interface* between an
installed integration and a new one; it is the only file in this directory that
describes another integration's data, and it does so because the new integration must
reproduce those strings byte for byte. Packages: C.1 (reader and fixtures), C.3
(adoption), C.4 (finish/rollback).

Nobody reads a real `.storage` or a real structure file into this repository, and no
fixture here carries a real serial, MAC, IP or house name (`AGENTS.md` rules 1–2).

## 1. The stored config entry

| Field | Value | Note |
|---|---|---|
| domain | `loxone` | the legacy domain; the new one is `loxone_miniserver` |
| title | `PyLoxone (<host>)`, or `PyLoxone` when the host is empty | a takeover may re-title; the title is not identity |
| unique id | the Miniserver serial — the value of the probe reply's `snr` (`foundation.md` §1.2 pins the source) | stamped at setup for older entries that never got one; a takeover matches on it |
| version | `5` | see the migration chain below |
| minor version | `1` | |

### `data` (version 5)

| Key | Meaning |
|---|---|
| `host` | hostname or IP of the Miniserver |
| `port` | TCP port, integer, default `8080` |
| `username` | visualisation user name |
| `password` | visualisation password, **plaintext in storage** |
| `verify_ssl` | whether the HTTPS certificate is validated, default on |
| `token` | session token, written back by the integration on every refresh |
| `hash_alg` | hash algorithm the Miniserver reported for the token |
| `valid_until` | token validity, Unix seconds |
| `unsecure_password` | whether the password was sent unhashed |

The last four are the integration-owned keys: a write that touches only them is a token
refresh, not a configuration change, and must not trigger a reload.

**The token is never copied to the new entry.** A takeover creates its own session and
gets its own token; copying a token would duplicate a credential between two
integrations and make revocation untraceable.

### `options`

| Key | Meaning | Default |
|---|---|---|
| `generate_groups` | build Home Assistant groups from Loxone groups | off for new entries; **an entry that predates the option has no key and means "on"** |
| `generate_scenes` | create scene entities for lighting moods | on |
| `generate_scenes_delay` | seconds to wait before creating the scene entities | `3` |
| `generate_lightcontroller_subcontrols` | one light per lighting-controller circuit | **off** for new entries, and off when the key is absent (the code reads a missing key as off); an entry migrated from version 1 carries `true` — see the chain below |
| `verify_ssl` | (entries that never reached version 5 only) | |
| `alarm_code_format` | `text` or `number` — what a *secured* alarm asks for | `text` |
| `hvac_auto_mode` | legacy room-controller auto-mode setting | |

### Migration chain 1 → 5

A takeover reads whatever version is on disk; the chain explains why entries differ:

| From | Added |
|---|---|
| 1 → 2 | `generate_lightcontroller_subcontrols` in options |
| 2 → 3 | `generate_scenes_delay` in options |
| 3 → 4 | `verify_ssl` in options |
| 4 → 5 | `host`, `port`, `username`, `password`, `verify_ssl` **moved from options to data**; the port is coerced to an integer |

### The v4 shape (older-distribution entries)

**The older distribution of the legacy integration stops at version 4.** An
entry it wrote on disk looks like this, and a takeover reads it accordingly:

* `data` is an empty object; `host`, `port`, `username`, `password` and
  `verify_ssl` live in **`options`** and must be read from there;
* `options` has no `alarm_code_format` and may have no `generate_groups`;
* `unique_id` on an entry that never completed a setup is stored as JSON
  `null` — the key present, the value null — and on very old writes the key
  may be absent entirely. Null and absent mean the same thing to a takeover:
  *no serial recorded yet*;
* where the serial is then found: first the legacy-domain device identifier of
  the entry's hub device (its value **is** the serial), failing that read on
  connect during `takeover_confirm`. Matching falls back to host and port,
  and the takeover says so in the flow rather than creating a second entry
  for the same hardware.

### Options a takeover carries over

The new entry copies credentials only unless this table says otherwise — this
table exists because dropping options silently loses lights (circuits that
were on) and changes alarms (a numeric code reverting to text). C.2 copies
what is listed here and nothing else.

**Ownership (K-43, K-53):** B.4 creates every option key and every form step
of the options flow — this table's carried keys and the new-keys table below
it are its creation list, fixed here so a wave-8 package cannot invent one.
Every other package only *reads* the key it owns (and adds its translations
and handlers); no package edits another package's flow. The carried keys keep
their spelling: options are not read by automations, so no interface string
depends on them, but these are the names the platform specs already cite and
a silent rename here would just force edits there too.

| Legacy key | Carried over | New key | Read by | Absent means | Note |
|---|---|---|---|---|---|
| `generate_lightcontroller_subcontrols` | **yes** | `generate_lightcontroller_subcontrols` | B.6 (`light.md` §1) | **off** (a pre-option entry has no key, and a missing key was always read as off) | an entry migrated from version 1 carries `true` — keep `true`: that population sees circuit lights and must keep them |
| `generate_scenes` | **yes** | `generate_scenes` | B.7 (`scene.md` §1) | on | **`scene.md` §1 gates scene creation on this key**: an owner who had scenes off must not wake up after a takeover with scenes they never asked for — the key carried, the behaviour ignoring it, was the bug (K-53) |
| `alarm_code_format` | **yes** | `alarm_code_format` | B.20 (`alarm_control_panel.md` §5) | `text` | a stored `number` must survive or a secured alarm starts asking for text |

Dropped keys, with the reason:

| Key | Why dropped |
|---|---|
| `generate_groups` | the rewrite creates no auto-groups (Home Assistant deprecates them; the Loxone room becomes the area) — `takeover_review` lists the affected group names |
| `generate_scenes_delay` | dead option; scene creation is no longer delayed |
| `verify_ssl` in `options` | from version 5 on it is a **data** key; a v4 takeover reads it once from options as part of the credential copy — it is not carried as an *option* |
| `hvac_auto_mode` | the legacy "which operating mode is automatic" knob; the new `climate_auto_mode` option below replaces it with its own default, so the stored value is not silently re-interpreted; `takeover_review` tells the owner to set the new option |

New options the platform specs need, fixed here so a wave-8 package cannot
invent one and edit another package's options flow (B.4 creates every step
and every field; other packages read and translate, never add a key):

| Key | Default | Meaning | Owner |
|---|---|---|---|
| `climate_auto_mode` | `0` | which room-controller operating mode a Home Assistant `auto` write maps to (`climate.md` §1.1) | B.9 |
| `climate_override_duration` | `3600` seconds | how long the room-controller comfort-override switch requests; a policy default, not a Loxone claim — B.9's ADR may pin it as a constant instead | B.9 |
| `fan_override_duration` | `3600` seconds | the interval argument of the ventilation `setTimer` speed override (`F#3` observed `setTimer/3600/…`); policy default with the same ADR freedom | B.10 |
| `areas` (options step) | create missing areas: yes | "create areas for rooms that have none" (`foundation.md` §1.4, `services-and-events.md` §1) | B.4 |
| `show_nfc_user_names` | off | publish NFC names on the main sensor, access events and compatibility events | SECFIX-I3 |
| `legacy_compat` | on for taken-over entries; the option does not exist on fresh entries | keep firing `loxone_event` / `loxone_nfc_auth` (owner decision D11) | C.6 |
| `excluded` | nothing excluded | selective import of rooms / types / controls | B.26 |

The `loxone_miniserver` entry migrates from version 1.0 or 1.1 to 1.2 by
setting `show_nfc_user_names` to true unless already set. Preserve every other
option. The Entities step saves a boolean and reloads the entry. A new
takeover creates a 1.2 entry, so it starts with names off even though
`legacy_compat` defaults to on. The legacy entry version above is unchanged.

## 2. Devices

| Device | Identifiers (as stored by the legacy domain) | Note |
|---|---|---|
| the Miniserver itself ("hub") | legacy-domain identifier whose **value** is the serial | configuration entry, legacy model `Miniserver` (the new model comes from the type-code table, `foundation.md` §1.2), firmware version from the API info |
| one per control | legacy-domain identifier whose **value** is the control's `uuidAction` | name from the control's name plus its room; a **main** device, `via_device_id` the hub |
| a `LightControllerV2` circuit, or any other sub-control that rode its parent's device | **no device of its own in the legacy domain**: the circuit's entity rides the controller's identifier `(loxone, <controller uuidAction>)` — the legacy domain built a circuit's device from the controller's `uuidAction`, never from the circuit's own, and the circuit's own `uuidAction` keys only its **entity** (§3's sub-control row). Code evidence: `docs/rework/research/01-current-state-audit.md` §4.2-§4.3 and §4.2.1, which this directory may not cite directly | the takeover **keeps that device and does not create one**: the circuit's entity moves onto the controller's device with it. Owner decision **I-D1**, ruled 2026-11-05 for this riding shape (`foundation.md` §1.2); the legacy entity-name oracle is only generatable from a device named after the controller (`research/01` §4.2.1, `WP-I.1.md` §12). See §4's child-device row for the one case a part may become a child |
| sub-entities of a control (a meter register, a presence sub-sensor, a ventilation reading) | **no device of their own** — attached to the parent control's device | creating a device per sub-state fragments the device page |
| window-monitor contacts | **one device per contact** — legacy-domain identifier whose value is the **contact's** uuid | the contact is keyed on its own uuid because several monitors report the same contact; a monitor-keyed device would fragment or duplicate (`foundation.md` §1.2, `binary_sensor.md` §4) |

Legacy device fields a takeover must be able to recognise (they are in the existing
device registry entries, and stale ones must be cleaned up or adopted, not duplicated):

| `model` / `device_type` value seen on the device | Comes from |
|---|---|
| `Sensor analog` | an analog information-only sensor |
| `digital_sensor` (plus a `device_type_sub` refinement) | a digital information-only sensor |
| `TimeSwitch` | a timed switch |
| `analog` | a meter register sub-sensor |
| `RoomController` | the legacy (generation 1) room controller |
| `presence`, `smoke` | presence-detector and smoke-alarm sub-sensors |
| `WindowMonitor` | a window monitor and its parts |
| `Alarm`, `Slider`, `ValueSelector`, `LightsceneRGB`, … | the control-type string of the control |

The **model labels themselves are free to improve** (`foundation.md` §9): the
takeover updates device fields with `async_update_device` while it is already
rewriting the identifier.

Identifiers: the new integration registers everything under its own domain —
`(loxone_miniserver, <uuidAction>)` per control and `(loxone_miniserver,
<serial>)` for the hub. The takeover rewrites the legacy-domain identifier to
the **same value under the new domain**, in place, with
`async_update_device(new_identifiers=…, new_config_entry_id=…)` (§4). What is
frozen is the value; the domain part is precisely what the tested migration
changes, and doing it in that one rewrite — not by creating a second device —
is what keeps the device id, its area and its labels (device automations
written under the legacy `loxone` domain do not survive — scanner findings,
`foundation.md` §1.2). Foreign identifiers on
the same device are kept verbatim. (The earlier wording in this file, "the
identifier tuple must not change", was wrong and is retired: followed
literally it duplicates every device at takeover.)

## 3. Frozen unique ids

Unique ids are the entity's identity; history and statistics follow the
**entity id**, which a registry move keeps as long as the unique id is kept
verbatim. These shapes are reproduced **verbatim** by the new integration.
What a move *changes* is the registry `platform` — it becomes the new
integration's, and that is the whole point of the move — while the entity's
own **domain** stays the same; nothing in this table pins a platform name,
only the id string and the domain.

| Shape | Entity |
|---|---|
| `<uuidAction>` | the control's main entity (light, cover, climate, switch, sensor, …) |
| `<sub-control uuidAction>` (Loxone's own `…/AI<n>` form) | a lighting-controller circuit or any other sub-control, addressed by **its own** action uuid — not the parent controller's, not a state uuid |
| `<uuidAction>-<moodId>` | a lighting-controller mood (scene) — the mood id's exact spelling is `LC-R.5a-8` |
| `<uuidAction>/answer` | intercom answer button |
| `<uuidAction>/bell` | intercom doorbell event |
| `<uuidAction>/mute` | intercom mute switch |
| `<uuidAction>/up`, `<uuidAction>/down` | rocker-side buttons |
| `<uuidAction>/scene` | RGB scene-light scene select |
| `<uuidAction>/sun-auto` | cover sun-automation select |
| `<uuidAction>_override` | room-controller comfort override switch |
| `<uuidAction>-code_date` | NFC code-change timestamp sensor |
| `<uuidAction>-history_date` | NFC history timestamp sensor |
| `<uuidAction>-device_state` | NFC device-state diagnostic sensor |
| `<contact uuid>-window`, `-lock`, `-state` | window-monitor parts |
| `<state uuid>` | an entity whose identity is one of the parent control's state uuids (meter registers, presence and ventilation sub-readings — including the ventilation **presence** binary sensor — and the notifications sensor) |
| `<serial>-loxone_keep_alive_sensor_uuid` | hub diagnostic: keepalive |
| `<serial>-loxone_software_version_uuid` | hub diagnostic: firmware version |
| `<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound` | hub diagnostics: message rates |

Notes that matter for the migration tests:

* The shapes mix a **hyphen** (`-code_date`, `-window`, `-loxone_traffic_inbound`, …),
  an **underscore** (`_override`) and a **path separator** (`/bell`, `/mute`).
  The separator is part of the string; normalising it breaks history.
* Serial-bearing ids use the **raw serial**, no prefix, no hash.
* A `<state uuid>`-based id carries no control uuid at all, so the adoption engine must
  map state uuid → parent control to know which device it belongs to.
* The legacy notifications **sensor** is not the new notifications event entity. The
  legacy sensor's unique id is the `globalStates.notifications` **state uuid** (the
  `<state uuid>` row above, on the `sensor` platform); the new event entity uses a
  serial-bearing id on the `event` platform (New ids below, `event.md` §1).
  **Decision (WP-F.7, closes E-26): the sensor continues.** B.11 builds the same
  hub diagnostic sensor (`sensor.md` §7 — same state-uuid id, same `sensor`
  platform) and C.3 adopts it verbatim; it is not a "not continued" default.
  The two entities coexist forever and are never re-paired — moving `sensor`
  history into the `event` platform would break both.

### New ids (no legacy counterpart, frozen at first release)

These ids have no history to keep, so they were free to choose — **they are
frozen from the first release**, the same way the table above is, so the
packages may not invent a second spelling. Registered here and in one module
with tests:

| Id | Entity | Built by |
|---|---|---|
| `<serial>-loxone_notifications` | system-notification event, hub device | B.16 |
| `<serial>-loxone_weather` | hub weather entity | B.23 |
| `<uuidAction>/access` | NFC access event | B.16 |
| `<uuidAction>/press` | pushbutton-press event | B.16 |
| `<uuidAction>/entries` | tracker event | B.16 |
| `<uuidAction>/level` | alarm-level event | B.16 |
| `<uuidAction>-camera` | intercom camera (`camera.md` §1) | B.22 |
| `<uuidAction>-last-visitor` | intercom last-bell image (`image.md` §1) | B.22 |
| `<uuidAction>/zone<id>` | irrigation valve | B.24 |
| `<uuidAction>/quit` | alarm-acknowledge button (command word `quit`) | B.15 |
| `<uuidAction>/mute` | smoke-alarm siren-mute button | B.15 |
| `<uuidAction>/ack-filter-change` | ventilation filter-change acknowledge button (command word `ackFilterChange`) | B.15 |
| `<uuidAction>-cause_<name>` | smoke-alarm cause sensor, one per reported cause | B.13 |
| `<uuidAction>/confirm` | smoke-alarm confirm button | B.15 |
| `<uuidAction>-scene` | type-511 pushbutton scene (`scene.md` §2) — the hyphen keeps it apart from the frozen `<uuidAction>/scene` RGB-scene select: the separator is part of the string | B.7 |
| `<uuidAction>-server_state` | audio-zone server-connection diagnostic sensor (`media_player.md` §2) | B.21 |
| `<uuidAction>-client_state` | audio-zone client-connection diagnostic sensor (`media_player.md` §2) | B.21 |
| `<uuidAction>-unsupported` | unsupported-control diagnostic sensor (never the bare `<uuidAction>` — that is a frozen shape) | B.26 |
| `<uuidAction>-link_<subentry-id>` | value-link diagnostic sensor, one per link; the config-subentry id is stable across reloads, and a package that stores more than one link per subentry appends that link's own key | B.27 |
| `<serial>-health_<key>` | Miniserver health diagnostic, one per `/jdev/sys/info` key — **the key set is frozen in the integration's id module** (B.29, `sensor.md` §8.1): a library-side rename of a `/jdev/sys/info` field must not silently change an id once shipped (K-51) | B.29 |

The B.15 button ids follow the existing `<uuidAction>/<key>` convention with
the key derived from the command word. **`/mute` appears twice in these
tables** — the frozen intercom-mute *switch* row above and the smoke-alarm
siren-mute *button* row here — and they are kept apart by **control type**:
the intercom and the smoke alarm are different controls with distinct
`uuidAction`s, so every test and the adoption engine key frozen-vs-new on
(**suffix, control type**), never on the suffix alone.

**Arbitration is closed** (closes E-19 and K-2). This table is the
**complete, final** new-id list; the F.8 and F.9 hand-offs are merged into
it. Added: `/confirm` (B.15's smoke-alarm confirm), `-scene` (B.7's
type-511 pushbutton scene), `-server_state` and `-client_state` (B.21's
audio-zone connection diagnostics). Dropped: the lock-state diagnostic —
`foundation.md` §5 already carries `locked`, `locked_by` and `lock_reason`
on every entity, including *who* holds the lock, and a lock-flavoured
binary sensor would sit beside the window contact's `-lock` sensor with the
opposite polarity convention (`binary_sensor.md` §3 decides; a future
decision there may re-register an id here, never the reverse). The
intercom "play answer" select is **excluded** (`select.md` §1.1), so it has
no id. The path-separator doorbell-picture event id stays **retired without
a trace** (E-18): the doorbell event keeps the frozen `<uuidAction>/bell`
and the picture keeps `<uuidAction>-last-visitor`, so no third spelling
exists. **No package adds an id outside this file**: an entity whose id is
not listed here is not built — the row lands here first, in a reviewed spec
change, never in code.

The ventilation **presence** reading needs *no* new id: its identity is the
presence **state uuid** (frozen `<state uuid>` row above, domain
`binary_sensor`). Where a very old version left a `fan.*` entity id behind
without registry data, that is a parity exception in B.10's report, not a
registry move.

## 3a. Legacy entity contract (units, classes and precision as installed)

What the installed legacy integration put on each frozen shape: domain, unit,
device class, state class, display precision, enabled-by-default. This table is
the takeover's parity oracle: B.30 builds its `entity_contract` parity data
from it and C.7 tests taken-over entities against that, never against the
platform specs, so a platform change that would corrupt long-term statistics
fails here instead of in every taken-over home (E-22).

**Where the values come from.** One row rests on recorded evidence: the meter
registers (`actual` → power/measurement, `total` → energy/total_increasing)
[O] 2026-09-10 baseline sweep. Unit and precision are read off the control's
printf format, which is documented [D] `SF17`, and a main entity's domain
follows the frozen shapes in §3. **Everything else in this table is a claim
about what an installed legacy entity looks like, tagged [I] and settled by
`LC-I.F7-2`**, where the owner dumps a running legacy install's entity registry
read-only and records the real values per frozen shape. **The governing rule,
stated once (K-22): until the `LC-I.F7-2` dump lands, no untagged [I] row may
reject a taken-over entity** — an unrecorded row is a default the record
overrides, never a failure condition. When the record lands, the record wins:
B.30 generates `entity_contract.json` from the dump and the rows here are
corrected to match it. That is what keeps the oracle independent of the
specs the code follows — a table copied out of the platform specs would prove
nothing, which is exactly the hole E-22 reports.

Four rules govern the table:

* **Statistics columns are sticky.** The unit, device class and state class of
  a *moved* entity stay at the legacy value — owner decision Q5, taken as
  "keep the legacy unit and state class unless the owner approves a declared
  exception". A platform spec that wants otherwise marks the row
  **takeover-visible** below and needs an owner-approved `declared_exceptions`
  entry before C.7 may accept the change. New entities (new-id table) follow
  their platform spec freely.
* **Tagged or [I].** A row with a tag carries recorded or documented data;
  an untagged row is the [I] claim `LC-I.F7-2` settles and may only ever be the
  default that the record overrides, never a reason to call a taken-over
  entity wrong.
* **−1 enters statistics after the takeover.** The new decoder carries no −1
  marker (`foundation.md` §6): an analog −1 is a reading and gets recorded.
  Where the legacy view showed "no value", a moved entity now stores −1 data
  points — the intended fix per the library's analog rule, but it changes a
  statistics series mid-life. `LC-I.F7-2` records whether any installed
  entity actually receives −1 on an analog stream; when it does,
  `takeover_review` names the affected entities instead of letting owners
  discover the new data points in a graph.
* "format unit" is the unit text of the control's printf format (`%.1f °C` →
  `°C`), with a bare `°` resolved by the Miniserver's temperature setting and
  the `<v.1>` placeholder stripped first; "format precision" is the digit
  count after the decimal point — `0` is a real precision, not an absent one.

Numeric and diagnostic sensors:

| Shape / kind | Domain | Unit | Device class | State class | Precision | Default on |
|---|---|---|---|---|---|---|
| `<uuidAction>` analog sensor, temperature format | sensor | `°C` / `°F` (format unit) | `temperature` | `measurement` | format | yes |
| … wind-speed format | sensor | `km/h` | `wind_speed` | `measurement` | format | yes |
| … energy format (Wh / kWh / MWh) | sensor | format unit | `energy` | `total_increasing` **only when** name or category carries a metering word (total, meter, zähler, compteur, counter; case-insensitive — the word list `sensor.md` §1 intends for the new side, [I] here: what the install really stored is `LC-I.F7-2`); `measurement` otherwise | format | yes |
| … power format (W / kW) | sensor | format unit | `power` | `measurement` | format | yes |
| … voltage (V / mV) | sensor | format unit | `voltage` | `measurement` | format | yes |
| … current (A / mA) | sensor | format unit | `current` | `measurement` | format | yes |
| … volume flow (l/h, l/min) | sensor | format unit | `volume_flow_rate` | `measurement` | format | yes |
| … volume (l) | sensor | `l` | `water` | `total_increasing` **only with** a metering word, else `measurement` | format | yes |
| … illuminance (lx) | sensor | `lx` | `illuminance` | `measurement` | format | yes |
| … ppm | sensor | `ppm` | `carbon_dioxide` | `measurement` | format | yes |
| … `%` with a humidity word in name/category | sensor | `%` | `humidity` | `measurement` | format | yes |
| … `%` with a battery word | sensor | `%` | `battery` | `measurement` | format | yes |
| … `%` without any keyword, and every other numeric format | sensor | format unit | none | `measurement` | format | yes |
| … string-typed format (`%s`) | sensor | format text | per the matched unit, else none | **none** — text never carries a numeric state class | – | yes |
| `<state uuid>` meter register `actual` / `total` / `totalNeg` / `storage` (the first two [O] 2026-09-10, the last two [I] `LC-I.F7-2`) | sensor | the register's own format detail (missing format detail → `%.1f`, no unit) | `power` / `energy` / `energy` / `energy` | `measurement` / `total_increasing` / `total_increasing` / `measurement` | register format | yes |
| `<state uuid>` presence illuminance / noise | sensor | `lx` / `dB` | `illuminance` / none | `measurement` | format | yes |
| `<state uuid>` ventilation humidity / air-quality / temperature | sensor | `%` / `ppm` / `°C` | `humidity` / `carbon_dioxide` / `temperature` | `measurement` | format | yes |
| `<state uuid>` room-controller comfort temperature | sensor | `°C` | `temperature` | `measurement` | – | yes (diagnostic) |
| `<state uuid>` room-controller override reason | sensor | – | `enum` | none | – | yes (diagnostic) |
| `<contact uuid>-state` window position | sensor | – | `enum` | none | – | yes |
| `<state uuid>` window-monitor counters (`num*`) | sensor | – | none | `measurement` | – | mixed; rarely-read ones diagnostic and off |
| `<state uuid>` `globalStates.notifications` | sensor | – | none | none | – | yes |
| `<uuidAction>-code_date`, `-history_date` | sensor | – | `timestamp` | none | – | yes |
| `<uuidAction>-device_state` | sensor | – | none | none | – | yes |
| `<serial>-loxone_keep_alive_sensor_uuid` | sensor | – | `timestamp` | none | – | yes (on in the install; the new spec disables it — `sensor.md` §8 — and a moved entity keeps its registry state) |
| `<serial>-loxone_software_version_uuid` | sensor | – | none | none | – | yes (diagnostic) |
| `<serial>-loxone_traffic_inbound` / `_outbound` | sensor | `msg/min` | none | `measurement` | 1 | yes (diagnostic) |

Binary sensors and everything else:

| Shape / kind | Domain | Device class | Note |
|---|---|---|---|
| `<uuidAction>` digital status input | binary_sensor | inferred from the control's own on/off texts and its category keywords; **none** when neither matches | the inference wording list is frozen data: a drifted list flips classes (see takeover table, `F#16` open) |
| `<uuidAction>` presence detector | binary_sensor | `presence` | |
| `<uuidAction>` smoke alarm | binary_sensor | `smoke` | |
| `<contact uuid>-window` / `-lock` | binary_sensor | `window` / `lock` | the lock entity appears only once a lock bit was ever reported |
| `<state uuid>` ventilation presence | binary_sensor | `presence` | frozen `<state uuid>` id, never a new suffix |
| `<uuidAction>` main entities of light / cover / climate / switch / select / media_player / alarm-control-panel, `<uuidAction>-<moodId>` scenes, `<sub-control uuidAction>` circuits | their platform | – | no unit, no state class; the device class is platform-intrinsic |
| `<uuidAction>` slider | number | – | unit from the format; no state class |
| `<uuidAction>` pushbutton / rocker side / intercom output | button | – | the intercom outputs of an **older-distribution** install are `switch` — a divergence a move cannot bridge, see "not continued" below |
| `<uuidAction>` text input | text | – | the new integration builds **only** the text entity — if the dump shows an install that also had a sensor duplicate, that record is not continued (see below) |
| `<uuidAction>/bell` doorbell | event | – | the frozen §3 shape; event types are not statistics data |
| `<uuidAction>` NFC reader **last-user sensor** | sensor | – | as installed, the reader's last user is a sensor on the reader's own uuid (`sensor.md`); the new `/access` *event* entity is a different, new id and coexists with it |
| `<uuidAction>` tracker **text sensor** | sensor | – | as installed, a tracker's line arrives as a text sensor on the tracker's own uuid (`sensor.md`); the new `/entries` event is a new id |

The alarm-level event (`<uuidAction>/level`) and the system-notification
event (`<serial>-loxone_notifications`) have **no legacy row**: they are new
ids (table above), and the legacy notifications *sensor* keeps its
`<state uuid>` row in the numeric table — sensor and event are different
entities, never re-paired (§3).

Takeover-visible moves and the exceptions they need (without an approved
`declared_exceptions` entry the legacy value wins for moved entities — Q5):

| Move a package or spec wants | Legacy value | Wanted | Marked in | `declared_exceptions` entry |
|---|---|---|---|---|
| a drifted inference list for digital-status classes | legacy keyword list | the new list is [I] (`F#16`) and may match differently | `binary_sensor.md` §3 | `binary_sensor.info_only_inference` |
| state class of kWh/l values whose name lacks a metering word | the keyword rule of the first table (identical intent, [I] word list) | `sensor.md` §1's word list — same intent; needs an entry only where a real entity lands on the other side | `sensor.md` §1 | `sensor.reset_counter_state_class` |
| storage register model (`<state uuid>` register `storage`) | `energy` + `measurement` (a combination Home Assistant refuses for that device class) | `battery` + `measurement`, unit `%`, `raw / storageMax` (`sensor.md` §2.2, owner decision Q1) | `sensor.md` §2.2 | `sensor.storage_level_model` |
| intercom outputs of older-distribution installs | `switch` (that distribution wrote switches here; whether any install still holds them is [I] `LC-I.F7-2`) | **no move, whatever a platform wants** — `switch` → `button` is a *domain change*, and a registry move keeps the domain | not a move any spec may claim; `button.md` §1 builds buttons only where no legacy record exists | none — a domain-change "exception" entry is retired; a taken-over `switch` record is **not continued** (below), and `button.md` §1 plus `switch.md` §1 stand as written |

**Not continued** (the legacy record is neither moved nor silently deleted
by this table — `takeover_review` lists it and the owner decides; the stale
cleanup of `foundation.md` §1.3 skips moved entries, not these):

* the **`TextInput` sensor duplicate**: the new integration builds one
  `text` entity per text input (`text.md` §1, E-57); if the `LC-I.F7-2`
  dump shows an install that paired the text entity with a sensor, that
  sensor record is not continued;
* the **never-pushed energy registers**: `actual` / `total` / `totalNeg` /
  `storage` state uuids on energy meters, the two-meter variant, power
  units and wallboxes whose streams do not exist on the Miniserver
  (recorded phantom entities, `sensor.md` §2.6) — an entity whose value can
  never arrive is not adopted; the dump shows which installs hold them
  (`LC-I.F7-2`).

`declared_exceptions` is one named table owned by B.30/C.7; an entity changes
its unit, device class or state class at takeover only with its entry present
and the owner's decision recorded next to it. An entity's **disabled** state
travels with its registry record; enabled-by-default changes matter only for
entities created after the takeover.

## 4. What a takeover writes

| Action | API | Rule |
|---|---|---|
| disable the legacy entry, keep it | config-entry state | the legacy entry stays as the rollback anchor until the owner finishes the flow |
| snapshot before moving anything | `Store` key `loxone_miniserver.takeover.<old_entry_id>`, version 1 | written **once**; never overwritten by a re-run, so a partial run cannot destroy the original record. Records each device's **complete identifier set** — every domain on the device, not just this integration's — plus the entity registry fields a rollback restores |
| move a device | `async_update_device(new_identifiers=…, new_config_entry_id=…)` | the legacy-domain identifier is **rewritten in place** to the same value under the new domain (§2); device id, area and labels survive — device automations written under the legacy `loxone` domain do **not** (scanner findings, `foundation.md` §1.2); foreign identifiers are kept, and a rollback restores the snapshot's identifier set verbatim |
| adopt a part of a control as a **child device** — **only** for a part that **already has its own legacy device** (I-D1 as ruled 2026-11-05, `foundation.md` §1.2) | `ChildDeviceInfo` on the part's entities, or `async_get_or_create_child(...)` | **only where the identifiers stay identical**: "if the `identifiers` passed to `async_get_or_create_child` (or the `identifiers` of a child's `device_info`) match an existing device of the same config entry, that device is converted to a child device in place, keeping its ID" [D — HA contributors.home-assistant.io/blog/2026/10/22/child-devices/]. The part's legacy identifier must therefore be the *same value* the control-device rows above use — no re-key, no added prefix — and a part whose identifier would change is **not** adopted as a child. **No Loxone part is in that case today**: a `LightControllerV2` circuit's device is the controller's (§2), a window-monitor contact is its own physical product and stays a main device, and every other sub-state has no device at all — so this row documents a mechanism with no input, kept for a part that may qualify later. The other case — a part with **no** legacy device, which is what a circuit is — is **explicitly not taken**: creating a child and re-homing the part's entities would change the device of a taken-over entity, which the takeover contract (unique ids verbatim, devices moved not replaced) and `foundation.md` §1.2's "Identity does not move" bullet forbid without an explicit owner device decision plus a live check. C.3 therefore neither creates a per-part child device nor opens a `takeover_review` finding for the missing one; the part simply rides its parent's device. Two constraints from the same source decide the order: the conversion is rejected when "the same config entry already registered the device as a main device since the entry was set up" (so after the move, the new entry registers the part **only** as a child — never through a `DeviceInfo` on one of its entities, and never as a main device first), and the parent control device must already exist, so the parent move/creation precedes the child adoption. Rollback: undoing the child shape is not supported in place — the snapshot row above records that the device was a main device with which identifiers, so a rollback restores it by removing the child and recreating it as a main device with those identifiers, and says so in the rollback text because the device id changes |
| device identifier collision | same | **the legacy device wins** (K-12): if the new integration has already created a device claiming the identifier, the fresh device's entities are re-pointed onto the legacy device, the fresh device is removed, and only then is the legacy record rewritten. Removing the *legacy* device instead would drop its device id, area, `name_by_user`, labels and device automations — this row exists to prevent exactly that data-loss branch |
| seed the area bookkeeping | the entry's own persisted record | a taken-over device whose area equals the legacy room-derived name is machine-placed (the record is seeded; see `foundation.md` §1.4); any other area is owner-placed and never auto-moved |
| move an entity | `async_update_entity_platform(..., new_config_entry_id=…)` | unique id kept **verbatim**; a changed unique id is a bug unless the snapshot recorded the old one. **Collision pre-check (K-50):** Home Assistant validates a move against the *old* platform only, so the takeover first checks that no registry entry already holds this (domain, unique id) under the new integration. On a collision the **legacy record wins**: the fresh entity gives up its registration, the legacy entity moves, and the collision is a `takeover_review` finding |
| stale cleanup during adoption | `foundation.md` §1.3 | registry entries **moved** by the takeover are skipped until `takeover_review` is resolved — the order is adopt → review → cleanup, so adoption never deletes a taken-over entity of a control the owner had already removed in Loxone Config before deciding what to keep |
| re-auth the legacy entry's credentials | never | the new entry gets its own session and token (§1) |

### Serial-bearing ids — one decision, listed once (K-46)

The ids whose value embeds the serial: the four frozen hub diagnostics
(`<serial>-loxone_keep_alive_sensor_uuid`, `<serial>-loxone_software_version_uuid`,
`<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound`), the
new `<serial>-loxone_notifications` and `<serial>-loxone_weather`, **every**
`<serial>-health_<key>`, and the hub device identifier whose value is the
serial. **Decision: replace the entry, never re-key an id.** The takeover
adopts the disabled legacy entry with a new entry of its own; the serial
read on connect at `takeover_confirm` becomes the new entry's unique id and
the hub identifier; every id already on disk moves with its entity
**verbatim**. An id whose embedded serial disagrees with the live one (a
swapped device behind the same host) is a `takeover_review` finding, never
a silent rewrite — matching on host and port (§1) already covers the swap,
and rewriting ids would break exactly the history the takeover exists to
keep.

### The legacy token after `takeover_finish` (K-52)

`takeover_finish` removes the legacy entry; **its session token stays on the
Miniserver.** The token was never copied (§1), so this integration cannot
revoke it, and revoking another integration's credential from here would be
the wrong power to hold. The finish step therefore **names the leftover**:
its text tells the owner the old token still exists and that Loxone Config
is where stored visualisation tokens are listed and deleted.

Rollback is available while the legacy entry exists: entities go back with the same
calls in the other direction, using the snapshot as the source of truth.

`tests/snapshots/entity_names.json` is the oracle for what entity **ids and names** a
given structure must produce; a rename that would drop history fails that test, and an
intentional rename changes it in a reviewed diff.

### Revocation of this integration's tokens (SI-8)

The integration extends the removal-only policy in library `auth.md` §4.8
(D7). It requests revocation of unused validation tokens on the open
session, including takeover previews and aborted replacement repairs.
A normal reload keeps the token.

Removal and replacement of a stored token require token-only login to
the same Miniserver. Skip expired tokens, password changes and the token
that the entry retains. Never use the entry's authentication failure
ledger for cleanup. After a successful connection change, use the newly
verified address in a background task with a five-second budget. On
removal, discard the token held by the cleanup session even if it rotated.

The pinned aioloxone 0.3.0 client can fall back to a password, so the
integration skips these fresh cleanup connections. Stored tokens may
remain valid until expiry or manual removal in Loxone Config.

## 5. Redaction guarantees for stored and displayed data

Applies to `.storage` fixtures, diagnostics, logs and events alike
(`foundation.md` §10):

* never the visualisation password, the token, the hash algorithm pair's values, or a
  token-derived hash;
* never an NFC credential state — the five-name list of `foundation.md` §10
  (`lastcode`, `lasttag`, `events`, `lastid`, `nfcLearnResult`) is the one
  source, covering the raw keypad `events` payload and the learn-result's
  per-element tag ids;
* never a real serial, MAC, IP or house name in anything committed — fixtures use
  `<serial>`-style placeholders and uuids of the `00000000-0000-0000-0000-000000000001`
  family;
* the intercom's secured details (stream URL, user, password) are not persisted at all.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Mood id spelling inside `<uuidAction>-<moodId>` across firmware generations | [I] | `LC-R.5a-8` |
| Whether any installed entry still sits at version ≤ 3 (options-only, no serial) | [R] | C.1 fixtures answer this; not a hardware question |
| Whether a `smartmacherei`-distribution entry is recognisable from stored markers | [X] | C.1's `LC-C.1-1` |
| What an installed legacy entity really carries per frozen shape: domain, unit, device class, state class, precision, enabled state (§3a) | [I] | `LC-I.F7-2` |
