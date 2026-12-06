# B.5 — The shared entity attributes (`foundation.md` §8)

Status: **decided** by the spec (K-34); recorded here because one legacy
attribute is deliberately dropped.

## Decision

Every entity built on `LoxoneEntity` carries exactly the eight shared attributes
of `foundation.md` §8:

| Attribute | Value |
|---|---|
| `uuid` | the control's action uuid (a circuit's own `…/AI<n>` uuid) |
| `device_type` | the control type string, or its frozen legacy label from `foundation.md` §9 (`InfoOnlyAnalog` → `Sensor analog`, `InfoOnlyDigital` / `PresenceDetector` / `SmokeAlarm` → `digital_sensor`, `TimedSwitch` → `TimeSwitch`, `IRoomController` → `RoomController`); a platform sets a sub-entity's label through `LoxoneEntityDescription.device_type` |
| `state_uuid` | the first stream the entity reads when it is not the control address; absent otherwise |
| `room`, `category` | the resolved names; a sub-control falls back to its parent; absent when unknown |
| `locked` | always present: `true` / `false` (`foundation.md` §5) |
| `locked_by` | `visualisation` or `logic` — only while locked (the library's `LockSource`) |
| `lock_reason` | the reason text — only while locked |

Every entity subscribes to its control's `jLocked` for this, even when its
platform reads nothing else (`foundation.md` §5). The eight are on the state —
users and automations filter on them — and excluded from the recorder
(`_unrecorded_attributes`).

**Not reproduced:** the legacy `platform` attribute. It repeated what the
entity's own domain already says and is the only legacy shared attribute the
rewrite drops (`foundation.md` §8). A platform's extra attributes come from
`attrs_fn` and can never overwrite one of the eight.

The attribute spellings are legacy user-visible data [I] → `F#28`.

## Amendment (P.17, owner decision D-4, audit M3) — 2026-12-06

The five static attributes (`uuid`, `device_type`, `state_uuid`, `room`,
`category`) never change at runtime, and core treats static data in
`extra_state_attributes` as wrong: they leave the state. The three technical
ones travel in the device's diagnostics download; the room and category names
stay redacted project text there as everywhere. Only the three lock attributes
stay on every state. An entry carrying takeover data with `legacy_compat` on
keeps all eight on its states while the switch is on, because automations
written against the old integration may read them; that path is temporary and
moves to the custom overlay in P.20. The recorder exclusion covers all eight
on both paths.
