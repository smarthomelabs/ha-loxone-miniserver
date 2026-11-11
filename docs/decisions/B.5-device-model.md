# B.5 — Device model: one device per control; parts ride their parent (D13, I-D1)

Status: **decided.** D13's recommended default ("one device per control with
`via_device_id`", `docs/rework/prompts/README.md` §5) is applied, and the part of
it that was an open owner question — **I-D1** — was **ruled by the owner on
2026-11-05**: a sub-control that rode its parent's device in the legacy domain
keeps riding it. The ruling's record is `docs/rework/reports/WP-I.1.md` §12; the
spec is `docs/spec/entities/foundation.md` §1.2 and `light.md` §1.

## Decision

| Thing | Device |
|---|---|
| the Miniserver | the hub, `(loxone_miniserver, <serial>)` (WP-B.3) |
| a Loxone control | one **main** device `(loxone_miniserver, <uuidAction>)`, name = the control's own name, `model` = the control type string, `manufacturer` = Loxone, `via_device_id` = the hub |
| a `LightControllerV2` circuit, and every other sub-control without a legacy device of its own | **no device**: its entity rides the controller's device (`devices.device_control`), named after the controller |
| a sub-entity that is only a state (meter register, sub-reading) | its parent control's device |
| a window-monitor contact | one main device per contact, keyed and named by the contact; a contact that is a real control uses that control's device (`devices.contact_device_info`) |

No child device is created and no `ChildDeviceInfo` is built:
`storage-layout.md` §2 lists no part that already has a device of its own, which
is the only case the ruling reserves child devices for.

The devices of the controls that get an entity are created in `entry.py`, after
the hub and before the platforms are forwarded
(`devices.async_setup_control_devices`), so an entity only **names** its device
with an identifiers-only `DeviceInfo` and can never create, rename or re-model
the device it rides. Every device info is a `DeviceInfo` dataclass; an unset
field is `UNDEFINED` (tests assert `is UNDEFINED`).

## Areas (`foundation.md` §1.4)

`suggested_area` is never set: Home Assistant applies it unconditionally at
creation, which would create areas while the entry's `areas` option is off and
would skip the last-applied record. The area pass in
`devices.async_setup_control_devices` applies the room's area with
`async_update_device(area_id=…)` — creating a missing area only when the `areas`
option allows (default on; B.4 owns the key) — and writes the
`loxone_miniserver.areas.<entry id>` store in the same pass. A device whose area
is not the one last applied is owner-placed and never touched again; removing the
entry deletes the record. Observed consequence on Home Assistant 2026.11: a new
entity's id is composed from area, device and entity name
(`switch.hallway_hall_light`), because the device already sits in its area when
the entity registers; a taken-over entity keeps its id.

## If the ruling is reversed

Giving a riding part a device of its own is a **device move** for every
taken-over entity: an owner decision, a live check (`LC-I.I1-1` asks what a
takeover produces today) and a tested migration, in that order — WP-B.5's to
implement from the ADR the reversal leaves behind.
