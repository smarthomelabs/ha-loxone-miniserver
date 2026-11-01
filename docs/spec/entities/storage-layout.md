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
| unique id | the Miniserver serial (`snr`) | stamped at setup for older entries that never got one; a takeover matches on it |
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

**Upstream (the project this one was forked from) stops at version 4**, so a takeover
must expect the connection keys in *options* and read them from there. A v4 entry also
has no `alarm_code_format` and may have no `generate_groups`.

The serial in `unique_id` may be missing on a v4 entry that never completed a setup.
Matching then falls back to host and port, and the takeover says so in the flow rather
than creating a second entry for the same hardware.

## 2. Devices

| Device | Identifiers | Note |
|---|---|---|
| the Miniserver itself ("hub") | `(loxone, <serial>)` | configuration entry, model `Miniserver`, firmware version from the API info |
| one per control | `(loxone, <uuidAction>)` | name from the control's name plus its room; `via_device_id` the hub |
| sub-entities of a control (a meter register, a presence sub-sensor, a window-monitor part) | **no device of their own** — attached to the parent's `(loxone, <uuidAction>)` | creating a device per sub-state fragments the device page |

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

The **model labels themselves are free to improve** (`foundation.md` §9): the takeover
updates device fields with `async_update_device`. What must not change is the
identifier tuple `(loxone, <uuidAction>)` — changing an identifier orphans the device,
its triggers, and every area assignment the owner made.

## 3. Frozen unique ids

Unique ids are the entity's identity; history and statistics follow them. These shapes
are reproduced **verbatim** by the new integration, on the new domain, with the same
`platform` name the takeover moves them from.

| Shape | Entity |
|---|---|
| `<uuidAction>` | the control's main entity (light, cover, climate, switch, sensor, …) |
| `<uuidAction>/<circuit>` | a lighting-controller circuit, addressed by its circuit **state uuid** |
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
| `<state uuid>` | a sensor whose identity is one of the parent control's state uuids (meter registers, sub-sensors) |
| `<serial>-loxone_keep_alive_sensor_uuid` | hub diagnostic: keepalive |
| `<serial>-loxone_software_version_uuid` | hub diagnostic: firmware version |
| `<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound` | hub diagnostics: message rates |

Notes that matter for the migration tests:

* Three shapes use a **hyphen**, one uses an **underscore** (`_override`), several use a
  **path separator**. The separator is part of the string; normalising it breaks
  history.
* Serial-bearing ids use the **raw serial**, no prefix, no hash.
* A `<state uuid>`-based id carries no control uuid at all, so the adoption engine must
  map state uuid → parent control to know which device it belongs to.
* The legacy notifications **sensor** is not the new notifications event entity. The
  legacy sensor's unique id is the `globalStates.notifications` **state uuid** (the
  `<state uuid>` row above, on the `sensor` platform); the new event entity uses a
  serial-bearing id on the `event` platform (New ids below, `event.md` §1). C.3 adopts or
  removes that legacy sensor deliberately — silently re-pairing it with the event
  entity would move `sensor` history into a different platform and break both.

### New ids (no legacy counterpart, free to choose)

`<serial>-loxone_notifications` (notification event) and `<serial>-loxone_weather`
(hub weather entity) are **new**: neither legacy variant has a notifications event nor
any weather entity, so these ids have no history to keep and are free, not frozen.
They join: `<uuidAction>/access` (NFC access event), `/press` (pushbutton event),
`/entries` (tracker event), `/level` (alarm level event), `<uuidAction>-camera`,
`<uuidAction>-last-visitor`, `<uuidAction>/zone<id>` (irrigation valve),
`<uuidAction>-cause_<name>`, `<uuidAction>-locked`, `<uuidAction>/last_bell`. They are
listed in one module with tests, so a later package cannot invent a second spelling.

## 4. What a takeover writes

| Action | API | Rule |
|---|---|---|
| disable the legacy entry, keep it | config-entry state | the legacy entry stays as the rollback anchor until the owner finishes the flow |
| snapshot before moving anything | `Store` key `loxone_miniserver.takeover.<old_entry_id>`, version 1 | written **once**; never overwritten by a re-run, so a partial run cannot destroy the original record |
| move a device | `async_update_device` | identifiers and the entry link updated in place |
| move an entity | `async_update_entity_platform(..., new_config_entry_id=…)` | unique id kept **verbatim**; a changed unique id is a bug unless the snapshot recorded the old one |
| re-auth the legacy entry's credentials | never | the new entry gets its own session and token (§1) |

Rollback is available while the legacy entry exists: entities go back with the same
calls in the other direction, using the snapshot as the source of truth.

`tests/snapshots/entity_names.json` is the oracle for what entity **ids and names** a
given structure must produce; a rename that would drop history fails that test, and an
intentional rename changes it in a reviewed diff.

## 5. Redaction guarantees for stored and displayed data

Applies to `.storage` fixtures, diagnostics, logs and events alike
(`foundation.md` §10):

* never the visualisation password, the token, the hash algorithm pair's values, or a
  token-derived hash;
* never an NFC code or tag (`lastcode`, `lasttag`, `lastid`) or the raw keypad `events`
  payload;
* never a real serial, MAC, IP or house name in anything committed — fixtures use
  `<serial>`-style placeholders and uuids of the `00000000-0000-0000-0000-000000000001`
  family;
* the intercom's secured details (stream URL, user, password) are not persisted at all.

## 6. Needs evidence

| Question | Tag | Entry |
|---|---|---|
| Mood id spelling inside `<uuidAction>-<moodId>` across firmware generations | [I] | `LC-R.5a-8` |
| Whether any installed entry still sits at version ≤ 3 (options-only, no serial) | [R] | C.1 fixtures answer this; not a hardware question |
| Whether a smartmacherei fork entry is recognisable from stored markers | [X] | C.1's `LC-C.1-1` |
