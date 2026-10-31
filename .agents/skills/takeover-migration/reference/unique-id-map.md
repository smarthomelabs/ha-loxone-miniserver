# Unique-id and identifier contract

Source: the predecessor fork at 1.1.0 (R1 §4.3) re-verified against upstream `master` (R8 §3); the
formats are identical in both. Registry key = `(entity domain, platform, unique_id)`. Under the takeover
only `platform` changes (`loxone` → `loxone_miniserver`); the unique_id strings stay **verbatim**.

| Format | Entities |
|---|---|
| `<uuidAction>` | Primary entity of every control: alarm, covers, climates, switches, lights (LCV2, Dimmer, EIBDimmer, ColorPickerV2, LightsceneRGB), media_player, number, Radio select, text **and** the TextInput/InfoOnlyText sensor (same id, different entity domain: allowed), pushbutton and intercom output buttons, InfoOnlyAnalog/Digital, smoke, presence, Tracker, NfcCodeTouch `lastuser`, ClimateController, MessageCenter |
| `<sub-control uuidAction>` (Loxone's own `.../AI1`, `.../AI2`, or a child uuid) | LCV2 sub-lights, nested Tracker (`<alarm uuid>/sensors`) |
| `<state uuid>` | Meter-family registers (Actual / Total / Total Neg / Level), IRC Override Reason / Comfort Temperature (Cool), presence Illuminance / Noise, Ventilation Presence / Humidity / Air Quality / Temperature, LCV2 Presence Detection switch, WindowMonitor counters, `globalStates.notifications` sensor |
| `<uuidAction>/answer`, `/bell`, `/mute`, `/up`, `/down`, `/scene`, `/sun-auto` | Intercom Answer button, Doorbell event, IntercomV2 Mute switch, UpDownDigital buttons, LightsceneRGB scene select, Jalousie auto select |
| `<uuidAction>-code_date`, `-history_date`, `-device_state` | NfcCodeTouch diagnostic sensors |
| `<contact uuid>-window`, `-lock`, `-state` | WindowMonitor contact binary sensor / lock / position |
| `<uuidAction>_override` | IRoomControllerV2 Comfort Override switch |
| `<lcv2 uuidAction>-<moodId>` (e.g. `...-777`) | Mood scenes |
| `<serial>-loxone_keep_alive_sensor_uuid`, `<serial>-loxone_software_version_uuid`, `<serial>-loxone_traffic_inbound`, `<serial>-loxone_traffic_outbound` | Miniserver diagnostic sensors. `loxone` here is a literal, not the domain: keep it |
| `<uuidAction>-<name>` / `<uuidAction>` (YAML `LoxoneCustomSensor`, no config entry) | **Not carried over**; listed by the scanner |

Device identifiers: `(DOMAIN, uuidAction)` per control, `(DOMAIN, serial)` for the Miniserver hub;
WindowMonitor contacts use the contact uuid. The takeover rewrites `(loxone, x)` → `(loxone_miniserver, x)`
and keeps foreign identifiers. Since 2026.11 identifiers are unique per config entry, so the same uuid
on two Miniservers is allowed at device level.

## Why verbatim, not serial-prefixed

Loxone UUIDs belong to the **project**; the serial belongs to the **hardware**. Swapping a failed
Miniserver (Gen 1 → Gen 2) and restoring the project keeps every UUID. A serial prefix would orphan every
entity on a hardware swap. Two independent Miniservers do not collide in practice: a UUID's last block
carries the MAC of the Miniserver the project was created on. They collide only when one project is
copied to a second Miniserver; the `duplicate_uuid_across_miniservers` guard handles that case.

## Known divergences (cannot be bridged by a move)

- Intercom outputs: `switch` in upstream, `button` in the fork and here. The entity domain is part of
  the entity_id, so these land in the "not continued" list.
- Upstream-only service `loxone.refresh_token`: no alias, listed by the scanner.
- Auto-groups `group.loxone_*` (object ids chosen by code, not in the registry): kept or listed, per the
  owner's decision.

## Not keyed on the domain, but user-visible

Services `loxone.*`, events `loxone_event`, `loxone_nfc_auth`, user-fired `loxone_send`,
`loxone_send_secured`, templates `integration_entities('loxone')`, `logger:` keys
`custom_components.loxone` (new: `custom_components.loxone_miniserver` and `aioloxone`).
